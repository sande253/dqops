from __future__ import annotations

"""
Parallel execution engine for DQOps Python.

Runs multiple checks (or multiple table jobs) concurrently using a
ThreadPoolExecutor, then merges results.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ..models.core import CheckResultSummary, SingleCheckResult

logger = logging.getLogger(__name__)

# Default degree of parallelism — can be overridden via env var DQOPS_MAX_WORKERS
import os
_DEFAULT_WORKERS = int(os.getenv("DQOPS_MAX_WORKERS", "8"))


def run_checks_parallel(
    checks: Iterable[str],
    run_one: Callable[[str], SingleCheckResult],
    max_workers: int = _DEFAULT_WORKERS,
) -> CheckResultSummary:
    """
    Execute a list of checks concurrently and aggregate into a summary.

    Parameters
    ----------
    checks : Iterable[str]
        Check identifiers to run (e.g. ``["volume.row_count", "nullness.null_percent"]``).
    run_one : Callable[[str], SingleCheckResult]
        Function that executes a single check and returns a result.
    max_workers : int
        Thread-pool size. Defaults to ``DQOPS_MAX_WORKERS`` env var or 8.

    Returns
    -------
    CheckResultSummary
    """
    check_list = list(checks)
    summary = CheckResultSummary()

    if not check_list:
        return summary

    # Use single thread for tiny jobs to avoid overhead
    if len(check_list) == 1:
        try:
            summary.add(run_one(check_list[0]))
        except Exception as exc:
            summary.add(SingleCheckResult(
                check_name=check_list[0], severity="execution_error",
                passed=False, metrics={}, message=str(exc)))
        return summary

    actual_workers = min(max_workers, len(check_list))
    futures: Dict[Any, str] = {}

    with ThreadPoolExecutor(max_workers=actual_workers, thread_name_prefix="dqops-check") as pool:
        for chk in check_list:
            fut = pool.submit(_safe_run, run_one, chk)
            futures[fut] = chk

        for fut in as_completed(futures):
            chk_name = futures[fut]
            try:
                result = fut.result()
                summary.add(result)
            except Exception as exc:
                logger.warning("Parallel check %s raised unexpectedly: %s", chk_name, exc)
                summary.add(SingleCheckResult(
                    check_name=chk_name, severity="execution_error",
                    passed=False, metrics={}, message=str(exc)))

    return summary


def run_tables_parallel(
    tasks: Iterable[Tuple[str, Callable[[], Dict[str, Any]]]],
    max_workers: int = _DEFAULT_WORKERS,
) -> List[Dict[str, Any]]:
    """
    Run multiple full table check jobs concurrently.

    Parameters
    ----------
    tasks : Iterable of (label, callable)
        Each tuple is ``(table_label, fn)`` where *fn* is a zero-argument
        callable that returns a job result dict.
    max_workers : int

    Returns
    -------
    List of job result dicts (one per table).
    """
    task_list = list(tasks)
    results: List[Dict[str, Any]] = []

    if not task_list:
        return results

    actual_workers = min(max_workers, len(task_list))
    futures: Dict[Any, str] = {}

    with ThreadPoolExecutor(max_workers=actual_workers, thread_name_prefix="dqops-table") as pool:
        for label, fn in task_list:
            fut = pool.submit(fn)
            futures[fut] = label

        for fut in as_completed(futures):
            label = futures[fut]
            try:
                results.append(fut.result())
            except Exception as exc:
                logger.error("Table job %s failed: %s", label, exc)
                results.append({"table": label, "status": "failed", "error": str(exc)})

    return results


# ------------------------------------------------------------------ #
# Helpers                                                             #
# ------------------------------------------------------------------ #

def _safe_run(fn: Callable[[str], SingleCheckResult], chk: str) -> SingleCheckResult:
    """Wrap run_one so exceptions become execution_error results."""
    try:
        return fn(chk)
    except Exception as exc:
        return SingleCheckResult(
            check_name=chk,
            severity="execution_error",
            passed=False,
            metrics={},
            message=str(exc),
        )

