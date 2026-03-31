"""SAP HANA connector using hdbcli."""
from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class HanaConnector:
    def __init__(self, host: str, port: int = 39015, user: str = "", password: str = "",
                 database: str = "", encrypt: bool = False, **kwargs):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.encrypt = encrypt
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            try:
                import hdbcli.dbapi as hdbcli  # type: ignore
                self._conn = hdbcli.connect(
                    address=self.host,
                    port=self.port,
                    user=self.user,
                    password=self.password,
                    databaseName=self.database,
                    encrypt=self.encrypt,
                )
            except ImportError:
                raise ConnectorError("hdbcli package is not installed. Run: pip install hdbcli")
        return self._conn

    def _execute(self, sql: str, params=None):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(sql, params or [])
        return cur

    def _qualify(self, schema: Optional[str], table: str) -> str:
        return f'"{schema}"."{table}"' if schema else f'"{table}"'

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        q = "SELECT COUNT(*) FROM TABLES WHERE TABLE_NAME=?"
        params: List = [table.upper()]
        if schema:
            q += " AND SCHEMA_NAME=?"
            params.append(schema.upper())
        cur = self._execute(q, params)
        return cur.fetchone()[0] > 0

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        tbl = self._qualify(schema, table)
        if partition_column and since_days:
            sql = f'SELECT COUNT(*) FROM {tbl} WHERE "{partition_column}" >= ADD_DAYS(CURRENT_DATE, -{since_days})'
        else:
            sql = f"SELECT COUNT(*) FROM {tbl}"
        return self._execute(sql).fetchone()[0]

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        where = f'WHERE "{partition_column}" >= ADD_DAYS(CURRENT_DATE, -{since_days})' if (partition_column and since_days) else ""
        sql = f"""
            SELECT CAST(SUM(cnt - 1) AS FLOAT) / NULLIF(COUNT(*), 0) * 100
            FROM (SELECT COUNT(*) AS cnt FROM {tbl} {where} GROUP BY "{column}") sub
            WHERE cnt > 1
        """
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        placeholders = ",".join(["?" for _ in accepted_values])
        where = f'WHERE "{partition_column}" >= ADD_DAYS(CURRENT_DATE, -{since_days})' if (partition_column and since_days) else "WHERE"
        connector = "AND" if where != "WHERE" else ""
        sql = f'SELECT COUNT(*) FROM {tbl} {where} {connector} "{column}" NOT IN ({placeholders})'
        if where == "WHERE":
            sql = f'SELECT COUNT(*) FROM {tbl} WHERE "{column}" NOT IN ({placeholders})'
        bad = self._execute(sql, accepted_values).fetchone()[0]
        total = self.count_rows(schema, table, partition_column, since_days)
        return (bad / total * 100) if total > 0 else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                              pattern: str, partition_column: Optional[str] = None,
                              since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        where = f'WHERE "{partition_column}" >= ADD_DAYS(CURRENT_DATE, -{since_days})' if (partition_column and since_days) else ""
        sql = f'SELECT COUNT(*) FROM {tbl} {where} {"AND" if where else "WHERE"} NOT REGEXP_LIKE("{column}", ?)'
        if not where:
            sql = f'SELECT COUNT(*) FROM {tbl} WHERE NOT REGEXP_LIKE("{column}", ?)'
        bad = self._execute(sql, [pattern]).fetchone()[0]
        total = self.count_rows(schema, table, partition_column, since_days)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        q = "SELECT COUNT(*) FROM TABLE_COLUMNS WHERE TABLE_NAME=? AND COLUMN_NAME=?"
        params: List = [table.upper(), column.upper()]
        if schema:
            q += " AND SCHEMA_NAME=?"
            params.append(schema.upper())
        return self._execute(q, params).fetchone()[0] > 0

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        where = f'WHERE "{partition_column}" >= ADD_DAYS(CURRENT_DATE, -{since_days})' if (partition_column and since_days) else ""
        sql = f'SELECT COUNT(*) FROM {tbl} {where} {"AND" if where else "WHERE"} "{column}" IS NULL'
        if not where:
            sql = f'SELECT COUNT(*) FROM {tbl} WHERE "{column}" IS NULL'
        nulls = self._execute(sql).fetchone()[0]
        total = self.count_rows(schema, table, partition_column, since_days)
        return (nulls / total * 100) if total > 0 else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                   min_value: Optional[float], max_value: Optional[float],
                                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        conds = []
        params = []
        if min_value is not None:
            conds.append(f'"{column}" < ?')
            params.append(min_value)
        if max_value is not None:
            conds.append(f'"{column}" > ?')
            params.append(max_value)
        if not conds:
            return 0.0
        where = " OR ".join(conds)
        sql = f'SELECT COUNT(*) FROM {tbl} WHERE {where}'
        bad = self._execute(sql, params).fetchone()[0]
        total = self.count_rows(schema, table, partition_column, since_days)
        return (bad / total * 100) if total > 0 else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._qualify(schema, table)
        sql = f'SELECT SECONDS_BETWEEN(MAX("{column}"), CURRENT_TIMESTAMP) / 3600.0 FROM {tbl}'
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        q = "SELECT COLUMN_NAME, DATA_TYPE_NAME FROM TABLE_COLUMNS WHERE TABLE_NAME=?"
        params: List = [table.upper()]
        if schema:
            q += " AND SCHEMA_NAME=?"
            params.append(schema.upper())
        cur = self._execute(q, params)
        return [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._qualify(schema, table)
        sql = f'SELECT MIN("{column}"), MAX("{column}"), AVG(CAST("{column}" AS FLOAT)), COUNT(DISTINCT "{column}"), COUNT(*) FROM {tbl}'
        row = self._execute(sql).fetchone()
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

