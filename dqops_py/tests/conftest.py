"""
Pytest Configuration and Fixtures for DQOps Python Edition.

This file provides shared fixtures for all test modules, enabling:
- Flask test client
- Database fixtures (in-memory SQLite)
- Mock connectors
- Sample data fixtures
- Coverage configuration

Target: >80% code coverage
"""
from __future__ import annotations

import os
import sys
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List
from unittest.mock import MagicMock, patch

import pytest

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Set test environment variables before importing app modules
os.environ.setdefault("DQOPS_USERHOME", tempfile.mkdtemp(prefix="dqops_test_"))
os.environ.setdefault("DQOPS_DB_URL", "sqlite:///:memory:")
os.environ.setdefault("DQOPS_DEBUG", "true")


# ═══════════════════════════════════════════════════════════════════════════════
# Flask App Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="session")
def app():
    """Create Flask application for testing."""
    from dqops_py.app import create_app
    from dqops_py.config import Config

    cfg = Config.from_env()
    cfg.TESTING = True
    cfg.DEBUG = True

    flask_app = create_app(cfg)
    flask_app.config["TESTING"] = True

    yield flask_app


@pytest.fixture(scope="function")
def client(app):
    """Create Flask test client."""
    with app.test_client() as client:
        yield client


@pytest.fixture(scope="function")
def app_context(app):
    """Create Flask application context."""
    with app.app_context():
        yield


# ═══════════════════════════════════════════════════════════════════════════════
# Database Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="function")
def db_session():
    """Create in-memory SQLite database session."""
    from sqlmodel import SQLModel, Session, create_engine

    engine = create_engine("sqlite:///:memory:", echo=False)
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        yield session


@pytest.fixture(scope="function")
def clean_db():
    """Create fresh database for each test."""
    from dqops_py.db import init_db, get_session

    # Initialize fresh database
    init_db()

    yield

    # Cleanup after test (SQLite in-memory auto-cleans)


# ═══════════════════════════════════════════════════════════════════════════════
# Sample Data Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def sample_connection_config() -> Dict[str, Any]:
    """Sample connection configuration."""
    return {
        "name": "test_postgres",
        "type": "postgres",
        "host": "localhost",
        "port": 5432,
        "database": "testdb",
        "user": "testuser",
        "password": "testpass",
    }


@pytest.fixture
def sample_check_result() -> Dict[str, Any]:
    """Sample check result data."""
    return {
        "check_name": "nullness.null_percent",
        "severity": "valid",
        "passed": True,
        "message": "Null percentage is 0.5%, within threshold",
        "metrics": {
            "null_count": 5,
            "total_count": 1000,
            "null_percent": 0.5,
        },
        "connection": "test_postgres",
        "schema": "public",
        "table": "users",
        "column": "email",
        "run_at": datetime.now(timezone.utc).isoformat() + "Z",
    }


@pytest.fixture
def sample_incident() -> Dict[str, Any]:
    """Sample incident data."""
    return {
        "connection": "test_postgres",
        "schema": "public",
        "table": "orders",
        "check_name": "volume.row_count",
        "severity": "error",
        "status": "open",
        "first_seen": datetime.now(timezone.utc).isoformat() + "Z",
        "last_seen": datetime.now(timezone.utc).isoformat() + "Z",
        "failed_count": 3,
    }


@pytest.fixture
def sample_statistics() -> Dict[str, Any]:
    """Sample column statistics."""
    return {
        "connection": "test_postgres",
        "schema": "public",
        "table": "users",
        "column": "age",
        "row_count": 10000,
        "null_count": 50,
        "distinct_count": 80,
        "min_value": 18,
        "max_value": 95,
        "avg_value": 42.5,
        "stddev_value": 15.2,
    }


@pytest.fixture
def sample_table_data() -> List[Dict[str, Any]]:
    """Sample table rows for testing checks."""
    return [
        {"id": 1, "name": "Alice", "email": "alice@example.com", "age": 30},
        {"id": 2, "name": "Bob", "email": "bob@example.com", "age": 25},
        {"id": 3, "name": "Charlie", "email": None, "age": 35},
        {"id": 4, "name": "Diana", "email": "diana@test.com", "age": 28},
        {"id": 5, "name": "Eve", "email": "invalid-email", "age": None},
    ]


# ═══════════════════════════════════════════════════════════════════════════════
# Mock Connector Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def mock_db_connector():
    """Mock database connector for testing without real DB."""
    connector = MagicMock()
    connector.connect.return_value = True
    connector.disconnect.return_value = True
    connector.execute_query.return_value = []
    connector.list_tables.return_value = [
        {"schema": "public", "table": "users"},
        {"schema": "public", "table": "orders"},
    ]
    connector.list_columns.return_value = [
        {"name": "id", "type": "integer"},
        {"name": "name", "type": "varchar"},
        {"name": "email", "type": "varchar"},
    ]
    return connector


@pytest.fixture
def mock_query_result():
    """Mock query result for sensor execution."""
    return [
        {"count": 1000},
    ]


# ═══════════════════════════════════════════════════════════════════════════════
# Userhome Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def temp_userhome(tmp_path) -> Path:
    """Create temporary userhome directory with sample configs."""
    userhome = tmp_path / "dqops_userhome"
    userhome.mkdir()

    # Create subdirectories
    (userhome / "connections").mkdir()
    (userhome / "tables").mkdir()
    (userhome / "checks").mkdir()
    (userhome / "results").mkdir()
    (userhome / "sensors").mkdir()
    (userhome / "rules").mkdir()

    # Create sample connections.yaml
    connections_yaml = """
connections:
  - name: test_postgres
    type: postgres
    host: localhost
    port: 5432
    database: testdb
    user: testuser
    password: testpass
"""
    (userhome / "connections.yaml").write_text(connections_yaml)

    # Create sample schedules.yaml
    schedules_yaml = """
schedules:
  - connection: test_postgres
    table: public.users
    cron: '0 * * * *'
"""
    (userhome / "schedules.yaml").write_text(schedules_yaml)

    # Set environment variable
    old_userhome = os.environ.get("DQOPS_USERHOME")
    os.environ["DQOPS_USERHOME"] = str(userhome)

    yield userhome

    # Restore
    if old_userhome:
        os.environ["DQOPS_USERHOME"] = old_userhome


# ═══════════════════════════════════════════════════════════════════════════════
# Auth Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def auth_headers() -> Dict[str, str]:
    """Create authentication headers for API tests."""
    return {"X-API-Key": "test_api_key_12345"}


@pytest.fixture
def jwt_token():
    """Create JWT token for testing."""
    from dqops_py.auth import SignatureService, DqoUserPrincipal, DqoUserRole, DqoPermissionGrantedAuthorities

    svc = SignatureService()
    user = DqoUserPrincipal(
        user_id="test_user",
        email="test@example.com",
        name="Test User",
        role=DqoUserRole.ADMIN,
        permissions=DqoPermissionGrantedAuthorities.for_role(DqoUserRole.ADMIN),
    )
    return svc.create_token(user, expiry_hours=1)


@pytest.fixture
def auth_headers_jwt(jwt_token) -> Dict[str, str]:
    """Create JWT authentication headers."""
    return {"Authorization": f"Bearer {jwt_token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# Check Engine Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def check_filters() -> Dict[str, Any]:
    """Sample check search filters."""
    return {
        "connection": "test_postgres",
        "full_table_name": "public.users",
        "column": "email",
        "enabled": True,
    }


@pytest.fixture
def run_checks_params(check_filters) -> Dict[str, Any]:
    """Sample run checks parameters."""
    return {
        "check_search_filters": check_filters,
        "checks": ["nullness.null_percent", "uniqueness.duplicates_percent"],
    }


# ═════════════════════════════════���═════════════════════════════════════════════
# PII Detection Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def pii_test_data() -> List[str]:
    """Sample data containing PII for testing."""
    return [
        "john.doe@example.com",
        "555-123-4567",
        "123-45-6789",  # SSN
        "4111111111111111",  # Credit card
        "192.168.1.1",  # IP address
        "Regular text without PII",
        None,
        "another@email.com",
    ]


# ═══════════════════════════════════════════════════════════════════════════════
# Anomaly Detection Fixtures
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def historical_values() -> List[float]:
    """Historical values for anomaly detection testing."""
    return [100, 102, 98, 101, 99, 103, 97, 100, 102, 98, 101, 99]


@pytest.fixture
def anomalous_value() -> float:
    """Anomalous value that should trigger detection."""
    return 250.0  # Far outside normal range


# ═══════════════════════════════════════════════════════════════════════════════
# Utility Functions
# ═══════════════════════════════════════════════════════════════════════════════

def assert_valid_json_response(response):
    """Assert response is valid JSON with 2xx status."""
    assert response.status_code in (200, 201, 204), f"Unexpected status: {response.status_code}"
    if response.status_code != 204:
        assert response.content_type == "application/json"
        return response.get_json()
    return None


def assert_error_response(response, expected_status: int = 400):
    """Assert response is an error with expected status."""
    assert response.status_code == expected_status
    data = response.get_json()
    assert "error" in data or "message" in data
    return data

