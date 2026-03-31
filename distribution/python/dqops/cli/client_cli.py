"""
DQOps Client CLI - Command-line interface for interacting with remote DQOps server.

This is a client-side CLI for users who want to interact with a remote DQOps server.
It's separate from the core dqops_py CLI which runs the actual DQOps application.
"""

import click
import json
from typing import Optional
from pathlib import Path

from dqops.client import Client
from dqops.airflow.common.tools.backend_detector import get_backend_info


@click.group()
@click.option('--base-url', default='http://localhost:8888',
              help='DQOps server base URL')
@click.option('--api-key', default=None, help='API key for authentication')
@click.pass_context
def cli(ctx, base_url: str, api_key: Optional[str]):
    """DQOps Client CLI - Interact with remote DQOps server."""
    ctx.ensure_object(dict)
    ctx.obj['base_url'] = base_url
    ctx.obj['api_key'] = api_key

    # Create client
    headers = {}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'

    ctx.obj['client'] = Client(base_url=base_url, headers=headers)


@cli.command()
@click.pass_context
def info(ctx):
    """Get DQOps server information."""
    client = ctx.obj['client']

    try:
        backend_info = get_backend_info(client)

        click.echo("DQOps Server Information")
        click.echo("=" * 50)
        click.echo(f"Base URL:        {backend_info['base_url']}")
        click.echo(f"Backend Type:    {backend_info['backend']}")
        click.echo(f"Compatible:      {backend_info['compatible']}")

        if 'version' in backend_info:
            click.echo(f"\nVersion Info:")
            for key, value in backend_info['version'].items():
                click.echo(f"  {key}: {value}")

        if 'health' in backend_info:
            click.echo(f"\nHealth Status:")
            for key, value in backend_info['health'].items():
                click.echo(f"  {key}: {value}")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.group()
def connection():
    """Manage data source connections."""
    pass


@connection.command('list')
@click.pass_context
def connection_list(ctx):
    """List all connections."""
    client = ctx.obj['client']
    base_url = ctx.obj['base_url']

    try:
        import httpx
        response = httpx.get(f"{base_url}/api/v1/connections")

        if response.status_code == 200:
            connections = response.json()

            if not connections:
                click.echo("No connections found.")
                return

            click.echo("Connections:")
            click.echo("=" * 50)

            if isinstance(connections, list):
                for conn in connections:
                    click.echo(f"  - {conn.get('name', 'N/A')}")
            elif isinstance(connections, dict) and 'items' in connections:
                for conn in connections['items']:
                    click.echo(f"  - {conn.get('name', 'N/A')}")
        else:
            click.echo(f"Error: API returned status {response.status_code}", err=True)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.group()
def check():
    """Run and manage data quality checks."""
    pass


@check.command('run')
@click.option('--connection', help='Connection name filter')
@click.option('--table', help='Table name filter')
@click.option('--schema', help='Schema name filter')
@click.option('--wait/--no-wait', default=True, help='Wait for completion')
@click.pass_context
def check_run(ctx, connection: Optional[str], table: Optional[str],
              schema: Optional[str], wait: bool):
    """Run data quality checks."""
    base_url = ctx.obj['base_url']

    try:
        import httpx

        payload = {
            "check_search_filters": {}
        }

        if connection:
            payload["check_search_filters"]["connection"] = connection
        if table:
            payload["check_search_filters"]["full_table_name"] = f"{schema}.{table}" if schema else table
        if schema and not table:
            payload["check_search_filters"]["schema"] = schema

        click.echo("Running checks...")
        click.echo(f"Filters: {json.dumps(payload['check_search_filters'], indent=2)}")

        response = httpx.post(
            f"{base_url}/api/v1/run_checks",
            json=payload,
            timeout=300.0
        )

        if response.status_code == 200:
            result = response.json()
            click.echo(f"\n✓ Checks completed successfully")
            click.echo(f"Result: {json.dumps(result, indent=2)}")
        else:
            click.echo(f"Error: API returned status {response.status_code}", err=True)
            click.echo(response.text, err=True)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.group()
def results():
    """View check results."""
    pass


@results.command('list')
@click.option('--limit', default=10, help='Number of results to show')
@click.option('--format', 'output_format', type=click.Choice(['table', 'json']),
              default='table', help='Output format')
@click.pass_context
def results_list(ctx, limit: int, output_format: str):
    """List recent check results."""
    base_url = ctx.obj['base_url']

    try:
        import httpx

        response = httpx.get(
            f"{base_url}/api/v1/results",
            params={'limit': limit},
            timeout=30.0
        )

        if response.status_code == 200:
            data = response.json()

            if output_format == 'json':
                click.echo(json.dumps(data, indent=2))
            else:
                items = data.get('items', [])
                if not items:
                    click.echo("No results found.")
                    return

                click.echo(f"\nRecent Results (showing {len(items)} of {data.get('total', 0)}):")
                click.echo("=" * 100)
                click.echo(f"{'ID':<6} {'Created':<20} {'Connection':<15} {'Table':<20} {'Severity':<10}")
                click.echo("-" * 100)

                for item in items:
                    table_name = f"{item.get('schema', '')}.{item.get('table', '')}"
                    click.echo(
                        f"{item.get('id', 'N/A'):<6} "
                        f"{item.get('created_at', 'N/A')[:19]:<20} "
                        f"{item.get('connection', 'N/A'):<15} "
                        f"{table_name:<20} "
                        f"{item.get('highest_severity', 'N/A'):<10}"
                    )
        else:
            click.echo(f"Error: API returned status {response.status_code}", err=True)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@cli.group()
def ingest():
    """Ingest check results from files."""
    pass


@ingest.command('csv')
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--delimiter', default=',', help='CSV delimiter')
@click.pass_context
def ingest_csv(ctx, file_path: str, delimiter: str):
    """Ingest check results from CSV file."""
    base_url = ctx.obj['base_url']
    api_key = ctx.obj.get('api_key')

    try:
        from dqops.ingestion.csv_ingestion import CSVIngestion

        ingestion = CSVIngestion(base_url, api_key)
        click.echo(f"Ingesting from: {file_path}")

        result = ingestion.ingest(file_path, delimiter=delimiter)

        if result.success:
            click.echo(f"✓ Ingestion successful")
            click.echo(f"  Records processed: {result.records_processed}")
        else:
            click.echo(f"✗ Ingestion failed", err=True)
            click.echo(f"  Records failed: {result.records_failed}", err=True)
            if result.errors:
                click.echo(f"  Errors:", err=True)
                for error in result.errors:
                    click.echo(f"    - {error}", err=True)

    except ImportError as e:
        click.echo(f"Error: {e}", err=True)
        click.echo("Make sure dqops ingestion module is installed.", err=True)
        raise click.Abort()
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


@ingest.command('json')
@click.argument('file_path', type=click.Path(exists=True))
@click.pass_context
def ingest_json(ctx, file_path: str):
    """Ingest check results from JSON file."""
    base_url = ctx.obj['base_url']
    api_key = ctx.obj.get('api_key')

    try:
        from dqops.ingestion.json_ingestion import JSONIngestion

        ingestion = JSONIngestion(base_url, api_key)
        click.echo(f"Ingesting from: {file_path}")

        result = ingestion.ingest(file_path)

        if result.success:
            click.echo(f"✓ Ingestion successful")
            click.echo(f"  Records processed: {result.records_processed}")
        else:
            click.echo(f"✗ Ingestion failed", err=True)
            click.echo(f"  Records failed: {result.records_failed}", err=True)
            if result.errors:
                click.echo(f"  Errors:", err=True)
                for error in result.errors:
                    click.echo(f"    - {error}", err=True)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise click.Abort()


if __name__ == '__main__':
    cli(obj={})

