"""Run syntax check and write results to a file."""
import ast
import os
import sys

output_lines = []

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
                output_lines.append(f"OK  {path}")
            except SyntaxError as e:
                errors.append(f"SYNTAX  {path}  line {e.lineno}: {e.msg}")
                output_lines.append(f"ERR {path}  line {e.lineno}: {e.msg}")
            except Exception as e:
                errors.append(f"ERROR   {path}: {e}")
                output_lines.append(f"ERR {path}: {e}")
    return ok_count, errors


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
        output_lines.append(f"[{d}]  {n} files OK,  {len(errs)} errors")
    else:
        output_lines.append(f"[SKIP] {d} (not found)")

output_lines.append(f"\nTotal: {total_ok} files OK,  {len(total_errors)} errors")
if total_errors:
    output_lines.append("\n=== ERRORS ===")
    for e in total_errors:
        output_lines.append(e)
    output_lines.append("\nFAILED")
else:
    output_lines.append("All files passed syntax check.")
    output_lines.append("PASSED")

result_text = "\n".join(output_lines)
print(result_text)
with open("syntax_result.txt", "w", encoding="utf-8") as f:
    f.write(result_text)
sys.exit(1 if total_errors else 0)

