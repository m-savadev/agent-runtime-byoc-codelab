#!/usr/bin/env bash
# Step 2: turn on the Google Cloud services this codelab uses.
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID PROJECT_NUMBER
require_gcloud_auth

APIS=(
  aiplatform.googleapis.com            # Agent Runtime and Gemini
  cloudbuild.googleapis.com            # builds the image (no Docker needed on your laptop)
  artifactregistry.googleapis.com      # stores the image
  compute.googleapis.com               # provides the default service account Cloud Build runs as
  storage.googleapis.com               # Cloud Build uploads your source here
  cloudresourcemanager.googleapis.com  # lets the scripts grant IAM roles
  iam.googleapis.com                   # lets the scripts check service accounts exist
)

info "Enabling ${#APIS[@]} APIs (about a minute the first time)..."
gcloud services enable "${APIS[@]}" --project="$PROJECT_ID"

# Make sure the Agent Platform service agent exists before we grant it a role in step 3.
gcloud beta services identity create --service=aiplatform.googleapis.com --project="$PROJECT_ID" >/dev/null 2>&1 \
  || warn "Couldn't pre-create the AI Platform service agent; step 3 will retry."

# Cloud Build runs as the Compute Engine default service account, which only exists once the
# Compute Engine API is on. Wait for it here so step 3 doesn't fail with "does not exist".
if wait_for_compute_sa 18 10; then
  ok "Cloud Build's service account is ready: $(compute_sa)"
else
  warn "$(compute_sa) still doesn't exist after 3 minutes."
  warn "Wait a minute and run this script again. If it was deleted from this project, use a new project."
  exit 1
fi

ok "APIs enabled"
info "Next: ./scripts/02-registry-and-iam.sh"
