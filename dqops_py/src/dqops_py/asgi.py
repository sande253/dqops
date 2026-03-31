from __future__ import annotations

from typing import Optional
from datetime import datetime, timezone

from fastapi import FastAPI, APIRouter, Depends, Header, HTTPException, Query
import yaml
from asgiref.wsgi import WsgiToAsgi

from .app import create_app as _create_flask_app
from .config import Config
from .db import get_session
from sqlmodel import select
from sqlalchemy import func
from .models.persist import ResultRun, Incident
from .services.checks_engine import run_checks_with_filters
from .services.definitions_loader import DefinitionsLoader
from .models.core import ConnectionConfig
from .models.persist import CheckResultRow
from .models.core import CheckResultSummary, SingleCheckResult
from .services.stats_service import StatsService
from .models.persist import ScheduleDB
from .services.checks_engine import _make_connector


def _api_key_guard(x_api_key: Optional[str] = Header(default=None)):
    cfg = Config.from_env()
    if cfg.API_KEY and x_api_key != cfg.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


router = APIRouter(prefix="/api/v1", dependencies=[Depends(_api_key_guard)])


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.post("/run_checks")
def run_checks(payload: dict):
    filters = payload.get("check_search_filters", payload)
    return run_checks_with_filters(filters)


@router.get("/results")
def list_results(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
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
        return {"total": total, "items": data}


@router.get("/incidents")
def list_incidents(open: bool = Query(True, alias="open")):  # noqa: A002 - param name per API
    only_open = bool(open)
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
        return {"items": data}


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: int):
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="Not found")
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
        return data


@router.get("/summary")
def get_summary(limit: int = Query(200, ge=1, le=1000)):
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
            timeline.append(
                {
                    "created_at": r.created_at.isoformat() + "Z",
                    "severity": sev,
                    "connection": r.connection,
                    "schema": r.schema,
                    "table": r.table,
                }
            )
        return {"counts": counts, "timeline": list(reversed(timeline))}


@router.get("/kpis")
def get_kpis(days: int = Query(14, ge=1, le=90)):
    with get_session() as s:
        stmt = select(ResultRun).order_by(ResultRun.created_at.desc()).limit(1000)
        rows = s.exec(stmt).all()
        scores = [float((r.summary_json or {}).get("score", 0.0)) for r in rows if r.summary_json]
        overall = round(sum(scores) / len(scores), 2) if scores else 0.0
        timeline_map = {}
        for r in rows:
            d = r.created_at.date().isoformat()
            sc = float((r.summary_json or {}).get("score", 0.0))
            timeline_map.setdefault(d, []).append(sc)
        timeline = []
        for d, arr in sorted(timeline_map.items()):
            if len(timeline) >= days:
                continue
            avg = round(sum(arr) / len(arr), 2) if arr else 0.0
            timeline.append({"date": d, "avg_score": avg})
        return {"overall_avg_score": overall, "score_timeline": timeline}


@router.post("/results/ingest")
def ingest_results(payload: dict):
    """FastAPI variant of the ingestion endpoint used by external loaders (e.g., CSV)."""
    items = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(items, list) or not items:
        raise HTTPException(status_code=400, detail="results list is required")

    def _norm(v):
        if v is None:
            return None
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    groups = {}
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
            continue
        groups.setdefault(key, []).append(rec)

    if not groups:
        raise HTTPException(status_code=400, detail="no valid records (require connection and table)")

    created_runs = 0
    created_rows = 0
    with get_session() as s:
        for (conn, sch, tbl, col), recs in groups.items():
            summary = CheckResultSummary()
            rows_to_add: list[CheckResultRow] = []
            for r in recs:
                sev = (r.get("severity") or "valid").lower()
                if sev not in ("valid", "warning", "error", "fatal", "execution_error"):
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
                        run_id=0,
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

    return {"status": "ok", "groups": len(groups), "processed": len(items), "runs_created": created_runs, "rows_created": created_rows}


@router.get("/metadata/columns")
def get_metadata_columns(connection: str, table: str, schema: Optional[str] = None):
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    cfg = conns.get(connection)
    if not cfg:
        raise HTTPException(status_code=404, detail=f"Connection '{connection}' not found")
    try:
        connector = _make_connector(cfg)
        cols = connector.list_columns(schema, table)
        return {"items": cols}
    except Exception as ex:  # pragma: no cover
        raise HTTPException(status_code=400, detail=str(ex))


@router.get("/summary/groups")
def get_group_summary(limit: int = Query(500, ge=1, le=2000)):
    with get_session() as s:
        stmt = select(ResultRun).order_by(ResultRun.created_at.desc()).limit(limit)
        rows = s.exec(stmt).all()
        agg: dict[str, dict[str, int]] = {}
        for r in rows:
            g = r.group1 or "(none)"
            sev = r.highest_severity or "valid"
            if g not in agg:
                agg[g] = {"valid": 0, "warning": 0, "error": 0, "fatal": 0, "execution_error": 0}
            if sev not in agg[g]:
                agg[g][sev] = 0
            agg[g][sev] += 1
        items = [{"group": k, "counts": v} for k, v in agg.items()]
        def _score(x):
            c = x["counts"]
            return (c.get("fatal", 0) * 1000) + (c.get("error", 0) * 100) + c.get("warning", 0)
        items.sort(key=_score, reverse=True)
        return {"items": items}


@router.get("/connections")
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
    return {"items": items}


@router.get("/schedules")
def get_schedules():
    loader = DefinitionsLoader()
    path = loader.userhome / "schedules.yaml"
    if not path.exists():
        return {"schedules": []}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return data if isinstance(data, dict) else {"schedules": data}
    except Exception:  # pragma: no cover
        return {"schedules": []}


@router.post("/connections")
def upsert_connection(payload: dict):
    if not isinstance(payload, dict) or "name" not in payload or "type" not in payload:
        raise HTTPException(status_code=400, detail="name and type are required")
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    try:
        cfg = ConnectionConfig(**payload)
    except Exception as ex:
        raise HTTPException(status_code=400, detail=str(ex))
    conns[cfg.name] = cfg
    loader.save_connections(conns)
    return cfg.model_dump(exclude_none=True)


@router.delete("/connections/{name}")
def delete_connection(name: str):
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    if name not in conns:
        raise HTTPException(status_code=404, detail="Not found")
    del conns[name]
    loader.save_connections(conns)
    return {"status": "deleted", "name": name}


@router.post("/schedules")
def add_schedule(payload: dict):
    if not isinstance(payload, dict) or "connection" not in payload or "table" not in payload or "cron" not in payload:
        raise HTTPException(status_code=400, detail="connection, table and cron are required")
    loader = DefinitionsLoader()
    items = loader.load_schedules()
    items.append({k: v for k, v in payload.items() if v is not None})
    loader.save_schedules(items)
    return {"index": len(items) - 1, "item": payload}


@router.delete("/schedules/{idx}")
def delete_schedule(idx: int):
    loader = DefinitionsLoader()
    items = loader.load_schedules()
    if idx < 0 or idx >= len(items):
        raise HTTPException(status_code=404, detail="Index out of range")
    removed = items.pop(idx)
    loader.save_schedules(items)
    return {"status": "deleted", "index": idx, "item": removed}


# --- Statistics API (FastAPI) ---
@router.post("/stats/compute")
def compute_stats(payload: dict):
    connection = payload.get("connection")
    schema = payload.get("schema")
    table = payload.get("table")
    columns = payload.get("columns")
    partition_column = payload.get("partition_column")
    since_days = payload.get("since_days")
    if not connection or not table:
        raise HTTPException(status_code=400, detail="'connection' and 'table' are required")
    svc = StatsService()
    res = svc.compute_and_persist(connection, schema, table, columns, partition_column, since_days)
    return {"status": "ok", "stats": res}


@router.get("/stats")
def get_stats(connection: str, table: str, schema: Optional[str] = None, per: int = Query(1, ge=1, le=10)):
    svc = StatsService()
    res = svc.latest_stats(connection, schema, table, per)
    return {"items": res}


# --- Catalog endpoints ---
@router.get("/catalog/sensors")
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
    return {"items": sensors}


@router.get("/catalog/rules")
def catalog_rules():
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
    return {"items": rules}


# --- DB-backed schedules CRUD ---
@router.get("/schedules-db")
def list_db_schedules():
    with get_session() as s:
        rows = s.exec(select(ScheduleDB).order_by(ScheduleDB.id)).all()
        return {"items": [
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
            } for r in rows ]}


@router.post("/schedules-db")
def add_db_schedule(payload: dict):
    if not isinstance(payload, dict) or not payload.get("connection") or not payload.get("table") or not payload.get("cron"):
        raise HTTPException(status_code=400, detail="connection, table and cron are required")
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
        return {"id": rec.id, "status": "created"}


@router.delete("/schedules-db/{schedule_id}")
def delete_db_schedule(schedule_id: int):
    with get_session() as s:
        rec = s.get(ScheduleDB, schedule_id)
        if not rec:
            raise HTTPException(status_code=404, detail="Not found")
        s.delete(rec)
        return {"status": "deleted", "id": schedule_id}


@router.get("/results/{run_id}")
def get_result_detail(run_id: int):
    with get_session() as s:
        run = s.get(ResultRun, run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Not found")
        rows = s.exec(select(CheckResultRow).where(CheckResultRow.run_id == run_id)).all()
        return {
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
        }


@router.post("/incidents/{incident_id}/close")
def close_incident(incident_id: int):
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="Not found")
        inc.open = False
        inc.closed_at = datetime.now(timezone.utc)
        s.add(inc)
        return {"status": "closed", "id": incident_id}


@router.get("/definitions")
def list_definitions():
    loader = DefinitionsLoader()
    return {"files": loader.list_check_files()}


@router.get("/definitions/{name}")
def get_definition(name: str):
    loader = DefinitionsLoader()
    data = loader.load_check(name)
    if not data:
        raise HTTPException(status_code=404, detail="Not found")
    return {"name": name if name.endswith('.yaml') else name + '.yaml', "data": data}


@router.post("/definitions/{name}")
def upsert_definition(name: str, payload: dict):
    data = None
    if isinstance(payload, dict) and "yaml" in payload:
        data = payload.get("yaml")
    else:
        data = payload.get("data") if isinstance(payload, dict) else payload
        if isinstance(data, dict) and "yaml" in data:
            data = data.get("yaml")
    loader = DefinitionsLoader()
    loader.save_check(name, data or {})
    return {"status": "saved", "name": name if name.endswith('.yaml') else name + '.yaml'}


@router.delete("/definitions/{name}")
def delete_definition(name: str):
    loader = DefinitionsLoader()
    loader.delete_check(name)
    return {"status": "deleted", "name": name if name.endswith('.yaml') else name + '.yaml'}


def create_app() -> FastAPI:
    api = FastAPI(title="DQOps (Python Edition) API")
    api.include_router(router)
    # Mount Flask (UI + legacy endpoints) under root
    flask_app = _create_flask_app()
    api.mount("/", WsgiToAsgi(flask_app))
    return api


# ASGI app entry
app = create_app()
