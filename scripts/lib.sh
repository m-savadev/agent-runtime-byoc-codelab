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

# Cloud Shell sometimes loses its sign-in after a reconnect. Stop with a clear fix instead of
# letting gcloud fail halfway through a step.
require_gcloud_auth() {
  local account
  account="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -n1 || true)"
  [[ -n "$account" ]] || die "gcloud isn't signed in. Run: gcloud auth list
  then: gcloud config set account YOUR_EMAIL   (or: gcloud auth login)
  then run this script again."
}

# require_apis NAME...: stop if a service this step needs isn't on yet (aiplatform, compute, ...)
require_apis() {
  local enabled api missing=()
  enabled="$(gcloud services list --enabled --project="$PROJECT_ID" --format='value(config.name)' --quiet 2>/dev/null)" \
    || die "Can't list the APIs on $PROJECT_ID. Check you're signed in (gcloud auth list) and the project ID is right."
  for api in "$@"; do
    grep -qx "${api}.googleapis.com" <<<"$enabled" || missing+=("$api")
  done
  (( ${#missing[@]} == 0 )) || die "Not enabled yet: ${missing[*]}. Run: ./scripts/01-enable-apis.sh"
}

# Cloud Build runs as the Compute Engine default service account. Google creates it only once
# the Compute Engine API is on, and it can take a minute to appear after that.
compute_sa() { echo "${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"; }

# wait_for_compute_sa TRIES PAUSE: returns 1 if it still doesn't exist after TRIES checks
wait_for_compute_sa() {
  local tries="${1:-12}" pause="${2:-10}" n=1
  until gcloud iam service-accounts describe "$(compute_sa)" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; do
    (( n >= tries )) && return 1
    (( n == 1 )) && warn "Waiting for $(compute_sa) to appear (Compute Engine creates it after its API is on)..."
    sleep "$pause"
    n=$((n + 1))
  done
}

python_bin() {
  if [[ -x "$ROOT/.venv/bin/python" ]]; then echo "$ROOT/.venv/bin/python"; else echo python3; fi
}
