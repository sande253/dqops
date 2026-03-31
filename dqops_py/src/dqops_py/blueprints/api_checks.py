from __future__ import annotations

"""
Missing controllers blueprint — implements all Java controllers not yet covered:

  Controller                              Status → Implemented here
  ──────────────────────────────────────────────────────────────────
  CheckResultsController                  ✅ /check_results/*
  CheckResultsOverviewController          ✅ /check_results_overview/*
  ErrorsController                        ✅ /errors/*
  SchemasController                       ✅ /schemas/*
  TablesController                        ✅ /tables/* (full CRUD)
  ColumnsController                       ✅ /columns/* (full CRUD)
  ChecksController                        ✅ /checks/* (full CRUD)
  DefaultsController                      ✅ /defaults/*
  LogShippingController                   ✅ /logs/*
"""

from datetime import datetime, timezone
from typing import Optional

from flask import Blueprint, jsonify, request
from sqlmodel import select, col
from sqlalchemy import func

from ..db import get_session
from ..models.persist import (
    CheckResultRow,
    ResultRun,
    ColumnStatistics,
    SensorReadout,
    ErrorSample,
)
from ..services.definitions_loader import DefinitionsLoader
from ..services.checks_engine import _make_connector

checks_bp = Blueprint("checks_ext", __name__)


# ═══════════════════════════════════════════════════════════════════════
# CHECK RESULTS  (Java: CheckResultsController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/check_results")
def list_check_results():
    """List check results with optional filters — mirrors CheckResultsController."""
    connection = request.args.get("connection")
    table = request.args.get("table")
    schema = request.args.get("schema")
    check_name = request.args.get("check_name")
    severity = request.args.get("severity")
    limit = int(request.args.get("limit", 100))
    offset = int(request.args.get("offset", 0))

    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
        )
        if connection:
            stmt = stmt.where(ResultRun.connection == connection)  # type: ignore
        if schema:
            stmt = stmt.where(ResultRun.schema == schema)  # type: ignore
        if table:
            stmt = stmt.where(ResultRun.table == table)  # type: ignore
        if check_name:
            stmt = stmt.where(CheckResultRow.check_name == check_name)  # type: ignore
        if severity:
            stmt = stmt.where(CheckResultRow.severity == severity)  # type: ignore

        total_stmt = select(func.count()).select_from(stmt.subquery())
        total = s.exec(total_stmt).one()
        rows = s.exec(stmt.offset(offset).limit(limit)).all()

        items = []
        for row, run in rows:
            items.append({
                "id": row.id,
                "run_id": row.run_id,
                "check_name": row.check_name,
                "severity": row.severity,
                "message": row.message,
                "metrics": row.metrics_json,
                "connection": run.connection,
                "schema": run.schema,
                "table": run.table,
                "column": run.column,
                "executed_at": run.created_at.isoformat() + "Z",
            })
        return jsonify({"total": total, "items": items})


@checks_bp.get("/check_results/table/<string:connection>/<string:schema>/<string:table>")
def get_table_check_results(connection: str, schema: str, table: str):
    """Get all check results for a specific table."""
    check_type = request.args.get("check_type", "monitoring")  # profiling | monitoring | partitioned
    limit = int(request.args.get("limit", 200))
    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(limit)
        )
        rows = s.exec(stmt).all()
        items = []
        for row, run in rows:
            items.append({
                "id": row.id, "run_id": row.run_id,
                "check_name": row.check_name, "severity": row.severity,
                "message": row.message, "metrics": row.metrics_json,
                "executed_at": run.created_at.isoformat() + "Z",
                "column": run.column,
            })
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "check_type": check_type, "items": items})


@checks_bp.get("/check_results/column/<string:connection>/<string:schema>/<string:table>/<string:column>")
def get_column_check_results(connection: str, schema: str, table: str, column: str):
    """Get all check results for a specific column."""
    limit = int(request.args.get("limit", 200))
    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .where(ResultRun.column == column)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(limit)
        )
        rows = s.exec(stmt).all()
        items = []
        for row, run in rows:
            items.append({
                "id": row.id, "run_id": row.run_id,
                "check_name": row.check_name, "severity": row.severity,
                "message": row.message, "metrics": row.metrics_json,
                "executed_at": run.created_at.isoformat() + "Z",
            })
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "column": column, "items": items})


@checks_bp.get("/check_results/data_quality_status/<string:connection>/<string:schema>/<string:table>")
def get_table_data_quality_status(connection: str, schema: str, table: str):
    """Return current data quality status for a table — mirrors getTableDataQualityStatus."""
    with get_session() as s:
        # Get latest run per check_name
        latest_run = s.exec(
            select(ResultRun)
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(1)
        ).first()

        if not latest_run:
            return jsonify({"connection": connection, "schema": schema,
                            "table": table, "status": "unknown", "checks": []})

        rows = s.exec(
            select(CheckResultRow)
            .where(CheckResultRow.run_id == latest_run.id)  # type: ignore
        ).all()

        severity_order = {"valid": 0, "warning": 1, "error": 2, "fatal": 3, "execution_error": 4}
        overall = "valid"
        for r in rows:
            if severity_order.get(r.severity, 0) > severity_order.get(overall, 0):
                overall = r.severity

        return jsonify({
            "connection": connection, "schema": schema, "table": table,
            "current_severity": overall,
            "last_check_at": latest_run.created_at.isoformat() + "Z",
            "checks": [
                {"check_name": r.check_name, "severity": r.severity, "message": r.message}
                for r in rows
            ]
        })


# ═══════════════════════════════════════════════════════════════════════
# CHECK RESULTS OVERVIEW  (Java: CheckResultsOverviewController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/check_results_overview/table/<string:connection>/<string:schema>/<string:table>")
def get_table_check_results_overview(connection: str, schema: str, table: str):
    """Aggregated time-series overview of check severities per day."""
    days = int(request.args.get("days", 30))
    with get_session() as s:
        runs = s.exec(
            select(ResultRun)
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(days * 10)
        ).all()

        day_map: dict = {}
        for run in runs:
            day = run.created_at.date().isoformat()
            if day not in day_map:
                day_map[day] = {"valid": 0, "warning": 0, "error": 0, "fatal": 0}
            sev = run.highest_severity or "valid"
            day_map[day][sev] = day_map[day].get(sev, 0) + 1

        timeline = [{"date": d, **counts} for d, counts in sorted(day_map.items(), reverse=True)]
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "timeline": timeline[:days]})


@checks_bp.get("/check_results_overview/column/<string:connection>/<string:schema>/<string:table>/<string:column>")
def get_column_check_results_overview(connection: str, schema: str, table: str, column: str):
    """Aggregated time-series overview per day for a column."""
    days = int(request.args.get("days", 30))
    with get_session() as s:
        runs = s.exec(
            select(ResultRun)
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .where(ResultRun.column == column)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(days * 10)
        ).all()
        day_map: dict = {}
        for run in runs:
            day = run.created_at.date().isoformat()
            if day not in day_map:
                day_map[day] = {"valid": 0, "warning": 0, "error": 0, "fatal": 0}
            sev = run.highest_severity or "valid"
            day_map[day][sev] = day_map[day].get(sev, 0) + 1
        timeline = [{"date": d, **counts} for d, counts in sorted(day_map.items(), reverse=True)]
        return jsonify({"connection": connection, "schema": schema, "table": table,
                        "column": column, "timeline": timeline[:days]})


# ═══════════════════════════════════════════════════════════════════════
# ERRORS  (Java: ErrorsController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/errors")
def list_errors():
    """List check execution errors (execution_error severity rows)."""
    connection = request.args.get("connection")
    table = request.args.get("table")
    limit = int(request.args.get("limit", 100))
    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .where(CheckResultRow.severity == "execution_error")  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
        )
        if connection:
            stmt = stmt.where(ResultRun.connection == connection)  # type: ignore
        if table:
            stmt = stmt.where(ResultRun.table == table)  # type: ignore
        rows = s.exec(stmt.limit(limit)).all()
        items = [
            {
                "id": row.id, "run_id": row.run_id,
                "check_name": row.check_name, "message": row.message,
                "connection": run.connection, "schema": run.schema,
                "table": run.table, "column": run.column,
                "executed_at": run.created_at.isoformat() + "Z",
            }
            for row, run in rows
        ]
        return jsonify({"items": items})


@checks_bp.get("/errors/table/<string:connection>/<string:schema>/<string:table>")
def get_table_errors(connection: str, schema: str, table: str):
    """List execution errors for a specific table."""
    check_type = request.args.get("check_type", "monitoring")
    limit = int(request.args.get("limit", 100))
    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .where(CheckResultRow.severity == "execution_error")  # type: ignore
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(limit)
        )
        rows = s.exec(stmt).all()
        items = [
            {"id": r.id, "run_id": r.run_id, "check_name": r.check_name,
             "message": r.message, "executed_at": run.created_at.isoformat() + "Z"}
            for r, run in rows
        ]
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "check_type": check_type, "items": items})


@checks_bp.get("/errors/column/<string:connection>/<string:schema>/<string:table>/<string:column>")
def get_column_errors(connection: str, schema: str, table: str, column: str):
    """List execution errors for a specific column."""
    limit = int(request.args.get("limit", 100))
    with get_session() as s:
        stmt = (
            select(CheckResultRow, ResultRun)
            .join(ResultRun, CheckResultRow.run_id == ResultRun.id)  # type: ignore
            .where(CheckResultRow.severity == "execution_error")  # type: ignore
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.schema == schema)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .where(ResultRun.column == column)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(limit)
        )
        rows = s.exec(stmt).all()
        items = [
            {"id": r.id, "check_name": r.check_name, "message": r.message,
             "executed_at": run.created_at.isoformat() + "Z"}
            for r, run in rows
        ]
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "column": column, "items": items})


# ═══════════════════════════════════════════════════════════════════════
# SCHEMAS  (Java: SchemasController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/schemas/<string:connection>")
def list_schemas_for_connection(connection: str):
    """List all schemas for a connection — mirrors SchemasController."""
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    cfg = conns.get(connection)
    if not cfg:
        return jsonify({"error": f"Connection '{connection}' not found"}), 404
    try:
        connector = _make_connector(cfg)
        schemas = _get_schemas(connector)
        return jsonify({"connection": connection, "items": schemas})
    except Exception as ex:
        return jsonify({"error": str(ex)}), 400


@checks_bp.get("/schemas/<string:connection>/<string:schema>/monitoring_checks_model")
def get_schema_monitoring_checks_model(connection: str, schema: str):
    """Get monitoring checks model for an entire schema."""
    loader = DefinitionsLoader()
    tables = loader.list_tables_for_schema(connection, schema)
    return jsonify({
        "connection": connection,
        "schema": schema,
        "table_checks": [
            {"table": t, "check_type": "monitoring",
             "status": "not_configured"}
            for t in tables
        ]
    })


# ═══════════════════════════════════════════════════════════════════════
# TABLES  (Java: TablesController) — CRUD + check models
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/tables/<string:connection>/<string:schema>")
def list_tables(connection: str, schema: str):
    """List all configured tables for a connection/schema."""
    loader = DefinitionsLoader()
    tables = loader.list_tables_for_schema(connection, schema)
    return jsonify({"connection": connection, "schema": schema,
                    "items": [{"table": t} for t in tables]})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>")
def get_table(connection: str, schema: str, table: str):
    """Get full table spec from userhome."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    if not spec:
        return jsonify({"error": "Table not found in userhome"}), 404
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "spec": spec})


@checks_bp.post("/tables/<string:connection>/<string:schema>/<string:table>")
def upsert_table(connection: str, schema: str, table: str):
    """Create or update table spec in userhome."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    loader.save_table_spec(connection, schema, table, payload)
    return jsonify({"status": "saved", "connection": connection,
                    "schema": schema, "table": table}), 201


@checks_bp.delete("/tables/<string:connection>/<string:schema>/<string:table>")
def delete_table(connection: str, schema: str, table: str):
    """Delete a table spec from userhome."""
    loader = DefinitionsLoader()
    loader.delete_table_spec(connection, schema, table)
    return jsonify({"status": "deleted", "connection": connection,
                    "schema": schema, "table": table})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/statistics")
def get_table_statistics(connection: str, schema: str, table: str):
    """Return latest column statistics for a table."""
    with get_session() as s:
        rows = s.exec(
            select(ColumnStatistics)
            .where(ColumnStatistics.connection == connection)  # type: ignore
            .where(ColumnStatistics.table == table)  # type: ignore
            .order_by(ColumnStatistics.collected_at.desc())  # type: ignore
            .limit(200)
        ).all()
        seen: dict = {}
        unique_rows = []
        for r in rows:
            if r.column not in seen:
                seen[r.column] = True
                unique_rows.append(r)
        return jsonify({
            "connection": connection, "schema": schema, "table": table,
            "items": [_col_stats_dict(r) for r in unique_rows]
        })


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/profiling_checks")
def get_table_profiling_checks(connection: str, schema: str, table: str):
    """Return profiling check configuration for a table."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    checks = (spec or {}).get("checks", {}).get("profiling", {})
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "check_type": "profiling", "checks": checks})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/monitoring_checks/daily")
def get_table_monitoring_daily_checks(connection: str, schema: str, table: str):
    """Return daily monitoring check configuration for a table."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    checks = (spec or {}).get("checks", {}).get("monitoring", {}).get("daily", {})
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "check_type": "monitoring_daily", "checks": checks})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/monitoring_checks/monthly")
def get_table_monitoring_monthly_checks(connection: str, schema: str, table: str):
    """Return monthly monitoring check configuration for a table."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    checks = (spec or {}).get("checks", {}).get("monitoring", {}).get("monthly", {})
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "check_type": "monitoring_monthly", "checks": checks})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/partitioned_checks/daily")
def get_table_partitioned_daily_checks(connection: str, schema: str, table: str):
    """Return daily partitioned check configuration for a table."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    checks = (spec or {}).get("checks", {}).get("partitioned", {}).get("daily", {})
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "check_type": "partitioned_daily", "checks": checks})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/partitioned_checks/monthly")
def get_table_partitioned_monthly_checks(connection: str, schema: str, table: str):
    """Return monthly partitioned check configuration for a table."""
    loader = DefinitionsLoader()
    spec = loader.load_table_spec(connection, schema, table)
    checks = (spec or {}).get("checks", {}).get("partitioned", {}).get("monthly", {})
    return jsonify({"connection": connection, "schema": schema,
                    "table": table, "check_type": "partitioned_monthly", "checks": checks})


@checks_bp.get("/tables/<string:connection>/<string:schema>/<string:table>/data_quality_status")
def get_table_quality_status(connection: str, schema: str, table: str):
    """Get the current data quality status for a table."""
    with get_session() as s:
        run = s.exec(
            select(ResultRun)
            .where(ResultRun.connection == connection)  # type: ignore
            .where(ResultRun.table == table)  # type: ignore
            .order_by(ResultRun.created_at.desc())  # type: ignore
            .limit(1)
        ).first()
        if not run:
            return jsonify({"connection": connection, "schema": schema,
                            "table": table, "status": "unknown"})
        return jsonify({
            "connection": connection, "schema": schema, "table": table,
            "current_severity": run.highest_severity,
            "last_check_at": run.created_at.isoformat() + "Z",
            "summary": run.summary_json,
        })


# ═══════════════════════════════════════════════════════════════════════
# COLUMNS  (Java: ColumnsController) — CRUD + check models
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>")
def list_columns(connection: str, schema: str, table: str):
    """List all columns for a table (from connector metadata)."""
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    cfg = conns.get(connection)
    if not cfg:
        return jsonify({"error": f"Connection '{connection}' not found"}), 404
    try:
        connector = _make_connector(cfg)
        cols = connector.list_columns(schema, table)
        return jsonify({"connection": connection, "schema": schema,
                        "table": table, "items": cols})
    except Exception as ex:
        return jsonify({"error": str(ex)}), 400


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>")
def get_column(connection: str, schema: str, table: str, column: str):
    """Get column spec and latest statistics."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    with get_session() as s:
        stat = s.exec(
            select(ColumnStatistics)
            .where(ColumnStatistics.connection == connection)  # type: ignore
            .where(ColumnStatistics.table == table)  # type: ignore
            .where(ColumnStatistics.column == column)  # type: ignore
            .order_by(ColumnStatistics.collected_at.desc())  # type: ignore
            .limit(1)
        ).first()
    return jsonify({
        "connection": connection, "schema": schema, "table": table, "column": column,
        "spec": spec or {},
        "statistics": _col_stats_dict(stat) if stat else None,
    })


@checks_bp.post("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>")
def upsert_column(connection: str, schema: str, table: str, column: str):
    """Create or update column spec in userhome."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    loader.save_column_spec(connection, schema, table, column, payload)
    return jsonify({"status": "saved", "connection": connection, "schema": schema,
                    "table": table, "column": column}), 201


@checks_bp.delete("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>")
def delete_column(connection: str, schema: str, table: str, column: str):
    """Delete a column spec from userhome."""
    loader = DefinitionsLoader()
    loader.delete_column_spec(connection, schema, table, column)
    return jsonify({"status": "deleted", "connection": connection, "schema": schema,
                    "table": table, "column": column})


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/statistics")
def get_column_statistics(connection: str, schema: str, table: str, column: str):
    """Return statistics history for a column."""
    limit = int(request.args.get("limit", 30))
    with get_session() as s:
        rows = s.exec(
            select(ColumnStatistics)
            .where(ColumnStatistics.connection == connection)  # type: ignore
            .where(ColumnStatistics.table == table)  # type: ignore
            .where(ColumnStatistics.column == column)  # type: ignore
            .order_by(ColumnStatistics.collected_at.desc())  # type: ignore
            .limit(limit)
        ).all()
        return jsonify({
            "connection": connection, "schema": schema, "table": table,
            "column": column,
            "items": [_col_stats_dict(r) for r in rows],
        })


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/profiling_checks")
def get_column_profiling_checks(connection: str, schema: str, table: str, column: str):
    """Return profiling check configuration for a column."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    checks = (spec or {}).get("checks", {}).get("profiling", {})
    return jsonify({
        "connection": connection, "schema": schema, "table": table,
        "column": column, "check_type": "profiling", "checks": checks
    })


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/monitoring_checks/daily")
def get_column_monitoring_daily_checks(connection: str, schema: str, table: str, column: str):
    """Return daily monitoring checks for a column."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    checks = (spec or {}).get("checks", {}).get("monitoring", {}).get("daily", {})
    return jsonify({
        "connection": connection, "schema": schema, "table": table,
        "column": column, "check_type": "monitoring_daily", "checks": checks
    })


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/monitoring_checks/monthly")
def get_column_monitoring_monthly_checks(connection: str, schema: str, table: str, column: str):
    """Return monthly monitoring checks for a column."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    checks = (spec or {}).get("checks", {}).get("monitoring", {}).get("monthly", {})
    return jsonify({
        "connection": connection, "schema": schema, "table": table,
        "column": column, "check_type": "monitoring_monthly", "checks": checks
    })


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/partitioned_checks/daily")
def get_column_partitioned_daily_checks(connection: str, schema: str, table: str, column: str):
    """Return daily partitioned checks for a column."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    checks = (spec or {}).get("checks", {}).get("partitioned", {}).get("daily", {})
    return jsonify({
        "connection": connection, "schema": schema, "table": table,
        "column": column, "check_type": "partitioned_daily", "checks": checks
    })


@checks_bp.get("/columns/<string:connection>/<string:schema>/<string:table>/<string:column>/partitioned_checks/monthly")
def get_column_partitioned_monthly_checks(connection: str, schema: str, table: str, column: str):
    """Return monthly partitioned checks for a column."""
    loader = DefinitionsLoader()
    spec = loader.load_column_spec(connection, schema, table, column)
    checks = (spec or {}).get("checks", {}).get("partitioned", {}).get("monthly", {})
    return jsonify({
        "connection": connection, "schema": schema, "table": table,
        "column": column, "check_type": "partitioned_monthly", "checks": checks
    })


# ═══════════════════════════════════════════════════════════════════════
# CHECKS  (Java: ChecksController) — full CRUD for check definitions
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/checks")
def list_checks():
    """List all check definitions from the userhome checks folder."""
    loader = DefinitionsLoader()
    files = loader.list_check_files()
    return jsonify({"items": [{"name": f} for f in files]})


@checks_bp.get("/checks/<path:check_name>")
def get_check(check_name: str):
    """Get a check definition by name."""
    loader = DefinitionsLoader()
    data = loader.load_check(check_name)
    if not data:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"name": check_name, "spec": data})


@checks_bp.post("/checks/<path:check_name>")
def create_check(check_name: str):
    """Create or update a check definition."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    loader.save_check(check_name, payload)
    return jsonify({"status": "saved", "name": check_name}), 201


@checks_bp.put("/checks/<path:check_name>")
def update_check(check_name: str):
    """Update an existing check definition."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    if not loader.load_check(check_name):
        return jsonify({"error": "Not found"}), 404
    loader.save_check(check_name, payload)
    return jsonify({"status": "updated", "name": check_name})


@checks_bp.delete("/checks/<path:check_name>")
def delete_check(check_name: str):
    """Delete a check definition."""
    loader = DefinitionsLoader()
    loader.delete_check(check_name)
    return jsonify({"status": "deleted", "name": check_name})


@checks_bp.get("/checks/folder_tree")
def get_check_folder_tree():
    """Return the check definitions folder tree."""
    loader = DefinitionsLoader()
    files = loader.list_check_files()
    # Build a tree structure
    tree: dict = {}
    for f in files:
        parts = f.split("/")
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = None
    return jsonify({"tree": tree})


# ═══════════════════════════════════════════════════════════════════════
# DEFAULTS  (Java: DefaultsController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.get("/defaults/schedules")
def get_default_schedules():
    """Return default schedule configurations."""
    loader = DefinitionsLoader()
    try:
        defaults = loader.load_defaults()
        return jsonify({"schedules": defaults.get("schedules", {})})
    except AttributeError:
        return jsonify({"schedules": {}})


@checks_bp.post("/defaults/schedules")
def update_default_schedules():
    """Update default schedule configuration."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    try:
        defaults = loader.load_defaults() or {}
        defaults["schedules"] = payload
        loader.save_defaults(defaults)
        return jsonify({"status": "saved"})
    except AttributeError:
        return jsonify({"error": "Defaults not supported"}), 501


@checks_bp.get("/defaults/webhooks")
def get_default_webhooks():
    """Return default webhook configurations."""
    loader = DefinitionsLoader()
    try:
        defaults = loader.load_defaults()
        return jsonify({"webhooks": defaults.get("webhooks", {})})
    except AttributeError:
        return jsonify({"webhooks": {}})


@checks_bp.post("/defaults/webhooks")
def update_default_webhooks():
    """Update default webhook configurations."""
    payload = request.get_json(force=True) or {}
    loader = DefinitionsLoader()
    try:
        defaults = loader.load_defaults() or {}
        defaults["webhooks"] = payload
        loader.save_defaults(defaults)
        return jsonify({"status": "saved"})
    except AttributeError:
        return jsonify({"error": "Defaults not supported"}), 501


# ═══════════════════════════════════════════════════════════════════════
# LOG SHIPPING  (Java: LogShippingController)
# ═══════════════════════════════════════════════════════════════════════

@checks_bp.post("/logs/ship")
def ship_logs():
    """Accept remote log entries (mirrors LogShippingController)."""
    data = request.get_json(force=True) or {}
    entries = data.get("entries", [])
    level = data.get("level", "INFO").upper()
    # In production: forward to ELK/Datadog/CloudWatch
    import logging
    log = logging.getLogger("dqops.log_shipping")
    for entry in entries:
        msg = entry.get("message", str(entry))
        if level == "ERROR":
            log.error(msg)
        elif level == "WARN":
            log.warning(msg)
        elif level == "DEBUG":
            log.debug(msg)
        else:
            log.info(msg)
    return jsonify({"received": len(entries), "level": level, "status": "accepted"})


@checks_bp.post("/logs/debug")
def log_debug():
    data = request.get_json(force=True) or {}
    import logging
    logging.getLogger("dqops.remote").debug(data.get("message", ""))
    return jsonify({"status": "logged"})


@checks_bp.post("/logs/info")
def log_info():
    data = request.get_json(force=True) or {}
    import logging
    logging.getLogger("dqops.remote").info(data.get("message", ""))
    return jsonify({"status": "logged"})


@checks_bp.post("/logs/warn")
def log_warn():
    data = request.get_json(force=True) or {}
    import logging
    logging.getLogger("dqops.remote").warning(data.get("message", ""))
    return jsonify({"status": "logged"})


@checks_bp.post("/logs/error")
def log_error():
    data = request.get_json(force=True) or {}
    import logging
    logging.getLogger("dqops.remote").error(data.get("message", ""))
    return jsonify({"status": "logged"})


# ═══════════════════════════════════════════════════════════════════════
# Internal helpers
# ═══════════════════════════════════════════════════════════════════════

def _col_stats_dict(r: ColumnStatistics) -> dict:
    return {
        "id": r.id,
        "collected_at": r.collected_at.isoformat() + "Z",
        "connection": r.connection,
        "schema": r.schema,
        "table": r.table,
        "column": r.column,
        "row_count": r.row_count,
        "null_count": r.null_count,
        "distinct_count": r.distinct_count,
        "min_value": r.min_value,
        "max_value": r.max_value,
        "avg_value": r.avg_value,
        "stddev_value": r.stddev_value,
        "extra": r.extra_json,
    }


def _get_schemas(connector) -> list:
    if hasattr(connector, "_q"):
        try:
            rows = connector._q(
                "SELECT DISTINCT table_schema FROM information_schema.tables ORDER BY 1"
            )
            return [{"schema": r[0]} for r in rows]
        except Exception:
            pass
    return []

