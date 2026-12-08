import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import conflict, not_found
from app.domain.deadlines import Period
from app.domain.holidays import public_holidays
from app.models import Contract, Counterparty, Deadline, DeadlineDecision, Department, Template, Tenant, User
from app.modules.contracts.access import get_editable, get_visible, visible_ids_subquery

from .service import berlin_today, recompute

router = APIRouter(prefix="/api/v1", tags=["deadlines"])


class DeadlineOut(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    contract_title: str
    contract_reference: str
    counterparty_name: str | None
    department_name: str | None
    owner_name: str | None
    kind: str
    term_end: date
    due_on: date
    send_by: date
    status: str
    days_left: int
    explanation: str
    notice_period: str | None
    notice_label: str | None
    auto_renewal_months: int | None
    escalated: bool
    decision: str | None = None
    decided_by_name: str | None = None
    letter_document_id: uuid.UUID | None = None


def _outs(db: Session, rows: list[Deadline], today: date) -> list[DeadlineOut]:
    out = []
    for d in rows:
        c = db.get(Contract, d.contract_id)
        if c is None:
            continue
        cp = db.get(Counterparty, c.counterparty_id) if c.counterparty_id else None
        dept = db.get(Department, c.department_id) if c.department_id else None
        owner = db.get(User, c.owner_id) if c.owner_id else None
        dec = db.scalar(
            select(DeadlineDecision).where(DeadlineDecision.deadline_id == d.id).order_by(DeadlineDecision.created_at.desc()).limit(1)
        )
        dec_user = db.get(User, dec.decided_by) if dec and dec.decided_by else None
        out.append(
            DeadlineOut(
                id=d.id,
                contract_id=c.id,
                contract_title=c.title,
                contract_reference=c.reference,
                counterparty_name=cp.name if cp else None,
                department_name=dept.name if dept else None,
                owner_name=owner.name if owner else None,
                kind=d.kind,
                term_end=d.term_end,
                due_on=d.due_on,
                send_by=d.send_by,
                status=d.status,
                days_left=(d.send_by - today).days,
                explanation=d.explanation,
                notice_period=c.notice_period,
                notice_label=Period.parse(c.notice_period).describe() if c.notice_period else None,
                auto_renewal_months=c.auto_renewal_months,
                escalated=d.escalated_at is not None,
                decision=dec.decision if dec else None,
                decided_by_name=dec_user.name if dec_user else None,
                letter_document_id=dec.letter_document_id if dec else None,
            )
        )
    return out


@router.get("/deadlines", response_model=list[DeadlineOut])
def list_deadlines(
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    status: str = "open",
    mine: bool = False,
    department_id: uuid.UUID | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> list[DeadlineOut]:
    today = berlin_today()
    q = select(Deadline).where(Deadline.tenant_id == p.tenant_id, Deadline.contract_id.in_(visible_ids_subquery(p)))
    if status != "all":
        q = q.where(Deadline.status.in_(status.split(",")))
    if from_:
        q = q.where(Deadline.send_by >= from_)
    if to:
        q = q.where(Deadline.send_by <= to)
    if mine:
        q = q.where(Deadline.contract_id.in_(select(Contract.id).where(Contract.owner_id == p.id)))
    if department_id:
        q = q.where(Deadline.contract_id.in_(select(Contract.id).where(Contract.department_id == department_id)))
    return _outs(db, list(db.scalars(q.order_by(Deadline.send_by).limit(500))), today)


@router.get("/deadlines/holidays")
def holidays(
    year: int = Query(..., ge=2000, le=2100), p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[dict[str, str]]:
    t = db.get(Tenant, p.tenant_id)
    state = t.state_code if t else "BW"
    return [{"date": d.isoformat(), "name": n} for d, n in sorted(public_holidays(year, state).items())]


@router.get("/deadlines/export.ics")
def ical(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    """iCalendar feed of the open deadlines the user may see (RFC 5545, all-day events)."""
    today = berlin_today()
    rows = _outs(
        db,
        list(
            db.scalars(
                select(Deadline)
                .where(Deadline.tenant_id == p.tenant_id, Deadline.status == "open", Deadline.contract_id.in_(visible_ids_subquery(p)))
                .order_by(Deadline.send_by)
            )
        ),
        today,
    )

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//VertragsPilot//Fristen//DE",
        "CALSCALE:GREGORIAN",
        "X-WR-CALNAME:VertragsPilot Fristen",
    ]
    for d in rows:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{d.id}@vertragspilot",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{d.send_by:%Y%m%d}",
            f"DTEND;VALUE=DATE:{d.send_by + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{esc(('Kündigung versenden: ' if d.kind == 'notice' else 'Vertragsende: ') + d.contract_title)}",
            f"DESCRIPTION:{esc(d.explanation)}",
            "BEGIN:VALARM",
            "TRIGGER:-P7D",
            "ACTION:DISPLAY",
            "DESCRIPTION:Vertragsfrist",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return Response(
        "\r\n".join(lines) + "\r\n",
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vertragsfristen.ics"'},
    )


@router.get("/deadlines/{deadline_id}", response_model=DeadlineOut)
def get_deadline(deadline_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> DeadlineOut:
    d = db.get(Deadline, deadline_id)
    if d is None or d.tenant_id != p.tenant_id:
        raise not_found("Frist")
    get_visible(db, p, d.contract_id)
    return _outs(db, [d], berlin_today())[0]


@router.get("/contracts/{contract_id}/deadlines", response_model=list[DeadlineOut])
def contract_deadlines(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[DeadlineOut]:
    get_visible(db, p, contract_id)
    return _outs(
        db, list(db.scalars(select(Deadline).where(Deadline.contract_id == contract_id).order_by(Deadline.due_on.desc()))), berlin_today()
    )


class DecisionIn(BaseModel):
    decision: Literal["terminate", "renew"]
    comment: str = Field("", max_length=2000)
    generate_letter: bool = True


@router.post("/deadlines/{deadline_id}/decision", response_model=DeadlineOut)
def decide(
    deadline_id: uuid.UUID, body: DecisionIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> DeadlineOut:
    from app.modules.templates.router import generate_document

    d = db.get(Deadline, deadline_id)
    if d is None or d.tenant_id != p.tenant_id:
        raise not_found("Frist")
    c = get_editable(db, p, d.contract_id)
    if d.status != "open":
        raise conflict("already_decided", "Zu dieser Frist gibt es bereits eine Entscheidung.")
    today = berlin_today()
    letter_id = None
    if body.decision == "terminate":
        if d.due_on < today:
            raise conflict("deadline_passed", "Die Kündigungsfrist ist abgelaufen. Eine fristgerechte Kündigung ist nicht mehr möglich.")
        c.status = "notice_given"
        d.status = "decided"
        t = db.scalar(select(Template).where(Template.tenant_id == p.tenant_id, Template.key == "kuendigung", Template.is_active.is_(True)))
        if body.generate_letter and t is not None:
            cp = db.get(Counterparty, c.counterparty_id) if c.counterparty_id else None
            tenant = db.get(Tenant, p.tenant_id)
            values = {
                "empfaenger": cp.name if cp else "Vertragspartner",
                "empfaenger_adresse": f"{cp.street}, {cp.postal_code} {cp.city}".strip(", ") if cp else "",
                "absender": tenant.name if tenant else "",
                "vertrag": f"{c.title} ({c.reference})",
                "vertragsende": d.term_end.isoformat(),
                "datum": today.isoformat(),
                "unterzeichner": p.user.name,
            }
            doc = generate_document(db, p, t, values, f"Kündigung {c.title}", c.id)
            letter_id = doc.id
    else:
        d.status = "decided"
    db.add(DeadlineDecision(deadline_id=d.id, decision=body.decision, comment=body.comment, decided_by=p.id, letter_document_id=letter_id))
    db.flush()
    if body.decision == "renew":
        recompute(db, c, d.term_end + timedelta(days=1) if c.auto_renewal_months else today)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action=f"deadline.{body.decision}",
        entity="contract",
        entity_id=c.id,
        data={"term_end": d.term_end.isoformat(), "comment": body.comment[:200]},
        request=request,
    )
    db.commit()
    return _outs(db, [d], today)[0]
