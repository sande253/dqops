from __future__ import annotations

import importlib.util
import logging
import os
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional, List

from .definitions_loader import DefinitionsLoader

logger = logging.getLogger(__name__)


class RuleExecutionResult:
    """Mirrors Java RuleExecutionResult — holds the outcome of a single rule run."""

    def __init__(self, passed: bool, severity: str, actual_value: float,
                 expected_value: Optional[float] = None, message: str = ""):
        self.passed = passed
        self.severity = severity
        self.actual_value = actual_value
        self.expected_value = expected_value
        self.message = message

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "severity": self.severity,
            "actual_value": self.actual_value,
            "expected_value": self.expected_value,
            "message": self.message,
        }


class HistoricDataPoint:
    """Mirrors Java HistoricDataPoint — a timestamped sensor reading for anomaly rules."""

    def __init__(self, timestamp: str, actual_value: float):
        self.timestamp = timestamp
        self.actual_value = actual_value


class RulesEngine:
    """Evaluates rule thresholds for sensor results to derive severity.

    Rules are loaded from USERHOME/catalogs/rules.yaml if present, or default rules otherwise.
    Each rule item should contain:
      - sensor: sensor identifier (e.g., uniqueness.duplicates_percent)
      - metric: metric key in SingleCheckResult.metrics to evaluate
      - optional thresholds: fatal_ge, fatal_gt, fatal_le, fatal_lt, error_ge, error_gt, error_le, error_lt,
        warning_ge, warning_gt, warning_le, warning_lt
    The first matched threshold by priority fatal > error > warning decides the severity.
    """

    def __init__(self):
        loader = DefinitionsLoader()
        self.rules = loader.load_rule_catalog()
        # Map sensor -> rule dict
        self._by_sensor: Dict[str, Dict[str, Any]] = {}
        for r in self.rules:
            s = r.get("sensor")
            if s:
                self._by_sensor[s] = r

    @staticmethod
    def _cmp(val: float, op: str, thr: float) -> bool:
        if op == "ge":
            return val >= thr
        if op == "gt":
            return val > thr
        if op == "le":
            return val <= thr
        if op == "lt":
            return val < thr
        return False

    def evaluate(self, sensor: str, metrics: Dict[str, Any], current_severity: str) -> str:
        """Evaluate threshold rules for a sensor reading. Returns new severity."""
        rule = self._by_sensor.get(sensor)
        if not rule:
            return current_severity
        metric_key = rule.get("metric")
        if not metric_key or metric_key not in metrics or metrics[metric_key] is None:
            return current_severity
        try:
            val = float(metrics[metric_key])
        except Exception:
            return current_severity

        # Priority: fatal > error > warning. Each may have one or more comparisons.
        for sev in ("fatal", "error", "warning"):
            for op in ("ge", "gt", "le", "lt"):
                key = f"{sev}_{op}"
                if key in rule and rule[key] is not None:
                    thr = float(rule[key])
                    if self._cmp(val, op, thr):
                        return sev
        return current_severity

    def run_python_rule(
        self,
        rule_script: str,
        actual_value: float,
        expected_value: Optional[float] = None,
        parameters: Optional[Dict[str, Any]] = None,
        historic_data: Optional[List[HistoricDataPoint]] = None,
    ) -> RuleExecutionResult:
        """
        Execute a Python rule script dynamically.

        Mirrors Java PythonRuleRunner — the script must define an
        ``evaluate_rule(rule_input)`` function that returns a dict with at
        minimum ``{"passed": bool}``.

        Parameters
        ----------
        rule_script : str
            Python source code for the rule (defines ``evaluate_rule``).
        actual_value : float
            The sensor reading to evaluate.
        expected_value : float, optional
            Optional expected / threshold value.
        parameters : dict, optional
            Additional rule parameters passed to the script.
        historic_data : list of HistoricDataPoint, optional
            Recent historic readings for anomaly-detection rules.

        Returns
        -------
        RuleExecutionResult
        """
        params = parameters or {}
        historic = [{"timestamp": h.timestamp, "actual_value": h.actual_value}
                    for h in (historic_data or [])]

        rule_input = {
            "actual_value": actual_value,
            "expected_value": expected_value,
            "parameters": params,
            "historic_data": historic,
        }

        # Write script to a temp file and import it
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8"
            ) as tmp:
                tmp.write(rule_script)
                tmp_path = tmp.name

            spec = importlib.util.spec_from_file_location("_dqops_rule", tmp_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            evaluate_fn = getattr(module, "evaluate_rule", None)
            if evaluate_fn is None:
                raise ValueError("Rule script must define evaluate_rule(rule_input)")

            result_dict = evaluate_fn(rule_input)

            passed = bool(result_dict.get("passed", True))
            severity = result_dict.get("severity", "valid" if passed else "error")
            exp = result_dict.get("expected_value", expected_value)
            msg = result_dict.get("message", "")
            return RuleExecutionResult(
                passed=passed,
                severity=severity,
                actual_value=actual_value,
                expected_value=exp,
                message=str(msg),
            )

        except Exception as exc:
            logger.error("Python rule execution failed: %s", exc)
            return RuleExecutionResult(
                passed=False,
                severity="execution_error",
                actual_value=actual_value,
                message=str(exc),
            )
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    def run_python_rule_from_file(
        self,
        rule_path: str,
        actual_value: float,
        expected_value: Optional[float] = None,
        parameters: Optional[Dict[str, Any]] = None,
        historic_data: Optional[List[HistoricDataPoint]] = None,
    ) -> RuleExecutionResult:
        """
        Execute a Python rule from a .py file path.
        Mirrors Java PythonRuleRunner loading from the userhome rules directory.
        """
        path = Path(rule_path)
        if not path.exists():
            return RuleExecutionResult(
                passed=False,
                severity="execution_error",
                actual_value=actual_value,
                message=f"Rule file not found: {rule_path}",
            )
        script = path.read_text(encoding="utf-8")
        return self.run_python_rule(
            rule_script=script,
            actual_value=actual_value,
            expected_value=expected_value,
            parameters=parameters,
            historic_data=historic_data,
        )

    def evaluate_with_historic_data(
        self,
        sensor: str,
        actual_value: float,
        historic_data: List[HistoricDataPoint],
        parameters: Optional[Dict[str, Any]] = None,
    ) -> RuleExecutionResult:
        """
        Evaluate an anomaly-detection rule using historic readings.

        Mirrors Java RuleEvaluationService — performs statistical anomaly
        detection (z-score / percentile) on the historic window.

        Parameters
        ----------
        sensor : str
        actual_value : float
        historic_data : list of HistoricDataPoint
        parameters : dict, optional
            May include ``warning_pct``, ``error_pct``, ``fatal_pct`` (1-100).

        Returns
        -------
        RuleExecutionResult
        """
        params = parameters or {}
        values = [h.actual_value for h in historic_data if h.actual_value is not None]

        if not values:
            return RuleExecutionResult(passed=True, severity="valid",
                                       actual_value=actual_value)

        import statistics
        mean = statistics.mean(values)
        try:
            stddev = statistics.stdev(values) if len(values) > 1 else 0.0
        except Exception:
            stddev = 0.0

        z_score = abs(actual_value - mean) / stddev if stddev > 0 else 0.0

        # Configurable thresholds (default: warning=3σ, error=4σ, fatal=5σ)
        warning_z = float(params.get("warning_z", 3.0))
        error_z = float(params.get("error_z", 4.0))
        fatal_z = float(params.get("fatal_z", 5.0))

        if z_score >= fatal_z:
            severity = "fatal"
        elif z_score >= error_z:
            severity = "error"
        elif z_score >= warning_z:
            severity = "warning"
        else:
            severity = "valid"

        return RuleExecutionResult(
            passed=(severity == "valid"),
            severity=severity,
            actual_value=actual_value,
            expected_value=mean,
            message=f"z-score={z_score:.2f}, mean={mean:.4f}, stddev={stddev:.4f}",
        )

    def get_rule_definition(self, rule_name: str) -> Optional[Dict[str, Any]]:
        """
        Look up a rule definition by sensor name.
        Mirrors Java RuleDefinitionFindService.
        """
        return self._by_sensor.get(rule_name)

    def list_rules(self) -> List[Dict[str, Any]]:
        """Return all loaded rule definitions."""
        return list(self.rules)

