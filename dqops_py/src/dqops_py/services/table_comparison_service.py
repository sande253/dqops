"""
Table comparison service — Python equivalent of Java TableComparisonsController.
Compares row counts, column stats, and check results between two tables.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlmodel import select

from ..db import get_session
from ..models.persist import TableComparison, TableComparisonResult

logger = logging.getLogger(__name__)


class TableComparisonService:

    def list_comparisons(self) -> List[Dict[str, Any]]:
        with get_session() as s:
            rows = s.exec(select(TableComparison)).all()
            return [self._comp_to_dict(r) for r in rows]

    def get_comparison(self, comparison_id: int) -> Optional[Dict[str, Any]]:
        with get_session() as s:
            row = s.get(TableComparison, comparison_id)
            return self._comp_to_dict(row) if row else None

    def create_comparison(self, data: Dict[str, Any]) -> Dict[str, Any]:
        with get_session() as s:
            comp = TableComparison(
                name=data["name"],
                reference_connection=data["reference_connection"],
                reference_schema=data.get("reference_schema"),
                reference_table=data["reference_table"],
                compared_connection=data["compared_connection"],
                compared_schema=data.get("compared_schema"),
                compared_table=data["compared_table"],
                grouping_column=data.get("grouping_column"),
                checks_json=data.get("checks", []),
            )
            s.add(comp)
            s.commit()
            s.refresh(comp)
            return self._comp_to_dict(comp)

    def delete_comparison(self, comparison_id: int) -> bool:
        with get_session() as s:
            row = s.get(TableComparison, comparison_id)
            if not row:
                return False
            s.delete(row)
            s.commit()
            return True

    def run_comparison(self, comparison_id: int, connector_factory) -> Dict[str, Any]:
        """Execute a table comparison and store results."""
        with get_session() as s:
            comp = s.get(TableComparison, comparison_id)
            if not comp:
                return {"error": "Comparison not found"}

        results = {}
        severity = "valid"
        try:
            ref_conn = connector_factory(comp.reference_connection)
            cmp_conn = connector_factory(comp.compared_connection)

            # Row count comparison
            ref_count = ref_conn.count_rows(comp.reference_schema, comp.reference_table)
            cmp_count = cmp_conn.count_rows(comp.compared_schema, comp.compared_table)
            diff_pct = abs(ref_count - cmp_count) / max(ref_count, 1) * 100
            results["row_count"] = {
                "reference": ref_count,
                "compared": cmp_count,
                "difference_percent": round(diff_pct, 4),
            }
            if diff_pct > 5:
                severity = "warning"
            if diff_pct > 20:
                severity = "error"

            # Column-level checks
            for check in comp.checks_json:
                col = check.get("column")
                if not col:
                    continue
                ref_null = ref_conn.null_percent(comp.reference_schema, comp.reference_table, col)
                cmp_null = cmp_conn.null_percent(comp.compared_schema, comp.compared_table, col)
                results[f"null_percent_{col}"] = {
                    "reference": ref_null,
                    "compared": cmp_null,
                    "diff": round(abs(ref_null - cmp_null), 4),
                }

        except Exception as exc:
            logger.exception("Table comparison failed: %s", exc)
            results["error"] = str(exc)
            severity = "error"

        with get_session() as s:
            result = TableComparisonResult(
                comparison_id=comparison_id,
                run_at=datetime.now(timezone.utc),
                severity=severity,
                results_json=results,
            )
            s.add(result)
            s.commit()
            s.refresh(result)
            return {"comparison_id": comparison_id, "severity": severity, "results": results}

    def update_comparison(self, comparison_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing comparison configuration."""
        with get_session() as s:
            comp = s.get(TableComparison, comparison_id)
            if not comp:
                return None
            for field in ("name", "reference_connection", "reference_schema",
                          "reference_table", "compared_connection", "compared_schema",
                          "compared_table", "grouping_column"):
                if field in data:
                    setattr(comp, field, data[field])
            if "checks" in data:
                comp.checks_json = data["checks"]
            s.add(comp)
            s.commit()
            s.refresh(comp)
            return self._comp_to_dict(comp)

    def compare_tables(
        self,
        reference_connection: str,
        reference_schema: Optional[str],
        reference_table: str,
        compared_connection: str,
        compared_schema: Optional[str],
        compared_table: str,
        columns: Optional[List[str]] = None,
        grouping_column: Optional[str] = None,
        connector_factory=None,
    ) -> Dict[str, Any]:
        """
        Run an ad-hoc table comparison without persisting a configuration.

        Mirrors Java ComparisonDataHolder / TableComparisonsController.
        Compares row counts, null percentages, distinct counts and duplicate
        percentages between two tables.

        Parameters
        ----------
        reference_connection, reference_schema, reference_table : str
            Source-of-truth table.
        compared_connection, compared_schema, compared_table : str
            Table being validated.
        columns : list of str, optional
            Columns to compare. If omitted, only row count is compared.
        grouping_column : str, optional
            Partition column for time-windowed comparisons.
        connector_factory : callable, optional
            ``factory(connection_name) -> SQLConnector``. Falls back to the
            built-in ``checks_engine._make_connector``.

        Returns
        -------
        dict  Comparison results keyed by metric.
        """
        from . import checks_engine as eng
        from ..services.definitions_loader import DefinitionsLoader

        loader = DefinitionsLoader()

        def _factory(conn_name: str):
            if connector_factory:
                return connector_factory(conn_name)
            conns = loader.load_connections()
            cfg = conns.get(conn_name)
            if not cfg:
                raise ValueError(f"Connection '{conn_name}' not found")
            return eng._make_connector(cfg)

        results: Dict[str, Any] = {
            "reference": f"{reference_connection}.{reference_schema}.{reference_table}",
            "compared": f"{compared_connection}.{compared_schema}.{compared_table}",
            "metrics": {},
            "severity": "valid",
        }
        overall_severity = "valid"

        try:
            ref_conn = _factory(reference_connection)
            cmp_conn = _factory(compared_connection)

            # --- Row count ---
            ref_rows = ref_conn.count_rows(reference_schema, reference_table)
            cmp_rows = cmp_conn.count_rows(compared_schema, compared_table)
            diff_pct = abs(ref_rows - cmp_rows) / max(ref_rows, 1) * 100.0
            row_sev = "fatal" if diff_pct > 50 else "error" if diff_pct > 20 else "warning" if diff_pct > 5 else "valid"
            results["metrics"]["row_count"] = {
                "reference_value": ref_rows,
                "compared_value": cmp_rows,
                "difference_percent": round(diff_pct, 4),
                "severity": row_sev,
            }
            if row_sev != "valid":
                overall_severity = row_sev

            # --- Per-column metrics ---
            for col in (columns or []):
                col_metrics: Dict[str, Any] = {}

                # Null percent
                try:
                    ref_null = ref_conn.null_percent(reference_schema, reference_table, col)
                    cmp_null = cmp_conn.null_percent(compared_schema, compared_table, col)
                    null_diff = abs(ref_null - cmp_null)
                    col_metrics["null_percent"] = {
                        "reference_value": round(ref_null, 4),
                        "compared_value": round(cmp_null, 4),
                        "difference": round(null_diff, 4),
                        "severity": "error" if null_diff > 10 else "warning" if null_diff > 1 else "valid",
                    }
                except Exception as exc:
                    col_metrics["null_percent"] = {"error": str(exc)}

                # Distinct count
                try:
                    ref_stats = ref_conn.column_stats(reference_schema, reference_table, col)
                    cmp_stats = cmp_conn.column_stats(compared_schema, compared_table, col)
                    ref_dist = ref_stats.get("distinct_count", 0) or 0
                    cmp_dist = cmp_stats.get("distinct_count", 0) or 0
                    dist_diff_pct = abs(ref_dist - cmp_dist) / max(ref_dist, 1) * 100.0
                    col_metrics["distinct_count"] = {
                        "reference_value": ref_dist,
                        "compared_value": cmp_dist,
                        "difference_percent": round(dist_diff_pct, 4),
                        "severity": "error" if dist_diff_pct > 20 else "warning" if dist_diff_pct > 5 else "valid",
                    }
                except Exception as exc:
                    col_metrics["distinct_count"] = {"error": str(exc)}

                results["metrics"][col] = col_metrics

        except Exception as exc:
            logger.exception("Ad-hoc table comparison failed: %s", exc)
            results["error"] = str(exc)
            overall_severity = "error"

        results["severity"] = overall_severity
        return results

    def run_comparison_by_name(self, comparison_name: str, connector_factory=None) -> Dict[str, Any]:
        """
        Look up a comparison by name and run it.
        Mirrors Java RunChecksOnTableQueueJob for comparison type.
        """
        with get_session() as s:
            stmt = select(TableComparison).where(TableComparison.name == comparison_name)
            comp = s.exec(stmt).first()
            if not comp:
                return {"error": f"Comparison '{comparison_name}' not found"}
            comp_id = comp.id
        return self.run_comparison(comp_id, connector_factory or (lambda _: None))

    def get_results_for_check_type(
        self, comparison_id: int, check_type: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Retrieve comparison results filtered by check type (profiling/monitoring/partitioned).
        Mirrors Java TableComparisonResultsController.
        """
        all_results = self.list_results(comparison_id, limit=limit)
        if check_type:
            all_results = [r for r in all_results if r.get("check_type") == check_type]
        return all_results

    def list_results(self, comparison_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        with get_session() as s:
            stmt = (
                select(TableComparisonResult)
                .where(TableComparisonResult.comparison_id == comparison_id)
                .order_by(TableComparisonResult.run_at.desc())
                .limit(limit)
            )
            return [self._result_to_dict(r) for r in s.exec(stmt).all()]

    @staticmethod
    def _comp_to_dict(c: TableComparison) -> Dict[str, Any]:
        return {
            "id": c.id, "name": c.name,
            "reference_connection": c.reference_connection,
            "reference_schema": c.reference_schema,
            "reference_table": c.reference_table,
            "compared_connection": c.compared_connection,
            "compared_schema": c.compared_schema,
            "compared_table": c.compared_table,
            "grouping_column": c.grouping_column,
            "checks": c.checks_json,
            "created_at": c.created_at.isoformat() + "Z",
        }

    @staticmethod
    def _result_to_dict(r: TableComparisonResult) -> Dict[str, Any]:
        return {
            "id": r.id,
            "comparison_id": r.comparison_id,
            "run_at": r.run_at.isoformat() + "Z",
            "severity": r.severity,
            "results": r.results_json,
        }

