import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_engine
from app.core.deps import SAFE_METHODS
from app.core.errors import install_error_handlers, problem
from app.modules.admin.router import router as admin
from app.modules.approvals.router import router as approvals
from app.modules.auth.router import router as auth
from app.modules.contracts.router import router as contracts
from app.modules.counterparties.router import router as counterparties
from app.modules.deadlines.router import router as deadlines
from app.modules.extraction.router import router as extraction
from app.modules.notifications.router import router as notifications
from app.modules.public.router import router as public
from app.modules.reports.router import router as reports
from app.modules.risks.router import router as risks
from app.modules.search.router import router as search
from app.modules.templates.router import router as templates

log = logging.getLogger("vertragspilot.http")


def create_app() -> FastAPI:
    s = get_settings()
    logging.basicConfig(level=s.log_level, format='{"t":"%(asctime)s","lvl":"%(levelname)s","log":"%(name)s","msg":"%(message)s"}')
    app = FastAPI(
        title="VertragsPilot API",
        version="1.0.0",
        description="Vertragsmanagement mit KI-gestützter Auswertung: Fristen, Freigaben, Risiken, Fragen mit Quellen.",
        docs_url="/api/docs" if s.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if s.app_env != "production" else None,
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def guard_and_log(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        # CSRF defence in depth (cookies are SameSite=Lax): state-changing requests must come from our own origin.
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") != s.public_origin.rstrip("/"):
                return problem(403, "bad_origin", "Anfrage von fremder Herkunft abgelehnt.")
        if int(request.headers.get("content-length") or 0) > (s.max_upload_mb + 1) * 1024 * 1024:
            return problem(413, "too_large", "Die Anfrage ist zu groß.")
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Cache-Control", "no-store")
        log.info(
            "%s %s %s %dms rid=%s", request.method, request.url.path, response.status_code, int((time.monotonic() - started) * 1000), rid
        )
        return response

    for r in (
        auth,
        contracts,
        extraction,
        deadlines,
        approvals,
        templates,
        risks,
        search,
        counterparties,
        reports,
        admin,
        notifications,
        public,
    ):
        app.include_router(r)

    @app.get("/api/health", tags=["health"])
    def health() -> JSONResponse:
        try:
            with get_engine().connect() as c:
                c.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse({"status": "degraded", "database": "down"}, status_code=503)
        return JSONResponse({"status": "ok", "database": "up", "llm": s.effective_llm_provider, "demo": s.demo_mode})

    return app


app = create_app()
