"""Day one on the 12 unseen subs for a finished `gated` run: reopen its production student and route the titles.

    python newsubs_gated.py runs/gated [small]

Answers are O/P/L/R (kept) or U (straight to gemma, no Jev call); both save a Jev call. Agreement is against
gemma's published labels (no Jev answers exist for these subs).
"""
import json
import pathlib
import sys
from collections import Counter

import numpy as np
from jevstiller import Config, Jevstiller, Task

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from honest_sub.topic_jev import QUESTION, THRESH  # noqa: E402
from replay import NoTeacher, StubEncoder  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
run = pathlib.Path(sys.argv[1])
spec = sys.argv[2] if len(sys.argv) > 2 else "small"
q = QUESTION["label"]
crit = dict(q["criteria"])
crit["U"] = {"what": f"the teacher is unsure (confidence < {THRESH}); the hybrid sends these to gemma"}
task = Task(name="topic_gated", instructions=q["instructions"], classes=crit, target_agreement=0.98)
texts = json.loads((HERE / "emb_texts.json").read_text())
tix = {t: i for i, t in enumerate(texts)}
E = np.load(HERE / f"emb_{spec}.npy", mmap_mode="r")
enc = StubEncoder((HERE / f"emb_{spec}.id").read_text(), E.shape[1])
js = Jevstiller(task, NoTeacher(), run / "state", encoder=enc, config=Config(training="manual"))
N = [json.loads(l) for l in open(HERE / "newsubs.jsonl")]
X = np.asarray(E[[tix[r["text"]] for r in N]])
prod = np.array([r["prod"] for r in N])
ev = js.evaluate([r["text"] for r in N], prod, X=X)
acc, lab = ev["accepted"], ev["student_label"].astype(str)
subs = np.array([r["sub"] for r in N])
ans = acc & (lab != "U")
print(f"{run.name} ({js._prod.name}): {len(N):,} titles; answered without Jev {acc.mean():.1%} "
      f"(label {ans.mean():.1%}, U->gemma {(acc & (lab == 'U')).mean():.1%}); "
      f"labels agree with gemma {(lab[ans] == prod[ans]).mean():.2%}")
print("  gemma->student on labeled answers that differ:",
      dict(Counter(f"{a}->{b}" for a, b in zip(prod[ans], lab[ans]) if a != b).most_common(6)))
for s in dict.fromkeys(subs):
    m = subs == s
    sim = np.where(ans[m], lab[m], prod[m])
    print(f"  {s:22s} without Jev {acc[m].mean():6.1%}  agree {(lab[m & ans] == prod[m & ans]).mean():7.2%}  "
          f"pol share gemma {(prod[m] != 'O').mean():6.1%} -> {(sim != 'O').mean():6.1%}")
js.close()
