"""Monthly front-page political share for any sub, same method as r/pics.

Reads the sub's census and labels (scripts/census.py --since, then
frontpage_label.py) and writes data/out/screen/<sub>.json. Used for the
control sub and for screening other subs. A month counts once >=80% of its
front-page posts are labeled.

--sorted FILE reads the 26b's sorting labels instead (frontpage_label.py --sort)
and settles whether the sub is quiet: under 4% political in every calendar year,
because an average hides a late shift (r/SipsTea: 3.3% overall, 12% in 2026).
Quiet: the file is written with those labels, marked "labeler", without sides.
Otherwise nothing is written and the exit code says what is missing: 3 = needs
the 31b, 4 = not fully labeled. With --mirror (scripts/sort_mirror.sh) the posts
cover only part of the period: the verdict is provisional, written to
data/out/sort26_mirror/, and the screen file is left alone; without --sorted the
31b's partial series goes to data/out/screen_mirror/.
"""
import argparse, datetime as dt, json, os, pathlib, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import top_of_days
from honest_sub.harvest import read_posts

ap = argparse.ArgumentParser()
ap.add_argument("sub", nargs="?", default="mildlyinteresting")
ap.add_argument("--sorted", metavar="FILE")
ap.add_argument("--mirror", action="store_true")
args = ap.parse_args()
SUB, QUIET = args.sub, 0.04
CDIR = pathlib.Path(os.environ.get("CENSUS_DIR", "data/census")) / SUB
LABELS = pathlib.Path(args.sorted or f"data/out/frontpage/{SUB}.labels.jsonl")
OUT = pathlib.Path("data/out/screen_mirror" if args.mirror and not args.sorted else "data/out/screen") / f"{SUB}.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
MATURE = 3 * 86400
UTC = dt.timezone.utc

lab = {}
for ln in LABELS.read_text().splitlines() if LABELS.exists() else []:
    try:
        r = json.loads(ln); lab[r["id"]] = r["label"]
    except (json.JSONDecodeError, KeyError):
        pass
months = []
for f in sorted(CDIR.glob("*.jsonl.zst")):
    cutoff = f.stat().st_mtime - MATURE
    posts, n, pol, L, R = 0, 0, 0, 0, 0
    for d, ps in top_of_days(read_posts(f), 10).items():
        if dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() + 86400 > cutoff:
            continue
        for p in ps:
            posts += 1
            l = lab.get(p["id"])
            if l is None:
                continue
            n += 1; pol += l != "O"; L += l == "L"; R += l == "R"
    months.append({"month": f.name[:7], "fp_posts": posts, "fp_n": n, "fp_pol": pol, "fp_L": L, "fp_R": R,
                   "fp_share": round(pol / n, 4) if posts and n >= 0.8 * posts else None})
doc = {"sub": SUB, "generated": dt.datetime.now(UTC).isoformat(timespec="minutes"), "months": months}
if args.sorted:
    posts, n, pol = Counter(), Counter(), Counter()
    for m in months:
        y = m["month"][:4]
        posts[y] += m["fp_posts"]; n[y] += m["fp_n"]; pol[y] += m["fp_pol"]
        m["fp_L"] = m["fp_R"] = None
    lacking = args.mirror and [k for k in json.loads((CDIR / "_counts.json").read_text()) if not (CDIR / f"{k}.jsonl.zst").exists()]
    if lacking or not sum(posts.values()) or any(n[y] < 0.98 * posts[y] for y in posts):
        print(f"r/{SUB}: sorting incomplete, {sum(n.values()):,} of {sum(posts.values()):,} labeled"); sys.exit(4)
    years = {y: pol[y] / n[y] for y in sorted(n) if n[y]}
    print(f"r/{SUB} sorted: " + ", ".join(f"{y} {v:.1%}" for y, v in years.items()), end=" -> ")
    quiet = max(years.values()) < QUIET
    verdict = pathlib.Path("data/out/sort26_mirror" if args.mirror else "data/out/sort26") / f"{SUB}.json"
    verdict.parent.mkdir(parents=True, exist_ok=True)
    verdict.write_text(json.dumps({"sub": SUB, "years": {y: round(v, 4) for y, v in years.items()}, "quiet": quiet,
                                   "months": [months[0]["month"], months[-1]["month"]]}))
    if args.mirror:
        print("probably quiet" if quiet else "probably needs the 31b"); sys.exit(0)
    if not quiet:
        print("needs the 31b"); sys.exit(3)
    print("quiet"); doc["labeler"] = "gemma-4-26b-a4b-qat/no-reasoning/t0/sort-v1"
OUT.write_text(json.dumps(doc))
for m in months:
    if m["fp_share"] is not None:
        print(f"{m['month']} r/{SUB} front page political {m['fp_share']:5.1%} (n={m['fp_n']}) L{m['fp_L']} R{m['fp_R']}")
if not args.sorted:
    tot = {}
    for m in months:
        t = tot.setdefault(m["month"][:4], [0, 0, 0, 0, 0])
        for i, k in enumerate(("fp_posts", "fp_n", "fp_pol", "fp_L", "fp_R")):
            t[i] += m[k]
    print("all: " + ", ".join(f"{y} {p / n:.1%} (L {l / n:.0%} R {r / n:.0%})" for y, (_, n, p, l, r) in tot.items() if n)
          + f"; {sum(t[1] for t in tot.values()):,} of {sum(t[0] for t in tot.values()):,} labeled")
