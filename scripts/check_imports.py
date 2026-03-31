"""
Import verification — tries to import every module in dqops_py
and reports ImportError / AttributeError issues.
"""
import importlib
import sys
import pathlib
import traceback

# Add source root to path
sys.path.insert(0, "dqops_py/src")
sys.path.insert(0, "distribution/python")

MODULES = [
    "dqops_py.app",
    "dqops_py.config",
    "dqops_py.auth",
    "dqops_py.db",
    "dqops_py.models.core",
    "dqops_py.models.persist",
    "dqops_py.connectors.base",
    "dqops_py.connectors.postgres",
    "dqops_py.connectors.mysql",
    "dqops_py.connectors.mssql",
    "dqops_py.connectors.duckdb_connector",
    "dqops_py.connectors.mariadb",
    "dqops_py.connectors.hana",
    "dqops_py.connectors.db2",
    "dqops_py.connectors.presto",
    "dqops_py.connectors.spark",
    "dqops_py.connectors.questdb",
    "dqops_py.connectors.teradata",
    "dqops_py.connectors.trino",
    "dqops_py.connectors.oracle",
    "dqops_py.connectors.clickhouse",
    "dqops_py.connectors.databricks",
    "dqops_py.connectors.snowflake",
    "dqops_py.connectors.bigquery",
    "dqops_py.connectors.redshift",
    "dqops_py.services.checks_engine",
    "dqops_py.services.rules_engine",
    "dqops_py.services.sql_template_engine",
    "dqops_py.services.stats_service",
    "dqops_py.services.scheduler",
    "dqops_py.services.job_queue",
    "dqops_py.services.parallel_executor",
    "dqops_py.services.definitions_loader",
    "dqops_py.services.incident_service",
    "dqops_py.services.notification_service",
    "dqops_py.services.table_comparison_service",
    "dqops_py.services.data_lineage_service",
    "dqops_py.services.rule_mining_service",
    "dqops_py.services.search_service",
    "dqops_py.services.user_service",
    "dqops_py.services.catalog_sync_service",
    "dqops_py.services.notifications",
    "dqops_py.blueprints.api",
    "dqops_py.blueprints.api_extended",
    "dqops_py.blueprints.api_full",
    "dqops_py.blueprints.ui",
    "dqops_py.cli",
]

DIST_MODULES = [
    "dqops.airflow.common.exceptions.dqops_api_exception",
    "dqops.airflow.common.tools.client_creator",
    "dqops.airflow.common.tools.backend_detector",
    "dqops.airflow.common.tools.url_resolver",
    "dqops.airflow.run_checks.dqops_run_checks_operator",
    "dqops.airflow.sensors.dqops_job_completion_sensor",
    "dqops.airflow.sensors.dqops_connection_sensor",
    "dqops.airflow.sensors.dqops_data_quality_sensor",
]

ok = []
fail = []

print("=== Import Verification ===\n")

for mod in MODULES + DIST_MODULES:
    try:
        importlib.import_module(mod)
        ok.append(mod)
        print(f"  [OK]  {mod}")
    except ImportError as e:
        # Optional driver missing — not a code error
        msg = str(e)
        if any(pkg in msg for pkg in [
            "psycopg2", "pymysql", "pyodbc", "snowflake", "google", "redshift",
            "clickhouse", "databricks", "oracledb", "trino", "pyspark",
            "hdbcli", "ibm_db", "teradatasql", "prestodb", "airflow",
        ]):
            ok.append(mod)
            print(f"  [~]  {mod}  (optional driver missing: {msg.split()[-1]})")
        else:
            fail.append((mod, msg))
            print(f"  [FAIL]  {mod}  ERROR: {msg}")
    except Exception as e:
        fail.append((mod, traceback.format_exc()))
        print(f"  [FAIL]  {mod}  ERROR: {e}")

print(f"\n=== Results ===")
print(f"OK/optional: {len(ok)}")
print(f"FAIL: {len(fail)}")

if fail:
    print("\n--- FAILURES ---")
    for mod, tb in fail:
        print(f"\n{mod}:")
        print(tb)
    sys.exit(1)
else:
    print("\n[ALL IMPORTS VERIFIED]")

