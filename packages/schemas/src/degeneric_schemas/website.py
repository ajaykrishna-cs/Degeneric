"""Website metadata contract: facts captured about the analysed page."""

from datetime import datetime
from typing import Literal

from pydantic import Field, HttpUrl

from degeneric_schemas.base import DegenericModel

SiteContext = Literal["auto", "portfolio", "saas", "ecommerce", "editorial", "marketing"]


class WebsiteMetadata(DegenericModel):
    """Facts read from the page itself.

    Everything here is observable. Judgements about the page belong in
    findings, never in metadata.
    """

    url: HttpUrl
    title: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    language: str | None = Field(default=None, max_length=35)
    site_context: SiteContext = "auto"
    favicon_url: HttpUrl | None = None
    captured_at: datetime | None = None
