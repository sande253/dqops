"""
Unit tests for DQOps Airflow common utilities:
- exceptions (all 6)
- url_resolver
- rule_severity_level_utility
- server_response_verifier
- client_creator
- timeout handlers
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from http import HTTPStatus


# ===========================================================================
# Exceptions
# ===========================================================================

class TestExceptions:

    def test_data_quality_issue_exception_message(self):
        from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
            DqopsDataQualityIssueDetectedException,
        )
        ti = Mock()
        exc = DqopsDataQualityIssueDetectedException(ti, {"jobId": 1})
        assert "data quality" in str(exc).lower()
        ti.xcom_push.assert_called_once_with("return_value", {"jobId": 1})

    def test_data_quality_issue_exception_no_xcom_push_if_no_method(self):
        from dqops.airflow.common.exceptions.dqops_data_quality_issue_detected_exception import (
            DqopsDataQualityIssueDetectedException,
        )
        ti = object()  # no xcom_push method
        # Should not raise
        exc = DqopsDataQualityIssueDetectedException(ti, {})
        assert exc is not None

    def test_job_failed_exception_message(self):
        from dqops.airflow.common.exceptions.dqops_job_failed_exception import (
            DqopsJobFailedException,
        )
        ti = Mock()
        exc = DqopsJobFailedException(ti, {"status": "FAILED"})
        assert "failed" in str(exc).lower()
        ti.xcom_push.assert_called_once()

    def test_empty_response_exception(self):
        from dqops.airflow.common.exceptions.dqops_empty_response_exception import (
            DqopsEmptyResponseException,
        )
        exc = DqopsEmptyResponseException()
        assert "data" in str(exc).lower() or "empty" in str(exc).lower() or "not" in str(exc).lower()

    def test_internal_server_error_exception(self):
        from dqops.airflow.common.exceptions.dqops_internal_server_error_exception import (
            DqopsInternalServerErrorException,
        )
        exc = DqopsInternalServerErrorException()
        assert "internal" in str(exc).lower() or "server" in str(exc).lower()

    def test_timeout_exception(self):
        from dqops.airflow.common.exceptions.dqops_timeout_exception import (
            DqopsTimeoutException,
        )
        exc = DqopsTimeoutException()
        assert "timed out" in str(exc).lower() or "timeout" in str(exc).lower()

    def test_unfinished_job_exception(self):
        from dqops.airflow.common.exceptions.dqops_unfinished_job_exception import (
            DqopsUnfinishedJobException,
        )
        exc = DqopsUnfinishedJobException()
        assert "completed" in str(exc).lower() or "yet" in str(exc).lower()


# ===========================================================================
# URL Resolver
# ===========================================================================

class TestUrlResolver:

    def test_simple_host(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("http://localhost:8888")
        assert result == "http://localhost:8888/"

    def test_already_trailing_slash(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("http://localhost:8888/")
        assert result == "http://localhost:8888/"

    def test_url_with_path(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("http://localhost:8888/api/v1/checks")
        # Should return base only
        assert result.endswith("/")
        assert "localhost:8888" in result

    def test_empty_string_returns_default(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("")
        assert result == "http://localhost:8888/"

    def test_none_like_empty_returns_default(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url(None)  # type: ignore[arg-type]
        assert result == "http://localhost:8888/"

    def test_https_url(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("https://dqops.example.com")
        assert result == "https://dqops.example.com/"

    def test_url_with_query_params(self):
        from dqops.airflow.common.tools.url_resolver import extract_base_url

        result = extract_base_url("http://dqops:8888?key=val")
        assert result.endswith("/")
        assert "dqops:8888" in result


# ===========================================================================
# Rule Severity Level Utility
# ===========================================================================

class TestRuleSeverityLevelUtility:

    def test_valid_returns_0(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_rule_severity,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        assert get_severity_value_from_rule_severity(RuleSeverityLevel.VALID) == 0

    def test_warning_returns_1(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_rule_severity,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        assert get_severity_value_from_rule_severity(RuleSeverityLevel.WARNING) == 1

    def test_error_returns_2(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_rule_severity,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        assert get_severity_value_from_rule_severity(RuleSeverityLevel.ERROR) == 2

    def test_fatal_returns_3(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_rule_severity,
        )
        from dqops.client.models.rule_severity_level import RuleSeverityLevel

        assert get_severity_value_from_rule_severity(RuleSeverityLevel.FATAL) == 3

    def test_unrecognized_raises(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_rule_severity,
        )

        with pytest.raises(Exception, match="Unrecognized"):
            get_severity_value_from_rule_severity("UNKNOWN")  # type: ignore[arg-type]

    def test_check_result_status_valid(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_check_result,
        )
        from dqops.client.models.check_result_status import CheckResultStatus

        assert get_severity_value_from_check_result(CheckResultStatus.VALID) == 0

    def test_check_result_status_none(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_check_result,
        )

        assert get_severity_value_from_check_result(None) == 0

    def test_check_result_status_fatal(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_check_result,
        )
        from dqops.client.models.check_result_status import CheckResultStatus

        assert get_severity_value_from_check_result(CheckResultStatus.FATAL) == 3

    def test_check_result_status_execution_error(self):
        from dqops.airflow.common.tools.rule_severity_level_utility import (
            get_severity_value_from_check_result,
        )
        from dqops.client.models.check_result_status import CheckResultStatus

        assert get_severity_value_from_check_result(CheckResultStatus.EXECUTION_ERROR) == 4


# ===========================================================================
# Server Response Verifier
# ===========================================================================

class TestServerResponseVerifier:

    def test_raises_on_500(self):
        from dqops.airflow.common.tools.server_response_verifier import (
            verify_server_response_correctness,
        )
        from dqops.airflow.common.exceptions.dqops_internal_server_error_exception import (
            DqopsInternalServerErrorException,
        )

        response = Mock()
        response.status_code = HTTPStatus.INTERNAL_SERVER_ERROR
        response.content = json.dumps({"error": "boom"}).encode("utf-8")

        with pytest.raises(DqopsInternalServerErrorException):
            verify_server_response_correctness(response)

    def test_raises_on_empty_content(self):
        from dqops.airflow.common.tools.server_response_verifier import (
            verify_server_response_correctness,
        )
        from dqops.airflow.common.exceptions.dqops_empty_response_exception import (
            DqopsEmptyResponseException,
        )

        response = Mock()
        response.status_code = 200
        response.content = b""

        with pytest.raises(DqopsEmptyResponseException):
            verify_server_response_correctness(response)

    def test_passes_on_valid_response(self):
        from dqops.airflow.common.tools.server_response_verifier import (
            verify_server_response_correctness,
        )

        response = Mock()
        response.status_code = 200
        response.content = json.dumps({"status": "FINISHED"}).encode("utf-8")

        # Should not raise
        verify_server_response_correctness(response)


# ===========================================================================
# Client Creator
# ===========================================================================

class TestClientCreator:

    def test_creates_client_with_base_url(self):
        from dqops.airflow.common.tools.client_creator import create_client

        client = create_client("http://localhost:8888/")
        assert client is not None

    def test_creates_client_with_wait_timeout(self):
        from dqops.airflow.common.tools.client_creator import create_client

        client = create_client("http://localhost:8888/", wait_timeout=30)
        assert client is not None

    def test_creates_client_without_timeout(self):
        from dqops.airflow.common.tools.client_creator import create_client
        from dqops.client.types import UNSET

        client = create_client("http://localhost:8888/", wait_timeout=UNSET)
        assert client is not None


# ===========================================================================
# Timeout Handlers
# ===========================================================================

class TestDqoTimeout:

    def test_fail_on_timeout_true_raises(self):
        from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout

        with pytest.raises(Exception, match="timed out"):
            handle_dqo_timeout(fail_on_timeout=True)

    def test_fail_on_timeout_false_logs_warning(self, caplog):
        from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout
        import logging

        with caplog.at_level(logging.WARNING):
            handle_dqo_timeout(fail_on_timeout=False)

        assert any("timed out" in r.message.lower() for r in caplog.records)

    def test_fail_on_timeout_pushes_xcom_when_ti_provided(self):
        from dqops.airflow.common.tools.timeout.dqo_timeout import handle_dqo_timeout

        ti = Mock()
        return_val = {"status": "RUNNING"}

        with pytest.raises(Exception):
            handle_dqo_timeout(fail_on_timeout=True, ti=ti, return_value=return_val)

        ti.xcom_push.assert_called_once_with("return_value", return_val)


class TestPythonClientTimeout:

    def test_fail_on_timeout_true_reraises(self):
        from dqops.airflow.common.tools.timeout.python_client_timeout import handle_python_timeout
        from httpx import ReadTimeout

        exc = ReadTimeout("client read timeout")
        with pytest.raises(ReadTimeout):
            handle_python_timeout(exc, fail_on_timeout=True)

    def test_fail_on_timeout_false_logs_warning(self, caplog):
        from dqops.airflow.common.tools.timeout.python_client_timeout import handle_python_timeout
        from httpx import ReadTimeout
        import logging

        exc = ReadTimeout("client read timeout")
        with caplog.at_level(logging.WARNING):
            handle_python_timeout(exc, fail_on_timeout=False)

        assert any("timed out" in r.message.lower() for r in caplog.records)

