# Deploy a production-ready containerized agent on Agent Runtime

[![CI](https://github.com/m-savadev/agent-runtime-byoc-codelab/actions/workflows/ci.yml/badge.svg)](https://github.com/m-savadev/agent-runtime-byoc-codelab/actions/workflows/ci.yml)

**▶ Follow the codelab: [m-savadev.github.io/agent-runtime-byoc-codelab](https://m-savadev.github.io/agent-runtime-byoc-codelab/)**

Package an [ADK](https://adk.dev) agent in your own container (Bring Your Own Container, BYOC) and run it on Google Cloud's **Agent Runtime**, the production way. This is a rebuilt, tested version of Google's [Deploy your containerized agent on Agent Runtime](https://codelabs.developers.google.com/codelabs/agent-runtime-deploy-containerized-agent) codelab, made for DevFest Soweto 2026.

```mermaid
flowchart LR
  A["Cloud Shell<br/>your code"] -->|gcloud builds submit| B["Cloud Build<br/>runs the Dockerfile"]
  B -->|push · artifactregistry.writer| C[("Artifact Registry<br/>weather-agent:&lt;tag&gt;")]
  C -->|pull · artifactregistry.reader| D["Agent Runtime<br/>runs and scales the container"]
  D --> E["apps · Python SDK · console Playground"]
```

## Quick start (Cloud Shell)

```bash
git clone https://github.com/m-savadev/agent-runtime-byoc-codelab.git
cd agent-runtime-byoc-codelab
./scripts/00-configure.sh YOUR_PROJECT_ID   # saves settings to .env
make venv                                   # pinned SDK + ADK
./scripts/01-enable-apis.sh
./scripts/02-registry-and-iam.sh
make local-test                             # try the server before you ship it
./scripts/03-build.sh                       # Cloud Build, unique image tag
make deploy                                 # create or update the agent
make query                                  # or: make chat
make clean                                  # delete everything when you're done
```

Run `./scripts/check.sh` at any point: it checks every step and tells you what to run next.

## What's better than the original codelab

| Original | Here | Why |
| --- | --- | --- |
| Paste files from heredocs | A tested repository | No copy-paste mistakes |
| Unpinned dependencies | Pinned and tested together | An older ADK made the agent fail on its first question |
| Variables lost on Cloud Shell reconnect | `.env`, loaded by every script | Resume any time |
| Overrides `Gemini.api_client` | ADK's `client_kwargs` | ADK warns the override breaks across event loops |
| Server calls any method name | Allow-list from `class_methods.json`, `GET /` health check, contract-compliant errors | Follows the [runtime contract](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/runtime/runtime-contract) |
| Only async streaming works | Sync and async streaming | `stream_query` (used by the Playground) is a plain generator |
| Repository roles project-wide | Scoped to one repository | Least privilege |
| `:latest` | Unique tag per build | Know what's running; roll back easily |
| Deploy always creates | Create or update | No duplicate agents |
| Class methods written twice | One generated `class_methods.json` | Python and Terraform can't drift |
| No checks or tests | `check.sh`, offline tests with a fake model, CI | Catch problems early |

## What's in here

```text
app/          the container: agent, FastAPI server (runtime contract), entrypoint, Dockerfile
deploy/       deploy (create or update), query, chat, status, delete, gen_class_methods
scripts/      one script per step, check.sh, local-test.sh, 99-cleanup.sh
terraform/    the optional Terraform deploy, reading the same class_methods.json
tests/        the real AdkApp and server, driven by a fake Gemini (no cloud calls)
codelab/      the guide in Markdown; tools/build_site.py renders it into docs/
cloudbuild.yaml  bonus: build and redeploy on every push with a Cloud Build trigger
```

`make help` lists every shortcut.

## Develop

```bash
make venv && make test && make lint   # tests run offline in about a second
make site                             # rebuild the codelab site after editing codelab/codelab.md
```

After upgrading `google-cloud-aiplatform` or `google-adk` in `app/requirements.txt`, run `python deploy/gen_class_methods.py` and the tests.

## Credits

By [Miracle Olabode](https://github.com/m-savadev), GDE Google Cloud. Based on Google's [original codelab](https://codelabs.developers.google.com/codelabs/agent-runtime-deploy-containerized-agent) and the [runtime contract](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/runtime/runtime-contract) example, both Apache 2.0. Licensed under [Apache 2.0](LICENSE).
