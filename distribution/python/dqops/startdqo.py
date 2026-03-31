#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# Licensed under Apache License 2.0
#

"""
DQOps Python Server Launcher

This module provides a simple way to start the DQOps Python server
from the command line or as a module.
"""

import os
import sys
import subprocess
from typing import Optional, List


def get_version() -> str:
    """Get DQOps version from version.py."""
    try:
        version_file = os.path.join(os.path.dirname(__file__), "version.py")
        with open(version_file) as f:
            for line in f:
                if line.startswith("VERSION"):
                    return line.split("=")[1].strip().strip('"\'')
    except Exception:
        pass
    return "unknown"


def find_dqops_py() -> Optional[str]:
    """Find the dqops_py package directory."""
    # Check if running from installed package
    try:
        import dqops_py
        return os.path.dirname(dqops_py.__file__)
    except ImportError:
        pass

    # Check relative paths from distribution
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

    candidates = [
        os.path.join(base_dir, "dqops_py", "src"),
        os.path.join(base_dir, "src"),
    ]

    for path in candidates:
        if os.path.exists(os.path.join(path, "dqops_py", "app.py")):
            return path

    return None


def main(args: Optional[List[str]] = None) -> int:
    """
    Start the DQOps Python server.

    Args:
        args: Command line arguments (optional)

    Returns:
        Exit code (0 for success)
    """
    if args is None:
        args = sys.argv[1:]

    # Parse simple arguments
    host = os.environ.get("DQOPS_HOST", "0.0.0.0")
    port = os.environ.get("DQOPS_PORT", "8888")

    for i, arg in enumerate(args):
        if arg in ("--host", "-h") and i + 1 < len(args):
            host = args[i + 1]
        elif arg in ("--port", "-p") and i + 1 < len(args):
            port = args[i + 1]

    print(f"Starting DQOps Python Server v{get_version()}")
    print(f"Server: http://{host}:{port}")
    print()

    # Find dqops_py
    dqops_py_path = find_dqops_py()
    if dqops_py_path:
        sys.path.insert(0, dqops_py_path)

    # Try uvicorn first
    try:
        import uvicorn
        uvicorn.run(
            "dqops_py.asgi:app",
            host=host,
            port=int(port),
            reload=False,
        )
        return 0
    except ImportError:
        pass

    # Fall back to Flask dev server
    try:
        os.environ["FLASK_APP"] = "dqops_py.app:create_app"
        cmd = [
            sys.executable, "-m", "flask",
            "run",
            "--host", host,
            "--port", port,
        ]
        return subprocess.call(cmd)
    except Exception as e:
        print(f"Error starting server: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
