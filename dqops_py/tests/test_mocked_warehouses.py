import os


class _FakeConnector:
    def table_exists(self, schema, table):
        return True

    def count_rows(self, schema, table, partition_column=None, since_days=None):
        return 1

    def duplicates_percent(self, schema, table, column, partition_column=None, since_days=None):
        return 0.0

    def accepted_values_invalid_percent(self, schema, table, column, accepted_values, partition_column=None, since_days=None):
        return 0.0

    def regex_invalid_percent(self, schema, table, column, pattern, partition_column=None, since_days=None):
        return 0.0

    def column_exists(self, schema, table, column):
        return True

    def null_percent(self, schema, table, column, partition_column=None, since_days=None):
        return 0.0

    def value_out_of_range_percent(self, schema, table, column, min_value, max_value, partition_column=None, since_days=None):
        return 0.0

    def max_timestamp_age_hours(self, schema, table, column):
        return 0.0


def test_mocked_snowflake_redshift_bigquery(tmp_path, monkeypatch):
    # Create a temp userhome (not strictly required after monkeypatch, but keeps isolation)
    os.environ["DQOPS_USERHOME"] = str(tmp_path)
    (tmp_path / "checks").mkdir(parents=True, exist_ok=True)
    (tmp_path / "results").mkdir(parents=True, exist_ok=True)

    import importlib
    checks_engine = importlib.import_module("dqops_py.services.checks_engine")
    core_models = importlib.import_module("dqops_py.models.core")

    # Monkeypatch connector factory to return a fake connector regardless of config
    monkeypatch.setattr(checks_engine, "_make_connector", lambda cfg: _FakeConnector())
    # Monkeypatch connections loader to avoid reading YAML and optional deps
    def _fake_load_connections(self):
        return {
            "sf": core_models.ConnectionConfig(name="sf", type="snowflake"),
            "rs": core_models.ConnectionConfig(name="rs", type="redshift"),
            "bq": core_models.ConnectionConfig(name="bq", type="bigquery"),
        }
    monkeypatch.setattr(checks_engine.DefinitionsLoader, "load_connections", _fake_load_connections)

    for conn in ("sf", "rs", "bq"):
        payload = {
            "check_search_filters": {
                "connection": conn,
                "full_table_name": "public.t",
                "column": "id",
                "accepted_values": ["x"],
                "regex_pattern": ".*",
                "enabled": True,
            }
        }
        res = checks_engine.run_checks_with_filters(payload)
        assert res["status"] == "succeeded"
        assert res["result"]["executed_checks"] > 0
