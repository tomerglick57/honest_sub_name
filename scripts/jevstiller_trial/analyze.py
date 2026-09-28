"""Score a replay run against what honest_sub_name actually cares about.

    python analyze.py runs/<name> [--json]

1. credit: Jev calls made vs the 239,347 the screening made; per sub; over time
2. the contract: returned label vs Jev's label (all titles, per class, per sub)
3. the hybrid gate: run `conf >= 0.8 ? label : gemma` on what Jevstiller returns (Jev's confidence, or the
   student's peakedness as the proxy reports it), then compare with the published labels and recompute the
   screening table (political share 2023 / 2024-Aug 2026, L:R since 2024) on the same rows.
Titles where the simulated gate asks gemma but production never did have no gemma label on disk; they are
counted, and filled with the published label (Jev's, which agrees with gemma ~96% at conf >= 0.8).
"""
import json
import pathlib
import sys
from collections import Counter, defaultdict

import numpy as np

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
THRESH = 0.8
TOKENS, PRICE = 508, 0.042 / 1e6


def load(run):
    meta = json.loads((run / "meta.json").read_text())
    R = np.load(run / "rows.npz")
    S = {}
    for ln in open(HERE / "stream.jsonl"):
        r = json.loads(ln)
        S[r["seq"]] = r
    rows = [S[int(q)] for q in R["seq"]]
    return meta, R, rows


def pol(l):
    return l != "O"


def screening(labels_by_sub):
    """labels_by_sub: sub -> list of (month, label). Returns sub -> stats."""
    out = {}
    for sub, xs in labels_by_sub.items():
        a = [l for m, l in xs if m.startswith("2023")]
        b = [l for m, l in xs if "2024-01" <= m <= "2026-08"]
        since = [l for m, l in xs if m >= "2024-01"]
        by_m = defaultdict(list)
        for m, l in xs:
            by_m[m].append(l)
        out[sub] = {"p2023": sum(map(pol, a)) / len(a) if a else None,
                    "p2024": sum(map(pol, b)) / len(b) if b else None,
                    "L": sum(l == "L" for l in since), "R": sum(l == "R" for l in since),
                    "months": {m: sum(map(pol, v)) / len(v) for m, v in by_m.items()}}
    return out


def main():
    run = pathlib.Path(sys.argv[1])
    meta, R, rows = load(run)
    labels = meta["labels"]
    CH = {v: k for k, v in meta["channels"].items()}
    gated = meta["args"]["variant"] == "gated"
    n = len(rows)
    ret = [labels[i] for i in R["ret_label"]]
    conf = R["ret_conf"]
    local = R["src_student"]
    jev = [r["jev"] for r in rows]
    jconf = np.array([r["conf"] for r in rows])
    subs = [r["sub"] for r in rows]
    rep = {"run": run.name, "n": n}

    # ---- 1. credit -------------------------------------------------------------------------------
    calls = int((~local).sum())
    rep["credit"] = {"jev_calls": calls, "local": int(local.sum()), "local_share": float(local.mean()),
                     "multiplier": n / calls, "spent_usd": calls * TOKENS * PRICE, "baseline_usd": n * TOKENS * PRICE,
                     "channels": {CH[int(k)]: int(v) for k, v in zip(*np.unique(R["channel"], return_counts=True))}}
    first_local = int(np.argmax(local)) if local.any() else None
    rep["credit"]["first_local_row"] = first_local
    order_subs = list(dict.fromkeys(subs))
    per_sub = {}
    for s in order_subs:
        m = np.array([x == s for x in subs])
        per_sub[s] = {"n": int(m.sum()), "local_share": float(local[m].mean())}
    rep["credit"]["per_sub"] = per_sub
    win = 10000
    rep["credit"]["curve"] = [{"rows": min(i + win, n), "local_share": float(local[i:i + win].mean())}
                              for i in range(0, n, win)]

    # ---- 2. the contract (agreement with Jev's own label) ------------------------------------------
    if gated:
        target_lab = [j if c >= THRESH else "U" for j, c in zip(jev, jconf)]
    else:
        target_lab = jev
    ag = np.array([a == b for a, b in zip(ret, target_lab)])
    rep["contract"] = {"agreement_all": float(ag.mean()), "disagreements": int((~ag).sum()),
                       "agreement_local_only": float(ag[local].mean()) if local.any() else None,
                       "agreement_after_first_student": float(ag[first_local:].mean()) if first_local is not None else None}
    per_class = {}
    for c in (labels):
        m = np.array([t == c for t in target_lab])
        if m.any():
            per_class[c] = {"n": int(m.sum()), "recall": float(ag[m].mean()),
                            "local_share": float(local[m].mean()),
                            "local_wrong": int((local & m & ~ag).sum())}
    rep["contract"]["per_jev_class"] = per_class
    # the caller's outcome at the hybrid's gate: the label when the confidence is >= 0.8, else "unsure" (gemma)
    out_jev = [j if c >= THRESH else "U" for j, c in zip(jev, jconf)]
    out_sys = list(ret) if gated else [l if c >= THRESH else "U" for l, c in zip(ret, conf)]
    oa = np.array([x == y for x, y in zip(out_jev, out_sys)])
    rep["contract"]["outcome_agreement"] = float(oa.mean())
    rep["contract"]["lost_flags"] = sum(1 for x, y, l in zip(out_jev, out_sys, local) if l and x == "U" and y != "U")
    rep["contract"]["extra_flags"] = sum(1 for x, y, l in zip(out_jev, out_sys, local) if l and x != "U" and y == "U")
    rep["jevstiller"] = meta.get("jevstiller", "0.3.4")
    rep["floor"] = meta["args"].get("floor", 0.0)
    conf_m = Counter((t, r) for t, r, l in zip(target_lab, ret, local) if l and t != r)
    rep["contract"]["local_confusions"] = {f"{t}->{r}": v for (t, r), v in conf_m.most_common(12)}
    rep["contract"]["per_sub"] = {s: float(ag[np.array([x == s for x in subs])].mean()) for s in order_subs}

    # ---- 3. through the hybrid gate ------------------------------------------------------------------
    final, new_gemma, gemma_calls, bypass = [], 0, 0, []
    for i, r in enumerate(rows):
        if gated:
            to_gemma = ret[i] == "U"
            lab = ret[i]
        else:
            to_gemma = conf[i] < THRESH
            lab = ret[i]
        if to_gemma:
            gemma_calls += 1
            if r["gemma"] is not None:
                final.append(r["gemma"])
            else:
                new_gemma += 1
                final.append(r["prod"])          # unknown: gemma was never asked; use the published label
        else:
            final.append(lab)
            if r["prod_m"] == "gemma":
                bypass.append(i)                  # production asked gemma, now the answer is kept
    prod = [r["prod"] for r in rows]
    fa = np.array([a == b for a, b in zip(final, prod)])
    byp = Counter((prod[i], final[i]) for i in bypass)
    rep["hybrid"] = {"final_agreement_with_published": float(fa.mean()), "changed_titles": int((~fa).sum()),
                     "gemma_calls": gemma_calls, "gemma_calls_production": sum(r["prod_m"] == "gemma" for r in rows),
                     "gemma_needed_but_unknown": new_gemma,
                     "gemma_bypassed": len(bypass),
                     "gemma_bypassed_agree": sum(prod[i] == final[i] for i in bypass),
                     "gemma_bypassed_pairs": {f"{a}->{b}": v for (a, b), v in byp.most_common(10)},
                     "changed_pairs": {f"{a}->{b}": v for (a, b), v in
                                       Counter((a, b) for a, b in zip(prod, final) if a != b).most_common(12)}}

    # screening table on the full sub (rows that never went through Jev are unchanged)
    P, Q = defaultdict(list), defaultdict(list)
    for r, f in zip(rows, final):
        P[r["sub"]].append((r["month"], r["prod"]))
        Q[r["sub"]].append((r["month"], f))
    for ln in open(HERE / "prodonly.jsonl"):
        r = json.loads(ln)
        P[r["sub"]].append((r["month"], r["prod"]))
        Q[r["sub"]].append((r["month"], r["prod"]))
    a, b = screening(P), screening(Q)
    table, worst_month = [], 0.0
    for s in order_subs:
        d = {"sub": s, **{f"prod_{k}": a[s][k] for k in ("p2023", "p2024", "L", "R")},
             **{f"sim_{k}": b[s][k] for k in ("p2023", "p2024", "L", "R")}}
        dm = max(abs(a[s]["months"][m] - b[s]["months"][m]) for m in a[s]["months"])
        d["max_month_delta"] = dm
        worst_month = max(worst_month, dm)
        table.append(d)
    rep["screening"] = table
    rep["screening_worst_month_delta"] = worst_month
    (run / "report.json").write_text(json.dumps(rep, indent=1))

    # ---- print -------------------------------------------------------------------------------------
    c = rep["credit"]
    print(f"== {run.name}: {n:,} titles (jevstiller {rep['jevstiller']}, floor {rep['floor'] or 'none'})")
    print(f"credit: Jev calls {calls:,} of {n:,} -> local {c['local_share']:.1%}, "
          f"x{c['multiplier']:.2f} titles per credit; ${c['spent_usd']:.2f} vs ${c['baseline_usd']:.2f}; "
          f"first local answer at row {first_local:,}" if first_local is not None else "no local answers")
    print("  channels:", c["channels"])
    print("  local share per 10k:", " ".join(f"{x['local_share']:.0%}" for x in c["curve"]))
    k = rep["contract"]
    print(f"contract: agreement with Jev {k['agreement_all']:.2%} over all titles ({k['disagreements']:,} differ); "
          f"local answers only {k['agreement_local_only']:.2%}")
    print(f"  caller outcome at 0.8 (label if sure, else unsure): agreement {k['outcome_agreement']:.2%}; "
          f"lost flags {k['lost_flags']:,} (Jev unsure, answered sure), extra flags {k['extra_flags']:,}")
    for cl, v in k["per_jev_class"].items():
        print(f"  Jev={cl}: n {v['n']:7,}  kept {v['recall']:.1%}  answered locally {v['local_share']:.1%}  "
              f"local & wrong {v['local_wrong']:,}")
    print("  local confusions (Jev->student):", k["local_confusions"])
    h = rep["hybrid"]
    print(f"hybrid: final labels = published on {h['final_agreement_with_published']:.2%} "
          f"({h['changed_titles']:,} titles change); gemma calls {h['gemma_calls']:,} vs {h['gemma_calls_production']:,} "
          f"in production, {h['gemma_needed_but_unknown']:,} of them new")
    print(f"  gemma bypassed (Jev unsure, student confident): {h['gemma_bypassed']:,}, "
          f"same label as gemma {h['gemma_bypassed_agree']:,}; pairs gemma->student {h['gemma_bypassed_pairs']}")
    print("  changed (published->sim):", h["changed_pairs"])
    print(f"{'sub':20s} {'local':>6s} {'agree':>7s} | {'2023 pub':>8s} {'sim':>6s} | {'2024+ pub':>9s} {'sim':>6s} | "
          f"{'L:R pub':>10s} {'sim':>10s} | worst month")
    for d in table:
        s = d["sub"]
        f = lambda v: f"{v:6.1%}" if v is not None else "   -  "
        print(f"{s:20s} {c['per_sub'][s]['local_share']:6.1%} {k['per_sub'][s]:7.2%} | {f(d['prod_p2023']):>8s} "
              f"{f(d['sim_p2023'])} | {f(d['prod_p2024']):>9s} {f(d['sim_p2024'])} | "
              f"{d['prod_L']:>5d}:{d['prod_R']:<4d} {d['sim_L']:>5d}:{d['sim_R']:<4d} | {d['max_month_delta']:.1%}")


if __name__ == "__main__":
    main()
