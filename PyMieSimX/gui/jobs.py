"""Bounded in-process background jobs for expensive dashboard calculations."""


from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
from threading import Lock
from uuid import uuid4

from PyMieSimX.gui import usage_metrics
from PyMieSimX.gui.models import ExperimentResult, JobSnapshot
from PyMieSimX.gui.computation import PreparedExperiment, execute_experiment


LOGGER = logging.getLogger(__name__)
MAX_RETAINED_JOBS = 32
MAX_ACTIVE_JOBS = 8
RESULT_RETENTION = timedelta(minutes=15)


class ExperimentQueueFull(RuntimeError):
    """Raised when all scan slots are occupied."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class _Job:
    job_id: str
    status: str = "pending"
    result: ExperimentResult | None = None
    error: str | None = None
    submitted_at: str = field(default_factory=_now)
    started_at: str | None = None
    finished_at: str | None = None
    future: Future | None = None


class ExperimentJobManager:
    """Submit and inspect bounded experiment jobs without blocking the HTTP request."""

    def __init__(self, *, max_workers: int = 1) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="pymiesimx-worker")
        self._jobs: dict[str, _Job] = {}
        self._lock = Lock()

    def submit(self, *, request: PreparedExperiment) -> str:
        """Submit one experiment and return its opaque job identifier."""
        job = _Job(job_id=uuid4().hex)
        with self._lock:
            active_jobs = sum(job.status in {"pending", "running"} for job in self._jobs.values())
            if active_jobs >= MAX_ACTIVE_JOBS:
                raise ExperimentQueueFull("The scan queue is full. Try again shortly.")
            self._prune_locked(reserve_slot=True)
            job.future = self._executor.submit(self._run, job.job_id, request)
            self._jobs[job.job_id] = job
        LOGGER.info("Submitted experiment job_id=%s queued_jobs=%d", job.job_id, len(self._jobs))
        return job.job_id

    def snapshot(self, job_id: str | None) -> JobSnapshot | None:
        """Return a JSON-safe snapshot of a job."""
        if not job_id:
            return None
        with self._lock:
            self._prune_locked()
            job = self._jobs.get(job_id)
            if job is None:
                return None
            return {
                "job_id": job.job_id,
                "status": job.status,
                "result": job.result,
                "error": job.error,
                "submitted_at": job.submitted_at,
                "started_at": job.started_at,
                "finished_at": job.finished_at,
            }

    def cancel(self, job_id: str | None) -> bool:
        """Cancel a queued job when it has not started yet."""
        if not job_id:
            return False
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.future is None or not job.future.cancel():
                return False
            job.status = "cancelled"
            job.finished_at = _now()
        LOGGER.info("Cancelled experiment job_id=%s", job_id)
        return True

    def _run(self, job_id: str, request: PreparedExperiment) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.status = "running"
            job.started_at = _now()
        LOGGER.info("Started experiment job_id=%s", job_id)
        try:
            result = execute_experiment(request=request)
        except Exception as error:  # noqa: BLE001 - job boundary must retain failure state
            with self._lock:
                job = self._jobs[job_id]
                job.status = "failed"
                job.error = str(error)
                job.finished_at = _now()
            LOGGER.exception("Experiment job failed job_id=%s", job_id)
            return

        with self._lock:
            job = self._jobs[job_id]
            job.status = "succeeded"
            job.result = result
            job.finished_at = _now()
        # Count a successful scan once, even when the client polls repeatedly or disconnects.
        try:
            usage_metrics.record_experiment_run()
        except Exception:
            LOGGER.exception("Failed to record PyMieSimX experiment-run metric.")
        LOGGER.info("Finished experiment job_id=%s rows=%d", job_id, result.get("row_count", 0))

    def _prune_locked(self, *, reserve_slot: bool = False) -> None:
        cutoff = (datetime.now(timezone.utc) - RESULT_RETENTION).isoformat()
        completed = sorted(
            (job for job in self._jobs.values() if job.finished_at is not None),
            key=lambda job: job.finished_at or "",
        )
        excess = max(0, len(self._jobs) - MAX_RETAINED_JOBS + int(reserve_slot))
        for index, job in enumerate(completed):
            if index < excess or (job.finished_at or "") <= cutoff:
                self._jobs.pop(job.job_id, None)



experiment_jobs = ExperimentJobManager()


__all__ = ["ExperimentJobManager", "experiment_jobs"]
