"""Colour maths used by the analysis modules.

Only the small set of functions the checks need: parse the CSS colour strings
that ingestion stores, compute WCAG contrast, and compare two colours in CIE Lab
so near-duplicates can be found without counting every shade as a new colour.

No image library and no colour package: the formulas are short and testable.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

HEX_PATTERN = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{6})$", re.IGNORECASE)
RGB_PATTERN = re.compile(r"^rgba?\(\s*([^)]*)\)$", re.IGNORECASE)


@dataclass(frozen=True)
class Rgb:
    """A colour with channels in 0-255 and an alpha in 0-1."""

    red: int
    green: int
    blue: int
    alpha: float = 1.0


def parse(value: str | None) -> Rgb | None:
    """Read ``#rgb``, ``#rrggbb``, ``rgb(...)`` or ``rgba(...)``.

    Returns ``None`` for anything else, including ``transparent``. Callers
    treat an unreadable colour as missing evidence, never as black.
    """
    if not value:
        return None
    raw = value.strip()
    hex_match = HEX_PATTERN.fullmatch(raw)
    if hex_match:
        digits = hex_match.group(1)
        if len(digits) == 3:
            digits = "".join(char * 2 for char in digits)
        return Rgb(
            red=int(digits[0:2], 16),
            green=int(digits[2:4], 16),
            blue=int(digits[4:6], 16),
        )
    rgb_match = RGB_PATTERN.fullmatch(raw)
    if not rgb_match:
        return None
    parts = [part for part in re.split(r"[\s,/]+", rgb_match.group(1).strip()) if part]
    if len(parts) < 3:
        return None
    try:
        channels = [float(part) for part in parts[:3]]
        alpha = float(parts[3]) if len(parts) > 3 else 1.0
    except ValueError:
        return None
    return Rgb(
        red=_channel(channels[0]),
        green=_channel(channels[1]),
        blue=_channel(channels[2]),
        alpha=max(0.0, min(1.0, alpha)),
    )


def _channel(value: float) -> int:
    return max(0, min(255, round(value)))


def _linear(value: int) -> float:
    channel = value / 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(colour: Rgb) -> float:
    """WCAG relative luminance, 0 (black) to 1 (white)."""
    return 0.2126 * _linear(colour.red) + 0.7152 * _linear(colour.green) + 0.0722 * _linear(
        colour.blue
    )


def contrast(first: Rgb, second: Rgb) -> float:
    """WCAG contrast ratio, 1.0 to 21.0. Order does not matter."""
    lighter = max(luminance(first), luminance(second))
    darker = min(luminance(first), luminance(second))
    return round((lighter + 0.05) / (darker + 0.05), 2)


def to_lab(colour: Rgb) -> tuple[float, float, float]:
    """Convert sRGB to CIE Lab (D65). Used only for colour distance."""
    red, green, blue = (_linear(colour.red), _linear(colour.green), _linear(colour.blue))
    x = (red * 0.4124 + green * 0.3576 + blue * 0.1805) / 0.95047
    y = red * 0.2126 + green * 0.7152 + blue * 0.0722
    z = (red * 0.0193 + green * 0.1192 + blue * 0.9505) / 1.08883

    def f(value: float) -> float:
        return value ** (1 / 3) if value > 0.008856 else 7.787 * value + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def distance(first: Rgb, second: Rgb) -> float:
    """CIE76 colour difference. Below about 3 the colours look the same."""
    one = to_lab(first)
    two = to_lab(second)
    return round(math.sqrt(sum((a - b) ** 2 for a, b in zip(one, two, strict=True))), 2)
