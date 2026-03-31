"""
Data Storage Service — Python equivalent of Java data/* services.

Covers:
  - CheckResultsDataService       (read/delete check results)
  - SensorReadoutsDataService     (read/delete sensor readouts)
  - ErrorSamplesDataService       (read/delete error samples)
  - ErrorsDataService             (read/delete execution errors)
  - StatisticsDataService         (read/delete column statistics)
  - TableStatusDataService        (current DQ status cache per table/column/check)

All Java Parquet-based snapshots are replaced by SQLite (SQLModel) queries.
Normalization services collapse into the same query layer.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlmodel import select, col

from ..db import get_session
from ..models.persist import (
    CheckResultRow,
    ResultRun,
    SensorReadout,
    ErrorSample,
    ColumnStatistics,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Filter parameter models
# (mirrors Java *FilterParameters / *FragmentFilter classes)
# ─────────────────────────────────────────────────────────────────────────────

class CheckResultListFilterParameters:
    """
    Mirrors Java CheckResultListFilterParameters / CheckResultsDetailedFilterParameters.
    Filters for querying stored check results.
    """
    def __init__(
        self,
        connection: Optional[str] = None,
        schema: Optional[str] = None,
        table: Optional[str] = None,
        column: Optional[str] = None,
        check_name: Optional[str] = None,
        severity: Optional[str] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: int = 1000,
    ):
        self.connection = connection
        self.schema = schema
        self.table = table
        self.column = column
        self.check_name = check_name
        self.severity = severity
        self.since = since
        self.until = until
        self.limit = limit


class SensorReadoutsDetailedFilterParameters:
    """Mirrors Java SensorReadoutsDetailedFilterParameters."""
    def __init__(
        self,
        connection: Optional[str] = None,
        schema: Optional[str] = None,
        table: Optional[str] = None,
        column: Optional[str] = None,
        sensor_name: Optional[str] = None,
        check_name: Optional[str] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: int = 1000,
    ):
        self.connection = connection
        self.schema = schema
        self.table = table
        self.column = column
        self.sensor_name = sensor_name
        self.check_name = check_name
        self.since = since
        self.until = until
        self.limit = limit


class ErrorSamplesFilterParameters:
    """Mirrors Java ErrorSamplesFilterParameters / ErrorSamplesDataScope."""
    def __init__(
        self,
        connection: Optional[str] = None,
        schema: Optional[str] = None,
        table: Optional[str] = None,
        column: Optional[str] = None,
        check_name: Optional[str] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: int = 500,
    ):
        self.connection = connection
        self.schema = schema
        self.table = table
        self.column = column
        self.check_name = check_name
        self.since = since
        self.until = until
        self.limit = limit


# ─────────────────────────────────────────────────────────────────────────────
# Current status models
# (mirrors Java TableCurrentDataQualityStatusModel etc.)
# ─────────────────────────────────────────────────────────────────────────────

class CheckCurrentDataQualityStatusModel:
    """
    Mirrors Java CheckCurrentDataQualityStatusModel.
    Current status of one check (most recent result).
    """
    def __init__(self, check_name: str, severity: str, last_run_at: Optional[datetime],
                 message: Optional[str] = None):
        self.check_name = check_name
        self.severity = severity
        self.last_run_at = last_run_at
        self.message = message

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "severity": self.severity,
            "last_run_at": self.last_run_at.isoformat() + "Z" if self.last_run_at else None,
            "message": self.message,
        }


class ColumnCurrentDataQualityStatusModel:
    """
    Mirrors Java ColumnCurrentDataQualityStatusModel.
    Aggregated status of all checks on one column.
    """
    def __init__(self, column: str, highest_severity: str,
                 checks: Optional[List[CheckCurrentDataQualityStatusModel]] = None):
        self.column = column
        self.highest_severity = highest_severity
        self.checks: List[CheckCurrentDataQualityStatusModel] = checks or []

    def to_dict(self) -> dict:
        return {
            "column": self.column,
            "highest_severity": self.highest_severity,
            "checks": [c.to_dict() for c in self.checks],
        }


class TableCurrentDataQualityStatusModel:
    """
    Mirrors Java TableCurrentDataQualityStatusModel.
    Aggregated current DQ status for a whole table.
    """
    def __init__(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        highest_severity: str,
        last_checked_at: Optional[datetime] = None,
        column_statuses: Optional[Dict[str, ColumnCurrentDataQualityStatusModel]] = None,
        table_checks: Optional[List[CheckCurrentDataQualityStatusModel]] = None,
    ):
        self.connection = connection
        self.schema = schema
        self.table = table
        self.highest_severity = highest_severity
        self.last_checked_at = last_checked_at
        self.column_statuses: Dict[str, ColumnCurrentDataQualityStatusModel] = column_statuses or {}
        self.table_checks: List[CheckCurrentDataQualityStatusModel] = table_checks or []

    def to_dict(self) -> dict:
        return {
            "connection": self.connection,
            "schema": self.schema,
            "table": self.table,
            "highest_severity": self.highest_severity,
            "last_checked_at": self.last_checked_at.isoformat() + "Z" if self.last_checked_at else None,
            "column_statuses": {k: v.to_dict() for k, v in self.column_statuses.items()},
            "table_checks": [c.to_dict() for c in self.table_checks],
        }


class CurrentDataQualityStatusHolder:
    """
    Mirrors Java CurrentDataQualityStatusHolder.
    In-memory holder for the current DQ status of a table.
    """
    def __init__(self):
        self._cache: Dict[str, TableCurrentDataQualityStatusModel] = {}

    def get(self, connection: str, schema: Optional[str], table: str
            ) -> Optional[TableCurrentDataQualityStatusModel]:
        key = f"{connection}/{schema}/{table}"
        return self._cache.get(key)

    def put(self, status: TableCurrentDataQualityStatusModel) -> None:
        key = f"{status.connection}/{status.schema}/{status.table}"
        self._cache[key] = status

    def invalidate(self, connection: str, schema: Optional[str], table: str) -> None:
        key = f"{connection}/{schema}/{table}"
        self._cache.pop(key, None)

    def clear(self) -> None:
        self._cache.clear()

    def all_statuses(self) -> List[TableCurrentDataQualityStatusModel]:
        return list(self._cache.values())


# ─────────────────────────────────────────────────────────────────────────────
# Table Status Cache
# (mirrors Java TableStatusCache / TableStatusCacheImpl)
# ─────────────────────────────────────────────────────────────────────────────

class TableStatusCache:
    """
    In-memory + DB-backed cache of current DQ status per table.
    Mirrors Java TableStatusCache / TableStatusCacheImpl.
    """

    _instance: Optional["TableStatusCache"] = None

    def __init__(self):
        self._holder = CurrentDataQualityStatusHolder()

    @classmethod
    def get_instance(cls) -> "TableStatusCache":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_table_status(
        self, connection: str, schema: Optional[str], table: str
    ) -> Optional[TableCurrentDataQualityStatusModel]:
        """Return cached status or rebuild from DB."""
        status = self._holder.get(connection, schema, table)
        if status is None:
            status = TableStatusDataService().build_table_status(connection, schema, table)
            if status:
                self._holder.put(status)
        return status

    def invalidate(self, connection: str, schema: Optional[str], table: str) -> None:
        self._holder.invalidate(connection, schema, table)

    def refresh(self, connection: str, schema: Optional[str], table: str) -> Optional[TableCurrentDataQualityStatusModel]:
        self._holder.invalidate(connection, schema, table)
        return self.get_table_status(connection, schema, table)


# ─────────────────────────────────────────────────────────────────────────────
# Check Results Data Service
# (mirrors Java CheckResultsDataService / CheckResultsDataServiceImpl)
# ─────────────────────────────────────────────────────────────────────────────

class CheckResultsDataService:
    """
    Mirrors Java CheckResultsDataService / CheckResultsDataServiceImpl.
    Reads and deletes stored check results (run rows + per-check rows).
    """

    def list_results(
        self, filters: CheckResultListFilterParameters
    ) -> List[Dict[str, Any]]:
        """Return check result rows matching the given filters."""
        with get_session() as s:
            stmt = select(CheckResultRow, ResultRun).join(
                ResultRun, CheckResultRow.run_id == ResultRun.id  # type: ignore[arg-type]
            )
            if filters.connection:
                stmt = stmt.where(col(ResultRun.connection) == filters.connection)
            if filters.schema:
                stmt = stmt.where(col(ResultRun.schema) == filters.schema)
            if filters.table:
                stmt = stmt.where(col(ResultRun.table) == filters.table)
            if filters.column:
                stmt = stmt.where(col(ResultRun.column) == filters.column)
            if filters.check_name:
                stmt = stmt.where(col(CheckResultRow.check_name) == filters.check_name)
            if filters.severity:
                stmt = stmt.where(col(CheckResultRow.severity) == filters.severity)
            if filters.since:
                stmt = stmt.where(col(ResultRun.created_at) >= filters.since)
            if filters.until:
                stmt = stmt.where(col(ResultRun.created_at) <= filters.until)
            stmt = stmt.order_by(col(ResultRun.created_at).desc()).limit(filters.limit)
            rows = s.exec(stmt).all()

        results = []
        for chk_row, run in rows:
            results.append({
                "id": chk_row.id,
                "run_id": chk_row.run_id,
                "check_name": chk_row.check_name,
                "severity": chk_row.severity,
                "message": chk_row.message,
                "metrics": chk_row.metrics_json,
                "connection": run.connection,
                "schema": run.schema,
                "table": run.table,
                "column": run.column,
                "run_at": run.created_at.isoformat() + "Z",
            })
        return results

    def get_most_recent(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        check_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return the most recent check result for a given table/check."""
        filters = CheckResultListFilterParameters(
            connection=connection, schema=schema, table=table,
            column=column, check_name=check_name, limit=1,
        )
        results = self.list_results(filters)
        return results[0] if results else None

    def count_by_severity(
        self, connection: str, schema: Optional[str], table: str,
        since: Optional[datetime] = None,
    ) -> Dict[str, int]:
        """Count results grouped by severity — mirrors Java CheckResultsOverviewDataModel."""
        with get_session() as s:
            stmt = select(CheckResultRow, ResultRun).join(
                ResultRun, CheckResultRow.run_id == ResultRun.id  # type: ignore[arg-type]
            ).where(
                col(ResultRun.connection) == connection,
                col(ResultRun.table) == table,
            )
            if schema:
                stmt = stmt.where(col(ResultRun.schema) == schema)
            if since:
                stmt = stmt.where(col(ResultRun.created_at) >= since)
            rows = s.exec(stmt).all()

        counts: Dict[str, int] = {}
        for chk, _ in rows:
            counts[chk.severity] = counts.get(chk.severity, 0) + 1
        return counts

    def delete_results(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        before: Optional[datetime] = None,
    ) -> int:
        """Delete check results. Mirrors Java CheckResultsDeleteService."""
        with get_session() as s:
            run_stmt = select(ResultRun).where(
                col(ResultRun.connection) == connection,
                col(ResultRun.table) == table,
            )
            if schema:
                run_stmt = run_stmt.where(col(ResultRun.schema) == schema)
            if column:
                run_stmt = run_stmt.where(col(ResultRun.column) == column)
            if before:
                run_stmt = run_stmt.where(col(ResultRun.created_at) < before)
            runs = s.exec(run_stmt).all()
            deleted = 0
            for run in runs:
                chk_rows = s.exec(
                    select(CheckResultRow).where(CheckResultRow.run_id == run.id)  # type: ignore[arg-type]
                ).all()
                for row in chk_rows:
                    s.delete(row)
                    deleted += 1
                s.delete(run)
            s.commit()
        return deleted

    # Normalization — mirrors Java CheckResultsNormalizationService
    def normalize(self, run: ResultRun, row: CheckResultRow) -> Dict[str, Any]:
        """Normalize a DB row into a standard result dict."""
        return {
            "check_name": row.check_name,
            "severity": row.severity,
            "message": row.message,
            "metrics": row.metrics_json,
            "connection": run.connection,
            "schema": run.schema,
            "table": run.table,
            "column": run.column,
            "run_at": run.created_at.isoformat() + "Z",
        }


# ─────────────────────────────────────────────────────────────────────────────
# Sensor Readouts Data Service
# (mirrors Java SensorReadoutsDataService / SensorReadoutsNormalizationService)
# ─────────────────────────────────────────────────────────────────────────────

class SensorReadoutsDataService:
    """
    Mirrors Java SensorReadoutsDataService / SensorReadoutsDataServiceImpl.
    Reads and deletes stored sensor readout results.
    """

    def list_readouts(
        self, filters: SensorReadoutsDetailedFilterParameters
    ) -> List[Dict[str, Any]]:
        """Return sensor readout rows matching the given filters."""
        with get_session() as s:
            stmt = select(SensorReadout)
            if filters.connection:
                stmt = stmt.where(col(SensorReadout.connection) == filters.connection)
            if filters.schema:
                stmt = stmt.where(col(SensorReadout.schema) == filters.schema)
            if filters.table:
                stmt = stmt.where(col(SensorReadout.table) == filters.table)
            if filters.column:
                stmt = stmt.where(col(SensorReadout.column) == filters.column)
            if filters.sensor_name:
                stmt = stmt.where(col(SensorReadout.sensor_name) == filters.sensor_name)
            if filters.check_name:
                stmt = stmt.where(col(SensorReadout.check_name) == filters.check_name)
            if filters.since:
                stmt = stmt.where(col(SensorReadout.collected_at) >= filters.since)
            if filters.until:
                stmt = stmt.where(col(SensorReadout.collected_at) <= filters.until)
            stmt = stmt.order_by(col(SensorReadout.collected_at).desc()).limit(filters.limit)
            rows = s.exec(stmt).all()
        return [self.normalize(r) for r in rows]

    def get_time_series(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str],
        sensor_name: str,
        limit: int = 90,
    ) -> List[Dict[str, Any]]:
        """Return time-series of sensor readings. Mirrors Java SensorReadoutsTimeSeriesData."""
        filters = SensorReadoutsDetailedFilterParameters(
            connection=connection, schema=schema, table=table,
            column=column, sensor_name=sensor_name, limit=limit,
        )
        return self.list_readouts(filters)

    def delete_readouts(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        before: Optional[datetime] = None,
    ) -> int:
        """Delete sensor readouts. Mirrors Java SensorReadoutsDeleteService."""
        with get_session() as s:
            stmt = select(SensorReadout).where(
                col(SensorReadout.connection) == connection,
                col(SensorReadout.table) == table,
            )
            if schema:
                stmt = stmt.where(col(SensorReadout.schema) == schema)
            if column:
                stmt = stmt.where(col(SensorReadout.column) == column)
            if before:
                stmt = stmt.where(col(SensorReadout.collected_at) < before)
            rows = s.exec(stmt).all()
            for row in rows:
                s.delete(row)
            s.commit()
        return len(rows)

    def normalize(self, row: SensorReadout) -> Dict[str, Any]:
        """Normalize row to dict. Mirrors Java SensorReadoutsNormalizationService."""
        return {
            "id": row.id,
            "collected_at": row.collected_at.isoformat() + "Z",
            "connection": row.connection,
            "schema": row.schema,
            "table": row.table,
            "column": row.column,
            "check_name": row.check_name,
            "sensor_name": row.sensor_name,
            "actual_value": row.actual_value,
            "expected_value": row.expected_value,
            "partition_column": row.partition_column,
            "partition_value": row.partition_value,
            "data_group_hash": row.data_group_hash,
            "extra": row.extra_json,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Error Samples Data Service
# (mirrors Java ErrorSamplesDataService / ErrorSamplesNormalizationService)
# ─────────────────────────────────────────────────────────────────────────────

class ErrorSamplesDataService:
    """
    Mirrors Java ErrorSamplesDataService / ErrorSamplesNormalizationService.
    Reads and deletes stored error sample rows.
    """

    def list_samples(
        self, filters: ErrorSamplesFilterParameters
    ) -> List[Dict[str, Any]]:
        """Return error sample rows matching filters."""
        with get_session() as s:
            stmt = select(ErrorSample)
            if filters.connection:
                stmt = stmt.where(col(ErrorSample.connection) == filters.connection)
            if filters.schema:
                stmt = stmt.where(col(ErrorSample.schema) == filters.schema)
            if filters.table:
                stmt = stmt.where(col(ErrorSample.table) == filters.table)
            if filters.column:
                stmt = stmt.where(col(ErrorSample.column) == filters.column)
            if filters.check_name:
                stmt = stmt.where(col(ErrorSample.check_name) == filters.check_name)
            if filters.since:
                stmt = stmt.where(col(ErrorSample.collected_at) >= filters.since)
            if filters.until:
                stmt = stmt.where(col(ErrorSample.collected_at) <= filters.until)
            stmt = stmt.order_by(col(ErrorSample.collected_at).desc()).limit(filters.limit)
            rows = s.exec(stmt).all()
        return [self.normalize(r) for r in rows]

    def delete_samples(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        before: Optional[datetime] = None,
    ) -> int:
        """Delete error samples. Mirrors Java ErrorSamplesDeleteService."""
        with get_session() as s:
            stmt = select(ErrorSample).where(
                col(ErrorSample.connection) == connection,
                col(ErrorSample.table) == table,
            )
            if schema:
                stmt = stmt.where(col(ErrorSample.schema) == schema)
            if column:
                stmt = stmt.where(col(ErrorSample.column) == column)
            if before:
                stmt = stmt.where(col(ErrorSample.collected_at) < before)
            rows = s.exec(stmt).all()
            for row in rows:
                s.delete(row)
            s.commit()
        return len(rows)

    def normalize(self, row: ErrorSample) -> Dict[str, Any]:
        """Mirrors Java ErrorSamplesNormalizationService."""
        return {
            "id": row.id,
            "collected_at": row.collected_at.isoformat() + "Z",
            "connection": row.connection,
            "schema": row.schema,
            "table": row.table,
            "column": row.column,
            "check_name": row.check_name,
            "severity": row.severity,
            "sample": row.sample_json,
            "filter_expression": row.filter_expression,
            "row_count_sampled": row.row_count_sampled,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Errors Data Service
# (mirrors Java ErrorsDataService — execution errors, distinct from samples)
# ─────────────────────────────────────────────────────────────────────────────

class ErrorsDataService:
    """
    Mirrors Java ErrorsDataService / ErrorsNormalizationService.
    Reads execution errors (checks that raised exceptions, severity=execution_error).
    """

    def list_errors(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """Return execution-error check results."""
        filters = CheckResultListFilterParameters(
            connection=connection, schema=schema, table=table,
            column=column, severity="execution_error",
            since=since, limit=limit,
        )
        return CheckResultsDataService().list_results(filters)

    def delete_errors(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        before: Optional[datetime] = None,
    ) -> int:
        """Delete execution errors. Mirrors Java ErrorsDeleteService."""
        return CheckResultsDataService().delete_results(
            connection=connection, schema=schema, table=table, before=before
        )

    def normalize(self, row: CheckResultRow, run: ResultRun) -> Dict[str, Any]:
        """Mirrors Java ErrorsNormalizationService."""
        return CheckResultsDataService().normalize(run, row)


# ─────────────────────────────────────────────────────────────────────────────
# Statistics Data Service
# (mirrors Java StatisticsDataService / StatisticsResultsNormalizationService)
# ─────────────────────────────────────────────────────────────────────────────

class StatisticsDataService:
    """
    Mirrors Java StatisticsDataService / StatisticsResultsNormalizationService.
    Reads and deletes column statistics results.
    """

    def list_statistics(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 1000,
    ) -> List[Dict[str, Any]]:
        """Return column statistics matching filters."""
        with get_session() as s:
            stmt = select(ColumnStatistics).where(
                col(ColumnStatistics.connection) == connection,
                col(ColumnStatistics.table) == table,
            )
            if schema:
                stmt = stmt.where(col(ColumnStatistics.schema) == schema)
            if column:
                stmt = stmt.where(col(ColumnStatistics.column) == column)
            if since:
                stmt = stmt.where(col(ColumnStatistics.collected_at) >= since)
            stmt = stmt.order_by(col(ColumnStatistics.collected_at).desc()).limit(limit)
            rows = s.exec(stmt).all()
        return [self.normalize(r) for r in rows]

    def get_latest(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
    ) -> Optional[Dict[str, Any]]:
        """Return most recent statistics for a column."""
        results = self.list_statistics(connection, schema, table, column=column, limit=1)
        return results[0] if results else None

    def delete_statistics(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        before: Optional[datetime] = None,
    ) -> int:
        """Delete column statistics. Mirrors Java StatisticsDeleteService."""
        with get_session() as s:
            stmt = select(ColumnStatistics).where(
                col(ColumnStatistics.connection) == connection,
                col(ColumnStatistics.table) == table,
            )
            if schema:
                stmt = stmt.where(col(ColumnStatistics.schema) == schema)
            if column:
                stmt = stmt.where(col(ColumnStatistics.column) == column)
            if before:
                stmt = stmt.where(col(ColumnStatistics.collected_at) < before)
            rows = s.exec(stmt).all()
            for row in rows:
                s.delete(row)
            s.commit()
        return len(rows)

    def normalize(self, row: ColumnStatistics) -> Dict[str, Any]:
        """Mirrors Java StatisticsResultsNormalizationService."""
        return {
            "id": row.id,
            "collected_at": row.collected_at.isoformat() + "Z",
            "connection": row.connection,
            "schema": row.schema,
            "table": row.table,
            "column": row.column,
            "row_count": row.row_count,
            "null_count": row.null_count,
            "distinct_count": row.distinct_count,
            "min_value": row.min_value,
            "max_value": row.max_value,
            "avg_value": row.avg_value,
            "stddev_value": row.stddev_value,
            "extra": row.extra_json,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Table Status Data Service
# (mirrors Java TableCurrentDataQualityStatusModel / TableStatusCache)
# ─────────────────────────────────────────────────────────────────────────────

class TableStatusDataService:
    """
    Mirrors Java TableCurrentDataQualityStatusModel / ColumnCurrentDataQualityStatusModel /
    CheckCurrentDataQualityStatusModel / TableStatusCacheImpl.

    Builds a current status view by reading the most recent check results from the DB.
    """

    def build_table_status(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
    ) -> Optional[TableCurrentDataQualityStatusModel]:
        """
        Build the current DQ status for a table from the latest stored results.
        Mirrors Java CurrentDataQualityStatusHolder.getTableStatus().
        """
        svc = CheckResultsDataService()

        # Get most recent run for this table
        with get_session() as s:
            run_stmt = select(ResultRun).where(
                col(ResultRun.connection) == connection,
                col(ResultRun.table) == table,
            )
            if schema:
                run_stmt = run_stmt.where(col(ResultRun.schema) == schema)
            run_stmt = run_stmt.order_by(col(ResultRun.created_at).desc()).limit(1)
            latest_run = s.exec(run_stmt).first()

        if not latest_run:
            return None

        # Get all check results for this run
        with get_session() as s:
            chk_rows = s.exec(
                select(CheckResultRow).where(
                    CheckResultRow.run_id == latest_run.id  # type: ignore[arg-type]
                )
            ).all()

        # Build per-column status
        column_map: Dict[str, List[CheckCurrentDataQualityStatusModel]] = {}
        table_level_checks: List[CheckCurrentDataQualityStatusModel] = []

        for chk in chk_rows:
            check_status = CheckCurrentDataQualityStatusModel(
                check_name=chk.check_name,
                severity=chk.severity,
                last_run_at=latest_run.created_at,
                message=chk.message,
            )
            col_name = latest_run.column
            if col_name:
                column_map.setdefault(col_name, []).append(check_status)
            else:
                table_level_checks.append(check_status)

        # Build column status models
        SEV_ORDER = {"valid": 0, "warning": 1, "error": 2, "fatal": 3, "execution_error": 4}
        col_statuses: Dict[str, ColumnCurrentDataQualityStatusModel] = {}
        for col_name, checks in column_map.items():
            highest = max(checks, key=lambda c: SEV_ORDER.get(c.severity, 0)).severity
            col_statuses[col_name] = ColumnCurrentDataQualityStatusModel(
                column=col_name, highest_severity=highest, checks=checks
            )

        # Determine table highest severity
        all_severities = [c.severity for c in table_level_checks]
        all_severities += [cs.highest_severity for cs in col_statuses.values()]
        table_highest = max(
            all_severities,
            key=lambda s: SEV_ORDER.get(s, 0),
            default="valid",
        )

        return TableCurrentDataQualityStatusModel(
            connection=connection,
            schema=schema,
            table=table,
            highest_severity=table_highest,
            last_checked_at=latest_run.created_at,
            column_statuses=col_statuses,
            table_checks=table_level_checks,
        )

    def get_status_overview(
        self,
        connection: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        """
        Return DQ status overview across all recent result runs.
        Mirrors Java TableCurrentDataQualityStatusFilterParameters.
        """
        with get_session() as s:
            stmt = select(ResultRun)
            if connection:
                stmt = stmt.where(col(ResultRun.connection) == connection)
            stmt = stmt.order_by(col(ResultRun.created_at).desc()).limit(limit)
            runs = s.exec(stmt).all()

        seen: Dict[str, dict] = {}
        for run in runs:
            key = f"{run.connection}/{run.schema}/{run.table}"
            if key not in seen:
                seen[key] = {
                    "connection": run.connection,
                    "schema": run.schema,
                    "table": run.table,
                    "highest_severity": run.highest_severity,
                    "last_checked_at": run.created_at.isoformat() + "Z",
                }
        return list(seen.values())

