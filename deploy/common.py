"""Shared helpers: read .env, build the image URI, find the deployed agent."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
NAME_FILE = ROOT / "agent_resource_name.txt"


def load_env() -> None:
    """Loads .env into os.environ (values already set in the shell win)."""
    if not ENV_FILE.exists():
        sys.exit("No .env file yet. Run: ./scripts/00-configure.sh")
    for raw in ENV_FILE.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def need(*names: str) -> list[str]:
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        sys.exit(f"Missing {', '.join(missing)}. Run the earlier steps first (see ./scripts/check.sh).")
    return [os.environ[n] for n in names]


def image_uri() -> str:
    project, location, repo, image, tag = need("PROJECT_ID", "LOCATION", "REPOSITORY_NAME", "IMAGE_NAME", "IMAGE_TAG")
    return f"{location}-docker.pkg.dev/{project}/{repo}/{image}:{tag}"


def find_agents() -> list[str]:
    """All agents with this codelab's display name, newest first.

    agent_resource_name.txt is written when a deploy finishes. If Cloud Shell disconnects
    during the deploy, the agent still gets created, so look it up instead of losing it.
    """
    display = os.environ.get("AGENT_DISPLAY_NAME", "byoc_weather_agent")
    try:
        found = [a.api_resource for a in client().agent_engines.list() if a.api_resource.display_name == display]
    except Exception as exc:  # the lookup is a convenience: never let it hide the real message
        print(f"(Couldn't list your agents: {exc})", file=sys.stderr)
        return []
    found.sort(key=lambda r: str(r.create_time or ""), reverse=True)
    return [r.name for r in found]


def find_agent() -> str | None:
    """The newest agent with this codelab's display name, or None."""
    names = find_agents()
    if len(names) > 1:
        print(f"! {len(names)} agents have this name; using the newest.", file=sys.stderr)
    return names[0] if names else None


def agent_name() -> str:
    """The deployed agent's resource name, from agent_resource_name.txt or a lookup."""
    if NAME_FILE.exists():
        return NAME_FILE.read_text().strip()
    name = find_agent()
    if not name:
        sys.exit("No agent deployed yet. Deploy first: make deploy")
    NAME_FILE.write_text(name + "\n")
    print(f"Found your agent and saved its name to {NAME_FILE.name}", file=sys.stderr)
    return name


# Common cloud errors and the one-line fix for each, matched on the error text.
HINTS = [
    (
        ("failed to start and cannot serve traffic",),
        "Agent Runtime couldn't start the container. On a project's first deploy in a region this is a known"
        " Google issue: wait a minute and run make deploy again. If it keeps failing, open Logs Explorer,"
        " resource type 'Vertex AI Reasoning Engine', to see why the container stopped.",
    ),
    (
        ("default credentials were not found", "reauthentication is needed", "refresherror", "invalid_grant"),
        "Cloud Shell lost its sign-in. Run: gcloud auth list, then gcloud config set account YOUR_EMAIL"
        " (or gcloud auth login). Outside Cloud Shell: gcloud auth application-default login",
    ),
    (
        ("service_disabled", "has not been used in project", "is disabled"),
        "A service is off. Run: ./scripts/01-enable-apis.sh",
    ),
    (
        ("billing",),
        "The project has no billing. Link a billing account or your workshop credits in the console.",
    ),
    (
        ("permission_denied", "403"),
        "A role hasn't applied yet, or step 3 didn't finish. Wait a minute,"
        " run ./scripts/02-registry-and-iam.sh, then try again.",
    ),
]


def hint_for(error: str) -> str | None:
    text = error.lower()
    return next((fix for needles, fix in HINTS if any(n in text for n in needles)), None)


def run(main) -> None:
    """Runs a script's main() and turns the common cloud errors into a clear fix."""
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. If a deploy had started, the agent may still appear: make deploy finds and updates it.")
    except Exception as exc:
        fix = hint_for(f"{type(exc).__name__} {exc}")
        if not fix:
            raise
        first_line = (str(exc).strip().splitlines() or [""])[0][:300]
        sys.exit(f"✗ {type(exc).__name__}: {first_line}\n  Fix: {fix}")


def client():
    import vertexai

    project, location = need("PROJECT_ID", "LOCATION")
    return vertexai.Client(project=project, location=location)
