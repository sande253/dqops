from __future__ import annotations

from typing import Optional

try:
    import pyodbc  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    pyodbc = None  # lazy error on first connect

from .base import SQLConnector, ConnectorError


class MSSQLConnector(SQLConnector):
    def __init__(self, host: str, user: str, password: str, database: Optional[str] = None, port: int = 1433, driver: Optional[str] = None):
        self._host = host
        self._user = user
        self._password = password
        self._database = database
        self._port = port
        self._driver = driver or "ODBC Driver 17 for SQL Server"

    def _conn(self):
        if pyodbc is None:
            raise ConnectorError("pyodbc is not installed. Install extra: dqops-py[mssql]")
        parts = [
            f"DRIVER={{{self._driver}}}",
            f"SERVER={self._host},{self._port}",
        ]
        if self._database:
            parts.append(f"DATABASE={self._database}")
        parts.append(f"UID={self._user}")
        parts.append(f"PWD={self._password}")
        conn_str = ";".join(parts)
        return pyodbc.connect(conn_str, autocommit=True)

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        sch = schema or "dbo"
        sql = "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=? AND TABLE_NAME=?"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table))
            return int(cur.fetchone()[0]) > 0

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        where = ""
        if partition_column and since_days is not None:
            qp = f"[{partition_column}]"
            where = f" WHERE {qp} >= DATEADD(DAY, -{int(since_days)}, SYSUTCDATETIME())"
        sql = f"SELECT COUNT(*) FROM {qt}{where}"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        where = ""
        if partition_column and since_days is not None:
            qp = f"[{partition_column}]"
            where = f" WHERE {qp} >= DATEADD(DAY, -{int(since_days)}, SYSUTCDATETIME())"
        sql = f"""
            WITH grp AS (
                SELECT {qc} AS v, COUNT(*) cnt FROM {qt}{where} GROUP BY {qc}
            ),
            agg AS (
                SELECT SUM(cnt) AS total, SUM(CASE WHEN cnt > 1 THEN cnt ELSE 0 END) AS dups FROM grp
            )
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (CAST(dups AS FLOAT) / CAST(total AS FLOAT)) * 100.0 END FROM agg
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        placeholders = ",".join(["?"] * len(accepted_values))
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE ((total - valid) / total) * 100.0 END AS invalid_percent
            FROM (
                SELECT CAST(COUNT(*) AS FLOAT) AS total,
                       CAST(SUM(CASE WHEN {qc} IN ({placeholders}) THEN 1 ELSE 0 END) AS FLOAT) AS valid
                FROM {qt}
            ) AS base
        """
        if partition_column and since_days is not None:
            qp = f"[{partition_column}]"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= DATEADD(DAY, -{int(since_days)}, SYSUTCDATETIME())")
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, accepted_values)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        # T-SQL has LIKE but regex requires CLR or more complex constructs; we declare unsupported for now.
        raise ConnectorError("validity.regex_invalid_percent is not supported on SQL Server in this edition")

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        sch = schema or "dbo"
        sql = "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=? AND TABLE_NAME=? AND COLUMN_NAME=?"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table, column))
            return int(cur.fetchone()[0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str) -> float:
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (nulls / total) * 100.0 END AS pct
            FROM (
                SELECT CAST(COUNT(*) AS FLOAT) AS total,
                       CAST(SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS FLOAT) AS nulls
                FROM {qt}
            ) base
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
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        conds = []
        params = []
        if min_value is not None:
            conds.append(f"{qc} < ?")
            params.append(min_value)
        if max_value is not None:
            conds.append(f"{qc} > ?")
            params.append(max_value)
        where = " OR ".join(conds) or "0=1"
        sql = f"""
            SELECT CASE WHEN total = 0 THEN 0.0 ELSE (invalid / total) * 100.0 END AS pct
            FROM (
                SELECT CAST(COUNT(*) AS FLOAT) AS total,
                       CAST(SUM(CASE WHEN {where} THEN 1 ELSE 0 END) AS FLOAT) AS invalid
                FROM {qt}
            ) base
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, params)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        sql = f"""
            SELECT ISNULL(DATEDIFF(HOUR, MAX({qc}), SYSUTCDATETIME()), 1e9)
            FROM {qt}
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        sch = schema or "dbo"
        sql = (
            "SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, ORDINAL_POSITION "
            "FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION"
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
        sch = schema or "dbo"
        qt = f"[{sch}].[{table}]" if sch else f"[{table}]"
        qc = f"[{column}]"
        where = ""
        if partition_column and since_days is not None:
            qp = f"[{partition_column}]"
            where = f" WHERE {qp} >= DATEADD(DAY, -{int(since_days)}, SYSUTCDATETIME())"
        sql = f"""
            SELECT 
                CAST(COUNT(*) AS BIGINT) AS total,
                CAST(SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS BIGINT) AS nulls,
                CAST(COUNT(DISTINCT {qc}) AS BIGINT) AS distincts,
                MIN({qc}) AS min_v,
                MAX({qc}) AS max_v,
                AVG(TRY_CONVERT(float, {qc})) AS avg_v,
                STDEV(TRY_CONVERT(float, {qc})) AS stddev_v
            FROM {qt}{where}
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            total, nulls, distincts, min_v, max_v, avg_v, stddev_v = cur.fetchone()
            return {
                "row_count": int(total or 0),
                "null_count": int(nulls or 0),
                "distinct_count": int(distincts or 0),
                "min_value": None if min_v is None else str(min_v),
                "max_value": None if max_v is None else str(max_v),
                "avg_value": None if avg_v is None else float(avg_v),
                "stddev_value": None if stddev_v is None else float(stddev_v),
            }
