"""Tests for the Phase 3 analysis engine.

Each test feeds a controlled capture and checks the exact finding. A clean
fixture proves the engine stays quiet when the design is coherent.
"""

from __future__ import annotations

import pytest
from analysis_data import findings_for, make_result, titles
from degeneric_api.analysis import analyse
from degeneric_api.analysis.colour_analysis import analyse_colour
from degeneric_api.analysis.context import AnalysisContext
from degeneric_api.analysis.typography import analyse_typography
from degeneric_schemas import DIMENSIONS, DesignAnalysis, DimensionReport
from degeneric_schemas.design_analysis import AnalysisFinding, FindingEvidence


def test_clean_page_reports_no_typography_findings() -> None:
    analysis = analyse(make_result())
    assert titles(analysis, "typography") == []


def test_close_heading_steps_are_reported_with_sizes() -> None:
    analysis = analyse(make_result(desktop={"heading_sizes": {1: 32.0, 2: 30.0, 3: 28.0}}))
    findings = findings_for(analysis, "typography")
    assert [finding.title for finding in findings] == ["Heading levels are close in size"]
    observed = findings[0].evidence.observed
    assert observed["sizes_px"] == {"h1": 32.0, "h2": 30.0, "h3": 28.0}
    assert len(observed["pairs"]) == 2
    assert findings[0].confidence >= 0.8


def test_inverted_heading_order_is_reported() -> None:
    analysis = analyse(make_result(desktop={"heading_sizes": {1: 24.0, 2: 40.0}}))
    assert "Heading levels are not ordered by size" in titles(analysis, "typography")


def test_small_body_text_is_reported() -> None:
    analysis = analyse(make_result(desktop={"body_size": 13.0}))
    findings = findings_for(analysis, "typography")
    assert "Body text is small" in [finding.title for finding in findings]


def test_tight_line_height_is_reported() -> None:
    analysis = analyse(make_result(desktop={"body_size": 16.0, "body_line_height": 20.0}))
    assert "Body text line height is tight" in titles(analysis, "typography")


def test_many_families_and_sizes_are_reported_once() -> None:
    families = [("Inter", 40), ("Georgia", 30), ("Mono", 20), ("Script", 10)]
    sizes = [float(size) for size in range(10, 30)]
    result = make_result(
        desktop={
            "families": families,
            "font_sizes": sizes,
            "body_size": 14.0,
            "heading_sizes": {},
        }
    )
    report = titles(analyse(result), "typography")
    assert report.count("Many distinct font sizes") == 1
    assert "Several font families are in use" in report


def test_low_contrast_text_is_reported() -> None:
    result = make_result(
        desktop={
            "text_colors": [("#777777", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )
    analysis = analyse(result)
    findings = findings_for(analysis, "accessibility")
    contrast = [finding for finding in findings if "contrast" in finding.title.lower()]
    assert len(contrast) == 1
    assert contrast[0].evidence.observed["pairs"][0]["ratio"] < 4.5
    assert contrast[0].analysis_method == "heuristic"


def test_small_background_panel_is_not_used_for_contrast() -> None:
    # A blue panel with 16 uses is not the background of 500 body-text elements.
    result = make_result(
        desktop={
            "text_colors": [("#666666", 500)],
            "background_colors": [("#2b5b84", 16)],
        }
    )
    analysis = analyse(result)
    assert not [f for f in findings_for(analysis, "accessibility") if "contrast" in f.title.lower()]
    report = [item for item in analysis.dimensions if item.dimension == "accessibility"][0]
    assert any("enough of the page" in note for note in report.unavailable)


def test_strong_contrast_is_not_reported() -> None:
    result = make_result(
        desktop={
            "text_colors": [("#111111", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )
    analysis = analyse(result)
    assert not [f for f in findings_for(analysis, "accessibility") if "contrast" in f.title.lower()]


def test_near_identical_colours_are_reported() -> None:
    palette = [("#111111", "text", 5), ("#121212", "text", 4)]
    analysis = analyse(make_result(desktop={"palette": palette}))
    assert "Near-identical colours are used as separate values" in titles(analysis, "colour")


def test_large_palette_is_reported() -> None:
    palette = [(f"#1{i:01x}{i:01x}22", "text", 2) for i in range(20)]
    analysis = analyse(make_result(desktop={"palette": palette}))
    assert "Large colour palette" in titles(analysis, "colour")


def test_spacing_without_a_scale_is_reported() -> None:
    spacing = [(float(value), 3) for value in (8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56)]
    analysis = analyse(make_result(desktop={"spacing": spacing}))
    assert "Spacing is not consolidated" in titles(analysis, "layout")


def test_clean_spacing_scale_is_not_reported() -> None:
    spacing = [(8.0, 12), (16.0, 9), (24.0, 7), (32.0, 4), (48.0, 3)]
    analysis = analyse(make_result(desktop={"spacing": spacing}))
    assert titles(analysis, "layout") == []


def test_off_grid_spacing_is_reported() -> None:
    spacing = [(5.0, 3), (7.0, 3), (9.0, 3), (11.0, 3), (13.0, 3)]
    analysis = analyse(make_result(desktop={"spacing": spacing}))
    assert "Spacing does not align to a common unit" in titles(analysis, "layout")


def test_component_variants_are_reported() -> None:
    buttons = [
        {
            "role": "button",
            "font_family": family,
            "font_size_px": size,
            "font_weight": weight,
            "line_height_px": size * 1.2,
            "letter_spacing_px": None,
            "text_align": "left",
            "color": "#111111",
            "element_count": 3,
            "selectors": ["button"],
        }
        for family, size, weight in (
            ("Inter", 14.0, 500),
            ("Inter", 18.0, 700),
            ("Georgia", 16.0, 400),
        )
    ]
    result = make_result(desktop={"extra_styles": buttons, "radii": [2.0, 4.0, 6.0, 8.0, 12.0]})
    report = titles(analyse(result), "components")
    assert "Buttons do not share one text style" in report
    assert "Many corner radii" in report


def test_upscaled_image_is_reported() -> None:
    images = [
        {
            "url": "https://example.com/a.jpg",
            "selector": "img.a",
            "rendered_width": 800.0,
            "rendered_height": 600.0,
            "natural_width": 400,
            "natural_height": 300,
        }
    ]
    analysis = analyse(make_result(desktop={"images": images}))
    assert "Images are displayed larger than their source" in titles(analysis, "imagery")


def test_distorted_image_is_reported() -> None:
    images = [
        {
            "url": "https://example.com/a.jpg",
            "selector": "img.a",
            "rendered_width": 800.0,
            "rendered_height": 300.0,
            "natural_width": 400,
            "natural_height": 300,
        }
    ]
    analysis = analyse(make_result(desktop={"images": images}))
    assert "Images are stretched out of proportion" in titles(analysis, "imagery")


def test_long_paragraphs_and_few_headings_are_reported() -> None:
    paragraphs = ["word " * 200, "word " * 180]
    result = make_result(
        desktop={
            "sections": 6,
            "heading_sizes": {1: 48.0, 2: 32.0},
            "paragraphs": paragraphs,
        }
    )
    report = titles(analyse(result), "content")
    assert "Long paragraphs" in report
    assert "Few headings for the page length" in report


def test_mobile_overflow_is_high_severity() -> None:
    result = make_result(mobile={"horizontal_overflow": True, "document_height": 6000})
    findings = findings_for(analyse(result), "responsiveness")
    overflow = [
        finding for finding in findings if "wider than the mobile viewport" in finding.title
    ]
    assert overflow and overflow[0].severity == "high"


def test_clean_responsive_capture_reports_nothing() -> None:
    analysis = analyse(make_result())
    assert titles(analysis, "responsiveness") == []


def test_small_mobile_tap_targets_are_reported() -> None:
    result = make_result(mobile={"buttons": [(120.0, 28.0), (120.0, 30.0)]})
    assert "Small tap targets at mobile width" in titles(analyse(result), "responsiveness")


def test_missing_alt_text_is_reported_but_empty_alt_is_not() -> None:
    result = make_result(desktop={"alt_texts": [None, "", "Logo"]})
    findings = findings_for(analyse(result), "accessibility")
    alt = [finding for finding in findings if finding.title == "Images have no alternative text"]
    assert len(alt) == 1
    assert alt[0].evidence.observed["images_without_alt"] == 1


def test_missing_main_landmark_is_reported() -> None:
    landmarks = ["header", "nav"]
    result = make_result(desktop={"landmarks": landmarks}, mobile={"landmarks": landmarks})
    assert "No main landmark" in titles(analyse(result), "accessibility")


def test_skipped_heading_level_is_reported() -> None:
    result = make_result(desktop={"heading_sizes": {1: 48.0, 3: 24.0}})
    assert "Heading levels are skipped" in titles(analyse(result), "accessibility")


def test_missing_page_language_is_reported() -> None:
    analysis = analyse(make_result(language=None))
    assert "Page language is not declared" in titles(analysis, "accessibility")


def test_missing_data_still_returns_all_nine_dimensions() -> None:
    analysis = analyse(make_result(with_data=False))
    assert isinstance(analysis, DesignAnalysis)
    assert [report.dimension for report in analysis.dimensions] == list(DIMENSIONS)
    assert analysis.findings == []
    assert all(report.status == "unavailable" for report in analysis.dimensions)
    assert analysis.data_quality.viewports == []


def test_module_failure_does_not_stop_other_modules() -> None:
    def broken(_context: AnalysisContext) -> DimensionReport:
        raise RuntimeError("boom")

    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result, modules=[("typography", broken), ("colour", analyse_colour)])
    by_name = {report.dimension: report for report in analysis.dimensions}
    assert by_name["typography"].status == "unavailable"
    assert by_name["typography"].unavailable
    assert by_name["colour"].status in {"complete", "partial"}
    assert by_name["layout"].status == "unavailable"
    assert len(analysis.dimensions) == 9


def test_duplicate_findings_are_merged() -> None:
    def duplicated(_context: AnalysisContext) -> DimensionReport:
        finding = AnalysisFinding(
            id="typography-001",
            dimension="typography",
            title="Repeated observation",
            description="The same observation twice.",
            severity="low",
            confidence=0.6,
            evidence=FindingEvidence(observed={"count": 1}),
        )
        stronger = finding.model_copy(
            update={"id": "typography-002", "confidence": 0.9}
        )
        return DimensionReport(
            dimension="typography", findings=[finding, stronger], checked=["repeat"]
        )

    analysis = analyse(make_result(), modules=[("typography", duplicated)])
    report = [item for item in analysis.dimensions if item.dimension == "typography"][0]
    assert len(report.findings) == 1
    assert report.findings[0].confidence == 0.9


def test_summary_matches_findings() -> None:
    result = make_result(desktop={"body_size": 12.0, "heading_sizes": {1: 32.0, 2: 30.0}})
    analysis = analyse(result)
    assert analysis.summary.total == len(analysis.findings)
    assert sum(analysis.summary.by_dimension.values()) == len(analysis.findings)
    assert sum(analysis.summary.by_severity.values()) == len(analysis.findings)


def test_finding_ids_are_unique_and_prefixed() -> None:
    result = make_result(desktop={"body_size": 12.0, "heading_sizes": {1: 32.0, 2: 30.0}})
    analysis = analyse(result)
    ids = [finding.id for finding in analysis.findings]
    assert len(ids) == len(set(ids))
    for finding in analysis.findings:
        assert finding.id.startswith(f"{finding.dimension}-")
        assert finding.evidence.observed
        assert finding.limitations is None or len(finding.limitations) > 10


def test_typography_module_runs_alone() -> None:
    context = AnalysisContext.from_result(make_result(desktop={"body_size": 12.0}))
    report = analyse_typography(context)
    assert isinstance(report, DimensionReport)
    assert report.dimension == "typography"
    assert "Body text size and line height" in report.checked


@pytest.mark.parametrize("dimension", list(DIMENSIONS))
def test_every_dimension_states_its_coverage(dimension: str) -> None:
    analysis = analyse(make_result())
    report = [item for item in analysis.dimensions if item.dimension == dimension][0]
    assert report.checked or report.unavailable
