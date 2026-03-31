# Run DQOps in Docker
This guide shows how to run DQOps as a Docker container for production deployments.

## Overview

DQOps provides a lightweight Python-based Docker image (~450MB) that can run in server mode or interactive shell mode.

!!! note "Recommended for Production"

    Running DQOps as a Docker container is the preferred method for production deployments
    with continuous data quality monitoring.

!!! info "No Java Required"

    The DQOps Docker image is based on Python 3.12-slim. No Java Runtime Environment is included or required.


## Prerequisites

- **Docker** running locally. Follow the instructions to [download and install Docker](https://docs.docker.com/get-docker/).
- A `DQOps User Home` folder for persistent storage of configurations and results.


## Quick Start

### Pull the Docker Image

```bash
# Production image (multi-stage, optimized)
docker pull dqops/dqo:latest

# Or build locally
docker build -t dqops:latest .
```

### Run DQOps Server

```bash
docker run -d \
  --name dqops \
  -p 8888:8888 \
  -v $(pwd)/userhome:/app/userhome \
  dqops/dqo:latest
```

Access the web interface at [http://localhost:8888](http://localhost:8888)


## Docker Run Options

### Server Mode (Recommended)

Run DQOps as a background server with uvicorn:

```bash
docker run -d \
  --name dqops \
  -p 8888:8888 \
  -v /path/to/userhome:/app/userhome \
  -e DQOPS_API_KEY=your-api-key \
  dqops/dqo:latest
```

### Interactive Shell Mode

Run DQOps with CLI access:

```bash
docker run -it \
  -v $(pwd)/userhome:/app/userhome \
  dqops/dqo:latest \
  dqops shell
```

### Development Mode (Fast Build)

Use the fast Dockerfile for development:

```bash
docker build -f Dockerfile-fast -t dqops:dev .
docker run -p 8888:8888 -v $(pwd)/userhome:/app/userhome dqops:dev
```


## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DQOPS_HOST` | `0.0.0.0` | Server bind address |
| `DQOPS_PORT` | `8888` | Server port |
| `DQOPS_USERHOME` | `/app/userhome` | User home directory |
| `DQOPS_HOME` | `/app/home` | Built-in sensors/rules |
| `DQOPS_API_KEY` | (none) | API key for authentication |
| `DQOPS_DB_URL` | `sqlite:///...` | Database connection URL |
| `DQOPS_LOG_LEVEL` | `INFO` | Logging level |
| `DQOPS_MAX_WORKERS` | `8` | Max parallel workers |


## Docker Compose

Create a `docker-compose.yml`:

```yaml
version: "3.9"
services:
  dqops:
    build: .
    # Or use: image: dqops/dqo:latest
    container_name: dqops
    ports:
      - "8888:8888"
    volumes:
      - ./userhome:/app/userhome
    environment:
      - DQOPS_HOST=0.0.0.0
      - DQOPS_PORT=8888
      - DQOPS_API_KEY=${DQOPS_API_KEY:-}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8888/api/v1/healthz"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
```

Start with:

```bash
docker compose up -d
```


## Building Custom Image

### Add Database Connectors

Create a custom `Dockerfile`:

```dockerfile
FROM dqops/dqo:latest

# Install additional database connectors
RUN pip install --no-cache-dir \
    snowflake-connector-python \
    google-cloud-bigquery \
    databricks-sql-connector

# Copy custom configuration
COPY my-connections.yaml /app/userhome/connections.yaml
```

Build and run:

```bash
docker build -t my-dqops:latest .
docker run -p 8888:8888 my-dqops:latest
```


## Volume Mounts

| Container Path | Description |
|----------------|-------------|
| `/app/userhome` | User configuration, connections, results |
| `/app/home` | Built-in sensors, rules (read-only) |


## Health Checks

The container includes a built-in health check:

```bash
# Check health via curl
curl http://localhost:8888/api/v1/healthz

# Expected response
{"status": "healthy", "version": "1.13.2"}

# Check container health status
docker inspect --format='{{.State.Health.Status}}' dqops
```


## Logs

```bash
# View logs
docker logs dqops

# Follow logs
docker logs -f dqops

# Last 100 lines
docker logs --tail 100 dqops
```


## Stopping and Removing

```bash
# Stop
docker stop dqops

# Remove
docker rm dqops

# Stop and remove with Docker Compose
docker compose down

# Remove with volumes
docker compose down -v
```


## Image Comparison

| Image | Size | Use Case |
|-------|------|----------|
| `Dockerfile` (multi-stage) | ~450MB | Production |
| `Dockerfile-fast` | ~500MB | Development |


## What's Next

- [Connect to a data source](../getting-started/add-data-source-connection.md)
- [Configure data quality checks](../dqo-concepts/configuring-data-quality-checks-and-rules.md)
- [Set up scheduled monitoring](../dqo-concepts/data-observability.md)
