#!/usr/bin/env bash
# "Done when" checks for each step.   ./scripts/check.sh        (all)   ./scripts/check.sh 3   (one step)
# shellcheck disable=SC2015  # pass/fail always succeed, so A && B || C is safe here
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
ONLY="${1:-}"
FAILED=0

pass() { printf '  \033[1;32m✓\033[0m %s\n' "$*"; }
fail() { printf '  \033[1;31m✗\033[0m %s\n' "$*"; FAILED=1; }
step() { [[ -z "$ONLY" || "$ONLY" == "$1" ]]; }

if step 1; then
  echo "Step 1 · settings"
  ACCOUNT="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -n1 || true)"
  [[ -n "$ACCOUNT" ]] && pass "gcloud signed in as $ACCOUNT" \
    || fail "gcloud isn't signed in (gcloud auth list, then gcloud config set account YOUR_EMAIL)"
  if [[ -f "$ENV_FILE" ]]; then
    load_env
    for v in PROJECT_ID PROJECT_NUMBER LOCATION MODEL REPOSITORY_NAME IMAGE_NAME; do
      [[ -n "${!v:-}" ]] && pass "$v=${!v}" || fail "$v is empty"
    done
    [[ "$(gcloud config get-value project 2>/dev/null)" == "${PROJECT_ID:-}" ]] \
      && pass "gcloud is pointed at $PROJECT_ID" || fail "gcloud project differs from .env (run ./scripts/00-configure.sh)"
    [[ -f "$ROOT/app/weather_agent/config.json" ]] && pass "config.json written" || fail "config.json missing"
  else
    fail ".env missing (run ./scripts/00-configure.sh)"
  fi
  [[ -x "$ROOT/.venv/bin/python" ]] && pass "Python environment ready (.venv)" || fail ".venv missing (run make venv)"
fi

[[ -f "$ENV_FILE" ]] && load_env

if step 2; then
  echo "Step 2 · APIs"
  ENABLED="$(gcloud services list --enabled --project="${PROJECT_ID:-x}" --format='value(config.name)' 2>/dev/null || true)"
  for api in aiplatform cloudbuild artifactregistry compute storage cloudresourcemanager iam; do
    grep -q "^${api}.googleapis.com$" <<<"$ENABLED" && pass "$api" || fail "$api not enabled (run ./scripts/01-enable-apis.sh)"
  done
  gcloud iam service-accounts describe "${PROJECT_NUMBER:-x}-compute@developer.gserviceaccount.com" \
      --project="${PROJECT_ID:-x}" --quiet >/dev/null 2>&1 \
    && pass "Cloud Build's service account exists" \
    || fail "${PROJECT_NUMBER:-x}-compute@ service account missing (run ./scripts/01-enable-apis.sh)"
fi

if step 3; then
  echo "Step 3 · cold room and gate passes"
  if gcloud artifacts repositories describe "${REPOSITORY_NAME:-x}" --location="${LOCATION:-x}" --project="${PROJECT_ID:-x}" >/dev/null 2>&1; then
    pass "repository ${REPOSITORY_NAME} exists"
    POLICY="$(gcloud artifacts repositories get-iam-policy "$REPOSITORY_NAME" --location="$LOCATION" --project="$PROJECT_ID" --format=json 2>/dev/null || true)"
    grep -q "${PROJECT_NUMBER}-compute@" <<<"$POLICY" && pass "Cloud Build can push" || fail "writer role missing (run ./scripts/02-registry-and-iam.sh)"
    grep -q "gcp-sa-aiplatform-re" <<<"$POLICY" && pass "Agent Runtime can pull" || fail "reader role missing (run ./scripts/02-registry-and-iam.sh)"
  else
    fail "repository missing (run ./scripts/02-registry-and-iam.sh)"
  fi
fi

if step 4; then
  echo "Step 4 · image"
  if [[ -n "${IMAGE_TAG:-}" ]] && gcloud artifacts docker images describe \
      "${LOCATION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY_NAME}/${IMAGE_NAME}:${IMAGE_TAG}" >/dev/null 2>&1; then
    pass "image ${IMAGE_NAME}:${IMAGE_TAG} is in Artifact Registry"
  else
    fail "no image for IMAGE_TAG='${IMAGE_TAG:-}' (run ./scripts/03-build.sh)"
  fi
fi

if step 5; then
  echo "Step 5 · agent"
  if out="$("$(python_bin)" "$ROOT/deploy/status.py" 2>&1)"; then
    pass "$(head -1 <<<"$out" | sed 's/^✓ //')"
    tail -n +2 <<<"$out" | sed 's/^/    /'
  else
    fail "$(tail -1 <<<"$out" | sed 's/^✗ //')"
  fi
fi

echo
(( FAILED == 0 )) && ok "All checks passed" || die "Some checks failed. Each line says what to run."
