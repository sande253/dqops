"""
DQOps Airflow Timeout Handling Package.

This package contains utilities for handling timeouts in DQOps Airflow operators.
"""

try:
    from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout
except ImportError:
    handle_dqo_timeout = None

try:
    from dqops.airflow.common.tools.timeout.python_client_timeout import (
        handle_python_timeout,
    )
except ImportError:
    handle_python_timeout = None

__all__ = [
    "handle_dqo_timeout",
    "handle_python_timeout",
]

