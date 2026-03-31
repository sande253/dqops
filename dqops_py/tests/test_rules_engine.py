import importlib


def test_rules_engine_escalates_severity_for_thresholds():
    rr = importlib.import_module("dqops_py.services.rules_engine")
    RulesEngine = getattr(rr, "RulesEngine")
    re = RulesEngine()
    # duplicates_percent default rules: warning_gt:0.0, error_ge:1.0
    sev = re.evaluate("uniqueness.duplicates_percent", {"duplicates_percent": 2.0}, current_severity="valid")
    assert sev in ("warning", "error")  # depending on rule precedence, should not be valid
    assert sev != "valid"

