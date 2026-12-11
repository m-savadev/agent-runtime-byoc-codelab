# Shortcuts for every step. Run `make help` to list them.
SHELL := /bin/bash
PY := .venv/bin/python

.PHONY: help venv configure apis registry build local-test deploy query chat status check clean tf-deploy tf-destroy test lint site

help: ## List the targets
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[1m%-12s\033[0m %s\n", $$1, $$2}'

venv: ## Create .venv with the SDK, ADK and test tools
	python3 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r deploy/requirements.txt
	@echo "✓ .venv ready"

configure: ## Step 1: save project settings to .env
	./scripts/00-configure.sh $(PROJECT)

apis: ## Step 2: enable the APIs
	./scripts/01-enable-apis.sh

registry: ## Step 3: create the repository and grant IAM roles
	./scripts/02-registry-and-iam.sh

local-test: ## Run the server on Cloud Shell and ask it a question
	./scripts/local-test.sh

build: ## Step 4: build and push the image with Cloud Build
	./scripts/03-build.sh

deploy: ## Step 5: create or update the agent on Agent Runtime
	$(PY) deploy/deploy.py

query: ## Step 6: ask the deployed agent a question
	$(PY) deploy/query.py

chat: ## Multi-turn chat with the deployed agent (one session)
	$(PY) deploy/query.py --chat

status: ## Show the deployed agent
	$(PY) deploy/status.py

check: ## Run every "Done when" check
	./scripts/check.sh

tf-deploy: ## Optional: deploy the same image with Terraform
	./scripts/tf-vars.sh
	cd terraform && terraform init -input=false && terraform apply

tf-destroy: ## Optional: destroy the Terraform-deployed agent
	cd terraform && terraform destroy

clean: ## Delete the agent(s) and the repository
	./scripts/99-cleanup.sh

test: ## Run the offline tests (fake model, no cloud calls)
	$(PY) -m pytest -q

lint: ## Lint Python and shell scripts
	$(PY) -m ruff check app deploy tests tools
	shellcheck -x scripts/*.sh

site: ## Rebuild the codelab website in docs/
	$(PY) tools/build_site.py
