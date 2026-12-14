"""Tests for the Phase 9 action plan.

Every test starts from a controlled analysis. The assertions check that a task
is traceable, ordered for a reason, honest about its input and valid against
the shared contract.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from analysis_data import make_result
from degeneric_api.actions import (
    build_action_plan,
    build_multi_page_action_plan,
    plan_to_markdown,
)
from degeneric_api.analysis import analyse
from degeneric_api.analysis.multi_page import compare_pages
from degeneric_api.intelligence import build_intelligence
from degeneric_schemas import (
    ActionEvidence,
    ActionPlan,
    ActionPlanSummary,
    ActionTask,
    EngineInfo,
)

PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _analysis_and_intelligence(result):
    analysis = analyse(result)
    return analysis, build_intelligence(analysis, result)


def _problem_result():
    return make_result(
        desktop={
            "body_size": 12.0,
            "body_line_height": 14.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
            "alt_texts": [None, "Logo"],
        },
        mobile={"horizontal_overflow": True, "document_height": 6000},
    )


def _task_for(plan: ActionPlan, theme: str) -> ActionTask:
    task_id = f"task-{theme.replace(':', '-').replace('_', '-')}"
    return next(task for task in plan.tasks if task.id == task_id)


def test_plan_builds_traceable_tasks() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(
        analysis, intelligence, page_url=result.website.final_url
    )

    assert plan.tasks
    assert plan.summary.total == len(plan.tasks)
    assert sorted(plan.summary.recommended_order) == sorted(task.id for task in plan.tasks)
    assert plan.summary.start_here == plan.summary.recommended_order[:3]
    known = {finding.id for finding in analysis.findings}
    for task in plan.tasks:
        assert task.evidence
        assert task.implementation_steps
        assert task.acceptance_criteria
        assert task.recommendation_ids
        assert {item.finding_id for item in task.evidence} <= known
        assert task.priority in {"high", "medium", "low"}
        assert task.effort in {"small", "medium", "large"}


def test_high_priority_work_comes_before_low_priority_work() -> None:
    result = make_result(
        desktop={
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
            "spacing": [(float(v), 3) for v in (8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56)],
        }
    )
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    ranks = [PRIORITY_RANK[task.priority] for task in plan.tasks]
    assert ranks == sorted(ranks)
    assert plan.tasks[0].priority == "high"
    assert any(task.priority == "low" for task in plan.tasks)


def test_effort_comes_from_the_recommendation() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)
    by_recommendation = {
        recommendation.id: recommendation.effort
        for recommendation in intelligence.recommendations
    }
    for task in plan.tasks:
        for recommendation_id in task.recommendation_ids:
            assert task.effort == by_recommendation[recommendation_id]


def test_related_findings_share_one_task() -> None:
    result = make_result(desktop={"body_size": 12.0, "body_line_height": 14.0})
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    readability_findings = [
        finding
        for finding in analysis.findings
        if finding.title in {"Body text is small", "Body text line height is tight"}
    ]
    assert len(readability_findings) == 2
    task = _task_for(plan, "typography:readability")
    assert {item.finding_id for item in task.evidence} == {
        finding.id for finding in readability_findings
    }
    assert len(task.evidence) == 2


def test_a_plan_has_no_duplicate_task() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    assert len({task.id for task in plan.tasks}) == len(plan.tasks)


def test_unknown_recommendation_is_omitted_with_a_note() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis, intelligence = _analysis_and_intelligence(result)
    fake = intelligence.recommendations[0].model_copy(
        update={"id": "rec-missing", "title": "Missing evidence", "finding_ids": ["missing-id"]}
    )
    patched = intelligence.model_copy(
        update={"recommendations": [*intelligence.recommendations, fake]}
    )

    plan = build_action_plan(analysis, patched, page_url=result.website.final_url)

    assert all("rec-missing" not in task.recommendation_ids for task in plan.tasks)
    assert any("omitted" in note for note in plan.limitations)


def test_dependency_is_kept_and_ordered_first() -> None:
    colours = [
        (f"#1a1a{index:02x}", "text", 2)
        for index in range(20)
    ]
    result = make_result(
        desktop={
            "palette": colours,
            "accent_colors": [(f"#ff00{index:02x}", 3) for index in range(6)],
        }
    )
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    palette = _task_for(plan, "colour:palette")
    accent = _task_for(plan, "visual_identity:accent-system")
    assert palette.id in accent.dependencies
    order = plan.summary.recommended_order
    assert order.index(palette.id) < order.index(accent.id)


def test_circular_dependency_is_rejected() -> None:
    evidence = ActionEvidence(
        finding_id="finding-1",
        dimension="typography",
        title="Measured finding",
        analysis_method="deterministic",
    )

    def task(task_id: str, dependency: str) -> ActionTask:
        return ActionTask(
            id=task_id,
            title=f"Task {task_id}",
            dimension="typography",
            priority="medium",
            effort="small",
            priority_reason="Measured severity medium.",
            why_it_matters="The measured pattern affects reading.",
            evidence=[evidence],
            implementation_steps=["Change the measured text style."],
            expected_outcome="The text style is consistent.",
            acceptance_criteria=["The measured text style is consistent."],
            dependencies=[dependency],
        )

    with pytest.raises(ValueError, match="circular"):
        ActionPlan(
            id="cycle",
            tasks=[task("task-a", "task-b"), task("task-b", "task-a")],
            summary=ActionPlanSummary(
                total=2,
                by_priority={"high": 0, "medium": 2, "low": 0},
                by_effort={"small": 2, "medium": 0, "large": 0},
                start_here=["task-a"],
                recommended_order=["task-a", "task-b"],
            ),
            engine=EngineInfo(name="test", version="1"),
            generated_at=datetime.now(UTC),
        )


def test_empty_findings_return_a_valid_empty_plan() -> None:
    result = make_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    assert analysis.findings == []
    assert plan.tasks == []
    assert plan.summary.total == 0
    assert plan.summary.recommended_order == []
    assert any("No measured finding" in note for note in plan.limitations)
    ActionPlan.model_validate_json(plan.model_dump_json())


def test_low_confidence_is_not_presented_as_high_priority() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result)
    weak = analysis.findings[0].model_copy(update={"confidence": 0.3, "severity": "high"})
    weak_analysis = analysis.model_copy(update={"findings": [weak]})

    plan = build_action_plan(weak_analysis, None, page_url=result.website.final_url)

    task = plan.tasks[0]
    assert task.priority == "medium"
    assert "confidence is low" in task.priority_reason
    assert any("30% confidence" in note for note in task.limitations)


def test_screenshot_plan_does_not_claim_source_access() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result).model_copy(update={"input_type": "screenshot"})

    plan = build_action_plan(analysis, None, input_type="screenshot")

    assert plan.input_type == "screenshot"
    for task in plan.tasks:
        steps = " ".join(task.implementation_steps)
        limitations = " ".join(task.limitations)
        assert "No selector" in steps
        assert "No markup" in limitations
        assert "inspected source files" not in steps
        assert task.affected_pages == []


def test_project_plan_lists_inspected_files_but_not_a_mapping() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result).model_copy(
        update={"input_type": "project", "project_pages": ["index.html", "styles.css"]}
    )

    plan = build_action_plan(analysis, None, input_type="project")

    task = plan.tasks[0]
    assert task.affected_pages == ["index.html", "styles.css"]
    assert any("does not know which file" in step for step in task.implementation_steps)
    assert any("static source" in note.lower() for note in task.limitations)


def test_multi_page_plan_groups_shared_work_once() -> None:
    first = make_result(desktop={"body_size": 12.0}, final_url="https://example.com/")
    second = make_result(desktop={"body_size": 12.0}, final_url="https://example.com/about")
    first_analysis, first_intelligence = _analysis_and_intelligence(first)
    second_analysis, second_intelligence = _analysis_and_intelligence(second)

    plan = build_multi_page_action_plan(
        [
            (first.website.final_url, first_analysis, first_intelligence),
            (second.website.final_url, second_analysis, second_intelligence),
        ]
    )

    readability = [
        task for task in plan.tasks if "typography-readability" in task.id
    ]
    assert len(readability) == 1
    assert readability[0].affected_pages == [
        "https://example.com/",
        "https://example.com/about",
    ]
    assert len(readability[0].evidence) == 2


def test_multi_page_comparison_finding_becomes_one_task() -> None:
    first = make_result(
        desktop={"heading_sizes": {1: 48.0, 2: 32.0, 3: 24.0}},
        final_url="https://example.com/",
    )
    second = make_result(
        desktop={"heading_sizes": {1: 36.0, 2: 32.0, 3: 24.0}},
        final_url="https://example.com/about",
    )
    first_analysis, first_intelligence = _analysis_and_intelligence(first)
    second_analysis, second_intelligence = _analysis_and_intelligence(second)
    comparison = compare_pages(
        [first, second],
        [first_analysis, second_analysis],
        [first_intelligence, second_intelligence],
    )
    assert any("heading styles differ" in finding.title.lower() for finding in comparison.findings)

    plan = build_multi_page_action_plan(
        [
            (first.website.final_url, first_analysis, first_intelligence),
            (second.website.final_url, second_analysis, second_intelligence),
        ],
        comparison,
    )

    task = _task_for(plan, "multi:typography")
    assert task.evidence
    assert set(task.affected_pages) == {
        "https://example.com/",
        "https://example.com/about",
    }


def test_markdown_export_contains_tasks_and_checks() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    markdown = plan_to_markdown(plan)

    assert markdown.startswith("# Degeneric action plan")
    assert "## Start here" in markdown
    assert "## Full plan" in markdown
    assert "**Acceptance criteria**" in markdown
    assert "- [ ]" in markdown
    assert plan.tasks[0].title in markdown
    assert "does not estimate time, cost, conversion or business impact" in markdown


def test_plan_json_round_trips() -> None:
    result = _problem_result()
    analysis, intelligence = _analysis_and_intelligence(result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    restored = ActionPlan.model_validate_json(plan.model_dump_json())

    assert restored.id == plan.id
    assert restored.summary.total == plan.summary.total
    assert [task.id for task in restored.tasks] == [task.id for task in plan.tasks]
