"""Syntax check all Python files in dqops_py/src and distribution/python."""
import ast
import os
import sys


def check_dir(base_dir):
    errors = []
    ok_count = 0
    for root, dirs, files in os.walk(base_dir):
        dirs[:] = [d for d in dirs if d not in ["__pycache__", ".pytest_cache"]]
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            path = os.path.join(root, fname)
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    source = fh.read()
                ast.parse(source, filename=path)
                ok_count += 1
            except SyntaxError as e:
                errors.append(f"SYNTAX  {path}  line {e.lineno}: {e.msg}")
            except Exception as e:
                errors.append(f"ERROR   {path}: {e}")
    return ok_count, errors


if __name__ == "__main__":
    dirs_to_check = [
        "src/dqops_py",
        "../distribution/python/dqops",
        "tests",
    ]
    total_ok = 0
    total_errors = []
    for d in dirs_to_check:
        if os.path.isdir(d):
            n, errs = check_dir(d)
            total_ok += n
            total_errors.extend(errs)
            print(f"[{d}]  {n} files OK,  {len(errs)} errors")
        else:
            print(f"[SKIP] {d} (not found)")

    print(f"\nTotal: {total_ok} files OK,  {len(total_errors)} errors")
    if total_errors:
        print("\n=== ERRORS ===")
        for e in total_errors:
            print(e)
        sys.exit(1)
    else:
        print("All files passed syntax check.")

