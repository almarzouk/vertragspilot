import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.models import (
    ApprovalRequest,
    Contract,
    ContractFile,
    ContractType,
    ContractVersion,
    Counterparty,
    Deadline,
    Department,
    ExtractedField,
    ExtractionJob,
    RiskFinding,
    User,
)

from . import schemas
from .access import can_edit

SEV_ORDER = {"high": 3, "medium": 2, "low": 1}


def next_reference(db: Session, tenant_id: uuid.UUID, year: int) -> str:
    n = (
        db.scalar(
            select(func.count()).select_from(Contract).where(Contract.tenant_id == tenant_id, Contract.reference.like(f"VP-{year}-%"))
        )
        or 0
    )
    return f"VP-{year}-{n + 1:04d}"


def enrich(db: Session, rows: list[Contract], lang: str = "de") -> list[schemas.ContractListItem]:
    if not rows:
        return []
    ids = [c.id for c in rows]
    types = {t.id: t for t in db.scalars(select(ContractType).where(ContractType.id.in_({c.type_id for c in rows})))}
    depts = {
        d.id: d.name for d in db.scalars(select(Department).where(Department.id.in_({c.department_id for c in rows if c.department_id})))
    }
    users = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_({c.owner_id for c in rows if c.owner_id})))}
    cps = {
        x.id: x.name
        for x in db.scalars(select(Counterparty).where(Counterparty.id.in_({c.counterparty_id for c in rows if c.counterparty_id})))
    }
    deadlines = dict(
        db.execute(
            select(Deadline.contract_id, func.min(Deadline.send_by))
            .where(Deadline.contract_id.in_(ids), Deadline.status == "open")
            .group_by(Deadline.contract_id)
        ).all()
    )
    risks: dict[uuid.UUID, list[str]] = {}
    for cid, sev in db.execute(
        select(RiskFinding.contract_id, RiskFinding.severity).where(RiskFinding.contract_id.in_(ids), RiskFinding.status == "open")
    ):
        risks.setdefault(cid, []).append(sev)
    out = []
    for c in rows:
        item = schemas.ContractListItem.model_validate(c)
        t = types.get(c.type_id)
        item.type_name = (t.name_en if lang == "en" else t.name_de) if t else ""
        item.department_name = depts.get(c.department_id) if c.department_id else None
        item.owner_name = users.get(c.owner_id) if c.owner_id else None
        item.counterparty_name = cps.get(c.counterparty_id) if c.counterparty_id else None
        item.next_deadline = deadlines.get(c.id)
        r = risks.get(c.id, [])
        item.open_risks = len(r)
        item.max_risk = max(r, key=lambda s: SEV_ORDER.get(s, 0)) if r else None
        out.append(item)
    return out


def detail(db: Session, p: Principal, c: Contract, today: date) -> schemas.ContractDetail:
    base = enrich(db, [c], p.user.locale)[0]
    d = schemas.ContractDetail(
        **base.model_dump(),
        description=c.description,
        cost_center=c.cost_center,
        currency=c.currency,
        governing_law=c.governing_law,
        jurisdiction=c.jurisdiction,
        signed_on=c.signed_on,
        created_at=c.created_at,
        can_edit=can_edit(db, p, c) and not p.is_demo,
    )
    ctype = db.get(ContractType, c.type_id)
    d.type_requires_dpa = bool(ctype and ctype.requires_dpa)
    v = db.scalar(select(ContractVersion).where(ContractVersion.contract_id == c.id).order_by(ContractVersion.version_no.desc()).limit(1))
    if v:
        d.current_version = version_out(db, v)
        job = db.scalar(select(ExtractionJob).where(ExtractionJob.version_id == v.id).order_by(ExtractionJob.created_at.desc()).limit(1))
        d.job = schemas.JobOut.model_validate(job) if job else None
        d.fields_pending = (
            db.scalar(
                select(func.count())
                .select_from(ExtractedField)
                .where(ExtractedField.version_id == v.id, ExtractedField.status == "suggested")
            )
            or 0
        )
    ar = db.scalar(select(ApprovalRequest).where(ApprovalRequest.contract_id == c.id).order_by(ApprovalRequest.created_at.desc()).limit(1))
    if ar:
        steps = ar.steps or []
        cur = steps[ar.current_step - 1]["name"] if ar.status == "pending" and 0 < ar.current_step <= len(steps) else None
        d.approval = schemas.ApprovalSummary(
            id=ar.id,
            status=ar.status,
            workflow_name=ar.workflow_name,
            current_step=ar.current_step,
            step_count=len(steps),
            current_step_name=cur,
        )
    dl = db.scalar(
        select(Deadline).where(Deadline.contract_id == c.id).order_by((Deadline.status == "open").desc(), Deadline.due_on.desc()).limit(1)
    )
    if dl:
        d.deadline = schemas.DeadlineSummary(
            id=dl.id,
            kind=dl.kind,
            term_end=dl.term_end,
            due_on=dl.due_on,
            send_by=dl.send_by,
            status=dl.status,
            explanation=dl.explanation,
            days_left=(dl.send_by - today).days,
        )
    return d


def version_out(db: Session, v: ContractVersion) -> schemas.VersionOut:
    out = schemas.VersionOut.model_validate(v)
    f = db.get(ContractFile, v.file_id)
    if f:
        out.filename, out.size_bytes = f.filename, f.size_bytes
    if v.created_by:
        u = db.get(User, v.created_by)
        out.created_by_name = u.name if u else None
    return out
