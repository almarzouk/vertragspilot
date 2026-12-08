import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.domain.deadlines import add_months, compute_notice_deadline, reminder_due
from app.domain.holidays import previous_business_day
from app.models import Contract, Deadline, HolidayCalendar, Notification, Reminder, Tenant, TenantSettings, User, now

ACTIVE = {"active"}


def berlin_today() -> date:
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Europe/Berlin")).date()


def company_days(db: Session, state: str) -> frozenset[date]:
    """Extra company holidays stored for the state (the legal ones come from the rules)."""
    rows = db.scalars(select(HolidayCalendar.day).where(HolidayCalendar.state_code == f"{state}-X"))
    return frozenset(rows)


def recompute(db: Session, c: Contract, today: date | None = None) -> Deadline | None:
    """Rebuild the open deadline of a contract from its *confirmed* fields. Decided deadlines stay as history."""
    today = today or berlin_today()
    db.execute(delete(Deadline).where(Deadline.contract_id == c.id, Deadline.status == "open"))
    if c.status not in ACTIVE or not c.end_date:
        return None
    tenant = db.get(Tenant, c.tenant_id)
    state = tenant.state_code if tenant else "BW"
    if c.notice_period:
        nd = compute_notice_deadline(
            start=c.start_date,
            end=c.end_date,
            notice=c.notice_period,
            renewal_months=c.auto_renewal_months,
            today=today,
            state=state,
            extra_holidays=company_days(db, state),
        )
        if not c.auto_renewal_months and nd.due_on < today:
            return None
        # Already decided for this term? then nothing open.
        if db.scalar(select(Deadline.id).where(Deadline.contract_id == c.id, Deadline.term_end == nd.term_end, Deadline.status != "open")):
            return None
        d = Deadline(
            tenant_id=c.tenant_id,
            contract_id=c.id,
            kind="notice",
            term_end=nd.term_end,
            due_on=nd.due_on,
            send_by=nd.send_by,
            explanation=nd.explanation,
        )
    else:
        if c.end_date < today:
            return None
        d = Deadline(
            tenant_id=c.tenant_id,
            contract_id=c.id,
            kind="term_end",
            term_end=c.end_date,
            due_on=c.end_date,
            send_by=previous_business_day(c.end_date, state),
            explanation=f"Vertrag endet am {c.end_date:%d.%m.%Y}. Keine Kündigungsfrist bestätigt.",
        )
    db.add(d)
    return d


def next_term_after(c: Contract, d: Deadline) -> date | None:
    if not c.auto_renewal_months:
        return None
    return add_months(d.term_end, c.auto_renewal_months)


def run_daily(db: Session, today: date | None = None) -> dict[str, int]:
    """Reminders in stages, escalation when no decision, roll-over of missed deadlines."""
    today = today or berlin_today()
    stats = {"reminders": 0, "escalations": 0, "rolled": 0, "missed": 0}
    deadlines = db.scalars(select(Deadline).where(Deadline.status == "open")).all()
    settings_by_tenant: dict[uuid.UUID, TenantSettings | None] = {}
    for d in deadlines:
        c = db.get(Contract, d.contract_id)
        if c is None:
            continue
        ts = settings_by_tenant.setdefault(d.tenant_id, db.get(TenantSettings, d.tenant_id))
        stages = list(ts.reminder_days) if ts else [90, 30, 14, 7]
        esc_days = ts.escalation_days if ts else 7
        if d.due_on < today:
            if c.auto_renewal_months:
                d.status = "renewed"
                stats["rolled"] += 1
                recompute(db, c, today)
            else:
                d.status = "missed"
                stats["missed"] += 1
            continue
        if c.owner_id:
            for stage in reminder_due(d.send_by, stages, today):
                exists = db.scalar(
                    select(Reminder.id).where(Reminder.deadline_id == d.id, Reminder.days_before == stage, Reminder.user_id == c.owner_id)
                )
                if exists:
                    continue
                db.add(Reminder(deadline_id=d.id, user_id=c.owner_id, days_before=stage, sent_at=now()))
                db.add(
                    Notification(
                        tenant_id=d.tenant_id,
                        user_id=c.owner_id,
                        kind="deadline_reminder",
                        title=f"Kündigungsfrist in {(d.send_by - today).days} Tagen: {c.title}",
                        body=d.explanation,
                        link=f"/app/vertraege/{c.id}?tab=fristen",
                    )
                )
                stats["reminders"] += 1
                break  # one notification per day is enough; older stages are marked when they come due
        if d.escalated_at is None and (d.send_by - today).days <= esc_days:
            recipients = db.scalars(
                select(User).where(
                    User.tenant_id == d.tenant_id, User.role.in_(("management", "legal")), User.is_active.is_(True), User.is_demo.is_(False)
                )
            ).all()
            for u in recipients[:10]:
                db.add(Reminder(deadline_id=d.id, user_id=u.id, days_before=-1, sent_at=now(), channel="escalation"))
                db.add(
                    Notification(
                        tenant_id=d.tenant_id,
                        user_id=u.id,
                        kind="deadline_escalation",
                        title=f"Eskalation: keine Entscheidung zu {c.title}",
                        body=f"Versand bis {d.send_by:%d.%m.%Y}. {d.explanation}",
                        link=f"/app/vertraege/{c.id}?tab=fristen",
                    )
                )
            d.escalated_at = now()
            stats["escalations"] += 1
    return stats


def days_left(d: Deadline, today: date | None = None) -> int:
    return ((d.send_by) - (today or berlin_today())).days


__all__ = ["berlin_today", "days_left", "next_term_after", "recompute", "run_daily", "timedelta"]
