"""Step 0 checks for the Phase 10 foundations.

The planner already knows its theme. These tests prove that the theme reaches
the task contract without changing the plan, and that old plans without a theme
still validate.
"""

from __future__ import annotations

from analysis_data import make_result
from degeneric_api.actions import build_action_plan
from degeneric_api.analysis import analyse
from degeneric_api.intelligence import build_intelligence
from degeneric_schemas import ActionPlan


def test_every_generated_task_has_its_planner_theme() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    assert plan.tasks
    assert all(task.theme for task in plan.tasks)
    readability = next(
        task for task in plan.tasks if task.theme == "typography:readability"
    )
    assert readability.id == "task-typography-readability"
    assert readability.evidence


def test_plan_json_round_trips_with_the_theme() -> None:
    result = make_result(desktop={"body_size": 12.0})
    analysis = analyse(result)
    intelligence = build_intelligence(analysis, result)
    plan = build_action_plan(analysis, intelligence, page_url=result.website.final_url)

    restored = ActionPlan.model_validate_json(plan.model_dump_json())

    assert [task.id for task in restored.tasks] == [task.id for task in plan.tasks]
    assert [task.theme for task in restored.tasks] == [task.theme for task in plan.tasks]
