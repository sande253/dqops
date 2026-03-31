"""
DQOps Airflow Wait For Job Package.

This package contains operators for waiting on DQOps jobs to complete.
"""

try:
    from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
        DqopsWaitForJobOperator,
    )
except ImportError:
    DqopsWaitForJobOperator = None

__all__ = [
    "DqopsWaitForJobOperator",
]

