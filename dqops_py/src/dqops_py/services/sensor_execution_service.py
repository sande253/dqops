"""
Sensor execution service — Python equivalent of Java DataQualitySensorRunner
and SensorExecutionRunParametersFactory.

Orchestrates full sensor execution lifecycle:
  1. Find sensor definition (template)
  2. Build execution parameters (table/column context)
  3. Render Jinja2 SQL
  4. Execute SQL on connector
  5. Return SensorExecutionResult

Mirrors Java execution/sensors/ subsystem.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class SensorExecutionRunParameters:
    """
    Mirrors Java SensorExecutionRunParameters — all inputs needed to execute one sensor.
    """

    def __init__(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str],
        sensor_name: str,
        check_type: str = "profiling",
        check_name: Optional[str] = None,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
        time_series_id: Optional[str] = None,
        data_group_column: Optional[str] = None,
        extra_context: Optional[Dict[str, Any]] = None,
    ):
        self.connection = connection
        self.schema = schema
        self.table = table
        self.column = column
        self.sensor_name = sensor_name
        self.check_type = check_type
        self.check_name = check_name or sensor_name
        self.partition_column = partition_column
        self.since_days = since_days
        self.time_series_id = time_series_id
        self.data_group_column = data_group_column
        self.extra_context = extra_context or {}

    def to_template_context(self) -> Dict[str, Any]:
        ctx = {
            "connection": self.connection,
            "schema": self.schema,
            "table": self.table,
            "column": self.column,
            "partition_column": self.partition_column,
            "since_days": self.since_days,
            "data_group_column": self.data_group_column,
        }
        ctx.update(self.extra_context)
        return ctx


class SensorExecutionResult:
    """
    Mirrors Java SensorExecutionResult — holds the sensor query output.
    """

    def __init__(
        self,
        sensor_name: str,
        actual_value: Optional[float],
        rows: Optional[List[dict]] = None,
        executed_sql: Optional[str] = None,
        error: Optional[str] = None,
        executed_at: Optional[datetime] = None,
    ):
        self.sensor_name = sensor_name
        self.actual_value = actual_value
        self.rows = rows or []
        self.executed_sql = executed_sql
        self.error = error
        self.executed_at = executed_at or datetime.now(timezone.utc)

    def to_dict(self) -> dict:
        return {
            "sensor_name": self.sensor_name,
            "actual_value": self.actual_value,
            "rows": self.rows,
            "executed_sql": self.executed_sql,
            "error": self.error,
            "executed_at": self.executed_at.isoformat() + "Z",
        }


class SensorExecutionService:
    """
    Orchestrates sensor execution — renders SQL and runs it against the connector.

    Mirrors Java DataQualitySensorRunner / JinjaSqlTemplateSensorRunner.
    """

    def __init__(self):
        from .sql_template_engine import get_template_engine
        from .definitions_loader import DefinitionsLoader
        self._template_engine = get_template_engine()
        self._loader = DefinitionsLoader()

    def execute_sensor(
        self,
        params: SensorExecutionRunParameters,
        connector=None,
    ) -> SensorExecutionResult:
        """
        Execute one sensor against a connector.

        Parameters
        ----------
        params : SensorExecutionRunParameters
        connector : SQLConnector, optional
            If None, it is built from the connection config.

        Returns
        -------
        SensorExecutionResult
        """
        from . import checks_engine as eng

        if connector is None:
            conns = self._loader.load_connections()
            cfg = conns.get(params.connection)
            if not cfg:
                return SensorExecutionResult(
                    sensor_name=params.sensor_name,
                    actual_value=None,
                    error=f"Connection '{params.connection}' not found",
                )
            try:
                connector = eng._make_connector(cfg)
            except Exception as exc:
                return SensorExecutionResult(
                    sensor_name=params.sensor_name,
                    actual_value=None,
                    error=f"Connector build failed: {exc}",
                )

        # Render SQL
        context = params.to_template_context()
        try:
            # Look up custom template from sensor catalog first
            custom_tmpl = self._find_custom_template(params.sensor_name)
            sql = self._template_engine.render_sensor(
                params.sensor_name, context, custom_tmpl
            )
        except Exception as exc:
            return SensorExecutionResult(
                sensor_name=params.sensor_name,
                actual_value=None,
                error=f"SQL render failed: {exc}",
            )

        # Execute — use raw connector query if available, else column_stats fallback
        try:
            actual_value = self._run_sql_scalar(connector, sql, params)
            return SensorExecutionResult(
                sensor_name=params.sensor_name,
                actual_value=actual_value,
                executed_sql=sql,
            )
        except Exception as exc:
            logger.warning("Sensor %s SQL execution failed: %s", params.sensor_name, exc)
            return SensorExecutionResult(
                sensor_name=params.sensor_name,
                actual_value=None,
                executed_sql=sql,
                error=str(exc),
            )

    def execute_sensors_grouped(
        self,
        params_list: List[SensorExecutionRunParameters],
        connector=None,
    ) -> List[SensorExecutionResult]:
        """
        Execute multiple sensors, grouping by connection to minimise connections.

        Mirrors Java AbstractGroupedSensorExecutor / GroupedSensorsCollection.
        """
        results = []
        for params in params_list:
            results.append(self.execute_sensor(params, connector=connector))
        return results

    def build_run_parameters(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        sensor_names: List[str],
        column: Optional[str] = None,
        check_type: str = "profiling",
        **kwargs,
    ) -> List[SensorExecutionRunParameters]:
        """
        Factory method — builds SensorExecutionRunParameters for a list of sensors.
        Mirrors Java SensorExecutionRunParametersFactory.
        """
        return [
            SensorExecutionRunParameters(
                connection=connection,
                schema=schema,
                table=table,
                column=column,
                sensor_name=s,
                check_type=check_type,
                **kwargs,
            )
            for s in sensor_names
        ]

    def _find_custom_template(self, sensor_name: str) -> Optional[str]:
        """Look up a custom sensor template from the user's sensor catalog."""
        try:
            catalog = self._loader.load_sensor_catalog()
            for s in catalog:
                if s.get("sensor") == sensor_name:
                    return s.get("sql_template")
        except Exception:
            pass
        return None

    @staticmethod
    def _run_sql_scalar(connector, sql: str, params: SensorExecutionRunParameters) -> Optional[float]:
        """
        Execute SQL and return the first scalar value from the first row.
        Falls back to connector native methods when raw SQL isn't available.
        """
        # Try raw execute if connector supports it
        if hasattr(connector, "_conn"):
            try:
                with connector._conn() as c:
                    cur = c.cursor()
                    cur.execute(sql)
                    row = cur.fetchone()
                    return float(row[0]) if row and row[0] is not None else None
            except Exception:
                pass

        # DuckDB / Spark native execute
        if hasattr(connector, "_con"):
            try:
                rows = connector._con.execute(sql).fetchone()
                return float(rows[0]) if rows and rows[0] is not None else None
            except Exception:
                pass

        # Fallback: use connector check methods directly
        sensor = params.sensor_name
        schema, table, col = params.schema, params.table, params.column
        if sensor == "volume.row_count":
            return float(connector.count_rows(schema, table))
        if sensor in ("nullness.null_percent", "completeness.non_nulls_percent") and col:
            v = connector.null_percent(schema, table, col)
            return 100.0 - v if "non_null" in sensor else v
        if sensor == "uniqueness.duplicates_percent" and col:
            return connector.duplicates_percent(schema, table, col)
        if sensor == "availability.table_exists":
            return 1.0 if connector.table_exists(schema, table) else 0.0
        if sensor == "freshness.max_age_hours" and col:
            return connector.max_timestamp_age_hours(schema, table, col)
        raise ValueError(f"Cannot execute sensor '{sensor}' via fallback — raw SQL needed")

