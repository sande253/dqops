"""Search service — mirrors Java SearchController."""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from sqlalchemy import or_
from sqlmodel import select, col
from ..db import get_session
from ..models.persist import Incident, ResultRun, ColumnStatistics


class SearchService:
    """Full-text search across connections, tables, checks, and incidents."""

    def search(
        self,
        query: str,
        entity_types: Optional[List[str]] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """
        Search across multiple entity types.
        entity_types: list of "incidents", "results", "columns"
                      defaults to all types.
        """
        types = entity_types or ["incidents", "results", "columns"]
        results: Dict[str, Any] = {}
        q = f"%{query}%"

        if "incidents" in types:
            results["incidents"] = self._search_incidents(q, limit)
        if "results" in types:
            results["results"] = self._search_results(q, limit)
        if "columns" in types:
            results["columns"] = self._search_columns(q, limit)

        total = sum(len(v) for v in results.values())
        return {"query": query, "total": total, "results": results}

    def _search_incidents(self, q: str, limit: int) -> List[Dict[str, Any]]:
        with get_session() as s:
            stmt = select(Incident).where(
                or_(
                    col(Incident.connection).ilike(q),
                    col(Incident.table).ilike(q),
                    col(Incident.check_name).ilike(q),
                    col(Incident.last_message).ilike(q),
                )
            ).limit(limit)
            return [
                {
                    "id": i.id,
                    "type": "incident",
                    "connection": i.connection,
                    "schema": i.schema,
                    "table": i.table,
                    "check_name": i.check_name,
                    "severity": i.severity,
                    "open": i.open,
                }
                for i in s.exec(stmt).all()
            ]

    def _search_results(self, q: str, limit: int) -> List[Dict[str, Any]]:
        with get_session() as s:
            stmt = (
                select(ResultRun)
                .where(
                    or_(
                        col(ResultRun.connection).ilike(q),
                        col(ResultRun.table).ilike(q),
                        col(ResultRun.column).ilike(q),
                    )
                )
                .order_by(col(ResultRun.created_at).desc())
                .limit(limit)
            )
            return [
                {
                    "id": r.id,
                    "type": "result_run",
                    "connection": r.connection,
                    "schema": r.schema,
                    "table": r.table,
                    "column": r.column,
                    "highest_severity": r.highest_severity,
                    "created_at": r.created_at.isoformat() + "Z",
                }
                for r in s.exec(stmt).all()
            ]

    def _search_columns(self, q: str, limit: int) -> List[Dict[str, Any]]:
        with get_session() as s:
            stmt = select(ColumnStatistics).where(
                or_(
                    col(ColumnStatistics.connection).ilike(q),
                    col(ColumnStatistics.table).ilike(q),
                    col(ColumnStatistics.column).ilike(q),
                )
            ).limit(limit)
            return [
                {
                    "type": "column_statistics",
                    "connection": c.connection,
                    "schema": c.schema,
                    "table": c.table,
                    "column": c.column,
                    "collected_at": c.collected_at.isoformat() + "Z",
                }
                for c in s.exec(stmt).all()
            ]
