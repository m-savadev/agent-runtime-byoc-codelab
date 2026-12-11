"""Container entrypoint: wraps weather_agent in an AdkApp and serves it."""

import json
import logging
import os
from pathlib import Path

import uvicorn
import vertexai
from vertexai import agent_engines

from server import create_app
from weather_agent.agent import LOCATION, PROJECT_ID, root_agent

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))

# Sessions and memory live in the agent's region; the model region is set in agent.py.
vertexai.init(project=PROJECT_ID, location=LOCATION)

CLASS_METHODS = json.loads(Path(__file__).with_name("class_methods.json").read_text())

adk_app = agent_engines.AdkApp(agent=root_agent)
app = create_app(adk_app, {m["name"]: m["api_mode"] for m in CLASS_METHODS})

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
