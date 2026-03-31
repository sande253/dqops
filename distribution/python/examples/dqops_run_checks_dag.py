"""
Example DAG: Run DQOps data quality checks on a production database.

This DAG demonstrates using DqopsRunChecksOperator to run all checks
on a specific table and assert the results meet a quality threshold.

Usage:
    1. Set the DQOPS_URL Airflow Variable (default: http://localhost:8888/)
    2. Set DQOPS_CONNECTION, DQOPS_SCHEMA, DQOPS_TABLE Airflow Variables
    3. Deploy to your Airflow DAGs folder
"""

from datetime import datetime, timedelta

try:
    from airflow import DAG
    from airflow.models import Variable
except ImportError:
    raise RuntimeError("Apache Airflow is required to run this DAG")

from dqops.airflow.run_checks.dqops_run_checks_operator import DqopsRunChecksOperator
from dqops.airflow.run_checks.dqops_run_monitoring_checks_operator import (
    DqopsRunMonitoringChecksOperator,
)
from dqops.airflow.run_checks.dqops_run_profiling_checks_operator import (
    DqopsRunProfilingChecksOperator,
)
from dqops.airflow.table_status.dqops_assert_monitoring_table_status_operator import (
    DqopsAssertMonitoringTableStatusOperator,
)
from dqops.airflow.table_status.dqops_assert_profiling_table_status_operator import (
    DqopsAssertProfilingTableStatusOperator,
)
from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
    DqopsCollectStatisticsOperator,
)
from dqops.client.models.rule_severity_level import RuleSeverityLevel

# ---------------------------------------------------------------------------
# Configuration — reads from Airflow Variables or falls back to defaults
# ---------------------------------------------------------------------------
DQOPS_URL = Variable.get("DQOPS_URL", default_var="http://localhost:8888/")
CONNECTION_NAME = Variable.get("DQOPS_CONNECTION", default_var="production_db")
SCHEMA_NAME = Variable.get("DQOPS_SCHEMA", default_var="public")
TABLE_NAME = Variable.get("DQOPS_TABLE", default_var="orders")

default_args = {
    "owner": "data-quality",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": True,
    "email_on_retry": False,
}

with DAG(
    dag_id="dqops_run_checks_example",
    description="Run DQOps data quality checks on the orders table",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule_interval="@daily",
    catchup=False,
    tags=["dqops", "data-quality", "example"],
) as dag:

    # -------------------------------------------------------------------------
    # Task 1: Collect column statistics (profiling metadata)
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
    # Task 2: Run profiling checks (one-time deep scan)
    # -------------------------------------------------------------------------
    run_profiling = DqopsRunProfilingChecksOperator(
        task_id="run_profiling_checks",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.{TABLE_NAME}",
        base_url=DQOPS_URL,
        wait_timeout=600,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.ERROR,
    )

    # -------------------------------------------------------------------------
    # Task 3: Assert profiling status is acceptable
    # -------------------------------------------------------------------------
    assert_profiling = DqopsAssertProfilingTableStatusOperator(
        task_id="assert_profiling_status",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_name=TABLE_NAME,
        base_url=DQOPS_URL,
        fail_at_severity=RuleSeverityLevel.ERROR,
        months=1,
    )

    # -------------------------------------------------------------------------
    # Task 4: Run daily monitoring checks
    # -------------------------------------------------------------------------
    run_monitoring = DqopsRunMonitoringChecksOperator(
        task_id="run_monitoring_checks",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.{TABLE_NAME}",
        base_url=DQOPS_URL,
        wait_timeout=300,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.ERROR,
    )

    # -------------------------------------------------------------------------
    # Task 5: Run all checks (no filter — full scan across all check types)
    # -------------------------------------------------------------------------
    run_all_checks = DqopsRunChecksOperator(
        task_id="run_all_checks",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.{TABLE_NAME}",
        base_url=DQOPS_URL,
        wait_timeout=600,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.FATAL,
    )

    # -------------------------------------------------------------------------
    # Task 6: Assert monitoring status meets quality threshold
    # -------------------------------------------------------------------------
    assert_quality = DqopsAssertMonitoringTableStatusOperator(
        task_id="assert_monitoring_quality",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_name=TABLE_NAME,
        base_url=DQOPS_URL,
        fail_at_severity=RuleSeverityLevel.ERROR,
        months=1,
    )

    # -------------------------------------------------------------------------
    # DAG dependency chain
    # -------------------------------------------------------------------------
    (
        collect_stats
        >> run_profiling
        >> assert_profiling
        >> run_monitoring
        >> run_all_checks
        >> assert_quality
    )
