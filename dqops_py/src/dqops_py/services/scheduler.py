from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List
from pathlib import Path

import yaml
from apscheduler.schedulers.background import BackgroundScheduler

from ..config import Config
from ..services.checks_engine import run_checks_with_filters


@dataclass
class ScheduleEntry:
    connection: str
    table: str
    column: Optional[str] = None
    cron: str = "0 2 * * *"  # default daily at 02:00
    schedule_id: Optional[int] = None  # when sourced from DB


class SchedulerService:
    def __init__(self, userhome: Optional[str] = None):
        cfg = Config.from_env()
        self.userhome = Path(userhome or cfg.USERHOME)
        self.scheduler = BackgroundScheduler()

    def start(self) -> None:
        # YAML schedules (legacy)
        entries = self._load_schedules()
        # DB schedules (preferred)
        try:
            entries += self._load_db_schedules()
        except Exception:
            pass
        for i, e in enumerate(entries):
            job_id = f"dqops-{e.schedule_id}" if e.schedule_id is not None else f"dqops-yaml-{i}"
            self.scheduler.add_job(
                self._run_entry,
                trigger="cron",
                id=job_id,
                kwargs={"entry": e},
                **self._parse_cron(e.cron),
                replace_existing=True,
            )
        self.scheduler.start(paused=False)

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def _run_entry(self, entry: ScheduleEntry):
        payload = {
            "check_search_filters": {
                "connection": entry.connection,
                "full_table_name": entry.table,
                "column": entry.column,
                "enabled": True,
            }
        }
        run_checks_with_filters(payload)
        # Persist last_run_at for DB schedules
        if entry.schedule_id is not None:
            try:
                from ..db import get_session
                from ..models.persist import ScheduleDB
                from datetime import datetime as _dt, timezone as _tz
                with get_session() as s:
                    rec = s.get(ScheduleDB, entry.schedule_id)
                    if rec:
                        rec.last_run_at = _dt.now(_tz.utc)
                        s.add(rec)
            except Exception:
                pass

    def _load_schedules(self) -> List[ScheduleEntry]:
        path = self.userhome / "schedules.yaml"
        if not path.exists():
            return []
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            return []
        items = data.get("schedules") if isinstance(data, dict) else data
        items = items or []
        result: List[ScheduleEntry] = []
        for it in items:
            try:
                result.append(
                    ScheduleEntry(
                        connection=it["connection"],
                        table=it["table"],
                        column=it.get("column"),
                        cron=it.get("cron", "0 2 * * *"),
                    )
                )
            except Exception:
                continue
        return result

    def _load_db_schedules(self) -> List[ScheduleEntry]:
        try:
            from ..db import get_session
            from ..models.persist import ScheduleDB
            with get_session() as s:
                rows = s.exec(ScheduleDB.__table__.select()).all()  # type: ignore[attr-defined]
                result: List[ScheduleEntry] = []
                for r in rows:
                    # row is RowMapping; map fields
                    result.append(
                        ScheduleEntry(
                            connection=r["connection"],
                            table=(f"{r['schema']}.{r['table']}" if r["schema"] else r["table"]),
                            column=r.get("column"),
                            cron=r["cron"],
                            schedule_id=r["id"],
                        )
                    )
                return result
        except Exception:
            return []

    @staticmethod
    def _parse_cron(expr: str):
        # minute hour day month day_of_week
        parts = (expr or "").split()
        while len(parts) < 5:
            parts.append("*")
        minute, hour, day, month, dow = parts[:5]
        return {
            "minute": minute,
            "hour": hour,
            "day": day,
            "month": month,
            "day_of_week": dow,
        }
