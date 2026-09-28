"""L/R since 2024 summed over the 19 subs, and the reaction subs' 2024+ political share change, per run."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
REACTION = ["WhitePeopleTwitter", "PublicFreakout", "MurderedByWords", "therewasanattempt", "TikTokCringe", "clevercomebacks"]
for name in sys.argv[1:]:
    r = json.loads((HERE / "runs" / name / "report.json").read_text())
    pl = sum(s["prod_L"] for s in r["screening"]); sl = sum(s["sim_L"] for s in r["screening"])
    pr = sum(s["prod_R"] for s in r["screening"]); sr = sum(s["sim_R"] for s in r["screening"])
    d = [s["sim_p2024"] - s["prod_p2024"] for s in r["screening"] if s["sub"] in REACTION]
    print(f"{name:12s} L {sl / pl - 1:+.1%}  R {sr / pr - 1:+.1%}  reaction subs 2024+: mean {sum(d) / len(d) * 100:+.1f} pp "
          f"(range {min(d) * 100:+.1f}..{max(d) * 100:+.1f})")
