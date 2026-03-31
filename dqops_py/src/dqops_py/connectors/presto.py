"""Presto connector using pyhive or prestodb."""
from __future__ import annotations
from typing import Optional
from .base import ConnectorError


class PrestoConnector:
    def __init__(self, host: str, port: int = 8080, catalog: str = "hive",
                 schema: str = "default", user: str = "presto", password: str = "",
                 http_scheme: str = "http", **kwargs):
        self.host = host
        self.port = port
        self.catalog = catalog
        self.default_schema = schema
        self.user = user
        self.password = password
        self.http_scheme = http_scheme
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            try:
                import prestodb  # type: ignore
                auth = prestodb.auth.BasicAuthentication(self.user, self.password) if self.password else prestodb.auth.NoAuthentication()
                self._conn = prestodb.dbapi.connect(
                    host=self.host,
                    port=self.port,
                    user=self.user,
                    catalog=self.catalog,
                    schema=self.default_schema,
                    http_scheme=self.http_scheme,
                    auth=auth,
                )
            except ImportError:
                raise ConnectorError("prestodb package not installed. Run: pip install presto-python-client")
        return self._conn

    def _execute(self, sql: str, params=None):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(sql, params or [])
        return cur

    def _qualify(self, schema: Optional[str], table: str) -> str:
        s = schema or self.default_schema
        return f'"{self.catalog}"."{s}"."{table}"' if s else f'"{table}"'

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        try:
            self._execute(f"SELECT 1 FROM {self._qualify(schema, table)} LIMIT 1")
            return True
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        tbl = self._qualify(schema, table)
        if partition_column and since_days:
            sql = f"SELECT COUNT(*) FROM {tbl} WHERE {partition_column} >= date_add('day', -{since_days}, current_date)"
        else:
            sql = f"SELECT COUNT(*) FROM {tbl}"
        return self._execute(sql).fetchone()[0]

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._qualify(schema, table)
        sql = f"""
            SELECT CAST(SUM(cnt-1) AS DOUBLE)/NULLIF(COUNT(*),0)*100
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
        bad = self._execute(f"SELECT COUNT(*) FROM {tbl} WHERE NOT regexp_like({column}, '{pattern}')").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        cols = self.list_columns(schema, table)
        return any(c["name"].lower() == column.lower() for c in cols)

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
        sql = f"SELECT date_diff('hour', MAX({column}), current_timestamp) FROM {tbl}"
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        tbl = self._qualify(schema, table)
        cur = self._execute(f"DESCRIBE {tbl}")
        return [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._qualify(schema, table)
        row = self._execute(
            f"SELECT MIN({column}), MAX({column}), AVG(CAST({column} AS DOUBLE)), COUNT(DISTINCT {column}), COUNT(*) FROM {tbl}"
        ).fetchone()
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

