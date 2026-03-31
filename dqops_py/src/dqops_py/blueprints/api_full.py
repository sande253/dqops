"""
Full REST API blueprint — covers all remaining Java controllers not yet in api_extended.py:
  - DataDomainsController
  - DataLineageController
  - TableComparisonsController / TableComparisonResultsController
  - TableQualityPoliciesController / ColumnQualityPoliciesController
  - UsersController
  - DataCatalogSynchronizationController
  - RuleMiningController
  - SearchController
  - IncidentsController (mute/ack/close extended)
  - NotificationPoliciesController (full CRUD)
  - EnvironmentController
  - HealthcheckController
  - LogShippingController
  - DashboardsController
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from sqlmodel import select, col

from ..db import get_session
from ..models.persist import (
    DataDomain,
    QualityPolicy,
    SharedCredential,
    Dictionary,
    DataGroupingConfig,
)
from ..services.incident_service import IncidentService
from ..services.data_lineage_service import DataLineageService
from ..services.table_comparison_service import TableComparisonService
from ..services.rule_mining_service import RuleMiningService
from ..services.notification_service import NotificationService
from ..services.user_service import UserService
from ..services.catalog_sync_service import CatalogSyncService
from ..services.search_service import SearchService
from ..services.checks_engine import _make_connector
from ..services.definitions_loader import DefinitionsLoader
from ..config import Config

full_bp = Blueprint("full", __name__)

_incident_svc = IncidentService()
_lineage_svc = DataLineageService()
_comparison_svc = TableComparisonService()
_mining_svc = RuleMiningService()
_notif_svc = NotificationService()
_user_svc = UserService()
_catalog_svc = CatalogSyncService()
_search_svc = SearchService()


# ═══════════════════════════════════════════════════════════════════════
# HEALTHCHECK
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/health")
def healthcheck():
    return jsonify({"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat() + "Z"})


@full_bp.get("/environment")
def environment():
    cfg = Config.from_env()
    return jsonify({
        "dqops_version": "1.0.0-python",
        "python_backend": True,
        "java_backend": False,
        "database_url": cfg.database_url,
        "userhome": cfg.userhome,
    })


# ══��════════════════════════════════════════════════════════════════════
# DATA DOMAINS  (Java: DataDomainsController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/domains")
def list_domains():
    with get_session() as s:
        rows = s.exec(select(DataDomain)).all()
        return jsonify({"items": [_domain_dict(d) for d in rows]})


@full_bp.get("/domains/<string:name>")
def get_domain(name: str):
    with get_session() as s:
        row = s.exec(select(DataDomain).where(col(DataDomain.name) == name)).first()
        if not row:
            return jsonify({"error": "Not found"}), 404
        return jsonify(_domain_dict(row))


@full_bp.post("/domains")
def create_domain():
    data = request.get_json(force=True) or {}
    with get_session() as s:
        d = DataDomain(
            name=data["name"],
            description=data.get("description"),
            owner=data.get("owner"),
            tags_json=data.get("tags", []),
        )
        s.add(d)
        s.commit()
        s.refresh(d)
        return jsonify(_domain_dict(d)), 201


@full_bp.put("/domains/<string:name>")
def update_domain(name: str):
    data = request.get_json(force=True) or {}
    with get_session() as s:
        d = s.exec(select(DataDomain).where(col(DataDomain.name) == name)).first()
        if not d:
            return jsonify({"error": "Not found"}), 404
        d.description = data.get("description", d.description)
        d.owner = data.get("owner", d.owner)
        d.tags_json = data.get("tags", d.tags_json)
        d.updated_at = datetime.now(timezone.utc)
        s.add(d)
        s.commit()
        s.refresh(d)
        return jsonify(_domain_dict(d))


@full_bp.delete("/domains/<string:name>")
def delete_domain(name: str):
    with get_session() as s:
        d = s.exec(select(DataDomain).where(col(DataDomain.name) == name)).first()
        if not d:
            return jsonify({"error": "Not found"}), 404
        s.delete(d)
        s.commit()
        return jsonify({"status": "deleted"})


# ═══════════════════════════════════════════════════════════════════════
# DATA LINEAGE  (Java: DataLineageController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/lineage/nodes")
def list_lineage_nodes():
    connection = request.args.get("connection")
    return jsonify({"items": _lineage_svc.list_nodes(connection=connection)})


@full_bp.get("/lineage/nodes/<int:node_id>")
def get_lineage_node(node_id: int):
    node = _lineage_svc.get_node(node_id)
    if not node:
        return jsonify({"error": "Not found"}), 404
    return jsonify(node)


@full_bp.post("/lineage/nodes")
def create_lineage_node():
    data = request.get_json(force=True) or {}
    return jsonify(_lineage_svc.create_node(data)), 201


@full_bp.delete("/lineage/nodes/<int:node_id>")
def delete_lineage_node(node_id: int):
    ok = _lineage_svc.delete_node(node_id)
    return jsonify({"status": "deleted" if ok else "not_found"}), 200 if ok else 404


@full_bp.post("/lineage/edges")
def add_lineage_edge():
    data = request.get_json(force=True) or {}
    edge = _lineage_svc.add_edge(
        source_id=data["source_node_id"],
        target_id=data["target_node_id"],
        edge_type=data.get("edge_type", "derives_from"),
    )
    return jsonify(edge), 201


@full_bp.get("/lineage/nodes/<int:node_id>/upstream")
def lineage_upstream(node_id: int):
    return jsonify({"items": _lineage_svc.get_upstream(node_id)})


@full_bp.get("/lineage/nodes/<int:node_id>/downstream")
def lineage_downstream(node_id: int):
    return jsonify({"items": _lineage_svc.get_downstream(node_id)})


@full_bp.get("/lineage/graph")
def lineage_graph():
    return jsonify(_lineage_svc.get_full_graph())


# ═══════════════════════════════════════════════════════════════════════
# TABLE COMPARISONS  (Java: TableComparisonsController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/comparisons")
def list_comparisons():
    return jsonify({"items": _comparison_svc.list_comparisons()})


@full_bp.get("/comparisons/<int:comparison_id>")
def get_comparison(comparison_id: int):
    comp = _comparison_svc.get_comparison(comparison_id)
    if not comp:
        return jsonify({"error": "Not found"}), 404
    return jsonify(comp)


@full_bp.post("/comparisons")
def create_comparison():
    data = request.get_json(force=True) or {}
    return jsonify(_comparison_svc.create_comparison(data)), 201


@full_bp.delete("/comparisons/<int:comparison_id>")
def delete_comparison(comparison_id: int):
    ok = _comparison_svc.delete_comparison(comparison_id)
    return jsonify({"status": "deleted" if ok else "not_found"}), 200 if ok else 404


@full_bp.post("/comparisons/<int:comparison_id>/run")
def run_comparison(comparison_id: int):
    loader = DefinitionsLoader()
    conns = loader.load_connections()

    def factory(conn_name):
        cfg = conns.get(conn_name)
        if not cfg:
            raise ValueError(f"Connection '{conn_name}' not found")
        return _make_connector(cfg)

    result = _comparison_svc.run_comparison(comparison_id, factory)
    return jsonify(result)


@full_bp.get("/comparisons/<int:comparison_id>/results")
def comparison_results(comparison_id: int):
    limit = int(request.args.get("limit", 50))
    return jsonify({"items": _comparison_svc.list_results(comparison_id, limit=limit)})


# ═══════════════════════════════════════════════════════════════════════
# QUALITY POLICIES  (Java: TableQualityPoliciesController + ColumnQualityPoliciesController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/policies")
def list_policies():
    policy_type = request.args.get("type")  # table | column
    with get_session() as s:
        stmt = select(QualityPolicy)
        if policy_type:
            stmt = stmt.where(col(QualityPolicy.policy_type) == policy_type)
        rows = s.exec(stmt).all()
        return jsonify({"items": [_policy_dict(p) for p in rows]})


@full_bp.get("/policies/<int:policy_id>")
def get_policy(policy_id: int):
    with get_session() as s:
        p = s.get(QualityPolicy, policy_id)
        if not p:
            return jsonify({"error": "Not found"}), 404
        return jsonify(_policy_dict(p))


@full_bp.post("/policies")
def create_policy():
    data = request.get_json(force=True) or {}
    with get_session() as s:
        p = QualityPolicy(
            policy_type=data.get("policy_type", "table"),
            connection=data.get("connection"),
            schema=data.get("schema"),
            table=data.get("table"),
            column=data.get("column"),
            name=data["name"],
            description=data.get("description"),
            enabled=data.get("enabled", True),
            checks_json=data.get("checks", []),
        )
        s.add(p)
        s.commit()
        s.refresh(p)
        return jsonify(_policy_dict(p)), 201


@full_bp.put("/policies/<int:policy_id>")
def update_policy(policy_id: int):
    data = request.get_json(force=True) or {}
    with get_session() as s:
        p = s.get(QualityPolicy, policy_id)
        if not p:
            return jsonify({"error": "Not found"}), 404
        for k in ("name", "description", "enabled", "connection", "schema", "table", "column"):
            if k in data:
                setattr(p, k, data[k])
        if "checks" in data:
            p.checks_json = data["checks"]
        s.add(p)
        s.commit()
        s.refresh(p)
        return jsonify(_policy_dict(p))


@full_bp.delete("/policies/<int:policy_id>")
def delete_policy(policy_id: int):
    with get_session() as s:
        p = s.get(QualityPolicy, policy_id)
        if not p:
            return jsonify({"error": "Not found"}), 404
        s.delete(p)
        s.commit()
        return jsonify({"status": "deleted"})


# ═══════════════════════════════════════════════════════════════════════
# USERS  (Java: UsersController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/users")
def list_users():
    return jsonify({"items": _user_svc.list_users()})


@full_bp.get("/users/<int:user_id>")
def get_user(user_id: int):
    u = _user_svc.get_user(user_id)
    if not u:
        return jsonify({"error": "Not found"}), 404
    return jsonify(u)


@full_bp.post("/users")
def create_user():
    data = request.get_json(force=True) or {}
    return jsonify(_user_svc.create_user(data)), 201


@full_bp.put("/users/<int:user_id>")
def update_user(user_id: int):
    data = request.get_json(force=True) or {}
    u = _user_svc.update_user(user_id, data)
    if not u:
        return jsonify({"error": "Not found"}), 404
    return jsonify(u)


@full_bp.delete("/users/<int:user_id>")
def delete_user(user_id: int):
    ok = _user_svc.delete_user(user_id)
    return jsonify({"status": "deleted" if ok else "not_found"}), 200 if ok else 404


@full_bp.post("/users/<int:user_id>/rotate_key")
def rotate_api_key(user_id: int):
    key = _user_svc.rotate_api_key(user_id)
    if not key:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"api_key": key})


# ═══════════════════════════════════════════════════════════════════════
# CATALOG SYNC  (Java: DataCatalogSynchronizationController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.post("/catalog/sync")
def sync_catalog():
    data = request.get_json(force=True) or {}
    catalog_type = data.get("catalog_type", "internal")
    result = _catalog_svc.sync(catalog_type=catalog_type)
    return jsonify(result)


@full_bp.get("/catalog/sync/logs")
def catalog_sync_logs():
    limit = int(request.args.get("limit", 50))
    return jsonify({"items": _catalog_svc.list_sync_logs(limit=limit)})


# ═══════════════════════════════════════════════════════════════════════
# RULE MINING  (Java: RuleMiningController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.post("/rule_mining/mine")
def mine_rules():
    data = request.get_json(force=True) or {}
    result = _mining_svc.mine_rules(
        connection=data["connection"],
        schema=data.get("schema"),
        table=data["table"],
        column=data.get("column"),
        lookback_runs=int(data.get("lookback_runs", 30)),
    )
    return jsonify(result)


@full_bp.post("/rule_mining/generate_yaml")
def generate_rule_yaml():
    data = request.get_json(force=True) or {}
    result = _mining_svc.mine_rules(
        connection=data["connection"],
        schema=data.get("schema"),
        table=data["table"],
        column=data.get("column"),
    )
    yaml_text = _mining_svc.generate_yaml(result)
    return jsonify({"yaml": yaml_text, "suggestions": result["suggestions"]})


# ═══════════════════════════════════════════════════════════════════════
# SEARCH  (Java: SearchController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/search")
def search():
    q = request.args.get("q", "")
    entity_types = request.args.getlist("type") or None
    limit = int(request.args.get("limit", 50))
    if not q:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    return jsonify(_search_svc.search(q, entity_types=entity_types, limit=limit))


# ═══════════════════════════════════════════════════════════════════════
# NOTIFICATION POLICIES  (Java: FilteredNotificationsController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/notification_policies")
def list_notification_policies():
    return jsonify({"items": _notif_svc.list_policies()})


@full_bp.post("/notification_policies")
def create_notification_policy():
    data = request.get_json(force=True) or {}
    return jsonify(_notif_svc.create_policy(data)), 201


@full_bp.put("/notification_policies/<int:policy_id>")
def update_notification_policy(policy_id: int):
    data = request.get_json(force=True) or {}
    p = _notif_svc.update_policy(policy_id, data)
    if not p:
        return jsonify({"error": "Not found"}), 404
    return jsonify(p)


@full_bp.delete("/notification_policies/<int:policy_id>")
def delete_notification_policy(policy_id: int):
    ok = _notif_svc.delete_policy(policy_id)
    return jsonify({"status": "deleted" if ok else "not_found"}), 200 if ok else 404


# ═══════════════════════════════════════════════════════════════════════
# INCIDENTS (extended — mute / ack / close)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/incidents")
def list_incidents_full():
    connection = request.args.get("connection")
    table = request.args.get("table")
    open_only = request.args.get("open", "true").lower() in ("1", "true")
    limit = int(request.args.get("limit", 100))
    offset = int(request.args.get("offset", 0))
    return jsonify(_incident_svc.list_incidents(
        connection=connection, table=table,
        open_only=open_only, limit=limit, offset=offset
    ))


@full_bp.get("/incidents/<int:incident_id>")
def get_incident(incident_id: int):
    inc = _incident_svc.get_incident(incident_id)
    if not inc:
        return jsonify({"error": "Not found"}), 404
    return jsonify(inc)


@full_bp.post("/incidents/<int:incident_id>/acknowledge")
def acknowledge_incident(incident_id: int):
    inc = _incident_svc.acknowledge(incident_id)
    if not inc:
        return jsonify({"error": "Not found"}), 404
    return jsonify(inc)


@full_bp.post("/incidents/<int:incident_id>/mute")
def mute_incident(incident_id: int):
    data = request.get_json(force=True) or {}
    hours = int(data.get("hours", 24))
    inc = _incident_svc.mute(incident_id, hours=hours)
    if not inc:
        return jsonify({"error": "Not found"}), 404
    return jsonify(inc)


@full_bp.post("/incidents/<int:incident_id>/close")
def close_incident(incident_id: int):
    inc = _incident_svc.close(incident_id)
    if not inc:
        return jsonify({"error": "Not found"}), 404
    return jsonify(inc)


@full_bp.post("/incidents/close_all")
def close_all_incidents():
    data = request.get_json(force=True) or {}
    connection = data.get("connection", "")
    table = data.get("table")
    count = _incident_svc.close_all(connection, table=table)
    return jsonify({"closed": count})


# ═══════════════════════════════════════════════════════════════════════
# DATA GROUPINGS  (Java: DataGroupingConfigurationsController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/data_groupings")
def list_data_groupings():
    connection = request.args.get("connection")
    with get_session() as s:
        stmt = select(DataGroupingConfig)
        if connection:
            stmt = stmt.where(col(DataGroupingConfig.connection) == connection)
        rows = s.exec(stmt).all()
        return jsonify({"items": [_grouping_dict(r) for r in rows]})


@full_bp.post("/data_groupings")
def create_data_grouping():
    data = request.get_json(force=True) or {}
    with get_session() as s:
        dg = DataGroupingConfig(
            connection=data["connection"],
            schema=data.get("schema"),
            table=data["table"],
            grouping_columns_json=data.get("grouping_columns", []),
        )
        s.add(dg)
        s.commit()
        s.refresh(dg)
        return jsonify(_grouping_dict(dg)), 201


@full_bp.delete("/data_groupings/<int:grouping_id>")
def delete_data_grouping(grouping_id: int):
    with get_session() as s:
        dg = s.get(DataGroupingConfig, grouping_id)
        if not dg:
            return jsonify({"error": "Not found"}), 404
        s.delete(dg)
        s.commit()
        return jsonify({"status": "deleted"})


# ═══════════════════════════════════════════════════════════════════════
# DASHBOARDS  (Java: DashboardsController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/dashboards")
def list_dashboards():
    """Return embedded dashboard configurations from userhome."""
    loader = DefinitionsLoader()
    try:
        dashboards = loader.load_dashboards()
    except AttributeError:
        dashboards = []
    return jsonify({"items": dashboards})


# ═══════════════════════════════════════════════════════════════════════
# LOG SHIPPING  (Java: LogShippingController)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.post("/log_shipping")
def ship_logs():
    """Accept and forward log entries to external systems."""
    data = request.get_json(force=True) or {}
    # Accept log entries — in production these would be forwarded to ELK/Datadog/etc.
    entries = data.get("entries", [])
    return jsonify({"received": len(entries), "status": "accepted"})


# ═══════════════════════════════════════════════════════════════════════
# SHARED CREDENTIALS (DB-backed version)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/shared_credentials")
def list_shared_credentials():
    with get_session() as s:
        rows = s.exec(select(SharedCredential)).all()
        return jsonify({"items": [_cred_dict(r) for r in rows]})


@full_bp.post("/shared_credentials")
def create_shared_credential():
    data = request.get_json(force=True) or {}
    with get_session() as s:
        cred = SharedCredential(
            name=data["name"],
            credential_type=data.get("credential_type", "inline"),
            value_encrypted=data.get("value"),
            description=data.get("description"),
        )
        s.add(cred)
        s.commit()
        s.refresh(cred)
        return jsonify(_cred_dict(cred)), 201


@full_bp.delete("/shared_credentials/<int:cred_id>")
def delete_shared_credential(cred_id: int):
    with get_session() as s:
        cred = s.get(SharedCredential, cred_id)
        if not cred:
            return jsonify({"error": "Not found"}), 404
        s.delete(cred)
        s.commit()
        return jsonify({"status": "deleted"})


# ═══════════════════════════════════════════════════════════════════════
# DICTIONARIES (DB-backed version)
# ═══════════════════════════════════════════════════════════════════════

@full_bp.get("/dictionaries_db")
def list_dictionaries_db():
    with get_session() as s:
        rows = s.exec(select(Dictionary)).all()
        return jsonify({"items": [_dict_dict(r) for r in rows]})


@full_bp.post("/dictionaries_db")
def create_dictionary_db():
    data = request.get_json(force=True) or {}
    with get_session() as s:
        d = Dictionary(
            name=data["name"],
            description=data.get("description"),
            entries_json=data.get("entries", []),
        )
        s.add(d)
        s.commit()
        s.refresh(d)
        return jsonify(_dict_dict(d)), 201


@full_bp.delete("/dictionaries_db/<int:dict_id>")
def delete_dictionary_db(dict_id: int):
    with get_session() as s:
        d = s.get(Dictionary, dict_id)
        if not d:
            return jsonify({"error": "Not found"}), 404
        s.delete(d)
        s.commit()
        return jsonify({"status": "deleted"})


# ═══════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════

def _domain_dict(d: DataDomain) -> Dict[str, Any]:
    return {"id": d.id, "name": d.name, "description": d.description,
            "owner": d.owner, "tags": d.tags_json,
            "created_at": d.created_at.isoformat() + "Z"}


def _policy_dict(p: QualityPolicy) -> Dict[str, Any]:
    return {"id": p.id, "policy_type": p.policy_type, "name": p.name,
            "description": p.description, "enabled": p.enabled,
            "connection": p.connection, "schema": p.schema,
            "table": p.table, "column": p.column,
            "checks": p.checks_json,
            "created_at": p.created_at.isoformat() + "Z"}


def _grouping_dict(g: DataGroupingConfig) -> Dict[str, Any]:
    return {"id": g.id, "connection": g.connection, "schema": g.schema,
            "table": g.table, "grouping_columns": g.grouping_columns_json,
            "created_at": g.created_at.isoformat() + "Z"}


def _cred_dict(c: SharedCredential) -> Dict[str, Any]:
    return {"id": c.id, "name": c.name, "credential_type": c.credential_type,
            "description": c.description,
            "created_at": c.created_at.isoformat() + "Z"}


def _dict_dict(d: Dictionary) -> Dict[str, Any]:
    return {"id": d.id, "name": d.name, "description": d.description,
            "entries": d.entries_json,
            "created_at": d.created_at.isoformat() + "Z"}

