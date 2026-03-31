# Install DQOps from GitHub
This guide shows how to clone DQOps from GitHub and set up a development environment.

## Prerequisites

To install DQOps from GitHub, you need:

- **Python 3.9 or greater**

    ```bash
    python --version
    # Python 3.9.x or higher required
    ```

- **pip** package manager

    ```bash
    pip --version
    ```

- **Git**

    ```bash
    git --version
    ```


## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/dqops/dqo.git
cd dqo
```

### 2. Create Virtual Environment

```bash
python -m venv .venv

# Activate on Linux/Mac
source .venv/bin/activate

# Activate on Windows
.\.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install in Development Mode

```bash
pip install -e ".[dev]"
```


## Running DQOps

### Start the Server

```bash
# Using startup script (Linux/Mac)
./dqops.sh

# Using startup script (Windows)
dqops.cmd

# Or using Python directly
python -m flask --app dqops_py.src.dqops_py.app:create_app run --port 8888
```

### Use the CLI

```bash
# Run checks
dqops checks run --connection mydb --table public.users

# List connections
dqops connections list

# Start interactive shell
dqops shell
```


## Project Structure

After cloning, the repository structure is:

```
dqo/
├── dqops_py/           # Main Python application
│   └── src/dqops_py/   # Source code
├── distribution/       # Airflow SDK and client
├── examples/           # Example configurations
├── home/               # Built-in sensors and rules
├── docs/               # Documentation (MkDocs)
├── requirements.txt    # Python dependencies
└��─ pyproject.toml      # Project configuration
```


## Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=dqops_py --cov-report=html

# Specific test file
pytest dqops_py/tests/test_smoke.py -v
```


## Building Documentation

```bash
# Install docs dependencies
pip install -r requirements-docs.txt

# Serve locally
mkdocs serve

# Build static site
mkdocs build
```


## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes
4. Run tests: `pytest`
5. Format code: `black dqops_py/`
6. Submit a pull request


## What's Next

- [Connect to a data source](../getting-started/add-data-source-connection.md)
- [Run your first checks](../getting-started/review-results-and-run-monitoring-checks.md)
- [Explore the REST API](../client/index.md)
