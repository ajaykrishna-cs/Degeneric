"""Controlled cross-page comparisons and request validation."""

from types import SimpleNamespace as NS

from degeneric_api.analysis.multi_page import compare_pages
from degeneric_api.config import Settings
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.main import create_app
from fastapi.testclient import TestClient
from test_ingestion import FakeRenderer


def page(
    url: str,
    *,
    h1_size: float = 32,
    accent: str = "#2255aa",
    nav: tuple[str, ...] = ("Home", "Products", "About"),
    theme: str | None = None,
    spacing: tuple[float, ...] = (),
):
    heading = NS(level=1, font_size_px=h1_size, font_family="Inter")
    color = NS(value=accent, element_count=10)
    styles = NS(
        typography=NS(headings=[heading]),
        colors=NS(accent=[color]),
        layout=NS(
            container_widths_px=[],
            radii_px=[],
            spacing_values=[NS(value_px=value, count=2) for value in spacing],
        ),
    )
    links = [NS(parent_role="nav", text=name) for name in nav]
    return NS(
        website=NS(final_url=url, theme_hint=theme),
        styles={"desktop": styles},
        structure={
            "desktop": NS(links=links, landmarks=[NS(role="nav")]),
        },
    )


def test_identical_page_patterns_do_not_create_findings() -> None:
    result = compare_pages([page("https://example.com/"), page("https://example.com/about")])
    assert result.findings == []


def test_heading_and_navigation_differences_are_reported_with_evidence() -> None:
    result = compare_pages(
        [
            page("https://example.com/", h1_size=32),
            page("https://example.com/about", h1_size=24, nav=("Home", "About", "Products")),
        ]
    )
    assert {finding.dimension for finding in result.findings} == {"typography", "accessibility"}
    nav = next(item for item in result.findings if item.dimension == "accessibility")
    assert nav.analysis_method == "multi_page"
    assert len(nav.pages_affected) == 2
    assert "navigation_by_page" in nav.evidence.observed


def test_explicit_dark_and_light_themes_suppress_accent_mismatch() -> None:
    result = compare_pages(
        [
            page("https://example.com/", accent="#ffffff", theme="light"),
            page("https://example.com/app", accent="#111111", theme="dark"),
        ]
    )
    assert not any(item.dimension == "colour" for item in result.findings)


def test_accent_mismatch_is_reported_when_no_theme_hint_exists() -> None:
    result = compare_pages(
        [
            page("https://example.com/", accent="#2255aa"),
            page("https://example.com/about", accent="#cc4400"),
        ]
    )
    finding = next(item for item in result.findings if item.dimension == "colour")
    assert finding.evidence.observed["primary_accent_by_page"] == {
        "https://example.com/": "#2255aa",
        "https://example.com/about": "#cc4400",
    }


def test_repeated_spacing_scale_difference_is_reported() -> None:
    result = compare_pages(
        [
            page("https://example.com/", spacing=(8, 8, 12)),
            page("https://example.com/about", spacing=(24, 24, 32)),
        ]
    )
    finding = next(
        item for item in result.findings if item.title == "Repeated spacing differs across pages"
    )
    assert finding.evidence.observed["median_repeated_spacing_px_by_page"] == {
        "https://example.com/": 8,
        "https://example.com/about": 24,
    }


def test_multi_analysis_rejects_too_many_and_malformed_urls() -> None:
    settings = Settings()
    service = IngestionService(settings)
    app = create_app(settings, ingestion_service=service)
    with TestClient(app) as client:
        too_many = client.post(
            "/api/v1/multi-analysis",
            json={"urls": [f"https://example.com/{n}" for n in range(6)]},
        )
        malformed = client.post(
            "/api/v1/multi-analysis",
            json={"urls": ["https://example.com", "not a URL"]},
        )
        empty = client.post("/api/v1/multi-analysis", json={"urls": []})
        mixed = client.post(
            "/api/v1/multi-analysis",
            json={"urls": ["https://example.com", "https://example.com/about"], "screenshots": []},
        )
    assert too_many.status_code == 422
    assert malformed.status_code == 400
    assert empty.status_code == 422
    assert mixed.status_code == 422


def test_multi_analysis_endpoint_runs_individual_and_cross_page_reports(tmp_path) -> None:
    settings = Settings(allow_private_network=True)
    service = IngestionService(
        settings,
        renderer_factory=lambda current: FakeRenderer(current),
        storage_root=tmp_path,
    )
    app = create_app(settings, ingestion_service=service)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/multi-analysis",
            json={
                "urls": [
                    "http://127.0.0.1/one",
                    "http://127.0.0.1/two",
                ]
            },
        )
    assert response.status_code == 200
    body = response.json()
    assert len(body["pages"]) == 2
    assert all(page["analysis"]["status"] == "completed" for page in body["pages"])
    assert all(len(page["analysis"]["dimensions"]) == 9 for page in body["pages"])
    assert body["comparison"]["findings"] == []
    assert body["comparison"]["summary"]["total"] == 0
