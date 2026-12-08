"""Contract-level visibility. Every list, detail, search and assistant query goes through `visible_filter`,
so retrieval is filtered *before* any text reaches the model."""

import uuid

from sqlalchemy import ColumnElement, exists, or_, select, true
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.errors import AppError, not_found
from app.domain.permissions import EDIT_ANY_CONTRACT, SEE_ALL_CONTRACTS
from app.models import ApprovalRequest, Contract, ContractPermission


def visible_filter(p: Principal) -> ColumnElement[bool]:
    base = Contract.tenant_id == p.tenant_id
    if p.role in SEE_ALL_CONTRACTS:
        return base & true()
    granted = exists().where(ContractPermission.contract_id == Contract.id, ContractPermission.user_id == p.id)
    rules = [Contract.owner_id == p.id, granted]
    if p.department_id is not None:
        rules.append(Contract.department_id == p.department_id)
    if p.role == "approver":
        # Approvers also see what lands in their inbox (any department).
        rules.append(exists().where(ApprovalRequest.contract_id == Contract.id))
    return base & or_(*rules)


def visible_ids_subquery(p: Principal):  # type: ignore[no-untyped-def]
    return select(Contract.id).where(visible_filter(p))


def get_visible(db: Session, p: Principal, contract_id: uuid.UUID) -> Contract:
    c = db.get(Contract, contract_id)
    if c is None or c.tenant_id != p.tenant_id:
        raise not_found("Vertrag")
    if not db.scalar(select(Contract.id).where(Contract.id == contract_id, visible_filter(p))):
        raise AppError(403, "contract_forbidden", "Sie haben keinen Zugriff auf diesen Vertrag.")
    return c


def can_edit(db: Session, p: Principal, c: Contract) -> bool:
    if p.role in EDIT_ANY_CONTRACT:
        return True
    if p.role == "owner" and (c.owner_id == p.id or (p.department_id and c.department_id == p.department_id)):
        return True
    return bool(
        db.scalar(
            select(ContractPermission.id).where(
                ContractPermission.contract_id == c.id, ContractPermission.user_id == p.id, ContractPermission.can_edit.is_(True)
            )
        )
    )


def get_editable(db: Session, p: Principal, contract_id: uuid.UUID) -> Contract:
    c = get_visible(db, p, contract_id)
    if not can_edit(db, p, c):
        raise AppError(403, "contract_read_only", "Sie dürfen diesen Vertrag ansehen, aber nicht bearbeiten.")
    return c
