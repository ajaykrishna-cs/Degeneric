"""Centralised error handling.

Every failure leaves the API in the same JSON shape:

    {"error": {"code": "SOME_CODE", "message": "...", "details": ...},
     "request_id": "..."}

Codes are stable strings. The frontend maps codes to messages, so a code must
never be renamed without a version bump.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from degeneric_api.core.logging import request_id_var

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected, well-described failure."""

    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str, *, details: object | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ValidationFailedError(AppError):
    status_code = 422
    code = "VALIDATION_FAILED"


class UnsupportedInputError(AppError):
    status_code = 400
    code = "UNSUPPORTED_INPUT"


class TargetBlockedError(AppError):
    """The address resolves to a destination ingestion must not reach."""

    status_code = 400
    code = "TARGET_BLOCKED"


class TargetUnreachableError(AppError):
    """DNS, TLS, connection or navigation failed."""

    status_code = 422
    code = "TARGET_UNREACHABLE"


class TargetTimeoutError(AppError):
    """The render did not finish within the configured limit."""

    status_code = 504
    code = "TARGET_TIMEOUT"


class RenderFailedError(AppError):
    """The browser could not complete the capture."""

    status_code = 502
    code = "RENDER_FAILED"


class IngestionNotReadyError(AppError):
    """The result was requested before the job completed."""

    status_code = 409
    code = "INGESTION_NOT_READY"


class IngestionFailedError(AppError):
    """The result was requested for a job that failed."""

    status_code = 409
    code = "INGESTION_FAILED"


class UnsupportedImageError(AppError):
    """The upload is not a supported image format."""

    status_code = 400
    code = "UNSUPPORTED_IMAGE"


class ImageDecodeError(AppError):
    """The bytes could not be decoded as an image, or the image is too small."""

    status_code = 422
    code = "IMAGE_INVALID"


class ImageTooLargeError(AppError):
    """The image is over a hard limit on bytes, width, height or pixels."""

    status_code = 413
    code = "IMAGE_TOO_LARGE"


class TooManyRequestsError(AppError):
    """Too many jobs are queued or too many requests arrived at once."""

    status_code = 429
    code = "TOO_MANY_REQUESTS"


class ScreenshotNotReadyError(AppError):
    """The screenshot report was requested before the analysis finished."""

    status_code = 409
    code = "SCREENSHOT_NOT_READY"


class ScreenshotUnavailableError(AppError):
    """The upload finished but no analysis could be built for it."""

    status_code = 409
    code = "SCREENSHOT_UNAVAILABLE"


class AnalysisUnavailableError(AppError):
    """The capture completed but its design analysis could not be built."""

    status_code = 409
    code = "ANALYSIS_UNAVAILABLE"


class IntelligenceUnavailableError(AppError):
    """The capture completed but its intelligence report could not be built."""

    status_code = 409
    code = "INTELLIGENCE_UNAVAILABLE"


def _body(code: str, message: str, details: object | None = None) -> dict[str, object]:
    error: dict[str, object] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error, "request_id": request_id_var.get()}


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the error handlers to an app instance."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "app_error",
            extra={"extra_fields": {"code": exc.code, "path": request.url.path}},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {"location": list(err.get("loc", [])), "message": err.get("msg", "invalid")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_body("VALIDATION_FAILED", "Request validation failed.", details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return JSONResponse(status_code=exc.status_code, content=_body(code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"extra_fields": {"path": request.url.path}})
        return JSONResponse(
            status_code=500,
            content=_body("INTERNAL_ERROR", "An unexpected error occurred."),
        )
