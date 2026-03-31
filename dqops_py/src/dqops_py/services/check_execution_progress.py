"""
Check execution progress event system — Python equivalent of Java
CheckExecutionProgressListener / CheckExecutionProgressEvent subsystem.

Provides an event-driven progress reporting mechanism for long-running
check executions, supporting debug, info, summary and silent modes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class CheckRunReportingMode(str, Enum):
    """Mirrors Java CheckRunReportingMode."""
    SILENT = "silent"
    INFO = "info"
    DEBUG = "debug"
    SUMMARY = "summary"


@dataclass
class CheckExecutionProgressEvent:
    """Base class for all check execution progress events."""
    event_type: str
    connection: Optional[str] = None
    schema: Optional[str] = None
    table: Optional[str] = None
    check_name: Optional[str] = None
    message: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat() + "Z")
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "connection": self.connection,
            "schema": self.schema,
            "table": self.table,
            "check_name": self.check_name,
            "message": self.message,
            "timestamp": self.timestamp,
            **self.extra,
        }


@dataclass
class ExecuteChecksOnTableStartEvent(CheckExecutionProgressEvent):
    """Fired when checks start on a table. Mirrors Java ExecuteChecksOnTableStartEvent."""
    event_type: str = "execute_checks_on_table_start"
    check_count: int = 0


@dataclass
class TableChecksProcessingFinishedEvent(CheckExecutionProgressEvent):
    """Fired when all checks on a table finish. Mirrors Java TableChecksProcessingFinishedEvent."""
    event_type: str = "table_checks_processing_finished"
    checks_executed: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    severity: str = "valid"


@dataclass
class RuleExecutedEvent(CheckExecutionProgressEvent):
    """Fired when a rule evaluation completes. Mirrors Java RuleExecutedEvent."""
    event_type: str = "rule_executed"
    actual_value: Optional[float] = None
    severity: str = "valid"
    passed: bool = True


@dataclass
class RuleFailedEvent(CheckExecutionProgressEvent):
    """Fired when a rule evaluation detects a failure. Mirrors Java RuleFailedEvent."""
    event_type: str = "rule_failed"
    actual_value: Optional[float] = None
    severity: str = "error"
    passed: bool = False


@dataclass
class SensorResultsNormalizedEvent(CheckExecutionProgressEvent):
    """Fired after sensor results are normalized. Mirrors Java SensorResultsNormalizedEvent."""
    event_type: str = "sensor_results_normalized"
    row_count: int = 0


@dataclass
class SavingSensorResultsEvent(CheckExecutionProgressEvent):
    """Fired when sensor results are being saved."""
    event_type: str = "saving_sensor_results"
    result_count: int = 0


@dataclass
class SavingRuleEvaluationResultsEvent(CheckExecutionProgressEvent):
    """Fired when rule evaluation results are being saved."""
    event_type: str = "saving_rule_evaluation_results"
    result_count: int = 0


@dataclass
class SavingErrorsEvent(CheckExecutionProgressEvent):
    """Fired when errors are being saved."""
    event_type: str = "saving_errors"
    error_count: int = 0


@dataclass
class CheckExecutionFinishedEvent(CheckExecutionProgressEvent):
    """Fired when entire check execution completes."""
    event_type: str = "check_execution_finished"
    total_checks: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    duration_seconds: float = 0.0


class CheckExecutionProgressListener:
    """
    Base progress listener — override on_event() to handle events.
    Mirrors Java CheckExecutionProgressListener interface.
    """

    def on_event(self, event: CheckExecutionProgressEvent) -> None:
        pass

    def on_execute_checks_on_table_start(self, event: ExecuteChecksOnTableStartEvent) -> None:
        self.on_event(event)

    def on_table_checks_finished(self, event: TableChecksProcessingFinishedEvent) -> None:
        self.on_event(event)

    def on_rule_executed(self, event: RuleExecutedEvent) -> None:
        self.on_event(event)

    def on_rule_failed(self, event: RuleFailedEvent) -> None:
        self.on_event(event)

    def on_saving_results(self, event: SavingSensorResultsEvent) -> None:
        self.on_event(event)

    def on_execution_finished(self, event: CheckExecutionFinishedEvent) -> None:
        self.on_event(event)


class SilentCheckExecutionProgressListener(CheckExecutionProgressListener):
    """Discards all events. Mirrors Java SilentCheckExecutionProgressListener."""
    pass


class InfoCheckExecutionProgressListener(CheckExecutionProgressListener):
    """Logs events at INFO level. Mirrors Java InfoCheckExecutionProgressListener."""

    def on_event(self, event: CheckExecutionProgressEvent) -> None:
        logger.info("[DQOps] %s | %s.%s | %s",
                    event.event_type,
                    event.schema or "-",
                    event.table or "-",
                    event.message or "")


class DebugCheckExecutionProgressListener(CheckExecutionProgressListener):
    """Logs all events at DEBUG level. Mirrors Java DebugCheckExecutionProgressListener."""

    def on_event(self, event: CheckExecutionProgressEvent) -> None:
        logger.debug("[DQOps-DEBUG] %s", event.to_dict())


class SummaryCheckExecutionProgressListener(CheckExecutionProgressListener):
    """
    Accumulates events and produces a summary report.
    Mirrors Java SummaryCheckExecutionProgressListener.
    """

    def __init__(self):
        self._events: List[CheckExecutionProgressEvent] = []
        self._rule_failures: List[RuleFailedEvent] = []
        self._start_time: datetime = datetime.now(timezone.utc)

    def on_event(self, event: CheckExecutionProgressEvent) -> None:
        self._events.append(event)
        if isinstance(event, RuleFailedEvent):
            self._rule_failures.append(event)

    def get_summary(self) -> dict:
        now = datetime.now(timezone.utc)
        duration = (now - self._start_time).total_seconds()
        return {
            "total_events": len(self._events),
            "rule_failures": len(self._rule_failures),
            "duration_seconds": round(duration, 3),
            "failure_details": [e.to_dict() for e in self._rule_failures],
        }


class CollectingProgressListener(CheckExecutionProgressListener):
    """Collects all events into a list for later inspection (used in tests/API)."""

    def __init__(self):
        self.events: List[dict] = []

    def on_event(self, event: CheckExecutionProgressEvent) -> None:
        self.events.append(event.to_dict())


class CheckExecutionProgressListenerProvider:
    """
    Factory for progress listeners based on reporting mode.
    Mirrors Java CheckExecutionProgressListenerProvider.
    """

    @staticmethod
    def get_listener(
        mode: CheckRunReportingMode = CheckRunReportingMode.INFO,
        custom_callback: Optional[Callable[[dict], None]] = None,
    ) -> CheckExecutionProgressListener:
        """
        Get the appropriate progress listener for the given reporting mode.

        Parameters
        ----------
        mode : CheckRunReportingMode
        custom_callback : callable, optional
            If provided, returns a listener that calls this function for every event.
        """
        if custom_callback:
            class _CallbackListener(CheckExecutionProgressListener):
                def on_event(self, event: CheckExecutionProgressEvent) -> None:
                    custom_callback(event.to_dict())
            return _CallbackListener()

        if mode == CheckRunReportingMode.SILENT:
            return SilentCheckExecutionProgressListener()
        if mode == CheckRunReportingMode.DEBUG:
            return DebugCheckExecutionProgressListener()
        if mode == CheckRunReportingMode.SUMMARY:
            return SummaryCheckExecutionProgressListener()
        return InfoCheckExecutionProgressListener()


# ─────────────────────────────────────────────────────────────────────────────
# Statistics progress events — mirrors Java statistics/progress subsystem
# ─────────────────────────────────────────────────────────────────────────────

class StatisticsCollectorExecutionReportingMode(str, Enum):
    """Mirrors Java StatisticsCollectorExecutionReportingMode."""
    SILENT = "silent"
    INFO   = "info"
    DEBUG  = "debug"


@dataclass
class StatisticsCollectorsExecutionProgressEvent(CheckExecutionProgressEvent):
    """Base event for statistics collector progress. Mirrors Java class."""
    event_type: str = "statistics_progress"


@dataclass
class ExecuteStatisticsCollectorsOnTableStartEvent(CheckExecutionProgressEvent):
    """Fired when statistics collection starts on a table."""
    event_type: str = "execute_statistics_on_table_start"
    collector_count: int = 0


@dataclass
class ExecuteStatisticsCollectorsOnTableFinishedEvent(CheckExecutionProgressEvent):
    """Fired when statistics collection finishes on a table."""
    event_type: str = "execute_statistics_on_table_finished"
    collectors_executed: int = 0


@dataclass
class StatisticsCollectorExecutionFinishedEvent(CheckExecutionProgressEvent):
    """Fired when a single statistics collector finishes."""
    event_type: str = "statistics_collector_finished"
    collector_name: str = ""


@dataclass
class SavingStatisticsResultsEvent(CheckExecutionProgressEvent):
    """Fired when statistics results are being saved."""
    event_type: str = "saving_statistics_results"
    result_count: int = 0


class StatisticsCollectorExecutionProgressListener(CheckExecutionProgressListener):
    """Mirrors Java StatisticsCollectorExecutionProgressListener."""
    pass


class SilentStatisticsCollectorExecutionProgressListener(StatisticsCollectorExecutionProgressListener):
    """Discards all statistics events. Mirrors Java SilentStatisticsCollectorExecutionProgressListener."""
    pass


class StatisticsCollectorExecutionProgressListenerProvider:
    """Factory for statistics progress listeners. Mirrors Java class."""

    @staticmethod
    def get_listener(
        mode: StatisticsCollectorExecutionReportingMode = StatisticsCollectorExecutionReportingMode.INFO,
    ) -> StatisticsCollectorExecutionProgressListener:
        if mode == StatisticsCollectorExecutionReportingMode.SILENT:
            return SilentStatisticsCollectorExecutionProgressListener()
        return StatisticsCollectorExecutionProgressListener()


# ─────────────────────────────────────────────────────────────────────────────
# Error sampler progress events — mirrors Java errorsampling/progress subsystem
# ─────────────────────────────────────────────────────────────────────────────

class ErrorSamplerExecutionReportingMode(str, Enum):
    """Mirrors Java ErrorSamplerExecutionReportingMode."""
    SILENT = "silent"
    INFO   = "info"
    DEBUG  = "debug"


@dataclass
class ErrorSamplerExecutionProgressEvent(CheckExecutionProgressEvent):
    """Base event for error sampler progress."""
    event_type: str = "error_sampler_progress"


@dataclass
class ErrorSamplersExecutionFinishedEvent(CheckExecutionProgressEvent):
    """Fired when all error samplers finish."""
    event_type: str = "error_samplers_execution_finished"
    samplers_executed: int = 0


@dataclass
class ExecuteErrorSamplerOnTableStartEvent(CheckExecutionProgressEvent):
    """Fired when error sampling starts on a table."""
    event_type: str = "execute_error_sampler_on_table_start"


@dataclass
class ExecuteErrorSamplerOnTableFinishedEvent(CheckExecutionProgressEvent):
    """Fired when error sampling finishes on a table."""
    event_type: str = "execute_error_sampler_on_table_finished"
    rows_sampled: int = 0


@dataclass
class SavingErrorSamplesResultsEvent(CheckExecutionProgressEvent):
    """Fired when error sample results are being saved."""
    event_type: str = "saving_error_samples_results"
    rows_saved: int = 0


class ErrorSamplerExecutionProgressListener(CheckExecutionProgressListener):
    """Mirrors Java ErrorSamplerExecutionProgressListener."""
    pass


class SilentErrorSamplerExecutionProgressListener(ErrorSamplerExecutionProgressListener):
    """Discards all error-sampler events. Mirrors Java SilentErrorSamplerExecutionProgressListener."""
    pass


class ErrorSamplerExecutionProgressListenerProvider:
    """Factory for error sampler progress listeners. Mirrors Java class."""

    @staticmethod
    def get_listener(
        mode: ErrorSamplerExecutionReportingMode = ErrorSamplerExecutionReportingMode.INFO,
    ) -> ErrorSamplerExecutionProgressListener:
        if mode == ErrorSamplerExecutionReportingMode.SILENT:
            return SilentErrorSamplerExecutionProgressListener()
        return ErrorSamplerExecutionProgressListener()


# ─────────────────────────────────────────────────────────────────────────────
# Sensor progress events — mirrors Java sensors/progress subsystem
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class BeforeSqlTemplateRenderEvent(CheckExecutionProgressEvent):
    """Fired before SQL template rendering. Mirrors Java class."""
    event_type: str = "before_sql_template_render"
    sensor_name: str = ""


@dataclass
class ExecutingSensorEvent(CheckExecutionProgressEvent):
    """Fired when a sensor SQL is about to execute."""
    event_type: str = "executing_sensor"
    sensor_name: str = ""
    rendered_sql: str = ""


@dataclass
class ExecutingSqlOnConnectionEvent(CheckExecutionProgressEvent):
    """Fired just before SQL is sent to the database."""
    event_type: str = "executing_sql_on_connection"
    sql: str = ""


@dataclass
class PreparingSensorEvent(CheckExecutionProgressEvent):
    """Fired when a sensor is being prepared (template lookup)."""
    event_type: str = "preparing_sensor"
    sensor_name: str = ""


@dataclass
class SensorExecutedEvent(CheckExecutionProgressEvent):
    """Fired when a sensor SQL execution completes successfully."""
    event_type: str = "sensor_executed"
    sensor_name: str = ""
    actual_value: Optional[float] = None


@dataclass
class SensorFailedEvent(CheckExecutionProgressEvent):
    """Fired when a sensor SQL execution fails."""
    event_type: str = "sensor_failed"
    sensor_name: str = ""
    error: str = ""


@dataclass
class SqlTemplateRenderedRenderedEvent(CheckExecutionProgressEvent):
    """Fired after a SQL template has been rendered."""
    event_type: str = "sql_template_rendered"
    sensor_name: str = ""
    rendered_sql: str = ""


