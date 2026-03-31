"""
DQOps Airflow Sensors Package.

This package contains Airflow sensors for monitoring DQOps job status
and data quality conditions.

Sensors:
- DqopsJobCompletionSensor: Waits for a DQOps job to complete
- DqopsDataQualitySensor: Waits for data quality to meet threshold
- DqopsConnectionSensor: Waits for a connection to be available
"""

from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor
from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor

__all__ = [
    "DqopsJobCompletionSensor",
    "DqopsDataQualitySensor",
    "DqopsConnectionSensor",
]

