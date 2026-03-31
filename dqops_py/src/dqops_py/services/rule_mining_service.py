"""
Rule mining service — Python equivalent of Java RuleMiningController.
Uses statistical heuristics to auto-suggest rule thresholds from historical data.
"""
from __future__ import annotations

import logging
import statistics
from typing import Any, Dict, List, Optional

from sqlmodel import select

from ..db import get_session
from ..models.persist import ColumnStatistics, CheckResultRow, ResultRun

logger = logging.getLogger(__name__)


class RuleMiningService:
    """
    Analyses historical check results and column statistics to suggest
    appropriate warning/error thresholds for each check.
    Mirrors Java RuleMiningController behaviour.
    """

    def mine_rules(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        lookback_runs: int = 30,
    ) -> Dict[str, Any]:
        suggestions = {}

        # Fetch recent check result rows for this table
        with get_session() as s:
            stmt = (
                select(CheckResultRow, ResultRun)
                .join(ResultRun, CheckResultRow.run_id == ResultRun.id)
                .where(ResultRun.connection == connection, ResultRun.table == table)
            )
            if schema:
                stmt = stmt.where(ResultRun.schema == schema)
            if column:
                stmt = stmt.where(ResultRun.column == column)
            stmt = stmt.limit(lookback_runs * 20)
            rows = s.exec(stmt).all()

        # Group metric values by check name
        by_check: Dict[str, List[float]] = {}
        for result_row, _ in rows:
            metrics = result_row.metrics_json or {}
            name = result_row.check_name
            for metric_key, val in metrics.items():
                try:
                    float_val = float(val)
                    key = f"{name}.{metric_key}"
                    by_check.setdefault(key, []).append(float_val)
                except (TypeError, ValueError):
                    pass

        for check_key, values in by_check.items():
            if len(values) < 3:
                continue
            mean = statistics.mean(values)
            stdev = statistics.stdev(values) if len(values) > 1 else 0.0
            suggestions[check_key] = {
                "mean": round(mean, 6),
                "stdev": round(stdev, 6),
                "min": round(min(values), 6),
                "max": round(max(values), 6),
                "sample_count": len(values),
                "suggested_warning_threshold": round(mean + 2 * stdev, 6),
                "suggested_error_threshold": round(mean + 3 * stdev, 6),
                "rationale": "mean + 2σ / mean + 3σ based on historical data",
            }

        # Add column statistics hints
        with get_session() as s:
            stmt = select(ColumnStatistics).where(
                ColumnStatistics.connection == connection,
                ColumnStatistics.table == table,
            )
            if schema:
                stmt = stmt.where(ColumnStatistics.schema == schema)
            if column:
                stmt = stmt.where(ColumnStatistics.column == column)
            col_stats = s.exec(stmt).all()

        for cs in col_stats:
            col_name = cs.column
            if cs.row_count and cs.null_count is not None:
                null_pct = cs.null_count / cs.row_count * 100
                suggestions[f"nullness.null_percent.{col_name}"] = {
                    "current_null_percent": round(null_pct, 4),
                    "suggested_warning_threshold": round(null_pct * 1.5, 4),
                    "suggested_error_threshold": round(null_pct * 3.0, 4),
                    "rationale": "1.5x / 3x current null percent",
                }
            if cs.distinct_count and cs.row_count:
                dup_pct = max(0, (cs.row_count - cs.distinct_count) / cs.row_count * 100)
                suggestions[f"uniqueness.duplicates_percent.{col_name}"] = {
                    "current_dup_percent": round(dup_pct, 4),
                    "suggested_warning_threshold": round(min(dup_pct * 1.5, 5.0), 4),
                    "suggested_error_threshold": round(min(dup_pct * 3.0, 15.0), 4),
                    "rationale": "1.5x / 3x current duplicate percent",
                }

        return {
            "connection": connection,
            "schema": schema,
            "table": table,
            "column": column,
            "suggestions": suggestions,
        }

    def generate_yaml(self, mining_result: Dict[str, Any]) -> str:
        """Convert mining results to a YAML rule configuration snippet."""
        import yaml
        rules = {}
        for check_key, suggestion in mining_result.get("suggestions", {}).items():
            rules[check_key] = {
                "warning": {"max_value": suggestion.get("suggested_warning_threshold")},
                "error": {"max_value": suggestion.get("suggested_error_threshold")},
            }
        return yaml.dump({"rules": rules}, default_flow_style=False)

    def propose_rules(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        column: Optional[str] = None,
        lookback_runs: int = 30,
        check_type: str = "profiling",
    ) -> Dict[str, Any]:
        """
        Propose rule thresholds based on historical sensor readings.

        Alias for mine_rules() with an additional ``check_type`` filter
        (profiling / monitoring / partitioned).  Mirrors Java
        RuleMiningController.proposeTableProfilingChecks / proposeTableMonitoringChecks.

        Parameters
        ----------
        connection : str
        schema : str, optional
        table : str
        column : str, optional
        lookback_runs : int
        check_type : str
            One of ``"profiling"``, ``"monitoring_daily"``, ``"monitoring_monthly"``,
            ``"partitioned_daily"``, ``"partitioned_monthly"``.

        Returns
        -------
        dict  Same structure as mine_rules(), with extra ``check_type`` key.
        """
        result = self.mine_rules(
            connection=connection,
            schema=schema,
            table=table,
            column=column,
            lookback_runs=lookback_runs,
        )
        result["check_type"] = check_type
        return result

    def propose_checks_for_table(
        self,
        connection: str,
        schema: Optional[str],
        table: str,
        check_type: str = "profiling",
        lookback_runs: int = 30,
    ) -> Dict[str, Any]:
        """
        Generate a full check proposal for all columns in a table.

        Mirrors Java RuleMiningController.proposeTableProfilingChecks which
        returns a CheckMiningProposalModel.

        Parameters
        ----------
        connection, schema, table : str
        check_type : str
        lookback_runs : int

        Returns
        -------
        dict  with keys: connection, schema, table, check_type, column_proposals
        """
        from ..services.definitions_loader import DefinitionsLoader
        from . import checks_engine as eng

        loader = DefinitionsLoader()
        conns = loader.load_connections()
        cfg = conns.get(connection)

        columns: List[str] = []
        if cfg:
            try:
                connector = eng._make_connector(cfg)
                col_defs = connector.list_columns(schema, table)
                columns = [c.get("name", "") for c in col_defs]
            except Exception as exc:
                logger.warning("Could not list columns for %s.%s: %s", schema, table, exc)

        column_proposals = {}
        for col in columns:
            col_mining = self.propose_rules(
                connection=connection,
                schema=schema,
                table=table,
                column=col,
                lookback_runs=lookback_runs,
                check_type=check_type,
            )
            column_proposals[col] = col_mining.get("suggestions", {})

        return {
            "connection": connection,
            "schema": schema,
            "table": table,
            "check_type": check_type,
            "column_proposals": column_proposals,
        }

    def apply_proposed_checks(
        self,
        proposal: Dict[str, Any],
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        Apply a previously generated check proposal to the connection YAML config.

        Mirrors Java RuleMiningController.applyProposedProfilingChecks /
        applyProposedMonitoringChecks.

        Parameters
        ----------
        proposal : dict
            Output from propose_rules() or propose_checks_for_table().
        dry_run : bool
            If True, return the proposed changes without writing to disk.

        Returns
        -------
        dict  Applied (or proposed) changes summary.
        """
        from ..services.definitions_loader import DefinitionsLoader
        import yaml

        loader = DefinitionsLoader()
        applied: List[str] = []
        skipped: List[str] = []

        connection = proposal.get("connection", "")
        schema = proposal.get("schema")
        table = proposal.get("table", "")
        check_type = proposal.get("check_type", "profiling")
        suggestions = proposal.get("suggestions", {})
        column_proposals = proposal.get("column_proposals", {})

        # Flatten column proposals for consistent handling
        all_suggestions = dict(suggestions)
        for col, col_sugg in column_proposals.items():
            for k, v in col_sugg.items():
                all_suggestions[f"{col}.{k}"] = v

        if dry_run:
            return {
                "dry_run": True,
                "connection": connection,
                "check_type": check_type,
                "proposed_count": len(all_suggestions),
                "proposed_keys": list(all_suggestions.keys()),
            }

        # Write proposed thresholds into a check overrides YAML file
        overrides_path = loader.userhome / "sources" / connection / "checks_overrides.yaml"
        overrides_path.parent.mkdir(parents=True, exist_ok=True)

        existing: Dict[str, Any] = {}
        if overrides_path.exists():
            try:
                existing = yaml.safe_load(overrides_path.read_text(encoding="utf-8")) or {}
            except Exception:
                existing = {}

        for check_key, sugg in all_suggestions.items():
            if isinstance(sugg, dict) and "suggested_warning_threshold" in sugg:
                existing.setdefault(check_key, {})
                existing[check_key]["warning_threshold"] = sugg["suggested_warning_threshold"]
                existing[check_key]["error_threshold"] = sugg["suggested_error_threshold"]
                applied.append(check_key)
            else:
                skipped.append(check_key)

        if not dry_run:
            overrides_path.write_text(
                yaml.dump(existing, default_flow_style=False), encoding="utf-8"
            )

        return {
            "applied": applied,
            "skipped": skipped,
            "total_applied": len(applied),
            "overrides_file": str(overrides_path),
        }


