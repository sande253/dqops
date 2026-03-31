from dqops_py import create_app


class _FakeConnector:
    def list_columns(self, schema, table):
        return [
            {"column_name": "id", "data_type": "INT64", "is_nullable": "NO", "ordinal_position": 1},
            {"column_name": "name", "data_type": "STRING", "is_nullable": "YES", "ordinal_position": 2},
        ]


def test_metadata_columns_endpoint_monkeypatched(monkeypatch):
    app = create_app()

    # Monkeypatch connector factory used by Flask blueprint
    import importlib
    api_mod = importlib.import_module("dqops_py.blueprints.api")

    def _fake_make_connector(cfg):
        return _FakeConnector()

    monkeypatch.setattr(api_mod, "_make_connector", _fake_make_connector)

    # Also monkeypatch connections loader to avoid reading disk
    class _Cfg:
        def __init__(self, name):
            self.name = name
            self.type = "postgres"

    def _fake_load():
        return {"test": _Cfg("test")}

    monkeypatch.setattr(api_mod.DefinitionsLoader, "load_connections", lambda self: _fake_load())

    client = app.test_client()
    r = client.get("/api/v1/metadata/columns?connection=test&table=any")
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data.get("items"), list)
    assert data["items"][0]["column_name"] == "id"


def test_group_summary_empty(app=None):
    # With empty DB, should respond with empty items
    app = app or create_app()
    client = app.test_client()
    r = client.get("/api/v1/summary/groups")
    assert r.status_code == 200
    data = r.get_json()
    assert "items" in data
