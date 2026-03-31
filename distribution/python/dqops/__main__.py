#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# Licensed under Apache License 2.0
#

"""
DQOps Python Package Entry Point

Usage:
    python -m dqops              # Start DQOps server
    python -m dqops --help       # Show help
    python -m dqops --version    # Show version
"""

import sys

if __name__ == "__main__":
    # Check for special commands
    if "--version" in sys.argv or "-v" in sys.argv:
        from dqops.install import get_version

        print(f"DQOps Python SDK v{get_version()}")
        sys.exit(0)

    if "--check" in sys.argv:
        from dqops.install import print_installation_status

        print_installation_status()
        sys.exit(0)

    # Default: start the server
    from dqops.startdqo import main as start_main

    sys.exit(start_main())
