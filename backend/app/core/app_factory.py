import logging
import os
import time
from contextlib import asynccontextmanager

import lfd_errors
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from lfd_api import RateLimit, Rule, bearer_user
from lfd_api.errors import add_error_handlers
from lfd_api.server import add_health_routes, is_development
from lfd_app_check import AppCheck
from lfd_llm.router import add_limit_handler

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import check_connection, init_db
from app.core.security import verify_token

logger = logging.getLogger(__name__)

API_VERSION = os.getenv("API_VERSION", "0.1.0")
IS_DEVELOPMENT = is_development(settings.environment)

# App Check: prefixes that cost money or invite abuse when scripted, rejected without a valid
# token once APP_CHECK_ENFORCE=1 is set. The app has no web build, so nothing tokenless calls them.
APP_CHECK_ENFORCE = [
    "/api/v1/assistant/ask",  # an OpenAI answer per request
    "/api/v1/auth/upload-profile-image",  # an upload stored in the media bucket
    "/api/v1/sites/field/ensure",  # queues site generation at any coordinate, no sign-in needed
]
# Not called by the app: never checked nor counted, so the counts are about the app alone.
APP_CHECK_EXEMPT = [
    "/api/v1/admin",  # the web admin (lfd-admin gateway, game config) and image syncs (sync secret)
    "/api/v1/internal",  # the platform's AI usage charts (LFD_USAGE_KEY)
    "/media",  # card art and avatars, read by image widgets and the Tree of Dinosaurs' resizer
    "/privacy",  # the legal pages linked from the stores
    "/terms",
    "/delete-account",
    "/delete-data",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.features.field.application.field_site_logging import _configure_logger

    _configure_logger()
    init_db()
    _ensure_game_config_seeded()
    import asyncio

    from app.core.media import start_cache

    await asyncio.to_thread(start_cache)
    yield


def _ensure_game_config_seeded() -> None:
    """Publish the bundled control board on a fresh database.

    Never fatal: the provider falls back to the bundled YAML, so a seed failure
    degrades config editing, not the API.
    """
    from app.features.game_config.application import ensure_seeded

    try:
        ensure_seeded()
    except Exception:  # noqa: BLE001 - startup must not depend on this
        logger.exception("game_config seed on startup failed; serving bundled YAML")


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
            from app.features.game_config.provider import get_active_snapshot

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

    # Errors as {detail, type}; a full pool or a dropped connection answers 503 so the app retries.
    add_error_handlers(app, development=IS_DEVELOPMENT, database_errors=True, report=lfd_errors.capture)
    # A spent AI budget (the user's or the app's) answers 429 with retry_after.
    add_limit_handler(app)

    # Request limits per caller (shared/api/SPEC.md); added before CORS so a 429 still has CORS headers.
    app.add_middleware(
        RateLimit,
        default=Rule("", 300, 60),
        rules=[
            Rule("/api/v1/assistant/ask", 10),  # each answer costs AI
            Rule("/api/v1/analytics/events", 60),  # batches of events from the phone
        ],
        key=bearer_user(verify_token),
    )
    # App Check (shared/app_check/SPEC.md): every app request is counted (valid, missing,
    # invalid; an hourly "App Check" log line). Only with APP_CHECK_ENFORCE=1 do the enforced
    # prefixes answer 403 app_check_failed without a valid token. Inside CORS, like RateLimit.
    app.add_middleware(AppCheck, enforce=APP_CHECK_ENFORCE, exempt=APP_CHECK_EXEMPT)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    _register_game_config_version_header(app)

    add_health_routes(app, "Mesozoica API", check_connection=check_connection)

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    # Daily OpenAI usage for the learnfromdata platform's charts (LFD_USAGE_KEY).
    from lfd_llm.router import usage_router

    from app.core.llm import get_llm

    app.include_router(usage_router(get_llm().store, app="mesozoica"), prefix=settings.api_v1_prefix)

    from app.legal.pages import register_legal_routes

    register_legal_routes(app)

    from app.core.media import mount_media

    mount_media(app)

    return app
