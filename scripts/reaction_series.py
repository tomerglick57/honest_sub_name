"""Seven reaction subs side by side: every series for scripts/reaction_page.py, in data/out/deep/reaction.json.

Usage: nice python3 scripts/reaction_series.py        (after overview_series.py; needs the census, the screening's labels and the mirror)

The seven are the subs of the overview's fourteen risers that are about reactions and have no page of their own. From the census (every post,
January 2023 to September 2026) and the screening's labels. What each part is:

  * months: per sub, the front page (each UTC day's ten highest-scoring posts, removed ones included, but not UNSEEN ones) and its political
    share, labeled from the title; how many posts were sent in, how many of those have a political word in the title (overview_series.political_word, no model)
  * step: per sub, the week with the largest difference between the eight weeks from it and the eight weeks before it
  * periods: per sub and period (PERIODS) the same shares, the odds of the front page for titles with a political word (among posts that
    were not removed unseen, so that removals, and the archive's loss of them from February 2025, scripts/archive_gap.py, don't move them), and the middle upvote
    ratio of such titles and of the others (as in scripts/vote_series.py: at least 10 comments, ratios of exactly 1 and titles about the war in Gaza left out)
  * overlap: over the seven together, which part of the political front page comes from accounts that had a political post on the front page of
    two or more, or three or more, of the seven in the same period, and the same for the other posts; which part from the busiest accounts;
    the political share with the busiest left out. Accounts are counted, never named
  * hands: accounts that posted in the sub before July 2024 against accounts first seen later: the political share of their front-page posts
  * crowd: how many of the accounts on the seven front pages also posted in a political sub in the same half-year (mirror: 2024 and 2025)
  * gate: r/facepalm by day, January and February 2025: posts removed by moderators, titles with a political word and the others
  * twins: r/MurderedByWords with and without its rule against politics, beside r/clevercomebacks, which never had one; held: what Reddit's own
    filter took of all posts on r/MurderedByWords, by month
  * votes: r/therewasanattempt's middle upvote ratios by month
"""
import datetime as dt, json, pathlib, statistics as st, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from music_series import POLITICAL, STORE, half, labels
from overview_series import TWINS, political_word
from vote_series import GAZA, MIN_COMMENTS

SUBS = ["therewasanattempt", "clevercomebacks", "AdviceAnimals", "nottheonion", "MurderedByWords", "facepalm", "ThatsInsane"]
OUT = pathlib.Path("data/out/deep/reaction.json")
PERIODS = {"2023": ("2023-01-01", "2023-12-31"), "early 2024": ("2024-01-06", "2024-07-14"), "campaign": ("2024-07-22", "2024-11-05"), "after": ("2025-01-20", "2026-01-31"),
           "summer 2026": ("2026-06-01", "2026-09-30")}
OLD = "2024-07-01"  # an account seen in the sub before this day is an old hand
UNSEEN = 10  # a post removed with fewer points than this never was on anybody's front page; it fills a place where too few others were sent in
GHOST = (None, "", "[deleted]")
ELSEWHERE = [s for s in POLITICAL if s != "PublicFreakout"]
monday = lambda d: (dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat()


def ratio(p):
    """a post's part of upvotes among its votes, or None: too few comments, copied before anybody voted, or about the war in Gaza (as scripts/vote_series.py)"""
    r = p.get("upvote_ratio")
    ok = r is not None and float(r) < 1 and int(p.get("num_comments") or 0) >= MIN_COMMENTS and not (political_word(p["title"]) and GAZA.search(p["title"]))
    return float(r) if ok else None


def unseen(p):
    return str(p.get("removed_by_category")) not in ("None", "") and int(p.get("score") or 0) < UNSEEN


def load(sub):
    posts = [p for f in sorted(pathlib.Path("data/census", sub).glob("*.zst")) for p in read_posts(f)]
    lab = labels(pathlib.Path(f"data/out/frontpage/{sub}.labels.jsonl"))
    top = {p["id"]: unseen(p) for ps in top_of_days(posts, 10).values() for p in ps}
    return sub, [{"id": p["id"], "day": day_of(p).isoformat(), "who": p.get("author"), "title": p["title"], "score": int(p.get("score") or 0),
                  "ratio": ratio(p), "pic": "i.redd.it" in (p.get("url") or ""),
                  "video": any(x in (p.get("url") or "") for x in ("v.redd.it", "youtu")), "mod": str(p.get("removed_by_category")) == "moderator", "word": political_word(p["title"]),
                  "seen": not unseen(p), "filter": str(p.get("removed_by_category")) == "reddit", "up": str(p.get("removed_by_category")) in ("None", ""), "front": top.get(p["id"]) is False and p["id"] in lab,
                  "unseen": top.get(p["id"], False) and p["id"] in lab, "pol": lab.get(p["id"], "O") != "O"} for p in posts]


def authors(f):
    return half(f.name[:7]), {p["author"] for p in read_posts(f)} - set(GHOST)


def period(ps):
    w, o, f = [p for p in ps if p["word"]], [p for p in ps if not p["word"]], [p for p in ps if p["front"]]
    rate = lambda x: sum(p["front"] for p in x) / sum(p["seen"] for p in x)
    mid = lambda x: [round(st.median(v), 3), len(v)] if (v := [p["ratio"] for p in x if p["ratio"] is not None]) else [None, 0]
    return {"sent": len(ps), "days": (dt.date.fromisoformat(max(p["day"] for p in ps)) - dt.date.fromisoformat(min(p["day"] for p in ps))).days + 1, "seen_w": sum(p["seen"] for p in w), "video": sum(p["video"] for p in f), "sent_w": len(w), "fp": len(f), "pics": sum(p["pic"] for p in f), "pol": sum(p["pol"] for p in f), "up": sum(p["up"] for p in ps), "fp_up": sum(p["up"] for p in f),
            "unseen": sum(p["unseen"] for p in ps), "unseen_pol": sum(p["unseen"] and p["pol"] for p in ps), "odds": round(rate(w) / rate(o), 2),
            "votes_w": mid(w), "votes_o": mid(o), "mod_w": sum(p["mod"] for p in w), "mod_o": sum(p["mod"] for p in o)}


def step(front):
    wk = defaultdict(lambda: [0, 0])
    for p in front:
        wk[monday(p["day"])][0] += p["pol"]; wk[monday(p["day"])][1] += 1
    ks = sorted(wk)
    share = lambda z: sum(wk[k][0] for k in z) / sum(wk[k][1] for k in z)
    best = max(range(8, len(ks) - 7), key=lambda i: share(ks[i:i + 8]) - share(ks[i - 8:i]))
    return {"week": ks[best], "before": share(ks[best - 8:best]), "after": share(ks[best:best + 8])}, {k: v for k, v in sorted(wk.items())}


def overlap(front):
    """front: [(sub, post)] of one period"""
    out = {}
    for name, k in (("political", True), ("others", False)):
        rows = [(s, p["who"]) for s, p in front if p["pol"] == k and p["who"] not in GHOST]
        subs, n = defaultdict(set), Counter(u for _, u in rows)
        for s, u in rows:
            subs[u].add(s)
        top = [c for _, c in n.most_common(100)]
        part = lambda m: sum(c for u, c in n.items() if len(subs[u]) >= m)
        out[name] = {"posts": len(rows), "accounts": len(n), "in2": part(2), "in3": part(3), "accounts3": sum(len(v) >= 3 for v in subs.values()), "top10": sum(top[:10]), "top100": sum(top)}
    busiest = [u for u, _ in Counter(p["who"] for _, p in front if p["pol"] and p["who"] not in GHOST).most_common(100)]
    out["without"] = {str(n): [sum(p["pol"] for p in r), len(r)] for n in (0, 10, 100) for r in [[p for _, p in front if p["who"] not in set(busiest[:n])]]}
    return out


def main():
    with ProcessPoolExecutor(4) as ex:
        D = dict(ex.map(load, SUBS))
        elsewhere = defaultdict(set)
        for h, a in ex.map(authors, [f for s in ELSEWHERE for f in sorted((STORE / s).glob("*.zst"))]):
            elsewhere[h] |= a
    within = lambda ps, k: [p for p in ps if PERIODS[k][0] <= p["day"] <= PERIODS[k][1]]
    out = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "subs": SUBS, "periods_def": PERIODS, "old": OLD, "unseen": UNSEEN, "elsewhere": len(ELSEWHERE),
           "posts": sum(map(len, D.values())), "last": {s: max(p["day"] for p in ps) for s, ps in D.items()}, "months": {}, "steps": {}, "weeks": {}, "periods": {}, "hands": {}}
    for s, ps in D.items():
        m = defaultdict(Counter)
        for p in ps:
            m[p["day"][:7]].update(sent=1, sent_w=p["word"], seen_w=p["word"] and p["seen"], fp=p["front"], pol=p["front"] and p["pol"], w_mod=p["word"] and p["mod"], o_mod=not p["word"] and p["mod"])
        out["months"][s] = {k: dict(c) for k, c in sorted(m.items())}
        out["steps"][s], out["weeks"][s] = step([p for p in ps if p["front"]])
        out["periods"][s] = {k: period(within(ps, k)) for k in PERIODS}
        old = {p["who"] for p in ps if p["day"] < OLD} - set(GHOST)
        after = [p for p in within(ps, "after") if p["who"] not in GHOST]
        stay = {p["who"] for p in after} & old
        often = {u for u, k in Counter(p["who"] for p in ps if p["day"] < OLD).items() if k >= 5} - set(GHOST)
        share = lambda rows: [sum(p["pol"] for p in rows if p["front"]), sum(p["front"] for p in rows)]
        out["hands"][s] = {"sent": len(after), "sent_new": sum(p["who"] not in old for p in after), "new": share([p for p in after if p["who"] not in old]),
                           "old": share([p for p in after if p["who"] in old]),
                           "old5": share([p for p in after if p["who"] in often]), "old5_before": share([p for p in ps if p["day"] < OLD and p["who"] in often & stay]), "old_before": share([p for p in ps if p["day"] < OLD and p["who"] in stay])}
    out["overlap"] = {k: overlap([(s, p) for s, ps in D.items() for p in within(ps, k) if p["front"]]) for k in PERIODS}
    crowd = {}
    for h in sorted(elsewhere):
        who = {k: {p["who"] for ps in D.values() for p in ps if p["front"] and p["pol"] == k and half(p["day"][:7]) == h} - set(GHOST) for k in (True, False)}
        crowd[h] = {n: [len(who[k] & elsewhere[h]), len(who[k])] for n, k in (("political", True), ("others", False))}
    out["crowd"] = crowd
    gate = defaultdict(Counter)
    for p in D["facepalm"]:
        if "2025-01-01" <= p["day"] <= "2025-02-28":
            k = "w" if p["word"] else "o"
            gate[p["day"]].update({k: 1, k + "_mod": p["mod"]})
    out["gate"] = {k: dict(c) for k, c in sorted(gate.items())}
    out["twins"] = {s: {k: [sum(p["pol"] for p in f), len(f)] for k in ("with", "without") for f in [[p for p in D[s] if p["front"] and TWINS[k][0] <= p["day"] <= TWINS[k][1]]]} for s in TWINS["subs"]}
    # what Reddit's own filter held on r/MurderedByWords, by month
    held = defaultdict(Counter)
    for p in D["MurderedByWords"]:
        held[p["day"] if p["day"][:7] == "2024-09" else p["day"][:7]].update(sent=1, reddit=p["filter"])  # by day in September 2024, when it stopped
    out["held"] = {k: dict(c) for k, c in sorted(held.items())}
    by = defaultdict(lambda: ([], []))
    for p in D["therewasanattempt"]:
        if p["ratio"] is not None:
            by[p["day"][:7]][not p["word"]].append(p["ratio"])
    out["votes"] = {m: [[round(st.median(v), 3), len(v)] if v else [None, 0] for v in pair] for m, pair in sorted(by.items())}
    OUT.write_text(json.dumps(out, ensure_ascii=False))
    print(f"{out['posts']:,} posts on {len(SUBS)} subs -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
