"""Pixel maths for screenshot analysis: colour, luminance and perceptual distance.

All values are computed from the stored PNG. Nothing here reads CSS, so every
result describes what the image shows, not what the page declared.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class PaletteColour:
    """One colour in the image, with the share of pixels it covers."""

    value: str
    rgb: RGB
    share: float
    count: int


def rgb_to_hex(rgb: RGB) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(channel))) for channel in rgb))


def hex_to_rgb(value: str) -> RGB:
    cleaned = value.lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _channel_to_linear(value: float) -> float:
    ratio = value / 255.0
    return ratio / 12.92 if ratio <= 0.03928 else ((ratio + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: RGB) -> float:
    """WCAG relative luminance, 0 for black and 1 for white."""
    red, green, blue = (_channel_to_linear(float(channel)) for channel in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: RGB, second: RGB) -> float:
    """WCAG contrast ratio, from 1 (identical) to 21 (black on white)."""
    first_luminance = relative_luminance(first)
    second_luminance = relative_luminance(second)
    lighter = max(first_luminance, second_luminance)
    darker = min(first_luminance, second_luminance)
    return (lighter + 0.05) / (darker + 0.05)


def _lab_curve(value: float) -> float:
    return value ** (1 / 3) if value > 0.008856 else (7.787 * value) + (16 / 116)


def rgb_to_lab(rgb: RGB) -> tuple[float, float, float]:
    red, green, blue = (_channel_to_linear(float(channel)) for channel in rgb)
    x = (0.4124 * red + 0.3576 * green + 0.1805 * blue) / 0.95047
    y = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    z = (0.0193 * red + 0.1192 * green + 0.9505 * blue) / 1.08883
    fx, fy, fz = _lab_curve(x), _lab_curve(y), _lab_curve(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(first: RGB, second: RGB) -> float:
    """CIE76 colour difference. Below about 6 two colours look the same."""
    return sum(
        (left - right) ** 2
        for left, right in zip(rgb_to_lab(first), rgb_to_lab(second), strict=True)
    ) ** 0.5


def _quantized_counts(image: Image.Image, max_colours: int) -> list[tuple[int, RGB]]:
    quantized = image.quantize(colors=max_colours, method=Image.Quantize.MEDIANCUT)
    raw = quantized.getpalette() or []
    entries: list[tuple[int, RGB]] = []
    for count, index in quantized.getcolors(maxcolors=max_colours) or []:
        base = index * 3
        if base + 2 >= len(raw):
            continue
        entries.append((count, (raw[base], raw[base + 1], raw[base + 2])))
    entries.sort(key=lambda entry: -entry[0])
    return entries


def dominant_colours(
    image: Image.Image,
    *,
    max_colours: int = 16,
    merge_distance: float = 6.0,
    min_share: float = 0.004,
    limit: int = 24,
) -> list[PaletteColour]:
    """The main colours, with near-identical clusters merged in CIE Lab.

    Median-cut quantisation finds the clusters; the Lab merge stops two almost
    equal tones being reported as separate palette entries.
    """
    entries = _quantized_counts(image, max_colours)
    total = sum(count for count, _ in entries) or 1
    merged: list[list[object]] = []
    for count, rgb in entries:
        for item in merged:
            if delta_e(rgb, item[0]) <= merge_distance:  # type: ignore[arg-type]
                item[1] = int(item[1]) + count  # type: ignore[call-overload]
                break
        else:
            merged.append([rgb, count])
    merged.sort(key=lambda item: -int(item[1]))  # type: ignore[call-overload]
    colours: list[PaletteColour] = []
    for rgb, count in merged:
        share = int(count) / total
        if share < min_share:
            continue
        colours.append(
            PaletteColour(
                value=rgb_to_hex(rgb),  # type: ignore[arg-type]
                rgb=rgb,  # type: ignore[arg-type]
                share=round(share, 4),
                count=int(count),
            )
        )
    return colours[:limit]


def background_colour(image: Image.Image) -> RGB:
    """The colour that covers most of the image.

    A page background almost always holds the largest share of pixels. A
    photographic hero can win instead; callers treat the value as an estimate.
    """
    colours = dominant_colours(image, max_colours=8, min_share=0.0, limit=1)
    return colours[0].rgb if colours else (255, 255, 255)


def block_colours(
    image: Image.Image, box: tuple[int, int, int, int], *, max_colours: int = 4
) -> list[tuple[int, RGB]]:
    """The colours inside one box, largest share first."""
    crop = image.crop(box)
    if crop.width < 1 or crop.height < 1:
        return []
    return _quantized_counts(crop, max_colours)
