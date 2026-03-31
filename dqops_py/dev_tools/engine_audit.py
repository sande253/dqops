#!/usr/bin/env python3
"""
🔬 DQOps Execution Engine Audit

Comprehensive audit tool that maps Java execution engine classes to Python equivalents.
Supports multiple audit modes from quick overview to detailed class-level analysis.

Usage:
    python engine_audit.py              # Default: summary mode
    python engine_audit.py --quick      # Quick subsystem overview
    python engine_audit.py --full       # Full class-level audit
    python engine_audit.py --services   # Service file statistics
    python engine_audit.py --all        # Run all audit modes
"""

import ast
import argparse
import sys
from pathlib import Path
from typing import Dict, Set, List, Tuple

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ══════════════════════════════════════════════════════════════════════════════

SRC = Path(__file__).parent.parent / "src" / "dqops_py" / "services"

# Colors for terminal output (ANSI)
class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    END = "\033[0m"

def ok(text: str) -> str:
    return f"{Colors.GREEN}✅ {text}{Colors.END}"

def fail(text: str) -> str:
    return f"{Colors.RED}❌ {text}{Colors.END}"

def warn(text: str) -> str:
    return f"{Colors.YELLOW}⚠️  {text}{Colors.END}"

def header(text: str) -> str:
    return f"{Colors.BOLD}{Colors.CYAN}{text}{Colors.END}"

def section(text: str) -> str:
    return f"{Colors.BOLD}{Colors.BLUE}{text}{Colors.END}"


# ══════════════════════════════════════════════════════════════════════════════
# PYTHON CODE SCANNER
# ══════════════════════════════════════════════════════════════════════════════

class PythonScanner:
    """Scans Python service files for classes and methods."""

    def __init__(self, src_dir: Path):
        self.src_dir = src_dir
        self.methods: Dict[str, Set[str]] = {}
        self.classes: Dict[str, Set[str]] = {}
        self.lines: Dict[str, int] = {}
        self._scan()

    def _scan(self):
        if not self.src_dir.exists():
            print(f"{fail('Source directory not found')}: {self.src_dir}")
            return

        for f in sorted(self.src_dir.glob("*.py")):
            if f.name.startswith("_"):
                continue
            try:
                src = f.read_text(encoding="utf-8")
                tree = ast.parse(src)
                meths = {n.name for n in ast.walk(tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
                clses = {n.name for n in ast.walk(tree)
                         if isinstance(n, ast.ClassDef)}
                self.methods[f.name] = meths
                self.classes[f.name] = clses
                self.lines[f.name] = src.count("\n") + 1
            except Exception as e:
                print(f"{warn(f'Failed to parse {f.name}')}: {e}")

    def all_methods(self) -> Set[str]:
        result = set()
        for m in self.methods.values():
            result |= m
        return result

    def all_classes(self) -> Set[str]:
        result = set()
        for c in self.classes.values():
            result |= c
        return result


# ══════════════════════════════════════════════════════════════════════════════
# SUBSYSTEM DEFINITIONS (Quick Mode)
# ══════════════════════════════════════════════════════════════════════════════

SUBSYSTEMS = [
    # (subsystem, description, python_file, required_methods)
    ("checks/execution", "Check execution engine", "checks_engine.py",
     ["run_checks_with_filters"]),

    ("checks/jobs", "Job queue (async execution)", "job_queue.py",
     ["submit", "get_job", "cancel_job", "list_jobs"]),

    ("checks/ruleeval", "Rule evaluation service", "rules_engine.py",
     ["evaluate"]),

    ("checks/progress", "Execution progress events", "check_execution_progress.py",
     ["on_event", "to_dict"]),

    ("checks/scheduled", "Scheduled checks service", "scheduler.py",
     ["start", "shutdown"]),

    ("checks/comparison", "Table comparison service", "table_comparison_service.py",
     ["compare_tables", "run_comparison"]),

    ("sensors/runners", "Sensor execution service", "sensor_execution_service.py",
     ["execute_sensor"]),

    ("sensors/templates", "SQL template engine", "sql_template_engine.py",
     ["render", "render_sensor", "render_grouped"]),

    ("sensors/finder", "Sensor definition finder", "definitions_loader.py",
     ["load_sensor_catalog", "load_rule_catalog"]),

    ("rules/runners", "Python rule runner", "rules_engine.py",
     ["evaluate", "run_python_rule"]),

    ("rules/training", "Rule mining service", "rule_mining_service.py",
     ["propose_rules", "mine_rules"]),

    ("statistics/service", "Statistics collection", "stats_service.py",
     ["compute_and_persist", "latest_stats"]),

    ("errorsampling/service", "Error sampling service", "error_sampler_service.py",
     ["collect_error_samples"]),

    ("execution/parallel", "Parallel executor", "parallel_executor.py",
     ["run_checks_parallel", "run_tables_parallel"]),

    ("notifications", "Notification service", "notification_service.py",
     ["send_notification", "notify"]),

    ("incidents", "Incident service", "incident_service.py",
     ["list_incidents", "get_incident", "create_incident"]),

    ("lineage", "Data lineage service", "data_lineage_service.py",
     ["get_lineage_graph", "add_lineage_edge"]),

    ("catalog", "Catalog sync service", "catalog_sync_service.py",
     ["sync_catalog"]),
]


# ══════════════════════════════════════════════════════════════════════════════
# JAVA CLASS DEFINITIONS (Full Mode)
# ══════════════════════════════════════════════════════════════════════════════

JAVA_CLASSES = [
    # (java_class, subsystem, python_file, required_methods, notes)

    # ── checks / execution ────────────────────────────────────────────────────
    ("CheckExecutionService", "checks", "checks_engine.py", ["run_checks_with_filters"], ""),
    ("CheckExecutionServiceImpl", "checks", "checks_engine.py", ["run_checks_with_filters"], ""),
    ("TableCheckExecutionService", "checks", "checks_engine.py", ["run_checks_with_filters"], ""),
    ("CheckExecutionSummary", "checks", "checks_engine.py", ["_build_summary"], ""),
    ("CheckExecutionErrorSummary", "checks", "checks_engine.py", [], "data class"),
    ("RunChecksTarget", "checks", "checks_engine.py", [], "enum"),
    ("ExecutionContext", "checks", "checks_engine.py", [], "context"),

    # ── checks / jobs ─────────────────────────────────────────────────────────
    ("RunChecksQueueJob", "checks/jobs", "job_queue.py", ["submit"], ""),
    ("RunChecksOnTableQueueJob", "checks/jobs", "job_queue.py", ["submit"], ""),
    ("RunChecksParameters", "checks/jobs", "checks_engine.py", [], "data class"),
    ("RunChecksQueueJobResult", "checks/jobs", "job_queue.py", [], "data class"),
    ("RunChecksResult", "checks/jobs", "checks_engine.py", [], "data class"),

    # ── checks / progress ─────────────────────────────────────────────────────
    ("CheckExecutionProgressEvent", "checks/progress", "check_execution_progress.py", ["to_dict"], ""),
    ("CheckExecutionProgressListener", "checks/progress", "check_execution_progress.py", ["on_event"], ""),
    ("CheckExecutionFinishedEvent", "checks/progress", "check_execution_progress.py", ["to_dict"], ""),
    ("ExecuteChecksOnTableStartEvent", "checks/progress", "check_execution_progress.py", ["to_dict"], ""),
    ("RuleExecutedEvent", "checks/progress", "check_execution_progress.py", ["to_dict"], ""),
    ("SensorExecutedEvent", "checks/progress", "check_execution_progress.py", [], "event"),

    # ── checks / rule evaluation ──────────────────────────────────────────────
    ("RuleEvaluationService", "checks/ruleeval", "rules_engine.py", ["evaluate"], ""),
    ("RuleEvaluationServiceImpl", "checks/ruleeval", "rules_engine.py", ["evaluate"], ""),
    ("RuleEvaluationResult", "checks/ruleeval", "rules_engine.py", [], "data class"),
    ("RuleExecutionResult", "checks/ruleeval", "rules_engine.py", ["to_dict"], ""),
    ("HistoricDataPoint", "checks/ruleeval", "rules_engine.py", [], ""),

    # ── checks / rule runners ─────────────────────────────────────────────────
    ("DataQualityRuleRunner", "rules/runners", "rules_engine.py", ["evaluate"], ""),
    ("PythonRuleRunner", "rules/runners", "rules_engine.py", ["run_python_rule"], ""),
    ("RuleRunnerFactory", "rules/runners", "rules_engine.py", [], "factory"),

    # ── checks / rule finder ──────────────────────────────────────────────────
    ("RuleDefinitionFindService", "rules/finder", "definitions_loader.py", ["load_rule_catalog"], ""),
    ("RuleDefinitionFindResult", "rules/finder", "definitions_loader.py", [], "data class"),

    # ── checks / rule training ────────────────────────────────────────────────
    ("RuleModelTrainingQueue", "rules/training", "rule_mining_service.py", ["propose_rules"], ""),

    # ── checks / scheduled ────────────────────────────────────────────────────
    ("ScheduledChecksCollection", "checks/scheduled", "scheduled_checks_service.py", ["add_table", "to_dict"], ""),
    ("ScheduledTargetChecksFindService", "checks/scheduled", "scheduled_checks_service.py", ["find_checks_for_schedule_group"], ""),

    # ── checks / comparison ───────────────────────────────────────────────────
    ("ComparisonDataHolder", "checks/comparison", "table_comparison_service.py", ["compare_tables"], ""),
    ("ComparedValue", "checks/comparison", "table_comparison_service.py", [], "data class"),

    # ── sensors / runner ──────────────────────────────────────────────────────
    ("DataQualitySensorRunner", "sensors/runners", "sensor_execution_service.py", ["execute_sensor"], ""),
    ("SensorExecutionResult", "sensors/runners", "sensor_execution_service.py", ["to_dict"], ""),
    ("SensorExecutionRunParameters", "sensors/runners", "sensor_execution_service.py", ["to_template_context"], ""),

    # ── sensors / grouping ────────────────────────────────────────────────────
    ("AbstractGroupedSensorExecutor", "sensors/grouping", "sql_template_engine.py", ["render_grouped"], ""),
    ("GroupedSensorsCollection", "sensors/grouping", "sql_template_engine.py", ["render_grouped"], ""),

    # ── sensors / finder ──────────────────────────────────────────────────────
    ("SensorDefinitionFindService", "sensors/finder", "definitions_loader.py", ["load_sensor_catalog"], ""),

    # ── sqltemplates / rendering ──────────────────────────────────────────────
    ("JinjaTemplateRenderService", "sqltemplates", "sql_template_engine.py", ["render", "render_sensor"], ""),
    ("JinjaSqlTemplateSensorRunner", "sqltemplates", "sql_template_engine.py", ["render_sensor"], ""),
    ("ErrorSamplingRenderParameters", "sqltemplates", "sql_template_engine.py", ["render_error_sampling"], ""),

    # ── sqltemplates / grouping ───────────────────────────────────────────────
    ("SqlQueryFragmentsParser", "sqltemplates/grouping", "sql_template_engine.py", ["parse_sql_fragments"], ""),

    # ── statistics / service ──────────────────────────────────────────────────
    ("StatisticsCollectorsExecutionService", "statistics", "stats_service.py", ["compute_and_persist"], ""),
    ("TableMetadataConfigService", "statistics", "stats_service.py", ["compute_and_persist"], ""),

    # ── statistics / jobs ─────────────────────────────────────────────────────
    ("CollectStatisticsQueueJob", "statistics/jobs", "job_queue.py", ["submit"], ""),

    # ── error sampling / service ──────────────────────────────────────────────
    ("ErrorSamplerExecutionService", "errorsampling", "error_sampler_service.py", ["collect_error_samples"], ""),
    ("TableErrorSamplerExecutionService", "errorsampling", "error_sampler_service.py", ["collect_error_samples_for_table"], ""),

    # ── error sampling / jobs ─────────────────────────────────────────────────
    ("CollectErrorSamplesQueueJob", "errorsampling/jobs", "job_queue.py", ["submit"], ""),

    # ── parallel execution ────────────────────────────────────────────────────
    ("ParallelCheckExecutor", "parallel", "parallel_executor.py", ["run_checks_parallel"], ""),
]


# ══════════════════════════════════════════════════════════════════════════════
# AUDIT FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def audit_quick(scanner: PythonScanner) -> Tuple[int, int]:
    """Quick subsystem-level audit."""
    print()
    print(header("═" * 100))
    print(header("  ⚡ QUICK AUDIT — Subsystem Overview"))
    print(header("═" * 100))
    print()

    print(f"{'Subsystem':<25} {'Python File':<35} {'Lines':>6}  {'Status'}")
    print("─" * 100)

    passed = 0
    failed = 0

    for subsystem, desc, py_file, required_methods in SUBSYSTEMS:
        methods = scanner.methods.get(py_file, set())
        lines = scanner.lines.get(py_file, 0)
        missing = [m for m in required_methods if m not in methods]

        if missing:
            status = f"{Colors.RED}❌ MISSING: {', '.join(missing)}{Colors.END}"
            failed += 1
        else:
            status = f"{Colors.GREEN}✅ OK{Colors.END}"
            passed += 1

        print(f"{subsystem:<25} {py_file:<35} {lines:>6}  {status}")

    print("─" * 100)
    total = passed + failed
    pct = (passed / total * 100) if total > 0 else 0
    print(f"\n{'Result:':<25} {passed}/{total} subsystems ({pct:.0f}%)")

    return passed, failed


def audit_full(scanner: PythonScanner) -> Tuple[int, int, List]:
    """Full class-level audit."""
    print()
    print(header("═" * 120))
    print(header("  🔬 FULL AUDIT — Java Class Mapping"))
    print(header("═" * 120))
    print()

    print(f"{'Java Class':<45} {'Subsystem':<22} {'Python File':<32} {'Status'}")
    print("─" * 120)

    passed = 0
    failed = 0
    gaps = []

    for java_cls, subsystem, py_file, req_methods, notes in JAVA_CLASSES:
        methods = scanner.methods.get(py_file, set())
        missing = [m for m in req_methods if m not in methods]

        if not req_methods:
            # Data class, enum, etc. - no methods required
            status = f"{Colors.GREEN}✅ OK{Colors.END}" + (f" ({notes})" if notes else "")
            passed += 1
        elif missing:
            status = f"{Colors.RED}❌ MISSING: {', '.join(missing)}{Colors.END}"
            gaps.append((java_cls, py_file, missing))
            failed += 1
        else:
            status = f"{Colors.GREEN}✅ OK{Colors.END}" + (f" ({notes})" if notes else "")
            passed += 1

        print(f"{java_cls:<45} {subsystem:<22} {py_file:<32} {status}")

    print("─" * 120)
    total = passed + failed
    pct = (passed / total * 100) if total > 0 else 0
    print(f"\n{'Result:':<45} {passed}/{total} classes ({pct:.0f}%)")

    return passed, failed, gaps


def audit_services(scanner: PythonScanner):
    """Service file statistics."""
    print()
    print(header("═" * 90))
    print(header("  📊 SERVICE FILES — Statistics"))
    print(header("═" * 90))
    print()

    print(f"{'File':<40} {'Lines':>7} {'Methods':>9} {'Classes':>9}")
    print("─" * 90)

    total_lines = 0
    total_methods = 0
    total_classes = 0

    for fname in sorted(scanner.methods.keys()):
        lines = scanner.lines.get(fname, 0)
        methods = len(scanner.methods.get(fname, set()))
        classes = len(scanner.classes.get(fname, set()))

        total_lines += lines
        total_methods += methods
        total_classes += classes

        print(f"{fname:<40} {lines:>7} {methods:>9} {classes:>9}")

    print("─" * 90)
    print(f"{'TOTAL':<40} {total_lines:>7} {total_methods:>9} {total_classes:>9}")
    print()
    print(f"  📁 {len(scanner.methods)} service files")
    print(f"  📝 {total_lines:,} lines of code")
    print(f"  🔧 {total_methods} methods")
    print(f"  📦 {total_classes} classes")


def print_summary(quick_result, full_result, gaps):
    """Print overall summary."""
    print()
    print(header("═" * 80))
    print(header("  📋 SUMMARY"))
    print(header("═" * 80))
    print()

    q_passed, q_failed = quick_result
    f_passed, f_failed, _ = full_result

    # Quick audit
    q_total = q_passed + q_failed
    q_pct = (q_passed / q_total * 100) if q_total > 0 else 0
    q_status = ok(f"{q_passed}/{q_total}") if q_failed == 0 else fail(f"{q_passed}/{q_total}")
    print(f"  ⚡ Subsystem Coverage:  {q_status} ({q_pct:.0f}%)")

    # Full audit
    f_total = f_passed + f_failed
    f_pct = (f_passed / f_total * 100) if f_total > 0 else 0
    f_status = ok(f"{f_passed}/{f_total}") if f_failed == 0 else fail(f"{f_passed}/{f_total}")
    print(f"  🔬 Class Coverage:      {f_status} ({f_pct:.0f}%)")

    # Gaps
    if gaps:
        print()
        print(section("  ⚠️  GAPS FOUND:"))
        for cls, f, missing in gaps[:10]:  # Show first 10
            print(f"      {cls:<40} → {', '.join(missing)}")
        if len(gaps) > 10:
            print(f"      ... and {len(gaps) - 10} more")
    else:
        print()
        print(ok("  No gaps found — all required methods implemented!"))

    print()


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="🔬 DQOps Execution Engine Audit Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python engine_audit.py              # Summary mode (default)
  python engine_audit.py --quick      # Quick subsystem overview
  python engine_audit.py --full       # Full class-level audit
  python engine_audit.py --services   # Service file statistics
  python engine_audit.py --all        # Run all audit modes
        """
    )

    parser.add_argument("--quick", "-q", action="store_true",
                        help="Quick subsystem-level audit")
    parser.add_argument("--full", "-f", action="store_true",
                        help="Full Java class-level audit")
    parser.add_argument("--services", "-s", action="store_true",
                        help="Service file statistics")
    parser.add_argument("--all", "-a", action="store_true",
                        help="Run all audit modes")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")

    args = parser.parse_args()

    # Disable colors if requested
    if args.no_color:
        Colors.GREEN = Colors.RED = Colors.YELLOW = ""
        Colors.BLUE = Colors.CYAN = Colors.BOLD = Colors.END = ""

    # Banner
    print()
    print(header("╔══════════════════════════════════════════════════════════════════════════════╗"))
    print(header("║           🔬 DQOps Execution Engine Audit                                    ║"))
    print(header("║           Java → Python Migration Coverage Tool                              ║"))
    print(header("╚══════════════════════════════════════════════════════════════════════════════╝"))

    # Scan Python files
    scanner = PythonScanner(SRC)

    if not scanner.methods:
        print(fail("\nNo Python service files found!"))
        print(f"Expected path: {SRC}")
        sys.exit(1)

    print(f"\n  📁 Scanned {len(scanner.methods)} service files")
    print(f"  🔧 Found {len(scanner.all_methods())} methods")
    print(f"  📦 Found {len(scanner.all_classes())} classes")

    # Default to summary if no mode specified
    if not (args.quick or args.full or args.services or args.all):
        args.all = True  # Default behavior

    quick_result = (0, 0)
    full_result = (0, 0, [])

    # Run selected audits
    if args.quick or args.all:
        quick_result = audit_quick(scanner)

    if args.full or args.all:
        full_result = audit_full(scanner)

    if args.services or args.all:
        audit_services(scanner)

    # Print summary if running multiple audits
    if args.all:
        print_summary(quick_result, full_result, full_result[2])

    # Exit code
    total_failures = quick_result[1] + full_result[1]
    sys.exit(0 if total_failures == 0 else 1)


if __name__ == "__main__":
    main()

