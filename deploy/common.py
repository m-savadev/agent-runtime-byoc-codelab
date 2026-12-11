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


def agent_name() -> str:
    if not NAME_FILE.exists():
        sys.exit("No agent_resource_name.txt yet. Deploy first: make deploy")
    return NAME_FILE.read_text().strip()


def client():
    import vertexai

    project, location = need("PROJECT_ID", "LOCATION")
    return vertexai.Client(project=project, location=location)
