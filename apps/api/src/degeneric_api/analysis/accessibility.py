"""Accessibility checks that the captured data can prove.

These are deterministic checks over the DOM facts ingestion already records:
contrast, alternative text, landmarks, heading order and page language. No
browser audit library runs in Phase 3, so the limits are stated in every report.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis import colour as colour_math
from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

AA_NORMAL_TEXT = 4.5
AA_LARGE_TEXT = 3.0
CONTRAST_MIN_USES = 3
# The dominant background must cover a real share of the page. A small coloured
# panel is not the background of body text, and pairing the two invents a
# contrast failure.
BACKGROUND_SHARE = 0.25
BACKGROUND_MIN_ELEMENTS = 5


def analyse_accessibility(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("accessibility")
    views = context.with_structure()
    if not views:
        out.missing("Page structure was not captured.")
    else:
        out.check(
            "Text contrast against the dominant background",
            "Image alternative text",
            "Landmarks",
            "Heading order",
            "Page language",
        )
        for view in views:
            _check_alt_text(out, view)
            _check_landmarks(out, view)
            _check_headings(out, view)
            if view.styles is not None:
                _check_contrast(out, view)

    out.missing(
        "Form field labels are not extracted, so label association was not checked.",
        "Keyboard focus order and focus visibility were not tested.",
        "No third-party audit tool (axe-core) was run; this is not a compliance audit.",
    )

    _check_language(out, context)
    return out.result()


def _check_alt_text(out: FindingCollector, view) -> None:
    images = view.structure.images if view.structure else []
    # An empty string means alt="" was set on purpose (decorative image).
    # None means the attribute was absent when the page was captured.
    missing = [image for image in images if image.alt is None and image.src]
    if not missing:
        return
    out.add(
        title="Images have no alternative text",
        description=(
            f"{len(missing)} image(s) were captured without an alt attribute. "
            "Screen readers have nothing to announce for them."
        ),
        severity="medium",
        confidence=0.9,
        observed={
            "images_without_alt": len(missing),
            "images_measured": len(images),
        },
        elements=[image.selector for image in missing[:8]],
        viewports=[view.name],
        limitations='An image with alt="" counts as decorative and is not reported.',
    )


def _check_landmarks(out: FindingCollector, view) -> None:
    if view.structure is None:
        return
    roles = {landmark.role for landmark in view.structure.landmarks}
    if "main" not in roles:
        out.add(
            title="No main landmark",
            description=(
                "No element marked as the main content was found. "
                "Assistive technology uses this landmark to skip repeated content."
            ),
            severity="medium",
            confidence=0.8,
            observed={"landmarks": sorted(roles)},
            viewports=[view.name],
            limitations="Only visible landmarks were captured.",
        )
    if not roles & {"nav", "header"}:
        out.add(
            title="No navigation or banner landmark",
            description="The page has no nav or header landmark to name its navigation.",
            severity="low",
            confidence=0.7,
            observed={"landmarks": sorted(roles)},
            viewports=[view.name],
        )


def _check_headings(out: FindingCollector, view) -> None:
    if view.structure is None:
        return
    levels = [heading.heading_level for heading in view.structure.headings]
    levels = [level for level in levels if level]
    if not levels:
        out.add(
            title="No headings",
            description="No h1 to h6 element with text was found on the page.",
            severity="medium",
            confidence=0.85,
            observed={"headings": 0},
            viewports=[view.name],
        )
        return
    h1_count = levels.count(1)
    if h1_count == 0:
        out.add(
            title="No first-level heading",
            description="The page has headings but no h1, so its main topic is not named.",
            severity="medium",
            confidence=0.9,
            observed={"heading_levels": levels[:20]},
            viewports=[view.name],
        )
    elif h1_count > 1:
        out.add(
            title="More than one first-level heading",
            description=(
                f"{h1_count} h1 elements were found. One h1 per page keeps the outline clear."
            ),
            severity="low",
            confidence=0.8,
            observed={"h1_count": h1_count, "heading_levels": levels[:20]},
            viewports=[view.name],
        )

    skipped = [
        (levels[index], levels[index + 1])
        for index in range(len(levels) - 1)
        if levels[index + 1] > levels[index] + 1
    ]
    if skipped:
        out.add(
            title="Heading levels are skipped",
            description=(
                f"{len(skipped)} jump(s) skip a heading level, for example h2 to h4. "
                "The document outline becomes harder to follow."
            ),
            severity="medium",
            confidence=0.85,
            observed={"jumps": [{"from": first, "to": second} for first, second in skipped[:6]]},
            viewports=[view.name],
            limitations="Only the first headings on the page were captured.",
        )


def _check_contrast(out: FindingCollector, view) -> None:
    colors = view.styles.colors
    if not colors.background or not colors.text:
        out.missing(f"No text or background colours were captured at {view.name}.")
        return

    background = max(
        (entry for entry in colors.background if entry.value),
        key=lambda entry: entry.element_count,
        default=None,
    )
    background_rgb = colour_math.parse(background.value) if background else None
    if background_rgb is None or background_rgb.alpha < 0.99:
        out.missing(f"The dominant background at {view.name} is not a solid colour.")
        return

    text_elements = sum(entry.element_count for entry in colors.text)
    required = max(BACKGROUND_MIN_ELEMENTS, int(text_elements * BACKGROUND_SHARE))
    if background.element_count < required:
        out.missing(
            f"No background at {view.name} covers enough of the page to measure contrast."
        )
        return

    low: list[dict[str, object]] = []
    for entry in colors.text:
        if entry.element_count < CONTRAST_MIN_USES:
            continue
        rgb = colour_math.parse(entry.value)
        if rgb is None or rgb.alpha < 0.99:
            continue
        ratio = colour_math.contrast(rgb, background_rgb)
        if ratio < AA_NORMAL_TEXT:
            low.append(
                {
                    "text": entry.value,
                    "background": background.value,
                    "ratio": ratio,
                    "elements": entry.element_count,
                }
            )
    if not low:
        return

    worst = min(float(item["ratio"]) for item in low)  # type: ignore[arg-type]
    out.add(
        title="Text contrast is below the WCAG AA threshold",
        description=(
            f"{len(low)} text colour(s) on the dominant background fall below a contrast "
            f"ratio of {AA_NORMAL_TEXT}:1. The lowest is {worst}:1."
        ),
        severity="high" if worst < AA_LARGE_TEXT else "medium",
        confidence=0.6,
        analysis_method="heuristic",
        observed={
            "pairs": low[:6],
            "aa_threshold": AA_NORMAL_TEXT,
            "large_text_threshold": AA_LARGE_TEXT,
        },
        viewports=[view.name],
        limitations=(
            "The background is inferred from the most used background colour. Text over "
            "images or coloured panels is not measured."
        ),
    )


def _check_language(out: FindingCollector, context: AnalysisContext) -> None:
    language = context.website.language
    if language:
        return
    out.add(
        title="Page language is not declared",
        description=(
            "The html element has no lang attribute value, so a screen reader cannot pick "
            "the right pronunciation."
        ),
        severity="low",
        confidence=0.9,
        observed={"language": None},
        viewports=[context.primary.name if context.primary else "desktop"],
    )
