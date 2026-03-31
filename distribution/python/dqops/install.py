#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# Licensed under Apache License 2.0
#

"""
DQOps Python Installation Utilities

This module provides installation and setup utilities for the DQOps Python SDK.
No Java dependencies are required.
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import Optional, List


def get_version() -> str:
    """Get DQOps version."""
    try:
        version_file = Path(__file__).parent / "version.py"
        if version_file.exists():
            content = version_file.read_text()
            for line in content.splitlines():
                if line.startswith("VERSION"):
                    return line.split("=")[1].strip().strip('"\'')
    except Exception:
        pass
    return "unknown"


def check_python_version() -> bool:
    """Check if Python version meets requirements."""
    required = (3, 9)
    current = sys.version_info[:2]
    return current >= required


def check_dependencies() -> List[str]:
    """Check which required dependencies are missing."""
    required = ["httpx", "attrs", "click", "python-dateutil"]
    missing = []

    for pkg in required:
        try:
            __import__(pkg.replace("-", "_"))
        except ImportError:
            missing.append(pkg)

    return missing


def install_dependencies(packages: Optional[List[str]] = None) -> bool:
    """
    Install required dependencies.

    Args:
        packages: List of packages to install. If None, installs all missing.

    Returns:
        True if successful
    """
    if packages is None:
        packages = check_dependencies()

    if not packages:
        return True

    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "--quiet"
        ] + packages)
        return True
    except subprocess.CalledProcessError:
        return False


def setup_userhome(path: Optional[str] = None) -> Path:
    """
    Setup the DQOps user home directory.

    Args:
        path: Custom path for USERHOME. If None, uses default.

    Returns:
        Path to the USERHOME directory
    """
    if path:
        userhome = Path(path)
    elif os.environ.get("DQOPS_USERHOME"):
        userhome = Path(os.environ["DQOPS_USERHOME"])
    else:
        userhome = Path.home() / ".dqops"

    # Create directory structure
    userhome.mkdir(parents=True, exist_ok=True)
    (userhome / "connections.yaml").touch(exist_ok=True)

    subdirs = ["checks", "policies", "sources", "settings", ".data", ".logs"]
    for subdir in subdirs:
        (userhome / subdir).mkdir(exist_ok=True)

    return userhome


def verify_installation() -> dict:
    """
    Verify the DQOps installation.

    Returns:
        Dictionary with verification results
    """
    results = {
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "python_ok": check_python_version(),
        "missing_deps": check_dependencies(),
        "dqops_version": get_version(),
    }

    # Check if dqops_py is importable
    try:
        import dqops_py
        results["dqops_py_available"] = True
    except ImportError:
        results["dqops_py_available"] = False

    # Check if server modules are available
    try:
        from dqops_py.app import create_app
        results["server_available"] = True
    except ImportError:
        results["server_available"] = False

    return results


def print_installation_status():
    """Print installation status to console."""
    status = verify_installation()

    print("DQOps Installation Status")
    print("=" * 50)
    print(f"DQOps Version:    {status['dqops_version']}")
    print(f"Python Version:   {status['python_version']} {'✓' if status['python_ok'] else '✗ (requires 3.9+)'}")

    if status['missing_deps']:
        print(f"Missing Deps:     {', '.join(status['missing_deps'])}")
    else:
        print("Dependencies:     All installed ✓")

    print(f"DQOps Core:       {'Available ✓' if status['dqops_py_available'] else 'Not installed'}")
    print(f"Server Module:    {'Available ✓' if status['server_available'] else 'Not available'}")


if __name__ == "__main__":
    print_installation_status()

