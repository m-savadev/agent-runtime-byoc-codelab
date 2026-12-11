"""Checks the server against the Agent Runtime runtime contract."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from conftest import ROOT, ndjson
from server import create_app


def test_health_check(client):
    assert client.get("/").json() == {"status": "ok"}


def test_class_methods_match_the_adk_contract(class_methods):
    assert class_methods["stream_query"] == "stream"  # the console Playground needs it
    assert class_methods["async_stream_query"] == "async_stream"
    assert class_methods["create_session"] == ""


def test_async_stream_query_calls_the_tool_and_answers(client):
    r = client.post(
        "/api/stream_reasoning_engine",
        json={"class_method": "async_stream_query", "input": {"user_id": "u1", "message": "How hot is Soweto?"}},
    )
    assert r.status_code == 200
    events = ndjson(r)
    parts = [p for e in events for p in e.get("content", {}).get("parts", [])]
    assert any(p.get("function_call", {}).get("name") == "get_temperature" for p in parts)
    texts = [p["text"] for p in parts if p.get("text")]
    assert texts and "Soweto" in texts[-1] and "°C" in texts[-1]


def test_sync_stream_query_also_streams(client):
    # stream_query is a plain generator; the original sample only handled async ones.
    r = client.post(
        "/api/stream_reasoning_engine",
        json={"class_method": "stream_query", "input": {"user_id": "u1", "message": "Weather?"}},
    )
    assert r.status_code == 200
    assert any("text" in p for e in ndjson(r) for p in e.get("content", {}).get("parts", []))


def test_sessions_round_trip(client):
    created = client.post("/api/reasoning_engine", json={"class_method": "create_session", "input": {"user_id": "u2"}})
    assert created.status_code == 200
    session_id = created.json()["output"]["id"]
    listed = client.post("/api/reasoning_engine", json={"class_method": "list_sessions", "input": {"user_id": "u2"}})
    assert session_id in json.dumps(listed.json())


def test_unknown_or_internal_methods_are_rejected(client):
    for name in ("set_up", "clone", "does_not_exist"):
        r = client.post("/api/reasoning_engine", json={"class_method": name, "input": {}})
        assert r.status_code == 400, name
        assert r.json()["errorCode"] == "400"


def test_wrong_endpoint_for_mode_is_rejected(client):
    r = client.post("/api/reasoning_engine", json={"class_method": "stream_query", "input": {}})
    assert r.status_code == 400


def test_bad_input_returns_400_before_streaming(client):
    r = client.post("/api/stream_reasoning_engine", json={"class_method": "async_stream_query", "input": {"nope": 1}})
    assert r.status_code == 400


def test_mid_stream_failure_becomes_an_error_chunk():
    class Boom:
        async def explode(self):
            yield {"output": "first"}
            raise RuntimeError("tool crashed")

    client = TestClient(create_app(Boom(), {"explode": "async_stream"}))
    r = client.post("/api/stream_reasoning_engine", json={"class_method": "explode"})
    assert r.status_code == 200
    chunks = ndjson(r)
    assert chunks[0] == {"output": "first"}
    assert chunks[-1] == {"errorCode": "500", "errorMessage": "tool crashed"}


def test_terraform_reads_the_same_class_methods_file():
    main_tf = (ROOT / "terraform" / "main.tf").read_text()
    assert "app/class_methods.json" in main_tf
    assert Path(ROOT / "app" / "class_methods.json").exists()
