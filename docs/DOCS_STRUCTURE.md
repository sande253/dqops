# 📚 DQOps Documentation Structure

<p align="center">
  <strong>Complete Guide to the docs/ Directory</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Directories-20+-blue?style=for-the-badge" alt="Directories">
  <img src="https://img.shields.io/badge/Format-MkDocs-green?style=for-the-badge" alt="MkDocs">
  <img src="https://img.shields.io/badge/Output-dqops.com%2Fdocs-orange?style=for-the-badge" alt="Website">
</p>

---

## 🎯 Purpose

The `docs/` directory contains the **MkDocs source files** for the DQOps documentation website published at [https://dqops.com/docs](https://dqops.com/docs).

```
docs/                           ← MkDocs source directory
  ├── *.md                      ← Markdown content files
  ├── images/                   ← Screenshots and diagrams
  ├── stylesheets/              ← Custom CSS
  ├── javascripts/              ← Custom JS
  └── mkdocs.yml (parent)       ← MkDocs configuration
```

---

## 📁 Directory Overview

| # | Directory | Description | Files |
|:-:|-----------|-------------|:-----:|
| 1 | 📖 `getting-started/` | Quick start tutorials | 5 |
| 2 | 📦 `dqops-installation/` | Installation guides | 5 |
| 3 | 💡 `dqo-concepts/` | Core concepts & architecture | 20+ |
| 4 | ✅ `checks/` | Check reference (column & table) | 100+ |
| 5 | 📊 `categories-of-data-quality-checks/` | Check category guides | 22 |
| 6 | 🗄️ `data-sources/` | Database connector docs | 31 |
| 7 | 💻 `command-line-interface/` | CLI command reference | 16 |
| 8 | 🔌 `client/` | REST API client docs | 70+ |
| 9 | 🔗 `integrations/` | Third-party integrations | 9+ |
| 10 | 📋 `examples/` | Usage examples | 10+ |
| 11 | 📝 `reference/` | Technical reference | 20+ |
| 12 | 🛠️ `working-with-dqo/` | How-to guides | 16 |
| 13 | 🔄 `migration/` | Java→Python migration docs | 4 |
| 14 | 🎨 `stylesheets/` | Custom CSS | - |
| 15 | 📜 `javascripts/` | Custom JavaScript | - |
| 16 | 🖼️ `images/` | Screenshots & diagrams | - |
| 17 | 🧩 `partials/` | MkDocs template partials | - |

---

## 1️⃣ getting-started/

> 🚀 **Quick start tutorials for new users**

| File | Description |
|------|-------------|
| `index.md` | Getting started overview |
| `installation.md` | Quick installation guide |
| `add-data-source-connection.md` | Connect your first database |
| `review-results-and-run-monitoring-checks.md` | Run first checks |
| `review-results-on-dashboards.md` | View results in dashboards |

**Audience:** New users, evaluators

---

## 2️⃣ dqops-installation/

> 📦 **Detailed installation guides for all platforms**

| File | Description |
|------|-------------|
| `index.md` | Installation options overview |
| `install-dqops-using-pip.md` | Python pip installation |
| `run-dqops-as-docker-container.md` | Docker deployment |
| `install-dqops-from-github.md` | Source installation |
| `install-dqops-from-release-package.md` | Release package install |

**Audience:** DevOps, System administrators

---

## 3️⃣ dqo-concepts/

> 💡 **Core concepts and architecture documentation**

### Main Files

| File | Description |
|------|-------------|
| `index.md` | Concepts overview |
| `data-quality-process.md` | DQ workflow explanation |
| `data-quality-rule-mining.md` | Auto rule discovery |
| `configuring-data-sources.md` | Connection setup |
| `configuring-table-metadata.md` | Table configuration |
| `configuring-data-quality-checks-and-rules.md` | Check/rule setup |
| `running-data-quality-checks.md` | Execution guide |
| `data-observability.md` | Monitoring concepts |
| `dqops-user-home-folder.md` | User home structure |
| `dqops-user-interface-overview.md` | UI walkthrough |
| `grouping-data-quality-issues-to-incidents.md` | Incident management |
| `incremental-data-quality-monitoring.md` | Incremental checks |
| `data-quality-dimensions.md` | DQ dimensions explained |
| `data-quality-error-sampling.md` | Error sampling feature |
| `data-storage-of-data-quality-results.md` | Result storage |
| `command-line-interface.md` | CLI overview |
| `types-of-data-quality-dashboards.md` | Dashboard types |
| `definition-of-data-quality-kpis.md` | KPI definitions |
| `auditing-data-quality-with-time-periods.md` | Time-based auditing |
| `measuring-data-quality-with-data-grouping.md` | Data grouping |

### Subdirectories

| Directory | Description |
|-----------|-------------|
| `architecture/` | System architecture diagrams |
| `definition-of-data-quality-checks/` | Check type definitions |

**Audience:** Data engineers, Architects, All users

---

## 4️⃣ checks/

> ✅ **Complete data quality check reference**

### Structure

```
checks/
├── index.md              ← Check overview
├── column/               ← Column-level checks (19 categories)
│   ├── accepted_values/
│   ├── accuracy/
│   ├── anomaly/
│   ├── bool/
│   ├── comparisons/
│   ├── conversions/
│   ├── custom_sql/
│   ├── datatype/
│   ├── datetime/
│   ├── integrity/
│   ├── nulls/
│   ├── numeric/
│   ├── patterns/
│   ├── pii/
│   ├── schema/
│   ├── text/
│   ├── uniqueness/
│   └── whitespace/
└── table/                ← Table-level checks (9 categories)
    ├── accuracy/
    ├── availability/
    ├── comparisons/
    ├── custom_sql/
    ├── schema/
    ├── timeliness/
    ├── uniqueness/
    └── volume/
```

### Check Categories

| Category | Level | Description |
|----------|:-----:|-------------|
| `accepted_values` | Column | Valid value sets |
| `accuracy` | Both | Cross-reference accuracy |
| `anomaly` | Column | Statistical anomalies |
| `availability` | Table | Table existence |
| `bool` | Column | Boolean validations |
| `comparisons` | Both | Cross-table comparison |
| `conversions` | Column | Type conversion checks |
| `custom_sql` | Both | Custom SQL checks |
| `datatype` | Column | Data type validation |
| `datetime` | Column | Date/time checks |
| `integrity` | Column | Referential integrity |
| `nulls` | Column | Null value checks |
| `numeric` | Column | Numeric validations |
| `patterns` | Column | Regex pattern matching |
| `pii` | Column | PII detection |
| `schema` | Both | Schema validation |
| `text` | Column | Text analysis |
| `timeliness` | Table | Data freshness |
| `uniqueness` | Both | Duplicate detection |
| `volume` | Table | Row count checks |
| `whitespace` | Column | Whitespace issues |

**Audience:** Data engineers, Analysts, DQ specialists

---

## 5️⃣ categories-of-data-quality-checks/

> 📊 **Category-based check guides with examples**

| File | Check Category |
|------|----------------|
| `how-to-detect-accuracy-data-quality-issues.md` | Accuracy |
| `how-to-detect-anomaly-data-quality-issues.md` | Anomaly |
| `how-to-detect-bad-values-not-matching-patterns.md` | Patterns |
| `how-to-detect-blank-and-whitespace-values.md` | Whitespace |
| `how-to-detect-data-quality-issues-in-bool-fields.md` | Boolean |
| `how-to-detect-data-quality-issues-in-numeric-fields.md` | Numeric |
| `how-to-detect-data-quality-issues-in-text-fields.md` | Text |
| `how-to-detect-data-quality-issues-with-custom-sql.md` | Custom SQL |
| `how-to-detect-data-referential-integrity-issues.md` | Integrity |
| `how-to-detect-data-type-changes.md` | Datatype |
| `how-to-detect-data-uniqueness-issues-and-duplicates.md` | Uniqueness |
| `how-to-detect-data-volume-issues-and-changes.md` | Volume |
| `how-to-detect-empty-or-incomplete-columns-with-nulls.md` | Nulls |
| `how-to-detect-invalid-dates.md` | Datetime |
| `how-to-detect-pii-values-and-sensitive-data.md` | PII |
| `how-to-detect-table-schema-changes.md` | Schema |
| `how-to-detect-timeliness-and-freshness-issues.md` | Timeliness |
| `how-to-reconcile-data-and-detect-differences.md` | Comparisons |
| `how-to-table-availability-issues-and-downtimes.md` | Availability |
| `how-to-validate-accepted-values-in-columns.md` | Accepted Values |
| `how-to-verify-text-values-are-parsable.md` | Conversions |

**Audience:** Data engineers, Business analysts

---

## 6️⃣ data-sources/

> 🗄️ **Database connector documentation (31 sources)**

### Cloud Data Warehouses

| File | Database |
|------|----------|
| `snowflake.md` | ❄️ Snowflake |
| `bigquery.md` | 🔷 Google BigQuery |
| `redshift.md` | 🔴 Amazon Redshift |
| `databricks.md` | 🧱 Databricks |

### Relational Databases

| File | Database |
|------|----------|
| `postgresql.md` | 🐘 PostgreSQL |
| `mysql.md` | 🐬 MySQL |
| `mariadb.md` | 🦭 MariaDB |
| `sql-server.md` | 🪟 SQL Server |
| `oracle.md` | 🔶 Oracle |
| `db2.md` | 💼 IBM DB2 |
| `teradata.md` | 🟠 Teradata |

### Query Engines

| File | Database |
|------|----------|
| `trino.md` | 🔺 Trino |
| `presto.md` | ⚡ Presto |
| `athena.md` | 🏛️ AWS Athena |
| `spark.md` | ✨ Apache Spark |

### Analytics Databases

| File | Database |
|------|----------|
| `clickhouse.md` | 🖱️ ClickHouse |
| `duckdb.md` | 🦆 DuckDB |
| `questdb.md` | ⏱️ QuestDB |
| `timescale.md` | ⏰ TimescaleDB |
| `single-store.md` | 🔷 SingleStore |

### Data Lakes & Files

| File | Format |
|------|--------|
| `parquet.md` | 📦 Parquet |
| `csv.md` | 📄 CSV |
| `json.md` | 📋 JSON |
| `avro.md` | 🔄 Avro |
| `deltalake.md` | 🔺 Delta Lake |
| `iceberg.md` | 🧊 Apache Iceberg |

### Cloud Platforms

| File | Platform |
|------|----------|
| `aws.md` | ☁️ AWS |
| `gcp.md` | ☁️ Google Cloud |
| `azure.md` | ☁️ Azure |
| `hana.md` | 💎 SAP HANA |

**Audience:** Data engineers, DBAs

---

## 7️⃣ command-line-interface/

> 💻 **CLI command reference**

| File | Command | Description |
|------|---------|-------------|
| `index.md` | - | CLI overview |
| `dqo.md` | `dqo` | Main command |
| `check.md` | `dqo check` | Check management |
| `cloud.md` | `dqo cloud` | Cloud sync |
| `cls.md` | `dqo cls` | Clear screen |
| `collect.md` | `dqo collect` | Collect statistics |
| `column.md` | `dqo column` | Column operations |
| `connection.md` | `dqo connection` | Connection management |
| `data.md` | `dqo data` | Data operations |
| `rule.md` | `dqo rule` | Rule management |
| `run.md` | `dqo run` | Run checks |
| `scheduler.md` | `dqo scheduler` | Scheduler control |
| `sensor.md` | `dqo sensor` | Sensor management |
| `settings.md` | `dqo settings` | Settings |
| `sso.md` | `dqo sso` | SSO authentication |
| `table.md` | `dqo table` | Table operations |

**Audience:** Developers, DevOps, Power users

---

## 8️⃣ client/

> 🔌 **REST API client documentation**

### Structure

```
client/
├── index.md              ← API client overview
├── models/               ← Data models (35+ files)
│   ├── checks.md
│   ├── connections.md
│   ├── incidents.md
│   ├── jobs.md
│   └── ...
└── operations/           ← API operations (39+ files)
    ├── checks.md
    ├── connections.md
    ├── healthcheck.md
    └── ...
```

### API Categories

| Category | Models | Operations |
|----------|:------:|:----------:|
| Checks | ✅ | ✅ |
| Connections | ✅ | ✅ |
| Tables | ✅ | ✅ |
| Columns | ✅ | ✅ |
| Incidents | ✅ | ✅ |
| Jobs | ✅ | ✅ |
| Schemas | ✅ | ✅ |
| Sensors | ✅ | ✅ |
| Rules | ✅ | ✅ |
| Dashboards | ✅ | ✅ |
| Users | ✅ | ✅ |
| Data Lineage | ✅ | ✅ |
| Search | ✅ | ✅ |

**Audience:** API developers, Integration engineers

---

## 9️⃣ integrations/

> 🔗 **Third-party integration guides**

| Directory | Integration | Description |
|-----------|-------------|-------------|
| `airflow/` | Apache Airflow | DAG operators & sensors |
| `azure-data-factory/` | Azure Data Factory | ADF pipeline integration |
| `dbt/` | dbt | dbt test integration |
| `slack/` | Slack | Alert notifications |
| `webhooks/` | Webhooks | Custom webhook setup |
| `looker-studio/` | Looker Studio | Dashboard embedding |
| `visual-studio-code/` | VS Code | Editor extension |
| `data-lineage/` | Data Lineage | Lineage tracking |

### Airflow Integration

| File | Description |
|------|-------------|
| `index.md` | Airflow overview |
| `run-checks-operator.md` | Run checks operator |
| `collect-statistics-operator.md` | Statistics operator |
| `table-import-operator.md` | Import operator |
| `table-status-operator.md` | Status operator |
| `wait-for-job-operator.md` | Wait operator |
| `run-checks-use-case.md` | Use case examples |

**Audience:** Data engineers, Platform teams

---

## 🔟 examples/

> 📋 **Usage examples by category**

| Directory | Category | Description |
|-----------|----------|-------------|
| `data-accuracy/` | Accuracy | Cross-reference checks |
| `data-availability/` | Availability | Table monitoring |
| `data-completeness/` | Completeness | Null detection |
| `data-consistency/` | Consistency | Value consistency |
| `data-quality-monitoring/` | Monitoring | Scheduled checks |
| `data-reasonability/` | Reasonability | Range checks |
| `data-uniqueness/` | Uniqueness | Duplicate detection |
| `data-validity/` | Validity | Format validation |
| `schema/` | Schema | Schema changes |

**Audience:** All users, Examples reference

---

## 1️⃣1️⃣ reference/

> 📝 **Technical reference documentation**

| Directory | Description |
|-----------|-------------|
| `sensors/` | Sensor definitions |
| `rules/` | Rule definitions |
| `yaml/` | YAML schema reference |
| `parquetfiles/` | Parquet file schema |

**Audience:** Advanced users, Contributors

---

## 1️⃣2️⃣ working-with-dqo/

> 🛠️ **How-to guides and tutorials**

| File | Topic |
|------|-------|
| `index.md` | Overview |
| `run-data-quality-checks.md` | Running checks |
| `activate-and-deactivate-multiple-checks.md` | Bulk check management |
| `collecting-basic-data-statistics.md` | Statistics collection |
| `compare-tables-between-data-sources.md` | Table comparison |
| `configure-scheduling-of-data-quality-checks/` | Scheduling setup |
| `creating-custom-data-quality-checks.md` | Custom checks |
| `daily-monitoring-of-data-quality.md` | Daily monitoring |
| `delete-data-quality-results.md` | Result cleanup |
| `managing-data-quality-incidents-with-dqops.md` | Incident management |
| `managing-errors.md` | Error handling |
| `review-the-data-quality-results-on-dashboards.md` | Dashboard review |
| `set-up-data-grouping-for-data-quality-checks.md` | Data grouping |
| `working-with-dqo-shell.md` | Shell usage |
| `working-with-files.md` | File operations |
| `access-management.md` | RBAC setup |

**Audience:** All users, How-to reference

---

## 1️⃣3️⃣ migration/

> 🔄 **Java to Python migration documentation**

| File | Description |
|------|-------------|
| `Summary.md` | Migration summary |
| `consolidated.md` | Consolidated migration notes |
| `gap_analysis.md` | Feature gap analysis |
| `MIGRATION_COMPLETE_SUMMARY.md` | Final migration summary |

**Audience:** Developers, Maintainers

---

## 1️⃣4️⃣ Supporting Directories

### 🎨 stylesheets/

Custom CSS for MkDocs Material theme.

### 📜 javascripts/

Custom JavaScript (lazy loading, analytics).

### 🖼️ images/

Screenshots, diagrams, and logos.

### 🧩 partials/

MkDocs template partials (header, footer, etc.).

---

## 📊 Statistics

| Metric | Count |
|--------|------:|
| **Total Directories** | 50+ |
| **Total Markdown Files** | 300+ |
| **Check Categories** | 21 |
| **Database Connectors** | 31 |
| **CLI Commands** | 16 |
| **API Operations** | 39 |
| **Integration Guides** | 9 |

---

## 🔧 Building Documentation

```bash
# Install dependencies
pip install -r requirements-docs.txt

# Serve locally (hot reload)
mkdocs serve
# Open: http://localhost:8000

# Build static site
mkdocs build
# Output: site/

# Deploy to GitHub Pages
mkdocs gh-deploy
```

---

## 📁 File Naming Convention

| Pattern | Example | Usage |
|---------|---------|-------|
| `index.md` | `checks/index.md` | Section landing page |
| `how-to-*.md` | `how-to-detect-nulls.md` | Tutorial/guide |
| `<feature>.md` | `snowflake.md` | Feature documentation |
| `<command>.md` | `run.md` | CLI command reference |

---

## 🔗 Navigation

The navigation structure is defined in `mkdocs.yml` in the project root:

```yaml
nav:
  - What is DQOps?: index.md
  - Getting started: getting-started/
  - DQOps concepts: dqo-concepts/
  - Installation: dqops-installation/
  - Data sources: data-sources/
  - Checks: checks/
  - CLI: command-line-interface/
  - API: client/
  - Integrations: integrations/
  - Examples: examples/
  - Reference: reference/
  - Working with DQOps: working-with-dqo/
```

---

<p align="center">
  <sub>📚 DQOps Documentation • MkDocs Material Theme • February 2026</sub>
</p>

