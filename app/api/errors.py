import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.application.errors import ConflictError, InvalidTransferError, NotFoundError

log = logging.getLogger("wiremit")


def wants_html(request: Request) -> bool:
    path = request.url.path
    if path.startswith(("/ui", "/dashboard", "/static")) or path == "/":
        return True
    return "text/html" in request.headers.get("accept", "") and not path.startswith(("/api", "/transfers", "/customers", "/health"))


def _render_error(request: Request, status: int, title: str, message: str):
    return request.app.state.templates.TemplateResponse(
        request, f"pages/errors/{404 if status == 404 else 500}.html",
        {"title": title, "message": message}, status_code=status,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(NotFoundError)
    async def not_found(request: Request, exc: NotFoundError):
        if wants_html(request):
            return _render_error(request, 404, "Not found", str(exc))
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(StarletteHTTPException)
    async def http_exc(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404 and wants_html(request):
            return _render_error(request, 404, "Page not found", "That page does not exist.")
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(InvalidTransferError)
    async def invalid(request: Request, exc: InvalidTransferError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def conflict(request: Request, exc: ConflictError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError):
        # The brief asks for 400 (not FastAPI's default 422) with a clear message.
        parts = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path"))
            parts.append(f"{loc}: {err['msg']}" if loc else err["msg"])
        return JSONResponse(status_code=400, content={"detail": "; ".join(parts) or "Invalid request."})

    @app.exception_handler(SQLAlchemyError)
    async def db_error(request: Request, exc: SQLAlchemyError):
        log.error(
            "Database error: %s %s - %s",
            request.method,
            request.url.path,
            exc.__class__.__name__,
        )
        log.debug("Database error detail", exc_info=exc)
        if wants_html(request):
            return _render_error(request, 503, "Service unavailable", "The database is temporarily unavailable.")
        return JSONResponse(status_code=503, content={"detail": "Database error. Please try again later."})

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.error(
            "Unhandled error: %s %s - %s",
            request.method,
            request.url.path,
            exc.__class__.__name__,
        )
        log.debug("Unhandled error detail", exc_info=exc)
        if wants_html(request):
            return _render_error(request, 500, "Something went wrong", "An unexpected error occurred.")
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})
