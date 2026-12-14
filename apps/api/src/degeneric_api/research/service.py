"""Public reads for the Research Evidence Registry.

Callers get references, not raw tables, so they cannot accidentally treat a
partial claim as verified evidence.
"""

from __future__ import annotations

from degeneric_schemas import (
    ResearchClaim,
    ResearchReference,
    ResearchSource,
    UnverifiedReference,
)

from degeneric_api.research.registry import (
    LINKS,
    REGISTRY,
    REGISTRY_VERSION,
    SOURCES,
    ResearchRegistry,
    validate_registry,
)


def all_sources() -> tuple[ResearchSource, ...]:
    return SOURCES


def all_links():
    return LINKS


def source_by_id(source_id: str) -> ResearchSource | None:
    return REGISTRY.source_by_id(source_id)


def claim_by_id(claim_id: str) -> ResearchClaim | None:
    return REGISTRY.claim_by_id(claim_id)


def references_for_theme(theme: str) -> list[ResearchReference]:
    return REGISTRY.references_for_theme(theme)


def verified_references_for_theme(theme: str) -> list[ResearchReference]:
    return REGISTRY.verified_references_for_theme(theme)


def unverified_references_for_theme(theme: str) -> list[UnverifiedReference]:
    return REGISTRY.unverified_references_for_theme(theme)


def verified_principle_ids() -> list[str]:
    return REGISTRY.verified_principle_ids()


def source_counts() -> dict[str, int]:
    return REGISTRY.source_counts()


def claim_counts() -> dict[str, int]:
    return REGISTRY.claim_counts()


def rejected_sources() -> list[ResearchSource]:
    return REGISTRY.rejected_sources()


def rejected_claim_ids() -> list[str]:
    return REGISTRY.rejected_claim_ids()


__all__ = [
    "LINKS",
    "REGISTRY",
    "REGISTRY_VERSION",
    "SOURCES",
    "ResearchRegistry",
    "all_links",
    "all_sources",
    "claim_by_id",
    "claim_counts",
    "references_for_theme",
    "rejected_claim_ids",
    "rejected_sources",
    "source_by_id",
    "source_counts",
    "unverified_references_for_theme",
    "validate_registry",
    "verified_principle_ids",
    "verified_references_for_theme",
]
