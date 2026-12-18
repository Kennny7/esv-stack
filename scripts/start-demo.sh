#!/usr/bin/env bash
set -euo pipefail

WITH_UI=0
MODE=""
MILVUS_MODE=""
MILVUS_HOST=""
MILVUS_PORT=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-ui)
      WITH_UI=1
      shift
      ;;
    --mode)
      MODE="$2"
      shift 2
      ;;
    --milvus-mode)
      MILVUS_MODE="$2"
      shift 2
      ;;
    --milvus-host)
      MILVUS_HOST="$2"
      shift 2
      ;;
    --milvus-port)
      MILVUS_PORT="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: ./scripts/start-demo.sh [--with-ui] [--mode local|production] [--milvus-mode off|auto|auto_in_prod] [--milvus-host HOST] [--milvus-port PORT]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_ROOT="$(dirname "$SCRIPT_DIR")"
WORKSPACE_ROOT="$(dirname "$STACK_ROOT")"
LOGS_DIR="${STACK_ROOT}/logs"
PID_FILE="${LOGS_DIR}/demo_pids.tsv"
mkdir -p "$LOGS_DIR"
: > "$PID_FILE"

if [[ -f "${STACK_ROOT}/.env" ]]; then
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    [[ -z "$line" || "$line" == \#* || "$line" != *=* ]] && continue
    key="${line%%=*}"
    val="${line#*=}"
    key="$(echo "$key" | xargs)"
    if [[ -z "${!key:-}" ]]; then
      export "$key=$val"
    fi
  done < "${STACK_ROOT}/.env"
fi

resolve_dir() {
  local env_key="$1" preferred="$2" lower="$3"
  local from_env="${!env_key:-}"
  if [[ -n "$from_env" && -d "${WORKSPACE_ROOT}/${from_env}" ]]; then
    echo "${WORKSPACE_ROOT}/${from_env}"
    return
  fi
  for cand in "$preferred" "$lower"; do
    if [[ -d "${WORKSPACE_ROOT}/${cand}" ]]; then
      echo "${WORKSPACE_ROOT}/${cand}"
      return
    fi
  done
  echo "ERROR: Could not locate sibling repository '${preferred}' in ${WORKSPACE_ROOT}." >&2
  exit 1
}

EVALGRID_DIR_PATH="$(resolve_dir EVALGRID_DIR EvalGrid evalgrid)"
SCHEMAPULSE_DIR_PATH="$(resolve_dir SCHEMAPULSE_DIR SchemaPulse schemapulse)"
VERILOOP_DIR_PATH="$(resolve_dir VERILOOP_DIR VeriLoop veriloop)"

EFF_MODE="${MODE:-${ESV_BACKEND_MODE:-local}}"
EFF_MILVUS_MODE="${MILVUS_MODE:-${MILVUS_MODE:-}}"
if [[ -z "$EFF_MILVUS_MODE" ]]; then
  if [[ "$EFF_MODE" == "production" ]]; then
    EFF_MILVUS_MODE="auto_in_prod"
  else
    EFF_MILVUS_MODE="off"
  fi
fi
EFF_MILVUS_HOST="${MILVUS_HOST:-${MILVUS_HOST:-127.0.0.1}}"
EFF_MILVUS_PORT="${MILVUS_PORT:-${MILVUS_PORT:-19530}}"

echo "Starting ESV Stack services (mode=${EFF_MODE}, milvus=${EFF_MILVUS_MODE})..."

start_bg() {
  local name="$1" workdir="$2" logfile="$3"
  shift 3
  (
    cd "$workdir"
    nohup "$@" >"$logfile" 2>"${logfile}.err" &
    echo -e "${name}\t$!" >> "$PID_FILE"
  )
}

(
  export SCHEMAPULSE_BACKEND_MODE="$EFF_MODE"
  export MILVUS_MODE="$EFF_MILVUS_MODE"
  export MILVUS_HOST="$EFF_MILVUS_HOST"
  export MILVUS_PORT="$EFF_MILVUS_PORT"
  start_bg "SchemaPulse-API" "$SCHEMAPULSE_DIR_PATH" "${LOGS_DIR}/schemapulse-api.log" \
    uv run schemapulse serve --host 127.0.0.1 --port 28000
)

(
  export EVALGRID_BACKEND_MODE="$EFF_MODE"
  export MILVUS_MODE="$EFF_MILVUS_MODE"
  export MILVUS_HOST="$EFF_MILVUS_HOST"
  export MILVUS_PORT="$EFF_MILVUS_PORT"
  start_bg "EvalGrid-API" "$EVALGRID_DIR_PATH" "${LOGS_DIR}/evalgrid-api.log" \
    uv run evalgrid serve --host 127.0.0.1 --port 38000
)

(
  export VERILOOP_BACKEND_MODE="$EFF_MODE"
  export MILVUS_MODE="$EFF_MILVUS_MODE"
  export MILVUS_HOST="$EFF_MILVUS_HOST"
  export MILVUS_PORT="$EFF_MILVUS_PORT"
  export SCHEMAPULSE_ENABLED="true"
  export SCHEMAPULSE_BASE_URL="http://127.0.0.1:28000"
  export EVALGRID_EMIT_TELEMETRY="true"
  export EVALGRID_BASE_URL="http://127.0.0.1:38000"
  start_bg "VeriLoop-API" "$VERILOOP_DIR_PATH" "${LOGS_DIR}/veriloop-api.log" \
    uv run veriloop serve --host 127.0.0.1 --port 18000
)

if [[ "$WITH_UI" -eq 1 ]]; then
  echo "Starting Angular dashboards on :14200, :24200, :34200..."
  start_bg "VeriLoop-UI" "${VERILOOP_DIR_PATH}/frontend" "${LOGS_DIR}/veriloop-ui.log" \
    npx ng serve --proxy-config proxy.conf.json --port 14200
  start_bg "SchemaPulse-UI" "${SCHEMAPULSE_DIR_PATH}/frontend" "${LOGS_DIR}/schemapulse-ui.log" \
    npx ng serve --proxy-config proxy.conf.json --port 24200
  start_bg "EvalGrid-UI" "${EVALGRID_DIR_PATH}/frontend" "${LOGS_DIR}/evalgrid-ui.log" \
    npx ng serve --proxy-config proxy.conf.json --port 34200
fi

wait_url() {
  local label="$1" url="$2" timeout_sec="$3"
  local elapsed=0
  while (( elapsed < timeout_sec )); do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      echo "  [READY] ${label} -> ${url}"
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  echo "  [TIMEOUT] ${label} did not respond at ${url} (check ${LOGS_DIR})"
}

wait_url "SchemaPulse (S)" "http://127.0.0.1:28000/ready" 90
wait_url "EvalGrid (E)"    "http://127.0.0.1:38000/ready" 90
wait_url "VeriLoop (V)"    "http://127.0.0.1:18000/ready" 120

echo ""
echo "================================================================="
echo "  ESV STACK DEMO ENVIRONMENT IS LIVE"
echo "================================================================="
echo "  EvalGrid (E)     API: http://127.0.0.1:38000/docs"
echo "  SchemaPulse (S)  API: http://127.0.0.1:28000/docs"
echo "  VeriLoop (V)     API: http://127.0.0.1:18000/docs"
echo ""
echo "  Run demo:     ../evalgrid/.venv/bin/python ./scripts/run_full_demo.py --step"
echo "  Reset state:  ./scripts/reset-demo.sh --soft"
echo "  Stop stack:   ./scripts/stop-demo.sh"
echo "================================================================="
