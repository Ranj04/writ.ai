#!/usr/bin/env bash
set -euo pipefail
# Local development entry point: an unset WRITAI_ENV means production in config.py,
# and this fills in development only when WRITAI_ENV is not set in the shell or .env.
export WRITAI_DEFAULT_ENV="${WRITAI_DEFAULT_ENV:-development}"

PYTHON_BIN="${PYTHON_BIN:-python3}"

PYTHONPATH=backend "$PYTHON_BIN" -m uvicorn writai.services.authority_api:app --port 8001 &
AUTH_PID=$!
PYTHONPATH=backend "$PYTHON_BIN" -m uvicorn writai.services.agent_api:app --port 8002 &
AGENT_PID=$!
PYTHONPATH=backend "$PYTHON_BIN" -m uvicorn writai.services.executor_api:app --port 8003 &
EXECUTOR_PID=$!

cleanup() {
  kill "$AUTH_PID" "$AGENT_PID" "$EXECUTOR_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
wait
