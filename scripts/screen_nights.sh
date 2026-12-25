#!/usr/bin/env bash
# The rest of the 76-sub screening, nights only (00:00-06:55). The 26b on the shared host (SORT_BASE) sorts every sub;
# only subs with politics go to gemma-4-31b-qat in this PC's LM Studio (LMS_BASE). See LABELER=split in screen_subs.sh.
#
# What is installed is `sort`: only the 26b's sorting, on SORT_BASE. On 2026-12-24 the user asked not to run the night on
# this PC (its GPU is busy) and agreed to the sorting: here that is downloading posts and sending titles, at the lowest
# priority. It never loads the 31b or stops a container. While the archive is down it sorts what a mirror has instead
# (scripts/sort_mirror.sh), with provisional verdicts. `run`, both stages, is for when the 31b has a host again.
#
# One start = one night: it takes the subs not finished yet, in order, stops at 06:55 and exits. Whatever starts it
# holds no state, so a restart costs at most the batch in flight. `install` adds a Windows scheduled task that starts
# `sort` at 00:02 and at logon (WSL here has no systemd or cron); started outside the window it exits at once.
#
#   scripts/screen_nights.sh sort        sort until 06:55
#   scripts/screen_nights.sh run         sort and label until 06:55; needs the 31b at LMS_BASE
#   scripts/screen_nights.sh status      what is left; touches nothing
#   scripts/screen_nights.sh install     (or uninstall) the Windows task
#   scripts/screen_nights.sh load        (or unload) the 31b; the worker calls it when a sub first needs it
#
# The 31b is loaded only when the GPU has room (NEED_MB) and unloaded after each sub, unless it was already loaded. To
# make room, one container on this PC may be stopped, at night only: GPU_SERVICE in local.env (not in git), none if unset.
# (The user's OK for that lapsed when the run left this PC: ask again before using `run` here.) It is started again after
# each sub, and always by 07:00. If there is still no room, the night goes on downloading and sorting, and the 31b's
# subs wait.
set -u
cd "$(dirname "$0")/.."
# started by Windows there is no login shell, and the system python3 lacks the packages
python3 -c 'import requests, zstandard' 2>/dev/null || export PATH=$HOME/miniconda3/bin:$PATH
MODEL=google/gemma-4-31b-qat
TASK=honest-sub-screening
export LMS_BASE=${LMS_BASE:-http://192.168.1.50:1234} SORT_BASE=${SORT_BASE:-http://192.168.1.185:1234}
NEED_MB=${NEED_MB:-20500}  # the 17.7 GB file plus its 8k context
SUBS_ALL=${SUBS_ALL:-"WatchPeopleDieInside IAmA gadgets gifs Documentaries Libertarian EatCheapAndHealthy NetflixBestOf
lifehacks InternetIsBeautiful history photoshopbattles ContagiousLaughter tifu UpliftingNews sports AnimalsBeingDerps
philosophy Futurology rarepuppers dataisbeautiful science GetMotivated LifeProTips wholesomememes democrats Israel nosleep
FunnyAnimals Fitness listentothis Palestine FoodPorn television stocks dadjokes NintendoSwitch PS5 Jokes WritingPrompts
technology TwoXChromosomes explainlikeimfive tattoos books confession Bitcoin europe nfl DIY Parenting conspiracy
askscience Conservative worldnews nba movies CryptoCurrency Showerthoughts leagueoflegends personalfinance soccer
gardening wallstreetbets anime ChatGPT politics travel news Music buildapc Minecraft pcmasterrace AmItheAsshole
relationship_advice AskReddit"}
UNTIL=${UNTIL:-$(date -d 'today 06:55' +%s)}
MIN_FREE_MB=${MIN_FREE_MB:-2000}  # on this disk and on CENSUS_STORE's; never fill either
# New subs' posts go here (D:, the user's choice 2026-12-24), linked from data/census/<sub>. This script never creates
# the folder: without D: mounted, /mnt/d would be an ordinary folder on the Linux disk.
export CENSUS_STORE=${CENSUS_STORE:-/mnt/d/data_for_projects/honest_sub_name/census}
WIN=${WIN:-/mnt/c/Windows/System32}
MARK=logs/screen_nights.loaded  # exists while a 31b this script loaded may still be loaded; survives a crash
STOPPED=logs/screen_nights.stopped  # holds SERVICE's name while this script keeps it stopped; survives a crash
[ ! -f local.env ] || . ./local.env
SERVICE=${GPU_SERVICE:-$(cat "$STOPPED" 2>/dev/null)}
DOCKER=${DOCKER:-docker}
NOROOM=logs/screen_nights.noroom  # stopping SERVICE was not enough tonight: don't stop it again for the next sub
CHECKED=data/out/labeler_check/replay_ok.$(tr -c 'a-zA-Z0-9\n' _ <<<"${LMS_BASE#http://}")
export MIRROR_STORE=${MIRROR_STORE:-${CENSUS_STORE%/*}/mirror}
PROBE=${PROBE:-https://arctic-shift.photon-reddit.com/api/time_series?key=r/nfl/posts/count&precision=month}
mode=${1:-status}
child=

stamp() { date '+%m-%d %H:%M'; }

# Finished = the census has every month, and >=98% of the front-page posts and every month's share are labeled.
# (The labeler's own "done:" line also appears when every batch failed.) For `sort` a sub that waits for the 31b is done.
remaining() {
  python3 - "$mode" $SUBS_ALL <<'PY'
import json, pathlib, sys
left = []
for s in sys.argv[2:]:
    if sys.argv[1] in ("sort", "mirror") and pathlib.Path(f"data/out/sort26/{s}.json").exists():
        continue
    if sys.argv[1] == "mirror" and pathlib.Path(f"data/out/sort26_mirror/{s}.json").exists():
        continue
    try:
        census = json.loads(pathlib.Path(f"data/census/{s}/_done.json").read_text())
        months = json.loads(pathlib.Path(f"data/out/screen/{s}.json").read_text())["months"]
        posts, n = (sum(m[k] for m in months) for k in ("fp_posts", "fp_n"))
        ok = not census["missing"] and posts and n >= 0.98 * posts and all(
            m["fp_share"] is not None for m in months if m["fp_posts"])
    except (OSError, ValueError, KeyError):
        ok = False
    if not ok:
        left.append(s)
print(*left)
PY
}

repair() {  # a kill mid-write can cut a file's last line, and some readers don't skip one
  python3 - "$@" <<'PY'
import pathlib, sys
for s in sys.argv[1:]:
    fp = pathlib.Path("data/out/frontpage")
    for f in (fp / f"{s}.labels.jsonl", fp / f"{s}.sort26.jsonl", pathlib.Path(f"data/census/{s}/_log.jsonl")):
        b = f.read_bytes() if f.exists() else b""
        if b and not b.endswith(b"\n"):
            f.write_bytes(b[:b.rfind(b"\n") + 1])
            print(f"   repaired a cut last line in {f}")
PY
}

lms_state() {  # LM Studio: loaded | not-loaded | absent; anything else that answers: other
  curl -s -m 20 "$LMS_BASE/api/v0/models" | python3 -c "
import json, sys
try: d = json.load(sys.stdin)['data']
except Exception: print('other'); sys.exit()
print(next((m.get('state', 'not-loaded') for m in d if m['id'] == '$MODEL'), 'absent'))"
}

gpu_free_mb() { ${NVSMI:-nvidia-smi} --query-gpu=memory.free --format=csv,noheader,nounits | head -1 | tr -dc 0-9; }

service_down() {
  [ -n "$SERVICE" ] && [ "$(date +%s)" -lt "$UNTIL" ] && [ ! -e "$NOROOM" ] || return 0  # never by day
  [ "$($DOCKER inspect -f '{{.State.Running}}' "$SERVICE" 2>/dev/null)" = true ] || return 0  # off already: not ours
  echo "$SERVICE" > "$STOPPED"
  echo "== $(stamp) stop $SERVICE"
  $DOCKER stop -t 30 "$SERVICE" >/dev/null
  for _ in $(seq 20); do [ "$(gpu_free_mb)" -ge "$NEED_MB" ] && break; sleep 1; done  # its memory takes a moment to go
}

service_up() {
  [ -e "$STOPPED" ] || return 0
  for _ in 1 2 3; do
    $DOCKER start "$SERVICE" >/dev/null
    # a stop cut short by the end of the night can still land, up to its 30 s, after this start
    while [ $(($(date +%s) - $(stat -c %Y "$STOPPED"))) -lt ${SETTLE:-40} ]; do sleep 1; done
    if [ "$($DOCKER inspect -f '{{.State.Running}}' "$SERVICE" 2>/dev/null)" = true ]; then
      rm -f "$STOPPED"; echo "== $(stamp) started $SERVICE again"; return 0
    fi
    sleep 2
  done
  echo "!! $SERVICE did not start again: docker start $SERVICE"
}

model_up() {
  case "$(lms_state)" in
    loaded) echo "   $MODEL is already loaded" ;;
    absent) echo "!! $LMS_BASE has no $MODEL"; return 1 ;;
    not-loaded)
      free=$(gpu_free_mb)
      [ "${free:-0}" -ge "$NEED_MB" ] || { service_down; free=$(gpu_free_mb); }
      [ "${free:-0}" -ge "$NEED_MB" ] || { echo "!! the 31b needs $NEED_MB MB of GPU memory, ${free:-?} are free: left for later"; touch "$NOROOM"; return 1; }
      echo "$LMS_BASE" > "$MARK"
      curl -s -m 600 -X POST "$LMS_BASE/api/v1/models/load" -H 'Content-Type: application/json' \
        -d "{\"model\":\"$MODEL\",\"context_length\":8192}" | tr -d '\n '; echo
      [ "$(lms_state)" = loaded ] || { echo "!! $MODEL did not load"; return 1; } ;;
  esac
  LMS_MODEL=$MODEL python3 -c "from honest_sub.llm import discover; print('   serving from', discover())" 2>&1 | tail -1
  return "${PIPESTATUS[0]}"
}

# Before its first production label the 31b on LMS_BASE must repeat what it said on .185: 600 titles in their original
# batches (labeler_check.py replay; .185 itself repeated 597-600 of them). Under 97% the 31b's subs wait for a person.
same_labels() {
  [ -e "$CHECKED" ] && return 0
  local r=data/out/labeler_check/replay.json
  cp -p "$r" "$r.before" 2>/dev/null
  { LMS_MODEL=$MODEL python3 scripts/labeler_check.py replay --concurrency "${GEMMA_CONC:-2}" > logs/replay_31b.log 2>&1 && ! grep -q '!!' logs/replay_31b.log; } ||
    { mv "$r.before" "$r" 2>/dev/null; echo "!! the label check did not finish: $(tail -1 logs/replay_31b.log)"; return 1; }
  local same; same=$(python3 -c "import json; d = json.load(open('$r')).values(); s, n = (sum(x[k] for x in d) for k in ('same', 'n')); print(s, n, int(s >= 0.97 * n))")
  mv "$r" "$r.${LMS_BASE##*/}"; mv "$r.before" "$r" 2>/dev/null
  echo "   label check: ${same% *} (same, of)"
  [ "${same##* }" = 1 ] && echo "$same" > "$CHECKED" || { echo "$same" > "$CHECKED.failed"; return 1; }
}

model_down() {
  [ -e "$MARK" ] || return 0
  echo "== $(stamp) unload the 31b"
  curl -s -m 120 -X POST "$LMS_BASE/api/v1/models/unload" -H 'Content-Type: application/json' \
    -d "{\"instance_id\":\"$MODEL\"}" | tr -d '\n '; echo
  [ "$(lms_state)" = loaded ] && echo "!! $MODEL is still loaded" || rm -f "$MARK"
}

stop_screening() {
  [ -n "$child" ] || return 0
  kill -TERM -- -"$child" 2>/dev/null || kill -TERM "$child" 2>/dev/null  # just started: no group of its own yet
  for _ in $(seq 60); do kill -0 "$child" 2>/dev/null || break; sleep 1; done
  kill -KILL -- -"$child" 2>/dev/null  # anything of its group still running
  wait "$child" 2>/dev/null
  child=
}

free_mb() { df -BM --output=avail "$1" 2>/dev/null | tail -1 | tr -dc 0-9; }

disk_ok() {
  local d free
  [ -d "$CENSUS_STORE" ] || { echo "!! $CENSUS_STORE is not there (is D: connected?): stopping"; return 1; }
  for d in . "$CENSUS_STORE"; do
    free=$(free_mb "$d")
    [ "${free:-0}" -ge "$MIN_FREE_MB" ] || { echo "!! ${free:-0} MB free at $d, under $MIN_FREE_MB: stopping"; return 1; }
  done
}

finish() { stop_screening; repair $left; model_down; service_up; echo "== $(stamp) exits, $(remaining | wc -w) subs left"; }

archive_up() { curl -s -m 30 "$PROBE" | grep -q '"value"'; }

case "$mode" in
  status)
    left=$(remaining)
    echo "$(wc -w <<<"$SUBS_ALL") subs, $(wc -w <<<"$left") left: $left"
    mode=sort; left=$(remaining); echo "still to sort: $(wc -w <<<"$left")"
    python3 - <<'PY'
import json, pathlib
done = {f.name: f for d in ("sort26_mirror", "sort26") for f in pathlib.Path("data/out", d).glob("*.json")}
for _, f in sorted(done.items()):
    d = json.loads(f.read_text())
    print("  provisional," if f.parent.name == "sort26_mirror" else "  final,", end="")
    print(f"  r/{d['sub']}: " + ", ".join(f"{y} {v:.1%}" for y, v in d["years"].items()) + (" quiet" if d["quiet"] else " needs the 31b"))
PY
    exit ;;
  load)
    [ "${NO31:-0}" = 1 ] && { echo "   sorting only: left for the 31b"; exit 1; }
    [ -e "$CHECKED.failed" ] && { echo "!! the 31b here did not repeat its .185 labels ($(cat "$CHECKED.failed")): not used"; exit 1; }
    model_up && same_labels || { model_down; service_up; exit 1; }; exit ;;
  unload) model_down; service_up; exit ;;
  uninstall)
    exec "$WIN/schtasks.exe" /delete /tn "$TASK" /f ;;
  install)
    # conhost --headless: no console window at midnight
    args="--headless wsl.exe -d $WSL_DISTRO_NAME -u $(id -un) --cd $PWD -- scripts/screen_nights.sh sort"
    exec "$WIN/WindowsPowerShell/v1.0/powershell.exe" -NoProfile -Command "
      Register-ScheduledTask -Force -TaskName '$TASK' -Description 'r/ screening, sorting on the LAN host only, 00:00-06:55, removes itself when done' \
        -Action (New-ScheduledTaskAction -Execute conhost.exe -Argument '$args') \
        -Trigger (New-ScheduledTaskTrigger -Daily -At 00:02), (New-ScheduledTaskTrigger -AtLogOn -User \$env:USERNAME) \
        -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries \
                   -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 8)) | Format-List TaskName, State" ;;
  run) ;;
  sort) export NO31=1; renice -n 19 $$ >/dev/null; ionice -c 3 -p $$ ;;
  *) echo "usage: $0 [sort|run|status|install|uninstall|load|unload]"; exit 2 ;;
esac

exec 9>logs/screen_nights.lock
flock -n 9 || exit 0  # tonight's run is already going
exec >>logs/screen_nights.log 2>&1
[ "$(date +%s)" -lt "$UNTIL" ] || { model_down; service_up; exit 0; }  # by day: only clean up after a night that crashed
left=$(remaining)
if [ -z "$left" ]; then
  model_down; service_up
  echo "== $(stamp) nothing left to $mode: removing the task"
  "$WIN/schtasks.exe" /delete /tn "$TASK" /f
  exit
fi
rm -f "$NOROOM"
trap finish EXIT
trap 'exit 143' TERM INT HUP
echo "== $(stamp) $(wc -w <<<"$left") subs left, until $(date -d "@$UNTIL" +%H:%M), $(free_mb .) MB free here, $(free_mb "$CENSUS_STORE") MB for posts; 26b on $SORT_BASE$([ $mode = sort ] || echo ", 31b on $LMS_BASE")"
export LMS_MODEL=$MODEL
repair $left  # after a crash; appending to a cut line would lose the next label too
disk_ok || exit 1
worker="env LABELER=split KEEP_CENSUS=1 scripts/screen_subs.sh"
if [ "$mode" = sort ] && ! archive_up; then
  mode=mirror; m=$(remaining); mode=sort
  if [ -n "$m" ]; then
    left=$m worker=scripts/sort_mirror.sh
    echo "   the archive is down: sorting $(wc -w <<<"$left") subs from the mirror"
  fi
fi
until [ "$worker" = scripts/sort_mirror.sh ] || archive_up; do  # posts come from there; without it only a sub already downloaded could go on
  [ -n "${told:-}" ] || echo "   the archive is down: trying every 15 minutes"; told=1
  sleep "${ARCHIVE_WAIT:-900}" 9>&- & wait $!
  [ "$(date +%s)" -lt "$UNTIL" ] || exit 0
done
# If this script alone is killed, the worker still ends at the window's end and keeps the lock until then.
SUBS="$left" setsid timeout -k 60 $((UNTIL - $(date +%s) + 60)) $worker &
child=$!
while kill -0 "$child" 2>/dev/null; do
  [ "$(date +%s)" -lt "$UNTIL" ] || { echo "== $(stamp) time is up"; break; }
  disk_ok || break
  sleep "${POLL:-20}" 9>&-
done
