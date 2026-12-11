"""weather_agent: an ADK agent with one tool.

Settings come from environment variables first, then from config.json (written by
scripts/00-configure.sh and baked into the image), then from safe defaults.
"""

import json
import os
import random
from pathlib import Path

from google.adk.agents import Agent
from google.adk.models.google_llm import Gemini

_CONFIG_FILE = Path(__file__).with_name("config.json")
_CONFIG = json.loads(_CONFIG_FILE.read_text()) if _CONFIG_FILE.exists() else {}


def _setting(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name) or _CONFIG.get(name) or default


PROJECT_ID = _setting("PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
LOCATION = _setting("LOCATION", "us-central1")
MODEL = _setting("MODEL", "gemini-3.1-flash-lite")
MODEL_REGION = _setting("MODEL_REGION", "global")


def get_temperature(place: str) -> str:
    """Returns the current temperature of a given place.

    Args:
        place: The name of the city or location.

    Returns:
        A sentence describing the temperature.
    """
    temp = random.randint(-10, 40)  # A pretend thermometer: today is about deploying.
    return f"The current temperature in {place} is {temp}°C."


# The model can live in a different region from the agent (here: the global endpoint).
# ADK's supported way to set that is client_kwargs. Overriding Gemini.api_client, as
# older samples do, pins one client to the model and breaks across event loops.
_client_kwargs = {"enterprise": True, "location": MODEL_REGION}
if PROJECT_ID:
    _client_kwargs["project"] = PROJECT_ID

root_agent = Agent(
    model=Gemini(model=MODEL, client_kwargs=_client_kwargs),
    name="weather_agent",
    description="An agent that provides temperature information for locations.",
    instruction=(
        "You are a helpful assistant that can provide the current temperature "
        "for any given place using the get_temperature tool."
    ),
    tools=[get_temperature],
)
