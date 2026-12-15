"""Deployment guards: CORS, request limits, queues, cleanup and sandbox pass-through."""

from __future__ import annotations

import io
import os
import threading
import time

import pytest
from degeneric_api.config import Settings
from degeneric_api.core.errors import TooManyRequestsError
from degeneric_api.ingestion.renderer import BrowserRenderer
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.ingestion.ssrf import SafeTarget, UrlGuard
from degeneric_api.main import create_app
from degeneric_api.screenshot.service import ScreenshotService
from fastapi.testclient import TestClient
from PIL import Image
from test_ingestion import FakeRenderer


def public_resolver(host: str, port: int) -> list[str]:
    return ["93.184.216.34"]


class BlockingRenderer(FakeRenderer):
    """Hold a render until the test releases it, so a queue can fill."""

    def __init__(
        self,
        settings: Settings,
        started: threading.Event,
        release: threading.Event,
    ) -> None:
        super().__init__(settings)
        self.started = started
        self.release = release

    def render(self, url, viewports, progress=None):
        self.started.set()
        self.release.wait(timeout=5)
        return super().render(url, viewports, progress)


def png_bytes(width: int = 640, height: int = 480) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (250, 250, 250)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_production_requires_exact_cors_origins() -> None:
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(app_env="production", cors_origins="*")
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(app_env="production", cors_origins=" ")
    settings = Settings(app_env="production", cors_origins="https://degeneric.example")
    assert settings.cors_origin_list == ["https://degeneric.example"]


def test_request_body_limit_returns_413_envelope() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        max_request_body_mb=1,
        cors_origins="http://localhost:3000",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        small = client.post("/api/v1/ingestions", json={"url": "ftp://example.com/"})
        assert small.status_code == 400

        large = client.post(
            "/api/v1/ingestions",
            content=b"x" * (1024 * 1024 + 10),
            headers={"content-type": "application/json"},
        )
        assert large.status_code == 413
        assert large.json()["error"]["code"] == "REQUEST_TOO_LARGE"


def test_ingestion_queue_is_bounded(tmp_path) -> None:
    started = threading.Event()
    release = threading.Event()
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        ingestion_max_workers=1,
        ingestion_max_queue=0,
        ingestion_storage_dir=str(tmp_path),
    )
    service = IngestionService(
        settings,
        renderer_factory=lambda current: BlockingRenderer(current, started, release),
        url_guard_factory=lambda current: UrlGuard(
            allow_private_network=False, resolver=public_resolver
        ),
    )
    app = create_app(settings, ingestion_service=service)
    try:
        with TestClient(app) as client:
            first = client.post("/api/v1/ingestions", json={"url": "https://example.com"})
            assert first.status_code == 202
            assert started.wait(3), "the first job did not start"

            second = client.post("/api/v1/ingestions", json={"url": "https://example.org"})
            assert second.status_code == 429
            assert second.json()["error"]["code"] == "TOO_MANY_REQUESTS"

            release.set()
            job_id = first.json()["id"]
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if client.get(f"/api/v1/ingestions/{job_id}").json()["status"] == "completed":
                    break
                time.sleep(0.02)
            assert client.get(f"/api/v1/ingestions/{job_id}").json()["status"] == "completed"

            third = client.post("/api/v1/ingestions", json={"url": "https://example.net"})
            assert third.status_code == 202
    finally:
        release.set()
        service.shutdown()


def test_screenshot_queue_is_bounded(tmp_path, monkeypatch) -> None:
    started = threading.Event()
    release = threading.Event()
    import degeneric_api.screenshot.service as shot_module

    original = shot_module.analyse_screenshot

    def slow_analysis(loaded, job_id=None):
        started.set()
        release.wait(timeout=5)
        return original(loaded, job_id=job_id)

    monkeypatch.setattr(shot_module, "analyse_screenshot", slow_analysis)
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        screenshot_max_workers=1,
        screenshot_max_queue=0,
        ingestion_storage_dir=str(tmp_path),
    )
    service = ScreenshotService(settings)
    try:
        data = png_bytes()
        first = service.submit("page.png", data)
        assert first.status == "processing"
        assert started.wait(3), "the first screenshot job did not start"

        with pytest.raises(TooManyRequestsError):
            service.submit("second.png", data)

        release.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if service.get_status(first.id).status == "completed":
                break
            time.sleep(0.02)
        assert service.get_status(first.id).status == "completed"

        third = service.submit("third.png", data)
        assert third.status == "processing"
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if service.get_status(third.id).status == "completed":
                break
            time.sleep(0.02)
        assert service.get_status(third.id).status == "completed"
    finally:
        release.set()
        service.shutdown()


def test_post_requests_are_rate_limited() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        rate_limit_requests=2,
        rate_limit_window_seconds=60,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.post("/api/v1/improvement-prompt", json={}).status_code == 422
        assert client.post("/api/v1/improvement-prompt", json={}).status_code == 422

        limited = client.post("/api/v1/improvement-prompt", json={})
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "TOO_MANY_REQUESTS"
        assert limited.headers.get("retry-after")
        assert client.get("/health").status_code == 200


def test_rate_limit_trusts_only_last_forwarded_ip() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        rate_limit_requests=1,
        rate_limit_window_seconds=60,
        trust_proxy_headers=True,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "1.1.1.1, 2001:db8::1"},
        )
        assert first.status_code == 422

        # Changing the caller-supplied prefix must not create a new bucket.
        spoofed = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "2.2.2.2, 2001:db8::1"},
        )
        assert spoofed.status_code == 429

        # Equivalent IPv6 text is the same client; a different appended IP is not.
        normalised = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "3.3.3.3, 2001:0db8:0:0:0:0:0:1"},
        )
        assert normalised.status_code == 429

        other = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "3.3.3.3, 8.8.8.8"},
        )
        assert other.status_code == 422


def test_untrusted_forwarded_header_cannot_change_client_key() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        rate_limit_requests=1,
        rate_limit_window_seconds=60,
        trust_proxy_headers=False,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "1.1.1.1"},
        )
        assert first.status_code == 422

        # The header is ignored when no trusted proxy is configured.
        second = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "2.2.2.2"},
        )
        assert second.status_code == 429


def test_trusted_proxy_combines_duplicate_forwarded_headers() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        rate_limit_requests=1,
        rate_limit_window_seconds=60,
        trust_proxy_headers=True,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers=[
                ("x-forwarded-for", "1.1.1.1"),
                ("x-forwarded-for", "9.9.9.9"),
            ],
        )
        assert first.status_code == 422

        # A forged first header line cannot hide the appended last entry.
        spoofed = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers=[
                ("x-forwarded-for", "2.2.2.2"),
                ("x-forwarded-for", "9.9.9.9"),
            ],
        )
        assert spoofed.status_code == 429

        other = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers=[
                ("x-forwarded-for", "1.1.1.1"),
                ("x-forwarded-for", "8.8.8.8"),
            ],
        )
        assert other.status_code == 422


def test_trusted_proxy_malformed_last_ip_falls_back_to_peer() -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        rate_limit_requests=1,
        rate_limit_window_seconds=60,
        trust_proxy_headers=True,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "1.1.1.1, not-an-ip"},
        )
        assert first.status_code == 422

        # Both malformed headers fall back to the same socket peer.
        second = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "2.2.2.2, also-not-an-ip"},
        )
        assert second.status_code == 429

        other = client.post(
            "/api/v1/improvement-prompt",
            json={},
            headers={"x-forwarded-for": "3.3.3.3, 8.8.8.8"},
        )
        assert other.status_code == 422


def test_chromium_sandbox_setting_is_passed_to_playwright() -> None:
    target = SafeTarget(
        url="https://example.com/",
        scheme="https",
        host="example.com",
        port=443,
        ip="93.184.216.34",
    )

    class Recorder:
        def __init__(self) -> None:
            self.kwargs: dict | None = None

        def launch(self, **kwargs):
            self.kwargs = kwargs
            return object()

    for expected in (False, True):
        settings = Settings(
            app_env="test",
            log_level="ERROR",
            allow_private_network=True,
            chromium_sandbox=expected,
        )
        renderer = BrowserRenderer(settings)
        recorder = Recorder()
        playwright = type("FakePlaywright", (), {"chromium": recorder})()
        renderer._launch(playwright, target)  # noqa: SLF001
        assert recorder.kwargs is not None
        assert recorder.kwargs["chromium_sandbox"] is expected


def test_services_clean_stale_job_directories(tmp_path) -> None:
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        ingestion_storage_dir=str(tmp_path),
        ingestion_job_ttl_seconds=60,
    )
    old_time = time.time() - 120

    ingestion_stale = tmp_path / "old-ingestion"
    ingestion_fresh = tmp_path / "fresh-ingestion"
    for folder in (ingestion_stale, ingestion_fresh):
        folder.mkdir(parents=True)
        (folder / "desktop.png").write_bytes(b"old")
    os.utime(ingestion_stale, (old_time, old_time))

    ingestion = IngestionService(settings)
    try:
        assert not ingestion_stale.exists()
        assert ingestion_fresh.exists()
    finally:
        ingestion.shutdown()

    shots_root = tmp_path / "screenshots"
    shots_stale = shots_root / "old-shot"
    shots_fresh = shots_root / "fresh-shot"
    for folder in (shots_stale, shots_fresh):
        folder.mkdir(parents=True)
        (folder / "image.png").write_bytes(b"old")
    os.utime(shots_stale, (old_time, old_time))

    shots = ScreenshotService(settings)
    try:
        assert not shots_stale.exists()
        assert shots_fresh.exists()
    finally:
        shots.shutdown()
