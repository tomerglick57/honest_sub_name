"""A sub's deep dive from its images or its titles: every series, from the
census and the labels, in data/out/deep/<sub>.json for its page
(scripts/<sub>_page.py). Built for r/me_irl and r/memes (images) and r/videos
(titles); CONFIG holds what differs between subs.

Usage: python3 scripts/deep_series.py SUB

  * front page (each UTC day's top 10 by final score, removed posts included):
    image coverage, political share of the posts whose image was labeled
    (honest_sub.image_topic), the side of the political ones from the stance
    pass (scripts/image_stance.py; the first pass's L/R are kept as fp_L1 etc.
    but not used: it reads the side pictured, not the side taken), removal by
    label, newcomers vs regulars, the vote premium and the day's #1 slot
  * submissions: the seeded random 100 a month (honest_sub.frontpage)
  * moderation from the census: removed and deleted shares of all posts, and
    (CONFIG rule_flair) the posts flaired as removed under a no-politics rule;
    (CONFIG name) front-page titles naming one word, with no model
  * comments naming US politics (scripts/comment_index.py) against
    r/mildlyinteresting, with r/pics for scale
  * crowd co-activity (scripts/crowd_run.py) against r/aww
  * the moderators' own announcements (stickied or mod-distinguished posts)
  * the sub's own title labels where they exist (the screening's, 2023 on),
    on the same front-page posts
  * control: another sub's front page on the same image labeler, and its
    title labels on the same posts

A sub with CONFIG "titles" is read from its titles instead: the labels of that
LAN model (scripts/frontpage_label.py --out data/out/frontpage/<sub>.labels.<model>.jsonl),
the side from the label itself, and the production labels (<sub>.labels.jsonl)
and the control's on the same model in place of the title and image checks.
"""
import datetime as dt, json, pathlib, re, statistics, sys
from collections import Counter, defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import month_sample, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.slant import fisher_exact_two_sided, wilson

UTC = dt.timezone.utc
MATURE = 3 * 86400
REMOVED = ("moderator", "automod_filtered", "reddit", "anti_evil_ops", "content_takedown")
YEAR = 365 * 86400
# events: announcements quoted on the page (ids of the census's stickied or
# mod-distinguished posts); control: the sub compared on the same labeler;
# crowd_since: the first half-year with enough posters to sample; titles: the
# title labeler's model, for a sub read from its titles; name: a word counted
# in front-page titles, a check that needs no model
CONFIG = {
    "me_irl": {"events": ["2maulm", "80ib9u", "gwdqsz", "mg42qd", "1ablalf", "1glgigy", "1i9epxz",
                          "1kb8cqu", "1p5uz88", "1qouihe", "1scqcco", "1wjy2an"],
               "control": "memes", "crowd_since": "2015H1"},
    "memes": {"events": ["bulv4i", "j2exqm", "jo05dd", "ksm802", "l2rm9a", "1bug5i6", "1e2rfwg", "1ne99pd", "1r4jnof"],
              "control": "me_irl", "crowd_since": "2012H1",
              # removal flairs naming the no-politics rule: "political agenda",
              # "!Rule 11 - NO MEMES ABOUT POLITICS"; from April 2024 the rule is
              # Rule 2, "NO MEMES ABOUT PROHIBITED TOPICS" (politics among them)
              "rule_flair": [("0000-00", "2024-03", r"politic|rule ?11\b"), ("2024-04", "9999-99", r"rule ?2\b")]},
    "videos": {"events": ["h1eqf", "3sure8", "5bwfnl", "7ejban", "1e2o25r", "1i040tn", "1nkffbv"],
               "control": "pics", "crowd_since": "2009H1", "titles": "gemma-4-26b-a4b-qat", "name": r"\btrump",
               # "Political" (2013), "R1: political", "Rule 1: Politics", "R1: No Politics",
               # from August 2023 "R2: Political" / "R2: No Politics"
               "rule_flair": [("0000-00", "9999-99", r"politic")]},
}


def jsonl(path, key="id"):
    rows = {}
    for ln in path.read_text().splitlines() if path.exists() else []:
        try:
            r = json.loads(ln); rows[r[key]] = r
        except (json.JSONDecodeError, KeyError):
            pass
    return rows


def front_series(sub, labels, fetch=None):
    """Monthly front-page series for any censused sub with image labels."""
    cdir = pathlib.Path("data/census") / sub
    months = []
    for f in sorted(cdir.glob("*.jsonl.zst")):
        cutoff = f.stat().st_mtime - MATURE
        posts = list(read_posts(f))
        r = Counter()
        for d, ps in top_of_days(posts, 10).items():
            if dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() + 86400 > cutoff:
                continue
            for p in ps:
                r["fp_posts"] += 1
                if fetch is not None and (fetch.get(p["id"]) or {}).get("ok"):
                    r["fp_img"] += 1
                l = (labels.get(p["id"]) or {}).get("label")
                if l is None:
                    continue
                r["fp_n"] += 1; r["fp_pol"] += l != "O"; r[f"fp_{l}"] += 1
        months.append({"month": f.name[:7], **r,
                       "fp_share": round(r["fp_pol"] / r["fp_n"], 4) if r["fp_n"] >= 0.5 * max(r["fp_img"], 1) and r["fp_n"] else None})
    return months


def pairs(img, tit):
    """Image label then title label, per post labeled both ways ("OL", "PO"...)."""
    return Counter(f"{img[i]['label']}{tit[i]['label']}" for i in img if i in tit)


def main():
    sub = sys.argv[1]
    cfg, out = CONFIG[sub], pathlib.Path("data/out/deep") / f"{sub}.json"
    wanted = cfg["events"]
    cdir, fdir = pathlib.Path("data/census") / sub, pathlib.Path("data/out/frontpage")
    model = cfg.get("titles")
    name = re.compile(cfg["name"], re.I) if cfg.get("name") else None
    if model:
        fetch, stance, lab = {}, None, jsonl(fdir / f"{sub}.labels.{model}.jsonl")
    else:
        fetch = jsonl(pathlib.Path("data/images") / sub / "_fetch.jsonl")
        lab = jsonl(fdir / f"{sub}.img_labels.jsonl")
        stance = jsonl(fdir / f"{sub}.img_stance.jsonl")
    files = sorted(cdir.glob("*.jsonl.zst"))

    # first post of every author, for tenure
    first = {}
    for f in files:
        for p in read_posts(f):
            a = p.get("author")
            if a and a != "[deleted]" and a not in first:
                first[a] = p["created_utc"]

    months, fp_rows, events = [], [], {}
    for f in files:
        k, cutoff = f.name[:7], f.stat().st_mtime - MATURE
        posts = list(read_posts(f))
        r = Counter(posts=len(posts))
        rule = next((re.compile(rx, re.I) for a, b, rx in cfg.get("rule_flair", ()) if a <= k <= b), None)
        for p in posts:
            rc = p.get("removed_by_category")
            r["removed"] += rc in REMOVED
            r["deleted"] += rc == "deleted"
            if rule and rule.search(p.get("link_flair_text") or ""):
                r["rule_rm"] += 1
            if p["id"] in wanted:
                events[p["id"]] = p
        for d, ps in top_of_days(posts, 10).items():
            if dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() + 86400 > cutoff:
                continue
            for rank, p in enumerate(ps, 1):
                r["fp_posts"] += 1
                img = (fetch.get(p["id"]) or {}).get("ok")
                r["fp_img"] += bool(img)
                rm = p.get("removed_by_category") in REMOVED
                r["fp_removed"] += rm
                r["fp_removed_img"] += rm and bool(img)
                if name:
                    r["fp_name"] += bool(name.search(p.get("title") or ""))
                l = (lab.get(p["id"]) or {}).get("label")
                if l is None:
                    continue
                pol = l != "O"
                r["fp_n"] += 1; r["fp_pol"] += pol; r[f"fp_{l}1"] += 1
                side = ((stance.get(p["id"]) or {}).get("side") if stance is not None else l if l in "LR" else None) if pol else None
                if side:
                    r["fp_sided"] += 1; r[f"fp_{side}"] += 1
                r["fp_rm_pol"] += rm and pol; r["fp_rm_non"] += rm and not pol
                a = p.get("author")
                if a in first:
                    new = p["created_utc"] - first[a] < YEAR
                    r["fp_new_n" if new else "fp_reg_n"] += 1
                    r["fp_new_pol" if new else "fp_reg_pol"] += pol
                fp_rows.append({"month": k, "day": d.isoformat(), "rank": rank, "score": p.get("score") or 0,
                                "ratio": p.get("upvote_ratio"), "pol": pol, "label": l})
        for p in month_sample(posts, sub, k, 100):
            l = (lab.get(p["id"]) or {}).get("label")
            r["sm_posts"] += 1
            r["sm_img"] += bool((fetch.get(p["id"]) or {}).get("ok"))
            if l is not None:
                r["sm_n"] += 1; r["sm_pol"] += l != "O"
        months.append({"month": k, **r,
                       "fp_share": round(r["fp_pol"] / r["fp_n"], 4) if r["fp_n"] and r["fp_n"] >= 0.5 * r["fp_img"] else None})

    ci = {s: {m: v["rate"] for m, v in jsonl(pathlib.Path("data/out/comment_index") / f"{s}.jsonl", "month").items()}
          for s in (sub, "mildlyinteresting", "pics")}
    for m in months:
        m["ci"], m["ci_base"], m["ci_pics"] = (ci[s].get(m["month"]) for s in (sub, "mildlyinteresting", "pics"))

    # years: pooled front page, votes, tenure, removal by label
    years = []
    for y in sorted({m["month"][:4] for m in months}):
        ms = [m for m in months if m["month"][:4] == y]
        s = lambda key: sum(m.get(key, 0) for m in ms)
        rows = [x for x in fp_rows if x["month"][:4] == y]
        polsc = [x["score"] for x in rows if x["pol"]]
        oth = [x["score"] for x in rows if not x["pol"]]
        tops = [x for x in rows if x["rank"] == 1]
        a, na, c, nc = s("fp_rm_pol"), s("fp_pol"), s("fp_rm_non"), s("fp_n") - s("fp_pol")
        years.append({
            "year": y, "posts": s("posts"), "removed": s("removed"), "deleted": s("deleted"),
            "fp_posts": s("fp_posts"), "fp_img": s("fp_img"), "fp_n": s("fp_n"), "fp_pol": s("fp_pol"),
            "fp_L": s("fp_L"), "fp_R": s("fp_R"), "fp_P": s("fp_P"),
            "fp_share": s("fp_pol") / s("fp_n") if s("fp_n") else None,
            "fp_ci": wilson(s("fp_pol"), s("fp_n")) if s("fp_n") else None,
            "sm_share": s("sm_pol") / s("sm_n") if s("sm_n") else None, "sm_n": s("sm_n"),
            "fp_sided": s("fp_sided"), "fp_L1": s("fp_L1"), "fp_R1": s("fp_R1"), "fp_P1": s("fp_P1"),
            "new_share": s("fp_new_pol") / s("fp_new_n") if s("fp_new_n") else None, "new_n": s("fp_new_n"),
            "new_pol": s("fp_new_pol"), "reg_pol": s("fp_reg_pol"),
            "reg_share": s("fp_reg_pol") / s("fp_reg_n") if s("fp_reg_n") else None, "reg_n": s("fp_reg_n"),
            "med_pol": statistics.median(polsc) if len(polsc) >= 10 else None,
            "med_oth": statistics.median(oth) if len(oth) >= 10 else None,
            "top1_pol": sum(x["pol"] for x in tops) / len(tops) if tops else None,
            "ratio_pol": statistics.median([x["ratio"] for x in rows if x["pol"] and x["ratio"]]) if len(polsc) >= 10 else None,
            "ratio_oth": statistics.median([x["ratio"] for x in rows if not x["pol"] and x["ratio"]]) if len(oth) >= 10 else None,
            "rm_pol": a / na if na else None, "rm_oth": c / nc if nc else None,
            "rm_p": fisher_exact_two_sided(a, na - a, c, nc - c) if na and nc else None,
            **({"rule_rm": s("rule_rm")} if "rule_flair" in cfg else {}),
            **({"fp_name": s("fp_name")} if "name" in cfg else {}),
        })

    crowd = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    hits = defaultdict(Counter)
    for ln in pathlib.Path("data/out/crowd_coactivity.jsonl").read_text().splitlines():
        if not ln.strip():
            continue
        c = json.loads(ln)
        if c["sub"] in (sub, "aww") and c["bucket"] >= cfg["crowd_since"]:
            crowd[c["sub"]][c["bucket"]][0] += bool(c["political"])
            crowd[c["sub"]][c["bucket"]][1] += 1
            if c["sub"] == sub:
                hits[c["bucket"][:4]].update(c.get("hit") or [])
    crowd_out = {}
    for b in sorted(crowd[sub]):
        k1, n1 = crowd[sub][b]
        k2, n2 = crowd["aww"].get(b, [0, 0])
        crowd_out[b] = {"me": k1 / n1 if n1 else None, "n": n1, "aww": k2 / n2 if n2 else None, "n_aww": n2,
                        "p": fisher_exact_two_sided(k1, n1 - k1, k2, n2 - k2) if n1 and n2 else None}

    ev = []
    for i in wanted:
        p = events.get(i)
        if p:
            ev.append({"id": i, "date": dt.datetime.fromtimestamp(p["created_utc"], UTC).date().isoformat(),
                       "title": p["title"], "author": p["author"], "score": p.get("score"),
                       "ratio": p.get("upvote_ratio"), "comments": p.get("num_comments")})

    tlab = jsonl(fdir / f"{sub}.labels.jsonl")
    titles = {"months": front_series(sub, tlab), "pairs": pairs(lab, tlab)} if tlab else {}
    control, ctrl = {}, cfg["control"]
    clab = jsonl(fdir / (f"{ctrl}.labels.{model}.jsonl" if model else f"{ctrl}.img_labels.jsonl"))
    if clab:
        ctlab = jsonl(fdir / f"{ctrl}.labels.jsonl")
        control = {"sub": ctrl,
                   "months": front_series(ctrl, clab, None if model else jsonl(pathlib.Path("data/images") / ctrl / "_fetch.jsonl")),
                   "titles": front_series(ctrl, ctlab) if ctlab else [], "pairs": pairs(clab, ctlab)}

    cov = Counter()
    for i, fr in fetch.items():
        cov["ok" if fr["ok"] else fr["reason"].split(":")[0]] += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"sub": sub, "generated": dt.datetime.now(UTC).isoformat(timespec="minutes"),
                               "months": months, "years": years, "crowd": crowd_out,
                               "crowd_hits": {y: c.most_common(5) for y, c in hits.items()},
                               "events": ev, "titles": titles, "control": control, "fetch": dict(cov)}, default=list))
    print(f"wrote {out}")
    for y in years:
        f = lambda v: f"{v:6.1%}" if v is not None else "   -  "
        print(f"{y['year']} posts {y['posts']:>7,} removed {f(y['removed'] / y['posts'])} | fp img "
              f"{f(y['fp_img'] / y['fp_posts'] if y['fp_posts'] else None)} labeled {y['fp_n']:>5} political "
              f"{f(y['fp_share'])} L{y['fp_L']} R{y['fp_R']} P{y['fp_P']} | sample {f(y['sm_share'])} | "
              f"new {f(y['new_share'])} reg {f(y['reg_share'])} | med {y['med_pol']} vs {y['med_oth']} "
              f"| #1 {f(y['top1_pol'])} | removed pol {f(y['rm_pol'])} oth {f(y['rm_oth'])}")


if __name__ == "__main__":
    main()
