"""
Data Type Checks — Python implementation of Java datatype/* checks.

Validates data type consistency and detects type mismatches in columns.
"""
from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ExpectedDataType(str, Enum):
    """Expected data types for validation."""
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    STRING = "string"
    UUID = "uuid"
    JSON = "json"


# Type detection patterns
TYPE_PATTERNS: Dict[ExpectedDataType, re.Pattern] = {
    ExpectedDataType.INTEGER: re.compile(r'^-?\d+$'),
    ExpectedDataType.FLOAT: re.compile(r'^-?\d+\.?\d*(?:[eE][+-]?\d+)?$'),
    ExpectedDataType.BOOLEAN: re.compile(r'^(?:true|false|yes|no|1|0|t|f|y|n)$', re.IGNORECASE),
    ExpectedDataType.DATE: re.compile(
        r'^(?:\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})$'
    ),
    ExpectedDataType.DATETIME: re.compile(
        r'^(?:\d{4}[-/]\d{2}[-/]\d{2}[T\s]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)'
    ),
    ExpectedDataType.UUID: re.compile(
        r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
    ),
    ExpectedDataType.JSON: re.compile(r'^[\[\{].*[\]\}]$', re.DOTALL),
}


@dataclass
class DataTypeCheckResult:
    """Result of a data type check."""
    check_name: str
    passed: bool
    severity: str
    expected_type: str
    valid_count: int
    invalid_count: int
    null_count: int
    total_count: int
    valid_percent: float
    invalid_samples: List[Dict[str, Any]]
    message: str
    metrics: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "severity": self.severity,
            "expected_type": self.expected_type,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "null_count": self.null_count,
            "total_count": self.total_count,
            "valid_percent": self.valid_percent,
            "invalid_samples": self.invalid_samples,
            "message": self.message,
            "metrics": self.metrics,
        }


class DataTypeCheckService:
    """
    Data type validation service.

    Mirrors Java datatype check categories:
    - detected_datatype_in_text
    - detected_datatype_in_text_changed
    """

    def __init__(self, min_valid_percent: float = 100.0, sample_size: int = 1000):
        """
        Parameters
        ----------
        min_valid_percent : float
            Minimum percentage of values that must match the expected type
        sample_size : int
            Number of rows to sample for type checking
        """
        self.min_valid_percent = min_valid_percent
        self.sample_size = sample_size

    def check_integer(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid integers."""
        return self._check_type(values, ExpectedDataType.INTEGER, "datatype.integer_percent")

    def check_float(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid floats/decimals."""
        return self._check_type(values, ExpectedDataType.FLOAT, "datatype.float_percent")

    def check_boolean(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid booleans."""
        return self._check_type(values, ExpectedDataType.BOOLEAN, "datatype.boolean_percent")

    def check_date(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid dates."""
        return self._check_type(values, ExpectedDataType.DATE, "datatype.date_percent")

    def check_datetime(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid datetimes."""
        return self._check_type(values, ExpectedDataType.DATETIME, "datatype.datetime_percent")

    def check_uuid(self, values: List[Any]) -> DataTypeCheckResult:
        """Check if values are valid UUIDs."""
        return self._check_type(values, ExpectedDataType.UUID, "datatype.uuid_percent")

    def detect_type(self, values: List[Any]) -> Dict[str, Any]:
        """
        Detect the most likely data type for a column.
        Mirrors Java DetectedDatatypeInTextCheckSpec.
        """
        type_counts: Dict[str, int] = {t.value: 0 for t in ExpectedDataType}
        null_count = 0
        total = len(values)

        for value in values[:self.sample_size]:
            if value is None or str(value).strip() == '':
                null_count += 1
                continue

            str_value = str(value).strip()
            detected = False

            # Check each type pattern
            for dtype, pattern in TYPE_PATTERNS.items():
                if pattern.match(str_value):
                    type_counts[dtype.value] += 1
                    detected = True
                    break

            if not detected:
                type_counts[ExpectedDataType.STRING.value] += 1

        # Find dominant type
        non_null_count = min(total, self.sample_size) - null_count
        if non_null_count == 0:
            dominant_type = "unknown"
            confidence = 0.0
        else:
            dominant_type = max(type_counts, key=type_counts.get)
            confidence = type_counts[dominant_type] / non_null_count * 100

        return {
            "detected_type": dominant_type,
            "confidence": confidence,
            "type_distribution": type_counts,
            "null_count": null_count,
            "sample_size": min(total, self.sample_size),
        }

    def check_type_consistency(
        self,
        values: List[Any],
        expected_type: Optional[ExpectedDataType] = None,
    ) -> DataTypeCheckResult:
        """
        Check if all values are consistent with a single type.
        If expected_type is None, detect the dominant type first.
        """
        if expected_type is None:
            detection = self.detect_type(values)
            expected_type = ExpectedDataType(detection["detected_type"])

        return self._check_type(values, expected_type, "datatype.type_consistency")

    def _check_type(
        self,
        values: List[Any],
        expected_type: ExpectedDataType,
        check_name: str,
    ) -> DataTypeCheckResult:
        """Check values against an expected type."""
        pattern = TYPE_PATTERNS.get(expected_type)

        total = len(values)
        valid_count = 0
        invalid_count = 0
        null_count = 0
        invalid_samples: List[Dict[str, Any]] = []

        for i, value in enumerate(values[:self.sample_size]):
            if value is None or str(value).strip() == '':
                null_count += 1
                continue

            str_value = str(value).strip()

            if pattern and pattern.match(str_value):
                valid_count += 1
            else:
                invalid_count += 1
                if len(invalid_samples) < 5:
                    invalid_samples.append({
                        "row_index": i,
                        "value": str_value[:50] + ("..." if len(str_value) > 50 else ""),
                        "expected_type": expected_type.value,
                    })

        non_null_count = valid_count + invalid_count
        valid_percent = (valid_count / non_null_count * 100) if non_null_count > 0 else 100.0
        passed = valid_percent >= self.min_valid_percent

        if valid_percent < 90:
            severity = "error"
        elif valid_percent < self.min_valid_percent:
            severity = "warning"
        else:
            severity = "valid"

        return DataTypeCheckResult(
            check_name=check_name,
            passed=passed,
            severity=severity,
            expected_type=expected_type.value,
            valid_count=valid_count,
            invalid_count=invalid_count,
            null_count=null_count,
            total_count=total,
            valid_percent=valid_percent,
            invalid_samples=invalid_samples,
            message=f"{valid_percent:.2f}% of values match {expected_type.value} type",
            metrics={
                "valid_count": valid_count,
                "invalid_count": invalid_count,
                "null_count": null_count,
                "valid_percent": valid_percent,
                "min_valid_percent": self.min_valid_percent,
            },
        )


# Convenience function
def run_datatype_check(
    check_type: str,
    values: List[Any],
    **kwargs,
) -> DataTypeCheckResult:
    """Run a data type check."""
    service = DataTypeCheckService(
        min_valid_percent=kwargs.get("min_valid_percent", 100.0),
        sample_size=kwargs.get("sample_size", 1000),
    )

    if check_type == "integer":
        return service.check_integer(values)
    elif check_type == "float":
        return service.check_float(values)
    elif check_type == "boolean":
        return service.check_boolean(values)
    elif check_type == "date":
        return service.check_date(values)
    elif check_type == "datetime":
        return service.check_datetime(values)
    elif check_type == "uuid":
        return service.check_uuid(values)
    elif check_type == "consistency":
        expected = kwargs.get("expected_type")
        if expected:
            expected = ExpectedDataType(expected)
        return service.check_type_consistency(values, expected)
    else:
        raise ValueError(f"Unknown datatype check: {check_type}")

