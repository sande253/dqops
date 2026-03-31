import json
import logging
from typing import Any, Dict, Union

try:
    from airflow.models.baseoperator import BaseOperator
    from airflow.models.taskinstance import TaskInstance
    _AIRFLOW_AVAILABLE = True
except ImportError:
    class BaseOperator:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            self.task_id = kwargs.get("task_id", "unknown")
            self.retries = kwargs.get("retries", 0)
    TaskInstance = object
    _AIRFLOW_AVAILABLE = False

from httpx import ReadTimeout

from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
    DqopsDataQualityIssueDetectedException,
)
from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
    DqopsJobFailedException,
)
from dqops.airflow.common.exceptions.dqops_unfinished_job_exception import (
    DqopsUnfinishedJobException,
)
from dqops.airflow.common.tools.client_creator import create_client
from dqops.airflow.common.tools.rule_severity_level_utility import (
    get_severity_value_from_rule_severity,
)
from dqops.airflow.common.tools.server_response_verifier import (
    verify_server_response_correctness,
)
from dqops.airflow.common.tools.timeout.python_client_timeout import (
    handle_python_timeout,
)
from dqops.airflow.common.tools.url_resolver import extract_base_url
from dqops.client import Client
from dqops.client.api.jobs.wait_for_job import sync_detailed
from dqops.client.models.dqo_job_history_entry_model import DqoJobHistoryEntryModel
from dqops.client.models.dqo_job_status import DqoJobStatus
from dqops.client.models.dqo_job_type import DqoJobType
from dqops.client.models.rule_severity_level import RuleSeverityLevel
from dqops.client.models.run_checks_result import RunChecksResult
from dqops.client.types import UNSET, Response, Unset


class DqopsWaitForJobOperator(BaseOperator):
    """
    Airflow operator that waits until a DQOps job has finished.
    Use this operator for long-running jobs to track their status.
    """

    def __init__(
        self,
        *,
        task_id_to_wait_for: Union[Unset, None, str] = UNSET,
        base_url: str = "http://localhost:8888/",
        job_business_key: Union[Unset, None, str] = UNSET,
        wait_timeout: Union[Unset, None, int] = UNSET,
        fail_on_timeout: bool = True,
        fail_at_severity: RuleSeverityLevel = RuleSeverityLevel.FATAL,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.task_id_to_wait_for: Union[Unset, None, str] = task_id_to_wait_for
        self.base_url: str = extract_base_url(base_url)
        self.job_business_key: Union[Unset, None, str] = job_business_key
        self.wait_timeout: Union[Unset, None, int] = wait_timeout
        self.fail_on_timeout: bool = fail_on_timeout
        self.fail_at_severity: RuleSeverityLevel = fail_at_severity

    def execute(self, context: Dict[str, Any]) -> Union[Dict[str, Any], None]:
        client: Client = create_client(
            base_url=self.base_url, wait_timeout=self.wait_timeout
        )

        try:
            job_id: str = self._gather_job_id(context)
            logging.info("Job id to be tracked: " + job_id)

            response: Response[DqoJobHistoryEntryModel] = sync_detailed(
                job_id=job_id,
                client=client,
                wait_timeout=self.wait_timeout,
            )
        except ReadTimeout as exception:
            handle_python_timeout(exception, self.fail_on_timeout)
            return None

        verify_server_response_correctness(response)

        json_response = json.loads(response.content.decode("utf-8"))
        logging.info(json_response)

        job_result: DqoJobHistoryEntryModel = DqoJobHistoryEntryModel.from_dict(
            json_response
        )

        if job_result.status in (
            DqoJobStatus.RUNNING,
            DqoJobStatus.WAITING,
            DqoJobStatus.QUEUED,
        ):
            raise DqopsUnfinishedJobException()

        if job_result.status == DqoJobStatus.FAILED:
            self.retries = 0
            raise DqopsJobFailedException(context["ti"], job_result.to_dict())

        # Check run-checks result severity only when the job type is RUN_CHECKS
        if job_result.job_type == DqoJobType.RUN_CHECKS:
            run_check_result: Union[RunChecksResult, None] = None
            params = job_result.parameters
            if (
                params is not None
                and not isinstance(params, Unset)
                and params.run_checks_parameters is not None
                and not isinstance(params.run_checks_parameters, Unset)
            ):
                run_check_result = (
                    params.run_checks_parameters.run_checks_result
                )

            if (
                run_check_result is not None
                and not isinstance(run_check_result, Unset)
                and run_check_result.highest_severity is not None
                and not isinstance(run_check_result.highest_severity, Unset)
                and get_severity_value_from_rule_severity(run_check_result.highest_severity)
                >= get_severity_value_from_rule_severity(self.fail_at_severity)
            ):
                self.retries = 0
                raise DqopsDataQualityIssueDetectedException(
                    context["ti"], job_result.to_dict()
                )

        return job_result.to_dict()

    def _gather_job_id(self, context: Dict[str, Any]) -> str:
        """
        Resolves the DQOps job ID to track.

        Precedence:
        1. job_business_key (if set)
        2. XCom return_value from task_id_to_wait_for (or upstream task)
        """
        # Prefer explicit business key
        if self.job_business_key is not UNSET and self.job_business_key is not None:
            return str(self.job_business_key)

        # Determine which upstream task to pull XCom from
        if self.task_id_to_wait_for is not UNSET and self.task_id_to_wait_for is not None:
            task_to_track: str = self.task_id_to_wait_for
        else:
            task_to_track = next(iter(context["task"].upstream_task_ids))

        ti: TaskInstance = context.get("task_instance")
        xcom_job_result: dict = ti.xcom_pull(
            key="return_value", task_ids=task_to_track
        )

        if not isinstance(xcom_job_result, dict):
            raise ValueError(
                f"XCom return_value from task '{task_to_track}' is not a dict: "
                f"{xcom_job_result!r}"
            )

        job_id: int = xcom_job_result["jobId"]["jobId"]
        return str(job_id)
