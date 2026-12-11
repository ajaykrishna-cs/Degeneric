"""Contract tests for the shared schemas."""

from datetime import UTC, datetime

import pytest
from degeneric_schemas import (
    AnalysisReport,
    AnalysisRequest,
    DesignFinding,
    EngineInfo,
    Evidence,
    InputRef,
    Recommendation,
    WebsiteMetadata,
)
from pydantic import ValidationError


def make_finding(**overrides) -> DesignFinding:
    data = {
        "id": "f1",
        "dimension": "typography",
        "kind": "measurable",
        "title": "Body text falls below 16px",
        "location": "main > section:nth-of-type(2) p",
        "evidence": [
            {
                "id": "e1",
                "type": "css",
                "detail": {"property": "font-size", "value": "13px"},
                "source_stage": 3,
            }
        ],
        "rationale": "Small body text slows reading on laptop screens.",
        "suggestion": "Raise body text to at least 16px and keep the scale.",
        "priority": "high",
        "effort": "small",
    }
    data.update(overrides)
    return DesignFinding(**data)


def test_url_request_defaults() -> None:
    request = AnalysisRequest(url="https://example.com")
    assert request.input_type == "url"
    assert [v.name for v in request.viewports] == ["desktop", "mobile"]
    assert request.site_context == "auto"


def test_url_request_requires_url() -> None:
    with pytest.raises(ValidationError, match="url is required"):
        AnalysisRequest(input_type="url")


def test_screenshot_request_requires_asset() -> None:
    with pytest.raises(ValidationError, match="asset_reference is required"):
        AnalysisRequest(input_type="screenshot")
    ok = AnalysisRequest(input_type="screenshot", asset_reference="uploads/abc.png")
    assert ok.url is None


def test_request_rejects_non_http_scheme() -> None:
    with pytest.raises(ValidationError):
        AnalysisRequest(url="ftp://example.com")


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        AnalysisRequest(url="https://example.com", crawl_depth=3)


def test_metadata_is_optional_and_typed() -> None:
    meta = WebsiteMetadata(url="https://example.com", title="Example", site_context="saas")
    assert meta.language is None
    assert meta.site_context == "saas"


def test_finding_requires_evidence() -> None:
    with pytest.raises(ValidationError):
        make_finding(evidence=[])


def test_confidence_bounds() -> None:
    with pytest.raises(ValidationError):
        make_finding(confidence=1.5)


def test_report_links_recommendations_to_findings() -> None:
    finding = make_finding()
    recommendation = Recommendation(
        id="r1",
        finding_ids=["f1"],
        title="Increase body size",
        detail="Set body text to 16px or more on all viewports.",
        priority="high",
        effort="small",
    )
    report = AnalysisReport(
        id="9f0d3f7e-2a1a-4f8c-9f6e-2b3a4c5d6e7f",
        input=InputRef(type="url", url="https://example.com", label="https://example.com"),
        context="auto",
        findings=[finding],
        recommendations=[recommendation],
        engine=EngineInfo(version="0.1.0"),
        generated_at=datetime.now(UTC),
    )
    assert report.recommendations[0].finding_ids == ["f1"]


def test_report_rejects_orphan_recommendation() -> None:
    recommendation = Recommendation(
        id="r1",
        finding_ids=["missing"],
        title="Increase body size",
        detail="Set body text to 16px or more on all viewports.",
        priority="high",
        effort="small",
    )
    with pytest.raises(ValidationError, match="unknown findings"):
        AnalysisReport(
            id="9f0d3f7e-2a1a-4f8c-9f6e-2b3a4c5d6e7f",
            input=InputRef(type="url", url="https://example.com", label="https://example.com"),
            recommendations=[recommendation],
            engine=EngineInfo(version="0.1.0"),
            generated_at=datetime.now(UTC),
        )


def test_evidence_stage_bounds() -> None:
    with pytest.raises(ValidationError):
        Evidence(id="e1", type="metric", source_stage=9)
