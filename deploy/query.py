"""Talks to your deployed agent.

python deploy/query.py                          # one question, streamed
python deploy/query.py -m "Is it cold in Kumasi?"
python deploy/query.py --chat                   # multi-turn chat in one session
python deploy/query.py --http                   # the same call as raw HTTP, no SDK
python deploy/query.py --raw                    # print every event as JSON
"""

import argparse
import json
import uuid

from common import agent_name, client, load_env, need, run

DEFAULT_QUESTION = "What is the temperature in Soweto?"


def show(event: dict, raw: bool) -> None:
    """Prints one ADK event: tool calls, tool results and the agent's words."""
    if raw:
        print(json.dumps(event, indent=2))
        return
    if "errorCode" in event:
        print(f"  ✗ error {event['errorCode']}: {event.get('errorMessage')}")
        return
    for part in (event.get("content") or {}).get("parts") or []:
        if part.get("function_call"):
            call = part["function_call"]
            print(f"  → calls {call.get('name')}({json.dumps(call.get('args', {}))})")
        elif part.get("function_response"):
            resp = part["function_response"]
            print(f"  ← {resp.get('name')} returned {json.dumps(resp.get('response', {}))}")
        elif part.get("text"):
            print(f"\n{event.get('author', 'agent')}: {part['text'].strip()}\n")


def ask_with_sdk(agent, user_id: str, message: str, session_id: str | None, raw: bool) -> None:
    kwargs = {"user_id": user_id, "message": message}
    if session_id:
        kwargs["session_id"] = session_id
    for event in agent.stream_query(**kwargs):
        show(event, raw)


def ask_with_http(message: str, user_id: str, raw: bool) -> None:
    """What the SDK does for you: an authenticated POST to the agent's streaming route."""
    import google.auth
    import requests
    from google.auth.transport.requests import Request

    (location,) = need("LOCATION")
    credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    credentials.refresh(Request())
    url = f"https://{location}-aiplatform.googleapis.com/reasoningEngines/v1/{agent_name()}/api/api/stream_reasoning_engine"
    payload = {"class_method": "async_stream_query", "input": {"user_id": user_id, "message": message}}
    print(f"POST {url}")
    with requests.post(
        url, json=payload, stream=True, timeout=300, headers={"Authorization": f"Bearer {credentials.token}"}
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines(decode_unicode=True):
            if line and line.strip():
                show(json.loads(line.removeprefix("data: ")), raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-m", "--message", default=DEFAULT_QUESTION)
    parser.add_argument("--user", default="codelab-user")
    parser.add_argument("--chat", action="store_true", help="keep asking in one session (empty line to quit)")
    parser.add_argument("--http", action="store_true", help="use raw HTTP instead of the SDK")
    parser.add_argument("--raw", action="store_true", help="print raw events")
    args = parser.parse_args()

    load_env()
    print(f"Agent: {agent_name()}")
    if args.http:
        ask_with_http(args.message, args.user, args.raw)
        return

    agent = client().agent_engines.get(name=agent_name())
    if not args.chat:
        print(f"you: {args.message}")
        ask_with_sdk(agent, args.user, args.message, None, args.raw)
        return

    user_id = f"{args.user}-{uuid.uuid4().hex[:6]}"
    session = agent.create_session(user_id=user_id)
    session_id = session["id"] if isinstance(session, dict) else session.id
    print(f"Session {session_id} started. The agent remembers earlier turns. Empty line to quit.")
    while True:
        try:
            message = input("you: ").strip()
        except EOFError:  # Ctrl-D
            break
        if not message:
            break
        ask_with_sdk(agent, user_id, message, session_id, args.raw)


if __name__ == "__main__":
    run(main)
