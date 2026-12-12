"""Screenshot pixel analysis (Phase 5).

The package measures a stored PNG only. It shares the Phase 3 finding contract
and the Phase 4 recommendation layer, so an image report has the same shape as
a URL report.
"""

from degeneric_api.screenshot.orchestrator import (
    ENGINE_NAME,
    ENGINE_VERSION,
    analyse_screenshot,
    build_context,
)
from degeneric_api.screenshot.service import ScreenshotService

__all__ = [
    "ENGINE_NAME",
    "ENGINE_VERSION",
    "ScreenshotService",
    "analyse_screenshot",
    "build_context",
]
