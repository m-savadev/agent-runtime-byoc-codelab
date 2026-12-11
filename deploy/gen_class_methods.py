"""Regenerates app/class_methods.json from the AdkApp you ship.

Run this after upgrading google-cloud-aiplatform or google-adk, so the methods you
declare at deploy time always match what the container can serve:

    python deploy/gen_class_methods.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import vertexai  # noqa: E402
from google.auth.credentials import AnonymousCredentials  # noqa: E402
from vertexai import agent_engines  # noqa: E402

# No real project or credentials are needed just to list the operations.
vertexai.init(project="offline", location="us-central1", credentials=AnonymousCredentials())

from weather_agent.agent import root_agent  # noqa: E402


def main() -> None:
    ops = agent_engines.AdkApp(agent=root_agent).register_operations()
    methods = [{"api_mode": mode, "name": name} for mode, names in ops.items() for name in names]
    out = ROOT / "app" / "class_methods.json"
    out.write_text(json.dumps(methods, indent=2) + "\n")
    print(f"Wrote {len(methods)} class methods to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
