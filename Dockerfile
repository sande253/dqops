# ──────────────────────────────────────────────────────────────────────────────
# DQOps Python — Multi-stage Docker build
# Replaces the original Java/Maven Dockerfile
# ──────────────────────────────────────────────────────────────────────────────

# Stage 1: Build / install dependencies
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency specs first (cache layer)
COPY requirements.txt ./
COPY dqops_py/src/dqops_py/ ./dqops_py/src/dqops_py/
COPY pyproject.toml ./

RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Stage 2: Runtime image
FROM python:3.12-slim AS runtime

WORKDIR /app

# Runtime system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application source
COPY dqops_py/ ./dqops_py/
COPY distribution/python/ ./distribution/python/
COPY home/ ./home/
COPY VERSION ./

# Create userhome directory (will be mounted in production)
RUN mkdir -p ./userhome

# Environment defaults
ENV DQOPS_HOST=0.0.0.0 \
    DQOPS_PORT=8888 \
    DQOPS_USERHOME=/app/userhome \
    DQOPS_HOME=/app/home \
    DQOPS_DB_URL=sqlite:////app/userhome/dqops.db \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/dqops_py/src:/app

EXPOSE 8888

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8888/api/v1/healthz || exit 1

# Use uvicorn for production; falls back to Flask dev server
CMD ["uvicorn", "dqops_py.src.dqops_py.asgi:app", \
     "--host", "0.0.0.0", "--port", "8888", "--workers", "2"]
