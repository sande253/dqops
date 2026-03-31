"""
DQOps Airflow Run Checks Package.

This package contains operators for running data quality checks in DQOps.
"""

try:
    from dqops.airflow.run_checks.dqops_run_checks_operator import DqopsRunChecksOperator
except ImportError:
    DqopsRunChecksOperator = None

try:
    from dqops.airflow.run_checks.dqops_run_monitoring_checks_operator import (
        DqopsRunMonitoringChecksOperator,
    )
except ImportError:
    DqopsRunMonitoringChecksOperator = None

try:
    from dqops.airflow.run_checks.dqops_run_profiling_checks_operator import (
        DqopsRunProfilingChecksOperator,
    )
except ImportError:
    DqopsRunProfilingChecksOperator = None

try:
    from dqops.airflow.run_checks.dqops_run_partitioned_checks_operator import (
        DqopsRunPartitionedChecksOperator,
    )
except ImportError:
    DqopsRunPartitionedChecksOperator = None

__all__ = [
    "DqopsRunChecksOperator",
    "DqopsRunMonitoringChecksOperator",
    "DqopsRunProfilingChecksOperator",
    "DqopsRunPartitionedChecksOperator",
]

