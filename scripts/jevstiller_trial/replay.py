"""Replay honest_sub_name's recorded Jev answers through Jevstiller 0.3.4 (no credit spent).

Each title goes through Jevstiller.route -> (recorded Jev answer for the items it sends to the teacher) ->
Jevstiller.complete, the exact path of classify_batch, with the embeddings precomputed by embed.py. Engine
settings are the proxy's defaults (Config()), except training="inline" so the replay is deterministic. As in the
proxy, the first `admit_after` (50) requests of a new question are forwarded and not recorded.

Arms:
  --variant dropin  the 4-class O/P/L/R question as the proxy would see it (default)
  --variant gated   a 5-class task O/P/L/R/U where U = "Jev's confidence < 0.8", i.e. the hybrid's own decision
                    (library mode, custom teacher wrapper); a confident U goes to gemma without a Jev call
Output: runs/<name>/rows.npz (per-title outcome), checkpoints.json, final_status.txt, newsubs.npz
"""
import argparse
import importlib.metadata
import json
import pathlib
import shutil
import sys
import time

import numpy as np
from jevstiller import Config, Jevstiller, Task
from jevstiller.teachers import TeacherOutput, peakedness

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from honest_sub.topic_jev import QUESTION, THRESH  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
TOKENS = 508                      # mean input tokens per title (typesafe_trial, 1,011 titles)
PRICE = 0.042 / 1e6               # $ per input token
MODEL = "jev:jev-1.13.0"
CH = {"bootstrap": 0, "audit": 1, "deferred": 2, "student": 3, "fallback": 4, "unadmitted": 5}
JV = importlib.metadata.version("jevstiller")
# from 0.4.0 a local Result.confidence is what the proxy reports (Jev's definition, at least the floor); before, the
# proxy reported the peakedness of the student's probabilities and the library its top probability
REPORTED = tuple(int(x) for x in JV.split(".")[:2]) >= (0, 4)


class NoTeacher:
    name = MODEL

    def classify(self, texts, task):  # never called: the loop below feeds recorded answers to complete()
        raise RuntimeError("replay only")


class StubEncoder:
    """Carries the real encoder's id and dim; the replay always passes precomputed embeddings."""

    def __init__(self, id_, dim):
        self.id, self.dim = id_, dim

    def encode(self, texts):
        raise RuntimeError("embeddings are precomputed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default="small")
    ap.add_argument("--target", type=float, default=0.98)
    ap.add_argument("--label-target", default="probs", choices=["probs", "hard"])
    ap.add_argument("--order", default="prod", choices=["prod", "seq", "shuffle"])
    ap.add_argument("--variant", default="dropin", choices=["dropin", "gated"])
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--name", default="")
    ap.add_argument("--newsubs", action="store_true", help="evaluate the final student on the 12 gemma-only subs")
    ap.add_argument("--floor", type=float, default=0.0,
                    help="Task.confidence_floor (jevstiller >= 0.4.0, drop-in variant); 0 = none")
    ap.add_argument("--calib-fraction", type=float, default=None, help="Config.calib_fraction (default 0.20)")
    ap.add_argument("--audit-rate", type=float, default=None, help="Config.audit_rate (default 0.02)")
    ap.add_argument("--min-calib", type=int, default=None, help="Config.min_calib_samples (default 500)")
    a = ap.parse_args()

    if a.floor and (not REPORTED or a.variant != "dropin"):
        raise SystemExit("--floor needs jevstiller >= 0.4.0 and the dropin variant")
    name = a.name or (f"{a.variant}-{a.encoder}-t{round(a.target * 100)}-{a.label_target}-{a.order}"
                      + (f"-floor{a.floor:g}" if a.floor else ""))
    out = HERE / "runs" / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    S = [json.loads(l) for l in open(HERE / "stream.jsonl")]
    if a.order == "seq":        # sub by sub, in the order the subs started
        first = {}
        for r in S:
            first.setdefault(r["sub"], r["seq"])
        S.sort(key=lambda r: (first[r["sub"]], r["seq"]))
    elif a.order == "shuffle":
        np.random.default_rng(0).shuffle(S)
    if a.limit:
        S = S[:a.limit]
    texts_all = json.loads((HERE / "emb_texts.json").read_text())
    tix = {t: i for i, t in enumerate(texts_all)}
    E = np.load(HERE / f"emb_{a.encoder}.npy", mmap_mode="r")
    enc = StubEncoder((HERE / f"emb_{a.encoder}.id").read_text(), E.shape[1])

    q = QUESTION["label"]
    if a.variant == "dropin":
        task = Task(name="topic", instructions=q["instructions"], classes=q["criteria"], target_agreement=a.target,
                    **({"confidence_floor": a.floor} if a.floor else {}))
    else:
        crit = dict(q["criteria"])
        crit["U"] = {"what": f"the teacher is unsure (confidence < {THRESH}); the hybrid sends these to gemma"}
        task = Task(name="topic_gated", instructions=q["instructions"], classes=crit, target_agreement=a.target)
    labels = task.labels
    li = {c: i for i, c in enumerate(labels)}

    def teacher_out(r):
        if a.variant == "dropin":
            lab, probs = r["jev"], dict(r["probs"])
        else:
            lab = r["jev"] if r["conf"] >= THRESH else "U"
            probs = {c: (1.0 if c == lab else 0.0) for c in labels}          # the gated decision is a hard label
        if a.label_target == "hard":
            probs = {c: (1.0 if c == lab else 0.0) for c in labels}
        probs = {c: probs.get(c, 0.0) for c in labels}
        return TeacherOutput(lab, probs, r["conf"], input_tokens=TOKENS, cost_usd=TOKENS * PRICE, model=MODEL)

    over = {k: v for k, v in (("calib_fraction", a.calib_fraction), ("audit_rate", a.audit_rate),
                              ("min_calib_samples", a.min_calib)) if v is not None}
    cfg = Config(training="inline", seed=0, label_target=a.label_target, **over)
    js = Jevstiller(task, NoTeacher(), out / "state", encoder=enc, config=cfg)

    n = len(S)
    src_student = np.zeros(n, bool)
    channel = np.zeros(n, np.int8)
    ret_label = np.zeros(n, np.int8)
    ret_conf = np.zeros(n, np.float32)       # what the hybrid gate sees: Jev's confidence, or the student's peakedness
    stu_label = np.full(n, -1, np.int8)      # the production student's answer, whether or not it was used
    stu_max = np.full(n, np.nan, np.float32)
    ood = np.full(n, np.nan, np.float32)
    version = np.zeros(n, np.int16)
    seqs = np.array([r["seq"] for r in S])
    checkpoints, t0 = [], time.time()
    ADMIT = 50
    next_cp = 5000
    for s in range(0, n, a.batch):
        rows = S[s:s + a.batch]
        if s < ADMIT:                        # not admitted yet: forwarded, not recorded
            for j, r in enumerate(rows):
                i = s + j
                channel[i], ret_label[i] = CH["unadmitted"], li[teacher_out(r).label]
                ret_conf[i] = r["conf"]
            continue
        X = np.asarray(E[[tix[r["text"]] for r in rows]])
        routed = js.route([r["text"] for r in rows], X=X)
        outs = [teacher_out(rows[k]) for k in routed.to_teacher]
        res = js.complete(routed, outs, teacher_name=MODEL)
        for j, (r, rec, rs) in enumerate(zip(rows, routed.recs, res)):
            i = s + j
            channel[i] = CH[rec.channel]
            ret_label[i] = li[rs.label]
            if rs.source == "teacher":
                ret_conf[i] = r["conf"]                                        # Jev's own confidence, unchanged
            else:
                src_student[i] = True
                ret_conf[i] = rs.confidence if REPORTED else peakedness(rs.probs)   # what the proxy returns
            if rec.student_label is not None:
                stu_label[i] = li[rec.student_label]
                stu_max[i] = rec.student_confidence
                ood[i] = rec.ood_score
                version[i] = int(rec.student_version.split(":v")[-1]) if rec.student_version else 0
        if s + len(rows) >= next_cp or s + len(rows) >= n:
            next_cp += 5000
            st = js.status()
            cp = {"rows": s + len(rows), "elapsed_s": round(time.time() - t0, 1), "production": st.production,
                  "shadow": st.shadow, "mode": st.mode, "student_share": st.student_share,
                  "teacher_calls": st.teacher_calls, "audit_n": st.audit_n, "audit_agreement": st.audit_agreement,
                  "audit_lb": st.audit_agreement_lb, "policy": st.policy, "n_events": len(st.events)}
            checkpoints.append(cp)
            w = slice(max(0, s + len(rows) - 5000), s + len(rows))
            agree = float((ret_label[w] == np.array([li[teacher_out(r).label] for r in S[w]])).mean())
            print(f"[{s + len(rows):>7,}] {time.time() - t0:6.0f}s prod={st.production or '-':>11} "
                  f"shadow={st.shadow or '-':>11} local(last 5k) {src_student[w].mean():6.1%} "
                  f"agree(last 5k) {agree:6.2%}  "
                  f"thr={(st.policy or {}).get('conf_threshold') or float('nan'):.3f}", flush=True)
    st = js.status()
    (out / "final_status.txt").write_text(st.report() + "\n\nEVENTS\n" + "\n".join(json.dumps(e, default=str) for e in st.events))
    (out / "checkpoints.json").write_text(json.dumps(checkpoints, indent=1, default=str))
    np.savez_compressed(out / "rows.npz", seq=seqs, src_student=src_student, channel=channel, ret_label=ret_label,
                        ret_conf=ret_conf, stu_label=stu_label, stu_max=stu_max, ood=ood, version=version)
    (out / "meta.json").write_text(json.dumps({"args": vars(a), "labels": labels, "channels": CH, "jevstiller": JV,
                                               "task_version": task.version, "encoder": enc.id,
                                               "elapsed_s": time.time() - t0}, indent=1))
    print(st.report(events=False))

    if a.newsubs and a.variant == "dropin":
        N = [json.loads(l) for l in open(HERE / "newsubs.jsonl")]
        X = np.asarray(E[[tix[r["text"]] for r in N]])
        prod = [r["prod"] for r in N]
        ev = js.evaluate([r["text"] for r in N], prod, X=X)
        np.savez_compressed(out / "newsubs.npz", accepted=ev["accepted"], student_label=ev["student_label"].astype(str),
                            student_conf=ev["student_conf"], ood=ev["ood"])
        print(f"new subs: coverage {ev['coverage']:.1%}, agreement of local answers with gemma "
              f"{1 - ev['selective_disagreement']:.2%} (n={len(N):,})")
    js.close()


if __name__ == "__main__":
    main()
