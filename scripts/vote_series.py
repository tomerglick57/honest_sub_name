"""How each sub's voters treat political posts, before the 2024 campaign and in the last 15 months: data/out/votes.json,
for the overview page (scripts/overview_page.py).

The measure is Reddit's upvote ratio, the upvotes' part of all votes, on posts with at least 10 comments. A ratio of
exactly 1 is left out: such posts were copied before anybody voted (90% of all posts of March 2024, 15% of January 2024,
next to none in other months; a post with 10 comments has votes on both sides). The typical (median) political post is set against the typical other post of the same sub and
months, so a change in how the ratio was counted or collected cancels out. Political = a political word in the title
(overview_series.political_word), without the Gaza war: it filled the winter of 2023-24 and divides voters in its own way.
For TIMELINE the same is given by month, and just before and after the inauguration (TURN).
Only subs with the full census have the ratio. Ranges resample the posts (1,000 draws).

Usage: nice python3 scripts/vote_series.py
"""
import json, pathlib, re, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of
from honest_sub.harvest import read_posts
from overview_series import political_word

OUT = pathlib.Path("data/out/votes.json")
BEFORE, AFTER = ("2023-01", "2024-06"), ("2025-07", "2026-09")
MIN_COMMENTS, MIN_POSTS = 10, 40
TIMELINE = ["pics", "PublicFreakout", "therewasanattempt", "stocks"]
TURN = {"before": ("2024-10-01", "2025-01-19"), "after": ("2025-01-20", "2025-03-31")}
GAZA = re.compile(r"israel|gaza|palestin|hamas|\bidf\b|netanyahu", re.I)


def job(a):
    sub, f = a
    out = []
    for p in read_posts(f):
        r = p.get("upvote_ratio")
        if r is None or float(r) >= 1 or int(p.get("num_comments") or 0) < MIN_COMMENTS:
            continue
        w = political_word(p["title"])
        if w and GAZA.search(p["title"]):
            continue
        out.append((w, float(r), str(p.get("removed_by_category")) in ("None", ""), day_of(p).isoformat()))
    return sub, f.name[:7], out


def compare(ps, seed):
    """ps: {window: [(political, ratio, still up, day)]}"""
    v = {k: {w: np.array([r for q, r, *_ in x if q == w]) for w in (True, False)} for k, x in ps.items()}
    if min(len(v[k][True]) for k in v) < MIN_POSTS:
        return None
    rng = np.random.default_rng(seed)
    med = {k: {w: float(np.median(a)) for w, a in x.items()} for k, x in v.items()}
    gap = {k: m[True] - m[False] for k, m in med.items()}
    draws = {k: np.median(rng.choice(v[k][True], (1000, len(v[k][True]))), axis=1) - med[k][False] for k in v}
    lo, hi = np.percentile(draws["after"] - draws["before"], (2.5, 97.5))
    return {"n": [len(v[k][True]) for k in v], "political": [round(med[k][True], 3) for k in v], "others": [round(med[k][False], 3) for k in v],
            "change": round(gap["after"] - gap["before"], 3), "range": [round(float(lo), 3), round(float(hi), 3)],
            "more_down": [round(float((v[k][True] < 0.5).mean()), 3) for k in v]}


def main():
    d = json.loads(pathlib.Path("data/out/overview.json").read_text())
    subs = [r["sub"] for r in d["rows"] if r["source"] == "full" and r["kind"] != "topical"]
    jobs = [(s, f) for s in subs for f in sorted(pathlib.Path("data/census", s).glob("*.zst"))
            if BEFORE[0] <= f.name[:7] <= BEFORE[1] or AFTER[0] <= f.name[:7] <= AFTER[1] or s in TIMELINE and BEFORE[0] <= f.name[:7] <= AFTER[1]]
    jobs.sort(key=lambda j: -j[1].stat().st_size)
    ps, line = defaultdict(lambda: {"before": [], "after": []}), defaultdict(dict)
    with ProcessPoolExecutor(6) as ex:
        for s, m, x in ex.map(job, jobs, chunksize=4):
            if s in TIMELINE:
                line[s][m] = x
            if m <= BEFORE[1] or m >= AFTER[0]:
                ps[s]["before" if m <= BEFORE[1] else "after"] += x
    rows = {}
    for i, s in enumerate(subs):
        r = compare(ps[s], i)
        if r:
            up = compare({k: [p for p in x if p[2]] for k, x in ps[s].items()}, i)  # the same without removed posts
            rows[s] = r | {"up": up and {k: up[k] for k in ("n", "political", "others", "change", "range")}}
    mid = lambda x, w: [round(float(np.median(v)), 3), len(v)] if (v := [r for q, r, *_ in x if q == w]) else [None, 0]
    months = {s: {m: {"political": mid(x, True), "others": mid(x, False)} for m, x in sorted(line[s].items())} for s in TIMELINE}
    turn = {s: {k: {n: mid([p for x in line[s].values() for p in x if a <= p[3] <= b], w) for n, w in (("political", True), ("others", False))}
                for k, (a, b) in TURN.items()} for s in TIMELINE}
    OUT.write_text(json.dumps({"months": months, "turn_days": TURN, "turn": turn, "before": BEFORE, "after": AFTER, "min_comments": MIN_COMMENTS, "min_posts": MIN_POSTS, "of": len(subs), "subs": rows}))
    print(f"{len(rows)} of {len(subs)} subs had enough political posts -> {OUT}")


if __name__ == "__main__":
    main()
