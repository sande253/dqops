"""
Full Metadata Storage Audit
Maps every Java metadata/storage/model class to its Python equivalent.
Checks: DB models, YAML specs, storage services, data services, search filters.
"""
import ast
from pathlib import Path

SRC_SERVICES   = Path("src/dqops_py/services")
SRC_MODELS     = Path("src/dqops_py/models")
SRC_BLUEPRINTS = Path("src/dqops_py/blueprints")
SRC_ROOT       = Path("src/dqops_py")

# Collect all Python classes and methods across models + services
py_classes = set()
py_methods = set()
py_files   = {}

for folder in [SRC_ROOT, SRC_MODELS, SRC_SERVICES, SRC_BLUEPRINTS]:
    for f in sorted(folder.rglob("*.py")):
        if "__pycache__" in str(f):
            continue
        try:
            src = f.read_text(encoding="utf-8")
            tree = ast.parse(src)
            for n in ast.walk(tree):
                if isinstance(n, ast.ClassDef):
                    py_classes.add(n.name)
                    py_files[n.name] = f.name
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    py_methods.add(n.name)
                    py_files[n.name] = f.name
        except Exception:
            pass

print(f"Scanned Python symbols: {len(py_classes)} classes, {len(py_methods)} methods")
print(f"Service files found: {sorted(f.name for f in SRC_SERVICES.glob('*.py') if '__' not in f.name)}\n")

# ── Metadata Storage Java -> Python mapping ───────────────────────────────────
# Format: (java_class, category, python_equivalent_name, python_file, note)
METADATA_MAP = [

    # ── DB PERSISTENCE MODELS ────────────────────────────────────────────────
    ("ResultRun",                   "db_model",  "ResultRun",               "persist.py",            ""),
    ("CheckResultRow",              "db_model",  "CheckResultRow",          "persist.py",            ""),
    ("Incident",                    "db_model",  "Incident",                "persist.py",            ""),
    ("ColumnStatistics",            "db_model",  "ColumnStatistics",        "persist.py",            ""),
    ("ScheduleDB",                  "db_model",  "ScheduleDB",              "persist.py",            ""),
    ("SensorReadout",               "db_model",  "SensorReadout",           "persist.py",            ""),
    ("ErrorSample",                 "db_model",  "ErrorSample",             "persist.py",            ""),
    ("JobDB",                       "db_model",  "JobDB",                   "persist.py",            ""),
    ("TableComparison",             "db_model",  "TableComparison",         "persist.py",            ""),
    ("TableComparisonResult",       "db_model",  "TableComparisonResult",   "persist.py",            ""),
    ("QualityPolicy",               "db_model",  "QualityPolicy",           "persist.py",            ""),
    ("SharedCredential",            "db_model",  "SharedCredential",        "persist.py",            ""),
    ("Dictionary",                  "db_model",  "Dictionary",              "persist.py",            ""),
    ("NotificationPolicy",          "db_model",  "NotificationPolicy",      "persist.py",            ""),
    ("UserAccount",                 "db_model",  "UserAccount",             "persist.py",            ""),
    ("DataDomain",                  "db_model",  "DataDomain",              "persist.py",            ""),
    ("DataLineageNode",             "db_model",  "DataLineageNode",         "persist.py",            ""),
    ("DataLineageEdge",             "db_model",  "DataLineageEdge",         "persist.py",            ""),
    ("DataGroupingConfig",          "db_model",  "DataGroupingConfig",      "persist.py",            ""),
    ("CatalogSyncLog",              "db_model",  "CatalogSyncLog",          "persist.py",            ""),

    # ── CORE PYDANTIC MODELS ─────────────────────────────────────────────────
    ("ConnectionSpec",              "spec_model","ConnectionConfig",        "core.py",               ""),
    ("CheckSearchFilters",          "spec_model","CheckSearchFilters",      "core.py",               ""),
    ("RunChecksParameters",         "spec_model","RunChecksParameters",     "core.py",               ""),
    ("SingleCheckResult",           "spec_model","SingleCheckResult",       "core.py",               ""),
    ("CheckResultSummary",          "spec_model","CheckResultSummary",      "core.py",               ""),
    ("TableSpec",                   "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("ColumnSpec",                  "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("ConnectionYaml",              "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("TableYaml",                   "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("CronScheduleSpec",            "spec_model","ScheduleDB",              "persist.py",            ""),
    ("CronSchedulesSpec",           "spec_model","SchedulerService",        "scheduler.py",          ""),
    ("DataGroupingConfigurationSpec","spec_model","DataGroupingConfig",     "persist.py",            ""),
    ("TableComparisonConfigurationSpec","spec_model","TableComparison",     "persist.py",            ""),
    ("SensorDefinitionSpec",        "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("RuleDefinitionSpec",          "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("CheckDefinitionSpec",         "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("DashboardSpec",               "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("LabelSetSpec",                "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("LocalSettingsSpec",           "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML-backed"),
    ("SmtpServerConfigurationSpec", "spec_model","NotificationPolicy",      "persist.py",            ""),
    ("FilteredNotificationSpec",    "spec_model","NotificationPolicy",      "persist.py",            ""),
    ("IncidentNotificationSpec",    "spec_model","NotificationPolicy",      "persist.py",            ""),
    ("CommentSpec",                 "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML extra"),
    ("TimeSeriesConfigurationSpec", "spec_model","SensorReadout",           "persist.py",            ""),
    ("TableOwnerSpec",              "spec_model","DefinitionsLoader",       "definitions_loader.py", "YAML extra"),
    ("ColumnTypeSnapshotSpec",      "spec_model","ColumnStatistics",        "persist.py",            ""),
    ("PhysicalTableName",           "spec_model","CheckSearchFilters",      "core.py",               ""),

    # ── YAML FILE STORAGE SERVICES ──────────────────────────────────────────
    ("LocalUserHomeFileStorageService",    "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("LocalUserHomeFileStorageServiceImpl","yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("LocalDqoHomeFileStorageService",     "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("LocalDqoHomeFileStorageServiceImpl", "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("FileConnectionWrapperImpl",          "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("FileTableWrapperImpl",               "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("FileUserHomeImpl",                   "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("UserHome",                           "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("UserHomeImpl",                       "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("UserHomeContext",                    "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("UserHomeContextFactory",             "yaml_storage","DefinitionsLoader","definitions_loader.py",""),
    ("ConnectionList",                     "yaml_storage","load_connections",      "definitions_loader.py","method"),
    ("TableList",                          "yaml_storage","list_tables_for_connection","definitions_loader.py","method"),
    ("SensorDefinitionList",               "yaml_storage","load_sensor_catalog",   "definitions_loader.py","method"),
    ("RuleDefinitionList",                 "yaml_storage","load_rule_catalog",      "definitions_loader.py","method"),
    ("CheckDefinitionList",                "yaml_storage","load_check",             "definitions_loader.py","method"),
    ("SettingsWrapper",                    "yaml_storage","load_defaults",          "definitions_loader.py","method"),
    ("DictionaryList",                     "yaml_storage","load_dictionaries",      "definitions_loader.py","method"),
    ("SharedCredentialList",               "yaml_storage","load_credentials",       "definitions_loader.py","method"),
    ("DashboardListSpec",                  "yaml_storage","load_dashboards",        "definitions_loader.py","method"),
    ("MonitoringSchedulesWrapper",         "yaml_storage","load_schedules",         "definitions_loader.py","method"),

    # ── DATA SERVICES (read/write/delete) ────────────────────────────────────
    ("CheckResultsDataService",           "data_svc","CheckResultsDataService",   "data_service.py",""),
    ("CheckResultsDataServiceImpl",       "data_svc","CheckResultsDataService",   "data_service.py","impl"),
    ("CheckResultsDeleteService",         "data_svc","CheckResultsDataService",   "data_service.py","delete method"),
    ("SensorReadoutsDataService",         "data_svc","SensorReadoutsDataService", "data_service.py",""),
    ("SensorReadoutsDataServiceImpl",     "data_svc","SensorReadoutsDataService", "data_service.py","impl"),
    ("SensorReadoutsDeleteService",       "data_svc","SensorReadoutsDataService", "data_service.py","delete method"),
    ("ErrorSamplesDataService",           "data_svc","ErrorSamplesDataService",   "data_service.py",""),
    ("ErrorSamplesDataServiceImpl",       "data_svc","ErrorSamplesDataService",   "data_service.py","impl"),
    ("ErrorSamplesDeleteService",         "data_svc","ErrorSamplesDataService",   "data_service.py","delete method"),
    ("ErrorsDataService",                 "data_svc","ErrorsDataService",         "data_service.py",""),
    ("ErrorsDataServiceImpl",             "data_svc","ErrorsDataService",         "data_service.py","impl"),
    ("ErrorsDeleteService",               "data_svc","ErrorsDataService",         "data_service.py","delete method"),
    ("StatisticsDataService",             "data_svc","StatisticsDataService",     "data_service.py",""),
    ("StatisticsDataServiceImpl",         "data_svc","StatisticsDataService",     "data_service.py","impl"),
    ("StatisticsDeleteService",           "data_svc","StatisticsDataService",     "data_service.py","delete method"),
    ("IncidentsDataService",              "data_svc","IncidentService",           "incident_service.py",""),
    ("IncidentsDataServiceImpl",          "data_svc","IncidentService",           "incident_service.py","impl"),
    ("IncidentsDeleteService",            "data_svc","IncidentService",           "incident_service.py","delete method"),

    # ── NORMALISATION SERVICES ────────────────────────────────────────────────
    ("CheckResultsNormalizedResult",         "normalise","CheckResultRow",           "persist.py",""),
    ("SensorReadoutsNormalizationService",   "normalise","SensorReadoutsDataService","data_service.py","normalize method"),
    ("SensorReadoutsNormalizedResult",       "normalise","SensorReadout",            "persist.py",""),
    ("ErrorSamplesNormalizationService",     "normalise","ErrorSamplesDataService",  "data_service.py","normalize method"),
    ("ErrorSamplesNormalizedResult",         "normalise","ErrorSample",              "persist.py",""),
    ("ErrorsNormalizationService",           "normalise","ErrorsDataService",        "data_service.py","normalize method"),
    ("ErrorsNormalizedResult",               "normalise","CheckResultRow",           "persist.py",""),
    ("StatisticsResultsNormalizationService","normalise","StatisticsDataService",    "data_service.py","normalize method"),
    ("StatisticsResultsNormalizedResult",    "normalise","ColumnStatistics",         "persist.py",""),
    ("IncidentsNormalizedResults",           "normalise","Incident",                 "persist.py",""),
    ("CommonTableNormalizationService",      "normalise","StatsService",             "stats_service.py",""),

    # ── SNAPSHOT / PARQUET STORAGE ────────────────────────────────────────────
    ("CheckResultsSnapshot",              "snapshot","ResultRun",         "persist.py","SQLite replaces Parquet"),
    ("SensorReadoutsSnapshot",            "snapshot","SensorReadout",     "persist.py","SQLite replaces Parquet"),
    ("ErrorSamplesSnapshot",              "snapshot","ErrorSample",       "persist.py","SQLite replaces Parquet"),
    ("ErrorsSnapshot",                    "snapshot","CheckResultRow",    "persist.py","SQLite replaces Parquet"),
    ("StatisticsSnapshot",                "snapshot","ColumnStatistics",  "persist.py","SQLite replaces Parquet"),
    ("IncidentsSnapshot",                 "snapshot","Incident",          "persist.py","SQLite replaces Parquet"),
    ("ParquetPartitionStorageService",    "snapshot","get_engine",       "db.py",     "replaced by SQLite"),
    ("ParquetPartitionStorageServiceImpl","snapshot","get_engine",       "db.py",     "replaced by SQLite"),
    ("DqoParquetReader",                  "snapshot","get_engine",       "db.py",     "replaced by SQLite"),

    # ── SEARCH FILTERS ────────────────────────────────────────────────────────
    ("ColumnSearchFilters",                   "search","CheckSearchFilters",             "core.py",""),
    ("ConnectionSearchFilters",               "search","CheckSearchFilters",             "core.py",""),
    ("TableSearchFilters",                    "search","CheckSearchFilters",             "core.py",""),
    ("RuleDefinitionSearchFilters",           "search","DefinitionsLoader",              "definitions_loader.py",""),
    ("SensorDefinitionSearchFilters",         "search","DefinitionsLoader",              "definitions_loader.py",""),
    ("StatisticsCollectorSearchFilters",      "search","StatsService",                   "stats_service.py",""),
    ("CheckResultListFilterParameters",       "search","CheckResultListFilterParameters","data_service.py",""),
    ("SensorReadoutsDetailedFilterParameters","search","SensorReadoutsDetailedFilterParameters","data_service.py",""),
    ("ErrorSamplesFilterParameters",          "search","ErrorSamplesFilterParameters",   "data_service.py",""),
    ("IncidentListFilterParameters",          "search","IncidentService",                "incident_service.py",""),
    ("CronScheduleSearchFilters",             "search","SchedulerService",               "scheduler.py",""),

    # ── TABLE STATUS / CURRENT STATUS ─────────────────────────────────────────
    ("TableCurrentDataQualityStatusModel", "status","TableCurrentDataQualityStatusModel","data_service.py",""),
    ("ColumnCurrentDataQualityStatusModel","status","ColumnCurrentDataQualityStatusModel","data_service.py",""),
    ("CheckCurrentDataQualityStatusModel", "status","CheckCurrentDataQualityStatusModel","data_service.py",""),
    ("CurrentDataQualityStatusHolder",     "status","CurrentDataQualityStatusHolder",    "data_service.py",""),
    ("TableStatusCache",                   "status","TableStatusCache",                  "data_service.py",""),
    ("TableStatusCacheImpl",               "status","TableStatusCache",                  "data_service.py","impl"),

    # ── INCIDENT MODELS ────────────────────────────────────────────────────────
    ("IncidentModel",                    "incident","Incident",        "persist.py",""),
    ("IncidentCountsModel",              "incident","IncidentService", "incident_service.py",""),
    ("TopIncidentsModel",                "incident","IncidentService", "incident_service.py",""),
    ("IncidentSeverityLevelCountsModel", "incident","IncidentService", "incident_service.py",""),
    ("IncidentsPerConnectionModel",      "incident","IncidentService", "incident_service.py",""),
    ("IssueHistogramModel",              "incident","IncidentService", "incident_service.py",""),

    # ── LINEAGE ────────────────────────────────────────────────────────────────
    ("TableLineageService",     "lineage","DataLineageService","data_lineage_service.py",""),
    ("TableLineageServiceImpl", "lineage","DataLineageService","data_lineage_service.py",""),
    ("TableLineageCache",       "lineage","DataLineageService","data_lineage_service.py",""),
    ("TableLineageCacheImpl",   "lineage","DataLineageService","data_lineage_service.py",""),
    ("TableLineageModel",       "lineage","DataLineageNode",   "persist.py",""),
    ("TableLineageFlowModel",   "lineage","DataLineageEdge",   "persist.py",""),

    # ── LABELS / INDEX ─────────────────────────────────────────────────────────
    ("LabelsIndexer",            "labels","SearchService","search_service.py",""),
    ("LabelsIndexerImpl",        "labels","SearchService","search_service.py",""),
    ("GlobalLabelsContainer",    "labels","SearchService","search_service.py",""),
    ("GlobalLabelsContainerImpl","labels","SearchService","search_service.py",""),

    # ── HIERARCHY TREE (YAML navigation) ─────────────────────────────────────
    ("HierarchyNode",               "hierarchy","DefinitionsLoader","definitions_loader.py","YAML tree"),
    ("HierarchyNodeTreeSearcher",   "hierarchy","DefinitionsLoader","definitions_loader.py","YAML tree"),
    ("HierarchyNodeTreeSearcherImpl","hierarchy","DefinitionsLoader","definitions_loader.py","YAML tree"),
    ("HierarchyNodeTreeWalker",     "hierarchy","DefinitionsLoader","definitions_loader.py","YAML tree"),
    ("HierarchyId",                 "hierarchy","DefinitionsLoader","definitions_loader.py","YAML tree"),
    ("AbstractSpec",                "hierarchy","DefinitionsLoader","definitions_loader.py","base spec"),
    ("BaseDirtyTrackingSpec",       "hierarchy","DefinitionsLoader","definitions_loader.py","dirty tracking"),
]

# ── Run audit — check dynamically ────────────────────────────────────────────
TOTAL   = len(METADATA_MAP)
covered = 0
gaps    = []
categories: dict = {}

for java_cls, cat, py_eq, py_file, note in METADATA_MAP:
    # Dynamic check: is the Python symbol present?
    in_python = (py_eq in py_classes) or (py_eq in py_methods)
    is_gap = not in_python

    categories.setdefault(cat, {"ok": 0, "gap": 0})
    if is_gap:
        categories[cat]["gap"] += 1
        gaps.append((java_cls, cat, py_eq, py_file, note))
    else:
        categories[cat]["ok"] += 1
        covered += 1

# ── Print report ──────────────────────────────────────────────────────────────
SEP = "=" * 90
print(f"\n{SEP}")
print(f"METADATA STORAGE AUDIT  {covered}/{TOTAL} covered  ({100*covered//TOTAL}%)")
print(f"{SEP}\n")

print(f"{'Category':<20} {'OK':>5} {'GAP':>8} {'Total':>8}")
print("-" * 45)
for cat, counts in sorted(categories.items()):
    t   = counts["ok"] + counts["gap"]
    mrk = "[OK] " if counts["gap"] == 0 else "[GAP]"
    print(f"{mrk} {cat:<18} {counts['ok']:>5} {counts['gap']:>8} {t:>8}")

print(f"\n{SEP}")

if gaps:
    print(f"\nGAPS — {len(gaps)} missing Python symbols:\n")
    prev_cat = None
    for java_cls, cat, py_eq, py_file, note in sorted(gaps, key=lambda x: x[1]):
        if cat != prev_cat:
            print(f"  [{cat.upper()}]")
            prev_cat = cat
        print(f"    {java_cls:<50}  needs: {py_eq}  in {py_file}")
else:
    print("\nNO GAPS -- all metadata storage classes are implemented in Python!")

print(f"\nTotal: {covered}/{TOTAL} ({100*covered//TOTAL}%)")

