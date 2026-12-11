import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import SQLAlchemyError

from app.api.errors import register_exception_handlers
from app.api.routes import customers, health, transfers
from app.api.security import SecurityHeadersMiddleware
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
        title="Wiremit Transfers API",
        version="1.0.0",
        description="API for managing Wiremit customer transfers. Demo only: no real money moves.",
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    app.state.service = TransferService(uow_factory or _default_uow_factory())

    @app.get("/docs", include_in_schema=False, response_class=HTMLResponse)
    async def custom_swagger_ui() -> HTMLResponse:
        swagger_html = get_swagger_ui_html(
            openapi_url=app.openapi_url,
            title="Wiremit | API Documentation",
            swagger_ui_parameters={
                "deepLinking": True,
                "displayRequestDuration": True,
                "filter": True,
                "persistAuthorization": True,
                "docExpansion": "none",
                "defaultModelsExpandDepth": 1,
            },
        )
        styles = """
        <style>
            body {
                margin: 0;
                background: #fafaf7;
                font-family: "Inter", "Segoe UI", system-ui, sans-serif;
            }
            .wiremit-navigation {
                position: sticky;
                top: 0;
                z-index: 9999;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 20px;
                padding: 14px 28px;
                color: #fff;
                background: #082f34;
                box-shadow: 0 2px 12px rgba(8, 47, 52, .16);
            }
            .wiremit-brand {
                display: flex;
                align-items: center;
                gap: 12px;
                min-width: 0;
            }
            .wiremit-mark {
                width: 25px;
                height: 25px;
                flex: 0 0 25px;
                border: 3px solid #10c928;
                border-radius: 50%;
                box-shadow: inset 0 0 0 5px #082f34, inset 0 0 0 8px #10c928;
            }
            .wiremit-wordmark {
                color: #fff;
                font-size: 17px;
                font-weight: 800;
                letter-spacing: 1px;
            }
            .wiremit-portal {
                display: flex;
                flex-direction: column;
                border-left: 1px solid rgba(255, 255, 255, .28);
                padding-left: 14px;
                line-height: 1.35;
            }
            .wiremit-portal strong {
                font-size: 14px;
            }
            .wiremit-portal small {
                color: #c5d6d5;
                font-size: 12px;
            }
            .wiremit-navigation a {
                flex: 0 0 auto;
                padding: 9px 14px;
                border-radius: 8px;
                color: #082f34;
                background: #10c928;
                font-size: 13px;
                font-weight: 700;
                text-decoration: none;
            }
            .wiremit-navigation a:hover {
                background: #24dc3d;
            }
            .swagger-ui {
                padding: 12px 20px 36px;
            }
            .swagger-ui .topbar {
                display: none;
            }
            @media (max-width: 600px) {
                .wiremit-navigation {
                    align-items: flex-start;
                    padding: 12px 14px;
                }
                .wiremit-brand {
                    gap: 8px;
                }
                .wiremit-portal {
                    padding-left: 9px;
                }
                .wiremit-portal small {
                    max-width: 150px;
                }
                .wiremit-navigation a {
                    padding: 8px 10px;
                    font-size: 12px;
                }
            }
        </style>
        """
        navigation = """
        <header class="wiremit-navigation">
            <div class="wiremit-brand">
                <span class="wiremit-mark" aria-hidden="true"></span>
                <strong class="wiremit-wordmark">WIREMIT</strong>
                <span class="wiremit-portal">
                    <strong>Developer Portal · v1</strong>
                    <small>Transfers API · Interactive documentation</small>
                </span>
            </div>
            <a href="/">&#8592; Back to Dashboard</a>
        </header>
        """
        html = swagger_html.body.decode("utf-8")
        html = html.replace("</head>", f"{styles}</head>", 1)
        html = html.replace("<body>", f"<body>{navigation}", 1)
        return HTMLResponse(content=html)

    @app.get("/redoc", include_in_schema=False, response_class=HTMLResponse)
    async def custom_redoc() -> HTMLResponse:
        return get_redoc_html(
            openapi_url=app.openapi_url,
            title="Wiremit | API Reference",
        )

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

    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Request-ID"],
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        is_production=settings.is_production,
    )

    # REST API: paths exactly as in the brief, plus the same routes under /api.
    for router in (health.router, transfers.router, customers.router):
        app.include_router(router)
        app.include_router(router, prefix="/api", include_in_schema=False)
    app.include_router(web_router)
    return app


app = create_app()
