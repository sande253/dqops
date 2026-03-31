# DQOps Python — Data Quality Operations Platform

[![PyPI](https://img.shields.io/pypi/v/dqops-py.svg)](https://pypi.org/project/dqops-py/)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://github.com/dqops/dqo/blob/main/LICENSE)
[![Coverage](https://img.shields.io/badge/Coverage-80%25+-green.svg)](#-testing)

**DQOps** is an open-source data quality platform for defining, running, and monitoring data quality checks across databases. This is the core Python package — **no Java required**.

---

## 🚀 Quick Start

```bash
# Install
pip install dqops-py

# Initialize configuration
dqops init-userhome

# Start server
dqops runserver --port 8080

# Open: http://localhost:8080
```

---

## 📦 Installation

### Basic Installation

```bash
pip install dqops-py
```

### With Database Connectors

```bash
# Individual connectors
pip install "dqops-py[postgres]"
pip install "dqops-py[snowflake,bigquery]"

# All connectors
pip install "dqops-py[all-connectors]"

# Development
pip install "dqops-py[dev]"
```

### Available Extras

| Extra | Databases |
|-------|-----------|
| `[postgres]` | PostgreSQL |
| `[mysql]` | MySQL, MariaDB |
| `[mssql]` | SQL Server |
| `[snowflake]` | Snowflake |
| `[bigquery]` | Google BigQuery |
| `[redshift]` | Amazon Redshift |
| `[databricks]` | Databricks |
| `[spark]` | Apache Spark |
| `[all-connectors]` | All 19 databases |

---

## ⚙️ Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DQOPS_USERHOME` | `~/.dqops` | Configuration directory |
| `DQOPS_DB_URL` | `sqlite:///dqops.db` | Storage database |
| `DQOPS_API_KEY` | — | API authentication |
| `DQOPS_JWT_SECRET` | Auto | JWT signing secret |
| `DQOPS_DEBUG` | `false` | Debug mode |

### Connection Configuration

Edit `~/.dqops/connections.yaml`:

```yaml
connections:
  - name: my_postgres
    type: postgres
    host: localhost
    port: 5432
    database: mydb
    user: myuser
    password: ${POSTGRES_PASSWORD}
```

---

## 📊 Data Quality Checks

### 18 Check Categories

| Category | Description |
|----------|-------------|
| `availability` | Table existence |
| `volume` | Row count validation |
| `uniqueness` | Duplicate detection |
| `nullness` | Null value analysis |
| `completeness` | Data completeness |
| `validity` | Pattern matching |
| `consistency` | Value validation |
| `bounds` | Numeric range checks |
| `freshness` | Data freshness |
| `schema` | Schema validation |
| `anomaly` | Statistical anomalies |
| `pii` | PII detection (email, SSN) |
| `datatype` | Type validation |
| `datetime` | Date/time checks |
| `conversions` | Type conversion |
| `whitespace` | Whitespace issues |
| `bool` | Boolean checks |
| `text` | Text analysis |

---

## 💻 CLI Commands

### Server

```bash
dqops runserver --port 8080
```

### Connections

```bash
dqops list-connections
dqops add-connection my_db postgres --host localhost --database mydb
dqops delete-connection my_db
```

### Checks

```bash
dqops run-checks --connection my_db --table public.users
dqops compute-stats --connection my_db --table public.users
```

### Schedules

```bash
dqops list-schedules
dqops add-schedule my_db public.users "0 * * * *"
dqops delete-schedule 1
```

### Authentication

```bash
dqops sso-login
dqops sso-status
dqops api-key-create
dqops token-create user123 --role admin
```

### OpenAPI

```bash
dqops openapi-generate --output openapi.json
dqops openapi-serve --port 8081
```

---

## 🌐 REST API

Access documentation at `/api/docs` (Swagger) or `/api/redoc`.

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/v1/connections` | GET/POST | Manage connections |
| `/api/v1/checks/run` | POST | Run checks |
| `/api/v1/results` | GET | Get results |
| `/api/v1/incidents` | GET | List incidents |
| `/api/v1/results/ingest` | POST | Import external results |

### Example: Ingest External Results

```bash
curl -X POST http://localhost:8080/api/v1/results/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "results": [
      {
        "connection": "my_db",
        "schema": "public",
        "table": "users",
        "check_name": "uniqueness.duplicates_percent",
        "severity": "error",
        "actual_value": 2.0,
        "message": "2% duplicate IDs"
      }
    ]
  }'
```

---

## 🧪 Testing

```bash
# Run all tests with coverage
pytest --cov=src/dqops_py --cov-report=term-missing --cov-fail-under=80

# Generate HTML report
pytest --cov=src/dqops_py --cov-report=html

# Run specific categories
pytest tests/test_check_categories.py -v
pytest tests/test_api.py -v
```

---

## 📦 Build & Publish

```bash
# Build
pip install build twine
python -m build

# Verify
twine check dist/*

# Publish
twine upload dist/*
```

---

## 🐳 Docker

```bash
docker build -t dqops-py .
docker run -p 8080:8080 -v ./userhome:/root/.dqops dqops-py
```

---

## 📁 Project Structure

```
dqops_py/
├── src/dqops_py/
│   ├── app.py              # Flask application
│   ├── asgi.py             # FastAPI/ASGI
│   ├── cli.py              # CLI commands (44+)
│   ├── connectors/         # 19 database connectors
│   ├── services/           # Business logic
│   ├── models/             # Data models
│   └── blueprints/         # REST API
├── tests/                  # Test suite (80%+ coverage)
├── pyproject.toml          # Package config
└── README.md               # This file
```

---

## 🔗 Links

- **Main Project:** [github.com/dqops/dqo](https://github.com/dqops/dqo)
- **Documentation:** [dqops.com/docs](https://dqops.com/docs)
- **PyPI:** [pypi.org/project/dqops-py](https://pypi.org/project/dqops-py)

---

## 📄 License

Apache License 2.0 — see [LICENSE](https://github.com/dqops/dqo/blob/main/LICENSE)

