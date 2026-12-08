import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.deadlines import Period


class ContractIn(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    type_id: uuid.UUID
    department_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    counterparty_id: uuid.UUID | None = None
    description: str = Field("", max_length=5000)
    cost_center: str = Field("", max_length=20)
    value_cents: int | None = Field(None, ge=0, le=10**13)
    value_period: str = Field("year", pattern="^(year|month|total)$")


class ContractPatch(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=250)
    type_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    counterparty_id: uuid.UUID | None = None
    description: str | None = Field(None, max_length=5000)
    cost_center: str | None = Field(None, max_length=20)
    value_cents: int | None = Field(None, ge=0, le=10**13)
    value_period: str | None = Field(None, pattern="^(year|month|total)$")
    start_date: date | None = None
    end_date: date | None = None
    notice_period: str | None = None
    auto_renewal_months: int | None = Field(None, ge=0, le=120)
    governing_law: str | None = Field(None, max_length=40)
    jurisdiction: str | None = Field(None, max_length=100)
    signed_on: date | None = None

    @field_validator("notice_period")
    @classmethod
    def _period(cls, v: str | None) -> str | None:
        if v:
            Period.parse(v)
            return v.upper()
        return v


class ContractListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    reference: str
    title: str
    status: str
    type_id: uuid.UUID
    type_name: str = ""
    department_id: uuid.UUID | None
    department_name: str | None = None
    owner_id: uuid.UUID | None
    owner_name: str | None = None
    counterparty_id: uuid.UUID | None
    counterparty_name: str | None = None
    value_cents: int | None
    value_period: str
    start_date: date | None
    end_date: date | None
    notice_period: str | None
    auto_renewal_months: int | None
    next_deadline: date | None = None
    open_risks: int = 0
    max_risk: str | None = None
    updated_at: datetime


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    version_no: int
    note: str
    page_count: int
    text_quality: str
    created_at: datetime
    file_id: uuid.UUID
    filename: str = ""
    size_bytes: int = 0
    created_by_name: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    status: str
    stage: str
    error: str
    provider: str
    created_at: datetime
    finished_at: datetime | None


class ApprovalSummary(BaseModel):
    id: uuid.UUID
    status: str
    workflow_name: str
    current_step: int
    step_count: int
    current_step_name: str | None


class DeadlineSummary(BaseModel):
    id: uuid.UUID
    kind: str
    term_end: date
    due_on: date
    send_by: date
    status: str
    explanation: str
    days_left: int


class ContractDetail(ContractListItem):
    description: str
    cost_center: str
    currency: str
    governing_law: str | None
    jurisdiction: str | None
    signed_on: date | None
    created_at: datetime
    can_edit: bool = False
    current_version: VersionOut | None = None
    job: JobOut | None = None
    fields_pending: int = 0
    approval: ApprovalSummary | None = None
    deadline: DeadlineSummary | None = None
    type_requires_dpa: bool = False


class AmendmentIn(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    effective_on: date | None = None
    summary: str = Field("", max_length=5000)


class AmendmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    effective_on: date | None
    summary: str
    file_id: uuid.UUID | None
    created_at: datetime


class PermissionIn(BaseModel):
    user_id: uuid.UUID
    can_edit: bool = False


class PermissionOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    can_edit: bool
    created_at: datetime


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class CommentOut(BaseModel):
    id: uuid.UUID
    body: str
    author_name: str
    external: bool
    created_at: datetime


class ShareLinkIn(BaseModel):
    label: str = Field("", max_length=150)
    valid_days: int = Field(14, ge=1, le=60)


class ShareLinkOut(BaseModel):
    id: uuid.UUID
    label: str
    expires_at: datetime
    revoked_at: datetime | None
    view_count: int
    created_at: datetime
    url: str | None = None  # only right after creation; we store only the hash


class TimelineItem(BaseModel):
    at: datetime
    action: str
    actor_name: str | None
    data: dict[str, object]
