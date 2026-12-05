import logging
import os
import time
import traceback
from contextlib import asynccontextmanager

import lfd_errors
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError, TimeoutError as SATimeoutError

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import check_connection, init_db
from app.core.exceptions import MesozoicaException, NotFoundError, ValidationError

logger = logging.getLogger(__name__)

API_VERSION = os.getenv("API_VERSION", "0.1.0")
IS_DEVELOPMENT = settings.environment.lower() in ("development", "dev", "local")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.services.field_service.field_site_logging import _configure_logger

    _configure_logger()
    init_db()
    _ensure_game_config_seeded()
    yield


def _ensure_game_config_seeded() -> None:
    """Publish the bundled control board on a fresh database.

    Never fatal: the provider falls back to the bundled YAML, so a seed failure
    degrades config editing, not the API.
    """
    from app.services.game_config_service import ensure_seeded

    try:
        ensure_seeded()
    except Exception:  # noqa: BLE001 - startup must not depend on this
        logger.exception("game_config seed on startup failed; serving bundled YAML")


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        logger.error("Validation error on %s %s: %s", request.method, request.url.path, exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": exc.errors()},
        )

    @app.exception_handler(MesozoicaException)
    async def mesozoica_exception_handler(request: Request, exc: MesozoicaException):
        if isinstance(exc, ValidationError):
            status_code = status.HTTP_400_BAD_REQUEST
        elif isinstance(exc, NotFoundError):
            status_code = status.HTTP_404_NOT_FOUND
        else:
            status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

        logger.warning(
            "Application exception on %s %s: %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
            exc,
        )
        return JSONResponse(
            status_code=status_code,
            content={"detail": str(exc), "type": type(exc).__name__},
        )

    @app.exception_handler(SATimeoutError)
    async def sqlalchemy_timeout_handler(request: Request, exc: SATimeoutError):
        logger.error(
            "DB pool exhausted on %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": (
                    "Database connection pool exhausted — too many concurrent "
                    "requests. Wait a moment and try again."
                ),
                "type": "DatabasePoolTimeout",
            },
        )

    @app.exception_handler(OperationalError)
    async def sqlalchemy_operational_handler(
        request: Request, exc: OperationalError
    ):
        logger.error(
            "DB operational error on %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
        detail = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
        # Statement timeout / SSL drop — tell the client to retry rather than 500.
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": (
                    "Database temporarily unavailable. "
                    f"{detail[:180]}"
                ),
                "type": "DatabaseOperationalError",
            },
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled exception on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        lfd_errors.capture(exc)
        if IS_DEVELOPMENT:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "detail": str(exc),
                    "type": type(exc).__name__,
                    "traceback": traceback.format_exc(),
                },
            )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An internal server error occurred.",
                "type": "InternalServerError",
            },
        )


GAME_CONFIG_VERSION_HEADER = "X-Game-Config-Version"
_DIVERGENCE_LOG_INTERVAL_S = 60.0
_last_divergence_log_at = 0.0


def _register_game_config_version_header(app: FastAPI) -> None:
    """Stamp the active config version on API responses and log client drift.

    The server is authoritative for every gameplay outcome, so a stale client
    only affects display and prediction. This is visibility, not enforcement —
    acting on divergence is deliberately left for later.
    """

    @app.middleware("http")
    async def game_config_version_header(request: Request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith(settings.api_v1_prefix):
            return response
        try:
            from app.core.game_config_provider import get_active_snapshot

            active = get_active_snapshot().version
        except Exception:  # noqa: BLE001 - never break a response over a header
            return response

        response.headers[GAME_CONFIG_VERSION_HEADER] = str(active)

        sent = request.headers.get(GAME_CONFIG_VERSION_HEADER)
        if sent and sent.isdigit() and int(sent) != active:
            global _last_divergence_log_at
            now = time.monotonic()
            if now - _last_divergence_log_at > _DIVERGENCE_LOG_INTERVAL_S:
                _last_divergence_log_at = now
                logger.info(
                    "game_config client version drift: client=%s active=%s path=%s",
                    sent,
                    active,
                    request.url.path,
                )
        return response


def create_app() -> FastAPI:
    lfd_errors.init(settings.sentry_dsn, app="mesozoica-api", environment=settings.environment)
    app = FastAPI(
        title="Mesozoica API",
        version=API_VERSION,
        lifespan=lifespan,
    )

    _register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _register_game_config_version_header(app)

    @app.get("/")
    async def root():
        return {
            "message": "Mesozoica API",
            "status": "running",
            "docs": {"swagger": "/docs", "redoc": "/redoc"},
        }

    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/ready")
    async def ready():
        ok, message = await check_connection()
        if not ok:
            raise HTTPException(status_code=503, detail=message)
        return {"status": "ready"}

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    # Daily OpenAI usage for the learnfromdata platform's charts (LFD_USAGE_KEY).
    from lfd_llm.router import usage_router

    from app.core.llm import get_llm

    app.include_router(usage_router(get_llm().store, app="mesozoica"), prefix=settings.api_v1_prefix)

    from app.legal.pages import register_legal_routes

    register_legal_routes(app)

    images_dir = settings.resolved_dinosaur_images_dir
    images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media/dinosaurs",
        StaticFiles(directory=str(images_dir)),
        name="dinosaur-images",
    )

    fossil_images_dir = settings.resolved_fossil_images_dir
    fossil_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media/fossils",
        StaticFiles(directory=str(fossil_images_dir)),
        name="fossil-images",
    )

    site_type_images_dir = settings.resolved_site_type_images_dir
    site_type_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media/site-types",
        StaticFiles(directory=str(site_type_images_dir)),
        name="site-type-images",
    )

    tool_images_dir = settings.resolved_tool_images_dir
    tool_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media/tools",
        StaticFiles(directory=str(tool_images_dir)),
        name="tool-images",
    )

    user_images_dir = settings.resolved_user_images_dir
    user_images_dir.mkdir(parents=True, exist_ok=True)
    app.mount(
        "/media/users",
        StaticFiles(directory=str(user_images_dir)),
        name="user-images",
    )

    return app
