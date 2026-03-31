from __future__ import annotations

from typing import Optional, List, Dict

from ..services.definitions_loader import DefinitionsLoader
from ..models.core import ConnectionConfig
from ..db import get_session
from ..models.persist import ColumnStatistics
from . import checks_engine as eng  # reuse connector factory via module for monkeypatching


class StatsService:
    """Computes and persists column statistics using the configured connector."""

    def __init__(self) -> None:
        self.loader = DefinitionsLoader()

    def compute_and_persist(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        columns: Optional[List[str]] = None,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> Dict[str, dict]:
        conns = self.loader.load_connections()
        cfg: ConnectionConfig | None = conns.get(connection)
        if not cfg:
            raise ValueError(f"Connection '{connection}' not found")
        connector = eng._make_connector(cfg)

        # If no columns provided, try listing
        if not columns:
            try:
                cols = connector.list_columns(schema, table)
                columns = [c.get("name") for c in cols]
            except Exception:
                raise ValueError("Columns not specified and connector cannot list columns")

        results: Dict[str, dict] = {}
        with get_session() as s:
            for col in columns or []:
                stats = connector.column_stats(schema, table, col, partition_column, since_days)
                results[col] = stats
                rec = ColumnStatistics(
                    connection=connection,
                    schema=schema,
                    table=table,
                    column=col,
                    row_count=stats.get("row_count"),
                    null_count=stats.get("null_count"),
                    distinct_count=stats.get("distinct_count"),
                    min_value=stats.get("min"),
                    max_value=stats.get("max"),
                    avg_value=stats.get("avg"),
                    stddev_value=stats.get("stddev"),
                    extra_json={k: v for k, v in stats.items() if k not in {"row_count","null_count","distinct_count","min","max","avg","stddev"}},
                )
                s.add(rec)
        return results

    def latest_stats(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        limit_per_column: int = 1,
    ) -> Dict[str, List[dict]]:
        from sqlmodel import select
        from sqlalchemy import desc

        out: Dict[str, List[dict]] = {}
        with get_session() as sess:
            stmt = (
                select(ColumnStatistics)
                .where(ColumnStatistics.connection == connection)
                .where(ColumnStatistics.table == table)
                .order_by(desc(ColumnStatistics.collected_at))
            )
            if schema is not None:
                stmt = stmt.where(ColumnStatistics.schema == schema)
            rows = sess.exec(stmt).all()
            for r in rows:
                arr = out.setdefault(r.column, [])
                if len(arr) >= limit_per_column:
                    continue
                arr.append(
                    {
                        "collected_at": r.collected_at.isoformat() + "Z",
                        "row_count": r.row_count,
                        "null_count": r.null_count,
                        "distinct_count": r.distinct_count,
                        "min": r.min_value,
                        "max": r.max_value,
                        "avg": r.avg_value,
                        "stddev": r.stddev_value,
                        "extra": r.extra_json,
                    }
                )
        return out
