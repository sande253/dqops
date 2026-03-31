from __future__ import annotations

import warnings
warnings.filterwarnings("ignore", message=r'.*Field name "schema".*shadows.*', category=UserWarning)

from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict


class ConnectionConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True, protected_namespaces=())

    name: str
    type: str  # postgres | mysql | mssql | snowflake | redshift | bigquery |
               # clickhouse | databricks | duckdb | mariadb | oracle | trino |
               # hana | sap_hana | db2 | ibm_db2 | presto | spark | questdb | teradata
    host: Optional[str] = None
    port: Optional[int] = None
    database: Optional[str] = None
    user: Optional[str] = None
    password: Optional[str] = None
    schema: Optional[str] = None
    # Optional DSN / connection string
    dsn: Optional[str] = None
    # Snowflake-specific
    account: Optional[str] = None
    warehouse: Optional[str] = None
    role: Optional[str] = None
    # BigQuery-specific
    project: Optional[str] = None
    dataset: Optional[str] = None
    location: Optional[str] = None
    credentials_path: Optional[str] = None
    # Databricks-specific
    server_hostname: Optional[str] = None
    http_path: Optional[str] = None
    access_token: Optional[str] = None
    # Spark-specific
    spark_master: Optional[str] = None
    app_name: Optional[str] = None
    warehouse_dir: Optional[str] = None
    # Trino/Presto-specific
    catalog: Optional[str] = None
    http_scheme: Optional[str] = None
    # SAP HANA-specific
    encrypt: Optional[bool] = None
    # Teradata-specific
    logmech: Optional[str] = None
    # ClickHouse-specific
    secure: Optional[bool] = None
    # Extra arbitrary connection params
    extra: Optional[Dict[str, Any]] = None


class CheckSearchFilters(BaseModel):
    model_config = ConfigDict(populate_by_name=True, protected_namespaces=())

    connection: Optional[str] = None
    schema: Optional[str] = None
    full_table_name: Optional[str] = None  # e.g., schema.table
    table: Optional[str] = None
    column: Optional[str] = None
    column_data_type: Optional[str] = None
    enabled: Optional[bool] = True

    # Optional params for certain checks
    accepted_values: Optional[List[str]] = None
    regex_pattern: Optional[str] = None
    # Bounds checks
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    # Freshness checks
    freshness_timestamp_column: Optional[str] = None
    max_age_hours: Optional[float] = None
    # Partitioned/incremental checks
    partition_column: Optional[str] = None
    since_days: Optional[int] = None
    # Grouping keys (up to 9 levels)
    group_keys: Optional[List[str]] = None


class RunChecksParameters(BaseModel):
    check_search_filters: CheckSearchFilters = Field(default_factory=CheckSearchFilters)
    checks: Optional[List[str]] = None  # list of check identifiers to run; default set if None


class SingleCheckResult(BaseModel):
    check_name: str
    severity: Literal["valid", "warning", "error", "fatal", "execution_error"]
    passed: bool
    metrics: Dict[str, Any] = Field(default_factory=dict)
    message: Optional[str] = None


class CheckResultSummary(BaseModel):
    highest_severity: Literal["valid", "warning", "error", "fatal", "execution_error"] = "valid"
    executed_checks: int = 0
    valid_results: int = 0
    warnings: int = 0
    errors: int = 0
    fatals: int = 0
    execution_errors: int = 0
    results: List[SingleCheckResult] = Field(default_factory=list)

    def add(self, r: SingleCheckResult) -> None:
        self.executed_checks += 1
        self.results.append(r)
        sev = r.severity
        if sev == "valid":
            self.valid_results += 1
        elif sev == "warning":
            self.warnings += 1
        elif sev == "error":
            self.errors += 1
        elif sev == "fatal":
            self.fatals += 1
        elif sev == "execution_error":
            self.execution_errors += 1
        self._recompute_highest()

    def _recompute_highest(self) -> None:
        order = ["valid", "warning", "error", "fatal", "execution_error"]
        for sev in reversed(order):
            if (
                (sev == "execution_error" and self.execution_errors > 0)
                or (sev == "fatal" and self.fatals > 0)
                or (sev == "error" and self.errors > 0)
                or (sev == "warning" and self.warnings > 0)
                or (sev == "valid" and self.valid_results == self.executed_checks)
            ):
                self.highest_severity = sev
                return
