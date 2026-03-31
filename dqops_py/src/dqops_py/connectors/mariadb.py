from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class MariaDBConnector:
    """MariaDB connector — reuses PyMySQL which is compatible with MariaDB."""

    def __init__(self, host: str = "localhost", user: str = "root",
                 password: str = "", database: Optional[str] = None, port: int = 3306):
        try:
            import pymysql
        except ImportError:
            raise ConnectorError("PyMySQL not installed. Run: pip install PyMySQL")
        self._con = pymysql.connect(host=host, user=user, password=password,
                                    database=database or "", port=port,
                                    autocommit=True)
        self._database = database

    def _q(self, sql: str, params=None):
        with self._con.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()

    def _tbl(self, schema: Optional[str], table: str) -> str:
        db = schema or self._database
        return f"`{db}`.`{table}`" if db else f"`{table}`"

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        db = schema or self._database or ""
        rows = self._q("SELECT count(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s",
                       (db, table))
        return int(rows[0][0]) > 0

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        where = _since_where_mysql(partition_column, since_days)
        rows = self._q(f"SELECT count(*) FROM {self._tbl(schema, table)}{where}")
        return int(rows[0][0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        rows = self._q(f"SELECT (count(*) - count(DISTINCT `{column}`)) * 100.0 / NULLIF(count(*), 0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        vals = ", ".join(f"'{v}'" for v in accepted_values)
        rows = self._q(f"SELECT SUM(CASE WHEN `{column}` NOT IN ({vals}) THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                               pattern: str, partition_column: Optional[str] = None,
                               since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        rows = self._q(f"SELECT SUM(CASE WHEN CAST(`{column}` AS CHAR) NOT REGEXP %s THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}", (pattern,))
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        db = schema or self._database or ""
        rows = self._q("SELECT count(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s", (db, table, column))
        return int(rows[0][0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        rows = self._q(f"SELECT SUM(CASE WHEN `{column}` IS NULL THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                    min_value: Optional[float], max_value: Optional[float],
                                    partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f"`{column}` < {min_value}")
        if max_value is not None:
            conds.append(f"`{column}` > {max_value}")
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        rows = self._q(f"SELECT SUM(CASE WHEN ({oob}) THEN 1 ELSE 0 END) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT TIMESTAMPDIFF(HOUR, max(`{column}`), NOW()) FROM {tbl}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        db = schema or self._database or ""
        rows = self._q("SELECT COLUMN_NAME, DATA_TYPE FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION", (db, table))
        return [{"name": r[0], "type": r[1]} for r in rows]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._tbl(schema, table)
        where = _since_where_mysql(partition_column, since_days)
        rows = self._q(f"SELECT count(*), SUM(`{column}` IS NULL), count(DISTINCT `{column}`), min(`{column}`), max(`{column}`), avg(`{column}`) FROM {tbl}{where}")
        r = rows[0]
        return {"row_count": r[0], "null_count": int(r[1] or 0), "distinct_count": r[2],
                "min": str(r[3]) if r[3] is not None else None,
                "max": str(r[4]) if r[4] is not None else None,
                "avg": float(r[5]) if r[5] is not None else None}

    def numeric_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT avg(`{column}`), stddev(`{column}`) FROM {tbl}")
        r = rows[0]
        return {"mean": float(r[0]) if r[0] else None, "stddev": float(r[1]) if r[1] else None, "median": None}

    def string_length_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT min(CHAR_LENGTH(`{column}`)), max(CHAR_LENGTH(`{column}`)), avg(CHAR_LENGTH(`{column}`)) FROM {tbl}")
        r = rows[0]
        return {"min_length": int(r[0]) if r[0] else 0, "max_length": int(r[1]) if r[1] else 0,
                "avg_length": float(r[2]) if r[2] else 0.0}


def _since_where_mysql(partition_column: Optional[str], since_days: Optional[int]) -> str:
    if partition_column and since_days:
        return f" WHERE `{partition_column}` >= NOW() - INTERVAL {since_days} DAY"
    return ""

