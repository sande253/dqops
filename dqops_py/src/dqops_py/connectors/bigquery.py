from __future__ import annotations

from typing import Optional

try:
    from google.cloud import bigquery  # type: ignore
    from google.api_core.exceptions import NotFound  # type: ignore
except Exception:  # pragma: no cover - optional
    bigquery = None  # type: ignore
    NotFound = Exception  # type: ignore

from .base import SQLConnector, ConnectorError


class BigQueryConnector(SQLConnector):
    def __init__(self, project: Optional[str] = None, location: Optional[str] = None, default_dataset: Optional[str] = None):
        self._project = project
        self._location = location
        self._default_dataset = default_dataset

    def _client(self):
        if bigquery is None:
            raise ConnectorError("google-cloud-bigquery is not installed. Install extra: dqops-py[bigquery]")
        return bigquery.Client(project=self._project, location=self._location)

    def _full_table(self, schema: Optional[str], table: str) -> tuple[str, str, str]:
        # Returns (project, dataset, table)
        project = self._project or self._client().project
        dataset = schema or self._default_dataset
        if "." in table:  # user passed dataset.table (or project.dataset.table)
            parts = table.split(".")
            if len(parts) == 2:
                dataset, table = parts[0], parts[1]
            elif len(parts) == 3:
                project, dataset, table = parts[0], parts[1], parts[2]
        if not dataset:
            raise ConnectorError("BigQuery dataset (schema) was not provided in filters or connection config")
        return project, dataset, table

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        client = self._client()
        project, dataset, table = self._full_table(schema, table)
        try:
            client.get_table(f"{project}.{dataset}.{table}")
            return True
        except NotFound:
            return False

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        client = self._client()
        project, dataset, table = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table}`"
        where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            where = f" WHERE {qp} >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(since_days)} DAY)"
        sql = f"SELECT COUNT(*) AS c FROM {qt}{where}"
        job = client.query(sql)
        res = list(job.result())
        return int(res[0][0]) if res else 0

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        client = self._client()
        project, dataset, table = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table}`"
        qc = f"`{column}`"
        where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            where = f" WHERE {qp} >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(since_days)} DAY)"
        sql = f"""
            WITH grp AS (
                SELECT {qc} AS v, COUNT(*) cnt FROM {qt}{where} GROUP BY {qc}
            ),
            agg AS (
                SELECT SUM(cnt) AS total, SUM(CASE WHEN cnt > 1 THEN cnt ELSE 0 END) AS dups FROM grp
            )
            SELECT IF(total = 0, 0.0, (CAST(dups AS FLOAT64) / CAST(total AS FLOAT64)) * 100.0) AS pct FROM agg
        """
        job = client.query(sql)
        res = list(job.result())
        val = res[0][0] if res else 0.0
        return float(val or 0.0)

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        client = self._client()
        project, dataset, table = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table}`"
        qc = f"`{column}`"
        # Build array literal safely
        def _esc(v: str) -> str:
            return v.replace("\\", "\\\\").replace("'", "\\'")

        arr = ",".join([f"'{_esc(v)}'" for v in accepted_values])
        sql = f"""
            WITH base AS (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {qc} IN UNNEST([{arr}]) THEN 1 ELSE 0 END) AS valid
                FROM {qt}
            )
            SELECT IF(total = 0, 0.0, (CAST(total - valid AS FLOAT64) / CAST(total AS FLOAT64)) * 100.0) AS invalid_percent FROM base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(since_days)} DAY)")
        job = client.query(sql)
        res = list(job.result())
        val = res[0][0] if res else 0.0
        return float(val or 0.0)

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        client = self._client()
        project, dataset, table = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table}`"
        qc = f"`{column}`"
        # Use REGEXP_CONTAINS for validity
        # Escape single quotes in pattern
        pat = pattern.replace("\\", "\\\\").replace("'", "\\'")
        sql = f"""
            WITH base AS (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN REGEXP_CONTAINS(CAST({qc} AS STRING), '{pat}') THEN 1 ELSE 0 END) AS valid
                FROM {qt}
            )
            SELECT IF(total = 0, 0.0, (CAST(total - valid AS FLOAT64) / CAST(total AS FLOAT64)) * 100.0) AS invalid_percent FROM base
        """
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            sql = sql.replace(f"FROM {qt}", f"FROM {qt} WHERE {qp} >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(since_days)} DAY)")
        job = client.query(sql)
        res = list(job.result())
        val = res[0][0] if res else 0.0
        return float(val or 0.0)

    # --- Metadata / statistics ---
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]:
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        sql = (
            f"SELECT column_name, data_type, is_nullable, ordinal_position "
            f"FROM `{project}.{dataset}.INFORMATION_SCHEMA.COLUMNS` "
            f"WHERE table_name=@tbl ORDER BY ordinal_position"
        )
        job = client.query(sql, job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("tbl", "STRING", table_name)]
        ))
        result = []
        for row in job.result():
            result.append({
                "column_name": row[0],
                "data_type": row[1],
                "is_nullable": row[2],
                "ordinal_position": int(row[3]),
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
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table_name}`"
        qc = f"`{column}`"
        where = ""
        if partition_column and since_days is not None:
            qp = f"`{partition_column}`"
            where = f" WHERE {qp} >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {int(since_days)} DAY)"
        sql = f"""
            SELECT 
                COUNT(*) AS total,
                SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS nulls,
                COUNT(DISTINCT {qc}) AS distincts,
                MIN({qc}) AS min_v,
                MAX({qc}) AS max_v,
                AVG(SAFE_CAST({qc} AS FLOAT64)) AS avg_v,
                STDDEV(SAFE_CAST({qc} AS FLOAT64)) AS stddev_v
            FROM {qt}{where}
        """
        job = client.query(sql)
        res = list(job.result())
        if not res:
            return {"row_count": 0, "null_count": 0, "distinct_count": 0, "min_value": None, "max_value": None, "avg_value": None, "stddev_value": None}
        row = res[0]
        return {
            "row_count": int(row[0] or 0),
            "null_count": int(row[1] or 0),
            "distinct_count": int(row[2] or 0),
            "min_value": None if row[3] is None else str(row[3]),
            "max_value": None if row[4] is None else str(row[4]),
            "avg_value": None if row[5] is None else float(row[5]),
            "stddev_value": None if row[6] is None else float(row[6]),
        }

    # New checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.INFORMATION_SCHEMA.COLUMNS`"
        # Use upper-case compare to avoid case-sensitivity issues
        sql = (
            f"SELECT COUNT(*) AS c FROM {qt} "
            "WHERE UPPER(table_name) = @t AND UPPER(column_name) = @c"
        )
        job = client.query(sql, job_config=bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("t", "STRING", table_name.upper()),
                bigquery.ScalarQueryParameter("c", "STRING", column.upper()),
            ]
        ))
        res = list(job.result())
        return int(res[0][0]) > 0 if res else False

    def null_percent(self, schema: Optional[str], table: str, column: str) -> float:
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table_name}`"
        qc = f"`{column}`"
        sql = f"""
            SELECT IF(total = 0, 0.0, (CAST(nulls AS FLOAT64) / CAST(total AS FLOAT64)) * 100.0) AS pct
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS nulls
                FROM {qt}
            ) base
        """
        job = client.query(sql)
        res = list(job.result())
        return float((res[0][0] if res else 0.0) or 0.0)

    def value_out_of_range_percent(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        min_value: Optional[float],
        max_value: Optional[float],
    ) -> float:
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table_name}`"
        qc = f"`{column}`"
        conds = []
        if min_value is not None:
            conds.append(f"{qc} < {min_value}")
        if max_value is not None:
            conds.append(f"{qc} > {max_value}")
        where = " OR ".join(conds) or "FALSE"
        sql = f"""
            SELECT IF(total = 0, 0.0, (CAST(invalid AS FLOAT64) / CAST(total AS FLOAT64)) * 100.0) AS pct
            FROM (
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN {where} THEN 1 ELSE 0 END) AS invalid
                FROM {qt}
            ) base
        """
        job = client.query(sql)
        res = list(job.result())
        return float((res[0][0] if res else 0.0) or 0.0)

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        client = self._client()
        project, dataset, table_name = self._full_table(schema, table)
        qt = f"`{project}.{dataset}.{table_name}`"
        qc = f"`{column}`"
        sql = f"""
            SELECT IFNULL(TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), MAX({qc}), HOUR), 1e9) AS age_hours
            FROM {qt}
        """
        job = client.query(sql)
        res = list(job.result())
        return float((res[0][0] if res else 0.0) or 0.0)
