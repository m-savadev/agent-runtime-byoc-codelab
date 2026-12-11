#!/usr/bin/env bash
# Run the container's server on Cloud Shell and ask it one question, before deploying.
# Uses your own credentials (Application Default Credentials) to call Gemini.
# shellcheck source=lib.sh
source "$(dirname "$0")/lib.sh"
load_env
require PROJECT_ID LOCATION
PY="$(python_bin)"
PORT="${PORT:-8081}"
QUESTION="${1:-What is the temperature in Soweto?}"

"$PY" -c "import fastapi, vertexai" 2>/dev/null || die "Dependencies missing. Run: make venv"

info "Starting the server on localhost:$PORT"
(cd "$ROOT/app" && exec "$PY" -m uvicorn main:app --host 127.0.0.1 --port "$PORT" --log-level warning) &
SERVER=$!
trap 'kill $SERVER 2>/dev/null || true' EXIT

for _ in $(seq 1 60); do
  curl -fsS "localhost:$PORT/" >/dev/null 2>&1 && break
  kill -0 "$SERVER" 2>/dev/null || die "Server exited. Scroll up for the error."
  sleep 1
done
curl -fsS "localhost:$PORT/" >/dev/null || die "Server didn't answer on GET /"
ok "GET / answered (that's the health probe Agent Runtime uses)"

info "POST /api/stream_reasoning_engine: \"$QUESTION\""
BODY=$("$PY" -c 'import json,sys; print(json.dumps({"class_method":"async_stream_query","input":{"user_id":"local","message":sys.argv[1]}}))' "$QUESTION")
curl -fsS -N "localhost:$PORT/api/stream_reasoning_engine" -H 'Content-Type: application/json' -d "$BODY" \
  | "$PY" -c '
import json, sys
for line in sys.stdin:
    if not line.strip():
        continue
    e = json.loads(line)
    if "errorCode" in e:
        sys.exit(f"✗ {e}")
    for p in (e.get("content") or {}).get("parts") or []:
        if p.get("function_call"):
            print("  → calls", p["function_call"]["name"], p["function_call"].get("args"))
        elif p.get("text"):
            print("\nagent:", p["text"].strip())
'
echo
ok "Local test passed. Same code, same contract: now package and ship it."
