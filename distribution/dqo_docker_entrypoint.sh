#!/bin/bash
#
# DQOps Python Docker Entrypoint
#
# Copyright © 2021-Present DQOps (support@dqops.com)
# Licensed under Apache License 2.0
#

set -e

# Default configuration
export DQOPS_HOST="${DQOPS_HOST:-0.0.0.0}"
export DQOPS_PORT="${DQOPS_PORT:-8888}"
export DQOPS_WORKERS="${DQOPS_WORKERS:-4}"

# Signal handling for graceful shutdown
_term() {
  echo "Shutting down DQOps..."
  kill -TERM $child 2>/dev/null
  wait $child
}

trap _term SIGTERM SIGINT

# Start the Python DQOps server
echo "Starting DQOps Python Server on ${DQOPS_HOST}:${DQOPS_PORT}..."

if command -v uvicorn &>/dev/null; then
    uvicorn dqops_py.src.dqops_py.asgi:app \
        --host "${DQOPS_HOST}" \
        --port "${DQOPS_PORT}" \
        --workers "${DQOPS_WORKERS}" &
else
    python -m flask \
        --app dqops_py.src.dqops_py.app:create_app \
        run --host "${DQOPS_HOST}" --port "${DQOPS_PORT}" &
fi

child=$!
wait $child
exit $?
