from __future__ import annotations
from typing import Optional, List
from .base import ConnectorError


class DatabricksConnector:
    """Databricks connector using databricks-sql-connector."""

    def __init__(self, server_hostname: str, http_path: str, access_token: str,
                 catalog: str = "hive_metastore", schema: str = "default"):
        try:
            from databricks import sql as dbsql
        except ImportError:
            raise ConnectorError("databricks-sql-connector not installed. Run: pip install databricks-sql-connector")
        self._con = dbsql.connect(
            server_hostname=server_hostname,
            http_path=http_path,
            access_token=access_token,
            catalog=catalog,
            schema=schema,
        )
        self._catalog = catalog

    def _q(self, sql: str):
        with self._con.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()

    def _tbl(self, schema: Optional[str], table: str) -> str:
        return f"`{schema}`.`{table}`" if schema else f"`{table}`"

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        try:
            self._q(f"SELECT 1 FROM {self._tbl(schema, table)} LIMIT 1")
            return True
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        where = _since_where_spark(partition_column, since_days)
        rows = self._q(f"SELECT count(*) FROM {self._tbl(schema, table)}{where}")
        return int(rows[0][0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        rows = self._q(f"SELECT (count(*) - count(DISTINCT `{column}`)) * 100.0 / NULLIF(count(*), 0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        vals = ", ".join(f"'{v}'" for v in accepted_values)
        rows = self._q(f"SELECT count(*) FILTER (WHERE `{column}` NOT IN ({vals})) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                               pattern: str, partition_column: Optional[str] = None,
                               since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        escaped = pattern.replace("'", "\\'")
        rows = self._q(f"SELECT count(*) FILTER (WHERE NOT (CAST(`{column}` AS STRING) RLIKE '{escaped}')) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        try:
            cols = self.list_columns(schema, table)
            return any(c["name"].lower() == column.lower() for c in cols)
        except Exception:
            return False

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        rows = self._q(f"SELECT count(*) FILTER (WHERE `{column}` IS NULL) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                    min_value: Optional[float], max_value: Optional[float],
                                    partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        conds = []
        if min_value is not None:
            conds.append(f"CAST(`{column}` AS DOUBLE) < {min_value}")
        if max_value is not None:
            conds.append(f"CAST(`{column}` AS DOUBLE) > {max_value}")
        if not conds:
            return 0.0
        oob = " OR ".join(conds)
        rows = self._q(f"SELECT count(*) FILTER (WHERE {oob}) * 100.0 / NULLIF(count(*),0) FROM {tbl}{where}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT (unix_timestamp(now()) - unix_timestamp(max(`{column}`))) / 3600 FROM {tbl}")
        v = rows[0][0]
        return float(v) if v is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> List[dict]:
        rows = self._q(f"DESCRIBE {self._tbl(schema, table)}")
        return [{"name": r[0], "type": r[1]} for r in rows if r[0] and not r[0].startswith("#")]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        tbl = self._tbl(schema, table)
        where = _since_where_spark(partition_column, since_days)
        rows = self._q(f"SELECT count(*), count(*) FILTER (WHERE `{column}` IS NULL), count(DISTINCT `{column}`), min(`{column}`), max(`{column}`), avg(CAST(`{column}` AS DOUBLE)) FROM {tbl}{where}")
        r = rows[0]
        return {"row_count": r[0], "null_count": r[1], "distinct_count": r[2],
                "min": str(r[3]) if r[3] is not None else None,
                "max": str(r[4]) if r[4] is not None else None,
                "avg": float(r[5]) if r[5] is not None else None}

    def numeric_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT avg(CAST(`{column}` AS DOUBLE)), stddev(CAST(`{column}` AS DOUBLE)), percentile_approx(CAST(`{column}` AS DOUBLE), 0.5) FROM {tbl}")
        r = rows[0]
        return {"mean": float(r[0]) if r[0] else None, "stddev": float(r[1]) if r[1] else None,
                "median": float(r[2]) if r[2] else None}

    def string_length_stats(self, schema: Optional[str], table: str, column: str) -> dict:
        tbl = self._tbl(schema, table)
        rows = self._q(f"SELECT min(length(CAST(`{column}` AS STRING))), max(length(CAST(`{column}` AS STRING))), avg(length(CAST(`{column}` AS STRING))) FROM {tbl}")
        r = rows[0]
        return {"min_length": int(r[0]) if r[0] else 0, "max_length": int(r[1]) if r[1] else 0,
                "avg_length": float(r[2]) if r[2] else 0.0}


def _since_where_spark(partition_column: Optional[str], since_days: Optional[int]) -> str:
    if partition_column and since_days:
        return f" WHERE `{partition_column}` >= date_sub(current_timestamp(), {since_days})"
    return ""

