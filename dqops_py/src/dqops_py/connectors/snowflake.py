from __future__ import annotations

from typing import Optional

try:
    import snowflake.connector  # type: ignore
except Exception:  # pragma: no cover - optional
    snowflake = None  # type: ignore

from .base import SQLConnector, ConnectorError


class SnowflakeConnector(SQLConnector):
    def __init__(
        self,
        account: str,
        user: str,
        password: str,
        database: Optional[str] = None,
        warehouse: Optional[str] = None,
        role: Optional[str] = None,
    ):
        self._account = account
        self._user = user
        self._password = password
        self._database = database
        self._warehouse = warehouse
        self._role = role

    def _conn(self):
        try:
            return snowflake.connector.connect(  # type: ignore[attr-defined]
                account=self._account,
                user=self._user,
                password=self._password,
                database=self._database,
                warehouse=self._warehouse,
                role=self._role,
                autocommit=True,
            )
        except Exception as ex:  # pragma: no cover
            raise ConnectorError(f"Snowflake connection error: {ex}")

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        sql = f"SELECT COUNT(*) FROM \"{db}\".INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch.upper(), table.upper()))
            return int(cur.fetchone()[0]) > 0

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD('day', -{int(since_days)}, CURRENT_TIMESTAMP())"
        sql = f"SELECT COUNT(*) FROM {qt}{where}"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD('day', -{int(since_days)}, CURRENT_TIMESTAMP())"
        sql = f"""
            WITH grp AS (
                SELECT {qc} AS v, COUNT(*) cnt FROM {qt}{where} GROUP BY {qc}
            ),
            agg AS (
                SELECT SUM(cnt) AS total, SUM(CASE WHEN cnt > 1 THEN cnt ELSE 0 END) AS dups FROM grp
            )
            SELECT IFF(total = 0, 0.0, (dups::FLOAT / total::FLOAT) * 100.0) FROM agg
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        placeholders = ",".join(["%s"] * len(accepted_values))
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::FLOAT AS total,
                       SUM(IFF({qc} IN ({placeholders}), 1, 0))::FLOAT AS valid
                FROM {qt}
            )
            SELECT IFF(total = 0, 0.0, ((total - valid) / total) * 100.0) FROM base
        """
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= DATEADD('day', -{int(since_days)}, CURRENT_TIMESTAMP())")
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, accepted_values)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::FLOAT AS total,
                       SUM(IFF(REGEXP_LIKE({qc}, %s), 1, 0))::FLOAT AS valid
                FROM {qt}
            )
            SELECT IFF(total = 0, 0.0, ((total - valid) / total) * 100.0) FROM base
        """
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= DATEADD('day', -{int(since_days)}, CURRENT_TIMESTAMP())")
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (pattern,))
            val = cur.fetchone()[0]
            return float(val or 0.0)

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = (schema or "PUBLIC").upper()
        sql = f"SELECT COUNT(*) FROM \"{db}\".INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table.upper(), column.upper()))
            return int(cur.fetchone()[0]) > 0

    def null_percent(self, schema: Optional[str], table: str, column: str) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::FLOAT AS total,
                       SUM(IFF({qc} IS NULL, 1, 0))::FLOAT AS nulls
                FROM {qt}
            )
            SELECT IFF(total = 0, 0.0, (nulls / total) * 100.0) FROM base
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = (schema or "PUBLIC").upper()
        sql = f"SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, ORDINAL_POSITION FROM \"{db}\".INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION"
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, (sch, table.upper()))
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
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = (schema or "PUBLIC").upper()
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" WHERE {qp} >= DATEADD('day', -{int(since_days)}, CURRENT_TIMESTAMP())"
        sql = f"""
            SELECT 
                COUNT(*)::FLOAT AS total,
                SUM(IFF({qc} IS NULL, 1, 0))::FLOAT AS nulls,
                COUNT(DISTINCT {qc})::FLOAT AS distincts,
                MIN({qc}) AS min_v,
                MAX({qc}) AS max_v,
                AVG(TRY_TO_NUMBER({qc})) AS avg_v,
                STDDEV(TRY_TO_NUMBER({qc})) AS stddev_v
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
                "avg_value": None if avg_v is None else float(avg_v),
                "stddev_value": None if stddev_v is None else float(stddev_v),
            }

    def value_out_of_range_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        min_value: Optional[float],
        max_value: Optional[float],
    ) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        conds = []
        params = []
        if min_value is not None:
            conds.append(f"{qc} < ?")
            params.append(min_value)
        if max_value is not None:
            conds.append(f"{qc} > ?")
            params.append(max_value)
        where = " OR ".join(conds) or "FALSE"
        sql = f"""
            WITH base AS (
                SELECT COUNT(*)::FLOAT AS total,
                       SUM(IFF({where}, 1, 0))::FLOAT AS invalid
                FROM {qt}
            )
            SELECT IFF(total = 0, 0.0, (invalid / total) * 100.0) FROM base
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql, params)
            val = cur.fetchone()[0]
            return float(val or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        db = self._database
        if not db:
            raise ConnectorError("Snowflake 'database' must be configured")
        sch = schema or "PUBLIC"
        qt = f'"{db}"."{sch}"."{table}"'
        qc = f'"{column}"'
        sql = f"""
            SELECT COALESCE(DATEDIFF('hour', MAX({qc}), CURRENT_TIMESTAMP()), 1e9)
            FROM {qt}
        """
        with self._conn() as c:
            cur = c.cursor()
            cur.execute(sql)
            val = cur.fetchone()[0]
            return float(val or 0.0)
