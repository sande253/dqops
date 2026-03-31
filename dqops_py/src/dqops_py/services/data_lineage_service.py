"""
Data lineage service — Python equivalent of Java DataLineageController.
Tracks table/column lineage as a directed graph.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from sqlmodel import select

from ..db import get_session
from ..models.persist import DataLineageNode, DataLineageEdge

logger = logging.getLogger(__name__)


class DataLineageService:

    def list_nodes(self, connection: Optional[str] = None) -> List[Dict[str, Any]]:
        with get_session() as s:
            stmt = select(DataLineageNode)
            if connection:
                stmt = stmt.where(DataLineageNode.connection == connection)
            return [self._node_to_dict(n) for n in s.exec(stmt).all()]

    def get_node(self, node_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            node = s.get(DataLineageNode, node_id)
            return self._node_to_dict(node) if node else None

    def create_node(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_session() as s:
            node = DataLineageNode(
                connection=data["connection"],
                schema=data.get("schema"),
                table=data["table"],
                column=data.get("column"),
                node_type=data.get("node_type", "table"),
                extra_json=data.get("extra", {}),
            )
            s.add(node)
            s.commit()
            s.refresh(node)
            return self._node_to_dict(node)

    def delete_node(self, node_id: int) -> bool:
        with get_session() as s:
            node = s.get(DataLineageNode, node_id)
            if not node:
                return False
            # delete edges
            for edge in s.exec(select(DataLineageEdge).where(
                (DataLineageEdge.source_node_id == node_id) |
                (DataLineageEdge.target_node_id == node_id)
            )).all():
                s.delete(edge)
            s.delete(node)
            s.commit()
            return True

    def add_edge(self, source_id: int, target_id: int, edge_type: str = "derives_from") -> Dict[str, Any]:
        with get_session() as s:
            edge = DataLineageEdge(
                source_node_id=source_id,
                target_node_id=target_id,
                edge_type=edge_type,
            )
            s.add(edge)
            s.commit()
            s.refresh(edge)
            return {"id": edge.id, "source": source_id, "target": target_id, "edge_type": edge_type}

    def get_upstream(self, node_id: int) -> List[Dict[str, Any]]:
        """Return all upstream nodes (direct parents)."""
        with get_session() as s:
            edges = s.exec(
                select(DataLineageEdge).where(DataLineageEdge.target_node_id == node_id)
            ).all()
            result = []
            for edge in edges:
                node = s.get(DataLineageNode, edge.source_node_id)
                if node:
                    result.append(self._node_to_dict(node))
            return result

    def get_downstream(self, node_id: int) -> List[Dict[str, Any]]:
        """Return all downstream nodes (direct children)."""
        with get_session() as s:
            edges = s.exec(
                select(DataLineageEdge).where(DataLineageEdge.source_node_id == node_id)
            ).all()
            result = []
            for edge in edges:
                node = s.get(DataLineageNode, edge.target_node_id)
                if node:
                    result.append(self._node_to_dict(node))
            return result

    def get_full_graph(self) -> Dict[str, Any]:
        with get_session() as s:
            nodes = [self._node_to_dict(n) for n in s.exec(select(DataLineageNode)).all()]
            edges = [
                {"id": e.id, "source": e.source_node_id, "target": e.target_node_id, "type": e.edge_type}
                for e in s.exec(select(DataLineageEdge)).all()
            ]
            return {"nodes": nodes, "edges": edges}

    @staticmethod
    def _node_to_dict(n: DataLineageNode) -> Dict[str, Any]:
        return {
            "id": n.id,
            "connection": n.connection,
            "schema": n.schema,
            "table": n.table,
            "column": n.column,
            "node_type": n.node_type,
            "extra": n.extra_json,
        }

