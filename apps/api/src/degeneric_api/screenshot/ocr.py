"""Optional OCR for screenshot text.

The screenshot path does not need OCR. Text regions are found from ink density
and glyph height, so the analysis works on a machine with no OCR engine.

When both Tesseract and ``pytesseract`` are installed, the words are read too,
which lets the report quote the page and lets the context classifier see its
text. Neither is a hard dependency, and a failure returns ``None``.
"""

from __future__ import annotations

import shutil

from PIL import Image

#: Words below this Tesseract confidence are dropped; they are usually noise.
MIN_CONFIDENCE = 40.0


def available() -> bool:
    """True when Tesseract and its Python wrapper can both be imported."""
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract  # noqa: F401
    except Exception:  # noqa: BLE001 - an optional import must never raise
        return False
    return True


def read_words(image: Image.Image) -> list[str] | None:
    """Read the visible words, or ``None`` when OCR is not available."""
    try:
        import pytesseract
    except Exception:  # noqa: BLE001 - optional dependency
        return None
    if shutil.which("tesseract") is None:
        return None
    try:
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    except Exception:  # noqa: BLE001 - OCR failure is not an analysis failure
        return None
    words: list[str] = []
    for text, confidence in zip(data.get("text", []), data.get("conf", []), strict=False):
        cleaned = (text or "").strip()
        try:
            score = float(confidence)
        except (TypeError, ValueError):
            score = -1.0
        if cleaned and score >= MIN_CONFIDENCE:
            words.append(cleaned)
    return words or None
