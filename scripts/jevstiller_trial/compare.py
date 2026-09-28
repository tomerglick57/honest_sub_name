"""One table over every finished arm, with the pass bar set before the runs:
  credit   >= 2x titles per credit
  contract >= 98% agreement with what the student must reproduce (Jev's label; for `gated`, the hybrid's decision)
  numbers  no sub's political share (2023 or 2024-Aug 2026) moves more than 1 pp, and L and R counts since 2024 stay
           within 10% wherever the published count is >= 100
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
ORDER = ["main", "hard", "t95", "t99", "seq", "gated", "base", "base_gated"]  # 0.3.4; floor runs follow
rows, reports = [], {}
for name in ORDER + sorted(p.name for p in (HERE / "runs").iterdir() if p.name not in ORDER):
    f = HERE / "runs" / name / "report.json"
    if f.exists():
        reports[name] = json.loads(f.read_text())
full = max(r["n"] for r in reports.values())
partial = [n for n, r in reports.items() if r["n"] < full]      # e.g. the 60k-title control: not comparable
for name, r in reports.items():
    if name in partial:
        continue
    c, k, h = r["credit"], r["contract"], r["hybrid"]
    dp, dl = 0.0, 0.0
    worst_p, worst_l = "", ""
    for s in r["screening"]:
        for per in ("p2023", "p2024"):
            if s[f"prod_{per}"] is not None:
                d = abs(s[f"sim_{per}"] - s[f"prod_{per}"])
                if d > dp:
                    dp, worst_p = d, f"{s['sub']} {per[1:]}"
        for side in ("L", "R"):
            if s[f"prod_{side}"] >= 100:
                d = abs(s[f"sim_{side}"] - s[f"prod_{side}"]) / s[f"prod_{side}"]
                if d > dl:
                    dl, worst_l = d, f"{s['sub']} {side}"
    pc = k["per_jev_class"]
    ok = c["multiplier"] >= 2 and k["agreement_all"] >= 0.98 and dp <= 0.01 and dl <= 0.10
    rows.append((name, c["local_share"], c["multiplier"], k["agreement_all"], k.get("outcome_agreement"),
                 pc.get("P", {}).get("recall"),
                 pc.get("L", {}).get("recall"), pc.get("R", {}).get("recall"), h["changed_titles"], h["gemma_calls"],
                 h["gemma_bypassed"] - h["gemma_bypassed_agree"], dp, worst_p, dl, worst_l, ok))
hdr = (f"{'arm':11s} {'local':>6s} {'xcredit':>7s} {'agree':>7s} {'P kept':>6s} {'L kept':>6s} {'R kept':>6s} "
       f"{'changed':>7s} {'gemma':>6s} {'lost@gate':>9s} | {'max d pol share':>22s} | {'max d L/R count':>26s} | pass")
hdr = hdr.replace(f"{'agree':>7s} ", f"{'agree':>7s} {'outcome':>7s} ")
print(hdr)
f = lambda v: f"{v:6.1%}" if v is not None else "   -  "
for (n, ls, m, ag, oa, p, l, rr, ch, g, lost, dp, wp, dl, wl, ok) in rows:
    print(f"{n:11s} {ls:6.1%} {m:6.2f}x {ag:7.2%} {oa:7.2%} {f(p)} {f(l)} {f(rr)} {ch:7,} {g:6,} {lost:9,} | "
          f"{dp * 100:4.1f} pp ({wp:>15s}) | {dl:5.1%} ({wl:>18s}) | {'PASS' if ok else 'fail'}")
if partial:
    print(f"\n(partial runs left out: {', '.join(partial)})", end="")
print("\nproduction: 239,347 Jev calls ($5.11), 36,031 gemma calls; 'lost@gate' = titles production sent to gemma that"
      " the student answered instead, with a different label than gemma's")
