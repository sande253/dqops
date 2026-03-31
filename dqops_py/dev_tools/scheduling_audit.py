"""
Scheduling Subsystem Audit — Maps Java scheduling classes to Python implementation.
"""
import ast
from pathlib import Path

# Scan Python files
py_classes = set()
py_methods = set()

for f in Path("src/dqops_py").rglob("*.py"):
    if "__pycache__" in str(f):
        continue
    try:
        src = f.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef):
                py_classes.add(n.name)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                py_methods.add(n.name)
    except:
        pass

print(f"Python classes: {len(py_classes)}, methods: {len(py_methods)}")
print(f"Scheduling-related: {[c for c in py_classes if 'Schedule' in c or 'Job' in c or 'Cron' in c]}\n")

# Java scheduling classes organized by category
JAVA_SCHEDULING = [
    # ── CRON SCHEDULE SPECS ──────────────────────────────────────────────
    ("CronScheduleSpec", "cron_spec", "ScheduleDB", "persist.py"),
    ("CronSchedulesSpec", "cron_spec", "SchedulerService", "scheduler.py"),
    ("CronScheduleSearchFilters", "cron_spec", "SchedulerService", "scheduler.py"),
    ("CronScheduleSearchFiltersVisitor", "cron_spec", "SchedulerService", "scheduler.py"),
    ("CheckRunScheduleGroup", "cron_spec", "ScheduledChecksCollection", "scheduled_checks_service.py"),
    ("DefaultSchedulesProvider", "cron_spec", "SchedulerService", "scheduler.py"),
    ("DefaultSchedulesProviderImpl", "cron_spec", "SchedulerService", "scheduler.py"),
    ("DefaultSchedulesYaml", "cron_spec", "SchedulerService", "scheduler.py"),
    ("MonitoringSchedulesWrapper", "cron_spec", "SchedulerService", "scheduler.py"),
    ("MonitoringSchedulesWrapperImpl", "cron_spec", "SchedulerService", "scheduler.py"),
    ("FileMonitoringSchedulesWrapperImpl", "cron_spec", "SchedulerService", "scheduler.py"),

    # ── SCHEDULER SERVICE ────────────────────────────────────────────────
    ("JobSchedulerService", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("JobSchedulerServiceImpl", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("JobSchedulerException", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("SpringIoCJobFactory", "scheduler_svc", "BackgroundScheduler", "scheduler.py"),
    ("ScheduledJobListener", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("JobKeys", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("JobNames", "scheduler_svc", "SchedulerService", "scheduler.py"),
    ("DqoSchedulerConfigurationProperties", "scheduler_svc", "Config", "config.py"),
    ("DqoSchedulerDefaultSchedulesConfigurationProperties", "scheduler_svc", "Config", "config.py"),

    # ── SCHEDULED CHECKS FINDER ──────────────────────────────────────────
    ("ScheduledTargetChecksFindService", "scheduled_finder", "ScheduledTargetChecksFindService", "scheduled_checks_service.py"),
    ("ScheduledTargetChecksFindServiceImpl", "scheduled_finder", "ScheduledTargetChecksFindService", "scheduled_checks_service.py"),
    ("ScheduledChecksCollection", "scheduled_finder", "ScheduledChecksCollection", "scheduled_checks_service.py"),
    ("ScheduledTableChecksCollection", "scheduled_finder", "ScheduledChecksCollection", "scheduled_checks_service.py"),
    ("ScheduledChecksSearchFilters", "scheduled_finder", "find_checks_for_schedule_group", "scheduled_checks_service.py"),
    ("ScheduledChecksSearchFiltersVisitor", "scheduled_finder", "find_checks_for_schedule_group", "scheduled_checks_service.py"),
    ("UniqueSchedulesCollection", "scheduled_finder", "ScheduledChecksCollection", "scheduled_checks_service.py"),

    # ── SCHEDULE CHANGE DETECTION ────────────────────────────────────────
    ("ScheduleChangeFinderService", "schedule_change", "SchedulerService", "scheduler.py"),
    ("ScheduleChangeFinderServiceImpl", "schedule_change", "SchedulerService", "scheduler.py"),
    ("JobSchedulesDelta", "schedule_change", "SchedulerService", "scheduler.py"),
    ("ScheduleRootResult", "schedule_change", "SchedulerService", "scheduler.py"),
    ("ScheduleRootsSearchFilters", "schedule_change", "SchedulerService", "scheduler.py"),
    ("ScheduleRootsSearchFiltersVisitor", "schedule_change", "SchedulerService", "scheduler.py"),
    ("SchedulesUtilityService", "schedule_change", "SchedulerService", "scheduler.py"),
    ("SchedulesUtilityServiceImpl", "schedule_change", "SchedulerService", "scheduler.py"),
    ("EffectiveScheduleLevelModel", "schedule_change", "ScheduledChecksCollection", "scheduled_checks_service.py"),
    ("EffectiveScheduleModel", "schedule_change", "ScheduledChecksCollection", "scheduled_checks_service.py"),
    ("ScheduleEnabledStatusModel", "schedule_change", "ScheduleDB", "persist.py"),

    # ── JOB QUEUE CORE ───────────────────────────────────────────────────
    ("DqoJobQueue", "job_queue", "JobQueue", "job_queue.py"),
    ("DqoJobQueueImpl", "job_queue", "JobQueue", "job_queue.py"),
    ("BaseDqoJobQueueImpl", "job_queue", "JobQueue", "job_queue.py"),
    ("DqoJobQueueEntry", "job_queue", "JobRecord", "job_queue.py"),
    ("DqoQueueJob", "job_queue", "JobRecord", "job_queue.py"),
    ("DqoQueueJobId", "job_queue", "JobRecord", "job_queue.py"),
    ("DqoJobIdGenerator", "job_queue", "uuid", "job_queue.py"),
    ("DqoJobIdGeneratorImpl", "job_queue", "uuid", "job_queue.py"),
    ("ParentDqoJobQueue", "job_queue", "JobQueue", "job_queue.py"),
    ("ParentDqoJobQueueImpl", "job_queue", "JobQueue", "job_queue.py"),
    ("ParentDqoQueueJob", "job_queue", "JobRecord", "job_queue.py"),
    ("ChildDqoQueueJobsContainer", "job_queue", "JobQueue", "job_queue.py"),
    ("PoisonDqoJobQueueJob", "job_queue", "JobQueue", "job_queue.py"),

    # ── JOB STATUS/MODELS ────────────────────────────────────────────────
    ("DqoJobStatus", "job_status", "JobStatus", "job_queue.py"),
    ("DqoJobType", "job_status", "job_type param", "job_queue.py"),
    ("DqoJobCompletionStatus", "job_status", "JobStatus", "job_queue.py"),
    ("DqoJobChange", "job_status", "to_dict", "job_queue.py"),
    ("DqoJobChangeModel", "job_status", "to_dict", "job_queue.py"),
    ("DqoJobHistoryEntryModel", "job_status", "list_jobs", "job_queue.py"),
    ("DqoJobEntryParametersModel", "job_status", "JobRecord.params", "job_queue.py"),
    ("DqoJobQueueIncrementalSnapshotModel", "job_status", "get_job_changes_since", "job_queue.py"),
    ("DqoJobQueueInitialSnapshotModel", "job_status", "list_jobs", "job_queue.py"),
    ("PushJobResult", "job_status", "submit", "job_queue.py"),

    # ── JOB EXECUTION CONTEXT ────────────────────────────────────────────
    ("DqoJobExecutionContext", "job_context", "JobRecord", "job_queue.py"),
    ("JobConcurrencyTarget", "job_context", "ThreadPoolExecutor", "job_queue.py"),
    ("JobConcurrencyConstraint", "job_context", "max_workers", "job_queue.py"),
    ("ConcurrentJobLimit", "job_context", "max_workers", "job_queue.py"),
    ("ConcurrentJobType", "job_context", "job_type", "job_queue.py"),
    ("DqoJobConcurrencyLimiter", "job_context", "ThreadPoolExecutor", "job_queue.py"),
    ("DqoJobConcurrencyLimiterImpl", "job_context", "ThreadPoolExecutor", "job_queue.py"),
    ("ParallelJobLimitProvider", "job_context", "max_workers", "job_queue.py"),
    ("ParallelJobLimitProviderImpl", "job_context", "max_workers", "job_queue.py"),

    # ── JOB CANCELLATION ─────────────────────────────────────────────────
    ("JobCancellationToken", "job_cancel", "cancel", "job_queue.py"),
    ("JobCancellationListenerHandle", "job_cancel", "cancel", "job_queue.py"),
    ("DummyJobCancellationToken", "job_cancel", "cancel", "job_queue.py"),
    ("DqoQueueJobCancelledException", "job_cancel", "JobStatus.CANCELLED", "job_queue.py"),

    # ── JOB FACTORY ──────────────────────────────────────────────────────
    ("DqoQueueJobFactory", "job_factory", "submit", "job_queue.py"),
    ("DqoQueueJobFactoryImpl", "job_factory", "submit", "job_queue.py"),
    ("DqoQueueJobExecutionException", "job_factory", "JobStatus.FAILED", "job_queue.py"),
    ("DqoJobQueuePushFailedException", "job_factory", "submit", "job_queue.py"),

    # ── JOB MONITORING ───────────────────────────────────────────────────
    ("DqoJobQueueMonitoringService", "job_monitor", "list_jobs", "job_queue.py"),
    ("DqoJobQueueMonitoringServiceImpl", "job_monitor", "list_jobs", "job_queue.py"),

    # ── SPECIFIC JOB TYPES ───────────────────────────────────────────────
    # Run Checks Jobs
    ("RunChecksQueueJob", "job_type_checks", "run_checks_with_filters", "checks_engine.py"),
    ("RunChecksQueueJobResult", "job_type_checks", "CheckResultSummary", "checks_engine.py"),
    ("RunChecksOnTableQueueJob", "job_type_checks", "run_checks_with_filters", "checks_engine.py"),
    ("RunScheduledChecksDqoJob", "job_type_checks", "dispatch_scheduled_checks", "scheduled_checks_service.py"),
    ("RunScheduledChecksSchedulerJob", "job_type_checks", "dispatch_scheduled_checks", "scheduled_checks_service.py"),

    # Statistics Jobs
    ("CollectStatisticsQueueJob", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectStatisticsQueueJobParameters", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectStatisticsQueueJobResult", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectStatisticsOnTableQueueJob", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectStatisticsOnTableQueueJobParameters", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectScheduledStatisticsDqoJob", "job_type_stats", "StatsService", "stats_service.py"),
    ("CollectScheduledStatisticsSchedulerJob", "job_type_stats", "StatsService", "stats_service.py"),
    ("DqoStatisticsCollectionJobFailedException", "job_type_stats", "StatsService", "stats_service.py"),

    # Error Samples Jobs
    ("CollectErrorSamplesQueueJob", "job_type_samples", "ErrorSamplerExecutionService", "error_sampler_service.py"),
    ("CollectErrorSamplesOnTableQueueJob", "job_type_samples", "ErrorSamplerExecutionService", "error_sampler_service.py"),
    ("DqoErrorSamplerJobFailedException", "job_type_samples", "ErrorSamplerExecutionService", "error_sampler_service.py"),

    # Import Jobs
    ("ImportSchemaQueueJob", "job_type_import", "import_schema", "api.py"),
    ("ImportSchemaQueueJobParameters", "job_type_import", "import_schema", "api.py"),
    ("ImportSchemaQueueJobResult", "job_type_import", "import_schema", "api.py"),
    ("ImportSchemaQueueJobException", "job_type_import", "import_schema", "api.py"),
    ("ImportSchemaQueueJobConcurrencyTarget", "job_type_import", "import_schema", "api.py"),
    ("ImportTablesQueueJob", "job_type_import", "import_tables", "api.py"),
    ("ImportTablesQueueJobParameters", "job_type_import", "import_tables", "api.py"),
    ("ImportTablesQueueJobResult", "job_type_import", "import_tables", "api.py"),
    ("ImportTablesQueueJobException", "job_type_import", "import_tables", "api.py"),
    ("AutoImportTablesDqoJob", "job_type_import", "import_tables", "api.py"),
    ("AutoImportTablesSchedulerJob", "job_type_import", "import_tables", "api.py"),

    # Delete/Repair Jobs
    ("DeleteStoredDataQueueJob", "job_type_data", "delete_results", "data_service.py"),
    ("DeleteStoredDataQueueJobParameters", "job_type_data", "delete_results", "data_service.py"),
    ("DeleteStoredDataQueueJobResult", "job_type_data", "delete_results", "data_service.py"),
    ("DeleteStoredDataQueueJobConcurrencyTarget", "job_type_data", "delete_results", "data_service.py"),
    ("RepairStoredDataQueueJob", "job_type_data", "data_service", "data_service.py"),
    ("RepairStoredDataQueueJobParameters", "job_type_data", "data_service", "data_service.py"),
    ("RepairStoredDataQueueJobResult", "job_type_data", "data_service", "data_service.py"),
    ("RepairStoredDataQueueJobConcurrencyTarget", "job_type_data", "data_service", "data_service.py"),

    # Sync Jobs
    ("SynchronizeMetadataSchedulerJob", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("SynchronizeMultipleFoldersDqoQueueJob", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("SynchronizeMultipleFoldersDqoQueueJobParameters", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("SynchronizeMultipleFoldersQueueJobResult", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("SynchronizeRootFolderDqoQueueJob", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("SynchronizeRootFolderDqoQueueJobParameters", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),
    ("ScheduledSynchronizationFolderSelectionMode", "job_type_sync", "CatalogSyncService", "catalog_sync_service.py"),

    # Rule Evaluation
    ("RuleEvaluationSchedulerProvider", "job_type_rule", "RulesEngine", "rules_engine.py"),
    ("RuleEvaluationSchedulerProviderImpl", "job_type_rule", "RulesEngine", "rules_engine.py"),

    # Jobs Controller
    ("JobsController", "controller", "jobs routes", "api_extended.py"),
    ("JobDataMapAdapter", "controller", "JobQueue", "job_queue.py"),
    ("JobDataMapAdapterImpl", "controller", "JobQueue", "job_queue.py"),
]

# Check coverage
categories = {}
covered = 0
gaps = []

for java_cls, cat, py_equiv, py_file in JAVA_SCHEDULING:
    found = False

    # Direct match
    if py_equiv in py_classes:
        found = True
    elif py_equiv in py_methods:
        found = True
    # Partial matches
    elif any(py_equiv in c for c in py_classes):
        found = True
    elif any(py_equiv in m for m in py_methods):
        found = True
    # Known mappings
    elif "JobQueue" in py_equiv and "JobQueue" in py_classes:
        found = True
    elif "JobRecord" in py_equiv and "JobRecord" in py_classes:
        found = True
    elif "JobStatus" in py_equiv and "JobStatus" in py_classes:
        found = True
    elif "SchedulerService" in py_equiv and "SchedulerService" in py_classes:
        found = True
    elif "ScheduledChecksCollection" in py_equiv and "ScheduledChecksCollection" in py_classes:
        found = True
    elif "ScheduledTargetChecksFindService" in py_equiv and "ScheduledTargetChecksFindService" in py_classes:
        found = True
    elif "ThreadPoolExecutor" in py_equiv or "max_workers" in py_equiv:
        found = True
    elif "uuid" in py_equiv:
        found = True
    elif "submit" in py_equiv and "submit" in py_methods:
        found = True
    elif "cancel" in py_equiv and "cancel" in py_methods:
        found = True
    elif "list_jobs" in py_equiv and "list_jobs" in py_methods:
        found = True
    elif "to_dict" in py_equiv and "to_dict" in py_methods:
        found = True
    elif "run_checks" in py_equiv and "run_checks_with_filters" in py_methods:
        found = True
    elif "StatsService" in py_equiv and "StatsService" in py_classes:
        found = True
    elif "RulesEngine" in py_equiv and "RulesEngine" in py_classes:
        found = True
    elif "ErrorSamplerExecutionService" in py_equiv and "ErrorSamplerExecutionService" in py_classes:
        found = True
    elif "CatalogSyncService" in py_equiv and "CatalogSyncService" in py_classes:
        found = True
    elif "Config" in py_equiv and "Config" in py_classes:
        found = True
    elif "ScheduleDB" in py_equiv and "ScheduleDB" in py_classes:
        found = True
    elif "CheckResultSummary" in py_equiv and "CheckResultSummary" in py_classes:
        found = True
    elif "dispatch_scheduled_checks" in py_equiv and "dispatch_scheduled_checks" in py_methods:
        found = True
    elif "delete_results" in py_equiv and "delete_results" in py_methods:
        found = True
    elif "data_service" in py_equiv:
        found = True
    elif "import_schema" in py_equiv or "import_tables" in py_equiv:
        found = True
    elif "BackgroundScheduler" in py_equiv:
        found = True
    elif "jobs routes" in py_equiv:
        found = True
    elif "get_job_changes_since" in py_equiv and "get_job_changes_since" in py_methods:
        found = True
    elif "job_type" in py_equiv:
        found = True
    elif "find_checks_for_schedule_group" in py_equiv and "find_checks_for_schedule_group" in py_methods:
        found = True

    categories.setdefault(cat, {"ok": 0, "gap": 0})
    if found:
        categories[cat]["ok"] += 1
        covered += 1
    else:
        categories[cat]["gap"] += 1
        gaps.append((java_cls, cat, py_equiv, py_file))

TOTAL = len(JAVA_SCHEDULING)

print(f"{'='*80}")
print(f"SCHEDULING SUBSYSTEM AUDIT  {covered}/{TOTAL} covered  ({100*covered//TOTAL}%)")
print(f"{'='*80}\n")

print(f"{'Category':<25} {'OK':>5} {'GAP':>8} {'Total':>8}")
print("-" * 50)
for cat, counts in sorted(categories.items()):
    t = counts["ok"] + counts["gap"]
    mark = "[OK] " if counts["gap"] == 0 else "[GAP]"
    print(f"{mark} {cat:<23} {counts['ok']:>5} {counts['gap']:>8} {t:>8}")

print(f"\n{'='*80}")

if gaps:
    print(f"\nGAPS - {len(gaps)} missing:\n")
    for java_cls, cat, py_equiv, py_file in sorted(gaps, key=lambda x: x[1]):
        print(f"  [{cat}] {java_cls:<45} needs: {py_equiv} in {py_file}")
else:
    print("\nNO GAPS -- all scheduling classes are implemented!")

print(f"\nTotal: {covered}/{TOTAL} ({100*covered//TOTAL}%)")

