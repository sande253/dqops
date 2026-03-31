import json
import logging
from typing import Any, Dict, List, Union

try:
    from airflow.models.baseoperator import BaseOperator
    _AIRFLOW_AVAILABLE = True
except ImportError:
    class BaseOperator:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            self.task_id = kwargs.get("task_id", "unknown")
    _AIRFLOW_AVAILABLE = False

from httpx import ReadTimeout

from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
    DqopsJobFailedException,
)
from dqops.airflow.common.tools.client_creator import create_client
from dqops.airflow.common.tools.server_response_verifier import (
    verify_server_response_correctness,
)
from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout
from dqops.airflow.common.tools.timeout.python_client_timeout import (
    handle_python_timeout,
)
from dqops.airflow.common.tools.url_resolver import extract_base_url
from dqops.client import Client
from dqops.client.api.jobs.collect_statistics_on_table import sync_detailed
from dqops.client.models.collect_statistics_queue_job_result import (
    CollectStatisticsQueueJobResult,
)
from dqops.client.models.dqo_job_status import DqoJobStatus
from dqops.client.models.statistics_collector_search_filters import (
    StatisticsCollectorSearchFilters,
)
from dqops.client.models.statistics_collector_target import StatisticsCollectorTarget
from dqops.client.types import UNSET, Response, Unset


class DqopsCollectStatisticsOperator(BaseOperator):
    """
    Airflow operator for collecting DQOps table column statistics.
    """

    def __init__(
        self,
        *,
        connection: Union[Unset, str] = UNSET,
        full_table_name: Union[Unset, str] = UNSET,
        enabled: Union[Unset, bool] = UNSET,
        labels: Union[Unset, List[str]] = UNSET,
        column_names: Union[Unset, List[str]] = UNSET,
        sensor_name: Union[Unset, str] = UNSET,
        target: Union[Unset, StatisticsCollectorTarget] = UNSET,
        base_url: str = "http://localhost:8888/",
        job_business_key: Union[Unset, None, str] = UNSET,
        wait_timeout: Union[Unset, None, int] = UNSET,
        fail_on_timeout: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.connection: Union[Unset, str] = connection
        self.full_table_name: Union[Unset, str] = full_table_name
        self.enabled: Union[Unset, bool] = enabled
        self.labels: Union[Unset, List[str]] = labels
        self.column_names: Union[Unset, List[str]] = column_names
        self.sensor_name: Union[Unset, str] = sensor_name
        self.target: Union[Unset, StatisticsCollectorTarget] = target
        self.base_url: str = extract_base_url(base_url)
        self.job_business_key: Union[Unset, None, str] = job_business_key
        self.wait_timeout: Union[Unset, None, int] = wait_timeout
        self.fail_on_timeout: bool = fail_on_timeout

    def execute(self, context: Dict[str, Any]) -> Union[Dict[str, Any], None]:
        client: Client = create_client(
            base_url=self.base_url, wait_timeout=self.wait_timeout
        )

        search_filters: StatisticsCollectorSearchFilters = StatisticsCollectorSearchFilters(
            connection=self.connection,
            full_table_name=self.full_table_name,
            enabled=self.enabled,
            labels=self.labels,
            column_names=self.column_names,
            sensor_name=self.sensor_name,
            target=self.target,
        )

        try:
            response: Response[CollectStatisticsQueueJobResult] = sync_detailed(
                client=client,
                json_body=search_filters,
                job_business_key=self.job_business_key,
                wait=True,
                wait_timeout=self.wait_timeout,
            )
        except ReadTimeout as exception:
            handle_python_timeout(exception, self.fail_on_timeout)
            return None

        verify_server_response_correctness(response)

        job_result: CollectStatisticsQueueJobResult = (
            CollectStatisticsQueueJobResult.from_dict(
                json.loads(response.content.decode("utf-8"))
            )
        )
        logging.info(job_result.to_dict())

        if job_result.status == DqoJobStatus.FAILED:
            raise DqopsJobFailedException(context["ti"], job_result.to_dict())

        if job_result.status == DqoJobStatus.RUNNING:
            handle_dqo_timeout(
                self.fail_on_timeout,
                ti=context["ti"],
                return_value=job_result.to_dict(),
            )
            return None

        return job_result.to_dict()
