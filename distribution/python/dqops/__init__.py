#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# This file is licensed under the Business Source License 1.1,
# which can be found in the root directory of this repository.
#
# Change Date: This file will be licensed under the Apache License, Version 2.0,
# four (4) years from its last modification date.

"""
DQOps Python Client SDK.

A Python client library for DQOps Data Quality Operations platform.

Subpackages:
- dqops.client: Auto-generated REST API client
- dqops.airflow: Airflow operators for DQOps integration
- dqops.ingestion: Data ingestion utilities (CSV, JSON, Parquet)
- dqops.cli: Command-line interface tools

Example usage:
    from dqops.client import Client
    from dqops.airflow import DqopsRunChecksOperator
    from dqops.ingestion import CSVIngestion
"""

__version__ = "0.1.0"
__author__ = "DQOps Team"
__email__ = "support@dqops.com"

# Expose key modules at package level for convenience
try:
    from dqops.client import Client
except ImportError:
    Client = None

__all__ = [
    "Client",
    "__version__",
]
