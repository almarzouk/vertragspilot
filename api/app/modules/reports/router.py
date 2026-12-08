import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.ai.budget import spent_cents_since
from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import ANY_USER, REPORTS, Principal
from app.models import (
    AiUsage,
    ApprovalRequest,
    Contract,
    ContractType,
    Counterparty,
    Deadline,
    Department,
    ExtractedField,
    FieldConfirmation,
    Obligation,
    ObligationTask,
    RiskFinding,
    TenantSettings,
)
from app.modules.approvals.router import can_act
from app.modules.contracts.access import visible_filter, visible_ids_subquery
from app.modules.contracts.schemas import ContractListItem
from app.modules.contracts.service import enrich
from app.modules.deadlines.router import DeadlineOut, _outs
from app.modules.deadlines.service import berlin_today

router = APIRouter(prefix="/api/v1", tags=["reports"])

YEARLY = case((Contract.value_period == "month", Contract.value_cents * 12), else_=Contract.value_cents)


class Bucket(BaseModel):
    key: str
    label: str
    count: int
    value_cents: int


class Dashboard(BaseModel):
    active_contracts: int
    total_contracts: int
    yearly_value_cents: int
    deadlines_30: int
    deadlines_90: int
    escalated: int
    open_high_risks: int
    open_risks: int
    my_approvals: int
    my_reviews: int
    obligations_due_30: int
    upcoming: list[DeadlineOut]
    by_type: list[Bucket]
    by_status: list[Bucket]


@router.get("/reports/dashboard", response_model=Dashboard)
def dashboard(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Dashboard:
    today = berlin_today()
    vis = visible_filter(p)
    vis_ids = visible_ids_subquery(p)
    count = lambda q: db.scalar(select(func.count()).select_from(q.subquery())) or 0  # noqa: E731
    open_dl = select(Deadline).where(Deadline.status == "open", Deadline.contract_id.in_(vis_ids))
    upcoming = list(db.scalars(open_dl.order_by(Deadline.send_by).limit(6)))
    approvals = 0
    for req in db.scalars(select(ApprovalRequest).where(ApprovalRequest.tenant_id == p.tenant_id, ApprovalRequest.status == "pending")):
        c = db.get(Contract, req.contract_id)
        if c and can_act(db, p.user, req, c)[0]:
            approvals += 1
    types = {
        t.id: (t.name_en if p.user.locale == "en" else t.name_de)
        for t in db.scalars(select(ContractType).where(ContractType.tenant_id == p.tenant_id))
    }
    by_type = [
        Bucket(key=str(r[0]), label=types.get(r[0], "?"), count=r[1], value_cents=int(r[2] or 0))
        for r in db.execute(
            select(Contract.type_id, func.count(), func.sum(YEARLY)).where(vis, Contract.status == "active").group_by(Contract.type_id)
        )
    ]
    by_status = [
        Bucket(key=r[0], label=r[0], count=r[1], value_cents=int(r[2] or 0))
        for r in db.execute(select(Contract.status, func.count(), func.sum(YEARLY)).where(vis).group_by(Contract.status))
    ]
    return Dashboard(
        active_contracts=count(select(Contract.id).where(vis, Contract.status == "active")),
        total_contracts=count(select(Contract.id).where(vis)),
        yearly_value_cents=int(db.scalar(select(func.coalesce(func.sum(YEARLY), 0)).where(vis, Contract.status == "active")) or 0),
        deadlines_30=count(open_dl.where(Deadline.send_by <= today + timedelta(days=30))),
        deadlines_90=count(open_dl.where(Deadline.send_by <= today + timedelta(days=90))),
        escalated=count(open_dl.where(Deadline.escalated_at.is_not(None))),
        open_high_risks=count(
            select(RiskFinding.id).where(RiskFinding.contract_id.in_(vis_ids), RiskFinding.status == "open", RiskFinding.severity == "high")
        ),
        open_risks=count(select(RiskFinding.id).where(RiskFinding.contract_id.in_(vis_ids), RiskFinding.status == "open")),
        my_approvals=approvals,
        my_reviews=count(select(Contract.id).where(vis, Contract.owner_id == p.id, Contract.status.in_(("draft", "in_review")))),
        obligations_due_30=count(
            select(ObligationTask.id)
            .join(Obligation, Obligation.id == ObligationTask.obligation_id)
            .where(
                Obligation.contract_id.in_(vis_ids), ObligationTask.status == "open", ObligationTask.due_on <= today + timedelta(days=30)
            )
        ),
        upcoming=_outs(db, upcoming, today),
        by_type=sorted(by_type, key=lambda b: -b.value_cents),
        by_status=by_status,
    )


@router.get("/reports/expiring", response_model=list[ContractListItem])
def expiring(days: int = Query(90, ge=1, le=730), p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[ContractListItem]:
    limit = berlin_today() + timedelta(days=days)
    ids = select(Deadline.contract_id).where(Deadline.status == "open", Deadline.send_by <= limit)
    rows = db.scalars(select(Contract).where(visible_filter(p), Contract.id.in_(ids)))
    return sorted(enrich(db, list(rows), p.user.locale), key=lambda c: c.next_deadline or date.max)


@router.get("/reports/value-by-department", response_model=list[Bucket])
def by_department(p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[Bucket]:
    names = {d.id: d.name for d in db.scalars(select(Department).where(Department.tenant_id == p.tenant_id))}
    rows = db.execute(
        select(Contract.department_id, func.count(), func.sum(YEARLY))
        .where(visible_filter(p), Contract.status == "active")
        .group_by(Contract.department_id)
    )
    return sorted(
        [Bucket(key=str(r[0]), label=names.get(r[0], "Ohne Abteilung"), count=r[1], value_cents=int(r[2] or 0)) for r in rows],
        key=lambda b: -b.value_cents,
    )


@router.get("/reports/value-by-counterparty", response_model=list[Bucket])
def by_counterparty(limit: int = Query(15, ge=1, le=100), p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[Bucket]:
    rows = db.execute(
        select(Counterparty.id, Counterparty.name, func.count(Contract.id), func.sum(YEARLY))
        .join(Contract, Contract.counterparty_id == Counterparty.id)
        .where(visible_filter(p), Contract.status == "active")
        .group_by(Counterparty.id, Counterparty.name)
        .order_by(func.sum(YEARLY).desc().nulls_last())
        .limit(limit)
    )
    return [Bucket(key=str(r[0]), label=r[1], count=r[2], value_cents=int(r[3] or 0)) for r in rows]


class RenewalRow(BaseModel):
    contract: ContractListItem
    renewal_months: int
    term_end: date | None
    send_by: date | None
    status: str


@router.get("/reports/renewals", response_model=list[RenewalRow])
def renewals(p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[RenewalRow]:
    rows = list(db.scalars(select(Contract).where(visible_filter(p), Contract.status == "active", Contract.auto_renewal_months > 0)))
    items = {c.id: c for c in enrich(db, rows, p.user.locale)}
    out = []
    for c in rows:
        d = db.scalar(
            select(Deadline)
            .where(Deadline.contract_id == c.id)
            .order_by((Deadline.status == "open").desc(), Deadline.due_on.desc())
            .limit(1)
        )
        out.append(
            RenewalRow(
                contract=items[c.id],
                renewal_months=c.auto_renewal_months or 0,
                term_end=d.term_end if d else None,
                send_by=d.send_by if d else None,
                status=d.status if d else "none",
            )
        )
    return sorted(out, key=lambda r: r.send_by or date.max)


class AccuracyRow(BaseModel):
    key: str
    total: int
    confirmed: int
    corrected: int
    rejected: int
    accuracy: float | None


@router.get("/reports/extraction-accuracy", response_model=list[AccuracyRow])
def accuracy(p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[AccuracyRow]:
    """Measured, not claimed: share of suggestions a person accepted unchanged."""
    rows = db.execute(
        select(ExtractedField.key, FieldConfirmation.action, func.count())
        .join(FieldConfirmation, FieldConfirmation.field_id == ExtractedField.id)
        .join(Contract, Contract.id == ExtractedField.contract_id)
        .where(Contract.tenant_id == p.tenant_id)
        .group_by(ExtractedField.key, FieldConfirmation.action)
    )
    agg: dict[str, dict[str, int]] = {}
    for key, action, n in rows:
        agg.setdefault(key, {})[action] = n
    out = []
    for key, a in sorted(agg.items()):
        conf, corr, rej = a.get("confirmed", 0), a.get("corrected", 0), a.get("rejected", 0)
        out.append(
            AccuracyRow(
                key=key,
                total=conf + corr + rej,
                confirmed=conf,
                corrected=corr,
                rejected=rej,
                accuracy=round(conf / (conf + corr), 3) if conf + corr else None,
            )
        )
    return out


class UsageDay(BaseModel):
    day: date
    purpose: str
    calls: int
    cost_cents: float


class UsageOut(BaseModel):
    provider: str
    daily_budget_cents: int
    monthly_budget_cents: int
    spent_today_cents: float
    spent_month_cents: float
    days: list[UsageDay]


@router.get("/reports/ai-usage", response_model=UsageOut)
def ai_usage(p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> UsageOut:
    s = get_settings()
    ts = db.get(TenantSettings, p.tenant_id)
    now = datetime.now(UTC)
    day = func.date_trunc("day", AiUsage.created_at)
    rows = db.execute(
        select(day, AiUsage.purpose, func.count(), func.sum(AiUsage.cost_microcents))
        .where(AiUsage.tenant_id == p.tenant_id, AiUsage.created_at >= now - timedelta(days=30))
        .group_by(day, AiUsage.purpose)
        .order_by(day.desc())
    )
    return UsageOut(
        provider=s.effective_llm_provider,
        daily_budget_cents=s.llm_daily_budget_cents,
        monthly_budget_cents=ts.ai_monthly_budget_cents if ts else 0,
        spent_today_cents=round(spent_cents_since(db, now - timedelta(days=1), p.tenant_id), 4),
        spent_month_cents=round(spent_cents_since(db, now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), p.tenant_id), 4),
        days=[UsageDay(day=r[0].date(), purpose=r[1], calls=r[2], cost_cents=round((r[3] or 0) / 1e6, 4)) for r in rows],
    )


class RetentionRow(BaseModel):
    contract_id: uuid.UUID
    reference: str
    title: str
    type_name: str
    end_date: date
    retention_years: int
    delete_after: date


@router.get("/reports/retention", response_model=list[RetentionRow])
def retention(p: Principal = Depends(REPORTS), db: Session = Depends(get_db)) -> list[RetentionRow]:
    """Ended contracts whose statutory retention period (§ 257 HGB, § 147 AO) has passed: deletion proposals."""
    today = berlin_today()
    out = []
    for c, t in db.execute(
        select(Contract, ContractType)
        .join(ContractType, ContractType.id == Contract.type_id)
        .where(visible_filter(p), Contract.status == "ended", Contract.end_date.is_not(None))
    ):
        end = c.end_date
        if end is None:
            continue
        delete_after = date(end.year + t.retention_years + 1, 1, 1)  # retention runs from the end of the calendar year
        if delete_after <= today + timedelta(days=365):
            out.append(
                RetentionRow(
                    contract_id=c.id,
                    reference=c.reference,
                    title=c.title,
                    type_name=t.name_de,
                    end_date=end,
                    retention_years=t.retention_years,
                    delete_after=delete_after,
                )
            )
    return sorted(out, key=lambda r: r.delete_after)
