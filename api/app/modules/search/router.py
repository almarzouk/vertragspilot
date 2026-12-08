"""Full-text and semantic search plus questions with citations. Visibility is applied in SQL *before* ranking,
so passages from contracts a user may not open never reach the ranking, the model or the answer."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.ai.budget import real_provider_allowed
from app.ai.embeddings import embed, tokens
from app.ai.provider import Answer, Passage, expand_terms, get_provider
from app.core.audit import audit
from app.core.db import get_db
from app.core.deps import ANY_USER, Principal
from app.core.errors import AppError, not_found
from app.core.ratelimit import limiter
from app.models import AiUsage, Chunk, Contract, Embedding, QaCitation, QaMessage, QaSession
from app.modules.contracts.access import get_visible, visible_ids_subquery

router = APIRouter(prefix="/api/v1", tags=["search"])


def retrieve(
    db: Session,
    p: Principal,
    query: str,
    k: int = 12,
    contract_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> list[Passage]:
    """Hybrid retrieval: PostgreSQL full text (german) + vector similarity, merged by reciprocal rank fusion."""
    allowed = select(Contract.id).where(Contract.id.in_(visible_ids_subquery(p)))
    if contract_id:
        allowed = allowed.where(Contract.id == contract_id)
    if type_id:
        allowed = allowed.where(Contract.type_id == type_id)
    if department_id:
        allowed = allowed.where(Contract.department_id == department_id)
    terms = sorted({w for t in expand_terms([t for t in tokens(query) if len(t) > 2][:12]) for w in t.split() if w.isalnum()})[:20]
    ranks: dict[uuid.UUID, float] = {}
    if terms:
        tsq = func.to_tsquery("german", " | ".join(f"{t}:*" for t in terms))
        fts = (
            db.execute(
                select(Chunk.id)
                .where(Chunk.tenant_id == p.tenant_id, Chunk.contract_id.in_(allowed), Chunk.tsv.op("@@")(tsq))
                .order_by(func.ts_rank_cd(Chunk.tsv, tsq).desc())
                .limit(40)
            )
            .scalars()
            .all()
        )
        for i, cid in enumerate(fts):
            ranks[cid] = ranks.get(cid, 0) + 1 / (60 + i)
        # One short list per term, so a rare but decisive word ("unbeschränkt") is not drowned by a common one ("Haftung").
        for t in terms[:10]:
            one = func.to_tsquery("german", f"{t}:*")
            hits = (
                db.execute(
                    select(Chunk.id)
                    .where(Chunk.tenant_id == p.tenant_id, Chunk.contract_id.in_(allowed), Chunk.tsv.op("@@")(one))
                    .order_by(func.ts_rank_cd(Chunk.tsv, one).desc())
                    .limit(15)
                )
                .scalars()
                .all()
            )
            if 0 < len(hits) < 15:  # only selective terms get the bonus
                for i, cid in enumerate(hits):
                    ranks[cid] = ranks.get(cid, 0) + 1 / (60 + i)
    vec, _model = embed([query])
    sem = (
        db.execute(
            select(Embedding.chunk_id)
            .join(Chunk, Chunk.id == Embedding.chunk_id)
            .where(Embedding.tenant_id == p.tenant_id, Chunk.contract_id.in_(allowed))
            .order_by(Embedding.vector.cosine_distance(vec[0]))
            .limit(40)
        )
        .scalars()
        .all()
    )
    for i, cid in enumerate(sem):
        ranks[cid] = ranks.get(cid, 0) + 1 / (60 + i)
    top = sorted(ranks.items(), key=lambda x: -x[1])[:k]
    out = []
    for cid, score in top:
        ch = db.get(Chunk, cid)
        c = db.get(Contract, ch.contract_id) if ch else None
        if ch and c:
            body = ch.text if not ch.heading or ch.text.startswith(ch.heading) else f"{ch.heading}\n{ch.text}"
            out.append(Passage(str(ch.id), str(c.id), c.title, ch.page_no, body.strip(), score))
    return out


class SearchHit(BaseModel):
    contract_id: uuid.UUID
    contract_title: str
    contract_reference: str
    status: str
    page_no: int
    snippet: str
    score: float


@router.get("/search", response_model=list[SearchHit])
def search(
    q: str = Query(..., min_length=2, max_length=200),
    type_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    p: Principal = Depends(ANY_USER),
    db: Session = Depends(get_db),
) -> list[SearchHit]:
    passages = retrieve(db, p, q, k=30, type_id=type_id, department_id=department_id)
    seen: set[str] = set()
    hits = []
    for ps in passages:
        if ps.contract_id in seen:
            continue
        seen.add(ps.contract_id)
        c = db.get(Contract, uuid.UUID(ps.contract_id))
        assert c is not None
        hits.append(
            SearchHit(
                contract_id=c.id,
                contract_title=c.title,
                contract_reference=c.reference,
                status=c.status,
                page_no=ps.page_no,
                snippet=ps.text[:300],
                score=round(ps.score, 4),
            )
        )
    return hits


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    contract_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None


class CitationOut(BaseModel):
    n: int
    contract_id: uuid.UUID
    contract_title: str
    page_no: int
    quote: str


class AnswerOut(BaseModel):
    session_id: uuid.UUID | None
    message_id: uuid.UUID | None
    answer: str
    grounded: bool
    provider: str
    citations: list[CitationOut]


def _cits(db: Session, a: Answer) -> list[CitationOut]:
    out = []
    for i, c in enumerate(a.citations, start=1):
        ct = db.get(Contract, uuid.UUID(c.contract_id))
        out.append(
            CitationOut(n=i, contract_id=uuid.UUID(c.contract_id), contract_title=ct.title if ct else "", page_no=c.page_no, quote=c.quote)
        )
    return out


@router.post("/qa", response_model=AnswerOut)
def ask(body: AskIn, request: Request, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> AnswerOut:
    if not limiter.hit(f"qa:{p.id}", 20):
        raise AppError(429, "rate_limited", "Zu viele Fragen in kurzer Zeit. Bitte einen Moment warten.")
    if body.contract_id:
        get_visible(db, p, body.contract_id)
    passages = retrieve(db, p, body.question, k=10, contract_id=body.contract_id)
    allowed, _ = real_provider_allowed(db, p.tenant_id)
    # Demo accounts never trigger a paid model call; their answers come from the deterministic provider.
    provider = get_provider(force_stub=p.is_demo or not allowed)
    lang = p.user.locale if p.user.locale in ("de", "en") else "de"
    try:
        answer = provider.answer(body.question, passages, lang)
    except Exception:
        answer = get_provider(force_stub=True).answer(body.question, passages, lang)
    cits = _cits(db, answer)
    if p.is_demo:  # read-only: nothing is stored for demo accounts
        return AnswerOut(
            session_id=None, message_id=None, answer=answer.text, grounded=answer.grounded, provider=answer.provider, citations=cits
        )
    sess = db.get(QaSession, body.session_id) if body.session_id else None
    if sess is None or sess.user_id != p.id:
        sess = QaSession(tenant_id=p.tenant_id, user_id=p.id, title=body.question[:250], contract_id=body.contract_id)
        db.add(sess)
        db.flush()
    db.add(QaMessage(session_id=sess.id, role="user", content=body.question))
    msg = QaMessage(session_id=sess.id, role="assistant", content=answer.text, grounded=answer.grounded, provider=answer.provider)
    db.add(msg)
    db.flush()
    for c in answer.citations:
        db.add(
            QaCitation(
                message_id=msg.id, contract_id=uuid.UUID(c.contract_id), chunk_id=uuid.UUID(c.chunk_id), page_no=c.page_no, quote=c.quote
            )
        )
    if answer.provider != "stub":
        db.add(
            AiUsage(
                tenant_id=p.tenant_id,
                user_id=p.id,
                purpose="qa",
                provider=answer.provider,
                model="chat",
                input_tokens=answer.input_tokens,
                output_tokens=answer.output_tokens,
                cost_microcents=answer.cost_microcents,
            )
        )
    audit(
        db,
        tenant_id=p.tenant_id,
        actor_id=p.id,
        action="qa.asked",
        entity="qa_session",
        entity_id=sess.id,
        data={"grounded": answer.grounded, "citations": len(cits)},
        request=request,
    )
    db.commit()
    return AnswerOut(
        session_id=sess.id, message_id=msg.id, answer=answer.text, grounded=answer.grounded, provider=answer.provider, citations=cits
    )


class SessionOut(BaseModel):
    id: uuid.UUID
    title: str
    contract_id: uuid.UUID | None
    created_at: datetime


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    grounded: bool
    created_at: datetime
    citations: list[CitationOut]


@router.get("/qa/sessions", response_model=list[SessionOut])
def sessions(p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[SessionOut]:
    rows = db.scalars(select(QaSession).where(QaSession.user_id == p.id).order_by(QaSession.created_at.desc()).limit(50))
    return [SessionOut(id=s.id, title=s.title, contract_id=s.contract_id, created_at=s.created_at) for s in rows]


@router.get("/qa/sessions/{session_id}", response_model=list[MessageOut])
def session_messages(session_id: uuid.UUID, p: Principal = Depends(ANY_USER), db: Session = Depends(get_db)) -> list[MessageOut]:
    s = db.get(QaSession, session_id)
    if s is None or s.user_id != p.id:
        raise not_found("Verlauf")
    out = []
    visible = set(db.scalars(visible_ids_subquery(p)))
    for m in db.scalars(select(QaMessage).where(QaMessage.session_id == s.id).order_by(QaMessage.created_at)):
        cits = []
        for i, c in enumerate(db.scalars(select(QaCitation).where(QaCitation.message_id == m.id)), start=1):
            if c.contract_id not in visible:  # access may have been withdrawn since
                continue
            ct = db.get(Contract, c.contract_id)
            cits.append(
                CitationOut(n=i, contract_id=c.contract_id, contract_title=ct.title if ct else "", page_no=c.page_no, quote=c.quote)
            )
        out.append(MessageOut(id=m.id, role=m.role, content=m.content, grounded=m.grounded, created_at=m.created_at, citations=cits))  # type: ignore[arg-type]
    return out


_ = text
