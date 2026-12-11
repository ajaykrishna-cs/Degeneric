"""FastAPI application factory."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from degeneric_api.api.routes import health
from degeneric_api.config import Settings, get_settings
from degeneric_api.core.errors import register_exception_handlers
from degeneric_api.core.logging import setup_logging
from degeneric_api.core.middleware import RequestContextMiddleware

logger = logging.getLogger(__name__)

DESCRIPTION = """\
Degeneric analyses a website's design and returns evidence-backed findings.

Phase 1 exposes service metadata only. Website ingestion, rendering and the
design analysis engine are not implemented yet.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests call this with their own settings."""
    current = settings or get_settings()
    setup_logging(current.log_level)

    app = FastAPI(
        title=current.app_name,
        version=current.version,
        description=DESCRIPTION,
        docs_url=None if current.is_production else "/docs",
        redoc_url=None,
    )
    app.state.settings = current
    # One settings object for the process, including the instance built for
    # tests: routes that depend on settings get this object.
    app.dependency_overrides[get_settings] = lambda: current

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

    logger.info("app_started", extra={"extra_fields": {"version": current.version}})
    return app


app = create_app()
