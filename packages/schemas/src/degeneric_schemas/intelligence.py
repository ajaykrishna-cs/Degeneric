"""Design intelligence contracts: the output of the Phase 4 layer.

Phase 3 findings are observations. Phase 4 adds three separate things:

- a :class:`WebsiteContext` estimated from measured signals;
- a :class:`DesignRecommendation`, which cites the findings it answers and
  keeps the measured text apart from the interpretation and the suggestion;
- a validation record that says what was checked and what was refused.

Invariants:

- A recommendation references at least one finding id.
- ``measured_observations`` holds only text copied from those findings.
- ``interpretation`` and ``suggested_improvement`` are labelled by
  ``authored_by``: ``rules`` for deterministic text, ``model`` for model text.
- ``confidence`` never exceeds the confidence of the evidence it rests on.
- Every recommendation lists the design principles it applies.
"""

from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from degeneric_schemas.base import DegenericModel
from degeneric_schemas.findings import Dimension
from degeneric_schemas.report import EngineInfo

WebsiteCategory = Literal[
    "saas",
    "portfolio",
    "ecommerce",
    "editorial",
    "corporate",
    "creative_studio",
    "blog",
    "documentation",
    "landing_page",
    "other",
]

RecommendationPriority = Literal["critical", "high", "medium", "low"]
ImpactLevel = Literal["high", "medium", "low"]
ImplementationEffort = Literal["small", "medium", "large"]
Authorship = Literal["rules", "model"]
PrincipleStrength = Literal["strong", "moderate", "practice"]
ReasoningStatus = Literal["not_configured", "completed", "failed", "unavailable"]


class ContextSignal(DegenericModel):
    """One measured reason to believe the page has a given purpose."""

    kind: Literal["metadata", "structure", "page_text", "url"]
    category: WebsiteCategory
    value: str = Field(min_length=1, max_length=120)
    weight: float = Field(ge=0.0, le=1.0)
    explanation: str = Field(min_length=1, max_length=300)


class CategoryEstimate(DegenericModel):
    """One possible website category with its confidence."""

    category: WebsiteCategory
    confidence: float = Field(ge=0.0, le=1.0)
    signals: list[ContextSignal] = Field(default_factory=list, max_length=12)


class WebsiteContext(DegenericModel):
    """The likely purpose of the page, with its uncertainty kept visible.

    ``primary_category`` is ``other`` when the signals are too thin to decide.
    ``alternatives`` keeps the other plausible categories, so a client never
    shows one label as a fact.
    """

    primary_category: WebsiteCategory
    primary_confidence: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1, max_length=600)
    ambiguous: bool = False
    alternatives: list[CategoryEstimate] = Field(default_factory=list, max_length=4)
    signals: list[ContextSignal] = Field(default_factory=list, max_length=16)
    method: Literal["deterministic"] = "deterministic"
    limitations: list[str] = Field(default_factory=list, max_length=8)


class PrincipleRef(DegenericModel):
    """A design principle a recommendation applies, with its source."""

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=300)
    strength: PrincipleStrength = "moderate"


class KeyObservation(DegenericModel):
    """One short observation in the report's overview.

    ``kind`` is ``measured`` for a Phase 3 fact and ``interpretation`` for a
    reading of those facts. The interface styles them differently.
    """

    text: str = Field(min_length=1, max_length=600)
    kind: Literal["measured", "interpretation"] = "measured"
    finding_ids: list[str] = Field(default_factory=list, max_length=8)


class DesignRecommendation(DegenericModel):
    """A suggested improvement that answers one or more findings.

    The three prose fields stay separate on purpose:

    - ``measured_observations``: copied from the findings, never rewritten.
    - ``interpretation``: what the measured pattern may mean for this page.
    - ``suggested_improvement``: what to change, without inventing values.

    ``authored_by`` says whether the interpretation came from the
    deterministic rules or from a model. A model recommendation that failed
    validation never reaches this model.
    """

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    dimension: Dimension
    finding_ids: list[str] = Field(min_length=1, max_length=8)
    measured_observations: list[str] = Field(min_length=1, max_length=6)
    affected_elements: list[str] = Field(default_factory=list, max_length=12)
    interpretation: str = Field(min_length=1, max_length=1000)
    why_it_matters: str = Field(min_length=1, max_length=1000)
    suggested_improvement: str = Field(min_length=1, max_length=1000)
    expected_impact: str = Field(min_length=1, max_length=600)
    impact: ImpactLevel
    priority: RecommendationPriority
    priority_reason: str = Field(min_length=1, max_length=400)
    effort: ImplementationEffort
    confidence: float = Field(ge=0.0, le=1.0)
    principles: list[PrincipleRef] = Field(min_length=1, max_length=6)
    authored_by: Authorship = "rules"
    context_note: str | None = Field(default=None, max_length=400)


class ValidationIssue(DegenericModel):
    """A recommendation the validator refused or corrected."""

    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=400)
    recommendation_id: str | None = Field(default=None, max_length=64)
    action: Literal["rejected", "flagged", "downgraded"]


class RecommendationValidation(DegenericModel):
    """What the validator checked and what it removed."""

    checked: list[str] = Field(default_factory=list, max_length=20)
    issues: list[ValidationIssue] = Field(default_factory=list, max_length=40)
    rejected: int = Field(default=0, ge=0)
    flagged: int = Field(default=0, ge=0)
    notes: list[str] = Field(default_factory=list, max_length=10)


class ReasoningInfo(DegenericModel):
    """Which reasoning provider ran, and what it cost.

    ``not_configured`` means the deterministic rules built every
    recommendation. ``failed`` means a provider was configured but the call did
    not produce usable output; the rules still produced the report.
    """

    provider: str = Field(default="rules", max_length=64)
    model: str | None = Field(default=None, max_length=120)
    status: ReasoningStatus = "not_configured"
    prompt_version: str | None = Field(default=None, max_length=32)
    calls: int = Field(default=0, ge=0)
    attempts: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    latency_ms: int = Field(default=0, ge=0)
    error: str | None = Field(default=None, max_length=500)


class IntelligenceSummary(DegenericModel):
    """Counts for the report header. Not a design score."""

    total: int = Field(ge=0)
    by_priority: dict[str, int] = Field(default_factory=dict)
    by_dimension: dict[str, int] = Field(default_factory=dict)
    top_recommendation_ids: list[str] = Field(default_factory=list, max_length=3)


class DesignIntelligence(DegenericModel):
    """The complete Phase 4 result for one analysed capture."""

    id: str = Field(min_length=1, max_length=64)
    status: Literal["completed"] = "completed"
    context: WebsiteContext
    key_observations: list[KeyObservation] = Field(default_factory=list, max_length=6)
    recommendations: list[DesignRecommendation] = Field(default_factory=list)
    summary: IntelligenceSummary
    validation: RecommendationValidation
    reasoning: ReasoningInfo
    limitations: list[str] = Field(default_factory=list, max_length=10)
    engine: EngineInfo
    generated_at: datetime

    @model_validator(mode="after")
    def check_recommendations(self) -> "DesignIntelligence":
        seen: set[str] = set()
        for recommendation in self.recommendations:
            if recommendation.id in seen:
                raise ValueError(f"duplicate recommendation id: {recommendation.id}")
            seen.add(recommendation.id)
            if len(set(recommendation.finding_ids)) != len(recommendation.finding_ids):
                raise ValueError(
                    f"recommendation '{recommendation.id}' repeats a finding id"
                )
            if not recommendation.principles:
                raise ValueError(
                    f"recommendation '{recommendation.id}' has no design principle"
                )
        if sum(self.summary.by_priority.values()) != self.summary.total:
            raise ValueError("priority counts must match the recommendation total")
        if self.summary.total != len(self.recommendations):
            raise ValueError("summary total must match the recommendation count")
        return self
