"""Deploys the container to Agent Runtime, or updates it if it's already there.

    python deploy/deploy.py            # create, or update the agent in agent_resource_name.txt
    python deploy/deploy.py --new      # always create a new agent

Optional settings in .env: MIN_INSTANCES, MAX_INSTANCES.

A project's first custom-container deploy in a region often fails with "failed to start and
cannot serve traffic" while Google finishes setting up permissions; Google's fix is to retry
the same request. Creates retry that error by themselves (DEPLOY_RETRIES, DEPLOY_RETRY_WAIT).
"""

import argparse
import json
import os
import re
import time

from common import NAME_FILE, ROOT, client, find_agent, image_uri, load_env, run

START_FAILED = "failed to start and cannot serve traffic"


def start_failed(error: Exception) -> bool:
    """True for Agent Runtime's 'failed to start' error, however the message is wrapped."""
    return START_FAILED in " ".join(str(error).split())


def failed_agent(error: Exception) -> str | None:
    """The agent a failed create left behind, when the error message names it."""
    match = re.search(r"projects/[^/\s'\"]+/locations/[^/\s'\"]+/reasoningEngines/\d+", str(error))
    return match.group(0) if match else None


def create(agents, config: dict):
    """Creates the agent, retrying when Agent Runtime can't start a project's first container."""
    retries = int(os.environ.get("DEPLOY_RETRIES", "3"))
    wait = int(os.environ.get("DEPLOY_RETRY_WAIT", "60"))
    for attempt in range(1, retries + 1):
        try:
            return agents.create(config=config)
        except Exception as exc:
            if not start_failed(exc) or attempt == retries:
                raise
            print(f"\n! Agent Runtime couldn't start the container (attempt {attempt} of {retries}).")
            print("  A project's first custom-container deploy in a region often fails like this while")
            print("  Google finishes setting up permissions. Google's fix is to retry, so that's next.")
            leftover = failed_agent(exc)
            if leftover:
                try:
                    agents.delete(name=leftover, force=True)
                    print(f"  Removed the agent that didn't start: {leftover}")
                except Exception:  # best effort: make clean removes leftovers too
                    pass
            print(f"  Trying again in {wait}s...")
            time.sleep(wait)


def build_config(uri: str) -> dict:
    class_methods = json.loads((ROOT / "app" / "class_methods.json").read_text())
    config = {
        "display_name": os.environ.get("AGENT_DISPLAY_NAME", "byoc_weather_agent"),
        "description": "BYOC weather agent from a custom container",
        "container_spec": {"image_uri": uri},  # this line is what makes it BYOC
        "class_methods": class_methods,  # the same file the container uses as its allow-list
        "agent_framework": "google-adk",  # turns on ADK features in the console
    }
    for key in ("MIN_INSTANCES", "MAX_INSTANCES"):
        if os.environ.get(key):
            config[key.lower()] = int(os.environ[key])
    return config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--new", action="store_true", help="create a new agent even if one exists")
    args = parser.parse_args()

    load_env()
    uri = image_uri()
    config = build_config(uri)
    agents = client().agent_engines

    name, adopted = None, False
    if not args.new:
        if NAME_FILE.exists():
            name = NAME_FILE.read_text().strip()
        else:
            name = find_agent()
            adopted = name is not None
        if adopted:
            print("Found an agent from an earlier deploy (it may not have finished).")
            print("Updating it instead of creating a second one. Use --new if you want another.")

    start = time.time()
    agent = None
    if name:
        print(f"Updating {name}\n  image: {uri}\nThis usually takes a few minutes...")
        try:
            agent = agents.update(name=name, config=config)
        except Exception as exc:
            # An agent found by name may be one whose first start failed: make a fresh one instead.
            if not adopted:
                raise
            print(f"\n! That earlier agent can't be updated ({' '.join(str(exc).split())[:160]}).")
            print(f"  Creating a new one instead; make clean removes the old one: {name}")
    if agent is None:
        print(f"Creating a new agent\n  image: {uri}\nThis usually takes a few minutes...")
        agent = create(agents, config)

    name = agent.api_resource.name
    NAME_FILE.write_text(name + "\n")
    print(f"\n✓ Deployed in {time.time() - start:.0f}s")
    print(f"  Resource name: {name} (saved to {NAME_FILE.name})")
    print("  Next: make query   (or open Agent Platform > Agents > Deployments > Playground)")


if __name__ == "__main__":
    run(main)
