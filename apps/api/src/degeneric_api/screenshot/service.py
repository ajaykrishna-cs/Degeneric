"""Screenshot jobs: validation, storage and the analysis worker.

A screenshot is validated and re-encoded before a job exists, so a bad upload
gets an immediate 4xx and never reaches the worker. The job then runs in the
same in-process thread pool model as ingestion: no queue, no database, and
files in a temporary directory that expire with the job.
"""

from __future__ import annotations

import logging
import re
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from degeneric_schemas import (
    DesignAnalysis,
    DesignIntelligence,
    IngestionErrorInfo,
    IngestionStatus,
    InputRef,
    ScreenshotAsset,
    ScreenshotReport,
    ScreenshotStatusResponse,
)

from degeneric_api.actions import build_action_plan
from degeneric_api.config import Settings
from degeneric_api.core.errors import (
    AppError,
    NotFoundError,
    ScreenshotNotReadyError,
    ScreenshotUnavailableError,
    TooManyRequestsError,
)
from degeneric_api.intelligence import build_intelligence
from degeneric_api.intelligence.providers import ReasoningProvider
from degeneric_api.screenshot.image import ScreenshotImage, load_screenshot
from degeneric_api.screenshot.orchestrator import analyse_screenshot

logger = logging.getLogger(__name__)

IMAGE_FILENAME = "image.png"
REPORT_URL = "/api/v1/screenshots/{job_id}/report"
IMAGE_URL = "/api/v1/screenshots/{job_id}/image"
SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


def _now() -> datetime:
    return datetime.now(UTC)


def _display_name(filename: str) -> str:
    """A display-only name. It is never used as a path."""
    cleaned = SAFE_NAME.sub("_", Path(filename).name).strip(" .")
    return (cleaned or "screenshot.png")[:200]


@dataclass
class _ShotRecord:
    """Mutable job state, read and written under the service lock."""

    id: str
    filename: str
    status: IngestionStatus = "queued"
    progress: int = 0
    message: str = "Queued"
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
    completed_at: datetime | None = None
    error: IngestionErrorInfo | None = None
    asset: ScreenshotAsset | None = None
    analysis: DesignAnalysis | None = None
    intelligence: DesignIntelligence | None = None

    def response(self) -> ScreenshotStatusResponse:
        return ScreenshotStatusResponse(
            id=self.id,
            status=self.status,
            progress=self.progress,
            message=self.message,
            filename=self.filename,
            created_at=self.created_at,
            updated_at=self.updated_at,
            completed_at=self.completed_at,
            error=self.error,
            report_url=(REPORT_URL.format(job_id=self.id) if self.status == "completed" else None),
        )


class ScreenshotService:
    """Accept images, analyse them and keep the report until it expires."""

    def __init__(
        self,
        settings: Settings,
        storage_root: Path | None = None,
        reasoning_provider: ReasoningProvider | None = None,
    ) -> None:
        self.settings = settings
        self._reasoning_provider = reasoning_provider
        self._jobs: dict[str, _ShotRecord] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(
            max_workers=settings.screenshot_max_workers,
            thread_name_prefix="screenshot",
        )
        self._storage_root = storage_root or self._default_storage_root(settings)
        self._storage_root.mkdir(parents=True, exist_ok=True)
        self._purge_stale_directories()
        self._closed = False

    # -- public API -------------------------------------------------------

    def submit(self, filename: str, data: bytes) -> ScreenshotStatusResponse:
        """Validate one upload and queue its analysis.

        Decoding happens here, before the response, so an unsupported or
        corrupted image is refused with its own error code instead of
        appearing as a failed job.
        """
        with self._lock:
            self._purge_expired_locked()
            self._check_capacity_locked()
        name = _display_name(filename)
        loaded = load_screenshot(
            data,
            max_bytes=self.settings.screenshot_max_mb * 1024 * 1024,
            max_width=self.settings.screenshot_max_width,
            max_height=self.settings.screenshot_max_height,
            max_pixels=self.settings.screenshot_max_pixels,
        )
        job_id = uuid4().hex
        job_dir = self._job_dir(job_id)
        job_dir.mkdir(parents=True, exist_ok=True)
        # The stored file is the re-encoded PNG, never the uploaded bytes.
        (job_dir / IMAGE_FILENAME).write_bytes(loaded.png)

        record = _ShotRecord(
            id=job_id,
            filename=name,
            status="processing",
            progress=35,
            message="Image checked",
        )
        record.asset = ScreenshotAsset(
            filename=name,
            media_type=loaded.media_type,
            width=loaded.width,
            height=loaded.height,
            bytes=len(loaded.png),
            image_url=IMAGE_URL.format(job_id=job_id),
            uploaded_at=record.created_at,
        )
        try:
            with self._lock:
                self._purge_expired_locked()
                self._check_capacity_locked()
                self._jobs[job_id] = record
            self._executor.submit(self._run, job_id, loaded)
        except TooManyRequestsError:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise
        except RuntimeError:
            with self._lock:
                self._jobs.pop(job_id, None)
            shutil.rmtree(job_dir, ignore_errors=True)
            raise
        logger.info("screenshot_submitted", extra={"extra_fields": {"job_id": job_id}})
        with self._lock:
            return self._jobs[job_id].response()

    def get_status(self, job_id: str) -> ScreenshotStatusResponse:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Screenshot job not found.")
            return record.response()

    def get_report(self, job_id: str) -> ScreenshotReport:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None:
                raise NotFoundError("Screenshot job not found.")
            if record.status == "failed":
                raise ScreenshotUnavailableError(
                    record.error.message if record.error else "The screenshot analysis failed.",
                    details={"error": record.error.model_dump() if record.error else None},
                )
            if record.status != "completed":
                raise ScreenshotNotReadyError("The screenshot analysis has not completed yet.")
            if record.analysis is None or record.asset is None:
                raise ScreenshotUnavailableError("No analysis could be built for this screenshot.")
            report = ScreenshotReport(
                id=record.id,
                input=InputRef(type="screenshot", label=record.filename),
                asset=record.asset,
                analysis=record.analysis,
                intelligence=record.intelligence,
                action_plan=build_action_plan(
                    record.analysis,
                    record.intelligence,
                    input_type="screenshot",
                ),
                limitations=_limitations(record.analysis),
                generated_at=record.analysis.generated_at,
            )
            logger.info(
                "screenshot_report_serialized",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "input_method": "screenshot",
                        "findings_generated": len(report.analysis.findings),
                        "recommendations_generated": len(report.intelligence.recommendations)
                        if report.intelligence
                        else 0,
                        "response_validation": "passed",
                        "final_status": "completed",
                    }
                },
            )
            return report

    def image_path(self, job_id: str) -> Path:
        with self._lock:
            if job_id not in self._jobs:
                raise NotFoundError("Screenshot job not found.")
        path = self._job_dir(job_id) / IMAGE_FILENAME
        if not path.is_file():
            raise NotFoundError("Screenshot image not found.")
        return path

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    # -- worker -----------------------------------------------------------

    def _run(self, job_id: str, loaded: ScreenshotImage) -> None:
        try:
            self._update(job_id, progress=60, message="Measuring the image")
            analysis = analyse_screenshot(loaded, job_id=job_id)
            self._update(job_id, progress=85, message="Preparing recommendations")
            intelligence = self._intelligence(analysis)
            logger.info(
                "screenshot_response_ready",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "input_method": "screenshot",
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
                record.analysis = analysis
                record.intelligence = intelligence
                record.status = "completed"
                record.progress = 100
                record.message = "Analysis complete"
                record.completed_at = _now()
                record.updated_at = record.completed_at
            logger.info(
                "screenshot_completed",
                extra={
                    "extra_fields": {
                        "job_id": job_id,
                        "findings": len(analysis.findings),
                    }
                },
            )
        except AppError as exc:
            self._fail(job_id, exc.code, exc.message, exc.details)
        except Exception:  # noqa: BLE001 - the job must always reach a final state
            logger.exception("screenshot_failed", extra={"extra_fields": {"job_id": job_id}})
            self._fail(job_id, "INTERNAL_ERROR", "The screenshot could not be analysed.")

    def _intelligence(self, analysis: DesignAnalysis) -> DesignIntelligence | None:
        """Recommendations are optional: the findings stay usable without them."""
        try:
            return build_intelligence(analysis, result=None, provider=self._reasoning_provider)
        except Exception:  # noqa: BLE001 - intelligence must not fail the analysis
            logger.exception("screenshot_intelligence_failed")
            return None

    # -- state helpers ----------------------------------------------------

    def _update(
        self,
        job_id: str,
        *,
        progress: int | None = None,
        message: str | None = None,
    ) -> None:
        with self._lock:
            record = self._jobs.get(job_id)
            if record is None or record.status in {"completed", "failed"}:
                return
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
            "screenshot_job_failed",
            extra={"extra_fields": {"job_id": job_id, "code": code}},
        )

    def _job_dir(self, job_id: str) -> Path:
        return self._storage_root / job_id

    def _check_capacity_locked(self) -> None:
        """Refuse new jobs when the pool and its small queue are full."""
        capacity = self.settings.screenshot_max_workers + self.settings.screenshot_max_queue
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
        for job_id in expired:
            shutil.rmtree(self._job_dir(job_id), ignore_errors=True)

    @staticmethod
    def _default_storage_root(settings: Settings) -> Path:
        if settings.ingestion_storage_dir:
            return Path(settings.ingestion_storage_dir) / "screenshots"
        return Path(tempfile.gettempdir()) / "degeneric" / "screenshots"


def _limitations(analysis: DesignAnalysis) -> list[str]:
    """Limits that always apply to an image-only report."""
    limitations = [
        "Only the uploaded image was analysed. No HTML, DOM or CSS was read.",
        "Type sizes are image pixels. A high-resolution screenshot shows larger numbers.",
        "Text and background colours, and therefore contrast, are estimated from pixels.",
        "Alt text, ARIA, keyboard order and link behaviour cannot be checked from an image.",
        "A screenshot shows one moment and one viewport. Behaviour on other screens is unknown.",
    ]
    if analysis.summary.total == 0:
        limitations.append(
            "No measurable problem was found in the image, which does not mean the page is good."
        )
    return limitations
