import json
import logging
from typing import Any, Dict, Union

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
from dqops.client.api.check_results.get_table_data_quality_status import sync_detailed
from dqops.client.models.check_time_scale import CheckTimeScale
from dqops.client.models.rule_severity_level import RuleSeverityLevel
from dqops.client.models.table_current_data_quality_status_model import (
    TableCurrentDataQualityStatusModel,
)
from dqops.client.types import UNSET, Response, Unset


class DqopsAssertTableStatusOperator(BaseOperator):
    """
    Airflow operator that asserts the current data quality status of a table.
    Raises DqopsDataQualityIssueDetectedException if the severity meets the threshold.
    """

    def __init__(
        self,
        connection_name: str,
        schema_name: str,
        table_name: str,
        *,
        months: Union[Unset, None, int] = UNSET,
        profiling: Union[Unset, None, bool] = UNSET,
        monitoring: Union[Unset, None, bool] = UNSET,
        partitioned: Union[Unset, None, bool] = UNSET,
        check_time_scale: Union[Unset, None, CheckTimeScale] = UNSET,
        data_group: Union[Unset, None, str] = UNSET,
        check_name: Union[Unset, None, str] = UNSET,
        category: Union[Unset, None, str] = UNSET,
        table_comparison: Union[Unset, None, str] = UNSET,
        quality_dimension: Union[Unset, None, str] = UNSET,
        base_url: str = "http://localhost:8888/",
        wait_timeout: Union[Unset, int] = UNSET,
        fail_on_timeout: bool = True,
        fail_at_severity: RuleSeverityLevel = RuleSeverityLevel.FATAL,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.connection_name: str = connection_name
        self.schema_name: str = schema_name
        self.table_name: str = table_name
        self.months: Union[Unset, None, int] = months
        self.profiling: Union[Unset, None, bool] = profiling
        self.monitoring: Union[Unset, None, bool] = monitoring
        self.partitioned: Union[Unset, None, bool] = partitioned
        self.check_time_scale: Union[Unset, None, CheckTimeScale] = check_time_scale
        self.data_group: Union[Unset, None, str] = data_group
        self.check_name: Union[Unset, None, str] = check_name
        self.category: Union[Unset, None, str] = category
        self.table_comparison: Union[Unset, None, str] = table_comparison
        self.quality_dimension: Union[Unset, None, str] = quality_dimension
        self.base_url: str = extract_base_url(base_url)
        self.wait_timeout: Union[Unset, int] = wait_timeout
        self.fail_on_timeout: bool = fail_on_timeout
        self.fail_at_severity: RuleSeverityLevel = fail_at_severity

    def execute(self, context: Dict[str, Any]) -> Union[Dict[str, Any], None]:
        client: Client = create_client(
            base_url=self.base_url, wait_timeout=self.wait_timeout
        )

        try:
            response: Response[TableCurrentDataQualityStatusModel] = sync_detailed(
                connection_name=self.connection_name,
                schema_name=self.schema_name,
                table_name=self.table_name,
                client=client,
                months=self.months,
                profiling=self.profiling,
                monitoring=self.monitoring,
                partitioned=self.partitioned,
                check_time_scale=self.check_time_scale,
                data_group=self.data_group,
                check_name=self.check_name,
                category=self.category,
                table_comparison=self.table_comparison,
                quality_dimension=self.quality_dimension,
            )
        except ReadTimeout as exception:
            handle_python_timeout(exception, self.fail_on_timeout)
            return None

        verify_server_response_correctness(response)

        table_dq_status: TableCurrentDataQualityStatusModel = (
            TableCurrentDataQualityStatusModel.from_dict(
                json.loads(response.content.decode("utf-8"))
            )
        )
        logging.info(table_dq_status.to_dict())

        if (
            table_dq_status.current_severity is not None
            and not isinstance(table_dq_status.current_severity, Unset)
            and get_severity_value_from_rule_severity(table_dq_status.current_severity)
            >= get_severity_value_from_rule_severity(self.fail_at_severity)
        ):
            raise DqopsDataQualityIssueDetectedException(
                context["ti"], table_dq_status.to_dict()
            )

        return table_dq_status.to_dict()
