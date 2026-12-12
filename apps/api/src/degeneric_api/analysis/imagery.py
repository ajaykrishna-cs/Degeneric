"""Imagery checks that the captured metadata can support.

Image quality, relevance and art direction are not inferred from a URL and a
size. Only scaling and aspect-ratio facts are reported.
"""

from __future__ import annotations

from degeneric_schemas.design_analysis import DimensionReport

from degeneric_api.analysis.collector import FindingCollector
from degeneric_api.analysis.context import AnalysisContext

UPSCALE_FACTOR = 1.25
DISTORTION_SHARE = 0.05
OVERSCALE_FACTOR = 2.5
MANY_RATIOS = 6


def analyse_imagery(context: AnalysisContext) -> DimensionReport:
    out = FindingCollector("imagery")
    views = context.with_styles()
    if not views:
        out.missing("Image data was not captured.")
        return out.result()

    out.check(
        "Rendered size against natural size",
        "Aspect ratios",
        "Aspect ratio variety",
        "Background images",
    )

    for view in views:
        images = view.styles.assets.images
        if not images:
            out.missing(f"No images were found at {view.name}.")
            continue
        _check_upscaled(out, view, images)
        _check_distortion(out, view, images)
        _check_oversized(out, view, images)
        _check_ratio_variety(out, view, images)

    return out.result()


def _measurable(images):
    return [
        image
        for image in images
        if image.natural_width and image.natural_height and image.rendered_width > 0
    ]


def _check_upscaled(out: FindingCollector, view, images) -> None:
    upscaled = [
        image
        for image in _measurable(images)
        if image.rendered_width > image.natural_width * UPSCALE_FACTOR  # type: ignore[operator]
    ]
    if not upscaled:
        return
    out.add(
        title="Images are displayed larger than their source",
        description=(
            f"{len(upscaled)} image(s) render wider than their natural width by more than "
            f"{int((UPSCALE_FACTOR - 1) * 100)}%. Enlarged images look soft."
        ),
        severity="medium",
        confidence=0.85,
        observed={
            "images": [
                {
                    "natural_width": image.natural_width,
                    "rendered_width": round(image.rendered_width),
                    "scale": round(image.rendered_width / image.natural_width, 2),  # type: ignore[operator]
                }
                for image in upscaled[:5]
            ],
            "threshold_scale": UPSCALE_FACTOR,
        },
        elements=[image.selector for image in upscaled[:5]],
        viewports=[view.name],
        limitations="A high-density source with a small natural width is not detected.",
    )


def _check_distortion(out: FindingCollector, view, images) -> None:
    distorted = []
    for image in _measurable(images):
        natural = image.natural_width / image.natural_height  # type: ignore[operator]
        rendered = image.rendered_width / image.rendered_height if image.rendered_height else 0
        if not natural or not rendered:
            continue
        change = abs(rendered - natural) / natural
        if change > DISTORTION_SHARE:
            distorted.append((image, change))
    if not distorted:
        return
    out.add(
        title="Images are stretched out of proportion",
        description=(
            f"{len(distorted)} image(s) changed aspect ratio by more than "
            f"{int(DISTORTION_SHARE * 100)}% between source and layout."
        ),
        severity="medium",
        confidence=0.8,
        observed={
            "images": [
                {
                    "rendered": [
                        round(image.rendered_width),
                        round(image.rendered_height),
                    ],
                    "natural": [image.natural_width, image.natural_height],
                    "change": round(change, 3),
                }
                for image, change in distorted[:5]
            ]
        },
        elements=[image.selector for image, _ in distorted[:5]],
        viewports=[view.name],
        limitations="Border-based cropping with object-fit is not visible in these numbers.",
    )


def _check_oversized(out: FindingCollector, view, images) -> None:
    oversized = [
        image
        for image in _measurable(images)
        if image.natural_width >= image.rendered_width * OVERSCALE_FACTOR  # type: ignore[operator]
    ]
    if not oversized:
        return
    out.add(
        title="Images are much larger than their display size",
        description=(
            f"{len(oversized)} image(s) have a natural width at least "
            f"{OVERSCALE_FACTOR} times their rendered width. Extra bytes are downloaded "
            "for pixels that are not shown."
        ),
        severity="low",
        confidence=0.7,
        observed={
            "images": [
                {
                    "natural_width": image.natural_width,
                    "rendered_width": round(image.rendered_width),
                }
                for image in oversized[:5]
            ]
        },
        elements=[image.selector for image in oversized[:5]],
        viewports=[view.name],
        limitations="File size and compression are not measured.",
    )


def _check_ratio_variety(out: FindingCollector, view, images) -> None:
    ratios = set()
    for image in images:
        width = image.natural_width or round(image.rendered_width)
        height = image.natural_height or round(image.rendered_height)
        if width > 0 and height > 0:
            ratios.add(round(width / height, 2))
    if len(images) >= 6 and len(ratios) >= MANY_RATIOS:
        out.add(
            title="Images use many aspect ratios",
            description=(
                f"{len(ratios)} different aspect ratios appear across {len(images)} images."
            ),
            severity="low",
            confidence=0.6,
            analysis_method="heuristic",
            observed={"distinct_ratios": len(ratios), "ratios": sorted(ratios)[:10]},
            viewports=[view.name],
            limitations="A varied gallery can be intentional. Counts alone do not prove harm.",
        )
