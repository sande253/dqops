# 🛠️ DQOps Development Tools

<p align="center">
  <strong>Audit & Verification Scripts for Java→Python Migration</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Scripts-11-blue?style=for-the-badge" alt="Scripts">
  <img src="https://img.shields.io/badge/Python-3.9+-green?style=for-the-badge" alt="Python">
  <img src="https://img.shields.io/badge/Purpose-Development-orange?style=for-the-badge" alt="Purpose">
</p>

---

> ⚠️ **Development Only** — These scripts are maintenance utilities, not part of the production application.

> 📍 **Important** — All scripts must be run from the `dqops_py/` directory.

---

## 📋 Quick Reference

| Script | Description | Type |
|:-------|:------------|:----:|
| 🔌 `connector_check.py` | Quick connector coverage check | ⚡ Quick |
| 🔍 `audit_connectors.py` | Detailed connector method audit | 📊 Detailed |
| 🛣️ `count_routes.py` | Count Flask routes + controller mapping | 📊 Detailed |
| 🔬 `engine_audit.py` | Execution engine audit (multi-mode) | 🔬 Full |
| 🚨 `incident_audit.py` | Incident management class mapping | 📊 Detailed |
| 💾 `metadata_audit.py` | Metadata storage class mapping | 📊 Detailed |
| ⏰ `scheduling_audit.py` | Scheduling subsystem mapping | 📊 Detailed |
| 📝 `model_fields.py` | Inspect SQLModel field definitions | ⚡ Quick |
| ✅ `syntax_check_all.py` | Syntax check all Python files | ⚡ Quick |
| 📄 `run_syntax_check.py` | Syntax check with file output | 📄 File |

---

## 🔌 connector_check.py

> Quick verification that all 19 database connectors implement required interface methods.

<details>
<summary><b>📋 Methods Checked</b></summary>

```
✓ table_exists          ✓ count_rows           ✓ duplicates_percent
✓ accepted_values_...   ✓ regex_invalid_...    ✓ column_exists
✓ null_percent          ✓ value_out_of_range   ✓ max_timestamp_age
✓ list_columns          ✓ column_stats
```
</details>

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/connector_check.py
```

### 📤 Output

```
Connector                        Lines  Methods  Status
────────────────────────────────────────────────────────
bigquery.py                        245       15  ✅ OK
clickhouse.py                      198       14  ✅ OK
postgres.py                        180       14  ✅ OK
snowflake.py                       220       14  ✅ OK
...
────────────────────────────────────────────────────────
RESULT: ✅ ALL OK - 100% implemented
```

---

## 🔍 audit_connectors.py

> Detailed audit with method-level coverage analysis. More verbose output than `connector_check.py`.

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/audit_connectors.py
```

### 📤 Output

```
File                                Lines  Methods  Missing
══════════════════════════════════════════════════════════════
bigquery.py                           245       15  ✅
postgres.py                           180       14  ✅
mysql.py                              165       14  ✅
══════════════════════════════════════════════════════════════
✅ ALL CONNECTORS FULLY IMPLEMENT the required interface.
```

---

## 🛣️ count_routes.py

> Counts REST routes per Flask blueprint and maps Java controllers to Python files.

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/count_routes.py
```

### 📤 Output

```
📊 ROUTE COUNT BY BLUEPRINT
────────────────────────────────────
api.py                      12 routes
api_checks.py               28 routes
api_extended.py             35 routes
api_full.py                 45 routes
────────────────────────────────────
TOTAL                      120 routes

📋 JAVA CONTROLLER → PYTHON MAPPING
────────────────────────────────────────────────────────────────
ConnectionsController      → api.py + api_full.py           ✅
TablesController           → api_checks.py                  ✅
IncidentsController        → api.py + api_extended.py       ✅
────────────────────────────────────────────────────────────────
Coverage: 35/35 controllers (100%)
```

---

## 🔬 engine_audit.py

> **Comprehensive execution engine audit tool** — Consolidated from `engine_audit.py` + `full_engine_audit.py`

Supports multiple audit modes from quick subsystem overview to detailed class-level analysis.

### ▶️ Usage Modes

```bash
cd dqops_py

# Default: Run all audit modes
python dev_tools/engine_audit.py

# Quick subsystem overview
python dev_tools/engine_audit.py --quick

# Full Java class mapping
python dev_tools/engine_audit.py --full

# Service file statistics
python dev_tools/engine_audit.py --services

# All modes combined
python dev_tools/engine_audit.py --all

# Disable colors (for CI/CD)
python dev_tools/engine_audit.py --no-color
```

### 📤 Output (--quick)

```
═══════════════════════════════════════════════════════════════════════════════
  ⚡ QUICK AUDIT — Subsystem Overview
═══════════════════════════════════════════════════════════════════════════════

Subsystem                 Python File                         Lines  Status
────────────────────────────────────────────────────────────────────────────────
checks/execution          checks_engine.py                      420  ✅ OK
checks/jobs               job_queue.py                          320  ✅ OK
checks/ruleeval           rules_engine.py                       280  ✅ OK
sensors/templates         sql_template_engine.py                450  ✅ OK
────────────────────────────────────────────────────────────────────────────────

Result:                   18/18 subsystems (100%)
```

### 📤 Output (--full)

```
═══════════════════════════════════════════════════════════════════════════════
  🔬 FULL AUDIT — Java Class Mapping
═══════════════════════════════════════════════════════════════════════════════

Java Class                                    Subsystem              Python File                      Status
────────────────────────────────────────────────────────────────────────────────────────────────────────────────
CheckExecutionService                         checks                 checks_engine.py                 ✅ OK
RunChecksQueueJob                             checks/jobs            job_queue.py                     ✅ OK
RuleEvaluationService                         checks/ruleeval        rules_engine.py                  ✅ OK
────────────────────────────────────────────────────────────────────────────────────────────────────────────────

Result:                                       55/55 classes (100%)
```

### 📤 Output (--services)

```
═══════════════════════════════════════════════════════════════════════════════
  📊 SERVICE FILES — Statistics
═══════════════════════════════════════════════════════════════════════════════

File                                      Lines  Methods  Classes
──────────────────────────────────────────────────────────────────────────────
checks_engine.py                            420       18        2
job_queue.py                                320       12        3
rules_engine.py                             280       10        1
sql_template_engine.py                      450       15        2
──────────────────────────────────────────────────────────────────────────────
TOTAL                                      4250      150       25

  📁 20 service files
  📝 4,250 lines of code
  🔧 150 methods
  📦 25 classes
```

<details>
<summary><b>📋 Subsystems Covered</b></summary>

| Subsystem | Python File |
|-----------|-------------|
| `checks/execution` | `checks_engine.py` |
| `checks/jobs` | `job_queue.py` |
| `checks/ruleeval` | `rules_engine.py` |
| `checks/progress` | `check_execution_progress.py` |
| `checks/scheduled` | `scheduler.py` |
| `checks/comparison` | `table_comparison_service.py` |
| `sensors/runners` | `sensor_execution_service.py` |
| `sensors/templates` | `sql_template_engine.py` |
| `sensors/finder` | `definitions_loader.py` |
| `rules/runners` | `rules_engine.py` |
| `rules/training` | `rule_mining_service.py` |
| `statistics/service` | `stats_service.py` |
| `errorsampling/service` | `error_sampler_service.py` |
| `execution/parallel` | `parallel_executor.py` |
| `notifications` | `notification_service.py` |
| `incidents` | `incident_service.py` |
| `lineage` | `data_lineage_service.py` |
| `catalog` | `catalog_sync_service.py` |
</details>


---

## 🚨 incident_audit.py

> Maps Java incident management classes to Python implementation.

<details>
<summary><b>📋 Categories Checked</b></summary>

- 🎮 Controllers
- 💾 Data Services
- 📦 Storage/Snapshot
- 📝 Models
- 🔔 Notification Services
- 📥 Import Queue
</details>

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/incident_audit.py
```

### 📤 Output

```
Java Class                    Category        Python File              Status
═══════════════════════════════════════════════════════════════════════════════
IncidentsController           controller      api.py                   ✅
IncidentsDataService          data_svc        incident_service.py      ✅
IncidentNotificationService   notification    notification_service.py  ✅
═══════════════════════════════════════════════════════════════════════════════
Incident Management: 45/45 classes (100%)
```

---

## 💾 metadata_audit.py

> Maps Java metadata/storage/model classes to Python equivalents.

<details>
<summary><b>📋 Categories Checked</b></summary>

- 🗄️ DB Persistence Models (SQLModel)
- 📋 Core Pydantic Models
- 📁 YAML File Storage Services
- 🔍 Search Filters
- 💼 Data Services
</details>

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/metadata_audit.py
```

### 📤 Output

```
Scanned: 85 classes, 320 methods

Java Class              Category      Python Equivalent     Status
═══════════════════════════════════════════════════════════════════
ResultRun               db_model      ResultRun             ✅
CheckResultRow          db_model      CheckResultRow        ✅
ConnectionSpec          spec_model    ConnectionConfig      ✅
═══════════════════════════════════════════════════════════════════
Metadata Storage: 60/60 classes (100%)
```

---

## ⏰ scheduling_audit.py

> Maps Java scheduling classes to Python implementation.

<details>
<summary><b>📋 Categories Checked</b></summary>

- 📅 Cron Schedule Specs
- ⚙️ Scheduler Service
- 🔍 Scheduled Checks Finder
- 🔄 Schedule Change Detection
- 📋 Job Queue Core
- 📊 Job Status/Models
</details>

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/scheduling_audit.py
```

### 📤 Output

```
Python: 85 classes, 320 methods
Scheduling-related: ['SchedulerService', 'ScheduleDB', 'JobRecord']

Java Class              Category         Python Equivalent     Status
═══════════════════════════════════════════════════════════════════════
CronScheduleSpec        cron_spec        ScheduleDB            ✅
JobSchedulerService     scheduler_svc    SchedulerService      ✅
DqoJobQueue             job_queue        JobQueue              ✅
═══════════════════════════════════════════════════════════════════════
Scheduling: 55/55 classes (100%)
```

---

## 📝 model_fields.py

> Quick utility to inspect SQLModel field definitions in `persist.py`.

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/model_fields.py
```

### 📤 Output

```
📋 Model Field Definitions
───────────────────────────────────────────────────────────────
ResultRun:        ['id', 'connection_name', 'schema_name', 'table_name', 'executed_at']
CheckResultRow:   ['id', 'run_id', 'check_name', 'column_name', 'severity', 'actual_value']
ScheduleDB:       ['id', 'connection', 'table', 'cron', 'enabled', 'last_run', 'next_run']
```

---

## ✅ syntax_check_all.py

> Syntax checks all Python files. Console output only.

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/syntax_check_all.py
```

### 📤 Output (Success)

```
[src/dqops_py]                    45 files ✅
[../distribution/python/dqops]   32 files ✅
[tests]                          28 files ✅
─────────────────────────────────────────────
Total: 105 files ✅  |  0 errors

✅ All files passed syntax check.
```

### 📤 Output (Failure)

```
[src/dqops_py]  44 files ✅  |  1 error ❌

═══ ERRORS ═══
❌ SYNTAX  src/dqops_py/services/broken.py  line 42: invalid syntax

Exit code: 1
```

---

## 📄 run_syntax_check.py

> Same as above, but also writes results to `syntax_result.txt`.

### ▶️ Usage

```bash
cd dqops_py
python dev_tools/run_syntax_check.py
```

### 📤 Output

```
✅ OK  src/dqops_py/app.py
✅ OK  src/dqops_py/asgi.py
✅ OK  src/dqops_py/cli.py
...
─────────────────────────────────────────────
Total: 105 files ✅  |  0 errors
PASSED

📄 Results saved to: syntax_result.txt
```

---

## 🚀 Run All Audits

```bash
cd dqops_py

# ⚡ Quick Checks
python dev_tools/connector_check.py
python dev_tools/syntax_check_all.py

# 📊 Detailed Audits  
python dev_tools/count_routes.py
python dev_tools/engine_audit.py --quick

# 🔬 Full Audits
python dev_tools/engine_audit.py --all
python dev_tools/incident_audit.py
python dev_tools/metadata_audit.py
python dev_tools/scheduling_audit.py
```

---

## 📊 Exit Codes

| Script | ✅ Exit 0 | ❌ Exit 1 |
|--------|----------|----------|
| `syntax_check_all.py` | All files pass | Errors found |
| `run_syntax_check.py` | All files pass | Errors found |
| Other scripts | N/A | N/A |

---

## 💡 Technical Notes

| Feature | Details |
|---------|---------|
| 🐍 **Parser** | Python `ast` module (no external deps) |
| 📂 **Paths** | Relative to `dqops_py/` directory |
| 🔤 **Encoding** | UTF-8 (Windows compatible) |
| 🔒 **Read-only** | Scripts do not modify any files |

---

<p align="center">
  <sub>Built for DQOps Java→Python Migration • February 2026</sub>
</p>

