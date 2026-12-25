#!/usr/bin/env bash
# Sort subs from the mirror's posts (scripts/census_mirror.py) while the archive is down. scripts/screen_nights.sh starts
# this; it holds the lock, the window and the disk limits. Verdicts go to data/out/sort26_mirror/<sub>.json and are
# provisional: the mirror lacks 2023-01..11 and everything after 2026-02. The labels are kept by post id, so once the
# archive answers, `sort` only labels the months missing here.
set -u
cd "$(dirname "$0")/.."
[ -d "$MIRROR_STORE" ] || mkdir "$MIRROR_STORE" || exit 1
rm -f "$MIRROR_STORE"/*/_done.json
for s in $SUBS; do rm -f "$MIRROR_STORE/$s/_counts.json"; done
{ python3 scripts/census_mirror.py --out "$MIRROR_STORE" ${MIRROR_MONTHS:+--months $MIRROR_MONTHS} -- $SUBS > logs/census_mirror.log 2>&1 ||
  for s in $SUBS; do echo '{"missing": ["mirror stopped"]}' > "$MIRROR_STORE/$s/_done.json"; done; } &  # or the sorter waits on
fetch=$!
for sub in $SUBS; do
  echo "== r/$sub $(date +%H:%M) (from the mirror)"
  until [ -f "$MIRROR_STORE/$sub/_counts.json" ] || ! kill -0 "$fetch" 2>/dev/null; do sleep 1 9>&-; done
  [ -f "$MIRROR_STORE/$sub/_counts.json" ] || { echo "   !! the mirror download did not start: $(tail -1 logs/census_mirror.log)"; exit 1; }
  sorted=data/out/frontpage/$sub.sort26.jsonl
  LMS_BASE=$SORT_BASE LMS_MODEL=google/gemma-4-26b-a4b-qat CENSUS_DIR=$MIRROR_STORE python3 scripts/frontpage_label.py "$sub" \
    --n 10 --sample 0 --concurrency 2 --labeler gemma --sort --out "$sorted" --follow > "logs/frontpage_sort_$sub.log" 2>&1
  CENSUS_DIR=$MIRROR_STORE python3 scripts/control_series.py "$sub" --sorted "$sorted" --mirror > "logs/screen_mirror_$sub.log" 2>&1
  echo "   $(grep -m1 "^r/$sub" "logs/screen_mirror_$sub.log" || tail -1 "logs/frontpage_sort_$sub.log") | $(tail -1 logs/census_mirror.log)"
done
wait "$fetch"
echo "sort_mirror done $(date +%H:%M)"
