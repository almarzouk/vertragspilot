import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import conflict, forbidden, not_found
from app.core.pagination import Page, PageParams
from app.domain.permissions import MANAGE_COUNTERPARTIES
from app.models import Contract, Counterparty, CounterpartyContact
from app.modules.contracts.access import visible_filter
from app.modules.contracts.schemas import ContractListItem
from app.modules.contracts.service import enrich

router = APIRouter(prefix="/api/v1", tags=["counterparties"])


class CounterpartyIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    kind: str = Field("supplier", pattern="^(supplier|customer|landlord|partner)$")
    street: str = Field("", max_length=200)
    postal_code: str = Field("", max_length=10)
    city: str = Field("", max_length=100)
    country: str = Field("DE", pattern="^[A-Z]{2}$")
    vat_id: str = Field("", max_length=20)
    notes: str = Field("", max_length=5000)


class ContactIO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=150)
    role: str = Field("", max_length=100)
    email: EmailStr | None = None
    phone: str = Field("", max_length=40)


class CounterpartyOut(CounterpartyIn):
    id: uuid.UUID
    created_at: datetime
    contract_count: int = 0
    total_value_cents: int = 0


class CounterpartyDetail(CounterpartyOut):
    contacts: list[ContactIO] = []
    contracts: list[ContractListItem] = []


def _get(db: Session, p: Principal, cp_id: uuid.UUID) -> Counterparty:
    cp = db.get(Counterparty, cp_id)
    if cp is None or cp.tenant_id != p.tenant_id:
        raise not_found("Vertragspartner")
    return cp


def _stats(db: Session, p: Principal, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    """Counts and yearly value only over contracts the user may see."""
    yearly = func.coalesce(func.sum(case((Contract.value_period == "month", Contract.value_cents * 12), else_=Contract.value_cents)), 0)
    rows = db.execute(
        select(Contract.counterparty_id, func.count(), yearly)
        .where(visible_filter(p), Contract.counterparty_id.in_(ids))
        .group_by(Contract.counterparty_id)
    ).all()
    return {r[0]: (r[1], int(r[2])) for r in rows}


def _out(cp: Counterparty, stats: dict[uuid.UUID, tuple[int, int]]) -> CounterpartyOut:
    n, v = stats.get(cp.id, (0, 0))
    return CounterpartyOut(
        id=cp.id,
        name=cp.name,
        kind=cp.kind,
        street=cp.street,
        postal_code=cp.postal_code,
        city=cp.city,
        country=cp.country,
        vat_id=cp.vat_id,
        notes=cp.notes,
        created_at=cp.created_at,
        contract_count=n,
        total_value_cents=v,
    )


@router.get("/counterparties", response_model=Page[CounterpartyOut])
def list_counterparties(
    pg: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    kind: str | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> Page[CounterpartyOut]:
    stmt = select(Counterparty).where(Counterparty.tenant_id == p.tenant_id)
    if q:
        stmt = stmt.where(Counterparty.name.ilike(f"%{q}%") | Counterparty.city.ilike(f"%{q}%"))
    if kind:
        stmt = stmt.where(Counterparty.kind == kind)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.order_by(Counterparty.name).offset(pg.offset).limit(pg.page_size)))
    stats = _stats(db, p, [r.id for r in rows])
    return Page(items=[_out(r, stats) for r in rows], total=total, page=pg.page, page_size=pg.page_size)


@router.get("/counterparties/{cp_id}", response_model=CounterpartyDetail)
def get_counterparty(cp_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> CounterpartyDetail:
    cp = _get(db, p, cp_id)
    base = _out(cp, _stats(db, p, [cp.id]))
    contacts = [
        ContactIO.model_validate(c) for c in db.scalars(select(CounterpartyContact).where(CounterpartyContact.counterparty_id == cp.id))
    ]
    contracts = enrich(
        db,
        list(db.scalars(select(Contract).where(visible_filter(p), Contract.counterparty_id == cp.id).order_by(Contract.end_date))),
        p.user.locale,
    )
    return CounterpartyDetail(**base.model_dump(), contacts=contacts, contracts=contracts)


def _require_manage(p: Principal) -> None:
    if p.role not in MANAGE_COUNTERPARTIES:
        raise forbidden("Ihre Rolle darf Vertragspartner nicht bearbeiten.")


@router.post("/counterparties", response_model=CounterpartyOut, status_code=201)
def create_counterparty(
    body: CounterpartyIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> CounterpartyOut:
    _require_manage(p)
    if db.scalar(select(Counterparty.id).where(Counterparty.tenant_id == p.tenant_id, func.lower(Counterparty.name) == body.name.lower())):
        raise conflict("duplicate", "Ein Vertragspartner mit diesem Namen existiert bereits.")
    cp = Counterparty(tenant_id=p.tenant_id, **body.model_dump())
    db.add(cp)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="counterparty.created",
        entity="counterparty",
        entity_id=cp.id,
        data={"name": cp.name},
        request=request,
    )
    db.commit()
    return _out(cp, {})


@router.put("/counterparties/{cp_id}", response_model=CounterpartyOut)
def update_counterparty(
    cp_id: uuid.UUID, body: CounterpartyIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> CounterpartyOut:
    _require_manage(p)
    cp = _get(db, p, cp_id)
    for k, v in body.model_dump().items():
        setattr(cp, k, v)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="counterparty.updated", entity="counterparty", entity_id=cp.id, request=request)
    db.commit()
    return _out(cp, _stats(db, p, [cp.id]))


@router.post("/counterparties/{cp_id}/contacts", response_model=ContactIO, status_code=201)
def add_contact(cp_id: uuid.UUID, body: ContactIO, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> ContactIO:
    _require_manage(p)
    cp = _get(db, p, cp_id)
    c = CounterpartyContact(counterparty_id=cp.id, name=body.name, role=body.role, email=str(body.email or ""), phone=body.phone)
    db.add(c)
    db.commit()
    return ContactIO.model_validate(c)


@router.delete("/counterparties/{cp_id}/contacts/{contact_id}", status_code=204)
def delete_contact(cp_id: uuid.UUID, contact_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    _require_manage(p)
    cp = _get(db, p, cp_id)
    c = db.get(CounterpartyContact, contact_id)
    if c is None or c.counterparty_id != cp.id:
        raise not_found("Kontakt")
    db.delete(c)
    db.commit()
    return Response(status_code=204)
