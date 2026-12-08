"""Time-limited link for the counterparty: a summary of the contract and a comment box, no account.
The token is only stored as a hash; expired or revoked links answer 404 so links cannot be probed."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import client_ip
from app.core.errors import AppError, not_found
from app.core.ratelimit import limiter
from app.core.security import sha256
from app.models import Comment, Contract, ContractType, ShareLink, Tenant, User, now

router = APIRouter(prefix="/api/v1/public", tags=["public"])


class SharedComment(BaseModel):
    author: str
    body: str
    created_at: datetime


class SharedOut(BaseModel):
    company: str
    title: str
    reference: str
    type_name: str
    start_date: date | None
    end_date: date | None
    expires_at: datetime
    comments: list[SharedComment]


def _link(db: Session, token: str, request: Request) -> ShareLink:
    if not limiter.hit(f"share:{client_ip(request)}", 60) or len(token) > 100:
        raise AppError(429, "rate_limited", "Zu viele Anfragen.")
    s = db.scalar(select(ShareLink).where(ShareLink.token_hash == sha256(token)))
    if s is None or s.revoked_at or s.expires_at < now():
        raise not_found("Link")
    return s


def _out(db: Session, s: ShareLink) -> SharedOut:
    c = db.get(Contract, s.contract_id)
    t = db.get(Tenant, s.tenant_id)
    ct = db.get(ContractType, c.type_id) if c else None
    assert c is not None and t is not None
    # Only comments written through share links plus replies of staff are shown, never internal notes of other links.
    rows = db.execute(
        select(Comment, User.name)
        .outerjoin(User, User.id == Comment.author_id)
        .where(Comment.contract_id == c.id, (Comment.share_link_id == s.id))
        .order_by(Comment.created_at)
    )
    return SharedOut(
        company=t.name,
        title=c.title,
        reference=c.reference,
        type_name=ct.name_de if ct else "",
        start_date=c.start_date,
        end_date=c.end_date,
        expires_at=s.expires_at,
        comments=[SharedComment(author=n or cm.external_name, body=cm.body, created_at=cm.created_at) for cm, n in rows],
    )


@router.get("/share/{token}", response_model=SharedOut)
def view(token: str, request: Request, db: Session = Depends(get_db)) -> SharedOut:
    s = _link(db, token, request)
    s.view_count += 1
    db.commit()
    return _out(db, s)


class SharedCommentIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    body: str = Field(min_length=2, max_length=4000)


@router.post("/share/{token}/comments", response_model=SharedOut, status_code=201)
def comment(token: str, body: SharedCommentIn, request: Request, db: Session = Depends(get_db)) -> SharedOut:
    s = _link(db, token, request)
    if not limiter.hit(f"share-comment:{s.id}", 10):
        raise AppError(429, "rate_limited", "Zu viele Kommentare.")
    db.add(Comment(contract_id=s.contract_id, external_name=body.name.strip(), share_link_id=s.id, body=body.body.strip()))
    audit(
        db,
        tenant_id=s.tenant_id,
        actor_id=None,
        action="share_link.comment",
        entity="contract",
        entity_id=s.contract_id,
        data={"name": body.name[:60]},
        request=request,
    )
    db.commit()
    return _out(db, s)
