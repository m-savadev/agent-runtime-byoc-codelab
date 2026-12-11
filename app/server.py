"""A FastAPI server that implements the Agent Runtime runtime contract.

Contract (https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/runtime/runtime-contract):
  * listen on 0.0.0.0:8080
  * GET  /                          -> 200, used for health probes
  * POST /api/reasoning_engine        -> unary class methods ("" / "async")
  * POST /api/stream_reasoning_engine -> streaming class methods ("stream" / "async_stream"),
                                         newline-delimited JSON
  * fail with a non-200 status before the first chunk; once streaming has started,
    report failures as a final {"errorCode", "errorMessage"} chunk.
"""

from __future__ import annotations

import inspect
import json
import logging
from collections.abc import AsyncIterator, Iterable, Mapping
from typing import Any

from fastapi import FastAPI, encoders, responses
from pydantic import BaseModel
from starlette.concurrency import iterate_in_threadpool

log = logging.getLogger("weather_agent.server")

UNARY_MODES = {"", "async"}
STREAM_MODES = {"stream", "async_stream"}


class Envelope(BaseModel):
    """The JSON body Agent Runtime sends to both endpoints."""

    class_method: str
    input: dict[str, Any] | None = None


def _error(status: int, message: str) -> responses.JSONResponse:
    return responses.JSONResponse(status_code=status, content={"errorCode": str(status), "errorMessage": message})


async def _invoke(method: Any, kwargs: dict[str, Any]) -> Any:
    result = method(**kwargs)
    if inspect.isawaitable(result):
        result = await result
    return result


def _line(chunk: Any) -> str:
    return json.dumps(encoders.jsonable_encoder(chunk)) + "\n"


async def _ndjson(output: Any) -> AsyncIterator[str]:
    """Turns sync or async iterables into newline-delimited JSON."""
    try:
        if hasattr(output, "__aiter__"):
            async for chunk in output:
                yield _line(chunk)
        elif isinstance(output, Iterable) and not isinstance(output, (str, bytes, dict)):
            async for chunk in iterate_in_threadpool(iter(output)):
                yield _line(chunk)
        else:
            yield _line(output)
    except Exception as exc:  # The 200 header is already sent: report in-band.
        log.exception("Stream failed")
        yield json.dumps({"errorCode": "500", "errorMessage": str(exc) or type(exc).__name__}) + "\n"


def create_app(agent: Any, class_methods: Mapping[str, str]) -> FastAPI:
    """Builds the server.

    Args:
        agent: The object whose methods are exposed (an AdkApp in production).
        class_methods: Allowed method name -> api_mode, from class_methods.json.
            Only these methods can be called, so a request can't reach internals
            such as set_up() or clone().
    """
    unary = {n for n, mode in class_methods.items() if mode in UNARY_MODES}
    streaming = {n for n, mode in class_methods.items() if mode in STREAM_MODES}
    app = FastAPI(title="weather_agent", docs_url=None, redoc_url=None)

    def resolve(name: str, allowed: set[str]) -> Any | None:
        if name in allowed and hasattr(agent, name):
            return getattr(agent, name)
        return None

    @app.get("/")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/reasoning_engine")
    async def query(request: Envelope) -> responses.JSONResponse:
        method = resolve(request.class_method, unary)
        if method is None:
            return _error(400, f"Unknown unary class_method: {request.class_method!r}")
        try:
            output = await _invoke(method, request.input or {})
        except TypeError as exc:
            return _error(400, f"Bad input for {request.class_method}: {exc}")
        except Exception as exc:
            log.exception("Query failed")
            return _error(500, str(exc) or type(exc).__name__)
        return responses.JSONResponse(content=encoders.jsonable_encoder({"output": output}))

    @app.post("/api/stream_reasoning_engine", response_model=None)
    async def stream_query(request: Envelope) -> responses.Response:
        method = resolve(request.class_method, streaming)
        if method is None:
            return _error(400, f"Unknown streaming class_method: {request.class_method!r}")
        try:
            output = await _invoke(method, request.input or {})
        except TypeError as exc:
            return _error(400, f"Bad input for {request.class_method}: {exc}")
        except Exception as exc:
            log.exception("Stream setup failed")
            return _error(500, str(exc) or type(exc).__name__)
        return responses.StreamingResponse(_ndjson(output), media_type="application/json")

    return app
