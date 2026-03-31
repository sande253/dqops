from dqops_py import create_app


def test_home_page_renders():
    app = create_app()
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"DQOps (Python Edition)" in resp.data


def test_health_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/healthz")
    assert resp.status_code == 200
    assert resp.json.get("status") == "ok"


def test_summary_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/summary")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "counts" in data
