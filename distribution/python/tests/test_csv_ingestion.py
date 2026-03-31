"""
Tests for CSV ingestion functionality.
"""

import pytest
import tempfile
from pathlib import Path
from dqops.ingestion.csv_ingestion import CSVIngestion
from dqops.ingestion import IngestionResult


@pytest.fixture
def sample_csv_file():
    """Create a temporary CSV file for testing."""
    content = """connection,schema,table,column,check_name,severity,executed_at,actual_value,expected_value,message
testdb,public,users,email,email_format,valid,2024-01-01T12:00:00Z,1000,1000,All emails valid
testdb,public,users,age,range_check,warning,2024-01-01T12:00:00Z,50,100,Some values out of range
testdb,public,orders,total,null_check,error,2024-01-01T12:00:00Z,10,0,Found null values"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write(content)
        temp_path = f.name

    yield temp_path

    # Cleanup
    Path(temp_path).unlink(missing_ok=True)


@pytest.fixture
def csv_ingestion():
    """Create CSVIngestion instance for testing."""
    return CSVIngestion(base_url="http://localhost:8888")


def test_csv_ingestion_file_not_found(csv_ingestion):
    """Test ingestion with non-existent file."""
    result = csv_ingestion.ingest("nonexistent.csv")

    assert not result.success
    assert result.records_processed == 0
    assert len(result.errors) > 0
    assert "not found" in result.errors[0].lower()


def test_csv_ingestion_validation(csv_ingestion, sample_csv_file):
    """Test CSV data validation."""
    records = csv_ingestion._read_csv(Path(sample_csv_file), ',', True)

    assert len(records) == 3
    assert csv_ingestion.validate(records)


def test_csv_ingestion_invalid_severity(csv_ingestion):
    """Test validation with invalid severity."""
    records = [
        {
            "connection": "test",
            "schema": "public",
            "table": "users",
            "check_name": "test_check",
            "severity": "invalid_severity",
            "executed_at": "2024-01-01T12:00:00Z"
        }
    ]

    assert not csv_ingestion.validate(records)


def test_csv_ingestion_missing_required_field(csv_ingestion):
    """Test validation with missing required field."""
    records = [
        {
            "connection": "test",
            "schema": "public",
            # Missing 'table' field
            "check_name": "test_check",
            "severity": "valid"
        }
    ]

    assert not csv_ingestion.validate(records)


def test_csv_parse_row(csv_ingestion):
    """Test CSV row parsing."""
    row = {
        "connection": "testdb",
        "schema": "public",
        "table": "users",
        "column": "email",
        "check_name": "email_format",
        "severity": "valid",
        "executed_at": "2024-01-01T12:00:00Z",
        "actual_value": "1000",
        "expected_value": "1000",
        "message": "All valid"
    }

    parsed = csv_ingestion._parse_row(row)

    assert parsed is not None
    assert parsed["connection"] == "testdb"
    assert parsed["actual_value"] == 1000.0
    assert parsed["expected_value"] == 1000.0


def test_csv_parse_row_with_nulls(csv_ingestion):
    """Test CSV row parsing with null values."""
    row = {
        "connection": "testdb",
        "schema": "public",
        "table": "users",
        "column": "",  # Empty column
        "check_name": "test",
        "severity": "valid",
        "executed_at": "2024-01-01T12:00:00Z",
        "actual_value": "",  # Empty value
        "message": ""
    }

    parsed = csv_ingestion._parse_row(row)

    assert parsed is not None
    assert parsed["column"] is None
    assert parsed["actual_value"] is None
    assert parsed["message"] is None

