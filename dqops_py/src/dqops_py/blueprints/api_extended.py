from __future__ import annotations
import time
from datetime import datetime, timezone, timedelta
from flask import Blueprint, jsonify, request
from sqlmodel import select, or_
from sqlalchemy import func
from ..db import get_session
from ..models.persist import SensorReadout, ErrorSample, Incident, ResultRun
from ..services.job_queue import JobQueue, JobStatus
from ..services.checks_engine import run_checks_with_filters, _make_connector
from ..services.definitions_loader import DefinitionsLoader
from ..services.sql_template_engine import get_template_engine
ext_bp = Blueprint("ext", __name__)
@ext_bp.post("/jobs/run_checks")
def async_run_checks():
    payload = request.get_json(force=True) or {}
    filters = payload.get("check_search_filters") or payload
    queue = JobQueue.get_instance()
    record = queue.submit(job_type="run_checks",
        fn=lambda: run_checks_with_filters(filters),
        params={"check_search_filters": filters},
        job_business_key=payload.get("job_business_key"))
    return jsonify(record.to_dict()), 202
@ext_bp.get("/jobs")
def list_jobs():
    q = JobQueue.get_instance()
    return jsonify({"items": q.list_jobs(limit=int(request.args.get("limit", 100)),
        job_type=request.args.get("job_type"), status=request.args.get("status"))})
@ext_bp.get("/jobs/<string:job_id>")
def get_job(job_id):
    record = JobQueue.get_instance().get(job_id)
    return (jsonify(record.to_dict()) if record else (jsonify({"error":"Not found"}),404))
@ext_bp.post("/jobs/<string:job_id>/cancel")
def cancel_job(job_id):
    q = JobQueue.get_instance()
    if not q.cancel(job_id):
        r = q.get(job_id)
        if not r:
            return jsonify({"error":"Not found"}), 404
        return jsonify({"error":f"Cannot cancel: {r.status}"}), 409
    return jsonify({"status":"cancelled","job_id":job_id})
@ext_bp.get("/jobs/<string:job_id>/wait")
def wait_for_job(job_id):
    q = JobQueue.get_instance()
    r = q.get(job_id)
    if not r:
        return jsonify({"error":"Not found"}), 404
    t = min(int(request.args.get("timeout",30)),120)
    d = time.monotonic() + t
    while time.monotonic() < d:
        if r.status not in (JobStatus.QUEUED, JobStatus.RUNNING):
            break
        time.sleep(0.5)
    return jsonify(r.to_dict())
@ext_bp.get("/sensor_readouts")
def list_sensor_readouts():
    conn = request.args.get("connection")
    tbl  = request.args.get("table")
    chk  = request.args.get("check_name")
    lim  = int(request.args.get("limit", 100))
    with get_session() as s:
        stmt = select(SensorReadout).order_by(SensorReadout.collected_at.desc()).limit(lim)  # type: ignore
        if conn: stmt = stmt.where(SensorReadout.connection == conn)  # type: ignore
        if tbl:  stmt = stmt.where(SensorReadout.table == tbl)        # type: ignore
        if chk:  stmt = stmt.where(SensorReadout.check_name == chk)   # type: ignore
        return jsonify({"items":[_rd(r) for r in s.exec(stmt).all()]})
@ext_bp.post("/sensor_readouts")
def ingest_sensor_readout():
    p = request.get_json(force=True) or {}
    with get_session() as s:
        rec = SensorReadout(connection=p.get("connection",""), schema=p.get("schema"),
            table=p.get("table",""), column=p.get("column"),
            check_name=p.get("check_name",""),
            sensor_name=p.get("sensor_name",p.get("check_name","")),
            actual_value=p.get("actual_value"), expected_value=p.get("expected_value"),
            partition_column=p.get("partition_column"), partition_value=p.get("partition_value"),
            data_group_hash=p.get("data_group_hash"), extra_json=p.get("extra_json",{}))
        s.add(rec); s.flush()
        return jsonify({"id":rec.id,"status":"created"}), 201
@ext_bp.get("/error_samples")
def list_error_samples():
    conn = request.args.get("connection")
    tbl  = request.args.get("table")
    chk  = request.args.get("check_name")
    lim  = int(request.args.get("limit", 50))
    with get_session() as s:
        stmt = select(ErrorSample).order_by(ErrorSample.collected_at.desc()).limit(lim)  # type: ignore
        if conn: stmt = stmt.where(ErrorSample.connection == conn)  # type: ignore
        if tbl:  stmt = stmt.where(ErrorSample.table == tbl)        # type: ignore
        if chk:  stmt = stmt.where(ErrorSample.check_name == chk)   # type: ignore
        return jsonify({"items":[_esd(r) for r in s.exec(stmt).all()]})
@ext_bp.post("/error_samples")
def ingest_error_sample():
    p = request.get_json(force=True) or {}
    with get_session() as s:
        rec = ErrorSample(connection=p.get("connection",""), schema=p.get("schema"),
            table=p.get("table",""), column=p.get("column"),
            check_name=p.get("check_name",""), severity=p.get("severity","error"),
            sample_json=p.get("sample_json",p.get("sample_data",{})),
            filter_expression=p.get("filter_expression"),
            row_count_sampled=int(p.get("row_count_sampled",0)))
        s.add(rec); s.flush()
        return jsonify({"id":rec.id,"status":"created"}), 201
@ext_bp.post("/incidents/<int:incident_id>/mute")
def mute_incident(incident_id):
    h = int((request.get_json(force=True) or {}).get("hours",24))
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc: return jsonify({"error":"Not found"}), 404
        inc.muted_until = datetime.now(timezone.utc) + timedelta(hours=h)
        s.add(inc)
        return jsonify({"status":"muted","id":incident_id,"muted_until":inc.muted_until.isoformat()+"Z"})
@ext_bp.post("/incidents/<int:incident_id>/acknowledge")
def acknowledge_incident(incident_id):
    with get_session() as s:
        inc = s.get(Incident, incident_id)
        if not inc: return jsonify({"error":"Not found"}), 404
        inc.acknowledged = True; s.add(inc)
        return jsonify({"status":"acknowledged","id":incident_id})
@ext_bp.get("/incidents/summary")
def incidents_summary():
    with get_session() as s:
        rows = s.exec(select(Incident.severity, func.count(Incident.id))  # type: ignore
            .where(Incident.open.is_(True))  # type: ignore
            .group_by(Incident.severity)).all()  # type: ignore
        return jsonify({"by_severity":{r[0]:r[1] for r in rows}})
@ext_bp.get("/connections/<string:name>/schemas")
def list_schemas(name):
    cfg = DefinitionsLoader().load_connections().get(name)
    if not cfg: return jsonify({"error":"Connection not found"}), 404
    try: return jsonify({"items":_list_schemas(_make_connector(cfg))})
    except Exception as ex: return jsonify({"error":str(ex)}), 400
@ext_bp.get("/connections/<string:name>/schemas/<string:schema>/tables")
def list_schema_tables(name, schema):
    cfg = DefinitionsLoader().load_connections().get(name)
    if not cfg: return jsonify({"error":"Connection not found"}), 404
    try: return jsonify({"items":_list_tables(_make_connector(cfg), schema)})
    except Exception as ex: return jsonify({"error":str(ex)}), 400
@ext_bp.get("/labels")
def list_labels():
    with get_session() as s:
        rows = s.exec(select(ResultRun.group1).distinct()  # type: ignore
            .where(ResultRun.group1 != None)).all()  # type: ignore  # noqa: E711
        return jsonify({"items":sorted(r for r in rows if r)})
@ext_bp.get("/data_groups")
def list_data_groups():
    with get_session() as s:
        g = ResultRun.group1; rid = ResultRun.id  # type: ignore
        rows = s.exec(select(g, func.count(rid)).where(g != None)  # noqa: E711
            .group_by(g).order_by(func.count(rid).desc())).all()
        return jsonify({"items":[{"group":r[0],"run_count":r[1]} for r in rows]})
@ext_bp.get("/sensors")
def list_sensors(): return jsonify({"items":DefinitionsLoader().load_sensor_catalog()})
@ext_bp.get("/sensors/<string:name>")
def get_sensor(name):
    s = DefinitionsLoader().load_sensor(name)
    return (jsonify(s) if s else (jsonify({"error":"Not found"}),404))
@ext_bp.post("/sensors/<string:name>")
def upsert_sensor(name):
    DefinitionsLoader().save_sensor(name, request.get_json(force=True) or {})
    return jsonify({"status":"saved","name":name}), 201
@ext_bp.delete("/sensors/<string:name>")
def delete_sensor(name):
    DefinitionsLoader().delete_sensor(name)
    return jsonify({"status":"deleted","name":name})
@ext_bp.get("/rules")
def list_rules(): return jsonify({"items":DefinitionsLoader().load_rule_catalog()})
@ext_bp.get("/rules/<string:name>")
def get_rule(name):
    r = DefinitionsLoader().load_rule(name)
    return (jsonify(r) if r else (jsonify({"error":"Not found"}),404))
@ext_bp.post("/rules/<string:name>")
def upsert_rule(name):
    DefinitionsLoader().save_rule(name, request.get_json(force=True) or {})
    return jsonify({"status":"saved","name":name}), 201
@ext_bp.delete("/rules/<string:name>")
def delete_rule(name):
    DefinitionsLoader().delete_rule(name)
    return jsonify({"status":"deleted","name":name})
@ext_bp.get("/policies/table")
def list_table_policies(): return jsonify({"items":DefinitionsLoader().load_policies("table")})
@ext_bp.post("/policies/table")
def upsert_table_policy():
    p = request.get_json(force=True) or {}; n = p.get("name")
    if not n: return jsonify({"error":"name required"}), 400
    DefinitionsLoader().save_policy("table", n, p)
    return jsonify({"status":"saved","name":n}), 201
@ext_bp.delete("/policies/table/<string:name>")
def delete_table_policy(name):
    DefinitionsLoader().delete_policy("table", name)
    return jsonify({"status":"deleted","name":name})
@ext_bp.get("/policies/column")
def list_column_policies(): return jsonify({"items":DefinitionsLoader().load_policies("column")})
@ext_bp.post("/policies/column")
def upsert_column_policy():
    p = request.get_json(force=True) or {}; n = p.get("name")
    if not n: return jsonify({"error":"name required"}), 400
    DefinitionsLoader().save_policy("column", n, p)
    return jsonify({"status":"saved","name":n}), 201
@ext_bp.delete("/policies/column/<string:name>")
def delete_column_policy(name):
    DefinitionsLoader().delete_policy("column", name)
    return jsonify({"status":"deleted","name":name})
@ext_bp.get("/notifications/policies")
def list_notification_policies(): return jsonify(DefinitionsLoader().load_notifications())
@ext_bp.post("/notifications/policies")
def save_notification_policies():
    DefinitionsLoader().save_notifications(request.get_json(force=True) or {})
    return jsonify({"status":"saved"})
@ext_bp.get("/search")
def search():
    q = (request.args.get("q") or "").strip()
    limit = int(request.args.get("limit", 20))
    if not q: return jsonify({"error":"q required"}), 400
    results = []
    with get_session() as s:
        for r in s.exec(select(ResultRun).where(or_(
            ResultRun.table.contains(q),       # type: ignore
            ResultRun.connection.contains(q),  # type: ignore
        )).order_by(ResultRun.created_at.desc()).limit(limit)).all():  # type: ignore
            results.append({"type":"result_run","id":r.id,"connection":r.connection,
                "table":r.table,"severity":r.highest_severity,
                "created_at":r.created_at.isoformat()+"Z"})
        for i in s.exec(select(Incident).where(or_(
            Incident.table.contains(q),       # type: ignore
            Incident.connection.contains(q),  # type: ignore
            Incident.check_name.contains(q),  # type: ignore
        )).order_by(Incident.opened_at.desc()).limit(limit)).all():  # type: ignore
            results.append({"type":"incident","id":i.id,"connection":i.connection,
                "table":i.table,"check_name":i.check_name,"severity":i.severity,"open":i.open})
    return jsonify({"query":q,"total":len(results),"items":results[:limit]})
@ext_bp.get("/sql_templates")
def list_sql_templates(): return jsonify({"items":get_template_engine().list_sensors()})
@ext_bp.post("/sql_templates/render")
def render_sql_template():
    p = request.get_json(force=True) or {}
    try:
        sql = get_template_engine().render(p.get("sensor_name",""), p.get("context",{}), p.get("custom_template"))
        return jsonify({"sql":sql,"sensor_name":p.get("sensor_name","")})
    except ValueError as ex: return jsonify({"error":str(ex)}), 400
@ext_bp.post("/table_comparisons/run")
def run_table_comparison():
    p = request.get_json(force=True) or {}
    sc,st,tc,tt = p.get("source_connection"),p.get("source_table"),p.get("target_connection"),p.get("target_table")
    cols = p.get("columns",[])
    if not all([sc,st,tc,tt]): return jsonify({"error":"source/target connection+table required"}), 400
    conns = DefinitionsLoader().load_connections()
    scfg = conns.get(sc); tcfg = conns.get(tc)
    if not scfg: return jsonify({"error":f"Source '{sc}' not found"}), 404
    if not tcfg: return jsonify({"error":f"Target '{tc}' not found"}), 404
    try:
        src = _make_connector(scfg); tgt = _make_connector(tcfg)
        ss,s_tbl = _split_table(st); ts,t_tbl = _split_table(tt)
        src_n = src.count_rows(ss,s_tbl); tgt_n = tgt.count_rows(ts,t_tbl)
        diff = abs(src_n-tgt_n); diff_pct = diff*100.0/max(src_n,1)
        col_diffs = []
        for c in cols:
            try:
                ss2 = src.column_stats(ss,s_tbl,c); ts2 = tgt.column_stats(ts,t_tbl,c)
                col_diffs.append({"column":c,"source_distinct":ss2.get("distinct_count"),
                    "target_distinct":ts2.get("distinct_count"),
                    "source_null_count":ss2.get("null_count"),"target_null_count":ts2.get("null_count")})
            except Exception as exc: col_diffs.append({"column":c,"error":str(exc)})
        return jsonify({"status":"ok","source_row_count":src_n,"target_row_count":tgt_n,
            "row_diff":diff,"row_diff_percent":round(diff_pct,2),"column_comparison":col_diffs})
    except Exception as ex: return jsonify({"error":str(ex)}), 400
@ext_bp.get("/environment")
def get_environment():
    import sys; from ..config import Config; cfg=Config.from_env()
    return jsonify({"python_version":sys.version,"userhome":cfg.USERHOME,
        "db_url":cfg.DB_URL.split("///")[0]+"///***","env":cfg.ENV,"max_workers":cfg.MAX_WORKERS})
@ext_bp.get("/timezones")
def list_timezones():
    try:
        import zoneinfo; zones = sorted(zoneinfo.available_timezones())
    except ImportError: zones = ["UTC"]
    return jsonify({"items":zones})
@ext_bp.get("/dictionaries")
def list_dictionaries(): return jsonify({"items":DefinitionsLoader().load_dictionaries()})
@ext_bp.post("/dictionaries/<string:name>")
def upsert_dictionary(name):
    DefinitionsLoader().save_dictionary(name, request.get_json(force=True) or {})
    return jsonify({"status":"saved","name":name}), 201
@ext_bp.delete("/dictionaries/<string:name>")
def delete_dictionary(name):
    DefinitionsLoader().delete_dictionary(name); return jsonify({"status":"deleted","name":name})
@ext_bp.get("/credentials")
def list_credentials(): return jsonify({"items":DefinitionsLoader().load_credentials()})
@ext_bp.post("/credentials/<string:name>")
def upsert_credential(name):
    DefinitionsLoader().save_credential(name, request.get_json(force=True) or {})
    return jsonify({"status":"saved","name":name}), 201
@ext_bp.delete("/credentials/<string:name>")
def delete_credential(name):
    DefinitionsLoader().delete_credential(name); return jsonify({"status":"deleted","name":name})
def _rd(r):
    return {"id":r.id,"collected_at":r.collected_at.isoformat()+"Z","connection":r.connection,
        "schema":r.schema,"table":r.table,"column":r.column,"check_name":r.check_name,
        "sensor_name":r.sensor_name,"actual_value":r.actual_value,"expected_value":r.expected_value,
        "partition_column":r.partition_column,"partition_value":r.partition_value,
        "data_group_hash":r.data_group_hash,"extra_json":r.extra_json}
def _esd(r):
    return {"id":r.id,"collected_at":r.collected_at.isoformat()+"Z","connection":r.connection,
        "schema":r.schema,"table":r.table,"column":r.column,"check_name":r.check_name,
        "severity":r.severity,"sample_json":r.sample_json,
        "filter_expression":r.filter_expression,"row_count_sampled":r.row_count_sampled}
def _list_schemas(connector):
    if hasattr(connector,"_q"):
        try:
            return [{"schema":r[0]} for r in connector._q(
                "SELECT DISTINCT table_schema FROM information_schema.tables ORDER BY table_schema")]
        except Exception: pass
    return []
def _list_tables(connector, schema):
    if hasattr(connector,"_q"):
        try:
            return [{"table":r[0],"type":r[1]} for r in connector._q(
                f"SELECT table_name,table_type FROM information_schema.tables "
                f"WHERE table_schema='{schema}' ORDER BY table_name")]
        except Exception: pass
    return []
def _split_table(name):
    if "." in name:
        s,t = name.split(".",1); return s,t
    return None, name
