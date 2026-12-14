"""Multi-page URL analysis endpoint."""

from __future__ import annotations

import asyncio
import logging
import math
import time
from typing import Annotated

from degeneric_schemas import (
    MultiAnalysisRequest,
    MultiPageResult,
)
from degeneric_schemas.ingestion import default_viewports
from fastapi import APIRouter, Depends, Request

from degeneric_api.actions import build_multi_page_action_plan
from degeneric_api.analysis.multi_page import compare_pages
from degeneric_api.config import Settings, get_settings
from degeneric_api.core.errors import (
    IngestionFailedError,
    IntelligenceUnavailableError,
    UnsupportedInputError,
)
from degeneric_api.ingestion.service import IngestionService
from degeneric_api.ingestion.ssrf import ALLOWED_PORTS, normalise_url

router = APIRouter(prefix="/api/v1/multi-analysis", tags=["multi-analysis"])
logger = logging.getLogger(__name__)


def get_ingestion_service(request: Request) -> IngestionService:
    return request.app.state.ingestion_service


ServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.post("", response_model=MultiPageResult, summary="Compare up to five website pages")
async def analyse_multiple_pages(
    payload: MultiAnalysisRequest, service: ServiceDep, settings: SettingsDep
) -> MultiPageResult:
    """Capture each submitted page with existing protections, then compare evidence."""
    allowed_ports = range(1, 65_536) if settings.allow_private_network else ALLOWED_PORTS
    urls = [normalise_url(url, allowed_ports=allowed_ports).url for url in payload.urls]
    if len(set(urls)) != len(urls):
        raise UnsupportedInputError("URLs must be unique after normalization.")

    logger.info(
        "multi_analysis_started",
        extra={"extra_fields": {"input_method": "multi_page", "pages_requested": len(urls)}},
    )

    jobs = [service.submit(url, default_viewports()) for url in urls]
    concurrent = settings.ingestion_max_workers
    batches = math.ceil(len(jobs) / concurrent)
    deadline = time.monotonic() + max(
        75,
        batches * settings.browser_timeout_ms / 1000 * 2 + 20,
    )
    statuses = [service.get_status(job.id) for job in jobs]
    while any(status.status in {"queued", "processing"} for status in statuses):
        if time.monotonic() >= deadline:
            raise IngestionFailedError(
                "The multi-page analysis exceeded its time limit.",
                details={"pages": urls},
            )
        await asyncio.sleep(0.2)
        statuses = [service.get_status(job.id) for job in jobs]

    failed = [
        {"url": url, "error": status.error.model_dump() if status.error else None}
        for url, status in zip(urls, statuses, strict=True)
        if status.status != "completed"
    ]
    if failed:
        raise IngestionFailedError(
            "One or more pages could not be analysed, so cross-page comparison was skipped.",
            details={"failed_pages": failed},
        )

    results = [service.get_result(job.id) for job in jobs]
    analyses = [service.get_analysis(job.id) for job in jobs]
    intelligence = []
    for job in jobs:
        try:
            intelligence.append(service.get_intelligence(job.id))
        except IntelligenceUnavailableError:
            intelligence.append(None)
    comparison = compare_pages(results, analyses, intelligence)
    action_plan = build_multi_page_action_plan(
        [
            (url, analysis, reasoning)
            for url, analysis, reasoning in zip(urls, analyses, intelligence, strict=True)
        ],
        comparison,
    )
    response = MultiPageResult(
        pages=[
            {"result": result, "analysis": analysis, "intelligence": reasoning}
            for result, analysis, reasoning in zip(results, analyses, intelligence, strict=True)
        ],
        comparison=comparison,
        action_plan=action_plan,
    )
    logger.info(
        "multi_analysis_response_validated",
        extra={
            "extra_fields": {
                "input_method": "multi_page",
                "pages_analysed": len(response.pages),
                "page_findings": sum(len(page.analysis.findings) for page in response.pages),
                "comparison_findings": len(response.comparison.findings),
                "recommendations_generated": sum(
                    len(page.intelligence.recommendations) if page.intelligence else 0
                    for page in response.pages
                ),
                "action_tasks_generated": len(action_plan.tasks),
                "response_validation": "passed",
                "final_status": "completed",
            }
        },
    )
    return response
