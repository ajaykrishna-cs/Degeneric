"""Design intelligence orchestration.

One entry point takes the Phase 3 result and builds the Phase 4 report:

1. classify the page context (deterministic);
2. group related findings and build a rule-based recommendation for each group;
3. optionally ask one model for better wording and context reasoning;
4. validate every recommendation, keeping the measured fields untouched;
5. return the report with a record of what ran, what it cost and what failed.

A model failure never removes a recommendation: the rules built one already.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from degeneric_schemas import DesignAnalysis, IngestionResult
from degeneric_schemas.intelligence import (
    DesignIntelligence,
    DesignRecommendation,
    IntelligenceSummary,
    KeyObservation,
    ReasoningInfo,
    RecommendationValidation,
    ValidationIssue,
)
from degeneric_schemas.report import EngineInfo
from pydantic import ValidationError

from degeneric_api.intelligence.context import classify_website, screenshot_context
from degeneric_api.intelligence.knowledge import PRIORITY_ORDER, principle_refs
from degeneric_api.intelligence.providers import ReasoningProvider
from degeneric_api.intelligence.reasoning import DraftRecommendation, request_reasoning
from degeneric_api.intelligence.rules import (
    FindingGroup,
    accessibility_present,
    build_baseline,
    group_findings,
)
from degeneric_api.intelligence.validator import validate_recommendations

logger = logging.getLogger(__name__)

ENGINE_NAME = "degeneric-intelligence"
ENGINE_VERSION = "0.4.0"
PRIORITIES = ("critical", "high", "medium", "low")
MAX_RECOMMENDATIONS = 14


def _enrich(
    base: DesignRecommendation,
    draft: DraftRecommendation,
    group: FindingGroup,
    *,
    pre_issues: list[ValidationIssue],
) -> DesignRecommendation:
    """Apply model wording to a rule recommendation, keeping measured fields."""
    priority = draft.priority if draft.priority in PRIORITIES else base.priority
    effort = draft.effort if draft.effort in {"small", "medium", "large"} else base.effort
    principles = [
        ref
        for ref in principle_refs(draft.principle_ids)
        if ref["id"] in {p.id for p in base.principles}
    ] or principle_refs(entry_ids(group))
    confidence = draft.confidence
    if not isinstance(confidence, (int, float)) or not 0 < confidence <= 1:
        confidence = base.confidence

    updates = {
        "title": (draft.title.strip() or base.title)[:160],
        "interpretation": (draft.interpretation.strip() or base.interpretation)[:1000],
        "why_it_matters": (draft.why_it_matters.strip() or base.why_it_matters)[:1000],
        "suggested_improvement": (
            draft.suggested_improvement.strip() or base.suggested_improvement
        )[:1000],
        "expected_impact": (draft.expected_impact.strip() or base.expected_impact)[:600],
        "priority": priority,
        "effort": effort,
        "confidence": round(float(confidence), 2),
        "principles": principles,
        "authored_by": "model",
    }
    try:
        return DesignRecommendation.model_validate({**base.model_dump(), **updates})
    except ValidationError as error:
        pre_issues.append(
            ValidationIssue(
                code="invalid_model_text",
                message=(
                    f"The model text for '{group.id}' did not fit the schema: "
                    f"{error.error_count()} field error(s)."
                ),
                recommendation_id=group.id,
                action="rejected",
            )
        )
        return base


def entry_ids(group: FindingGroup) -> list[str]:
    """Principle ids the rules attach to a group, for the model fallback."""
    from degeneric_api.intelligence.rules import entry_for

    return list(entry_for(group).principles)


def _key_observations(analysis: DesignAnalysis) -> list[KeyObservation]:
    ordered = sorted(
        analysis.findings,
        key=lambda finding: (
            PRIORITY_ORDER[{"high": "high", "medium": "medium", "low": "low"}[finding.severity]],
            -finding.confidence,
        ),
    )
    observations = [
        KeyObservation(
            text=f"{finding.title}: {finding.description}"[:600],
            kind="measured",
            finding_ids=[finding.id],
        )
        for finding in ordered[:4]
    ]
    return observations


def _summary(recommendations: list[DesignRecommendation]) -> IntelligenceSummary:
    by_priority = {priority: 0 for priority in PRIORITIES}
    by_dimension: dict[str, int] = {}
    for recommendation in recommendations:
        by_priority[recommendation.priority] = by_priority.get(recommendation.priority, 0) + 1
        by_dimension[recommendation.dimension] = by_dimension.get(recommendation.dimension, 0) + 1
    return IntelligenceSummary(
        total=len(recommendations),
        by_priority=by_priority,
        by_dimension=by_dimension,
        top_recommendation_ids=[rec.id for rec in recommendations[:3]],
    )


def _limitations(
    *,
    context_ambiguous: bool,
    validation: RecommendationValidation,
    reasoning: ReasoningInfo,
    screenshot: bool = False,
) -> list[str]:
    limitations = [
        "Recommendations are advice. Degeneric does not change a website and cannot confirm a fix.",
    ]
    if screenshot:
        limitations.append(
            "The advice comes from one image. Markup, behaviour and other pages are unknown."
        )
    else:
        limitations.append(
            "Only the captured page was analysed. Other pages of the site may differ."
        )
    if context_ambiguous:
        limitations.append(
            "The page purpose is uncertain, so advice that only fits one kind of site is limited."
        )
    if reasoning.status == "not_configured":
        limitations.append(
            "No model provider is configured. Interpretations come from the documented rules."
        )
    elif reasoning.status == "failed":
        limitations.append(
            "Model reasoning failed or returned unusable output. "
            "The deterministic rules built the report."
        )
    if validation.rejected:
        limitations.append(
            f"{validation.rejected} model recommendation(s) were rejected because "
            "they were not supported by the findings."
        )
    if not limitations:
        limitations.append("No design recommendation could be supported for this capture.")
    return limitations[:10]


def build_intelligence(
    analysis: DesignAnalysis,
    result: IngestionResult | None = None,
    provider: ReasoningProvider | None = None,
) -> DesignIntelligence:
    """Build the Phase 4 report from a completed Phase 3 analysis.

    ``result`` is ``None`` for an image-only analysis. The context then stays
    ``other`` and no model is called, because a screenshot holds no page text
    or structure to reason about.
    """
    context = classify_website(result) if result is not None else screenshot_context()
    groups = group_findings(analysis.findings)
    availability = accessibility_present(analysis.findings)
    baseline: dict[str, DesignRecommendation] = {
        group.id: build_baseline(group, context, accessibility_present=availability)
        for group in groups
    }
    candidates = dict(baseline)

    reasoning = (
        ReasoningInfo()
        if result is not None
        else ReasoningInfo(
            provider="none",
            status="unavailable",
            error="Model reasoning needs page text and structure, which an image does not hold.",
        )
    )
    pre_issues: list[ValidationIssue] = []
    if provider is not None and groups and result is not None:
        outcome = request_reasoning(provider, result, context, groups)
        reasoning = outcome.info
        for group in groups:
            draft = outcome.drafts.get(group.id)
            if draft is not None:
                candidates[group.id] = _enrich(
                    candidates[group.id], draft, group, pre_issues=pre_issues
                )

    validation = validate_recommendations(
        list(candidates.values()),
        findings=analysis.findings,
        context=context,
        groups={group.id: group for group in groups},
        fallbacks=baseline,
    )
    if pre_issues:
        validation.issues.extend(pre_issues)
    recommendations = validation.recommendations[:MAX_RECOMMENDATIONS]

    engine = EngineInfo(name=ENGINE_NAME, version=ENGINE_VERSION)
    if reasoning.status == "completed" and reasoning.prompt_version:
        engine = engine.model_copy(
            update={"prompt_versions": {"intelligence": reasoning.prompt_version}}
        )

    return DesignIntelligence(
        id=analysis.id,
        context=context,
        key_observations=_key_observations(analysis),
        recommendations=recommendations,
        summary=_summary(recommendations),
        validation=RecommendationValidation(
            checked=validation.checked,
            issues=validation.issues[:40],
            rejected=validation.rejected,
            flagged=validation.flagged,
            notes=_validation_notes(validation),
        ),
        reasoning=reasoning,
        limitations=_limitations(
            context_ambiguous=context.ambiguous or context.primary_category == "other",
            validation=validation,
            reasoning=reasoning,
            screenshot=result is None,
        ),
        engine=engine,
        generated_at=datetime.now(UTC),
    )


def _validation_notes(validation) -> list[str]:
    notes: list[str] = []
    if validation.rejected:
        notes.append(f"{validation.rejected} recommendation(s) were rejected.")
    if validation.flagged:
        notes.append(f"{validation.flagged} recommendation(s) were corrected or flagged.")
    if validation.recommendations:
        notes.append(
            f"{len(validation.recommendations)} recommendation(s) cite existing "
            "findings and pass every check."
        )
    return notes
