#!/usr/bin/env bash
# Step 3: create the image repository (the cold room) and grant the gate passes.
# Safe to re-run: existing repositories and bindings are left as they are.
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID PROJECT_NUMBER LOCATION REPOSITORY_NAME
require_gcloud_auth
require_apis artifactregistry compute iam cloudresourcemanager
wait_for_compute_sa 6 10 \
  || die "$(compute_sa) doesn't exist yet, so Cloud Build has no account to run as.
  Run ./scripts/01-enable-apis.sh (it turns on Compute Engine and waits for the account), then this script again."

COMPUTE_SA="serviceAccount:$(compute_sa)"
PLATFORM_AGENT="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-aiplatform.iam.gserviceaccount.com"
RUNTIME_AGENT="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"

if gcloud artifacts repositories describe "$REPOSITORY_NAME" --location="$LOCATION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
  ok "Repository $REPOSITORY_NAME already exists"
else
  info "Creating Docker repository $REPOSITORY_NAME in $LOCATION"
  gcloud artifacts repositories create "$REPOSITORY_NAME" \
    --project="$PROJECT_ID" --location="$LOCATION" \
    --repository-format=docker --description="Docker images for Agent Runtime"
fi

repo_binding() {  # role member: granted on this one repository, not the whole project
  gcloud artifacts repositories add-iam-policy-binding "$REPOSITORY_NAME" \
    --project="$PROJECT_ID" --location="$LOCATION" \
    --member="$2" --role="$1" --condition=None --quiet >/dev/null
}

info "Caterer's pass: Cloud Build (default compute SA) can push images to this repository"
retry 3 20 repo_binding roles/artifactregistry.writer "$COMPUTE_SA"

info "Caterer's pass: Cloud Build can read the source you upload"
retry 3 20 gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="$COMPUTE_SA" --role=roles/storage.objectViewer --condition=None --quiet >/dev/null

info "Hall staff's pass: Agent Runtime's service agents can pull images from this repository"
retry 3 20 repo_binding roles/artifactregistry.reader "$PLATFORM_AGENT"
if ! retry 3 30 repo_binding roles/artifactregistry.reader "$RUNTIME_AGENT"; then
  warn "The Reasoning Engine service agent doesn't exist yet in this project."
  warn "Wait two minutes and re-run this script. It's safe to run again."
  exit 1
fi

ok "Repository ready and passes granted (least privilege: scoped to $REPOSITORY_NAME)"
info "IAM can take 1-2 minutes to apply everywhere. Next: ./scripts/03-build.sh"
