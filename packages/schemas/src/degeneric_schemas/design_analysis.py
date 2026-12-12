"""Design analysis contracts: the output of the Phase 3 analysis engine.

An analysis reads an :class:`~degeneric_schemas.ingestion.IngestionResult` and
returns findings. A finding is an observation backed by measurements taken from
that result. It is not a recommendation: suggestions belong to Phase 4.

Invariants:

- Every dimension appears exactly once in ``DesignAnalysis.dimensions``.
- Every finding is listed in ``findings`` and under its own dimension.
- A finding without evidence is invalid; evidence holds at least one entry.
- ``limitations`` states what the check could not prove.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, model_validator

from degeneric_schemas.base import DegenericModel
from degeneric_schemas.findings import Dimension
from degeneric_schemas.report import EngineInfo

Severity = Literal["high", "medium", "low"]
# ``screenshot`` marks a finding measured from image pixels only. It was added
# in Phase 5 and does not change the meaning of the earlier three values.
AnalysisMethod = Literal["deterministic", "heuristic", "pixels", "screenshot", "source"]
ModuleStatus = Literal["complete", "partial", "unavailable"]

DIMENSIONS: tuple[Dimension, ...] = (
    "visual_identity",
    "typography",
    "layout",
    "colour",
    "components",
    "imagery",
    "content",
    "responsiveness",
    "accessibility",
)


class FindingEvidence(DegenericModel):
    """The measurements behind one finding.

    ``observed`` holds the numbers and values the check read. ``elements`` and
    ``viewports`` say where they were found, so a reader can look again.
    """

    observed: dict[str, Any] = Field(default_factory=dict)
    elements: list[str] = Field(default_factory=list, max_length=20)
    viewports: list[str] = Field(default_factory=list, max_length=6)


class AnalysisFinding(DegenericModel):
    """One design observation with its proof.

    ``analysis_method`` records how the finding was produced. Phase 3 uses
    deterministic rules and heuristics only; ``model`` reasoning is Phase 4.
    """

    id: str = Field(min_length=1, max_length=64)
    dimension: Dimension
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=1000)
    severity: Severity
    confidence: float = Field(ge=0.0, le=1.0)
    analysis_method: AnalysisMethod = "deterministic"
    evidence: FindingEvidence
    limitations: str | None = Field(default=None, max_length=600)


class DimensionReport(DegenericModel):
    """The result of one analysis module.

    ``checked`` lists what the module evaluated. ``unavailable`` lists what it
    could not evaluate and why, so a thin report is never mistaken for a clean
    one.
    """

    dimension: Dimension
    status: ModuleStatus = "complete"
    findings: list[AnalysisFinding] = Field(default_factory=list)
    checked: list[str] = Field(default_factory=list, max_length=20)
    unavailable: list[str] = Field(default_factory=list, max_length=20)


class AnalysisSummary(DegenericModel):
    """Counts used by clients for a short overview. Not a design score."""

    total: int = Field(ge=0)
    by_severity: dict[str, int] = Field(default_factory=dict)
    by_dimension: dict[str, int] = Field(default_factory=dict)


class DataQuality(DegenericModel):
    """Which viewports were analysed and which inputs were missing."""

    viewports: list[str] = Field(default_factory=list, max_length=6)
    missing: list[str] = Field(default_factory=list, max_length=30)
    notes: list[str] = Field(default_factory=list, max_length=20)


class DesignAnalysis(DegenericModel):
    """The complete Phase 3 result for one completed ingestion."""

    id: str = Field(min_length=1, max_length=64)
    status: Literal["completed"] = "completed"
    # Which input produced the findings. Defaults to ``url`` so existing
    # reports keep their meaning.
    input_type: Literal["url", "screenshot", "project"] = "url"
    project_type: str | None = Field(default=None, max_length=40)
    project_pages: list[str] = Field(default_factory=list, max_length=10)
    action_prompts: list[str] = Field(default_factory=list, max_length=30)
    dimensions: list[DimensionReport] = Field(min_length=9, max_length=9)
    findings: list[AnalysisFinding] = Field(default_factory=list)
    summary: AnalysisSummary
    data_quality: DataQuality
    engine: EngineInfo
    generated_at: datetime

    @model_validator(mode="after")
    def check_dimensions_and_findings(self) -> "DesignAnalysis":
        names = [report.dimension for report in self.dimensions]
        if set(names) != set(DIMENSIONS) or len(names) != len(set(names)):
            raise ValueError("each of the nine dimensions must appear exactly once")
        seen: set[str] = set()
        for report in self.dimensions:
            for finding in report.findings:
                if finding.dimension != report.dimension:
                    raise ValueError(f"finding '{finding.id}' is filed under '{report.dimension}'")
                if finding.id in seen:
                    raise ValueError(f"duplicate finding id: {finding.id}")
                seen.add(finding.id)
        if seen != {finding.id for finding in self.findings}:
            raise ValueError("findings must match the findings listed in each dimension")
        return self
