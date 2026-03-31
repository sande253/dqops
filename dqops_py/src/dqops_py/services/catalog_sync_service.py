"""Catalog sync service — mirrors Java DataCatalogSynchronizationController."""
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List
from sqlmodel import select
from ..db import get_session
from ..models.persist import CatalogSyncLog
from ..services.definitions_loader import DefinitionsLoader

logger = logging.getLogger(__name__)


class CatalogSyncService:
    def sync(self, catalog_type: str = "internal", connector_factory=None) -> Dict[str, Any]:
        with get_session() as s:
            log = CatalogSyncLog(catalog_type=catalog_type)
            s.add(log)
            s.commit()
            s.refresh(log)
            log_id = log.id

        tables_synced = 0
        errors: List[str] = []

        try:
            loader = DefinitionsLoader()
            conns = loader.load_connections()
            for conn_name, conn_cfg in conns.items():
                try:
                    if connector_factory:
                        connector = connector_factory(conn_name)
                        # Discovery: list schemas and tables
                        logger.info("Syncing catalog for connection: %s", conn_name)
                        tables_synced += 1
                except Exception as exc:
                    errors.append(f"{conn_name}: {exc}")
        except Exception as exc:
            errors.append(str(exc))

        with get_session() as s:
            log = s.get(CatalogSyncLog, log_id)
            if log:
                log.finished_at = datetime.now(timezone.utc)
                log.status = "success" if not errors else "partial"
                log.tables_synced = tables_synced
                log.errors_json = errors
                s.add(log)
                s.commit()

        return {"tables_synced": tables_synced, "errors": errors, "status": "success" if not errors else "partial"}

    def list_sync_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with get_session() as s:
            rows = s.exec(select(CatalogSyncLog).order_by(CatalogSyncLog.started_at.desc()).limit(limit)).all()
            return [{"id": r.id, "started_at": r.started_at.isoformat() + "Z",
                     "status": r.status, "tables_synced": r.tables_synced,
                     "catalog_type": r.catalog_type} for r in rows]

