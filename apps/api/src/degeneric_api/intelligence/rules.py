"""Deterministic recommendation rules.

The rules do the work that must not depend on a model:

- group related findings into one fix;
- set a priority floor, effort and expected impact;
- write a baseline interpretation and suggestion;
- keep aesthetic findings low on a deliberately sparse page.

A model may improve the wording later. It cannot lower the floor, invent a
measurement or add a finding.
"""

from __future__ import annotations

from dataclasses import dataclass

from degeneric_schemas.design_analysis import AnalysisFinding
from degeneric_schemas.findings import Dimension
from degeneric_schemas.intelligence import (
    DesignRecommendation,
    WebsiteContext,
)

from degeneric_api.intelligence.knowledge import (
    AESTHETIC_THEMES,
    CRITICAL_THEMES,
    PLAYBOOK,
    PRIORITY_LADDER,
    PRIORITY_ORDER,
    PlaybookEntry,
    principle_refs,
)

THEME_BY_TITLE: dict[str, str] = {
    # Screenshot-only titles (Phase 5). The measurement method differs, the
    # advice does not: these map to the same playbook themes as the DOM checks.
    "Text lines are tightly set": "typography:readability",
    "Content blocks are not aligned to a common left edge": "layout:alignment",
    "One side of the image carries most of the visual weight": "layout:balance",
    "Similar components have inconsistent widths": "components:consistency",
    "Spacing between repeated components is uneven": "components:consistency",
    "Content reaches the edge of the viewport": "responsiveness:edge",
    # Typography
    "Heading levels are close in size": "typography:hierarchy",
    "Heading levels are not ordered by size": "typography:hierarchy",
    "Body text is small": "typography:readability",
    "Body text line height is tight": "typography:readability",
    "Body text uses negative letter spacing": "typography:readability",
    "Long lines of text": "typography:readability",
    "Several font families are in use": "typography:system",
    "Many distinct font sizes": "typography:system",
    # Layout
    "Spacing is not consolidated": "layout:spacing",
    "Spacing does not align to a common unit": "layout:spacing",
    "Section spacing varies": "layout:spacing",
    "No maximum content width": "layout:width",
    # Colour
    "Large colour palette": "colour:palette",
    "Near-identical colours are used as separate values": "colour:palette",
    # Components
    "Buttons do not share one text style": "components:buttons",
    "Buttons have inconsistent heights": "components:buttons",
    "Many corner radii": "components:surfaces",
    "Several shadow styles": "components:surfaces",
    # Imagery
    "Images are displayed larger than their source": "imagery:resolution",
    "Images are stretched out of proportion": "imagery:resolution",
    "Images are much larger than their display size": "imagery:resolution",
    "Images use many aspect ratios": "imagery:art-direction",
    # Content
    "Few headings for the page length": "content:scannability",
    "Long paragraphs": "content:scannability",
    # Responsiveness
    "Elements extend past the mobile viewport": "responsiveness:overflow",
    "No navigation landmark at mobile width": "responsiveness:navigation",
    "Small tap targets at mobile width": "responsiveness:tap-targets",
    "Body text shrinks on mobile": "responsiveness:text-scaling",
    # Accessibility
    "Text contrast is below the WCAG AA threshold": "accessibility:contrast",
    "Images have no alternative text": "accessibility:alt-text",
    "No main landmark": "accessibility:landmarks",
    "No navigation or banner landmark": "accessibility:landmarks",
    "No headings": "accessibility:headings",
    "No first-level heading": "accessibility:headings",
    "More than one first-level heading": "accessibility:headings",
    "Heading levels are skipped": "accessibility:headings",
    "Page language is not declared": "accessibility:language",
    # Visual identity
    "Typography styles are fragmented": "visual_identity:type-system",
    "One heading level uses different typefaces": "visual_identity:type-system",
    "Accent colours are not consolidated": "visual_identity:accent-system",
}

DIMENSION_ORDER: dict[Dimension, int] = {
    "accessibility": 0,
    "responsiveness": 1,
    "content": 2,
    "typography": 3,
    "layout": 4,
    "components": 5,
    "colour": 6,
    "visual_identity": 7,
    "imagery": 8,
}

SEVERITY_TO_PRIORITY = {"high": "high", "medium": "medium", "low": "low"}

DIMENSION_PRINCIPLES: dict[Dimension, tuple[str, ...]] = {
    "visual_identity": ("similarity", "consistency"),
    "typography": ("readability-size", "visual-hierarchy"),
    "layout": ("proximity", "spacing-system"),
    "colour": ("contrast", "similarity"),
    "components": ("similarity", "consistency"),
    "imagery": ("image-resolution",),
    "content": ("scanning",),
    "responsiveness": ("reflow",),
    "accessibility": ("contrast", "semantics"),
}

SPARSE_CONTEXTS = {"portfolio", "creative_studio", "editorial", "blog"}


@dataclass(frozen=True)
class FindingGroup:
    """Findings that one recommendation can answer together."""

    id: str
    dimension: Dimension
    theme: str
    findings: list[AnalysisFinding]

    @property
    def confidence(self) -> float:
        return min(finding.confidence for finding in self.findings)

    @property
    def worst_severity(self) -> str:
        return min(
            (finding.severity for finding in self.findings),
            key=lambda severity: PRIORITY_ORDER.get(
                {"high": "high", "medium": "medium", "low": "low"}[severity], 3
            ),
        )


def theme_for(finding: AnalysisFinding) -> str:
    """Map a finding to its playbook theme, including dynamic titles."""
    theme = THEME_BY_TITLE.get(finding.title)
    if theme is not None:
        return theme
    if finding.title.startswith("Page is wider than the"):
        return "responsiveness:overflow"
    return f"{finding.dimension}:general"


def _fallback_entry(
    theme: str, dimension: Dimension, findings: list[AnalysisFinding]
) -> PlaybookEntry:
    """A conservative entry for a finding theme the playbook does not know."""
    severity = "medium" if any(finding.severity == "medium" for finding in findings) else "low"
    return PlaybookEntry(
        theme=theme,
        title="Address the measured pattern",
        interpretation=(
            "The measurement shows a pattern this version of the intelligence layer does not "
            "interpret in depth. It is reported so it is not lost."
        ),
        why_it_matters="The finding cites a measurement; the effect on this page was not inferred.",
        improvement=(
            "Review the measured elements in the evidence and decide whether the pattern is "
            "intentional. Keep the values that carry meaning."
        ),
        impact="The pattern is reviewed with its evidence instead of by assumption.",
        impact_level="low",
        effort="small",
        priority_floor=severity,
        principles=DIMENSION_PRINCIPLES.get(dimension, ("consistency",)),
    )


def entry_for(group: FindingGroup) -> PlaybookEntry:
    """The playbook entry for a group, or a conservative fallback."""
    entry = PLAYBOOK.get(group.theme)
    if entry is not None:
        return entry
    return _fallback_entry(group.theme, group.dimension, group.findings)


def group_findings(findings: list[AnalysisFinding]) -> list[FindingGroup]:
    """Group related findings, then order the groups for the report."""
    grouped: dict[str, list[AnalysisFinding]] = {}
    for finding in findings:
        grouped.setdefault(theme_for(finding), []).append(finding)
    groups = [
        FindingGroup(
            id=f"rec-{theme.replace(':', '-').replace('_', '-')}",
            dimension=dimension,
            theme=theme,
            findings=sorted(
                items,
                key=lambda finding: (
                    PRIORITY_ORDER[SEVERITY_TO_PRIORITY[finding.severity]],
                    -finding.confidence,
                ),
            ),
        )
        for theme, items in grouped.items()
        for dimension in [items[0].dimension]
    ]
    groups.sort(key=lambda group: (DIMENSION_ORDER[group.dimension], group.theme))
    return groups


def _priority_rank(priority: str) -> int:
    return PRIORITY_ORDER.get(priority, 3)


def _step_up(priority: str) -> str:
    index = max(0, _priority_rank(priority) - 1)
    return PRIORITY_LADDER[index]


def baseline_priority(
    entry: PlaybookEntry,
    group: FindingGroup,
    context: WebsiteContext,
    *,
    accessibility_present: bool,
) -> tuple[str, str, str | None]:
    """Return the priority, its reason, and an optional context note."""
    severity_priority = SEVERITY_TO_PRIORITY[group.worst_severity]
    priority = min(
        (entry.priority_floor, severity_priority),
        key=_priority_rank,
    )
    reason = f"{entry.impact_level.capitalize()} impact, measured severity {group.worst_severity}."
    context_note: str | None = None

    if priority == "critical" and entry.theme not in CRITICAL_THEMES:
        priority = "high"
        reason = (
            "A design preference is raised at most to high; only accessibility "
            "and reflow may be critical."
        )
    if priority == "critical" and group.worst_severity != "high":
        priority = "high"
        reason = "Critical needs high-severity evidence; this finding is lower."

    confident = context.primary_confidence >= 0.45 and not context.ambiguous
    if (
        confident
        and context.primary_category in entry.context_categories
        and priority in {"medium", "low"}
    ):
        priority = _step_up(priority)
        context_note = (
            "Raised one level because the page reads as "
            f"{context.primary_category.replace('_', ' ')}."
        )
        reason = f"{reason} {context_note}"

    if (
        entry.theme in AESTHETIC_THEMES
        and not accessibility_present
        and confident
        and context.primary_category in SPARSE_CONTEXTS
        and _priority_rank(priority) < _priority_rank("low")
    ):
        priority = "low"
        context_note = (
            "Kept optional: this page type can use deliberate visual variety, and no "
            "accessibility problem needs attention first."
        )
        reason = f"{reason} {context_note}"
    return priority, reason, context_note


def _measured_observations(group: FindingGroup) -> list[str]:
    observations = [f"{finding.title} — {finding.description}"[:400] for finding in group.findings]
    return observations[:6]


def _affected_elements(group: FindingGroup) -> list[str]:
    elements: list[str] = []
    for finding in group.findings:
        for element in finding.evidence.elements:
            if element not in elements:
                elements.append(element)
    return elements[:12]


def build_baseline(
    group: FindingGroup,
    context: WebsiteContext,
    *,
    accessibility_present: bool,
) -> DesignRecommendation:
    """Build the deterministic recommendation for one group."""
    entry = entry_for(group)
    priority, reason, context_note = baseline_priority(
        entry, group, context, accessibility_present=accessibility_present
    )
    confidence = max(0.2, round(group.confidence * (0.9 if context.ambiguous else 0.95), 2))
    return DesignRecommendation(
        id=group.id,
        title=entry.title,
        dimension=group.dimension,
        finding_ids=[finding.id for finding in group.findings],
        measured_observations=_measured_observations(group),
        affected_elements=_affected_elements(group),
        interpretation=entry.interpretation,
        why_it_matters=entry.why_it_matters,
        suggested_improvement=entry.improvement,
        expected_impact=entry.impact,
        impact=entry.impact_level,
        priority=priority,
        priority_reason=reason,
        effort=entry.effort,
        confidence=confidence,
        principles=principle_refs(entry.principles),
        authored_by="rules",
        context_note=context_note,
    )


def allowed_priorities(
    group: FindingGroup, context: WebsiteContext, *, accessibility_present: bool
) -> set[str]:
    """Priorities a model may choose for this group.

    The model may move one step up or down from the baseline, but it can never
    hide an accessibility problem or raise a preference to critical.
    """
    entry = entry_for(group)
    baseline, _, _ = baseline_priority(
        entry, group, context, accessibility_present=accessibility_present
    )
    rank = _priority_rank(baseline)
    allowed = {baseline}
    if rank > 0:
        allowed.add(PRIORITY_LADDER[rank - 1])
    if rank < len(PRIORITY_LADDER) - 1:
        allowed.add(PRIORITY_LADDER[rank + 1])
    if "critical" in allowed and entry.theme not in CRITICAL_THEMES:
        allowed.discard("critical")
    return allowed


def accessibility_present(findings: list[AnalysisFinding]) -> bool:
    """True when a high-severity accessibility or mobile reflow problem exists."""
    for finding in findings:
        if finding.severity != "high":
            continue
        if finding.dimension == "accessibility":
            return True
        if finding.dimension == "responsiveness" and "landmark" not in finding.title.lower():
            return True
    return False
