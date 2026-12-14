"""Input-specific limits for an improvement report.

The report must not imply that it inspected information the input cannot
provide. These notes are deterministic and are copied into the report.
"""

from __future__ import annotations

from collections.abc import Sequence

from degeneric_schemas import ActionInputType


def _short(items: Sequence[str], limit: int = 5) -> str:
    values = [item.strip()[:120] for item in items if item.strip()][:limit]
    return ", ".join(values)


def input_limitations(
    input_type: ActionInputType,
    *,
    label: str,
    page_labels: Sequence[str] = (),
    inspected_files: Sequence[str] = (),
) -> list[str]:
    """Return honest limits for one input method."""
    if input_type == "url":
        return [
            f"Degeneric rendered {label} in a browser. It did not read the source repository.",
            "Only the captured page was analysed. Other pages may differ.",
        ]
    if input_type == "screenshot":
        return [
            f"Degeneric read one image ({label}). It has no URL, DOM, CSS, "
            "component name or source path.",
            "Pixel measurements estimate text and colour regions. They do not "
            "prove markup or behaviour.",
        ]
    if input_type == "project":
        files = _short(inspected_files) or "the inspected files"
        return [
            f"Degeneric read these files as static text without running the "
            f"project: {files}.",
            "Runtime layout, computed styles and JavaScript behaviour were not "
            "measured.",
        ]
    if input_type == "multi_page":
        pages = _short(page_labels) or "the submitted pages"
        return [
            f"Degeneric rendered these pages only: {pages}.",
            "Other pages and the source repository were not inspected.",
            "A difference across pages is not automatically a defect.",
        ]
    return [
        "The input type is not known. The report is limited to the supplied "
        "action plan."
    ]
