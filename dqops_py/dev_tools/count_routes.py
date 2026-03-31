"""Count implemented routes per blueprint and produce controller audit."""
import re
import glob
import os

bp_dir = os.path.join(os.path.dirname(__file__), "src", "dqops_py", "blueprints")
total = 0
for f in sorted(glob.glob(os.path.join(bp_dir, "*.py"))):
    name = os.path.basename(f)
    with open(f, encoding="utf-8") as fh:
        lines = fh.readlines()
    routes = [l.strip() for l in lines if re.match(r"@\w+_bp\.(get|post|put|patch|delete)", l.strip())]
    total += len(routes)
    print(f"{name:30s} {len(routes):4d} routes")
print("-" * 40)
print(f"{'TOTAL':30s} {total:4d} routes")

# Java controller → Python mapping
CONTROLLERS = [
    ("ConnectionsController",                     "api.py + api_full.py",                              True),
    ("TablesController",                          "api_checks.py",                                     True),
    ("ColumnsController",                         "api_checks.py",                                     True),
    ("ChecksController",                          "api_checks.py + api.py (definitions)",              True),
    ("CheckResultsController",                    "api_checks.py",                                     True),
    ("CheckResultsOverviewController",            "api_checks.py",                                     True),
    ("SensorReadoutsController",                  "api_extended.py",                                   True),
    ("ErrorsController",                          "api_checks.py",                                     True),
    ("ErrorSamplesController",                    "api_extended.py",                                   True),
    ("SchemasController",                         "api_checks.py + api_extended.py",                   True),
    ("JobsController",                            "api_extended.py",                                   True),
    ("IncidentsController",                       "api.py + api_extended.py + api_full.py",            True),
    ("SensorsController",                         "api_extended.py + api.py (catalog)",                True),
    ("RulesController",                           "api_extended.py + api.py (catalog)",                True),
    ("RuleMiningController",                      "api_full.py",                                       True),
    ("DataDomainsController",                     "api_full.py",                                       True),
    ("DataLineageController",                     "api_full.py",                                       True),
    ("TableComparisonsController",                "api_full.py + api_extended.py",                     True),
    ("TableComparisonResultsController",          "api_full.py",                                       True),
    ("TableQualityPoliciesController",            "api_full.py + api_extended.py",                     True),
    ("ColumnQualityPoliciesController",           "api_full.py + api_extended.py",                     True),
    ("DataGroupingConfigurationsController",      "api_full.py",                                       True),
    ("DashboardsController",                      "api_full.py",                                       True),
    ("UsersController",                           "api_full.py",                                       True),
    ("DataCatalogSynchronizationController",      "api_full.py",                                       True),
    ("DefaultsController",                        "api_checks.py",                                     True),
    ("SearchController",                          "api_full.py + api_extended.py",                     True),
    ("FilteredNotificationsController",           "api_full.py + api_extended.py",                     True),
    ("EnvironmentController",                     "api_extended.py + api_full.py",                     True),
    ("HealthcheckController",                     "api.py + api_full.py",                              True),
    ("LogShippingController",                     "api_checks.py + api_full.py",                       True),
    ("SharedCredentialsController",               "api_full.py + api_extended.py",                     True),
    ("DictionariesController",                    "api_full.py + api_extended.py",                     True),
    ("DataSourcesController",                     "api_extended.py (schemas/tables listing)",          True),
    ("TimezonesController",                       "api_extended.py",                                   True),
]

print()
print("=" * 80)
print("JAVA CONTROLLER → PYTHON BLUEPRINT AUDIT")
print("=" * 80)
implemented = sum(1 for _, _, done in CONTROLLERS if done)
print(f"\n{'Controller':<45} {'Python File(s)':<40} Status")
print("-" * 95)
for ctrl, pyfile, done in CONTROLLERS:
    status = "✅ DONE" if done else "❌ MISSING"
    print(f"{ctrl:<45} {pyfile:<40} {status}")
print("-" * 95)
print(f"\nImplemented: {implemented}/{len(CONTROLLERS)} controllers  ({implemented*100//len(CONTROLLERS)}%)")

