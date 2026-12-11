import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError

from app.api.errors import register_exception_handlers
from app.api.routes import customers, health, transfers
from app.application.interfaces.unit_of_work import UnitOfWork
from app.application.services.transfer_service import TransferService
from app.config import get_settings
from app.web.routes import router as web_router

BASE_DIR = Path(__file__).resolve().parent
logger = logging.getLogger("wiremit")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)


def _default_uow_factory() -> Callable[[], UnitOfWork]:
    from app.infrastructure.persistence.database import (
        make_engine,
        make_session_factory,
    )
    from app.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork

    factory = make_session_factory(make_engine(get_settings().database_url))
    return lambda: SqlAlchemyUnitOfWork(factory)


def _money(value) -> str:
    return f"{value:,.2f}"


def create_app(uow_factory: Callable[[], UnitOfWork] | None = None) -> FastAPI:
    """Application factory. Tests pass a fake/in-memory Unit of Work factory."""
    app = FastAPI(
        title="Wiremit Transfers Service",
        version="1.0.0",
        description="USD transfers service (Graduate Trainee practical). Demo only: no real money moves.",
        docs_url="/docs",
    )
    app.state.service = TransferService(uow_factory or _default_uow_factory())

    @asynccontextmanager
    async def verify_database(_app: FastAPI) -> AsyncGenerator[None]:
        try:
            app.state.service.ping()
            logger.info("Database connection established")
        except SQLAlchemyError as exc:
            logger.error(
                "Database connection failed during startup: %s: %s",
                exc.__class__.__name__,
                str(exc).splitlines()[0],
            )
        yield

    templates = Jinja2Templates(directory=str(BASE_DIR / "template"))
    templates.env.filters["money"] = _money
    templates.env.filters["dt"] = lambda d: d.strftime("%d %b %Y, %H:%M") if d else "-"
    app.state.templates = templates

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    register_exception_handlers(app)

    # REST API: paths exactly as in the brief, plus the same routes under /api.
    for router in (health.router, transfers.router, customers.router):
        app.include_router(router)
        app.include_router(router, prefix="/api", include_in_schema=False)
    app.include_router(web_router)
    return app


app = create_app()
