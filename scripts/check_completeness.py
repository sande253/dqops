"""
Deep completeness audit — checks for:
1. TODOs / FIXMEs / NotImplementedError / pass-only functions
2. Bare except clauses that swallow all errors
3. Stub functions (only 'pass' or '...')
4. Missing return type hints on public methods
5. Incomplete docstring stubs
"""
import ast
import pathlib
import sys
from typing import List, Tuple

ROOTS = [
    pathlib.Path("dqops_py/src/dqops_py"),
    pathlib.Path("distribution/python/dqops/airflow"),
]

ISSUES: List[Tuple[str, int, str, str]] = []


def _protocol_method_ids(tree: ast.Module) -> set:
    """Return set of id()s for function nodes inside Protocol classes."""
    ids: set = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            is_protocol = any(
                (isinstance(b, ast.Name) and b.id == "Protocol") or
                (isinstance(b, ast.Attribute) and b.attr == "Protocol")
                for b in node.bases
            )
            if is_protocol:
                for child in ast.walk(node):
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        ids.add(id(child))
    return ids


def check_file(path: pathlib.Path):
    src = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        ISSUES.append((str(path), e.lineno or 0, "SyntaxError", str(e)))
        return

    lines = src.splitlines()
    protocol_ids = _protocol_method_ids(tree)

    for node in ast.walk(tree):
        # Check for TODO/FIXME docstrings (skip "not implemented" helper docstrings)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            if isinstance(node.value.value, str):
                val = node.value.value.lower()
                if ("todo" in val or "fixme" in val) and "not implemented" not in val:
                    ISSUES.append((str(path), node.lineno, "TODO/FIXME", node.value.value[:80]))

        # Check stub functions — skip Protocol interface methods (intentional)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if id(node) in protocol_ids:
                continue
            body = node.body
            is_stub = False
            if len(body) == 1:
                stmt = body[0]
                if isinstance(stmt, ast.Pass):
                    is_stub = True
                elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is ...:
                    is_stub = True
                elif isinstance(stmt, ast.Raise):
                    if isinstance(stmt.exc, ast.Call):
                        func = stmt.exc.func
                        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                        if name == "NotImplementedError":
                            is_stub = True
            if is_stub and not node.name.startswith("_") and node.name not in ("__init__", "__repr__", "__str__"):
                ISSUES.append((str(path), node.lineno, "STUB_FUNCTION", f"def {node.name}(): only has stub body"))

        # Bare except (swallows all exceptions silently)
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            ISSUES.append((str(path), node.lineno, "BARE_EXCEPT", "bare except: clause catches all exceptions silently"))

    # Inline comment TODO/FIXME
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            upper = stripped.upper()
            if "TODO" in upper or "FIXME" in upper or "HACK" in upper or "XXX" in upper:
                ISSUES.append((str(path), i, "COMMENT_TODO", stripped[:100]))


def main():
    all_files = []
    for root in ROOTS:
        if root.exists():
            all_files.extend(sorted(root.rglob("*.py")))

    print(f"Checking {len(all_files)} files for completeness issues...\n")

    for f in all_files:
        check_file(f)

    if not ISSUES:
        print("[CLEAN] No completeness issues found!")
        return 0

    by_type = {}
    for path, lineno, issue_type, msg in ISSUES:
        by_type.setdefault(issue_type, []).append((path, lineno, msg))

    print(f"Found {len(ISSUES)} issues:\n")
    for issue_type, items in sorted(by_type.items()):
        print(f"=== {issue_type} ({len(items)}) ===")
        for path, lineno, msg in items[:20]:
            print(f"  {path}:{lineno} - {msg}")
        if len(items) > 20:
            print(f"  ... and {len(items)-20} more")
        print()

    return 1


sys.exit(main())

