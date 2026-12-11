"""Deploys the container to Agent Runtime, or updates it if it's already there.

    python deploy/deploy.py            # create, or update the agent in agent_resource_name.txt
    python deploy/deploy.py --new      # always create a new agent

Optional settings in .env: MIN_INSTANCES, MAX_INSTANCES.
"""

import argparse
import json
import os
import time

from common import NAME_FILE, ROOT, client, image_uri, load_env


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

    start = time.time()
    if NAME_FILE.exists() and not args.new:
        name = NAME_FILE.read_text().strip()
        print(f"Updating {name}\n  image: {uri}\nThis usually takes a few minutes...")
        agent = agents.update(name=name, config=config)
    else:
        print(f"Creating a new agent\n  image: {uri}\nThis usually takes a few minutes...")
        agent = agents.create(config=config)

    name = agent.api_resource.name
    NAME_FILE.write_text(name + "\n")
    print(f"\n✓ Deployed in {time.time() - start:.0f}s")
    print(f"  Resource name: {name} (saved to {NAME_FILE.name})")
    print("  Next: make query   (or open Agent Platform > Agents > Deployments > Playground)")


if __name__ == "__main__":
    main()
