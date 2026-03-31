from __future__ import annotations

import os
import sys
from pathlib import Path

import typer
from werkzeug.serving import run_simple

from .app import create_app
from .config import Config


app = typer.Typer(help="DQOps (Python Edition) CLI")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _tokens_path() -> Path:
    cfg = Config.from_env()
    p = Path(cfg.USERHOME) / ".tokens.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _save_tokens(data: dict) -> None:
    _tokens_path().write_text(__import__("json").dumps(data, indent=2), encoding="utf-8")


def _load_tokens() -> dict:
    p = _tokens_path()
    if not p.exists():
        return {}
    import json

    return json.loads(p.read_text(encoding="utf-8"))


@app.command()
def runserver(host: str = "0.0.0.0", port: int = 8080, debug: bool = False):
    """Run the Flask web server (UI + REST)."""
    cfg = Config.from_env()
    cfg.DEBUG = debug
    flask_app = create_app(cfg)
    # Use Werkzeug's run_simple for simplicity; production should use gunicorn.
    run_simple(hostname=host, port=port, application=flask_app, use_debugger=debug, use_reloader=debug)


@app.command()
def init_userhome(path: str = typer.Option(None, help="Path to create the DQOps userhome")):
    """Initialize the DQOps userhome directory (stores configs, results)."""
    cfg = Config.from_env()
    userhome = Path(path or cfg.USERHOME)
    userhome.mkdir(parents=True, exist_ok=True)
    (userhome / "checks").mkdir(exist_ok=True)
    (userhome / "results").mkdir(exist_ok=True)
    # Create a sample connections.yaml if not present
    conn_file = userhome / "connections.yaml"
    if not conn_file.exists():
        sample = (
            "# DQOps Python Edition - connections.yaml\n"
            "# Define database connections for checks execution.\n"
            "# Supported types: postgres, mysql, mssql, snowflake, redshift, bigquery\n"
            "connections:\n"
            "  - name: sample_postgres\n"
            "    type: postgres\n"
            "    host: localhost\n"
            "    port: 5432\n"
            "    database: mydb\n"
            "    user: myuser\n"
            "    password: secret\n"
            "  - name: sample_mysql\n"
            "    type: mysql\n"
            "    host: localhost\n"
            "    port: 3306\n"
            "    database: mydb\n"
            "    user: myuser\n"
            "    password: secret\n"
            "  # - name: sample_mssql\n"
            "  #   type: mssql\n"
            "  #   host: localhost\n"
            "  #   port: 1433\n"
            "  #   database: mydb\n"
            "  #   user: sa\n"
            "  #   password: YourStrong!Passw0rd\n"
            "  # - name: sample_snowflake\n"
            "  #   type: snowflake\n"
            "  #   account: xy12345.eu-central-1\n"
            "  #   user: myuser\n"
            "  #   password: secret\n"
            "  #   database: MYDB\n"
            "  #   warehouse: COMPUTE_WH\n"
            "  #   role: SYSADMIN\n"
            "  # - name: sample_redshift\n"
            "  #   type: redshift\n"
            "  #   host: mycluster.abc123.eu-west-1.redshift.amazonaws.com\n"
            "  #   port: 5439\n"
            "  #   database: dev\n"
            "  #   user: myuser\n"
            "  #   password: secret\n"
            "  # - name: sample_bigquery\n"
            "  #   type: bigquery\n"
            "  #   project: my-gcp-project\n"
            "  #   dataset: my_dataset  # default dataset if not provided in filters\n"
            "  #   location: EU\n"
        )
        conn_file.write_text(sample, encoding="utf-8")
    # Create a sample schedules.yaml if not present
    sched_file = userhome / "schedules.yaml"
    if not sched_file.exists():
        sample_sched = (
            "# DQOps Python Edition - schedules.yaml\n"
            "# Define scheduled checks (cron syntax: minute hour day month day_of_week).\n"
            "# Example: daily at 02:00\n"
            "schedules:\n"
            "  - connection: sample_postgres\n"
            "    table: public.my_table\n"
            "    # column: optional\n"
            "    cron: '0 2 * * *'\n"
        )
        sched_file.write_text(sample_sched, encoding="utf-8")
    typer.echo(f"Initialized userhome at: {userhome}")


@app.command()
def run_checks(
    connection: str = typer.Option(..., help="Connection name as defined in connections.yaml"),
    table: str = typer.Option(..., help="Table name, optionally qualified as schema.table"),
    column: str = typer.Option(None, help="Optional column name for column-level checks"),
    accepted_values: list[str] = typer.Option(None, help="Accepted values list for consistency check", rich_help_panel="Check params"),
    regex_pattern: str = typer.Option(None, help="Regex pattern for validity check", rich_help_panel="Check params"),
    min_value: float = typer.Option(None, help="Minimum value for bounds.value_in_range", rich_help_panel="Check params"),
    max_value: float = typer.Option(None, help="Maximum value for bounds.value_in_range", rich_help_panel="Check params"),
    freshness_timestamp_column: str = typer.Option(None, help="Timestamp column for freshness.max_age_hours", rich_help_panel="Check params"),
    max_age_hours: float = typer.Option(None, help="Max allowed age in hours for freshness.max_age_hours", rich_help_panel="Check params"),
    checks: list[str] = typer.Option(None, help="Explicit list of checks to run (identifiers)", rich_help_panel="Advanced"),
):
    """Run checks from CLI against a registered connection."""
    from .services.checks_engine import run_checks_with_filters
    from .models.core import RunChecksParameters, CheckSearchFilters

    filters = CheckSearchFilters(
        connection=connection,
        full_table_name=table,
        column=column,
        accepted_values=accepted_values,
        regex_pattern=regex_pattern,
        min_value=min_value,
        max_value=max_value,
        freshness_timestamp_column=freshness_timestamp_column,
        max_age_hours=max_age_hours,
        enabled=True,
    )
    params = RunChecksParameters(check_search_filters=filters, checks=checks)
    result = run_checks_with_filters(params.model_dump())
    typer.echo(result)


@app.command("compute-stats")
def compute_stats_cmd(
    connection: str = typer.Option(..., help="Connection name"),
    table: str = typer.Option(..., help="Table (schema.table)"),
    columns: list[str] = typer.Option(None, help="Columns to profile (default: all discoverable)"),
    partition_column: str = typer.Option(None, help="Partition column for time-windowed stats"),
    since_days: int = typer.Option(None, help="Limit stats to last N days using partition_column"),
):
    """Compute and persist column statistics for a table."""
    from .services.stats_service import StatsService

    svc = StatsService()
    res = svc.compute_and_persist(connection, None, table, columns or None, partition_column, since_days)
    typer.echo(res)


@app.command("show-stats")
def show_stats_cmd(
    connection: str = typer.Option(..., help="Connection name"),
    table: str = typer.Option(..., help="Table (schema.table)"),
    per: int = typer.Option(1, help="How many recent snapshots per column to show"),
):
    """Show latest persisted statistics for a table."""
    from .services.stats_service import StatsService

    svc = StatsService()
    res = svc.latest_stats(connection, None, table, per)
    typer.echo(res)


if __name__ == "__main__":
    app()


# --- Administrative subcommands ---
@app.command("list-connections")
def list_connections_cmd():
    """List connections from <USERHOME>/connections.yaml."""
    from .services.definitions_loader import DefinitionsLoader

    loader = DefinitionsLoader()
    conns = loader.load_connections()
    for name, cfg in conns.items():
        typer.echo(f"{name}\t{cfg.type}\t{(cfg.host or cfg.project or '')}")


@app.command("add-connection")
def add_connection_cmd(
    name: str = typer.Argument(..., help="Connection name"),
    type: str = typer.Argument(..., help="Type: postgres|mysql|mssql|snowflake|redshift|bigquery"),
    host: str = typer.Option(None, help="Host (for SQL DBs)"),
    port: int = typer.Option(None, help="Port (optional)"),
    database: str = typer.Option(None, help="Database (optional)"),
    user: str = typer.Option(None, help="User (optional)"),
    password: str = typer.Option(None, help="Password (optional)"),
    project: str = typer.Option(None, help="GCP project (BigQuery)"),
    dataset: str = typer.Option(None, help="Default dataset (BigQuery)"),
):
    from .services.definitions_loader import DefinitionsLoader
    from .models.core import ConnectionConfig

    loader = DefinitionsLoader()
    conns = loader.load_connections()
    cfg = ConnectionConfig(
        name=name,
        type=type,  # type: ignore[arg-type]
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        project=project,
        dataset=dataset,
    )
    conns[name] = cfg
    loader.save_connections(conns)
    typer.echo(f"Saved connection: {name}")


@app.command("delete-connection")
def delete_connection_cmd(name: str = typer.Argument(..., help="Connection name")):
    from .services.definitions_loader import DefinitionsLoader

    loader = DefinitionsLoader()
    conns = loader.load_connections()
    if name not in conns:
        typer.echo("Not found")
        raise typer.Exit(code=1)
    del conns[name]
    loader.save_connections(conns)
    typer.echo(f"Deleted connection: {name}")


@app.command("list-schedules")
def list_schedules_cmd():
    from .services.definitions_loader import DefinitionsLoader

    loader = DefinitionsLoader()
    items = loader.load_schedules()
    for i, it in enumerate(items):
        typer.echo(f"{i}\t{it.get('connection')}\t{it.get('table')}\t{it.get('cron')}")


@app.command("add-schedule")
def add_schedule_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    cron: str = typer.Argument(..., help="Cron expression"),
    column: str = typer.Option(None, help="Column (optional)"),
):
    from .services.definitions_loader import DefinitionsLoader

    loader = DefinitionsLoader()
    items = loader.load_schedules()
    items.append({"connection": connection, "table": table, "cron": cron, "column": column})
    loader.save_schedules(items)
    typer.echo(f"Added schedule #{len(items)-1} for {connection}:{table}")


@app.command("delete-schedule")
def delete_schedule_cmd(idx: int = typer.Argument(..., help="Schedule index (see list-schedules)")):
    from .services.definitions_loader import DefinitionsLoader

    loader = DefinitionsLoader()
    items = loader.load_schedules()
    if idx < 0 or idx >= len(items):
        typer.echo("Index out of range")
        raise typer.Exit(code=1)
    removed = items.pop(idx)
    loader.save_schedules(items)
    typer.echo(f"Deleted schedule #{idx}: {removed}")


# --- DB-backed schedules admin ---
@app.command("list-schedules-db")
def list_schedules_db_cmd():
    """List DB-backed schedules."""
    from .db import get_session
    from .models.persist import ScheduleDB

    with get_session() as s:
        rows = s.exec(ScheduleDB.__table__.select()).all()  # type: ignore[attr-defined]
        for r in rows:
            typer.echo(f"{r['id']}\t{r['enabled']}\t{r['connection']}\t{r['schema'] or ''}.{r['table']}\t{r['cron']}")


@app.command("add-schedule-db")
def add_schedule_db_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    cron: str = typer.Argument(..., help="Cron expression"),
    schema: str = typer.Option(None, help="Schema (optional)"),
    column: str = typer.Option(None, help="Column (optional)"),
    enabled: bool = typer.Option(True, help="Enabled flag"),
):
    from .db import get_session
    from .models.persist import ScheduleDB

    with get_session() as s:
        rec = ScheduleDB(
            enabled=enabled,
            connection=connection,
            schema=schema,
            table=table.split(".")[-1] if schema is None and "." in table else table,
            column=column,
            cron=cron,
        )
        # If user passed schema.table in 'table' and no explicit schema option
        if schema is None and "." in table:
            rec.schema = table.split(".")[0]
            rec.table = table.split(".")[1]
        s.add(rec)
        s.flush()
        typer.echo(f"Created schedule id={rec.id}")


@app.command("delete-schedule-db")
def delete_schedule_db_cmd(id: int = typer.Argument(..., help="Schedule id")):
    from .db import get_session
    from .models.persist import ScheduleDB

    with get_session() as s:
        rec = s.get(ScheduleDB, id)
        if not rec:
            typer.echo("Not found")
            raise typer.Exit(code=1)
        s.delete(rec)
        typer.echo(f"Deleted schedule id={id}")


# --- Alembic database migrations ---
@app.command("db-revision")
def db_revision(message: str = typer.Option("auto", help="Revision message"), autogenerate: bool = True):
    """Create a new Alembic revision (autogenerate by default)."""
    try:
        from alembic.config import Config as AlembicConfig
        from alembic import command as alembic_cmd
    except Exception as ex:  # pragma: no cover
        typer.echo(f"Alembic not installed or unavailable: {ex}")
        raise typer.Exit(code=1)

    app_cfg = Config.from_env()
    script_location = Path(__file__).resolve().parent / "alembic"
    alembic_cfg = AlembicConfig()
    alembic_cfg.set_main_option("script_location", str(script_location))
    alembic_cfg.set_main_option("sqlalchemy.url", app_cfg.DB_URL)
    alembic_cmd.revision(alembic_cfg, message=message, autogenerate=autogenerate)
    typer.echo("Created new Alembic revision (check dqops_py/alembic/versions)")


@app.command("db-upgrade")
def db_upgrade(revision: str = typer.Option("head", help="Target revision")):
    """Upgrade the database to a target Alembic revision (default: head)."""
    try:
        from alembic.config import Config as AlembicConfig
        from alembic import command as alembic_cmd
    except Exception as ex:  # pragma: no cover
        typer.echo(f"Alembic not installed or unavailable: {ex}")
        raise typer.Exit(code=1)

    app_cfg = Config.from_env()
    script_location = Path(__file__).resolve().parent / "alembic"
    alembic_cfg = AlembicConfig()
    alembic_cfg.set_main_option("script_location", str(script_location))
    alembic_cfg.set_main_option("sqlalchemy.url", app_cfg.DB_URL)
    alembic_cmd.upgrade(alembic_cfg, revision)
    typer.echo(f"Upgraded database to {revision}")


# ═══════════════════════════════════════════════════════════════════════════════
# TABLE COMMANDS — mirrors Java table/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("table-list")
def table_list_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    schema: str = typer.Option(None, help="Filter by schema"),
):
    """List tables for a connection."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    tables = loader.list_tables_for_connection(connection)
    if schema:
        tables = [t for t in tables if t.get("schema") == schema]
    for t in tables:
        typer.echo(f"{t.get('schema', '')}.{t.get('table', t.get('name', ''))}")


@app.command("table-import")
def table_import_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    schema: str = typer.Argument(..., help="Schema name"),
    table: str = typer.Argument(None, help="Table name (optional, imports all if omitted)"),
):
    """Import table metadata from a connection."""
    from .services.definitions_loader import DefinitionsLoader
    from .connectors import CONNECTOR_MAP
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    if connection not in conns:
        typer.echo(f"Connection '{connection}' not found")
        raise typer.Exit(code=1)
    # Use connector (if available) to discover tables, otherwise create a stub entry
    conn_cfg = conns[connection]
    connector_cls = CONNECTOR_MAP.get(conn_cfg.type)
    tables = []
    if connector_cls and hasattr(connector_cls, "list_tables"):
        try:
            connector = connector_cls(conn_cfg)  # type: ignore[call-arg]
            tables = connector.list_tables(schema)  # type: ignore[attr-defined]
        except Exception as ex:  # noqa: BLE001
            typer.echo(f"Warning: could not list tables using connector: {ex}")
    if table and not tables:
        # Fallback: create a stub spec for the given table
        tables = [{"schema": schema, "table": table}]
    if table:
        tables = [t for t in tables if t.get("table") == table or t.get("name") == table]
    for t in tables:
        loader.save_table_spec(connection, schema, t.get("table", t.get("name")), {"columns": []})
    typer.echo(f"Imported {len(tables)} table(s)")


@app.command("table-update")
def table_update_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    schema: str = typer.Argument(..., help="Schema name"),
    table: str = typer.Argument(..., help="Table name"),
    spec_json: str = typer.Option(None, help="JSON spec to merge"),
):
    """Update table specification."""
    import json
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    existing = loader.load_table_spec(connection, schema, table) or {}
    if spec_json:
        updates = json.loads(spec_json)
        existing.update(updates)
    loader.save_table_spec(connection, schema, table, existing)
    typer.echo(f"Updated table: {schema}.{table}")


@app.command("table-remove")
def table_remove_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    schema: str = typer.Argument(..., help="Schema name"),
    table: str = typer.Argument(..., help="Table name"),
):
    """Remove table from DQOps configuration."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    loader.delete_table_spec(connection, schema, table)
    typer.echo(f"Removed table: {schema}.{table}")


# ═══════════════════════════════════════════════════════════════════════════════
# COLUMN COMMANDS — mirrors Java column/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("column-list")
def column_list_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
):
    """List columns for a table."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    parts = table.split(".", 1)
    schema = parts[0] if len(parts) > 1 else None
    tbl = parts[-1]
    spec = loader.load_table_spec(connection, schema, tbl)
    if not spec:
        typer.echo("Table not found in configuration")
        raise typer.Exit(code=1)
    columns = spec.get("columns", [])
    for col in columns:
        name = col if isinstance(col, str) else col.get("name", col.get("column", ""))
        typer.echo(name)


@app.command("column-update")
def column_update_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    column: str = typer.Argument(..., help="Column name"),
    spec_json: str = typer.Option(None, help="JSON spec to set"),
):
    """Update column specification."""
    import json
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    parts = table.split(".", 1)
    schema = parts[0] if len(parts) > 1 else None
    tbl = parts[-1]
    tbl_spec = loader.load_table_spec(connection, schema, tbl) or {"columns": []}
    cols = tbl_spec.get("columns", [])
    found = False
    updates = json.loads(spec_json) if spec_json else {}
    for i, c in enumerate(cols):
        if isinstance(c, str) and c == column:
            cols[i] = {"name": column, **updates}
            found = True
            break
        elif isinstance(c, dict) and c.get("name") == column:
            c.update(updates)
            found = True
            break
    if not found:
        cols.append({"name": column, **updates})
    tbl_spec["columns"] = cols
    loader.save_table_spec(connection, schema, tbl, tbl_spec)
    typer.echo(f"Updated column: {column}")


@app.command("column-enable")
def column_enable_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    column: str = typer.Argument(..., help="Column name"),
):
    """Enable checks on a column."""
    column_update_cmd(connection, table, column, '{"enabled": true}')


@app.command("column-disable")
def column_disable_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    column: str = typer.Argument(..., help="Column name"),
):
    """Disable checks on a column."""
    column_update_cmd(connection, table, column, '{"enabled": false}')


# ═══════════════════════════════════════════════════════════════════════════════
# RULE COMMANDS — mirrors Java rule/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("rule-list")
def rule_list_cmd():
    """List all defined rules."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    rules = loader.load_rules()
    for name in sorted(rules.keys()):
        typer.echo(f"{name}")


@app.command("rule-add")
def rule_add_cmd(
    name: str = typer.Argument(..., help="Rule name"),
    expression: str = typer.Argument(..., help="Python expression for rule"),
    severity: str = typer.Option("warning", help="Default severity: warning|error|fatal"),
):
    """Add a new rule definition."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    rules = loader.load_rules()
    rules[name] = {"expression": expression, "severity": severity}
    loader.save_rules(rules)
    typer.echo(f"Added rule: {name}")


@app.command("rule-edit")
def rule_edit_cmd(
    name: str = typer.Argument(..., help="Rule name"),
    expression: str = typer.Option(None, help="New expression"),
    severity: str = typer.Option(None, help="New severity"),
):
    """Edit an existing rule."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    rules = loader.load_rules()
    if name not in rules:
        typer.echo(f"Rule '{name}' not found")
        raise typer.Exit(code=1)
    if expression:
        rules[name]["expression"] = expression
    if severity:
        rules[name]["severity"] = severity
    loader.save_rules(rules)
    typer.echo(f"Updated rule: {name}")


@app.command("rule-remove")
def rule_remove_cmd(name: str = typer.Argument(..., help="Rule name")):
    """Remove a rule definition."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    rules = loader.load_rules()
    if name not in rules:
        typer.echo(f"Rule '{name}' not found")
        raise typer.Exit(code=1)
    del rules[name]
    loader.save_rules(rules)
    typer.echo(f"Removed rule: {name}")


# ═══════════════════════════════════════════════════════════════════════════════
# SENSOR COMMANDS — mirrors Java sensor/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("sensor-list")
def sensor_list_cmd():
    """List all defined sensors."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    sensors = loader.load_sensors()
    for name in sorted(sensors.keys()):
        typer.echo(f"{name}")


@app.command("sensor-add")
def sensor_add_cmd(
    name: str = typer.Argument(..., help="Sensor name"),
    sql_template: str = typer.Argument(..., help="SQL template (Jinja2)"),
):
    """Add a new sensor definition."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    sensors = loader.load_sensors()
    sensors[name] = {"sql_template": sql_template}
    loader.save_sensors(sensors)
    typer.echo(f"Added sensor: {name}")


@app.command("sensor-edit")
def sensor_edit_cmd(
    name: str = typer.Argument(..., help="Sensor name"),
    sql_template: str = typer.Argument(..., help="New SQL template"),
):
    """Edit an existing sensor."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    sensors = loader.load_sensors()
    if name not in sensors:
        typer.echo(f"Sensor '{name}' not found")
        raise typer.Exit(code=1)
    sensors[name]["sql_template"] = sql_template
    loader.save_sensors(sensors)
    typer.echo(f"Updated sensor: {name}")


@app.command("sensor-remove")
def sensor_remove_cmd(name: str = typer.Argument(..., help="Sensor name")):
    """Remove a sensor definition."""
    from .services.definitions_loader import DefinitionsLoader
    loader = DefinitionsLoader()
    sensors = loader.load_sensors()
    if name not in sensors:
        typer.echo(f"Sensor '{name}' not found")
        raise typer.Exit(code=1)
    del sensors[name]
    loader.save_sensors(sensors)
    typer.echo(f"Removed sensor: {name}")


# ═══════════════════════════════════════════════════════════════════════════════
# DATA COMMANDS — mirrors Java data/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("data-delete")
def data_delete_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    data_type: str = typer.Option("all", help="Data type: results|readouts|samples|statistics|all"),
    before_days: int = typer.Option(None, help="Delete data older than N days"),
):
    """Delete stored data for a table."""
    from datetime import datetime, timezone, timedelta
    from .services.data_service import (
        CheckResultsDataService, SensorReadoutsDataService,
        ErrorSamplesDataService, StatisticsDataService
    )
    parts = table.split(".", 1)
    schema = parts[0] if len(parts) > 1 else None
    tbl = parts[-1]
    before = datetime.now(timezone.utc) - timedelta(days=before_days) if before_days else None
    deleted = 0
    if data_type in ("results", "all"):
        deleted += CheckResultsDataService().delete_results(connection, schema, tbl, before=before)
    if data_type in ("readouts", "all"):
        deleted += SensorReadoutsDataService().delete_readouts(connection, schema, tbl, before=before)
    if data_type in ("samples", "all"):
        deleted += ErrorSamplesDataService().delete_samples(connection, schema, tbl, before=before)
    if data_type in ("statistics", "all"):
        deleted += StatisticsDataService().delete_statistics(connection, schema, tbl, before=before)
    typer.echo(f"Deleted {deleted} records")


@app.command("data-export")
def data_export_cmd(
    connection: str = typer.Argument(..., help="Connection name"),
    table: str = typer.Argument(..., help="Table (schema.table)"),
    output: str = typer.Option("export.json", help="Output file path"),
    data_type: str = typer.Option("results", help="Data type: results|readouts|samples|statistics"),
):
    """Export stored data to JSON file."""
    import json
    from .services.data_service import (
        CheckResultsDataService, SensorReadoutsDataService,
        ErrorSamplesDataService, StatisticsDataService, CheckResultListFilterParameters,
        SensorReadoutsDetailedFilterParameters, ErrorSamplesFilterParameters
    )
    parts = table.split(".", 1)
    schema = parts[0] if len(parts) > 1 else None
    tbl = parts[-1]
    data = []
    if data_type == "results":
        filters = CheckResultListFilterParameters(connection=connection, schema=schema, table=tbl, limit=10000)
        data = CheckResultsDataService().list_results(filters)
    elif data_type == "readouts":
        filters = SensorReadoutsDetailedFilterParameters(connection=connection, schema=schema, table=tbl, limit=10000)
        data = SensorReadoutsDataService().list_readouts(filters)
    elif data_type == "samples":
        filters = ErrorSamplesFilterParameters(connection=connection, schema=schema, table=tbl, limit=10000)
        data = ErrorSamplesDataService().list_samples(filters)
    elif data_type == "statistics":
        data = StatisticsDataService().list_statistics(connection, schema, tbl, limit=10000)
    Path(output).write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    typer.echo(f"Exported {len(data)} records to {output}")


@app.command("data-repair")
def data_repair_cmd(
    connection: str = typer.Option(None, help="Connection name (optional)"),
):
    """Repair/rebuild data indices and caches."""
    from .services.data_service import TableStatusCache
    cache = TableStatusCache.get_instance()
    cache._holder.clear()
    typer.echo("Cleared table status cache")
    # Additional repair operations can be added here
    typer.echo("Data repair complete")


# ═══════════════════════════════════════════════════════════════════════════════
# SSO COMMANDS — mirrors Java sso/* CLI commands
# ═══════════════════════════════════════════════════════════════════════════════


@app.command("sso-login")
def sso_login_cmd(
    username: str = typer.Option(..., prompt=True, help="Username"),
    password: str = typer.Option(..., prompt=True, hide_input=True, confirmation_prompt=False, help="Password"),
    base_url: str = typer.Option("http://localhost:8080/api/v1", help="Base URL of the API"),
):
    """Authenticate against the API and store tokens locally."""
    import requests

    url = base_url.rstrip("/") + "/auth/login"
    resp = requests.post(url, json={"username": username, "password": password}, timeout=15)
    if resp.status_code != 200:
        typer.echo(f"Login failed: {resp.status_code} {resp.text}")
        raise typer.Exit(code=1)
    data = resp.json()
    to_store = {
        "base_url": base_url.rstrip("/"),
        "access_token": data.get("access_token"),
        "refresh_token": data.get("refresh_token"),
        "username": data.get("username"),
        "role": data.get("role"),
        "expires_in": data.get("expires_in"),
    }
    _save_tokens(to_store)
    typer.echo(f"Logged in as {to_store['username']} ({to_store['role']})")


@app.command("sso-logout")
def sso_logout_cmd():
    """Clear stored tokens."""
    p = _tokens_path()
    try:
        p.unlink()
        typer.echo("Logged out (local tokens removed)")
    except FileNotFoundError:
        typer.echo("No stored tokens found")


@app.command("sso-token")
def sso_token_cmd(refresh: bool = typer.Option(False, help="Attempt refresh if token missing/expired")):
    """Print current access token (refresh if requested)."""
    import requests

    data = _load_tokens()
    token = data.get("access_token")
    if token:
        typer.echo(token)
        return
    if not refresh:
        typer.echo("No access token stored. Use sso-login.")
        raise typer.Exit(code=1)
    # Try to refresh
    base_url = data.get("base_url")
    rtoken = data.get("refresh_token")
    if not base_url or not rtoken:
        typer.echo("Missing base_url or refresh_token. Use sso-login.")
        raise typer.Exit(code=1)
    resp = requests.post(base_url.rstrip("/") + "/auth/refresh", json={"refresh_token": rtoken}, timeout=15)
    if resp.status_code != 200:
        typer.echo(f"Refresh failed: {resp.status_code} {resp.text}")
        raise typer.Exit(code=1)
    new = resp.json()
    data["access_token"] = new.get("access_token")
    _save_tokens(data)
    typer.echo(data["access_token"]) 


# ═══════════════════════════════════════════════════════════════════════════════
# CLOUD COMMANDS — mirrors Java cloud/* CLI commands (local stub)
# ═══════════════════════════════════════════════════════════════════════════════


@app.command("cloud-login")
def cloud_login_cmd(api_key: str = typer.Option(..., prompt=True, hide_input=True, help="Cloud API key")):
    """Login to DQOps Cloud (local stub stores key in USERHOME)."""
    from .services.cloud_stub import InstanceCloudLoginService

    svc = InstanceCloudLoginService()
    svc.login_with_api_key(api_key)
    typer.echo("Cloud login successful (stub)")


@app.command("cloud-sync")
def cloud_sync_cmd(direction: str = typer.Option("up", help="Direction: up|down|status")):
    """Synchronize local userhome with stub cloud storage."""
    from .services.cloud_stub import DqoCloudSynchronizationService

    svc = DqoCloudSynchronizationService()
    if direction == "up":
        n = svc.sync_up()
        typer.echo(f"Uploaded {n} files to cloud (stub)")
    elif direction == "down":
        n = svc.sync_down()
        typer.echo(f"Downloaded {n} files from cloud (stub)")
    else:
        stat = svc.status()
        typer.echo(stat)


@app.command("cloud-status")
def cloud_status_cmd():
    """Show synchronization status with stub cloud storage."""
    from .services.cloud_stub import DqoCloudSynchronizationService

    svc = DqoCloudSynchronizationService()
    typer.echo(svc.status())


@app.command("api-key-create")
def api_key_create_cmd(
    user_id: str = typer.Argument("default", help="User ID for the API key"),
):
    """Create an API key for programmatic access."""
    from .auth import SignatureService

    svc = SignatureService()
    api_key = svc.create_api_key(user_id)
    typer.echo("API Key (save this, it won't be shown again):")
    typer.echo(api_key)
    typer.echo("\nSet this as DQOPS_API_KEY environment variable or use X-API-Key header")


# ═══════════════════════════════════════════════════════════════════════════════
# OPENAPI COMMANDS — Generate OpenAPI specification
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("openapi-generate")
def openapi_generate_cmd(
    output: str = typer.Option("openapi.json", help="Output file path (.json or .yaml)"),
):
    """Generate OpenAPI specification file."""
    from .openapi import save_openapi_spec, save_openapi_yaml

    if output.endswith(".yaml") or output.endswith(".yml"):
        path = save_openapi_yaml(output)
    else:
        path = save_openapi_spec(output)
    typer.echo(f"OpenAPI specification generated: {path}")


@app.command("openapi-serve")
def openapi_serve_cmd(
    host: str = typer.Option("0.0.0.0", help="Host to bind"),
    port: int = typer.Option(8081, help="Port for docs server"),
):
    """Start a server with Swagger UI for API documentation."""
    from flask import Flask
    from .openapi import register_openapi_routes

    docs_app = Flask(__name__)
    register_openapi_routes(docs_app)
    typer.echo(f"Starting OpenAPI docs server at http://{host}:{port}/api/docs")
    docs_app.run(host=host, port=port, debug=False)


# ═══════════════════════════════════════════════════════════════════════════════
# ADDITIONAL CLOUD COMMANDS — Complete cloud/* CLI coverage
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("cloud-logout")
def cloud_logout_cmd():
    """Logout from DQOps Cloud (clears stored credentials)."""
    from .services.cloud_stub import InstanceCloudLoginService

    svc = InstanceCloudLoginService()
    svc.logout()
    typer.echo("Cloud logout successful")


# ═══════════════════════════════════════════════════════════════════════════════
# ADDITIONAL SSO/AUTH COMMANDS — Complete sso/* CLI coverage
# ═══════════════════════════════════════════════════════════════════════════════

@app.command("sso-status")
def sso_status_cmd():
    """Show current SSO/authentication status."""
    data = _load_tokens()
    if not data or not data.get("access_token"):
        typer.echo("Not logged in")
        typer.echo("Use 'dqops sso-login' to authenticate")
        return
    typer.echo(f"Logged in as: {data.get('username', 'unknown')}")
    typer.echo(f"Role: {data.get('role', 'unknown')}")
    typer.echo(f"Base URL: {data.get('base_url', 'unknown')}")
    if data.get("expires_in"):
        typer.echo(f"Token expires in: {data.get('expires_in')} seconds")


@app.command("token-create")
def token_create_cmd(
    user_id: str = typer.Argument(..., help="User ID to create token for"),
    role: str = typer.Option("viewer", help="Role: admin|editor|operator|viewer"),
    expiry_hours: int = typer.Option(24, help="Token expiry in hours"),
):
    """Create a JWT token for API access."""
    from .auth import SignatureService, DqoUserPrincipal, DqoUserRole, DqoPermissionGrantedAuthorities

    svc = SignatureService()
    try:
        user_role = DqoUserRole(role)
    except ValueError:
        typer.echo(f"Invalid role: {role}. Must be one of: admin, editor, operator, viewer")
        raise typer.Exit(code=1)

    user = DqoUserPrincipal(
        user_id=user_id,
        role=user_role,
        permissions=DqoPermissionGrantedAuthorities.for_role(user_role),
    )

    token = svc.create_token(user, expiry_hours)
    typer.echo(f"JWT Token (expires in {expiry_hours}h):")
    typer.echo(token)
    typer.echo("\nUse this token in the Authorization header:")
    typer.echo(f"  Authorization: Bearer {token[:50]}...")
