import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, LEGAL_OR_ADMIN, Principal
from app.core.errors import AppError, conflict, not_found
from app.core.pdf import render_pdf
from app.models import Clause, ClauseVersion, ContractType, GeneratedDocument, Template, TemplateVariable, User
from app.modules.contracts.access import get_visible
from app.modules.contracts.schemas import ContractIn

from .service import CLAUSE, VAR, render

router = APIRouter(prefix="/api/v1", tags=["templates"])


class VariableIO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str = Field(pattern=r"^[a-z_][a-z0-9_]*$", max_length=60)
    label: str = Field(min_length=1, max_length=150)
    var_type: str = Field("text", pattern="^(text|date|money|number)$")
    required: bool = True
    position: int = 0


class TemplateIn(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_\-]{2,60}$")
    name: str = Field(min_length=3, max_length=150)
    kind: str = Field("contract", pattern="^(contract|letter)$")
    contract_type_id: uuid.UUID | None = None
    description: str = Field("", max_length=2000)
    body: str = Field(min_length=10, max_length=100_000)
    variables: list[VariableIO] = []
    is_active: bool = True


class TemplateOut(BaseModel):
    id: uuid.UUID
    key: str
    name: str
    kind: str
    contract_type_id: uuid.UUID | None
    description: str
    is_active: bool
    created_at: datetime
    variables: list[VariableIO] = []
    body: str | None = None
    clause_keys: list[str] = []


def _out(db: Session, t: Template, full: bool = False) -> TemplateOut:
    vs = db.scalars(select(TemplateVariable).where(TemplateVariable.template_id == t.id).order_by(TemplateVariable.position))
    return TemplateOut(
        id=t.id,
        key=t.key,
        name=t.name,
        kind=t.kind,
        contract_type_id=t.contract_type_id,
        description=t.description,
        is_active=t.is_active,
        created_at=t.created_at,
        variables=[VariableIO.model_validate(v) for v in vs],
        body=t.body if full else None,
        clause_keys=sorted(set(CLAUSE.findall(t.body))),
    )


def _get_template(db: Session, p: Principal, template_id: uuid.UUID) -> Template:
    t = db.get(Template, template_id)
    if t is None or t.tenant_id != p.tenant_id:
        raise not_found("Vorlage")
    return t


def _check_body(body: str, variables: list[VariableIO]) -> None:
    used = set(VAR.findall(body))
    declared = {v.name for v in variables}
    missing = used - declared
    if missing:
        raise AppError(422, "undeclared_variables", f"Nicht definierte Variablen: {', '.join(sorted(missing))}")


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(kind: str | None = None, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[TemplateOut]:
    q = select(Template).where(Template.tenant_id == p.tenant_id)
    if kind:
        q = q.where(Template.kind == kind)
    return [_out(db, t) for t in db.scalars(q.order_by(Template.name))]


@router.get("/templates/{template_id}", response_model=TemplateOut)
def get_template(template_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> TemplateOut:
    return _out(db, _get_template(db, p, template_id), full=True)


def _save_vars(db: Session, t: Template, variables: list[VariableIO]) -> None:
    db.execute(delete(TemplateVariable).where(TemplateVariable.template_id == t.id))
    for i, v in enumerate(variables):
        db.add(
            TemplateVariable(
                template_id=t.id, name=v.name, label=v.label, var_type=v.var_type, required=v.required, position=v.position or i
            )
        )


@router.post("/templates", response_model=TemplateOut, status_code=201)
def create_template(
    body: TemplateIn, request: Request, p: Principal = Depends(LEGAL_OR_ADMIN), db: Session = Depends(get_db)
) -> TemplateOut:
    _check_body(body.body, body.variables)
    if db.scalar(select(Template.id).where(Template.tenant_id == p.tenant_id, Template.key == body.key)):
        raise conflict("duplicate_key", "Dieser Schlüssel ist bereits vergeben.")
    t = Template(
        tenant_id=p.tenant_id,
        key=body.key,
        name=body.name,
        kind=body.kind,
        contract_type_id=body.contract_type_id,
        description=body.description,
        body=body.body,
        is_active=body.is_active,
    )
    db.add(t)
    db.flush()
    _save_vars(db, t, body.variables)
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="template.created",
        entity="template",
        entity_id=t.id,
        data={"name": t.name},
        request=request,
    )
    db.commit()
    return _out(db, t, full=True)


@router.put("/templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: uuid.UUID, body: TemplateIn, request: Request, p: Principal = Depends(LEGAL_OR_ADMIN), db: Session = Depends(get_db)
) -> TemplateOut:
    t = _get_template(db, p, template_id)
    _check_body(body.body, body.variables)
    t.key, t.name, t.kind, t.contract_type_id = body.key, body.name, body.kind, body.contract_type_id
    t.description, t.body, t.is_active = body.description, body.body, body.is_active
    _save_vars(db, t, body.variables)
    audit(db, tenant_id=p.tenant_id, actor_id=p.id, action="template.updated", entity="template", entity_id=t.id, request=request)
    db.commit()
    return _out(db, t, full=True)


class GenerateIn(BaseModel):
    values: dict[str, Any]
    title: str = Field(min_length=3, max_length=250)
    contract_id: uuid.UUID | None = None
    create_contract: bool = False
    department_id: uuid.UUID | None = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    title: str
    template_id: uuid.UUID | None
    template_name: str | None
    contract_id: uuid.UUID | None
    created_at: datetime
    created_by_name: str | None
    body: str | None = None
    values: dict[str, Any] = {}


def generate_document(
    db: Session, p: Principal, t: Template, values: dict[str, Any], title: str, contract_id: uuid.UUID | None
) -> GeneratedDocument:
    body = render(db, t, values)
    doc = GeneratedDocument(
        tenant_id=p.tenant_id,
        template_id=t.id,
        contract_id=contract_id,
        title=title,
        values={k: str(v) for k, v in values.items()},
        body=body,
        created_by=p.id,
    )
    db.add(doc)
    db.flush()
    return doc


@router.post("/templates/{template_id}/generate", response_model=DocumentOut, status_code=201)
def generate(
    template_id: uuid.UUID, body: GenerateIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> DocumentOut:
    from app.modules.contracts.router import _create, add_version

    t = _get_template(db, p, template_id)
    if not t.is_active:
        raise conflict("inactive", "Diese Vorlage ist deaktiviert.")
    if body.contract_id:
        get_visible(db, p, body.contract_id)
    doc = generate_document(db, p, t, body.values, body.title, body.contract_id)
    if body.create_contract:
        type_id = t.contract_type_id or db.scalar(select(ContractType.id).where(ContractType.tenant_id == p.tenant_id).limit(1))
        if type_id is None:
            raise conflict("no_type", "Keine Vertragsart vorhanden.")
        c = _create(db, p, ContractIn(title=body.title, type_id=type_id, department_id=body.department_id), request)
        pdf = render_pdf(body.title, doc.body, "Entwurf aus Vorlage · VertragsPilot")
        add_version(db, p, c, pdf, f"{t.key}-entwurf.pdf", "application/pdf", f"Aus Vorlage „{t.name}“ erzeugt")
        doc.contract_id = c.id
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="document.generated",
        entity="contract" if doc.contract_id else "template",
        entity_id=doc.contract_id or t.id,
        data={"template": t.name, "title": body.title},
        request=request,
    )
    db.commit()
    return _doc_out(db, doc, full=True)


def _doc_out(db: Session, d: GeneratedDocument, full: bool = False) -> DocumentOut:
    t = db.get(Template, d.template_id) if d.template_id else None
    u = db.get(User, d.created_by) if d.created_by else None
    return DocumentOut(
        id=d.id,
        title=d.title,
        template_id=d.template_id,
        template_name=t.name if t else None,
        contract_id=d.contract_id,
        created_at=d.created_at,
        created_by_name=u.name if u else None,
        body=d.body if full else None,
        values=d.values if full else {},
    )


def _get_doc(db: Session, p: Principal, doc_id: uuid.UUID) -> GeneratedDocument:
    d = db.get(GeneratedDocument, doc_id)
    if d is None or d.tenant_id != p.tenant_id:
        raise not_found("Dokument")
    if d.contract_id:
        get_visible(db, p, d.contract_id)
    elif d.created_by != p.id and p.role not in ("legal", "admin"):
        raise not_found("Dokument")
    return d


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(
    contract_id: uuid.UUID | None = None, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)
) -> list[DocumentOut]:
    from app.modules.contracts.access import visible_ids_subquery

    q = select(GeneratedDocument).where(GeneratedDocument.tenant_id == p.tenant_id)
    if contract_id:
        get_visible(db, p, contract_id)
        q = q.where(GeneratedDocument.contract_id == contract_id)
    else:
        q = q.where(or_(GeneratedDocument.contract_id.in_(visible_ids_subquery(p)), GeneratedDocument.created_by == p.id))
    return [_doc_out(db, d) for d in db.scalars(q.order_by(GeneratedDocument.created_at.desc()).limit(200))]


@router.get("/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> DocumentOut:
    return _doc_out(db, _get_doc(db, p, doc_id), full=True)


@router.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> Response:
    d = _get_doc(db, p, doc_id)
    return Response(
        render_pdf(d.title, d.body),
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="dokument.pdf"', "Content-Security-Policy": "sandbox"},
    )


# ----- clause library -----
class ClauseVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    version: int
    body: str
    status: str
    note: str
    created_at: datetime


class ClauseOut(BaseModel):
    id: uuid.UUID
    key: str
    title: str
    category: str
    current_version: int
    current_body: str
    updated_at: datetime
    versions: list[ClauseVersionOut] = []
    used_in: list[str] = []


class ClauseIn(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_\-]{2,60}$")
    title: str = Field(min_length=3, max_length=150)
    category: str = Field("", max_length=60)
    body: str = Field(min_length=10, max_length=20_000)


class ClauseVersionIn(BaseModel):
    body: str = Field(min_length=10, max_length=20_000)
    note: str = Field("", max_length=300)


def _clause_out(db: Session, cl: Clause, full: bool = False) -> ClauseOut:
    versions = db.scalars(select(ClauseVersion).where(ClauseVersion.clause_id == cl.id).order_by(ClauseVersion.version.desc())).all()
    cur = next((v for v in versions if v.version == cl.current_version), None)
    used = (
        [
            t.name
            for t in db.scalars(select(Template).where(Template.tenant_id == cl.tenant_id, Template.body.contains(f"[[clause:{cl.key}]]")))
        ]
        if full
        else []
    )
    return ClauseOut(
        id=cl.id,
        key=cl.key,
        title=cl.title,
        category=cl.category,
        current_version=cl.current_version,
        current_body=cur.body if cur else "",
        updated_at=versions[0].created_at if versions else cl.created_at,
        versions=[ClauseVersionOut.model_validate(v) for v in versions] if full else [],
        used_in=used,
    )


def _get_clause(db: Session, p: Principal, clause_id: uuid.UUID) -> Clause:
    cl = db.get(Clause, clause_id)
    if cl is None or cl.tenant_id != p.tenant_id:
        raise not_found("Klausel")
    return cl


@router.get("/clauses", response_model=list[ClauseOut])
def list_clauses(
    q: str | None = Query(None, max_length=100),
    category: str | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> list[ClauseOut]:
    stmt = select(Clause).where(Clause.tenant_id == p.tenant_id)
    if q:
        stmt = stmt.where(or_(Clause.title.ilike(f"%{q}%"), Clause.key.ilike(f"%{q}%")))
    if category:
        stmt = stmt.where(Clause.category == category)
    return [_clause_out(db, c) for c in db.scalars(stmt.order_by(Clause.category, Clause.title))]


@router.get("/clauses/{clause_id}", response_model=ClauseOut)
def get_clause(clause_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> ClauseOut:
    return _clause_out(db, _get_clause(db, p, clause_id), full=True)


@router.post("/clauses", response_model=ClauseOut, status_code=201)
def create_clause(body: ClauseIn, request: Request, p: Principal = Depends(LEGAL_OR_ADMIN), db: Session = Depends(get_db)) -> ClauseOut:
    if db.scalar(select(Clause.id).where(Clause.tenant_id == p.tenant_id, Clause.key == body.key)):
        raise conflict("duplicate_key", "Dieser Schlüssel ist bereits vergeben.")
    cl = Clause(tenant_id=p.tenant_id, key=body.key, title=body.title, category=body.category, current_version=1)
    db.add(cl)
    db.flush()
    db.add(ClauseVersion(clause_id=cl.id, version=1, body=body.body, status="approved", note="Erstfassung", created_by=p.id))
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="clause.created",
        entity="clause",
        entity_id=cl.id,
        data={"title": cl.title},
        request=request,
    )
    db.commit()
    return _clause_out(db, cl, full=True)


@router.post("/clauses/{clause_id}/versions", response_model=ClauseOut, status_code=201)
def new_clause_version(
    clause_id: uuid.UUID, body: ClauseVersionIn, request: Request, p: Principal = Depends(LEGAL_OR_ADMIN), db: Session = Depends(get_db)
) -> ClauseOut:
    cl = _get_clause(db, p, clause_id)
    latest = (
        db.scalar(select(ClauseVersion.version).where(ClauseVersion.clause_id == cl.id).order_by(ClauseVersion.version.desc()).limit(1))
        or 0
    )
    db.add(ClauseVersion(clause_id=cl.id, version=latest + 1, body=body.body, status="approved", note=body.note, created_by=p.id))
    old = db.scalar(select(ClauseVersion).where(ClauseVersion.clause_id == cl.id, ClauseVersion.version == cl.current_version))
    if old:
        old.status = "retired"
    cl.current_version = latest + 1
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="clause.versioned",
        entity="clause",
        entity_id=cl.id,
        data={"version": latest + 1},
        request=request,
    )
    db.commit()
    return _clause_out(db, cl, full=True)


@router.post("/clauses/{clause_id}/restore/{version}", response_model=ClauseOut)
def restore_clause_version(
    clause_id: uuid.UUID, version: int, request: Request, p: Principal = Depends(LEGAL_OR_ADMIN), db: Session = Depends(get_db)
) -> ClauseOut:
    cl = _get_clause(db, p, clause_id)
    v = db.scalar(select(ClauseVersion).where(ClauseVersion.clause_id == cl.id, ClauseVersion.version == version))
    if v is None:
        raise not_found("Fassung")
    cur = db.scalar(select(ClauseVersion).where(ClauseVersion.clause_id == cl.id, ClauseVersion.version == cl.current_version))
    if cur:
        cur.status = "retired"
    v.status = "approved"
    cl.current_version = version
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="clause.restored",
        entity="clause",
        entity_id=cl.id,
        data={"version": version},
        request=request,
    )
    db.commit()
    return _clause_out(db, cl, full=True)
