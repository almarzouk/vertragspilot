"""Review screen: the document on one side, suggested fields with citations on the other. Nothing is saved
to the contract until a person confirms or corrects it; every decision is kept in an append-only log."""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import AppError, conflict, not_found
from app.domain.deadlines import Period
from app.models import (
    Contract,
    ContractVersion,
    Counterparty,
    DocumentPage,
    ExtractedField,
    ExtractionJob,
    FieldCitation,
    FieldConfirmation,
    User,
)
from app.modules.contracts.access import get_editable, get_visible
from app.modules.deadlines.service import recompute

from .pipeline import enqueue, pages_of, run_risks

router = APIRouter(prefix="/api/v1", tags=["extraction"])


class CitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    page_no: int
    quote: str
    start_offset: int


class FieldOut(BaseModel):
    id: uuid.UUID
    key: str
    suggested_value: str | None
    confidence: float
    status: str
    confirmed_value: str | None
    citations: list[CitationOut]


class PageOut(BaseModel):
    page_no: int
    text: str


class JobState(BaseModel):
    id: uuid.UUID
    status: str
    stage: str
    error: str
    provider: str
    created_at: datetime


class ExtractionOut(BaseModel):
    contract_id: uuid.UUID
    version_id: uuid.UUID | None
    version_no: int | None
    text_quality: str | None
    job: JobState | None
    pages: list[PageOut]
    fields: list[FieldOut]
    pending: int
    can_edit: bool


def _latest_version(db: Session, contract_id: uuid.UUID) -> ContractVersion | None:
    return db.scalar(
        select(ContractVersion).where(ContractVersion.contract_id == contract_id).order_by(ContractVersion.version_no.desc()).limit(1)
    )


def _field_out(db: Session, f: ExtractedField) -> FieldOut:
    cits = db.scalars(select(FieldCitation).where(FieldCitation.field_id == f.id))
    return FieldOut(
        id=f.id,
        key=f.key,
        suggested_value=f.suggested_value,
        confidence=f.confidence,
        status=f.status,
        confirmed_value=f.confirmed_value,
        citations=[CitationOut.model_validate(c) for c in cits],
    )


ORDER = ["counterparty", "start_date", "end_date", "notice_period", "auto_renewal", "contract_value", "governing_law", "jurisdiction"]


@router.get("/contracts/{contract_id}/extraction", response_model=ExtractionOut)
def get_extraction(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> ExtractionOut:
    from app.modules.contracts.access import can_edit

    c = get_visible(db, p, contract_id)
    v = _latest_version(db, c.id)
    if v is None:
        return ExtractionOut(
            contract_id=c.id,
            version_id=None,
            version_no=None,
            text_quality=None,
            job=None,
            pages=[],
            fields=[],
            pending=0,
            can_edit=can_edit(db, p, c) and not p.is_demo,
        )
    job = db.scalar(select(ExtractionJob).where(ExtractionJob.version_id == v.id).order_by(ExtractionJob.created_at.desc()).limit(1))
    pages = db.scalars(select(DocumentPage).where(DocumentPage.version_id == v.id).order_by(DocumentPage.page_no))
    fields = sorted(
        db.scalars(select(ExtractedField).where(ExtractedField.version_id == v.id)),
        key=lambda f: ORDER.index(f.key) if f.key in ORDER else 99,
    )
    return ExtractionOut(
        contract_id=c.id,
        version_id=v.id,
        version_no=v.version_no,
        text_quality=v.text_quality,
        job=JobState(id=job.id, status=job.status, stage=job.stage, error=job.error, provider=job.provider, created_at=job.created_at)
        if job
        else None,
        pages=[PageOut(page_no=pg.page_no, text=pg.text) for pg in pages],
        fields=[_field_out(db, f) for f in fields],
        pending=sum(1 for f in fields if f.status in ("suggested", "missing")),
        can_edit=can_edit(db, p, c) and not p.is_demo,
    )


def normalise(key: str, value: str) -> str:
    """Same validation for model output and manual input."""
    v = value.strip()
    try:
        if key in ("start_date", "end_date"):
            return date.fromisoformat(v).isoformat()
        if key == "notice_period":
            return str(Period.parse(v))
        if key == "auto_renewal":
            n = int(v)
            if not 0 <= n <= 120:
                raise ValueError
            return str(n)
        if key == "contract_value":
            cents, _, period = v.partition("|")
            if int(cents) < 0 or period not in ("year", "month", "total"):
                raise ValueError
            return f"{int(cents)}|{period}"
    except ValueError as e:
        raise AppError(422, "invalid_value", f"Ungültiger Wert für {key}.") from e
    if not v or len(v) > 200:
        raise AppError(422, "invalid_value", f"Ungültiger Wert für {key}.")
    return v


def apply_to_contract(db: Session, c: Contract, key: str, value: str | None) -> None:
    if value is None:
        return
    if key == "start_date":
        c.start_date = date.fromisoformat(value)
    elif key == "end_date":
        c.end_date = date.fromisoformat(value)
    elif key == "notice_period":
        c.notice_period = value
    elif key == "auto_renewal":
        c.auto_renewal_months = int(value)
    elif key == "contract_value":
        cents, _, period = value.partition("|")
        c.value_cents, c.value_period = int(cents), period
    elif key == "governing_law":
        c.governing_law = value
    elif key == "jurisdiction":
        c.jurisdiction = value
    elif key == "counterparty":
        cp = db.scalar(select(Counterparty).where(Counterparty.tenant_id == c.tenant_id, func.lower(Counterparty.name) == value.lower()))
        if cp is None:
            cp = Counterparty(tenant_id=c.tenant_id, name=value)
            db.add(cp)
            db.flush()
        c.counterparty_id = cp.id


class ConfirmIn(BaseModel):
    value: str | None = Field(None, max_length=200)  # omitted = accept the suggestion as it is


def _get_field(db: Session, p: Principal, field_id: uuid.UUID) -> tuple[ExtractedField, Contract]:
    f = db.get(ExtractedField, field_id)
    if f is None:
        raise not_found("Feld")
    c = get_editable(db, p, f.contract_id)
    latest = _latest_version(db, c.id)
    if latest is None or latest.id != f.version_id:
        raise conflict("stale_version", "Dieses Feld gehört zu einer älteren Fassung.")
    if c.status == "in_approval":
        raise conflict("in_approval", "Während der Freigabe können Felder nicht geändert werden.")
    return f, c


@router.post("/fields/{field_id}/confirm", response_model=FieldOut)
def confirm_field(
    field_id: uuid.UUID, body: ConfirmIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> FieldOut:
    f, c = _get_field(db, p, field_id)
    if body.value is None:
        if f.suggested_value is None:
            raise AppError(422, "value_required", "Für dieses Feld gibt es keinen Vorschlag. Bitte einen Wert eingeben.")
        value, action = normalise(f.key, f.suggested_value), "confirmed"
    else:
        value = normalise(f.key, body.value)
        action = "confirmed" if f.suggested_value is not None and value == normalise(f.key, f.suggested_value) else "corrected"
    f.status, f.confirmed_value = action, value
    db.add(FieldConfirmation(field_id=f.id, user_id=p.id, action=action, suggested_value=f.suggested_value, confirmed_value=value))
    apply_to_contract(db, c, f.key, value)
    if c.start_date and c.end_date and c.end_date < c.start_date:
        raise AppError(422, "end_before_start", "Das Vertragsende liegt vor dem Beginn.")
    db.flush()
    run_risks(db, c, db.get(ContractVersion, f.version_id), pages_of(db, f.version_id))  # type: ignore[arg-type]
    recompute(db, c)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action=f"field.{action}",
        entity="contract",
        entity_id=c.id,
        data={"field": f.key, "suggested": f.suggested_value, "value": value},
        request=request,
    )
    db.commit()
    return _field_out(db, f)


@router.post("/fields/{field_id}/reject", response_model=FieldOut)
def reject_field(field_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> FieldOut:
    """The clause does not exist in this contract (e.g. no automatic renewal)."""
    f, c = _get_field(db, p, field_id)
    f.status, f.confirmed_value = "rejected", None
    db.add(FieldConfirmation(field_id=f.id, user_id=p.id, action="rejected", suggested_value=f.suggested_value, confirmed_value=None))
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="field.rejected",
        entity="contract",
        entity_id=c.id,
        data={"field": f.key},
        request=request,
    )
    db.commit()
    return _field_out(db, f)


@router.post("/contracts/{contract_id}/extraction/confirm-all", response_model=ExtractionOut)
def confirm_all(contract_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> ExtractionOut:
    c = get_editable(db, p, contract_id)
    v = _latest_version(db, c.id)
    if v is None:
        raise not_found("Fassung")
    n = 0
    for f in db.scalars(select(ExtractedField).where(ExtractedField.version_id == v.id, ExtractedField.status == "suggested")):
        value = normalise(f.key, f.suggested_value or "")
        f.status, f.confirmed_value = "confirmed", value
        db.add(FieldConfirmation(field_id=f.id, user_id=p.id, action="confirmed", suggested_value=f.suggested_value, confirmed_value=value))
        apply_to_contract(db, c, f.key, value)
        n += 1
    db.flush()
    run_risks(db, c, v, pages_of(db, v.id))
    recompute(db, c)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="field.confirmed_all",
        entity="contract",
        entity_id=c.id,
        data={"count": n},
        request=request,
    )
    db.commit()
    return get_extraction(contract_id, p, db)


@router.post("/contracts/{contract_id}/extraction/rerun", response_model=JobState, status_code=202)
def rerun(contract_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> JobState:
    c = get_editable(db, p, contract_id)
    v = _latest_version(db, c.id)
    if v is None:
        raise not_found("Fassung")
    if db.scalar(select(ExtractionJob.id).where(ExtractionJob.version_id == v.id, ExtractionJob.status.in_(("queued", "running")))):
        raise conflict("job_running", "Die Analyse läuft bereits.")
    job = enqueue(db, c, v)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="extraction.rerun", entity="contract", entity_id=c.id, request=request)
    db.commit()
    return JobState(id=job.id, status=job.status, stage=job.stage, error=job.error, provider=job.provider, created_at=job.created_at)


class ConfirmationOut(BaseModel):
    action: str
    suggested_value: str | None
    confirmed_value: str | None
    user_name: str | None
    created_at: datetime


@router.get("/fields/{field_id}/history", response_model=list[ConfirmationOut])
def field_history(field_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[ConfirmationOut]:
    f = db.get(ExtractedField, field_id)
    if f is None:
        raise not_found("Feld")
    get_visible(db, p, f.contract_id)
    rows = db.execute(
        select(FieldConfirmation, User.name)
        .outerjoin(User, User.id == FieldConfirmation.user_id)
        .where(FieldConfirmation.field_id == f.id)
        .order_by(FieldConfirmation.created_at)
    )
    return [
        ConfirmationOut(
            action=fc.action, suggested_value=fc.suggested_value, confirmed_value=fc.confirmed_value, user_name=n, created_at=fc.created_at
        )
        for fc, n in rows
    ]
