"""Build the Phase 10 improvement report and implementation brief.

Both endpoints compose from outputs the caller already has. The request carries
the plan the user is looking at. Nothing is re-measured, no stored job is read,
and no model is called.
"""

from degeneric_schemas import (
    ImprovementPrompt,
    ImprovementPromptRequest,
    ImprovementReport,
    ImprovementReportRequest,
)
from fastapi import APIRouter

from degeneric_api.improvement import (
    ReportInput,
    build_improvement_prompt,
    build_improvement_report,
)

router = APIRouter(tags=["improvement"])


@router.post(
    "/api/v1/improvement-prompt",
    response_model=ImprovementPrompt,
    summary="Build an implementation brief for selected tasks",
)
def create_improvement_prompt(payload: ImprovementPromptRequest) -> ImprovementPrompt:
    """Use the supplied plan and selection. Do not re-analyse or call a model."""
    return build_improvement_prompt(payload)


@router.post(
    "/api/v1/improvement-report",
    response_model=ImprovementReport,
    summary="Compose an improvement report from existing outputs",
)
def create_improvement_report(payload: ImprovementReportRequest) -> ImprovementReport:
    """Compose from the supplied plan. Do not re-analyse or call a model."""
    return build_improvement_report(
        ReportInput(
            source=payload.source,
            action_plan=payload.action_plan,
            analysis=payload.analysis,
            intelligence=payload.intelligence,
            page_labels=tuple(payload.page_labels),
            inspected_files=tuple(payload.inspected_files),
        )
    )
