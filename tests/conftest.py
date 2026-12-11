"""Test fixtures: the real AdkApp + server, with a fake model so no cloud calls happen."""

import json
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import vertexai  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.adk.agents import Agent  # noqa: E402
from google.adk.models.base_llm import BaseLlm  # noqa: E402
from google.adk.models.llm_response import LlmResponse  # noqa: E402
from google.auth.credentials import AnonymousCredentials  # noqa: E402
from google.genai import types  # noqa: E402
from vertexai import agent_engines  # noqa: E402

from server import create_app  # noqa: E402
from weather_agent.agent import get_temperature, root_agent  # noqa: E402

vertexai.init(project="offline", location="us-central1", credentials=AnonymousCredentials())


class FakeGemini(BaseLlm):
    """Calls get_temperature on the first turn, then answers with the tool result."""

    model: str = "fake-gemini"

    async def generate_content_async(self, llm_request, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1].parts[-1]
        if last.function_response is not None:
            result = last.function_response.response.get("result", "")
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=f"Here you go: {result}")]))
        else:
            call = types.FunctionCall(name="get_temperature", args={"place": "Soweto"})
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(function_call=call)]))


def make_agent() -> Agent:
    return Agent(
        model=FakeGemini(),
        name=root_agent.name,
        description=root_agent.description,
        instruction=root_agent.instruction,
        tools=[get_temperature],
    )


@pytest.fixture
def class_methods() -> dict[str, str]:
    methods = json.loads((ROOT / "app" / "class_methods.json").read_text())
    return {m["name"]: m["api_mode"] for m in methods}


@pytest.fixture
def client(class_methods) -> TestClient:
    adk_app = agent_engines.AdkApp(agent=make_agent())
    return TestClient(create_app(adk_app, class_methods))


def ndjson(response) -> list[dict]:
    return [json.loads(line) for line in response.text.splitlines() if line.strip()]
