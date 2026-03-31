"""
Unit tests for DQOps Airflow Sensors:
- DqopsJobCompletionSensor
- DqopsDataQualitySensor
- DqopsConnectionSensor
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_context(upstream_task_id: str = "upstream_task", xcom_value=None):
    """Return a minimal Airflow-like context dict with a mocked TaskInstance."""
    ti = Mock()
    ti.xcom_pull = Mock(return_value=xcom_value)
    task = Mock()
    task.upstream_task_ids = {upstream_task_id}
    return {"task_instance": ti, "task": task, "execution_date": datetime(2025, 1, 1)}


# ===========================================================================
# DqopsJobCompletionSensor
# ===========================================================================

class TestDqopsJobCompletionSensor:

    def test_init_defaults(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
        from dqops.client.types import UNSET

        sensor = DqopsJobCompletionSensor(task_id="wait_job")
        assert sensor.job_id is UNSET
        assert sensor.job_business_key is UNSET
        assert sensor.base_url == "http://localhost:8888/"

    def test_init_with_job_business_key(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor

        sensor = DqopsJobCompletionSensor(
            task_id="wait_job",
            job_business_key="my-key",
            base_url="http://dqops:8888",
        )
        assert sensor.job_business_key == "my-key"
        assert sensor.base_url == "http://dqops:8888/"

    def test_poke_returns_true_on_finished(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
        from dqops.client.models.dqo_job_status import DqoJobStatus

        sensor = DqopsJobCompletionSensor(
            task_id="wait_job",
            job_business_key="key-123",
        )

        mock_parsed = Mock()
        mock_parsed.status = DqoJobStatus.FINISHED
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch("dqops.client.api.jobs.get_job.sync_detailed", return_value=mock_response):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is True

    def test_poke_returns_false_on_running(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
        from dqops.client.models.dqo_job_status import DqoJobStatus

        sensor = DqopsJobCompletionSensor(
            task_id="wait_job",
            job_business_key="key-123",
        )

        mock_parsed = Mock()
        mock_parsed.status = DqoJobStatus.RUNNING
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch("dqops.client.api.jobs.get_job.sync_detailed", return_value=mock_response):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False

    def test_poke_returns_true_on_cancelled(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
        from dqops.client.models.dqo_job_status import DqoJobStatus

        sensor = DqopsJobCompletionSensor(
            task_id="wait_job",
            job_business_key="key-123",
        )

        mock_parsed = Mock()
        mock_parsed.status = DqoJobStatus.CANCELLED
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch("dqops.client.api.jobs.get_job.sync_detailed", return_value=mock_response):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is True

    def test_poke_handles_read_timeout(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor
        from httpx import ReadTimeout

        sensor = DqopsJobCompletionSensor(
            task_id="wait_job",
            job_business_key="key-123",
        )

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch("dqops.client.api.jobs.get_job.sync_detailed", side_effect=ReadTimeout("")):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False

    def test_poke_without_job_id_returns_true(self):
        from dqops.airflow.sensors.dqops_job_completion_sensor import DqopsJobCompletionSensor

        sensor = DqopsJobCompletionSensor(task_id="wait_job")

        # No job_id, no job_business_key, no upstream XCom → logs warning, returns True
        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc:
            mock_cc.return_value = Mock()
            # context has no task_instance so XCom pull is skipped safely
            result = sensor.poke({})
            assert result is True


# ===========================================================================
# DqopsDataQualitySensor
# ===========================================================================

class TestDqopsDataQualitySensor:

    def test_init_defaults(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )
        assert sensor.connection_name == "mydb"
        assert sensor.schema_name == "public"
        assert sensor.table_name == "orders"
        assert sensor.min_severity == "warning"
        assert sensor.base_url == "http://localhost:8888/"

    def test_init_custom_severity(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
            min_severity="ERROR",
        )
        assert sensor.min_severity == "error"

    def test_poke_returns_true_when_no_severity(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )

        mock_parsed = Mock()
        mock_parsed.current_severity = None
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.client.api.check_results.get_table_data_quality_status.sync_detailed",
                 return_value=mock_response,
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is True

    def test_poke_returns_false_when_severity_above_threshold(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
            min_severity="warning",
        )

        mock_parsed = Mock()
        mock_parsed.current_severity = "FATAL"
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.client.api.check_results.get_table_data_quality_status.sync_detailed",
                 return_value=mock_response,
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            # FATAL (3) > WARNING (1) → above threshold → False
            assert result is False

    def test_poke_returns_true_when_severity_equals_threshold(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
            min_severity="warning",
        )

        mock_parsed = Mock()
        mock_parsed.current_severity = "WARNING"
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = mock_parsed

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.client.api.check_results.get_table_data_quality_status.sync_detailed",
                 return_value=mock_response,
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            # WARNING (1) <= WARNING (1) → at threshold → True
            assert result is True

    def test_poke_handles_http_error(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )

        mock_response = Mock()
        mock_response.status_code = 500

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.client.api.check_results.get_table_data_quality_status.sync_detailed",
                 return_value=mock_response,
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False

    def test_poke_handles_exception(self):
        from dqops.airflow.sensors.dqops_data_quality_sensor import DqopsDataQualitySensor

        sensor = DqopsDataQualitySensor(
            task_id="dq_sensor",
            connection_name="mydb",
            schema_name="public",
            table_name="orders",
        )

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.client.api.check_results.get_table_data_quality_status.sync_detailed",
                 side_effect=Exception("network error"),
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False


# ===========================================================================
# DqopsConnectionSensor
# ===========================================================================

class TestDqopsConnectionSensor:

    def test_init_defaults(self):
        from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor

        sensor = DqopsConnectionSensor(
            task_id="wait_conn",
            connection_name="mydb",
        )
        assert sensor.connection_name == "mydb"
        assert sensor.base_url == "http://localhost:8888/"

    def test_init_custom_url(self):
        from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor

        sensor = DqopsConnectionSensor(
            task_id="wait_conn",
            connection_name="mydb",
            base_url="http://dqops-server:9999",
        )
        assert sensor.base_url == "http://dqops-server:9999/"

    def test_poke_returns_false_when_server_unreachable(self):
        from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor

        sensor = DqopsConnectionSensor(
            task_id="wait_conn",
            connection_name="mydb",
        )

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.airflow.common.tools.backend_detector.detect_backend_version",
                 return_value="unknown",
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False

    def test_poke_returns_true_when_connection_test_succeeds(self):
        from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor

        sensor = DqopsConnectionSensor(
            task_id="wait_conn",
            connection_name="mydb",
        )

        mock_response = Mock()
        mock_response.status_code = 200

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.airflow.sensors.dqops_connection_sensor.detect_backend_version",
                 return_value="python",
             ), \
             patch(
                 "dqops.airflow.sensors.dqops_connection_sensor.sync_detailed",
                 return_value=mock_response,
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is True

    def test_poke_handles_timeout(self):
        from dqops.airflow.sensors.dqops_connection_sensor import DqopsConnectionSensor
        from httpx import ReadTimeout

        sensor = DqopsConnectionSensor(
            task_id="wait_conn",
            connection_name="mydb",
        )

        with patch("dqops.airflow.common.tools.client_creator.create_client") as mock_cc, \
             patch(
                 "dqops.airflow.common.tools.backend_detector.detect_backend_version",
                 side_effect=ReadTimeout(""),
             ):
            mock_cc.return_value = Mock()
            result = sensor.poke({})
            assert result is False

