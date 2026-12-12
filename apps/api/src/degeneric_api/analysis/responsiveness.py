"""Responsiveness checks: compare the desktop and mobile captures.

Every finding here needs both viewports. A capture with one viewport reports the
comparison as unavailable instead of guessing.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport
from degeneric_schemas.ingestion import PageElement, StructureExtraction

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext, ViewData

OVERFLOW_TOLERANCE_PX = 2.0
SMALL_TAP_TARGET_PX = 36.0
MIN_MOBILE_BODY_PX = 14.0


def _elements(structure: StructureExtraction) -> list[PageElement]:
    items: list[PageElement] = []
    if structure.hero is not None:
        items.append(structure.hero)
    for group in (
        structure.sections,
        structure.landmarks,
        structure.main_containers,
        structure.headings,
        structure.paragraphs,
        structure.buttons,
        structure.links,
        structure.images,
        structure.forms,
    ):
        items.extend(group)
    return items


def _landmark_roles(view: ViewData) -> set[str]:
    if view.structure is None:
        return set()
    return {landmark.role for landmark in view.structure.landmarks}


def analyse_responsiveness(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("responsiveness")
    desktop = context.desktop
    mobile = context.mobile
    if desktop is None or mobile is None:
        out.missing("Both desktop and mobile captures are needed for this comparison.")
        return out.result()
    out.check("Horizontal overflow", "Element widths", "Navigation presence", "Tap target size")

    for view in (desktop, mobile):
        _check_overflow(out, view)
    _check_clipping(out, mobile)
    _check_navigation(out, desktop, mobile)
    _check_tap_targets(out, mobile)
    _check_text_scaling(out, desktop, mobile)
    return out.result()


def _check_overflow(out: FindingCollector, view: ViewData) -> None:
    dom = view.dom
    if dom is None:
        out.missing(f"No DOM measurements at {view.name}.")
        return
    wider = dom.document.width - dom.viewport.width
    if not dom.has_horizontal_overflow and wider <= OVERFLOW_TOLERANCE_PX:
        return
    out.add(
        title=f"Page is wider than the {view.name} viewport",
        description=(
            f"The document is {dom.document.width}px wide in a {dom.viewport.width}px viewport. "
            "Some content needs horizontal scrolling."
        ),
        severity="high" if view.name == "mobile" else "medium",
        confidence=0.95,
        observed={
            "document_width_px": dom.document.width,
            "viewport_width_px": dom.viewport.width,
            "overflow_px": wider,
        },
        viewports=[view.name],
    )


def _check_clipping(out: FindingCollector, mobile: ViewData) -> None:
    if mobile.structure is None:
        return
    limit = mobile.viewport_width + OVERFLOW_TOLERANCE_PX
    if limit <= OVERFLOW_TOLERANCE_PX:
        return
    clipped = [
        element
        for element in _elements(mobile.structure)
        if element.box.width > mobile.viewport_width * 0.5
        and element.box.x + element.box.width > limit
    ]
    if not clipped:
        return
    out.add(
        title="Elements extend past the mobile viewport",
        description=(
            f"{len(clipped)} measured element(s) end beyond the {round(mobile.viewport_width)}px "
            "mobile width."
        ),
        severity="medium",
        confidence=0.8,
        observed={
            "overflowing_elements": len(clipped),
            "viewport_width_px": round(mobile.viewport_width),
            "examples": [
                {
                    "selector": element.selector,
                    "x": round(element.box.x),
                    "width": round(element.box.width),
                }
                for element in clipped[:5]
            ],
        },
        elements=[element.selector for element in clipped[:5]],
        viewports=[mobile.name],
        limitations="Carousels and intentionally cropped media also extend past the viewport.",
    )


def _check_navigation(out: FindingCollector, desktop: ViewData, mobile: ViewData) -> None:
    desktop_roles = _landmark_roles(desktop)
    mobile_roles = _landmark_roles(mobile)
    if "nav" in desktop_roles and "nav" not in mobile_roles:
        out.add(
            title="No navigation landmark at mobile width",
            description=(
                "A navigation landmark is present at desktop size but none is visible at "
                "mobile size."
            ),
            severity="low",
            confidence=0.6,
            observed={
                "desktop_landmarks": sorted(desktop_roles),
                "mobile_landmarks": sorted(mobile_roles),
            },
            viewports=[desktop.name, mobile.name],
            limitations=(
                "A collapsed menu can still sit inside a nav element that was not captured."
            ),
        )


def _check_tap_targets(out: FindingCollector, mobile: ViewData) -> None:
    if mobile.structure is None:
        return
    heights = sorted(
        button.box.height for button in mobile.structure.buttons if button.box.height > 0
    )
    if len(heights) < 2:
        return
    median = heights[len(heights) // 2]
    if median >= SMALL_TAP_TARGET_PX:
        return
    out.add(
        title="Small tap targets at mobile width",
        description=(
            f"The median button height is {round(median)}px at mobile size. "
            f"Targets below {int(SMALL_TAP_TARGET_PX)}px are hard to tap."
        ),
        severity="low",
        confidence=0.75,
        observed={
            "median_height_px": round(median),
            "buttons_measured": len(heights),
            "threshold_px": SMALL_TAP_TARGET_PX,
        },
        elements=[
            button.selector
            for button in mobile.structure.buttons
            if 0 < button.box.height < SMALL_TAP_TARGET_PX
        ][:5],
        viewports=[mobile.name],
    )


def _check_text_scaling(out: FindingCollector, desktop: ViewData, mobile: ViewData) -> None:
    if desktop.styles is None or mobile.styles is None:
        return
    desktop_size = desktop.styles.typography.body_text_px
    mobile_size = mobile.styles.typography.body_text_px
    if desktop_size is None or mobile_size is None:
        out.missing("Body text size was not measured on both viewports.")
        return
    if mobile_size < MIN_MOBILE_BODY_PX <= desktop_size:
        out.add(
            title="Body text shrinks on mobile",
            description=(
                f"Body text is {round(desktop_size)}px at desktop and {round(mobile_size)}px at "
                "mobile. Smaller text is harder to read on a phone."
            ),
            severity="medium",
            confidence=0.85,
            observed={
                "desktop_body_px": round(desktop_size),
                "mobile_body_px": round(mobile_size),
                "threshold_px": MIN_MOBILE_BODY_PX,
            },
            viewports=[desktop.name, mobile.name],
        )
