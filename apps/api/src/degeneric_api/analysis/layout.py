"""Layout checks: content width, spacing scale and section rhythm."""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

MANY_SPACING_VALUES = 12
OFF_GRID_SHARE = 0.35
GRID_UNIT_PX = 4
WIDE_CONTENT_PX = 1200
MANY_SECTION_PADDINGS = 4


def _repeated_values(spacing) -> list[float]:
    """Values that appear at least twice, using the count captured per value."""
    return sorted({item.value_px for item in spacing if item.value_px > 0 and item.count >= 2})


def analyse_layout(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("layout")
    views = context.with_styles()
    if not views:
        out.missing("Layout data was not captured for any viewport.")
        return out.result()

    out.check(
        "Content width",
        "Spacing scale",
        "Spacing alignment to a common unit",
        "Section spacing",
        "Container widths",
    )

    for view in views:
        _check_content_width(out, view)
        _check_spacing(out, view)
        _check_sections(out, view)

    return out.result()


def _check_content_width(out: FindingCollector, view) -> None:
    layout = view.styles.layout
    widths = layout.container_widths_px
    widest = max(widths) if widths else 0
    if layout.max_content_width_px is None and widest > WIDE_CONTENT_PX:
        out.add(
            title="No maximum content width",
            description=(
                f"The widest measured container is {round(widest)}px and no max-width "
                "was found. Long text lines grow with the window on large screens."
            ),
            severity="low",
            confidence=0.6,
            observed={
                "widest_container_px": round(widest),
                "max_content_width_px": None,
                "threshold_px": WIDE_CONTENT_PX,
            },
            viewports=[view.name],
            limitations="Only elements that look like containers were measured.",
        )


def _check_spacing(out: FindingCollector, view) -> None:
    spacing = view.styles.layout.spacing_values
    if not spacing:
        out.missing("Spacing values were not extracted.")
        return
    values = _repeated_values(spacing)
    if len(values) >= MANY_SPACING_VALUES:
        out.add(
            title="Spacing is not consolidated",
            description=(
                f"{len(values)} different spacing values are each used at least twice. "
                "A small set of steps reads as one system."
            ),
            severity="low",
            confidence=0.8,
            observed={"distinct_values": len(values), "values_px": values[:16]},
            viewports=[view.name],
        )

    repeated = [item for item in spacing if item.count >= 2 and item.value_px > 0]
    if len(repeated) >= 4:
        off_grid = [item for item in repeated if round(item.value_px) % GRID_UNIT_PX != 0]
        share = len(off_grid) / len(repeated)
        if share >= OFF_GRID_SHARE:
            out.add(
                title="Spacing does not align to a common unit",
                description=(
                    f"{round(share * 100)}% of repeated spacing values are not multiples of "
                    f"{GRID_UNIT_PX}px. Odd values make the rhythm uneven."
                ),
                severity="low",
                confidence=0.6,
                analysis_method="heuristic",
                observed={
                    "off_unit_share": round(share, 2),
                    "examples_px": [round(item.value_px) for item in off_grid[:10]],
                    "unit_px": GRID_UNIT_PX,
                },
                viewports=[view.name],
                limitations="A site may use an 8px or fractional scale; there is no page check.",
            )


def _check_sections(out: FindingCollector, view) -> None:
    samples = [sample for sample in view.styles.layout.samples if sample.role == "section"]
    if len(samples) < 4:
        return
    tops = sorted({round(sample.padding.top) for sample in samples})
    bottoms = sorted({round(sample.padding.bottom) for sample in samples})
    distinct = len(
        {(round(sample.padding.top), round(sample.padding.bottom)) for sample in samples}
    )
    if distinct >= MANY_SECTION_PADDINGS:
        out.add(
            title="Section spacing varies",
            description=(
                f"{len(samples)} sections use {distinct} different vertical padding pairs. "
                "Neighbouring sections do not share one spacing step."
            ),
            severity="low",
            confidence=0.7,
            observed={
                "sections_measured": len(samples),
                "distinct_padding_pairs": distinct,
                "top_padding_px": tops[:8],
                "bottom_padding_px": bottoms[:8],
            },
            elements=[sample.selector for sample in samples[:6]],
            viewports=[view.name],
            limitations="Only the first sections on the page were sampled during capture.",
        )
