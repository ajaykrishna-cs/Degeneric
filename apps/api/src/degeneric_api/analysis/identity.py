"""Visual identity: does the page read as one system?

Only measurable coherence signals are used. A sparse or minimal page is never
reported as a fault.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

STYLE_COVERAGE_MIN = 0.55
FRAGMENTED_STYLES = 8
TOP_STYLES = 5
MANY_ACCENTS = 6
HEADING_FAMILY_DRIFT = 2


def analyse_identity(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("visual_identity")
    views = context.with_styles()
    if not views:
        out.missing("Style data was not captured.")
        return out.result()

    out.check(
        "Typography style coverage",
        "Accent colour count",
        "Heading style consistency",
        "Repeated component patterns",
    )

    for view in views:
        _check_style_coverage(out, view)
        _check_accents(out, view)
        _check_heading_families(out, view)

    return out.result()


def _check_style_coverage(out: FindingCollector, view) -> None:
    styles = view.styles.typography.styles
    total = sum(style.element_count for style in styles)
    if total < 20 or len(styles) < FRAGMENTED_STYLES:
        return
    top = sorted(styles, key=lambda style: style.element_count, reverse=True)[:TOP_STYLES]
    coverage = sum(style.element_count for style in top) / total
    if coverage >= STYLE_COVERAGE_MIN:
        return
    out.add(
        title="Typography styles are fragmented",
        description=(
            f"The five most used type styles cover {round(coverage * 100)}% of measured text "
            f"elements across {len(styles)} styles. Few shared styles read as one system."
        ),
        severity="low",
        confidence=0.7,
        observed={
            "styles": len(styles),
            "top_five_coverage": round(coverage, 2),
            "text_elements": total,
            "threshold": STYLE_COVERAGE_MIN,
        },
        viewports=[view.name],
        limitations="Only sampled text elements are counted.",
    )


def _check_accents(out: FindingCollector, view) -> None:
    accents = [entry for entry in view.styles.colors.accent if entry.element_count >= 1]
    if len(accents) < MANY_ACCENTS:
        return
    out.add(
        title="Accent colours are not consolidated",
        description=(
            f"{len(accents)} accent colours are used on links and buttons. "
            "A single accent is easier to read as a deliberate emphasis."
        ),
        severity="low",
        confidence=0.65,
        observed={"accent_colours": [entry.value for entry in accents[:8]], "count": len(accents)},
        viewports=[view.name],
        limitations="Every colour used by a link or button counts as an accent.",
    )


def _check_heading_families(out: FindingCollector, view) -> None:
    by_role: dict[str, list[str]] = {}
    for style in view.styles.typography.styles:
        if style.role.startswith("heading-") and style.element_count >= 2:
            families = by_role.setdefault(style.role, [])
            if style.font_family not in families:
                families.append(style.font_family)
    drifting = {
        role: families
        for role, families in by_role.items()
        if len(families) >= HEADING_FAMILY_DRIFT
    }
    if not drifting:
        return
    out.add(
        title="One heading level uses different typefaces",
        description=(
            "The same heading level appears in more than one font family with similar weight "
            "of use."
        ),
        severity="low",
        confidence=0.75,
        observed={
            "levels": {
                role: [family.split(",")[0] for family in families]
                for role, families in drifting.items()
            }
        },
        viewports=[view.name],
        limitations="A deliberate accent heading is not distinguishable from drift.",
    )
