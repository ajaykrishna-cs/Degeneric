"""Typography checks.

Measurable properties only: size steps, weights, line height, letter spacing,
family count and estimated line length. Font choice and taste are not judged.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

MIN_HEADING_STEP = 1.12
MIN_BODY_SIZE_PX = 14.0
MIN_LINE_HEIGHT_RATIO = 1.35
SMALL_TEXT_PX = 12.0
MANY_FAMILIES = 4
MANY_SIZES = 12
MIN_HEADING_TO_BODY = 1.5
MAX_LINE_CHARS = 100.0


def _rounded(value: float) -> float:
    return round(value, 1)


def analyse_typography(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("typography")
    view = context.primary
    if view is None or view.styles is None:
        out.missing("Typography data was not captured for any viewport.")
        return out.result()

    type_data = view.styles.typography
    name = view.name
    out.check(
        "Heading size steps",
        "Body text size and line height",
        "Font family count",
        "Font size count",
        "Letter spacing",
        "Text alignment coverage",
    )

    _check_heading_steps(out, type_data.headings, name)
    _check_body_text(out, type_data.body_text_px, type_data.body_line_height_px, name)
    _check_families(out, type_data.families, name)
    _check_size_count(out, type_data.sizes_px, name)
    _check_letter_spacing(out, type_data.styles, name)
    _check_line_length(out, view, type_data.body_text_px, name)

    if type_data.headings:
        alignments = {style.text_align for style in type_data.styles if style.element_count >= 3}
        if len(alignments) <= 1:
            out.check("Text alignment is consistent")
    else:
        out.missing("No heading styles were found on the page.")

    return out.result()


def _check_heading_steps(out: FindingCollector, headings, name: str) -> None:
    sizes = {heading.level: heading.font_size_px for heading in headings if heading.font_size_px}
    levels = sorted(sizes)
    if len(levels) < 2:
        return

    close: list[dict[str, float]] = []
    inverted: list[dict[str, float]] = []
    for previous, current in zip(levels, levels[1:], strict=False):
        before = sizes[previous]
        after = sizes[current]
        # Deeper levels are expected to be smaller. A larger deeper heading
        # breaks the visual order; a small step makes the level change unclear.
        if after >= before:
            inverted.append(
                {
                    "from_level": previous,
                    "to_level": current,
                    "from_px": _rounded(before),
                    "to_px": _rounded(after),
                }
            )
            continue
        ratio = before / after
        if ratio < MIN_HEADING_STEP:
            close.append(
                {
                    "from_level": previous,
                    "to_level": current,
                    "ratio": round(ratio, 3),
                }
            )

    observed_sizes = {f"h{level}": _rounded(sizes[level]) for level in levels}
    if inverted:
        out.add(
            title="Heading levels are not ordered by size",
            description=(
                "A deeper heading level is not smaller than the level above it. "
                "The visual order of headings does not match their document order."
            ),
            severity="medium",
            confidence=0.85,
            observed={"sizes_px": observed_sizes, "pairs": inverted},
            viewports=[name],
            limitations="Computed sizes only. Deliberate design choices are not known.",
        )
    if close:
        out.add(
            title="Heading levels are close in size",
            description=(
                "Consecutive heading levels differ by less than 12 percent in font size. "
                "The step between levels is hard to see."
            ),
            severity="medium",
            confidence=0.9,
            observed={"sizes_px": observed_sizes, "pairs": close},
            viewports=[name],
        )


def _check_body_text(
    out: FindingCollector,
    body_size: float | None,
    line_height: float | None,
    name: str,
) -> None:
    if body_size is None:
        out.missing("Body text size was not identified, so body readability was not checked.")
        return
    if body_size < MIN_BODY_SIZE_PX:
        out.add(
            title="Body text is small",
            description=(
                f"Body text is set at {_rounded(body_size)}px. Text below "
                f"{int(MIN_BODY_SIZE_PX)}px is harder to read on a laptop screen."
            ),
            severity="medium",
            confidence=0.9,
            observed={"body_text_px": _rounded(body_size), "threshold_px": MIN_BODY_SIZE_PX},
            viewports=[name],
        )
    if line_height is not None and body_size > 0:
        ratio = line_height / body_size
        if ratio < MIN_LINE_HEIGHT_RATIO:
            out.add(
                title="Body text line height is tight",
                description=(
                    f"Body line height is {_rounded(line_height)}px for "
                    f"{_rounded(body_size)}px text, a ratio of {round(ratio, 2)}. "
                    "Lines sit closer than 1.35 times the font size."
                ),
                severity="medium",
                confidence=0.9,
                observed={
                    "body_text_px": _rounded(body_size),
                    "line_height_px": _rounded(line_height),
                    "ratio": round(ratio, 2),
                    "threshold_ratio": MIN_LINE_HEIGHT_RATIO,
                },
                viewports=[name],
            )
    else:
        out.missing("Body line height was not declared, so line spacing was not checked.")


def _check_families(out: FindingCollector, families, name: str) -> None:
    if not families:
        out.missing("Font families were not extracted.")
        return
    used = [family for family in families if family.element_count >= 5]
    if len(used) >= MANY_FAMILIES:
        out.add(
            title="Several font families are in use",
            description=(
                f"{len(used)} font families each style at least five elements. "
                "A large type system is harder to keep coherent."
            ),
            severity="low",
            confidence=0.8,
            observed={
                "families": [
                    {"family": family.family.split(",")[0], "elements": family.element_count}
                    for family in used[:8]
                ]
            },
            viewports=[name],
            limitations="A large family count can be deliberate. Evidence shows count, not intent.",
        )


def _check_size_count(out: FindingCollector, sizes: list[float], name: str) -> None:
    if not sizes:
        out.missing("Font sizes were not extracted.")
        return
    if len(sizes) >= MANY_SIZES:
        out.add(
            title="Many distinct font sizes",
            description=(
                f"{len(sizes)} distinct font sizes were measured. A small, repeated scale is "
                "easier to read as one system."
            ),
            severity="low",
            confidence=0.85,
            observed={"count": len(sizes), "sizes_px": [_rounded(size) for size in sizes[:20]]},
            viewports=[name],
        )


def _check_letter_spacing(out: FindingCollector, styles, name: str) -> None:
    tight = [
        style
        for style in styles
        if style.letter_spacing_px is not None
        and style.letter_spacing_px <= -0.5
        and style.element_count >= 3
        and style.role in {"paragraph", "text"}
    ]
    if tight:
        out.add(
            title="Body text uses negative letter spacing",
            description=(
                "Running text is tracked tighter than the font default. "
                "Negative tracking on small text reduces legibility."
            ),
            severity="low",
            confidence=0.75,
            observed={
                "styles": [
                    {
                        "role": style.role,
                        "letter_spacing_px": style.letter_spacing_px,
                        "elements": style.element_count,
                    }
                    for style in tight[:5]
                ]
            },
            elements=[selector for style in tight for selector in style.selectors[:1]][:10],
            viewports=[name],
        )


def _check_line_length(
    out: FindingCollector,
    view,
    body_size: float | None,
    name: str,
) -> None:
    if view.structure is None or not view.structure.paragraphs or not body_size:
        return
    # Character width is estimated at half the font size. The measure is rough,
    # so the threshold is high and the finding is reported as a heuristic.
    widths = [
        paragraph.box.width
        for paragraph in view.structure.paragraphs
        if paragraph.box.width > 0 and paragraph.text and len(paragraph.text) >= 80
    ]
    if len(widths) < 2:
        return
    estimates = sorted(width / (body_size * 0.5) for width in widths)
    median = estimates[len(estimates) // 2]
    if median > MAX_LINE_CHARS:
        out.add(
            title="Long lines of text",
            description=(
                f"Paragraphs are about {round(median)} characters wide at body size. "
                "Long lines make it harder to find the start of the next line."
            ),
            severity="low",
            confidence=0.5,
            analysis_method="heuristic",
            observed={
                "median_estimated_characters": round(median),
                "threshold": MAX_LINE_CHARS,
                "paragraphs_measured": len(widths),
                "body_text_px": _rounded(body_size),
            },
            viewports=[name],
            limitations="Character count is estimated from paragraph width and font size.",
        )
