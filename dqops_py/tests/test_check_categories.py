"""
Tests for Check Categories: anomaly, pii, datatype, datetime, conversions, whitespace.

Target: >80% coverage for checks/* modules.
"""
from __future__ import annotations

import pytest
from datetime import datetime


class TestAnomalyChecks:
    """Tests for anomaly detection checks."""

    def test_mean_anomaly_normal_value(self):
        """Test mean anomaly with normal value."""
        from dqops_py.checks.anomaly import AnomalyDetectionService

        svc = AnomalyDetectionService(lookback_days=30, z_score_threshold=3.0)
        # Mock historical data
        result = svc._evaluate_anomaly(
            check_name="anomaly.mean_anomaly",
            current_value=100.0,
            historical_values=[98, 102, 100, 99, 101, 100, 98, 102],
        )

        assert result.passed is True
        assert result.severity == "valid"
        assert result.anomaly_score < 3.0

    def test_mean_anomaly_outlier_value(self):
        """Test mean anomaly with outlier value."""
        from dqops_py.checks.anomaly import AnomalyDetectionService

        svc = AnomalyDetectionService(z_score_threshold=2.0)
        result = svc._evaluate_anomaly(
            check_name="anomaly.mean_anomaly",
            current_value=500.0,  # Far outside normal
            historical_values=[100, 102, 98, 100, 101, 99],
        )

        assert result.passed is False
        assert result.severity in ("warning", "error")
        assert result.anomaly_score > 2.0

    def test_mean_change_percent(self):
        """Test mean change percent detection."""
        from dqops_py.checks.anomaly import run_anomaly_check

        # This requires historical data in DB, so we test the direct method
        from dqops_py.checks.anomaly import AnomalyDetectionService

        svc = AnomalyDetectionService()
        # Direct test of change percent logic
        result = svc._evaluate_anomaly(
            check_name="anomaly.test",
            current_value=110.0,
            historical_values=[100, 100, 100, 100],  # Mean = 100
        )
        # 110 is 10% higher than mean of 100, z-score depends on stddev
        assert result.check_name == "anomaly.test"

    def test_insufficient_historical_data(self):
        """Test behavior with insufficient historical data."""
        from dqops_py.checks.anomaly import AnomalyDetectionService

        svc = AnomalyDetectionService()
        result = svc._evaluate_anomaly(
            check_name="anomaly.test",
            current_value=100.0,
            historical_values=[50],  # Only 1 value
        )

        assert result.passed is True
        assert "Insufficient" in result.message


class TestPIIChecks:
    """Tests for PII detection checks."""

    def test_detect_email(self):
        """Test email detection."""
        from dqops_py.checks.pii import PIIDetectionService

        svc = PIIDetectionService(sample_size=100, max_pii_percent=0.0)
        values = ["test@example.com", "hello world", "user@domain.org"]

        result = svc.detect_email(values)

        assert result.rows_with_pii == 2
        assert result.pii_percent > 0
        assert "email" in result.pii_types_found

    def test_detect_phone(self):
        """Test phone number detection."""
        from dqops_py.checks.pii import PIIDetectionService

        svc = PIIDetectionService()
        values = ["555-123-4567", "regular text", "+1 (555) 123-4567"]

        result = svc.detect_phone(values, international=False)

        assert result.rows_with_pii >= 1

    def test_detect_ssn(self):
        """Test SSN detection."""
        from dqops_py.checks.pii import PIIDetectionService

        svc = PIIDetectionService()
        values = ["123-45-6789", "not an ssn", "987-65-4321"]

        result = svc.detect_ssn(values)

        assert result.rows_with_pii == 2
        assert "ssn" in result.pii_types_found

    def test_detect_credit_card(self):
        """Test credit card detection."""
        from dqops_py.checks.pii import PIIDetectionService

        svc = PIIDetectionService()
        values = ["4111111111111111", "not a card", "5500000000000004"]

        result = svc.detect_credit_card(values)

        assert result.rows_with_pii >= 1

    def test_detect_all_pii(self):
        """Test detecting all PII types."""
        from dqops_py.checks.pii import PIIDetectionService

        svc = PIIDetectionService()
        values = [
            "test@example.com",
            "555-123-4567",
            "123-45-6789",
            "clean data",
        ]

        result = svc.detect_all_pii(values)

        assert len(result.pii_types_found) >= 2
        assert result.rows_with_pii >= 3

    def test_run_pii_check_function(self):
        """Test the convenience function."""
        from dqops_py.checks.pii import run_pii_check

        result = run_pii_check("email", ["test@test.com", "no email here"])

        assert result.check_name == "pii.contains_email_percent"
        assert result.rows_with_pii == 1


class TestDataTypeChecks:
    """Tests for data type validation checks."""

    def test_check_integer(self):
        """Test integer type validation."""
        from dqops_py.checks.datatype import DataTypeCheckService

        svc = DataTypeCheckService(min_valid_percent=90.0)
        values = ["123", "456", "789", "not_int", "100"]

        result = svc.check_integer(values)

        assert result.valid_count == 4
        assert result.invalid_count == 1
        assert result.valid_percent == 80.0

    def test_check_float(self):
        """Test float type validation."""
        from dqops_py.checks.datatype import DataTypeCheckService

        svc = DataTypeCheckService()
        values = ["1.5", "2.0", "3.14", "abc", "100"]

        result = svc.check_float(values)

        assert result.valid_count == 4

    def test_check_boolean(self):
        """Test boolean type validation."""
        from dqops_py.checks.datatype import DataTypeCheckService

        svc = DataTypeCheckService()
        values = ["true", "false", "yes", "no", "maybe"]

        result = svc.check_boolean(values)

        assert result.valid_count == 4
        assert result.invalid_count == 1

    def test_check_uuid(self):
        """Test UUID type validation."""
        from dqops_py.checks.datatype import DataTypeCheckService

        svc = DataTypeCheckService()
        values = [
            "550e8400-e29b-41d4-a716-446655440000",
            "not-a-uuid",
            "123e4567-e89b-12d3-a456-426614174000",
        ]

        result = svc.check_uuid(values)

        assert result.valid_count == 2

    def test_detect_type(self):
        """Test automatic type detection."""
        from dqops_py.checks.datatype import DataTypeCheckService

        svc = DataTypeCheckService()
        values = ["123", "456", "789", "100"]

        result = svc.detect_type(values)

        assert result["detected_type"] == "integer"
        assert result["confidence"] == 100.0


class TestDateTimeChecks:
    """Tests for date/time validation checks."""

    def test_check_date_format_iso(self):
        """Test ISO date format validation."""
        from dqops_py.checks.datetime_checks import DateTimeCheckService

        svc = DateTimeCheckService()
        values = ["2024-01-15", "2024-02-20", "invalid", "2024-12-31"]

        result = svc.check_date_format(values, expected_format="%Y-%m-%d")

        assert result.valid_count == 3
        assert result.invalid_count == 1

    def test_check_dates_in_future(self):
        """Test future date detection."""
        from dqops_py.checks.datetime_checks import DateTimeCheckService

        svc = DateTimeCheckService()
        values = ["2020-01-01", "2025-01-01", "2030-12-31"]

        result = svc.check_dates_in_future(values, max_future_percent=0.0)

        assert result.future_dates_count >= 1

    def test_check_date_range(self):
        """Test date range validation."""
        from dqops_py.checks.datetime_checks import DateTimeCheckService

        svc = DateTimeCheckService()
        values = ["2024-01-15", "2024-06-01", "2020-01-01"]

        result = svc.check_date_range(
            values, min_date="2024-01-01", max_date="2024-12-31"
        )

        assert result.invalid_count == 1  # 2020-01-01 is out of range


class TestConversionChecks:
    """Tests for type conversion checks."""

    def test_check_text_to_integer(self):
        """Test text to integer conversion."""
        from dqops_py.checks.conversions import ConversionCheckService

        svc = ConversionCheckService()
        values = ["123", "456", "abc", "789"]

        result = svc.check_int(values)

        assert result.success_percent == 75.0

    def test_check_text_to_float(self):
        """Test text to float conversion."""
        from dqops_py.checks.conversions import ConversionCheckService

        svc = ConversionCheckService()
        values = ["1.5", "2.0", "not_float", "3.14"]

        result = svc.check_float(values)

        assert result.success_percent == 75.0

    def test_check_text_to_boolean(self):
        """Test text to boolean conversion."""
        from dqops_py.checks.conversions import ConversionCheckService

        svc = ConversionCheckService()
        values = ["true", "false", "maybe", "yes"]

        result = svc.check_bool(values)

        assert result.success_percent == 75.0


class TestWhitespaceChecks:
    """Tests for whitespace detection checks."""

    def test_check_leading_whitespace(self):
        """Test leading whitespace detection."""
        from dqops_py.checks.whitespace import WhitespaceCheckService

        svc = WhitespaceCheckService(max_ws_percent=0.0)
        values = ["  leading", "normal", "  also leading"]

        result = svc.check_leading_whitespace(values)

        assert result.leading_ws_count == 2
        assert result.passed is False

    def test_check_trailing_whitespace(self):
        """Test trailing whitespace detection."""
        from dqops_py.checks.whitespace import WhitespaceCheckService

        svc = WhitespaceCheckService()
        values = ["trailing  ", "normal", "also trailing  "]

        result = svc.check_trailing_whitespace(values)

        assert result.trailing_ws_count == 2

    def test_check_both_whitespace(self):
        """Test both leading and trailing whitespace."""
        from dqops_py.checks.whitespace import WhitespaceCheckService

        svc = WhitespaceCheckService()
        values = ["  both  ", "  leading", "trailing  ", "clean"]

        result = svc.check_both_whitespace(values)

        assert result.leading_ws_count == 2
        assert result.trailing_ws_count == 2
        assert result.both_ws_count == 1

    def test_run_whitespace_check_function(self):
        """Test convenience function."""
        from dqops_py.checks.whitespace import run_whitespace_check

        result = run_whitespace_check("leading", ["  test", "clean"])

        assert result.check_name == "whitespace.leading"
        assert result.leading_ws_count == 1


class TestCheckIntegration:
    """Integration tests for check module exports."""

    def test_check_module_exports(self):
        """Test that all check modules export correctly."""
        from dqops_py.checks import (
            AnomalyDetectionService,
            PIIDetectionService,
            DataTypeCheckService,
            DateTimeCheckService,
            ConversionCheckService,
            WhitespaceCheckService,
            run_anomaly_check,
            run_pii_check,
            run_datatype_check,
            run_datetime_check,
            run_conversion_check,
            run_whitespace_check,
        )

        # Verify classes are importable
        assert AnomalyDetectionService is not None
        assert PIIDetectionService is not None
        assert DataTypeCheckService is not None
        assert DateTimeCheckService is not None
        assert ConversionCheckService is not None
        assert WhitespaceCheckService is not None

        # Verify functions are importable
        assert callable(run_anomaly_check)
        assert callable(run_pii_check)
        assert callable(run_datatype_check)
        assert callable(run_datetime_check)
        assert callable(run_conversion_check)
        assert callable(run_whitespace_check)

