"""Tests for the Phase 10 Research Evidence Registry.

The seed is small on purpose. These tests prove that verification is separated
by source and claim, and that only a verified claim can support advice.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from degeneric_api.intelligence.knowledge import PLAYBOOK, PRINCIPLES
from degeneric_api.research import (
    LINKS,
    REGISTRY,
    REGISTRY_VERSION,
    SOURCES,
    ResearchRegistry,
    claim_by_id,
    references_for_theme,
    source_by_id,
    source_counts,
    verified_principle_ids,
    verified_references_for_theme,
)
from degeneric_schemas import (
    ResearchClaim,
    ResearchLink,
    ResearchSource,
    Verification,
)

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def verification(state: str) -> Verification:
    if state == "verified":
        return Verification(
            state="verified",
            reviewed_by="test reviewer",
            reviewed_at=NOW,
        )
    return Verification(state=state, notes=f"State is {state}.")


def make_source(
    source_id: str = "test-source",
    *,
    source_state: str = "partial",
    claim_state: str = "partial",
) -> ResearchSource:
    claim = ResearchClaim(
        id=f"{source_id}#claim",
        text="A test claim about reading.",
        claim_kind="associative",
        locator={"section": "Results"} if claim_state == "verified" else {},
        verification=verification(claim_state),
    )
    return ResearchSource(
        id=source_id,
        title=f"Test source {source_id}",
        authors=["Test author"],
        publisher="Test publisher",
        published={"year": 2020, "precision": "year"},
        url="https://example.org/test",
        source_type="peer_reviewed",
        study_design="experiment",
        claims=[claim],
        principles=["readability-size"],
        limitations=["Test limitation."],
        evidence_strength="moderate",
        verification=verification(source_state),
        version="1",
    )


def make_link(
    source: ResearchSource,
    *,
    theme: str = "accessibility:contrast",
    claim_id: str | None = None,
) -> ResearchLink:
    return ResearchLink(
        theme=theme,
        source_id=source.id,
        claim_id=claim_id or f"{source.id}#claim",
        relevance="A test relevance note.",
    )


def test_registry_loads_with_a_small_verified_seed() -> None:
    assert REGISTRY_VERSION == "1"
    assert len(SOURCES) == 2
    assert source_counts()["verified"] == 2
    assert REGISTRY.source_counts()["partial"] == 0
    assert REGISTRY.claim_counts()["verified"] == 5


def test_seed_claims_have_locators_and_reviewers() -> None:
    for source in SOURCES:
        assert source.verification.state == "verified"
        assert source.verification.reviewed_by
        assert source.verification.reviewed_at is not None
        for claim in source.claims:
            assert claim.verification.state == "verified"
            assert claim.locator.present
            assert claim.verification.reviewed_by
            assert claim.verification.reviewed_at is not None


def test_line_spacing_claim_separates_objective_readability_from_comprehension() -> None:
    claim = claim_by_id("rello-2016#line-spacing")

    assert claim is not None
    text = claim.text.lower()
    assert "no significant effect" in text
    assert "fixation duration" in text
    assert "0.8" in text and "objective comprehension" in text
    assert "1.8" in text and "subjective comprehension" in text
    assert "less pronounced than font-size" in text
    assert "universally" not in text
    assert "impair readability" not in text
    assert claim.locator.section == "Abstract"


def test_font_size_claim_records_sample_and_limits() -> None:
    claim = claim_by_id("rello-2016#font-size")

    assert claim is not None
    assert "104 participants" in claim.text
    assert "Arial" in claim.text
    assert "Wikipedia" in claim.text
    assert "10 to 26 points" in claim.text
    assert "do not establish 18 points as a universal minimum" in claim.text
    assert any("17-inch" in note for note in claim.limitations)
    assert any("not a universal minimum" in note for note in claim.limitations)


def test_rello_source_identity_is_preserved() -> None:
    source = source_by_id("rello-2016")

    assert source is not None
    assert source.doi == "10.1145/2858036.2858204"
    assert source.url == "https://dl.acm.org/doi/10.1145/2858036.2858204"
    for claim_id in ("rello-2016#font-size", "rello-2016#line-spacing"):
        claim = claim_by_id(claim_id)
        assert claim is not None
        assert claim.locator.section == "Abstract"


def test_verification_metadata_does_not_claim_a_human_reviewer() -> None:
    for source in SOURCES:
        assert source.verification.reviewed_by is not None
        assert "not a human reviewer" in source.verification.reviewed_by
        assert "No human reviewer" in (source.verification.notes or "")
        for claim in source.claims:
            assert claim.verification.reviewed_by is not None
            assert "not a human reviewer" in claim.verification.reviewed_by
            assert "human review pending" in (claim.verification.notes or "").lower()


def test_seed_sources_reuse_existing_principles() -> None:
    for source in SOURCES:
        assert set(source.principles) <= set(PRINCIPLES)
    assert set(verified_principle_ids()) <= set(PRINCIPLES)


def test_existing_principles_are_not_all_marked_verified() -> None:
    verified = set(verified_principle_ids())
    assert verified == {"contrast", "readability-size", "reflow", "target-size"}
    assert verified < set(PRINCIPLES)
    assert len(verified) < len(PRINCIPLES)


def test_links_only_name_known_themes() -> None:
    for link in LINKS:
        assert link.theme in PLAYBOOK


def test_verified_references_only_contain_verified_claims() -> None:
    for link in LINKS:
        for reference in references_for_theme(link.theme):
            assert reference.verification_state == "verified"
            assert reference.locator.present
        for reference in verified_references_for_theme(link.theme):
            assert reference.verification_state == "verified"


def test_verified_reference_keeps_its_locator_and_limits() -> None:
    contrast = verified_references_for_theme("accessibility:contrast")
    readability = verified_references_for_theme("typography:readability")

    assert contrast[0].locator.criterion == "1.4.3 Contrast (Minimum)"
    assert contrast[0].source_type == "standard"
    assert contrast[0].claim_kind == "normative"
    assert any("one dominant background" in note for note in contrast[0].limitations)

    assert {reference.claim_id for reference in readability} == {
        "rello-2016#font-size",
        "rello-2016#line-spacing",
    }
    assert readability[0].locator.section == "Abstract"
    assert readability[0].methodology is not None
    assert readability[0].evidence_strength == "moderate"


def test_research_and_standards_are_not_collapsed() -> None:
    standard = verified_references_for_theme("accessibility:contrast")[0]
    research = verified_references_for_theme("typography:readability")[0]

    assert (standard.source_type, standard.study_design, standard.claim_kind) == (
        "standard",
        "standard",
        "normative",
    )
    assert (research.source_type, research.study_design, research.claim_kind) == (
        "peer_reviewed",
        "experiment",
        "causal",
    )


def test_source_and_claim_lookup_use_stable_ids() -> None:
    assert source_by_id("wcag22") is not None
    assert source_by_id("missing") is None
    assert claim_by_id("rello-2016#font-size") is not None
    assert claim_by_id("missing#claim") is None


def test_partial_and_rejected_claims_never_support_advice() -> None:
    partial = make_source("partial-source", source_state="partial", claim_state="partial")
    rejected = make_source(
        "rejected-source", source_state="rejected", claim_state="rejected"
    )
    registry = ResearchRegistry(
        sources=(partial, rejected),
        links=(make_link(partial), make_link(rejected)),
    )

    assert registry.verified_references_for_theme("accessibility:contrast") == []
    partial_references = registry.unverified_references_for_theme(
        "accessibility:contrast"
    )
    assert partial_references[0].verification_state == "partial"
    assert len(partial_references) == 1
    assert [source.id for source in registry.rejected_sources()] == ["rejected-source"]
    assert registry.rejected_claim_ids() == ["rejected-source#claim"]


def test_verified_claim_needs_a_verified_source() -> None:
    source = make_source(
        "partial-source", source_state="partial", claim_state="verified"
    )
    with pytest.raises(ValueError, match="verified but its source is not"):
        ResearchRegistry(sources=(source,), links=(make_link(source),))


def test_link_to_unknown_claim_is_rejected() -> None:
    source = make_source("source-1", source_state="verified", claim_state="verified")
    with pytest.raises(ValueError, match="unknown claim"):
        ResearchRegistry(
            sources=(source,),
            links=(make_link(source, claim_id="missing#claim"),),
        )


def test_link_to_unknown_theme_is_rejected() -> None:
    source = make_source("source-1", source_state="verified", claim_state="verified")
    with pytest.raises(ValueError, match="unknown theme"):
        ResearchRegistry(
            sources=(source,),
            links=(make_link(source, theme="unknown:theme"),),
        )


def test_claim_id_must_match_its_source() -> None:
    source = make_source("source-1", source_state="verified", claim_state="verified")
    broken_claim = source.claims[0].model_copy(update={"id": "other#claim"})
    broken_source = source.model_copy(update={"claims": [broken_claim]})

    with pytest.raises(ValueError, match="must start with"):
        ResearchRegistry(sources=(broken_source,), links=())


def test_duplicate_links_are_rejected() -> None:
    source = make_source("source-1", source_state="verified", claim_state="verified")
    link = make_link(source)
    with pytest.raises(ValueError, match="duplicate research link"):
        ResearchRegistry(sources=(source,), links=(link, link))


def test_duplicate_source_ids_are_rejected() -> None:
    source = make_source("source-1", source_state="verified", claim_state="verified")
    with pytest.raises(ValueError, match="duplicate research source id"):
        ResearchRegistry(sources=(source, source), links=())


def test_unverified_references_keep_the_real_reason() -> None:
    partial = make_source("partial-source", source_state="partial", claim_state="partial")
    registry = ResearchRegistry(sources=(partial,), links=(make_link(partial),))

    reference = registry.unverified_references_for_theme("accessibility:contrast")[0]

    assert reference.verification_state == "partial"
    assert reference.reason == "State is partial."
