#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# Licensed under Apache License 2.0
#

"""
DQOps Version Information

This file contains version information for the DQOps Python SDK.
"""

VERSION = "1.13.2"
PIP_VERSION = "1.13.2"
GITHUB_RELEASE = f"v{VERSION}"

# Python version requirements
PYTHON_MIN_VERSION = "3.9"
PYTHON_MAX_VERSION = "3.13"


def get_dqo_version():
    """Return version tuple for compatibility."""
    return VERSION, PIP_VERSION, GITHUB_RELEASE
