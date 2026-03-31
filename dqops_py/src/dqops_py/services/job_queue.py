from __future__ import annotations

"""
Async Job Queue for DQOps Python.

Provides a thread-pool-backed job queue that mirrors the Java JobsController
async API: submit a job, get a jobId, poll for status, cancel a job.
"""

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, Future
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobRecord:
    """Holds state for a single async job."""

    def __init__(self, job_id: str, job_type: str, params: dict):
        self.job_id: str = job_id
        self.job_type: str = job_type
        self.params: dict = params
        self.status: JobStatus = JobStatus.QUEUED
        self.created_at: datetime = datetime.now(timezone.utc)
        self.started_at: Optional[datetime] = None
        self.finished_at: Optional[datetime] = None
        self.result: Optional[Any] = None
        self.error: Optional[str] = None
        self._future: Optional[Future] = None
        self._lock = threading.Lock()

    def to_dict(self) -> dict:
        return {
            "jobId": {"jobId": self.job_id, "createdAt": self.created_at.isoformat() + "Z"},
            "job_type": self.job_type,
            "status": self.status.value,
            "created_at": self.created_at.isoformat() + "Z",
            "started_at": self.started_at.isoformat() + "Z" if self.started_at else None,
            "finished_at": self.finished_at.isoformat() + "Z" if self.finished_at else None,
            "result": self.result,
            "error": self.error,
            "params": self.params,
        }

    def cancel(self) -> bool:
        with self._lock:
            if self.status == JobStatus.QUEUED and self._future:
                cancelled = self._future.cancel()
                if cancelled:
                    self.status = JobStatus.CANCELLED
                    self.finished_at = datetime.now(timezone.utc)
                return cancelled
            return False


class JobQueue:
    """
    Thread-pool-backed job queue.

    Maintains an in-memory registry of all jobs (up to *max_history*).
    Workers are drawn from a shared ThreadPoolExecutor.
    """

    _instance: Optional["JobQueue"] = None
    _instance_lock = threading.Lock()

    def __init__(self, max_workers: int = 4, max_history: int = 1000):
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="dqops-job")
        self._jobs: Dict[str, JobRecord] = {}
        self._lock = threading.Lock()
        self._max_history = max_history

    # ------------------------------------------------------------------ #
    # Singleton accessor                                                   #
    # ------------------------------------------------------------------ #
    @classmethod
    def get_instance(cls) -> "JobQueue":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #
    def submit(self, job_type: str, fn: Callable[[], Any], params: dict,
               job_business_key: Optional[str] = None) -> JobRecord:
        """
        Submit a callable to the job queue.

        Parameters
        ----------
        job_type : str
            Human-readable type label (e.g. ``"run_checks"``).
        fn : Callable
            Zero-argument callable to execute in the thread pool.
        params : dict
            Snapshot of the job parameters (stored in the record, not used
            by the executor).
        job_business_key : str, optional
            Caller-supplied unique key. When provided, any existing job with
            the same key is returned instead of submitting a duplicate.

        Returns
        -------
        JobRecord
        """
        if job_business_key:
            existing = self.find_by_business_key(job_business_key)
            if existing and existing.status in (JobStatus.QUEUED, JobStatus.RUNNING):
                return existing

        job_id = job_business_key or str(uuid.uuid4())
        record = JobRecord(job_id=job_id, job_type=job_type, params=params)

        with self._lock:
            # Evict oldest records when history is full
            if len(self._jobs) >= self._max_history:
                oldest = sorted(
                    (j for j in self._jobs.values() if j.status not in (JobStatus.QUEUED, JobStatus.RUNNING)),
                    key=lambda j: j.created_at,
                )
                for old in oldest[:max(1, len(self._jobs) - self._max_history + 1)]:
                    del self._jobs[old.job_id]

            self._jobs[job_id] = record

        future = self._executor.submit(self._run, record, fn)
        record._future = future
        return record

    def get(self, job_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(job_id)

    def find_by_business_key(self, key: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(key)

    def list_jobs(self, limit: int = 100, job_type: Optional[str] = None,
                  status: Optional[str] = None) -> list:
        with self._lock:
            jobs = list(self._jobs.values())
        if job_type:
            jobs = [j for j in jobs if j.job_type == job_type]
        if status:
            jobs = [j for j in jobs if j.status.value == status]
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return [j.to_dict() for j in jobs[:limit]]

    def cancel(self, job_id: str) -> bool:
        record = self.get(job_id)
        if not record:
            return False
        return record.cancel()

    # Aliases matching Java JobsController naming convention
    def get_job(self, job_id: str) -> Optional[JobRecord]:
        """Alias for get() — matches Java JobsController.getJob()."""
        return self.get(job_id)

    def cancel_job(self, job_id: str) -> bool:
        """Alias for cancel() — matches Java JobsController.cancelJob()."""
        return self.cancel(job_id)

    def get_job_changes_since(self, sequence_number: int) -> list:
        """Return all jobs whose sequence number is greater than the given value.
        Mirrors Java JobsController.getJobChangesSince()."""
        with self._lock:
            jobs = list(self._jobs.values())
        # Use enumeration index as a simple sequence approximation
        result = []
        for i, job in enumerate(sorted(jobs, key=lambda j: j.created_at)):
            if i >= sequence_number:
                result.append(job.to_dict())
        return result

    def wait_for_job(self, job_id: str, timeout_seconds: float = 300.0) -> Optional[dict]:
        """Block until job completes or timeout, then return the job dict.
        Mirrors Java JobsController.waitForJob()."""
        import time
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            record = self.get(job_id)
            if not record:
                return None
            if record.status in (JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED):
                return record.to_dict()
            time.sleep(0.5)
        return self.get(job_id).to_dict() if self.get(job_id) else None

    def shutdown(self, wait: bool = False) -> None:
        self._executor.shutdown(wait=wait)

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _run(record: JobRecord, fn: Callable[[], Any]) -> None:
        with record._lock:
            if record.status == JobStatus.CANCELLED:
                return
            record.status = JobStatus.RUNNING
            record.started_at = datetime.now(timezone.utc)

        try:
            result = fn()
            with record._lock:
                record.status = JobStatus.SUCCEEDED
                record.result = result
        except Exception as exc:
            logger.exception("Job %s failed: %s", record.job_id, exc)
            with record._lock:
                record.status = JobStatus.FAILED
                record.error = str(exc)
        finally:
            with record._lock:
                record.finished_at = datetime.now(timezone.utc)

