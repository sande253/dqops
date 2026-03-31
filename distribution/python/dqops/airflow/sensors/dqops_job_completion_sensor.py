"""
DQOps Job Completion Sensor.

Airflow sensor that waits for a DQOps job to complete.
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


class DqopsJobCompletionSensor(BaseSensorOperator):
    """
    Sensor that waits for a DQOps job to complete.

    This sensor polls the DQOps API to check if a job has finished
    executing. It supports both Java and Python backends.

    Example usage:
        wait_for_job = DqopsJobCompletionSensor(
            task_id='wait_for_checks',
            job_business_key='my_job_key',
            base_url='http://dqops:8888',
            poke_interval=30,
            timeout=3600
        )
    """

    template_fields = ('job_id', 'job_business_key')

    def __init__(
        self,
        *,
        job_id: Union[Unset, None, str] = UNSET,
        job_business_key: Union[Unset, None, str] = UNSET,
        base_url: str = "http://localhost:8888/",
        api_key: Union[Unset, None, str] = UNSET,
        poke_interval: float = 30.0,
        timeout: float = 3600.0,
        mode: str = "poke",
        soft_fail: bool = False,
        **kwargs
    ):
        """
        Initialize the DQOps job completion sensor.

        Parameters
        ----------
        job_id : Union[Unset, None, str]
            The DQOps job ID to monitor.
        job_business_key : Union[Unset, None, str]
            The business key of the job to monitor.
        base_url : str
            The base URL of the DQOps server.
        api_key : Union[Unset, None, str]
            API key for authentication.
        poke_interval : float
            Time in seconds between status checks.
        timeout : float
            Total time in seconds to wait for the job.
        mode : str
            How the sensor operates: 'poke' or 'reschedule'.
        soft_fail : bool
            If True, mark as skipped on timeout instead of failed.
        """
        if AIRFLOW_AVAILABLE:
            super().__init__(
                poke_interval=poke_interval,
                timeout=timeout,
                mode=mode,
                soft_fail=soft_fail,
                **kwargs
            )
        else:
            super().__init__(**kwargs)

        self.job_id = job_id
        self.job_business_key = job_business_key
        self.base_url = extract_base_url(base_url)
        self.api_key = api_key

    def poke(self, context) -> bool:
        """
        Check if the job has completed.

        Returns
        -------
        bool
            True if the job has completed, False otherwise.
        """
        client = create_client(base_url=self.base_url)

        # Determine which ID to use — prefer business key, then job_id
        job_identifier = self.job_business_key if (
            self.job_business_key is not UNSET and self.job_business_key is not None
        ) else (
            self.job_id if (self.job_id is not UNSET and self.job_id is not None) else UNSET
        )

        if job_identifier is UNSET or job_identifier is None:
            # Try to get job ID from XCom
            ti = context.get("task_instance") if isinstance(context, dict) else None
            if ti:
                upstream_tasks = list(getattr(self, 'upstream_task_ids', []))
                if upstream_tasks:
                    upstream_task = upstream_tasks[0]
                    xcom_value = ti.xcom_pull(task_ids=upstream_task, key="return_value")
                    if xcom_value and isinstance(xcom_value, dict):
                        job_identifier = xcom_value.get("jobId", {}).get("jobId")

        if job_identifier is None or job_identifier is UNSET:
            logging.warning("No job ID found to monitor")
            return True

        try:
            from dqops.client.api.jobs.get_job import sync_detailed
            from dqops.client.models.dqo_job_status import DqoJobStatus

            response = sync_detailed(
                job_id=str(job_identifier),
                client=client
            )

            if response.status_code == 200:
                job_status = response.parsed
                if job_status:
                    status = job_status.status
                    logging.info(f"Job {job_identifier} status: {status}")

                    # Check if completed
                    completed_statuses = [
                        DqoJobStatus.FINISHED,
                        DqoJobStatus.FAILED,
                        DqoJobStatus.CANCELLED
                    ]
                    return status in completed_statuses

            return False

        except ReadTimeout:
            logging.warning("Timeout while checking job status")
            return False
        except ImportError:
            logging.warning("DQOps client API not available")
            return False
        except Exception as e:
            logging.error(f"Error checking job status: {e}")
            return False

