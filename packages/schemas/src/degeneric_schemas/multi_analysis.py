"""Contracts for comparing a small, user-selected set of pages."""

from typing import Literal

from pydantic import Field, field_validator

from degeneric_schemas.action_plan import ActionPlan
from degeneric_schemas.base import DegenericModel
from degeneric_schemas.design_analysis import (
    AnalysisSummary,
    DesignAnalysis,
    FindingEvidence,
    Severity,
)
from degeneric_schemas.ingestion import IngestionResult
from degeneric_schemas.intelligence import DesignIntelligence


class MultiAnalysisRequest(DegenericModel):
    """Two to five URLs submitted as one comparison set."""

    urls: list[str] = Field(min_length=2, max_length=5)

    @field_validator("urls")
    @classmethod
    def normalize_urls(cls, urls: list[str]) -> list[str]:
        normalized = [url.strip() for url in urls]
        if any(not url for url in normalized):
            raise ValueError("URLs cannot be empty.")
        if len({url.casefold() for url in normalized}) != len(normalized):
            raise ValueError("URLs must be unique.")
        return normalized


class MultiPageFinding(DegenericModel):
    id: str = Field(min_length=1, max_length=64)
    dimension: Literal["typography", "colour", "components", "layout", "accessibility"]
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=1000)
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    analysis_method: Literal["multi_page"] = "multi_page"
    evidence: FindingEvidence
    limitations: str | None = Field(default=None, max_length=600)
    pages_affected: list[str] = Field(min_length=2, max_length=5)
    related_finding_ids: list[str] = Field(default_factory=list, max_length=30)


class MultiPageComparison(DegenericModel):
    findings: list[MultiPageFinding] = Field(default_factory=list, max_length=50)
    summary: AnalysisSummary
    limitations: list[str] = Field(default_factory=list, max_length=20)
    action_prompts: list[str] = Field(default_factory=list, max_length=30)


class MultiPagePage(DegenericModel):
    result: IngestionResult
    analysis: DesignAnalysis
    intelligence: DesignIntelligence | None = None


class MultiPageResult(DegenericModel):
    pages: list[MultiPagePage] = Field(min_length=2, max_length=5)
    comparison: MultiPageComparison
    action_plan: ActionPlan | None = None
