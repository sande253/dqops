"""
DQOps Data Quality Sensor.

Airflow sensor that waits until data quality checks meet a threshold.
"""

import logging
from typing import Union

try:
    from airflow.sensors.base import BaseSensorOperator
    from airflow.utils.context import Context
    AIRFLOW_AVAILABLE = True
except ImportError:
    class BaseSensorOperator:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            self.task_id = kwargs.get("task_id", "unknown")
    Context = dict
    AIRFLOW_AVAILABLE = False

from httpx import ReadTimeout

from dqops.airflow.common.tools.client_creator import create_client
from dqops.airflow.common.tools.url_resolver import extract_base_url
from dqops.client.types import UNSET, Unset


class DqopsDataQualitySensor(BaseSensorOperator):
    """
    Sensor that waits until data quality checks pass a threshold.

    This sensor monitors the data quality status of a table and
    returns True when the quality meets the specified threshold.

    Example usage:
        wait_for_quality = DqopsDataQualitySensor(
            task_id='wait_for_quality',
            connection_name='production_db',
            schema_name='public',
            table_name='orders',
            min_severity='warning',
            poke_interval=60
        )
    """

    template_fields = ('connection_name', 'schema_name', 'table_name')

    def __init__(
        self,
        *,
        connection_name: str,
        schema_name: str,
        table_name: str,
        base_url: str = "http://localhost:8888/",
        min_severity: str = "warning",
        check_type: Union[Unset, None, str] = UNSET,
        category: Union[Unset, None, str] = UNSET,
        poke_interval: float = 60.0,
        timeout: float = 3600.0,
        mode: str = "poke",
        **kwargs
    ):
        """
        Initialize the data quality sensor.

        Parameters
        ----------
        connection_name : str
            The connection name in DQOps.
        schema_name : str
            The schema name.
        table_name : str
            The table name.
        base_url : str
            The base URL of the DQOps server.
        min_severity : str
            Minimum acceptable severity level: 'valid', 'warning', 'error', 'fatal'.
        check_type : Union[Unset, None, str]
            Filter by check type: 'profiling', 'monitoring', 'partitioned'.
        category : Union[Unset, None, str]
            Filter by check category: 'nulls', 'volume', etc.
        poke_interval : float
            Time in seconds between status checks.
        timeout : float
            Total time in seconds to wait.
        mode : str
            How the sensor operates: 'poke' or 'reschedule'.
        """
        if AIRFLOW_AVAILABLE:
            super().__init__(
                poke_interval=poke_interval,
                timeout=timeout,
                mode=mode,
                **kwargs
            )
        else:
            super().__init__(**kwargs)

        self.connection_name = connection_name
        self.schema_name = schema_name
        self.table_name = table_name
        self.base_url = extract_base_url(base_url)
        self.min_severity = min_severity.lower()
        self.check_type = check_type
        self.category = category

        # Map severity to numeric values
        self._severity_map = {
            'valid': 0,
            'warning': 1,
            'error': 2,
            'fatal': 3,
            'execution_error': 4
        }

    def poke(self, context) -> bool:
        """
        Check if data quality meets threshold.

        Returns
        -------
        bool
            True if data quality meets threshold, False otherwise.
        """
        client = create_client(base_url=self.base_url)

        try:
            from dqops.client.api.check_results.get_table_data_quality_status import sync_detailed

            response = sync_detailed(
                connection_name=self.connection_name,
                schema_name=self.schema_name,
                table_name=self.table_name,
                client=client
            )

            if response.status_code == 200:
                status = response.parsed
                if status and status.current_severity:
                    current_severity = str(status.current_severity).lower()
                    current_value = self._severity_map.get(current_severity, 4)
                    threshold_value = self._severity_map.get(self.min_severity, 1)

                    logging.info(
                        f"Table {self.connection_name}.{self.schema_name}.{self.table_name} "
                        f"severity: {current_severity} (threshold: {self.min_severity})"
                    )

                    # Return True if severity is below or equal to threshold
                    return current_value <= threshold_value

                # No severity means no issues
                logging.info(
                    f"Table {self.connection_name}.{self.schema_name}.{self.table_name} "
                    f"has no quality issues"
                )
                return True

            logging.warning(f"Failed to get table status: HTTP {response.status_code}")
            return False

        except ReadTimeout:
            logging.warning("Timeout while checking data quality status")
            return False
        except ImportError:
            logging.warning("DQOps client API not available")
            return False
        except Exception as e:
            logging.error(f"Error checking data quality status: {e}")
            return False

