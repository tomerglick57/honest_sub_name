#!/usr/bin/env bash
# Screen big non-political subs with the r/pics front-page method, 2023 on:
# census each sub, label every day's top 10, write data/out/screen/<sub>.json.
# LABELER=hybrid (default) sends titles to TypeSafe Jev first and only the
# low-confidence fifth to the LAN model (2 concurrent: the host is shared);
# LABELER=gemma is the all-LAN path. Subs run one after another; each sub's
# census overlaps its own labeling (--follow). Resumable: rerun to continue.
# With the hybrid, Jev calls go through a local Jevstiller proxy
# (scripts/jevstiller.sh, confidence floor = the hybrid's 0.8 gate), which
# answers most titles itself: ~1.9x titles per credit with the screening numbers
# unchanged in the replay (scripts/jevstiller_trial). JEVSTILLER=0 calls Jev
# directly. Two lanes share one proxy.
# LABELER=split (scripts/screen_nights.sh): the 26b at SORT_BASE labels every sub
# into <sub>.sort26.jsonl; a sub under 4% political in every year keeps those
# labels, without sides, and only the others go to the 31b at LMS_BASE.
# CENSUS_STORE=<existing folder>: a sub with no census yet gets it there, with a link at data/census/<sub>.
set -u
cd "$(dirname "$0")/.."
SUBS=${SUBS:-"funny interestingasfuck Damnthatsinteresting facepalm MadeMeSmile OldSchoolCool aww"}
LABELER=${LABELER:-hybrid}
GEMMA_CONC=${GEMMA_CONC:-2}  # set to 1 when running two lanes side by side
JEVSTILLER=${JEVSTILLER:-1}
CENSUS_STORE=${CENSUS_STORE:-}
KEEP_CENSUS=${KEEP_CENSUS:-0}  # 1: a sub whose census is complete is not fetched again (scripts/screen_nights.sh)
if [ "$LABELER" = hybrid ] && [ "$JEVSTILLER" = 1 ]; then
  TYPESAFE_BASE_URL=$(scripts/jevstiller.sh start) || { echo "!! jevstiller did not start; JEVSTILLER=0 calls Jev directly"; exit 1; }
  export TYPESAFE_BASE_URL
  echo "== Jev calls through Jevstiller at $TYPESAFE_BASE_URL"
fi
for sub in $SUBS; do
  echo "== r/$sub $(date +%H:%M) ($LABELER)"
  if [ -n "$CENSUS_STORE" ] && [ ! -e "data/census/$sub" ] && [ ! -L "data/census/$sub" ]; then
    { [ -d "$CENSUS_STORE/$sub" ] || mkdir "$CENSUS_STORE/$sub"; } && ln -s "$CENSUS_STORE/$sub" "data/census/$sub" ||
      { echo "   !! no folder for r/$sub in $CENSUS_STORE; skipped"; continue; }
  fi
  if [ "$KEEP_CENSUS" = 1 ] && grep -qs '"missing": \[\]' "data/census/$sub/_done.json"; then
    cpid=
  else
    rm -f "data/census/$sub/_done.json"
    # a census that dies leaves a marker too: the labeler stops waiting for it, and a rerun fetches the rest
    { python3 scripts/census.py "$sub" --since 2023-01 --workers 2 > "logs/census_$sub.log" 2>&1 ||
      echo '{"missing": ["census died"]}' > "data/census/$sub/_done.json"; } &
    cpid=$!
  fi
  # wait for the counts file; if the census dies first (bad archive reply), skip the sub
  until [ -f "data/census/$sub/_counts.json" ] || ! kill -0 "$cpid" 2>/dev/null; do sleep 5 9>&-; done  # 9: the scheduler's lock
  if [ ! -f "data/census/$sub/_counts.json" ]; then echo "   !! census r/$sub died before writing counts; skipped"; continue; fi
  labeler=$LABELER
  if [ "$LABELER" = split ]; then
    labeler=gemma sorted=data/out/frontpage/$sub.sort26.jsonl
    LMS_BASE=$SORT_BASE LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/frontpage_label.py "$sub" --n 10 --sample 0 \
      --concurrency "$GEMMA_CONC" --labeler gemma --sort --out "$sorted" --follow > "logs/frontpage_sort_$sub.log" 2>&1
    [ -z "$cpid" ] || wait "$cpid"
    python3 scripts/control_series.py "$sub" --sorted "$sorted" > "logs/screen_$sub.log" 2>&1; verdict=$?
    echo "   $(grep -m1 "^r/$sub" "logs/screen_$sub.log" || tail -1 "logs/frontpage_sort_$sub.log") | $(tail -1 "logs/census_$sub.log")"
    [ "$verdict" = 3 ] || continue  # 0: quiet and written; anything else: a later night finishes the sorting
    scripts/screen_nights.sh load || continue
  fi
  python3 scripts/frontpage_label.py "$sub" --n 10 --sample 0 --concurrency "$GEMMA_CONC" --labeler "$labeler" --follow > "logs/frontpage_label_$sub.log" 2>&1 ||
    { echo "   !! labeling r/$sub stopped: $(tail -1 "logs/frontpage_label_$sub.log")"; [ -z "$cpid" ] || wait "$cpid"
      [ "$LABELER" != split ] || scripts/screen_nights.sh unload; continue; }
  [ "$LABELER" != split ] || scripts/screen_nights.sh unload  # the GPU goes back until the next sub needs the 31b
  [ -z "$cpid" ] || wait "$cpid"
  python3 scripts/control_series.py "$sub" > "logs/screen_$sub.log" 2>&1
  echo "   $(tail -1 "logs/frontpage_label_$sub.log") | $(tail -1 "logs/census_$sub.log") | $(grep -c CHECK "logs/census_$sub.log") months flagged"
  [ -n "${TYPESAFE_BASE_URL:-}" ] && scripts/jevstiller.sh status | grep -E "^(Requests|Teacher calls|Agreement)" | sed 's/^/   jevstiller: /'
done
echo "screen_subs done $(date +%H:%M)"
