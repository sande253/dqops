# GitHub Copilot Instructions for DQOps

## Project Overview

DQOps is a **Python-based** data quality operations platform built with:

- **Flask** — Web framework (REST API)
- **FastAPI** — ASGI/OpenAPI support
- **SQLModel** — Database ORM
- **Typer** — CLI framework
- **APScheduler** — Job scheduling
- **Jinja2** — SQL template rendering

## Project Structure

```
dqo/
├── dqops_py/              # Main Python package
│   ├── src/dqops_py/      # Source code
│   │   ├── app.py         # Flask application
│   │   ├── asgi.py        # FastAPI/ASGI
│   │   ├── cli.py         # CLI commands
│   │   ├── connectors/    # 19 database connectors
│   │   ├── services/      # Business logic
│   │   ├── models/        # Data models
│   │   └── blueprints/    # REST API routes
│   └── tests/             # Test suite
├── distribution/python/   # Airflow SDK
├── home/                  # Built-in sensors/rules
├── userhome/              # User configuration
└── docs/                  # MkDocs documentation
```

## Coding Standards

### Python Style
- **Line length:** 100 characters
- **Formatter:** Black
- **Linter:** Ruff
- **Type hints:** Required for all functions
- **Docstrings:** Google style

### Naming Conventions
- **Files:** `snake_case.py`
- **Classes:** `PascalCase`
- **Functions:** `snake_case`
- **Constants:** `UPPER_SNAKE_CASE`

### Example Function

```python
def run_checks_with_filters(
    connection: str,
    schema: str | None = None,
    table: str | None = None,
    check_type: str | None = None,
) -> list[CheckResult]:
    """
    Run data quality checks with optional filters.

    Args:
        connection: Connection name
        schema: Optional schema filter
        table: Optional table filter
        check_type: Optional check type filter

    Returns:
        List of check results

    Raises:
        ConnectionNotFoundError: If connection doesn't exist
    """
    ...
```

## Database Connectors

When implementing a new connector, it must implement these methods:

```python
class BaseConnector(ABC):
    @abstractmethod
    def table_exists(self, schema: str, table: str) -> bool: ...
    
    @abstractmethod
    def count_rows(self, schema: str, table: str) -> int: ...
    
    @abstractmethod
    def duplicates_percent(self, schema: str, table: str, column: str) -> float: ...
    
    @abstractmethod
    def null_percent(self, schema: str, table: str, column: str) -> float: ...
    
    @abstractmethod
    def list_columns(self, schema: str, table: str) -> list[ColumnInfo]: ...
```

## REST API

- **Framework:** Flask with Blueprints
- **Prefix:** `/api/v1/`
- **Format:** JSON
- **Authentication:** JWT or API Key

## Testing

- **Framework:** pytest
- **Coverage target:** 80%+
- **Markers:** `@pytest.mark.integration`, `@pytest.mark.slow`

## Key Files

| File | Purpose |
|------|---------|
| `app.py` | Flask application factory |
| `cli.py` | Typer CLI commands |
| `connectors/__init__.py` | Connector registry |
| `services/checks_engine.py` | Check execution |
| `services/job_queue.py` | Async job queue |
| `models/persist.py` | SQLModel database models |

## Do NOT

- ❌ Use Java patterns (Spring, Maven)
- ❌ Create files without type hints
- ❌ Skip docstrings for public functions
- ❌ Use print() for logging (use `logging` module)
- ❌ Hardcode credentials

## Do

- ✅ Use dependency injection
- ✅ Write unit tests for new features
- ✅ Use environment variables for config
- ✅ Follow existing code patterns
- ✅ Add type hints everywhere

