"""Upload -> text -> chunks + embeddings -> field suggestions with citations -> risk findings.

Runs in the worker (jobs table) or inline in tests. Nothing here changes the contract's confirmed data:
suggestions wait on the review screen until a person confirms them.
"""

import logging
import uuid
from datetime import timedelta

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.ai.budget import real_provider_allowed
from app.ai.chunking import chunk_pages
from app.ai.embeddings import embed
from app.ai.provider import ExtractionResult, get_provider
from app.ai.textextract import extract_text
from app.core import storage
from app.core.config import get_settings
from app.domain.risk import RuleInput, evaluate
from app.models import (
    AiUsage,
    Chunk,
    Contract,
    ContractFile,
    ContractType,
    ContractVersion,
    DocumentPage,
    Embedding,
    ExtractedField,
    ExtractionJob,
    FieldCitation,
    RiskFinding,
    RiskRule,
    Tenant,
    now,
)

log = logging.getLogger("vertragspilot.pipeline")


def enqueue(db: Session, contract: Contract, version: ContractVersion) -> ExtractionJob:
    job = ExtractionJob(tenant_id=contract.tenant_id, contract_id=contract.id, version_id=version.id, status="queued")
    db.add(job)
    db.flush()
    if get_settings().jobs_inline:
        process(db, job)
    return job


def index_pages(db: Session, contract: Contract, version: ContractVersion, pages: list[str]) -> None:
    db.execute(delete(DocumentPage).where(DocumentPage.version_id == version.id))
    db.execute(delete(Chunk).where(Chunk.version_id == version.id))
    for i, p in enumerate(pages, start=1):
        db.add(DocumentPage(version_id=version.id, page_no=i, text=p))
    chunks = chunk_pages(pages)
    rows = [
        Chunk(
            tenant_id=contract.tenant_id,
            contract_id=contract.id,
            version_id=version.id,
            page_no=c.page_no,
            ordinal=i,
            heading=c.heading,
            text=c.text,
        )
        for i, c in enumerate(chunks)
    ]
    db.add_all(rows)
    db.flush()
    if rows:
        vectors, model = embed([f"{r.heading}\n{r.text}" for r in rows])
        db.add_all(
            [Embedding(chunk_id=r.id, tenant_id=contract.tenant_id, model=model, vector=v) for r, v in zip(rows, vectors, strict=True)]
        )
    # Older versions of the same contract are no longer searchable (the current text wins).
    db.execute(delete(Chunk).where(Chunk.contract_id == contract.id, Chunk.version_id != version.id))


def store_suggestions(db: Session, contract: Contract, version: ContractVersion, result: ExtractionResult) -> None:
    # Decisions already taken by a person are kept (their log is append-only); only open suggestions are replaced.
    open_ids = select(ExtractedField.id).where(ExtractedField.version_id == version.id, ExtractedField.status.in_(("suggested", "missing")))
    db.execute(delete(FieldCitation).where(FieldCitation.field_id.in_(open_ids)))
    db.execute(delete(ExtractedField).where(ExtractedField.id.in_(open_ids)))
    decided = set(db.scalars(select(ExtractedField.key).where(ExtractedField.version_id == version.id)))
    for s in result.suggestions:
        if s.key in decided:
            continue
        f = ExtractedField(
            contract_id=contract.id,
            version_id=version.id,
            key=s.key,
            suggested_value=s.value,
            confidence=s.confidence,
            status="suggested" if s.value is not None else "missing",
        )
        db.add(f)
        db.flush()
        if s.value is not None and s.quote:
            db.add(FieldCitation(field_id=f.id, page_no=s.page_no, quote=s.quote, start_offset=s.start))


def run_risks(db: Session, contract: Contract, version: ContractVersion, pages: list[str]) -> int:
    ctype = db.get(ContractType, contract.type_id)
    fields: dict[str, tuple[str | None, str, int | None]] = {}
    for f in db.scalars(select(ExtractedField).where(ExtractedField.version_id == version.id)):
        cit = db.scalar(select(FieldCitation).where(FieldCitation.field_id == f.id))
        value = f.confirmed_value if f.status in ("confirmed", "corrected") else f.suggested_value
        fields[f.key] = (value, cit.quote if cit else "", cit.page_no if cit else None)
    rules = [
        RuleInput(str(r.id), r.kind, r.params, r.severity, r.message, list(r.contract_type_ids))
        for r in db.scalars(select(RiskRule).where(RiskRule.tenant_id == contract.tenant_id, RiskRule.is_active.is_(True)))
    ]
    findings = evaluate(
        rules, pages=pages, fields=fields, contract_type_id=str(contract.type_id), requires_dpa=bool(ctype and ctype.requires_dpa)
    )
    # Keep decisions already taken (accepted/resolved) for the same rule; replace open ones.
    db.execute(delete(RiskFinding).where(RiskFinding.contract_id == contract.id, RiskFinding.status == "open"))
    kept = {r for r in db.scalars(select(RiskFinding.rule_id).where(RiskFinding.contract_id == contract.id))}
    n = 0
    for fd in findings:
        if uuid.UUID(fd.rule_id) in kept:
            continue
        db.add(
            RiskFinding(
                tenant_id=contract.tenant_id,
                contract_id=contract.id,
                version_id=version.id,
                rule_id=uuid.UUID(fd.rule_id),
                severity=fd.severity,
                message=fd.message,
                quote=fd.quote,
                page_no=fd.page_no,
            )
        )
        n += 1
    return n


def pages_of(db: Session, version_id: uuid.UUID) -> list[str]:
    return list(db.scalars(select(DocumentPage.text).where(DocumentPage.version_id == version_id).order_by(DocumentPage.page_no)))


def process(db: Session, job: ExtractionJob, force_stub: bool = False) -> None:
    contract = db.get(Contract, job.contract_id)
    version = db.get(ContractVersion, job.version_id)
    if contract is None or version is None:
        job.status, job.error = "failed", "Vertrag oder Version fehlt"
        return
    job.status, job.started_at, job.attempts = "running", now(), job.attempts + 1
    try:
        file = db.get(ContractFile, version.file_id)
        assert file is not None
        job.stage = "text"
        extracted = extract_text(storage.load(file.storage_key), file.mime)
        version.page_count = len(extracted.pages)
        version.text_quality = extracted.quality
        job.stage = "index"
        index_pages(db, contract, version, extracted.pages)
        job.stage = "fields"
        allowed, _reason = real_provider_allowed(db, contract.tenant_id)
        provider = get_provider(force_stub=force_stub or not allowed)
        tenant = db.get(Tenant, contract.tenant_id)
        own = (tenant.name.split(" GmbH")[0],) if tenant else ()
        try:
            result = provider.extract(extracted.pages, own)
        except Exception as e:  # provider outage: fall back to rules so the person can still work
            log.warning("provider failed, falling back to rules: %s", e)
            result = get_provider(force_stub=True).extract(extracted.pages, own)
        job.provider = result.provider
        store_suggestions(db, contract, version, result)
        if result.provider != "stub":
            db.add(
                AiUsage(
                    tenant_id=contract.tenant_id,
                    purpose="extraction",
                    provider=result.provider,
                    model=result.model,
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    cost_microcents=result.cost_microcents,
                    note="; ".join(result.dropped)[:500],
                )
            )
        job.stage = "risks"
        db.flush()
        run_risks(db, contract, version, extracted.pages)
        if contract.status == "draft":
            contract.status = "in_review"
        job.status, job.finished_at, job.stage, job.error = "done", now(), "done", ""
    except Exception as e:
        log.exception("extraction failed")
        job.error = str(e)[:500]
        job.status = "failed" if job.attempts >= 3 else "queued"
        job.run_after = now() + timedelta(seconds=30 * job.attempts)


def claim_next(db: Session) -> ExtractionJob | None:
    row = db.execute(
        text(
            "SELECT id FROM extraction_jobs WHERE status = 'queued' AND (run_after IS NULL OR run_after <= now()) "
            "ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED"
        )
    ).first()
    return db.get(ExtractionJob, row[0]) if row else None
