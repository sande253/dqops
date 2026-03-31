"""QuestDB connector using psycopg2 (QuestDB supports PG wire protocol)."""
from __future__ import annotations
from typing import Optional
from .base import ConnectorError


class QuestDBConnector:
    """QuestDB connector via PostgreSQL wire protocol (port 8812)."""

    def __init__(self, host: str = "localhost", port: int = 8812,
                 database: str = "qdb", user: str = "admin", password: str = "quest", **kwargs):
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self._conn = None

    def _get_conn(self):
        if self._conn is None:
            try:
                import psycopg2  # type: ignore
                self._conn = psycopg2.connect(
                    host=self.host,
                    port=self.port,
                    dbname=self.database,
                    user=self.user,
                    password=self.password,
                )
                self._conn.autocommit = True
            except ImportError:
                raise ConnectorError("psycopg2 package not installed. Run: pip install psycopg2-binary")
        return self._conn

    def _execute(self, sql: str, params=None):
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(sql, params or [])
        return cur

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        try:
            self._execute(f"SELECT 1 FROM '{table}' LIMIT 1")
            return True
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        if partition_column and since_days:
            sql = f"SELECT COUNT(*) FROM '{table}' WHERE {partition_column} > dateadd('d', -{since_days}, now())"
        else:
            sql = f"SELECT COUNT(*) FROM '{table}'"
        return self._execute(sql).fetchone()[0]

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sql = f"""
            SELECT SUM(cnt-1)::float/NULLIF(COUNT(*),0)*100
            FROM (SELECT count(*) cnt FROM '{table}' GROUP BY {column}) sub WHERE cnt>1
        """
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        vals = ",".join([f"'{v}'" for v in accepted_values])
        bad = self._execute(f"SELECT COUNT(*) FROM '{table}' WHERE {column} NOT IN ({vals})").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                              pattern: str, partition_column: Optional[str] = None,
                              since_days: Optional[int] = None) -> float:
        bad = self._execute(f"SELECT COUNT(*) FROM '{table}' WHERE NOT ({column} ~ %s)", [pattern]).fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        cols = self.list_columns(schema, table)
        return any(c["name"].lower() == column.lower() for c in cols)

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        nulls = self._execute(f"SELECT COUNT(*) FROM '{table}' WHERE {column} IS NULL").fetchone()[0]
        total = self.count_rows(schema, table)
        return (nulls / total * 100) if total > 0 else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                   min_value: Optional[float], max_value: Optional[float],
                                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        conds = []
        if min_value is not None:
            conds.append(f"{column} < {min_value}")
        if max_value is not None:
            conds.append(f"{column} > {max_value}")
        if not conds:
            return 0.0
        bad = self._execute(f"SELECT COUNT(*) FROM '{table}' WHERE {' OR '.join(conds)}").fetchone()[0]
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        sql = f"SELECT datediff('h', MAX({column}), now()) FROM '{table}'"
        val = self._execute(sql).fetchone()[0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        cur = self._execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = %s", [table])
        return [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        row = self._execute(
            f"SELECT MIN({column}), MAX({column}), AVG({column}::float), COUNT(DISTINCT {column}), COUNT(*) FROM '{table}'"
        ).fetchone()
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

