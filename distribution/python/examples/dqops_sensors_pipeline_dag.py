"""
Example DAG: Full DQOps pipeline using Sensors.

This DAG demonstrates using Airflow sensors to:
1. Wait for the DQOps server to be reachable (DqopsConnectionSensor)
2. Run data quality checks
3. Wait for data quality to meet a threshold (DqopsDataQualitySensor)
4. Wait for a specific job to complete (DqopsJobCompletionSensor)
"""

from datetime import datetime, timedelta

try:
    from airflow import DAG
    from airflow.models import Variable
except ImportError:
    raise RuntimeError("Apache Airflow is required to run this DAG")

from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor
from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor
from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
from dqops.airflow.run_checks.dqops_run_checks_operator import DqopsRunChecksOperator
from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
    DqopsCollectStatisticsOperator,
)
from dqops.client.models.rule_severity_level import RuleSeverityLevel

DQOPS_URL = Variable.get("DQOPS_URL", default_var="http://localhost:8888/")
CONNECTION_NAME = Variable.get("DQOPS_CONNECTION", default_var="production_db")
SCHEMA_NAME = Variable.get("DQOPS_SCHEMA", default_var="public")
TABLE_NAME = Variable.get("DQOPS_TABLE", default_var="transactions")

default_args = {
    "owner": "data-quality",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="dqops_sensors_pipeline",
    description="Full DQOps pipeline using Airflow sensors",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule_interval="0 6 * * *",  # 6 AM daily
    catchup=False,
    tags=["dqops", "data-quality", "sensors", "example"],
) as dag:

    # -------------------------------------------------------------------------
    # Task 1: Wait for the DQOps server connection to be available
    # -------------------------------------------------------------------------
    wait_for_dqops_server = DqopsConnectionSensor(
        task_id="wait_for_dqops_server",
        connection_name=CONNECTION_NAME,
        base_url=DQOPS_URL,
        poke_interval=30,        # check every 30 seconds
        timeout=600,             # give up after 10 minutes
        mode="reschedule",       # free up the worker slot while waiting
    )

    # -------------------------------------------------------------------------
    # Task 2: Collect fresh column statistics
    # -------------------------------------------------------------------------
    collect_stats = DqopsCollectStatisticsOperator(
        task_id="collect_statistics",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.{TABLE_NAME}",
        base_url=DQOPS_URL,
        wait_timeout=300,
        fail_on_timeout=True,
    )

    # -------------------------------------------------------------------------
    # Task 3: Run all data quality checks
    # -------------------------------------------------------------------------
    run_checks = DqopsRunChecksOperator(
        task_id="run_checks",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.{TABLE_NAME}",
        base_url=DQOPS_URL,
        wait_timeout=600,
        fail_on_timeout=False,   # do not fail immediately on timeout
        fail_at_severity=RuleSeverityLevel.FATAL,
    )

    # -------------------------------------------------------------------------
    # Task 4: Wait for the checks job to complete (using job ID from XCom)
    # -------------------------------------------------------------------------
    wait_for_job = DqopsJobCompletionSensor(
        task_id="wait_for_checks_job",
        base_url=DQOPS_URL,
        poke_interval=15,        # check every 15 seconds
        timeout=1800,            # max 30 minutes
        mode="reschedule",
    )

    # -------------------------------------------------------------------------
    # Task 5: Assert data quality threshold is met before downstream tasks
    # -------------------------------------------------------------------------
    wait_for_quality = DqopsDataQualitySensor(
        task_id="wait_for_data_quality",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_name=TABLE_NAME,
        base_url=DQOPS_URL,
        min_severity="warning",  # only accept VALID results
        poke_interval=60,        # check every 60 seconds
        timeout=3600,            # max 1 hour
        mode="reschedule",
    )

    # -------------------------------------------------------------------------
    # DAG dependency chain
    # -------------------------------------------------------------------------
    wait_for_dqops_server >> collect_stats >> run_checks >> wait_for_job >> wait_for_quality

