---
title: Deploy a production-ready containerized agent on Agent Runtime
summary: Package an ADK agent in your own container (BYOC) and run it on Google's Agent Runtime, the production way.
author: Miracle Olabode, GDE Google Cloud
repo: https://github.com/m-savadev/agent-runtime-byoc-codelab
original: https://codelabs.developers.google.com/codelabs/agent-runtime-deploy-containerized-agent
---

## Overview
Duration: 3

Agent Runtime (previously Agent Engine) is Google Cloud's managed service for running AI agents. Normally you hand it your source code and it packs the container for you. With **Bring Your Own Container (BYOC)** you build the image yourself, so you control the Python version, the libraries and anything else inside it.

In this codelab you take a small ADK agent, wrap it in a web server that follows Agent Runtime's runtime contract, pack it into a container, and deploy it. Every step ends with a **Done when** check, so you always know you're on track.

![The journey: your code in Cloud Shell, built by Cloud Build, stored in Artifact Registry, served by Agent Runtime](assets/journey.svg)

### What you'll build

`weather_agent`, a Gemini-powered agent with one tool, `get_temperature`. The thermometer is pretend (it returns a random number between -10 and 40 °C), because today is about deploying, not forecasting.

### What you'll learn

* How a container serves an agent: the **runtime contract** Agent Runtime expects
* How to build images with **Cloud Build** and store them in **Artifact Registry**
* Which **IAM roles** each part needs, and how to keep them to the minimum
* How to **deploy, update, query and delete** an agent with the Python SDK, and optionally with **Terraform**

### What you need

* A Google Cloud project with billing turned on (workshop credits work)
* A browser. Everything runs in **Cloud Shell**, which already has `gcloud`, Docker and Python
* Basic Python. You'll learn the Docker you need as you go

### What's better than the original codelab

This is a rebuild of Google's [Deploy your containerized agent on Agent Runtime](https://codelabs.developers.google.com/codelabs/agent-runtime-deploy-containerized-agent) codelab. It covers the same ground, with fixes for the problems attendees hit at DevFest workshops:

| Original codelab | This version | Why it matters |
| --- | --- | --- |
| Paste each file from heredocs | Clone a tested repository | No copy-paste mistakes |
| Unpinned dependencies | Pinned versions, tested together | An older ADK version made the agent fail on its first question |
| Variables lost when Cloud Shell reconnects | Settings saved to `.env`, loaded by every script | Pick up where you left off |
| Overrides `Gemini.api_client` for the global endpoint | Uses ADK's `client_kwargs` | ADK warns that the override breaks across event loops |
| Any method name can be called on the server | Only declared class methods are allowed; health check; contract error handling | Follows the runtime contract, and requests can't reach internal methods |
| Only async generators can stream | Sync and async streaming both work | `stream_query`, which the console Playground uses, is a plain generator |
| Repository roles granted project-wide | Roles scoped to the one repository | Least privilege |
| Every build is `:latest` | A unique tag per build | You always know what's running, and you can roll back |
| Deploy always creates a new agent | Deploy creates or updates | Redeploy after a code change without making duplicates |
| Class methods written out twice (Python and Terraform) | One `class_methods.json`, generated from ADK | The two can't drift apart |
| No way to check progress | `./scripts/check.sh` for every step | Find problems before they cost you time |
| No tests | Offline tests with a fake model, plus CI | Catch mistakes before you deploy |

!!! warning "Cost"
    Builds, stored images and a deployed agent can cost money, even on credits. The last step deletes everything with one command.

## Set up Cloud Shell
Duration: 5

### Open Cloud Shell

In the [Google Cloud console](https://console.cloud.google.com), click **Activate Cloud Shell** at the top right. Make sure the project you want to use is selected.

### Get the code

```bash
cd ~
git clone https://github.com/m-savadev/agent-runtime-byoc-codelab.git
cd agent-runtime-byoc-codelab
```

Here's what you just downloaded:

```text
agent-runtime-byoc-codelab/
├── app/                      # everything that goes into the container
│   ├── weather_agent/agent.py  # the agent and its tool
│   ├── server.py             # FastAPI server: the runtime contract
│   ├── main.py               # entrypoint: wraps the agent in an AdkApp
│   ├── class_methods.json    # the methods the agent offers (one source of truth)
│   ├── requirements.txt      # pinned dependencies
│   └── Dockerfile
├── deploy/                   # deploy, query, status and delete (Python SDK)
├── scripts/                  # one script per step, plus check.sh
├── terraform/                # the optional Terraform deploy
├── tests/                    # offline tests with a fake model
└── Makefile                  # shortcuts: run `make help`
```

### Save your settings

Replace `YOUR_PROJECT_ID` with your project ID:

```bash
./scripts/00-configure.sh YOUR_PROJECT_ID
```

This points `gcloud` at your project and saves every setting to `.env`: project ID and number, region (`us-central1`), model (`gemini-3.1-flash-lite`) and the repository name. Every later script reads `.env`, so if Cloud Shell disconnects you just `cd` back into the folder and carry on.

### Install the Python tools

```bash
make venv
```

This creates `.venv` with the pinned Agent Runtime SDK and ADK. It takes a minute or two.

!!! done "Done when"
    `./scripts/check.sh 1` shows all ticks.

## Turn on the services
Duration: 3

```bash
./scripts/01-enable-apis.sh
```

| API | What it's for |
| --- | --- |
| `aiplatform` | Agent Runtime and Gemini |
| `cloudbuild` | Builds your image in the cloud, so you don't need Docker on your laptop |
| `artifactregistry` | Stores the image |
| `compute` | Provides the default service account that Cloud Build runs as |
| `storage` | Holds the source code you upload for each build |
| `cloudresourcemanager` | Lets the scripts grant IAM roles |
| `iam` | Lets the scripts check that service accounts exist |

The script also makes sure the Agent Platform service agent exists, so you can grant it a role in step 7. Then it waits for the Compute Engine default service account (`PROJECT_NUMBER-compute@developer.gserviceaccount.com`) to appear. Google creates that account only after the Compute Engine API is on, and Cloud Build runs as it, so step 7 needs it.

!!! tip "Every script checks you're signed in first"
    If Cloud Shell reconnects and loses its sign-in, the scripts stop with `gcloud isn't signed in` instead of failing halfway. Run `gcloud auth list`, then `gcloud config set account YOUR_EMAIL` (or `gcloud auth login`), and run the script again.

!!! done "Done when"
    `./scripts/check.sh 2` shows all ticks.

## Meet the agent
Duration: 5

Open `app/weather_agent/agent.py` in the Cloud Shell editor (`cloudshell edit app/weather_agent/agent.py`). An ADK agent has three parts:

* **A brain:** the Gemini model, which reads the question and decides what to do
* **A job description:** the instruction, *"You are a helpful assistant that can provide the current temperature..."*
* **Tools:** here, one Python function, `get_temperature(place)`. ADK reads its docstring to tell Gemini what the tool does

```python
root_agent = Agent(
    model=Gemini(model=MODEL, client_kwargs={"enterprise": True, "location": MODEL_REGION}),
    name="weather_agent",
    instruction="You are a helpful assistant that can provide the current temperature ...",
    tools=[get_temperature],
)
```

The model runs on the `global` endpoint, while the agent itself runs in `us-central1`. `client_kwargs` is ADK's supported way to set that.

!!! info "Why not override api_client?"
    The original codelab subclassed `Gemini` and replaced its `api_client` property. ADK's documentation now warns that this pins one client to the model for its whole life, which breaks as soon as a second event loop uses it. `client_kwargs` builds a fresh client per event loop.

### Try it before you ship it

Deploying takes minutes; testing locally takes seconds. Run the same server the container will run, on Cloud Shell, and ask it a question:

```bash
make local-test
```

You'll see the agent call its tool and answer:

```text
✓ GET / answered (that's the health probe Agent Runtime uses)
▶ POST /api/stream_reasoning_engine: "What is the temperature in Soweto?"
  → calls get_temperature {'place': 'Soweto'}

agent: The current temperature in Soweto is 23°C.
```

!!! done "Done when"
    The local test prints an answer with a temperature.

## The waiter: the runtime contract
Duration: 5

Apps never talk to the agent directly. A small web server (the "waiter") takes each order to the agent and brings the answer back. Agent Runtime defines exactly how that server has to behave: its **runtime contract**. Open `app/server.py`.

| The contract says | `server.py` does |
| --- | --- |
| Listen on `0.0.0.0:8080` | The Dockerfile starts uvicorn on port 8080 |
| Answer health probes | `GET /` returns `{"status": "ok"}` |
| Unary methods (`""`, `async`) go to `POST /api/reasoning_engine` | Returns `{"output": ...}` |
| Streaming methods (`stream`, `async_stream`) go to `POST /api/stream_reasoning_engine` | Streams one JSON object per line |
| Fail with a non-200 status before the first chunk | Unknown method or bad input returns 400; other errors return 500 |
| After streaming starts, report failures in a final chunk | Sends `{"errorCode": "500", "errorMessage": ...}` and closes the stream |

Every request carries the same envelope:

```json
{"class_method": "async_stream_query", "input": {"user_id": "u1", "message": "How hot is Soweto?"}}
```

### Only the methods you declare

`app/class_methods.json` lists the 13 methods the agent offers: sessions, memory and streaming queries. The server only accepts those names, so a request can't call internal methods such as `set_up()`. The same file is sent to Agent Runtime when you deploy, and Terraform reads it too. After upgrading ADK, regenerate it from the real `AdkApp`:

```bash
.venv/bin/python deploy/gen_class_methods.py
```

### Tested without the cloud

`tests/` runs the real `AdkApp` and server with a fake Gemini, so you can check the whole flow (tool call, streamed answer, sessions, error handling) offline in under a second:

```bash
make test
```

!!! done "Done when"
    `make test` ends with every test passed and none failed.

## Pack it in a container
Duration: 3

A container is like a cooler for food you've cooked: the dish, its ingredients and its spices are all packed together, so it tastes the same wherever you open it. Here's `app/Dockerfile`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY weather_agent/ ./weather_agent/
COPY server.py main.py class_methods.json ./
RUN useradd --create-home --uid 10001 agent
USER agent
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
```

Three improvements over the original:

* **Dependencies are installed before the code is copied.** When you change only your code, Docker reuses the cached dependency layer and rebuilds in seconds.
* **The server runs as an unprivileged user**, not root.
* **The port defaults to 8080**, the port the runtime contract requires, and `exec` lets the server receive shutdown signals cleanly.

!!! info "Image vs container"
    The **image** is the packed, sealed cooler: `weather-agent:<tag>`. A **container** is the cooler opened and serving, the image actually running. One image can run as many containers.

!!! done "Done when"
    You can explain what each line of the Dockerfile does.

## The cold room and the gate passes
Duration: 5

The image needs somewhere to live (an Artifact Registry repository: the cold room) and two workers need permission to touch it:

```bash
./scripts/02-registry-and-iam.sh
```

| Pass | Who | Role | Why |
| --- | --- | --- | --- |
| Caterer's pass | Default compute service account (Cloud Build runs as it) | `artifactregistry.writer` on the repository | Push the image you build |
| | | `storage.objectViewer` on the project | Read the source code you upload |
| Hall staff's pass | AI Platform and Reasoning Engine service agents | `artifactregistry.reader` on the repository | Pull the image when the agent starts |

Nobody gets a master key. The original codelab granted the repository roles across the whole project; this script grants them on the one repository, which is least privilege. It's also safe to run twice.

!!! warning "IAM takes a minute"
    New role grants can take one to two minutes to apply everywhere. If the next step says `PERMISSION_DENIED`, wait a minute and run it again.

!!! done "Done when"
    `./scripts/check.sh 3` shows all ticks.

## Build the image
Duration: 5

```bash
./scripts/03-build.sh
```

Cloud Build uploads `app/`, runs the Dockerfile in the cloud and pushes the result to your repository. You don't need Docker on your laptop. It takes two to four minutes.

Every build gets a unique tag such as `20261212-091500` instead of `:latest`, and the script saves it to `.env` as `IMAGE_TAG`. Deploys use that exact tag, so you always know which build is running, and going back to an older one is just a matter of deploying its tag.

!!! done "Done when"
    `./scripts/check.sh 4` shows the image in Artifact Registry.

## Book the hall: deploy
Duration: 8

```bash
make deploy
```

`deploy/deploy.py` sends this configuration to Agent Runtime:

```python
config = {
    "display_name": "byoc_weather_agent",
    "container_spec": {"image_uri": image_uri},   # this line is what makes it BYOC
    "class_methods": class_methods,               # from app/class_methods.json
    "agent_framework": "google-adk",              # turns on ADK features in the console
}
client.agent_engines.create(config=config)       # or .update(name=..., config=config)
```

The first run **creates** the agent and saves its resource name to `agent_resource_name.txt`. After a code change, run `./scripts/03-build.sh` and `make deploy` again: it **updates** the same agent with the new image instead of making a second one. Use `deploy/deploy.py --new` if you really want another. If Cloud Shell disconnects mid-deploy, the agent is still created: `make deploy`, `make query` and `make clean` find it by its display name.

!!! info "A first deploy that fails to start is expected"
    A project's first custom-container deploy in a region often fails with `failed to start and cannot serve traffic` while Google finishes setting up permissions behind the scenes. Google's fix is to retry the same deploy, so `make deploy` does that by itself: it removes the agent that didn't start, waits a minute and tries again, up to 3 times.

Deploying takes a few minutes. Meanwhile, here's what Agent Runtime handles for you: it pulls your image, starts it, checks `GET /`, scales it with traffic, stores each user's sessions, and gives the agent an address apps can call.

!!! tip "Production settings"
    Add `MIN_INSTANCES=1` to `.env` to keep one instance warm and avoid cold starts, or `MAX_INSTANCES` to cap scaling and cost. Both are passed to Agent Runtime on the next `make deploy`.

!!! done "Done when"
    `./scripts/check.sh 5` shows your agent and the image it runs.

## Chat with your agent
Duration: 5

### From Cloud Shell

```bash
make query
```

```text
you: What is the temperature in Soweto?
  → calls get_temperature({"place": "Soweto"})
  ← get_temperature returned {"result": "The current temperature in Soweto is 27°C."}

weather_agent: The current temperature in Soweto is 27°C.
```

Ask your own question with `.venv/bin/python deploy/query.py -m "Is it cold in Kumasi?"`.

### Hold a conversation

```bash
make chat
```

This creates a **session**, so the agent remembers earlier turns. Try asking about Soweto, then *"and Lagos?"*. Agent Runtime stores the session for you.

### Under the hood

The SDK is a thin layer over HTTP. See the raw call, an authenticated `POST` to the agent's streaming route, with:

```bash
.venv/bin/python deploy/query.py --http
```

### In the console

Open **Agent Platform › Agents › Deployments**, select `byoc_weather_agent`, open **Playground**, create a session and ask a question. The Playground uses your container's `/api/stream_reasoning_engine` route.

!!! done "Done when"
    Your deployed agent replies with a temperature.

## Optional: deploy with Terraform
Duration: 8

Terraform describes the same deployment as code, which is what you'd use for real environments. It uses the image you already built and the same `class_methods.json`:

```hcl
resource "google_vertex_ai_reasoning_engine" "weather_agent" {
  display_name = var.display_name
  region       = var.location
  spec {
    agent_framework = "google-adk"
    class_methods   = jsonencode(local.class_methods)
    container_spec {
      image_uri = local.image_uri
    }
  }
}
```

```bash
make tf-deploy
```

This writes `terraform/terraform.tfvars` from `.env`, then runs `terraform init` and `terraform apply`. Type `yes` to confirm. It creates a second agent, `byoc_weather_agent_tf`. Terraform rejects an empty or `latest` image tag, so it always deploys the exact build you chose.

!!! done "Done when"
    `terraform apply` prints `reasoning_engine_resource_name`.

## Troubleshooting
Duration: 2

Run `./scripts/check.sh` first: every failed line says which script to run.

| You see | What it means | Fix |
| --- | --- | --- |
| `You do not currently have an active account selected` or `gcloud isn't signed in` | Cloud Shell lost its sign-in, often after a reconnect | `gcloud auth list`, then `gcloud config set account YOUR_EMAIL` (or `gcloud auth login`), then re-run the step |
| `Service account PROJECT_NUMBER-compute@developer.gserviceaccount.com does not exist` | The Compute Engine API isn't on, so Google hasn't created the account Cloud Build runs as | `./scripts/01-enable-apis.sh` (it waits for the account), then `./scripts/02-registry-and-iam.sh` |
| `The Reasoning Engine failed to start and cannot serve traffic` from `make deploy` | A known Google issue on a project's first custom-container deploy in a region: permissions are still being set up | `make deploy` retries this by itself. On an older clone, wait a minute and run `.venv/bin/python deploy/deploy.py --new`. Still failing after 3 tries: Logs Explorer, resource type **Vertex AI Reasoning Engine**, shows why the container stopped |
| `No agent deployed yet` from `make query` | `make deploy` hasn't finished in this project | `./scripts/check.sh 4` to confirm the image is built, then `make deploy` (a few minutes). If Cloud Shell dropped during a deploy, `make deploy` finds that agent and updates it rather than making a second one |
| `No .env yet` or `PROJECT_ID is empty` | Settings weren't saved, or you're in another folder | `cd ~/agent-runtime-byoc-codelab`, then `./scripts/00-configure.sh YOUR_PROJECT_ID` |
| `PERMISSION_DENIED` during the build or deploy | A gate pass hasn't applied yet | Wait a minute, then re-run `./scripts/02-registry-and-iam.sh` and the failed step |
| `Service account ... gcp-sa-aiplatform-re ... does not exist` | The Reasoning Engine service agent isn't created yet | Wait two minutes and re-run `./scripts/02-registry-and-iam.sh` |
| `API ... has not been used` or is disabled | A service is off | `./scripts/01-enable-apis.sh` |
| `Your default credentials were not found` in the local test | Cloud Shell has no Application Default Credentials | `gcloud auth application-default login`, then retry |
| Billing errors | No billing account or credits on the project | Link billing or claim your workshop credits in the console |
| The agent answers with an error chunk | The container failed while answering | Open **Logs Explorer** in the console and look for your agent's errors; `make local-test` often reproduces them |
| `make: .venv/bin/python: No such file` | The Python environment wasn't created | `make venv` |

## Clean up
Duration: 3

Delete everything you created so nothing keeps costing money:

```bash
make clean
```

The script asks before each step: delete the SDK-deployed agent (and its sessions), destroy the Terraform agent if you made one, and delete the repository with all its images. Add `-y` (`./scripts/99-cleanup.sh -y`) to skip the questions.

To remove the files too:

```bash
cd ~ && rm -rf agent-runtime-byoc-codelab
```

!!! done "Done when"
    **Agent Platform › Agents › Deployments** no longer lists your agent.

## What's next
Duration: 2

You containerized an ADK agent, followed the runtime contract, built the image with Cloud Build, stored it with least-privilege access, and deployed, updated, queried and deleted it on Agent Runtime.

What made it **production-ready**:

* **BYOC:** your image pins the Python version, libraries and tools you tested
* **IAM:** each worker has only the pass it needs, on only the repository it needs
* **Agent Runtime:** managed scaling, sessions and an address apps can call
* **Repeatable:** unique image tags, create-or-update deploys, and Terraform

### Keep going

* Swap the pretend thermometer for a real weather API
* Automate build and deploy on every push with a Cloud Build trigger (see `cloudbuild.yaml`)
* Add a safety layer with Model Armor
* Read the [runtime contract](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/runtime/runtime-contract) and the [ADK documentation](https://adk.dev)

Built for DevFest Soweto 2026 by Miracle Olabode, GDE Google Cloud. Based on Google's [original codelab](https://codelabs.developers.google.com/codelabs/agent-runtime-deploy-containerized-agent), Apache 2.0.
