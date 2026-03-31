from __future__ import annotations

from flask import Blueprint, jsonify, request
from typing import Dict
from sqlmodel import select
from sqlalchemy import func
from datetime import datetime, timezone

from ..db import get_session
from ..services.definitions_loader import DefinitionsLoader
import yaml
from ..models.persist import ResultRun, Incident
from ..models.persist import CheckResultRow
from ..models.persist import ColumnStatistics, ScheduleDB
from ..services.stats_service import StatsService
from ..services.checks_engine import _make_connector  # reuse connector factory

from ..services.checks_engine import run_checks_with_filters
from ..models.core import ConnectionConfig
from ..models.core import CheckResultSummary, SingleCheckResult

api_bp = Blueprint("api", __name__)


@api_bp.post("/run_checks")
def run_checks():
    payload = request.get_json(silent=True) or {}
    filters = payload.get("check_search_filters", {})
    result = run_checks_with_filters(filters)
    return jsonify(result)


@api_bp.get("/healthz")
def healthz():
    return jsonify({"status": "ok"})


@api_bp.get("/results")
def list_results():
    limit = int(request.args.get("limit", 50))
    offset = int(request.args.get("offset", 0))
    with get_session() as s:
        total = s.exec(select(func.count()).select_from(ResultRun)).one()
        stmt = (
            select(ResultRun)
            .order_by(ResultRun.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = s.exec(stmt).all()
        data = [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat() + "Z",
                "connection": r.connection,
                "schema": r.schema,
                "table": r.table,
                "column": r.column,
                "highest_severity": r.highest_severity,
                "summary": r.summary_json,
            }
            for r in rows
        ]
        return jsonify({"total": total, "items": data})


@api_bp.get("/incidents")
def list_incidents():
    only_open = request.args.get("open", "true").lower() in ("1", "true", "yes")
    with get_session() as s:
        stmt = select(Incident)
        if only_open:
            stmt = stmt.where(Incident.open.is_(True))
        stmt = stmt.order_by(Incident.open.desc(), Incident.opened_at.desc())
        rows = s.exec(stmt).all()
        data = [
            {
                "id": i.id,
                "opened_at": i.opened_at.isoformat() + "Z",
                "closed_at": i.closed_at.isoformat() + "Z" if i.closed_at else None,
                "connection": i.connection,
                "schema": i.schema,
                "table": i.table,
                "check_name": i.check_name,
                "severity": i.severity,
                "open": i.open,
                "last_message": i.last_message,
            }
            for i in rows
        ]
        return jsonify({"items": data})


@api_bp.get("/incidents/<int:incident_id>")
def get_incident(incident_id: int):
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc:
            return jsonify({"error": "Not found"}), 404
        data = {
            "id": inc.id,
            "opened_at": inc.opened_at.isoformat() + "Z",
            "closed_at": inc.closed_at.isoformat() + "Z" if inc.closed_at else None,
            "connection": inc.connection,
            "schema": inc.schema,
            "table": inc.table,
            "check_name": inc.check_name,
            "severity": inc.severity,
            "open": inc.open,
            "last_message": inc.last_message,
        }
        return jsonify(data)


@api_bp.post("/incidents/<int:incident_id>/close")
def close_incident(incident_id: int):
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc:
            return jsonify({"error": "Not found"}), 404
        inc.open = False
        inc.closed_at = datetime.now(timezone.utc)
        s.add(inc)
        return jsonify({"status": "closed", "id": incident_id})


@api_bp.get("/summary")
def get_summary():
    """Return aggregate counts by highest severity and a recent timeline of runs."""
    limit = int(request.args.get("limit", 200))
    with get_session() as s:
        stmt = select(ResultRun).order_by(ResultRun.created_at.desc()).limit(limit)
        rows = s.exec(stmt).all()
        counts = {k: 0 for k in ["valid", "warning", "error", "fatal", "execution_error"]}
        timeline = []
        for r in rows:
            sev = r.highest_severity or "valid"
            if sev not in counts:
                counts[sev] = 0
            counts[sev] += 1
            timeline.append({
                "created_at": r.created_at.isoformat() + "Z",
                "severity": sev,
                "connection": r.connection,
                "schema": r.schema,
                "table": r.table,
            })
        return jsonify({"counts": counts, "timeline": list(reversed(timeline))})


@api_bp.get("/kpis")
def get_kpis():
    """Return KPI metrics such as overall average score and per-day average score timeline."""
    days = int(request.args.get("days", 14))
    with get_session() as s:
        stmt = select(ResultRun).order_by(ResultRun.created_at.desc()).limit(1000)
        rows = s.exec(stmt).all()
        # overall
        scores = [float((r.summary_json or {}).get("score", 0.0)) for r in rows if r.summary_json]
        overall = round(sum(scores) / len(scores), 2) if scores else 0.0
        # daily timeline (UTC date)
        timeline_map = {}
        for r in rows:
            d = r.created_at.date().isoformat()
            sc = float((r.summary_json or {}).get("score", 0.0))
            if d not in timeline_map:
                timeline_map[d] = []
            timeline_map[d].append(sc)
        timeline = []
        for d, arr in sorted(timeline_map.items()):
            if len(timeline) >= days:
                continue
            avg = round(sum(arr) / len(arr), 2) if arr else 0.0
            timeline.append({"date": d, "avg_score": avg})
        return jsonify({"overall_avg_score": overall, "score_timeline": timeline})


@api_bp.get("/results/<int:run_id>")
def get_result_detail(run_id: int):
    with get_session() as s:
        run = s.get(ResultRun, run_id)
        if not run:
            return jsonify({"error": "Not found"}), 404
        rows = s.exec(select(CheckResultRow).where(CheckResultRow.run_id == run_id)).all()
        return jsonify({
            "id": run.id,
            "created_at": run.created_at.isoformat() + "Z",
            "connection": run.connection,
            "schema": run.schema,
            "table": run.table,
            "column": run.column,
            "highest_severity": run.highest_severity,
            "summary": run.summary_json,
            "checks": [
                {
                    "id": r.id,
                    "check_name": r.check_name,
                    "severity": r.severity,
                    "message": r.message,
                    "metrics": r.metrics_json,
                }
                for r in rows
            ],
        })


# --- Statistics API ---
@api_bp.post("/stats/compute")
def compute_stats():
    payload = request.get_json(force=True) or {}
    connection = payload.get("connection")
    schema = payload.get("schema")
    table = payload.get("table")
    columns = payload.get("columns")
    partition_column = payload.get("partition_column")
    since_days = payload.get("since_days")
    if not connection or not table:
        return jsonify({"error": "'connection' and 'table' are required"}), 400
    svc = StatsService()
    try:
        res = svc.compute_and_persist(connection, schema, table, columns, partition_column, since_days)
        return jsonify({"status": "ok", "stats": res})
    except Exception as ex:
        return jsonify({"error": str(ex)}), 400


@api_bp.get("/stats")
def get_stats():
    connection = request.args.get("connection")
    schema = request.args.get("schema")
    table = request.args.get("table")
    if not connection or not table:
        return jsonify({"error": "'connection' and 'table' are required"}), 400
    limit_per_column = int(request.args.get("per", 1))
    svc = StatsService()
    res = svc.latest_stats(connection, schema, table, limit_per_column)
    return jsonify({"items": res})


# --- Metadata (columns) ---
@api_bp.get("/metadata/columns")
def get_metadata_columns():
    connection = request.args.get("connection")
    schema = request.args.get("schema")
    table = request.args.get("table")
    if not connection or not table:
        return jsonify({"error": "'connection' and 'table' are required"}), 400
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    cfg = conns.get(connection)
    if not cfg:
        return jsonify({"error": f"Connection '{connection}' not found"}), 404
    try:
        connector = _make_connector(cfg)
        cols = connector.list_columns(schema, table)
        return jsonify({"items": cols})
    except Exception as ex:  # pragma: no cover
        return jsonify({"error": str(ex)}), 400


# --- Grouped summary ---
@api_bp.get("/summary/groups")
def get_group_summary():
    limit = int(request.args.get("limit", 500))
    with get_session() as s:
        stmt = select(ResultRun).order_by(ResultRun.created_at.desc()).limit(limit)
        rows = s.exec(stmt).all()
        agg: Dict[str | None, Dict[str, int]] = {}
        for r in rows:
            g = r.group1 or "(none)"
            sev = r.highest_severity or "valid"
            if g not in agg:
                agg[g] = {"valid": 0, "warning": 0, "error": 0, "fatal": 0, "execution_error": 0}
            if sev not in agg[g]:
                agg[g][sev] = 0
            agg[g][sev] += 1
        items = [{"group": k, "counts": v} for k, v in agg.items()]
        # Sort by errors+fatals desc
        def _score(x):
            c = x["counts"]
            return (c.get("fatal", 0) * 1000) + (c.get("error", 0) * 100) + c.get("warning", 0)
        items.sort(key=_score, reverse=True)
        return jsonify({"items": items})


# --- Catalog API (sensors/rules) ---
@api_bp.get("/catalog/sensors")
def catalog_sensors():
    sensors = [
        {"name": "availability.table_exists", "level": "table", "params": []},
        {"name": "volume.row_count", "level": "table", "params": ["partition_column", "since_days"]},
        {"name": "uniqueness.duplicates_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
        {"name": "consistency.accepted_values_in_set", "level": "column", "params": ["column", "accepted_values", "partition_column", "since_days"]},
        {"name": "validity.regex_invalid_percent", "level": "column", "params": ["column", "regex_pattern", "partition_column", "since_days"]},
        {"name": "nullness.null_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
        {"name": "bounds.value_in_range", "level": "column", "params": ["column", "min_value", "max_value", "partition_column", "since_days"]},
        {"name": "freshness.max_age_hours", "level": "table", "params": ["freshness_timestamp_column", "max_age_hours"]},
        {"name": "schema.column_exists", "level": "column", "params": ["column"]},
        {"name": "completeness.non_nulls_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
        {"name": "statistics.distinct_count", "level": "column", "params": ["column", "partition_column", "since_days"]},
    ]
    return jsonify({"items": sensors})


@api_bp.get("/catalog/rules")
def catalog_rules():
    # Simple threshold-based rule descriptions used by the engine
    rules = [
        {"name": "passed_when_zero", "applies_to": [
            "uniqueness.duplicates_percent",
            "consistency.accepted_values_in_set",
            "validity.regex_invalid_percent",
            "nullness.null_percent",
            "bounds.value_in_range"
        ]},
        {"name": "passed_when_true", "applies_to": [
            "availability.table_exists",
            "schema.column_exists"
        ]},
        {"name": "within_max_age", "applies_to": ["freshness.max_age_hours"]},
    ]
    return jsonify({"items": rules})


# --- DB-backed schedules CRUD ---
@api_bp.get("/schedules-db")
def list_db_schedules():
    with get_session() as s:
        rows = s.exec(select(ScheduleDB).order_by(ScheduleDB.id)).all()
        return jsonify({
            "items": [
                {
                    "id": r.id,
                    "enabled": r.enabled,
                    "connection": r.connection,
                    "schema": r.schema,
                    "table": r.table,
                    "column": r.column,
                    "cron": r.cron,
                    "last_run_at": r.last_run_at.isoformat() + "Z" if r.last_run_at else None,
                    "next_run_at": r.next_run_at.isoformat() + "Z" if r.next_run_at else None,
                }
                for r in rows
            ]
        })


@api_bp.post("/schedules-db")
def add_db_schedule():
    payload = request.get_json(force=True) or {}
    required = ["connection", "table", "cron"]
    if not all(payload.get(k) for k in required):
        return jsonify({"error": f"Missing fields: {required}"}), 400
    with get_session() as s:
        rec = ScheduleDB(
            enabled=bool(payload.get("enabled", True)),
            connection=payload.get("connection"),
            schema=payload.get("schema"),
            table=payload.get("table"),
            column=payload.get("column"),
            cron=payload.get("cron"),
        )
        s.add(rec)
        s.flush()
        return jsonify({"id": rec.id, "status": "created"})


@api_bp.delete("/schedules-db/<int:schedule_id>")
def delete_db_schedule(schedule_id: int):
    with get_session() as s:
        rec = s.get(ScheduleDB, schedule_id)
        if not rec:
            return jsonify({"error": "Not found"}), 404
        s.delete(rec)
        return jsonify({"status": "deleted", "id": schedule_id})


@api_bp.post("/results/ingest")
def ingest_results():
    """Ingest externally computed check results (e.g., from CSV ingestion utility).

    Expected payload:
    {
      "results": [
        {
          "connection": "...",
          "schema": "...",            # optional
          "table": "...",
          "column": "...",            # optional
          "check_name": "availability.table_exists",
          "severity": "valid|warning|error|fatal|execution_error",
          "executed_at": "2026-02-18T12:34:56Z",  # optional, informational
          "actual_value": 123,         # optional
          "expected_value": 456,       # optional
          "message": "..."            # optional
        }, ...
      ]
    }
    """
    payload = request.get_json(force=True) or {}
    items = payload.get("results", [])
    if not isinstance(items, list) or not items:
        return jsonify({"error": "results list is required"}), 400

    # Group records by (connection, schema, table, column)
    def _norm(v):
        if v is None:
            return None
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    groups: Dict[tuple, list] = {}
    for rec in items:
        if not isinstance(rec, dict):
            continue
        key = (
            _norm(rec.get("connection")),
            _norm(rec.get("schema")),
            _norm(rec.get("table")),
            _norm(rec.get("column")),
        )
        if not key[0] or not key[2]:
            # require connection and table
            continue
        groups.setdefault(key, []).append(rec)

    if not groups:
        return jsonify({"error": "no valid records (require connection and table)"}), 400

    severity_order = ["valid", "warning", "error", "fatal", "execution_error"]

    created_runs = 0
    created_rows = 0
    with get_session() as s:
        for (conn, sch, tbl, col), recs in groups.items():
            # Build a summary compatible with existing structure
            summary = CheckResultSummary()
            rows_to_add: list[CheckResultRow] = []
            for r in recs:
                sev = (r.get("severity") or "valid").lower()
                if sev not in severity_order:
                    sev = "execution_error"
                scr = SingleCheckResult(
                    check_name=r.get("check_name") or "external.check",
                    severity=sev,  # type: ignore[arg-type]
                    passed=sev == "valid",
                    metrics={k: r[k] for k in ("actual_value", "expected_value") if k in r and r[k] is not None},
                    message=r.get("message"),
                )
                summary.add(scr)
                rows_to_add.append(
                    CheckResultRow(
                        run_id=0,  # will be set after we create ResultRun
                        check_name=scr.check_name,
                        severity=scr.severity,
                        message=scr.message,
                        metrics_json=scr.metrics,
                    )
                )

            run = ResultRun(
                connection=conn,
                schema=sch,
                table=tbl,
                column=col,
                highest_severity=summary.highest_severity,
                summary_json={
                    "highest_severity": summary.highest_severity,
                    "executed_checks": summary.executed_checks,
                    "valid_results": summary.valid_results,
                    "warnings": summary.warnings,
                    "errors": summary.errors,
                    "fatals": summary.fatals,
                    "execution_errors": summary.execution_errors,
                },
                filters_json={},
            )
            s.add(run)
            s.flush()
            created_runs += 1

            for row in rows_to_add:
                row.run_id = run.id  # type: ignore[assignment]
                s.add(row)
                created_rows += 1

                # Incident handling (mirror engine logic): close on valid; open/update otherwise
                existing = s.exec(
                    select(Incident).where(
                        Incident.connection == conn,
                        Incident.schema == sch,
                        Incident.table == tbl,
                        Incident.check_name == row.check_name,
                        Incident.open.is_(True),
                    )
                ).first()
                if row.severity == "valid":
                    if existing is not None:
                        existing.open = False
                        existing.closed_at = datetime.now(timezone.utc)
                        s.add(existing)
                else:
                    if existing is None:
                        inc = Incident(
                            connection=conn,
                            schema=sch,
                            table=tbl,
                            check_name=row.check_name,
                            severity=row.severity,
                            open=True,
                            last_message=row.message,
                        )
                        s.add(inc)
                    else:
                        existing.severity = row.severity
                        existing.last_message = row.message
                        s.add(existing)

    return jsonify({"status": "ok", "groups": len(groups), "processed": len(items), "runs_created": created_runs, "rows_created": created_rows})


@api_bp.get("/connections")
def list_connections():
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    items = [
        {
            "name": c.name,
            "type": c.type,
            "database": c.database,
            "host": c.host,
            "project": getattr(c, "project", None),
            "dataset": getattr(c, "dataset", None),
        }
        for c in conns.values()
    ]
    return jsonify({"items": items})


@api_bp.get("/schedules")
def get_schedules():
    loader = DefinitionsLoader()
    path = loader.userhome / "schedules.yaml"
    if not path.exists():
        return jsonify({"schedules": []})
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return jsonify(data if isinstance(data, dict) else {"schedules": data})
    except Exception:  # pragma: no cover
        return jsonify({"schedules": []})


# --- CRUD: Connections ---
@api_bp.post("/connections")
def upsert_connection():
    payload = request.get_json(force=True)
    if not isinstance(payload, dict) or "name" not in payload or "type" not in payload:
        return jsonify({"error": "name and type are required"}), 400
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    try:
        cfg = ConnectionConfig(**payload)
    except Exception as ex:  # invalid payload
        return jsonify({"error": str(ex)}), 400
    conns[cfg.name] = cfg
    loader.save_connections(conns)
    return jsonify(cfg.model_dump(exclude_none=True)), 201


@api_bp.delete("/connections/<string:name>")
def delete_connection(name: str):
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    if name not in conns:
        return jsonify({"error": "Not found"}), 404
    del conns[name]
    loader.save_connections(conns)
    return jsonify({"status": "deleted", "name": name})


# --- CRUD: Schedules ---
@api_bp.post("/schedules")
def add_schedule():
    payload = request.get_json(force=True)
    if not isinstance(payload, dict) or "connection" not in payload or "table" not in payload or "cron" not in payload:
        return jsonify({"error": "connection, table and cron are required"}), 400
    loader = DefinitionsLoader()
    items = loader.load_schedules()
    items.append({k: v for k, v in payload.items() if v is not None})
    loader.save_schedules(items)
    return jsonify({"index": len(items) - 1, "item": payload}), 201


@api_bp.delete("/schedules/<int:idx>")
def delete_schedule(idx: int):
    loader = DefinitionsLoader()
    items = loader.load_schedules()
    if idx < 0 or idx >= len(items):
        return jsonify({"error": "Index out of range"}), 404
    removed = items.pop(idx)
    loader.save_schedules(items)
    return jsonify({"status": "deleted", "index": idx, "item": removed})


# --- Definitions (checks) ---
@api_bp.get("/definitions")
def list_definitions():
    loader = DefinitionsLoader()
    return jsonify({"files": loader.list_check_files()})


@api_bp.get("/definitions/<string:name>")
def get_definition(name: str):
    loader = DefinitionsLoader()
    data = loader.load_check(name)
    if not data:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"name": name if name.endswith('.yaml') else name + '.yaml', "data": data})


@api_bp.post("/definitions/<string:name>")
def upsert_definition(name: str):
    payload = request.get_json(force=True) or {}
    # Accept either raw YAML string under 'yaml', or structured data under 'data'
    if isinstance(payload, dict) and "yaml" in payload:
        data = payload.get("yaml")
    else:
        data = payload.get("data") or payload
        # If nested 'data' contains 'yaml', prefer raw YAML
        if isinstance(data, dict) and "yaml" in data:
            data = data["yaml"]
    loader = DefinitionsLoader()
    loader.save_check(name, data)
    return jsonify({"status": "saved", "name": name if name.endswith('.yaml') else name + '.yaml'}), 201


@api_bp.delete("/definitions/<string:name>")
def delete_definition(name: str):
    loader = DefinitionsLoader()
    loader.delete_check(name)
    return jsonify({"status": "deleted", "name": name if name.endswith('.yaml') else name + '.yaml'})
