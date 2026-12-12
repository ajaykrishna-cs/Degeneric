"""Screenshot decoding, validation and normalisation.

An uploaded image is untrusted input. The bytes are decoded by Pillow, checked
against hard limits, rotated by their EXIF orientation, converted to RGB and
re-encoded as a PNG. Only that PNG is stored and only that PNG is analysed, so
no part of the uploaded file reaches a later step unchanged.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

from degeneric_api.core.errors import (
    ImageDecodeError,
    ImageTooLargeError,
    UnsupportedImageError,
)

MediaType = Literal["image/png", "image/jpeg", "image/webp"]

FORMAT_TO_MEDIA: dict[str, MediaType] = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
}

#: Longest side used for measurement. The stored image keeps its full size, but
#: every measurement runs on this smaller copy, so a huge upload stays cheap.
ANALYSIS_MAX_SIDE = 900

MIN_SIDE = 80


@dataclass(frozen=True)
class ScreenshotImage:
    """A decoded upload: the stored PNG and a smaller copy to measure."""

    image: Image.Image
    png: bytes
    width: int
    height: int
    media_type: MediaType
    scale: float


def _reject_oversized(
    width: int, height: int, *, max_width: int, max_height: int, max_pixels: int
) -> None:
    if width > max_width or height > max_height:
        raise ImageTooLargeError(
            f"The image is {width} by {height} pixels. The limit is "
            f"{max_width} by {max_height}."
        )
    if width * height > max_pixels:
        raise ImageTooLargeError(
            f"The image has {width * height:,} pixels. The limit is {max_pixels:,}."
        )


def load_screenshot(
    data: bytes,
    *,
    max_bytes: int,
    max_width: int,
    max_height: int,
    max_pixels: int,
) -> ScreenshotImage:
    """Decode and validate one upload. Raises a typed ``AppError`` on failure."""
    if not data:
        raise ImageDecodeError("The uploaded file is empty.")
    if len(data) > max_bytes:
        raise ImageTooLargeError(
            f"The file is {len(data) / 1_048_576:.1f} MB. The limit is "
            f"{max_bytes / 1_048_576:.1f} MB."
        )

    try:
        # ``verify`` reads the whole file once and catches a truncated payload
        # before any pixel data is decoded.
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(data)) as opened:
            detected = (opened.format or "").upper()
            if detected not in FORMAT_TO_MEDIA:
                raise UnsupportedImageError(
                    f"The image format is {detected or 'unknown'}. Use PNG, JPEG or WebP."
                )
            _reject_oversized(
                *opened.size,
                max_width=max_width,
                max_height=max_height,
                max_pixels=max_pixels,
            )
            oriented = ImageOps.exif_transpose(opened)
            oriented.load()
            rgb = oriented.convert("RGB")
    except UnsupportedImageError:
        raise
    except Image.DecompressionBombError as error:  # type: ignore[attr-defined]
        raise ImageTooLargeError("The image is too large to decode safely.") from error
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as error:
        raise ImageDecodeError("The file could not be read as an image.") from error

    width, height = rgb.size
    if width < MIN_SIDE or height < MIN_SIDE:
        raise ImageDecodeError(
            f"The image is {width} by {height} pixels. Use at least {MIN_SIDE} by {MIN_SIDE}."
        )

    buffer = io.BytesIO()
    rgb.save(buffer, format="PNG", optimize=True)

    longest = max(width, height)
    scale = 1.0
    analysis = rgb
    if longest > ANALYSIS_MAX_SIDE:
        scale = ANALYSIS_MAX_SIDE / longest
        analysis = rgb.resize(
            (max(1, round(width * scale)), max(1, round(height * scale))),
            Image.Resampling.LANCZOS,
        )

    return ScreenshotImage(
        image=analysis,
        png=buffer.getvalue(),
        width=width,
        height=height,
        media_type=FORMAT_TO_MEDIA[detected],
        scale=round(scale, 4),
    )
