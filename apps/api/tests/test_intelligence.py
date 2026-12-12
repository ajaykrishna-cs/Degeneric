"""Tests for the Phase 4 design intelligence layer.

Every test uses a controlled capture and, where a model is involved, a mock
provider. The assertions check the quality of the output: traceability to
findings, honest priority, no invented measurement and a working fallback.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from analysis_data import findings_for, make_result
from degeneric_api.analysis import analyse
from degeneric_api.intelligence import build_intelligence, classify_website
from degeneric_api.intelligence.providers import ProviderError, ProviderResponse, ReasoningRequest
from degeneric_api.intelligence.rules import build_baseline, group_findings
from degeneric_api.intelligence.validator import validate_recommendations
from degeneric_schemas.intelligence import DesignRecommendation


@dataclass
class MockProvider:
    """A deterministic stand-in for a reasoning provider."""

    text: str = ""
    error: Exception | None = None
    name: str = "mock"
    model: str = "mock-1"
    available: bool = True

    def complete(self, request: ReasoningRequest) -> ProviderResponse:
        self.request = request
        if self.error is not None:
            raise self.error
        return ProviderResponse(
            text=self.text,
            model=self.model,
            input_tokens=120,
            output_tokens=60,
            latency_ms=7,
            attempts=1,
            cost_usd=0.0002,
        )


def draft_payload(group_id: str, **overrides) -> str:
    item = {
        "group_id": group_id,
        "title": "Model hierarchy note",
        "interpretation": "The heading steps read as one level of emphasis.",
        "why_it_matters": "A reader cannot tell the section levels apart while scanning.",
        "suggested_improvement": (
            "Make the measured difference between levels easier to see and keep the typefaces."
        ),
        "expected_impact": "The sections become easier to tell apart.",
        "priority": "medium",
        "effort": "small",
        "confidence": 0.8,
        "principle_ids": ["visual-hierarchy"],
    }
    item.update(overrides)
    return json.dumps({"recommendations": [item]})


def intelligence_for(result, provider=None):
    analysis = analyse(result)
    return build_intelligence(analysis, result, provider=provider), analysis


def close_heading_result(**overrides):
    return make_result(desktop={"heading_sizes": {1: 32.0, 2: 30.0}}, **overrides)


# -- context classification -------------------------------------------------


def test_page_without_signals_is_unclassified() -> None:
    context = classify_website(make_result())
    assert context.primary_category == "other"
    assert context.ambiguous is True
    assert context.primary_confidence <= 0.5


def test_metadata_signals_classify_a_saas_page() -> None:
    result = make_result(
        title="Acme - Workflow automation platform for teams",
        description="Software for analytics, integrations and cloud automation.",
    )
    context = classify_website(result)
    assert context.primary_category == "saas"
    assert context.primary_confidence >= 0.32
    assert context.signals
    assert all(signal.category == "saas" for signal in context.signals)


def test_url_and_metadata_classify_documentation() -> None:
    result = make_result(
        title="Getting started - documentation",
        final_url="https://example.com/docs/getting-started",
    )
    context = classify_website(result)
    assert context.primary_category == "documentation"
    assert any(signal.kind == "url" for signal in context.signals)


def test_close_categories_keep_alternatives_and_uncertainty() -> None:
    result = make_result(
        title="Shop for products and buy online. Blog with newsletter and posts.",
    )
    context = classify_website(result)
    categories = {context.primary_category, *(alt.category for alt in context.alternatives)}
    assert {"ecommerce", "blog"} <= categories
    assert context.ambiguous is True


def test_strong_portfolio_signals_are_not_ambiguous() -> None:
    result = make_result(
        title="Jane Doe - Product designer portfolio",
        description="Selected work and case studies.",
        final_url="https://example.com/work",
    )
    context = classify_website(result)
    assert context.primary_category == "portfolio"
    assert context.ambiguous is False


# -- recommendations and traceability --------------------------------------


def test_clean_page_produces_no_recommendations() -> None:
    intelligence, analysis = intelligence_for(make_result())
    assert analysis.findings == []
    assert intelligence.recommendations == []
    assert intelligence.summary.total == 0
    assert sum(intelligence.summary.by_priority.values()) == 0


def test_every_recommendation_cites_existing_findings() -> None:
    result = make_result(
        desktop={
            "heading_sizes": {1: 32.0, 2: 30.0},
            "body_size": 12.0,
            "body_line_height": 18.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
            "alt_texts": [None, "Logo"],
        },
        mobile={"horizontal_overflow": True, "document_height": 6000},
    )
    intelligence, analysis = intelligence_for(result)
    known = {finding.id for finding in analysis.findings}
    assert intelligence.recommendations
    for recommendation in intelligence.recommendations:
        assert set(recommendation.finding_ids) <= known
        assert recommendation.measured_observations
        assert recommendation.principles
        assert recommendation.priority in {"critical", "high", "medium", "low"}
        assert 0 < recommendation.confidence <= 1
        assert recommendation.priority_reason


def test_related_typography_findings_share_one_recommendation() -> None:
    result = make_result(
        desktop={
            "heading_sizes": {1: 32.0, 2: 30.0},
            "body_size": 12.0,
            "body_line_height": 14.0,
        }
    )
    intelligence, analysis = intelligence_for(result)
    typography = [finding for finding in analysis.findings if finding.dimension == "typography"]
    recommendations = [
        recommendation
        for recommendation in intelligence.recommendations
        if recommendation.dimension == "typography"
    ]
    assert len(typography) == 3
    assert len(recommendations) == 2
    hierarchy = next(rec for rec in recommendations if rec.title.startswith("Make the heading"))
    assert len(hierarchy.finding_ids) == 1
    measured = " ".join(hierarchy.measured_observations)
    assert "Heading levels are close in size" in measured


def test_measured_text_comes_from_the_findings() -> None:
    intelligence, analysis = intelligence_for(make_result(desktop={"body_size": 12.0}))
    finding = findings_for(analysis, "typography")[0]
    recommendation = intelligence.recommendations[0]
    assert recommendation.measured_observations[0] == f"{finding.title} — {finding.description}"


def test_priority_orders_recommendations_safely() -> None:
    result = make_result(
        desktop={
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
            "body_size": 12.0,
        }
    )
    intelligence, _ = intelligence_for(result)
    priorities = [rec.priority for rec in intelligence.recommendations]
    assert priorities[0] == "critical"
    assert "critical" not in priorities[1:]


def test_contrast_failure_is_critical_and_design_preferences_are_not() -> None:
    contrast = make_result(
        desktop={
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )
    intelligence, _ = intelligence_for(contrast)
    rec = next(r for r in intelligence.recommendations if r.dimension == "accessibility")
    assert rec.priority == "critical"

    spacing = make_result(
        desktop={
            "spacing": [(float(v), 3) for v in (8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56)]
        }
    )
    intelligence, _ = intelligence_for(spacing)
    for recommendation in intelligence.recommendations:
        assert recommendation.priority != "critical"


def test_same_input_produces_the_same_recommendations() -> None:
    result = close_heading_result()
    first, _ = intelligence_for(result)
    second, _ = intelligence_for(result)
    assert [(r.id, r.priority, r.confidence) for r in first.recommendations] == [
        (r.id, r.priority, r.confidence) for r in second.recommendations
    ]


# -- model reasoning and validation ----------------------------------------


def test_valid_model_output_replaces_the_wording_only() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-hierarchy",
            interpretation="The measured h1 and h2 sizes are 32 and 30, so the step is small.",
        )
    )
    intelligence, analysis = intelligence_for(close_heading_result(), provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-hierarchy"
    )
    assert recommendation.authored_by == "model"
    assert recommendation.title == "Model hierarchy note"
    assert "32 and 30" in recommendation.interpretation
    assert recommendation.measured_observations[0].startswith("Heading levels are close in size")
    assert intelligence.reasoning.status == "completed"
    assert intelligence.reasoning.input_tokens == 120
    assert intelligence.reasoning.estimated_cost_usd == 0.0002
    assert intelligence.engine.prompt_versions["intelligence"] == "1.0"


def test_invented_measurement_is_rejected_and_rules_remain() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-hierarchy",
            suggested_improvement="Set the main heading to 72px and make the step visible.",
        )
    )
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-hierarchy"
    )
    assert recommendation.authored_by == "rules"
    assert any(issue.code == "unsupported_measurement" for issue in intelligence.validation.issues)
    assert intelligence.validation.rejected == 1


def test_invented_colour_is_rejected() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-hierarchy",
            suggested_improvement="Use #ff00aa for the headings.",
        )
    )
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-hierarchy"
    )
    assert recommendation.authored_by == "rules"
    assert any(issue.code == "unsupported_measurement" for issue in intelligence.validation.issues)


def test_model_cannot_raise_a_preference_to_critical() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-layout-spacing",
            priority="critical",
            principle_ids=["proximity"],
        )
    )
    spacing = make_result(
        desktop={
            "spacing": [(float(v), 3) for v in (8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56)]
        }
    )
    intelligence, _ = intelligence_for(spacing, provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-layout-spacing"
    )
    assert recommendation.priority == "low"
    assert any(issue.code == "priority_not_justified" for issue in intelligence.validation.issues)


def test_model_cannot_exceed_the_evidence_confidence() -> None:
    provider = MockProvider(text=draft_payload("rec-typography-hierarchy", confidence=0.99))
    intelligence, analysis = intelligence_for(close_heading_result(), provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-hierarchy"
    )
    finding_confidence = max(
        finding.confidence
        for finding in analysis.findings
        if finding.id in recommendation.finding_ids
    )
    assert recommendation.confidence <= finding_confidence
    assert any(issue.code == "confidence_inflated" for issue in intelligence.validation.issues)


def test_model_advice_that_contradicts_evidence_is_rejected() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-readability",
            suggested_improvement="Reduce the text size and tighten the line height.",
            principle_ids=["readability-size"],
        )
    )
    result = make_result(desktop={"body_size": 12.0})
    intelligence, _ = intelligence_for(result, provider)
    assert any(issue.code == "contradicts_evidence" for issue in intelligence.validation.issues)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-readability"
    )
    assert recommendation.authored_by == "rules"


def test_commerce_advice_on_an_editorial_page_is_flagged() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-hierarchy",
            suggested_improvement="Add to cart under each product card.",
            principle_ids=["visual-hierarchy"],
        )
    )
    result = close_heading_result(
        title="Magazine issue - essays and stories",
        description="A quarterly journal of long-form writing.",
        final_url="https://example.com/issue/4",
    )
    intelligence, _ = intelligence_for(result, provider)
    assert intelligence.context.primary_category == "editorial"
    assert any(issue.code == "context_mismatch" for issue in intelligence.validation.issues)


def test_chatbot_tone_is_rejected() -> None:
    provider = MockProvider(
        text=draft_payload(
            "rec-typography-hierarchy",
            why_it_matters="I think the headings are too similar.",
        )
    )
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    recommendation = next(
        rec for rec in intelligence.recommendations if rec.id == "rec-typography-hierarchy"
    )
    assert recommendation.authored_by == "rules"
    assert any(issue.code == "tone" for issue in intelligence.validation.issues)


def test_invalid_json_keeps_the_rules_report() -> None:
    provider = MockProvider(text="Here are my thoughts on your lovely website.")
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    assert intelligence.reasoning.status == "failed"
    assert intelligence.recommendations
    assert all(rec.authored_by == "rules" for rec in intelligence.recommendations)
    assert any("failed" in note for note in intelligence.limitations)


def test_provider_failure_keeps_the_rules_report() -> None:
    provider = MockProvider(error=ProviderError("The provider returned HTTP 503.", retryable=True))
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    assert intelligence.reasoning.status == "failed"
    assert intelligence.recommendations
    assert intelligence.validation.rejected == 0


def test_unknown_group_id_is_ignored() -> None:
    provider = MockProvider(text=draft_payload("rec-imaginary-group"))
    intelligence, _ = intelligence_for(close_heading_result(), provider)
    assert intelligence.reasoning.status == "failed"
    assert intelligence.recommendations
    assert all(rec.authored_by == "rules" for rec in intelligence.recommendations)


# -- validator in isolation ------------------------------------------------


def test_validator_removes_duplicate_recommendations() -> None:
    result = close_heading_result()
    analysis = analyse(result)
    context = classify_website(result)
    groups = group_findings(analysis.findings)
    group = groups[0]
    base = build_baseline(group, context, accessibility_present=False)
    duplicate = base.model_copy(update={"id": "rec-duplicate"})
    outcome = validate_recommendations(
        [base, duplicate],
        findings=analysis.findings,
        context=context,
        groups={group.id: group, "rec-duplicate": group},
    )
    assert len(outcome.recommendations) == 1
    assert any(issue.code == "duplicate" for issue in outcome.issues)


def test_validator_drops_contradictory_advice() -> None:
    result = make_result(desktop={"heading_sizes": {1: 32.0, 2: 30.0}, "body_size": 12.0})
    analysis = analyse(result)
    context = classify_website(result)
    groups = {group.id: group for group in group_findings(analysis.findings)}
    hierarchy_id = next(key for key in groups if "hierarchy" in key)
    readability_id = next(key for key in groups if "readability" in key)
    first = build_baseline(groups[hierarchy_id], context, accessibility_present=False)
    second = build_baseline(groups[readability_id], context, accessibility_present=False)
    first = first.model_copy(update={"suggested_improvement": "Increase the heading size."})
    second = second.model_copy(update={"suggested_improvement": "Decrease the heading size."})
    outcome = validate_recommendations(
        [first, second],
        findings=analysis.findings,
        context=context,
        groups=groups,
    )
    assert len(outcome.recommendations) == 1
    assert any(issue.code == "contradictory" for issue in outcome.issues)


def test_validator_rejects_a_recommendation_without_principles() -> None:
    result = close_heading_result()
    analysis = analyse(result)
    context = classify_website(result)
    groups = group_findings(analysis.findings)
    group = groups[0]
    base = build_baseline(group, context, accessibility_present=False)
    without = base.model_copy(update={"principles": []})
    outcome = validate_recommendations(
        [without],
        findings=analysis.findings,
        context=context,
        groups={group.id: group},
    )
    assert outcome.recommendations == []
    assert any(issue.code == "unsupported_principle" for issue in outcome.issues)


def test_recommendation_schema_requires_a_finding_reference() -> None:
    result = close_heading_result()
    analysis = analyse(result)
    context = classify_website(result)
    group = group_findings(analysis.findings)[0]
    base = build_baseline(group, context, accessibility_present=False)
    try:
        DesignRecommendation.model_validate({**base.model_dump(), "finding_ids": []})
    except ValueError:
        return
    raise AssertionError("a recommendation without a finding must be invalid")
