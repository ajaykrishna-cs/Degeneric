"""Deterministic task selection for the Phase 10 improvement report.

Selection is a view over an existing action plan. It never edits the plan and
never changes a finding, measurement, confidence, severity, priority or order.

The report includes both mode defaults so the interface can switch modes
without another request. A caller's manual choice is a separate concern: it is
carried by the prompt request, which validates the ids against the full plan.
"""

from __future__ import annotations

from degeneric_schemas import (
    ActionPlan,
    ImprovementMode,
    ImprovementSelection,
)

DEFAULT_SELECTION_LIMIT = 12


def available_task_ids(plan: ActionPlan) -> list[str]:
    """Every task id in the plan's recommended order."""
    return list(plan.summary.recommended_order)


def default_candidates(plan: ActionPlan, mode: ImprovementMode) -> list[str]:
    """Tasks the mode selects before the twelve-task limit is applied.

    Conservative keeps the site's existing direction: it selects high-priority
    tasks and the plan's existing Start Here recommendations. Ambitious also
    selects medium-priority tasks so more coordinated work can be included.
    """
    by_id = {task.id: task for task in plan.tasks}
    start_here = set(plan.summary.start_here)
    candidates: list[str] = []

    for task_id in plan.summary.recommended_order:
        task = by_id[task_id]
        if mode == "conservative":
            wanted = task.priority == "high" or task.id in start_here
        else:
            wanted = task.priority in {"high", "medium"}
        if wanted:
            candidates.append(task.id)

    return candidates


def default_task_ids(plan: ActionPlan, mode: ImprovementMode) -> list[str]:
    """The mode's automatic selection, limited to twelve tasks."""
    return default_candidates(plan, mode)[:DEFAULT_SELECTION_LIMIT]


def build_selection(
    plan: ActionPlan, *, mode: ImprovementMode = "conservative"
) -> ImprovementSelection:
    """Build the initial selection and both mode defaults for one report."""
    available = available_task_ids(plan)
    conservative = default_task_ids(plan, "conservative")
    ambitious = default_task_ids(plan, "ambitious")
    selected = conservative if mode == "conservative" else ambitious

    return ImprovementSelection(
        mode=mode,
        selected_task_ids=selected,
        conservative_default_ids=conservative,
        ambitious_default_ids=ambitious,
        available_task_ids=available,
        selected_task_count=len(selected),
        total_task_count=len(available),
    )


def default_ids_for_mode(
    selection: ImprovementSelection, mode: ImprovementMode
) -> list[str]:
    """The default ids for a mode, without changing the stored selection."""
    if mode == "conservative":
        return list(selection.conservative_default_ids)
    return list(selection.ambitious_default_ids)


def normalize_selected_ids(
    plan: ActionPlan, selected_ids: list[str]
) -> list[str]:
    """Validate manual ids and return them in the plan's recommended order."""
    available = available_task_ids(plan)
    known = set(available)

    if len(set(selected_ids)) != len(selected_ids):
        raise ValueError("selected task ids must be unique")

    unknown = [task_id for task_id in selected_ids if task_id not in known]
    if unknown:
        raise ValueError(
            f"selected task ids must name tasks in the plan: {unknown}"
        )

    chosen = set(selected_ids)
    return [task_id for task_id in available if task_id in chosen]


def validate_selected_ids(
    plan: ActionPlan,
    selected_ids: list[str],
    *,
    limit: int = DEFAULT_SELECTION_LIMIT,
) -> list[str]:
    """Validate a manual selection, including the prompt's task limit."""
    normalized = normalize_selected_ids(plan, selected_ids)
    if len(normalized) > limit:
        raise ValueError(
            f"at most {limit} tasks can be selected; {len(normalized)} were supplied"
        )
    return normalized


def toggle_selected_task(
    plan: ActionPlan, selected_ids: list[str], task_id: str
) -> list[str]:
    """Select or deselect one task. Unknown ids are rejected, not ignored."""
    available = available_task_ids(plan)
    if task_id not in set(available):
        raise ValueError(f"task '{task_id}' is not in the plan")

    current = normalize_selected_ids(plan, selected_ids)
    chosen = set(current)
    if task_id in chosen:
        chosen.remove(task_id)
    else:
        chosen.add(task_id)
    return [item for item in available if item in chosen]


def select_all_tasks(plan: ActionPlan) -> list[str]:
    """Select every task in the full plan, even beyond highlighted groups."""
    return available_task_ids(plan)


def clear_selected_tasks() -> list[str]:
    """Clear the selection without touching the plan."""
    return []


__all__ = [
    "DEFAULT_SELECTION_LIMIT",
    "available_task_ids",
    "build_selection",
    "clear_selected_tasks",
    "default_candidates",
    "default_ids_for_mode",
    "default_task_ids",
    "normalize_selected_ids",
    "select_all_tasks",
    "toggle_selected_task",
    "validate_selected_ids",
]
