#!/usr/bin/env bash
# Shared helpers for the step scripts. Source it; don't run it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"
export ROOT ENV_FILE

info() { printf '\033[1;34m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✓ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*" >&2; }
die()  { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

# Load .env so every script sees the same settings, even after Cloud Shell reconnects.
load_env() {
  [[ -f "$ENV_FILE" ]] || die "No .env yet. Run: ./scripts/00-configure.sh"
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
}

require() {
  local v
  for v in "$@"; do
    [[ -n "${!v:-}" ]] || die "$v is empty. Re-run ./scripts/00-configure.sh (or the step that sets it)."
  done
}

# set_env KEY VALUE: add or replace one line in .env
set_env() {
  local key="$1" value="$2" tmp
  touch "$ENV_FILE"
  tmp="$(mktemp)"
  grep -v "^${key}=" "$ENV_FILE" > "$tmp" || true
  printf '%s="%s"\n' "$key" "$value" >> "$tmp"
  mv "$tmp" "$ENV_FILE"
  export "$key=$value"
}

# retry N SECONDS CMD...: for IAM, which can take a minute or two to catch up
retry() {
  local tries="$1" pause="$2" n=1
  shift 2
  until "$@"; do
    (( n >= tries )) && return 1
    warn "Attempt $n failed; retrying in ${pause}s (IAM changes can take a minute)..."
    sleep "$pause"
    n=$((n + 1))
  done
}

python_bin() {
  if [[ -x "$ROOT/.venv/bin/python" ]]; then echo "$ROOT/.venv/bin/python"; else echo python3; fi
}
