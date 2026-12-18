"""Tests for background job orchestration."""

from threading import Event
import pytest

from PyMieSimX.gui import jobs as jobs_module
from PyMieSimX.gui.jobs import ExperimentJobManager


def test_background_job_manager_tracks_completion(monkeypatch):
    monkeypatch.setattr(jobs_module, "execute_experiment", lambda **_kwargs: {"row_count": 2, "rows": []})
    manager = ExperimentJobManager(max_workers=1)

    job_id = manager.submit(request=None)
    snapshot = manager.snapshot(job_id)
    assert snapshot is not None

    future = manager._jobs[job_id].future
    assert future is not None
    future.result(timeout=2)
    completed = manager.snapshot(job_id)
    assert completed is not None
    assert completed["status"] == "succeeded"
    assert completed["result"]["row_count"] == 2
    manager._executor.shutdown(wait=True)

def test_scan_queue_rejects_new_work_at_capacity(monkeypatch):
    """Free a queued slot by cancelling a pending scan."""
    release_worker = Event()
    monkeypatch.setattr(jobs_module, "MAX_ACTIVE_JOBS", 2)
    monkeypatch.setattr(jobs_module, "execute_experiment", lambda **_: release_worker.wait(5) and {"row_count": 0})
    manager = ExperimentJobManager(max_workers=1)
    try:
        manager.submit(request=None)
        queued = manager.submit(request=None)
        with pytest.raises(jobs_module.ExperimentQueueFull):
            manager.submit(request=None)
        assert manager.cancel(queued)
        assert manager.submit(request=None)
    finally:
        release_worker.set()
        manager._executor.shutdown(wait=True)
