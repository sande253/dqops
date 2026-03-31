# DQOps — Data Quality Operations Platform

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0-green.svg)](https://flask.palletsprojects.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-teal.svg)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://hub.docker.com/r/dqops/dqo)

**DQOps** is an open-source data quality platform that enables data teams to define, run, monitor, and alert on data quality checks across **19+ databases** — powered entirely by Python.

```
┌──────────────────────────────────────────────────────────────────────┐
│                         DQOps Architecture                           │
├──────────────────────────────────────────────────────────────────────┤
│   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐             │
│   │   CLI   │   │REST API │   │ Airflow │   │Webhooks │             │
│   └────┬────┘   └────┬────┘   └────┬────┘   └────┬────┘             │
│        └──────────────┴──────────────┴──────────────┘                │
│                              │                                       │
│                    ┌─────────▼─────────┐                            │
│                    │   DQOps Engine    │                            │
│                    │  (Flask/FastAPI)  │                            │
│                    └─────────┬─────────┘                            │
│        ┌─────────────────────┼─────────────────────┐                │
│   ┌────▼────┐    ┌───────────▼───────────┐    ┌────▼────┐          │
│   │Scheduler│    │   19 DB Connectors    │    │Incidents│          │
│   └─────────┘    └───────────┬───────────┘    └─────────┘          │
│                              │                                       │
│   ┌──────────────────────────┼──────────────────────────┐           │
│   │ PostgreSQL │ Snowflake │ BigQuery │ Spark │ ...    │           │
│   └──────────────────────────┴──────────────────────────┘           │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

Get DQOps running in under 2 minutes:

```bash
# Install
pip install dqops

# Configure a database connection
cat > userhome/connections.yaml << 'EOF'
connections:
  - name: mydb
    type: postgres
    host: localhost
    port: 5432
    database: mydb
    user: myuser
    password: mypassword
EOF

# Start the server
dqops server start

# Run your first check
curl -X POST http://localhost:8888/api/v1/run_checks \
  -H "Content-Type: application/json" \
  -d '{"check_search_filters": {"connection": "mydb"}}'
```

**Access the dashboard:** [http://localhost:8888](http://localhost:8888)

---

## ✨ Key Features

| Category | Features |
|----------|----------|
| **Data Quality** | 25+ built-in checks, custom SQL checks, anomaly detection |
| **Databases** | 19 connectors (PostgreSQL, Snowflake, BigQuery, Databricks, Spark, etc.) |
| **Monitoring** | Scheduled checks, incident management, multi-channel alerts |
| **Integration** | REST API, Airflow SDK, CLI, webhooks |
| **Storage** | SQLite + DuckDB (no external dependencies) |
| **Deployment** | Docker, pip, Kubernetes-ready |

---

## 📦 Installation

### Option 1: pip (Recommended)

```bash
pip install dqops
```

### Option 2: Docker

```bash
docker run -d -p 8888:8888 -v ./userhome:/app/userhome dqops/dqo:latest
```

### Option 3: From Source

```bash
git clone https://github.com/dqops/dqo.git && cd dqo
pip install -r requirements.txt
./dqops.sh  # or dqops.cmd on Windows
```

### Optional Database Connectors

```bash
pip install dqops[snowflake]      # Snowflake
pip install dqops[bigquery]       # Google BigQuery
pip install dqops[spark]          # Apache Spark
pip install dqops[all-connectors] # All 19 databases
```

---

## 🗄️ Supported Databases

| Database | Driver | Database | Driver |
|----------|--------|----------|--------|
| PostgreSQL | `psycopg2` | Snowflake | `snowflake-connector` |
| MySQL | `pymysql` | BigQuery | `google-cloud-bigquery` |
| SQL Server | `pyodbc` | Redshift | `redshift-connector` |
| Oracle | `oracledb` | Databricks | `databricks-sql` |
| DuckDB | `duckdb` | ClickHouse | `clickhouse-driver` |
| Trino | `trino` | Presto | `presto-python-client` |
| Spark | `pyspark` | SAP HANA | `hdbcli` |
| MariaDB | `pymysql` | Teradata | `teradatasql` |
| IBM DB2 | `ibm_db` | QuestDB | `psycopg2` |
| SingleStore | `pymysql` | | |

---

## ⚙️ Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DQOPS_PORT` | `8888` | Server port |
| `DQOPS_USERHOME` | `./userhome` | Configuration directory |
| `DQOPS_HOME` | `./home` | Built-in sensors/rules |
| `DQOPS_API_KEY` | — | API authentication key |
| `DQOPS_DB_URL` | `sqlite:///dqops.db` | Metadata database |

### Connection Configuration

Create `userhome/connections.yaml`:

```yaml
connections:
  - name: prod_postgres
    type: postgres
    host: db.example.com
    port: 5432
    database: production
    user: reader
    password: ${POSTGRES_PASSWORD}  # Environment variable

  - name: snowflake_dw
    type: snowflake
    account: myorg-myaccount
    warehouse: COMPUTE_WH
    database: ANALYTICS
```

---

## 📊 Data Quality Checks

### Built-in Check Categories

| Category | Example Checks |
|----------|----------------|
| **Availability** | Table exists |
| **Volume** | Row count, empty table detection |
| **Uniqueness** | Duplicate percentage |
| **Completeness** | Null percentage, non-null count |
| **Validity** | Regex patterns, email/UUID format |
| **Freshness** | Data age in hours/days |
| **Schema** | Column exists, data type |
| **Anomaly** | Mean, stddev, outlier detection |

### Rule Configuration

Define alerting thresholds in `userhome/rules.yaml`:

```yaml
rules:
  - sensor: uniqueness.duplicates_percent
    warning_gt: 0.0    # Warn if any duplicates
    error_ge: 1.0      # Error at 1%+
    fatal_ge: 5.0      # Fatal at 5%+

  - sensor: nullness.null_percent
    warning_gt: 0.0
    error_ge: 5.0
    fatal_ge: 20.0
```

---

## 🔌 REST API

### Core Endpoints

```bash
# Run checks
POST /api/v1/run_checks
POST /api/v1/jobs/run_checks      # Async

# Results & Monitoring
GET  /api/v1/results
GET  /api/v1/incidents
POST /api/v1/incidents/{id}/acknowledge

# Metadata
GET  /api/v1/connections
GET  /api/v1/schemas/{connection}
GET  /api/v1/tables/{connection}/{schema}

# Health
GET  /api/v1/healthz
```

### Example: Run Checks

```bash
curl -X POST http://localhost:8888/api/v1/run_checks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{
    "check_search_filters": {
      "connection": "prod_postgres",
      "schema": "public",
      "table": "orders"
    }
  }'
```

---

## 💻 CLI Reference

```bash
# Server
dqops server start --port 8888

# Checks
dqops checks run --connection mydb --table public.users
dqops checks list

# Connections
dqops connections list
dqops connections add --name mydb --type postgres --host localhost

# Statistics
dqops stats collect --connection mydb

# Tables
dqops tables import --connection mydb --schema public
dqops tables list --connection mydb
```

---

## 🔄 Airflow Integration

Install the Airflow SDK:

```bash
pip install dqops[airflow]
```

### Example DAG

```python
from airflow import DAG
from datetime import datetime
from dqops.airflow.run_checks import DqopsRunChecksOperator
from dqops.airflow.table_status import DqopsAssertTableStatusOperator

with DAG("data_quality", start_date=datetime(2024, 1, 1), schedule="@daily") as dag:

    run_checks = DqopsRunChecksOperator(
        task_id="run_checks",
        connection_name="prod_postgres",
        full_table_name="public.orders",
        base_url="http://dqops:8888",
    )

    assert_quality = DqopsAssertTableStatusOperator(
        task_id="assert_quality",
        connection_name="prod_postgres",
        schema_name="public",
        table_name="orders",
        max_severity="error",
    )

    run_checks >> assert_quality
```

### Available Operators

| Operator | Purpose |
|----------|---------|
| `DqopsRunChecksOperator` | Run data quality checks |
| `DqopsCollectStatisticsOperator` | Collect column statistics |
| `DqopsTableImportOperator` | Import table metadata |
| `DqopsAssertTableStatusOperator` | Assert quality threshold |
| `DqopsWaitForJobOperator` | Wait for async job |
| `DqopsDataQualitySensor` | Sensor for quality status |

---

## 🐳 Docker Deployment

### Quick Start

```bash
docker run -d \
  --name dqops \
  -p 8888:8888 \
  -v ./userhome:/app/userhome \
  dqops/dqo:latest
```

### Docker Compose

```yaml
version: "3.9"
services:
  dqops:
    image: dqops/dqo:latest
    ports:
      - "8888:8888"
    volumes:
      - ./userhome:/app/userhome
    environment:
      - DQOPS_API_KEY=${DQOPS_API_KEY}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8888/api/v1/healthz"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
```

```bash
docker compose up -d
```

---

## 📁 Project Structure

```
dqo/
├── dqops_py/                # Core Python application
│   └── src/dqops_py/
│       ├── app.py           # Flask application
│       ├── cli.py           # CLI commands
│       ├── connectors/      # 19 database connectors
│       ├── services/        # Business logic
│       └── models/          # Data models
├── distribution/python/     # Airflow SDK
├── home/                    # Built-in sensors & rules
├── userhome/                # User configuration
├── docs/                    # Documentation
├── Dockerfile               # Production Docker image
└── requirements.txt         # Python dependencies
```

### Key Directories

| Directory | Purpose |
|-----------|---------|
| `userhome/` | Your connections, schedules, and check results |
| `home/` | Built-in sensors, rules, SQL templates (read-only) |
| `distribution/python/` | Airflow operators and Python client SDK |

---

## 🧪 Development

### Setup

```bash
git clone https://github.com/dqops/dqo.git && cd dqo
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### Commands

```bash
# Run tests
pytest

# With coverage
pytest --cov=dqops_py --cov-report=html

# Format code
black dqops_py/
isort dqops_py/

# Type check
mypy dqops_py/src/dqops_py/
```

### Run Server (Development)

```bash
# Flask (with hot reload)
flask --app dqops_py.src.dqops_py.app:create_app run --port 8888 --debug

# Production (uvicorn)
uvicorn dqops_py.src.dqops_py.asgi:app --host 0.0.0.0 --port 8888 --workers 4
```

---

## 📚 Documentation

| Resource | Link |
|----------|------|
| **Full Documentation** | [https://dqops.com/docs](https://dqops.com/docs) |
| **API Reference** | [https://dqops.com/docs/client](https://dqops.com/docs/client) |
| **Getting Started Guide** | [docs/getting-started/](docs/getting-started/) |
| **Check Reference** | [docs/checks/](docs/checks/) |

### Build Docs Locally

```bash
pip install -r requirements-docs.txt
mkdocs serve  # http://localhost:8000
```

---

## 🤝 Contributing

We welcome contributions! See our [Contributing Guide](CONTRIBUTING.md) for details.

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make changes and add tests
4. Run tests: `pytest`
5. Submit a pull request

---

## 📄 License

Apache License 2.0 — see [LICENSE](LICENSE) for details.

---

## 🔗 Links

- **Website:** [https://dqops.com](https://dqops.com)
- **Documentation:** [https://dqops.com/docs](https://dqops.com/docs)
- **GitHub:** [https://github.com/dqops/dqo](https://github.com/dqops/dqo)
- **Docker Hub:** [https://hub.docker.com/r/dqops/dqo](https://hub.docker.com/r/dqops/dqo)
- **Support:** [support@dqops.com](mailto:support@dqops.com)

---

<p align="center">
  <strong>Built with ❤️ by the DQOps Team</strong>
</p>
