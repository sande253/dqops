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

from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
    DqopsDataQualityIssueDetectedException,
)
from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
    DqopsJobFailedException,
)
from dqops.airflow.common.tools.client_creator import create_client
from dqops.airflow.common.tools.rule_severity_level_utility import (
    get_severity_value_from_rule_severity,
)
from dqops.airflow.common.tools.server_response_verifier import (
    verify_server_response_correctness,
)
from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout
from dqops.airflow.common.tools.timeout.python_client_timeout import (
    handle_python_timeout,
)
from dqops.airflow.common.tools.url_resolver import extract_base_url
from dqops.client import Client
from dqops.client.api.jobs.run_checks import sync_detailed
from dqops.client.models.check_search_filters import CheckSearchFilters
from dqops.client.models.check_target import CheckTarget
from dqops.client.models.check_time_scale import CheckTimeScale
from dqops.client.models.check_type import CheckType
from dqops.client.models.dqo_job_status import DqoJobStatus
from dqops.client.models.rule_severity_level import RuleSeverityLevel
from dqops.client.models.run_checks_parameters import RunChecksParameters
from dqops.client.models.run_checks_queue_job_result import RunChecksQueueJobResult
from dqops.client.types import UNSET, Response, Unset


class DqopsRunChecksOperator(BaseOperator):
    """
    Airflow run checks operator for execution of the DQOps sensors.
    """

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:8888/",
        job_business_key: Union[Unset, None, str] = UNSET,
        api_key: Union[Unset, str] = UNSET,
        connection: Union[Unset, str] = UNSET,
        full_table_name: Union[Unset, str] = UNSET,
        enabled: Union[Unset, bool] = UNSET,
        tags: Union[Unset, List[str]] = UNSET,
        labels: Union[Unset, List[str]] = UNSET,
        column: Union[Unset, str] = UNSET,
        column_data_type: Union[Unset, str] = UNSET,
        column_nullable: Union[Unset, bool] = UNSET,
        check_target: Union[Unset, CheckTarget] = UNSET,
        check_type: Union[Unset, CheckType] = UNSET,
        time_scale: Union[Unset, CheckTimeScale] = UNSET,
        check_category: Union[Unset, str] = UNSET,
        table_comparison_name: Union[Unset, str] = UNSET,
        check_name: Union[Unset, str] = UNSET,
        sensor_name: Union[Unset, str] = UNSET,
        wait_timeout: Union[Unset, int] = UNSET,
        fail_on_timeout: bool = True,
        fail_at_severity: RuleSeverityLevel = RuleSeverityLevel.FATAL,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.base_url: str = extract_base_url(base_url)
        self.job_business_key: Union[Unset, None, str] = job_business_key
        self.api_key: Union[Unset, str] = api_key
        self.connection: Union[Unset, str] = connection
        self.full_table_name: Union[Unset, str] = full_table_name
        self.enabled: Union[Unset, bool] = enabled
        self.tags: Union[Unset, List[str]] = tags
        self.labels: Union[Unset, List[str]] = labels
        self.column: Union[Unset, str] = column
        self.column_data_type: Union[Unset, str] = column_data_type
        self.column_nullable: Union[Unset, bool] = column_nullable
        self.check_target: Union[Unset, CheckTarget] = check_target
        self.check_type: Union[Unset, CheckType] = check_type
        self.time_scale: Union[Unset, CheckTimeScale] = time_scale
        self.check_category: Union[Unset, str] = check_category
        self.table_comparison_name: Union[Unset, str] = table_comparison_name
        self.check_name: Union[Unset, str] = check_name
        self.sensor_name: Union[Unset, str] = sensor_name
        self.wait_timeout: Union[Unset, int] = wait_timeout
        self.fail_on_timeout: bool = fail_on_timeout
        self.fail_at_severity: RuleSeverityLevel = fail_at_severity

    def execute(self, context: Dict[str, Any]) -> Union[Dict[str, Any], None]:
        filters: CheckSearchFilters = CheckSearchFilters(
            connection=self.connection,
            full_table_name=self.full_table_name,
            enabled=self.enabled,
            tags=self.tags,
            labels=self.labels,
            column=self.column,
            column_data_type=self.column_data_type,
            column_nullable=self.column_nullable,
            check_target=self.check_target,
            check_type=self.check_type,
            time_scale=self.time_scale,
            check_category=self.check_category,
            table_comparison_name=self.table_comparison_name,
            check_name=self.check_name,
            sensor_name=self.sensor_name,
        )
        params: RunChecksParameters = RunChecksParameters(check_search_filters=filters)

        client: Client = create_client(
            base_url=self.base_url, wait_timeout=self.wait_timeout
        )

        try:
            response: Response[RunChecksQueueJobResult] = sync_detailed(
                client=client,
                json_body=params,
                job_business_key=self.job_business_key,
                wait=True,
                wait_timeout=self.wait_timeout,
            )
        except ReadTimeout as exception:
            handle_python_timeout(exception, self.fail_on_timeout)
            return None

        verify_server_response_correctness(response)

        job_result: RunChecksQueueJobResult = RunChecksQueueJobResult.from_dict(
            json.loads(response.content.decode("utf-8"))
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

        if (
            job_result.result is not None
            and job_result.result.highest_severity is not None
            and get_severity_value_from_rule_severity(
                job_result.result.highest_severity
            )
            >= get_severity_value_from_rule_severity(self.fail_at_severity)
            and job_result.status != DqoJobStatus.CANCELLED
        ):
            raise DqopsDataQualityIssueDetectedException(
                context["ti"], job_result.to_dict()
            )

        return job_result.to_dict()
