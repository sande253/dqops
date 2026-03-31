"""SingleStoreDB connector.

SingleStoreDB (formerly MemSQL) uses the MySQL wire protocol, so this
connector is a thin subclass of MySQLConnector with adjusted quoting and
a few SingleStore-specific SQL forms.
"""
from __future__ import annotations

from typing import Optional, List

from .mysql import MySQLConnector


class SingleStoreConnector(MySQLConnector):
    """SingleStoreDB connector — extends MySQLConnector (MySQL-wire protocol).

    Connection parameters are identical to MySQL:
        host, user, password, database, port (default 3306).

    Extra optional parameters:
        pipeline_mode (bool) – if True, enable SingleStore pipeline-level
        connection optimisations via session variables.
    """

    def __init__(
        self,
        host: str = "localhost",
        user: str = "root",
        password: str = "",
        database: Optional[str] = None,
        port: int = 3306,
        pipeline_mode: bool = False,
    ):
        super().__init__(host=host, user=user, password=password,
                         database=database, port=port)
        self._pipeline_mode = pipeline_mode
        if pipeline_mode:
            try:
                self._conn().cursor().execute("SET SESSION query_timeout_ms = 0")
            except Exception:
                pass  # non-fatal – best effort

    # ------------------------------------------------------------------
    # SingleStore-specific overrides
    # ------------------------------------------------------------------

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        """SingleStore stores tables in INFORMATION_SCHEMA like MySQL."""
        db = schema or self._database
        sql = ("SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES "
               "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table))
                return int(cur.fetchone()[0]) > 0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        db = schema or self._database
        sql = ("SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
               "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table, column))
                return int(cur.fetchone()[0]) > 0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        db = schema or self._database or ""
        sql = ("SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, ORDINAL_POSITION "
               "FROM INFORMATION_SCHEMA.COLUMNS "
               "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s "
               "ORDER BY ORDINAL_POSITION")
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (db, table))
                return [
                    {
                        "name": r[0],
                        "data_type": r[1],
                        "nullable": (r[2] == "YES"),
                        "ordinal_position": int(r[3]),
                    }
                    for r in cur.fetchall()
                ]

    def column_stats(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> dict:
        """SingleStore supports standard aggregates; reuse MySQL implementation."""
        return super().column_stats(
            schema=schema,
            table=table,
            column=column,
            partition_column=partition_column,
            since_days=since_days,
        )

    def duplicates_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> float:
        """SingleStore-optimised duplicate calculation using a subquery."""
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        where = _since_where_ss(partition_column, since_days)
        sql = (
            f"SELECT (count(*) - count(DISTINCT {qc})) * 100.0 / NULLIF(count(*), 0) "
            f"FROM {qt}{where}"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        accepted_values: list,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> float:
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        where = _since_where_ss(partition_column, since_days)
        placeholders = ", ".join(["%s"] * len(accepted_values))
        sql = (
            f"SELECT SUM(CASE WHEN {qc} NOT IN ({placeholders}) THEN 1 ELSE 0 END) "
            f"* 100.0 / NULLIF(count(*), 0) FROM {qt}{where}"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, accepted_values)
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

    def regex_invalid_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        pattern: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> float:
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        where = _since_where_ss(partition_column, since_days)
        sql = (
            f"SELECT SUM(CASE WHEN CAST({qc} AS CHAR) NOT REGEXP %s THEN 1 ELSE 0 END) "
            f"* 100.0 / NULLIF(count(*), 0) FROM {qt}{where}"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql, (pattern,))
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

    def null_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> float:
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        where = _since_where_ss(partition_column, since_days)
        sql = (
            f"SELECT SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) "
            f"* 100.0 / NULLIF(count(*), 0) FROM {qt}{where}"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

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
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        where = _since_where_ss(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f"{qc} < {min_value}")
        if max_value is not None:
            conds.append(f"{qc} > {max_value}")
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        sql = (
            f"SELECT SUM(CASE WHEN ({oob}) THEN 1 ELSE 0 END) "
            f"* 100.0 / NULLIF(count(*), 0) FROM {qt}{where}"
        )
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(
        self, schema: Optional[str], table: str, column: str
    ) -> float:
        qt = self._tbl(schema, table)
        qc = f"`{column}`"
        sql = f"SELECT TIMESTAMPDIFF(HOUR, max({qc}), NOW()) FROM {qt}"
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                v = cur.fetchone()[0]
                return float(v) if v is not None else 0.0

    def count_rows(
        self,
        schema: Optional[str],
        table: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> int:
        qt = self._tbl(schema, table)
        where = _since_where_ss(partition_column, since_days)
        sql = f"SELECT count(*) FROM {qt}{where}"
        with self._conn() as c:
            with c.cursor() as cur:
                cur.execute(sql)
                return int(cur.fetchone()[0])


def _since_where_ss(
    partition_column: Optional[str], since_days: Optional[int]
) -> str:
    if partition_column and since_days is not None:
        return (
            f" WHERE `{partition_column}` >= "
            f"NOW() - INTERVAL {int(since_days)} DAY"
        )
    return ""

