"""
DQOps Airflow Tools Package.

This package contains utility functions and tools used by DQOps Airflow operators.
"""

# Import tools with error handling for when dependencies aren't installed
try:
    from dqops.airflow.common.tools.client_creator import create_client
except ImportError:
    create_client = None

try:
    from dqops.airflow.common.tools.url_resolver import extract_base_url
except ImportError:
    extract_base_url = None

try:
    from dqops.airflow.common.tools.server_response_verifier import (
        verify_server_response_correctness,
    )
except ImportError:
    verify_server_response_correctness = None

try:
    from dqops.airflow.common.tools.rule_severity_level_utility import (
        get_severity_value_from_rule_severity,
        get_severity_value_from_check_result,
    )
except ImportError:
    get_severity_value_from_rule_severity = None
    get_severity_value_from_check_result = None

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
    "create_client",
    "extract_base_url",
    "verify_server_response_correctness",
    "get_severity_value_from_rule_severity",
    "get_severity_value_from_check_result",
    "detect_backend_version",
    "is_python_backend",
    "is_java_backend",
    "get_backend_info",
]
