#!/usr/bin/env bash
# Launch the replay arms in parallel. Each writes data/out/jevstiller_trial/runs/<name>/, logs/<name>.log and
# logs/<name>.analysis.txt. PY must have jevstiller 0.3.4 installed (see README.md).
#   scripts/jevstiller_trial/run_arms.sh small     # the six bge-small arms
#   scripts/jevstiller_trial/run_arms.sh base      # drop-in and gated on bge-base
#   PY=<0.4.0 venv>/bin/python scripts/jevstiller_trial/run_arms.sh floor   # confidence_floor 0.8 (jevstiller 0.4.0)
#   PY=<0.4.0 venv>/bin/python scripts/jevstiller_trial/run_arms.sh calib   # floor 0.8 + a bigger calibration set
set -u
SCRIPTS=$(cd "$(dirname "$0")" && pwd)
DATA="$SCRIPTS/../../data/out/jevstiller_trial"
PY=${PY:-$DATA/.venv/bin/python}
cd "$DATA" && mkdir -p logs
run() {  # name, replay args...
  local name=$1; shift
  ( $PY "$SCRIPTS/replay.py" --name "$name" "$@" > "logs/$name.log" 2>&1 \
    && $PY "$SCRIPTS/analyze.py" "runs/$name" > "logs/$name.analysis.txt" 2>&1; echo "ARM $name exit $?" >> logs/arms_done.txt ) &
}
case "${1:-small}" in
  small)
    run main          --encoder small --target 0.98 --label-target probs --order prod --newsubs
    run hard          --encoder small --target 0.98 --label-target hard  --order prod
    run t95           --encoder small --target 0.95 --label-target probs --order prod
    run t99           --encoder small --target 0.99 --label-target probs --order prod
    run seq           --encoder small --target 0.98 --label-target probs --order seq
    run gated         --encoder small --target 0.98 --label-target hard  --order prod --variant gated
    ;;
  base)
    run base          --encoder base  --target 0.98 --label-target probs --order prod --newsubs
    run base_gated    --encoder base  --target 0.98 --label-target hard  --order prod --variant gated
    ;;
  floor)
    run ctl040          --encoder small --target 0.98 --order prod --limit 60000     # no floor: must equal 0.3.4
    run floor_small     --encoder small --target 0.98 --order prod --floor 0.8 --newsubs
    run floor_base      --encoder base  --target 0.98 --order prod --floor 0.8 --newsubs
    run floor_small_t99 --encoder small --target 0.99 --order prod --floor 0.8 --newsubs
    run floor_base_t99  --encoder base  --target 0.99 --order prod --floor 0.8 --newsubs
    ;;
  calib)   # the Jevstiller session's test: more calibration rows (calib_fraction 0.5, audit 5%)
    run calib_small --encoder small --target 0.98 --order prod --floor 0.8 --calib-fraction 0.5 --audit-rate 0.05 --newsubs
    run calib_base  --encoder base  --target 0.98 --order prod --floor 0.8 --calib-fraction 0.5 --audit-rate 0.05 --newsubs
    ;;
esac
wait
