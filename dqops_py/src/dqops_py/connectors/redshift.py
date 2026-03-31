from __future__ import annotations

from typing import Optional

try:
    import redshift_connector  # type: ignore
except Exception:  # pragma: no cover - optional
    redshift_connector = None  # type: ignore

from .base import SQLConnector, ConnectorError


class RedshiftConnector(SQLConnector):
    def __init__(self, host: str, user: str, password: str, database: Optional[str] = None, port: int = 5439):
        self._host = host
        self._user = user
        self._password = password
        self._database = database
        self._port = port

    def _conn(self):
        if redshift_connector is None:
            raise ConnectorError("redshift-connector is not installed. Install extra: dqops-py[redshift]")
        return redshift_connector.connect(
            host=self._host,
            user=self._user,
            password=self._password,
            database=self._database,
            port=self._port,
            autocommit=True,
        )

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        sch = schema or "public"
        sql = "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s AND table_name=%s"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table))
            return int(cur.fetchone()[0]) > 0

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD(day, -{int(since_days)}, GETDATE())"
        sql = f"SELECT COUNT(*) FROM {qt}{where}"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD(day, -{int(since_days)}, GETDATE())"
        sql = f"""
            WITH grp AS (
                SELECT {qc} AS v, COUNT(*) cnt FROM {qt}{where} GROUP BY {qc}
            ),
            agg AS (
                SELECT SUM(cnt) AS total, SUM(CASE WHEN cnt > 1 THEN cnt ELSE 0 END) AS dups FROM grp
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (dups::float / total::float) * 100.0 END FROM agg
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        placeholders = ",".join(["%s"] * len(accepted_values))
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::float AS total,
                       SUM(CASE WHEN {qc} IN ({placeholders}) THEN 1 ELSE 0 END)::float AS valid
                FROM {qt}
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE ((total - valid) / total) * 100.0 END FROM base
        """
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= DATEADD(day, -{int(since_days)}, GETDATE())")
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, accepted_values)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        # Use REGEXP_INSTR to determine a regex match (returns position > 0 when match found)
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::float AS total,
                       SUM(CASE WHEN REGEXP_INSTR({qc}, %s) > 0 THEN 1 ELSE 0 END)::float AS valid
                FROM {qt}
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE ((total - valid) / total) * 100.0 END FROM base
        """
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= DATEADD(day, -{int(since_days)}, GETDATE())")
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (pattern,))
            val = cur.fetchone()[0]
            return float(val or 0.0)

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        sch = schema or "public"
        sql = "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name=%s"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table, column))
            return int(cur.fetchone()[0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::float AS total,
                       SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END)::float AS nulls
                FROM {qt}
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (nulls / total) * 100.0 END FROM base
        """
        with self._conn() as c:
            cur = c.cursor()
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
    ) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        conds = []
        params = []
        if min_value is not None:
            conds.append(f"{qc} < %s")
            params.append(min_value)
        if max_value is not None:
            conds.append(f"{qc} > %s")
            params.append(max_value)
        where = " OR ".join(conds) or "false"
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::float AS total,
                       SUM(CASE WHEN {where} THEN 1 ELSE 0 END)::float AS invalid
                FROM {qt}
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (invalid / total) * 100.0 END FROM base
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, params)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        sql = f"""
            SELECT COALESCE(DATEDIFF(hour, MAX({qc}), GETDATE()), 1e9)
            FROM {qt}
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        sch = schema or "public"
        sql = (
            "SELECT column_name, data_type, is_nullable, ordinal_position "
            "FROM information_schema.columns WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position"
        )
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table))
            result = []
            for name, data_type, is_nullable, pos in cur.fetchall():
                result.append({
                    "column_name": str(name),
                    "data_type": str(data_type),
                    "is_nullable": str(is_nullable),
                    "ordinal_position": int(pos),
                })
            return result

    def column_stats(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> dict:
        sch = schema or "public"
        qt = f'"{sch}"."{table}"' if sch else f'"{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD(day, -{int(since_days)}, GETDATE())"
        # Compute min/max always; avg/stddev only when numeric cast is valid - use TRY_CAST if available; otherwise return NULLs
        sql = f"""
            SELECT 
                COUNT(*)::float AS total,
                SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END)::float AS nulls,
                COUNT(DISTINCT {qc})::float AS distincts,
                MIN({qc}) AS min_v,
                MAX({qc}) AS max_v,
                NULL::float AS avg_v,
                NULL::float AS stddev_v
            FROM {qt}{where}
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            total, nulls, distincts, min_v, max_v, avg_v, stddev_v = cur.fetchone()
            return {
                "row_count": int((total or 0)),
                "null_count": int((nulls or 0)),
                "distinct_count": int((distincts or 0)),
                "min_value": None if min_v is None else str(min_v),
                "max_value": None if max_v is None else str(max_v),
                "avg_value": None if avg_v is None else float(avg_v) if avg_v is not None else None,
                "stddev_value": None if stddev_v is None else float(stddev_v) if stddev_v is not None else None,
            }
