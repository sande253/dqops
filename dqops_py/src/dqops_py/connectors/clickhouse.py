from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class ClickHouseConnector:
    """ClickHouse connector using clickhouse-driver."""

    def __init__(self, host: str = "localhost", port: int = 9000,
                 database: str = "default", user: str = "default", password: str = ""):
        try:
            from clickhouse_driver import Client
        except ImportError:
            raise ConnectorError("clickhouse-driver not installed. Run: pip install clickhouse-driver")
        self._client = Client(host=host, port=port, database=database, user=user, password=password)
        self._database = database

    def _q(self, sql: str, params=None):
        return self._client.execute(sql, params or {})

    def _part(self, schema: Optional[str], table: str) -> str:
        db = schema or self._database
        return f"{db}.{table}"

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        db = schema or self._database
        rows = self._q("SELECT count() FROM system.tables WHERE database=%(db)s AND name=%(t)s",
                       {"db": db, "t": table})
        return int(rows[0][0]) > 0

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        rows = self._q(f"SELECT count() FROM {tbl}{where}")
        return int(rows[0][0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        rows = self._q(f"""
            SELECT (count() - countDistinct(`{column}`)) * 100.0 / nullIf(count(), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        vals = ", ".join(f"'{v}'" for v in accepted_values)
        rows = self._q(f"""
            SELECT countIf(`{column}` NOT IN ({vals})) * 100.0 / nullIf(count(), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                               pattern: str, partition_column: Optional[str] = None,
                               since_days: Optional[int] = None) -> float:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        rows = self._q(f"""
            SELECT countIf(NOT match(toString(`{column}`), %(pat)s)) * 100.0 / nullIf(count(), 0)
            FROM {tbl}{where}""", {"pat": pattern})
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        db = schema or self._database
        rows = self._q("SELECT count() FROM system.columns WHERE database=%(db)s AND table=%(t)s AND name=%(c)s",
                       {"db": db, "t": table, "c": column})
        return int(rows[0][0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        rows = self._q(f"SELECT countIf(isNull(`{column}`)) * 100.0 / nullIf(count(), 0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                    min_value: Optional[float], max_value: Optional[float],
                                    partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f"`{column}` < {min_value}")
        if max_value is not None:
            conds.append(f"`{column}` > {max_value}")
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        rows = self._q(f"SELECT countIf({oob}) * 100.0 / nullIf(count(), 0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._part(schema, table)
        rows = self._q(f"SELECT dateDiff('hour', max(`{column}`), now()) FROM {tbl}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        db = schema or self._database
        rows = self._q("SELECT name, type FROM system.columns WHERE database=%(db)s AND table=%(t)s ORDER BY position",
                       {"db": db, "t": table})
        return [{"name": r[0], "type": r[1]} for r in rows]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._part(schema, table)
        where = _since_where_ch(partition_column, since_days)
        rows = self._q(f"""
            SELECT count(), countIf(isNull(`{column}`)), countDistinct(`{column}`),
                   min(`{column}`), max(`{column}`), avg(toFloat64OrNull(toString(`{column}`)))
            FROM {tbl}{where}""")
        r = rows[0]
        return {"row_count": r[0], "null_count": r[1], "distinct_count": r[2],
                "min": str(r[3]) if r[3] is not None else None,
                "max": str(r[4]) if r[4] is not None else None,
                "avg": float(r[5]) if r[5] is not None else None}

    def string_length_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._part(schema, table)
        rows = self._q(f"""
            SELECT min(length(toString(`{column}`))), max(length(toString(`{column}`))),
                   avg(length(toString(`{column}`)))
            FROM {tbl}""")
        r = rows[0]
        return {"min_length": int(r[0]) if r[0] else 0,
                "max_length": int(r[1]) if r[1] else 0,
                "avg_length": float(r[2]) if r[2] else 0.0}

    def numeric_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._part(schema, table)
        rows = self._q(f"""
            SELECT avg(toFloat64OrNull(toString(`{column}`))),
                   stddevPop(toFloat64OrNull(toString(`{column}`))),
                   median(toFloat64OrNull(toString(`{column}`)))
            FROM {tbl}""")
        r = rows[0]
        return {"mean": float(r[0]) if r[0] else None,
                "stddev": float(r[1]) if r[1] else None,
                "median": float(r[2]) if r[2] else None}


def _since_where_ch(partition_column: Optional[str], since_days: Optional[int]) -> str:
    if partition_column and since_days:
        return f" WHERE `{partition_column}` >= now() - INTERVAL {since_days} DAY"
    return ""

