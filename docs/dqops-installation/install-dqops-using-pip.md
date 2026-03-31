# Download DQOps using PIP
This guide shows how to quickly download and install DQOps from PyPI, and start a local instance to analyze data quality.

## Overview

DQOps is available as a Python package [dqops](https://pypi.org/project/dqops/). The Python package provides:

- **DQOps Server** — Flask/FastAPI REST API server
- **DQOps CLI** — Typer-based command-line interface
- **DQOps Client SDK** — Python client for remote DQOps servers
- **Airflow Operators** — Integration with Apache Airflow

!!! note "No Java Required"

    DQOps is now a pure Python application. No Java Runtime Environment (JRE) is required.
    The package is lightweight (~50MB) and runs on Python 3.9+.


## Prerequisites

To use DQOps you need:

- **Python 3.9 or greater** (see [Python's documentation](https://www.python.org/doc/) and [download sites](https://www.python.org/downloads/))

    ```bash
    python --version
    # Python 3.9.x or higher required
    ```

- **pip** package manager

    ```bash
    pip --version
    ```


## Installation

DQOps is available on [PyPI repository](https://pypi.org/project/dqops/).

### Basic Installation

1. Create a virtual environment (recommended):

    ```bash
    python -m venv dqops-env
    source dqops-env/bin/activate  # Linux/Mac
    # or
    dqops-env\Scripts\activate     # Windows
    ```

2. Install DQOps:

    ```bash
    pip install dqops
    ```

3. Verify installation:

    ```bash
    dqops --version
    # DQOps Python v1.13.2
    ```

### Installation with Optional Connectors

```bash
# With Snowflake support
pip install dqops[snowflake]

# With BigQuery support
pip install dqops[bigquery]

# With all database connectors
pip install dqops[all-connectors]

# With Airflow integration
pip install dqops[airflow]

# Development tools
pip install dqops[dev]
```


## Start DQOps Application

### Option 1: Start the Server

```bash
# Start on default port 8888
dqops server start

# Or with custom port
dqops server start --port 8080
```

Access the web interface at `http://localhost:8888`

### Option 2: Run Checks via CLI

```bash
# List connections
dqops connections list

# Add a connection
dqops connections add --name mydb --type postgres --host localhost --database mydb

# Run checks
dqops checks run --connection mydb --table public.users
```

### Option 3: Use as Python Library

```python
from dqops.client import Client
from dqops.airflow.run_checks import DqopsRunChecksOperator

# Create client
client = Client(base_url="http://localhost:8888")

# Run checks programmatically
response = client.run_checks.run_checks(
    connection="mydb",
    table="public.users"
)
```


## Configuration

Create a `userhome/connections.yaml` file:

```yaml
connections:
  - name: mydb
    type: postgres
    host: localhost
    port: 5432
    database: mydb
    user: myuser
    password: mypassword
```

Or set environment variables:

```bash
export DQOPS_USERHOME=./userhome
export DQOPS_PORT=8888
export DQOPS_API_KEY=your-secret-key
```


## Upgrading DQOps

```bash
pip install --upgrade dqops
```


## Solving Certificate Issues

If you receive certificate errors:

```bash
python -m pip config set global.trusted-host "pypi.org files.pythonhosted.org pypi.python.org"
pip install dqops
```


## What's Next

- [Connect to a data source](../getting-started/add-data-source-connection.md)
- [Run your first data quality checks](../getting-started/review-results-and-run-monitoring-checks.md)
- [Configure check rules](../dqo-concepts/configuring-data-quality-checks-and-rules.md)
- [Set up Airflow integration](../integrations/airflow/index.md)
