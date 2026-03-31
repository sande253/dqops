from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Optional, List

import yaml

from ..config import Config
from ..models.core import ConnectionConfig


class DefinitionsLoader:
    """
    Loads connection and checks definitions from the USERHOME directory.
    Structure (by default):
      USERHOME/
        connections.yaml                 # list of connections
        checks/                          # reserved for future per-table YAMLs
    """

    def __init__(self, userhome: Optional[str] = None):
        cfg = Config.from_env()
        self.userhome = Path(userhome or cfg.USERHOME)

    def _read_yaml(self, file_path: Path) -> Any:
        if not file_path.exists():
            return None
        with file_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _write_yaml(self, file_path: Path, data: Any) -> None:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, sort_keys=False)

    def load_connections(self) -> Dict[str, ConnectionConfig]:
        path = self.userhome / "connections.yaml"
        data = self._read_yaml(path)
        if not data:
            return {}
        conns: Dict[str, ConnectionConfig] = {}
        if isinstance(data, dict) and "connections" in data:
            items = data.get("connections") or []
        elif isinstance(data, list):
            items = data
        else:
            items = []
        for item in items:
            try:
                cfg = ConnectionConfig(**item)
                conns[cfg.name] = cfg
            except Exception:
                # skip invalid entries silently for now
                continue
        return conns

    def save_connections(self, conns: Dict[str, ConnectionConfig]) -> None:
        path = self.userhome / "connections.yaml"
        items = [c.model_dump(exclude_none=True) for c in conns.values()]
        data = {"connections": items}
        self._write_yaml(path, data)

    def load_schedules(self) -> List[Dict[str, Any]]:
        path = self.userhome / "schedules.yaml"
        data = self._read_yaml(path) or {}
        if isinstance(data, dict) and "schedules" in data:
            return data.get("schedules") or []
        if isinstance(data, list):
            return data
        return []

    def save_schedules(self, schedules: List[Dict[str, Any]]) -> None:
        path = self.userhome / "schedules.yaml"
        self._write_yaml(path, {"schedules": schedules})

    # --- Checks definitions stored in USERHOME/checks/*.yaml ---
    def checks_dir(self) -> Path:
        p = self.userhome / "checks"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def list_check_files(self) -> List[str]:
        return [f.name for f in self.checks_dir().glob("*.yaml")]

    def load_check(self, name: str) -> Any:
        path = self.checks_dir() / name
        if not path.name.endswith(".yaml"):
            path = path.with_suffix(".yaml")
        return self._read_yaml(path) or {}

    def save_check(self, name: str, data: Any) -> None:
        path = self.checks_dir() / name
        if not path.name.endswith(".yaml"):
            path = path.with_suffix(".yaml")
        # If data is a raw YAML string, write as-is
        if isinstance(data, str):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding="utf-8")
        else:
            self._write_yaml(path, data)

    def delete_check(self, name: str) -> None:
        path = self.checks_dir() / name
        if not path.name.endswith(".yaml"):
            path = path.with_suffix(".yaml")
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    # --- Catalogs (sensors/rules) in USERHOME/catalogs/*.yaml ---
    def catalogs_dir(self) -> Path:
        p = self.userhome / "catalogs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def load_sensor_catalog(self) -> List[Dict[str, Any]]:
        """Load sensors catalog from USERHOME/catalogs/sensors.yaml or return built-in defaults."""
        path = self.catalogs_dir() / "sensors.yaml"
        data = self._read_yaml(path)
        if isinstance(data, dict) and "items" in data:
            items = data.get("items") or []
        elif isinstance(data, list):
            items = data
        else:
            items = []
        if items:
            return items  # user-provided catalog
        # Built-in defaults
        return [
            {"name": "availability.table_exists", "level": "table", "params": []},
            {"name": "volume.row_count", "level": "table", "params": ["partition_column", "since_days"]},
            {"name": "uniqueness.duplicates_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "consistency.accepted_values_in_set", "level": "column", "params": ["column", "accepted_values", "partition_column", "since_days"]},
            {"name": "validity.regex_invalid_percent", "level": "column", "params": ["column", "regex_pattern", "partition_column", "since_days"]},
            {"name": "nullness.null_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "bounds.value_in_range", "level": "column", "params": ["column", "min_value", "max_value", "partition_column", "since_days"]},
            {"name": "freshness.max_age_hours", "level": "table", "params": ["freshness_timestamp_column", "max_age_hours"]},
            {"name": "schema.column_exists", "level": "column", "params": ["column"]},
            {"name": "completeness.non_nulls_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "statistics.distinct_count", "level": "column", "params": ["column", "partition_column", "since_days"]},
            # New categories
            {"name": "whitespace.whitespace_only_percent", "level": "column", "params": ["column"]},
            {"name": "whitespace.blank_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "whitespace.leading_or_trailing_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "datetime.invalid_format_percent", "level": "column", "params": ["column", "regex_pattern", "partition_column", "since_days"]},
            {"name": "conversions.numeric_cast_invalid_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "pii.email_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "pii.credit_card_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "pii.ssn_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "anomaly.zscore_outliers_percent", "level": "column", "params": ["column", "partition_column", "since_days"]},
            {"name": "datatype.mismatch_percent", "level": "column", "params": ["column"]},
        ]

    def load_rule_catalog(self) -> List[Dict[str, Any]]:
        """Load rules catalog from USERHOME/catalogs/rules.yaml or return built-in defaults.

        Rules drive severity based on sensor metrics. Example YAML:
        
        rules:
          - sensor: uniqueness.duplicates_percent
            metric: duplicates_percent
            warning_gt: 0.0
            error_ge: 1.0
            fatal_ge: 5.0
        """
        path = self.catalogs_dir() / "rules.yaml"
        data = self._read_yaml(path)
        items: List[Dict[str, Any]] = []
        if isinstance(data, dict) and "rules" in data:
            items = data.get("rules") or []
        elif isinstance(data, list):
            items = data
        if items:
            return items
        # Built-in minimal defaults
        return [
            {"sensor": "uniqueness.duplicates_percent", "metric": "duplicates_percent", "warning_gt": 0.0, "error_ge": 1.0},
            {"sensor": "consistency.accepted_values_in_set", "metric": "invalid_percent", "warning_gt": 0.0, "error_ge": 1.0},
            {"sensor": "validity.regex_invalid_percent", "metric": "invalid_percent", "warning_gt": 0.0, "error_ge": 1.0},
            {"sensor": "nullness.null_percent", "metric": "null_percent", "warning_gt": 0.0, "error_ge": 1.0},
            {"sensor": "bounds.value_in_range", "metric": "out_of_range_percent", "warning_gt": 0.0, "error_ge": 1.0},
            {"sensor": "volume.row_count", "metric": "row_count", "warning_lt": 1, "error_lt": 1},
            # availability.table_exists and schema.column_exists are boolean; rules not required by default
        ]

    def load_dashboards(self) -> List[Dict[str, Any]]:
        """Load dashboard configurations from USERHOME/settings/dashboards.yaml."""
        path = self.userhome / "settings" / "dashboards.yaml"
        data = self._read_yaml(path)
        if isinstance(data, dict) and "dashboards" in data:
            return data.get("dashboards") or []
        if isinstance(data, list):
            return data
        return []

    def load_dictionaries(self) -> List[Dict[str, Any]]:
        """Load reference dictionaries from USERHOME/settings/dictionaries.yaml."""
        path = self.userhome / "settings" / "dictionaries.yaml"
        data = self._read_yaml(path)
        if isinstance(data, dict) and "dictionaries" in data:
            return data.get("dictionaries") or []
        if isinstance(data, list):
            return data
        return []

    def save_dictionary(self, name: str, data: Any) -> None:
        path = self.userhome / "settings" / "dictionaries.yaml"
        existing = self.load_dictionaries()
        updated = [d for d in existing if d.get("name") != name]
        updated.append({"name": name, **data})
        self._write_yaml(path, {"dictionaries": updated})

    def delete_dictionary(self, name: str) -> None:
        path = self.userhome / "settings" / "dictionaries.yaml"
        existing = self.load_dictionaries()
        updated = [d for d in existing if d.get("name") != name]
        self._write_yaml(path, {"dictionaries": updated})

    def load_credentials(self) -> List[Dict[str, Any]]:
        """Load shared credentials from USERHOME/settings/.credentials.yaml (names only, no values)."""
        path = self.userhome / "settings" / ".credentials.yaml"
        data = self._read_yaml(path)
        if isinstance(data, dict) and "credentials" in data:
            return [{"name": c.get("name"), "type": c.get("type")} for c in data.get("credentials") or []]
        return []

    def save_credential(self, name: str, data: Any) -> None:
        path = self.userhome / "settings" / ".credentials.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        existing_raw = self._read_yaml(path) or {"credentials": []}
        items = existing_raw.get("credentials", [])
        items = [c for c in items if c.get("name") != name]
        items.append({"name": name, **data})
        self._write_yaml(path, {"credentials": items})

    def delete_credential(self, name: str) -> None:
        path = self.userhome / "settings" / ".credentials.yaml"
        existing_raw = self._read_yaml(path) or {"credentials": []}
        items = [c for c in existing_raw.get("credentials", []) if c.get("name") != name]
        self._write_yaml(path, {"credentials": items})

    # ── Single sensor CRUD ─────────────────────────────────────────────────────

    def load_sensor(self, name: str) -> Optional[Dict[str, Any]]:
        """Return a single sensor definition by name from the catalog or checks dir."""
        catalog = self.load_sensor_catalog()
        for s in catalog:
            if s.get("name") == name:
                return s
        # Also look in USERHOME/sensors/<name>.yaml
        path = self.userhome / "sensors" / (name.replace(".", "/") + ".yaml")
        return self._read_yaml(path)

    def save_sensor(self, name: str, data: Dict[str, Any]) -> None:
        """Persist a sensor definition to USERHOME/sensors/<name>.yaml."""
        path = self.userhome / "sensors" / (name.replace(".", "/") + ".yaml")
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"name": name, **data}
        self._write_yaml(path, payload)

    def delete_sensor(self, name: str) -> None:
        path = self.userhome / "sensors" / (name.replace(".", "/") + ".yaml")
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    # ── Single rule CRUD ───────────────────────────────────────────────────────

    def load_rule(self, name: str) -> Optional[Dict[str, Any]]:
        catalog = self.load_rule_catalog()
        for r in catalog:
            if r.get("sensor") == name or r.get("name") == name:
                return r
        path = self.userhome / "rules" / (name.replace(".", "/") + ".yaml")
        return self._read_yaml(path)

    def save_rule(self, name: str, data: Dict[str, Any]) -> None:
        path = self.userhome / "rules" / (name.replace(".", "/") + ".yaml")
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"name": name, **data}
        self._write_yaml(path, payload)

    def delete_rule(self, name: str) -> None:
        path = self.userhome / "rules" / (name.replace(".", "/") + ".yaml")
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    # ── Quality policies CRUD ──────────────────────────────────────────────────

    def _policies_path(self, policy_type: str) -> Path:
        return self.userhome / "policies" / f"{policy_type}_policies.yaml"

    def load_policies(self, policy_type: str) -> List[Dict[str, Any]]:
        data = self._read_yaml(self._policies_path(policy_type))
        if isinstance(data, dict) and "policies" in data:
            return data.get("policies") or []
        if isinstance(data, list):
            return data
        return []

    def save_policy(self, policy_type: str, name: str, data: Dict[str, Any]) -> None:
        existing = self.load_policies(policy_type)
        updated = [p for p in existing if p.get("name") != name]
        updated.append({"name": name, **data})
        self._write_yaml(self._policies_path(policy_type), {"policies": updated})

    def delete_policy(self, policy_type: str, name: str) -> None:
        existing = self.load_policies(policy_type)
        updated = [p for p in existing if p.get("name") != name]
        self._write_yaml(self._policies_path(policy_type), {"policies": updated})

    # ── Notification policies CRUD ─────────────────────────────────────────────

    def _notifications_path(self) -> Path:
        return self.userhome / "settings" / "notifications.yaml"

    def load_notifications(self) -> Dict[str, Any]:
        data = self._read_yaml(self._notifications_path())
        return data if isinstance(data, dict) else {}

    def save_notifications(self, data: Dict[str, Any]) -> None:
        self._notifications_path().parent.mkdir(parents=True, exist_ok=True)
        self._write_yaml(self._notifications_path(), data)

    # ── Table specs CRUD (USERHOME/sources/<connection>/<schema>/<table>.yaml) ─

    def _table_spec_path(self, connection: str, schema: str, table: str) -> Path:
        return self.userhome / "sources" / connection / schema / f"{table}.yaml"

    def list_tables_for_schema(self, connection: str, schema: str) -> List[str]:
        """Return table names configured under USERHOME/sources/<connection>/<schema>/."""
        base = self.userhome / "sources" / connection / schema
        if not base.exists():
            return []
        return [p.stem for p in base.glob("*.yaml")]

    def load_table_spec(self, connection: str, schema: str, table: str) -> Optional[Dict[str, Any]]:
        """Load table YAML spec from userhome."""
        return self._read_yaml(self._table_spec_path(connection, schema, table))

    def save_table_spec(self, connection: str, schema: str, table: str, data: Dict[str, Any]) -> None:
        """Persist table spec to userhome."""
        path = self._table_spec_path(connection, schema, table)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._write_yaml(path, data)

    def delete_table_spec(self, connection: str, schema: str, table: str) -> None:
        path = self._table_spec_path(connection, schema, table)
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    # ── Column specs CRUD (nested inside table spec under "columns" key) ───────

    def load_column_spec(self, connection: str, schema: str, table: str,
                          column: str) -> Optional[Dict[str, Any]]:
        """Load column spec from the parent table spec file."""
        table_spec = self.load_table_spec(connection, schema, table) or {}
        columns = table_spec.get("columns", {})
        return columns.get(column)

    def save_column_spec(self, connection: str, schema: str, table: str,
                          column: str, data: Dict[str, Any]) -> None:
        """Persist column spec inside the parent table spec file."""
        table_spec = self.load_table_spec(connection, schema, table) or {}
        columns = table_spec.setdefault("columns", {})
        columns[column] = data
        self.save_table_spec(connection, schema, table, table_spec)

    def delete_column_spec(self, connection: str, schema: str, table: str, column: str) -> None:
        table_spec = self.load_table_spec(connection, schema, table) or {}
        columns = table_spec.get("columns", {})
        columns.pop(column, None)
        self.save_table_spec(connection, schema, table, table_spec)

    # ── Defaults (USERHOME/settings/defaults.yaml) ─────────────────────────────

    def _defaults_path(self) -> Path:
        return self.userhome / "settings" / "defaults.yaml"

    def load_defaults(self) -> Dict[str, Any]:
        data = self._read_yaml(self._defaults_path())
        return data if isinstance(data, dict) else {}

    def save_defaults(self, data: Dict[str, Any]) -> None:
        self._defaults_path().parent.mkdir(parents=True, exist_ok=True)
        self._write_yaml(self._defaults_path(), data)

    # ── Table listing helpers ───────────────────────────────────────────────────

    def list_tables_for_connection(self, connection: str) -> List[Dict[str, Any]]:
        """
        Return a list of {schema, table} dicts for all tables registered under
        a connection in the USERHOME sources directory.

        Scans  USERHOME/sources/<connection>/**/*.yaml  looking for table spec
        files (those that contain a ``table_name`` or ``spec_type: table`` key).
        Falls back to an empty list if the directory does not exist.
        """
        conn_dir = self.userhome / "sources" / connection
        if not conn_dir.exists():
            return []

        tables = []
        for yaml_path in sorted(conn_dir.rglob("*.yaml")):
            try:
                spec = self._read_yaml(yaml_path)
                if not isinstance(spec, dict):
                    continue
                # Recognise as a table spec if it has table_name or spec_type == "table"
                table_name = spec.get("table_name") or spec.get("name")
                if spec.get("spec_type") == "table" and not table_name:
                    table_name = yaml_path.stem
                if not table_name:
                    continue
                schema = spec.get("schema_name") or spec.get("schema")
                tables.append({"schema": schema, "table": table_name, "path": str(yaml_path)})
            except Exception:
                continue
        return tables

    def list_schemas_for_connection(self, connection: str) -> List[str]:
        """Return distinct schema names from registered tables for a connection."""
        tables = self.list_tables_for_connection(connection)
        return sorted({t["schema"] for t in tables if t.get("schema")})

