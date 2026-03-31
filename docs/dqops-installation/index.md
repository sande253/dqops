---
title: DQOps Data Quality Operations Center installation options
---
# DQOps Installation Guide

This guide lists all options for installing DQOps Data Quality Operations Center.

!!! info "Python-Based Installation"

    DQOps is a pure Python application. No Java Runtime Environment (JRE) is required.
    Choose the installation method that best fits your needs.


## Quick Start (pip)

<div class="grid cards grid-columns-150-pct" markdown>

-   :material-language-python:{ .lg .middle } [__Install as a Python package__](install-dqops-using-pip.md)

    ---

    The easiest way to get started. Requires Python 3.9+.
    
    ```bash
    pip install dqops
    dqops server start
    ```
    
    [:octicons-arrow-right-24: Learn how to install via pip](install-dqops-using-pip.md)

</div>


## Production Deployment (Docker)

<div class="grid cards grid-columns-150-pct" markdown>

-   :material-docker:{ .lg .middle } [__Run DQOps as a Docker container__](run-dqops-as-docker-container.md)

    ---

    Recommended for production. Lightweight Python image (~450MB).

    ```bash
    docker pull dqops/dqo-python:latest
    docker run -d -p 8888:8888 \
      -v ./userhome:/app/userhome \
      dqops/dqo-python:latest
    ```

    [:octicons-arrow-right-24: Learn how to run in Docker](run-dqops-as-docker-container.md)

</div>


## Development (GitHub)

<div class="grid cards grid-columns-150-pct" markdown>

-   :material-github:{ .lg .middle } [__Install from GitHub__](install-dqops-from-github.md)

    ---

    Clone the repository for development or contributions.

    ```bash
    git clone https://github.com/dqops/dqo.git
    cd dqo
    pip install -e ".[dev]"
    ```

    [:octicons-arrow-right-24: Learn how to install from source](install-dqops-from-github.md)

</div>


## System Requirements

| Requirement | Minimum | Recommended |
|-------------|---------|-------------|
| Python | 3.9 | 3.11+ |
| Memory | 512 MB | 2 GB+ |
| Disk | 500 MB | 2 GB+ |
| OS | Linux, macOS, Windows | Linux |


## Next Steps

After installation:

1. [Connect to a data source](../getting-started/add-data-source-connection.md)
2. [Run your first checks](../getting-started/review-results-and-run-monitoring-checks.md)
3. [Review results on dashboards](../getting-started/review-results-on-dashboards.md)
