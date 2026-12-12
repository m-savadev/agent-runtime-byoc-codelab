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


def find_agent() -> str | None:
    """Finds the newest agent with this codelab's display name, or None.

    agent_resource_name.txt is written when a deploy finishes. If Cloud Shell disconnects
    during the deploy, the agent still gets created, so look it up instead of losing it.
    """
    display = os.environ.get("AGENT_DISPLAY_NAME", "byoc_weather_agent")
    try:
        found = [a.api_resource for a in client().agent_engines.list() if a.api_resource.display_name == display]
    except Exception as exc:  # the lookup is a convenience: never let it hide the real message
        print(f"(Couldn't list your agents: {exc})", file=sys.stderr)
        return None
    if not found:
        return None
    found.sort(key=lambda r: str(r.create_time or ""), reverse=True)
    if len(found) > 1:
        print(f"! {len(found)} agents are named {display}; using the newest.", file=sys.stderr)
    return found[0].name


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


def client():
    import vertexai

    project, location = need("PROJECT_ID", "LOCATION")
    return vertexai.Client(project=project, location=location)
