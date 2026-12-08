"""RFC 9457 problem details with a machine-readable `code` for every error."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM = "application/problem+json"

_TITLES = {
    400: "Ungültige Anfrage",
    401: "Nicht angemeldet",
    402: "Budget erschöpft",
    403: "Keine Berechtigung",
    404: "Nicht gefunden",
    409: "Konflikt",
    413: "Datei zu groß",
    415: "Dateityp nicht unterstützt",
    422: "Eingaben prüfen",
    429: "Zu viele Anfragen",
}


class AppError(Exception):
    def __init__(self, status: int, code: str, detail: str, errors: list[dict[str, Any]] | None = None):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors or []


def not_found(what: str = "Eintrag") -> AppError:
    return AppError(404, "not_found", f"{what} wurde nicht gefunden.")


def forbidden(detail: str = "Für diese Aktion fehlt die Berechtigung.", code: str = "forbidden") -> AppError:
    return AppError(403, code, detail)


def conflict(code: str, detail: str) -> AppError:
    return AppError(409, code, detail)


def problem(status: int, code: str, detail: str, errors: list[dict[str, Any]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {
        "type": f"https://vertragspilot.example/problems/{code}",
        "title": _TITLES.get(status, "Fehler"),
        "status": status,
        "detail": detail,
        "code": code,
    }
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return problem(exc.status, exc.code, exc.detail, exc.errors)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"location": ".".join(str(p) for p in e["loc"]), "message": str(e["msg"]).removeprefix("Value error, ")}
            for e in exc.errors()
        ]
        return problem(422, "validation_failed", "Bitte die markierten Felder prüfen.", errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return problem(exc.status_code, code, str(exc.detail))
