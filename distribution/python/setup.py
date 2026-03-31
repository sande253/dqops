#!/usr/bin/env python3
#
# Copyright © 2021-Present DQOps, Documati sp. z o.o. (support@dqops.com)
#
# Licensed under Apache License 2.0
#

"""
DQOps Python SDK Setup Script

This is a compatibility shim for older pip versions.
Modern installations should use pyproject.toml directly.
"""

from setuptools import setup, find_packages
import os
import sys

# Load version
VERSION = "1.13.2"
try:
    exec(open('dqops/version.py').read())
except IOError:
    pass

# Read README for long description
long_description = ""
if os.path.exists("README.md"):
    with open("README.md", "r", encoding="utf-8") as f:
        long_description = f.read()

setup(
    name="dqops",
    version=VERSION,
    description="DQOps Data Quality Operations Center - Python Client SDK",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="DQOps Team",
    author_email="support@dqops.com",
    url="https://github.com/dqops/dqo",
    license="Apache-2.0",
    packages=find_packages(exclude=["tests", "tests.*", "docs", "examples"]),
    package_data={
        "dqops": ["py.typed"],
    },
    python_requires=">=3.9",
    install_requires=[
        "httpx>=0.24.0,<0.28.0",
        "attrs>=21.3.0",
        "python-dateutil>=2.8.0",
        "click>=8.0.0",
    ],
    extras_require={
        "airflow": ["apache-airflow>=2.5.0"],
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "pytest-cov>=4.0.0",
            "black>=23.0.0",
            "isort>=5.12.0",
            "mypy>=1.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "dqops-client=dqops.cli.client_cli:cli",
        ],
    },
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: Apache Software License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Quality Assurance",
    ],
    keywords="data-quality dqops airflow data-observability",
)
