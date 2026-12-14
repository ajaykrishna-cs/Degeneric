"""Ingestion routes.

The shapes follow the shared contract:

- ``POST /api/v1/ingestions`` returns 202 with a status object.
- ``GET /api/v1/ingestions/{id}`` returns the same status object.
- ``GET /api/v1/ingestions/{id}/result`` returns the evidence once done.
- ``GET /api/v1/ingestions/{id}/analysis`` returns the Phase 3 findings.
- ``GET /api/v1/ingestions/{id}/intelligence`` returns the Phase 4 report.
- ``GET /api/v1/ingestions/{id}/action-plan`` returns the Phase 9 tasks.
- ``GET /api/v1/ingestions/{id}/action-plan/markdown`` returns the plan as Markdown.
- ``GET /api/v1/ingestions/{id}/artifacts/{file}.png`` returns a capture.
"""

from typing import Annotated

from degeneric_schemas import (
    ActionPlan,
    DesignAnalysis,
    DesignIntelligence,
    IngestionRequest,
    IngestionResult,
    IngestionStatusResponse,
)
from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from degeneric_api.actions import build_action_plan, plan_to_markdown
from degeneric_api.core.errors import IntelligenceUnavailableError
from degeneric_api.ingestion.service import IngestionService

router = APIRouter(prefix="/api/v1/ingestions", tags=["ingestion"])


def get_ingestion_service(request: Request) -> IngestionService:
    """Read the service from app state so tests can inject a stub."""
    return request.app.state.ingestion_service


ServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]


@router.post(
    "",
    response_model=IngestionStatusResponse,
    status_code=202,
    summary="Start a website ingestion",
)
def submit_ingestion(payload: IngestionRequest, service: ServiceDep) -> IngestionStatusResponse:
    """Validate the address, queue a render and return the job status."""
    return service.submit(payload.url, payload.viewports)


@router.post(
    "/project",
    response_model=IngestionStatusResponse,
    status_code=202,
    summary="Start a static website project analysis",
)
async def submit_project(
    service: ServiceDep, file: Annotated[UploadFile, File()]
) -> IngestionStatusResponse:
    """Accept a ZIP by signature and size, then inspect its source without execution."""
    if not file.filename or not file.filename.lower().endswith(".zip"):
        from degeneric_api.core.errors import UnsupportedInputError

        raise UnsupportedInputError("Choose a ZIP archive.")
    data = await file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        from degeneric_api.core.errors import UnsupportedInputError

        raise UnsupportedInputError("ZIP uploads are limited to 20 MB.")
    if not data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        from degeneric_api.core.errors import UnsupportedInputError

        raise UnsupportedInputError("The upload is not a valid ZIP archive.")
    return service.submit_project(data, file.filename[:160])


@router.get(
    "/{job_id}",
    response_model=IngestionStatusResponse,
    summary="Get ingestion status",
)
def get_ingestion(job_id: str, service: ServiceDep) -> IngestionStatusResponse:
    """Return progress and any error. Safe to poll."""
    return service.get_status(job_id)


@router.get(
    "/{job_id}/result",
    response_model=IngestionResult,
    summary="Get the captured evidence",
)
def get_ingestion_result(job_id: str, service: ServiceDep) -> IngestionResult:
    """Return the completed result. 409 while the job is still running."""
    return service.get_result(job_id)


@router.get(
    "/{job_id}/analysis",
    response_model=DesignAnalysis,
    summary="Get the design analysis",
)
def get_design_analysis(job_id: str, service: ServiceDep) -> DesignAnalysis:
    """Return measured design findings. 409 until the capture completes."""
    return service.get_analysis(job_id)


@router.get(
    "/{job_id}/intelligence",
    response_model=DesignIntelligence,
    summary="Get design intelligence and recommendations",
)
def get_design_intelligence(job_id: str, service: ServiceDep) -> DesignIntelligence:
    """Return recommendations with their evidence. 409 until the capture completes."""
    return service.get_intelligence(job_id)


@router.get(
    "/{job_id}/action-plan",
    response_model=ActionPlan,
    summary="Get the actionable redesign plan",
)
def get_action_plan(job_id: str, service: ServiceDep) -> ActionPlan:
    """Translate stored findings and recommendations into ordered tasks."""
    analysis = service.get_analysis(job_id)
    try:
        intelligence = service.get_intelligence(job_id)
    except IntelligenceUnavailableError:
        intelligence = None
    result = service.get_result(job_id)
    page_url = None if analysis.input_type == "project" else result.website.final_url
    return build_action_plan(analysis, intelligence, page_url=page_url)


@router.get(
    "/{job_id}/action-plan/markdown",
    response_class=PlainTextResponse,
    summary="Get the action plan as Markdown",
)
def get_action_plan_markdown(job_id: str, service: ServiceDep) -> PlainTextResponse:
    """Return the same plan in a form useful for an issue or a tracker."""
    plan = get_action_plan(job_id, service)
    return PlainTextResponse(
        plan_to_markdown(plan),
        media_type="text/markdown; charset=utf-8",
    )


@router.get(
    "/{job_id}/artifacts/{filename}",
    response_class=FileResponse,
    summary="Download a capture",
)
def get_artifact(job_id: str, filename: str, service: ServiceDep) -> FileResponse:
    """Return a stored PNG. Only known job files can be read."""
    path = service.artifact_path(job_id, filename)
    return FileResponse(
        path,
        media_type="image/png",
        filename=filename,
        headers={"Cache-Control": "private, max-age=300"},
    )
