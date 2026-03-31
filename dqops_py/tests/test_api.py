from dqops_py import create_app


def test_results_endpoint_lists_items():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/results")
    assert resp.status_code == 200
    body = resp.get_json()
    assert "items" in body


def test_incidents_endpoint_lists_items():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/incidents")
    assert resp.status_code == 200
    body = resp.get_json()
    assert "items" in body
