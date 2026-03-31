from __future__ import annotations

from typing import Optional

import pymysql

from .base import SQLConnector


class MySQLConnector(SQLConnector):
    def __init__(self, host: str, user: str, password: str, database: Optional[str] = None, port: int = 3306):
        self._host = host
        self._user = user
        self._password = password
        self._database = database
        self._port = port

    def _conn(self):
        return pymysql.connect(
            host=self._host,
            user=self._user,
            password=self._password,
            database=self._database,
            port=self._port,
            cursorclass=pymysql.cursors.Cursor,
            autocommit=True,
        )

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        # In MySQL, schema == database
        db = schema or self._database
        sql = "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s AND table_name=%s"
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table))
                return int(cur.fetchone()[0]) > 0

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            where = f" WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY"
        sql = f"SELECT COUNT(*) FROM {qt}{where}"
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                return int(cur.fetchone()[0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            where = f" WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY"
        sql = f"""
            WITH grp AS (
                SELECT {qc} AS v, COUNT(*) cnt FROM {qt}{where} GROUP BY {qc}
            ),
            agg AS (
                SELECT SUM(cnt) AS total, SUM(CASE WHEN cnt > 1 THEN cnt ELSE 0 END) AS dups FROM grp
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (dups / total) * 100.0 END FROM agg
        """
        # MySQL 8.0 supports CTEs; for earlier versions, an alternative approach would be needed
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                val = cur.fetchone()[0]
                return float(val or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        placeholders = ",".join(["%s"] * len(accepted_values))
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE ((total - valid) / total) * 100.0 END AS invalid_percent
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {qc} IN ({placeholders}) THEN 1 ELSE 0 END) AS valid
                FROM {qt}
            ) AS base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, accepted_values)
                val = cur.fetchone()[0]
                return float(val or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        # MySQL uses REGEXP for regex matching
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE ((total - valid) / total) * 100.0 END AS invalid_percent
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {qc} REGEXP %s THEN 1 ELSE 0 END) AS valid
                FROM {qt}
            ) AS base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (pattern,))
                val = cur.fetchone()[0]
                return float(val or 0.0)

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        db = schema or self._database
        sql = "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name=%s"
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table, column))
                return int(cur.fetchone()[0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (nulls / total) * 100.0 END AS null_percent
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS nulls
                FROM {qt}
            ) AS base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                val = cur.fetchone()[0]
                return float(val or 0.0)

    def value_out_of_range_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        min_value: Optional[float],
        max_value: Optional[float],
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        conds = []
        params = []
        if min_value is not None:
            conds.append(f"{qc} < %s")
            params.append(min_value)
        if max_value is not None:
            conds.append(f"{qc} > %s")
            params.append(max_value)
        where = " OR ".join(conds) or "0"
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (invalid / total) * 100.0 END AS out_of_range_percent
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {where} THEN 1 ELSE 0 END) AS invalid
                FROM {qt}
            ) AS base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, params)
                val = cur.fetchone()[0]
                return float(val or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        sql = f"""
            SELECT IFNULL(TIMESTAMPDIFF(HOUR, mx, UTC_TIMESTAMP()), 1e9) AS age_hours
            FROM (SELECT MAX({qc}) AS mx FROM {qt}) AS t
        """
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                val = cur.fetchone()[0]
                return float(val or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        db = schema or self._database
        sql = (
            "SELECT column_name, data_type, is_nullable, ordinal_position "
            "FROM information_schema.columns WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table))
                rows = cur.fetchall()
                return [
                    {
                        "name": r[0],
                        "data_type": r[1],
                        "nullable": (str(r[2]).upper() == "YES"),
                        "ordinal_position": int(r[3]),
                    }
                    for r in rows
                ]

    def column_stats(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> dict:
        db = schema or self._database
        qt = f"`{db}`.`{table}`" if db else f"`{table}`"
        qc = f"`{column}`"
        time_where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            time_where = f" WHERE {qp} >= UTC_TIMESTAMP() - INTERVAL {int(since_days)} DAY"
        sql = f"""
            SELECT
              COUNT(*) AS total,
              SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS nulls,
              COUNT(DISTINCT {qc}) AS distincts,
              MIN({qc}) AS min_v,
              MAX({qc}) AS max_v,
              AVG(CASE WHEN {qc} REGEXP '^[0-9\\.eE+-]+$' THEN CAST({qc} AS DECIMAL(38,10)) ELSE NULL END) AS avg_v,
              STDDEV_POP(CASE WHEN {qc} REGEXP '^[0-9\\.eE+-]+$' THEN CAST({qc} AS DECIMAL(38,10)) ELSE NULL END) AS stddev_v
            FROM {qt}{time_where}
        """
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                row = cur.fetchone()
                total = int(row[0] or 0)
                nulls = int(row[1] or 0)
                distincts = int(row[2] or 0)
                return {
                    "row_count": total,
                    "null_count": nulls,
                    "distinct_count": distincts,
                    "min": str(row[3]) if row[3] is not None else None,
                    "max": str(row[4]) if row[4] is not None else None,
                    "avg": float(row[5]) if row[5] is not None else None,
                    "stddev": float(row[6]) if row[6] is not None else None,
                }
