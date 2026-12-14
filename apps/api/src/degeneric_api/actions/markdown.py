"""Markdown export for an action plan.

The output is meant for a GitHub issue, a project tracker or an AI coding
assistant. It repeats the plan's own text and evidence; it adds no new advice.
"""

from __future__ import annotations

import json

from degeneric_schemas import ActionPlan, ActionTask

PRIORITY_LABEL = {"high": "High", "medium": "Medium", "low": "Low"}
EFFORT_LABEL = {"small": "Small", "medium": "Medium", "large": "Large"}
INPUT_LABEL = {
    "url": "Website URL",
    "screenshot": "Screenshot",
    "project": "ZIP project",
    "multi_page": "Multi-page URLs",
}


def _observed(source) -> str:
    if not source.observed:
        return "No numeric observation recorded."
    try:
        return json.dumps(source.observed, ensure_ascii=False, sort_keys=True)
    except TypeError:
        return str(source.observed)


def task_to_markdown(task: ActionTask, *, index: int | None = None) -> str:
    """Render one task as a Markdown block."""
    heading = f"### {index}. {task.title}" if index is not None else f"### {task.title}"
    verification = "Re-analysis" if task.verification == "reanalysis" else "Manual check"
    lines = [
        heading,
        "",
        f"**Priority:** {PRIORITY_LABEL[task.priority]} · "
        f"**Effort:** {EFFORT_LABEL[task.effort]} · "
        f"**Dimension:** {task.dimension.replace('_', ' ')}",
        f"**Verification:** {verification}",
        "",
        f"**Why it matters:** {task.why_it_matters}",
        "",
        "**Evidence**",
    ]
    for source in task.evidence:
        page = f" — {source.page_url}" if source.page_url else ""
        lines.append(
            f"- `{source.finding_id}` {source.title}{page}  \n  {_observed(source)}"
        )
    if task.affected_pages:
        lines.extend(["", f"**Affected pages:** {', '.join(task.affected_pages)}"])
    lines.extend(["", "**Implementation steps**"])
    lines.extend(
        f"{number}. {step}" for number, step in enumerate(task.implementation_steps, start=1)
    )
    lines.extend(
        ["", f"**Expected outcome:** {task.expected_outcome}", "", "**Acceptance criteria**"]
    )
    lines.extend(f"- [ ] {criterion}" for criterion in task.acceptance_criteria)
    if task.dependencies:
        lines.extend(["", f"**Do after:** {', '.join(task.dependencies)}"])
    if task.limitations:
        lines.extend(["", "**Limitations**"])
        lines.extend(f"- {note}" for note in task.limitations)
    return "\n".join(lines)


def plan_to_markdown(plan: ActionPlan, *, title: str = "Degeneric action plan") -> str:
    """Render a whole plan as Markdown."""
    summary = plan.summary
    lines = [
        f"# {title}",
        "",
        f"**Input:** {INPUT_LABEL[plan.input_type]}",
        f"**Tasks:** {summary.total} · High {summary.by_priority.get('high', 0)} · "
        f"Medium {summary.by_priority.get('medium', 0)} · Low {summary.by_priority.get('low', 0)}",
        f"**Effort:** Small {summary.by_effort.get('small', 0)} · "
        f"Medium {summary.by_effort.get('medium', 0)} · Large {summary.by_effort.get('large', 0)}",
        "",
        "The plan translates measured findings into tasks. It adds no measurement and does not "
        "guarantee that a change meets the design goal.",
    ]

    if plan.tasks:
        by_id = {task.id: task for task in plan.tasks}
        lines.extend(["", "## Start here"])
        for number, task_id in enumerate(summary.start_here, start=1):
            task = by_id[task_id]
            lines.append(
                f"{number}. **{task.title}** — {PRIORITY_LABEL[task.priority]}, "
                f"{EFFORT_LABEL[task.effort].lower()} effort, "
                f"{len(task.evidence)} supporting finding"
                f"{'' if len(task.evidence) == 1 else 's'}"
            )
        lines.extend(["", "## Full plan"])
        for number, task in enumerate(plan.tasks, start=1):
            lines.extend(["", task_to_markdown(task, index=number)])
    else:
        lines.extend(
            [
                "",
                "## No actionable tasks",
                "No measured finding produced an actionable task. This is not a statement that "
                "the design is complete.",
            ]
        )

    if plan.limitations:
        lines.extend(["", "## Plan limitations"])
        lines.extend(f"- {note}" for note in plan.limitations)
    return "\n".join(lines).rstrip() + "\n"
