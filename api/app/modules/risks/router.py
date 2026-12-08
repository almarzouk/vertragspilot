import uuid
from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, LEGAL, Principal
from app.core.errors import AppError, conflict, not_found
from app.domain.deadlines import add_months
from app.domain.risk import validate_pattern
from app.models import Contract, ContractVersion, Obligation, ObligationTask, RiskFinding, RiskRule, User, now
from app.modules.contracts.access import get_editable, get_visible, visible_ids_subquery
from app.modules.deadlines.service import berlin_today
from app.modules.extraction.pipeline import pages_of, run_risks

router = APIRouter(prefix="/api/v1", tags=["risks", "obligations"])


class RuleIn(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    kind: Literal["auto_renewal_max", "pattern", "foreign_law", "missing_dpa"]
    params: dict[str, Any] = {}
    severity: Literal["low", "medium", "high"] = "medium"
    message: str = Field(min_length=5, max_length=1000)
    contract_type_ids: list[uuid.UUID] = []
    is_active: bool = True


class RuleOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    params: dict[str, Any]
    severity: str
    message: str
    contract_type_ids: list[str]
    is_active: bool
    created_at: datetime
    open_findings: int = 0


def _validate_rule(body: RuleIn) -> None:
    if body.kind == "pattern":
        err = validate_pattern(str(body.params.get("pattern", "")))
        if err:
            raise AppError(422, "invalid_pattern", err)
        if body.params.get("mode", "present") not in ("present", "absent"):
            raise AppError(422, "invalid_mode", "Modus muss 'present' oder 'absent' sein.")
    if body.kind == "auto_renewal_max":
        try:
            n = int(body.params.get("max_months", 12))
        except (TypeError, ValueError) as e:
            raise AppError(422, "invalid_params", "max_months muss eine Zahl sein.") from e
        if not 0 <= n <= 120:
            raise AppError(422, "invalid_params", "max_months zwischen 0 und 120.")


def _rule_out(db: Session, r: RiskRule) -> RuleOut:
    from sqlalchemy import func

    n = db.scalar(select(func.count()).select_from(RiskFinding).where(RiskFinding.rule_id == r.id, RiskFinding.status == "open")) or 0
    return RuleOut(
        id=r.id,
        name=r.name,
        kind=r.kind,
        params=r.params,
        severity=r.severity,
        message=r.message,
        contract_type_ids=list(r.contract_type_ids),
        is_active=r.is_active,
        created_at=r.created_at,
        open_findings=n,
    )


@router.get("/risk-rules", response_model=list[RuleOut])
def list_rules(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[RuleOut]:
    return [_rule_out(db, r) for r in db.scalars(select(RiskRule).where(RiskRule.tenant_id == p.tenant_id).order_by(RiskRule.name))]


@router.post("/risk-rules", response_model=RuleOut, status_code=201)
def create_rule(body: RuleIn, request: Request, p: Principal = Depends(LEGAL), db: Session = Depends(get_db)) -> RuleOut:
    _validate_rule(body)
    r = RiskRule(
        tenant_id=p.tenant_id,
        name=body.name,
        kind=body.kind,
        params=body.params,
        severity=body.severity,
        message=body.message,
        contract_type_ids=[str(x) for x in body.contract_type_ids],
        is_active=body.is_active,
        created_by=p.id,
    )
    db.add(r)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="risk_rule.created",
        entity="risk_rule",
        entity_id=r.id,
        data={"name": r.name},
        request=request,
    )
    db.commit()
    return _rule_out(db, r)


def _get_rule(db: Session, p: Principal, rule_id: uuid.UUID) -> RiskRule:
    r = db.get(RiskRule, rule_id)
    if r is None or r.tenant_id != p.tenant_id:
        raise not_found("Regel")
    return r


@router.put("/risk-rules/{rule_id}", response_model=RuleOut)
def update_rule(
    rule_id: uuid.UUID, body: RuleIn, request: Request, p: Principal = Depends(LEGAL), db: Session = Depends(get_db)
) -> RuleOut:
    r = _get_rule(db, p, rule_id)
    _validate_rule(body)
    r.name, r.kind, r.params, r.severity, r.message = body.name, body.kind, body.params, body.severity, body.message
    r.contract_type_ids, r.is_active = [str(x) for x in body.contract_type_ids], body.is_active
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="risk_rule.updated", entity="risk_rule", entity_id=r.id, request=request)
    db.commit()
    return _rule_out(db, r)


@router.delete("/risk-rules/{rule_id}", status_code=204)
def delete_rule(rule_id: uuid.UUID, request: Request, p: Principal = Depends(LEGAL), db: Session = Depends(get_db)) -> Response:
    r = _get_rule(db, p, rule_id)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="risk_rule.deleted",
        entity="risk_rule",
        entity_id=r.id,
        data={"name": r.name},
        request=request,
    )
    db.delete(r)
    db.commit()
    return Response(status_code=204)


class RescanOut(BaseModel):
    contracts: int
    findings: int


@router.post("/risk-rules/rescan", response_model=RescanOut)
def rescan(request: Request, p: Principal = Depends(LEGAL), db: Session = Depends(get_db)) -> RescanOut:
    """Apply the current rules to every contract of the tenant (after a rule changed)."""
    n_c = n_f = 0
    for c in db.scalars(select(Contract).where(Contract.tenant_id == p.tenant_id)):
        v = db.scalar(
            select(ContractVersion).where(ContractVersion.contract_id == c.id).order_by(ContractVersion.version_no.desc()).limit(1)
        )
        if v:
            n_f += run_risks(db, c, v, pages_of(db, v.id))
            n_c += 1
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="risk_rule.rescan", entity="risk_rule", data={"contracts": n_c}, request=request)
    db.commit()
    return RescanOut(contracts=n_c, findings=n_f)


class FindingOut(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    contract_title: str
    contract_reference: str
    rule_name: str | None
    severity: str
    message: str
    quote: str
    page_no: int | None
    status: str
    resolution_note: str
    resolved_by_name: str | None
    created_at: datetime


def _findings(db: Session, rows: list[RiskFinding]) -> list[FindingOut]:
    out = []
    for f in rows:
        c = db.get(Contract, f.contract_id)
        r = db.get(RiskRule, f.rule_id) if f.rule_id else None
        u = db.get(User, f.resolved_by) if f.resolved_by else None
        if c is None:
            continue
        out.append(
            FindingOut(
                id=f.id,
                contract_id=c.id,
                contract_title=c.title,
                contract_reference=c.reference,
                rule_name=r.name if r else None,
                severity=f.severity,
                message=f.message,
                quote=f.quote,
                page_no=f.page_no,
                status=f.status,
                resolution_note=f.resolution_note,
                resolved_by_name=u.name if u else None,
                created_at=f.created_at,
            )
        )
    return out


SEV = {"high": 0, "medium": 1, "low": 2}


@router.get("/risks", response_model=list[FindingOut])
def list_findings(
    status: str = "open", severity: str | None = None, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[FindingOut]:
    q = select(RiskFinding).where(RiskFinding.tenant_id == p.tenant_id, RiskFinding.contract_id.in_(visible_ids_subquery(p)))
    if status != "all":
        q = q.where(RiskFinding.status.in_(status.split(",")))
    if severity:
        q = q.where(RiskFinding.severity.in_(severity.split(",")))
    rows = sorted(db.scalars(q.limit(500)), key=lambda f: (SEV.get(f.severity, 9), f.created_at))
    return _findings(db, rows)


@router.get("/contracts/{contract_id}/risks", response_model=list[FindingOut])
def contract_findings(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[FindingOut]:
    get_visible(db, p, contract_id)
    rows = sorted(
        db.scalars(select(RiskFinding).where(RiskFinding.contract_id == contract_id)),
        key=lambda f: (f.status != "open", SEV.get(f.severity, 9)),
    )
    return _findings(db, rows)


class FindingUpdate(BaseModel):
    status: Literal["accepted", "resolved", "open"]
    note: str = Field("", max_length=2000)


@router.post("/risks/{finding_id}/status", response_model=FindingOut)
def update_finding(
    finding_id: uuid.UUID, body: FindingUpdate, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> FindingOut:
    f = db.get(RiskFinding, finding_id)
    if f is None or f.tenant_id != p.tenant_id:
        raise not_found("Hinweis")
    c = get_visible(db, p, f.contract_id)
    if p.role != "legal":
        get_editable(db, p, c.id)
        if f.severity == "high" and body.status == "accepted":
            raise AppError(403, "legal_only", "Hohe Risiken kann nur die Rechtsabteilung akzeptieren.")
    if body.status != "open" and len(body.note.strip()) < 3:
        raise AppError(422, "note_required", "Bitte kurz begründen.")
    f.status, f.resolution_note, f.resolved_by = body.status, body.note, p.id if body.status != "open" else None
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action=f"risk.{body.status}",
        entity="contract",
        entity_id=c.id,
        data={"message": f.message[:120], "note": body.note[:200]},
        request=request,
    )
    db.commit()
    return _findings(db, [f])[0]


# ----- obligations -----
class ObligationIn(BaseModel):
    contract_id: uuid.UUID
    title: str = Field(min_length=3, max_length=200)
    description: str = Field("", max_length=4000)
    recurrence: Literal["once", "monthly", "quarterly", "yearly"] = "once"
    first_due_on: date
    responsible_id: uuid.UUID | None = None
    quote: str = Field("", max_length=1000)
    page_no: int | None = None


class TaskOut(BaseModel):
    id: uuid.UUID
    obligation_id: uuid.UUID
    obligation_title: str
    contract_id: uuid.UUID
    contract_title: str
    responsible_name: str | None
    due_on: date
    status: str
    done_at: datetime | None
    note: str
    days_left: int


class ObligationOut(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    contract_title: str
    title: str
    description: str
    recurrence: str
    first_due_on: date
    responsible_id: uuid.UUID | None
    responsible_name: str | None
    source: str
    quote: str
    page_no: int | None
    next_due_on: date | None
    open_tasks: int


STEP = {"monthly": 1, "quarterly": 3, "yearly": 12}


def ensure_tasks(db: Session, o: Obligation, horizon: date) -> None:
    """Materialise task instances up to the horizon (recurring obligations)."""
    existing = set(db.scalars(select(ObligationTask.due_on).where(ObligationTask.obligation_id == o.id)))
    due = o.first_due_on
    i = 0
    while due <= horizon and i < 60:
        if due not in existing:
            db.add(ObligationTask(obligation_id=o.id, due_on=due))
        if o.recurrence == "once":
            break
        i += 1
        due = add_months(o.first_due_on, STEP[o.recurrence] * i, keep_month_end=False)


def _obl_out(db: Session, o: Obligation) -> ObligationOut:
    c = db.get(Contract, o.contract_id)
    u = db.get(User, o.responsible_id) if o.responsible_id else None
    open_tasks = list(
        db.scalars(
            select(ObligationTask.due_on)
            .where(ObligationTask.obligation_id == o.id, ObligationTask.status == "open")
            .order_by(ObligationTask.due_on)
        )
    )
    return ObligationOut(
        id=o.id,
        contract_id=o.contract_id,
        contract_title=c.title if c else "",
        title=o.title,
        description=o.description,
        recurrence=o.recurrence,
        first_due_on=o.first_due_on,
        responsible_id=o.responsible_id,
        responsible_name=u.name if u else None,
        source=o.source,
        quote=o.quote,
        page_no=o.page_no,
        next_due_on=open_tasks[0] if open_tasks else None,
        open_tasks=len(open_tasks),
    )


@router.get("/obligations", response_model=list[ObligationOut])
def list_obligations(
    contract_id: uuid.UUID | None = None, mine: bool = False, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[ObligationOut]:
    q = select(Obligation).where(Obligation.tenant_id == p.tenant_id, Obligation.contract_id.in_(visible_ids_subquery(p)))
    if contract_id:
        q = q.where(Obligation.contract_id == contract_id)
    if mine:
        q = q.where(Obligation.responsible_id == p.id)
    return [_obl_out(db, o) for o in db.scalars(q.order_by(Obligation.first_due_on).limit(500))]


@router.post("/obligations", response_model=ObligationOut, status_code=201)
def create_obligation(
    body: ObligationIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> ObligationOut:
    c = get_editable(db, p, body.contract_id)
    if body.responsible_id:
        u = db.get(User, body.responsible_id)
        if u is None or u.tenant_id != p.tenant_id:
            raise AppError(422, "invalid_reference", "Unbekannte Person.")
    o = Obligation(
        tenant_id=p.tenant_id,
        contract_id=c.id,
        title=body.title,
        description=body.description,
        recurrence=body.recurrence,
        first_due_on=body.first_due_on,
        responsible_id=body.responsible_id or c.owner_id,
        quote=body.quote,
        page_no=body.page_no,
        source="extracted" if body.quote else "manual",
    )
    db.add(o)
    db.flush()
    ensure_tasks(db, o, berlin_today().replace(year=berlin_today().year + 1))
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="obligation.created",
        entity="contract",
        entity_id=c.id,
        data={"title": o.title},
        request=request,
    )
    db.commit()
    return _obl_out(db, o)


@router.delete("/obligations/{obligation_id}", status_code=204)
def delete_obligation(
    obligation_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> Response:
    o = db.get(Obligation, obligation_id)
    if o is None or o.tenant_id != p.tenant_id:
        raise not_found("Pflicht")
    get_editable(db, p, o.contract_id)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="obligation.deleted",
        entity="contract",
        entity_id=o.contract_id,
        data={"title": o.title},
        request=request,
    )
    db.delete(o)
    db.commit()
    return Response(status_code=204)


def _task_outs(db: Session, rows: list[ObligationTask], today: date) -> list[TaskOut]:
    out = []
    for t in rows:
        o = db.get(Obligation, t.obligation_id)
        if o is None:
            continue
        c = db.get(Contract, o.contract_id)
        u = db.get(User, o.responsible_id) if o.responsible_id else None
        out.append(
            TaskOut(
                id=t.id,
                obligation_id=o.id,
                obligation_title=o.title,
                contract_id=o.contract_id,
                contract_title=c.title if c else "",
                responsible_name=u.name if u else None,
                due_on=t.due_on,
                status=t.status,
                done_at=t.done_at,
                note=t.note,
                days_left=(t.due_on - today).days,
            )
        )
    return out


@router.get("/obligation-tasks", response_model=list[TaskOut])
def list_tasks(status: str = "open", mine: bool = False, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[TaskOut]:
    q = (
        select(ObligationTask)
        .join(Obligation, Obligation.id == ObligationTask.obligation_id)
        .where(Obligation.tenant_id == p.tenant_id, Obligation.contract_id.in_(visible_ids_subquery(p)))
    )
    if status != "all":
        q = q.where(ObligationTask.status == status)
    if mine:
        q = q.where(Obligation.responsible_id == p.id)
    return _task_outs(db, list(db.scalars(q.order_by(ObligationTask.due_on).limit(500))), berlin_today())


class TaskDoneIn(BaseModel):
    note: str = Field("", max_length=2000)


@router.post("/obligation-tasks/{task_id}/done", response_model=TaskOut)
def complete_task(
    task_id: uuid.UUID, body: TaskDoneIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> TaskOut:
    t = db.get(ObligationTask, task_id)
    o = db.get(Obligation, t.obligation_id) if t else None
    if t is None or o is None or o.tenant_id != p.tenant_id:
        raise not_found("Aufgabe")
    c = get_visible(db, p, o.contract_id)
    if o.responsible_id != p.id:
        get_editable(db, p, c.id)
    if t.status == "done":
        raise conflict("already_done", "Bereits erledigt.")
    t.status, t.done_at, t.done_by, t.note = "done", now(), p.id, body.note
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="obligation.task_done",
        entity="contract",
        entity_id=c.id,
        data={"title": o.title, "due_on": t.due_on.isoformat()},
        request=request,
    )
    db.commit()
    return _task_outs(db, [t], berlin_today())[0]
