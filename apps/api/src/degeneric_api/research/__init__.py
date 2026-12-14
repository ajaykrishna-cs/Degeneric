"""Phase 10 Research Evidence Registry."""

from degeneric_api.research.registry import (
    LINKS,
    REGISTRY,
    REGISTRY_VERSION,
    SOURCES,
    ResearchRegistry,
    validate_registry,
)
from degeneric_api.research.service import (
    all_links,
    all_sources,
    claim_by_id,
    claim_counts,
    references_for_theme,
    rejected_claim_ids,
    rejected_sources,
    source_by_id,
    source_counts,
    unverified_references_for_theme,
    verified_principle_ids,
    verified_references_for_theme,
)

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
