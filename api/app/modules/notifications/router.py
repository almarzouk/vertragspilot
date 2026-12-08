import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import not_found
from app.models import Notification, now

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str
    link: str
    read_at: datetime | None
    created_at: datetime


class NotificationList(BaseModel):
    items: list[NotificationOut]
    unread: int


@router.get("", response_model=NotificationList)
def list_notifications(unread_only: bool = False, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> NotificationList:
    q = select(Notification).where(Notification.user_id == p.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    rows = db.scalars(q.order_by(Notification.created_at.desc()).limit(100))
    unread = (
        db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == p.id, Notification.read_at.is_(None))) or 0
    )
    return NotificationList(
        items=[
            NotificationOut(id=n.id, kind=n.kind, title=n.title, body=n.body, link=n.link, read_at=n.read_at, created_at=n.created_at)
            for n in rows
        ],
        unread=unread,
    )


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != p.id:
        raise not_found("Benachrichtigung")
    n.read_at = n.read_at or now()
    db.commit()
    return Response(status_code=204)


@router.post("/read-all", status_code=204)
def mark_all(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    db.execute(update(Notification).where(Notification.user_id == p.id, Notification.read_at.is_(None)).values(read_at=now()))
    db.commit()
    return Response(status_code=204)
