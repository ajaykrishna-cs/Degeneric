"""Colour maths tests: parsing, WCAG contrast and Lab distance."""

from __future__ import annotations

from degeneric_api.analysis import colour


def test_parse_hex_and_rgb_forms() -> None:
    assert colour.parse("#fff") == colour.Rgb(255, 255, 255)
    assert colour.parse("#17160f") == colour.Rgb(23, 22, 15)
    assert colour.parse("rgb(10, 20, 30)") == colour.Rgb(10, 20, 30)
    assert colour.parse("rgba(10, 20, 30, 0.5)") == colour.Rgb(10, 20, 30, 0.5)


def test_unreadable_values_are_none() -> None:
    for value in (None, "", "transparent", "oklch(0.5 0.1 20)", "#12", "rgb(a, b, c)"):
        assert colour.parse(value) is None


def test_black_on_white_is_maximum_contrast() -> None:
    ratio = colour.contrast(colour.parse("#000000"), colour.parse("#ffffff"))  # type: ignore[arg-type]
    assert ratio == 21.0


def test_same_colour_has_no_contrast() -> None:
    grey = colour.parse("#777777")
    assert colour.contrast(grey, grey) == 1.0  # type: ignore[arg-type]


def test_known_grey_on_white_is_below_aa() -> None:
    ratio = colour.contrast(
        colour.parse("#777777"),  # type: ignore[arg-type]
        colour.parse("#ffffff"),  # type: ignore[arg-type]
    )
    assert 4.4 < ratio < 4.5


def test_distance_flags_near_duplicates() -> None:
    assert colour.distance(
        colour.parse("#111111"),  # type: ignore[arg-type]
        colour.parse("#111111"),  # type: ignore[arg-type]
    ) == 0.0
    close = colour.distance(
        colour.parse("#111111"),  # type: ignore[arg-type]
        colour.parse("#121212"),  # type: ignore[arg-type]
    )
    assert close < 3
    far = colour.distance(
        colour.parse("#000000"),  # type: ignore[arg-type]
        colour.parse("#ffffff"),  # type: ignore[arg-type]
    )
    assert far > 50
