"""Screenshot analysis contracts (Phase 5).

A screenshot upload produces the same Phase 3 findings and Phase 4
recommendations as a URL capture, so those contracts are reused unchanged.
This module adds only what is unique to an image input: the stored asset and
the job status.

Invariants:

- The stored ``media_type`` is the format Pillow detected, not the type the
  client declared.
- ``analysis`` is always present in a completed report: a screenshot with no
  analysis is an error, not a thin report.
- ``intelligence`` is optional, exactly as in the URL flow.
"""

from datetime import datetime
from typing import Literal

from pydantic import Field

from degeneric_schemas.action_plan import ActionPlan
from degeneric_schemas.base import DegenericModel
from degeneric_schemas.design_analysis import DesignAnalysis
from degeneric_schemas.ingestion import IngestionErrorInfo, IngestionStatus
from degeneric_schemas.intelligence import DesignIntelligence
from degeneric_schemas.report import InputRef

ScreenshotMediaType = Literal["image/png", "image/jpeg", "image/webp"]


class ScreenshotAsset(DegenericModel):
    """The stored image, re-encoded to PNG before it was written to disk.

    ``filename`` is the name the user uploaded, kept only for display. It is
    never used as a path: the stored file is always ``image.png``.
    """

    filename: str = Field(min_length=1, max_length=200)
    media_type: ScreenshotMediaType
    width: int = Field(ge=1, le=20_000)
    height: int = Field(ge=1, le=40_000)
    bytes: int = Field(ge=1)
    image_url: str = Field(min_length=1, max_length=2048)
    uploaded_at: datetime


class ScreenshotStatusResponse(DegenericModel):
    """The state of one screenshot analysis. Safe to poll."""

    id: str
    status: IngestionStatus
    progress: int = Field(ge=0, le=100)
    message: str = Field(max_length=200)
    filename: str = Field(min_length=1, max_length=200)
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    error: IngestionErrorInfo | None = None
    report_url: str | None = None


class ScreenshotReport(DegenericModel):
    """Everything produced from one uploaded screenshot."""

    id: str
    status: Literal["completed"] = "completed"
    input: InputRef
    asset: ScreenshotAsset
    analysis: DesignAnalysis
    intelligence: DesignIntelligence | None = None
    action_plan: ActionPlan | None = None
    limitations: list[str] = Field(default_factory=list, max_length=12)
    generated_at: datetime
