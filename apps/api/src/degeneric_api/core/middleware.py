"""Request-scoped middleware."""

import json
import logging
import math
import threading
import time
from collections import deque
from ipaddress import ip_address
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from degeneric_api.core.logging import request_id_var

logger = logging.getLogger("degeneric.request")


async def _send_json_error(
    send: object, status_code: int, code: str, message: str
) -> None:
    """Send a small error envelope from a raw ASGI middleware."""
    payload = {
        "error": {"code": code, "message": message},
        "request_id": request_id_var.get(),
    }
    body = json.dumps(payload, ensure_ascii=True).encode("ascii")
    await send(  # type: ignore[operator]
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send(  # type: ignore[operator]
        {"type": "http.response.body", "body": body}
    )


class _BodyTooLarge(Exception):
    """Internal signal when a streamed request body passes the byte budget."""


class RequestBodyLimitMiddleware:
    """Reject request bodies over a byte budget before a route can buffer them.

    The check uses the declared Content-Length when present, then counts the
    bytes actually received. It runs on the raw ASGI receive channel, so it does
    not buffer the body or depend on the route reading it first.
    """

    def __init__(self, app: object, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict, receive: object, send: object) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)  # type: ignore[operator]
            return

        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    declared = int(value)
                except ValueError:
                    break
                if declared > self.max_bytes:
                    await _send_json_error(
                        send,
                        413,
                        "REQUEST_TOO_LARGE",
                        "The request body is too large.",
                    )
                    return
                break

        received = 0
        response_started = False

        async def limited_receive() -> dict:
            nonlocal received
            message = await receive()  # type: ignore[operator]
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLarge
            return message

        async def tracked_send(message: dict) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)  # type: ignore[operator]

        try:
            await self.app(scope, limited_receive, tracked_send)  # type: ignore[operator]
        except _BodyTooLarge:
            if response_started:
                raise
            await _send_json_error(
                send,
                413,
                "REQUEST_TOO_LARGE",
                "The request body is too large.",
            )


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit mutating requests per client in a fixed window.

    In-memory and per instance. The single-instance deployment makes this
    useful; add an edge limit as well for public traffic. GET requests such as
    health, polling and screenshots are not limited here.
    """

    def __init__(
        self,
        app: object,
        *,
        max_requests: int,
        window_seconds: int,
        trust_proxy_headers: bool = False,
    ) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.trust_proxy_headers = trust_proxy_headers
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()

    @staticmethod
    def _trusted_ip(value: str) -> str | None:
        candidate = value.strip()
        if candidate.startswith("[") and candidate.endswith("]"):
            candidate = candidate[1:-1]
        try:
            return str(ip_address(candidate))
        except ValueError:
            return None

    @classmethod
    def _client_key(cls, request: Request, trust_proxy_headers: bool) -> str:
        if trust_proxy_headers:
            # A direct Cloud Run (run.app) front end keeps caller-supplied
            # X-Forwarded-For entries and appends the observed peer at the end.
            # Combine duplicate header lines and trust only the last address.
            forwarded_headers = request.headers.getlist("x-forwarded-for")
            entries = [
                part.strip()
                for header in forwarded_headers
                for part in header.split(",")
                if part.strip()
            ]
            if entries:
                trusted = cls._trusted_ip(entries[-1])
                if trusted is not None:
                    return trusted
        return request.client.host if request.client else "unknown"

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if self.max_requests <= 0 or request.method not in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            return await call_next(request)

        now = time.monotonic()
        key = self._client_key(request, self.trust_proxy_headers)
        with self._lock:
            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket
            while bucket and now - bucket[0] >= self.window_seconds:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(math.ceil(self.window_seconds - (now - bucket[0]))))
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "TOO_MANY_REQUESTS",
                            "message": "Too many requests. Wait a moment and try again.",
                        },
                        "request_id": request_id_var.get(),
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)
            self._prune_locked(now)
        return await call_next(request)

    def _prune_locked(self, now: float) -> None:
        if now - self._last_cleanup < self.window_seconds:
            return
        self._last_cleanup = now
        stale = [
            key
            for key, bucket in self._hits.items()
            if not bucket or now - bucket[-1] >= self.window_seconds
        ]
        for key in stale:
            self._hits.pop(key, None)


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
