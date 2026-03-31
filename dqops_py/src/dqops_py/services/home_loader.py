"""
Home Directory Loader - Loads built-in sensors, rules, and SQL templates.

The home/ directory contains:
- sensors/    - SQL Jinja2 templates for each database dialect
- rules/      - Python rule evaluation scripts
- checks/     - Check definition YAML files
- lib/        - Python library for anomaly detection, etc.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Dict, Any, Optional, List

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    yaml = None  # type: ignore
    _YAML_AVAILABLE = False

from ..config import Config


class HomeLoader:
    """
    Loads built-in sensors, rules, and SQL templates from DQO_HOME.

    Structure:
        DQO_HOME/
            sensors/
                column/
                    nulls/
                        null_percent/
                            postgresql.sql.jinja2
                            bigquery.sql.jinja2
                            ...
                table/
                    ...
            rules/
                averages/
                    percent_moving_average.py
                    ...
                change/
                    ...
            checks/
                column/
                    ...
                table/
                    ...
            lib/
                evaluate_rules.py
                streaming.py
                anomalies/
                    ...
    """

    def __init__(self, dqo_home: Optional[str] = None):
        cfg = Config.from_env()
        self.dqo_home = Path(dqo_home or cfg.DQO_HOME)
        self._template_cache: Dict[str, str] = {}
        self._rule_cache: Dict[str, Any] = {}

    @property
    def sensors_dir(self) -> Path:
        return self.dqo_home / "sensors"

    @property
    def rules_dir(self) -> Path:
        return self.dqo_home / "rules"

    @property
    def checks_dir(self) -> Path:
        return self.dqo_home / "checks"

    @property
    def lib_dir(self) -> Path:
        return self.dqo_home / "lib"

    def is_available(self) -> bool:
        """Check if DQO_HOME is available and valid."""
        return self.sensors_dir.exists() and self.rules_dir.exists()

    def list_sensor_categories(self, level: str = "column") -> List[str]:
        """List sensor categories (e.g., nulls, numeric, patterns)."""
        base = self.sensors_dir / level
        if not base.exists():
            return []
        return [d.name for d in base.iterdir() if d.is_dir()]

    def list_sensors(self, level: str = "column", category: str = "nulls") -> List[str]:
        """List sensors in a category (e.g., null_percent, null_count)."""
        base = self.sensors_dir / level / category
        if not base.exists():
            return []
        return [d.name for d in base.iterdir() if d.is_dir()]

    def get_sensor_template(
        self,
        level: str,
        category: str,
        sensor: str,
        dialect: str,
        sample: bool = False
    ) -> Optional[str]:
        """
        Load a sensor SQL Jinja2 template for a specific dialect.

        Args:
            level: 'column' or 'table'
            category: e.g., 'nulls', 'numeric', 'patterns'
            sensor: e.g., 'null_percent', 'row_count'
            dialect: e.g., 'postgresql', 'bigquery', 'snowflake'
            sample: If True, return the sample SQL template

        Returns:
            SQL Jinja2 template string or None if not found
        """
        cache_key = f"{level}/{category}/{sensor}/{dialect}{'_sample' if sample else ''}"
        if cache_key in self._template_cache:
            return self._template_cache[cache_key]

        suffix = ".sample.sql.jinja2" if sample else ".sql.jinja2"
        template_path = self.sensors_dir / level / category / sensor / f"{dialect}{suffix}"

        if not template_path.exists():
            return None

        template = template_path.read_text(encoding="utf-8")
        self._template_cache[cache_key] = template
        return template

    def get_sensor_definition(
        self,
        level: str,
        category: str,
        sensor: str
    ) -> Optional[Dict[str, Any]]:
        """Load sensor definition YAML."""
        if not _YAML_AVAILABLE:
            return None

        def_path = self.sensors_dir / level / category / sensor / "sensordefinition.dqosensor.yaml"
        if not def_path.exists():
            return None

        with def_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def list_dialects_for_sensor(
        self,
        level: str,
        category: str,
        sensor: str
    ) -> List[str]:
        """List available dialects for a sensor."""
        sensor_dir = self.sensors_dir / level / category / sensor
        if not sensor_dir.exists():
            return []

        dialects = []
        for f in sensor_dir.glob("*.sql.jinja2"):
            if ".sample." in f.name:
                continue
            dialect = f.name.replace(".sql.jinja2", "")
            dialects.append(dialect)
        return sorted(dialects)

    def get_dialect_macros(self, dialect: str) -> Optional[str]:
        """Load dialect macro file (e.g., postgresql.sql.jinja2 from dialects/)."""
        macro_path = self.sensors_dir / "dialects" / f"{dialect}.sql.jinja2"
        if not macro_path.exists():
            return None
        return macro_path.read_text(encoding="utf-8")

    def list_rule_categories(self) -> List[str]:
        """List rule categories (e.g., averages, change, comparison)."""
        if not self.rules_dir.exists():
            return []
        return [d.name for d in self.rules_dir.iterdir() if d.is_dir() and d.name != "__pycache__"]

    def list_rules(self, category: str) -> List[str]:
        """List rules in a category."""
        rule_dir = self.rules_dir / category
        if not rule_dir.exists():
            return []
        return [f.stem for f in rule_dir.glob("*.py") if f.stem != "__init__"]

    def get_rule_definition(self, category: str, rule: str) -> Optional[Dict[str, Any]]:
        """Load rule definition YAML."""
        if not _YAML_AVAILABLE:
            return None

        def_path = self.rules_dir / category / f"{rule}.dqorule.yaml"
        if not def_path.exists():
            return None

        with def_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def load_rule_module(self, category: str, rule: str) -> Optional[Any]:
        """
        Load a Python rule module for execution.

        Args:
            category: e.g., 'averages', 'change'
            rule: e.g., 'percent_moving_average'

        Returns:
            Loaded Python module or None
        """
        cache_key = f"{category}/{rule}"
        if cache_key in self._rule_cache:
            return self._rule_cache[cache_key]

        rule_path = self.rules_dir / category / f"{rule}.py"
        if not rule_path.exists():
            return None

        try:
            spec = importlib.util.spec_from_file_location(
                f"dqops_rules.{category}.{rule}",
                rule_path
            )
            if spec is None or spec.loader is None:
                return None

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self._rule_cache[cache_key] = module
            return module
        except Exception:
            return None

    def execute_rule(
        self,
        category: str,
        rule: str,
        actual_value: float,
        parameters: Dict[str, Any],
        previous_readouts: Optional[List[Dict[str, Any]]] = None,
        time_window: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Execute a rule and return the result.

        Args:
            category: Rule category
            rule: Rule name
            actual_value: Current sensor value
            parameters: Rule parameters
            previous_readouts: Historical data points
            time_window: Time window settings

        Returns:
            Rule result with passed, expected_value, lower_bound, upper_bound
        """
        module = self.load_rule_module(category, rule)
        if module is None:
            return None

        if not hasattr(module, "evaluate_rule"):
            return None

        try:
            # Create rule execution context
            class RuleParams:
                def __init__(self, params: Dict[str, Any]):
                    for k, v in params.items():
                        setattr(self, k, v)

            class RunParams:
                def __init__(
                    self,
                    val: float,
                    params: Dict[str, Any],
                    prev: List,
                    tw: Dict
                ):
                    self.actual_value = val
                    self.parameters = RuleParams(params)
                    self.previous_readouts = prev or []
                    self.time_window = tw

            run_params = RunParams(
                actual_value,
                parameters,
                previous_readouts or [],
                time_window or {}
            )

            result = module.evaluate_rule(run_params)

            if hasattr(result, "__dict__"):
                return {
                    "passed": getattr(result, "passed", True),
                    "expected_value": getattr(result, "expected_value", None),
                    "lower_bound": getattr(result, "lower_bound", None),
                    "upper_bound": getattr(result, "upper_bound", None),
                }
            return {"passed": bool(result)}
        except Exception:
            return None

    def get_all_sensors_flat(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all sensors as a flat dictionary.

        Returns:
            Dict mapping sensor path (e.g., 'column.nulls.null_percent') to info
        """
        sensors = {}

        for level in ["column", "table"]:
            for category in self.list_sensor_categories(level):
                for sensor in self.list_sensors(level, category):
                    key = f"{level}.{category}.{sensor}"
                    sensors[key] = {
                        "level": level,
                        "category": category,
                        "sensor": sensor,
                        "dialects": self.list_dialects_for_sensor(level, category, sensor),
                    }

        return sensors

    def get_all_rules_flat(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all rules as a flat dictionary.

        Returns:
            Dict mapping rule path (e.g., 'averages.percent_moving_average') to info
        """
        rules = {}

        for category in self.list_rule_categories():
            for rule in self.list_rules(category):
                key = f"{category}.{rule}"
                rules[key] = {
                    "category": category,
                    "rule": rule,
                    "definition": self.get_rule_definition(category, rule),
                }

        return rules


# Singleton instance
_home_loader: Optional[HomeLoader] = None


def get_home_loader() -> HomeLoader:
    """Get or create the global HomeLoader instance."""
    global _home_loader
    if _home_loader is None:
        _home_loader = HomeLoader()
    return _home_loader

