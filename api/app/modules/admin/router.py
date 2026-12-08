"""Tenant administration: departments, people and roles, contract types, approval paths, absence cover,
AI settings, audit log and DSGVO requests (Art. 15 export, Art. 17 erasure by anonymisation)."""

import secrets
import uuid
from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ADMIN, ANY_USER, Principal, require_roles
from app.core.errors import AppError, conflict, not_found
from app.core.pagination import Page, PageParams
from app.core.security import hash_password
from app.domain.permissions import ROLES
from app.models import (
    ApprovalStep,
    ApprovalWorkflow,
    AuditLog,
    Comment,
    Contract,
    ContractType,
    Delegation,
    Department,
    FieldConfirmation,
    Notification,
    QaMessage,
    QaSession,
    RefreshToken,
    Role,
    TenantSettings,
    User,
    now,
)

router = APIRouter(prefix="/api/v1", tags=["admin"])
AUDIT_READERS = require_roles("admin", "legal")


# ----- lookups for every signed-in user (forms) -----
class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    cost_center: str
    user_count: int = 0
    contract_count: int = 0


class TypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    key: str
    name_de: str
    name_en: str
    requires_dpa: bool
    retention_years: int


class UserBrief(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    department_id: uuid.UUID | None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    label_de: str
    label_en: str


@router.get("/departments", response_model=list[DepartmentOut])
def departments(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[DepartmentOut]:
    users = dict(
        db.execute(
            select(User.department_id, func.count())
            .where(User.tenant_id == p.tenant_id, User.is_active.is_(True))
            .group_by(User.department_id)
        ).all()
    )
    contracts = dict(
        db.execute(
            select(Contract.department_id, func.count()).where(Contract.tenant_id == p.tenant_id).group_by(Contract.department_id)
        ).all()
    )
    out = []
    for d in db.scalars(select(Department).where(Department.tenant_id == p.tenant_id).order_by(Department.name)):
        o = DepartmentOut.model_validate(d)
        o.user_count, o.contract_count = users.get(d.id, 0), contracts.get(d.id, 0)
        out.append(o)
    return out


@router.get("/contract-types", response_model=list[TypeOut])
def contract_types(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[TypeOut]:
    return [
        TypeOut.model_validate(t)
        for t in db.scalars(select(ContractType).where(ContractType.tenant_id == p.tenant_id).order_by(ContractType.name_de))
    ]


@router.get("/roles", response_model=list[RoleOut])
def roles(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[RoleOut]:
    return [RoleOut.model_validate(r) for r in db.scalars(select(Role))]


@router.get("/people", response_model=list[UserBrief])
def people(
    q: str | None = Query(None, max_length=100), role: str | None = None, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[UserBrief]:
    """Pick lists (owner, responsible, substitute). Names and roles only."""
    stmt = select(User).where(User.tenant_id == p.tenant_id, User.is_active.is_(True), User.anonymized_at.is_(None))
    if q:
        stmt = stmt.where(User.name.ilike(f"%{q}%"))
    if role:
        stmt = stmt.where(User.role == role)
    return [
        UserBrief(id=u.id, name=u.name, role=u.role, department_id=u.department_id) for u in db.scalars(stmt.order_by(User.name).limit(50))
    ]


# ----- departments (admin) -----
class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    cost_center: str = Field("", max_length=20)


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(body: DepartmentIn, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> DepartmentOut:
    if db.scalar(select(Department.id).where(Department.tenant_id == p.tenant_id, Department.name == body.name)):
        raise conflict("duplicate", "Diese Abteilung existiert bereits.")
    d = Department(tenant_id=p.tenant_id, name=body.name, cost_center=body.cost_center)
    db.add(d)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="department.created",
        entity="department",
        entity_id=d.id,
        data={"name": d.name},
        request=request,
    )
    db.commit()
    return DepartmentOut.model_validate(d)


def _dept(db: Session, p: Principal, dept_id: uuid.UUID) -> Department:
    d = db.get(Department, dept_id)
    if d is None or d.tenant_id != p.tenant_id:
        raise not_found("Abteilung")
    return d


@router.put("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: uuid.UUID, body: DepartmentIn, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)
) -> DepartmentOut:
    d = _dept(db, p, dept_id)
    d.name, d.cost_center = body.name, body.cost_center
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="department.updated", entity="department", entity_id=d.id, request=request)
    db.commit()
    return DepartmentOut.model_validate(d)


@router.delete("/departments/{dept_id}", status_code=204)
def delete_department(dept_id: uuid.UUID, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> Response:
    d = _dept(db, p, dept_id)
    if db.scalar(select(Contract.id).where(Contract.department_id == d.id).limit(1)) or db.scalar(
        select(User.id).where(User.department_id == d.id).limit(1)
    ):
        raise conflict("in_use", "Die Abteilung hat noch Personen oder Verträge.")
    db.delete(d)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="department.deleted", entity="department", entity_id=dept_id, request=request)
    db.commit()
    return Response(status_code=204)


# ----- contract types (admin) -----
class TypeUpdate(BaseModel):
    name_de: str = Field(min_length=2, max_length=100)
    name_en: str = Field(min_length=2, max_length=100)
    requires_dpa: bool
    retention_years: int = Field(ge=1, le=30)


@router.put("/contract-types/{type_id}", response_model=TypeOut)
def update_type(
    type_id: uuid.UUID, body: TypeUpdate, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)
) -> TypeOut:
    t = db.get(ContractType, type_id)
    if t is None or t.tenant_id != p.tenant_id:
        raise not_found("Vertragsart")
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract_type.updated",
        entity="contract_type",
        entity_id=t.id,
        data=body.model_dump(),
        request=request,
    )
    db.commit()
    return TypeOut.model_validate(t)


# ----- users (admin) -----
class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    role: str
    department_id: uuid.UUID | None
    department_name: str | None
    is_active: bool
    is_demo: bool
    last_login_at: datetime | None
    anonymized_at: datetime | None
    created_at: datetime


class UserIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=150)
    role: Literal["legal", "owner", "approver", "management", "admin"]
    department_id: uuid.UUID | None = None


class UserPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=150)
    role: Literal["legal", "owner", "approver", "management", "admin"] | None = None
    department_id: uuid.UUID | None = None
    is_active: bool | None = None


class UserCreated(UserOut):
    initial_password: str


def _user_out(db: Session, u: User) -> UserOut:
    d = db.get(Department, u.department_id) if u.department_id else None
    return UserOut(
        id=u.id,
        email=u.email,
        name=u.name,
        role=u.role,
        department_id=u.department_id,
        department_name=d.name if d else None,
        is_active=u.is_active,
        is_demo=u.is_demo,
        last_login_at=u.last_login_at,
        anonymized_at=u.anonymized_at,
        created_at=u.created_at,
    )


@router.get("/users", response_model=Page[UserOut])
def list_users(
    pg: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    role: str | None = None,
    department_id: uuid.UUID | None = None,
    p: Principal = Depends(ADMIN),
    db: Session = Depends(get_db),
) -> Page[UserOut]:
    stmt = select(User).where(User.tenant_id == p.tenant_id)
    if q:
        stmt = stmt.where(or_(User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    if role:
        stmt = stmt.where(User.role == role)
    if department_id:
        stmt = stmt.where(User.department_id == department_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.name).offset(pg.offset).limit(pg.page_size))
    return Page(items=[_user_out(db, u) for u in rows], total=total, page=pg.page, page_size=pg.page_size)


@router.post("/users", response_model=UserCreated, status_code=201)
def create_user(body: UserIn, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> UserCreated:
    if body.department_id:
        _dept(db, p, body.department_id)
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise conflict("email_taken", "Diese E-Mail-Adresse ist bereits vergeben.")
    pw = secrets.token_urlsafe(12)
    u = User(
        tenant_id=p.tenant_id,
        email=email,
        name=body.name,
        role=body.role,
        department_id=body.department_id,
        password_hash=hash_password(pw),
    )
    db.add(u)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="user.created",
        entity="user",
        entity_id=u.id,
        data={"role": body.role},
        request=request,
    )
    db.commit()
    return UserCreated(**_user_out(db, u).model_dump(), initial_password=pw)


def _user(db: Session, p: Principal, user_id: uuid.UUID) -> User:
    u = db.get(User, user_id)
    if u is None or u.tenant_id != p.tenant_id:
        raise not_found("Person")
    return u


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID, body: UserPatch, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)
) -> UserOut:
    u = _user(db, p, user_id)
    data = body.model_dump(exclude_unset=True)
    if u.id == p.id and (data.get("role", "admin") != "admin" or data.get("is_active") is False):
        raise conflict("self_lockout", "Sie können sich nicht selbst die Administration entziehen.")
    if data.get("department_id"):
        _dept(db, p, data["department_id"])
    for k, v in data.items():
        setattr(u, k, v)
    if data.get("is_active") is False:
        db.execute(update(RefreshToken).where(RefreshToken.user_id == u.id).values(revoked_at=now()))
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="user.updated",
        entity="user",
        entity_id=u.id,
        data={k: str(v) for k, v in data.items()},
        request=request,
    )
    db.commit()
    return _user_out(db, u)


@router.get("/users/{user_id}/export")
def export_user(user_id: uuid.UUID, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> dict[str, Any]:
    """DSGVO Art. 15: everything stored about a person, as JSON."""
    u = _user(db, p, user_id)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="privacy.exported", entity="user", entity_id=u.id, request=request)
    db.commit()
    return {
        "person": _user_out(db, u).model_dump(mode="json"),
        "owned_contracts": [
            {"reference": c.reference, "title": c.title} for c in db.scalars(select(Contract).where(Contract.owner_id == u.id))
        ],
        "comments": [
            {"at": c.created_at.isoformat(), "text": c.body} for c in db.scalars(select(Comment).where(Comment.author_id == u.id))
        ],
        "field_confirmations": db.scalar(select(func.count()).select_from(FieldConfirmation).where(FieldConfirmation.user_id == u.id)),
        "questions": [
            m.content
            for m in db.scalars(
                select(QaMessage)
                .join(QaSession, QaSession.id == QaMessage.session_id)
                .where(QaSession.user_id == u.id, QaMessage.role == "user")
            )
        ],
        "notifications": db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == u.id)),
        "audit_entries": [
            {"at": a.created_at.isoformat(), "action": a.action}
            for a in db.scalars(select(AuditLog).where(AuditLog.actor_id == u.id).order_by(AuditLog.created_at.desc()).limit(500))
        ],
    }


@router.post("/users/{user_id}/anonymize", response_model=UserOut)
def anonymize_user(user_id: uuid.UUID, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> UserOut:
    """DSGVO Art. 17: remove personal data but keep the approval and confirmation trail (now pseudonymous),
    which the company must keep as evidence (Art. 17 Abs. 3 lit. b/e)."""
    u = _user(db, p, user_id)
    if u.id == p.id:
        raise conflict("self", "Das eigene Konto kann nicht anonymisiert werden.")
    if u.anonymized_at:
        raise conflict("already", "Diese Person ist bereits anonymisiert.")
    u.name = f"Ehemalige Person {str(u.id)[:8]}"
    u.email = f"anonym-{u.id}@invalid.example"
    u.password_hash, u.is_active, u.anonymized_at = None, False, now()
    db.execute(update(RefreshToken).where(RefreshToken.user_id == u.id).values(revoked_at=now()))
    for s in db.scalars(select(QaSession).where(QaSession.user_id == u.id)):
        db.delete(s)
    for n in db.scalars(select(Notification).where(Notification.user_id == u.id)):
        db.delete(n)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="privacy.anonymized", entity="user", entity_id=u.id, request=request)
    db.commit()
    return _user_out(db, u)


# ----- approval workflows (admin) -----
class StepIO(BaseModel):
    position: int = Field(ge=1, le=10)
    name: str = Field(min_length=2, max_length=120)
    approver_role: Literal["legal", "owner", "approver", "management", "admin"] | None = None
    approver_user_id: uuid.UUID | None = None


class WorkflowIn(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    contract_type_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    min_value_cents: int = Field(0, ge=0)
    priority: int = Field(0, ge=0, le=100)
    is_active: bool = True
    steps: list[StepIO] = Field(min_length=1, max_length=8)


class WorkflowOut(WorkflowIn):
    id: uuid.UUID
    contract_type_name: str | None = None
    department_name: str | None = None


def _wf_out(db: Session, wf: ApprovalWorkflow) -> WorkflowOut:
    steps = db.scalars(select(ApprovalStep).where(ApprovalStep.workflow_id == wf.id).order_by(ApprovalStep.position))
    t = db.get(ContractType, wf.contract_type_id) if wf.contract_type_id else None
    d = db.get(Department, wf.department_id) if wf.department_id else None
    return WorkflowOut(
        id=wf.id,
        name=wf.name,
        contract_type_id=wf.contract_type_id,
        department_id=wf.department_id,
        min_value_cents=wf.min_value_cents,
        priority=wf.priority,
        is_active=wf.is_active,
        steps=[StepIO(position=s.position, name=s.name, approver_role=s.approver_role, approver_user_id=s.approver_user_id) for s in steps],  # type: ignore[arg-type]
        contract_type_name=t.name_de if t else None,
        department_name=d.name if d else None,
    )


def _check_steps(db: Session, p: Principal, steps: list[StepIO]) -> None:
    if sorted(s.position for s in steps) != list(range(1, len(steps) + 1)):
        raise AppError(422, "invalid_steps", "Die Schritte müssen lückenlos ab 1 nummeriert sein.")
    for s in steps:
        if bool(s.approver_role) == bool(s.approver_user_id):
            raise AppError(422, "invalid_steps", "Jeder Schritt braucht entweder eine Rolle oder eine Person.")
        if s.approver_user_id:
            _user(db, p, s.approver_user_id)


@router.get("/workflows", response_model=list[WorkflowOut])
def list_workflows(p: Principal = Depends(require_roles("admin", "legal")), db: Session = Depends(get_db)) -> list[WorkflowOut]:
    rows = db.scalars(
        select(ApprovalWorkflow)
        .where(ApprovalWorkflow.tenant_id == p.tenant_id)
        .order_by(ApprovalWorkflow.priority.desc(), ApprovalWorkflow.min_value_cents.desc())
    )
    return [_wf_out(db, w) for w in rows]


def _save_wf(db: Session, wf: ApprovalWorkflow, body: WorkflowIn) -> None:
    wf.name, wf.contract_type_id, wf.department_id = body.name, body.contract_type_id, body.department_id
    wf.min_value_cents, wf.priority, wf.is_active = body.min_value_cents, body.priority, body.is_active
    for old in db.scalars(select(ApprovalStep).where(ApprovalStep.workflow_id == wf.id)):
        db.delete(old)
    db.flush()
    for s in body.steps:
        db.add(
            ApprovalStep(
                workflow_id=wf.id, position=s.position, name=s.name, approver_role=s.approver_role, approver_user_id=s.approver_user_id
            )
        )


@router.post("/workflows", response_model=WorkflowOut, status_code=201)
def create_workflow(body: WorkflowIn, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> WorkflowOut:
    _check_steps(db, p, body.steps)
    wf = ApprovalWorkflow(tenant_id=p.tenant_id, name=body.name)
    db.add(wf)
    db.flush()
    _save_wf(db, wf, body)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="workflow.created",
        entity="workflow",
        entity_id=wf.id,
        data={"name": wf.name},
        request=request,
    )
    db.commit()
    return _wf_out(db, wf)


@router.put("/workflows/{wf_id}", response_model=WorkflowOut)
def update_workflow(
    wf_id: uuid.UUID, body: WorkflowIn, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)
) -> WorkflowOut:
    wf = db.get(ApprovalWorkflow, wf_id)
    if wf is None or wf.tenant_id != p.tenant_id:
        raise not_found("Freigabeweg")
    _check_steps(db, p, body.steps)
    _save_wf(db, wf, body)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="workflow.updated", entity="workflow", entity_id=wf.id, request=request)
    db.commit()
    return _wf_out(db, wf)


@router.delete("/workflows/{wf_id}", status_code=204)
def delete_workflow(wf_id: uuid.UUID, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> Response:
    wf = db.get(ApprovalWorkflow, wf_id)
    if wf is None or wf.tenant_id != p.tenant_id:
        raise not_found("Freigabeweg")
    db.delete(wf)  # running requests keep their step snapshot
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="workflow.deleted", entity="workflow", entity_id=wf_id, request=request)
    db.commit()
    return Response(status_code=204)


# ----- delegations: everyone manages their own cover, admins all -----
class DelegationIn(BaseModel):
    user_id: uuid.UUID | None = None  # default: myself
    substitute_id: uuid.UUID
    starts_on: date
    ends_on: date
    reason: str = Field("", max_length=200)


class DelegationOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    substitute_id: uuid.UUID
    substitute_name: str
    starts_on: date
    ends_on: date
    reason: str


def _del_out(db: Session, d: Delegation) -> DelegationOut:
    u, s = db.get(User, d.user_id), db.get(User, d.substitute_id)
    return DelegationOut(
        id=d.id,
        user_id=d.user_id,
        user_name=u.name if u else "",
        substitute_id=d.substitute_id,
        substitute_name=s.name if s else "",
        starts_on=d.starts_on,
        ends_on=d.ends_on,
        reason=d.reason,
    )


@router.get("/delegations", response_model=list[DelegationOut])
def list_delegations(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[DelegationOut]:
    q = select(Delegation).where(Delegation.tenant_id == p.tenant_id)
    if p.role != "admin":
        q = q.where(or_(Delegation.user_id == p.id, Delegation.substitute_id == p.id))
    return [_del_out(db, d) for d in db.scalars(q.order_by(Delegation.starts_on.desc()).limit(200))]


@router.post("/delegations", response_model=DelegationOut, status_code=201)
def create_delegation(
    body: DelegationIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> DelegationOut:
    user_id = body.user_id or p.id
    if user_id != p.id and p.role != "admin":
        raise AppError(403, "forbidden", "Vertretungen anderer Personen legt die Administration an.")
    _user(db, p, user_id)
    _user(db, p, body.substitute_id)
    if body.substitute_id == user_id:
        raise AppError(422, "self_substitute", "Eine Person kann sich nicht selbst vertreten.")
    if body.ends_on < body.starts_on:
        raise AppError(422, "invalid_period", "Das Ende liegt vor dem Beginn.")
    d = Delegation(
        tenant_id=p.tenant_id,
        user_id=user_id,
        substitute_id=body.substitute_id,
        starts_on=body.starts_on,
        ends_on=body.ends_on,
        reason=body.reason,
    )
    db.add(d)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="delegation.created",
        entity="user",
        entity_id=user_id,
        data={"substitute": str(body.substitute_id), "from": body.starts_on.isoformat(), "to": body.ends_on.isoformat()},
        request=request,
    )
    db.commit()
    return _del_out(db, d)


@router.delete("/delegations/{delegation_id}", status_code=204)
def delete_delegation(
    delegation_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> Response:
    d = db.get(Delegation, delegation_id)
    if d is None or d.tenant_id != p.tenant_id or (d.user_id != p.id and p.role != "admin"):
        raise not_found("Vertretung")
    db.delete(d)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="delegation.deleted", entity="user", entity_id=d.user_id, request=request)
    db.commit()
    return Response(status_code=204)


# ----- settings -----
class SettingsIO(BaseModel):
    ai_enabled: bool
    ai_monthly_budget_cents: int = Field(ge=0, le=1_000_000)
    reminder_days: list[int] = Field(min_length=1, max_length=6)
    escalation_days: int = Field(ge=0, le=60)


@router.get("/settings", response_model=SettingsIO)
def get_settings_(p: Principal = Depends(require_roles("admin", "legal", "management")), db: Session = Depends(get_db)) -> SettingsIO:
    ts = db.get(TenantSettings, p.tenant_id) or TenantSettings(
        tenant_id=p.tenant_id, ai_enabled=True, ai_monthly_budget_cents=2000, reminder_days=[90, 30, 14, 7], escalation_days=7
    )
    return SettingsIO(
        ai_enabled=ts.ai_enabled,
        ai_monthly_budget_cents=ts.ai_monthly_budget_cents,
        reminder_days=list(ts.reminder_days),
        escalation_days=ts.escalation_days,
    )


@router.put("/settings", response_model=SettingsIO)
def put_settings(body: SettingsIO, request: Request, p: Principal = Depends(ADMIN), db: Session = Depends(get_db)) -> SettingsIO:
    if any(d < 1 or d > 365 for d in body.reminder_days):
        raise AppError(422, "invalid_days", "Erinnerungen zwischen 1 und 365 Tagen.")
    ts = db.get(TenantSettings, p.tenant_id)
    if ts is None:
        ts = TenantSettings(tenant_id=p.tenant_id)
        db.add(ts)
    ts.ai_enabled, ts.ai_monthly_budget_cents = body.ai_enabled, body.ai_monthly_budget_cents
    ts.reminder_days, ts.escalation_days = sorted(set(body.reminder_days), reverse=True), body.escalation_days
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="settings.updated",
        entity="tenant",
        entity_id=p.tenant_id,
        data=body.model_dump(),
        request=request,
    )
    db.commit()
    return body


# ----- audit log -----
class AuditOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    entity: str
    entity_id: str | None
    actor_name: str | None
    data: dict[str, Any]
    ip: str


@router.get("/audit", response_model=Page[AuditOut])
def audit_log(
    pg: PageParams = Depends(),
    action: str | None = Query(None, max_length=80),
    actor_id: uuid.UUID | None = None,
    p: Principal = Depends(AUDIT_READERS),
    db: Session = Depends(get_db),
) -> Page[AuditOut]:
    stmt = select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.actor_id).where(AuditLog.tenant_id == p.tenant_id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"{action}%"))
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(AuditLog.created_at.desc()).offset(pg.offset).limit(pg.page_size))
    return Page(
        items=[
            AuditOut(
                id=a.id,
                created_at=a.created_at,
                action=a.action,
                entity=a.entity,
                entity_id=a.entity_id,
                actor_name=n,
                data=a.data or {},
                ip=a.ip,
            )
            for a, n in rows
        ],
        total=total,
        page=pg.page,
        page_size=pg.page_size,
    )


_ = ROLES
