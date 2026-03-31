"""Audit all connector files for required method implementations."""
import ast
import os
import sys

# Force UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

REQUIRED_METHODS = [
    "table_exists",
    "count_rows",
    "duplicates_percent",
    "accepted_values_invalid_percent",
    "regex_invalid_percent",
    "column_exists",
    "null_percent",
    "value_out_of_range_percent",
    "max_timestamp_age_hours",
    "list_columns",
    "column_stats",
]

connector_dir = os.path.join(
    os.path.dirname(__file__), "src", "dqops_py", "connectors"
)

results = {}
for fname in sorted(os.listdir(connector_dir)):
    if fname.startswith("_") or not fname.endswith(".py"):
        continue
    fpath = os.path.join(connector_dir, fname)
    with open(fpath, encoding="utf-8") as f:
        src = f.read()
    tree = ast.parse(src)
    # collect all method/function defs
    methods = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.add(node.name)
    missing = [m for m in REQUIRED_METHODS if m not in methods]
    results[fname] = {"methods": methods, "missing": missing}

print(f"{'File':<35} {'Lines':>5} {'Methods Found':>5} {'Missing'}")
print("-" * 90)
all_ok = True
for fname, info in results.items():
    fpath = os.path.join(connector_dir, fname)
    with open(fpath, encoding="utf-8") as f:
        lines = f.readlines()
    n = len(lines)
    miss = info["missing"]
    status = "✅" if not miss else "❌ MISSING: " + ", ".join(miss)
    print(f"{fname:<35} {n:>5} {len(info['methods']):>5}    {status}")
    if miss:
        all_ok = False

print()
print("=" * 90)
if all_ok:
    print("✅ ALL CONNECTORS FULLY IMPLEMENT the required interface.")
else:
    print("❌ Some connectors have missing methods — see above.")
print("=" * 90)

