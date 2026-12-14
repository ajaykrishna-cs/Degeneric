"""Tests for the Phase 10 improvement contracts and old action-plan data."""

import json
from datetime import UTC, datetime

import pytest
from degeneric_schemas import (
    ActionPlan,
    ActionTask,
    EngineInfo,
    ImprovementOpportunity,
    ImprovementPrompt,
    ImprovementPromptRequest,
    ImprovementReport,
    ImprovementSelection,
    ImprovementSource,
    ImprovementSummary,
    MeasurementBasis,
    PracticeBasis,
    ResearchBasis,
    StandardBasis,
    UnverifiedReference,
)
from pydantic import ValidationError

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def task_payload(**overrides):
    data = {
        "id": "task-accessibility-contrast",
        "title": "Raise text contrast to the WCAG AA level",
        "dimension": "accessibility",
        "priority": "high",
        "effort": "small",
        "priority_reason": "Measured severity high.",
        "why_it_matters": "Low contrast makes text unreadable for some people.",
        "evidence": [
            {
                "finding_id": "finding-1",
                "dimension": "accessibility",
                "title": "Text contrast is below the WCAG AA threshold",
                "observed": {"contrast_ratio": 4.1},
                "viewports": ["desktop"],
                "analysis_method": "deterministic",
            }
        ],
        "implementation_steps": ["Darken the text colour."],
        "expected_outcome": "The text reaches 4.5:1.",
        "acceptance_criteria": ["The measured pair reaches 4.5:1."],
    }
    data.update(overrides)
    return data


def action_plan(**overrides):
    task = ActionTask.model_validate(
        task_payload(theme="accessibility:contrast")
    )
    data = {
        "id": "plan-1",
        "input_type": "url",
        "tasks": [task],
        "summary": {
            "total": 1,
            "by_priority": {"high": 1},
            "by_effort": {"small": 1},
            "start_here": [task.id],
            "recommended_order": [task.id],
        },
        "engine": {"version": "0.9.0"},
        "generated_at": NOW,
    }
    data.update(overrides)
    return ActionPlan.model_validate(data)


def standard_reference(**overrides):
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


def research_reference(**overrides):
    data = {
        "source_id": "rello-2016",
        "claim_id": "rello-2016#font-size",
        "title": "Make It Big!",
        "authors": ["Rello", "Pielot", "Marcos"],
        "publisher": "CHI",
        "published": {"year": 2016, "precision": "year"},
        "url": "https://example.org/rello-2016",
        "source_type": "peer_reviewed",
        "study_design": "experiment",
        "evidence_strength": "moderate",
        "claim": "Larger text was associated with better reading performance.",
        "claim_kind": "associative",
        "locator": {"section": "Results"},
        "limitations": ["Short reading tasks."],
        "verification_state": "verified",
    }
    data.update(overrides)
    return data


def source(**overrides):
    data = {
        "input_type": "url",
        "job_id": "job-1",
        "label": "example.com",
    }
    data.update(overrides)
    return ImprovementSource.model_validate(data)


def opportunity(**overrides):
    data = {
        "task_id": "task-accessibility-contrast",
        "title": "Raise text contrast to the WCAG AA level",
        "dimension": "accessibility",
        "priority": "high",
        "why_it_matters": "Low contrast makes text unreadable for some people.",
        "evidence_bases": [
            MeasurementBasis(
                finding_ids=["finding-1"],
                summary="Measured contrast ratio 4.1:1.",
                viewports=["desktop"],
                analysis_method="deterministic",
            ),
            StandardBasis(reference=standard_reference()),
            ResearchBasis(reference=research_reference()),
            PracticeBasis(
                practice_type="design_principle",
                name="Accessible contrast",
                note="Keep the brand hue while raising the ratio.",
                principle_id="contrast",
            ),
        ],
        "expected_outcome": "The text reaches 4.5:1.",
        "acceptance_criteria": ["The measured pair reaches 4.5:1."],
    }
    data.update(overrides)
    return ImprovementOpportunity.model_validate(data)


def report(**overrides):
    unverified = UnverifiedReference(
        source_id="poster-1994",
        claim_id="poster-1994#contrast",
        title="Unchecked contrast note",
        citation="Poster (1994).",
        verification_state="partial",
        reason="The full text was not available.",
    )
    data = {
        "id": "report-1",
        "input_type": "url",
        "mode": "conservative",
        "source": source(),
        "summary": ImprovementSummary(
            headline="One measured accessibility issue.",
            task_count=1,
            opportunity_count=1,
            verified_reference_count=2,
            unverified_reference_count=1,
            default_selected_ids=["task-accessibility-contrast"],
        ),
        "opportunities": [opportunity()],
        "verified_references": [standard_reference(), research_reference()],
        "unverified_references": [unverified],
        "action_plan": action_plan(),
        "engine": EngineInfo(version="1.0.0"),
        "generated_at": NOW,
    }
    data.update(overrides)
    return ImprovementReport.model_validate(data)


def test_report_keeps_all_evidence_bases_separate() -> None:
    parsed = report()
    basis = parsed.opportunities[0].evidence_bases

    assert {item.kind for item in basis} == {
        "direct_measurement",
        "normative_standard",
        "research_finding",
        "established_practice",
    }
    assert parsed.verified_references[0].verification_state == "verified"


def test_opportunity_needs_a_direct_measurement() -> None:
    with pytest.raises(ValidationError, match="at least one direct measurement"):
        opportunity(
            evidence_bases=[
                PracticeBasis(
                    practice_type="design_principle",
                    name="Accessible contrast",
                    note="Raise the ratio.",
                )
            ]
        )


def test_research_basis_rejects_an_unverified_claim() -> None:
    with pytest.raises(ValidationError, match="verified claim"):
        ResearchBasis(reference=research_reference(verification_state="partial"))


def test_standard_basis_needs_a_standard_source() -> None:
    with pytest.raises(ValidationError, match="standard source"):
        StandardBasis(reference=research_reference())


def test_standard_basis_needs_a_criterion() -> None:
    with pytest.raises(ValidationError, match="criterion locator"):
        StandardBasis(reference=standard_reference(locator={"section": "Introduction"}))


def test_research_basis_needs_a_research_claim() -> None:
    with pytest.raises(ValidationError, match="causal or associative"):
        ResearchBasis(reference=research_reference(claim_kind="normative"))


def test_opportunity_must_name_a_plan_task() -> None:
    with pytest.raises(ValidationError, match="does not name a task"):
        report(opportunities=[opportunity(task_id="missing-task")])


def test_measurement_must_come_from_the_task_evidence() -> None:
    with pytest.raises(ValidationError, match="outside the task"):
        report(
            opportunities=[
                opportunity(
                    evidence_bases=[
                        MeasurementBasis(
                            finding_ids=["other-finding"],
                            summary="Measured contrast ratio 4.1:1.",
                            analysis_method="deterministic",
                        )
                    ]
                )
            ]
        )


def test_verified_references_reject_partial_claims() -> None:
    with pytest.raises(ValidationError, match="only hold verified"):
        report(
            verified_references=[research_reference(verification_state="partial")],
            summary=ImprovementSummary(
                headline="One measured accessibility issue.",
                task_count=1,
                opportunity_count=1,
                verified_reference_count=1,
                unverified_reference_count=1,
                default_selected_ids=["task-accessibility-contrast"],
            ),
        )


def test_summary_counts_match_the_report() -> None:
    with pytest.raises(ValidationError, match="task_count"):
        report(
            summary=ImprovementSummary(
                headline="One measured accessibility issue.",
                task_count=2,
                opportunity_count=1,
                verified_reference_count=2,
                unverified_reference_count=1,
                default_selected_ids=["task-accessibility-contrast"],
            )
        )


def selection(**overrides):
    data = {
        "mode": "conservative",
        "selected_task_ids": ["task-accessibility-contrast"],
        "conservative_default_ids": ["task-accessibility-contrast"],
        "ambitious_default_ids": ["task-accessibility-contrast"],
        "available_task_ids": ["task-accessibility-contrast"],
        "selected_task_count": 1,
        "total_task_count": 1,
    }
    data.update(overrides)
    return ImprovementSelection.model_validate(data)


def test_report_accepts_a_valid_selection_and_old_reports_still_validate() -> None:
    assert report().selection is None
    parsed = report(selection=selection())
    assert parsed.selection is not None
    assert parsed.selection.available_task_ids == ["task-accessibility-contrast"]
    assert parsed.selection.selected_task_ids == ["task-accessibility-contrast"]


def test_selection_must_match_the_current_mode_default() -> None:
    with pytest.raises(ValidationError, match="default selection for the mode"):
        selection(
            mode="ambitious",
            selected_task_ids=["task-accessibility-contrast"],
            ambitious_default_ids=[],
        )


def test_selection_ids_must_be_available_and_counts_must_match() -> None:
    with pytest.raises(ValidationError, match="must be in available_task_ids"):
        selection(selected_task_ids=["missing-task"])
    with pytest.raises(ValidationError, match="selected_task_count"):
        selection(selected_task_count=2)


def test_report_selection_must_match_the_plan_order() -> None:
    with pytest.raises(ValidationError, match="recommended order"):
        report(
            selection=selection(
                available_task_ids=["other", "task-accessibility-contrast"],
                total_task_count=2,
            )
        )


def test_prompt_selection_is_nonempty_unique_and_limited() -> None:
    with pytest.raises(ValidationError):
        ImprovementPromptRequest(
            source=source(), action_plan=action_plan(), selected_task_ids=[]
        )
    with pytest.raises(ValidationError):
        ImprovementPromptRequest(
            source=source(),
            action_plan=action_plan(),
            selected_task_ids=["task-1", "task-1"],
        )
    with pytest.raises(ValidationError):
        ImprovementPromptRequest(
            source=source(),
            action_plan=action_plan(),
            selected_task_ids=[f"task-{index}" for index in range(13)],
        )


def test_prompt_request_needs_a_known_task_in_a_matching_plan() -> None:
    with pytest.raises(ValidationError, match="must name tasks in the plan"):
        ImprovementPromptRequest(
            source=source(),
            action_plan=action_plan(),
            selected_task_ids=["missing-task"],
        )
    with pytest.raises(ValidationError, match="must match the action plan input_type"):
        ImprovementPromptRequest(
            source=source(input_type="project", job_id="proj-1"),
            action_plan=action_plan(),
            selected_task_ids=["task-accessibility-contrast"],
        )
    parsed = ImprovementPromptRequest(
        source=source(),
        action_plan=action_plan(),
        selected_task_ids=["task-accessibility-contrast"],
    )
    assert parsed.mode == "conservative"


def test_source_job_rules_match_the_input_type() -> None:
    with pytest.raises(ValidationError, match="2 to 5"):
        source(input_type="multi_page", job_id=None, job_ids=["job-1"])
    with pytest.raises(ValidationError, match="unique"):
        source(
            input_type="multi_page",
            job_id=None,
            job_ids=["job-1", "job-1"],
        )
    with pytest.raises(ValidationError, match="needs a job_id"):
        source(input_type="url", job_id=None)
    with pytest.raises(ValidationError, match="does not use job_ids"):
        source(input_type="url", job_ids=["job-1"])
    with pytest.raises(ValidationError, match="uses job_ids"):
        source(input_type="multi_page", job_id="job-1", job_ids=["job-1", "job-2"])


def prompt(**overrides):
    data = {
        "id": "prompt-1",
        "mode": "conservative",
        "source": source(),
        "selected_task_ids": ["task-accessibility-contrast"],
        "included_tasks": [
            {
                "task_id": "task-accessibility-contrast",
                "title": "Raise text contrast to the WCAG AA level",
                "priority": "high",
            }
        ],
        "fingerprint": "a" * 16,
        "markdown": "Brief.",
        "sections": {
            "context": "Context.",
            "improvements": "Improvements.",
            "coordination": "Coordination.",
            "constraints": "Constraints.",
            "verification": "Verification.",
        },
        "verified_references": [standard_reference()],
        "engine": EngineInfo(version="1.0.0"),
        "generated_at": NOW,
    }
    data.update(overrides)
    return ImprovementPrompt.model_validate(data)


def test_prompt_includes_every_selected_task() -> None:
    parsed = prompt()
    assert parsed.included_tasks[0].task_id in parsed.selected_task_ids


def test_prompt_rejects_a_missing_selected_task() -> None:
    with pytest.raises(ValidationError, match="every selected task"):
        prompt(
            included_tasks=[
                {
                    "task_id": "task-other",
                    "title": "Other task",
                    "priority": "high",
                }
            ]
        )


def test_prompt_rejects_a_duplicate_selection() -> None:
    with pytest.raises(ValidationError, match="unique"):
        prompt(selected_task_ids=["task-1", "task-1"])


def test_prompt_rejects_unverified_references() -> None:
    with pytest.raises(ValidationError, match="only cite verified"):
        prompt(verified_references=[research_reference(verification_state="partial")])


def test_prompt_computes_character_count_from_the_markdown() -> None:
    parsed = prompt()
    assert parsed.character_count == len(parsed.markdown)


def test_prompt_rejects_a_character_count_that_does_not_match() -> None:
    with pytest.raises(ValidationError, match="character_count must match"):
        prompt(character_count=1)


def test_action_task_theme_is_optional_and_old_json_still_validates() -> None:
    old_task = ActionTask.model_validate(task_payload())
    assert old_task.theme is None

    old_plan_payload = {
        "id": "plan-1",
        "input_type": "url",
        "tasks": [task_payload()],
        "summary": {
            "total": 1,
            "by_priority": {"high": 1},
            "by_effort": {"small": 1},
            "start_here": ["task-accessibility-contrast"],
            "recommended_order": ["task-accessibility-contrast"],
        },
        "engine": {"version": "0.9.0"},
        "generated_at": NOW,
    }
    plan = ActionPlan.model_validate(old_plan_payload)
    restored = ActionPlan.model_validate_json(plan.model_dump_json())

    assert plan.tasks[0].theme is None
    assert restored.tasks[0].theme is None
    assert "theme" not in json.loads(plan.model_dump_json())["tasks"][0]


def test_action_task_theme_can_be_present() -> None:
    task = ActionTask.model_validate(
        task_payload(theme="accessibility:contrast")
    )
    assert task.theme == "accessibility:contrast"
    assert task.model_dump()["theme"] == "accessibility:contrast"
