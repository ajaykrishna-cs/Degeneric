"""Ingestion jobs and result assembly.

Jobs run in a small thread pool inside the API process. There is no queue and
no database in Phase 2: a job is a dictionary entry and its screenshots are
files in a temporary directory. Both expire after a configurable TTL.

The service is the only place that combines rendering, storage and contracts.
Swapping the in-process transport for a queue later does not change the API
response shapes.
"""

from __future__ import annotations

import logging
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from degeneric_schemas import (
    CaptureInfo,
    DesignAnalysis,
    DesignIntelligence,
    DocumentSize,
    IngestionErrorInfo,
    IngestionResult,
    IngestionStatus,
    IngestionStatusResponse,
    PageExtraction,
    PageMetadata,
    RenderingInfo,
    Viewport,
)
from pydantic import ValidationError

from degeneric_api.analysis import analyse
from degeneric_api.config import Settings
from degeneric_api.core.errors import (
    AnalysisUnavailableError,
    AppError,
    IngestionFailedError,
    IngestionNotReadyError,
    IntelligenceUnavailableError,
    NotFoundError,
    RenderFailedError,
    TooManyRequestsError,
    UnsupportedInputError,
)
from degeneric_api.ingestion.project import UnsafeProject, inspect_project
from degeneric_api.ingestion.renderer import BrowserRenderer, RenderResult
from degeneric_api.ingestion.ssrf import ALLOWED_PORTS, UrlGuard, normalise_url
from degeneric_api.intelligence import build_intelligence, get_provider
from degeneric_api.intelligence.providers import ReasoningProvider

logger = logging.getLogger(__name__)

ARTIFACT_URL = "/api/v1/ingestions/{job_id}/artifacts/{filename}"
SAFE_ARTIFACT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}\.png$")

RendererFactory = Callable[[Settings], Any]
UrlGuardFactory = Callable[[Settings], UrlGuard]


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class _JobRecord:
    """Mutable job state, read and written under the service lock."""

    id: str
    original_url: str
    viewports: list[Viewport]
    status: IngestionStatus = "queued"
    progress: int = 0
    message: str = "Queued"
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
    completed_at: datetime | None = None
    error: IngestionErrorInfo | None = None
    result: IngestionResult | None = None
    analysis: DesignAnalysis | None = None
    intelligence: DesignIntelligence | None = None

    def response(self) -> IngestionStatusResponse:
        return IngestionStatusResponse(
            id=self.id,
            status=self.status,
            progress=self.progress,
            message=self.message,
            original_url=self.original_url,
            created_at=self.created_at,
            updated_at=self.updated_at,
            completed_at=self.completed_at,
            error=self.error,
            result_url=(
                f"/api/v1/ingestions/{self.id}/result" if self.status == "completed" else None
            ),
        )


class IngestionService:
    """Accept URLs, run captures and keep results until they expire."""

    def __init__(
        self,
        settings: Settings,
        renderer_factory: RendererFactory | None = None,
        storage_root: Path | None = None,
        reasoning_provider: ReasoningProvider | None = None,
        url_guard_factory: UrlGuardFactory | None = None,
    ) -> None:
        self.settings = settings
        self._renderer_factory = renderer_factory or (lambda current: BrowserRenderer(current))
        self._url_guard_factory = url_guard_factory or (
            lambda current: UrlGuard(allow_private_network=current.allow_private_network)
        )
        # ``None`` is a valid value: the deterministic rules build the report.
        self._reasoning_provider = (
            reasoning_provider if reasoning_provider is not None else get_provider(settings)
        )
        self._jobs: dict[str, _JobRecord] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(
            max_workers=settings.ingestion_max_workers,
            thread_name_prefix="ingestion",
        )
        self._storage_root = storage_root or self._default_storage_root(settings)
        self._storage_root.mkdir(parents=True, exist_ok=True)
        self._purge_stale_directories()
        self._closed = False

    # -- public API -------------------------------------------------------

    def submit(self, url: str, viewports: list[Viewport]) -> IngestionStatusResponse:
        """Validate the address shape and queue a job.

        DNS and IP checks happen in the worker as well, so a blocking resolver
        never delays the HTTP response. A malformed address is still rejected
        here with a 400.
        """
        ports = range(1, 65_536) if self.settings.allow_private_network else ALLOWED_PORTS
        parsed = normalise_url(url, allowed_ports=ports)
        job_id = uuid4().hex
        record = _JobRecord(id=job_id, original_url=parsed.url, viewports=list(viewports))
        with self._lock:
            self._purge_expired_locked()
            self._check_capacity_locked()
            self._jobs[job_id] = record
        try:
            self._executor.submit(self._run, job_id, parsed.url, list(viewports))
        except RuntimeError:
            with self._lock:
                self._jobs.pop(job_id, None)
            raise
        logger.info("ingestion_submitted", extra={"extra_fields": {"job_id": job_id}})
        with self._lock:
            return self._jobs[job_id].response()

    def submit_project(self, data: bytes, filename: str) -> IngestionStatusResponse:
        """Queue bounded static inspection of an uploaded ZIP project."""
        if len(data) > 20 * 1024 * 1024:
            raise UnsupportedInputError("ZIP uploads are limited to 20 MB.")
        job_id = uuid4().hex
        record = _JobRecord(id=job_id, original_url=f"project://{filename}", viewports=[])
        with self._lock:
            self._purge_expired_locked()
            self._check_capacity_locked()
            self._jobs[job_id] = record
        try:
            self._executor.submit(self._run_project, job_id, data)
        except RuntimeError:
            with self._lock:
                self._jobs.pop(job_id, None)
            raise
        with self._lock:
            return self._jobs[job_id].response()

    def _run_project(self, job_id: str, data: bytes) -> None:
        self._update(job_id, status="processing", progress=10, message="Checking ZIP safety")
        try:
            result, project_type, pages = inspect_project(data, job_id)
            self._update(job_id, progress=60, message="Analysing source files")
            analysis = analyse(result, input_type="project")
            unavailable_dims = {"visual_identity", "layout", "responsiveness"}
            reports = []
            prompts = []
            for report in analysis.dimensions:
                if report.dimension in unavailable_dims:
                    report = report.model_copy(
                        update={
                            "status": "partial" if report.findings else "unavailable",
                            "unavailable": [
                                *report.unavailable,
                                "Requires rendered DOM, computed styles, or viewport comparison.",
                            ],
                        }
                    )
                report = report.model_copy(
                    update={
                        "findings": [
                            finding.model_copy(update={"analysis_method": "source"})
                            for finding in report.findings
                        ]
                    }
                )
                reports.append(report)
            findings = [finding for report in reports for finding in report.findings]
            for finding in findings:
                prompt = (
                    f"Detected issue: {finding.title} in {pages[0]}. Impact: {finding.description} "
                    "Task: Update the relevant HTML/CSS source to address this finding, preserve "
                    "existing brand style, and verify keyboard and responsive behavior."
                )
                prompts.append(prompt[:1200])
            analysis = analysis.model_copy(
                update={
                    "input_type": "project",
                    "project_type": project_type,
                    "project_pages": pages,
                    "action_prompts": prompts[:30],
                    "dimensions": reports,
                    "findings": findings,
                    "data_quality": analysis.data_quality.model_copy(
                        update={
                            "notes": [
                                *analysis.data_quality.notes,
                                "Static source only. Responsive layout and computed styles "
                                "are unavailable.",
                            ]
                        }
                    ),
                }
            )
            intelligence = self._run_intelligence(job_id, result, analysis)
            analysis = DesignAnalysis.model_validate(analysis.model_dump())
            logger.info(
                "project_analysis_completed",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "input_method": "project",
                        "extraction_success": True,
                        "extracted_files": len(pages),
                        "dimensions_evaluated": len(analysis.dimensions),
                        "findings_generated": len(analysis.findings),
                        "recommendations_generated": len(intelligence.recommendations)
                        if intelligence
                        else 0,
                        "response_validation": "passed",
                        "final_status": "completed",
                    }
                },
            )
            with self._lock:
                record = self._jobs.get(job_id)
                if record is None:
                    return
                record.result, record.analysis, record.intelligence = result, analysis, intelligence
                record.status, record.progress = "completed", 100
                record.message, record.completed_at, record.updated_at = (
                    "Project analysis complete",
                    _now(),
                    _now(),
                )
        except UnsafeProject as exc:
            self._fail(job_id, "UNSUPPORTED_INPUT", str(exc))
        except Exception:  # noqa: BLE001
            logger.exception("project_analysis_failed", extra={"extra_fields": {"job_id": job_id}})
            self._fail(job_id, "ANALYSIS_UNAVAILABLE", "The project could not be analysed safely.")

    def get_status(self, job_id: str) -> IngestionStatusResponse:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Ingestion job not found.")
            return record.response()

    def get_result(self, job_id: str) -> IngestionResult:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Ingestion job not found.")
            if record.status == "failed":
                raise IngestionFailedError(
                    record.error.message if record.error else "Ingestion failed.",
                    details={"error": record.error.model_dump() if record.error else None},
                )
            if record.status != "completed" or record.result is None:
                raise IngestionNotReadyError("The ingestion has not completed yet.")
            return record.result

    def get_analysis(self, job_id: str) -> DesignAnalysis:
        """Return the design analysis built when the capture completed."""
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Ingestion job not found.")
            if record.status == "failed":
                raise IngestionFailedError(
                    record.error.message if record.error else "Ingestion failed.",
                    details={"error": record.error.model_dump() if record.error else None},
                )
            if record.status != "completed":
                raise IngestionNotReadyError("The ingestion has not completed yet.")
            if record.analysis is None:
                raise AnalysisUnavailableError(
                    "The design analysis could not be built for this capture."
                )
            return record.analysis

    def get_intelligence(self, job_id: str) -> DesignIntelligence:
        """Return the recommendations built after the analysis completed."""
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Ingestion job not found.")
            if record.status == "failed":
                raise IngestionFailedError(
                    record.error.message if record.error else "Ingestion failed.",
                    details={"error": record.error.model_dump() if record.error else None},
                )
            if record.status != "completed":
                raise IngestionNotReadyError("The ingestion has not completed yet.")
            if record.intelligence is None:
                raise IntelligenceUnavailableError(
                    "The design recommendations could not be built for this capture."
                )
            return record.intelligence

    def artifact_path(self, job_id: str, filename: str) -> Path:
        with self._lock:
            if job_id not in self._jobs:
                raise NotFoundError("Ingestion job not found.")
        if not SAFE_ARTIFACT.fullmatch(filename):
            raise NotFoundError("Artifact not found.")
        path = self._job_dir(job_id) / filename
        if not path.is_file():
            raise NotFoundError("Artifact not found.")
        return path

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    # -- worker -----------------------------------------------------------

    def _run(self, job_id: str, url: str, viewports: list[Viewport]) -> None:
        self._update(job_id, status="processing", progress=5, message="Validating the website")
        try:
            guard = self._url_guard_factory(self.settings)
            guard.resolve(url)
            self._update(job_id, progress=12, message="Opening the website")

            renderer = self._renderer_factory(self.settings)
            render = renderer.render(
                url,
                viewports,
                progress=lambda value, message: self._update(
                    job_id, progress=value, message=message
                ),
            )
            self._update(job_id, progress=75, message="Saving captures")

            result = self._build_result(job_id, url, render)
            logger.info(
                "ingestion_extraction_completed",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "input_method": "url",
                        "capture_success": True,
                        "extracted_views": len(result.captures),
                        "response_validation": "passed",
                    }
                },
            )
            analysis = self._run_analysis(job_id, result)
            intelligence = self._run_intelligence(job_id, result, analysis) if analysis else None
            with self._lock:
                record = self._jobs.get(job_id)
                if record is None:
                    return
                record.result = result
                record.analysis = analysis
                record.intelligence = intelligence
                record.status = "completed"
                record.progress = 100
                record.message = "Ingestion complete"
                record.completed_at = result.completed_at
                record.updated_at = _now()
            logger.info(
                "ingestion_response_completed",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "input_method": "url",
                        "dimensions_evaluated": len(analysis.dimensions) if analysis else 0,
                        "findings_generated": len(analysis.findings) if analysis else 0,
                        "recommendations_generated": len(intelligence.recommendations)
                        if intelligence
                        else 0,
                        "analysis_available": analysis is not None,
                        "final_status": "completed",
                    }
                },
            )
            logger.info(
                "ingestion_completed",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "views": len(render.views),
                        "duration_ms": render.duration_ms,
                    }
                },
            )
        except AppError as exc:
            self._fail(job_id, exc.code, exc.message, exc.details)
        except ValidationError as exc:
            logger.warning(
                "ingestion_validation_failed", extra={"extra_fields": {"job_id": job_id}}
            )
            self._fail(
                job_id,
                "EXTRACTION_INVALID",
                "The captured page data did not match the expected format.",
                {"errors": exc.error_count()},
            )
        except Exception:  # noqa: BLE001 - the job must always reach a final state
            logger.exception("ingestion_failed", extra={"extra_fields": {"job_id": job_id}})
            self._fail(job_id, "INTERNAL_ERROR", "The website could not be inspected.")

    def _run_analysis(self, job_id: str, result: IngestionResult) -> DesignAnalysis | None:
        """Run the design analysis. A failure leaves the capture usable."""
        self._update(job_id, progress=85, message="Analysing the design")
        try:
            return analyse(result)
        except Exception:  # noqa: BLE001 - analysis must not fail the capture
            logger.exception("analysis_failed", extra={"extra_fields": {"job_id": job_id}})
            return None

    def _run_intelligence(
        self, job_id: str, result: IngestionResult, analysis: DesignAnalysis
    ) -> DesignIntelligence | None:
        """Build recommendations. A failure leaves the findings usable."""
        self._update(job_id, progress=92, message="Preparing recommendations")
        try:
            return build_intelligence(analysis, result, provider=self._reasoning_provider)
        except Exception:  # noqa: BLE001 - intelligence must not fail the capture
            logger.exception("intelligence_failed", extra={"extra_fields": {"job_id": job_id}})
            return None

    def _build_result(
        self, job_id: str, original_url: str, render: RenderResult
    ) -> IngestionResult:
        if not render.views:
            raise RenderFailedError("The browser returned no captures.")

        job_dir = self._job_dir(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)

        captures: dict[str, CaptureInfo] = {}
        structure: dict[str, Any] = {}
        styles: dict[str, Any] = {}
        dom: dict[str, Any] = {}
        for view in render.views:
            filename = f"{view.viewport.name}.png"
            (job_dir / filename).write_bytes(view.screenshot)
            extraction = PageExtraction.model_validate(view.extraction)
            captures[view.viewport.name] = CaptureInfo(
                viewport=view.viewport,
                screenshot_url=ARTIFACT_URL.format(job_id=job_id, filename=filename),
                image_width=view.image_width,
                image_height=view.image_height,
                full_page=not view.truncated,
                truncated=view.truncated,
                document=DocumentSize(width=view.document_width, height=view.document_height),
                http_status=view.http_status,
                final_url=view.final_url,
                captured_at=view.captured_at,
            )
            structure[view.viewport.name] = extraction.structure
            styles[view.viewport.name] = extraction.styles
            dom[view.viewport.name] = extraction.dom

        primary = render.views[0]
        meta = primary.metadata
        website = PageMetadata(
            original_url=original_url,
            final_url=primary.final_url,
            canonical_url=_clean(meta.get("canonical_url")),
            title=_clean(meta.get("title")),
            description=_clean(meta.get("description")),
            language=_clean(meta.get("language")),
            charset=_clean(meta.get("charset")),
            favicon_url=_clean(meta.get("favicon_url")),
            viewport_meta=_clean(meta.get("viewport_meta")),
            theme_hint=_clean(meta.get("theme_hint")),
            http_status=primary.http_status,
            redirect_count=primary.redirect_count,
            document=DocumentSize(
                width=primary.document_width,
                height=primary.document_height,
            ),
            captured_at=primary.captured_at,
        )
        return IngestionResult(
            id=job_id,
            website=website,
            captures=captures,
            structure=structure,
            styles=styles,
            dom=dom,
            rendering=RenderingInfo(
                engine=render.engine,
                engine_version=render.engine_version,
                user_agent=render.user_agent,
                redirect_count=max((view.redirect_count for view in render.views), default=0),
                duration_ms=render.duration_ms,
                requested_at=render.requested_at,
                completed_at=render.completed_at,
            ),
            completed_at=render.completed_at,
        )

    # -- state helpers ----------------------------------------------------

    def _update(
        self,
        job_id: str,
        *,
        status: IngestionStatus | None = None,
        progress: int | None = None,
        message: str | None = None,
    ) -> None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None or record.status in {"completed", "failed"}:
                return
            if status is not None:
                record.status = status
            if progress is not None:
                record.progress = max(record.progress, min(progress, 99))
            if message is not None:
                record.message = message
            record.updated_at = _now()

    def _fail(self, job_id: str, code: str, message: str, details: object | None = None) -> None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                return
            record.status = "failed"
            record.progress = 100
            record.message = message
            record.error = IngestionErrorInfo(
                code=code,
                message=message[:500],
                details=details if isinstance(details, dict) else None,
            )
            record.updated_at = _now()
            record.completed_at = record.updated_at
        logger.info(
            "ingestion_job_failed",
            extra={"extra_fields": {"job_id": job_id, "code": code}},
        )

    def _job_dir(self, job_id: str) -> Path:
        return self._storage_root / job_id

    def _check_capacity_locked(self) -> None:
        """Refuse new jobs when the pool and its small queue are full."""
        capacity = self.settings.ingestion_max_workers + self.settings.ingestion_max_queue
        active = sum(
            1 for record in self._jobs.values() if record.status in {"queued", "processing"}
        )
        if active >= capacity:
            raise TooManyRequestsError("The analysis queue is full. Wait a moment and try again.")

    def _purge_stale_directories(self) -> None:
        """Remove old job folders left by an earlier process."""
        cutoff = time.time() - self.settings.ingestion_job_ttl_seconds
        try:
            children = list(self._storage_root.iterdir())
        except OSError:
            return
        for child in children:
            if not child.is_dir():
                continue
            try:
                if child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                continue

    def _purge_expired_locked(self) -> None:
        cutoff = _now() - timedelta(seconds=self.settings.ingestion_job_ttl_seconds)
        expired = [job_id for job_id, record in self._jobs.items() if record.updated_at < cutoff]
        for job_id in expired:
            self._jobs.pop(job_id, None)
        if expired:
            logger.info("ingestion_jobs_purged", extra={"extra_fields": {"count": len(expired)}})
            for job_id in expired:
                shutil.rmtree(self._job_dir(job_id), ignore_errors=True)

    @staticmethod
    def _default_storage_root(settings: Settings) -> Path:
        if settings.ingestion_storage_dir:
            return Path(settings.ingestion_storage_dir)
        return Path(tempfile.gettempdir()) / "degeneric" / "ingestions"


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None
