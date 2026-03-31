from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class DuckDBConnector:
    """DuckDB connector using the native duckdb Python package."""

    def __init__(self, database: str = ":memory:"):
        try:
            import duckdb
        except ImportError:
            raise ConnectorError("duckdb not installed. Run: pip install duckdb")
        self._con = duckdb.connect(database)

    def _q(self, sql: str):
        return self._con.execute(sql).fetchall()

    def _tbl(self, schema: Optional[str], table: str) -> str:
        return f"{schema}.{table}" if schema else table

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        try:
            self._con.execute(f"SELECT 1 FROM {self._tbl(schema, table)} LIMIT 1")
            return True
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        where = _since_where(partition_column, since_days)
        rows = self._q(f"SELECT count(*) FROM {self._tbl(schema, table)}{where}")
        return int(rows[0][0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        rows = self._q(f"""
            SELECT (count(*) - count(DISTINCT "{column}")) * 100.0 / nullif(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        vals = ", ".join(f"'{v}'" for v in accepted_values)
        rows = self._q(f"""
            SELECT count(*) FILTER (WHERE "{column}" NOT IN ({vals})) * 100.0 / nullif(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                               pattern: str, partition_column: Optional[str] = None,
                               since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        rows = self._q(f"""
            SELECT count(*) FILTER (WHERE NOT regexp_matches(CAST("{column}" AS VARCHAR), '{pattern}')) * 100.0 / nullif(count(*),0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        try:
            cols = self.list_columns(schema, table)
            return any(c["name"].lower() == column.lower() for c in cols)
        except Exception:
            return False

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        rows = self._q(f"""
            SELECT count(*) FILTER (WHERE "{column}" IS NULL) * 100.0 / nullif(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                    min_value: Optional[float], max_value: Optional[float],
                                    partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f'"{column}" < {min_value}')
        if max_value is not None:
            conds.append(f'"{column}" > {max_value}')
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        rows = self._q(f"SELECT count(*) FILTER (WHERE {oob}) * 100.0 / nullif(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._tbl(schema, table)
        rows = self._q(f'SELECT date_diff(\'hour\', max("{column}"), now()) FROM {tbl}')
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        rows = self._q(f"DESCRIBE {self._tbl(schema, table)}")
        return [{"name": r[0], "type": r[1]} for r in rows]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._tbl(schema, table)
        where = _since_where(partition_column, since_days)
        rows = self._q(f"""
            SELECT count(*), count(*) FILTER (WHERE "{column}" IS NULL),
                   count(DISTINCT "{column}"),
                   min("{column}"), max("{column}"),
                   avg(TRY_CAST("{column}" AS DOUBLE)),
                   stddev(TRY_CAST("{column}" AS DOUBLE))
            FROM {tbl}{where}""")
        r = rows[0]
        return {"row_count": r[0], "null_count": r[1], "distinct_count": r[2],
                "min": str(r[3]) if r[3] is not None else None,
                "max": str(r[4]) if r[4] is not None else None,
                "avg": float(r[5]) if r[5] is not None else None,
                "stddev": float(r[6]) if r[6] is not None else None}

    def numeric_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"""
            SELECT avg(TRY_CAST("{column}" AS DOUBLE)),
                   stddev(TRY_CAST("{column}" AS DOUBLE)),
                   median(TRY_CAST("{column}" AS DOUBLE)),
                   percentile_cont(0.25) WITHIN GROUP (ORDER BY TRY_CAST("{column}" AS DOUBLE)),
                   percentile_cont(0.75) WITHIN GROUP (ORDER BY TRY_CAST("{column}" AS DOUBLE))
            FROM {tbl}""")
        r = rows[0]
        return {"mean": float(r[0]) if r[0] else None, "stddev": float(r[1]) if r[1] else None,
                "median": float(r[2]) if r[2] else None,
                "p25": float(r[3]) if r[3] else None, "p75": float(r[4]) if r[4] else None}

    def string_length_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f'SELECT min(length(CAST("{column}" AS VARCHAR))), max(length(CAST("{column}" AS VARCHAR))), avg(length(CAST("{column}" AS VARCHAR))) FROM {tbl}')
        r = rows[0]
        return {"min_length": int(r[0]) if r[0] else 0, "max_length": int(r[1]) if r[1] else 0,
                "avg_length": float(r[2]) if r[2] else 0.0}

    def whitespace_percent(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._tbl(schema, table)
        rows = self._q(f"""
            SELECT count(*) FILTER (WHERE TRIM(CAST("{column}" AS VARCHAR)) = '') * 100.0 / nullif(count(*), 0)
            FROM {tbl} WHERE "{column}" IS NOT NULL""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0


def _since_where(partition_column: Optional[str], since_days: Optional[int]) -> str:
    if partition_column and since_days:
        return f" WHERE \"{partition_column}\" >= current_timestamp - INTERVAL '{since_days} days'"
    return ""

