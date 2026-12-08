import csv
import io
import re
import uuid
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from sqlalchemy import exists, func, or_, select, text
from sqlalchemy.orm import Session

from app.ai.textextract import sniff_mime
from app.core import storage
from app.core.audit import audit
from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import AppError, conflict, forbidden, not_found
from app.core.pagination import Page, PageParams
from app.core.security import new_token, sha256
from app.domain.permissions import CREATE_CONTRACT
from app.models import (
    Amendment,
    AuditLog,
    Comment,
    Contract,
    ContractFile,
    ContractPermission,
    ContractType,
    ContractVersion,
    Counterparty,
    Deadline,
    Department,
    RiskFinding,
    ShareLink,
    User,
    now,
)
from app.modules.deadlines.service import berlin_today, recompute
from app.modules.extraction.pipeline import enqueue

from . import schemas, service
from .access import get_editable, get_visible, visible_filter

router = APIRouter(prefix="/api/v1", tags=["contracts"])


def check_refs(
    db: Session,
    p: Principal,
    *,
    type_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    counterparty_id: uuid.UUID | None = None,
) -> None:
    """Foreign keys must belong to the same tenant (no cross-tenant references by guessing ids)."""
    checks: list[tuple[uuid.UUID | None, type]] = [
        (type_id, ContractType),
        (department_id, Department),
        (owner_id, User),
        (counterparty_id, Counterparty),
    ]
    for value, model in checks:
        if value is not None:
            obj = db.get(model, value)
            if obj is None or obj.tenant_id != p.tenant_id:
                raise AppError(422, "invalid_reference", f"Ungültige Auswahl ({model.__tablename__}).")  # type: ignore[attr-defined]


def _filtered(
    p: Principal,
    q: str | None,
    status: str | None,
    type_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    counterparty_id: uuid.UUID | None,
    mine: bool,
    expiring_days: int | None,
    risk: str | None,
):  # type: ignore[no-untyped-def]
    stmt = select(Contract).where(visible_filter(p))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Contract.title.ilike(like),
                Contract.reference.ilike(like),
                Contract.counterparty_id.in_(select(Counterparty.id).where(Counterparty.name.ilike(like))),
            )
        )
    if status:
        stmt = stmt.where(Contract.status.in_(status.split(",")))
    if type_id:
        stmt = stmt.where(Contract.type_id == type_id)
    if department_id:
        stmt = stmt.where(Contract.department_id == department_id)
    if counterparty_id:
        stmt = stmt.where(Contract.counterparty_id == counterparty_id)
    if mine:
        stmt = stmt.where(Contract.owner_id == p.id)
    if expiring_days:
        limit = berlin_today() + timedelta(days=expiring_days)
        stmt = stmt.where(exists().where(Deadline.contract_id == Contract.id, Deadline.status == "open", Deadline.send_by <= limit))
    if risk:
        stmt = stmt.where(
            exists().where(RiskFinding.contract_id == Contract.id, RiskFinding.status == "open", RiskFinding.severity.in_(risk.split(",")))
        )
    return stmt


SORTS = {
    "title": Contract.title.asc(),
    "-title": Contract.title.desc(),
    "end_date": Contract.end_date.asc().nulls_last(),
    "-end_date": Contract.end_date.desc().nulls_last(),
    "value": Contract.value_cents.asc().nulls_last(),
    "-value": Contract.value_cents.desc().nulls_last(),
    "-updated": Contract.updated_at.desc(),
    "reference": Contract.reference.asc(),
}


@router.get("/contracts", response_model=Page[schemas.ContractListItem])
def list_contracts(
    pg: PageParams = Depends(),
    q: str | None = Query(None, max_length=100),
    status: str | None = None,
    type_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    counterparty_id: uuid.UUID | None = None,
    mine: bool = False,
    expiring_days: int | None = Query(None, ge=1, le=730),
    risk: str | None = None,
    sort: str = "-updated",
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> Page[schemas.ContractListItem]:
    stmt = _filtered(p, q, status, type_id, department_id, counterparty_id, mine, expiring_days, risk)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(SORTS.get(sort, Contract.updated_at.desc()), Contract.id).offset(pg.offset).limit(pg.page_size)).all()
    return Page(items=service.enrich(db, list(rows), p.user.locale), total=total, page=pg.page, page_size=pg.page_size)


def _csv_safe(v: object) -> object:
    """CSV/Excel injection: neutralise cells a spreadsheet would run as a formula."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v


@router.get("/contracts/export")
def export_contracts(
    fmt: Literal["csv", "xlsx"] = "csv",
    q: str | None = None,
    status: str | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> Response:
    stmt = _filtered(p, q, status, None, None, None, False, None, None).order_by(Contract.reference).limit(5000)
    rows = service.enrich(db, list(db.scalars(stmt)), p.user.locale)
    header = [
        "Aktenzeichen",
        "Titel",
        "Status",
        "Vertragsart",
        "Abteilung",
        "Verantwortlich",
        "Vertragspartner",
        "Wert (EUR)",
        "Zeitraum",
        "Beginn",
        "Ende",
        "Kündigungsfrist",
        "Verlängerung (Monate)",
        "Nächste Frist",
    ]

    def line(c: schemas.ContractListItem) -> list[object]:
        return [
            c.reference,
            c.title,
            c.status,
            c.type_name,
            c.department_name or "",
            c.owner_name or "",
            c.counterparty_name or "",
            c.value_cents / 100 if c.value_cents is not None else "",
            c.value_period,
            c.start_date.isoformat() if c.start_date else "",
            c.end_date.isoformat() if c.end_date else "",
            c.notice_period or "",
            c.auto_renewal_months if c.auto_renewal_months is not None else "",
            c.next_deadline.isoformat() if c.next_deadline else "",
        ]

    if fmt == "xlsx":
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = "Verträge"
        ws.append(header)
        for c in rows:
            ws.append([_csv_safe(v) for v in line(c)])
        buf = io.BytesIO()
        wb.save(buf)
        return Response(
            buf.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="vertraege.xlsx"'},
        )
    sio = io.StringIO()
    w = csv.writer(sio, delimiter=";")
    w.writerow(header)
    for c in rows:
        w.writerow([_csv_safe(v) for v in line(c)])
    return Response(
        "﻿" + sio.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="vertraege.csv"'}
    )


def _create(db: Session, p: Principal, body: schemas.ContractIn, request: Request) -> Contract:
    if p.role not in CREATE_CONTRACT:
        raise forbidden("Ihre Rolle darf keine Verträge anlegen.")
    check_refs(db, p, type_id=body.type_id, department_id=body.department_id, owner_id=body.owner_id, counterparty_id=body.counterparty_id)
    c = Contract(
        tenant_id=p.tenant_id,
        reference=service.next_reference(db, p.tenant_id, berlin_today().year),
        title=body.title,
        type_id=body.type_id,
        department_id=body.department_id or p.department_id,
        owner_id=body.owner_id or p.id,
        counterparty_id=body.counterparty_id,
        description=body.description,
        cost_center=body.cost_center,
        value_cents=body.value_cents,
        value_period=body.value_period,
    )
    db.add(c)
    db.flush()
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.created",
        entity="contract",
        entity_id=c.id,
        data={"title": c.title},
        request=request,
    )
    return c


@router.post("/contracts", response_model=schemas.ContractDetail, status_code=201)
def create_contract(
    body: schemas.ContractIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.ContractDetail:
    c = _create(db, p, body, request)
    db.commit()
    return service.detail(db, p, c, berlin_today())


async def read_upload(file: UploadFile) -> tuple[bytes, str, str]:
    s = get_settings()
    limit = s.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise AppError(413, "too_large", f"Die Datei ist größer als {s.max_upload_mb} MB.")
    name = re.sub(r"[^\w.\- äöüÄÖÜß]", "_", (file.filename or "vertrag").strip())[:200] or "vertrag"
    mime = sniff_mime(data, name)
    if mime is None:
        raise AppError(415, "unsupported_type", "Nur PDF- und DOCX-Dateien werden unterstützt.")
    return data, name, mime


def add_version(db: Session, p: Principal, c: Contract, data: bytes, name: str, mime: str, note: str) -> ContractVersion:
    if c.status == "in_approval":
        raise conflict("in_approval", "Während der Freigabe kann keine neue Fassung hochgeladen werden.")
    key, digest = storage.save(c.tenant_id, data, ".pdf" if mime == "application/pdf" else ".docx")
    f = ContractFile(
        tenant_id=c.tenant_id,
        contract_id=c.id,
        kind="main",
        filename=name,
        mime=mime,
        size_bytes=len(data),
        sha256=digest,
        storage_key=key,
        uploaded_by=p.id,
    )
    db.add(f)
    db.flush()
    n = (db.scalar(select(func.max(ContractVersion.version_no)).where(ContractVersion.contract_id == c.id)) or 0) + 1
    v = ContractVersion(contract_id=c.id, version_no=n, file_id=f.id, note=note[:300], created_by=p.id)
    db.add(v)
    db.flush()
    if c.status not in ("active", "notice_given", "ended"):
        c.status = "draft"  # a new text needs a new review before approval
    enqueue(db, c, v)
    return v


@router.post("/contracts/upload", response_model=schemas.ContractDetail, status_code=201)
async def upload_new(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(..., min_length=3, max_length=250),
    type_id: uuid.UUID = Form(...),
    department_id: uuid.UUID | None = Form(None),
    counterparty_id: uuid.UUID | None = Form(None),
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> schemas.ContractDetail:
    if p.role not in CREATE_CONTRACT:
        raise forbidden("Ihre Rolle darf keine Verträge anlegen.")
    data, name, mime = await read_upload(file)
    c = _create(
        db, p, schemas.ContractIn(title=title, type_id=type_id, department_id=department_id, counterparty_id=counterparty_id), request
    )
    add_version(db, p, c, data, name, mime, "Erstfassung")
    db.commit()
    return service.detail(db, p, c, berlin_today())


@router.get("/contracts/{contract_id}", response_model=schemas.ContractDetail)
def get_contract(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> schemas.ContractDetail:
    return service.detail(db, p, get_visible(db, p, contract_id), berlin_today())


LOCKED_IN_APPROVAL = {"value_cents", "type_id", "department_id", "start_date", "end_date", "notice_period", "auto_renewal_months"}


@router.patch("/contracts/{contract_id}", response_model=schemas.ContractDetail)
def patch_contract(
    contract_id: uuid.UUID, body: schemas.ContractPatch, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.ContractDetail:
    c = get_editable(db, p, contract_id)
    data = body.model_dump(exclude_unset=True)
    check_refs(
        db,
        p,
        type_id=data.get("type_id"),
        department_id=data.get("department_id"),
        owner_id=data.get("owner_id"),
        counterparty_id=data.get("counterparty_id"),
    )
    if c.status == "in_approval" and set(data) & LOCKED_IN_APPROVAL:
        raise conflict("in_approval", "Während der Freigabe sind Wert, Art, Abteilung und Daten gesperrt.")
    changed: dict[str, str] = {}
    for k, v in data.items():
        if getattr(c, k) != v:
            changed[k] = str(v)
            setattr(c, k, v)
    if c.start_date and c.end_date and c.end_date < c.start_date:
        raise AppError(422, "end_before_start", "Das Vertragsende liegt vor dem Beginn.")
    recompute(db, c)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.updated",
        entity="contract",
        entity_id=c.id,
        data=changed,
        request=request,
    )
    db.commit()
    return service.detail(db, p, c, berlin_today())


@router.delete("/contracts/{contract_id}", status_code=204)
def delete_contract(contract_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    c = get_editable(db, p, contract_id)
    if c.status not in ("draft", "in_review"):
        raise conflict("not_draft", "Nur Entwürfe können gelöscht werden. Laufende Verträge werden beendet, nicht gelöscht.")
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.deleted",
        entity="contract",
        entity_id=c.id,
        data={"title": c.title},
        request=request,
    )
    db.execute(text("SET LOCAL vp.allow_purge = 'on'"))  # never approved: its review trail may go with it
    db.delete(c)
    db.commit()
    return Response(status_code=204)


@router.post("/contracts/{contract_id}/end", response_model=schemas.ContractDetail)
def end_contract(
    contract_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.ContractDetail:
    c = get_editable(db, p, contract_id)
    if c.status not in ("active", "notice_given"):
        raise conflict("not_running", "Nur laufende oder gekündigte Verträge können beendet werden.")
    c.status = "ended"
    recompute(db, c)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="contract.ended", entity="contract", entity_id=c.id, request=request)
    db.commit()
    return service.detail(db, p, c, berlin_today())


# ----- versions and files -----
@router.get("/contracts/{contract_id}/versions", response_model=list[schemas.VersionOut])
def list_versions(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[schemas.VersionOut]:
    get_visible(db, p, contract_id)
    vs = db.scalars(select(ContractVersion).where(ContractVersion.contract_id == contract_id).order_by(ContractVersion.version_no.desc()))
    return [service.version_out(db, v) for v in vs]


@router.post("/contracts/{contract_id}/versions", response_model=schemas.VersionOut, status_code=201)
async def upload_version(
    contract_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    note: str = Form("", max_length=300),
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> schemas.VersionOut:
    c = get_editable(db, p, contract_id)
    data, name, mime = await read_upload(file)
    v = add_version(db, p, c, data, name, mime, note)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.version_uploaded",
        entity="contract",
        entity_id=c.id,
        data={"version": v.version_no, "file": name},
        request=request,
    )
    db.commit()
    return service.version_out(db, v)


@router.get("/files/{file_id}")
def download_file(file_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    f = db.get(ContractFile, file_id)
    if f is None or f.tenant_id != p.tenant_id:
        raise not_found("Datei")
    get_visible(db, p, f.contract_id)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="file.downloaded",
        entity="contract",
        entity_id=f.contract_id,
        data={"file": f.filename},
        request=request,
    )
    db.commit()
    safe = "".join(ch if 32 <= ord(ch) < 127 and ch not in '"\\' else "_" for ch in f.filename)[:150]
    return Response(
        storage.load(f.storage_key),
        media_type=f.mime,
        headers={
            "Content-Disposition": f'inline; filename="{safe}"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


# ----- amendments -----
@router.get("/contracts/{contract_id}/amendments", response_model=list[schemas.AmendmentOut])
def list_amendments(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[schemas.AmendmentOut]:
    get_visible(db, p, contract_id)
    rows = db.scalars(select(Amendment).where(Amendment.contract_id == contract_id).order_by(Amendment.created_at.desc()))
    return [schemas.AmendmentOut.model_validate(a) for a in rows]


@router.post("/contracts/{contract_id}/amendments", response_model=schemas.AmendmentOut, status_code=201)
async def add_amendment(
    contract_id: uuid.UUID,
    request: Request,
    title: str = Form(..., min_length=3, max_length=250),
    effective_on: date | None = Form(None),
    summary: str = Form("", max_length=5000),
    file: UploadFile | None = File(None),
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> schemas.AmendmentOut:
    c = get_editable(db, p, contract_id)
    file_id = None
    if file is not None and file.filename:
        data, name, mime = await read_upload(file)
        key, digest = storage.save(c.tenant_id, data, ".pdf" if mime == "application/pdf" else ".docx")
        f = ContractFile(
            tenant_id=c.tenant_id,
            contract_id=c.id,
            kind="amendment",
            filename=name,
            mime=mime,
            size_bytes=len(data),
            sha256=digest,
            storage_key=key,
            uploaded_by=p.id,
        )
        db.add(f)
        db.flush()
        file_id = f.id
    a = Amendment(contract_id=c.id, title=title, effective_on=effective_on, summary=summary, file_id=file_id, created_by=p.id)
    db.add(a)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.amendment_added",
        entity="contract",
        entity_id=c.id,
        data={"title": title},
        request=request,
    )
    db.commit()
    return schemas.AmendmentOut.model_validate(a)


# ----- explicit permissions -----
@router.get("/contracts/{contract_id}/permissions", response_model=list[schemas.PermissionOut])
def list_permissions(
    contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[schemas.PermissionOut]:
    get_visible(db, p, contract_id)
    rows = db.execute(
        select(ContractPermission, User.name)
        .join(User, User.id == ContractPermission.user_id)
        .where(ContractPermission.contract_id == contract_id)
    )
    return [
        schemas.PermissionOut(id=cp.id, user_id=cp.user_id, user_name=n, can_edit=cp.can_edit, created_at=cp.created_at) for cp, n in rows
    ]


@router.post("/contracts/{contract_id}/permissions", response_model=schemas.PermissionOut, status_code=201)
def grant_permission(
    contract_id: uuid.UUID, body: schemas.PermissionIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.PermissionOut:
    c = get_editable(db, p, contract_id)
    u = db.get(User, body.user_id)
    if u is None or u.tenant_id != p.tenant_id:
        raise AppError(422, "invalid_reference", "Unbekannte Person.")
    cp = db.scalar(select(ContractPermission).where(ContractPermission.contract_id == c.id, ContractPermission.user_id == u.id))
    if cp:
        cp.can_edit = body.can_edit
    else:
        cp = ContractPermission(contract_id=c.id, user_id=u.id, can_edit=body.can_edit, granted_by=p.id)
        db.add(cp)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="contract.permission_granted",
        entity="contract",
        entity_id=c.id,
        data={"user": u.name, "can_edit": body.can_edit},
        request=request,
    )
    db.commit()
    return schemas.PermissionOut(id=cp.id, user_id=u.id, user_name=u.name, can_edit=cp.can_edit, created_at=cp.created_at)


@router.delete("/contracts/{contract_id}/permissions/{permission_id}", status_code=204)
def revoke_permission(
    contract_id: uuid.UUID, permission_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> Response:
    c = get_editable(db, p, contract_id)
    cp = db.get(ContractPermission, permission_id)
    if cp is None or cp.contract_id != c.id:
        raise not_found("Freigabe")
    db.delete(cp)
    audit(
        db, tenant_id=p.tenant_id, actor_id=p.id, action="contract.permission_revoked", entity="contract", entity_id=c.id, request=request
    )
    db.commit()
    return Response(status_code=204)


# ----- comments -----
@router.get("/contracts/{contract_id}/comments", response_model=list[schemas.CommentOut])
def list_comments(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[schemas.CommentOut]:
    get_visible(db, p, contract_id)
    rows = db.execute(
        select(Comment, User.name)
        .outerjoin(User, User.id == Comment.author_id)
        .where(Comment.contract_id == contract_id)
        .order_by(Comment.created_at)
    )
    return [
        schemas.CommentOut(
            id=c.id, body=c.body, author_name=n or c.external_name or "–", external=c.share_link_id is not None, created_at=c.created_at
        )
        for c, n in rows
    ]


@router.post("/contracts/{contract_id}/comments", response_model=schemas.CommentOut, status_code=201)
def add_comment(
    contract_id: uuid.UUID, body: schemas.CommentIn, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.CommentOut:
    c = get_visible(db, p, contract_id)
    cm = Comment(contract_id=c.id, author_id=p.id, body=body.body.strip())
    db.add(cm)
    db.commit()
    return schemas.CommentOut(id=cm.id, body=cm.body, author_name=p.user.name, external=False, created_at=cm.created_at)


# ----- share links -----
@router.get("/contracts/{contract_id}/share-links", response_model=list[schemas.ShareLinkOut])
def list_share_links(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[schemas.ShareLinkOut]:
    get_visible(db, p, contract_id)
    rows = db.scalars(select(ShareLink).where(ShareLink.contract_id == contract_id).order_by(ShareLink.created_at.desc()))
    return [
        schemas.ShareLinkOut(
            id=s.id, label=s.label, expires_at=s.expires_at, revoked_at=s.revoked_at, view_count=s.view_count, created_at=s.created_at
        )
        for s in rows
    ]


@router.post("/contracts/{contract_id}/share-links", response_model=schemas.ShareLinkOut, status_code=201)
def create_share_link(
    contract_id: uuid.UUID, body: schemas.ShareLinkIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> schemas.ShareLinkOut:
    c = get_editable(db, p, contract_id)
    raw = new_token()
    s = ShareLink(
        tenant_id=c.tenant_id,
        contract_id=c.id,
        token_hash=sha256(raw),
        label=body.label,
        expires_at=now() + timedelta(days=body.valid_days),
        created_by=p.id,
    )
    db.add(s)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="share_link.created",
        entity="contract",
        entity_id=c.id,
        data={"days": body.valid_days, "label": body.label},
        request=request,
    )
    db.commit()
    return schemas.ShareLinkOut(
        id=s.id,
        label=s.label,
        expires_at=s.expires_at,
        revoked_at=None,
        view_count=0,
        created_at=s.created_at,
        url=f"{get_settings().public_origin}/teilen/{raw}",
    )


@router.post("/share-links/{link_id}/revoke", status_code=204)
def revoke_share_link(link_id: uuid.UUID, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    s = db.get(ShareLink, link_id)
    if s is None or s.tenant_id != p.tenant_id:
        raise not_found("Link")
    get_editable(db, p, s.contract_id)
    s.revoked_at = now()
    audit(
        db, tenant_id=p.tenant_id, actor_id=p.id, action="share_link.revoked", entity="contract", entity_id=s.contract_id, request=request
    )
    db.commit()
    return Response(status_code=204)


# ----- history -----
@router.get("/contracts/{contract_id}/timeline", response_model=list[schemas.TimelineItem])
def timeline(contract_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[schemas.TimelineItem]:
    get_visible(db, p, contract_id)
    rows = db.execute(
        select(AuditLog, User.name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(AuditLog.tenant_id == p.tenant_id, AuditLog.entity_id == str(contract_id))
        .order_by(AuditLog.created_at.desc())
        .limit(200)
    )
    return [schemas.TimelineItem(at=a.created_at, action=a.action, actor_name=n, data=a.data or {}) for a, n in rows]
