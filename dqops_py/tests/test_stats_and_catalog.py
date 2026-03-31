from __future__ import annotations

import os
from pathlib import Path

import pytest

from dqops_py import create_app


class _FakeConnector:
    def list_columns(self, schema, table):
        return [
            {"name": "a", "data_type": "integer", "nullable": True, "ordinal_position": 1},
            {"name": "b", "data_type": "text", "nullable": True, "ordinal_position": 2},
        ]

    def column_stats(self, schema, table, column, partition_column=None, since_days=None):
        return {
            "row_count": 10,
            "null_count": 1,
            "distinct_count": 9,
            "min": "1" if column == "a" else None,
            "max": "9" if column == "a" else None,
            "avg": 5.0 if column == "a" else None,
            "stddev": 2.0 if column == "a" else None,
        }


@pytest.fixture(autouse=True)
def _tmp_userhome(tmp_path, monkeypatch):
    # Create a temporary userhome with a fake connection
    userhome = tmp_path / "userhome"
    userhome.mkdir(parents=True, exist_ok=True)
    (userhome / "checks").mkdir(exist_ok=True)
    (userhome / "connections.yaml").write_text(
        """
connections:
  - name: fake
    type: postgres
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("DQOPS_USERHOME", str(userhome))
    yield


def test_catalog_endpoints():
    app = create_app()
    client = app.test_client()
    r = client.get("/api/v1/catalog/sensors")
    assert r.status_code == 200
    assert r.json["items"]
    r = client.get("/api/v1/catalog/rules")
    assert r.status_code == 200
    assert r.json["items"]


def test_schedules_db_crud():
    app = create_app()
    client = app.test_client()
    # Create
    r = client.post("/api/v1/schedules-db", json={
        "connection": "fake",
        "table": "public.t",
        "cron": "*/5 * * * *",
    })
    assert r.status_code == 200
    sched_id = r.json["id"]
    # List
    r = client.get("/api/v1/schedules-db")
    assert r.status_code == 200
    assert any(it["id"] == sched_id for it in r.json["items"])  # type: ignore[index]
    # Delete
    r = client.delete(f"/api/v1/schedules-db/{sched_id}")
    assert r.status_code == 200


def test_stats_compute_and_list(monkeypatch):
    # Monkeypatch StatsService to avoid dependence on real connections/DB
    from dqops_py.services.stats_service import StatsService

    monkeypatch.setattr(StatsService, "compute_and_persist", lambda self, *a, **k: {"a": {"row_count": 10}})
    monkeypatch.setattr(StatsService, "latest_stats", lambda self, *a, **k: {"a": [{"row_count": 10}]})

    app = create_app()
    client = app.test_client()
    # Compute stats
    r = client.post("/api/v1/stats/compute", json={
        "connection": "fake",
        "table": "public.t"
    })
    assert r.status_code == 200
    # List latest
    r = client.get("/api/v1/stats?connection=fake&table=public.t&per=1")
    assert r.status_code == 200
    items = r.json.get("items", {})
    assert "a" in items and isinstance(items["a"], list)
    assert items["a"][0]["row_count"] == 10
