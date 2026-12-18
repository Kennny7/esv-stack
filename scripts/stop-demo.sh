#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_ROOT="$(dirname "$SCRIPT_DIR")"
PID_FILE="${STACK_ROOT}/logs/demo_pids.tsv"

if [[ -f "$PID_FILE" ]]; then
  while IFS=$'\t' read -r name pid; do
    if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
      echo "Stopping ${name} (PID ${pid})..."
      kill "$pid" 2>/dev/null || true
    fi
  done < "$PID_FILE"
  sleep 0.5
  while IFS=$'\t' read -r name pid; do
    if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
  done < "$PID_FILE"
  rm -f "$PID_FILE"
fi

echo "All ESV Stack demo processes stopped."
