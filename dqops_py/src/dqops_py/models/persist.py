from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import warnings

from sqlmodel import SQLModel, Field, Column, JSON
from sqlalchemy import String

# Suppress the "schema" field shadows parent attribute warning — this is intentional.
# SQLModel stores these as "db_schema" on the Python side mapped to "schema" DB column.
warnings.filterwarnings(
    "ignore",
    message=r'.*Field name "schema".*shadows.*',
    category=UserWarning,
)


def _utcnow():  # timezone-aware now
    return datetime.now(timezone.utc)


class PersistBase(SQLModel):
    """Marker base for metadata discovery."""


class ResultRun(PersistBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=_utcnow, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: Optional[str] = Field(default=None, index=True)
    highest_severity: str = Field(index=True)
    summary_json: dict = Field(sa_column=Column("summary_json", JSON))
    filters_json: dict = Field(sa_column=Column("filters_json", JSON))
    # Optional grouping keys (up to 9 levels)
    group1: Optional[str] = Field(default=None, index=True)
    group2: Optional[str] = Field(default=None, index=True)
    group3: Optional[str] = Field(default=None, index=True)
    group4: Optional[str] = Field(default=None, index=True)
    group5: Optional[str] = Field(default=None, index=True)
    group6: Optional[str] = Field(default=None, index=True)
    group7: Optional[str] = Field(default=None, index=True)
    group8: Optional[str] = Field(default=None, index=True)
    group9: Optional[str] = Field(default=None, index=True)


class CheckResultRow(PersistBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="resultrun.id", index=True)
    check_name: str = Field(index=True)
    severity: str = Field(index=True)
    message: Optional[str] = None
    metrics_json: dict = Field(sa_column=Column("metrics_json", JSON))


class Incident(PersistBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    opened_at: datetime = Field(default_factory=_utcnow, index=True)
    closed_at: Optional[datetime] = Field(default=None, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    check_name: str = Field(index=True)
    severity: str = Field(index=True)
    open: bool = Field(default=True, index=True)
    last_message: Optional[str] = None
    muted_until: Optional[datetime] = Field(default=None, index=True)
    acknowledged: bool = Field(default=False, index=True)
    # Optional grouping keys
    group1: Optional[str] = Field(default=None, index=True)
    group2: Optional[str] = Field(default=None, index=True)
    group3: Optional[str] = Field(default=None, index=True)
    group4: Optional[str] = Field(default=None, index=True)
    group5: Optional[str] = Field(default=None, index=True)
    group6: Optional[str] = Field(default=None, index=True)
    group7: Optional[str] = Field(default=None, index=True)
    group8: Optional[str] = Field(default=None, index=True)
    group9: Optional[str] = Field(default=None, index=True)


class ColumnStatistics(PersistBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    collected_at: datetime = Field(default_factory=_utcnow, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: str = Field(index=True)
    row_count: Optional[int] = None
    null_count: Optional[int] = None
    distinct_count: Optional[int] = None
    min_value: Optional[str] = None
    max_value: Optional[str] = None
    avg_value: Optional[float] = None
    stddev_value: Optional[float] = None
    extra_json: dict = Field(sa_column=Column("extra_json", JSON), default_factory=dict)


class ScheduleDB(PersistBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=_utcnow, index=True)
    updated_at: Optional[datetime] = Field(default=None, index=True)
    enabled: bool = Field(default=True, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: Optional[str] = Field(default=None)
    cron: str = Field(default="0 2 * * *")
    last_run_at: Optional[datetime] = Field(default=None, index=True)
    next_run_at: Optional[datetime] = Field(default=None, index=True)


# ── NEW MODELS ────────────────────────────────────────────────────────────────

class SensorReadout(PersistBase, table=True):
    """Stores raw sensor SQL query results (mirrors Java SensorReadoutsController)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    collected_at: datetime = Field(default_factory=_utcnow, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: Optional[str] = Field(default=None, index=True)
    check_name: str = Field(index=True)
    sensor_name: str = Field(index=True)
    actual_value: Optional[float] = Field(default=None)
    expected_value: Optional[float] = Field(default=None)
    partition_column: Optional[str] = Field(default=None)
    partition_value: Optional[str] = Field(default=None)
    data_group_hash: Optional[str] = Field(default=None, index=True)
    extra_json: dict = Field(sa_column=Column("extra_json", JSON), default_factory=dict)


class ErrorSample(PersistBase, table=True):
    """Stores sample rows that failed data quality checks."""
    id: Optional[int] = Field(default=None, primary_key=True)
    collected_at: datetime = Field(default_factory=_utcnow, index=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: Optional[str] = Field(default=None, index=True)
    check_name: str = Field(index=True)
    severity: str = Field(index=True)
    sample_json: dict = Field(sa_column=Column("sample_json", JSON), default_factory=dict)
    filter_expression: Optional[str] = Field(default=None)
    row_count_sampled: int = Field(default=0)


class JobDB(PersistBase, table=True):
    """Persists async job metadata."""
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: str = Field(index=True, unique=True)
    job_type: str = Field(index=True)
    status: str = Field(index=True, default="queued")
    created_at: datetime = Field(default_factory=_utcnow, index=True)
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
    params_json: dict = Field(sa_column=Column("params_json", JSON), default_factory=dict)
    result_json: Optional[dict] = Field(sa_column=Column("result_json", JSON), default=None)
    error: Optional[str] = Field(default=None)
    job_business_key: Optional[str] = Field(default=None, index=True)


class DataDomain(PersistBase, table=True):
    """Data domains for organizing connections (mirrors Java DataDomainsController)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    description: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: Optional[datetime] = Field(default=None)
    owner: Optional[str] = Field(default=None)
    tags_json: list = Field(sa_column=Column("tags_json", JSON), default_factory=list)


class DataLineageNode(PersistBase, table=True):
    """Data lineage node: a table/column in the lineage graph."""
    id: Optional[int] = Field(default=None, primary_key=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: str = Field(index=True)
    column: Optional[str] = Field(default=None)
    node_type: str = Field(default="table", index=True)  # table | column | transformation
    extra_json: dict = Field(sa_column=Column("extra_json", JSON), default_factory=dict)


class DataLineageEdge(PersistBase, table=True):
    """Data lineage edge connecting source → target nodes."""
    id: Optional[int] = Field(default=None, primary_key=True)
    source_node_id: int = Field(foreign_key="datalineagenode.id", index=True)
    target_node_id: int = Field(foreign_key="datalineagenode.id", index=True)
    edge_type: str = Field(default="derives_from")
    created_at: datetime = Field(default_factory=_utcnow)
    extra_json: dict = Field(sa_column=Column("extra_json", JSON), default_factory=dict)


class TableComparison(PersistBase, table=True):
    """Table comparison configuration."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    reference_connection: str = Field(index=True)
    reference_schema: Optional[str] = Field(default=None)
    reference_table: str = Field(index=True)
    compared_connection: str = Field(index=True)
    compared_schema: Optional[str] = Field(default=None)
    compared_table: str = Field(index=True)
    grouping_column: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)
    checks_json: list = Field(sa_column=Column("checks_json", JSON), default_factory=list)


class TableComparisonResult(PersistBase, table=True):
    """Results of a table comparison run."""
    id: Optional[int] = Field(default=None, primary_key=True)
    comparison_id: int = Field(foreign_key="tablecomparison.id", index=True)
    run_at: datetime = Field(default_factory=_utcnow, index=True)
    severity: str = Field(index=True, default="valid")
    results_json: dict = Field(sa_column=Column("results_json", JSON), default_factory=dict)


class QualityPolicy(PersistBase, table=True):
    """Table or column quality policy."""
    id: Optional[int] = Field(default=None, primary_key=True)
    policy_type: str = Field(index=True)  # "table" | "column"
    connection: Optional[str] = Field(default=None, index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, index=True, nullable=True))
    table: Optional[str] = Field(default=None, index=True)
    column: Optional[str] = Field(default=None, index=True)
    name: str = Field(index=True)
    description: Optional[str] = Field(default=None)
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utcnow)
    checks_json: list = Field(sa_column=Column("checks_json", JSON), default_factory=list)


class SharedCredential(PersistBase, table=True):
    """Shared credentials / secrets (mirrors Java SharedCredentialsController)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    credential_type: str = Field(index=True)  # env_var | vault | inline
    value_encrypted: Optional[str] = Field(default=None)
    description: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)


class Dictionary(PersistBase, table=True):
    """Reference dictionaries for accepted value lookups."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    description: Optional[str] = Field(default=None)
    entries_json: list = Field(sa_column=Column("entries_json", JSON), default_factory=list)
    created_at: datetime = Field(default_factory=_utcnow)


class NotificationPolicy(PersistBase, table=True):
    """Filtered notification routing policies."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    enabled: bool = Field(default=True)
    min_severity: str = Field(default="warning")
    channel_type: str = Field(index=True)  # slack | webhook | pagerduty | teams | email
    channel_config_json: dict = Field(sa_column=Column("channel_config_json", JSON), default_factory=dict)
    connection_filter: Optional[str] = Field(default=None)
    table_filter: Optional[str] = Field(default=None)
    check_filter: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)


class UserAccount(PersistBase, table=True):
    """User accounts for multi-user support."""
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    email: Optional[str] = Field(default=None, index=True)
    hashed_password: str = Field(default="")
    role: str = Field(default="viewer", index=True)  # admin | editor | viewer
    api_key: Optional[str] = Field(default=None, index=True)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utcnow)
    last_login_at: Optional[datetime] = Field(default=None)


class DataGroupingConfig(PersistBase, table=True):
    """Data grouping configuration per connection/table."""
    id: Optional[int] = Field(default=None, primary_key=True)
    connection: str = Field(index=True)
    schema: Optional[str] = Field(default=None, sa_column=Column("schema", String, nullable=True))
    table: str = Field(index=True)
    grouping_columns_json: list = Field(sa_column=Column("grouping_columns_json", JSON), default_factory=list)
    created_at: datetime = Field(default_factory=_utcnow)


class CatalogSyncLog(PersistBase, table=True):
    """Audit log for data catalog synchronisation runs."""
    id: Optional[int] = Field(default=None, primary_key=True)
    started_at: datetime = Field(default_factory=_utcnow, index=True)
    finished_at: Optional[datetime] = Field(default=None)
    status: str = Field(default="running", index=True)
    tables_synced: int = Field(default=0)
    errors_json: list = Field(sa_column=Column("errors_json", JSON), default_factory=list)
    catalog_type: str = Field(default="internal", index=True)
    extra_json: dict = Field(sa_column=Column("extra_json", JSON), default_factory=dict)
