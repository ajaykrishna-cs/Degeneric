"""Research evidence contracts (Phase 10).

A research source is not trusted because it is famous. Each source and each
claim carries its own verification state. Only a verified claim may support an
improvement opportunity as a research finding or as a normative standard.

Invariants:

- A verified claim records a reviewer, a review date and a locator.
- A source has a URL, a DOI or a full citation.
- Claim ids are unique inside one source.
- A partial, unverified or rejected item records why.
- Verification is recorded separately for the source and for each claim.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from degeneric_schemas.base import DegenericModel

VerificationState = Literal["verified", "partial", "unverified", "rejected"]
ResearchSourceType = Literal[
    "peer_reviewed",
    "academic",
    "usability_research",
    "standard",
    "design_guidance",
    "organisation_report",
]
StudyDesign = Literal["experiment", "observational", "review", "standard", "practice"]
ClaimKind = Literal["causal", "associative", "normative", "practice"]
EvidenceStrength = Literal["strong", "moderate", "practice"]
ResearchStance = Literal["supports", "contradicts", "mixed"]
PublicationPrecision = Literal["year", "full_date", "unknown"]

ID_PATTERN = r"^[a-z0-9][a-z0-9._#-]{2,79}$"


class PublicationInfo(DegenericModel):
    """When a source was published, without inventing a day or month."""

    year: int | None = Field(default=None, ge=0, le=2100)
    full_date: date | None = None
    precision: PublicationPrecision = "year"

    @model_validator(mode="after")
    def check_precision(self) -> "PublicationInfo":
        if self.precision == "full_date":
            if self.full_date is None:
                raise ValueError("full_date is required when precision is full_date")
            if self.year is not None and self.year != self.full_date.year:
                raise ValueError("year must match full_date")
        elif self.precision == "year" and self.year is None:
            raise ValueError("year is required when precision is year")
        return self


class ClaimLocator(DegenericModel):
    """Where the claim is found. A criterion number counts as a locator."""

    page: str | None = Field(default=None, max_length=80)
    section: str | None = Field(default=None, max_length=200)
    figure: str | None = Field(default=None, max_length=80)
    table: str | None = Field(default=None, max_length=80)
    criterion: str | None = Field(default=None, max_length=80)

    @property
    def present(self) -> bool:
        """True when at least one locator field is set."""
        return any((self.page, self.section, self.figure, self.table, self.criterion))


class Verification(DegenericModel):
    """The review state of one source or one claim."""

    state: VerificationState
    reviewed_by: str | None = Field(default=None, min_length=1, max_length=120)
    reviewed_at: datetime | None = None
    notes: str | None = Field(default=None, min_length=1, max_length=1000)
    review_after: date | None = None

    @model_validator(mode="after")
    def check_state(self) -> "Verification":
        if self.state == "verified":
            if not self.reviewed_by or self.reviewed_at is None:
                raise ValueError("a verified item needs reviewed_by and reviewed_at")
        elif not self.notes:
            raise ValueError("a partial, unverified or rejected item needs notes")
        return self


class Methodology(DegenericModel):
    """How the evidence was produced, where the source describes it."""

    design: str | None = Field(default=None, max_length=300)
    sample: str | None = Field(default=None, max_length=300)
    setting: str | None = Field(default=None, max_length=300)
    task: str | None = Field(default=None, max_length=300)
    measure: str | None = Field(default=None, max_length=300)


class ResearchContext(DegenericModel):
    """Where the evidence applies, where the source describes it."""

    population: str | None = Field(default=None, max_length=300)
    device: str | None = Field(default=None, max_length=200)
    domain: str | None = Field(default=None, max_length=200)
    year: int | None = Field(default=None, ge=0, le=2100)


class ResearchClaim(DegenericModel):
    """One statement a source supports, with its own verification."""

    id: str = Field(min_length=3, max_length=80, pattern=ID_PATTERN)
    text: str = Field(min_length=1, max_length=1200)
    claim_kind: ClaimKind
    locator: ClaimLocator = Field(default_factory=ClaimLocator)
    verification: Verification
    context: ResearchContext | None = None
    limitations: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def check_verified_locator(self) -> "ResearchClaim":
        if self.verification.state == "verified" and not self.locator.present:
            raise ValueError("a verified claim needs a page, section, figure, table or criterion")
        return self


class ResearchSource(DegenericModel):
    """One curated source. Source and claim states are independent."""

    id: str = Field(min_length=3, max_length=80, pattern=ID_PATTERN)
    title: str = Field(min_length=1, max_length=300)
    authors: list[str] = Field(default_factory=list, max_length=20)
    publisher: str = Field(min_length=1, max_length=200)
    published: PublicationInfo
    url: str | None = Field(default=None, max_length=2048)
    doi: str | None = Field(default=None, max_length=300)
    citation: str | None = Field(default=None, max_length=1000)
    source_type: ResearchSourceType
    study_design: StudyDesign
    claims: list[ResearchClaim] = Field(min_length=1, max_length=50)
    principles: list[str] = Field(default_factory=list, max_length=20)
    methodology: Methodology | None = None
    context: ResearchContext | None = None
    limitations: list[str] = Field(default_factory=list, max_length=20)
    evidence_strength: EvidenceStrength
    verification: Verification
    version: str = Field(min_length=1, max_length=32)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("http://", "https://")):
            raise ValueError("url must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def check_source(self) -> "ResearchSource":
        if not (self.url or self.doi or self.citation):
            raise ValueError("a source needs a url, a doi or a citation")
        ids = [claim.id for claim in self.claims]
        if len(ids) != len(set(ids)):
            raise ValueError("claim ids must be unique inside a source")
        if self.verification.state == "verified" and not any(
            claim.verification.state == "verified" for claim in self.claims
        ):
            raise ValueError("a verified source needs at least one verified claim")
        return self


class ResearchLink(DegenericModel):
    """A curated link from a task theme to one source claim."""

    theme: str = Field(min_length=1, max_length=80)
    source_id: str = Field(min_length=1, max_length=80)
    claim_id: str = Field(min_length=1, max_length=80)
    relevance: str = Field(min_length=1, max_length=500)
    stance: ResearchStance = "supports"
    note: str | None = Field(default=None, max_length=500)


class ResearchReference(DegenericModel):
    """The display and support shape for one claim.

    ``verification_state`` is copied from the claim. A reference with a state
    other than ``verified`` may be shown, but it must not support a task.
    """

    source_id: str = Field(min_length=1, max_length=80)
    claim_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=300)
    authors: list[str] = Field(default_factory=list, max_length=20)
    publisher: str = Field(min_length=1, max_length=200)
    published: PublicationInfo
    url: str | None = Field(default=None, max_length=2048)
    doi: str | None = Field(default=None, max_length=300)
    citation: str | None = Field(default=None, max_length=1000)
    source_type: ResearchSourceType
    study_design: StudyDesign
    evidence_strength: EvidenceStrength
    claim: str = Field(min_length=1, max_length=1200)
    claim_kind: ClaimKind
    locator: ClaimLocator = Field(default_factory=ClaimLocator)
    methodology: Methodology | None = None
    context: ResearchContext | None = None
    limitations: list[str] = Field(default_factory=list, max_length=20)
    stance: ResearchStance = "supports"
    relevance: str | None = Field(default=None, max_length=500)
    verification_state: VerificationState

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        if value is not None and not value.startswith(("http://", "https://")):
            raise ValueError("url must start with http:// or https://")
        return value

    @model_validator(mode="after")
    def check_reference(self) -> "ResearchReference":
        if not (self.url or self.doi or self.citation):
            raise ValueError("a reference needs a url, a doi or a citation")
        if self.verification_state == "verified" and not self.locator.present:
            raise ValueError(
                "a verified reference needs a page, section, figure, table or criterion"
            )
        return self


class UnverifiedReference(DegenericModel):
    """A reference that is recorded honestly but cannot support a task."""

    source_id: str = Field(min_length=1, max_length=80)
    claim_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=300)
    citation: str = Field(min_length=1, max_length=1000)
    verification_state: Literal["partial", "unverified"]
    reason: str = Field(min_length=1, max_length=500)
