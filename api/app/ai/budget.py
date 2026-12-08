"""Spending caps: a hard global cap per day (protects the owner's API key) and a monthly cap per tenant."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AiUsage, TenantSettings


def spent_cents_since(db: Session, since: datetime, tenant_id: uuid.UUID | None = None) -> float:
    q = select(func.coalesce(func.sum(AiUsage.cost_microcents), 0)).where(AiUsage.created_at >= since)
    if tenant_id:
        q = q.where(AiUsage.tenant_id == tenant_id)
    return float(db.scalar(q) or 0) / 1_000_000


def real_provider_allowed(db: Session, tenant_id: uuid.UUID) -> tuple[bool, str]:
    s = get_settings()
    if s.effective_llm_provider != "openai":
        return False, "kein Anbieter konfiguriert"
    ts = db.get(TenantSettings, tenant_id)
    if ts and not ts.ai_enabled:
        return False, "KI für diesen Mandanten deaktiviert"
    now = datetime.now(UTC)
    if spent_cents_since(db, now - timedelta(days=1)) >= s.llm_daily_budget_cents:
        return False, "Tagesbudget erreicht"
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if ts and spent_cents_since(db, month_start, tenant_id) >= ts.ai_monthly_budget_cents:
        return False, "Monatsbudget des Mandanten erreicht"
    return True, ""
