"""
DQOps Airflow Collect Statistics Package.

This package contains operators for collecting table statistics in DQOps.
"""

try:
    from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
        DqopsCollectStatisticsOperator,
    )
except ImportError:
    DqopsCollectStatisticsOperator = None

__all__ = [
    "DqopsCollectStatisticsOperator",
]

