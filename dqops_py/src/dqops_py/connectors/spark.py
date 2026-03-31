"""Apache Spark connector using PySpark."""
from __future__ import annotations
from typing import Optional
from .base import ConnectorError


class SparkConnector:
    def __init__(self, spark_master: str = "local[*]", app_name: str = "DQOps",
                 warehouse_dir: str = "", extra_configs: dict = None, **kwargs):
        self.spark_master = spark_master
        self.app_name = app_name
        self.warehouse_dir = warehouse_dir
        self.extra_configs = extra_configs or {}
        self._spark = None

    def _get_spark(self):
        if self._spark is None:
            try:
                from pyspark.sql import SparkSession  # type: ignore
                builder = SparkSession.builder.master(self.spark_master).appName(self.app_name)
                if self.warehouse_dir:
                    builder = builder.config("spark.sql.warehouse.dir", self.warehouse_dir)
                for k, v in self.extra_configs.items():
                    builder = builder.config(k, v)
                self._spark = builder.getOrCreate()
            except ImportError:
                raise ConnectorError("pyspark package not installed. Run: pip install pyspark")
        return self._spark

    def _qualify(self, schema: Optional[str], table: str) -> str:
        return f"`{schema}`.`{table}`" if schema else f"`{table}`"

    def _count(self, spark, sql: str) -> int:
        return spark.sql(sql).collect()[0][0]

    def table_exists(self, schema: Optional[str], table: str) -> bool:
        spark = self._get_spark()
        try:
            spark.sql(f"SELECT 1 FROM {self._qualify(schema, table)} LIMIT 1")
            return True
        except Exception:
            return False

    def count_rows(self, schema: Optional[str], table: str,
                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        if partition_column and since_days:
            sql = f"SELECT COUNT(*) FROM {tbl} WHERE `{partition_column}` >= date_sub(current_date(), {since_days})"
        else:
            sql = f"SELECT COUNT(*) FROM {tbl}"
        return self._count(spark, sql)

    def duplicates_percent(self, schema: Optional[str], table: str, column: str,
                           partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        sql = f"""
            SELECT SUM(cnt-1)/NULLIF(COUNT(*),0)*100
            FROM (SELECT COUNT(*) cnt FROM {tbl} GROUP BY `{column}`) sub WHERE cnt>1
        """
        val = spark.sql(sql).collect()[0][0]
        return float(val) if val is not None else 0.0

    def accepted_values_invalid_percent(self, schema: Optional[str], table: str, column: str,
                                        accepted_values: list, partition_column: Optional[str] = None,
                                        since_days: Optional[int] = None) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        vals = ",".join([f"'{v}'" for v in accepted_values])
        bad = self._count(spark, f"SELECT COUNT(*) FROM {tbl} WHERE `{column}` NOT IN ({vals})")
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def regex_invalid_percent(self, schema: Optional[str], table: str, column: str,
                              pattern: str, partition_column: Optional[str] = None,
                              since_days: Optional[int] = None) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        bad = self._count(spark, f"SELECT COUNT(*) FROM {tbl} WHERE NOT (`{column}` RLIKE '{pattern}')")
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool:
        cols = self.list_columns(schema, table)
        return any(c["name"].lower() == column.lower() for c in cols)

    def null_percent(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        nulls = self._count(spark, f"SELECT COUNT(*) FROM {tbl} WHERE `{column}` IS NULL")
        total = self.count_rows(schema, table)
        return (nulls / total * 100) if total > 0 else 0.0

    def value_out_of_range_percent(self, schema: Optional[str], table: str, column: str,
                                   min_value: Optional[float], max_value: Optional[float],
                                   partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        conds = []
        if min_value is not None:
            conds.append(f"`{column}` < {min_value}")
        if max_value is not None:
            conds.append(f"`{column}` > {max_value}")
        if not conds:
            return 0.0
        bad = self._count(spark, f"SELECT COUNT(*) FROM {tbl} WHERE {' OR '.join(conds)}")
        total = self.count_rows(schema, table)
        return (bad / total * 100) if total > 0 else 0.0

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        sql = f"SELECT (unix_timestamp() - unix_timestamp(MAX(`{column}`)))/3600.0 FROM {tbl}"
        val = spark.sql(sql).collect()[0][0]
        return float(val) if val is not None else 0.0

    def list_columns(self, schema: Optional[str], table: str) -> list:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        df = spark.sql(f"DESCRIBE {tbl}")
        return [{"name": r["col_name"], "type": r["data_type"]} for r in df.collect() if r["col_name"] and not r["col_name"].startswith("#")]

    def column_stats(self, schema: Optional[str], table: str, column: str,
                     partition_column: Optional[str] = None, since_days: Optional[int] = None) -> dict:
        spark = self._get_spark()
        tbl = self._qualify(schema, table)
        sql = f"SELECT MIN(`{column}`), MAX(`{column}`), AVG(CAST(`{column}` AS DOUBLE)), COUNT(DISTINCT `{column}`), COUNT(*) FROM {tbl}"
        row = spark.sql(sql).collect()[0]
        return {"min": row[0], "max": row[1], "mean": row[2], "distinct_count": row[3], "row_count": row[4]}

    def close(self):
        if self._spark:
            self._spark.stop()
            self._spark = None

