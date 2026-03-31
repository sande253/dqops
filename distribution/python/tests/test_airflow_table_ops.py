"""
Unit tests for DQOps Airflow Operators:
- DqopsCollectStatisticsOperator
- DqopsTableImportOperator
- DqopsAssertTableStatusOperator
- DqopsAssertMonitoringTableStatusOperator
- DqopsAssertProfilingTableStatusOperator
- DqopsAssertPartitionedTableStatusOperator
- DqopsWaitForJobOperator
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from dqops.client.types import UNSET


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_ti():
    ti = Mock()
    ti.xcom_push = Mock()
    ti.xcom_pull = Mock(return_value=None)
    return ti


@pytest.fixture
def airflow_context(mock_ti):
    task = Mock()
    task.upstream_task_ids = {"upstream"}
    return {
        "ti": mock_ti,
        "task_instance": mock_ti,
        "task": task,
        "execution_date": datetime(2025, 1, 1),
    }


def _make_response(status_code: int, payload: dict):
    """Build a minimal mock Response object."""
    r = Mock()
    r.status_code = status_code
    r.content = json.dumps(payload).encode("utf-8")
    r.parsed = None
    return r


# ===========================================================================
# DqopsCollectStatisticsOperator
# ===========================================================================

class TestDqopsCollectStatisticsOperator:

    def test_init_defaults(self):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )

        op = DqopsCollectStatisticsOperator(task_id="stats")
        assert op.base_url == "http://localhost:8888/"
        assert op.fail_on_timeout is True

    def test_init_with_params(self):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )

        op = DqopsCollectStatisticsOperator(
            task_id="stats",
            connection="mydb",
            full_table_name="public.users",
            base_url="http://dqops:8888",
            wait_timeout=60,
        )
        assert op.connection == "mydb"
        assert op.full_table_name == "public.users"
        assert op.base_url == "http://dqops:8888/"
        assert op.wait_timeout == 60

    def test_execute_success(self, airflow_context):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus

        payload = {
            "status": DqoJobStatus.FINISHED.value,
            "jobId": {"jobId": 42},
            "result": {"collectionsCount": 5},
        }
        response = _make_response(200, payload)

        op = DqopsCollectStatisticsOperator(
            task_id="stats",
            connection="mydb",
            full_table_name="public.users",
        )

        with patch(
            "dqops.airflow.collect_statistics.dqops_collect_statistics_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is not None
        assert result["status"] == DqoJobStatus.FINISHED.value

    def test_execute_job_failed_raises(self, airflow_context):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )
        from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
            DqopsJobFailedException,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus

        payload = {"status": DqoJobStatus.FAILED.value, "jobId": {"jobId": 7}}
        response = _make_response(200, payload)

        op = DqopsCollectStatisticsOperator(task_id="stats")

        with patch(
            "dqops.airflow.collect_statistics.dqops_collect_statistics_operator.sync_detailed",
            return_value=response,
        ):
            with pytest.raises(DqopsJobFailedException):
                op.execute(airflow_context)

    def test_execute_read_timeout_no_fail(self, airflow_context):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )
        from httpx import ReadTimeout

        op = DqopsCollectStatisticsOperator(task_id="stats", fail_on_timeout=False)

        with patch(
            "dqops.airflow.collect_statistics.dqops_collect_statistics_operator.sync_detailed",
            side_effect=ReadTimeout(""),
        ):
            result = op.execute(airflow_context)

        assert result is None

    def test_execute_read_timeout_with_fail(self, airflow_context):
        from dqops.airflow.collect_statistics.dqops_collect_statistics_operator import (
            DqopsCollectStatisticsOperator,
        )
        from httpx import ReadTimeout

        op = DqopsCollectStatisticsOperator(task_id="stats", fail_on_timeout=True)

        with patch(
            "dqops.airflow.collect_statistics.dqops_collect_statistics_operator.sync_detailed",
            side_effect=ReadTimeout(""),
        ):
            with pytest.raises(ReadTimeout):
                op.execute(airflow_context)


# ===========================================================================
# DqopsTableImportOperator
# ===========================================================================

class TestDqopsTableImportOperator:

    def test_init(self):
        from dqops.airflow.table_import.dqops_table_import_operator import (
            DqopsTableImportOperator,
        )

        op = DqopsTableImportOperator(
            task_id="import",
            connection_name="mydb",
            schema_name="public",
            table_names=["users", "orders"],
        )
        assert op.connection_name == "mydb"
        assert op.schema_name == "public"
        assert op.table_names == ["users", "orders"]
        assert op.base_url == "http://localhost:8888/"

    def test_execute_success(self, airflow_context):
        from dqops.airflow.table_import.dqops_table_import_operator import (
            DqopsTableImportOperator,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus

        payload = {
            "status": DqoJobStatus.FINISHED.value,
            "jobId": {"jobId": 99},
            "result": {"importedTableCount": 2},
        }
        response = _make_response(200, payload)

        op = DqopsTableImportOperator(
            task_id="import",
            connection_name="mydb",
            schema_name="public",
            table_names=["users", "orders"],
        )

        with patch(
            "dqops.airflow.table_import.dqops_table_import_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result["status"] == DqoJobStatus.FINISHED.value

    def test_execute_job_failed_raises(self, airflow_context):
        from dqops.airflow.table_import.dqops_table_import_operator import (
            DqopsTableImportOperator,
        )
        from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
            DqopsJobFailedException,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus

        payload = {"status": DqoJobStatus.FAILED.value, "jobId": {"jobId": 1}}
        response = _make_response(200, payload)

        op = DqopsTableImportOperator(
            task_id="import",
            connection_name="mydb",
            schema_name="public",
            table_names=["users"],
        )

        with patch(
            "dqops.airflow.table_import.dqops_table_import_operator.sync_detailed",
            return_value=response,
        ):
            with pytest.raises(DqopsJobFailedException):
                op.execute(airflow_context)

    def test_execute_running_triggers_timeout_handler(self, airflow_context):
        from dqops.airflow.table_import.dqops_table_import_operator import (
            DqopsTableImportOperator,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus

        payload = {"status": DqoJobStatus.RUNNING.value, "jobId": {"jobId": 1}}
        response = _make_response(200, payload)

        op = DqopsTableImportOperator(
            task_id="import",
            connection_name="mydb",
            schema_name="public",
            table_names=["users"],
            fail_on_timeout=False,
        )

        with patch(
            "dqops.airflow.table_import.dqops_table_import_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is None


# ===========================================================================
# DqopsAssertTableStatusOperator
# ===========================================================================

class TestDqopsAssertTableStatusOperator:

    def test_init(self):
        from dqops.airflow.table_status.dqops_assert_table_status_operator import (
            DqopsAssertTableStatusOperator,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        op = DqopsAssertTableStatusOperator(
            task_id="assert_status",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )
        assert op.connection_name == "mydb"
        assert op.schema_name == "public"
        assert op.table_name == "orders"
        assert op.fail_at_severity == RuleSeverityLevel.FATAL

    def test_execute_no_issue_returns_status(self, airflow_context):
        from dqops.airflow.table_status.dqops_assert_table_status_operator import (
            DqopsAssertTableStatusOperator,
        )

        payload = {"checks": {}}
        response = _make_response(200, payload)

        op = DqopsAssertTableStatusOperator(
            task_id="assert_status",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )

        with patch(
            "dqops.airflow.table_status.dqops_assert_table_status_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is not None

    def test_execute_fatal_raises_exception(self, airflow_context):
        from dqops.airflow.table_status.dqops_assert_table_status_operator import (
            DqopsAssertTableStatusOperator,
        )
        from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
            DqopsDataQualityIssueDetectedException,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        payload = {"current_severity": "fatal", "checks": {}}
        response = _make_response(200, payload)

        op = DqopsAssertTableStatusOperator(
            task_id="assert_status",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
            fail_at_severity=RuleSeverityLevel.FATAL,
        )

        with patch(
            "dqops.airflow.table_status.dqops_assert_table_status_operator.sync_detailed",
            return_value=response,
        ):
            with pytest.raises(DqopsDataQualityIssueDetectedException):
                op.execute(airflow_context)

    def test_execute_warning_does_not_raise_at_fatal_threshold(self, airflow_context):
        from dqops.airflow.table_status.dqops_assert_table_status_operator import (
            DqopsAssertTableStatusOperator,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        payload = {"current_severity": "warning", "checks": {}}
        response = _make_response(200, payload)

        op = DqopsAssertTableStatusOperator(
            task_id="assert_status",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
            fail_at_severity=RuleSeverityLevel.FATAL,
        )

        with patch(
            "dqops.airflow.table_status.dqops_assert_table_status_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is not None


# ===========================================================================
# DqopsAssertMonitoringTableStatusOperator
# ===========================================================================

class TestDqopsAssertMonitoringTableStatusOperator:

    def test_init_sets_monitoring_true(self):
        from dqops.airflow.table_status.dqops_assert_monitoring_table_status_operator import (
            DqopsAssertMonitoringTableStatusOperator,
        )

        op = DqopsAssertMonitoringTableStatusOperator(
            task_id="assert_monitoring",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )
        assert op.monitoring is True
        assert op.profiling is False
        assert op.partitioned is False

    def test_execute_no_issue(self, airflow_context):
        from dqops.airflow.table_status.dqops_assert_monitoring_table_status_operator import (
            DqopsAssertMonitoringTableStatusOperator,
        )

        payload = {"checks": {}}
        response = _make_response(200, payload)

        op = DqopsAssertMonitoringTableStatusOperator(
            task_id="assert_monitoring",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )

        with patch(
            "dqops.airflow.table_status.dqops_assert_table_status_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is not None


# ===========================================================================
# DqopsAssertProfilingTableStatusOperator
# ===========================================================================

class TestDqopsAssertProfilingTableStatusOperator:

    def test_init_sets_profiling_true(self):
        from dqops.airflow.table_status.dqops_assert_profiling_table_status_operator import (
            DqopsAssertProfilingTableStatusOperator,
        )

        op = DqopsAssertProfilingTableStatusOperator(
            task_id="assert_profiling",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )
        assert op.profiling is True
        assert op.monitoring is False
        assert op.partitioned is False


# ===========================================================================
# DqopsAssertPartitionedTableStatusOperator
# ===========================================================================

class TestDqopsAssertPartitionedTableStatusOperator:

    def test_init_sets_partitioned_true(self):
        from dqops.airflow.table_status.dqops_assert_partitioned_table_status_operator import (
            DqopsAssertPartitionedTableStatusOperator,
        )

        op = DqopsAssertPartitionedTableStatusOperator(
            task_id="assert_partitioned",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )
        assert op.partitioned is True
        assert op.monitoring is False
        assert op.profiling is False


# ===========================================================================
# DqopsWaitForJobOperator
# ===========================================================================

class TestDqopsWaitForJobOperator:

    def test_init_defaults(self):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        op = DqopsWaitForJobOperator(task_id="wait_job")
        assert op.base_url == "http://localhost:8888/"
        assert op.fail_at_severity == RuleSeverityLevel.FATAL
        assert op.fail_on_timeout is True

    def test_init_with_business_key(self):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="my-business-key",
        )
        assert op.job_business_key == "my-business-key"

    def test_execute_finished_returns_result(self, airflow_context):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus
        from dqops.client.models.dqo_job_type import DqoJobType

        payload = {
            "jobId": {"jobId": 42},
            "status": DqoJobStatus.FINISHED.value,
            "jobType": DqoJobType.RUN_CHECKS.value,
        }
        response = _make_response(200, payload)

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="key-42",
        )

        with patch(
            "dqops.airflow.wait_for_job.dqops_wait_for_job_operator.sync_detailed",
            return_value=response,
        ):
            result = op.execute(airflow_context)

        assert result is not None
        assert result["status"] == DqoJobStatus.FINISHED.value

    def test_execute_failed_raises(self, airflow_context):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )
        from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
            DqopsJobFailedException,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus
        from dqops.client.models.dqo_job_type import DqoJobType

        payload = {
            "jobId": {"jobId": 7},
            "status": DqoJobStatus.FAILED.value,
            "jobType": DqoJobType.RUN_CHECKS.value,
        }
        response = _make_response(200, payload)

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="key-7",
        )

        with patch(
            "dqops.airflow.wait_for_job.dqops_wait_for_job_operator.sync_detailed",
            return_value=response,
        ):
            with pytest.raises(DqopsJobFailedException):
                op.execute(airflow_context)

    def test_execute_still_running_raises_unfinished(self, airflow_context):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )
        from dqops.airflow.common.exceptions.dqops_unfinished_job_exception import (
            DqopsUnfinishedJobException,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus
        from dqops.client.models.dqo_job_type import DqoJobType

        payload = {
            "jobId": {"jobId": 8},
            "status": DqoJobStatus.RUNNING.value,
            "jobType": DqoJobType.RUN_CHECKS.value,
        }
        response = _make_response(200, payload)

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="key-8",
        )

        with patch(
            "dqops.airflow.wait_for_job.dqops_wait_for_job_operator.sync_detailed",
            return_value=response,
        ):
            with pytest.raises(DqopsUnfinishedJobException):
                op.execute(airflow_context)

    def test_execute_fatal_checks_raises_dq_exception(self, airflow_context):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )
        from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
            DqopsDataQualityIssueDetectedException,
        )
        from dqops.client.models.dqo_job_status import DqoJobStatus
        from dqops.client.models.dqo_job_type import DqoJobType
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        # Build a mock DqoJobHistoryEntryModel with run_checks result already set
        mock_run_checks_result = Mock()
        mock_run_checks_result.highest_severity = RuleSeverityLevel.FATAL

        mock_run_checks_params = Mock()
        mock_run_checks_params.run_checks_result = mock_run_checks_result

        mock_params = Mock()
        mock_params.run_checks_parameters = mock_run_checks_params

        mock_job_result = Mock()
        mock_job_result.status = DqoJobStatus.FINISHED
        mock_job_result.job_type = DqoJobType.RUN_CHECKS
        mock_job_result.parameters = mock_params
        mock_job_result.to_dict.return_value = {"status": "FINISHED"}

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="key-9",
            fail_at_severity=RuleSeverityLevel.FATAL,
        )

        with patch(
            "dqops.airflow.wait_for_job.dqops_wait_for_job_operator.DqoJobHistoryEntryModel"
        ) as mock_model_cls:
            mock_model_cls.from_dict.return_value = mock_job_result
            payload = {"jobId": {"jobId": 9}, "status": DqoJobStatus.FINISHED.value}
            response = _make_response(200, payload)
            with patch(
                "dqops.airflow.wait_for_job.dqops_wait_for_job_operator.sync_detailed",
                return_value=response,
            ):
                with pytest.raises(DqopsDataQualityIssueDetectedException):
                    op.execute(airflow_context)

    def test_gather_job_id_from_business_key(self, airflow_context):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            job_business_key="explicit-key",
        )
        job_id = op._gather_job_id(airflow_context)
        assert job_id == "explicit-key"

    def test_gather_job_id_from_xcom(self, airflow_context, mock_ti):
        from dqops.airflow.wait_for_job.dqops_wait_for_job_operator import (
            DqopsWaitForJobOperator,
        )

        xcom_value = {"jobId": {"jobId": 55}}
        mock_ti.xcom_pull.return_value = xcom_value

        op = DqopsWaitForJobOperator(
            task_id="wait_job",
            task_id_to_wait_for="upstream",
        )
        job_id = op._gather_job_id(airflow_context)
        assert job_id == "55"

