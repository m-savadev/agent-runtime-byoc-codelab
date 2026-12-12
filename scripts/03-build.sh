#!/usr/bin/env bash
# Step 4: build the image with Cloud Build and push it, with a unique tag.
# Unique tags (not :latest) mean every deploy points at exactly the image you built.
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID LOCATION REPOSITORY_NAME IMAGE_NAME
require_gcloud_auth

[[ -f "$ROOT/app/weather_agent/config.json" ]] || die "Missing app/weather_agent/config.json. Run ./scripts/00-configure.sh"

TAG="${1:-$(date -u +%Y%m%d-%H%M%S)}"
IMAGE="${LOCATION}-docker.pkg.dev/${PROJECT_ID}/${REPOSITORY_NAME}/${IMAGE_NAME}:${TAG}"

info "Building $IMAGE"
info "(Cloud Build runs the Dockerfile in app/. Takes 2-4 minutes.)"
gcloud builds submit "$ROOT/app" --project="$PROJECT_ID" --region="$LOCATION" --tag="$IMAGE" \
  || die "Build failed. If it says PERMISSION_DENIED, wait a minute after step 3 and run this again."

set_env IMAGE_TAG "$TAG"
ok "Pushed $IMAGE (IMAGE_TAG saved to .env)"
info "Next: make deploy"
