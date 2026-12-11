"""Analysis request contract: what a user can ask Degeneric to analyse."""

from typing import Literal

from pydantic import Field, HttpUrl, model_validator

from degeneric_schemas.base import DegenericModel
from degeneric_schemas.website import SiteContext

InputType = Literal["url", "screenshot", "source"]

DEFAULT_VIEWPORTS: tuple[tuple[str, int, int], ...] = (
    ("desktop", 1440, 900),
    ("mobile", 390, 844),
)


class Viewport(DegenericModel):
    """A rendered viewport size used for capture and layout checks."""

    name: str = Field(min_length=1, max_length=32)
    width: int = Field(ge=240, le=3840)
    height: int = Field(ge=240, le=4320)


def _default_viewports() -> list[Viewport]:
    return [Viewport(name=name, width=w, height=h) for name, w, h in DEFAULT_VIEWPORTS]


class AnalysisRequest(DegenericModel):
    """A validated request to analyse one input.

    Exactly one input reference must be present, matching ``input_type``:

    - ``url``: a public http(s) URL. Network-level safety checks (private
      ranges, redirects) happen in ingestion, not here.
    - ``screenshot`` / ``source``: ``asset_reference`` points at an upload that
      the API has already stored and size-checked.
    """

    input_type: InputType = "url"
    url: HttpUrl | None = None
    asset_reference: str | None = Field(default=None, max_length=512)
    site_context: SiteContext = "auto"
    viewports: list[Viewport] = Field(
        default_factory=_default_viewports, min_length=1, max_length=6
    )

    @model_validator(mode="after")
    def check_input_matches_type(self) -> "AnalysisRequest":
        if self.input_type == "url":
            if self.url is None:
                raise ValueError("url is required when input_type is 'url'")
            if self.asset_reference is not None:
                raise ValueError("asset_reference is not allowed when input_type is 'url'")
        else:
            if self.asset_reference is None:
                raise ValueError(
                    f"asset_reference is required when input_type is '{self.input_type}'"
                )
            if self.url is not None:
                raise ValueError(
                    f"url is not allowed when input_type is '{self.input_type}'"
                )
        return self
