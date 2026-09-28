"""The final student of a run, on day one of 12 subs it never saw (labeled gemma-only after the credit ran out).

    python analyze_newsubs.py runs/<name>

No Jev answers exist for these titles, so agreement is with gemma's published labels. Reference points: Jev at
confidence >= 0.8 agreed with gemma 96% on r/pics (typesafe_trial, 1,011 titles); coverage here is what the
student would answer before learning anything from these subs, minus nothing for the 2% audit.
"""
import json
import pathlib
import sys
from collections import Counter, defaultdict

import numpy as np

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
run = pathlib.Path(sys.argv[1])
D = np.load(run / "newsubs.npz")
N = [json.loads(l) for l in open(HERE / "newsubs.jsonl")]
acc, lab, conf = D["accepted"], D["student_label"], D["student_conf"]
peak = (4 * conf - 1) / 3
prod = np.array([r["prod"] for r in N])
subs = np.array([r["sub"] for r in N])
floor = json.loads((run / "meta.json").read_text())["args"].get("floor", 0.0)
kept = acc if floor >= 0.8 else acc & (peak >= 0.8)   # local answers the hybrid gate keeps (with a floor: all)
print(f"{run.name}: {len(N):,} titles in 12 new subs")
print(f"local answers {acc.mean():.1%} of titles; kept by the 0.8 gate {kept.mean():.1%}; "
      f"agreement with gemma on kept answers {(lab[kept] == prod[kept]).mean():.2%}")
print("gemma label -> student (kept answers that differ):",
      dict(Counter(f"{a}->{b}" for a, b in zip(prod[kept], lab[kept]) if a != b).most_common(8)))
for c in "OPLR":
    m = prod == c
    print(f"  gemma={c}: n {m.sum():7,}  answered locally & kept {kept[m].mean():6.1%}  of those same label "
          f"{(lab[m & kept] == c).mean() if (m & kept).any() else float('nan'):.1%}")
print(f"{'sub':22s} {'n':>7s} {'local':>7s} {'kept':>7s} {'agree':>7s} | pol share gemma  if-kept-local")
for s in dict.fromkeys(subs):
    m = subs == s
    pol_g = (prod[m] != "O").mean()
    sim = np.where(kept[m], lab[m], prod[m])            # student where kept, gemma elsewhere
    pol_s = (sim != "O").mean()
    print(f"{s:22s} {m.sum():7,} {acc[m].mean():7.1%} {kept[m].mean():7.1%} "
          f"{(lab[m & kept] == prod[m & kept]).mean():7.2%} | {pol_g:6.1%}  {pol_s:6.1%}")
