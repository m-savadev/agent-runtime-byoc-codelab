"""Prints the deployed agent's name, image and last update. Exit code 1 if it's missing."""

import sys

from common import NAME_FILE, client, load_env


def main() -> None:
    load_env()
    if not NAME_FILE.exists():
        sys.exit("✗ No agent_resource_name.txt yet (run: make deploy)")
    name = NAME_FILE.read_text().strip()
    try:
        agent = client().agent_engines.get(name=name)
    except Exception as exc:
        sys.exit(f"✗ {name} not found: {exc}")
    res = agent.api_resource
    spec = getattr(res, "spec", None)
    image = getattr(getattr(spec, "container_spec", None), "image_uri", "?")
    print(f"✓ {res.display_name}\n  name:    {res.name}\n  image:   {image}\n  updated: {res.update_time}")


if __name__ == "__main__":
    main()
