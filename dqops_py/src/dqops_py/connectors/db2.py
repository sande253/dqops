"""IBM DB2 connector using ibm_db_dbi."""
from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class DB2Connector:
    def __init__(self, host: str, port: int = 50000, database: str = "",
                 user: str = "", password: str = "", schema: str = "", **kwargs):
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.default_schema = schema
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            try:
                import ibm_db_dbi as db2  # type: ignore
                dsn = (
                    f"DATABASE={self.database};"
                    f"HOSTNAME={self.host};"
                    f"PORT={self.port};"
                    f"PROTOCOL=TCPIP;"
                    f"UID={self.user};"
                    f"PWD={self.password};"
                )
                self._conn = db2.connect(dsn, "", "")
            except ImportError:
                raise ConnectorError("ibm_db package not installed. Run: pip install ibm_db")
        return self._conn

    def _execute(self, sql: str, params=None):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(sql, params or [])
        return cur

    def _qualify(self, schema: Optional[str], table: str) -> str:
        s = schema or self.default_schema
        return f'"{s.upper()}"."{table.upper()}"' if s else f'"{table.upper()}"'

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        s = schema or self.default_schema or ""
        cur = self._execute(
            "SELECT COUNT(*) FROM SYSCAT.TABLES WHERE TABNAME=? AND TABSCHEMA=?",
            [table.upper(), s.upper()]
        )
        return cur.fetchone()[0] > 0

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        tbl = self._qualify(schema, table)
        if partition_column and since_days:
            sql = f'SELECT COUNT(*) FROM {tbl} WHERE "{partition_column.upper()}" >= CURRENT DATE - {since_days} DAYS'
        else:
            sql = f"SELECT COUNT(*) FROM {tbl}"
        return self._execute(sql).fetchone()[0]

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        where = f'WHERE "{partition_column}" >= CURRENT DATE - {since_days} DAYS' if (partition_column and since_days) else ""
        sql = f"""
            SELECT CAST(SUM(cnt-1) AS FLOAT)/NULLIF(COUNT(*),0)*100
            FROM (SELECT COUNT(*) AS cnt FROM {tbl} {where} GROUP BY "{column.upper()}") sub WHERE cnt>1
        """
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        placeholders = ",".join(["?" for _ in accepted_values])
        sql = f'SELECT COUNT(*) FROM {tbl} WHERE "{column.upper()}" NOT IN ({placeholders})'
        bad = self._execute(sql, accepted_values).fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                              pattern: str, partition_column: Optional[str] = None,
                              since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        sql = f'SELECT COUNT(*) FROM {tbl} WHERE NOT REGEXP_LIKE("{column.upper()}", ?)'
        bad = self._execute(sql, [pattern]).fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        s = schema or self.default_schema or ""
        cur = self._execute(
            "SELECT COUNT(*) FROM SYSCAT.COLUMNS WHERE TABNAME=? AND TABSCHEMA=? AND COLNAME=?",
            [table.upper(), s.upper(), column.upper()]
        )
        return cur.fetchone()[0] > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        nulls = self._execute(f'SELECT COUNT(*) FROM {tbl} WHERE "{column.upper()}" IS NULL').fetchone()[0]
        total = self.count_rows(schema, table)
        return (nulls / total * 100) if total > 0 else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                   min_value: Optional[float], max_value: Optional[float],
                                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        conds, params = [], []
        if min_value is not None:
            conds.append(f'"{column.upper()}" < ?')
            params.append(min_value)
        if max_value is not None:
            conds.append(f'"{column.upper()}" > ?')
            params.append(max_value)
        if not conds:
            return 0.0
        bad = self._execute(f'SELECT COUNT(*) FROM {tbl} WHERE {" OR ".join(conds)}', params).fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._qualify(schema, table)
        sql = f'SELECT (CURRENT TIMESTAMP - MAX("{column.upper()}")) HOUR FROM {tbl}'
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        s = schema or self.default_schema or ""
        cur = self._execute(
            "SELECT COLNAME, TYPENAME FROM SYSCAT.COLUMNS WHERE TABNAME=? AND TABSCHEMA=?",
            [table.upper(), s.upper()]
        )
        return [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._qualify(schema, table)
        sql = f'SELECT MIN("{column}"), MAX("{column}"), AVG(DOUBLE("{column}")), COUNT(DISTINCT "{column}"), COUNT(*) FROM {tbl}'
        row = self._execute(sql).fetchone()
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

