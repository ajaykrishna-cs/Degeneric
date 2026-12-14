"""Research Evidence Registry (Phase 10).

The registry is curated by hand. Each source and each claim has its own
verification state. A verified claim records a locator and a reviewer. Only a
verified claim may support research-backed advice.

The seed is deliberately small. The 22 entries in ``knowledge.PRINCIPLES`` are
candidate citations, not 22 verified sources. Most of them have no registry
entry yet. A missing entry means "no verified research is available", not "the
principle is false".
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from degeneric_schemas import (
    ClaimLocator,
    Methodology,
    PublicationInfo,
    ResearchClaim,
    ResearchContext,
    ResearchLink,
    ResearchReference,
    ResearchSource,
    UnverifiedReference,
    Verification,
)
from degeneric_schemas.research import VerificationState

from degeneric_api.intelligence.knowledge import PLAYBOOK, PRINCIPLES

REGISTRY_VERSION = "1"
REVIEWER = "Automated source check (Codebuff); not a human reviewer"
REVIEWED_AT = datetime(2026, 12, 13, tzinfo=UTC)
REVIEW_NOTE = (
    "Automated check against the public source page on 2026-12-13. "
    "No human reviewer has signed off yet."
)


def _verified(notes: str) -> Verification:
    """A verified record with the reviewer and date recorded."""
    return Verification(
        state="verified",
        reviewed_by=REVIEWER,
        reviewed_at=REVIEWED_AT,
        notes=notes,
    )


WCAG = ResearchSource(
    id="wcag22",
    title="Web Content Accessibility Guidelines (WCAG) 2.2",
    authors=["W3C"],
    publisher="W3C",
    published=PublicationInfo(
        year=2024,
        full_date="2024-12-12",
        precision="full_date",
    ),
    url="https://www.w3.org/TR/WCAG22/",
    citation=(
        "W3C (2024). Web Content Accessibility Guidelines (WCAG) 2.2. "
        "W3C Recommendation, 12 December 2024."
    ),
    source_type="standard",
    study_design="standard",
    claims=[
        ResearchClaim(
            id="wcag22#contrast-minimum",
            text=(
                "Text and images of text need a contrast ratio of at least 4.5:1, "
                "except large-scale text at 3:1 and the listed incidental and "
                "logotype exceptions."
            ),
            claim_kind="normative",
            locator=ClaimLocator(criterion="1.4.3 Contrast (Minimum)"),
            verification=_verified(
                "Read SC 1.4.3 on the W3C Recommendation page on 2026-12-13. "
                "Automated check; human review pending."
            ),
            context=ResearchContext(domain="web content", year=2024),
            limitations=[
                "The criterion applies to the actual text and background pair.",
                "Degeneric infers one dominant background and does not measure text "
                "over images or gradients.",
            ],
        ),
        ResearchClaim(
            id="wcag22#reflow",
            text=(
                "Content can be presented without loss of information or "
                "functionality, and without two-dimensional scrolling, at a width "
                "equivalent to 320 CSS pixels and a height equivalent to 256 CSS "
                "pixels, except for content that needs two-dimensional layout."
            ),
            claim_kind="normative",
            locator=ClaimLocator(criterion="1.4.10 Reflow"),
            verification=_verified(
                "Read SC 1.4.10 on the W3C Recommendation page on 2026-12-13. "
                "Automated check; human review pending."
            ),
            context=ResearchContext(
                domain="web content",
                device="desktop and mobile",
                year=2024,
            ),
            limitations=[
                "The criterion uses a 320 CSS pixel width and a 400% zoom test.",
                "Degeneric measures at 390px and does not run a zoom test.",
            ],
        ),
        ResearchClaim(
            id="wcag22#target-size-minimum",
            text=(
                "The target for pointer inputs is at least 24 by 24 CSS pixels, "
                "except for the spacing, equivalent, inline, user-agent-controlled "
                "and essential exceptions."
            ),
            claim_kind="normative",
            locator=ClaimLocator(criterion="2.5.8 Target Size (Minimum)"),
            verification=_verified(
                "Read SC 2.5.8 on the W3C Recommendation page on 2026-12-13. "
                "Automated check; human review pending."
            ),
            context=ResearchContext(
                domain="web content",
                device="pointer input",
                year=2024,
            ),
            limitations=[
                "Degeneric uses a 36px heuristic, above the 24px WCAG minimum.",
                "Degeneric does not evaluate the spacing, equivalent, inline, "
                "user-agent or essential exceptions.",
            ],
        ),
    ],
    principles=["contrast", "reflow", "target-size"],
    methodology=Methodology(design="normative specification"),
    context=ResearchContext(domain="web content", year=2024),
    limitations=[
        "A conformance standard states requirements. It does not measure this page.",
    ],
    evidence_strength="strong",
    verification=_verified(REVIEW_NOTE),
    version="1",
)


RELLO = ResearchSource(
    id="rello-2016",
    title=(
        "Make It Big!: The Effect of Font Size and Line Spacing on Online "
        "Readability"
    ),
    authors=["Luz Rello", "Martin Pielot", "Mari-Carmen Marcos"],
    publisher="ACM",
    published=PublicationInfo(
        year=2016,
        full_date="2016-05-07",
        precision="full_date",
    ),
    url="https://dl.acm.org/doi/10.1145/2858036.2858204",
    doi="10.1145/2858036.2858204",
    citation=(
        "Rello, L., Pielot, M., & Marcos, M.-C. (2016). Make It Big! The Effect "
        "of Font Size and Line Spacing on Online Readability. CHI '16, "
        "3637-3648. https://doi.org/10.1145/2858036.2858204"
    ),
    source_type="peer_reviewed",
    study_design="experiment",
    claims=[
        ResearchClaim(
            id="rello-2016#font-size",
            text=(
                "In an eye-tracking experiment with 104 participants reading "
                "Wikipedia articles in Arial, font sizes from 10 to 26 points were "
                "tested. Readability, measured by mean fixation duration, improved "
                "significantly with font size, and comprehension questions had "
                "significantly more correct responses at 18 and 26 points. The "
                "results do not establish 18 points as a universal minimum for "
                "every website."
            ),
            claim_kind="causal",
            locator=ClaimLocator(section="Abstract"),
            verification=_verified(
                "Read the abstract on the ACM Digital Library page on 2026-12-13. "
                "Automated check; human review pending."
            ),
            context=ResearchContext(
                population="adults",
                device="desktop",
                domain="online reading",
                year=2016,
            ),
            limitations=[
                "104 participants read Wikipedia articles in Arial on a 17-inch "
                "monitor with an eye tracker.",
                "The study does not test every typeface, viewport, content type or "
                "population.",
                "18 points is the study's recommendation for text-heavy pages, not "
                "a universal minimum.",
            ],
        ),
        ResearchClaim(
            id="rello-2016#line-spacing",
            text=(
                "The study found no significant effect of line spacing on objective "
                "readability measured by fixation duration. The 0.8 spacing "
                "condition reduced objective comprehension, and the 1.8 condition "
                "reduced subjective comprehension ratings compared with standard "
                "spacing. Line-spacing effects were less pronounced than font-size "
                "effects."
            ),
            claim_kind="causal",
            locator=ClaimLocator(section="Abstract"),
            verification=_verified(
                "Read the abstract on the ACM Digital Library page on 2026-12-13. "
                "Automated check; human review pending."
            ),
            context=ResearchContext(
                population="adults",
                device="desktop",
                domain="online reading",
                year=2016,
            ),
            limitations=[
                "Four line spacing values were tested: 0.8, 1.0, 1.4 and 1.8.",
                "The study does not show that extreme line spacing harms "
                "readability in every context.",
                "Line-spacing effects were smaller than the font-size effects.",
            ],
        ),
    ],
    principles=["readability-size"],
    methodology=Methodology(
        design="eye-tracking experiment with a hybrid-measures design",
        sample="104 participants",
        setting="17-inch monitor with integrated eye tracker, Firefox, Arial",
        task="read Wikipedia articles and answer comprehension questions",
        measure="mean fixation duration and correct comprehension responses",
    ),
    context=ResearchContext(
        population="adults",
        device="desktop",
        domain="online reading",
        year=2016,
    ),
    limitations=[
        "One sample of 104 participants, one typeface and one desktop setup.",
        "The study does not test line length or letter spacing.",
    ],
    evidence_strength="moderate",
    verification=_verified(REVIEW_NOTE),
    version="1",
)


SOURCES: tuple[ResearchSource, ...] = (WCAG, RELLO)


LINKS: tuple[ResearchLink, ...] = (
    ResearchLink(
        theme="accessibility:contrast",
        source_id=WCAG.id,
        claim_id="wcag22#contrast-minimum",
        relevance=(
            "Defines the normal-text and large-text contrast thresholds used by "
            "the contrast finding."
        ),
        note=(
            "Degeneric measures one inferred foreground and background pair. "
            "The standard applies to the actual rendered pair."
        ),
    ),
    ResearchLink(
        theme="responsiveness:overflow",
        source_id=WCAG.id,
        claim_id="wcag22#reflow",
        relevance=(
            "Defines reflow at a 320 CSS pixel width, which is the requirement "
            "behind the horizontal-overflow finding."
        ),
        note=(
            "Degeneric measures at 390px and does not run a 400% zoom test."
        ),
    ),
    ResearchLink(
        theme="responsiveness:tap-targets",
        source_id=WCAG.id,
        claim_id="wcag22#target-size-minimum",
        relevance=(
            "Defines the 24 by 24 CSS pixel minimum for pointer targets. "
            "Degeneric's 36px threshold is a stricter heuristic."
        ),
        note=(
            "The WCAG exceptions are not evaluated by Degeneric."
        ),
    ),
    ResearchLink(
        theme="typography:readability",
        source_id=RELLO.id,
        claim_id="rello-2016#font-size",
        relevance=(
            "Supports the font-size part of the readability theme."
        ),
        note=(
            "The study used Arial and 18 to 26 points. It does not test every "
            "typeface or viewport."
        ),
    ),
    ResearchLink(
        theme="typography:readability",
        source_id=RELLO.id,
        claim_id="rello-2016#line-spacing",
        relevance=(
            "Supports the line-spacing part of the readability theme."
        ),
        note=(
            "The result separates objective readability from comprehension and "
            "does not claim a universal effect. It does not establish one best "
            "ratio or test line length."
        ),
    ),
)


def validate_registry(
    sources: Iterable[ResearchSource],
    links: Iterable[ResearchLink],
) -> None:
    """Check the registry rules that the schema cannot check on its own."""
    sources = tuple(sources)
    links = tuple(links)
    source_by_id: dict[str, ResearchSource] = {}
    claim_by_id: dict[str, tuple[ResearchSource, ResearchClaim]] = {}

    for source in sources:
        if source.id in source_by_id:
            raise ValueError(f"duplicate research source id: {source.id}")
        source_by_id[source.id] = source
        for principle_id in source.principles:
            if principle_id not in PRINCIPLES:
                raise ValueError(
                    f"source '{source.id}' names unknown principle '{principle_id}'"
                )
        for claim in source.claims:
            if not claim.id.startswith(f"{source.id}#"):
                raise ValueError(
                    f"claim '{claim.id}' must start with '{source.id}#'"
                )
            if claim.id in claim_by_id:
                raise ValueError(f"duplicate research claim id: {claim.id}")
            if (
                claim.verification.state == "verified"
                and source.verification.state != "verified"
            ):
                raise ValueError(
                    f"claim '{claim.id}' is verified but its source is not"
                )
            claim_by_id[claim.id] = (source, claim)

    seen_links: set[tuple[str, str, str]] = set()
    for link in links:
        if link.theme not in PLAYBOOK:
            raise ValueError(f"research link names unknown theme '{link.theme}'")
        if link.source_id not in source_by_id:
            raise ValueError(
                f"research link names unknown source '{link.source_id}'"
            )
        entry = claim_by_id.get(link.claim_id)
        if entry is None:
            raise ValueError(
                f"research link names unknown claim '{link.claim_id}'"
            )
        source, _ = entry
        if source.id != link.source_id:
            raise ValueError(
                f"claim '{link.claim_id}' does not belong to source '{link.source_id}'"
            )
        key = (link.theme, link.source_id, link.claim_id)
        if key in seen_links:
            raise ValueError(f"duplicate research link: {key}")
        seen_links.add(key)


@dataclass(frozen=True)
class ResearchRegistry:
    """A validated set of sources and theme links."""

    sources: tuple[ResearchSource, ...]
    links: tuple[ResearchLink, ...]
    version: str = REGISTRY_VERSION

    def __post_init__(self) -> None:
        validate_registry(self.sources, self.links)

    def source_by_id(self, source_id: str) -> ResearchSource | None:
        return next((source for source in self.sources if source.id == source_id), None)

    def claim_by_id(self, claim_id: str) -> ResearchClaim | None:
        entry = self._claim_entry(claim_id)
        return entry[1] if entry is not None else None

    def _claim_entry(
        self, claim_id: str
    ) -> tuple[ResearchSource, ResearchClaim] | None:
        for source in self.sources:
            for claim in source.claims:
                if claim.id == claim_id:
                    return source, claim
        return None

    def sources_by_state(self, state: VerificationState) -> list[ResearchSource]:
        return [source for source in self.sources if source.verification.state == state]

    def claims_by_state(self, state: VerificationState) -> list[ResearchClaim]:
        return [
            claim
            for source in self.sources
            for claim in source.claims
            if claim.verification.state == state
        ]

    def source_counts(self) -> dict[str, int]:
        counts = {state: 0 for state in ("verified", "partial", "unverified", "rejected")}
        counts.update(Counter(source.verification.state for source in self.sources))
        return counts

    def claim_counts(self) -> dict[str, int]:
        counts = {state: 0 for state in ("verified", "partial", "unverified", "rejected")}
        counts.update(
            Counter(
                claim.verification.state
                for source in self.sources
                for claim in source.claims
            )
        )
        return counts

    def verified_principle_ids(self) -> list[str]:
        """Principle ids that have at least one verified claim."""
        return sorted(
            {
                principle_id
                for source in self.sources
                if source.verification.state == "verified"
                for claim in source.claims
                if claim.verification.state == "verified"
                for principle_id in source.principles
            }
        )

    def references_for_theme(self, theme: str) -> list[ResearchReference]:
        """All non-rejected references for a theme, with their real state."""
        references: list[ResearchReference] = []
        for link in self.links:
            if link.theme != theme:
                continue
            entry = self._claim_entry(link.claim_id)
            if entry is None:
                continue
            source, claim = entry
            if source.verification.state == "rejected":
                continue
            if claim.verification.state == "rejected":
                continue
            references.append(self._reference(source, claim, link))
        return references

    def verified_references_for_theme(self, theme: str) -> list[ResearchReference]:
        """Only claims that may support research-backed advice."""
        return [
            reference
            for reference in self.references_for_theme(theme)
            if reference.verification_state == "verified"
        ]

    def unverified_references_for_theme(self, theme: str) -> list[UnverifiedReference]:
        """Partial or unverified references, shown separately and never used."""
        references: list[UnverifiedReference] = []
        for link in self.links:
            if link.theme != theme:
                continue
            entry = self._claim_entry(link.claim_id)
            if entry is None:
                continue
            source, claim = entry
            if source.verification.state == "rejected":
                continue
            if claim.verification.state not in {"partial", "unverified"}:
                continue
            reason = (
                claim.verification.notes
                or source.verification.notes
                or "The claim has not been verified."
            )
            references.append(
                UnverifiedReference(
                    source_id=source.id,
                    claim_id=claim.id,
                    title=source.title,
                    citation=self._citation(source),
                    verification_state=claim.verification.state,
                    reason=reason[:500],
                )
            )
        return references

    def rejected_sources(self) -> list[ResearchSource]:
        return self.sources_by_state("rejected")

    def rejected_claim_ids(self) -> list[str]:
        return [claim.id for claim in self.claims_by_state("rejected")]

    @staticmethod
    def _citation(source: ResearchSource) -> str:
        if source.citation:
            return source.citation
        if source.doi:
            return f"https://doi.org/{source.doi}"
        return source.url or "No citation recorded."

    def _reference(
        self,
        source: ResearchSource,
        claim: ResearchClaim,
        link: ResearchLink,
    ) -> ResearchReference:
        limitations = list(
            dict.fromkeys([*source.limitations, *claim.limitations])
        )[:20]
        return ResearchReference(
            source_id=source.id,
            claim_id=claim.id,
            title=source.title,
            authors=source.authors,
            publisher=source.publisher,
            published=source.published,
            url=source.url,
            doi=source.doi,
            citation=source.citation,
            source_type=source.source_type,
            study_design=source.study_design,
            evidence_strength=source.evidence_strength,
            claim=claim.text,
            claim_kind=claim.claim_kind,
            locator=claim.locator,
            methodology=source.methodology,
            context=claim.context or source.context,
            limitations=limitations,
            stance=link.stance,
            relevance=link.relevance,
            verification_state=claim.verification.state,
        )


REGISTRY = ResearchRegistry(sources=SOURCES, links=LINKS)
