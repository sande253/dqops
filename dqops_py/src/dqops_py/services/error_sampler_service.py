"""
Error sampling execution service — Python equivalent of Java
ErrorSamplerExecutionService / TableErrorSamplerExecutionService.

Executes error sampling queries that return the actual failing rows
for a check, so users can inspect why a check failed.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ErrorSamplerExecutionStatistics:
    """Mirrors Java ErrorSamplerExecutionStatistics."""

    def __init__(self):
        self.tables_sampled: int = 0
        self.checks_sampled: int = 0
        self.rows_collected: int = 0
        self.errors: int = 0
        self.started_at: datetime = datetime.now(timezone.utc)
        self.finished_at: Optional[datetime] = None

    def finish(self):
        self.finished_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict:
        duration = None
        if self.finished_at:
            duration = (self.finished_at - self.started_at).total_seconds()
        return {
            "tables_sampled": self.tables_sampled,
            "checks_sampled": self.checks_sampled,
            "rows_collected": self.rows_collected,
            "errors": self.errors,
            "duration_seconds": duration,
            "started_at": self.started_at.isoformat() + "Z",
            "finished_at": self.finished_at.isoformat() + "Z" if self.finished_at else None,
        }


class ErrorSamplerExecutionService:
    """
    Executes error sampling for failed checks.

    Mirrors Java ErrorSamplerExecutionService / TableErrorSamplerExecutionService.
    When a check fails, this service runs a secondary query to retrieve
    the specific rows that caused the failure.
    """

    def __init__(self):
        from .definitions_loader import DefinitionsLoader
        from .sql_template_engine import get_template_engine
        self._loader = DefinitionsLoader()
        self._template_engine = get_template_engine()

    def collect_error_samples(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str],
        sensor_name: str,
        check_parameters: Optional[Dict[str, Any]] = None,
        max_sample_rows: int = 100,
        connector=None,
    ) -> Dict[str, Any]:
        """
        Run an error sampling query for a failed check and return failing rows.

        Mirrors Java CollectErrorSamplesQueueJob / ErrorSamplerExecutionServiceImpl.

        Parameters
        ----------
        connection, schema, table, column : str
        sensor_name : str
        check_parameters : dict, optional  Extra SQL parameters (thresholds etc.)
        max_sample_rows : int
        connector : SQLConnector, optional

        Returns
        -------
        dict with keys: rows, row_count, sampled_at, sensor_name, executed_sql
        """
        from . import checks_engine as eng

        stats = ErrorSamplerExecutionStatistics()

        if connector is None:
            conns = self._loader.load_connections()
            cfg = conns.get(connection)
            if not cfg:
                return {
                    "error": f"Connection '{connection}' not found",
                    "rows": [],
                    "row_count": 0,
                }
            try:
                connector = eng._make_connector(cfg)
            except Exception as exc:
                return {"error": str(exc), "rows": [], "row_count": 0}

        # Build context for the error sampling SQL
        params = check_parameters or {}
        context = {
            "schema": schema,
            "table": table,
            "column": column,
            "accepted_values": params.get("accepted_values", []),
            "regex_pattern": params.get("regex_pattern", ""),
            "min_value": params.get("min_value"),
            "max_value": params.get("max_value"),
            "partition_column": params.get("partition_column"),
            "since_days": params.get("since_days"),
        }

        # Try to render error sampling SQL
        try:
            error_sql = self._build_error_sample_sql(
                sensor_name, context, max_sample_rows
            )
        except Exception as exc:
            error_sql = None
            logger.warning("Could not render error sampling SQL: %s", exc)

        rows = []
        executed_sql = error_sql

        if error_sql:
            rows = self._execute_sample_query(connector, error_sql)
        else:
            # Fallback: return column stats as proxy info
            try:
                col_stats = connector.column_stats(schema, table, column or "")
                rows = [col_stats]
            except Exception:
                pass

        stats.tables_sampled = 1
        stats.checks_sampled = 1
        stats.rows_collected = len(rows)
        stats.finish()

        return {
            "connection": connection,
            "schema": schema,
            "table": table,
            "column": column,
            "sensor_name": sensor_name,
            "rows": rows,
            "row_count": len(rows),
            "max_sample_rows": max_sample_rows,
            "executed_sql": executed_sql,
            "sampled_at": datetime.now(timezone.utc).isoformat() + "Z",
            "statistics": stats.to_dict(),
        }

    def collect_error_samples_for_table(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        failed_checks: List[Dict[str, Any]],
        max_sample_rows: int = 100,
    ) -> Dict[str, Any]:
        """
        Run error sampling for multiple failed checks on one table.

        Mirrors Java TableErrorSamplerExecutionService.

        Parameters
        ----------
        connection, schema, table : str
        failed_checks : list of dict
            Each dict: {sensor_name, column, check_parameters}
        max_sample_rows : int

        Returns
        -------
        dict  keyed by sensor_name with sample results per check.
        """
        from . import checks_engine as eng

        conns = self._loader.load_connections()
        cfg = conns.get(connection)
        connector = None
        if cfg:
            try:
                connector = eng._make_connector(cfg)
            except Exception as exc:
                return {"error": str(exc)}

        results = {}
        for check in failed_checks:
            sensor_name = check.get("sensor_name", "")
            column = check.get("column")
            params = check.get("check_parameters", {})

            result = self.collect_error_samples(
                connection=connection,
                schema=schema,
                table=table,
                column=column,
                sensor_name=sensor_name,
                check_parameters=params,
                max_sample_rows=max_sample_rows,
                connector=connector,
            )
            key = f"{sensor_name}.{column}" if column else sensor_name
            results[key] = result

        return {
            "connection": connection,
            "schema": schema,
            "table": table,
            "checks_sampled": len(results),
            "results": results,
        }

    def persist_error_samples(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str],
        sensor_name: str,
        run_id: int,
        rows: List[dict],
    ) -> int:
        """
        Persist sampled error rows to the database.
        Mirrors Java SavingErrorSamplesResultsEvent.

        Returns number of rows persisted.
        """
        from ..db import get_session
        from ..models.persist import ErrorSample

        saved = 0
        with get_session() as s:
            for row in rows:
                sample = ErrorSample(
                    connection=connection,
                    schema=schema,
                    table=table,
                    column=column,
                    check_name=sensor_name,
                    severity="error",
                    sample_json=row,
                    row_count_sampled=1,
                )
                s.add(sample)
                saved += 1
            s.commit()
        return saved

    def _build_error_sample_sql(
        self,
        sensor_name: str,
        context: Dict[str, Any],
        max_rows: int,
    ) -> str:
        """Build a SQL query that returns the failing rows for a sensor."""
        schema = context.get("schema")
        table = context.get("table", "")
        col = context.get("column")
        ftn = f"{schema}.{table}" if schema else table

        # Sensor-specific WHERE conditions
        where_clause = self._build_where_clause(sensor_name, context)

        if where_clause:
            sql = f"SELECT * FROM {ftn} WHERE {where_clause} LIMIT {max_rows}"
        else:
            sql = f"SELECT * FROM {ftn} LIMIT {max_rows}"

        return sql

    @staticmethod
    def _build_where_clause(sensor_name: str, context: Dict[str, Any]) -> str:
        """Build a WHERE condition that isolates failing rows for a sensor."""
        col = context.get("column")
        if not col:
            return ""

        qc = f'"{col}"'

        if "null_percent" in sensor_name or "not_null" in sensor_name:
            return f"{qc} IS NULL"

        if "duplicates" in sensor_name:
            return (
                f"{qc} IN (SELECT {qc} FROM {{table}} "
                f"GROUP BY {qc} HAVING COUNT(*) > 1)"
            )

        if "accepted_values" in sensor_name:
            vals = context.get("accepted_values") or []
            if vals:
                quoted = ", ".join(f"'{v}'" for v in vals)
                return f"CAST({qc} AS VARCHAR) NOT IN ({quoted})"
            return ""

        if "regex" in sensor_name:
            pattern = context.get("regex_pattern", "")
            if pattern:
                return f"NOT regexp_like(CAST({qc} AS VARCHAR), '{pattern}')"
            return ""

        min_v = context.get("min_value")
        max_v = context.get("max_value")
        if ("range" in sensor_name or "bounds" in sensor_name) and (min_v is not None or max_v is not None):
            conds = []
            if min_v is not None:
                conds.append(f"{qc} < {min_v}")
            if max_v is not None:
                conds.append(f"{qc} > {max_v}")
            return " OR ".join(conds)

        return ""

    @staticmethod
    def _execute_sample_query(connector, sql: str) -> List[dict]:
        """Execute sample SQL and return list of row dicts."""
        try:
            if hasattr(connector, "_conn"):
                with connector._conn() as c:
                    cur = c.cursor()
                    cur.execute(sql)
                    cols = [desc[0] for desc in cur.description] if cur.description else []
                    return [dict(zip(cols, row)) for row in cur.fetchall()]
            if hasattr(connector, "_con"):
                result = connector._con.execute(sql)
                cols = [d[0] for d in result.description] if result.description else []
                return [dict(zip(cols, row)) for row in result.fetchall()]
        except Exception as exc:
            logger.warning("Error sample query failed: %s", exc)
        return []

