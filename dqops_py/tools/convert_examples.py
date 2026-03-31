"""dqops_py.tools.convert_examples

Converter for legacy (Java-layout) DQOps example USERHOME folders into the
Python USERHOME layout used by dqops_py.

Primary goal (requested):
  - Convert legacy YAML templates:
      * patterns/*.dqotablepattern.yaml (+ patterns/*.dqocolumnpattern.yaml)
      * settings/defaultwebhooks.dqowebhooks.yaml

Practical extra (optional flags):
  - Convert legacy sources/ definitions:
      * sources/<conn>/connection.dqoconnection.yaml  -> USERHOME/connections.yaml
      * sources/<conn>/*.dqotable.yaml               -> USERHOME/sources/<conn>/<schema>/<table>.yaml

This script is intentionally conservative:
  - It preserves unknown keys under an `extra` or `source` stanza.
  - It does not attempt to run checks.

Generated output is suitable for pointing dqops_py at via:
  DQOPS_USERHOME=<output_dir>

Note: the Python engine currently uses `DQOPS_WEBHOOK_URL` env var for generic
webhook notifications. `settings/defaults.yaml` is primarily consumed by the
REST endpoints in [dqops_py/src/dqops_py/blueprints/api_checks.py](dqops_py/src/dqops_py/blueprints/api_checks.py:720).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


def _read_yaml(path: Path) -> Any:
    if not path.exists():
        return None
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _write_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _strip_dqo_suffix(filename: str) -> str:
    # Keep ordering from longest to shortest.
    suffixes = [
        ".dqotablepattern.yaml",
        ".dqocolumnpattern.yaml",
        ".dqowebhooks.yaml",
        ".dqotable.yaml",
        ".dqoconnection.yaml",
        ".yaml",
    ]
    for s in suffixes:
        if filename.endswith(s):
            return filename[: -len(s)]
    return filename


def _infer_schema_table_from_legacy_filename(path: Path) -> Tuple[str, str]:
    """Infer schema + table from legacy <schema>.<table>.dqotable.yaml.

    If the base name contains multiple dots, the first segment is used as the
    schema and the remainder is joined back as the table name.
    """

    base = _strip_dqo_suffix(path.name)
    parts = base.split(".")
    if len(parts) >= 2:
        schema = parts[0]
        table = ".".join(parts[1:])
        return schema, table
    # Fallback for odd names.
    return "public", base


def _legacy_checks_to_python_checks(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Convert legacy checks blocks into Python's `checks` container."""

    checks: Dict[str, Any] = {}
    if isinstance(spec.get("monitoring_checks"), dict):
        checks["monitoring"] = spec.get("monitoring_checks")
    if isinstance(spec.get("partitioned_checks"), dict):
        checks["partitioned"] = spec.get("partitioned_checks")
    if isinstance(spec.get("profiling_checks"), dict):
        checks["profiling"] = spec.get("profiling_checks")
    return checks


def _convert_default_webhooks(legacy_path: Path) -> Dict[str, Any]:
    """Convert settings/defaultwebhooks.dqowebhooks.yaml to defaults.yaml block.

    Legacy examples commonly have `spec: {}`; in that case we return {}.
    """

    data = _read_yaml(legacy_path)
    if not isinstance(data, dict):
        return {}

    spec = data.get("spec")
    if not isinstance(spec, dict) or not spec:
        return {}

    out: Dict[str, Any] = {}

    # Common fields we expect users to want.
    for k in ("webhook_url", "min_severity", "enabled"):
        if k in spec:
            out[k] = spec.get(k)

    # Preserve any remaining keys.
    extra = {k: v for k, v in spec.items() if k not in out}
    if extra:
        out["legacy"] = extra

    return out


def _convert_pattern_to_policy(pattern_path: Path) -> Optional[Dict[str, Any]]:
    data = _read_yaml(pattern_path)
    if not isinstance(data, dict):
        return None

    spec = data.get("spec")
    if not isinstance(spec, dict):
        spec = {}

    policy: Dict[str, Any] = {
        "name": _strip_dqo_suffix(pattern_path.name),
        "description": spec.get("description"),
        "priority": spec.get("priority"),
        "checks": _legacy_checks_to_python_checks(spec),
        "source": {
            "path": str(pattern_path.as_posix()),
            "apiVersion": data.get("apiVersion"),
            "kind": data.get("kind"),
        },
    }

    # Drop empty values for cleaner YAML.
    return {k: v for k, v in policy.items() if v not in (None, {}, [])}


def _convert_connection(legacy_connection_path: Path) -> Optional[Dict[str, Any]]:
    """Convert sources/<conn>/connection.dqoconnection.yaml to a connections.yaml entry."""

    data = _read_yaml(legacy_connection_path)
    if not isinstance(data, dict):
        return None

    spec = data.get("spec")
    if not isinstance(spec, dict):
        return None

    conn_name = legacy_connection_path.parent.name
    provider = (spec.get("provider_type") or "").lower()

    out: Dict[str, Any] = {"name": conn_name, "type": provider or "unknown"}

    if provider == "bigquery":
        bq = spec.get("bigquery") if isinstance(spec.get("bigquery"), dict) else {}
        if isinstance(bq, dict):
            out["project"] = bq.get("source_project_id") or bq.get("project")
            out["dataset"] = bq.get("dataset")
            out["location"] = bq.get("location")

            extra_bq = {
                k: v
                for k, v in bq.items()
                if k not in ("source_project_id", "project", "dataset", "location")
            }
            if extra_bq:
                out.setdefault("extra", {})
                out["extra"].update({"bigquery": extra_bq})

    # Preserve schedules/incident_grouping under `extra`.
    for k in ("schedules", "incident_grouping"):
        if k in spec:
            out.setdefault("extra", {})
            out["extra"].update({k: spec.get(k)})

    return {k: v for k, v in out.items() if v is not None}


def _convert_table(legacy_table_path: Path, connection_name: str) -> Optional[Tuple[Path, Dict[str, Any]]]:
    data = _read_yaml(legacy_table_path)
    if not isinstance(data, dict):
        return None

    spec = data.get("spec")
    if not isinstance(spec, dict):
        return None

    schema, table = _infer_schema_table_from_legacy_filename(legacy_table_path)

    out_table: Dict[str, Any] = {
        "spec_type": "table",
        "connection": connection_name,
        "schema": schema,
        "schema_name": schema,
        "table_name": table,
        "checks": _legacy_checks_to_python_checks(spec),
        "columns": {},
    }

    if "incremental_time_window" in spec:
        out_table["incremental_time_window"] = spec.get("incremental_time_window")

    legacy_cols = spec.get("columns")
    if isinstance(legacy_cols, dict):
        for col_name, col_spec_any in legacy_cols.items():
            if not isinstance(col_spec_any, dict):
                continue

            col_out: Dict[str, Any] = {}

            if isinstance(col_spec_any.get("type_snapshot"), dict):
                col_out["type_snapshot"] = col_spec_any.get("type_snapshot")
                ts = col_spec_any.get("type_snapshot") or {}
                if isinstance(ts, dict) and ts.get("column_type"):
                    # checks_engine looks for `type`/`data_type`.
                    col_out["data_type"] = ts.get("column_type")

            col_checks = _legacy_checks_to_python_checks(col_spec_any)
            if col_checks:
                col_out["checks"] = col_checks

            extra = {
                k: v
                for k, v in col_spec_any.items()
                if k
                not in (
                    "type_snapshot",
                    "monitoring_checks",
                    "partitioned_checks",
                    "profiling_checks",
                )
            }
            if extra:
                col_out["extra"] = extra

            out_table["columns"][col_name] = col_out

    rel_out_path = Path("sources") / connection_name / schema / f"{table}.yaml"
    return rel_out_path, out_table


@dataclass
class ConvertStats:
    patterns_converted: int = 0
    connections_converted: int = 0
    tables_converted: int = 0
    defaults_written: bool = False


def convert_legacy_userhome(
    legacy_root: Path,
    output_userhome: Path,
    *,
    include_patterns: bool,
    include_settings: bool,
    include_sources: bool,
    dry_run: bool,
) -> ConvertStats:
    stats = ConvertStats()

    legacy_root = legacy_root.resolve()
    output_userhome = output_userhome.resolve()

    if not legacy_root.exists():
        raise FileNotFoundError(f"Input path not found: {legacy_root}")

    # settings/defaultwebhooks.dqowebhooks.yaml -> settings/defaults.yaml
    if include_settings:
        legacy_webhooks = legacy_root / "settings" / "defaultwebhooks.dqowebhooks.yaml"
        webhooks_block = _convert_default_webhooks(legacy_webhooks)
        if webhooks_block:
            defaults_path = output_userhome / "settings" / "defaults.yaml"
            if not dry_run:
                existing = _read_yaml(defaults_path)
                existing = existing if isinstance(existing, dict) else {}
                existing["webhooks"] = webhooks_block
                _write_yaml(defaults_path, existing)
            stats.defaults_written = True

    # patterns/*.dqotablepattern.yaml -> policies/table_policies.yaml
    if include_patterns:
        table_policies: List[Dict[str, Any]] = []
        column_policies: List[Dict[str, Any]] = []

        patterns_dir = legacy_root / "patterns"
        if patterns_dir.exists():
            for p in sorted(patterns_dir.glob("*.dqotablepattern.yaml")):
                policy = _convert_pattern_to_policy(p)
                if policy:
                    table_policies.append(policy)
            for p in sorted(patterns_dir.glob("*.dqocolumnpattern.yaml")):
                policy = _convert_pattern_to_policy(p)
                if policy:
                    column_policies.append(policy)

        if table_policies:
            out_path = output_userhome / "policies" / "table_policies.yaml"
            if not dry_run:
                _write_yaml(out_path, {"policies": table_policies})
            stats.patterns_converted += len(table_policies)

        if column_policies:
            out_path = output_userhome / "policies" / "column_policies.yaml"
            if not dry_run:
                _write_yaml(out_path, {"policies": column_policies})
            stats.patterns_converted += len(column_policies)

    # sources/ conversion
    if include_sources:
        connections: List[Dict[str, Any]] = []
        sources_root = legacy_root / "sources"
        if sources_root.exists():
            for conn_dir in sorted([p for p in sources_root.iterdir() if p.is_dir()]):
                conn_name = conn_dir.name

                legacy_conn_path = conn_dir / "connection.dqoconnection.yaml"
                if legacy_conn_path.exists():
                    c = _convert_connection(legacy_conn_path)
                    if c:
                        connections.append(c)
                        stats.connections_converted += 1

                for legacy_tbl_path in sorted(conn_dir.glob("*.dqotable.yaml")):
                    converted = _convert_table(legacy_tbl_path, conn_name)
                    if not converted:
                        continue
                    rel_out_path, tbl_spec = converted
                    if not dry_run:
                        _write_yaml(output_userhome / rel_out_path, tbl_spec)
                    stats.tables_converted += 1

        if connections:
            out_path = output_userhome / "connections.yaml"
            if not dry_run:
                _write_yaml(out_path, {"connections": connections})

    return stats


def _find_legacy_userhomes(examples_root: Path) -> List[Path]:
    """Find folders that look like a legacy example USERHOME (marker file present)."""

    roots: List[Path] = []
    for p in examples_root.rglob(".DQO_USER_HOME"):
        if p.is_file():
            roots.append(p.parent)
    return sorted(set(roots))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="convert_examples",
        description="Convert legacy (Java-layout) DQOps example USERHOME folders into dqops_py USERHOME layout.",
    )

    parser.add_argument(
        "--input",
        required=True,
        help=(
            "Path to a legacy example USERHOME folder (one that contains sources/, patterns/, settings/) "
            "or 'examples' to batch-convert discovered .DQO_USER_HOME folders."
        ),
    )
    parser.add_argument(
        "--output",
        required=False,
        help=(
            "Output USERHOME directory. For batch mode, this is used as a base directory and a subfolder per example is created. "
            "If omitted for single conversion, defaults to <input>/python_userhome."
        ),
    )

    parser.add_argument("--include-patterns", action="store_true", default=True)
    parser.add_argument("--include-settings", action="store_true", default=True)
    parser.add_argument("--include-sources", action="store_true", default=False)
    parser.add_argument("--dry-run", action="store_true", default=False)

    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else None

    # Batch mode: --input examples
    if input_path.name == "examples" and input_path.exists() and input_path.is_dir():
        legacy_roots = _find_legacy_userhomes(input_path)
        if not legacy_roots:
            print("No legacy USERHOME folders found under examples/ (no .DQO_USER_HOME markers)")
            return 2

        base_out = output_path or (input_path / "python_userhomes")
        for legacy_root in legacy_roots:
            rel = legacy_root.relative_to(input_path)
            out = base_out / rel
            stats = convert_legacy_userhome(
                legacy_root,
                out,
                include_patterns=bool(args.include_patterns),
                include_settings=bool(args.include_settings),
                include_sources=bool(args.include_sources),
                dry_run=bool(args.dry_run),
            )
            print(
                f"Converted {legacy_root} -> {out} | patterns={stats.patterns_converted}, "
                f"connections={stats.connections_converted}, tables={stats.tables_converted}, defaults={stats.defaults_written}"
            )
        return 0

    # Single conversion
    legacy_root = input_path
    if output_path is None:
        output_path = legacy_root / "python_userhome"

    stats = convert_legacy_userhome(
        legacy_root,
        output_path,
        include_patterns=bool(args.include_patterns),
        include_settings=bool(args.include_settings),
        include_sources=bool(args.include_sources),
        dry_run=bool(args.dry_run),
    )

    print(
        f"Converted {legacy_root} -> {output_path} | patterns={stats.patterns_converted}, "
        f"connections={stats.connections_converted}, tables={stats.tables_converted}, defaults={stats.defaults_written}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

