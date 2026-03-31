"""
DQOps Airflow Integration Package.

This package provides Apache Airflow operators and sensors for integrating with DQOps
data quality platform. It supports both Java and Python backends.

Operators:
- DqopsRunChecksOperator: Run data quality checks
- DqopsRunMonitoringChecksOperator: Run monitoring checks
- DqopsRunProfilingChecksOperator: Run profiling checks
- DqopsRunPartitionedChecksOperator: Run partitioned checks
- DqopsCollectStatisticsOperator: Collect table statistics
- DqopsTableImportOperator: Import table metadata
- DqopsAssertTableStatusOperator: Assert table data quality status
- DqopsWaitForJobOperator: Wait for a DQOps job to complete

Sensors:
- DqopsJobCompletionSensor: Wait for job completion
- DqopsDataQualitySensor: Wait for data quality threshold
- DqopsConnectionSensor: Wait for connection availability
"""

# Operators - with defensive imports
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

try:
    from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
        DqopsCollectStatisticsOperator,
    )
except ImportError:
    DqopsCollectStatisticsOperator = None

try:
    from dqops.airflow.table_import.dqops_table_import_operator import (
        DqopsTableImportOperator,
    )
except ImportError:
    DqopsTableImportOperator = None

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

try:
    from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
        DqopsWaitForJobOperator,
    )
except ImportError:
    DqopsWaitForJobOperator = None

# Sensors
try:
    from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
except ImportError:
    DqopsJobCompletionSensor = None

try:
    from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor
except ImportError:
    DqopsDataQualitySensor = None

try:
    from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor
except ImportError:
    DqopsConnectionSensor = None

# Backend detection utilities
try:
    from dqops.airflow.common.tools.backend_detector import (
        detect_backend_version,
        is_python_backend,
        is_java_backend,
        get_backend_info,
    )
except ImportError:
    detect_backend_version = None
    is_python_backend = None
    is_java_backend = None
    get_backend_info = None

__all__ = [
    # Operators
    "DqopsRunChecksOperator",
    "DqopsRunMonitoringChecksOperator",
    "DqopsRunProfilingChecksOperator",
    "DqopsRunPartitionedChecksOperator",
    "DqopsCollectStatisticsOperator",
    "DqopsTableImportOperator",
    "DqopsAssertTableStatusOperator",
    "DqopsAssertMonitoringTableStatusOperator",
    "DqopsAssertProfilingTableStatusOperator",
    "DqopsAssertPartitionedTableStatusOperator",
    "DqopsWaitForJobOperator",
    # Sensors
    "DqopsJobCompletionSensor",
    "DqopsDataQualitySensor",
    "DqopsConnectionSensor",
    # Utilities
    "detect_backend_version",
    "is_python_backend",
    "is_java_backend",
    "get_backend_info",
]
