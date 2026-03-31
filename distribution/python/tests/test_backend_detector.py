"""
Tests for backend detector functionality.
"""

import pytest
from unittest.mock import Mock, patch
from dqops.client import Client
from dqops.airflow.common.tools.backend_detector import (
    detect_backend_version,
    is_python_backend,
    is_java_backend,
    get_backend_info
)


@pytest.fixture
def mock_client():
    """Create a mock client."""
    client = Mock(spec=Client)
    client._base_url = "http://localhost:8888"
    return client


def test_detect_python_backend(mock_client):
    """Test detection of Python backend."""
    with patch('httpx.get') as mock_get:
        # Mock Python backend response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}
        mock_get.return_value = mock_response

        backend = detect_backend_version(mock_client)
        assert backend == "python"


def test_detect_java_backend(mock_client):
    """Test detection of Java backend."""
    with patch('httpx.get') as mock_get:
        # First call fails (Python endpoint)
        # Second call succeeds (Java endpoint)
        def side_effect(url, **kwargs):
            mock_response = Mock()
            if '/api/v1/healthz' in url:
                mock_response.status_code = 404
            elif '/api/version' in url:
                mock_response.status_code = 200
                mock_response.json.return_value = {"dqoVersion": "1.0.0"}
            return mock_response

        mock_get.side_effect = side_effect

        backend = detect_backend_version(mock_client)
        assert backend == "java"


def test_detect_unknown_backend(mock_client):
    """Test detection when backend is unknown."""
    with patch('httpx.get') as mock_get:
        # All requests fail
        mock_response = Mock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        backend = detect_backend_version(mock_client)
        assert backend == "unknown"


def test_is_python_backend(mock_client):
    """Test is_python_backend helper."""
    with patch('httpx.get') as mock_get:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}
        mock_get.return_value = mock_response

        assert is_python_backend(mock_client)
        assert not is_java_backend(mock_client)


def test_get_backend_info_python(mock_client):
    """Test get_backend_info for Python backend."""
    with patch('httpx.get') as mock_get:
        # First call for detection
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok", "version": "0.1.0"}
        mock_get.return_value = mock_response

        info = get_backend_info(mock_client)

        assert info["backend"] == "python"
        assert info["base_url"] == "http://localhost:8888"
        assert info["compatible"] is True
        assert "health" in info


def test_get_backend_info_unknown(mock_client):
    """Test get_backend_info for unknown backend."""
    with patch('httpx.get') as mock_get:
        mock_response = Mock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        info = get_backend_info(mock_client)

        assert info["backend"] == "unknown"
        assert info["compatible"] is False

