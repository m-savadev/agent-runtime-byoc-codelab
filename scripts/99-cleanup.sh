#!/usr/bin/env bash
# Delete everything this codelab created, so nothing keeps costing money.
#   ./scripts/99-cleanup.sh        asks before each step
#   ./scripts/99-cleanup.sh -y     no questions
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID LOCATION REPOSITORY_NAME
require_gcloud_auth
YES="${1:-}"

confirm() {
  [[ "$YES" == "-y" ]] && return 0
  read -r -p "$1 [y/N] " reply
  [[ "$reply" =~ ^[Yy] ]]
}

# status.py also finds an agent whose deploy was cut off before agent_resource_name.txt was written
if "$(python_bin)" "$ROOT/deploy/status.py" >/dev/null 2>&1 && confirm "Delete the agent deployed with the SDK?"; then
  "$(python_bin)" "$ROOT/deploy/delete.py"
fi

if [[ -f "$ROOT/terraform/terraform.tfstate" ]] && confirm "Destroy the agent deployed with Terraform?"; then
  (cd "$ROOT/terraform" && terraform destroy -auto-approve)
fi

if gcloud artifacts repositories describe "$REPOSITORY_NAME" --location="$LOCATION" --project="$PROJECT_ID" >/dev/null 2>&1 \
   && confirm "Delete the Artifact Registry repository $REPOSITORY_NAME and all its images?"; then
  gcloud artifacts repositories delete "$REPOSITORY_NAME" --location="$LOCATION" --project="$PROJECT_ID" --quiet
  ok "Repository deleted"
fi

ok "Clean-up done. The APIs stay enabled (they cost nothing on their own)."
info "To remove the local files too: cd ~ && rm -rf $(basename "$ROOT")"
