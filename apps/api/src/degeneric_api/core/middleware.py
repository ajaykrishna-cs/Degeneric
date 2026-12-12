"""Request-scoped middleware."""

import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from degeneric_api.core.logging import request_id_var

logger = logging.getLogger("degeneric.request")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assign a request id, log one line per request and echo the id back.

    An inbound ``X-Request-ID`` is kept only if it looks safe; otherwise a new
    id is generated. The id appears in logs, error bodies and the response
    header.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if incoming.isalnum() and len(incoming) <= 64 else uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "duration_ms": duration_ms,
                        "response_status": response.status_code if response is not None else None,
                    }
                },
            )
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response
