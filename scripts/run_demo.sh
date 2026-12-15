#!/usr/bin/env bash
set -euo pipefail
# Local development entry point: an unset WRITAI_ENV means production in config.py,
# and this fills in development only when WRITAI_ENV is not set in the shell or .env.
export WRITAI_DEFAULT_ENV="${WRITAI_DEFAULT_ENV:-development}"
PYTHONPATH=backend "${PYTHON_BIN:-python3}" -m writai.demo
