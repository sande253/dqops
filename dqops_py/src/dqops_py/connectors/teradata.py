"""Teradata connector using teradatasql."""
from __future__ import annotations
from typing import Optional
from .base import ConnectorError


class TeradataConnector:
    def __init__(self, host: str, user: str = "", password: str = "",
                 database: str = "", logmech: str = "TD2", **kwargs):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.logmech = logmech
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            try:
                import teradatasql  # type: ignore
                self._conn = teradatasql.connect(
                    host=self.host,
                    user=self.user,
                    password=self.password,
                    logmech=self.logmech,
                )
            except ImportError:
                raise ConnectorError("teradatasql package not installed. Run: pip install teradatasql")
        return self._conn

    def _execute(self, sql: str, params=None):
        conn = self._get_conn()
        cur = conn.cursor()
        if params:
            cur.execute(sql, params)
        else:
            cur.execute(sql)
        return cur

    def _qualify(self, schema: Optional[str], table: str) -> str:
        s = schema or self.database
        return f'"{s}"."{table}"' if s else f'"{table}"'

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        s = schema or self.database or ""
        try:
            cur = self._execute(
                "SELECT COUNT(*) FROM DBC.TablesV WHERE DatabaseName=? AND TableName=?",
                [s, table]
            )
            return cur.fetchone()[0] > 0
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        tbl = self._qualify(schema, table)
        if partition_column and since_days:
            sql = f"SELECT COUNT(*) FROM {tbl} WHERE {partition_column} >= (CURRENT_DATE - {since_days})"
        else:
            sql = f"SELECT COUNT(*) FROM {tbl}"
        return self._execute(sql).fetchone()[0]

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        sql = f"""
            SELECT CAST(SUM(cnt-1) AS FLOAT)/NULLIF(COUNT(*),0)*100
            FROM (SELECT COUNT(*) cnt FROM {tbl} GROUP BY {column}) sub WHERE cnt>1
        """
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        vals = ",".join([f"'{v}'" for v in accepted_values])
        bad = self._execute(f"SELECT COUNT(*) FROM {tbl} WHERE {column} NOT IN ({vals})").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                              pattern: str, partition_column: Optional[str] = None,
                              since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        bad = self._execute(f"SELECT COUNT(*) FROM {tbl} WHERE NOT REGEXP_SIMILAR({column}, '{pattern}', 'i')=1").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        s = schema or self.database or ""
        cur = self._execute(
            "SELECT COUNT(*) FROM DBC.ColumnsV WHERE DatabaseName=? AND TableName=? AND ColumnName=?",
            [s, table, column]
        )
        return cur.fetchone()[0] > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        nulls = self._execute(f"SELECT COUNT(*) FROM {tbl} WHERE {column} IS NULL").fetchone()[0]
        total = self.count_rows(schema, table)
        return (nulls / total * 100) if total > 0 else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                   min_value: Optional[float], max_value: Optional[float],
                                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        conds = []
        if min_value is not None:
            conds.append(f"{column} < {min_value}")
        if max_value is not None:
            conds.append(f"{column} > {max_value}")
        if not conds:
            return 0.0
        bad = self._execute(f"SELECT COUNT(*) FROM {tbl} WHERE {' OR '.join(conds)}").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._qualify(schema, table)
        sql = f"SELECT (CURRENT_TIMESTAMP - MAX({column})) HOUR(4) FROM {tbl}"
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        s = schema or self.database or ""
        cur = self._execute(
            "SELECT ColumnName, ColumnType FROM DBC.ColumnsV WHERE DatabaseName=? AND TableName=?",
            [s, table]
        )
        return [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._qualify(schema, table)
        sql = f"SELECT MIN({column}), MAX({column}), AVG(CAST({column} AS FLOAT)), COUNT(DISTINCT {column}), COUNT(*) FROM {tbl}"
        row = self._execute(sql).fetchone()
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

