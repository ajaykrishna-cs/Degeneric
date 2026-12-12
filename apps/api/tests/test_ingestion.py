"""Ingestion service and API tests with a fake renderer.

These tests never start a browser. They prove the job lifecycle, the response
shapes, failure mapping and artifact handling. Real rendering is covered in
``test_browser_extraction.py``.
"""

import base64
import time
from datetime import UTC, datetime

import pytest
from degeneric_api.config import Settings
from degeneric_api.core.errors import TargetBlockedError, TargetTimeoutError
from degeneric_api.ingestion.renderer import RenderResult, ViewportRender
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.ingestion.ssrf import SafeTarget, UrlGuard
from degeneric_api.main import create_app
from degeneric_schemas import IngestionRequest
from fastapi.testclient import TestClient

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def extraction(heading: str = "Hello") -> dict:
    return {
        "structure": {
            "sections": [],
            "landmarks": [],
            "main_containers": [],
            "hero": None,
            "headings": [
                {
                    "role": "heading",
                    "selector": "h1",
                    "tag": "h1",
                    "text": heading,
                    "box": {"x": 0, "y": 0, "width": 200, "height": 40},
                    "parent_role": None,
                    "heading_level": 1,
                    "href": None,
                    "src": None,
                    "alt": None,
                    "field_count": None,
                }
            ],
            "paragraphs": [],
            "buttons": [],
            "links": [],
            "images": [],
            "forms": [],
            "repeated_groups": [],
            "counts": {"headings": 1},
            "heading_outline": [1],
        },
        "styles": {
            "typography": {
                "styles": [],
                "families": [],
                "sizes_px": [],
                "headings": [],
                "body_text_px": 16.0,
                "body_line_height_px": 24.0,
            },
            "colors": {
                "palette": [],
                "text": [],
                "background": [],
                "border": [],
                "accent": [],
            },
            "layout": {
                "samples": [],
                "spacing_values": [],
                "radii_px": [],
                "container_widths_px": [],
                "max_content_width_px": None,
            },
            "assets": {"images": [], "background_images": []},
        },
        "dom": {
            "element_count": 10,
            "max_depth": 3,
            "text_length": 100,
            "document": {"width": 1440, "height": 900},
            "viewport": {"width": 1440, "height": 900},
            "has_horizontal_overflow": False,
        },
    }


class FakeRenderer:
    def __init__(self, settings: Settings, *, error: Exception | None = None) -> None:
        self.settings = settings
        self.error = error

    def render(self, url, viewports, progress=None):
        if progress:
            progress(30, "Rendering the desktop view")
        if self.error:
            raise self.error
        now = datetime.now(UTC)
        target = SafeTarget(
            url=url, scheme="https", host="example.com", port=443, ip="93.184.216.34"
        )
        views = [
            ViewportRender(
                viewport=viewport,
                screenshot=PNG,
                image_width=1,
                image_height=1,
                truncated=False,
                document_width=1440,
                document_height=900,
                final_url=url,
                http_status=200,
                redirect_count=0,
                metadata={
                    "title": "Example",
                    "description": "A description",
                    "canonical_url": "https://example.com/",
                    "language": "en",
                    "charset": "UTF-8",
                    "favicon_url": None,
                    "viewport_meta": "width=device-width, initial-scale=1",
                    "document": {"width": 1440, "height": 900},
                },
                extraction=extraction(f"{viewport.name} heading"),
                captured_at=now,
            )
            for viewport in viewports
        ]
        return RenderResult(
            target=target,
            views=views,
            engine="chromium",
            engine_version="test",
            user_agent="test-agent",
            duration_ms=12,
            requested_at=now,
            completed_at=now,
        )


def make_settings() -> Settings:
    return Settings(
        app_env="test",
        log_level="ERROR",
        allow_private_network=False,
        ingestion_storage_dir=None,
    )


def make_service(**renderer_options) -> IngestionService:
    return IngestionService(
        make_settings(),
        renderer_factory=lambda settings: FakeRenderer(settings, **renderer_options),
        url_guard_factory=lambda settings: UrlGuard(
            allow_private_network=settings.allow_private_network,
            resolver=lambda host, port: ["93.184.216.34"],
        ),
    )


def wait_for_status(service: IngestionService, job_id: str, timeout: float = 5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = service.get_status(job_id)
        if status.status in {"completed", "failed"}:
            return status
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_service_completes_and_serves_artifacts(tmp_path) -> None:
    service = IngestionService(
        make_settings(),
        renderer_factory=lambda settings: FakeRenderer(settings),
        storage_root=tmp_path,
        url_guard_factory=lambda settings: UrlGuard(
            allow_private_network=settings.allow_private_network,
            resolver=lambda host, port: ["93.184.216.34"],
        ),
    )
    try:
        submitted = service.submit("example.com", IngestionRequest(url="example.com").viewports)
        assert submitted.status in {"queued", "processing", "completed"}
        status = wait_for_status(service, submitted.id)
        assert status.status == "completed"
        assert status.progress == 100
        assert status.result_url == f"/api/v1/ingestions/{submitted.id}/result"

        result = service.get_result(submitted.id)
        assert result.website.final_url == "https://example.com/"
        assert result.website.title == "Example"
        assert set(result.captures) == {"desktop", "mobile"}
        assert result.captures["desktop"].viewport.width == 1440
        assert result.structure["desktop"].headings[0].text == "desktop heading"
        assert result.styles["desktop"].typography.body_text_px == 16.0
        assert result.rendering.engine == "chromium"

        path = service.artifact_path(submitted.id, "desktop.png")
        assert path.read_bytes() == PNG
    finally:
        service.shutdown()


def test_service_maps_renderer_failure() -> None:
    service = make_service(error=TargetTimeoutError("Too slow."))
    try:
        job = service.submit("example.com", IngestionRequest(url="example.com").viewports)
        status = wait_for_status(service, job.id)
        assert status.status == "failed"
        assert status.error is not None
        assert status.error.code == "TARGET_TIMEOUT"
        with pytest.raises(Exception) as excinfo:
            service.get_result(job.id)
        assert excinfo.value.code == "INGESTION_FAILED"  # type: ignore[attr-defined]
    finally:
        service.shutdown()


def test_service_blocks_private_destination() -> None:
    service = IngestionService(
        make_settings(), renderer_factory=lambda settings: FakeRenderer(settings)
    )
    try:
        # The renderer is never reached: the guard fails first.
        job = service.submit(
            "http://127.0.0.1/", IngestionRequest(url="http://127.0.0.1/").viewports
        )
        status = wait_for_status(service, job.id)
        assert status.status == "failed"
        assert status.error is not None
        assert status.error.code == TargetBlockedError.code
    finally:
        service.shutdown()


def test_service_rejects_malformed_url() -> None:
    service = make_service()
    try:
        with pytest.raises(Exception) as excinfo:
            service.submit("ftp://example.com/", IngestionRequest(url="example.com").viewports)
        assert excinfo.value.code == "UNSUPPORTED_INPUT"  # type: ignore[attr-defined]
    finally:
        service.shutdown()


def test_unknown_job_is_not_found() -> None:
    service = make_service()
    try:
        with pytest.raises(Exception) as excinfo:
            service.get_status("missing")
        assert excinfo.value.code == "NOT_FOUND"  # type: ignore[attr-defined]
    finally:
        service.shutdown()


def test_api_flow_end_to_end() -> None:
    service = make_service()
    app = create_app(make_settings(), ingestion_service=service)
    with TestClient(app) as client:
        created = client.post("/api/v1/ingestions", json={"url": "example.com"})
        assert created.status_code == 202
        body = created.json()
        assert body["status"] in {"queued", "processing", "completed"}
        assert body["id"]

        job_id = body["id"]
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/ingestions/{job_id}").json()
            if status["status"] in {"completed", "failed"}:
                break
            time.sleep(0.02)
        assert status["status"] == "completed"

        result = client.get(f"/api/v1/ingestions/{job_id}/result")
        assert result.status_code == 200
        payload = result.json()
        assert payload["website"]["title"] == "Example"
        assert payload["captures"]["desktop"]["screenshot_url"].endswith("/desktop.png")
        assert set(payload["structure"]) == {"desktop", "mobile"}
        assert payload["styles"]["mobile"]["typography"]["body_text_px"] == 16.0

        image = client.get(payload["captures"]["desktop"]["screenshot_url"])
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        assert image.content == PNG

        # Phase 3 runs after the capture and is served from its own endpoint.
        analysis = client.get(f"/api/v1/ingestions/{job_id}/analysis")
        assert analysis.status_code == 200
        body = analysis.json()
        assert body["status"] == "completed"
        assert len(body["dimensions"]) == 9
        assert body["summary"]["total"] == len(body["findings"])
        assert body["input_type"] == "url"
        assert len(body["dimensions"]) == 9
        assert body["engine"]["version"]

        # Phase 4 runs after the analysis and is served from its own endpoint.
        intelligence = client.get(f"/api/v1/ingestions/{job_id}/intelligence")
        assert intelligence.status_code == 200
        extra = intelligence.json()
        assert extra["status"] == "completed"
        assert extra["engine"]["name"] == "degeneric-intelligence"
        assert extra["reasoning"]["status"] == "not_configured"
        assert extra["validation"]["checked"]
        assert extra["summary"]["total"] == len(extra["recommendations"])
        for recommendation in extra["recommendations"]:
            assert set(recommendation["finding_ids"]) <= {
                finding["id"] for finding in body["findings"]
            }

        assert client.get(f"/api/v1/ingestions/{job_id}/artifacts/../secret.png").status_code == 404
        assert client.get("/api/v1/ingestions/unknown").status_code == 404
        assert client.get("/api/v1/ingestions/unknown/result").status_code == 404
        assert client.get("/api/v1/ingestions/unknown/analysis").status_code == 404
        assert client.get("/api/v1/ingestions/unknown/intelligence").status_code == 404


def test_api_returns_structured_error_for_bad_input() -> None:
    service = make_service()
    app = create_app(make_settings(), ingestion_service=service)
    with TestClient(app) as client:
        response = client.post("/api/v1/ingestions", json={"url": "http://localhost/"})
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "TARGET_BLOCKED"

        response = client.post("/api/v1/ingestions", json={"url": "ftp://example.com/"})
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "UNSUPPORTED_INPUT"

        response = client.post("/api/v1/ingestions", json={"url": ""})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_api_result_conflicts_while_running() -> None:
    service = make_service(error=TargetTimeoutError("Too slow."))
    app = create_app(make_settings(), ingestion_service=service)
    with TestClient(app) as client:
        job_id = client.post("/api/v1/ingestions", json={"url": "example.com"}).json()["id"]
        # A failed job returns the documented conflict and keeps the code.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/ingestions/{job_id}").json()
            if status["status"] == "failed":
                break
            time.sleep(0.02)
        response = client.get(f"/api/v1/ingestions/{job_id}/result")
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "INGESTION_FAILED"
