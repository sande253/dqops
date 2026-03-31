from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class OracleConnector:
    """Oracle connector using oracledb (formerly cx_Oracle)."""

    def __init__(self, host: str, port: int = 1521, service_name: str = "",
                 user: str = "", password: str = "", dsn: Optional[str] = None):
        try:
            import oracledb
        except ImportError:
            raise ConnectorError("oracledb not installed. Run: pip install oracledb")
        if dsn:
            self._con = oracledb.connect(user=user, password=password, dsn=dsn)
        else:
            self._con = oracledb.connect(
                user=user, password=password,
                dsn=f"{host}:{port}/{service_name}"
            )

    def _q(self, sql: str, params=None):
        cur = self._con.cursor()
        cur.execute(sql, params or {})
        return cur.fetchall()

    def _tbl(self, schema: Optional[str], table: str) -> str:
        return f"{schema.upper()}.{table.upper()}" if schema else table.upper()

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        owner = schema.upper() if schema else None
        q = "SELECT count(*) FROM all_tables WHERE table_name=:t"
        params: dict = {"t": table.upper()}
        if owner:
            q += " AND owner=:o"
            params["o"] = owner
        rows = self._q(q, params)
        return int(rows[0][0]) > 0

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        where = _since_where_ora(partition_column, since_days)
        rows = self._q(f"SELECT count(*) FROM {self._tbl(schema, table)}{where}")
        return int(rows[0][0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        rows = self._q(f"""
            SELECT (count(*) - count(DISTINCT "{column}")) * 100.0 / NULLIF(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        vals = ", ".join(f"'{v}'" for v in accepted_values)
        rows = self._q(f"""
            SELECT SUM(CASE WHEN "{column}" NOT IN ({vals}) THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                               pattern: str, partition_column: Optional[str] = None,
                               since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        rows = self._q(f"""
            SELECT SUM(CASE WHEN NOT REGEXP_LIKE(TO_CHAR("{column}"), :pat) THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*), 0)
            FROM {tbl}{where}""", {"pat": pattern})
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        owner = schema.upper() if schema else None
        q = "SELECT count(*) FROM all_tab_columns WHERE table_name=:t AND column_name=:c"
        params: dict = {"t": table.upper(), "c": column.upper()}
        if owner:
            q += " AND owner=:o"
            params["o"] = owner
        rows = self._q(q, params)
        return int(rows[0][0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        rows = self._q(f"""
            SELECT SUM(CASE WHEN "{column}" IS NULL THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*), 0)
            FROM {tbl}{where}""")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                    min_value: Optional[float], max_value: Optional[float],
                                    partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f'"{column}" < {min_value}')
        if max_value is not None:
            conds.append(f'"{column}" > {max_value}')
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        rows = self._q(f"SELECT SUM(CASE WHEN ({oob}) THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._tbl(schema, table)
        rows = self._q(f'SELECT (SYSDATE - max("{column}")) * 24 FROM {tbl}')
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        owner = schema.upper() if schema else None
        q = "SELECT column_name, data_type FROM all_tab_columns WHERE table_name=:t"
        params: dict = {"t": table.upper()}
        if owner:
            q += " AND owner=:o"
            params["o"] = owner
        q += " ORDER BY column_id"
        rows = self._q(q, params)
        return [{"name": r[0], "type": r[1]} for r in rows]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._tbl(schema, table)
        where = _since_where_ora(partition_column, since_days)
        rows = self._q(f"""
            SELECT count(*),
                   SUM(CASE WHEN "{column}" IS NULL THEN 1 ELSE 0 END),
                   count(DISTINCT "{column}"),
                   min("{column}"), max("{column}"),
                   avg(TO_NUMBER("{column}" DEFAULT NULL ON CONVERSION ERROR))
            FROM {tbl}{where}""")
        r = rows[0]
        return {"row_count": r[0], "null_count": r[1], "distinct_count": r[2],
                "min": str(r[3]) if r[3] is not None else None,
                "max": str(r[4]) if r[4] is not None else None,
                "avg": float(r[5]) if r[5] is not None else None}

    def numeric_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"""
            SELECT avg(TO_NUMBER("{column}" DEFAULT NULL ON CONVERSION ERROR)),
                   stddev(TO_NUMBER("{column}" DEFAULT NULL ON CONVERSION ERROR)),
                   median(TO_NUMBER("{column}" DEFAULT NULL ON CONVERSION ERROR))
            FROM {tbl}""")
        r = rows[0]
        return {"mean": float(r[0]) if r[0] else None,
                "stddev": float(r[1]) if r[1] else None,
                "median": float(r[2]) if r[2] else None}

    def string_length_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f'SELECT min(LENGTH("{column}")), max(LENGTH("{column}")), avg(LENGTH("{column}")) FROM {tbl}')
        r = rows[0]
        return {"min_length": int(r[0]) if r[0] else 0, "max_length": int(r[1]) if r[1] else 0,
                "avg_length": float(r[2]) if r[2] else 0.0}


def _since_where_ora(partition_column: Optional[str], since_days: Optional[int]) -> str:
    if partition_column and since_days:
        return f' WHERE "{partition_column}" >= SYSDATE - {since_days}'
    return ""

