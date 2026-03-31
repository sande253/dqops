"""
DQOps Airflow Table Import Package.

This package contains operators for importing table metadata into DQOps.
"""

try:
    from dqops.airflow.table_import.dqops_table_import_operator import (
        DqopsTableImportOperator,
    )
except ImportError:
    DqopsTableImportOperator = None

__all__ = [
    "DqopsTableImportOperator",
]

