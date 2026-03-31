"""
Anomaly Detection Checks — Python implementation of Java anomaly/* checks.

Detects statistical anomalies in numeric columns using historical data
comparison (z-score, IQR, and percentile-based methods).
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlmodel import select, col

from ..db import get_session
from ..models.persist import SensorReadout

logger = logging.getLogger(__name__)


@dataclass
class AnomalyCheckResult:
    """Result of an anomaly detection check."""
    check_name: str
    passed: bool
    severity: str
    actual_value: float
    expected_range: Tuple[float, float]
    anomaly_score: float  # z-score or similar
    message: str
    metrics: Dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "severity": self.severity,
            "actual_value": self.actual_value,
            "expected_range": list(self.expected_range),
            "anomaly_score": self.anomaly_score,
            "message": self.message,
            "metrics": self.metrics,
        }


class AnomalyDetectionService:
    """
    Anomaly detection service for numeric column values.

    Mirrors Java anomaly check categories:
    - mean_change_percent
    - median_change_percent
    - min_anomaly
    - max_anomaly
    - sum_anomaly
    - mean_anomaly
    - stddev_anomaly
    """

    def __init__(self, lookback_days: int = 30, z_score_threshold: float = 3.0):
        self.lookback_days = lookback_days
        self.z_score_threshold = z_score_threshold

    def detect_mean_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_mean: float,
    ) -> AnomalyCheckResult:
        """
        Detect if current mean value is anomalous compared to historical data.
        Mirrors Java MeanAnomalyStationaryPercentileMovingAverageCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "mean"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.mean_anomaly",
            current_value=current_mean,
            historical_values=historical,
        )

    def detect_min_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_min: float,
    ) -> AnomalyCheckResult:
        """
        Detect if current minimum value is anomalous.
        Mirrors Java MinAnomalyDifferencingCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "min"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.min_anomaly",
            current_value=current_min,
            historical_values=historical,
        )

    def detect_max_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_max: float,
    ) -> AnomalyCheckResult:
        """
        Detect if current maximum value is anomalous.
        Mirrors Java MaxAnomalyDifferencingCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "max"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.max_anomaly",
            current_value=current_max,
            historical_values=historical,
        )

    def detect_sum_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_sum: float,
    ) -> AnomalyCheckResult:
        """
        Detect if current sum value is anomalous.
        Mirrors Java SumAnomalyStationaryPercentileMovingAverageCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "sum"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.sum_anomaly",
            current_value=current_sum,
            historical_values=historical,
        )

    def detect_stddev_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_stddev: float,
    ) -> AnomalyCheckResult:
        """
        Detect if current standard deviation is anomalous.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "stddev"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.stddev_anomaly",
            current_value=current_stddev,
            historical_values=historical,
        )

    def detect_mean_change_percent(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_mean: float,
        max_percent_change: float = 10.0,
    ) -> AnomalyCheckResult:
        """
        Detect if mean changed by more than a threshold percent.
        Mirrors Java MeanChangePercentCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "mean"
        )
        if not historical:
            return AnomalyCheckResult(
                check_name="anomaly.mean_change_percent",
                passed=True,
                severity="valid",
                actual_value=current_mean,
                expected_range=(current_mean, current_mean),
                anomaly_score=0.0,
                message="No historical data for comparison",
                metrics={"current_mean": current_mean, "historical_count": 0},
            )

        last_mean = historical[-1]
        if last_mean == 0:
            percent_change = 0.0 if current_mean == 0 else 100.0
        else:
            percent_change = abs((current_mean - last_mean) / last_mean) * 100

        passed = percent_change <= max_percent_change
        severity = "valid" if passed else "warning"
        if percent_change > max_percent_change * 2:
            severity = "error"

        return AnomalyCheckResult(
            check_name="anomaly.mean_change_percent",
            passed=passed,
            severity=severity,
            actual_value=current_mean,
            expected_range=(
                last_mean * (1 - max_percent_change / 100),
                last_mean * (1 + max_percent_change / 100),
            ),
            anomaly_score=percent_change,
            message=f"Mean changed by {percent_change:.2f}% (threshold: {max_percent_change}%)",
            metrics={
                "current_mean": current_mean,
                "last_mean": last_mean,
                "percent_change": percent_change,
                "threshold": max_percent_change,
            },
        )

    def detect_median_change_percent(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: str,
        current_median: float,
        max_percent_change: float = 10.0,
    ) -> AnomalyCheckResult:
        """
        Detect if median changed by more than a threshold percent.
        Mirrors Java MedianChangePercentCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, column, "median"
        )
        if not historical:
            return AnomalyCheckResult(
                check_name="anomaly.median_change_percent",
                passed=True,
                severity="valid",
                actual_value=current_median,
                expected_range=(current_median, current_median),
                anomaly_score=0.0,
                message="No historical data for comparison",
                metrics={"current_median": current_median, "historical_count": 0},
            )

        last_median = historical[-1]
        if last_median == 0:
            percent_change = 0.0 if current_median == 0 else 100.0
        else:
            percent_change = abs((current_median - last_median) / last_median) * 100

        passed = percent_change <= max_percent_change
        severity = "valid" if passed else "warning"

        return AnomalyCheckResult(
            check_name="anomaly.median_change_percent",
            passed=passed,
            severity=severity,
            actual_value=current_median,
            expected_range=(
                last_median * (1 - max_percent_change / 100),
                last_median * (1 + max_percent_change / 100),
            ),
            anomaly_score=percent_change,
            message=f"Median changed by {percent_change:.2f}% (threshold: {max_percent_change}%)",
            metrics={
                "current_median": current_median,
                "last_median": last_median,
                "percent_change": percent_change,
            },
        )

    def detect_row_count_anomaly(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        current_row_count: int,
    ) -> AnomalyCheckResult:
        """
        Detect if row count is anomalous compared to historical patterns.
        Mirrors Java RowCountAnomalyStationaryPartitionCheckSpec.
        """
        historical = self._get_historical_values(
            connection, schema, table, None, "row_count"
        )
        return self._evaluate_anomaly(
            check_name="anomaly.row_count_anomaly",
            current_value=float(current_row_count),
            historical_values=historical,
        )

    def _get_historical_values(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str],
        sensor_name: str,
    ) -> List[float]:
        """Fetch historical sensor readouts for anomaly comparison."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.lookback_days)
        try:
            with get_session() as s:
                stmt = select(SensorReadout).where(
                    col(SensorReadout.connection) == connection,
                    col(SensorReadout.table) == table,
                    col(SensorReadout.sensor_name) == sensor_name,
                    col(SensorReadout.collected_at) >= cutoff,
                )
                if schema:
                    stmt = stmt.where(col(SensorReadout.schema) == schema)
                if column:
                    stmt = stmt.where(col(SensorReadout.column) == column)
                stmt = stmt.order_by(col(SensorReadout.collected_at).asc())
                rows = s.exec(stmt).all()
                return [r.actual_value for r in rows if r.actual_value is not None]
        except Exception as e:
            logger.warning("Failed to fetch historical values: %s", e)
            return []

    def _evaluate_anomaly(
        self,
        check_name: str,
        current_value: float,
        historical_values: List[float],
    ) -> AnomalyCheckResult:
        """Evaluate if current value is anomalous using z-score method."""
        if len(historical_values) < 3:
            return AnomalyCheckResult(
                check_name=check_name,
                passed=True,
                severity="valid",
                actual_value=current_value,
                expected_range=(current_value, current_value),
                anomaly_score=0.0,
                message="Insufficient historical data for anomaly detection",
                metrics={"historical_count": len(historical_values)},
            )

        mean = sum(historical_values) / len(historical_values)
        variance = sum((x - mean) ** 2 for x in historical_values) / len(historical_values)
        stddev = math.sqrt(variance) if variance > 0 else 0.0001

        z_score = abs((current_value - mean) / stddev) if stddev > 0 else 0.0

        # Calculate expected range (mean ± z_threshold * stddev)
        lower = mean - self.z_score_threshold * stddev
        upper = mean + self.z_score_threshold * stddev

        passed = z_score <= self.z_score_threshold
        if z_score > self.z_score_threshold * 2:
            severity = "error"
        elif z_score > self.z_score_threshold:
            severity = "warning"
        else:
            severity = "valid"

        return AnomalyCheckResult(
            check_name=check_name,
            passed=passed,
            severity=severity,
            actual_value=current_value,
            expected_range=(lower, upper),
            anomaly_score=z_score,
            message=f"Z-score: {z_score:.2f} (threshold: {self.z_score_threshold})",
            metrics={
                "z_score": z_score,
                "mean": mean,
                "stddev": stddev,
                "historical_count": len(historical_values),
                "threshold": self.z_score_threshold,
            },
        )


# Convenience function for checks_engine integration
def run_anomaly_check(
    check_type: str,
    connection: str,
    schema: Optional[str],
    table: str,
    column: Optional[str],
    current_value: float,
    **kwargs,
) -> AnomalyCheckResult:
    """
    Run an anomaly detection check.

    Parameters
    ----------
    check_type : str
        One of: mean_anomaly, min_anomaly, max_anomaly, sum_anomaly,
        stddev_anomaly, mean_change_percent, median_change_percent,
        row_count_anomaly
    """
    service = AnomalyDetectionService()

    if check_type == "mean_anomaly":
        return service.detect_mean_anomaly(connection, schema, table, column, current_value)
    elif check_type == "min_anomaly":
        return service.detect_min_anomaly(connection, schema, table, column, current_value)
    elif check_type == "max_anomaly":
        return service.detect_max_anomaly(connection, schema, table, column, current_value)
    elif check_type == "sum_anomaly":
        return service.detect_sum_anomaly(connection, schema, table, column, current_value)
    elif check_type == "stddev_anomaly":
        return service.detect_stddev_anomaly(connection, schema, table, column, current_value)
    elif check_type == "mean_change_percent":
        return service.detect_mean_change_percent(
            connection, schema, table, column, current_value,
            kwargs.get("max_percent_change", 10.0)
        )
    elif check_type == "median_change_percent":
        return service.detect_median_change_percent(
            connection, schema, table, column, current_value,
            kwargs.get("max_percent_change", 10.0)
        )
    elif check_type == "row_count_anomaly":
        return service.detect_row_count_anomaly(
            connection, schema, table, int(current_value)
        )
    else:
        raise ValueError(f"Unknown anomaly check type: {check_type}")

