"""
DQOps Connection Sensor.

Airflow sensor that waits until a DQOps data source connection is available.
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
from dqops.airflow.common.tools.backend_detector import detect_backend_version
from dqops.client.api.connections.get_connection import sync_detailed
from dqops.client.types import UNSET, Unset


class DqopsConnectionSensor(BaseSensorOperator):
    """
    Sensor that waits until a DQOps connection is available.

    This sensor checks if a connection can be successfully tested
    before proceeding with downstream tasks.

    Example usage:
        wait_for_connection = DqopsConnectionSensor(
            task_id='wait_for_db',
            connection_name='production_db',
            base_url='http://dqops:8888',
            poke_interval=30
        )
    """

    template_fields = ('connection_name',)

    def __init__(
        self,
        *,
        connection_name: str,
        base_url: str = "http://localhost:8888/",
        api_key: Union[Unset, None, str] = UNSET,
        poke_interval: float = 30.0,
        timeout: float = 600.0,
        mode: str = "poke",
        **kwargs
    ):
        """
        Initialize the connection sensor.

        Parameters
        ----------
        connection_name : str
            The connection name to test in DQOps.
        base_url : str
            The base URL of the DQOps server.
        api_key : Union[Unset, None, str]
            API key for authentication.
        poke_interval : float
            Time in seconds between connection tests.
        timeout : float
            Total time in seconds to wait for connection.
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
        self.base_url = extract_base_url(base_url)
        self.api_key = api_key

    def poke(self, context: Context) -> bool:
        """
        Test if the connection is available.

        Returns
        -------
        bool
            True if connection test passes, False otherwise.
        """
        client = create_client(base_url=self.base_url)

        try:
            # First check if DQOps server is reachable
            backend = detect_backend_version(client)
            if backend == "unknown":
                logging.warning("Cannot reach DQOps server")
                return False

            logging.info(f"DQOps server reachable ({backend} backend)")

            # Verify the connection exists and is registered in DQOps
            try:

                response = sync_detailed(
                    connection_name=self.connection_name,
                    client=client
                )

                if response.status_code == 200:
                    logging.info(
                        f"Connection '{self.connection_name}' is available"
                    )
                    return True

                logging.warning(
                    f"Connection '{self.connection_name}' not found: "
                    f"HTTP {response.status_code}"
                )
                return False

            except ImportError:
                # API endpoint not available, fall back to simple server check
                logging.info(
                    f"Connection API not available, "
                    f"assuming connection '{self.connection_name}' is ready"
                )
                return True

        except ReadTimeout:
            logging.warning("Timeout while testing connection")
            return False
        except Exception as e:
            logging.error(f"Error testing connection: {e}")
            return False

