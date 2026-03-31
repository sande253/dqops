from __future__ import annotations

from typing import Any, Protocol, Optional


class SQLConnector(Protocol):
    """Protocol for database connectors used by the checks engine."""

    def table_exists(self, schema: Optional[str], table: str) -> bool: ...

    def count_rows(self, schema: Optional[str], table: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> int: ...

    def duplicates_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float: ...

    def accepted_values_invalid_percent(
        self, schema: Optional[str], table: str, column: str, accepted_values: list[str], partition_column: Optional[str] = None, since_days: Optional[int] = None
    ) -> float: ...

    def regex_invalid_percent(
        self, schema: Optional[str], table: str, column: str, pattern: str, partition_column: Optional[str] = None, since_days: Optional[int] = None
    ) -> float: ...

    # Additional checks
    def column_exists(self, schema: Optional[str], table: str, column: str) -> bool: ...

    def null_percent(self, schema: Optional[str], table: str, column: str, partition_column: Optional[str] = None, since_days: Optional[int] = None) -> float: ...

    def value_out_of_range_percent(
        self, schema: Optional[str], table: str, column: str, min_value: Optional[float], max_value: Optional[float], partition_column: Optional[str] = None, since_days: Optional[int] = None
    ) -> float: ...

    def max_timestamp_age_hours(self, schema: Optional[str], table: str, column: str) -> float: ...

    # Metadata / statistics helpers (optional per connector)
    def list_columns(self, schema: Optional[str], table: str) -> list[dict]: ...

    def column_stats(
        self,
        schema: Optional[str],
        table: str,
        column: str,
        partition_column: Optional[str] = None,
        since_days: Optional[int] = None,
    ) -> dict: ...


class ConnectorError(Exception):
    pass


def parse_schema_table(full_table_name: str) -> tuple[Optional[str], str]:
    if "." in full_table_name:
        s, t = full_table_name.split(".", 1)
        return s, t
    return None, full_table_name
