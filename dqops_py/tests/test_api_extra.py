from dqops_py import create_app


def test_list_connections_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/connections")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "items" in data
    assert isinstance(data["items"], list)


def test_get_schedules_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/v1/schedules")
    assert resp.status_code == 200
    data = resp.get_json()
    assert isinstance(data, dict)
    assert "schedules" in data or data == {}
