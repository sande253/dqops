from fastapi.testclient import TestClient

from dqops_py.asgi import app as fastapi_app


def test_fastapi_healthz():
    client = TestClient(fastapi_app)
    r = client.get("/api/v1/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_fastapi_summary():
    client = TestClient(fastapi_app)
    r = client.get("/api/v1/summary")
    assert r.status_code == 200
    data = r.json()
    assert "counts" in data
    assert "timeline" in data
