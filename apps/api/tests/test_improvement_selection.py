"""Tests for the Phase 10 improvement modes and task selection.

Selection changes only which tasks are included by default. It never changes
the action plan, its order or the evidence behind a task.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from analysis_data import make_result
from degeneric_api.actions import build_action_plan
from degeneric_api.analysis import analyse
from degeneric_api.improvement import (
    ReportInput,
    build_improvement_report,
    build_selection,
    clear_selected_tasks,
    default_candidates,
    default_ids_for_mode,
    default_task_ids,
    normalize_selected_ids,
    select_all_tasks,
    toggle_selected_task,
    validate_selected_ids,
)
from degeneric_api.intelligence import build_intelligence
from degeneric_schemas import (
    ActionEvidence,
    ActionPlan,
    ActionPlanSummary,
    ActionTask,
    EngineInfo,
    ImprovementPromptRequest,
    ImprovementSource,
)
from pydantic import ValidationError

NOW = datetime(2026, 12, 13, tzinfo=UTC)


def _task(
    task_id: str,
    *,
    priority: str = "medium",
    theme: str | None = None,
    index: int = 0,
) -> ActionTask:
    chosen_theme = theme or f"typography:theme-{index}"
    dimension = chosen_theme.split(":", 1)[0]
    return ActionTask(
        id=task_id,
        title=f"Task {task_id}",
        dimension=dimension,
        theme=chosen_theme,
        priority=priority,
        effort="small",
        priority_reason=f"Measured severity {priority}.",
        why_it_matters="The measured pattern affects the page.",
        evidence=[
            ActionEvidence(
                finding_id=f"finding-{task_id}",
                dimension=dimension,
                title="Measured finding",
                analysis_method="deterministic",
            )
        ],
        implementation_steps=["Change the measured pattern."],
        expected_outcome="The measured pattern is improved.",
        acceptance_criteria=["The measured pattern is improved."],
    )


def _plan(
    tasks: list[ActionTask], *, start_here: list[str] | None = None
) -> ActionPlan:
    ids = [task.id for task in tasks]
    return ActionPlan(
        id="selection-plan",
        input_type="url",
        tasks=tasks,
        summary=ActionPlanSummary(
            total=len(tasks),
            by_priority={
                priority: sum(1 for task in tasks if task.priority == priority)
                for priority in ("high", "medium", "low")
            },
            by_effort={
                effort: sum(1 for task in tasks if task.effort == effort)
                for effort in ("small", "medium", "large")
            },
            start_here=ids[:3] if start_here is None else start_here,
            recommended_order=ids,
        ),
        engine=EngineInfo(name="test", version="1"),
        generated_at=NOW,
    )


def _source() -> ImprovementSource:
    return ImprovementSource(
        input_type="url", job_id="job-1", label="https://example.com/"
    )


def test_conservative_defaults_select_high_priority_and_start_here() -> None:
    tasks = [
        _task("task-high", priority="high"),
        _task("task-start", priority="low"),
        _task("task-medium", priority="medium"),
        _task("task-low", priority="low"),
    ]
    plan = _plan(tasks, start_here=["task-start"])

    assert default_task_ids(plan, "conservative") == ["task-high", "task-start"]


def test_ambitious_defaults_select_high_and_medium_tasks() -> None:
    tasks = [
        _task("task-high", priority="high"),
        _task("task-medium", priority="medium"),
        _task("task-low", priority="low"),
    ]
    plan = _plan(tasks)

    assert default_task_ids(plan, "ambitious") == ["task-high", "task-medium"]


def test_start_here_is_selected_even_without_high_priority() -> None:
    tasks = [
        _task("task-start", priority="medium"),
        _task("task-other", priority="low"),
    ]
    plan = _plan(tasks, start_here=["task-start"])

    assert default_task_ids(plan, "conservative") == ["task-start"]


def test_manual_selection_and_deselection_keep_plan_order() -> None:
    tasks = [
        _task("task-a"),
        _task("task-b"),
        _task("task-c"),
    ]
    plan = _plan(tasks)

    selected = toggle_selected_task(plan, [], "task-c")
    selected = toggle_selected_task(plan, selected, "task-a")
    assert selected == ["task-a", "task-c"]

    selected = toggle_selected_task(plan, selected, "task-c")
    assert selected == ["task-a"]


def test_switching_modes_uses_each_default_without_changing_the_plan() -> None:
    tasks = [
        _task("task-high", priority="high"),
        _task("task-medium", priority="medium"),
        _task("task-low", priority="low"),
    ]
    plan = _plan(tasks, start_here=["task-low"])
    before = plan.model_dump()

    selection = build_selection(plan)
    assert default_ids_for_mode(selection, "conservative") == [
        "task-high",
        "task-low",
    ]
    assert default_ids_for_mode(selection, "ambitious") == [
        "task-high",
        "task-medium",
    ]
    assert plan.model_dump() == before


def test_more_than_five_opportunities_remain_available() -> None:
    themes = [
        "typography:hierarchy",
        "typography:readability",
        "typography:system",
        "layout:spacing",
        "layout:width",
        "colour:palette",
        "components:consistency",
    ]
    tasks = [
        _task(f"task-{index}", theme=theme, index=index)
        for index, theme in enumerate(themes)
    ]
    plan = _plan(tasks)
    source = _source()

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 5
    assert report.selection is not None
    assert report.selection.available_task_ids == [task.id for task in tasks]
    assert report.selection.ambitious_default_ids == [task.id for task in tasks]
    assert report.selection.conservative_default_ids == ["task-0", "task-1", "task-2"]


def test_tasks_beyond_the_first_eight_in_a_group_are_selectable() -> None:
    tasks = [
        _task(f"task-{index}", theme="typography:readability", index=index).model_copy(
            update={"title": "Raise body text to the recommended minimum"}
        )
        for index in range(10)
    ]
    plan = _plan(tasks)
    source = _source()

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )

    assert len(report.opportunities) == 1
    assert report.opportunities[0].task_ids == [task.id for task in tasks]
    assert select_all_tasks(plan) == [task.id for task in tasks]

    selected = toggle_selected_task(plan, [], "task-9")
    assert selected == ["task-9"]


def test_select_all_and_clear_selection() -> None:
    tasks = [
        _task("task-a"),
        _task("task-b"),
        _task("task-c"),
    ]
    plan = _plan(tasks)

    assert select_all_tasks(plan) == ["task-a", "task-b", "task-c"]
    assert clear_selected_tasks() == []


def test_invalid_task_ids_are_rejected() -> None:
    plan = _plan([_task("task-a")])

    with pytest.raises(ValueError, match="not in the plan"):
        toggle_selected_task(plan, [], "missing-task")
    with pytest.raises(ValueError, match="name tasks in the plan"):
        normalize_selected_ids(plan, ["missing-task"])


def test_duplicate_task_ids_are_rejected() -> None:
    plan = _plan([_task("task-a")])

    with pytest.raises(ValueError, match="unique"):
        normalize_selected_ids(plan, ["task-a", "task-a"])


def test_twelve_task_maximum_is_enforced_with_a_clear_error() -> None:
    tasks = [_task(f"task-{index}", index=index) for index in range(13)]
    plan = _plan(tasks)
    ids = [task.id for task in tasks]

    with pytest.raises(ValueError, match="at most 12 tasks"):
        validate_selected_ids(plan, ids)

    with pytest.raises(ValidationError, match="limited to 12"):
        ImprovementPromptRequest(
            source=_source(), action_plan=plan, selected_task_ids=ids
        )


def test_empty_action_plan_has_an_empty_selection() -> None:
    plan = _plan([])
    selection = build_selection(plan)

    assert selection.available_task_ids == []
    assert selection.conservative_default_ids == []
    assert selection.ambitious_default_ids == []
    assert selection.selected_task_ids == []
    assert selection.selected_task_count == 0
    assert selection.total_task_count == 0


def test_both_mode_defaults_are_deterministic() -> None:
    tasks = [
        _task("task-high", priority="high"),
        _task("task-medium", priority="medium"),
        _task("task-low", priority="low"),
    ]
    plan = _plan(tasks, start_here=["task-low"])

    assert default_candidates(plan, "conservative") == ["task-high", "task-low"]
    assert default_candidates(plan, "ambitious") == [
        "task-high",
        "task-medium",
    ]
    assert default_task_ids(plan, "conservative") == ["task-high", "task-low"]
    assert default_task_ids(plan, "conservative") == default_task_ids(
        plan, "conservative"
    )


def test_mode_switch_leaves_findings_measurements_and_priorities_unchanged() -> None:
    tasks = [
        _task("task-high", priority="high"),
        _task("task-medium", priority="medium"),
        _task("task-low", priority="low"),
    ]
    plan = _plan(tasks)
    source = _source()

    report = build_improvement_report(
        ReportInput(source=source, action_plan=plan), generated_at=NOW
    )
    before_plan = report.action_plan.model_dump()
    before_opportunities = [item.model_dump() for item in report.opportunities]
    before_summary = report.summary.model_dump()

    assert report.selection is not None
    conservative_ids = default_ids_for_mode(report.selection, "conservative")
    ambitious_ids = default_ids_for_mode(report.selection, "ambitious")

    assert conservative_ids != ambitious_ids
    assert report.action_plan.model_dump() == before_plan
    assert [item.model_dump() for item in report.opportunities] == before_opportunities
    assert report.summary.model_dump() == before_summary
    assert report.action_plan.summary.by_priority == {"high": 1, "medium": 1, "low": 1}
    assert report.action_plan.summary.recommended_order == [
        "task-high",
        "task-medium",
        "task-low",
    ]


def test_mode_selection_leaves_analysis_findings_and_confidence_unchanged() -> None:
    result = make_result(
        desktop={
            "body_size": 12.0,
            "text_colors": [("#999999", 10)],
            "background_colors": [("#ffffff", 80)],
        }
    )
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)
    source = ImprovementSource(
        input_type="url", job_id="job-1", label=result.website.final_url
    )

    before_analysis = analysis.model_dump()
    before_plan = plan.model_dump()

    report = build_improvement_report(
        ReportInput(
            source=source,
            action_plan=plan,
            analysis=analysis,
            intelligence=intelligence,
            result=result,
        ),
        generated_at=NOW,
    )
    assert report.selection is not None

    conservative = default_ids_for_mode(report.selection, "conservative")
    ambitious = default_ids_for_mode(report.selection, "ambitious")

    assert set(conservative) <= set(report.selection.available_task_ids)
    assert set(ambitious) <= set(report.selection.available_task_ids)
    assert analysis.model_dump() == before_analysis
    assert plan.model_dump() == before_plan
    for opportunity in report.opportunities:
        assert opportunity.priority in {"high", "medium", "low"}
        assert opportunity.evidence_bases
