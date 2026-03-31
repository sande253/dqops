from __future__ import annotations

from dqops_py import create_app


def test_ingestion_endpoint_creates_runs_and_incident():
    app = create_app()
    client = app.test_client()

    payload = {
        "results": [
            {
                "connection": "local_pg",
                "schema": "public",
                "table": "customers",
                "check_name": "availability.table_exists",
                "severity": "valid",
                "executed_at": "2026-02-18T00:00:00Z",
            },
            {
                "connection": "local_pg",
                "schema": "public",
                "table": "customers",
                "check_name": "uniqueness.duplicates_percent",
                "severity": "error",
                "message": "2.0% duplicate IDs",
            },
        ]
    }

    r = client.post("/api/v1/results/ingest", json=payload)
    assert r.status_code == 200
    data = r.get_json()
    assert data.get("status") == "ok"
    assert data.get("processed") == 2
    assert data.get("runs_created") >= 1

    # Incidents should include the error check as open
    ir = client.get("/api/v1/incidents")
    assert ir.status_code == 200
    items = ir.get_json().get("items", [])
    assert any(it.get("check_name") == "uniqueness.duplicates_percent" for it in items)
