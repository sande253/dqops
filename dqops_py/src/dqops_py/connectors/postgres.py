from __future__ import annotations

from typing import Optional

import psycopg2
import psycopg2.extras

from .base import SQLConnector


class PostgresConnector(SQLConnector):
    def __init__(self, dsn: str):
        self._dsn = dsn

    def _conn(self):
        return psycopg2.connect(self._dsn)

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        schema = schema or "public"
        sql = """
        select exists(
            select 1 from information_schema.tables
            where table_schema = %s and table_name = %s
        )
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, (schema, table))
            return bool(cur.fetchone()[0])

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        where = ""
        if partition_column and since_days is not None:
            qc = f'"{partition_column}"'
            where = f" where {qc} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        sql = f"select count(*) from {qt}{where}"
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql)
            return int(cur.fetchone()[0])

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        sql = f"""
            with grp as (
                select {qc} as v, count(*) cnt from {qt}{where} group by {qc}
            ),
            agg as (
                select sum(cnt) as total, sum(case when cnt > 1 then cnt else 0 end) as dups from grp
            )
            select case when total = 0 then 0.0 else (dups::float / total::float) * 100.0 end from agg
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql)
            return float(cur.fetchone()[0] or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        placeholders = ",".join(["%s"] * len(accepted_values))
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        sql = f"""
            with base as (
                select count(*)::float as total,
                       sum(case when {qc} = any(array[{placeholders}]) then 1 else 0 end)::float as valid
                from {qt}{where}
            )
            select case when total = 0 then 0.0 else ((total - valid) / total) * 100.0 end from base
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, accepted_values)
            return float(cur.fetchone()[0] or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        # In Postgres, ~ matches regex
        sql = f"""
            with base as (
                select count(*)::float as total,
                       sum(case when {qc} ~ %s then 1 else 0 end)::float as valid
                from {qt}{where}
            )
            select case when total = 0 then 0.0 else ((total - valid) / total) * 100.0 end from base
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, (pattern,))
            return float(cur.fetchone()[0] or 0.0)

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        schema = schema or "public"
        sql = """
        select exists(
            select 1 from information_schema.columns
            where table_schema = %s and table_name = %s and column_name = %s
        )
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, (schema, table, column))
            return bool(cur.fetchone()[0])

    def null_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        sql = f"""
            with base as (
                select count(*)::float as total,
                       sum(case when {qc} is null then 1 else 0 end)::float as nulls
                from {qt}{where}
            )
            select case when total = 0 then 0.0 else (nulls / total) * 100.0 end from base
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql)
            return float(cur.fetchone()[0] or 0.0)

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
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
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
        time_where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            time_where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        sql = f"""
            with base as (
                select count(*)::float as total,
                       sum(case when {where} then 1 else 0 end)::float as invalid
                from {qt}{time_where}
            )
            select case when total = 0 then 0.0 else (invalid / total) * 100.0 end from base
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, params)
            return float(cur.fetchone()[0] or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        # Use UTC now and compute hours difference; if no timestamp, return a very large number
        sql = f"""
            with mx as (
                select max({qc}) as mx from {qt}
            )
            select coalesce(extract(epoch from ((now() at time zone 'utc') - mx)) / 3600.0, 1e9)
            from mx
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql)
            return float(cur.fetchone()[0] or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        sch = schema or "public"
        sql = """
        select column_name, data_type, is_nullable, ordinal_position
        from information_schema.columns
        where table_schema = %s and table_name = %s
        order by ordinal_position
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql, (sch, table))
            rows = cur.fetchall()
            return [
                {
                    "name": r[0],
                    "data_type": r[1],
                    "nullable": (r[2] == "YES"),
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
        qt = f'"{schema}"."{table}"' if schema else f'"{table}"'
        qc = f'"{column}"'
        time_where = ""
        if partition_column and since_days is not None:
            qp = f'"{partition_column}"'
            time_where = f" where {qp} >= (now() at time zone 'utc') - interval '{int(since_days)} days'"
        # Use FILTER for null_count if available, else case expression
        sql = f"""
            with base as (
                select
                  count(*)::float as total,
                  sum(case when {qc} is null then 1 else 0 end)::float as nulls,
                  count(distinct {qc})::float as distincts,
                  min({qc}) as min_v,
                  max({qc}) as max_v,
                  avg(case when {qc}::text ~ '^[0-9\\.eE+-]+$' then {qc}::numeric else null end) as avg_v,
                  stddev_pop(case when {qc}::text ~ '^[0-9\\.eE+-]+$' then {qc}::numeric else null end) as stddev_v
                from {qt}{time_where}
            )
            select total, nulls, distincts, min_v::text, max_v::text, avg_v::float8, stddev_v::float8 from base
        """
        with self._conn() as c, c.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
            total = float(row[0] or 0.0)
            nulls = float(row[1] or 0.0)
            distincts = float(row[2] or 0.0)
            return {
                "row_count": int(total),
                "null_count": int(nulls),
                "distinct_count": int(distincts),
                "min": row[3],
                "max": row[4],
                "avg": float(row[5]) if row[5] is not None else None,
                "stddev": float(row[6]) if row[6] is not None else None,
            }
