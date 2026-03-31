"""
DateTime Checks — Python implementation of Java datetime/* checks.

Validates date/datetime formats and detects date-related issues.
"""
from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from datetime import datetime, date
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# Common date/datetime format patterns
DATE_FORMATS = [
    ("%Y-%m-%d", r'^\d{4}-\d{2}-\d{2}$'),  # ISO date
    ("%d/%m/%Y", r'^\d{2}/\d{2}/\d{4}$'),  # European
    ("%m/%d/%Y", r'^\d{2}/\d{2}/\d{4}$'),  # US
    ("%Y/%m/%d", r'^\d{4}/\d{2}/\d{2}$'),  # Asian
    ("%d-%m-%Y", r'^\d{2}-\d{2}-\d{4}$'),  # European with dashes
    ("%d.%m.%Y", r'^\d{2}\.\d{2}\.\d{4}$'),  # German
]

DATETIME_FORMATS = [
    ("%Y-%m-%dT%H:%M:%S", r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$'),  # ISO
    ("%Y-%m-%d %H:%M:%S", r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'),  # SQL
    ("%Y-%m-%dT%H:%M:%SZ", r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$'),  # ISO UTC
    ("%d/%m/%Y %H:%M:%S", r'^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$'),  # European
]


@dataclass
class DateTimeCheckResult:
    """Result of a datetime check."""
    check_name: str
    passed: bool
    severity: str
    detected_format: Optional[str]
    valid_count: int
    invalid_count: int
    null_count: int
    total_count: int
    valid_percent: float
    future_dates_count: int
    past_dates_count: int
    invalid_samples: List[Dict[str, Any]]
    message: str
    metrics: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "severity": self.severity,
            "detected_format": self.detected_format,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "null_count": self.null_count,
            "total_count": self.total_count,
            "valid_percent": self.valid_percent,
            "future_dates_count": self.future_dates_count,
            "past_dates_count": self.past_dates_count,
            "invalid_samples": self.invalid_samples,
            "message": self.message,
            "metrics": self.metrics,
        }


class DateTimeCheckService:
    """
    DateTime validation service.

    Mirrors Java datetime check categories:
    - date_type_percent
    - date_in_range_percent
    - date_values_in_future_percent
    - text_match_date_format_percent
    """

    def __init__(
        self,
        min_valid_percent: float = 100.0,
        sample_size: int = 1000,
        expected_format: Optional[str] = None,
    ):
        self.min_valid_percent = min_valid_percent
        self.sample_size = sample_size
        self.expected_format = expected_format

    def check_date_format(
        self,
        values: List[Any],
        expected_format: Optional[str] = None,
    ) -> DateTimeCheckResult:
        """
        Check if values match expected date format.
        Mirrors Java TextMatchDateFormatPercentCheckSpec.
        """
        fmt = expected_format or self.expected_format

        total = len(values)
        valid_count = 0
        invalid_count = 0
        null_count = 0
        invalid_samples: List[Dict[str, Any]] = []
        detected_format = fmt

        for i, value in enumerate(values[:self.sample_size]):
            if value is None or str(value).strip() == '':
                null_count += 1
                continue

            str_value = str(value).strip()
            is_valid = False

            if fmt:
                # Check specific format
                try:
                    datetime.strptime(str_value, fmt)
                    is_valid = True
                except ValueError:
                    pass
            else:
                # Try all known formats
                for date_fmt, pattern in DATE_FORMATS + DATETIME_FORMATS:
                    if re.match(pattern, str_value):
                        try:
                            datetime.strptime(str_value, date_fmt)
                            is_valid = True
                            detected_format = date_fmt
                            break
                        except ValueError:
                            continue

            if is_valid:
                valid_count += 1
            else:
                invalid_count += 1
                if len(invalid_samples) < 5:
                    invalid_samples.append({
                        "row_index": i,
                        "value": str_value[:50],
                    })

        non_null = valid_count + invalid_count
        valid_percent = (valid_count / non_null * 100) if non_null > 0 else 100.0
        passed = valid_percent >= self.min_valid_percent

        severity = "valid" if passed else ("error" if valid_percent < 90 else "warning")

        return DateTimeCheckResult(
            check_name="datetime.date_format_percent",
            passed=passed,
            severity=severity,
            detected_format=detected_format,
            valid_count=valid_count,
            invalid_count=invalid_count,
            null_count=null_count,
            total_count=total,
            valid_percent=valid_percent,
            future_dates_count=0,
            past_dates_count=0,
            invalid_samples=invalid_samples,
            message=f"{valid_percent:.2f}% match date format",
            metrics={
                "valid_percent": valid_percent,
                "detected_format": detected_format,
            },
        )

    def check_dates_in_future(
        self,
        values: List[Any],
        max_future_percent: float = 0.0,
    ) -> DateTimeCheckResult:
        """
        Check percentage of dates in the future.
        Mirrors Java DateValuesInFuturePercentCheckSpec.
        """
        today = date.today()
        now = datetime.now()

        total = len(values)
        valid_count = 0
        future_count = 0
        null_count = 0
        invalid_samples: List[Dict[str, Any]] = []

        for i, value in enumerate(values[:self.sample_size]):
            if value is None:
                null_count += 1
                continue

            parsed_date = self._parse_date(value)
            if parsed_date is None:
                continue

            valid_count += 1
            if isinstance(parsed_date, datetime):
                if parsed_date > now:
                    future_count += 1
                    if len(invalid_samples) < 5:
                        invalid_samples.append({
                            "row_index": i,
                            "value": str(value),
                            "reason": "future_date",
                        })
            elif isinstance(parsed_date, date):
                if parsed_date > today:
                    future_count += 1
                    if len(invalid_samples) < 5:
                        invalid_samples.append({
                            "row_index": i,
                            "value": str(value),
                            "reason": "future_date",
                        })

        future_percent = (future_count / valid_count * 100) if valid_count > 0 else 0.0
        passed = future_percent <= max_future_percent

        severity = "valid" if passed else ("error" if future_percent > 10 else "warning")

        return DateTimeCheckResult(
            check_name="datetime.dates_in_future_percent",
            passed=passed,
            severity=severity,
            detected_format=None,
            valid_count=valid_count,
            invalid_count=future_count,
            null_count=null_count,
            total_count=total,
            valid_percent=100 - future_percent,
            future_dates_count=future_count,
            past_dates_count=valid_count - future_count,
            invalid_samples=invalid_samples,
            message=f"{future_percent:.2f}% of dates are in the future",
            metrics={
                "future_percent": future_percent,
                "future_count": future_count,
                "max_future_percent": max_future_percent,
            },
        )

    def check_date_range(
        self,
        values: List[Any],
        min_date: Optional[str] = None,
        max_date: Optional[str] = None,
    ) -> DateTimeCheckResult:
        """
        Check if dates are within a specified range.
        Mirrors Java DateInRangePercentCheckSpec.
        """
        min_dt = self._parse_date(min_date) if min_date else None
        max_dt = self._parse_date(max_date) if max_date else None

        total = len(values)
        valid_count = 0
        out_of_range = 0
        null_count = 0
        invalid_samples: List[Dict[str, Any]] = []

        for i, value in enumerate(values[:self.sample_size]):
            if value is None:
                null_count += 1
                continue

            parsed = self._parse_date(value)
            if parsed is None:
                continue

            valid_count += 1
            in_range = True

            if min_dt and parsed < min_dt:
                in_range = False
            if max_dt and parsed > max_dt:
                in_range = False

            if not in_range:
                out_of_range += 1
                if len(invalid_samples) < 5:
                    invalid_samples.append({
                        "row_index": i,
                        "value": str(value),
                        "reason": "out_of_range",
                    })

        in_range_count = valid_count - out_of_range
        in_range_percent = (in_range_count / valid_count * 100) if valid_count > 0 else 100.0
        passed = in_range_percent >= self.min_valid_percent

        severity = "valid" if passed else ("error" if in_range_percent < 90 else "warning")

        return DateTimeCheckResult(
            check_name="datetime.date_in_range_percent",
            passed=passed,
            severity=severity,
            detected_format=None,
            valid_count=in_range_count,
            invalid_count=out_of_range,
            null_count=null_count,
            total_count=total,
            valid_percent=in_range_percent,
            future_dates_count=0,
            past_dates_count=0,
            invalid_samples=invalid_samples,
            message=f"{in_range_percent:.2f}% of dates are in range",
            metrics={
                "in_range_percent": in_range_percent,
                "out_of_range_count": out_of_range,
                "min_date": min_date,
                "max_date": max_date,
            },
        )

    def _parse_date(self, value: Any) -> Optional[datetime]:
        """Try to parse a date/datetime value."""
        if value is None:
            return None

        # If already a datetime/date
        if isinstance(value, datetime):
            return value
        if isinstance(value, date):
            return datetime.combine(value, datetime.min.time())

        str_value = str(value).strip()

        # Try all formats
        for fmt, _ in DATETIME_FORMATS + DATE_FORMATS:
            try:
                return datetime.strptime(str_value, fmt)
            except ValueError:
                continue

        return None


# Convenience function
def run_datetime_check(
    check_type: str,
    values: List[Any],
    **kwargs,
) -> DateTimeCheckResult:
    """Run a datetime check."""
    service = DateTimeCheckService(
        min_valid_percent=kwargs.get("min_valid_percent", 100.0),
        sample_size=kwargs.get("sample_size", 1000),
        expected_format=kwargs.get("expected_format"),
    )

    if check_type == "format":
        return service.check_date_format(values, kwargs.get("expected_format"))
    elif check_type == "future":
        return service.check_dates_in_future(values, kwargs.get("max_future_percent", 0.0))
    elif check_type == "range":
        return service.check_date_range(
            values, kwargs.get("min_date"), kwargs.get("max_date")
        )
    else:
        raise ValueError(f"Unknown datetime check: {check_type}")

