#!/usr/bin/env bash
# Jevstiller in front of TypeSafe Jev for the hybrid labeler (config: scripts/jevstiller.toml).
#   scripts/jevstiller.sh start    # start the proxy unless it is up; print its URL once it is ready
#   scripts/jevstiller.sh status   # each task's report: local share, audit agreement, Jev calls avoided
#   scripts/jevstiller.sh stop
# screen_subs.sh calls `start` and exports TYPESAFE_BASE_URL; honest_sub/typesafe.py reads it. Install once with
#   uv tool install "jevstiller[gpu]==0.4.0"
# `start` refuses when the proxy's confidence floor differs from the hybrid's gate (honest_sub.topic_jev.THRESH):
# the floor is what keeps Jev's "unsure" titles going to gemma. Safe to call from several lanes at once.
set -u
cd "$(dirname "$0")/.."
CONF=scripts/jevstiller.toml
JV=${JEVSTILLER_BIN:-$(command -v jevstiller || echo "$HOME/.local/bin/jevstiller")}
[ -x "$JV" ] || { echo "jevstiller not installed: uv tool install \"jevstiller[gpu]==0.4.0\"" >&2; exit 1; }
read -r HOST PORT DATA FLOOR < <("$JV" config --config "$CONF" 2>/dev/null | python3 -c \
  'import json, sys; c = json.load(sys.stdin); print(c["host"], c["port"], c["data_dir"], c["confidence_floor"])' 2>/dev/null)
[ -n "${PORT:-}" ] || { "$JV" config --config "$CONF" >/dev/null; echo "can't read $CONF" >&2; exit 1; }
URL="http://$HOST:$PORT"
TOKEN="$DATA/admin.token"
PIDF="$DATA/serve.pid"
LOG=logs/jevstiller.log
ready() { curl -sf "$URL/readyz" >/dev/null 2>&1; }

case "${1:-status}" in
  start)
    python3 -c "import sys; from honest_sub.topic_jev import THRESH; sys.exit(abs(THRESH - float('$FLOOR')) > 1e-9)" || {
      echo "confidence_floor $FLOOR in $CONF differs from the hybrid's gate (honest_sub.topic_jev.THRESH)" >&2; exit 1; }
    mkdir -p "$DATA" logs && chmod 700 "$DATA"
    exec 9>"$DATA/start.lock" && flock 9            # one lane starts it, the others wait and reuse it
    if ! ready; then
      [ -s "$TOKEN" ] || (umask 077; head -c 32 /dev/urandom | base64 | tr -d '/+=' > "$TOKEN")
      nohup "$JV" serve --config "$CONF" --admin-token-file "$TOKEN" >> "$LOG" 2>&1 9>&- &   # the lock stays here
      echo $! > "$PIDF"
      for _ in $(seq 180); do
        ready && break
        kill -0 "$(cat "$PIDF")" 2>/dev/null || { echo "jevstiller exited; see $LOG" >&2; exit 1; }
        sleep 1
      done
      ready || { echo "jevstiller not ready after 180 s; see $LOG" >&2; exit 1; }
    fi
    echo "$URL"
    ;;
  status)
    ready || { echo "jevstiller is not running ($URL)"; exit 1; }
    keys=$(curl -sf -H "Authorization: Bearer $(cat "$TOKEN")" "$URL/jevstiller/v1/tasks" |
           python3 -c 'import json, sys; print(" ".join(t["key"] for t in json.load(sys.stdin)))')
    [ -n "$keys" ] || echo "jevstiller at $URL: no task yet (a question becomes a task after 50 answered requests)"
    for k in $keys; do "$JV" admin --url "$URL" --token-file "$TOKEN" status "$k"; echo; done
    ;;
  stop)
    if [ -s "$PIDF" ] && kill "$(cat "$PIDF")" 2>/dev/null; then
      for _ in $(seq 30); do ready || break; sleep 1; done
      echo "stopped"
    else
      echo "not running (no live pid in $PIDF)"
    fi
    rm -f "$PIDF"
    ;;
  *) echo "usage: $0 start|status|stop" >&2; exit 2 ;;
esac
