"""
DQOps Airflow Table Status Package.

This package contains operators for asserting table data quality status in DQOps.
"""

try:
    from dqops.airflow.table_status.dqops_assert_table_status_operator import (
        DqopsAssertTableStatusOperator,
    )
except ImportError:
    DqopsAssertTableStatusOperator = None

try:
    from dqops.airflow.table_status.dqops_assert_monitoring_table_status_operator import (
        DqopsAssertMonitoringTableStatusOperator,
    )
except ImportError:
    DqopsAssertMonitoringTableStatusOperator = None

try:
    from dqops.airflow.table_status.dqops_assert_profiling_table_status_operator import (
        DqopsAssertProfilingTableStatusOperator,
    )
except ImportError:
    DqopsAssertProfilingTableStatusOperator = None

try:
    from dqops.airflow.table_status.dqops_assert_partitioned_table_status_operator import (
        DqopsAssertPartitionedTableStatusOperator,
    )
except ImportError:
    DqopsAssertPartitionedTableStatusOperator = None

__all__ = [
    "DqopsAssertTableStatusOperator",
    "DqopsAssertMonitoringTableStatusOperator",
    "DqopsAssertProfilingTableStatusOperator",
    "DqopsAssertPartitionedTableStatusOperator",
]

