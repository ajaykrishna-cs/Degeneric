"""Controlled ingestion results for analysis tests.

Every value here is explicit. A test states the design it wants, then asserts
what the engine reports for it, so a false positive is visible.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}


def _element(
    role: str,
    tag: str,
    *,
    selector: str | None = None,
    text: str | None = None,
    box: tuple[float, float, float, float] = (0, 0, 400, 40),
    heading_level: int | None = None,
    alt: str | None = None,
    src: str | None = None,
) -> dict[str, Any]:
    x, y, width, height = box
    return {
        "role": role,
        "selector": selector or f"{tag}.{role}",
        "tag": tag,
        "text": text,
        "box": {"x": x, "y": y, "width": width, "height": height},
        "parent_role": None,
        "heading_level": heading_level,
        "href": "https://example.com/" if role == "link" else None,
        "src": src,
        "alt": alt,
        "field_count": None,
    }


def make_extraction(
    *,
    viewport: tuple[int, int] = VIEWPORTS["desktop"],
    heading_sizes: dict[int, float] | None = None,
    body_size: float = 16.0,
    body_line_height: float | None = 24.0,
    families: list[tuple[str, int]] | None = None,
    font_sizes: list[float] | None = None,
    extra_styles: list[dict[str, Any]] | None = None,
    text_colors: list[tuple[str, int]] | None = None,
    background_colors: list[tuple[str, int]] | None = None,
    accent_colors: list[tuple[str, int]] | None = None,
    palette: list[tuple[str, str, int]] | None = None,
    spacing: list[tuple[float, int]] | None = None,
    radii: list[float] | None = None,
    container_widths: list[float] | None = None,
    max_content_width: float | None = None,
    samples: list[dict[str, Any]] | None = None,
    images: list[dict[str, Any]] | None = None,
    paragraphs: list[str] | None = None,
    paragraph_width: float = 700,
    buttons: list[tuple[float, float]] | None = None,
    sections: int = 0,
    landmarks: list[str] | None = None,
    alt_texts: list[str | None] | None = None,
    horizontal_overflow: bool = False,
    document_height: int = 3000,
) -> dict[str, Any]:
    """Build one ``PageExtraction`` payload with controlled values."""
    heading_sizes = heading_sizes if heading_sizes is not None else {1: 48.0, 2: 32.0, 3: 24.0}
    families = families if families is not None else [("Inter, sans-serif", 100)]
    landmarks = landmarks if landmarks is not None else ["header", "nav", "main", "footer"]

    content_width = max(float(viewport[0] - 32), 40.0)
    heading_elements = [
        _element(
            "heading",
            f"h{level}",
            selector=f"h{level}",
            text=f"Heading {level}",
            box=(0, 0, min(800.0, content_width), size * 1.2),
            heading_level=level,
        )
        for level, size in sorted(heading_sizes.items())
    ]
    paragraph_elements = [
        _element(
            "paragraph",
            "p",
            selector=f"p:nth-of-type({index + 1})",
            text=text[:390],
            box=(0, 0, min(paragraph_width, content_width), 120),
        )
        for index, text in enumerate(paragraphs or [])
    ]
    button_elements = [
        _element(
            "button",
            "button",
            selector=f"button:nth-of-type({index + 1})",
            text=f"Button {index + 1}",
            box=(0, 0, 120, height),
        )
        for index, (_, height) in enumerate(buttons or [])
    ]
    section_elements = [
        _element(
            "section",
            "section",
            selector=f"section:nth-of-type({index + 1})",
            box=(0, 0, min(400.0, content_width), 300),
        )
        for index in range(sections)
    ]
    image_elements = []
    for index, alt in enumerate(alt_texts or []):
        image_elements.append(
            _element(
                "image",
                "img",
                selector=f"img:nth-of-type({index + 1})",
                box=(0, 0, min(400.0, content_width), 300),
                alt=alt,
                src=f"https://example.com/image-{index + 1}.jpg",
            )
        )
    landing_elements = [
        _element("header", "header", selector="header", box=(0, 0, content_width, 60)),
        _element("nav", "nav", selector="nav", box=(0, 0, content_width, 60)),
        _element("main", "main", selector="main", box=(0, 0, content_width, 2000)),
        _element("footer", "footer", selector="footer", box=(0, 0, content_width, 80)),
    ]
    landmark_elements = [
        element for element in landing_elements if element["tag"] in set(landmarks)
    ]

    styles = [
        {
            "role": f"heading-{level}",
            "font_family": "Inter, sans-serif",
            "font_size_px": size,
            "font_weight": 700,
            "line_height_px": size * 1.2,
            "letter_spacing_px": None,
            "text_align": "left",
            "color": "#111111",
            "element_count": 1,
            "selectors": [f"h{level}"],
        }
        for level, size in sorted(heading_sizes.items())
    ]
    styles.extend(extra_styles or [])

    colors = {
        "palette": [
            {"value": value, "role": role, "element_count": count, "selectors": []}
            for value, role, count in palette or []
        ],
        "text": [
            {"value": value, "role": "text", "element_count": count, "selectors": []}
            for value, count in text_colors or []
        ],
        "background": [
            {"value": value, "role": "background", "element_count": count, "selectors": []}
            for value, count in background_colors or []
        ],
        "border": [],
        "accent": [
            {"value": value, "role": "accent", "element_count": count, "selectors": []}
            for value, count in accent_colors or []
        ],
    }

    document = {"width": viewport[0], "height": document_height}
    return {
        "structure": {
            "sections": section_elements,
            "landmarks": landmark_elements,
            "main_containers": [
                _element("main", "main", selector="main", box=(0, 0, viewport[0], 2000))
            ],
            "hero": None,
            "headings": heading_elements,
            "paragraphs": paragraph_elements,
            "buttons": button_elements,
            "links": [],
            "images": image_elements,
            "forms": [],
            "repeated_groups": [],
            "counts": {"headings": len(heading_elements)},
            "heading_outline": [level for level in sorted(heading_sizes)],
        },
        "styles": {
            "typography": {
                "styles": styles,
                "families": [
                    {"family": family, "element_count": count} for family, count in families
                ],
                "sizes_px": sorted({*heading_sizes.values(), body_size, *(font_sizes or [])}),
                "headings": [
                    {
                        "level": level,
                        "font_family": "Inter, sans-serif",
                        "font_size_px": size,
                        "font_weight": 700,
                        "line_height_px": size * 1.2,
                        "letter_spacing_px": None,
                        "color": "#111111",
                    }
                    for level, size in sorted(heading_sizes.items())
                ],
                "body_text_px": body_size,
                "body_line_height_px": body_line_height,
            },
            "colors": colors,
            "layout": {
                "samples": samples or [],
                "spacing_values": [
                    {"value_px": value, "count": count} for value, count in spacing or []
                ],
                "radii_px": radii or [],
                "container_widths_px": container_widths or [],
                "max_content_width_px": max_content_width,
            },
            "assets": {
                "images": [
                    {
                        "url": image["url"],
                        "alt": image.get("alt"),
                        "rendered_width": image["rendered_width"],
                        "rendered_height": image["rendered_height"],
                        "natural_width": image.get("natural_width"),
                        "natural_height": image.get("natural_height"),
                        "format": "jpg",
                        "selector": image["selector"],
                    }
                    for image in images or []
                ],
                "background_images": [],
            },
        },
        "dom": {
            "element_count": 500,
            "max_depth": 12,
            "text_length": 8000,
            "document": document,
            "viewport": {"width": viewport[0], "height": viewport[1]},
            "has_horizontal_overflow": horizontal_overflow,
        },
    }


def make_result(
    *,
    desktop: dict[str, Any] | None = None,
    mobile: dict[str, Any] | None = None,
    language: str | None = "en",
    with_data: bool = True,
    title: str = "Example",
    description: str | None = None,
    final_url: str = "https://example.com/",
):
    """Build a validated ``IngestionResult`` from two controlled extractions."""
    from degeneric_schemas import IngestionResult

    now = datetime.now(UTC)
    desktop_payload = make_extraction(**{**{"viewport": VIEWPORTS["desktop"]}, **(desktop or {})})
    mobile_payload = make_extraction(**{**{"viewport": VIEWPORTS["mobile"]}, **(mobile or {})})

    captures = {}
    structure: dict[str, Any] = {}
    styles: dict[str, Any] = {}
    dom: dict[str, Any] = {}
    if with_data:
        for name, width, height in (
            ("desktop", VIEWPORTS["desktop"][0], VIEWPORTS["desktop"][1]),
            ("mobile", VIEWPORTS["mobile"][0], VIEWPORTS["mobile"][1]),
        ):
            captures[name] = {
                "viewport": {"name": name, "width": width, "height": height},
                "screenshot_url": f"/api/v1/ingestions/job/artifacts/{name}.png",
                "image_width": width,
                "image_height": 3000,
                "full_page": True,
                "truncated": False,
                "document": {"width": width, "height": 3000},
                "http_status": 200,
                "final_url": final_url,
                "captured_at": now.isoformat(),
            }
        structure["desktop"] = desktop_payload["structure"]
        structure["mobile"] = mobile_payload["structure"]
        styles["desktop"] = desktop_payload["styles"]
        styles["mobile"] = mobile_payload["styles"]
        dom["desktop"] = desktop_payload["dom"]
        dom["mobile"] = mobile_payload["dom"]

    return IngestionResult.model_validate(
        {
            "id": "job",
            "website": {
                "original_url": final_url,
                "final_url": final_url,
                "title": title,
                "description": description,
                "language": language,
                "document": {"width": 1440, "height": 3000},
                "captured_at": now.isoformat(),
            },
            "captures": captures,
            "structure": structure,
            "styles": styles,
            "dom": dom,
            "rendering": {
                "engine": "chromium",
                "duration_ms": 1000,
                "requested_at": now.isoformat(),
                "completed_at": now.isoformat(),
            },
            "completed_at": now.isoformat(),
        }
    )


def findings_for(analysis, dimension: str) -> list:
    for report in analysis.dimensions:
        if report.dimension == dimension:
            return report.findings
    raise AssertionError(f"dimension {dimension} missing")


def titles(analysis, dimension: str) -> list[str]:
    return [finding.title for finding in findings_for(analysis, dimension)]
