"""Approval chains by contract type, value and department, with absence cover and an append-only log.
A contract becomes "active" only when its chain is complete."""

import uuid
from datetime import date, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import AppError, conflict, forbidden, not_found
from app.models import (
    ApprovalAction,
    ApprovalRequest,
    ApprovalStep,
    ApprovalWorkflow,
    Contract,
    ContractVersion,
    Delegation,
    ExtractedField,
    ExtractionJob,
    Notification,
    RiskFinding,
    User,
    now,
)
from app.modules.contracts.access import get_editable, get_visible
from app.modules.deadlines.service import berlin_today, recompute

router = APIRouter(prefix="/api/v1", tags=["approvals"])

DEFAULT_STEPS = [{"position": 1, "name": "Rechtsabteilung", "approver_role": "legal", "approver_user_id": None}]


def choose_workflow(db: Session, c: Contract) -> tuple[ApprovalWorkflow | None, list[dict[str, Any]]]:
    """Most specific active workflow wins: higher priority first, then higher value threshold."""
    cands = db.scalars(
        select(ApprovalWorkflow)
        .where(
            ApprovalWorkflow.tenant_id == c.tenant_id,
            ApprovalWorkflow.is_active.is_(True),
            or_(ApprovalWorkflow.contract_type_id.is_(None), ApprovalWorkflow.contract_type_id == c.type_id),
            or_(ApprovalWorkflow.department_id.is_(None), ApprovalWorkflow.department_id == c.department_id),
            ApprovalWorkflow.min_value_cents <= (c.value_cents or 0),
        )
        .order_by(ApprovalWorkflow.priority.desc(), ApprovalWorkflow.min_value_cents.desc())
    ).all()
    for wf in cands:
        steps = db.scalars(select(ApprovalStep).where(ApprovalStep.workflow_id == wf.id).order_by(ApprovalStep.position)).all()
        if steps:
            return wf, [
                {
                    "position": s.position,
                    "name": s.name,
                    "approver_role": s.approver_role,
                    "approver_user_id": str(s.approver_user_id) if s.approver_user_id else None,
                }
                for s in steps
            ]
    return None, DEFAULT_STEPS


def _absent_users_covered_by(db: Session, user: User, today: date) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(Delegation.user_id).where(
                Delegation.substitute_id == user.id,
                Delegation.starts_on <= today,
                Delegation.ends_on >= today,
                Delegation.tenant_id == user.tenant_id,
            )
        )
    )


def step_matches(db: Session, step: dict[str, Any], user: User) -> bool:
    if step.get("approver_user_id"):
        return step["approver_user_id"] == str(user.id)
    return step.get("approver_role") == user.role


def can_act(db: Session, user: User, req: ApprovalRequest, c: Contract) -> tuple[bool, uuid.UUID | None, str]:
    """Returns (allowed, on_behalf_of, reason). Separation of duties: nobody approves their own contract."""
    if req.status != "pending" or user.is_demo:
        return False, None, "closed"
    if user.id in (req.requested_by, c.owner_id):
        return False, None, "own_contract"
    step = req.steps[req.current_step - 1]
    if step_matches(db, step, user):
        return True, None, ""
    for absent_id in _absent_users_covered_by(db, user, berlin_today()):
        absent = db.get(User, absent_id)
        if absent and absent.id not in (req.requested_by, c.owner_id) and step_matches(db, step, absent):
            return True, absent.id, ""
    return False, None, "not_assigned"


class SubmitIn(BaseModel):
    message: str = Field("", max_length=2000)


class StepOut(BaseModel):
    position: int
    name: str
    approver_role: str | None
    approver_name: str | None
    state: Literal["done", "current", "waiting", "rejected"]


class ActionOut(BaseModel):
    step: int
    action: str
    comment: str
    actor_name: str | None
    on_behalf_of_name: str | None
    created_at: datetime


class RequestOut(BaseModel):
    id: uuid.UUID
    contract_id: uuid.UUID
    contract_title: str
    contract_reference: str
    value_cents: int | None
    value_period: str
    status: str
    workflow_name: str
    current_step: int
    message: str
    requested_by_name: str | None
    created_at: datetime
    decided_at: datetime | None
    steps: list[StepOut]
    actions: list[ActionOut] = []
    can_act: bool = False
    on_behalf_of_name: str | None = None
    open_risks: int = 0


def _names(db: Session, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    clean = {i for i in ids if i}
    return {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(clean)))} if clean else {}


def request_out(db: Session, req: ApprovalRequest, user: User, with_actions: bool = True) -> RequestOut:
    c = db.get(Contract, req.contract_id)
    assert c is not None
    acts = (
        db.scalars(select(ApprovalAction).where(ApprovalAction.request_id == req.id).order_by(ApprovalAction.created_at)).all()
        if with_actions
        else []
    )
    step_user_ids = {uuid.UUID(s["approver_user_id"]) for s in req.steps if s.get("approver_user_id")}
    names = _names(db, {req.requested_by, *[a.actor_id for a in acts], *[a.on_behalf_of for a in acts], *step_user_ids})
    steps = []
    for s in req.steps:
        pos = s["position"]
        if req.status == "rejected" and pos == req.current_step:
            state = "rejected"
        elif pos < req.current_step or req.status == "approved":
            state = "done"
        elif pos == req.current_step and req.status == "pending":
            state = "current"
        else:
            state = "waiting"
        uid = uuid.UUID(s["approver_user_id"]) if s.get("approver_user_id") else None
        steps.append(
            StepOut(
                position=pos,
                name=s["name"],
                approver_role=s.get("approver_role"),
                approver_name=names.get(uid) if uid else None,
                state=state,
            )
        )  # type: ignore[arg-type]
    allowed, behalf, _ = can_act(db, user, req, c)
    risks = db.scalar(select(RiskFinding.id).where(RiskFinding.contract_id == c.id, RiskFinding.status == "open").limit(1))
    from sqlalchemy import func

    n_risks = (
        db.scalar(select(func.count()).select_from(RiskFinding).where(RiskFinding.contract_id == c.id, RiskFinding.status == "open"))
        if risks
        else 0
    )
    return RequestOut(
        id=req.id,
        contract_id=c.id,
        contract_title=c.title,
        contract_reference=c.reference,
        value_cents=c.value_cents,
        value_period=c.value_period,
        status=req.status,
        workflow_name=req.workflow_name,
        current_step=req.current_step,
        message=req.message,
        requested_by_name=names.get(req.requested_by) if req.requested_by else None,
        created_at=req.created_at,
        decided_at=req.decided_at,
        steps=steps,
        actions=[
            ActionOut(
                step=a.step,
                action=a.action,
                comment=a.comment,
                actor_name=names.get(a.actor_id) if a.actor_id else None,
                on_behalf_of_name=names.get(a.on_behalf_of) if a.on_behalf_of else None,
                created_at=a.created_at,
            )
            for a in acts
        ],
        can_act=allowed,
        on_behalf_of_name=_names(db, {behalf}).get(behalf) if behalf else None,
        open_risks=n_risks or 0,
    )


def _notify(db: Session, c: Contract, user_ids: list[uuid.UUID], kind: str, title: str, link: str) -> None:
    for uid in user_ids:
        db.add(Notification(tenant_id=c.tenant_id, user_id=uid, kind=kind, title=title, link=link))


def _notify_step(db: Session, c: Contract, req: ApprovalRequest) -> None:
    step = req.steps[req.current_step - 1]
    q = select(User.id).where(User.tenant_id == c.tenant_id, User.is_active.is_(True), User.is_demo.is_(False))
    q = (
        q.where(User.id == uuid.UUID(step["approver_user_id"]))
        if step.get("approver_user_id")
        else q.where(User.role == step.get("approver_role"))
    )
    ids = [i for i in db.scalars(q.limit(20)) if i not in (req.requested_by, c.owner_id)]
    _notify(db, c, ids, "approval_requested", f"Freigabe angefragt: {c.title}", f"/app/freigaben/{req.id}")


@router.post("/contracts/{contract_id}/submit", response_model=RequestOut, status_code=201)
def submit(
    contract_id: uuid.UUID, body: SubmitIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> RequestOut:
    c = get_editable(db, p, contract_id)
    if c.status not in ("draft", "in_review"):
        raise conflict("wrong_status", "Nur Verträge in Prüfung können zur Freigabe gesendet werden.")
    v = db.scalar(select(ContractVersion).where(ContractVersion.contract_id == c.id).order_by(ContractVersion.version_no.desc()).limit(1))
    if v is None:
        raise conflict("no_document", "Bitte zuerst das Vertragsdokument hochladen.")
    job = db.scalar(select(ExtractionJob).where(ExtractionJob.version_id == v.id).order_by(ExtractionJob.created_at.desc()).limit(1))
    if job is None or job.status != "done":
        raise conflict("analysis_running", "Die Analyse des Dokuments ist noch nicht abgeschlossen.")
    pending = db.scalar(
        select(ExtractedField.id).where(ExtractedField.version_id == v.id, ExtractedField.status.in_(("suggested", "missing"))).limit(1)
    )
    if pending:
        raise conflict("fields_unconfirmed", "Bitte alle vorgeschlagenen Felder bestätigen, korrigieren oder verwerfen.")
    if not c.end_date and not c.start_date:
        raise conflict("dates_missing", "Mindestens Beginn oder Ende des Vertrags muss bestätigt sein.")
    wf, steps = choose_workflow(db, c)
    req = ApprovalRequest(
        tenant_id=c.tenant_id,
        contract_id=c.id,
        workflow_id=wf.id if wf else None,
        workflow_name=wf.name if wf else "Standardfreigabe",
        steps=steps,
        requested_by=p.id,
        message=body.message,
    )
    db.add(req)
    db.flush()
    db.add(ApprovalAction(request_id=req.id, step=0, actor_id=p.id, action="submitted", comment=body.message))
    c.status = "in_approval"
    _notify_step(db, c, req)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="approval.submitted",
        entity="contract",
        entity_id=c.id,
        data={"workflow": req.workflow_name, "steps": len(steps)},
        request=request,
    )
    db.commit()
    return request_out(db, req, p.user)


def _get_request(db: Session, p: Principal, request_id: uuid.UUID) -> tuple[ApprovalRequest, Contract]:
    req = db.get(ApprovalRequest, request_id)
    if req is None or req.tenant_id != p.tenant_id:
        raise not_found("Freigabeanfrage")
    c = db.get(Contract, req.contract_id)
    assert c is not None
    if not can_act(db, p.user, req, c)[0]:
        get_visible(db, p, c.id)
    return req, c


@router.get("/approvals", response_model=list[RequestOut])
def list_requests(
    scope: Literal["inbox", "mine", "all"] = "inbox",
    status: str | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> list[RequestOut]:
    q = select(ApprovalRequest).where(ApprovalRequest.tenant_id == p.tenant_id)
    if status:
        q = q.where(ApprovalRequest.status.in_(status.split(",")))
    if scope == "mine":
        q = q.where(ApprovalRequest.requested_by == p.id)
    elif scope == "inbox":
        q = q.where(ApprovalRequest.status == "pending")
    elif p.role not in ("legal", "admin", "management"):
        raise forbidden()
    out = []
    for req in db.scalars(q.order_by(ApprovalRequest.created_at.desc()).limit(300)):
        c = db.get(Contract, req.contract_id)
        if c is None:
            continue
        if scope == "inbox" and not can_act(db, p.user, req, c)[0]:
            continue
        out.append(request_out(db, req, p.user, with_actions=False))
    return out


@router.get("/approvals/{request_id}", response_model=RequestOut)
def get_request(request_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> RequestOut:
    req, _ = _get_request(db, p, request_id)
    return request_out(db, req, p.user)


class DecisionIn(BaseModel):
    comment: str = Field("", max_length=2000)


@router.post("/approvals/{request_id}/approve", response_model=RequestOut)
def approve(
    request_id: uuid.UUID, body: DecisionIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> RequestOut:
    req, c = _get_request(db, p, request_id)
    allowed, behalf, reason = can_act(db, p.user, req, c)
    if not allowed:
        raise forbidden(
            "Sie dürfen den eigenen Vertrag nicht freigeben." if reason == "own_contract" else "Diese Freigabe liegt nicht bei Ihnen.",
            "approval_not_allowed",
        )
    db.add(
        ApprovalAction(
            request_id=req.id, step=req.current_step, actor_id=p.id, on_behalf_of=behalf, action="approved", comment=body.comment
        )
    )
    if req.current_step >= len(req.steps):
        req.status, req.decided_at = "approved", now()
        c.status = "active"
        if not c.signed_on:
            c.signed_on = berlin_today()
        db.flush()
        recompute(db, c)
        if c.owner_id:
            _notify(db, c, [c.owner_id], "approval_done", f"Freigegeben: {c.title}", f"/app/vertraege/{c.id}")
    else:
        req.current_step += 1
        _notify_step(db, c, req)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="approval.approved",
        entity="contract",
        entity_id=c.id,
        data={"step": req.current_step, "on_behalf_of": str(behalf) if behalf else None},
        request=request,
    )
    db.commit()
    return request_out(db, req, p.user)


@router.post("/approvals/{request_id}/reject", response_model=RequestOut)
def reject(
    request_id: uuid.UUID, body: DecisionIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> RequestOut:
    req, c = _get_request(db, p, request_id)
    allowed, behalf, _ = can_act(db, p.user, req, c)
    if not allowed:
        raise forbidden("Diese Freigabe liegt nicht bei Ihnen.", "approval_not_allowed")
    if len(body.comment.strip()) < 5:
        raise AppError(422, "comment_required", "Bitte begründen Sie die Ablehnung.")
    db.add(
        ApprovalAction(
            request_id=req.id, step=req.current_step, actor_id=p.id, on_behalf_of=behalf, action="rejected", comment=body.comment
        )
    )
    req.status, req.decided_at = "rejected", now()
    c.status = "in_review"
    if c.owner_id:
        _notify(db, c, [c.owner_id], "approval_rejected", f"Abgelehnt: {c.title}", f"/app/vertraege/{c.id}")
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="approval.rejected",
        entity="contract",
        entity_id=c.id,
        data={"step": req.current_step, "comment": body.comment[:200]},
        request=request,
    )
    db.commit()
    return request_out(db, req, p.user)


@router.post("/approvals/{request_id}/withdraw", response_model=RequestOut)
def withdraw(request_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> RequestOut:
    req, c = _get_request(db, p, request_id)
    if req.status != "pending":
        raise conflict("closed", "Die Anfrage ist bereits abgeschlossen.")
    get_editable(db, p, c.id)
    db.add(ApprovalAction(request_id=req.id, step=req.current_step, actor_id=p.id, action="withdrawn"))
    req.status, req.decided_at = "withdrawn", now()
    c.status = "in_review"
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="approval.withdrawn", entity="contract", entity_id=c.id, request=request)
    db.commit()
    return request_out(db, req, p.user)


@router.get("/contracts/{contract_id}/approvals", response_model=list[RequestOut])
def contract_requests(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[RequestOut]:
    get_visible(db, p, contract_id)
    rows = db.scalars(select(ApprovalRequest).where(ApprovalRequest.contract_id == contract_id).order_by(ApprovalRequest.created_at.desc()))
    return [request_out(db, r, p.user) for r in rows]
