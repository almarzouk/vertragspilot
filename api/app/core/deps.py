"""Request dependencies: authentication, role checks and the demo read-only guard."""

import ipaddress
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.models import User

from .config import get_settings
from .db import get_db
from .errors import AppError
from .security import ACCESS_COOKIE, decode_access_token

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# Demo accounts may ask the assistant (answered by the deterministic provider, nothing stored) and search,
# but change nothing. Everything else that writes is refused here, before any handler runs.
DEMO_ALLOWED = [
    re.compile(r"^/api/v1/qa$"),
    re.compile(r"^/api/v1/auth/logout$"),
]


@dataclass
class Principal:
    user: User

    @property
    def id(self) -> uuid.UUID:
        return self.user.id

    @property
    def tenant_id(self) -> uuid.UUID:
        return self.user.tenant_id

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def department_id(self) -> uuid.UUID | None:
        return self.user.department_id

    @property
    def is_demo(self) -> bool:
        return self.user.is_demo


def client_ip(request: Request) -> str:
    if get_settings().trust_proxy_headers:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else ""


def mask_ip(ip: str) -> str:
    """Store only a shortened IP (DSGVO): IPv4 /24, IPv6 /48."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ""
    prefix = 24 if addr.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False).network_address)


def demo_guard(request: Request, user: User) -> None:
    if not user.is_demo or request.method in SAFE_METHODS:
        return
    if any(p.match(request.url.path) for p in DEMO_ALLOWED):
        return
    raise AppError(
        403, "demo_read_only", "Dieses Demo-Konto ist schreibgeschützt. Sie können alles ansehen und Fragen stellen, aber nichts ändern."
    )


def current_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    token = request.cookies.get(ACCESS_COOKIE)
    claims = decode_access_token(token) if token else None
    if not claims:
        raise AppError(401, "unauthenticated", "Bitte melden Sie sich an.")
    user = db.get(User, uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        raise AppError(401, "unauthenticated", "Bitte melden Sie sich an.")
    demo_guard(request, user)
    request.state.user_id = user.id
    return Principal(user=user)


def require_roles(*roles: str) -> Callable[..., Principal]:
    def dep(p: Principal = Depends(current_principal)) -> Principal:
        if p.role not in roles:
            raise AppError(403, "forbidden", "Für diesen Bereich fehlt die Berechtigung.")
        return p

    return dep


ANY_USER = current_principal
ADMIN = require_roles("admin")
LEGAL = require_roles("legal")
LEGAL_OR_ADMIN = require_roles("legal", "admin")
REPORTS = require_roles("legal", "management", "admin")
