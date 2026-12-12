"""Screenshot analysis orchestration.

One entry point measures the image once, then runs every module. A module that
fails is recorded as unavailable and never stops the others, exactly as in the
Phase 3 engine. The result uses the same nine-dimension contract, so the report
and the recommendation layer need no special case.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from degeneric_schemas.design_analysis import (
    DIMENSIONS,
    AnalysisSummary,
    DataQuality,
    DesignAnalysis,
    DimensionReport,
)
from degeneric_schemas.findings import Dimension
from degeneric_schemas.report import EngineInfo

from degeneric_api.screenshot.image import ScreenshotImage
from degeneric_api.screenshot.modules import (
    MODULES,
    SEVERITY_ORDER,
    ShotContext,
    find_text_regions,
)
from degeneric_api.screenshot.ocr import read_words
from degeneric_api.screenshot.pixels import background_colour, dominant_colours
from degeneric_api.screenshot.regions import detect_regions

logger = logging.getLogger(__name__)

ENGINE_NAME = "degeneric-screenshot"
ENGINE_VERSION = "0.5.0"


def build_context(loaded: ScreenshotImage) -> ShotContext:
    """Measure the image once and hold everything the modules share."""
    image = loaded.image
    background = background_colour(image)
    regions = detect_regions(image, background)
    palette = dominant_colours(image)
    return ShotContext(
        image=image,
        regions=regions,
        background=background,
        palette=palette,
        text=find_text_regions(image, regions, background),
        words=read_words(image),
        width=image.width,
        height=image.height,
        scale=loaded.scale,
    )


def _dedupe(report: DimensionReport) -> DimensionReport:
    """Keep one finding per title, keeping the version with more confidence."""
    kept: dict[str, object] = {}
    for finding in report.findings:
        current = kept.get(finding.title)
        if current is None or finding.confidence > current.confidence:  # type: ignore[attr-defined]
            kept[finding.title] = finding
    unique = sorted(
        kept.values(),
        key=lambda finding: (SEVERITY_ORDER[finding.severity], -finding.confidence),  # type: ignore[attr-defined]
    )
    return report.model_copy(update={"findings": unique})


def _summary(reports: list[DimensionReport]) -> AnalysisSummary:
    by_severity = {"high": 0, "medium": 0, "low": 0}
    by_dimension: dict[str, int] = {}
    for report in reports:
        by_dimension[report.dimension] = len(report.findings)
        for finding in report.findings:
            by_severity[finding.severity] = by_severity.get(finding.severity, 0) + 1
    return AnalysisSummary(
        total=sum(by_dimension.values()),
        by_severity=by_severity,
        by_dimension=by_dimension,
    )


def analyse_screenshot(loaded: ScreenshotImage, *, job_id: str) -> DesignAnalysis:
    """Run every screenshot module and return the unified result."""
    context = build_context(loaded)
    logger.info(
        "screenshot_measurements_ready",
        extra={
            "extra_fields": {
                "job_id": job_id,
                "input_method": "screenshot",
                "extraction_success": True,
                "image_width": context.width,
                "image_height": context.height,
                "regions_measured": len(context.regions.blocks),
                "text_regions_measured": len(context.text),
                "ocr_words_measured": len(context.words) if context.words is not None else 0,
                "palette_colours_measured": len(context.palette),
                "dimensions_planned": len(MODULES),
            }
        },
    )

    reports: dict[Dimension, DimensionReport] = {}
    for dimension, module in MODULES:
        try:
            report = module(context)
        except Exception:  # noqa: BLE001 - one module must not stop the rest
            logger.exception(
                "screenshot_module_failed", extra={"extra_fields": {"module": dimension}}
            )
            report = DimensionReport(
                dimension=dimension,
                status="unavailable",
                unavailable=["This check failed unexpectedly and produced no findings."],
            )
        reports[dimension] = _dedupe(report)

    ordered = [
        reports.get(dimension)
        or DimensionReport(
            dimension=dimension,
            status="unavailable",
            unavailable=["This check was not run for this image."],
        )
        for dimension in DIMENSIONS
    ]
    findings = [finding for report in ordered for finding in report.findings]

    notes = [
        "All measurements come from image pixels. No HTML, DOM or CSS was read.",
    ]
    if context.words is None:
        notes.append("OCR is not installed, so the page text was not read.")
    for report in ordered:
        notes.extend(report.unavailable[:1])

    analysis = DesignAnalysis(
        id=job_id,
        input_type="screenshot",
        dimensions=ordered,
        findings=findings,
        summary=_summary(ordered),
        data_quality=DataQuality(viewports=["screenshot"], missing=[], notes=notes[:20]),
        engine=EngineInfo(name=ENGINE_NAME, version=ENGINE_VERSION),
        generated_at=datetime.now(UTC),
    )
    logger.info(
        "screenshot_analysis_validated",
        extra={
            "extra_fields": {
                "job_id": job_id,
                "input_method": "screenshot",
                "dimensions_evaluated": len(ordered),
                "findings_generated": len(analysis.findings),
                "response_validation": "passed",
                "final_status": analysis.status,
            }
        },
    )
    return analysis
