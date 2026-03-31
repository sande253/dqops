from .base import SQLConnector, ConnectorError, parse_schema_table
from .postgres import PostgresConnector
from .mysql import MySQLConnector
from .mssql import MSSQLConnector
from .snowflake import SnowflakeConnector
from .redshift import RedshiftConnector
from .bigquery import BigQueryConnector
from .clickhouse import ClickHouseConnector
from .databricks import DatabricksConnector
from .duckdb_connector import DuckDBConnector
from .mariadb import MariaDBConnector
from .oracle import OracleConnector
from .trino import TrinoConnector
from .hana import HanaConnector
from .db2 import DB2Connector
from .presto import PrestoConnector
from .spark import SparkConnector
from .questdb import QuestDBConnector
from .teradata import TeradataConnector
from .singlestore import SingleStoreConnector

CONNECTOR_MAP = {
    # PostgreSQL
    "postgresql": PostgresConnector,
    "postgres": PostgresConnector,
    # MySQL
    "mysql": MySQLConnector,
    # SQL Server
    "mssql": MSSQLConnector,
    "sqlserver": MSSQLConnector,
    "sql_server": MSSQLConnector,
    # Snowflake
    "snowflake": SnowflakeConnector,
    # Redshift
    "redshift": RedshiftConnector,
    # BigQuery
    "bigquery": BigQueryConnector,
    # ClickHouse
    "clickhouse": ClickHouseConnector,
    # Databricks
    "databricks": DatabricksConnector,
    # DuckDB
    "duckdb": DuckDBConnector,
    # MariaDB
    "mariadb": MariaDBConnector,
    # Oracle
    "oracle": OracleConnector,
    # Trino (also covers AWS Athena via Trino engine)
    "trino": TrinoConnector,
    "athena": TrinoConnector,
    "aws_athena": TrinoConnector,
    # SAP HANA
    "hana": HanaConnector,
    "sap_hana": HanaConnector,
    # IBM DB2
    "db2": DB2Connector,
    "ibm_db2": DB2Connector,
    # Presto
    "presto": PrestoConnector,
    # Spark / PySpark / Databricks SQL
    "spark": SparkConnector,
    "pyspark": SparkConnector,
    "apache_spark": SparkConnector,
    # QuestDB
    "questdb": QuestDBConnector,
    # Teradata
    "teradata": TeradataConnector,
    # SingleStoreDB (formerly MemSQL)
    "singlestore": SingleStoreConnector,
    "singlestoredb": SingleStoreConnector,
    "memsql": SingleStoreConnector,
    "single_store": SingleStoreConnector,
}

__all__ = [
    "SQLConnector", "ConnectorError", "parse_schema_table",
    "PostgresConnector", "MySQLConnector", "MSSQLConnector",
    "SnowflakeConnector", "RedshiftConnector", "BigQueryConnector",
    "ClickHouseConnector", "DatabricksConnector", "DuckDBConnector",
    "MariaDBConnector", "OracleConnector", "TrinoConnector",
    "HanaConnector", "DB2Connector", "PrestoConnector",
    "SparkConnector", "QuestDBConnector", "TeradataConnector",
    "SingleStoreConnector",
    "CONNECTOR_MAP",
]
