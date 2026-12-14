"""Tests for the Phase 10 research contracts."""

from datetime import UTC, datetime

import pytest
from degeneric_schemas import (
    PublicationInfo,
    ResearchClaim,
    ResearchReference,
    ResearchSource,
    UnverifiedReference,
    Verification,
)
from pydantic import ValidationError

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def claim(**overrides):
    data = {
        "id": "rello-2016#font-size",
        "text": "Larger text was associated with better reading performance.",
        "claim_kind": "associative",
        "locator": {"section": "Results"},
        "verification": {
            "state": "verified",
            "reviewed_by": "reviewer",
            "reviewed_at": NOW,
        },
    }
    data.update(overrides)
    return data


def source(**overrides):
    data = {
        "id": "rello-2016",
        "title": "Make It Big!",
        "authors": ["Rello", "Pielot", "Marcos"],
        "publisher": "CHI",
        "published": {"year": 2016, "precision": "year"},
        "url": "https://example.org/rello-2016",
        "source_type": "peer_reviewed",
        "study_design": "experiment",
        "claims": [claim()],
        "principles": ["readability-size"],
        "methodology": {"design": "controlled reading task", "sample": "adults"},
        "context": {"device": "desktop", "domain": "online reading"},
        "limitations": ["Short reading tasks."],
        "evidence_strength": "moderate",
        "verification": {
            "state": "verified",
            "reviewed_by": "reviewer",
            "reviewed_at": NOW,
        },
        "version": "1",
    }
    data.update(overrides)
    return data


def reference(**overrides):
    data = {
        "source_id": "wcag22-contrast",
        "claim_id": "wcag22-contrast#normal-text",
        "title": "Web Content Accessibility Guidelines 2.2",
        "authors": ["W3C"],
        "publisher": "W3C",
        "published": {"year": 2023, "precision": "year"},
        "url": "https://www.w3.org/TR/WCAG22/",
        "source_type": "standard",
        "study_design": "standard",
        "evidence_strength": "strong",
        "claim": "Normal text needs a contrast ratio of at least 4.5:1.",
        "claim_kind": "normative",
        "locator": {"criterion": "1.4.3 Contrast (Minimum)"},
        "limitations": ["One inferred background is used."],
        "verification_state": "verified",
    }
    data.update(overrides)
    return data


def test_verified_source_and_claim_are_accepted() -> None:
    parsed = ResearchSource.model_validate(source())

    assert parsed.verification.state == "verified"
    assert parsed.claims[0].locator.present
    assert parsed.url.startswith("https://")


def test_verified_claim_needs_a_locator() -> None:
    with pytest.raises(ValidationError, match="verified claim needs"):
        ResearchClaim.model_validate(claim(locator={}))


def test_verified_item_needs_reviewer_and_date() -> None:
    with pytest.raises(ValidationError, match="reviewed_by and reviewed_at"):
        Verification(state="verified")
    with pytest.raises(ValidationError, match="reviewed_by and reviewed_at"):
        Verification(state="verified", reviewed_by="reviewer")


def test_partial_item_records_a_reason() -> None:
    with pytest.raises(ValidationError, match="needs notes"):
        Verification(state="partial")
    parsed = Verification(state="partial", notes="Metadata checked only.")
    assert parsed.state == "partial"


def test_source_needs_a_url_doi_or_citation() -> None:
    with pytest.raises(ValidationError, match="url, a doi or a citation"):
        ResearchSource.model_validate(
            source(url=None, doi=None, citation=None)
        )


def test_claim_ids_are_unique_inside_a_source() -> None:
    with pytest.raises(ValidationError, match="claim ids must be unique"):
        ResearchSource.model_validate(source(claims=[claim(), claim()]))


def test_verified_source_needs_at_least_one_verified_claim() -> None:
    partial_claim = claim(
        verification={"state": "partial", "notes": "Not checked against the paper."}
    )
    with pytest.raises(ValidationError, match="at least one verified claim"):
        ResearchSource.model_validate(source(claims=[partial_claim]))


def test_publication_precision_is_honest() -> None:
    with pytest.raises(ValidationError, match="year is required"):
        PublicationInfo(precision="year")
    with pytest.raises(ValidationError, match="full_date is required"):
        PublicationInfo(precision="full_date")
    parsed = PublicationInfo(precision="unknown")
    assert parsed.year is None
    assert parsed.full_date is None


def test_verified_reference_needs_a_locator() -> None:
    with pytest.raises(ValidationError, match="verified reference needs"):
        ResearchReference.model_validate(reference(locator={}))


def test_unverified_reference_needs_a_reason() -> None:
    with pytest.raises(ValidationError):
        UnverifiedReference(
            source_id="rello-2016",
            claim_id="rello-2016#font-size",
            title="Make It Big!",
            citation="Rello et al. (2016).",
            verification_state="partial",
            reason="",
        )
