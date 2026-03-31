"""
DQOps Airflow Exceptions Package.

This package contains custom exceptions used by DQOps Airflow operators
to handle various error conditions.
"""

try:
    from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
        DqopsDataQualityIssueDetectedException,
    )
except ImportError:
    DqopsDataQualityIssueDetectedException = None

try:
    from dqops.airflow.common.exceptions.dqops_empty_response_exception import (
        DqopsEmptyResponseException,
    )
except ImportError:
    DqopsEmptyResponseException = None

try:
    from dqops.airflow.common.exceptions.dqops_internal_server_error_exception import (
        DqopsInternalServerErrorException,
    )
except ImportError:
    DqopsInternalServerErrorException = None

try:
    from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
        DqopsJobFailedException,
    )
except ImportError:
    DqopsJobFailedException = None

try:
    from dqops.airflow.common.exceptions.dqops_timeout_exception import (
        DqopsTimeoutException,
    )
except ImportError:
    DqopsTimeoutException = None

try:
    from dqops.airflow.common.exceptions.dqops_unfinished_job_exception import (
        DqopsUnfinishedJobException,
    )
except ImportError:
    DqopsUnfinishedJobException = None

__all__ = [
    "DqopsDataQualityIssueDetectedException",
    "DqopsEmptyResponseException",
    "DqopsInternalServerErrorException",
    "DqopsJobFailedException",
    "DqopsTimeoutException",
    "DqopsUnfinishedJobException",
]

