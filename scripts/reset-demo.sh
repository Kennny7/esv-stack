#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_ROOT="$(dirname "$SCRIPT_DIR")"
WORKSPACE_ROOT="$(dirname "$STACK_ROOT")"

if [[ -x "${WORKSPACE_ROOT}/EvalGrid/.venv/bin/python" ]]; then
  PY="${WORKSPACE_ROOT}/EvalGrid/.venv/bin/python"
elif [[ -x "${WORKSPACE_ROOT}/evalgrid/.venv/bin/python" ]]; then
  PY="${WORKSPACE_ROOT}/evalgrid/.venv/bin/python"
else
  PY="python3"
fi

exec "$PY" "${SCRIPT_DIR}/reset_demo.py" "$@"
