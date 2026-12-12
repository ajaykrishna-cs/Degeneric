"""Colour checks: palette size and near-duplicate colours.

Contrast lives in the accessibility module, because it is a WCAG criterion.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis import colour as colour_math
from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

LARGE_PALETTE = 20
DUPLICATE_DISTANCE = 3.0
DUPLICATE_MIN_COUNT = 2


def analyse_colour(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("colour")
    views = context.with_styles()
    if not views:
        out.missing("Colour data was not captured for any viewport.")
        return out.result()

    out.check("Palette size", "Text, background and accent roles", "Near-duplicate colours")

    for view in views:
        palette = view.styles.colors.palette
        if not palette:
            out.missing(f"No colour palette was extracted at {view.name}.")
            continue
        _check_palette_size(out, view, palette)
        _check_duplicates(out, view, palette)

    return out.result()


def _check_palette_size(out: FindingCollector, view, palette) -> None:
    if len(palette) < LARGE_PALETTE:
        return
    roles: dict[str, int] = {}
    for entry in palette:
        roles[entry.role] = roles.get(entry.role, 0) + 1
    out.add(
        title="Large colour palette",
        description=(
            f"{len(palette)} distinct colours are in active use. Many colours make it harder "
            "to read which colours carry meaning."
        ),
        severity="low",
        confidence=0.8,
        observed={
            "distinct_colours": len(palette),
            "by_role": roles,
            "threshold": LARGE_PALETTE,
        },
        viewports=[view.name],
        limitations="Capture keeps at most 24 palette entries, so the total may be higher.",
    )


def _check_duplicates(out: FindingCollector, view, palette) -> None:
    entries = [
        (entry, colour_math.parse(entry.value))
        for entry in palette
        if entry.element_count >= DUPLICATE_MIN_COUNT
    ]
    entries = [(entry, rgb) for entry, rgb in entries if rgb is not None and rgb.alpha >= 0.99]
    pairs: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()
    for index, (first, first_rgb) in enumerate(entries):
        for second, second_rgb in entries[index + 1 :]:
            if first.value == second.value or not first_rgb or not second_rgb:
                continue
            key = tuple(sorted((first.value, second.value)))  # type: ignore[assignment]
            if key in seen:
                continue
            difference = colour_math.distance(first_rgb, second_rgb)
            if difference < DUPLICATE_DISTANCE:
                seen.add(key)
                pairs.append(
                    {
                        "first": first.value,
                        "second": second.value,
                        "distance": difference,
                        "first_elements": first.element_count,
                        "second_elements": second.element_count,
                    }
                )
    if not pairs:
        return
    out.add(
        title="Near-identical colours are used as separate values",
        description=(
            f"{len(pairs)} colour pair(s) differ by less than {DUPLICATE_DISTANCE} in CIE Lab. "
            "The difference is hard to see, so the pair reads as an accident rather than a step."
        ),
        severity="low",
        confidence=0.75,
        observed={"pairs": pairs[:6], "threshold_distance": DUPLICATE_DISTANCE},
        viewports=[view.name],
        limitations="Colours are compared as flat values; opacity and overlays are not combined.",
    )
