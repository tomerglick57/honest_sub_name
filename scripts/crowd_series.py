"""Reduce crowd_coactivity.jsonl to per-bucket shares with Wilson CIs."""
import json, pathlib, sys
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.slant import wilson

from collections import Counter
rows = [json.loads(l) for l in open("data/out/crowd_coactivity.jsonl") if l.strip()]
rows = [r for r in rows if r["sub"] in ("pics", "aww")]  # other subs' rows are read by deep_series.py
# r/aww is the r/pics baseline here (the r/pics monitor and the audit page). Its
# 2012-22 buckets were later extended from 80 to 400 authors for the deep dives
# (scripts/deep_series.py reads those directly); the rows are in seeded-shuffle
# order, so capping r/aww at r/pics' sample size per bucket keeps the very
# authors those pages were built on.
cap = Counter((r["sub"], r["bucket"]) for r in rows if r["sub"] == "pics")
seen = Counter()
kept = []
for r in rows:
    k = (r["sub"], r["bucket"])
    seen[k] += 1
    if r["sub"] == "aww" and cap.get(("pics", r["bucket"])) and seen[k] > cap[("pics", r["bucket"])]:
        continue
    kept.append(r)
rows = kept
by = defaultdict(lambda: [0, 0])
hits = defaultdict(Counter)  # triggering subs, stored only by the 400-author runs
for r in rows:
    k = (r["sub"], r["bucket"])
    by[k][1] += 1
    by[k][0] += bool(r["political"])
    for s in r.get("hit", []):
        hits[k][s] += 1
out = defaultdict(dict)
for (sub, b), (k, n) in sorted(by.items()):
    lo, hi = wilson(k, n)
    out[sub][b] = {"share": round(k / n, 4), "n": n,
                   "ci": [round(lo, 4), round(hi, 4)],
                   "hits": [s for s, _ in hits[(sub, b)].most_common(4)]}
pathlib.Path("data/out/crowd_series.json").write_text(json.dumps(out, indent=1))
for sub in out:
    print(f"r/{sub}:")
    for b, v in out[sub].items():
        print(f"  {b}: {v['share']:6.1%}  (n={v['n']})")
