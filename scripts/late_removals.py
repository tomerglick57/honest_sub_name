"""Posts removed after they had climbed, sub by sub: data/out/late_removals.json.

The archive's own marks (removed_by_category) miss these. Its records keep the final score, but from 2024 on hardly any post
taken down hours after posting carries a mark. A bot fills the gap: FrontpageWatch2020, later front-page-watch, watches the first thousand posts of
r/all and posts each one that vanishes, with its rank, score, comments and link, to r/undelete (rank 1-100) or r/longtail.
Those two subs come from the mirror, 2023-12 to 2026-02:

  python3 scripts/census_mirror.py --out DIR --extra author url link_flair_text -- undelete longtail

What the list is worth is measured here, not assumed (check):
  frozen   a listed post's score when listed, over its final score: near 1 if it really was taken down then
  later    listed r/AskReddit questions seen on an archived copy of the sub's page after they were listed (should be 0)
           and before (scripts/archived_pages.py)
  marked   listed posts the archive marks, by kind: in December 2023, when it still marked some, who took them down
The list misses posts that never reached r/all's first thousand, and those removed before they got there. The bot was silent
from 30 June to 21 November 2024 (SILENT); rates use only the posts of days it was running (on, on_pol). When it came back it
listed about half as many posts, on nearly every sub (4-5% of front-page posts before, 2-3% after), so a rate before and a rate
after can't be compared as such: compare political with other posts inside one of its two runs.

For every sub in data/out/overview.json: by month, the front page (each UTC day's ten highest-scoring posts, removed ones
included, as everywhere on the site), how much of it was political, and how much of each kind the bot saw vanish; and the same before and since the inauguration
of 20 January 2025 (eras), for r/AskReddit's page. For r/videos also before and since its no-politics rule was paused (SPLIT).

odds: is a political post that has risen taken down more often than another? Only the bot's second run, only front-page posts of
HIGH points or more, which were almost surely in r/all's first thousand while they were up, so that the bot could see them go.
Compared inside each month and score class (honest_sub.late.odds), because political posts score higher on many subs.

Usage: nice python3 scripts/late_removals.py
"""
import datetime as dt, json, pathlib, re, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from archived_pages import STORED, page_posts
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.late import odds
from music_series import STORE, labels
from overview_series import IMAGES, MIRROR

BOT = pathlib.Path("/mnt/d/data_for_projects/honest_sub_name/mirror_undelete")
BOTS = {"FrontpageWatch2020", "front-page-watch"}
OUT = pathlib.Path("data/out/late_removals.json")
SILENT = ("2024-06-30", "2024-11-21")
START = "2025-01-20"
SPLIT = {"videos": "2025-09-18"}
HIGH, CLASSES = 2000, (4000, 8000, 16000, 32000)
HEAD = re.compile(r"\[#(\d+)\|\+?(-?\d+)\|(\d+)\]")


def listed(m):
    """{post id: (time, rank, score, comments)} of the month's listings, first one first"""
    out = {}
    for s in ("undelete", "longtail"):
        f = BOT / s / f"{m}.jsonl.zst"
        for p in read_posts(f) if f.exists() else []:
            k, h = re.search(r"/comments/(\w+)", p.get("url") or ""), HEAD.match(p["title"])
            if p.get("author") in BOTS and k and h:
                v = (int(p["created_utc"]), *map(int, h.groups()))
                out[k.group(1)] = min(v, out.get(k.group(1), v))
    return out


def month_files(sub):
    c, m = pathlib.Path("data/census", sub), MIRROR / sub
    got = {f.name[:7]: f for d in (STORE / sub, m, c) if d.is_dir() for f in d.glob("*.zst")}  # the census wins
    return {k: got[k] for k in sorted(got) if "2023-12" <= k <= "2026-02"}


def label_file(sub):
    return next((f for f in (pathlib.Path(f"data/out/frontpage/{sub}.{k}.jsonl") for k in ("labels", "sort26")) if f.exists()), None)


def job(a):
    sub, m, f, bot = a
    lab = labels(label_file(sub)) if label_file(sub) else {}
    c, era, marks, frozen, gone, high = Counter(), Counter(), Counter(), [], [], defaultdict(lambda: [0, 0, 0, 0])
    ps = list(read_posts(f))
    top = {p["id"] for day in top_of_days(ps, 10).values() for p in day}
    for p in ps:
        b = bot.get(p["id"])
        if b:
            marks[str(p.get("removed_by_category"))] += "removed_by_category" in p
            if int(p["score"] or 0) > 0:
                frozen.append(b[2] / int(p["score"]))
        if p["id"] in top:
            pol = lab.get(p["id"], "O") != "O"
            c["fp"] += 1; c["pol"] += pol
            d = day_of(p).isoformat()
            if not SILENT[0] <= d <= SILENT[1]:
                es = ["before" if d < START else "after"] + (["ruled" if d < SPLIT[sub] else "paused"] if sub in SPLIT and d > SILENT[1] else [])
                for k, v in (("on", 1), ("on_pol", pol), ("gone", bool(b)), ("gone_pol", pol and bool(b))):
                    c[k] += v
                    for e in es:
                        era[f"{e}_{k}"] += v
                s = int(p["score"] or 0)
                if d > SILENT[1] and s >= HIGH:
                    h = high[f"{m} {sum(s >= x for x in CLASSES)}"]
                    h[0 if pol else 2] += bool(b); h[1 if pol else 3] += 1
            c["mark"] += str(p.get("removed_by_category")) == "moderator"
            if b and not SILENT[0] <= d <= SILENT[1]:
                gone.append({"id": p["id"], "pol": pol, "hours": round((b[0] - int(p["created_utc"])) / 3600, 1), "at": b[2], "score": int(p["score"] or 0), "title": p["title"]})
    return sub, m, dict(c), dict(era), dict(marks), frozen, gone, dict(high)


def main():
    months = sorted(f.name[:7] for f in (BOT / "undelete").glob("*.zst"))
    subs = [r["sub"] for r in json.loads(pathlib.Path("data/out/overview.json").read_text())["rows"]]
    subs += [s for s in IMAGES if s not in subs]  # labeled from images elsewhere: here only their totals mean anything
    with ProcessPoolExecutor(5) as ex:
        bot = dict(zip(months, ex.map(listed, months)))
        near = {m: {**bot[m], **bot.get((dt.date.fromisoformat(m + "-28") + dt.timedelta(days=5)).isoformat()[:7], {})} for m in months}  # a post of the 31st may be listed on the 1st
        rows = list(ex.map(job, [(s, m, f, near[m]) for s in subs for m, f in month_files(s).items() if m in near], chunksize=2))
        got = [ps for ps in ex.map(page_posts, sorted((STORED / "AskReddit_old").glob("*.gz")), chunksize=8) if len(ps) >= 20]
    every = {i: v for m in months for i, v in bot[m].items()}
    later = Counter()
    for ps in got:
        t = dt.datetime.fromisoformat(ps[0]["at"]).timestamp()
        for p in ps:
            if p["id"] in every:
                later["after" if every[p["id"]][0] < t - 600 else "before"] += 1
    S, eras, marks, frozen = defaultdict(dict), defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    gone, high = {}, defaultdict(dict)
    for s, m, c, e, k, fr, g, h in rows:
        high[s].update(h)
        S[s][m] = c; eras[s].update(e); marks[m].update(k); frozen[m] += fr
        gone.setdefault(s, []).extend(g)
    q = lambda v: [round(sorted(v)[int(len(v) * x)], 3) for x in (.1, .25, .5, .75)] if v else None
    OUT.write_text(json.dumps({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "months": months,
                               "listed": {m: len(v) for m, v in bot.items()},
                               "check": {"frozen": {m: q(v) for m, v in frozen.items()}, "later": later, "marked": {m: dict(v) for m, v in marks.items()}},
                               "silent": SILENT, "subs": S, "eras": eras,
                               "high": HIGH, "odds": {s: {"n": [sum(v[i] for v in h.values()) for i in range(4)], "odds": odds(h.values())} for s, h in high.items()}, "gone": {s: g for s, g in gone.items() if s in ("AskReddit", "pics", "facepalm", "PublicFreakout")}}, ensure_ascii=False))
    print(f"{len(every):,} posts listed in {len(months)} months; {sum(c.get('gone', 0) for x in S.values() for c in x.values()):,} of them on a front page of {len(S)} subs -> {OUT}")


if __name__ == "__main__":
    main()
