from __future__ import annotations

# Services package — all execution engine components

from .checks_engine import run_checks_with_filters
from .rules_engine import RulesEngine, RuleExecutionResult, HistoricDataPoint
from .sql_template_engine import SqlTemplateEngine, get_template_engine
from .stats_service import StatsService
from .definitions_loader import DefinitionsLoader
from .incident_service import IncidentService
from .notification_service import NotificationService
from .scheduler import SchedulerService
from .job_queue import JobQueue, JobRecord, JobStatus
from .parallel_executor import run_checks_parallel, run_tables_parallel
from .search_service import SearchService
from .rule_mining_service import RuleMiningService
from .table_comparison_service import TableComparisonService
from .data_lineage_service import DataLineageService
from .catalog_sync_service import CatalogSyncService
from .user_service import UserService
from .sensor_execution_service import (
    SensorExecutionService,
    SensorExecutionRunParameters,
    SensorExecutionResult,
)
from .error_sampler_service import ErrorSamplerExecutionService, ErrorSamplerExecutionStatistics
from .scheduled_checks_service import (
    ScheduledTargetChecksFindService,
    ScheduledChecksCollection,
)
from .check_execution_progress import (
    CheckExecutionProgressListener,
    CheckExecutionProgressListenerProvider,
    CheckRunReportingMode,
    CheckExecutionFinishedEvent,
    RuleExecutedEvent,
    RuleFailedEvent,
    TableChecksProcessingFinishedEvent,
    ExecuteChecksOnTableStartEvent,
    SavingErrorsEvent,
    SavingRuleEvaluationResultsEvent,
    SavingSensorResultsEvent,
    SensorResultsNormalizedEvent,
    SilentCheckExecutionProgressListener,
    InfoCheckExecutionProgressListener,
    DebugCheckExecutionProgressListener,
    SummaryCheckExecutionProgressListener,
    CollectingProgressListener,
    # Statistics progress
    StatisticsCollectorExecutionProgressListener,
    SilentStatisticsCollectorExecutionProgressListener,
    StatisticsCollectorExecutionProgressListenerProvider,
    StatisticsCollectorExecutionReportingMode,
    StatisticsCollectorsExecutionProgressEvent,
    ExecuteStatisticsCollectorsOnTableStartEvent,
    ExecuteStatisticsCollectorsOnTableFinishedEvent,
    StatisticsCollectorExecutionFinishedEvent,
    SavingStatisticsResultsEvent,
    # Error-sampler progress
    ErrorSamplerExecutionProgressListener,
    SilentErrorSamplerExecutionProgressListener,
    ErrorSamplerExecutionProgressListenerProvider,
    ErrorSamplerExecutionReportingMode,
    ErrorSamplerExecutionProgressEvent,
    ErrorSamplersExecutionFinishedEvent,
    ExecuteErrorSamplerOnTableStartEvent,
    ExecuteErrorSamplerOnTableFinishedEvent,
    SavingErrorSamplesResultsEvent,
    # Sensor progress events
    BeforeSqlTemplateRenderEvent,
    ExecutingSensorEvent,
    ExecutingSqlOnConnectionEvent,
    PreparingSensorEvent,
    SensorExecutedEvent,
    SensorFailedEvent,
    SqlTemplateRenderedRenderedEvent,
)
from .checks_engine import CheckExecutionSummary, _build_summary
from .data_service import (
    # Filter parameters
    CheckResultListFilterParameters,
    SensorReadoutsDetailedFilterParameters,
    ErrorSamplesFilterParameters,
    # Status models
    CheckCurrentDataQualityStatusModel,
    ColumnCurrentDataQualityStatusModel,
    TableCurrentDataQualityStatusModel,
    CurrentDataQualityStatusHolder,
    TableStatusCache,
    # Data services
    CheckResultsDataService,
    SensorReadoutsDataService,
    ErrorSamplesDataService,
    ErrorsDataService,
    StatisticsDataService,
    TableStatusDataService,
)

__all__ = [
    "run_checks_with_filters",
    "RulesEngine", "RuleExecutionResult", "HistoricDataPoint",
    "SqlTemplateEngine", "get_template_engine",
    "StatsService",
    "DefinitionsLoader",
    "IncidentService",
    "NotificationService",
    "SchedulerService",
    "JobQueue", "JobRecord", "JobStatus",
    "run_checks_parallel", "run_tables_parallel",
    "SearchService",
    "RuleMiningService",
    "TableComparisonService",
    "DataLineageService",
    "CatalogSyncService",
    "UserService",
    "SensorExecutionService", "SensorExecutionRunParameters", "SensorExecutionResult",
    "ErrorSamplerExecutionService", "ErrorSamplerExecutionStatistics",
    "ScheduledTargetChecksFindService", "ScheduledChecksCollection",
    "CheckExecutionProgressListener", "CheckExecutionProgressListenerProvider",
    "CheckRunReportingMode",
    "CheckExecutionFinishedEvent", "RuleExecutedEvent", "RuleFailedEvent",
    "TableChecksProcessingFinishedEvent", "ExecuteChecksOnTableStartEvent",
    "SilentCheckExecutionProgressListener", "InfoCheckExecutionProgressListener",
    "DebugCheckExecutionProgressListener", "SummaryCheckExecutionProgressListener",
]
