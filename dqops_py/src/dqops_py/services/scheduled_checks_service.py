"""
Scheduled checks finder service — Python equivalent of Java
ScheduledTargetChecksFindService / ScheduledChecksCollection.

Finds all checks that are due to run based on schedule groups and
cron expressions, then dispatches them via the job queue.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _cron_to_group(cron: str) -> str:
    """Infer a schedule group name from a cron expression."""
    parts = cron.strip().split()
    if len(parts) != 5:
        return "daily"
    _, hour, dom, month, dow = parts
    if dow != "*" and dom == "*":
        return "weekly"
    if dom != "*" and month == "*":
        return "monthly"
    return "daily"


class ScheduledChecksCollection:
    """Mirrors Java ScheduledChecksCollection — a batch of checks to run on schedule."""

    def __init__(self, schedule_group: str, cron: str):
        self.schedule_group = schedule_group
        self.cron = cron
        self.table_checks: List[Dict[str, Any]] = []

    def add_table(self, connection: str, schema: Optional[str], table: str,
                  checks: Optional[List[str]] = None):
        self.table_checks.append({
            "connection": connection,
            "schema": schema,
            "table": table,
            "checks": checks or [],
        })

    def to_dict(self) -> dict:
        return {
            "schedule_group": self.schedule_group,
            "cron": self.cron,
            "table_count": len(self.table_checks),
            "tables": self.table_checks,
        }


class ScheduledTargetChecksFindService:
    """
    Finds all checks scheduled to run for a given schedule group.

    Mirrors Java ScheduledTargetChecksFindService / ScheduledTargetChecksFindServiceImpl.
    Reads connection YAML definitions and collects tables whose scheduling
    group matches the requested group.
    """

    def __init__(self):
        from .definitions_loader import DefinitionsLoader
        self._loader = DefinitionsLoader()

    def find_checks_for_schedule_group(
        self,
        schedule_group: str = "daily",
        cron_override: Optional[str] = None,
    ) -> ScheduledChecksCollection:
        """
        Collect all tables/checks configured for the given schedule group.

        Parameters
        ----------
        schedule_group : str
            One of ``profiling``, ``daily``, ``weekly``, ``monthly``,
            ``partitioned_daily``, ``partitioned_monthly``, or a custom label.
        cron_override : str, optional
            Override cron expression for the returned collection.

        Returns
        -------
        ScheduledChecksCollection
        """
        DEFAULT_CRONS = {
            "profiling": "0 1 * * *",
            "daily": "0 2 * * *",
            "weekly": "0 3 * * 0",
            "monthly": "0 4 1 * *",
            "partitioned_daily": "0 5 * * *",
            "partitioned_monthly": "0 6 1 * *",
        }
        cron = cron_override or DEFAULT_CRONS.get(schedule_group, "0 2 * * *")
        collection = ScheduledChecksCollection(schedule_group=schedule_group, cron=cron)

        try:
            connections = self._loader.load_connections()
        except Exception as exc:
            logger.warning("Could not load connections: %s", exc)
            return collection

        for conn_name, conn_cfg in connections.items():
            # Load tables for this connection
            try:
                tables = self._loader.list_tables_for_connection(conn_name)
            except Exception:
                tables = []

            for tbl in tables:
                schema = tbl.get("schema")
                table = tbl.get("table") or tbl.get("name", "")
                if not table:
                    continue

                # Check if this table has checks for the requested schedule group
                checks = self._get_checks_for_group(
                    conn_name, schema, table, schedule_group
                )
                if checks is not None:
                    collection.add_table(
                        connection=conn_name,
                        schema=schema,
                        table=table,
                        checks=checks,
                    )

        return collection

    def find_all_schedule_groups(self) -> List[Dict[str, Any]]:
        """
        Return all schedule groups defined across all connections.

        Mirrors Java ScheduledChecksCollection listing in the scheduler.
        """
        groups = {}
        DEFAULT_CRONS = {
            "profiling": "0 1 * * *",
            "daily": "0 2 * * *",
            "weekly": "0 3 * * 0",
            "monthly": "0 4 1 * *",
        }
        try:
            # Load DB schedules
            from ..db import get_session
            from ..models.persist import ScheduleDB
            from sqlmodel import select
            with get_session() as s:
                rows = s.exec(select(ScheduleDB)).all()
                for row in rows:
                    # Derive schedule group from cron pattern or use "daily" as default
                    cron = row.cron or "0 2 * * *"
                    g = _cron_to_group(cron)
                    if g not in groups:
                        groups[g] = {"schedule_group": g, "cron": cron, "source": "database"}
        except Exception:
            pass

        # Always include defaults
        for g, cron in DEFAULT_CRONS.items():
            if g not in groups:
                groups[g] = {"schedule_group": g, "cron": cron, "source": "default"}

        return list(groups.values())

    def dispatch_scheduled_checks(
        self,
        schedule_group: str = "daily",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Find and dispatch all checks for the given schedule group via the job queue.

        Mirrors Java RunChecksQueueJob triggered from cron scheduler.

        Parameters
        ----------
        schedule_group : str
        dry_run : bool  If True, return what would be dispatched without running.

        Returns
        -------
        dict  Summary of dispatched jobs.
        """
        collection = self.find_checks_for_schedule_group(schedule_group)
        dispatched = []

        if dry_run:
            return {
                "dry_run": True,
                "schedule_group": schedule_group,
                "would_dispatch": len(collection.table_checks),
                "tables": collection.table_checks,
            }

        from .job_queue import JobQueue
        from .checks_engine import run_checks_with_filters

        queue = JobQueue.get_instance()

        for tbl in collection.table_checks:
            conn = tbl["connection"]
            schema = tbl.get("schema")
            table = tbl["table"]
            checks = tbl.get("checks", [])

            payload = {
                "check_search_filters": {
                    "connection": conn,
                    "full_table_name": f"{schema}.{table}" if schema else table,
                    "enabled": True,
                    "check_type": schedule_group,
                },
                "checks": checks,
            }

            job_key = f"scheduled-{schedule_group}-{conn}-{schema}-{table}"

            def _make_fn(p: dict):
                return lambda: run_checks_with_filters(p)

            job = queue.submit(
                job_type="run_checks_scheduled",
                fn=_make_fn(payload),
                params=payload,
                job_business_key=job_key,
            )
            dispatched.append({
                "job_id": job.job_id,
                "connection": conn,
                "table": table,
                "status": job.status.value,
            })

        return {
            "schedule_group": schedule_group,
            "dispatched_count": len(dispatched),
            "dispatched_at": datetime.now(timezone.utc).isoformat() + "Z",
            "jobs": dispatched,
        }

    def _get_checks_for_group(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        schedule_group: str,
    ) -> Optional[List[str]]:
        """
        Return list of check names for the schedule group, or None if table
        has no checks configured for this group.
        Reads from YAML spec if available.
        """
        try:
            spec = self._loader.load_table_spec(connection, schema, table)
            if not spec:
                return []
            checks_cfg = spec.get("checks", {})
            group_checks = checks_cfg.get(schedule_group, [])
            if isinstance(group_checks, list):
                return group_checks
            return list(group_checks.keys()) if isinstance(group_checks, dict) else []
        except Exception:
            # If no table spec, include table with default checks
            return []

