"""Component checks: repeated UI pieces should share one treatment."""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

MANY_RADII = 5
MANY_SHADOWS = 3
BUTTON_HEIGHT_SPREAD_PX = 8
BUTTON_STYLE_VARIANTS = 3
MIN_BUTTON_USES = 6


def analyse_components(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("components")
    views = context.with_styles()
    if not views:
        out.missing("Component styling data was not captured.")
        return out.result()

    out.check(
        "Button text styles",
        "Corner radii",
        "Shadow styles",
        "Button heights",
        "Repeated groups",
    )

    for view in views:
        _check_buttons(out, view)
        _check_radii(out, view)
        _check_shadows(out, view)
        _check_button_sizes(out, view)

    if not any(view.structure and view.structure.repeated_groups for view in views):
        out.missing("No repeated component group was detected, so drift was not compared.")
    return out.result()


def _check_buttons(out: FindingCollector, view) -> None:
    styles = [style for style in view.styles.typography.styles if style.role == "button"]
    total = sum(style.element_count for style in styles)
    variants = {
        (style.font_family, round(style.font_size_px, 1), style.font_weight) for style in styles
    }
    if total >= MIN_BUTTON_USES and len(variants) >= BUTTON_STYLE_VARIANTS:
        out.add(
            title="Buttons do not share one text style",
            description=(
                f"Buttons use {len(variants)} different combinations of font, size and weight "
                "across the page."
            ),
            severity="medium",
            confidence=0.8,
            observed={
                "variants": [
                    {
                        "family": style.font_family.split(",")[0],
                        "size_px": round(style.font_size_px, 1),
                        "weight": style.font_weight,
                        "elements": style.element_count,
                    }
                    for style in styles[:6]
                ],
                "button_text_elements": total,
            },
            elements=[selector for style in styles for selector in style.selectors[:1]][:8],
            viewports=[view.name],
            limitations="Only font, size and weight are compared. Colour is checked separately.",
        )


def _check_radii(out: FindingCollector, view) -> None:
    radii = view.styles.layout.radii_px
    if len(radii) >= MANY_RADII:
        out.add(
            title="Many corner radii",
            description=(
                f"{len(radii)} different corner radii are in use. Mixed radii make similar "
                "elements look like different components."
            ),
            severity="low",
            confidence=0.75,
            observed={"radii_px": radii[:12], "count": len(radii)},
            viewports=[view.name],
        )


def _check_shadows(out: FindingCollector, view) -> None:
    shadows = sorted(
        {
            sample.box_shadow
            for sample in view.styles.layout.samples
            if sample.box_shadow and sample.box_shadow.strip() not in {"", "none"}
        }
    )
    if len(shadows) >= MANY_SHADOWS:
        out.add(
            title="Several shadow styles",
            description=(
                f"{len(shadows)} different box shadows were measured on structural elements."
            ),
            severity="low",
            confidence=0.7,
            observed={"shadows": shadows[:6], "count": len(shadows)},
            elements=[
                sample.selector
                for sample in view.styles.layout.samples
                if sample.box_shadow and sample.box_shadow.strip() not in {"", "none"}
            ][:6],
            viewports=[view.name],
            limitations="Only elements sampled during capture were measured.",
        )


def _check_button_sizes(out: FindingCollector, view) -> None:
    heights = [
        sample.height_px
        for sample in view.styles.layout.samples
        if sample.role == "button" and sample.height_px > 0
    ]
    if len(heights) < 2:
        return
    spread = max(heights) - min(heights)
    if spread > BUTTON_HEIGHT_SPREAD_PX:
        out.add(
            title="Buttons have inconsistent heights",
            description=(
                f"Sampled buttons range from {round(min(heights))}px to {round(max(heights))}px "
                f"tall, a spread of {round(spread)}px."
            ),
            severity="low",
            confidence=0.65,
            observed={
                "heights_px": sorted(round(height) for height in heights),
                "spread_px": round(spread),
                "threshold_px": BUTTON_HEIGHT_SPREAD_PX,
            },
            elements=[
                sample.selector
                for sample in view.styles.layout.samples
                if sample.role == "button"
            ][:6],
            viewports=[view.name],
            limitations="At most four buttons were measured per capture.",
        )
