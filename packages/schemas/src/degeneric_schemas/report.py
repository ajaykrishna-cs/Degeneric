"""Report contract: the document Degeneric returns to a user."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field, HttpUrl, model_validator

from degeneric_schemas.analysis import InputType
from degeneric_schemas.base import DegenericModel
from degeneric_schemas.findings import DesignFinding, Recommendation
from degeneric_schemas.website import SiteContext, WebsiteMetadata


class InputRef(DegenericModel):
    """What was analysed, in a form safe to store and show."""

    type: InputType
    url: HttpUrl | None = None
    label: str = Field(min_length=1, max_length=300)


class EngineInfo(DegenericModel):
    """Which engine version produced a report.

    Recorded so a report can be reproduced and compared after the engine
    changes. ``prompt_versions`` is empty until the AI layer exists.
    """

    name: str = "degeneric"
    version: str = Field(min_length=1, max_length=32)
    prompt_versions: dict[str, str] = Field(default_factory=dict)


class AnalysisReport(DegenericModel):
    """One complete analysis result.

    Invariants:

    - ``context`` is the site profile actually used for judgement.
    - Every recommendation points at findings present in this report.
    - ``engine`` identifies the code and prompt versions used.
    """

    id: UUID
    job_id: UUID | None = None
    input: InputRef
    metadata: WebsiteMetadata | None = None
    context: SiteContext = "auto"
    summary: str = Field(default="", max_length=4000)
    findings: list[DesignFinding] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    engine: EngineInfo
    generated_at: datetime
    extra: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_recommendations_reference_findings(self) -> "AnalysisReport":
        known = {finding.id for finding in self.findings}
        for recommendation in self.recommendations:
            missing = [fid for fid in recommendation.finding_ids if fid not in known]
            if missing:
                raise ValueError(
                    f"recommendation '{recommendation.id}' references unknown findings: {missing}"
                )
        return self
