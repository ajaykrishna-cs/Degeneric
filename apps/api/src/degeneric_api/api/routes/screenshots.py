"""Screenshot routes.

- ``POST /api/v1/screenshots`` accepts multipart/form-data with one image and
  returns 202 with a status object.
- ``GET /api/v1/screenshots/{id}`` returns the same status object.
- ``GET /api/v1/screenshots/{id}/report`` returns findings and recommendations.
- ``GET /api/v1/screenshots/{id}/action-plan`` returns the Phase 9 tasks.
- ``GET /api/v1/screenshots/{id}/image`` returns the stored PNG.

The URL flow is unchanged: these routes live in their own module and their
own path prefix.
"""

from typing import Annotated

from degeneric_schemas import ActionPlan, ScreenshotReport, ScreenshotStatusResponse
from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from degeneric_api.actions import build_action_plan, plan_to_markdown
from degeneric_api.core.errors import UnsupportedImageError
from degeneric_api.screenshot.service import ScreenshotService

router = APIRouter(prefix="/api/v1/screenshots", tags=["screenshots"])


def get_screenshot_service(request: Request) -> ScreenshotService:
    """Read the service from app state so tests can inject their own."""
    return request.app.state.screenshot_service


ServiceDep = Annotated[ScreenshotService, Depends(get_screenshot_service)]


@router.post(
    "",
    response_model=ScreenshotStatusResponse,
    status_code=202,
    summary="Analyse a screenshot",
)
async def submit_screenshot(
    service: ServiceDep,
    file: Annotated[UploadFile, File(description="PNG, JPEG or WebP screenshot")],
) -> ScreenshotStatusResponse:
    """Check and store one image, then queue its analysis."""
    limit = service.settings.screenshot_max_mb * 1024 * 1024
    # Read one byte over the limit so an oversized file is refused without
    # holding it all in memory.
    data = await file.read(limit + 1)
    declared = (file.content_type or "").lower()
    if declared and not declared.startswith("image/"):
        raise UnsupportedImageError("Only image files are accepted: PNG, JPEG or WebP.")
    return service.submit(file.filename or "screenshot.png", data)


@router.get(
    "/{job_id}",
    response_model=ScreenshotStatusResponse,
    summary="Get screenshot analysis status",
)
def get_screenshot(job_id: str, service: ServiceDep) -> ScreenshotStatusResponse:
    """Return progress and any error. Safe to poll."""
    return service.get_status(job_id)


@router.get(
    "/{job_id}/report",
    response_model=ScreenshotReport,
    summary="Get the screenshot findings and recommendations",
)
def get_screenshot_report(job_id: str, service: ServiceDep) -> ScreenshotReport:
    """Return the completed report. 409 while the analysis runs."""
    return service.get_report(job_id)


@router.get(
    "/{job_id}/action-plan",
    response_model=ActionPlan,
    summary="Get the screenshot action plan",
)
def get_screenshot_action_plan(job_id: str, service: ServiceDep) -> ActionPlan:
    """Translate the image findings into conceptual tasks."""
    report = service.get_report(job_id)
    return build_action_plan(
        report.analysis,
        report.intelligence,
        input_type="screenshot",
    )


@router.get(
    "/{job_id}/action-plan/markdown",
    response_class=PlainTextResponse,
    summary="Get the screenshot action plan as Markdown",
)
def get_screenshot_action_plan_markdown(
    job_id: str, service: ServiceDep
) -> PlainTextResponse:
    """Return the same plan in a form useful for an issue or a tracker."""
    plan = get_screenshot_action_plan(job_id, service)
    return PlainTextResponse(
        plan_to_markdown(plan),
        media_type="text/markdown; charset=utf-8",
    )


@router.get(
    "/{job_id}/image",
    response_class=FileResponse,
    summary="Show the stored screenshot",
)
def get_screenshot_image(job_id: str, service: ServiceDep) -> FileResponse:
    """Return the stored PNG. The uploaded file is never served back."""
    path = service.image_path(job_id)
    return FileResponse(
        path,
        media_type="image/png",
        filename="screenshot.png",
        headers={"Cache-Control": "private, max-age=300"},
    )
