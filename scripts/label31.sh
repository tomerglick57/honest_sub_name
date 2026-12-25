#!/usr/bin/env bash
# The 31b's part of the screening, on the LAN host's LM Studio (2026-12-25: the user freed the host for it). Labels the
# front pages of the subs the 26b found political: r/europe from its census, the others from the mirror's posts
# (scripts/census_mirror.py), so their series is partial until the archive is back.
#
# The host has production work of its own. Its model is off by the administrator's switch, and this only runs while it
# stays off (checked every 2 s): scripts/host31.ps1 watches the switch over SSH, and the same SSH connection carries the only route to the
# 31b (LM Studio listens on the host's loopback). Switch on -> model unloaded, connection closed, labeling stops; a
# rerun continues. Port 1234, where the host's own model is served, is never used.
#
#   scripts/label31.sh          run until done (logs/label31.log)
# local.env (not in git) names the host and the switch: HOST31, an SSH alias, and SWITCH31, a file on the host.
set -u
cd "$(dirname "$0")/.."
python3 -c 'import requests, zstandard' 2>/dev/null || export PATH=$HOME/miniconda3/bin:$PATH
[ ! -f local.env ] || . ./local.env
HOST=${HOST31:?name the LAN host in local.env}
SSH=${SSH:-ssh}
PORT=${PORT31:-12350}
SWITCH=${SWITCH31:?name the model switch file in local.env}
SUBS=${SUBS:-"europe news Music AskReddit nba soccer Showerthoughts ChatGPT CryptoCurrency wallstreetbets conspiracy worldnews Conservative politics"}
MIRROR_STORE=${MIRROR_STORE:-/mnt/d/data_for_projects/honest_sub_name/mirror}
export GEMMA_CONC=${GEMMA_CONC:-4}  # the host is ours for now; 2 when it is shared
export LMS_BASE=http://127.0.0.1:$PORT LMS_MODEL=google/gemma-4-31b-qat
link= child=
stamp() { date '+%m-%d %H:%M'; }
remote() { timeout "$1" $SSH -o BatchMode=yes -o ConnectTimeout=10 "$HOST" "$2"; }

finish() {
  [ -z "$link" ] || kill -KILL "$link" 2>/dev/null  # the route goes first: a late request would load the model again
  [ -z "$child" ] || { kill -TERM -- -"$child" 2>/dev/null; for _ in $(seq 20); do kill -0 "$child" 2>/dev/null || break; sleep 0.5; done; kill -KILL -- -"$child" 2>/dev/null; }
  [ -z "$link" ] || remote 60 'powershell -NoProfile -Command "& (Join-Path $env:USERPROFILE .lmstudio\bin\lms.exe) unload google/gemma-4-31b-qat"' 2>&1 | grep -v CLIXML | tr -d '\r' | sed -n '/[Uu]nloaded\|loaded/p' | head -2
  echo "== $(stamp) exits"
}

work() {
  scripts/screen_nights.sh load || exit 1  # already loaded: runs the label check, once per host
  for sub in $SUBS; do
    echo "== r/$sub $(date +%H:%M)"
    dir=data/census part=
    [ -s "data/census/$sub/_done.json" ] || { dir=$MIRROR_STORE; part=--mirror; }
    CENSUS_DIR=$dir python3 scripts/frontpage_label.py "$sub" --n 10 --sample 0 --concurrency "$GEMMA_CONC" --labeler gemma \
      > "logs/frontpage_label_$sub.log" 2>&1 || { echo "   !! stopped: $(tail -1 "logs/frontpage_label_$sub.log")"; exit 1; }
    CENSUS_DIR=$dir python3 scripts/control_series.py "$sub" $part > "logs/screen_31b_$sub.log" 2>&1
    echo "   $(tail -1 "logs/frontpage_label_$sub.log"); $(grep '^all:' "logs/screen_31b_$sub.log")"
  done
  echo "all labeled"
}
[ "${1:-}" != work ] || { work; exit; }

exec 9>logs/screen_nights.lock  # one LAN job at a time: the nightly sort takes the same lock
flock -n 9 || { echo "another screening job is running"; exit 1; }
[ -t 1 ] || exec >>logs/label31.log 2>&1
renice -n 19 $$ >/dev/null
trap finish EXIT
trap 'exit 143' TERM INT HUP
echo "== $(stamp) start: $(wc -w <<<"$SUBS") subs, $GEMMA_CONC requests at a time"
: > logs/label31.link
$SSH -o BatchMode=yes -o ConnectTimeout=10 -o ExitOnForwardFailure=yes -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
  -L "127.0.0.1:$PORT:127.0.0.1:1235" "$HOST" \
  "powershell -NoProfile -NonInteractive -EncodedCommand $(sed "s|@SWITCH@|$SWITCH|" scripts/host31.ps1 | iconv -f UTF-8 -t UTF-16LE | base64 -w0)" > logs/label31.link 2>/dev/null 9>&- < /dev/null &
link=$!
until grep -q READY logs/label31.link; do
  kill -0 "$link" 2>/dev/null || { echo "!! the 31b is not available: $(tr -d '\r' < logs/label31.link | tail -1)"; link=; exit 1; }
  sleep 1
done
echo "   31b loaded on $HOST: $(tr -d '\r' < logs/label31.link | grep READY)"
setsid "$0" work 9>&- &
child=$!
while kill -0 "$child" 2>/dev/null; do
  # ssh itself outlives the host's script while requests are open, so its last word counts, not only its exit
  if grep -q 'SWITCH ON\|UNLOADED' logs/label31.link || ! kill -0 "$link" 2>/dev/null; then
    kill -KILL "$link" 2>/dev/null
    echo "!! $(stamp) the host's side ended ($(tr -d '\r' < logs/label31.link | tail -1)): stopping"; exit 3
  fi
  sleep 0.5 9>&-
done
wait "$child"; code=$?; child=
exit "$code"
