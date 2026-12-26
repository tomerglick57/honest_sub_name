"""Every screened sub in one table, for the overview page (scripts/overview_page.py):
data/out/overview.json.

Shares come from the monthly series already built (data/out/screen, screen_mirror,
pics_monitor.json) and, for the 15 subs only sorted so far, from the 26b's sorting
labels. The comparison is the same three months two years apart, December to
February, because every sub has them: the mirror's subs run 2023-12 to 2026-02.

The posts themselves (census, or the mirror on D:) add two measures no model is used
for, on titles with a political word (music_series.is_politics):
  sent   their share of everything submitted
  reach  their rate of making the day's top ten, over the other titles' rate;
         a removed post cannot make it, so removals lower it
and, where the census has them, how many of each kind moderators removed.
r/facepalm gets the same count by day around the day it changed, and r/SipsTea a
before-and-after around the week its written rule changed (rule_change). For
r/therewasanattempt the front page is split into videos and pictures, before its
ban on screenshots was dropped (23 June 2023) and in the last winter (formats).
r/MurderedByWords dropped a no-politics rule in summer 2024; it is counted beside
r/clevercomebacks, the same kind of sub, which never had one (twins).

Usage: nice python3 scripts/overview_series.py
"""
import datetime as dt, json, pathlib, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from music_series import is_politics, labels
from pics_monitor import REACTION, TOPICAL

MIRROR = pathlib.Path("/mnt/d/data_for_projects/honest_sub_name/mirror")
OUT = pathlib.Path("data/out/overview.json")
WINTERS = {"w24": ("2023-12", "2024-02"), "w25": ("2024-12", "2025-02"), "w26": ("2025-12", "2026-02")}
# the check on another season, for subs with the full period
SPRINGS = {"s23": ("2023-03", "2023-08"), "s26": ("2026-03", "2026-08")}
WINDOWS = WINTERS | SPRINGS
QUIET, RISE = 0.04, 0.10
MONTHLY = ["AskReddit", "facepalm"]          # month by month in the page's charts
GATE = ("facepalm", "2025-01-01", "2025-02-06", "2025-03-31")  # first day, the change (read off the daily counts), last day
# r/SipsTea: the first Monday after its no-politics rule was replaced (archived copies of 15 February and 1 March
# 2026), six months on each side, and the full months since every new post waits for a moderator (19 June 2026)
RULE = {"sub": "SipsTea", "change": "2026-03-02", "before": ("2025-09", "2026-02"), "after": ("2026-03", "2026-08"), "queue": ("2026-07", "2026-09")}
FORMATS = {"sub": "therewasanattempt", "before": ("2023-01", "2023-05"), "after": WINTERS["w26"]}
# r/MurderedByWords' "No politics" is in the archived copy of 17 July 2024 and gone from the next readable one, 22 August
TWINS = {"subs": ("MurderedByWords", "clevercomebacks"), "with": ("2024-01-01", "2024-07-17"), "without": ("2024-08-22", "2024-12-31")}
IMAGES = ["me_irl", "memes"]                 # measured from their images (scripts/deep_series.py)
# every alternative of music_series.POLITICS contains one of these; the check is ~8x cheaper than the pattern
STEMS = ("trump", "maga", "harris", "kamala", "biden", "white house", "vance", "kennedy cent", "republican", "democrat", "gop", "elon", "musk",
         "melania", "inaugurat", "president", "fascis", "politic", "immigra", "deport", "charlie kirk", "turning point", "congress", "senat",
         "gaza", "palestin", "israel")
window = lambda m: next((k for k, (a, b) in WINDOWS.items() if a <= m <= b), None)


def political_word(title):
    low = title.lower()
    return ("ICE" in title or "I.C.E" in title or any(x in low for x in STEMS)) and is_politics(title)


def posts_job(job):
    sub, f = job
    c = Counter()
    ps = list(read_posts(f))
    top = {p["id"] for day in top_of_days(ps, 10).values() for p in day}
    for p in ps:
        w = political_word(p["title"])
        c["sent"] += 1; c["sent_w"] += w
        c["fp"] += p["id"] in top; c["fp_w"] += w and p["id"] in top
        mod = str(p.get("removed_by_category")) == "moderator"
        c["mod"] += mod; c["mod_w"] += mod and w
    return sub, f.name[:7], c


def gate_days():
    sub, first, change, last = GATE
    out = {"before": Counter(), "after": Counter()}
    for m in sorted({first[:7], change[:7], last[:7]} | {"2025-02"}):
        for p in read_posts(pathlib.Path(f"data/census/{sub}/{m}.jsonl.zst")):
            c = out["before" if day_of(p).isoformat() < change else "after"]
            w = "w" if political_word(p["title"]) else "o"
            c[w] += 1; c["mod_" + w] += str(p.get("removed_by_category")) == "moderator"
    return {"sub": sub, "first": first, "change": change, "last": last, **{k: dict(v) for k, v in out.items()}}


def formats():
    lab = labels(pathlib.Path(f"data/out/frontpage/{FORMATS['sub']}.labels.jsonl"))
    out = {"before": Counter(), "after": Counter()}
    for f in sorted(pathlib.Path("data/census", FORMATS["sub"]).glob("*.zst")):
        for k, c in out.items():
            if FORMATS[k][0] <= f.name[:7] <= FORMATS[k][1]:
                for p in (p for day in top_of_days(read_posts(f), 10).values() for p in day):
                    url = str(p.get("url"))  # not the domain field: some videos carry another one
                    t = "video" if "v.redd.it" in url else "picture" if re.search(r"//(i\.redd\.it|i\.imgur\.com|imgur\.com)/|/gallery/", url) else "other"
                    c[t] += 1; c[t + "_pol"] += lab[p["id"]] != "O"
    return FORMATS | {"counts": {k: dict(c) for k, c in out.items()}}


def twins():
    out = {}
    for sub in TWINS["subs"]:
        lab, c = labels(pathlib.Path(f"data/out/frontpage/{sub}.labels.jsonl")), {k: Counter() for k in ("with", "without")}
        for f in sorted(pathlib.Path("data/census", sub).glob("2024-*.zst")):
            ps = list(read_posts(f))
            top = {p["id"] for day in top_of_days(ps, 10).values() for p in day}
            for p in ps:
                k = next((k for k in c if TWINS[k][0] <= day_of(p).isoformat() <= TWINS[k][1]), None)
                if k:
                    w = "w" if political_word(p["title"]) else "o"
                    c[k][w] += 1; c[k]["mod_" + w] += str(p.get("removed_by_category")) == "moderator"
                    if p["id"] in top:
                        c[k]["fp"] += 1; c[k]["fp_pol"] += lab[p["id"]] != "O"
        out[sub] = {k: dict(v) for k, v in c.items()}
    return TWINS | {"counts": out}


def rule_change():
    lab = labels(pathlib.Path(f"data/out/frontpage/{RULE['sub']}.labels.jsonl"))
    out, front, weeks = {k: Counter() for k in ("before", "after", "queue")}, {"before": [], "after": []}, {}
    for f in sorted(pathlib.Path("data/census", RULE["sub"]).glob("*.zst")):
        m = f.name[:7]
        if m < RULE["before"][0]:
            continue
        ps = list(read_posts(f))
        top = [p for day in top_of_days(ps, 10).values() for p in day]
        for p in top:
            p["pol"] = lab[p["id"]] != "O"
            k = day_of(p) - dt.timedelta(days=day_of(p).weekday())
            w = weeks.setdefault(k.isoformat(), [0, 0]); w[0] += p["pol"]; w[1] += 1
        for k, c in out.items():
            if not RULE[k][0] <= m <= RULE[k][1]:
                continue
            for p in ps:
                w = "w" if political_word(p["title"]) else "o"
                c[w] += 1; c["k_" + w] += (p.get("score") or 0) >= 1000; c["held_" + w] += str(p.get("removed_by_category")) == "automod_filtered"
            c["fp"] += len(top); c["fp_pol"] += sum(p["pol"] for p in top)
            if k in front:
                front[k] += [p for p in top if p.get("author") not in (None, "", "[deleted]")]
    both = set.intersection(*({p["author"] for p in front[k]} for k in front))  # on the front page in both halves; only counts are kept
    same = {k: [sum(p["pol"] for p in front[k] if p["author"] in both), sum(p["author"] in both for p in front[k])] for k in front}
    return RULE | {"counts": {k: dict(c) for k, c in out.items()}, "accounts": len(both), "same_accounts": same,
                   "weeks": {k: v for k, v in sorted(weeks.items()) if v[1] == 70}}


def sorted_months(sub):
    lab = labels(pathlib.Path(f"data/out/frontpage/{sub}.sort26.jsonl"))
    out = []
    for f in sorted((MIRROR / sub).glob("*.zst")):
        ls = [lab.get(p["id"]) for day in top_of_days(read_posts(f), 10).values() for p in day]
        n = sum(l is not None for l in ls)
        out.append({"month": f.name[:7], "fp_posts": len(ls), "fp_n": n, "fp_pol": sum(l not in (None, "O") for l in ls),
                    "fp_share": round(sum(l not in (None, "O") for l in ls) / n, 4) if n >= 0.8 * len(ls) else None})
    return sub, out


def load():
    subs = {}
    for f in sorted(pathlib.Path("data/out/screen").glob("*.json")):
        subs[f.stem] = {"source": "full", "months": json.loads(f.read_text())["months"]}
    for f in sorted(pathlib.Path("data/out/screen_mirror").glob("*.json")):
        subs.setdefault(f.stem, {"source": "mirror", "months": json.loads(f.read_text())["months"]})
    d = json.loads(pathlib.Path("data/out/pics_monitor.json").read_text())
    subs["pics"] = {"source": "full", "months": [r for r in d["months"] if r.get("censused") and "2023-01" <= r["month"] < d["generated"][:7]]}
    rest = [f.stem for f in sorted(pathlib.Path("data/out/sort26_mirror").glob("*.json")) if f.stem not in subs]
    with ProcessPoolExecutor(4) as ex:
        for sub, ms in ex.map(sorted_months, rest):
            subs[sub] = {"source": "sorted", "months": ms}
    return subs


def pool(ms, lo, hi):
    s = [m for m in ms if lo <= m["month"] <= hi and m.get("fp_share") is not None]
    n = sum(m["fp_n"] for m in s)
    return {"n": n, "pol": sum(m["fp_pol"] for m in s), "share": sum(m["fp_pol"] for m in s) / n} if n else None


def main():
    subs = load()
    jobs = []
    for sub, s in subs.items():
        folder = pathlib.Path("data/census") / sub if s["source"] == "full" else MIRROR / sub
        jobs += [(sub, f) for f in sorted(folder.glob("*.zst")) if window(f.name[:7]) or (sub in MONTHLY and f.name[:7] >= "2023-01")]
    words = {}
    jobs.sort(key=lambda j: -j[1].stat().st_size)  # the big months first, so no worker is left with one at the end
    with ProcessPoolExecutor(6) as ex:
        for sub, m, c in ex.map(posts_job, jobs):
            words.setdefault(sub, {})[m] = c
    rows = []
    for sub, s in subs.items():
        ms = [m for m in s["months"] if m.get("fp_share") is not None]
        r = {"sub": sub, "kind": "reaction" if sub in REACTION else "topical" if sub in TOPICAL else "general",
             "source": s["source"], "first": ms[0]["month"], "last": ms[-1]["month"],
             "years": {y: (pool(ms, f"{y}-01", f"{y}-12") or {}).get("share") for y in ("2023", "2024", "2025", "2026")},
             "months": {m["month"]: m["fp_share"] for m in ms}}
        for k, (a, b) in WINDOWS.items():
            r[k] = pool(ms, a, b)
            got = [c for m, c in words[sub].items() if a <= m <= b]
            c = sum(got, Counter())
            if r[k] and c["sent"]:
                rest_sent, rest_fp = c["sent"] - c["sent_w"], c["fp"] - c["fp_w"]
                r[k] |= {x: c[x] for x in ("sent", "sent_w", "fp", "fp_w", "mod", "mod_w")}
                r[k]["reach"] = (c["fp_w"] / c["sent_w"]) / (rest_fp / rest_sent) if c["sent_w"] and rest_fp else None
        # full months only: a month with few days cannot set the peak
        big = [m for m in ms if m["fp_n"] >= 200]
        r["peak"] = max(((m["month"], m["fp_share"]) for m in big), key=lambda x: x[1])
        r["quiet"] = all(v < QUIET for v in r["years"].values() if v is not None)
        r["change"] = r["w26"]["share"] - r["w24"]["share"]
        r["rose"] = r["change"] >= RISE
        r["spring_change"] = r["s26"]["share"] - r["s23"]["share"] if r["s23"] and r["s26"] else None
        rows.append(r)
    monthly = {sub: {m: dict(c) for m, c in sorted(words[sub].items())} for sub in MONTHLY}
    images = {}
    for sub in IMAGES:
        ms = [m for m in json.loads(pathlib.Path(f"data/out/deep/{sub}.json").read_text())["months"] if m["month"] >= "2023-01" and m.get("fp_share") is not None]
        images[sub] = {"months": {m["month"]: m["fp_share"] for m in ms}, **{k: pool([m | {"fp_pol": m["fp_share"] * m["fp_n"]} for m in ms], a, b) for k, (a, b) in WINDOWS.items()}}
    OUT.write_text(json.dumps({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                               "winters": WINTERS, "springs": SPRINGS, "rows": rows, "monthly": monthly,
                               "gate": gate_days(), "rule": rule_change(), "formats": formats(), "twins": twins(), "images": images}, ensure_ascii=False))
    print(f"{len(rows)} subs, {len(jobs)} months of posts, {sum(r['rose'] for r in rows if r['kind'] != 'topical')} rose -> {OUT}")


if __name__ == "__main__":
    main()
