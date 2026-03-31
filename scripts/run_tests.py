import subprocess, sys, os
os.chdir(r"C:\Users\T9813VJ\PycharmProjects\myprojects\dqo")
r = subprocess.run(
    [r".venv\Scripts\python.exe", "-m", "pytest",
     r"distribution\python\tests", "-q", "--tb=short"],
    capture_output=True, text=True
)
out = open("pytest_out.txt", "w", encoding="utf-8")
out.write(r.stdout)
out.write(r.stderr)
out.close()
sys.exit(r.returncode)

