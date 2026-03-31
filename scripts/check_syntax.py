import py_compile
import pathlib
import sys

root = pathlib.Path("dqops_py/src/dqops_py")
files = sorted(root.rglob("*.py"))
errors = []
ok = []

for f in files:
    try:
        py_compile.compile(str(f), doraise=True)
        ok.append(str(f))
    except py_compile.PyCompileError as e:
        errors.append((str(f), str(e)))

print(f"\n=== SYNTAX CHECK RESULTS ===")
print(f"Files checked: {len(files)}")
print(f"OK: {len(ok)}")
print(f"ERRORS: {len(errors)}")

if errors:
    print("\n--- ERRORS ---")
    for f, e in errors:
        print(f"FAIL: {f}")
        print(f"  {e}")
else:
    print("\nAll files passed syntax check!")

# Also check distribution/python
dist_root = pathlib.Path("distribution/python/dqops")
if dist_root.exists():
    dist_files = sorted(dist_root.rglob("*.py"))
    dist_errors = []
    for f in dist_files:
        try:
            py_compile.compile(str(f), doraise=True)
        except py_compile.PyCompileError as e:
            dist_errors.append((str(f), str(e)))
    print(f"\n=== distribution/python check ===")
    print(f"Files: {len(dist_files)}, Errors: {len(dist_errors)}")
    for f, e in dist_errors:
        print(f"FAIL: {f}\n  {e}")

