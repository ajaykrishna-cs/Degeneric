"""Screenshot analysis modules.

Each module answers one design dimension using only image measurements. None of
them reads the DOM, so a finding never claims to know markup, intent or text
content. Where a check needs markup, the module says so in ``unavailable``
instead of guessing.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable
from dataclasses import dataclass

from degeneric_schemas.design_analysis import (
    AnalysisFinding,
    DimensionReport,
    FindingEvidence,
)
from degeneric_schemas.findings import Dimension
from PIL import Image

from degeneric_api.screenshot.pixels import (
    RGB,
    PaletteColour,
    block_colours,
    contrast_ratio,
    relative_luminance,
    rgb_to_hex,
)
from degeneric_api.screenshot.regions import (
    Block,
    RegionMap,
    photographic_regions,
    text_lines,
)

#: A text block taller than this share of the image is not treated as text.
MAX_TEXT_BLOCK_SHARE = 0.55
MIN_GLYPH_HEIGHT = 5.0
MAX_GLYPH_HEIGHT = 110.0
MIN_TEXT_COLOUR_SHARE = 0.03

#: WCAG 2.1 AA: 4.5:1 for normal text, 3:1 for text that reads as large.
NORMAL_CONTRAST = 4.5
LARGE_CONTRAST = 3.0

#: Sort order for findings inside one dimension.
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class TextRegion:
    """One line group that looks like text, with its estimated colours."""

    block: Block
    size: float
    lines: int
    leading: float | None
    background: str
    foreground: str | None
    contrast: float | None


@dataclass
class ShotContext:
    """Everything the modules read, measured once from one image."""

    image: Image.Image
    regions: RegionMap
    background: RGB
    palette: list[PaletteColour]
    text: list[TextRegion]
    words: list[str] | None
    width: int
    height: int
    scale: float

    @property
    def image_pixels(self) -> int:
        return self.width * self.height

    def label(self, block: Block) -> str:
        """A readable region reference, reported in the stored image's pixels."""
        if self.scale >= 1:
            return block.label()
        return (
            f"region {round(block.x / self.scale)},{round(block.y / self.scale)} "
            f"{round(block.width / self.scale)}x{round(block.height / self.scale)}"
        )


def finding(
    *,
    dimension: Dimension,
    key: str,
    title: str,
    description: str,
    severity: str,
    confidence: float,
    observed: dict[str, object],
    elements: list[str],
    limitations: str | None = None,
) -> AnalysisFinding:
    """Build a screenshot finding with its mandatory evidence."""
    return AnalysisFinding(
        id=f"shot-{dimension.replace('_', '-')}-{key}",
        dimension=dimension,
        title=title,
        description=description,
        severity=severity,  # type: ignore[arg-type]
        confidence=confidence,
        analysis_method="screenshot",
        evidence=FindingEvidence(
            observed=observed, elements=elements[:20], viewports=["screenshot"]
        ),
        limitations=limitations,
    )


def _median(values: list[float]) -> float:
    return float(statistics.median(values))


def find_text_regions(
    image: Image.Image, regions: RegionMap, background: RGB
) -> list[TextRegion]:
    """Find line groups that look like text and estimate their colours.

    A region qualifies when it is made of thin ink bands with a consistent
    height. Photo regions fail that test because their bands vary wildly.
    Contrast is estimated from the most common colour inside the region and
    the colour furthest from it, never from a CSS declaration.
    """
    results: list[TextRegion] = []
    for block in regions.blocks:
        if block.height > image.height * MAX_TEXT_BLOCK_SHARE:
            continue
        if block.width < 14:
            continue
        colours = block_colours(image, (block.x, block.y, block.right, block.bottom))
        total = sum(count for count, _ in colours) or 1
        if sum(1 for count, _ in colours if count / total >= 0.05) >= 5:
            continue  # a photographic or gradient region, not text
        lines = text_lines(image, block, background)
        if not lines:
            continue
        heights = [height for _, height in lines]
        size = _median(heights)
        if not MIN_GLYPH_HEIGHT <= size <= MAX_GLYPH_HEIGHT:
            continue
        thin = sum(1 for height in heights if height <= size * 1.8) / len(heights)
        if thin < 0.8:
            continue
        gaps = [
            max(0, lines[index + 1][0] - (lines[index][0] + lines[index][1]))
            for index in range(len(lines) - 1)
        ]
        leading = round(_median(gaps) / size, 3) if gaps and size else None

        background_hex = rgb_to_hex(background)
        foreground_hex: str | None = None
        ratio: float | None = None
        if len(colours) >= 2:
            base = colours[0][1]
            base_luminance = relative_luminance(base)
            text = max(
                (entry for entry in colours[1:] if entry[0] / total >= MIN_TEXT_COLOUR_SHARE),
                key=lambda entry: abs(relative_luminance(entry[1]) - base_luminance),
                default=None,
            )
            if text is not None:
                background_hex = rgb_to_hex(base)
                foreground_hex = rgb_to_hex(text[1])
                ratio = round(contrast_ratio(base, text[1]), 2)

        results.append(
            TextRegion(
                block=block,
                size=round(size, 1),
                lines=len(lines),
                leading=leading,
                background=background_hex,
                foreground=foreground_hex,
                contrast=ratio,
            )
        )
    return sorted(results, key=lambda region: (region.block.y, region.block.x))


def size_groups(sizes: list[float], *, tolerance: float = 0.12) -> list[float]:
    """Merge measured heights that are within a ratio of each other."""
    groups: list[float] = []
    for size in sorted(sizes):
        if groups and (size - groups[-1]) / groups[-1] <= tolerance:
            continue
        groups.append(size)
    return groups


def _cluster_positions(values: list[float], *, tolerance: float) -> list[float]:
    clusters: list[float] = []
    for value in sorted(values):
        if clusters and value - clusters[-1] <= tolerance:
            continue
        clusters.append(value)
    return [round(value) for value in clusters]


def analyse_typography(ctx: ShotContext) -> DimensionReport:
    checked = ["text line count", "glyph height groups", "line leading"]
    unavailable = [
        "Font family, weight and letter spacing cannot be read from pixels.",
        "Glyph heights are image pixels; the device pixel ratio is unknown.",
    ]
    measured = [region for region in ctx.text if region.block.width >= 20 and region.size >= 6]
    sizes = [region.size for region in measured]
    if len(sizes) < 2:
        return DimensionReport(
            dimension="typography",
            status="partial",
            checked=checked,
            unavailable=[*unavailable, "Too few text regions were found to measure a type scale."],
        )

    findings: list[AnalysisFinding] = []
    groups = size_groups(sizes)
    elements = [ctx.label(region.block) for region in measured[:8]]
    if len(groups) >= 7:
        findings.append(
            finding(
                dimension="typography",
                key="size-groups",
                title="Many distinct text sizes",
                description=(
                    f"{len(groups)} distinct glyph height groups were measured across "
                    f"{len(measured)} text regions. A small type scale makes emphasis "
                    "easier to read."
                ),
                severity="low",
                confidence=0.55,
                observed={
                    "distinct_size_groups": len(groups),
                    "glyph_heights_px": [round(size, 1) for size in groups[:8]],
                    "text_regions": len(measured),
                },
                elements=elements,
                limitations="Heights are measured in image pixels and merged within 12 percent.",
            )
        )

    leading = [region.leading for region in measured if region.leading is not None]
    if len(leading) >= 3 and _median(leading) < 0.12:
        findings.append(
            finding(
                dimension="typography",
                key="leading",
                title="Text lines are tightly set",
                description=(
                    f"The median gap between text lines is {round(_median(leading) * 100)}% "
                    "of the glyph height. Very small gaps make paragraphs harder to follow."
                ),
                severity="low",
                confidence=0.5,
                observed={
                    "median_leading_ratio": round(_median(leading), 3),
                    "measured_regions": len(leading),
                },
                elements=elements,
                limitations=(
                    "Line gaps come from ink bands and include glyph ascenders and descenders."
                ),
            )
        )

    return DimensionReport(
        dimension="typography",
        status="complete",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def analyse_layout(ctx: ShotContext) -> DimensionReport:
    checked = ["content blocks", "left edge alignment", "horizontal weight"]
    unavailable = [
        "Reading order, grid columns, container widths and breakpoints need the DOM.",
    ]
    findings: list[AnalysisFinding] = []
    blocks = [
        block
        for block in ctx.regions.blocks
        if ctx.width * 0.08 <= block.width <= ctx.width * 0.96
    ]
    edges = _cluster_positions(
        [float(block.x) for block in blocks], tolerance=max(2, ctx.width * 0.015)
    )
    if len(blocks) >= 4 and len(edges) >= 4:
        findings.append(
            finding(
                dimension="layout",
                key="alignment",
                title="Content blocks are not aligned to a common left edge",
                description=(
                    f"{len(edges)} distinct left edges were measured across {len(blocks)} "
                    "content blocks. A shared edge makes separate blocks read as one column."
                ),
                severity="low",
                confidence=0.5,
                observed={
                    "left_edges": edges[:8],
                    "measured_blocks": len(blocks),
                },
                elements=[ctx.label(block) for block in blocks[:8]],
                limitations=(
                    "Blocks are found from ink density, so a decorative panel counts as content."
                ),
            )
        )

    left = ctx.regions.left_share
    right = ctx.regions.right_share
    if left > 0 and min(left, right) / max(left, right) < 0.25:
        findings.append(
            finding(
                dimension="layout",
                key="balance",
                title="One side of the image carries most of the visual weight",
                description=(
                    f"{round(max(left, right) * 100)}% of the content pixels sit on one side "
                    "of the centre line. The other side is close to empty."
                ),
                severity="low",
                confidence=0.5,
                observed={
                    "left_share": left,
                    "right_share": right,
                    "image_width_px": ctx.width,
                },
                elements=[],
                limitations=(
                    "Weight is pixel density, not perceived balance. "
                    "Asymmetric layouts are common by design."
                ),
            )
        )

    return DimensionReport(
        dimension="layout",
        status="complete",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def analyse_colour(ctx: ShotContext) -> DimensionReport:
    checked = ["dominant colours", "near-identical colour merge", "colour share"]
    unavailable = [
        "Colour meaning, brand intent and the declared palette cannot be read from pixels.",
        "Contrast is reported under accessibility, where the WCAG threshold belongs.",
    ]
    findings: list[AnalysisFinding] = []
    palette = ctx.palette
    if len(palette) >= 9:
        findings.append(
            finding(
                dimension="colour",
                key="palette",
                title="Large colour palette",
                description=(
                    f"{len(palette)} colours each cover at least 0.4% of the image. A smaller "
                    "palette makes a page easier to recognise and to extend."
                ),
                severity="low",
                confidence=0.6,
                observed={
                    "distinct_colours": len(palette),
                    "palette": [
                        f"{colour.value} {round(colour.share * 100, 1)}%" for colour in palette[:8]
                    ],
                },
                elements=[],
                limitations="Near-identical clusters are merged in CIE Lab within a distance of 6.",
            )
        )
    return DimensionReport(
        dimension="colour",
        status="complete",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def _rows(blocks: list[Block], *, tolerance: int = 8) -> list[list[Block]]:
    """Group blocks that sit on the same horizontal line."""
    rows: list[list[Block]] = []
    for block in sorted(blocks, key=lambda item: (item.y, item.x)):
        for row in rows:
            if abs(row[0].y - block.y) <= tolerance:
                row.append(block)
                break
        else:
            rows.append([block])
    return rows


def _height_groups(blocks: list[Block], *, tolerance: float = 0.12) -> list[list[Block]]:
    groups: list[list[Block]] = []
    for block in sorted(blocks, key=lambda item: item.height):
        for group in groups:
            reference = group[0].height
            if reference and abs(block.height - reference) / reference <= tolerance:
                group.append(block)
                break
        else:
            groups.append([block])
    return groups


def _component_groups(blocks: list[Block]) -> list[list[Block]]:
    """Blocks that share a row and a height: a repeated set, not one layout."""
    groups: list[list[Block]] = []
    for row in _rows(blocks):
        for group in _height_groups(row):
            groups.append(sorted(group, key=lambda item: item.x))
    return groups


def _gaps(group: list[Block]) -> list[int]:
    return [group[index + 1].x - group[index].right for index in range(len(group) - 1)]


def analyse_components(ctx: ShotContext) -> DimensionReport:
    checked = ["repeated blocks", "component width consistency", "component gaps"]
    unavailable = [
        "Buttons, cards and inputs cannot be told apart without markup.",
        "Corner radius, border and shadow styles are not measured from pixels.",
    ]
    candidates = [
        block
        for block in ctx.regions.blocks
        if 24 <= block.width <= ctx.width * 0.5 and 20 <= block.height <= ctx.height * 0.3
    ]
    findings: list[AnalysisFinding] = []
    repeated = [group for group in _component_groups(candidates) if len(group) >= 3]
    for group in repeated:
        widths = [block.width for block in group]
        median = _median([float(width) for width in widths])
        spread = (max(widths) - min(widths)) / median if median else 0.0
        if spread <= 0.06:
            continue
        findings.append(
            finding(
                dimension="components",
                key="widths",
                title="Similar components have inconsistent widths",
                description=(
                    f"{len(group)} blocks share a height of about {round(median)} px but their "
                    f"widths differ by {round(spread * 100)}%. Elements of one kind usually "
                    "share a size."
                ),
                severity="low",
                confidence=0.45,
                observed={
                    "similar_blocks": len(group),
                    "widths_px": widths[:8],
                    "width_spread_percent": round(spread * 100, 1),
                },
                elements=[ctx.label(block) for block in group[:8]],
                limitations=(
                    "Blocks are grouped by row and detected height only; "
                    "role and border radius are unknown."
                ),
            )
        )
        break

    gaps = [gap for group in repeated for gap in _gaps(group) if gap >= 0]
    if len(gaps) >= 3:
        median_gap = _median([float(gap) for gap in gaps])
        spread = (max(gaps) - min(gaps)) / median_gap if median_gap else 0.0
        if spread > 0.6:
            findings.append(
                finding(
                    dimension="components",
                    key="gaps",
                    title="Spacing between repeated components is uneven",
                    description=(
                        f"Gaps between blocks that sit on one row range from {min(gaps)} to "
                        f"{max(gaps)} px around a median of {round(median_gap)} px. Even gaps "
                        "make a repeated set read as one group."
                    ),
                    severity="low",
                    confidence=0.4,
                    observed={
                        "gaps_px": gaps[:8],
                        "median_gap_px": round(median_gap),
                        "gap_spread_percent": round(spread * 100, 1),
                    },
                    elements=[],
                    limitations="Rows are grouped by vertical position within 6 analysis pixels.",
                )
            )

    return DimensionReport(
        dimension="components",
        status="complete",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def analyse_content(ctx: ShotContext) -> DimensionReport:
    text_area = sum(region.block.area for region in ctx.text) / ctx.image_pixels
    checked = [
        f"{len(ctx.text)} text regions found",
        f"text covers {round(text_area * 100, 1)}% of the image",
    ]
    if ctx.words:
        checked.append(f"{len(ctx.words)} words read by OCR")
    else:
        checked.append("no OCR output; words and paragraphs were not read")
    unavailable = [
        "Paragraph length, reading order and wording need text extraction.",
        "Image alt text and link labels cannot be read from pixels.",
    ]
    return DimensionReport(
        dimension="content",
        status="partial",
        checked=checked,
        unavailable=unavailable,
    )


def analyse_responsiveness(ctx: ShotContext) -> DimensionReport:
    checked = ["edge margins", "one viewport only"]
    unavailable = [
        "A second viewport is needed to compare a desktop and a mobile rendering.",
        "Reflow, tap target size and the viewport meta tag need the DOM.",
    ]
    margins = [
        min(block.x, ctx.width - block.right)
        for block in ctx.regions.blocks
        if block.width >= 12
    ]
    findings: list[AnalysisFinding] = []
    if margins and len(ctx.regions.blocks) >= 3 and min(margins) <= 2:
        at_edge = sum(1 for margin in margins if margin <= 2)
        findings.append(
            finding(
                dimension="responsiveness",
                key="edge",
                title="Content reaches the edge of the viewport",
                description=(
                    f"{at_edge} content blocks end within 2 px of the image edge. Content that "
                    "touches the edge can look cut off, and on a smaller screen it may not wrap."
                ),
                severity="medium",
                confidence=0.55,
                observed={
                    "regions_at_edge": at_edge,
                    "smallest_margin_px": min(margins),
                    "image_width_px": ctx.width,
                },
                elements=[],
                limitations=(
                    "The image may be cropped, so a small margin can be the screenshot edge."
                ),
            )
        )
    return DimensionReport(
        dimension="responsiveness",
        status="partial",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def analyse_accessibility(ctx: ShotContext) -> DimensionReport:
    checked = ["estimated text contrast against WCAG 2.1 AA"]
    unavailable = [
        "Alt text, ARIA roles, keyboard order, focus visibility and form labels need the DOM.",
        "Contrast is estimated from pixel colours, not from computed styles.",
    ]
    measured = [region for region in ctx.text if region.contrast is not None]
    if len(measured) < 2:
        return DimensionReport(
            dimension="accessibility",
            status="partial",
            checked=checked,
            unavailable=[
                *unavailable,
                "Too few text colours could be estimated to check contrast.",
            ],
        )

    median_size = _median([region.size for region in measured])
    large_size = median_size * 1.8
    below: list[tuple[TextRegion, float]] = []
    for region in measured:
        threshold = LARGE_CONTRAST if region.size >= large_size else NORMAL_CONTRAST
        if region.contrast is not None and region.contrast < threshold:
            below.append((region, threshold))

    findings: list[AnalysisFinding] = []
    if below:
        worst, _ = min(below, key=lambda item: item[1] or 0)
        ratio = worst.contrast or 0.0
        findings.append(
            finding(
                dimension="accessibility",
                key="contrast",
                title="Text contrast is below the WCAG AA threshold",
                description=(
                    f"{len(below)} of {len(measured)} text regions fall below their WCAG AA "
                    f"threshold. The lowest estimated ratio is {ratio:.2f}:1 "
                    f"({worst.foreground} on {worst.background})."
                ),
                severity="high" if ratio < LARGE_CONTRAST else "medium",
                confidence=0.6,
                observed={
                    "regions_below_threshold": len(below),
                    "regions_measured": len(measured),
                    "lowest_ratio": round(ratio, 2),
                    "lowest_pair": f"{worst.foreground} on {worst.background}",
                    "threshold_normal_text": NORMAL_CONTRAST,
                    "threshold_large_text": LARGE_CONTRAST,
                },
                elements=[ctx.label(region.block) for region, _ in below[:6]],
                limitations=(
                    "Colours are the most common pair inside each region, so gradient and "
                    "image backgrounds can shift the estimate."
                ),
            )
        )

    return DimensionReport(
        dimension="accessibility",
        status="complete",
        findings=findings,
        checked=checked,
        unavailable=unavailable,
    )


def analyse_imagery(ctx: ShotContext) -> DimensionReport:
    regions = photographic_regions(ctx.image, ctx.background)
    share = sum(region.area for region in regions) / ctx.image_pixels
    checked = [
        f"{len(regions)} image-like regions found",
        f"image-like regions cover {round(share * 100, 1)}% of the image",
    ]
    unavailable = [
        "Image content, quality, resolution and relevance cannot be judged from pixels alone.",
        "Decorative images and CSS gradients are not separated from photographs.",
    ]
    return DimensionReport(
        dimension="imagery",
        status="partial",
        checked=checked,
        unavailable=unavailable,
    )


def analyse_identity(ctx: ShotContext) -> DimensionReport:
    checked = ["dominant colours, reported under colour"]
    unavailable = [
        "Brand, logo, originality and personality need the source and the page content.",
        "Visual identity is not scored from an image.",
    ]
    return DimensionReport(
        dimension="visual_identity",
        status="unavailable",
        checked=checked,
        unavailable=unavailable,
    )


Module = Callable[[ShotContext], DimensionReport]

MODULES: tuple[tuple[Dimension, Module], ...] = (
    ("visual_identity", analyse_identity),
    ("typography", analyse_typography),
    ("layout", analyse_layout),
    ("colour", analyse_colour),
    ("components", analyse_components),
    ("imagery", analyse_imagery),
    ("content", analyse_content),
    ("responsiveness", analyse_responsiveness),
    ("accessibility", analyse_accessibility),
)
