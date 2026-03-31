from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Any, Optional, Literal, cast

from ..models.core import (
    RunChecksParameters,
    CheckSearchFilters,
    CheckResultSummary,
    SingleCheckResult,
)
from .definitions_loader import DefinitionsLoader
from ..connectors.base import parse_schema_table
from ..config import Config
from .notifications import notify_slack_if_configured
from ..db import get_session
from sqlmodel import select, col
from ..models.persist import ResultRun, CheckResultRow, Incident
from .rules_engine import RulesEngine

# Severity type alias
_SeverityLiteral = Literal["valid", "warning", "error", "fatal", "execution_error"]


def _sev(s: str) -> _SeverityLiteral:
    """Cast a severity string to the Literal type — all callers already use valid values."""
    return cast(_SeverityLiteral, s)


DEFAULT_CHECKS = [
    "availability.table_exists",
    "volume.row_count",
]


class CheckExecutionSummary:
    """
    Mirrors Java CheckExecutionSummary — aggregates per-table check run outcomes.

    Tracks counts of executed, passed, failed checks and the highest severity
    across all checks in one execution run.
    """

    def __init__(self):
        self.total_checks: int = 0
        self.passed: int = 0
        self.warnings: int = 0
        self.errors: int = 0
        self.fatals: int = 0
        self.execution_errors: int = 0
        self.highest_severity: str = "valid"
        self.table_summaries: Dict[str, Any] = {}
        self.started_at: datetime = datetime.now(timezone.utc)
        self.finished_at: Optional[datetime] = None

    _SEVERITY_ORDER = {"valid": 0, "warning": 1, "error": 2, "fatal": 3, "execution_error": 4}

    def add_result(self, table: str, check_name: str, severity: str, passed: bool) -> None:
        """Record one check result into the summary."""
        self.total_checks += 1
        if passed or severity == "valid":
            self.passed += 1
        elif severity == "warning":
            self.warnings += 1
        elif severity == "error":
            self.errors += 1
        elif severity == "fatal":
            self.fatals += 1
        else:
            self.execution_errors += 1

        if self._SEVERITY_ORDER.get(severity, 0) > self._SEVERITY_ORDER.get(self.highest_severity, 0):
            self.highest_severity = severity

        tbl = self.table_summaries.setdefault(table, {
            "total": 0, "passed": 0, "failed": 0, "highest_severity": "valid"
        })
        tbl["total"] += 1
        if passed or severity == "valid":
            tbl["passed"] += 1
        else:
            tbl["failed"] += 1
        if self._SEVERITY_ORDER.get(severity, 0) > self._SEVERITY_ORDER.get(tbl["highest_severity"], 0):
            tbl["highest_severity"] = severity

    def finish(self) -> None:
        self.finished_at = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        duration = None
        if self.finished_at:
            duration = (self.finished_at - self.started_at).total_seconds()
        return {
            "total_checks": self.total_checks,
            "passed": self.passed,
            "warnings": self.warnings,
            "errors": self.errors,
            "fatals": self.fatals,
            "execution_errors": self.execution_errors,
            "highest_severity": self.highest_severity,
            "duration_seconds": duration,
            "table_summaries": self.table_summaries,
        }


def _build_summary(results: Dict[str, Any], table: str) -> CheckExecutionSummary:
    """
    Build a CheckExecutionSummary from a run_checks_with_filters result dict.

    Mirrors Java CheckExecutionSummary / CheckExecutionSummaryFactory.

    Parameters
    ----------
    results : dict  Output from run_checks_with_filters().
    table : str     Table identifier for grouping.

    Returns
    -------
    CheckExecutionSummary
    """
    summary = CheckExecutionSummary()
    checks = results.get("checks", [])
    for chk in checks:
        name = chk.get("check_name", "unknown")
        severity = chk.get("severity", "valid")
        passed = bool(chk.get("passed", severity == "valid"))
        summary.add_result(table, name, severity, passed)
    summary.finish()
    return summary


def run_checks_with_filters(payload: Dict[str, Any]) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    params = _parse_params(payload)
    filters = params.check_search_filters

    # Resolve table identifiers
    schema, table = _resolve_schema_table(filters)
    if not filters.connection or not table:
        # Missing essential information
        return _failed_job(now, "Missing required filters: connection and table")

    # Load connection definitions
    loader = DefinitionsLoader()
    conns = loader.load_connections()
    conn_cfg = conns.get(filters.connection)
    if not conn_cfg:
        return _failed_job(now, f"Connection '{filters.connection}' not found in connections.yaml")

    # Build connector
    try:
        connector = _make_connector(conn_cfg)
    except Exception as ex:
        return _failed_job(now, f"Failed to create connector: {ex}")

    # Decide which checks to run
    checks = params.checks or list(DEFAULT_CHECKS)
    if filters.column:
        checks.append("uniqueness.duplicates_percent")
        checks.append("nullness.null_percent")
        # Additional sensors toward catalog parity
        checks.append("completeness.non_nulls_percent")
        checks.append("statistics.distinct_count")
    if filters.accepted_values:
        checks.append("consistency.accepted_values_in_set")
    if filters.regex_pattern:
        checks.append("validity.regex_invalid_percent")
    if filters.column and (filters.min_value is not None or filters.max_value is not None):
        checks.append("bounds.value_in_range")
    if filters.freshness_timestamp_column and filters.max_age_hours is not None:
        checks.append("freshness.max_age_hours")
    if filters.column:
        checks.append("schema.column_exists")

    summary = CheckResultSummary()
    rules_engine = RulesEngine()
    for chk in checks:
        try:
            res = _run_one_check(chk, connector, schema, table, filters)
            # Apply rule-based severity adjustments if a rule exists for this sensor
            try:
                new_sev = rules_engine.evaluate(chk, res.metrics, res.severity)
                if new_sev != res.severity:
                    res.severity = new_sev  # type: ignore[assignment]
                    res.passed = new_sev == "valid"
            except Exception:
                # Never fail execution on rules evaluation
                pass
            summary.add(res)
        except Exception as ex:
            summary.add(
                SingleCheckResult(
                    check_name=chk,
                    severity="execution_error",
                    passed=False,
                    metrics={},
                    message=str(ex),
                )
            )

    # Persist results and incidents
    run_id: Optional[int] = None
    try:
        with get_session() as s:
            run = ResultRun(
                connection=filters.connection or "",
                schema=schema,
                table=table,
                column=filters.column,
                highest_severity=summary.highest_severity,
                summary_json={
                    "highest_severity": summary.highest_severity,
                    "executed_checks": summary.executed_checks,
                    "valid_results": summary.valid_results,
                    "warnings": summary.warnings,
                    "errors": summary.errors,
                    "fatals": summary.fatals,
                    "execution_errors": summary.execution_errors,
                    # Simple KPI score (0..100)
                    "score": _compute_score(summary),
                },
                filters_json=params.model_dump().get("check_search_filters", {}),
                # Persist up to 9 group keys if provided
                **_groups_from_filters(filters),
            )
            s.add(run)
            s.flush()
            run_id = run.id

            for r in summary.results:
                row = CheckResultRow(
                    run_id=run_id,
                    check_name=r.check_name,
                    severity=r.severity,
                    message=r.message,
                    metrics_json=r.metrics,
                )
                s.add(row)

                # Incident management — use col() for SQLModel field comparisons
                existing = s.exec(
                    select(Incident).where(
                        col(Incident.connection) == (filters.connection or ""),
                        col(Incident.schema) == schema,
                        col(Incident.table) == table,
                        col(Incident.check_name) == r.check_name,
                        col(Incident.open).is_(True),
                    )
                ).first()
                if r.severity == "valid":
                    if existing is not None:
                        existing.open = False
                        existing.closed_at = datetime.now(timezone.utc)
                        s.add(existing)
                else:
                    if existing is None:
                        inc = Incident(
                            connection=filters.connection or "",
                            schema=schema,
                            table=table,
                            check_name=r.check_name,
                            severity=r.severity,
                            open=True,
                            last_message=r.message,
                            **_groups_from_filters(filters),
                        )
                        s.add(inc)
                    else:
                        # Update severity/message
                        existing.severity = r.severity
                        existing.last_message = r.message
                        s.add(existing)
    except Exception:
        # Persistence failures should not break API response
        pass

    job = {
        "jobId": {"jobId": int((run_id or int(now.timestamp()))), "createdAt": now.isoformat() + "Z"},
        "result": {
            "highest_severity": summary.highest_severity,
            "executed_checks": summary.executed_checks,
            "valid_results": summary.valid_results,
            "warnings": summary.warnings,
            "errors": summary.errors,
            "fatals": summary.fatals,
            "execution_errors": summary.execution_errors,
            "score": _compute_score(summary),
            # Extra details for clients
            "results": [r.model_dump() for r in summary.results],
        },
        "status": "succeeded",
        "filters": params.model_dump().get("check_search_filters", {}),
    }

    # Notify if configured for error/fatal
    try:
        if summary.highest_severity in ("error", "fatal"):
            cfg = Config.from_env()
            notify_slack_if_configured(cfg, summary, filters, schema, table)
    except Exception:
        # Do not fail the job on notification issues
        pass

    return job


def _run_one_check(
    chk: str,
    connector,
    schema: Optional[str],
    table: str,
    filters: CheckSearchFilters,
) -> SingleCheckResult:
    if chk == "availability.table_exists":
        exists = connector.table_exists(schema, table)
        return SingleCheckResult(
            check_name=chk, severity=_sev("valid" if exists else "error"), passed=exists,
            metrics={"exists": exists},
            message=None if exists else f"Table not found: {schema + '.' if schema else ''}{table}",
        )

    if chk == "volume.row_count":
        cnt = connector.count_rows(schema, table, filters.partition_column, filters.since_days)
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if cnt == 0 else "valid"), passed=cnt > 0,
            metrics={"row_count": cnt}, message=None if cnt > 0 else "Table is empty",
        )

    if chk == "uniqueness.duplicates_percent":
        if not filters.column:
            raise ValueError("'column' is required for duplicates_percent")
        pct = connector.duplicates_percent(schema, table, filters.column, filters.partition_column, filters.since_days)
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct > 0 else "valid"), passed=pct == 0,
            metrics={"duplicates_percent": pct},
            message=f"{pct:.2f}% duplicate rows" if pct > 0 else None,
        )

    if chk == "consistency.accepted_values_in_set":
        if not filters.column or not filters.accepted_values:
            raise ValueError("'column' and 'accepted_values' required for accepted_values_in_set")
        pct_invalid = connector.accepted_values_invalid_percent(
            schema, table, filters.column, filters.accepted_values, filters.partition_column, filters.since_days
        )
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct_invalid > 0 else "valid"), passed=pct_invalid == 0,
            metrics={"invalid_percent": pct_invalid},
            message=f"{pct_invalid:.2f}% values out of accepted set" if pct_invalid > 0 else None,
        )

    if chk == "validity.regex_invalid_percent":
        if not filters.column or not filters.regex_pattern:
            raise ValueError("'column' and 'regex_pattern' required for regex_invalid_percent")
        pct_invalid = connector.regex_invalid_percent(
            schema, table, filters.column, filters.regex_pattern, filters.partition_column, filters.since_days
        )
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct_invalid > 0 else "valid"), passed=pct_invalid == 0,
            metrics={"invalid_percent": pct_invalid},
            message=f"{pct_invalid:.2f}% values not matching regex" if pct_invalid > 0 else None,
        )

    if chk == "nullness.null_percent":
        if not filters.column:
            raise ValueError("'column' is required for null_percent")
        pct_null = connector.null_percent(schema, table, filters.column, filters.partition_column, filters.since_days)
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct_null > 0 else "valid"), passed=pct_null == 0,
            metrics={"null_percent": pct_null},
            message=f"{pct_null:.2f}% nulls" if pct_null > 0 else None,
        )

    if chk == "bounds.value_in_range":
        if not filters.column or (filters.min_value is None and filters.max_value is None):
            raise ValueError("'column' and at least one of 'min_value'/'max_value' required for value_in_range")
        pct_oob = connector.value_out_of_range_percent(
            schema, table, filters.column, filters.min_value, filters.max_value, filters.partition_column, filters.since_days
        )
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct_oob > 0 else "valid"), passed=pct_oob == 0,
            metrics={"out_of_range_percent": pct_oob},
            message=f"{pct_oob:.2f}% values out of range" if pct_oob > 0 else None,
        )

    if chk == "freshness.max_age_hours":
        if not filters.freshness_timestamp_column or filters.max_age_hours is None:
            raise ValueError("'freshness_timestamp_column' and 'max_age_hours' required for freshness.max_age_hours")
        age = connector.max_timestamp_age_hours(schema, table, filters.freshness_timestamp_column)
        ok = age <= (filters.max_age_hours or 0)
        return SingleCheckResult(
            check_name=chk, severity=_sev("valid" if ok else "warning"), passed=ok,
            metrics={"age_hours": age, "max_age_hours": filters.max_age_hours},
            message=None if ok else f"Max timestamp age {age:.2f}h exceeds {filters.max_age_hours}h",
        )

    if chk == "schema.column_exists":
        if not filters.column:
            raise ValueError("'column' is required for schema.column_exists")
        exists = connector.column_exists(schema, table, filters.column)
        return SingleCheckResult(
            check_name=chk, severity=_sev("valid" if exists else "error"), passed=exists,
            metrics={"exists": exists},
            message=None if exists else f"Column not found: {filters.column}",
        )

    if chk == "completeness.non_nulls_percent":
        if not filters.column:
            raise ValueError("'column' is required for completeness.non_nulls_percent")
        pct_null = connector.null_percent(schema, table, filters.column, filters.partition_column, filters.since_days)
        non_nulls = max(0.0, 100.0 - float(pct_null))
        return SingleCheckResult(
            check_name=chk, severity=_sev("warning" if pct_null > 0 else "valid"), passed=pct_null == 0,
            metrics={"non_nulls_percent": non_nulls, "null_percent": float(pct_null)},
            message=f"{pct_null:.2f}% nulls ({non_nulls:.2f}% non-nulls)" if pct_null > 0 else None,
        )

    if chk == "statistics.distinct_count":
        if not filters.column:
            raise ValueError("'column' is required for statistics.distinct_count")
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        dc = int(stats.get("distinct_count") or 0)
        return SingleCheckResult(
            check_name=chk, severity="valid", passed=True,
            metrics={"distinct_count": dc}, message=None,
        )

    # ── Missing categories implemented below ─────────────────────────────────
    # Whitespace category
    if chk in ("whitespace.whitespace_only_percent", "whitespace.blank_percent"):
        # Map to existing string checks: whitespace_only -> string.whitespace_percent; blank -> string.blank_percent
        if not filters.column:
            raise ValueError("'column' required for whitespace checks")
        if chk.endswith("whitespace_only_percent"):
            pct = _call_optional(connector, "whitespace_percent", schema, table, filters.column) or 0.0
            sev = "warning" if pct > 0 else "valid"
            return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                     metrics={"whitespace_only_percent": pct},
                                     message=f"{pct:.2f}% whitespace-only values" if pct > 0 else None)
        else:
            pct_null = connector.null_percent(schema, table, filters.column, filters.partition_column, filters.since_days)
            pct_ws = _call_optional(connector, "whitespace_percent", schema, table, filters.column) or 0.0
            pct = min(100.0, float(pct_null) + float(pct_ws))
            sev = "warning" if pct > 0 else "valid"
            return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                     metrics={"blank_percent": pct},
                                     message=f"{pct:.2f}% blank (null+whitespace) values" if pct > 0 else None)

    if chk == "whitespace.leading_or_trailing_percent":
        # Best-effort via regex_invalid_percent using a permissive 'valid' regex for no edge whitespace
        if not filters.column:
            raise ValueError("'column' required for whitespace.leading_or_trailing_percent")
        # Use a simple regex that matches values without leading/trailing spaces: "^\S.*\S$|^\S$"
        pattern = r"^\S$|^\S.*\S$"
        pct_invalid = connector.regex_invalid_percent(
            schema, table, filters.column, pattern, filters.partition_column, filters.since_days
        )
        sev = "warning" if pct_invalid > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"leading_or_trailing_percent": pct_invalid},
                                 message=f"{pct_invalid:.2f}% values have edge whitespace" if pct_invalid > 0 else None)

    # Datetime category
    if chk == "datetime.invalid_format_percent":
        if not filters.column:
            raise ValueError("'column' required for datetime.invalid_format_percent")
        # ISO-like date/time regex (YYYY-MM-DD[ HH:MM[:SS]]) — best-effort cross-dialect
        pattern = filters.regex_pattern or r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$"
        pct_invalid = connector.regex_invalid_percent(
            schema, table, filters.column, pattern, filters.partition_column, filters.since_days
        )
        sev = "warning" if pct_invalid > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"invalid_percent": pct_invalid, "pattern": pattern},
                                 message=f"{pct_invalid:.2f}% values not matching datetime format" if pct_invalid > 0 else None)

    # Conversions category (numeric-cast proxy)
    if chk == "conversions.numeric_cast_invalid_percent":
        if not filters.column:
            raise ValueError("'column' required for conversions.numeric_cast_invalid_percent")
        # Numeric regex: integer or decimal with optional sign
        pattern = r"^[+-]?\d+(?:\.\d+)?$"
        pct_invalid = connector.regex_invalid_percent(
            schema, table, filters.column, pattern, filters.partition_column, filters.since_days
        )
        sev = "warning" if pct_invalid > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"invalid_percent": pct_invalid, "pattern": pattern},
                                 message=f"{pct_invalid:.2f}% values cannot be parsed as numeric" if pct_invalid > 0 else None)

    # PII category — detect presence; severity warning if any PII detected
    if chk in ("pii.email_percent", "pii.credit_card_percent", "pii.ssn_percent"):
        if not filters.column:
            raise ValueError("'column' required for PII checks")
        if chk.endswith("email_percent"):
            pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
            metric_name = "email_percent"
        elif chk.endswith("credit_card_percent"):
            # Basic 13-19 digit number pattern with optional separators removed by regex engine
            pattern = r"^(?:\d[ -]?){13,19}$"
            metric_name = "credit_card_percent"
        else:
            # US SSN pattern ###-##-#### or #########
            pattern = r"^(?:\d{3}-\d{2}-\d{4}|\d{9})$"
            metric_name = "ssn_percent"
        # regex_invalid_percent gives percent NOT matching; invert to get match percent
        pct_not_matching = connector.regex_invalid_percent(
            schema, table, filters.column, pattern, filters.partition_column, filters.since_days
        )
        match_pct = max(0.0, 100.0 - float(pct_not_matching))
        sev = "warning" if match_pct > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={metric_name: match_pct, "pattern": pattern},
                                 message=f"{match_pct:.2f}% values look like {metric_name.split('_')[0].replace('_', ' ')}" if match_pct > 0 else None)

    # Anomaly category — z-score outliers (3σ rule)
    if chk == "anomaly.zscore_outliers_percent":
        if not filters.column:
            raise ValueError("'column' required for anomaly.zscore_outliers_percent")
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        mean = stats.get("avg") or stats.get("mean")
        std = stats.get("stddev") or stats.get("std") or 0
        try:
            mean_f = float(mean)
            std_f = float(std or 0)
        except Exception:
            mean_f, std_f = 0.0, 0.0
        if std_f and std_f > 0:
            lo = mean_f - 3.0 * std_f
            hi = mean_f + 3.0 * std_f
            pct = connector.value_out_of_range_percent(schema, table, filters.column, lo, hi, filters.partition_column, filters.since_days)
        else:
            pct = 0.0
        sev = "warning" if pct > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"outliers_percent": pct, "mean": mean_f, "stddev": std_f},
                                 message=f"{pct:.2f}% values beyond 3σ" if pct > 0 else None)

    # Datatype category — compare expected type (from table spec) vs actual content
    if chk == "datatype.mismatch_percent":
        if not filters.column:
            raise ValueError("'column' required for datatype.mismatch_percent")
        # Load expected type from table spec, if available
        expected_type = None
        try:
            loader = DefinitionsLoader()
            if filters.connection and schema and table:
                spec = loader.load_table_spec(filters.connection, schema, table) or {}
                cols = spec.get("columns") or {}
                if isinstance(cols, dict):
                    col_spec = cols.get(filters.column) or {}
                    expected_type = col_spec.get("type") or col_spec.get("data_type")
        except Exception:
            expected_type = None
        pct = 0.0
        msg = None
        if expected_type:
            et = str(expected_type).lower()
            if any(k in et for k in ("int", "num", "dec", "float", "double")):
                pattern = r"^[+-]?\d+(?:\.\d+)?$"
                pct = connector.regex_invalid_percent(schema, table, filters.column, pattern, filters.partition_column, filters.since_days)
                msg = f"{pct:.2f}% values not numeric (expected {expected_type})" if pct > 0 else None
            elif any(k in et for k in ("date", "time", "timestamp")):
                pattern = r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$"
                pct = connector.regex_invalid_percent(schema, table, filters.column, pattern, filters.partition_column, filters.since_days)
                msg = f"{pct:.2f}% values not datetime-like (expected {expected_type})" if pct > 0 else None
            else:
                pct = 0.0
                msg = None
        sev = "warning" if pct > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"mismatch_percent": pct, "expected_type": expected_type},
                                 message=msg)

    # ── Anomaly / numeric checks ──────────────────────────────────────────
    if chk == "anomaly.mean_value":
        if not filters.column:
            raise ValueError("'column' required for anomaly.mean_value")
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        mean = stats.get("avg")
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"mean": mean}, message=None)

    if chk == "anomaly.stddev_value":
        if not filters.column:
            raise ValueError("'column' required for anomaly.stddev_value")
        num = _get_numeric_stats(connector, schema, table, filters.column)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"stddev": num.get("stddev")}, message=None)

    if chk == "anomaly.median_value":
        if not filters.column:
            raise ValueError("'column' required for anomaly.median_value")
        num = _get_numeric_stats(connector, schema, table, filters.column)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"median": num.get("median")}, message=None)

    if chk == "numeric.sum_value":
        if not filters.column:
            raise ValueError("'column' required for numeric.sum_value")
        # Use column_stats where available; fall back to distinct_count query
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"sum": stats.get("sum")}, message=None)

    if chk == "numeric.min_value":
        if not filters.column:
            raise ValueError("'column' required for numeric.min_value")
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"min": stats.get("min")}, message=None)

    if chk == "numeric.max_value":
        if not filters.column:
            raise ValueError("'column' required for numeric.max_value")
        stats = connector.column_stats(schema, table, filters.column, filters.partition_column, filters.since_days)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"max": stats.get("max")}, message=None)

    # ── String checks ─────────────────────────────────────────────────────
    if chk == "string.min_length":
        if not filters.column:
            raise ValueError("'column' required for string.min_length")
        sl = _get_string_length_stats(connector, schema, table, filters.column)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"min_length": sl["min_length"]}, message=None)

    if chk == "string.max_length":
        if not filters.column:
            raise ValueError("'column' required for string.max_length")
        sl = _get_string_length_stats(connector, schema, table, filters.column)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"max_length": sl["max_length"]}, message=None)

    if chk == "string.avg_length":
        if not filters.column:
            raise ValueError("'column' required for string.avg_length")
        sl = _get_string_length_stats(connector, schema, table, filters.column)
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"avg_length": sl["avg_length"]}, message=None)

    if chk == "string.whitespace_percent":
        if not filters.column:
            raise ValueError("'column' required for string.whitespace_percent")
        pct = _call_optional(connector, "whitespace_percent", schema, table, filters.column)
        sev = "warning" if pct and pct > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"whitespace_percent": pct or 0.0},
                                 message=f"{pct:.2f}% whitespace-only values" if pct and pct > 0 else None)

    if chk == "string.blank_percent":
        if not filters.column:
            raise ValueError("'column' required for string.blank_percent")
        # blank = null + whitespace-only
        pct_null = connector.null_percent(schema, table, filters.column, filters.partition_column, filters.since_days)
        pct_ws = _call_optional(connector, "whitespace_percent", schema, table, filters.column) or 0.0
        pct = min(100.0, float(pct_null) + float(pct_ws))
        sev = "warning" if pct > 0 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"blank_percent": pct},
                                 message=f"{pct:.2f}% blank (null+whitespace) values" if pct > 0 else None)

    # ── Boolean checks ────────────────────────────────────────────────────
    if chk == "bool.true_percent":
        if not filters.column:
            raise ValueError("'column' required for bool.true_percent")
        pct = _call_optional(connector, "bool_true_percent", schema, table, filters.column) or 0.0
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"true_percent": pct}, message=None)

    if chk == "bool.false_percent":
        if not filters.column:
            raise ValueError("'column' required for bool.false_percent")
        pct = _call_optional(connector, "bool_false_percent", schema, table, filters.column) or 0.0
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"false_percent": pct}, message=None)

    # ── Custom SQL check ──────────────────────────────────────────────────
    if chk == "custom.sql":
        custom_sql = getattr(filters, "custom_sql", None)
        if not custom_sql:
            raise ValueError("'custom_sql' filter is required for custom.sql check")
        actual = _run_custom_sql(connector, custom_sql)
        # Severity determined purely by rules engine; default valid
        return SingleCheckResult(check_name=chk, severity="valid", passed=True,
                                 metrics={"actual_value": actual}, message=None)

    # ── Change-over-time checks ───────────────────────────────────────────
    if chk == "change.row_count_change_percent":
        # Requires partition_column + since_days to define period boundaries
        if not filters.partition_column or not filters.since_days:
            raise ValueError("'partition_column' and 'since_days' required for change checks")
        # Period 1: [now - 2*since_days, now - since_days)
        # Period 2: [now - since_days, now)
        # We approximate by halving since_days and doubling
        half = max(1, filters.since_days // 2)
        cnt_new = connector.count_rows(schema, table, filters.partition_column, half)
        cnt_old = connector.count_rows(schema, table, filters.partition_column, filters.since_days) - cnt_new
        if cnt_old == 0:
            pct_change = 0.0
        else:
            pct_change = abs(cnt_new - cnt_old) * 100.0 / cnt_old
        sev = "warning" if pct_change > 20 else "valid"
        return SingleCheckResult(check_name=chk, severity=_sev(sev), passed=sev == "valid",
                                 metrics={"row_count_change_percent": pct_change,
                                          "current_count": cnt_new, "previous_count": cnt_old},
                                 message=f"Row count changed by {pct_change:.1f}%" if sev != "valid" else None)

    raise ValueError(f"Unknown check: {chk}")


def _resolve_schema_table(filters: CheckSearchFilters) -> tuple[Optional[str], Optional[str]]:
    schema = filters.schema
    table = filters.table
    if filters.full_table_name and not table:
        s, t = parse_schema_table(filters.full_table_name)
        schema = schema or s
        table = t
    return schema, table


def _make_connector(conn_cfg):
    """Universal connector factory — supports all 19 database types via CONNECTOR_MAP."""
    from ..connectors import CONNECTOR_MAP
    connector_cls = CONNECTOR_MAP.get(conn_cfg.type)
    if connector_cls is None:
        raise ValueError(
            f"Unsupported connector type '{conn_cfg.type}'. "
            f"Supported: {sorted(CONNECTOR_MAP.keys())}"
        )
    # Special handling for postgres DSN string
    if conn_cfg.type in ("postgres", "postgresql") and conn_cfg.dsn:
        from ..connectors.postgres import PostgresConnector
        return PostgresConnector(conn_cfg.dsn)
    # Build kwargs from conn_cfg, skipping None values and the 'name'/'type' keys
    kwargs = {
        k: v for k, v in conn_cfg.model_dump().items()
        if v is not None and k not in ("type", "name")
    }
    return connector_cls(**kwargs)


def _parse_params(payload: Dict[str, Any]) -> RunChecksParameters:
    if "check_search_filters" in payload:
        return RunChecksParameters(**payload)
    # Backward compat: if payload itself is filters
    return RunChecksParameters(check_search_filters=CheckSearchFilters(**payload))


def _failed_job(now: datetime, message: str) -> Dict[str, Any]:
    return {
        "jobId": {"jobId": int(now.timestamp()), "createdAt": now.isoformat() + "Z"},
        "result": {
            "highest_severity": "execution_error",
            "executed_checks": 0,
            "valid_results": 0,
            "warnings": 0,
            "errors": 0,
            "fatals": 0,
            "execution_errors": 1,
        },
        "status": "failed",
        "error": message,
    }


def _compute_score(summary: CheckResultSummary) -> float:
    if summary.executed_checks == 0:
        return 0.0
    weights = {
        "valid": 1.0,
        "warning": 0.75,
        "error": 0.5,
        "fatal": 0.25,
        "execution_error": 0.0,
    }
    total = 0.0
    for r in summary.results:
        total += weights.get(r.severity, 0.0)
    return round((total / float(summary.executed_checks)) * 100.0, 2)


def _groups_from_filters(filters: CheckSearchFilters) -> Dict[str, Any]:
    d: Dict[str, Any] = {}
    if getattr(filters, "group_keys", None):
        keys = (filters.group_keys or [])[:9]
        for idx, val in enumerate(keys, start=1):
            d[f"group{idx}"] = val
    return d


def _get_numeric_stats(connector, schema, table, column) -> dict:
    """Return numeric stats from connector, falling back to column_stats."""
    if hasattr(connector, "numeric_stats"):
        try:
            return connector.numeric_stats(schema, table, column)
        except Exception:
            pass
    stats = connector.column_stats(schema, table, column)
    return {"mean": stats.get("avg"), "stddev": stats.get("stddev"), "median": None}


def _get_string_length_stats(connector, schema, table, column) -> dict:
    if hasattr(connector, "string_length_stats"):
        try:
            return connector.string_length_stats(schema, table, column)
        except Exception:
            pass
    return {"min_length": 0, "max_length": 0, "avg_length": 0.0}


def _call_optional(connector, method: str, *args):
    """Call an optional connector method; return None if not implemented."""
    if hasattr(connector, method):
        try:
            return getattr(connector, method)(*args)
        except Exception:
            pass
    return None


def _run_custom_sql(connector, sql: str):
    """Execute a custom SQL check and return the scalar actual_value."""
    # Most connectors expose a raw execute interface
    for attr in ("_q", "_execute", "execute"):
        if hasattr(connector, attr):
            try:
                rows = getattr(connector, attr)(sql)
                if rows:
                    return rows[0][0]
            except Exception:
                pass
    raise ValueError("Connector does not support raw SQL execution")

