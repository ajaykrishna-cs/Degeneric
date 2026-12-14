"""Phase 10 Improvement Report composition and implementation brief."""

from degeneric_api.improvement.limitations import input_limitations
from degeneric_api.improvement.prompt import PromptSizeError, build_improvement_prompt
from degeneric_api.improvement.report import (
    ReportInput,
    build_improvement_report,
)
from degeneric_api.improvement.selection import (
    DEFAULT_SELECTION_LIMIT,
    available_task_ids,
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

__all__ = [
    "DEFAULT_SELECTION_LIMIT",
    "PromptSizeError",
    "ReportInput",
    "available_task_ids",
    "build_improvement_prompt",
    "build_improvement_report",
    "build_selection",
    "clear_selected_tasks",
    "default_candidates",
    "default_ids_for_mode",
    "default_task_ids",
    "input_limitations",
    "normalize_selected_ids",
    "select_all_tasks",
    "toggle_selected_task",
    "validate_selected_ids",
]
