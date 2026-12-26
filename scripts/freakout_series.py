"""r/PublicFreakout's deep dive: every series for scripts/freakout_page.py, in data/out/deep/PublicFreakout.json.

Usage: nice python3 scripts/freakout_series.py        (after overview_series.py, vote_series.py and late_removals.py)

From the census (every post, January 2023 to September 2026) and the screening's labels. What each part is:

  * months, weeks: the front page (each UTC day's ten highest-scoring posts, removed ones included) and its political share,
    labeled from the title (data/out/frontpage/PublicFreakout.labels.jsonl); how many posts were sent in; how many of them, and of
    the front page, have a political word in the title (overview_series.political_word, no model)
  * topics: what the political front-page titles name, by words, first match wins (TOPICS). No model
  * posters: by quarter, how many accounts are behind the political front page and which part the five busiest have, against the
    rest of the front page. Accounts are counted, never named
  * crowd: how many of the accounts on the front page also posted in one of eight political subs in the same half-year (the list of
    scripts/music_series.py without this sub; mirror months, so December 2023 to February 2026)
  * tags: post tags that name politics (TAGS): when they first and last appear, on how many posts
  * marks: removals the archive marks, by year, for titles with and without a political word. They miss posts taken down after they rose;
    for those see scripts/late_removals.py
  * sample: SAMPLE front-page posts of 2023 and of February 2025-January 2026, drawn with a fixed seed, to be read by eye for what
    they show (data/out/deep/PublicFreakout_read.json, one letter each: O a politician, official or pundit talking; I immigration
    agents; C police; R protests and people arguing over politics; W war and unrest abroad; U political, unclear how; F the rest)
"""
import datetime as dt, json, pathlib, random, re, sys
from collections import Counter, defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from music_series import POLITICAL, STORE, half, labels
from overview_series import political_word

SUB = "PublicFreakout"
OUT = pathlib.Path("data/out/deep/PublicFreakout.json")
TOPICS = [("Israel and Gaza", re.compile(r"israel|gaza|palestin|zionis|\bidf\b|hamas|west bank|\bsettlers?\b|netanyahu", re.I)),
          ("ICE and immigration", re.compile(r"\bICE\b|\bI\.C\.E\b|[Ii]mmigra|[Dd]eport|[Bb]order [Pp]atrol|\bCBP\b|\bDHS\b|[Hh]omeland [Ss]ecurity|[Ff]ederal agent")),
          ("Trump and his government", re.compile(r"\btrump|\bmaga\b|white house|\bvance\b|\bmusk\b|\belon\b|\bdoge\b|\btesla|cybertruck|hegseth|leavitt|\bnoem\b|\bbondi\b|\bpatel\b|\brfk\b|president\b", re.I)),
          ("Congress, parties and elections", re.compile(r"congress|senat|\brep\.|representative|republican|democrat|\bgop\b|\bharris\b|\bbiden\b|\bvot(?:e|er|ers|ing)\b|election|\bmayor|governor|town ?hall|\baoc\b|sanders|council|lawmaker|politician", re.I)),
          ("police", re.compile(r"\bcops?\b|police|\bofficers?\b|sheriff|deput(?:y|ies)\b|trooper", re.I)),
          ("protests", re.compile(r"protest|\briot|\bmarch\b|demonstrat|\brall(?:y|ies)\b", re.I))]
TAGS = [("US government", re.compile(r"US Government", re.I)), ("ICE", re.compile(r"\bICE\b|🖕 ?🧊")), ("MAGA", re.compile("MAGA")),
        ("Political", re.compile(r"Political")), ("World Events, later Conflict Zone", re.compile(r"World Events|Conflict Zone")), ("Protest", re.compile("Protest"))]
SAMPLE = 120
WINDOWS = {"before": ("2023-01-01", "2023-12-31"), "after": ("2025-02-01", "2026-01-31")}
monday = lambda d: (dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat()
quarter = lambda d: f"{d[:4]}Q{(int(d[5:7]) + 2) // 3}"
GHOST = (None, "", "[deleted]")


def main():
    lab = labels(pathlib.Path(f"data/out/frontpage/{SUB}.labels.jsonl"))
    posts = [p for f in sorted(pathlib.Path("data/census", SUB).glob("*.zst")) for p in read_posts(f)]
    day = {p["id"]: day_of(p).isoformat() for p in posts}
    front = [p for ps in top_of_days(posts, 10).values() for p in ps if p["id"] in lab]
    pol = {p["id"]: lab[p["id"]] != "O" for p in front}
    months, weeks = defaultdict(Counter), defaultdict(lambda: [0, 0])
    marks = defaultdict(Counter)
    tags = {n: [] for n, _ in TAGS}
    for p in posts:
        m, w = day[p["id"]][:7], political_word(p["title"])
        months[m].update(sent=1, sent_w=w)
        k = "w" if w else "o"
        marks[m[:4]].update({f"{k}_n": 1, f"{k}_mod": str(p.get("removed_by_category")) == "moderator"})
        for n, r in TAGS:
            if r.search(p.get("link_flair_text") or ""):
                tags[n].append(day[p["id"]]); break
    topics, people = defaultdict(Counter), defaultdict(lambda: {True: Counter(), False: Counter()})
    for p in front:
        d, is_pol = day[p["id"]], pol[p["id"]]
        months[d[:7]].update(fp=1, pol=is_pol, fp_w=political_word(p["title"]), video=p.get("domain") == "v.redd.it")
        weeks[monday(d)][0] += is_pol; weeks[monday(d)][1] += 1
        if is_pol:
            topics[d[:7]][next((n for n, r in TOPICS if r.search(p["title"])), "other")] += 1
        people[quarter(d)][is_pol][p["author"]] += 1
    lead = Counter(p["author"] for p in front if pol[p["id"]] and day[p["id"]] >= "2025-01-20" and p["author"] not in GHOST)

    without = {}  # the front page without the ten accounts that had the most political posts on it in the same months
    for k, (a, b) in {"2023": ("2023-01", "2023-12"), "2025": ("2025-02", "2026-01"), "2026": ("2026-02", "2026-09")}.items():
        rows = [p for p in front if a <= day[p["id"]][:7] <= b]
        ten = {u for u, _ in Counter(p["author"] for p in rows if pol[p["id"]] and p["author"] not in GHOST).most_common(10)}
        rest = [p for p in rows if p["author"] not in ten]
        without[k] = [sum(pol[p["id"]] for p in rest), len(rest)]

    def busiest(c):
        v = [n for a, n in c.most_common() if a not in GHOST]
        return {"posts": sum(c.values()), "accounts": len(v), "top1": v[0], "top5": sum(v[:5])}
    elsewhere = defaultdict(set)
    for s in POLITICAL:
        if s != SUB:
            for f in (STORE / s).glob("*.zst"):
                elsewhere[half(f.name[:7])] |= {p["author"] for p in read_posts(f)} - set(GHOST)
    crowd = {}
    for h in sorted(elsewhere):
        who = {k: {p["author"] for p in front if half(day[p["id"]][:7]) == h and pol[p["id"]] == k} - set(GHOST) for k in (True, False)}
        everyone = {p["author"] for p in posts if half(day[p["id"]][:7]) == h} - set(GHOST)
        crowd[h] = {n: [len(a & elsewhere[h]), len(a)] for n, a in (("political", who[True]), ("others", who[False]), ("all", everyone))}
    sample = {}
    for k, (a, b) in WINDOWS.items():
        rows = sorted((p for p in front if a <= day[p["id"]] <= b), key=lambda p: p["id"])
        sample[k] = [{"id": p["id"], "day": day[p["id"]], "pol": pol[p["id"]], "title": p["title"], "tag": p.get("link_flair_text")} for p in random.Random(2026).sample(rows, SAMPLE)]
    OUT.write_text(json.dumps({
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "first": min(day.values()), "last": max(day.values()), "posts": len(posts),
        "months": {m: dict(c) for m, c in sorted(months.items())}, "weeks": {k: v for k, v in sorted(weeks.items()) if v[1] == 70},
        "topics": {m: dict(c) for m, c in sorted(topics.items())}, "topic_names": [n for n, _ in TOPICS] + ["other"],
        "people": {q: {"political": busiest(c[True]), "others": busiest(c[False])} for q, c in sorted(people.items())},
        "lead": {"posts": sum(lead.values()), "accounts": len(lead), "top": [n for _, n in lead.most_common(10)]}, "crowd": crowd, "without": without,
        "tags": {n: {"first": min(v), "last": max(v), "posts": len(v), "by_month": dict(sorted(Counter(x[:7] for x in v).items()))} for n, v in tags.items() if v},
        "marks": {y: dict(c) for y, c in sorted(marks.items())}, "windows": WINDOWS, "sample": sample,
        "political": sorted(({"id": p["id"], "day": day[p["id"]], "score": int(p["score"]), "ratio": p.get("upvote_ratio"), "title": p["title"], "tag": p.get("link_flair_text")}
                             for p in front if pol[p["id"]]), key=lambda p: -p["score"])}, ensure_ascii=False))
    print(f"{len(posts):,} posts, {len(front):,} on the front page, {sum(pol.values()):,} political -> {OUT}")


if __name__ == "__main__":
    main()
