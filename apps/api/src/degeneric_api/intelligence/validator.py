"""Recommendation validation.

No model output reaches the report unverified. The validator checks the claims
against the Phase 3 findings, the page context and the documented principles.
It rejects what cannot be supported and corrects what is exaggerated, and it
records every decision so the report can say what changed.

The checks are deliberately conservative: a false rejection costs one
recommendation, an invented measurement costs trust in the whole report.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from degeneric_schemas.design_analysis import AnalysisFinding
from degeneric_schemas.intelligence import (
    DesignRecommendation,
    ValidationIssue,
    WebsiteContext,
)

from degeneric_api.intelligence.knowledge import PRINCIPLES, PRIORITY_ORDER, principle_refs
from degeneric_api.intelligence.rules import (
    FindingGroup,
    accessibility_present,
    allowed_priorities,
    baseline_priority,
    entry_for,
)

NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")
HEX_PATTERN = re.compile(r"#[0-9a-fA-F]{3,8}\b")
SELECTOR_HINT = re.compile(r"nth-of-type|class=|#[a-zA-Z][\w-]*\s*\.")
CHATBOT_PATTERNS = (
    "as an ai",
    "as a language model",
    "i think",
    "i believe",
    "in my opinion",
    "let's",
    "let us",
    "chatbot",
    "you should definitely",
)

DIRECTION_PAIRS = (
    ("increase", "decrease"),
    ("larger", "smaller"),
    ("raise", "lower"),
    ("widen", "narrow"),
    ("expand", "reduce"),
    ("add", "remove"),
    ("more", "fewer"),
)
SHARED_NOUNS = (
    "heading",
    "text",
    "spacing",
    "size",
    "colour",
    "color",
    "font",
    "contrast",
    "padding",
    "margin",
    "width",
    "line",
)

#: Advice that directly contradicts a known finding.
FORBIDDEN_BY_TITLE: dict[str, tuple[str, ...]] = {
    "Body text is small": ("reduce the text size", "decrease the text size", "shrink the text"),
    "Body text line height is tight": ("tighter line height", "reduce the line height"),
    "Long lines of text": ("wider measure", "longer lines", "wider paragraphs"),
    "Text contrast is below the WCAG AA threshold": (
        "lower contrast",
        "reduce contrast",
        "lighter text",
    ),
    "Images are stretched out of proportion": ("stretch the image", "stretch images"),
    "Small tap targets at mobile width": ("make the buttons smaller", "reduce the button size"),
    "Body text shrinks on mobile": ("reduce the mobile text size", "shrink the body text"),
    "Heading levels are close in size": (
        "make the heading sizes closer",
        "use the same heading size",
    ),
}

#: Topic words that only make sense in one context.
CONTEXT_TERMS: dict[str, tuple[str, ...]] = {
    "ecommerce": ("add to cart", "checkout", "shopping cart", "product page", "product cards"),
    "documentation": ("api reference", "code sample", "swagger", "changelog", "docstring"),
    "editorial": ("byline", "masthead", "editorial calendar"),
    "portfolio": ("case study", "portfolio piece"),
    "saas": ("dashboard", "onboarding flow", "seat count"),
}

CHECKED = [
    "Finding traceability",
    "Evidence presence",
    "Measurement fidelity",
    "Element names",
    "Duplicate recommendations",
    "Contradictory advice",
    "Context relevance",
    "Priority justification",
    "Confidence honesty",
    "Supported principles",
    "Tone",
]


@dataclass
class ValidationResult:
    """The recommendations that passed, and the record of the rest."""

    recommendations: list[DesignRecommendation] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)
    checked: list[str] = field(default_factory=lambda: list(CHECKED))

    @property
    def rejected(self) -> int:
        return sum(1 for issue in self.issues if issue.action == "rejected")

    @property
    def flagged(self) -> int:
        return sum(1 for issue in self.issues if issue.action in {"flagged", "downgraded"})


def _issue(
    code: str, message: str, recommendation_id: str | None, action: str = "rejected"
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        message=message,
        recommendation_id=recommendation_id,
        action=action,  # type: ignore[arg-type]
    )


def _evidence_text(findings: list[AnalysisFinding]) -> str:
    parts: list[str] = []
    for finding in findings:
        parts.extend(
            (
                finding.title,
                finding.description,
                json.dumps(finding.evidence.observed, default=str),
                " ".join(finding.evidence.elements),
                " ".join(finding.evidence.viewports),
                finding.limitations or "",
            )
        )
    return " ".join(parts).lower()


def _prose(rec: DesignRecommendation) -> str:
    return " ".join(
        (
            rec.title,
            rec.interpretation,
            rec.why_it_matters,
            rec.suggested_improvement,
            rec.expected_impact,
        )
    ).lower()


def _numbers(text: str) -> set[str]:
    return {str(float(match)) for match in NUMBER_PATTERN.findall(text)}


def _check_measurements(
    rec: DesignRecommendation, findings: list[AnalysisFinding]
) -> ValidationIssue | None:
    """Every number in model text must exist in the cited evidence."""
    text = _prose(rec)
    known = _numbers(_evidence_text(findings))
    for match in NUMBER_PATTERN.findall(text):
        value = str(float(match))
        if value in known:
            continue
        if float(match) in {0.0, 1.0}:
            continue
        return _issue(
            "unsupported_measurement",
            f"The text states '{match}', which is not in the cited evidence.",
            rec.id,
        )
    for colour in HEX_PATTERN.findall(text):
        if colour.lower() not in _evidence_text(findings):
            return _issue(
                "unsupported_measurement",
                f"The text states the colour '{colour}', which is not in the cited evidence.",
                rec.id,
            )
    if SELECTOR_HINT.search(text) and "nth-of-type" not in _evidence_text(findings):
        return _issue(
            "unsupported_element",
            "The text names a selector that is not in the cited evidence.",
            rec.id,
        )
    return None


def _check_evidence_conflict(
    rec: DesignRecommendation, findings: list[AnalysisFinding]
) -> ValidationIssue | None:
    text = _prose(rec)
    for finding in findings:
        for phrase in FORBIDDEN_BY_TITLE.get(finding.title, ()):
            if phrase in text:
                return _issue(
                    "contradicts_evidence",
                    f"The advice says '{phrase}', which contradicts the finding '{finding.title}'.",
                    rec.id,
                )
    return None


def _check_context(rec: DesignRecommendation, context: WebsiteContext) -> ValidationIssue | None:
    if context.primary_confidence < 0.4 or context.ambiguous:
        return None
    text = _prose(rec)
    for category, terms in CONTEXT_TERMS.items():
        if category == context.primary_category:
            continue
        for term in terms:
            if term in text:
                return _issue(
                    "context_mismatch",
                    f"The advice uses '{term}', which does not fit the "
                    f"{context.primary_category} context.",
                    rec.id,
                    action="flagged",
                )
    return None


def _check_tone(rec: DesignRecommendation) -> ValidationIssue | None:
    text = _prose(rec)
    for pattern in CHATBOT_PATTERNS:
        if pattern in text:
            return _issue(
                "tone",
                f"The advice contains conversational text ('{pattern}'), "
                "which the report does not use.",
                rec.id,
            )
    return None


def _check_principles(
    rec: DesignRecommendation,
) -> tuple[DesignRecommendation, ValidationIssue | None]:
    known = [principle for principle in rec.principles if principle.id in PRINCIPLES]
    if not known:
        return rec, _issue(
            "unsupported_principle",
            "No supplied design principle supports this recommendation.",
            rec.id,
        )
    if len(known) != len(rec.principles):
        return rec.model_copy(update={"principles": known}), _issue(
            "unknown_principle",
            "A principle that is not in the knowledge base was removed.",
            rec.id,
            action="downgraded",
        )
    return rec, None


def _conflicting(first: DesignRecommendation, second: DesignRecommendation) -> bool:
    if first.dimension != second.dimension:
        return False
    first_text = _prose(first)
    second_text = _prose(second)
    for up, down in DIRECTION_PAIRS:
        for noun in SHARED_NOUNS:
            if (
                up in first_text
                and down in second_text
                and noun in first_text
                and noun in second_text
            ):
                return True
            if (
                down in first_text
                and up in second_text
                and noun in first_text
                and noun in second_text
            ):
                return True
    return False


def _review_model(
    rec: DesignRecommendation,
    referenced: list[AnalysisFinding],
    context: WebsiteContext,
) -> tuple[list[ValidationIssue], bool]:
    """Check model text. The boolean says whether the text must be dropped."""
    issues: list[ValidationIssue] = []
    blocking = _check_tone(rec) or _check_evidence_conflict(rec, referenced)
    if blocking is not None:
        return [blocking], True
    context_issue = _check_context(rec, context)
    if context_issue is not None:
        issues.append(context_issue)
    measurement_issue = _check_measurements(rec, referenced)
    if measurement_issue is not None:
        issues.append(measurement_issue)
        return issues, True
    return issues, False


def validate_recommendations(
    candidates: list[DesignRecommendation],
    *,
    findings: list[AnalysisFinding],
    context: WebsiteContext,
    groups: dict[str, FindingGroup],
    fallbacks: dict[str, DesignRecommendation] | None = None,
) -> ValidationResult:
    """Check, correct and de-duplicate the candidates.

    ``fallbacks`` maps a recommendation id to the rule version. When model
    text is rejected, the rule version takes its place, so a model mistake
    never removes advice that the findings support.
    """
    by_id = {finding.id: finding for finding in findings}
    availability = accessibility_present(findings)
    result = ValidationResult()

    for candidate in candidates:
        rec = candidate
        missing = [finding_id for finding_id in rec.finding_ids if finding_id not in by_id]
        if missing:
            result.issues.append(
                _issue("unknown_finding", f"Unknown finding ids: {missing}.", rec.id)
            )
            continue
        referenced = [by_id[finding_id] for finding_id in rec.finding_ids]
        if not any(
            finding.evidence.observed or finding.evidence.elements for finding in referenced
        ):
            result.issues.append(
                _issue("no_evidence", "The cited findings hold no evidence.", rec.id)
            )
            continue

        rec, principle_issue = _check_principles(rec)
        if principle_issue is not None:
            result.issues.append(principle_issue)
            if principle_issue.code == "unsupported_principle":
                continue

        if rec.authored_by == "model":
            model_issues, fatal = _review_model(rec, referenced, context)
            result.issues.extend(model_issues)
            if fatal:
                fallback = (fallbacks or {}).get(rec.id)
                if fallback is None:
                    continue
                rec = fallback

        group = groups.get(rec.id)
        if group is None:
            result.issues.append(
                _issue(
                    "unknown_group", "The recommendation does not answer a finding group.", rec.id
                )
            )
            continue

        allowed = allowed_priorities(group, context, accessibility_present=availability)
        if rec.priority not in allowed:
            baseline, _, _ = baseline_priority(
                entry_for(group), group, context, accessibility_present=availability
            )
            corrected = rec.model_copy(update={"priority": baseline})
            result.issues.append(
                _issue(
                    "priority_not_justified",
                    f"Priority '{rec.priority}' is not supported; the rules set '{baseline}'.",
                    rec.id,
                    action="downgraded",
                )
            )
            rec = corrected

        cap = max(finding.confidence for finding in referenced)
        if rec.confidence > cap + 0.02:
            result.issues.append(
                _issue(
                    "confidence_inflated",
                    f"Confidence {rec.confidence} exceeds the evidence confidence {cap}.",
                    rec.id,
                    action="downgraded",
                )
            )
            rec = rec.model_copy(update={"confidence": round(cap, 2)})
        if rec.confidence <= 0:
            result.issues.append(
                _issue("confidence_invalid", "Confidence must be above zero.", rec.id)
            )
            continue

        if any(
            not getattr(rec, name)
            for name in ("interpretation", "why_it_matters", "suggested_improvement")
        ):
            result.issues.append(_issue("incomplete_text", "One prose field is empty.", rec.id))
            continue

        duplicate = _duplicate_of(rec, result.recommendations)
        if duplicate is not None:
            result.issues.append(
                _issue(
                    "duplicate",
                    f"It answers the same findings as '{duplicate.id}'.",
                    rec.id,
                )
            )
            continue

        conflicting = next(
            (kept for kept in result.recommendations if _conflicting(rec, kept)), None
        )
        if conflicting is not None:
            keep, drop = _preferred(rec, conflicting)
            result.issues.append(
                _issue(
                    "contradictory",
                    f"Its advice contradicts '{conflicting.id}'.",
                    drop.id,
                )
            )
            result.recommendations = [item for item in result.recommendations if item.id != drop.id]
            if keep is rec:
                result.recommendations.append(rec)
            else:
                result.recommendations.append(keep)
            continue

        result.recommendations.append(rec)

    result.recommendations.sort(
        key=lambda rec: (PRIORITY_ORDER[rec.priority], -rec.confidence, rec.id)
    )
    return result


def _duplicate_of(
    rec: DesignRecommendation, kept: list[DesignRecommendation]
) -> DesignRecommendation | None:
    key = frozenset(rec.finding_ids)
    title = rec.title.strip().lower()
    for other in kept:
        if frozenset(other.finding_ids) == key or other.title.strip().lower() == title:
            return other
    return None


def _preferred(
    first: DesignRecommendation, second: DesignRecommendation
) -> tuple[DesignRecommendation, DesignRecommendation]:
    first_key = (PRIORITY_ORDER[first.priority], -first.confidence)
    second_key = (PRIORITY_ORDER[second.priority], -second.confidence)
    return (first, second) if first_key <= second_key else (second, first)


def refreshed_principles(ids: list[str]) -> list:
    """Public helper for callers that build recommendation fields by hand."""
    return principle_refs(ids)  # type: ignore[return-value]
