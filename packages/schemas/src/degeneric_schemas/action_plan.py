"""Action plan contracts (Phase 9).

An action plan turns existing findings and recommendations into tasks. It adds
no measurements and no findings of its own. Every task cites the findings it
came from, and every acceptance criterion describes an observable change.

Invariants:

- A task has at least one evidence reference and one implementation step.
- ``dependencies`` only names tasks in the same plan.
- The dependency graph has no cycle.
- ``summary`` counts match the tasks, and ``recommended_order`` lists every
  task exactly once.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, model_serializer, model_validator

from degeneric_schemas.base import DegenericModel
from degeneric_schemas.findings import Dimension
from degeneric_schemas.report import EngineInfo

# Action evidence may also come from the multi-page comparison pass, which
# uses its own ``multi_page`` method value.
ActionAnalysisMethod = Literal[
    "deterministic",
    "heuristic",
    "pixels",
    "screenshot",
    "source",
    "multi_page",
]
ActionPriority = Literal["high", "medium", "low"]
ActionEffort = Literal["small", "medium", "large"]
ActionInputType = Literal["url", "screenshot", "project", "multi_page"]
VerificationMethod = Literal["reanalysis", "manual"]


class ActionEvidence(DegenericModel):
    """The measured finding behind one task, kept unchanged.

    ``page_url`` is set when the evidence came from a named page. It is
    ``None`` for an image-only input, because an image has no URL.
    """

    finding_id: str = Field(min_length=1, max_length=64)
    dimension: Dimension
    title: str = Field(min_length=1, max_length=160)
    observed: dict[str, Any] = Field(default_factory=dict)
    elements: list[str] = Field(default_factory=list, max_length=20)
    viewports: list[str] = Field(default_factory=list, max_length=6)
    analysis_method: ActionAnalysisMethod
    page_url: str | None = Field(default=None, max_length=2048)


class ActionTask(DegenericModel):
    """One actionable improvement.

    ``verification`` says how completion can be checked: ``reanalysis`` means
    run Degeneric again on the same input, ``manual`` means confirm by eye or
    with a tool outside Degeneric. A task may be implemented and still
    unverified; the two states are deliberately separate.
    """

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    dimension: Dimension
    # The planner theme, for example ``typography:readability``. It is
    # optional so an older stored task without a theme still validates, and
    # it is left out of serialized output when absent.
    theme: str | None = Field(default=None, max_length=80)
    priority: ActionPriority
    effort: ActionEffort
    priority_reason: str = Field(min_length=1, max_length=500)
    why_it_matters: str = Field(min_length=1, max_length=1000)
    evidence: list[ActionEvidence] = Field(min_length=1, max_length=30)
    recommendation_ids: list[str] = Field(default_factory=list, max_length=8)
    affected_pages: list[str] = Field(default_factory=list, max_length=10)
    implementation_steps: list[str] = Field(min_length=1, max_length=12)
    expected_outcome: str = Field(min_length=1, max_length=600)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=8)
    dependencies: list[str] = Field(default_factory=list, max_length=8)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    verification: VerificationMethod = "reanalysis"

    @model_serializer(mode="wrap")
    def omit_absent_theme(self, handler):
        """Leave the field out when it is absent, so old task JSON keeps its shape."""
        data = handler(self)
        if data.get("theme") is None:
            data.pop("theme", None)
        return data


class ActionPlanSummary(DegenericModel):
    """Counts and the recommended sequence, not a design score."""

    total: int = Field(ge=0)
    by_priority: dict[str, int] = Field(default_factory=dict)
    by_effort: dict[str, int] = Field(default_factory=dict)
    start_here: list[str] = Field(default_factory=list, max_length=3)
    recommended_order: list[str] = Field(default_factory=list, max_length=30)


class ActionPlan(DegenericModel):
    """The complete Phase 9 result for one analysed input."""

    id: str = Field(min_length=1, max_length=96)
    status: Literal["completed"] = "completed"
    input_type: ActionInputType = "url"
    tasks: list[ActionTask] = Field(default_factory=list, max_length=30)
    summary: ActionPlanSummary
    limitations: list[str] = Field(default_factory=list, max_length=12)
    engine: EngineInfo
    generated_at: datetime

    @model_validator(mode="after")
    def check_tasks_and_dependencies(self) -> "ActionPlan":
        ids = [task.id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("action task ids must be unique")
        known = set(ids)
        for task in self.tasks:
            for dependency in task.dependencies:
                if dependency not in known:
                    raise ValueError(
                        f"task '{task.id}' depends on unknown task '{dependency}'"
                    )
                if dependency == task.id:
                    raise ValueError(f"task '{task.id}' depends on itself")
        _check_acyclic(self.tasks)
        if self.summary.total != len(self.tasks):
            raise ValueError("summary total must match the task count")
        if sum(self.summary.by_priority.values()) != len(self.tasks):
            raise ValueError("priority counts must match the task count")
        if sum(self.summary.by_effort.values()) != len(self.tasks):
            raise ValueError("effort counts must match the task count")
        if sorted(self.summary.recommended_order) != sorted(ids):
            raise ValueError("recommended order must list every task exactly once")
        return self


def _check_acyclic(tasks: list[ActionTask]) -> None:
    """Raise when the dependency graph has a cycle."""
    dependencies = {task.id: list(task.dependencies) for task in tasks}
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(node: str) -> None:
        if node in done:
            return
        if node in visiting:
            raise ValueError(f"circular action task dependency at '{node}'")
        visiting.add(node)
        for dependency in dependencies.get(node, []):
            visit(dependency)
        visiting.discard(node)
        done.add(node)

    for task in tasks:
        visit(task.id)
