#!/usr/bin/env bash
# Writes terraform/terraform.tfvars from .env, so Terraform deploys the image you just built.
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID LOCATION REPOSITORY_NAME IMAGE_NAME IMAGE_TAG

cat > "$ROOT/terraform/terraform.tfvars" <<EOF
project_id      = "$PROJECT_ID"
location        = "$LOCATION"
repository_name = "$REPOSITORY_NAME"
image_name      = "$IMAGE_NAME"
image_tag       = "$IMAGE_TAG"
EOF
ok "Wrote terraform/terraform.tfvars (image tag $IMAGE_TAG)"
