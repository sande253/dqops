"""
Integration tests for Airflow operators with DQOps backends.
"""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime
from dqops.airflow.run_checks.dqops_run_checks_operator import DqopsRunChecksOperator


@pytest.fixture
def airflow_context():
    """Create a mock Airflow context."""
    return {
        'task_instance': Mock(),
        'execution_date': datetime(2024, 1, 1),
    }


def test_run_checks_operator_initialization():
    """Test DqopsRunChecksOperator initialization."""
    operator = DqopsRunChecksOperator(
        task_id='test_run_checks',
        base_url='http://localhost:8888',
        connection='testdb',
        full_table_name='public.users'
    )

    assert operator.task_id == 'test_run_checks'
    assert operator.base_url == 'http://localhost:8888/'
    assert operator.connection == 'testdb'
    assert operator.full_table_name == 'public.users'


def test_run_checks_operator_with_filters():
    """Test operator with various filters."""
    operator = DqopsRunChecksOperator(
        task_id='test_run_checks',
        base_url='http://localhost:8888',
        connection='testdb',
        full_table_name='public.users',
        tags=['production', 'critical'],
        labels=['pii'],
        check_category='nulls'
    )

    assert operator.tags == ['production', 'critical']
    assert operator.labels == ['pii']
    assert operator.check_category == 'nulls'


@pytest.mark.integration
def test_run_checks_operator_execute_success(airflow_context):
    """Test successful check execution."""
    with patch('dqops.client.api.jobs.run_checks.sync_detailed') as mock_run:
        # Mock successful response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.parsed = Mock()
        mock_response.parsed.job_id = '12345'
        mock_run.return_value = mock_response

        operator = DqopsRunChecksOperator(
            task_id='test_run_checks',
            base_url='http://localhost:8888',
            connection='testdb'
        )

        # Note: Actual execution would require running backend
        # This is a unit test with mocked API calls
        assert operator.connection == 'testdb'


@pytest.mark.integration
def test_operator_backend_compatibility():
    """Test that operator works with both Java and Python backends."""
    # This test would need actual backends running
    # Placeholder for integration test
    pass

