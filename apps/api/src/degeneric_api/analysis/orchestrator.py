"""Analysis orchestration.

One entry point receives a completed ingestion result and runs every module.
A module that fails is recorded as unavailable; it never stops the others.

The result always holds all nine dimensions in a fixed order, so a client can
render a stable report and see which checks ran.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Literal

from degeneric_schemas import IngestionResult
from degeneric_schemas.design_analysis import (
    DIMENSIONS,
    AnalysisSummary,
    DataQuality,
    DesignAnalysis,
    DimensionReport,
)
from degeneric_schemas.findings import Dimension
from degeneric_schemas.report import EngineInfo

from degeneric_api.analysis.accessibility import analyse_accessibility
from degeneric_api.analysis.collector import SEVERITY_ORDER
from degeneric_api.analysis.colour_analysis import analyse_colour
from degeneric_api.analysis.components import analyse_components
from degeneric_api.analysis.content import analyse_content
from degeneric_api.analysis.context import AnalysisContext
from degeneric_api.analysis.identity import analyse_identity
from degeneric_api.analysis.imagery import analyse_imagery
from degeneric_api.analysis.layout import analyse_layout
from degeneric_api.analysis.responsiveness import analyse_responsiveness
from degeneric_api.analysis.typography import analyse_typography

logger = logging.getLogger(__name__)

ENGINE_NAME = "degeneric-analysis"
ENGINE_VERSION = "0.3.0"

Module = Callable[[AnalysisContext], DimensionReport]

MODULES: tuple[tuple[Dimension, Module], ...] = (
    ("visual_identity", analyse_identity),
    ("typography", analyse_typography),
    ("layout", analyse_layout),
    ("colour", analyse_colour),
    ("components", analyse_components),
    ("imagery", analyse_imagery),
    ("content", analyse_content),
    ("responsiveness", analyse_responsiveness),
    ("accessibility", analyse_accessibility),
)


def analyse(
    result: IngestionResult,
    modules: Sequence[tuple[Dimension, Module]] | None = None,
    *,
    input_type: Literal["url", "project"] = "url",
) -> DesignAnalysis:
    """Run the analysis modules and return the unified result."""
    context = AnalysisContext.from_result(result)
    planned = list(modules if modules is not None else MODULES)
    element_count = sum(
        len(getattr(view.structure, name))
        for view in context.views.values()
        if view.structure is not None
        for name in (
            "sections",
            "landmarks",
            "main_containers",
            "headings",
            "paragraphs",
            "buttons",
            "links",
            "images",
            "forms",
            "repeated_groups",
        )
    )
    measurement_count = sum(
        len(getattr(getattr(view.styles, group), name))
        for view in context.views.values()
        if view.styles is not None
        for group, name in (
            ("typography", "styles"),
            ("typography", "families"),
            ("typography", "sizes_px"),
            ("typography", "headings"),
            ("colors", "palette"),
            ("colors", "text"),
            ("colors", "background"),
            ("colors", "border"),
            ("colors", "accent"),
            ("layout", "samples"),
            ("layout", "spacing_values"),
            ("layout", "radii_px"),
            ("layout", "container_widths_px"),
            ("assets", "images"),
            ("assets", "background_images"),
        )
    )
    logger.info(
        "analysis_started",
        extra={
            "extra_fields": {
                "job_id": result.id,
                "input_method": input_type,
                "capture_success": bool(context.views),
                "extraction_success": bool(context.views),
                "extracted_elements": element_count,
                "measurements": measurement_count,
                "normalized_views": len(context.views),
                "dimensions_planned": len(planned),
            }
        },
    )

    reports: dict[Dimension, DimensionReport] = {}
    for dimension, module in planned:
        try:
            report = module(context)
        except Exception:  # noqa: BLE001 - one module must not stop the rest
            logger.exception(
                "analysis_module_failed", extra={"extra_fields": {"module": dimension}}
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
            unavailable=["This check was not run for this capture."],
        )
        for dimension in DIMENSIONS
    ]
    findings = [finding for report in ordered for finding in report.findings]

    analysis = DesignAnalysis(
        id=result.id,
        input_type=input_type,
        dimensions=ordered,
        findings=findings,
        summary=_summary(ordered),
        data_quality=_data_quality(context, ordered),
        engine=EngineInfo(name=ENGINE_NAME, version=ENGINE_VERSION),
        generated_at=datetime.now(UTC),
    )
    logger.info(
        "analysis_response_validated",
        extra={
            "extra_fields": {
                "job_id": result.id,
                "input_method": input_type,
                "dimensions_evaluated": len(ordered),
                "findings_generated": len(analysis.findings),
                "response_validation": "passed",
                "final_status": analysis.status,
            }
        },
    )
    return analysis


def _dedupe(report: DimensionReport) -> DimensionReport:
    """Keep one finding per title, keeping the one with the most confidence."""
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


def _data_quality(context: AnalysisContext, reports: list[DimensionReport]) -> DataQuality:
    missing: list[str] = []
    for view in context.views.values():
        if view.styles is None:
            missing.append(f"No style measurements at {view.name}.")
        if view.structure is None:
            missing.append(f"No structure measurements at {view.name}.")
        if view.dom is None:
            missing.append(f"No DOM measurements at {view.name}.")
        if view.capture is None:
            missing.append(f"No capture at {view.name}.")
    notes: list[str] = []
    for report in reports:
        notes.extend(report.unavailable)
    return DataQuality(
        viewports=context.viewport_names,
        missing=missing[:30],
        notes=notes[:20],
    )
