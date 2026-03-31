#!/usr/bin/env bash
# DQOps Python Server Startup Script (Linux/Mac)
# Usage: ./dqops.sh [--host HOST] [--port PORT]

set -e

HOST="${DQOPS_HOST:-0.0.0.0}"
PORT="${DQOPS_PORT:-8888}"
WORKERS="${DQOPS_WORKERS:-1}"
RELOAD="${DQOPS_RELOAD:-true}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="${SCRIPT_DIR}/dqops_py/src:${PYTHONPATH}"

echo "Starting DQOps Python Server on ${HOST}:${PORT} ..."

# Parse args
while [[ $# -gt 0 ]]; do
  case "$1" in
    --host) HOST="$2"; shift 2 ;;
    --port) PORT="$2"; shift 2 ;;
    --workers) WORKERS="$2"; shift 2 ;;
    --no-reload) RELOAD="false"; shift ;;
    *) shift ;;
  esac
done

RELOAD_FLAG=""
if [ "$RELOAD" = "true" ]; then
    RELOAD_FLAG="--reload"
fi

if command -v uvicorn &>/dev/null; then
    uvicorn dqops_py.src.dqops_py.asgi:app \
        --host "${HOST}" \
        --port "${PORT}" \
        --workers "${WORKERS}" \
        ${RELOAD_FLAG}
else
    python -m flask \
        --app dqops_py.src.dqops_py.app:create_app \
        run \
        --host "${HOST}" \
        --port "${PORT}"
fi

