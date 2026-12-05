#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

PORT="${VIZ_PORT:-47621}"
MODE="${VIZ_MODE:-}"
WINDOW="${VIZ_WINDOW:-1280,800}"
PROFILE="${XDG_CACHE_HOME:-$HOME/.cache}/spotatui-visualizer/chrome"

URL="http://127.0.0.1:${PORT}"
if [[ -n "$MODE" ]]; then
  URL="${URL}/?mode=${MODE}"
fi

python3 "$ROOT/server.py" --port "$PORT" &
SERVER_PID=$!
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for _ in $(seq 1 60); do
  if curl --silent --fail "http://127.0.0.1:${PORT}/api/state" >/dev/null; then
    break
  fi
  sleep 0.1
done

FLAGS=(--user-data-dir="$PROFILE" --window-size="$WINDOW")
if [[ "${VIZ_FULLSCREEN:-0}" == "1" ]]; then
  FLAGS+=(--start-fullscreen)
fi

if command -v google-chrome >/dev/null 2>&1; then
  google-chrome --app="$URL" "${FLAGS[@]}"
elif command -v chromium >/dev/null 2>&1; then
  chromium --app="$URL" "${FLAGS[@]}"
else
  xdg-open "$URL"
  wait "$SERVER_PID"
fi
