"""Where the archive stopped showing removed posts on 6 February 2025: data/out/archive_gap.json, for scripts/overview_page.py and reaction_page.py.

On some subs the posts marked as removed by moderators fall by half or more from one day to the next, at about 20:00 UTC on 5 February 2025,
while the posts left up go on as before. Had the moderators stopped removing, those posts would have stayed up and the count of posts left up
would have grown. So most likely the archive stopped catching posts that are removed as they come in; that something stopped them before they
were posted can't be ruled out. Either way a removal rate before that day can't be compared with one after it, nor can a count of everything
sent in.

`ease`: r/facepalm seems to have changed a few days later as well. For EASE, before the gap and from 11 February on: titles with a political
word (w) and others (o), how many were marked as removed by moderators (_mod), and how many were left up (_up). r/memes and r/videos have the
gap and a rule against politics; the other six reaction subs show how much political titles left up grew elsewhere.

For every sub with the full census: posts left up and posts removed by moderators in the two weeks before and the two after (`_w`: titles
with a political word). `hit` lists the subs
where at least MIN posts were removed before and at most half as many after, unless fewer posts of any kind came in (left up fell below FEWER).

Usage: nice python3 scripts/archive_gap.py        (a few seconds)
"""
import json, pathlib, statistics, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of
from honest_sub.harvest import read_posts
from overview_series import political_word

OUT = pathlib.Path("data/out/archive_gap.json")
BEFORE, AFTER = ("2025-01-23", "2025-02-05"), ("2025-02-06", "2025-02-19")
MIN, FEWER = 50, 0.7
E_BEFORE, E_AFTER = ("2025-01-01", "2025-02-05"), ("2025-02-11", "2025-03-31")
SIX = ("therewasanattempt", "clevercomebacks", "AdviceAnimals", "nottheonion", "MurderedByWords", "ThatsInsane")
EASE = ("facepalm", "memes", "videos") + SIX


def job(sub):
    n = {"before": Counter(), "after": Counter()}
    for m in ("2025-01", "2025-02"):
        for f in pathlib.Path("data/census", sub).glob(m + "*.zst"):
            for p in read_posts(f):
                d, r = day_of(p).isoformat(), str(p.get("removed_by_category"))
                k = "before" if BEFORE[0] <= d <= BEFORE[1] else "after" if AFTER[0] <= d <= AFTER[1] else None
                if k:
                    kind = "up" if r in ("None", "") else "mod" if r == "moderator" else "other"
                    n[k][kind] += 1
                    n[k][kind + "_w"] += political_word(p["title"])
    return sub, {k: dict(c) for k, c in n.items()}


def ease(sub):
    n = {"before": Counter(), "after": Counter()}
    for m in ("2025-01", "2025-02", "2025-03"):
        for f in pathlib.Path("data/census", sub).glob(m + "*.zst"):
            for p in read_posts(f):
                d, r = day_of(p).isoformat(), str(p.get("removed_by_category"))
                k = "before" if E_BEFORE[0] <= d <= E_BEFORE[1] else "after" if E_AFTER[0] <= d <= E_AFTER[1] else None
                if k:
                    w = "w" if political_word(p["title"]) else "o"
                    n[k].update({w: 1, w + "_mod": r == "moderator", w + "_up": r in ("None", "")})
    return sub, {k: dict(c) for k, c in n.items()}


def main():
    subs = sorted(p.name for p in pathlib.Path("data/census").iterdir() if p.is_dir())
    with ProcessPoolExecutor(4) as ex:
        n, e = dict(ex.map(job, subs)), dict(ex.map(ease, EASE))
    days = lambda w: (date.fromisoformat(w[1]) - date.fromisoformat(w[0])).days + 1
    ratio = lambda s, k: n[s]["after"].get(k, 0) / n[s]["before"][k]
    big = [s for s in subs if n[s]["before"].get("mod", 0) >= MIN and n[s]["before"].get("up", 0) >= MIN]
    hit = [s for s in big if ratio(s, "mod") <= .5 and ratio(s, "up") >= FEWER]
    rest = [s for s in big if s not in hit]
    med = {name: {k: round(statistics.median(ratio(s, k) for s in xs), 2) for k in ("mod", "up")} for name, xs in (("hit", hit), ("rest", rest))}
    OUT.write_text(json.dumps({"before": BEFORE, "after": AFTER, "checked": len(big), "hit": hit, "median": med, "subs": n,
                               "ease": {"before": E_BEFORE, "after": E_AFTER, "days": {"before": days(E_BEFORE), "after": days(E_AFTER)}, "six": SIX, "subs": e}}))
    for s in hit:
        print(f"{s:20} removed {n[s]['before']['mod']:5} -> {n[s]['after'].get('mod', 0):4}   left up {n[s]['before']['up']:6} -> {n[s]['after']['up']:6}")
    print(f"{len(hit)} of {len(big)} subs; after/before, median: {med} -> {OUT}")


if __name__ == "__main__":
    main()
