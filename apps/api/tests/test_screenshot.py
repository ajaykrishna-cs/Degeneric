"""Screenshot pipeline tests with synthetic images.

Every fixture is built with Pillow, so the expected measurements are known
before the analysis runs. No browser, no OCR engine and no network are used.
"""

from __future__ import annotations

import io
import time

import pytest
from degeneric_api.config import Settings
from degeneric_api.core.errors import (
    ImageDecodeError,
    ImageTooLargeError,
    UnsupportedImageError,
)
from degeneric_api.main import create_app
from degeneric_api.screenshot.image import load_screenshot
from degeneric_api.screenshot.orchestrator import analyse_screenshot
from degeneric_api.screenshot.service import ScreenshotService
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

WHITE = (250, 250, 250)
INK = (24, 24, 24)


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def bars(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    width: int,
    height: int,
    lines: int = 1,
    colour: tuple[int, int, int] = INK,
    gap: int = 8,
) -> None:
    """Solid line bars: a cheap stand-in for text with a known line height."""
    for index in range(lines):
        top = y + index * (height + gap)
        draw.rectangle([x, top, x + width, top + height], fill=colour)


def cards_page() -> Image.Image:
    image = Image.new("RGB", (1200, 900), WHITE)
    draw = ImageDraw.Draw(image)
    bars(draw, 120, 80, 600, 44)
    bars(draw, 120, 150, 420, 26)
    bars(draw, 120, 240, 520, 15, lines=5)
    for index, width in enumerate((260, 300, 240)):
        left = 120 + index * 320
        draw.rectangle([left, 420, left + width, 600], fill=(200, 197, 190))
        bars(draw, left + 20, 450, width - 40, 12, lines=3, colour=(70, 70, 70))
    bars(draw, 760, 700, 300, 12, lines=3, colour=(212, 212, 212))
    return image


def type_scale_page() -> Image.Image:
    image = Image.new("RGB", (1200, 900), WHITE)
    draw = ImageDraw.Draw(image)
    for index, height in enumerate((8, 11, 15, 20, 26, 34, 44)):
        bars(draw, 120, 40 + index * 70, 300, height)
    # A paragraph well below the scale, so its rows never overlap a size bar.
    bars(draw, 560, 700, 420, 15, lines=4)
    return image


def palette_page() -> Image.Image:
    image = Image.new("RGB", (900, 900), WHITE)
    draw = ImageDraw.Draw(image)
    colours = [
        (30, 30, 30),
        (200, 40, 40),
        (40, 120, 200),
        (40, 170, 90),
        (240, 200, 40),
        (150, 60, 190),
        (20, 120, 120),
        (230, 120, 40),
        (90, 90, 140),
        (170, 170, 60),
    ]
    for index, colour in enumerate(colours):
        left = 40 + (index % 5) * 170
        top = 100 + (index // 5) * 300
        draw.rectangle([left, top, left + 150, top + 220], fill=colour)
    return image


def contrast_page() -> Image.Image:
    image = Image.new("RGB", (900, 600), WHITE)
    draw = ImageDraw.Draw(image)
    bars(draw, 60, 60, 600, 16, lines=3, colour=INK)
    bars(draw, 60, 300, 600, 16, lines=3, colour=(214, 214, 214))
    return image


def make_settings(**overrides) -> Settings:
    values = {
        "app_env": "test",
        "log_level": "ERROR",
        "screenshot_max_workers": 1,
        **overrides,
    }
    return Settings(**values)


def make_service(tmp_path, **settings) -> ScreenshotService:
    return ScreenshotService(make_settings(**settings), storage_root=tmp_path)


def wait_for(service: ScreenshotService, job_id: str, timeout: float = 20.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = service.get_status(job_id)
        if status.status in {"completed", "failed"}:
            return status
        time.sleep(0.02)
    raise AssertionError("screenshot job did not finish")


def analyse(image: Image.Image):
    loaded = load_screenshot(
        png_bytes(image),
        max_bytes=5_000_000,
        max_width=2560,
        max_height=6000,
        max_pixels=10_000_000,
    )
    return analyse_screenshot(loaded, job_id="fixture"), loaded


# -- decoding limits ------------------------------------------------------


def test_rejects_empty_and_corrupt_files() -> None:
    with pytest.raises(ImageDecodeError):
        load_screenshot(b"", max_bytes=1000, max_width=100, max_height=100, max_pixels=10_000)
    with pytest.raises(ImageDecodeError):
        load_screenshot(
            b"not an image", max_bytes=1000, max_width=100, max_height=100, max_pixels=10_000
        )


def test_rejects_truncated_png() -> None:
    data = png_bytes(cards_page())
    with pytest.raises(ImageDecodeError):
        load_screenshot(
            data[: len(data) // 2],
            max_bytes=5_000_000,
            max_width=2560,
            max_height=6000,
            max_pixels=10_000_000,
        )


def test_rejects_unsupported_format() -> None:
    image = Image.new("RGB", (200, 200), WHITE)
    buffer = io.BytesIO()
    image.save(buffer, format="GIF")
    with pytest.raises(UnsupportedImageError):
        load_screenshot(
            buffer.getvalue(),
            max_bytes=5_000_000,
            max_width=2560,
            max_height=6000,
            max_pixels=10_000_000,
        )


def test_rejects_oversized_bytes_and_dimensions() -> None:
    data = png_bytes(cards_page())
    with pytest.raises(ImageTooLargeError):
        load_screenshot(
            data, max_bytes=1000, max_width=2560, max_height=6000, max_pixels=10_000_000
        )
    with pytest.raises(ImageTooLargeError):
        load_screenshot(
            data, max_bytes=5_000_000, max_width=400, max_height=6000, max_pixels=10_000_000
        )
    with pytest.raises(ImageTooLargeError):
        load_screenshot(
            data, max_bytes=5_000_000, max_width=2560, max_height=6000, max_pixels=10_000
        )


def test_rejects_tiny_image() -> None:
    data = png_bytes(Image.new("RGB", (40, 40), WHITE))
    with pytest.raises(ImageDecodeError):
        load_screenshot(
            data, max_bytes=5_000_000, max_width=2560, max_height=6000, max_pixels=10_000_000
        )


def test_accepts_jpeg_and_webp() -> None:
    image = cards_page()
    expected = {"JPEG": "image/jpeg", "WEBP": "image/webp"}
    for image_format, media_type in expected.items():
        buffer = io.BytesIO()
        image.save(buffer, format=image_format)
        loaded = load_screenshot(
            buffer.getvalue(),
            max_bytes=5_000_000,
            max_width=2560,
            max_height=6000,
            max_pixels=10_000_000,
        )
        assert loaded.media_type == media_type
        assert loaded.png.startswith(b"\x89PNG")


def test_stored_png_is_reencoded() -> None:
    image = cards_page()
    loaded = load_screenshot(
        png_bytes(image),
        max_bytes=5_000_000,
        max_width=2560,
        max_height=6000,
        max_pixels=10_000_000,
    )
    assert loaded.media_type == "image/png"
    assert loaded.png.startswith(b"\x89PNG")
    assert Image.open(io.BytesIO(loaded.png)).size == image.size
    assert loaded.scale < 1  # the measurement copy is smaller than the stored file


# -- measurement modules --------------------------------------------------


def test_analysis_uses_the_shared_contract() -> None:
    analysis, _ = analyse(cards_page())
    assert analysis.input_type == "screenshot"
    assert len(analysis.dimensions) == 9
    ids = [finding.id for finding in analysis.findings]
    assert len(ids) == len(set(ids))
    for finding in analysis.findings:
        assert finding.analysis_method == "screenshot"
        assert finding.evidence.viewports == ["screenshot"]
        assert finding.evidence.observed
        assert finding.limitations
    assert analysis.summary.total == len(analysis.findings)
    assert analysis.data_quality.viewports == ["screenshot"]


def test_typography_detects_many_sizes() -> None:
    analysis, _ = analyse(type_scale_page())
    report = next(item for item in analysis.dimensions if item.dimension == "typography")
    finding = next(item for item in report.findings if item.title == "Many distinct text sizes")
    groups = int(finding.evidence.observed["distinct_size_groups"])
    assert groups >= 7
    assert finding.analysis_method == "screenshot"
    assert "image pixels" in (finding.limitations or "")


def test_colour_counts_merged_palette() -> None:
    analysis, _ = analyse(palette_page())
    report = next(item for item in analysis.dimensions if item.dimension == "colour")
    finding = next(item for item in report.findings if item.title == "Large colour palette")
    assert int(finding.evidence.observed["distinct_colours"]) >= 9
    assert len(finding.evidence.observed["palette"]) >= 5


def test_contrast_uses_the_wcag_threshold() -> None:
    analysis, _ = analyse(contrast_page())
    report = next(item for item in analysis.dimensions if item.dimension == "accessibility")
    finding = next(item for item in report.findings if "contrast" in item.title.lower())
    assert finding.evidence.observed["threshold_normal_text"] == 4.5
    assert float(finding.evidence.observed["lowest_ratio"]) < 4.5
    assert finding.severity in {"high", "medium"}


def test_components_compare_repeated_widths() -> None:
    analysis, _ = analyse(cards_page())
    report = next(item for item in analysis.dimensions if item.dimension == "components")
    title = "Similar components have inconsistent widths"
    finding = next(item for item in report.findings if item.title == title)
    assert int(finding.evidence.observed["similar_blocks"]) >= 3
    assert float(finding.evidence.observed["width_spread_percent"]) > 6


def alignment_page() -> Image.Image:
    image = Image.new("RGB", (1200, 900), WHITE)
    draw = ImageDraw.Draw(image)
    for index, left in enumerate((100, 230, 360, 490)):
        bars(draw, left, 70 + index * 130, 380, 20, lines=3)
    return image


def test_layout_reports_alignment() -> None:
    analysis, _ = analyse(alignment_page())
    report = next(item for item in analysis.dimensions if item.dimension == "layout")
    finding = next(
        item
        for item in report.findings
        if item.title == "Content blocks are not aligned to a common left edge"
    )
    assert len(finding.evidence.observed["left_edges"]) >= 4
    assert finding.severity == "low"


def test_edges_and_unavailable_dimensions_are_stated() -> None:
    analysis, _ = analyse(cards_page())
    identity = next(item for item in analysis.dimensions if item.dimension == "visual_identity")
    assert identity.status == "unavailable"
    assert identity.unavailable
    for report in analysis.dimensions:
        if report.status != "complete":
            assert report.unavailable or report.checked
        for finding in report.findings:
            assert finding.dimension == report.dimension


def test_blank_image_is_handled() -> None:
    analysis, _ = analyse(Image.new("RGB", (640, 480), WHITE))
    assert analysis.summary.total == 0
    assert all(report.findings == [] for report in analysis.dimensions)
    notes = " ".join(analysis.data_quality.notes).lower()
    assert "pixel" in notes or "text" in notes


def test_single_colour_image_is_handled() -> None:
    analysis, _ = analyse(Image.new("RGB", (640, 480), (20, 60, 120)))
    assert analysis.summary.total == 0
    content = next(item for item in analysis.dimensions if item.dimension == "content")
    assert content.status == "partial"


# -- service and API ------------------------------------------------------


def test_service_completes_and_serves_the_report(tmp_path) -> None:
    service = make_service(tmp_path)
    try:
        submitted = service.submit("page.png", png_bytes(cards_page()))
        assert submitted.status in {"queued", "processing", "completed"}
        status = wait_for(service, submitted.id)
        assert status.status == "completed"
        assert status.progress == 100
        assert status.report_url == f"/api/v1/screenshots/{submitted.id}/report"

        report = service.get_report(submitted.id)
        assert report.input.type == "screenshot"
        assert report.input.label == "page.png"
        assert report.asset.width == 1200
        assert report.asset.image_url.endswith("/image")
        assert report.analysis.findings
        assert report.intelligence is not None
        assert report.limitations
        assert (tmp_path / submitted.id / "image.png").is_file()
        assert service.image_path(submitted.id).read_bytes().startswith(b"\x89PNG")
    finally:
        service.shutdown()


def test_intelligence_is_built_from_findings_only(tmp_path) -> None:
    service = make_service(tmp_path)
    try:
        job = service.submit("page.png", png_bytes(cards_page()))
        wait_for(service, job.id)
        report = service.get_report(job.id)
        intelligence = report.intelligence
        assert intelligence is not None
        assert intelligence.context.primary_category == "other"
        assert intelligence.context.ambiguous is True
        assert intelligence.reasoning.status == "unavailable"
        known = {finding.id for finding in report.analysis.findings}
        for recommendation in intelligence.recommendations:
            assert set(recommendation.finding_ids) <= known
            assert recommendation.principles
            assert recommendation.authored_by == "rules"
            assert recommendation.priority != "critical" or any(
                finding.id in recommendation.finding_ids
                and finding.dimension == "accessibility"
                and finding.severity == "high"
                for finding in report.analysis.findings
            )
    finally:
        service.shutdown()


def test_service_rejects_bad_uploads_before_queueing(tmp_path) -> None:
    service = make_service(tmp_path)
    try:
        with pytest.raises(ImageDecodeError):
            service.submit("bad.png", b"definitely not an image")
        assert service._jobs == {}  # noqa: SLF001 - the job map is the assertion
    finally:
        service.shutdown()


def test_api_upload_flow(tmp_path) -> None:
    service = make_service(tmp_path)
    app = create_app(make_settings(), screenshot_service=service)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/screenshots",
            files={"file": ("page.png", png_bytes(cards_page()), "image/png")},
        )
        assert created.status_code == 202
        job_id = created.json()["id"]

        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/screenshots/{job_id}").json()
            if status["status"] in {"completed", "failed"}:
                break
            time.sleep(0.05)
        assert status["status"] == "completed"

        report = client.get(f"/api/v1/screenshots/{job_id}/report")
        assert report.status_code == 200
        body = report.json()
        assert body["analysis"]["input_type"] == "screenshot"
        assert len(body["analysis"]["dimensions"]) == 9
        assert body["analysis"]["summary"]["total"] == len(body["analysis"]["findings"])
        assert body["analysis"]["findings"]
        assert body["asset"]["filename"] == "page.png"

        image = client.get(f"/api/v1/screenshots/{job_id}/image")
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        assert image.content.startswith(b"\x89PNG")

        assert client.get("/api/v1/screenshots/unknown").status_code == 404
        assert client.get("/api/v1/screenshots/unknown/report").status_code == 404
        assert client.get("/api/v1/screenshots/unknown/image").status_code == 404


def test_api_zero_findings_report_is_a_successful_serialized_analysis(tmp_path) -> None:
    service = make_service(tmp_path)
    app = create_app(make_settings(), screenshot_service=service)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/screenshots",
            files={
                "file": ("blank.png", png_bytes(Image.new("RGB", (640, 480), WHITE)), "image/png")
            },
        )
        assert created.status_code == 202
        job_id = created.json()["id"]
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/screenshots/{job_id}").json()
            if status["status"] in {"completed", "failed"}:
                break
            time.sleep(0.05)

        assert status["status"] == "completed"
        report = client.get(f"/api/v1/screenshots/{job_id}/report")
        assert report.status_code == 200
        body = report.json()
        assert body["analysis"]["status"] == "completed"
        assert body["analysis"]["summary"]["total"] == 0
        assert body["analysis"]["findings"] == []
        assert len(body["analysis"]["dimensions"]) == 9
        assert body["limitations"]


def test_api_error_codes(tmp_path) -> None:
    service = make_service(tmp_path, screenshot_max_width=800)
    app = create_app(make_settings(screenshot_max_width=800), screenshot_service=service)
    with TestClient(app) as client:
        bad_type = client.post(
            "/api/v1/screenshots",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert bad_type.status_code == 400
        assert bad_type.json()["error"]["code"] == "UNSUPPORTED_IMAGE"

        corrupt = client.post(
            "/api/v1/screenshots",
            files={"file": ("page.png", b"broken", "image/png")},
        )
        assert corrupt.status_code == 422
        assert corrupt.json()["error"]["code"] == "IMAGE_INVALID"

        too_wide = client.post(
            "/api/v1/screenshots",
            files={"file": ("page.png", png_bytes(cards_page()), "image/png")},
        )
        assert too_wide.status_code == 413
        assert too_wide.json()["error"]["code"] == "IMAGE_TOO_LARGE"
