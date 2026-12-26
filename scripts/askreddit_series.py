"""r/AskReddit's deep dive: every series for scripts/askreddit_page.py, in data/out/deep/AskReddit.json.

Usage: nice python3 scripts/askreddit_series.py
           (after the archived pages are labeled: scripts/archived_pages.py AskReddit_old AskReddit_pages)

Built from the mirror (scripts/census_mirror.py; 2023-12 to 2026-02), which has the final score and comment count of
every question, removed or not, but no removal marks and no upvote ratio. What each part is:

  * front page: each UTC day's top 10 by score (honest_sub.frontpage), labeled from the title by gemma-4-31b
    (data/out/frontpage/AskReddit.labels.jsonl). By month, by week around the change, and by day
  * questions with a political word (overview_series.political_word, no model) against all others: how many were sent,
    how far up they got (points), how many ended at a score of 0. Zeros are counted from April 2024; before that the
    archive hardly recorded any, for any kind of question
  * topics: the same by what the title names
  * peers: the odds of political-word titles in every other sub, in the twenty weeks before the inauguration and the
    twenty-three after, to see whether the change is r/AskReddit's own
  * askers: how many accounts are behind the political front page, how many of them also posted in one of nine political
    subs in the same half-year (the list of scripts/music_series.py). Accounts are counted, never named
  * pages: r/AskReddit's own page as the Internet Archive copied it, about once a day (--pages DIR, gzipped HTML named by
    time stamp): the political share of its 25 questions, which reaches past February 2026. Two tests for removals:
    whether a question seen there went on drawing comments (grew), and whether questions that ended in their day's top ten
    were on the page while they were KEPT_AGE hours old (kept). For that only questions count that must have been there:
    Reddit orders the page by log10(score) minus age / 12.5 hours, and even a slow climber's score at that age (the lowest
    tenth of those seen, by 4 hours) would have beaten the page's third-last place. Titles about sex are left out, because
    old.reddit.com hides posts marked NSFW from visitors who aren't logged in. Labels: AskReddit_pages.sort26.jsonl, by the
    26b sorter. Of the missing ones, how many the r/undelete bot had listed as gone by then (scripts/late_removals.py).
    Every case goes to data/out/deep/AskReddit_cases.json, from which scripts/askreddit_missing.py draws a sample to look up
"""
import argparse, datetime as dt, json, math, pathlib, re, statistics, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from archived_pages import STORED, page_posts
from late_removals import listed
from music_series import POLITICAL, STORE, half, labels
from overview_series import MIRROR, political_word

UTC = dt.timezone.utc
OUT = pathlib.Path("data/out/deep/AskReddit.json")
CASES = pathlib.Path("data/out/deep/AskReddit_cases.json")
PAGES = STORED / "AskReddit_old"
PAGE_LABELS = pathlib.Path("data/out/frontpage/AskReddit_pages.sort26.jsonl")
START = "2025-01-20"                              # the inauguration
PERIODS = {"before": ("2023-12-01", START), "first": (START, "2025-07-01"), "last": ("2025-07-01", "2026-03-01")}
ZEROS = "2024-04-01"
RUNGS = (10, 100, 1000)
SEEN = 10                                         # comments, for a question that somebody saw
TOPICS = [("Trump", re.compile(r"\btrump(?!et)", re.I)), ("immigration and ICE", re.compile(r"\bICE\b|\bI\.C\.E\b|[Ii]mmigra|[Dd]eport")),
          ("Israel and Gaza", re.compile(r"israel|gaza|palestin", re.I)), ("Elon Musk", re.compile(r"\bmusk\b|\belon\b", re.I)),
          ("Biden and Harris", re.compile(r"\bbiden\b|\bharris\b|\bkamala", re.I)), ("the parties", re.compile(r"republican|democrat|\bgop\b", re.I))]
KEPT_AGE = (4, 20)
SEXUAL = re.compile(r"sex|nsfw|porn|masturbat|orgasm|nude|naked|kink|fetish|penis|vagina|dick|boob|horny|hook|prostitut|glory|erotic|laid|in bed|"
                    r"cum\b|virgin|genital|onlyfans|bdsm|slut|blow ?job|affair|stripp", re.I)
PEER = {"before": ("2024-09-02", START), "after": (START, "2025-06-30")}  # whole weeks
monday = lambda d: (d - dt.timedelta(days=d.weekday())).isoformat()
period = lambda d: next((k for k, (a, b) in PERIODS.items() if a <= d < b), None)


def month_job(f):
    ps = list(read_posts(f))
    top = {p["id"] for day in top_of_days(ps, 10).values() for p in day}
    c, zero, topic, week = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    fronts, authors, finals = [], set(), {}
    for p in ps:
        d = day_of(p).isoformat()
        w, s, n = political_word(p["title"]), int(p["score"] or 0), int(p["num_comments"] or 0)
        finals[p["id"]] = (s, n)
        authors.add(p["author"])
        k, up = "w" if w else "o", p["id"] in top
        for t in [c[(f.name[:7], k)], c[(period(d), k)]]:
            t["sent"] += 1; t["fp"] += up; t["seen"] += n >= SEEN
            for r in RUNGS:
                t[f"p{r}"] += s >= r
        if n >= SEEN and d >= ZEROS:
            for z in (zero[(f.name[:7], k)], zero[(period(d), k)]):
                z["n"] += 1; z["zero"] += s == 0
        week[monday(day_of(p))][k] += 1
        if w:
            t = topic[(next((n for n, rx in TOPICS if rx.search(p["title"])), "other politics"), period(d))]
            t["sent"] += 1; t["fp"] += up; t["p10"] += s >= 10
        if up:
            fronts.append({"id": p["id"], "day": d, "score": s, "comments": n, "title": p["title"], "author": p["author"], "word": w,
                           "at": int(p["created_utc"])})
    return f.name[:7], {"c": dict(c), "zero": dict(zero), "topic": dict(topic), "week": dict(week), "fronts": fronts, "authors": authors, "finals": finals}


def peer_job(a):
    sub, f = a
    ps = list(read_posts(f))
    top = {p["id"] for day in top_of_days(ps, 10).values() for p in day}
    c = {k: Counter() for k in PEER}
    for p in ps:
        k = next((k for k, (a, b) in PEER.items() if a <= day_of(p).isoformat() < b), None)
        if k:
            w = "w" if political_word(p["title"]) else "o"
            c[k][w] += 1; c[k]["fp_" + w] += p["id"] in top
    return sub, c


def author_job(f):
    return half(f.name[:7]), {p["author"] for p in read_posts(f)}


def pages(folder, finals):
    lab = labels(PAGE_LABELS) if PAGE_LABELS.exists() else {}
    with ProcessPoolExecutor(6) as ex:
        got = [ps for ps in ex.map(page_posts, sorted(folder.glob("*.gz")), chunksize=8) if len(ps) >= 20]
    months, fate = defaultdict(Counter), defaultdict(list)
    for ps in got:
        m = months[ps[0]["at"][:7]]
        m["pages"] += 1; m["n"] += len(ps); m["labeled"] += sum(p["id"] in lab for p in ps); m["pol"] += sum(lab.get(p["id"], "O") != "O" for p in ps)
        for p in ps:
            if p["id"] in finals and p["age"] <= 12 and p["comments"] >= 20 and p["id"] in lab:
                fate[("before" if p["at"] < START else "after", lab[p["id"]] != "O")].append({**p, "final": finals[p["id"]]})
    return got, {k: dict(v) for k, v in sorted(months.items())}, fate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=pathlib.Path, default=PAGES)
    args = ap.parse_args()
    lab = labels(pathlib.Path("data/out/frontpage/AskReddit.labels.jsonl"))
    M = {}
    with ProcessPoolExecutor(5) as ex:
        for m, r in ex.map(month_job, sorted((STORE / "AskReddit").glob("*.zst"))):
            M[m] = r
        total = lambda part: {k: dict(sum((r[part].get(k, Counter()) for r in M.values()), Counter())) for k in {k for r in M.values() for k in r[part]}}
        c, zero, topic, week = (total(p) for p in ("c", "zero", "topic", "week"))
        fronts = [p | {"pol": lab[p["id"]] != "O"} for r in M.values() for p in r["fronts"]]
        politicos = defaultdict(set)
        for h, a in ex.map(author_job, [f for s in POLITICAL for f in sorted((STORE / s).glob("*.zst"))]):
            politicos[h] |= a
        subs = [r["sub"] for r in json.loads(pathlib.Path("data/out/overview.json").read_text())["rows"]]
        ms = [f"{y}-{m:02d}" for y, m in [(2024, 9), (2024, 10), (2024, 11), (2024, 12)] + [(2025, m) for m in range(1, 7)]]
        jobs = [(s, f) for s in subs for m in ms for f in [pathlib.Path(f"data/census/{s}/{m}.jsonl.zst"), MIRROR / s / f"{m}.jsonl.zst"] if f.exists()]
        jobs = list({(s, f.name): (s, f) for s, f in reversed(jobs)}.values())  # the census where there is one
        peers = defaultdict(lambda: {k: Counter() for k in PEER})
        for s, x in ex.map(peer_job, jobs, chunksize=4):
            for k in PEER:
                peers[s][k].update(x[k])
    rate = lambda x, w: x["fp_" + w] / x[w] if x[w] else 0
    for s, x in peers.items():
        for k in PEER:
            x[k]["odds"] = round(rate(x[k], "w") / rate(x[k], "o"), 3) if x[k]["fp_o"] else None
    weeks = {}
    for p in fronts:
        w = weeks.setdefault(monday(dt.date.fromisoformat(p["day"])), [0, 0]); w[0] += p["pol"]; w[1] += 1
    ghost = (None, "", "[deleted]")
    ask = {}
    for k in ("before", "after"):
        for pol in (True, False):
            q = [p for p in fronts if (p["day"] >= START) == (k == "after") and p["pol"] == pol and p["author"] not in ghost]
            n = Counter(p["author"] for p in q)
            ask[f"{k}_{'pol' if pol else 'oth'}"] = {"questions": len(q), "accounts": len(n), "most": max(n.values()),
                                                     "politicos": sum(any(a in politicos[h] for h in {half(p["day"][:7]) for p in q if p["author"] == a}) for a in n)}
    finals = {i: v for r in M.values() for i, v in r["finals"].items()}
    got, page_months, fate = pages(args.pages, finals) if args.pages.exists() else ([], {}, {})
    grew = {}
    for (k, pol), ps in fate.items():
        x = sorted(p["final"][1] / p["comments"] for p in ps)
        grew[f"{k}_{'pol' if pol else 'oth'}"] = {"n": len(x), "median": round(statistics.median(x), 3), "stopped": sum(v < 1.05 for v in x)}
    kept, tops, near = defaultdict(Counter), [p for p in fronts if not SEXUAL.search(p["title"])], []
    bot = {i: v for m in M for i, v in listed(m).items()}
    for g in got:
        t, on = dt.datetime.fromisoformat(g[0]["at"]).timestamp(), {p["id"]: p for p in g}
        last = sorted(math.log10(max(p["score"] or 1, 1)) - p["age"] / 12.5 for p in g)[2]
        near += [(p, (t - p["at"]) / 3600, on.get(p["id"]), last, t) for p in tops if 0 <= (t - p["at"]) / 3600 <= 24]
    grown = defaultdict(list)
    for p, age, seen, _, _ in near:
        if seen and seen["score"]:
            grown[age // 4].append(seen["score"] / p["score"])
    slow, cases = {k: sorted(v)[len(v) // 10] for k, v in grown.items()}, []
    for p, age, seen, last, t in near:
        if KEPT_AGE[0] <= age <= KEPT_AGE[1] and p["score"] * slow[age // 4] >= 10 ** (last + age / 12.5):
            k = kept[f"{'before' if p['day'] < START else 'after'}_{'pol' if p['pol'] else 'oth'}"]
            k["n"] += 1; k["on"] += bool(seen); gone = p["id"] in bot and bot[p["id"]][0] < t
            k["listed"] += gone and not seen; k["listed_on"] += gone and bool(seen)
            cases.append({"id": p["id"], "pol": p["pol"], "on": bool(seen), "listed": gone, "at": dt.datetime.fromtimestamp(t, UTC).isoformat(), "age": round(age, 1), "score": p["score"], "title": p["title"]})
    CASES.write_text(json.dumps(cases, ensure_ascii=False))
    name = lambda d: {f"{a}|{b}": v for (a, b), v in d.items()}
    OUT.write_text(json.dumps({
        "generated": dt.datetime.now(UTC).isoformat(timespec="minutes"), "periods": PERIODS, "start": START, "zeros_from": ZEROS, "seen": SEEN,
        "months": {m: {"fp": sum(p["day"][:7] == m for p in fronts), "pol": sum(p["pol"] and p["day"][:7] == m for p in fronts)} for m in M},
        "counts": name(c), "zero": name(zero), "topics": name(topic), "weeks": {k: v for k, v in sorted(weeks.items()) if v[1] == 70},
        "week_words": {k: week[k] for k in sorted(week)}, "days": {d: v for d, v in sorted(Counter(p["day"] for p in fronts if p["pol"]).items())},
        "peer_weeks": PEER, "peers": {s: {k: dict(v) for k, v in x.items()} for s, x in peers.items()}, "askers": ask,
        "political": sorted(({k: p[k] for k in ("id", "day", "score", "comments", "title", "word")} for p in fronts if p["pol"]), key=lambda p: -p["score"]),
        "words_missed": [sum(p["pol"] and p["word"] for p in fronts), sum(p["pol"] for p in fronts), sum(p["word"] and not p["pol"] for p in fronts)],
        "pages": page_months, "pages_read": len(got), "grew": grew,
        "kept": kept, "kept_age": KEPT_AGE}, ensure_ascii=False))
    print(f"{len(fronts)} front-page questions, {sum(p['pol'] for p in fronts)} political; {len(got)} archived pages -> {OUT}")


if __name__ == "__main__":
    main()
