"""Improvement Studio contracts (Phase 10).

An improvement report is a composition over an existing action plan. It adds
research, standards, practice notes and direct measurements as separate
evidence bases. It does not add findings, measurements or a second priority
order.

Invariants:

- Every opportunity cites at least one direct measurement.
- Research and standard bases require verified claims with locators.
- Every opportunity names a task in the supplied action plan.
- A prompt selection is nonempty, unique and limited to 12 tasks.
- Every selected task has one summary in the prompt.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from degeneric_schemas.action_plan import (
    ActionAnalysisMethod,
    ActionInputType,
    ActionPlan,
    ActionPriority,
    VerificationMethod,
)
from degeneric_schemas.base import DegenericModel
from degeneric_schemas.design_analysis import DesignAnalysis
from degeneric_schemas.findings import Dimension
from degeneric_schemas.intelligence import DesignIntelligence, WebsiteContext
from degeneric_schemas.report import EngineInfo
from degeneric_schemas.research import (
    ResearchReference,
    UnverifiedReference,
)

ImprovementMode = Literal["conservative", "ambitious"]
PracticeType = Literal["design_principle", "engineering_recommendation"]
VisualEvidenceKind = Literal["page_capture", "image", "region"]
MAX_SELECTED_TASKS = 12


class ImprovementSource(DegenericModel):
    """The analysed input that a report or prompt is built from."""

    input_type: ActionInputType
    job_id: str | None = Field(default=None, min_length=1, max_length=64)
    job_ids: list[str] = Field(default_factory=list, max_length=5)
    label: str = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def check_jobs(self) -> "ImprovementSource":
        if self.input_type == "multi_page":
            if self.job_id is not None:
                raise ValueError("multi_page uses job_ids, not job_id")
            if not 2 <= len(self.job_ids) <= 5:
                raise ValueError("multi_page needs 2 to 5 job ids")
            if len(set(self.job_ids)) != len(self.job_ids):
                raise ValueError("multi_page job ids must be unique")
        else:
            if self.job_id is None:
                raise ValueError(f"{self.input_type} needs a job_id")
            if self.job_ids:
                raise ValueError(f"{self.input_type} does not use job_ids")
        return self


class ResearchBasis(DegenericModel):
    """A verified research finding. It is not a standard or practice note."""

    kind: Literal["research_finding"] = "research_finding"
    reference: ResearchReference
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_reference(self) -> "ResearchBasis":
        reference = self.reference
        if reference.verification_state != "verified":
            raise ValueError("a research basis needs a verified claim")
        if reference.source_type == "standard" or reference.study_design == "standard":
            raise ValueError("a standard source belongs in a standard basis")
        if reference.study_design == "practice":
            raise ValueError("practice guidance belongs in a practice basis")
        if reference.claim_kind not in {"causal", "associative"}:
            raise ValueError("a research basis needs a causal or associative claim")
        if not reference.locator.present:
            raise ValueError("a research basis needs a locator")
        return self


class StandardBasis(DegenericModel):
    """A verified normative standard, for example a WCAG success criterion."""

    kind: Literal["normative_standard"] = "normative_standard"
    reference: ResearchReference
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_reference(self) -> "StandardBasis":
        reference = self.reference
        if reference.verification_state != "verified":
            raise ValueError("a standard basis needs a verified claim")
        if reference.source_type != "standard":
            raise ValueError("a standard basis needs a standard source")
        if reference.claim_kind != "normative":
            raise ValueError("a standard basis needs a normative claim")
        if not reference.locator.criterion:
            raise ValueError("a standard basis needs a criterion locator")
        return self


class PracticeBasis(DegenericModel):
    """Established practice or an engineering recommendation, not a study."""

    kind: Literal["established_practice"] = "established_practice"
    practice_type: PracticeType
    name: str = Field(min_length=1, max_length=200)
    note: str = Field(min_length=1, max_length=800)
    principle_id: str | None = Field(default=None, max_length=80)
    limitations: list[str] = Field(default_factory=list, max_length=8)


class MeasurementBasis(DegenericModel):
    """The finding or findings Degeneric actually measured."""

    kind: Literal["direct_measurement"] = "direct_measurement"
    finding_ids: list[str] = Field(min_length=1, max_length=30)
    summary: str = Field(min_length=1, max_length=600)
    viewports: list[str] = Field(default_factory=list, max_length=6)
    analysis_method: ActionAnalysisMethod


EvidenceBasis = Annotated[
    ResearchBasis | StandardBasis | PracticeBasis | MeasurementBasis,
    Field(discriminator="kind"),
]


class VisualEvidenceRef(DegenericModel):
    """A link to the capture or image that shows the measured pattern."""

    kind: VisualEvidenceKind
    label: str = Field(min_length=1, max_length=200)
    url: str | None = Field(default=None, max_length=2048)
    finding_ids: list[str] = Field(default_factory=list, max_length=20)
    viewport: str | None = Field(default=None, max_length=32)


class ImprovementOpportunity(DegenericModel):
    """One of the three to five opportunities shown first."""

    task_id: str = Field(min_length=1, max_length=64)
    task_ids: list[str] = Field(default_factory=list, max_length=30)
    title: str = Field(min_length=1, max_length=160)
    dimension: Dimension
    priority: ActionPriority
    why_it_matters: str = Field(min_length=1, max_length=1000)
    recommended_change: str | None = Field(default=None, max_length=1000)
    evidence_bases: list[EvidenceBasis] = Field(min_length=1, max_length=8)
    recommendation_ids: list[str] = Field(default_factory=list, max_length=8)
    expected_outcome: str = Field(min_length=1, max_length=600)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=8)
    verification: VerificationMethod = "reanalysis"
    affected_pages: list[str] = Field(default_factory=list, max_length=10)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    visual_evidence: list[VisualEvidenceRef] = Field(default_factory=list, max_length=10)
    anchor: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def check_task_ids(self) -> "ImprovementOpportunity":
        if not self.task_ids:
            self.task_ids = [self.task_id]
        if self.task_id not in self.task_ids:
            raise ValueError("task_id must be in task_ids")
        if len(set(self.task_ids)) != len(self.task_ids):
            raise ValueError("task_ids must be unique")
        return self

    @model_validator(mode="after")
    def check_measurement(self) -> "ImprovementOpportunity":
        if not any(isinstance(basis, MeasurementBasis) for basis in self.evidence_bases):
            raise ValueError("an opportunity needs at least one direct measurement")
        return self


class ImprovementSummary(DegenericModel):
    """Counts for the report header. This is not a design or quality score."""

    headline: str = Field(min_length=1, max_length=300)
    task_count: int = Field(ge=0, le=30)
    opportunity_count: int = Field(ge=0, le=5)
    remaining_task_count: int = Field(default=0, ge=0, le=30)
    verified_reference_count: int = Field(ge=0)
    unverified_reference_count: int = Field(ge=0)
    default_selected_ids: list[str] = Field(default_factory=list, max_length=MAX_SELECTED_TASKS)


class ImprovementSelection(DegenericModel):
    """Deterministic defaults and the initial selection for one report.

    The mode only decides which tasks are selected automatically. It does not
    change the plan, its order, its priorities or its evidence. Both default
    sets are included so switching modes never needs a second analysis.
    """

    mode: ImprovementMode = "conservative"
    selected_task_ids: list[str] = Field(
        default_factory=list, max_length=MAX_SELECTED_TASKS
    )
    conservative_default_ids: list[str] = Field(
        default_factory=list, max_length=MAX_SELECTED_TASKS
    )
    ambitious_default_ids: list[str] = Field(
        default_factory=list, max_length=MAX_SELECTED_TASKS
    )
    available_task_ids: list[str] = Field(default_factory=list, max_length=30)
    selected_task_count: int = Field(ge=0, le=MAX_SELECTED_TASKS)
    total_task_count: int = Field(ge=0, le=30)

    @model_validator(mode="after")
    def check_selection(self) -> "ImprovementSelection":
        available = self.available_task_ids
        if len(set(available)) != len(available):
            raise ValueError("available_task_ids must be unique")
        if self.total_task_count != len(available):
            raise ValueError("total_task_count must match available_task_ids")
        if self.selected_task_count != len(self.selected_task_ids):
            raise ValueError("selected_task_count must match selected_task_ids")

        groups = (
            self.selected_task_ids,
            self.conservative_default_ids,
            self.ambitious_default_ids,
        )
        for ids in groups:
            if len(set(ids)) != len(ids):
                raise ValueError("selected task ids must be unique")
            if any(item not in available for item in ids):
                raise ValueError("selected task ids must be in available_task_ids")

        current = (
            self.conservative_default_ids
            if self.mode == "conservative"
            else self.ambitious_default_ids
        )
        if self.selected_task_ids != current:
            raise ValueError(
                "selected_task_ids must match the default selection for the mode"
            )
        return self


class ImprovementReport(DegenericModel):
    """The composed improvement view for one analysed input."""

    id: str = Field(min_length=1, max_length=96)
    status: Literal["completed"] = "completed"
    input_type: ActionInputType
    mode: ImprovementMode = "conservative"
    source: ImprovementSource
    summary: ImprovementSummary
    selection: ImprovementSelection | None = None
    opportunities: list[ImprovementOpportunity] = Field(default_factory=list, max_length=5)
    verified_references: list[ResearchReference] = Field(default_factory=list, max_length=50)
    unverified_references: list[UnverifiedReference] = Field(default_factory=list, max_length=50)
    action_plan: ActionPlan
    intelligence: DesignIntelligence | None = None
    context: WebsiteContext | None = None
    visual_evidence: list[VisualEvidenceRef] = Field(default_factory=list, max_length=10)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    engine: EngineInfo
    generated_at: datetime

    @model_validator(mode="after")
    def check_report(self) -> "ImprovementReport":
        if self.source.input_type != self.input_type:
            raise ValueError("source input_type must match the report input_type")

        tasks = {task.id: task for task in self.action_plan.tasks}
        seen_tasks: set[str] = set()

        for opportunity in self.opportunities:
            measured: set[str] = set()
            for task_id in opportunity.task_ids:
                task = tasks.get(task_id)
                if task is None:
                    raise ValueError(
                        f"opportunity '{opportunity.task_id}' does not name a task "
                        f"in the plan: '{task_id}'"
                    )
                if task_id in seen_tasks:
                    raise ValueError(
                        f"task '{task_id}' appears in more than one opportunity"
                    )
                seen_tasks.add(task_id)
                measured.update(evidence.finding_id for evidence in task.evidence)
            for basis in opportunity.evidence_bases:
                if isinstance(basis, MeasurementBasis):
                    missing = [item for item in basis.finding_ids if item not in measured]
                    if missing:
                        raise ValueError(
                            f"opportunity '{opportunity.task_id}' cites findings outside "
                            f"the task: {missing}"
                        )

        if self.summary.task_count != len(self.action_plan.tasks):
            raise ValueError("summary task_count must match the plan")
        if self.summary.opportunity_count != len(self.opportunities):
            raise ValueError("summary opportunity_count must match the opportunities")
        if self.summary.remaining_task_count != len(tasks) - len(seen_tasks):
            raise ValueError("summary remaining_task_count must match the ungrouped tasks")
        if self.summary.verified_reference_count != len(self.verified_references):
            raise ValueError("summary verified_reference_count must match the references")
        if self.summary.unverified_reference_count != len(self.unverified_references):
            raise ValueError("summary unverified_reference_count must match the references")
        if any(item not in tasks for item in self.summary.default_selected_ids):
            raise ValueError("default_selected_ids must name tasks in the plan")
        if self.selection is not None:
            expected_available = self.action_plan.summary.recommended_order
            if self.selection.available_task_ids != expected_available:
                raise ValueError(
                    "available_task_ids must match the action plan's recommended order"
                )
            if self.selection.mode != self.mode:
                raise ValueError("selection mode must match the report mode")
            if self.selection.selected_task_ids != self.summary.default_selected_ids:
                raise ValueError(
                    "summary default_selected_ids must match the selection"
                )
        if any(
            reference.verification_state != "verified" for reference in self.verified_references
        ):
            raise ValueError("verified_references may only hold verified claims")
        return self


class ImprovementReportRequest(DegenericModel):
    """Inputs the API needs to compose a report from existing outputs."""

    source: ImprovementSource
    action_plan: ActionPlan
    analysis: DesignAnalysis | None = None
    intelligence: DesignIntelligence | None = None
    page_labels: list[str] = Field(default_factory=list, max_length=5)
    inspected_files: list[str] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def check_inputs(self) -> "ImprovementReportRequest":
        if self.source.input_type != self.action_plan.input_type:
            raise ValueError(
                "source input_type must match the action plan input_type"
            )
        if (
            self.analysis is not None
            and self.analysis.input_type != self.source.input_type
        ):
            raise ValueError("analysis input_type must match the source input_type")
        if self.source.input_type == "multi_page":
            if not 2 <= len(self.page_labels) <= 5:
                raise ValueError("multi_page needs 2 to 5 page labels")
        elif self.page_labels:
            raise ValueError("page_labels are only used for multi_page")
        return self


class ImprovementPromptRequest(DegenericModel):
    """A request for one prompt from a known source and a task selection.

    The plan is supplied by the caller, like the improvement report request: it
    is the plan the user is already looking at. Sending it back keeps the brief
    tied to that exact plan, including a multi-page plan whose comparison pass
    is not stored on its own.

    The optional fields only add context that an earlier phase already produced.
    They never change the plan or its selection.
    """

    source: ImprovementSource
    action_plan: ActionPlan
    mode: ImprovementMode = "conservative"
    selected_task_ids: list[str] = Field(min_length=1)
    # Context from the report the user is looking at. All of it is optional so
    # a caller with only a plan can still generate a prompt.
    analysis: DesignAnalysis | None = None
    intelligence: DesignIntelligence | None = None
    page_labels: list[str] = Field(default_factory=list, max_length=5)
    inspected_files: list[str] = Field(default_factory=list, max_length=30)
    page_title: str | None = Field(default=None, max_length=300)
    page_description: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def check_selection(self) -> "ImprovementPromptRequest":
        if len(self.selected_task_ids) > MAX_SELECTED_TASKS:
            raise ValueError(
                f"selected task ids are limited to {MAX_SELECTED_TASKS}; "
                f"{len(self.selected_task_ids)} were supplied"
            )
        if len(set(self.selected_task_ids)) != len(self.selected_task_ids):
            raise ValueError("selected task ids must be unique")
        if self.source.input_type != self.action_plan.input_type:
            raise ValueError("source input_type must match the action plan input_type")
        known = {task.id for task in self.action_plan.tasks}
        unknown = [item for item in self.selected_task_ids if item not in known]
        if unknown:
            raise ValueError(f"selected task ids must name tasks in the plan: {unknown}")
        if self.analysis is not None:
            if self.source.input_type == "multi_page":
                raise ValueError("multi_page prompts do not take a single-page analysis")
            if self.analysis.input_type != self.source.input_type:
                raise ValueError(
                    "analysis input_type must match the source input_type"
                )
        return self


class PromptTaskSummary(DegenericModel):
    """The part of a task the prompt needs to prove it was included."""

    task_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    priority: ActionPriority
    dimension: Dimension | None = None
    theme: str | None = Field(default=None, max_length=80)
    depends_on: list[str] = Field(default_factory=list, max_length=8)


class PromptSections(DegenericModel):
    """The generated brief, split into the sections a reviewer can audit.

    The newer fields default to empty so a stored pre-Step-5 prompt still
    validates. A freshly generated prompt fills every section.
    """

    context: str = Field(min_length=1, max_length=40_000)
    objective: str = Field(default="", max_length=40_000)
    repository_inspection: str = Field(default="", max_length=40_000)
    improvements: str = Field(min_length=1, max_length=40_000)
    evidence: str = Field(default="", max_length=40_000)
    coordination: str = Field(min_length=1, max_length=40_000)
    constraints: str = Field(min_length=1, max_length=40_000)
    verification: str = Field(min_length=1, max_length=40_000)
    final_report: str = Field(default="", max_length=40_000)


class ImprovementPrompt(DegenericModel):
    """A deterministic implementation brief for selected tasks."""

    id: str = Field(min_length=1, max_length=96)
    mode: ImprovementMode = "conservative"
    source: ImprovementSource
    selected_task_ids: list[str] = Field(min_length=1, max_length=MAX_SELECTED_TASKS)
    included_tasks: list[PromptTaskSummary] = Field(min_length=1, max_length=MAX_SELECTED_TASKS)
    fingerprint: str = Field(min_length=16, max_length=128)
    markdown: str = Field(min_length=1, max_length=40_000)
    character_count: int = Field(default=0, ge=0, le=40_000)
    sections: PromptSections
    verified_references: list[ResearchReference] = Field(default_factory=list, max_length=50)
    limitations: list[str] = Field(default_factory=list, max_length=12)
    truncated: bool = False
    engine: EngineInfo
    generated_at: datetime

    @model_validator(mode="after")
    def check_tasks(self) -> "ImprovementPrompt":
        if len(set(self.selected_task_ids)) != len(self.selected_task_ids):
            raise ValueError("selected task ids must be unique")
        included = [task.task_id for task in self.included_tasks]
        if len(included) != len(set(included)):
            raise ValueError("included task ids must be unique")
        if set(included) != set(self.selected_task_ids):
            raise ValueError("every selected task must be included in the prompt")
        if any(
            reference.verification_state != "verified" for reference in self.verified_references
        ):
            raise ValueError("a prompt may only cite verified references")
        expected = len(self.markdown)
        if self.character_count == 0:
            self.character_count = expected
        elif self.character_count != expected:
            raise ValueError("character_count must match the markdown length")
        return self
