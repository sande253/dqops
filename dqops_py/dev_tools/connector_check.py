import ast
import os

REQUIRED = [
    "table_exists", "count_rows", "duplicates_percent",
    "accepted_values_invalid_percent", "regex_invalid_percent",
    "column_exists", "null_percent", "value_out_of_range_percent",
    "max_timestamp_age_hours", "list_columns", "column_stats",
]

d = os.path.join(os.path.dirname(__file__), "src", "dqops_py", "connectors")
all_ok = True
rows = []
for f in sorted(os.listdir(d)):
    if f.startswith("_") or not f.endswith(".py"):
        continue
    p = os.path.join(d, f)
    src = open(p, encoding="utf-8").read()
    tree = ast.parse(src)
    meths = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    miss = [m for m in REQUIRED if m not in meths]
    lines = len(src.splitlines())
    status = "OK" if not miss else "MISSING:" + ",".join(miss)
    rows.append((f, lines, len(meths), status))
    if miss:
        all_ok = False

print(f"{'Connector':<30} {'Lines':>6} {'Methods':>8}  Status")
print("-" * 80)
for f, lines, nm, status in rows:
    print(f"{f:<30} {lines:>6} {nm:>8}  {status}")
print()
print("RESULT:", "ALL OK - 100% implemented" if all_ok else "GAPS FOUND - see MISSING above")

