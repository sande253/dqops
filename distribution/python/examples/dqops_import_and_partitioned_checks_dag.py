"""
Example DAG: Import tables into DQOps and run partitioned checks.

This DAG demonstrates:
1. Importing table metadata from a data source
2. Running partitioned checks across date partitions
3. Asserting partitioned table status
4. Waiting for a long-running job using DqopsWaitForJobOperator
"""

from datetime import datetime, timedelta

try:
    from airflow import DAG
    from airflow.models import Variable
except ImportError:
    raise RuntimeError("Apache Airflow is required to run this DAG")

from dqops.airflow.table_import.dqops_table_import_operator import DqopsTableImportOperator
from dqops.airflow.run_checks.dqops_run_partitioned_checks_operator import (
    DqopsRunPartitionedChecksOperator,
)
from dqops.airflow.table_status.dqops_assert_partitioned_table_status_operator import (
    DqopsAssertPartitionedTableStatusOperator,
)
from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import DqopsWaitForJobOperator
from dqops.client.models.rule_severity_level import RuleSeverityLevel

DQOPS_URL = Variable.get("DQOPS_URL", default_var="http://localhost:8888/")
CONNECTION_NAME = Variable.get("DQOPS_CONNECTION", default_var="production_db")
SCHEMA_NAME = Variable.get("DQOPS_SCHEMA", default_var="public")

default_args = {
    "owner": "data-quality",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="dqops_import_and_partitioned_checks",
    description="Import tables and run partitioned DQOps checks",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule_interval="@weekly",
    catchup=False,
    tags=["dqops", "data-quality", "partitioned", "example"],
) as dag:

    # -------------------------------------------------------------------------
    # Task 1: Import table metadata for multiple tables
    # -------------------------------------------------------------------------
    import_tables = DqopsTableImportOperator(
        task_id="import_tables",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_names=["orders", "order_items", "customers"],
        base_url=DQOPS_URL,
        wait_timeout=120,
        fail_on_timeout=True,
    )

    # -------------------------------------------------------------------------
    # Task 2: Run partitioned checks on orders table
    # -------------------------------------------------------------------------
    run_partitioned_orders = DqopsRunPartitionedChecksOperator(
        task_id="run_partitioned_checks_orders",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.orders",
        base_url=DQOPS_URL,
        wait_timeout=600,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.ERROR,
    )

    # -------------------------------------------------------------------------
    # Task 3: Run partitioned checks on order_items table
    # -------------------------------------------------------------------------
    run_partitioned_items = DqopsRunPartitionedChecksOperator(
        task_id="run_partitioned_checks_order_items",
        connection=CONNECTION_NAME,
        full_table_name=f"{SCHEMA_NAME}.order_items",
        base_url=DQOPS_URL,
        wait_timeout=600,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.ERROR,
    )

    # -------------------------------------------------------------------------
    # Task 4: Wait for the partitioned checks job to finish
    # -------------------------------------------------------------------------
    wait_for_checks = DqopsWaitForJobOperator(
        task_id="wait_for_partitioned_checks",
        task_id_to_wait_for="run_partitioned_checks_orders",
        base_url=DQOPS_URL,
        wait_timeout=900,
        fail_on_timeout=True,
        fail_at_severity=RuleSeverityLevel.FATAL,
    )

    # -------------------------------------------------------------------------
    # Task 5: Assert partitioned status on orders
    # -------------------------------------------------------------------------
    assert_orders_status = DqopsAssertPartitionedTableStatusOperator(
        task_id="assert_orders_partitioned_status",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_name="orders",
        base_url=DQOPS_URL,
        fail_at_severity=RuleSeverityLevel.ERROR,
        months=3,
    )

    # -------------------------------------------------------------------------
    # Task 6: Assert partitioned status on order_items
    # -------------------------------------------------------------------------
    assert_items_status = DqopsAssertPartitionedTableStatusOperator(
        task_id="assert_order_items_partitioned_status",
        connection_name=CONNECTION_NAME,
        schema_name=SCHEMA_NAME,
        table_name="order_items",
        base_url=DQOPS_URL,
        fail_at_severity=RuleSeverityLevel.ERROR,
        months=3,
    )

    # -------------------------------------------------------------------------
    # DAG dependency chain
    # -------------------------------------------------------------------------
    import_tables >> [run_partitioned_orders, run_partitioned_items]
    run_partitioned_orders >> wait_for_checks >> assert_orders_status
    run_partitioned_items >> assert_items_status

