import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal, client_ip
from app.core.errors import AppError
from app.core.ratelimit import limiter
from app.core.security import (
    ACCESS_COOKIE,
    ACCESS_TTL,
    REFRESH_COOKIE,
    REFRESH_TTL,
    create_access_token,
    hash_password,
    new_token,
    sha256,
    verify_password,
)
from app.models import Department, RefreshToken, Tenant, User, now

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class TenantOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    role: str
    locale: str
    is_demo: bool
    department_id: uuid.UUID | None
    department_name: str | None
    tenant: TenantOut


def _set_cookies(resp: Response, access: str, refresh: str) -> None:
    s = get_settings()
    resp.set_cookie(
        ACCESS_COOKIE, access, max_age=int(ACCESS_TTL.total_seconds()), httponly=True, secure=s.cookie_secure, samesite="lax", path="/"
    )
    resp.set_cookie(
        REFRESH_COOKIE,
        refresh,
        max_age=int(REFRESH_TTL.total_seconds()),
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _issue(db: Session, resp: Response, user: User, family: uuid.UUID | None = None) -> None:
    raw = new_token()
    db.add(RefreshToken(user_id=user.id, token_hash=sha256(raw), family=family or uuid.uuid4(), expires_at=now() + REFRESH_TTL))
    _set_cookies(resp, create_access_token(user.id, user.tenant_id, user.role), raw)


def me_out(db: Session, u: User) -> MeOut:
    t = db.get(Tenant, u.tenant_id)
    dept = db.get(Department, u.department_id) if u.department_id else None
    assert t is not None
    return MeOut(
        id=u.id,
        email=u.email,
        name=u.name,
        role=u.role,
        locale=u.locale,
        is_demo=u.is_demo,
        department_id=u.department_id,
        department_name=dept.name if dept else None,
        tenant=TenantOut(id=t.id, name=t.name, slug=t.slug),
    )


@router.post("/login", response_model=MeOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> MeOut:
    s = get_settings()
    ip = client_ip(request)
    email = body.email.lower()
    if not limiter.hit(f"login:ip:{ip}", s.login_rate_per_minute) or not limiter.hit(f"login:mail:{email}", s.login_rate_per_minute):
        raise AppError(429, "rate_limited", "Zu viele Anmeldeversuche. Bitte warten Sie eine Minute.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(body.password, user.password_hash if user else None) or user is None or not user.is_active:
        audit(
            db,
            tenant_id=user.tenant_id if user else None,
            actor_id=None,
            action="auth.login_failed",
            entity="user",
            entity_id=user.id if user else None,
            request=request,
        )
        db.commit()
        raise AppError(401, "invalid_credentials", "E-Mail oder Passwort ist falsch.")
    user.last_login_at = now()
    _issue(db, response, user)
    audit(db, tenant_id=user.tenant_id, actor_id=user.id, action="auth.login", entity="user", entity_id=user.id, request=request)
    db.commit()
    return me_out(db, user)


@router.post("/refresh", status_code=204)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    raw = request.cookies.get(REFRESH_COOKIE)
    tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256(raw))) if raw else None
    if tok is None or tok.revoked_at or tok.expires_at < now():
        raise AppError(401, "unauthenticated", "Sitzung abgelaufen. Bitte erneut anmelden.")
    if tok.used_at is not None:
        # Reuse of a rotated token: someone copied it. Revoke the whole family.
        db.execute(update(RefreshToken).where(RefreshToken.family == tok.family).values(revoked_at=now()))
        db.commit()
        raise AppError(401, "token_reuse", "Sitzung aus Sicherheitsgründen beendet. Bitte erneut anmelden.")
    user = db.get(User, tok.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "unauthenticated", "Bitte melden Sie sich an.")
    tok.used_at = now()
    _issue(db, response, user, tok.family)
    db.commit()
    response.status_code = 204
    return response


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw:
        tok = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256(raw)))
        if tok:
            db.execute(update(RefreshToken).where(RefreshToken.family == tok.family).values(revoked_at=now()))
            db.commit()
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.status_code = 204
    return response


@router.get("/me", response_model=MeOut)
def me(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> MeOut:
    return me_out(db, p.user)


class LocaleIn(BaseModel):
    locale: Literal["de", "en"]


@router.patch("/me/locale", status_code=204)
def set_locale(body: LocaleIn, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    p.user.locale = body.locale
    db.commit()
    return Response(status_code=204)


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=200)


@router.post("/me/password", status_code=204)
def change_password(body: PasswordIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    if not verify_password(body.current_password, p.user.password_hash):
        raise AppError(422, "wrong_password", "Das aktuelle Passwort ist falsch.")
    p.user.password_hash = hash_password(body.new_password)
    db.execute(update(RefreshToken).where(RefreshToken.user_id == p.id).values(revoked_at=now()))
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="auth.password_changed", entity="user", entity_id=p.id, request=request)
    db.commit()
    return Response(status_code=204)


_ = timedelta
