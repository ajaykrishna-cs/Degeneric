"""Website ingestion contracts.

These models describe the evidence collected in Phase 2: metadata, captures,
page structure, computed styles and assets. They contain measurements only.
No model in this module judges a design; findings belong to Phase 3.

The API response shapes are:

- ``IngestionStatusResponse`` for ``GET /api/v1/ingestions/{id}``
- ``IngestionResult`` for ``GET /api/v1/ingestions/{id}/result``

Per-viewport data is keyed by viewport name (``desktop``, ``mobile``) so a
later module can compare two renders without changing the format.
"""

import re
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from degeneric_schemas.analysis import DEFAULT_VIEWPORTS, Viewport
from degeneric_schemas.base import DegenericModel

IngestionStatus = Literal["queued", "processing", "completed", "failed"]

ElementRole = Literal[
    "header",
    "nav",
    "hero",
    "main",
    "footer",
    "aside",
    "section",
    "heading",
    "paragraph",
    "button",
    "link",
    "image",
    "form",
    "input",
    "card",
    "container",
]

ColorRole = Literal["text", "background", "border", "accent"]


def default_viewports() -> list[Viewport]:
    """Desktop and mobile, the two sizes every capture set must contain."""
    return [Viewport(name=name, width=w, height=h) for name, w, h in DEFAULT_VIEWPORTS]


class IngestionRequest(DegenericModel):
    """A request to render and inspect one public website.

    The URL is checked again by the ingestion guard. A scheme or address that
    cannot be used safely is rejected with a structured error.
    """

    url: str = Field(min_length=3, max_length=2048)
    viewports: list[Viewport] = Field(default_factory=default_viewports, min_length=1, max_length=4)

    @field_validator("viewports")
    @classmethod
    def check_viewport_names(cls, viewports: list[Viewport]) -> list[Viewport]:
        # Names become artifact file names, so they are restricted to a safe set.
        for viewport in viewports:
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", viewport.name):
                raise ValueError("viewport names use lower-case letters, digits, '-' and '_'")
        return viewports

    @model_validator(mode="after")
    def check_unique_viewports(self) -> "IngestionRequest":
        names = [viewport.name for viewport in self.viewports]
        if len(names) != len(set(names)):
            raise ValueError("viewport names must be unique")
        return self


class IngestionErrorInfo(DegenericModel):
    """A stable error code, a readable message and optional context."""

    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=500)
    details: dict[str, object] | None = None


class IngestionStatusResponse(DegenericModel):
    """The state of one ingestion task. Safe to poll."""

    id: str
    status: IngestionStatus
    progress: int = Field(ge=0, le=100)
    message: str = Field(max_length=200)
    original_url: str
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    error: IngestionErrorInfo | None = None
    result_url: str | None = None


class DocumentSize(DegenericModel):
    """A page or viewport size in CSS pixels."""

    width: int = Field(ge=0, le=100_000)
    height: int = Field(ge=0, le=1_000_000)


class ElementBox(DegenericModel):
    """A bounding box in document coordinates, in CSS pixels."""

    x: float
    y: float
    width: float = Field(ge=0)
    height: float = Field(ge=0)


class PageElement(DegenericModel):
    """One element that matters for design analysis.

    ``selector`` is a short generated CSS path, not a full DOM dump. Optional
    fields are used only by the roles that need them (for example
    ``heading_level`` for headings, ``href`` for links).
    """

    role: ElementRole
    selector: str = Field(min_length=1, max_length=400)
    tag: str = Field(min_length=1, max_length=32)
    text: str | None = Field(default=None, max_length=400)
    box: ElementBox
    parent_role: str | None = Field(default=None, max_length=32)
    heading_level: int | None = Field(default=None, ge=1, le=6)
    href: str | None = Field(default=None, max_length=2048)
    src: str | None = Field(default=None, max_length=2048)
    alt: str | None = Field(default=None, max_length=400)
    field_count: int | None = Field(default=None, ge=0, le=500)


class RepeatedGroup(DegenericModel):
    """Elements that repeat with the same tag and class signature."""

    signature: str = Field(max_length=200)
    role: ElementRole
    count: int = Field(ge=2, le=1000)
    selector: str = Field(max_length=400)
    sample_text: str | None = Field(default=None, max_length=400)


class StructureExtraction(DegenericModel):
    """The observable page structure, capped to keep payloads small."""

    sections: list[PageElement] = Field(max_length=40)
    landmarks: list[PageElement] = Field(max_length=20)
    main_containers: list[PageElement] = Field(max_length=12)
    hero: PageElement | None = None
    headings: list[PageElement] = Field(max_length=80)
    paragraphs: list[PageElement] = Field(max_length=40)
    buttons: list[PageElement] = Field(max_length=40)
    links: list[PageElement] = Field(max_length=80)
    images: list[PageElement] = Field(max_length=80)
    forms: list[PageElement] = Field(max_length=10)
    repeated_groups: list[RepeatedGroup] = Field(max_length=12)
    counts: dict[str, int] = Field(default_factory=dict)
    heading_outline: list[int] = Field(max_length=80)


class DomStats(DegenericModel):
    """Summary counts instead of a full DOM snapshot."""

    element_count: int = Field(ge=0)
    max_depth: int = Field(ge=0, le=200)
    text_length: int = Field(ge=0)
    document: DocumentSize
    viewport: DocumentSize
    has_horizontal_overflow: bool


class TypographyStyle(DegenericModel):
    """A repeated typography signature, with its element count."""

    role: str = Field(max_length=32)
    font_family: str = Field(max_length=300)
    font_size_px: float = Field(ge=0, le=1000)
    font_weight: int = Field(ge=0, le=1000)
    line_height_px: float | None = Field(default=None, ge=0, le=2000)
    letter_spacing_px: float | None = Field(default=None, ge=-100, le=100)
    text_align: str = Field(max_length=32)
    color: str = Field(max_length=40)
    element_count: int = Field(ge=1)
    selectors: list[str] = Field(default_factory=list, max_length=5)


class FontFamilyUsage(DegenericModel):
    family: str = Field(max_length=300)
    element_count: int = Field(ge=1)


class HeadingType(DegenericModel):
    """The computed type style of each heading level present on the page."""

    level: int = Field(ge=1, le=6)
    font_family: str = Field(max_length=300)
    font_size_px: float = Field(ge=0, le=1000)
    font_weight: int = Field(ge=0, le=1000)
    line_height_px: float | None = Field(default=None, ge=0, le=2000)
    letter_spacing_px: float | None = Field(default=None, ge=-100, le=100)
    color: str = Field(max_length=40)


class TypographyExtraction(DegenericModel):
    styles: list[TypographyStyle] = Field(max_length=24)
    families: list[FontFamilyUsage] = Field(max_length=12)
    sizes_px: list[float] = Field(max_length=40)
    headings: list[HeadingType] = Field(max_length=6)
    body_text_px: float | None = Field(default=None, ge=0, le=1000)
    body_line_height_px: float | None = Field(default=None, ge=0, le=2000)


class ColorUsage(DegenericModel):
    value: str = Field(max_length=40)
    role: ColorRole
    element_count: int = Field(ge=1)
    selectors: list[str] = Field(default_factory=list, max_length=5)


class ColorExtraction(DegenericModel):
    palette: list[ColorUsage] = Field(max_length=24)
    text: list[ColorUsage] = Field(max_length=16)
    background: list[ColorUsage] = Field(max_length=16)
    border: list[ColorUsage] = Field(max_length=16)
    accent: list[ColorUsage] = Field(max_length=16)


class BoxEdges(DegenericModel):
    top: float = Field(ge=0)
    right: float = Field(ge=0)
    bottom: float = Field(ge=0)
    left: float = Field(ge=0)


class LayoutSample(DegenericModel):
    """A computed layout snapshot for a structural element."""

    role: str = Field(max_length=32)
    selector: str = Field(max_length=400)
    display: str = Field(max_length=40)
    position: str = Field(max_length=40)
    width_px: float = Field(ge=0)
    height_px: float = Field(ge=0)
    padding: BoxEdges
    margin: BoxEdges
    gap_px: float | None = Field(default=None)
    flex_direction: str | None = Field(default=None, max_length=40)
    flex_wrap: str | None = Field(default=None, max_length=40)
    justify_content: str | None = Field(default=None, max_length=40)
    align_items: str | None = Field(default=None, max_length=40)
    grid_template_columns: str | None = Field(default=None, max_length=400)
    border_radius_px: float | None = Field(default=None, ge=0)
    box_shadow: str | None = Field(default=None, max_length=400)
    overflow_x: str = Field(max_length=32)


class SpacingValue(DegenericModel):
    value_px: float = Field(ge=0)
    count: int = Field(ge=1)


class LayoutExtraction(DegenericModel):
    samples: list[LayoutSample] = Field(max_length=32)
    spacing_values: list[SpacingValue] = Field(max_length=32)
    radii_px: list[float] = Field(max_length=16)
    container_widths_px: list[float] = Field(max_length=16)
    max_content_width_px: float | None = Field(default=None, ge=0)


class ImageAsset(DegenericModel):
    url: str = Field(min_length=1, max_length=2048)
    alt: str | None = Field(default=None, max_length=400)
    rendered_width: float = Field(ge=0)
    rendered_height: float = Field(ge=0)
    natural_width: int | None = Field(default=None, ge=0)
    natural_height: int | None = Field(default=None, ge=0)
    format: str | None = Field(default=None, max_length=16)
    selector: str = Field(max_length=400)


class BackgroundImage(DegenericModel):
    url: str = Field(min_length=1, max_length=2048)
    selector: str = Field(max_length=400)
    element_width: float = Field(ge=0)
    element_height: float = Field(ge=0)


class AssetExtraction(DegenericModel):
    images: list[ImageAsset] = Field(max_length=80)
    background_images: list[BackgroundImage] = Field(max_length=32)


class SiteStyles(DegenericModel):
    """Computed style evidence for one viewport."""

    typography: TypographyExtraction
    colors: ColorExtraction
    layout: LayoutExtraction
    assets: AssetExtraction


class PageExtraction(DegenericModel):
    """Structure, styles and summary counts for one rendered viewport."""

    structure: StructureExtraction
    styles: SiteStyles
    dom: DomStats


class PageMetadata(DegenericModel):
    """Facts read from the page head and the navigation result."""

    original_url: str = Field(max_length=2048)
    final_url: str = Field(max_length=2048)
    canonical_url: str | None = Field(default=None, max_length=2048)
    title: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    language: str | None = Field(default=None, max_length=35)
    charset: str | None = Field(default=None, max_length=40)
    favicon_url: str | None = Field(default=None, max_length=2048)
    viewport_meta: str | None = Field(default=None, max_length=300)
    theme_hint: str | None = Field(default=None, max_length=300)
    http_status: int | None = Field(default=None, ge=100, le=599)
    redirect_count: int = Field(default=0, ge=0, le=20)
    document: DocumentSize
    captured_at: datetime


class CaptureInfo(DegenericModel):
    """One stored screenshot and the size it was taken at."""

    viewport: Viewport
    screenshot_url: str | None = Field(default=None, max_length=2048)
    image_width: int = Field(ge=0)
    image_height: int = Field(ge=0)
    full_page: bool
    truncated: bool
    document: DocumentSize
    http_status: int | None = Field(default=None, ge=100, le=599)
    final_url: str = Field(max_length=2048)
    captured_at: datetime


class RenderingInfo(DegenericModel):
    """Browser and timing metadata for reproducibility."""

    engine: str = Field(max_length=40)
    engine_version: str | None = Field(default=None, max_length=80)
    user_agent: str | None = Field(default=None, max_length=500)
    redirect_count: int = Field(default=0, ge=0, le=20)
    duration_ms: int = Field(ge=0)
    requested_at: datetime
    completed_at: datetime


class IngestionResult(DegenericModel):
    """All evidence captured for one website.

    ``structure`` and ``styles`` are keyed by viewport name. The shape is the
    same for every viewport so later modules can compare them directly.
    """

    id: str
    status: Literal["completed"] = "completed"
    website: PageMetadata
    captures: dict[str, CaptureInfo]
    structure: dict[str, StructureExtraction]
    styles: dict[str, SiteStyles]
    dom: dict[str, DomStats]
    rendering: RenderingInfo
    completed_at: datetime
