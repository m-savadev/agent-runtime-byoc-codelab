#!/usr/bin/env bash
# Step 1: pick your project and save every setting to .env (survives Cloud Shell reconnects).
#   ./scripts/00-configure.sh [PROJECT_ID]
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
require_gcloud_auth

PROJECT_ID="${1:-${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}}"
[[ -n "$PROJECT_ID" && "$PROJECT_ID" != "(unset)" ]] || die "No project. Run: ./scripts/00-configure.sh YOUR_PROJECT_ID"

info "Using project $PROJECT_ID"
gcloud config set project "$PROJECT_ID" --quiet >/dev/null
PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')" \
  || die "Can't read project $PROJECT_ID. Check the ID and that you're signed in (gcloud auth list)."

set_env PROJECT_ID "$PROJECT_ID"
set_env PROJECT_NUMBER "$PROJECT_NUMBER"
set_env LOCATION "${LOCATION:-us-central1}"
set_env MODEL "${MODEL:-gemini-3.1-flash-lite}"
set_env MODEL_REGION "${MODEL_REGION:-global}"
set_env REPOSITORY_NAME "${REPOSITORY_NAME:-agents-repo}"
set_env IMAGE_NAME "${IMAGE_NAME:-weather-agent}"
set_env AGENT_DISPLAY_NAME "${AGENT_DISPLAY_NAME:-byoc_weather_agent}"
grep -q '^IMAGE_TAG=' "$ENV_FILE" || set_env IMAGE_TAG ""

# The agent reads these at runtime; the file is baked into the image at build time.
cat > "$ROOT/app/weather_agent/config.json" <<EOF
{
  "PROJECT_ID": "$PROJECT_ID",
  "LOCATION": "$LOCATION",
  "MODEL": "$MODEL",
  "MODEL_REGION": "$MODEL_REGION"
}
EOF

ok "Saved settings to .env and app/weather_agent/config.json"
cat "$ENV_FILE"
echo
info "Next: make venv   then   ./scripts/01-enable-apis.sh"
