#!/usr/bin/env bash
set -euo pipefail

ORG="${ESV_GITHUB_ORG:-Kennny7}"
SKIP_INSTALL=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --org)
      ORG="$2"
      shift 2
      ;;
    --skip-install)
      SKIP_INSTALL=1
      shift
      ;;
    -h|--help)
      echo "Usage: ./scripts/clone-stack.sh [--org <github-owner>] [--skip-install]"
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

echo "Cloning ESV Stack sibling repositories into ${WORKSPACE_ROOT}..."

for entry in "evalgrid:EvalGrid" "schemapulse:SchemaPulse" "veriloop:VeriLoop"; do
  repo="${entry%%:*}"
  preferred="${entry##*:}"
  if [[ -d "${WORKSPACE_ROOT}/${preferred}" ]]; then
    target="${WORKSPACE_ROOT}/${preferred}"
  elif [[ -d "${WORKSPACE_ROOT}/${repo}" ]]; then
    target="${WORKSPACE_ROOT}/${repo}"
  else
    target="${WORKSPACE_ROOT}/${repo}"
  fi

  if [[ -d "$target" ]]; then
    echo "  [SKIP] Already present: ${target}"
  else
    url="https://github.com/${ORG}/${repo}.git"
    echo "  [CLONE] ${url} -> ${target}"
    git clone "$url" "$target"
  fi

  if [[ -f "${target}/.env.example" && ! -f "${target}/.env" ]]; then
    cp "${target}/.env.example" "${target}/.env"
    echo "  [ENV] Created ${target}/.env from .env.example"
  fi

  if [[ "$SKIP_INSTALL" -eq 0 ]]; then
    echo "  [SYNC] Running 'uv sync --dev' in ${target}..."
    (cd "$target" && uv sync --dev)
  fi
done

echo ""
echo "ESV Stack workspace is ready. Next step: ./scripts/start-demo.sh"
