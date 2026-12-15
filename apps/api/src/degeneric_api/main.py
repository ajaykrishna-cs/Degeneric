"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from degeneric_api.api.routes import (
    health,
    improvement,
    ingestion,
    multi_analysis,
    screenshots,
)
from degeneric_api.config import Settings, get_settings
from degeneric_api.core.errors import register_exception_handlers
from degeneric_api.core.logging import setup_logging
from degeneric_api.core.middleware import (
    RateLimitMiddleware,
    RequestBodyLimitMiddleware,
    RequestContextMiddleware,
)
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.screenshot.service import ScreenshotService

logger = logging.getLogger(__name__)

DESCRIPTION = """\
Degeneric analyses a website's design and returns evidence-backed findings.

The API renders a public website at desktop and mobile sizes, returns
metadata, screenshots, structure and computed styles, and analyses those
measurements into evidence-backed design findings. A separate intelligence
layer interprets the findings in context and returns recommendations that
cite them. The deterministic rules always produce a report; a model provider
is optional and validated before its text is shown.
"""


def create_app(
    settings: Settings | None = None,
    ingestion_service: IngestionService | None = None,
    screenshot_service: ScreenshotService | None = None,
) -> FastAPI:
    """Build the app. Tests call this with their own settings and services."""
    current = settings or get_settings()
    setup_logging(current.log_level)
    if current.is_production and current.allow_private_network:
        logger.warning("allow_private_network_enabled_in_production")
    if current.is_production and not current.chromium_sandbox:
        logger.warning("chromium_sandbox_disabled_in_production")
    service = ingestion_service or IngestionService(current)
    shots = screenshot_service or ScreenshotService(current)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        # Tests may pass services with their own lifetime; shutdown is idempotent.
        service.shutdown()
        shots.shutdown()

    app = FastAPI(
        title=current.app_name,
        version=current.version,
        description=DESCRIPTION,
        docs_url=None if current.is_production else "/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = current
    app.state.ingestion_service = service
    app.state.screenshot_service = shots
    # One settings object for the process, including the instance built for
    # tests: routes that depend on settings get this object.
    app.dependency_overrides[get_settings] = lambda: current

    # Order matters: RequestContext is outermost, then CORS so error responses
    # keep CORS headers, then the rate limit, then the body limit next to the app.
    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_bytes=current.max_request_body_mb * 1024 * 1024,
    )
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=current.rate_limit_requests,
        window_seconds=current.rate_limit_window_seconds,
        trust_proxy_headers=current.trust_proxy_headers,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=current.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(improvement.router)
    app.include_router(ingestion.router)
    app.include_router(multi_analysis.router)
    app.include_router(screenshots.router)

    logger.info("app_started", extra={"extra_fields": {"version": current.version}})
    return app


app = create_app()
