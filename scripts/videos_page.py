"""Build the r/videos deep-dive page from data/out/deep/videos.json
(scripts/deep_series.py videos): data/out/videos.html bare, docs/videos.html on
the site. Charts and tables: honest_sub/deep_page.py; the title labeler's check
against the reference: data/out/labeler_check/ (scripts/labeler_check.py model).

Usage: python3 scripts/videos_page.py
"""
import json, pathlib, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, rng, table
from honest_sub.late import BOT, late_rates
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/videos.json")
CHECK = pathlib.Path("data/out/labeler_check")
MODEL = "gemma-4-26b-a4b-qat"  # the titles' labeler (CONFIG videos "titles")
GAP = pathlib.Path("data/out/archive_gap.json")  # scripts/archive_gap.py
OUT = pathlib.Path("data/out/videos.html")
FIRST = "2008-01"

# The moderators' announcements, quoted from the posts (scripts/deep_series.py CONFIG).
# `mark` puts the event's number on the charts.
QUOTES = {
    "h1eqf": ("The title is the whole post, the first mention of the rule in the archive.", True),
    "3sure8": ("Today, we're introducing /r/PoliticalVideo—the Rule 1 free, go-to place for political videos. … Political videos—including content relating to social issues which have a clear political element—should be submitted to /r/PoliticalVideo. … Upvoting a video because it supports your political worldview, or downvoting it because it does not is not the way to cultivate a high-quality front-page.", True),
    "5bwfnl": ("To help you through the election day, please visit /r/politicalvideo and participate! … Any original videos submitted will be entered for a chance to win gold!", False),
    "7ejban": ("/r/Videos attempts to avoid directly political content when possible, so much so that it is our Second Rule. Unfortunately, the issue of diminished or destroyed net neutrality is one that threatens /r/Videos as well as the internet in its entirety.", False),
    "1e2o25r": ("Please visit other parts of Reddit for coverage of what's happened this evening in Pennsylvania.", False),
    "1i040tn": ("As you know, r/videos is and always has been a politics-free and politician-free zone, and we don't intend to change that any time soon. … Elmo has gone all political, helped elect Trump, and is about to become a special advisor, which is maybe a politician under a broad definition of the word.", False),
    "1nkffbv": ("We've been discussing internally about whether it's time to revisit R2, our hitherto extremely restrictive anti-politics rule … we're going to pause some R2 removals and see how it goes for a bit. … We'll aim at no more than ~10–20% of the top 50 posts. … We will likely trial this for about 4 to 6 weeks, then consult/decide on what to do next.", True),
}


rng1 = lambda a, b: f"{100 * a:.1f}–{100 * b:.1f}%"


def mname(k):
    return ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
            "November", "December"][int(k[5:]) - 1] + " " + k[:4]


def upvoted(e):  # the archive has no upvote ratio for older posts: it reads 1
    return f" · {100 * e['ratio']:.0f}% upvoted" if e.get("ratio") is not None and e["date"] >= "2018" else ""


def main():
    d = json.loads(SRC.read_text())
    last = d["generated"][:7]
    months = [m for m in d["months"] if FIRST <= m["month"] < last]  # the current month is still filling
    mk = [m["month"] for m in months]
    by = {m["month"]: m for m in months}
    Y = {y["year"]: y for y in d["years"]}
    yrs = [y for y in sorted(Y) if FIRST[:4] <= y]
    ev = [e for e in d["events"] if e["id"] in QUOTES]
    by_id = {e["id"]: e for e in ev}
    nmark = {e["id"]: n for n, e in enumerate(ev, 1)}
    marks = [(e["date"], n) for n, e in enumerate(ev, 1) if QUOTES[e["id"]][1]]
    pool = lambda ys, num, den: sum(Y[y][num] or 0 for y in ys) / max(1, sum(Y[y][den] or 0 for y in ys))
    mpool = lambda ks, num, den: sum(by[k].get(num, 0) for k in ks) / max(1, sum(by[k].get(den, 0) for k in ks))
    name = lambda k: by[k].get("fp_name", 0) / by[k]["fp_posts"] if by[k].get("fp_posts") else None

    # the eras of the rule: before November 2015 it covered politicians and explicit politics; then all of it;
    # paused 18 September 2025
    narrow = [str(y) for y in range(2010, 2016)]
    wide = [str(y) for y in range(2016, 2025)]
    ruled = [str(y) for y in range(2010, 2025)]
    base = pool(ruled, "fp_pol", "fp_n")
    paused = [k for k in mk if k >= "2025-10"]
    p_lo, p_hi = min(by[k]["fp_share"] for k in paused), max(by[k]["fp_share"] for k in paused)
    pre = [k for k in mk if "2025-06" <= k <= "2025-08"]
    names_ruled = sum(Y[y].get("fp_name", 0) for y in yrs if y <= "2024")
    fp_ruled = sum(Y[y]["fp_posts"] for y in yrs if y <= "2024")
    n_lo, n_hi = min(name(k) for k in paused), max(name(k) for k in paused)
    n_pool = mpool(paused, "fp_name", "fp_posts")
    sm_paused = mpool(paused, "sm_pol", "sm_n")
    rule_years = {y: Y[y].get("rule_rm", 0) for y in yrs}
    peak_rule = max(rule_years, key=rule_years.get)
    pre_wide = sum(by[k].get("rule_rm", 0) for k in mk if "2015-01" <= k <= "2015-10") / 10
    post_wide = sum(by[k].get("rule_rm", 0) for k in mk if "2016-01" <= k <= "2016-12") / 12
    ctrl = d.get("control") or {}
    pics = {m["month"]: m for m in ctrl.get("months", [])}
    pics_t = {m["month"]: m for m in ctrl.get("titles", [])}
    pics_pool = lambda ks: sum(pics[k]["fp_pol"] for k in ks if k in pics) / max(1, sum(pics[k]["fp_n"] for k in ks if k in pics))

    # the production labeler (gemma-4-31b, the site's screening) on the same front pages, months it labeled in full
    tit = {m["month"]: m for m in (d.get("titles") or {}).get("months", [])
           if m["month"] >= "2023-01" and m["fp_share"] is not None and m.get("fp_n", 0) >= 0.8 * m["fp_posts"]}
    both = lambda ys: [k for k in mk if k[:4] in ys and k in tit]
    vt = lambda ks, src: sum(src[k]["fp_pol"] for k in ks) / max(1, sum(src[k]["fp_n"] for k in ks))
    tp = [k for k in paused if k in tit]
    above = all(by[k]["fp_share"] > pics[k]["fp_share"] for k in paused if (pics.get(k) or {}).get("fp_share") is not None)

    # the 26b against the reference (gemma-4-31b reasoning) on the 261 r/pics validation titles
    items = [json.loads(l) for l in (CHECK / "items.jsonl").read_text().splitlines()]
    g26 = {r["id"]: r["label"] for r in map(json.loads, (CHECK / f"{MODEL}.jsonl").read_text().splitlines())}
    V = [it for it in items if it["set"] == "trial" and it.get("slow") and it["id"] in g26]
    ref_pol = [it for it in V if it["slow"] != "O"]
    miss26, miss31 = sum(g26[it["id"]] == "O" for it in ref_pol), sum(it["gemma"] == "O" for it in ref_pol)
    ref_o = [it for it in V if it["slow"] == "O"]
    false26, false31 = sum(g26[it["id"]] != "O" for it in ref_o), sum(it["gemma"] != "O" for it in ref_o)
    refL = Counter(g26[it["id"]] for it in V if it["slow"] == "L")
    refL31 = Counter(it["gemma"] for it in V if it["slow"] == "L")
    pairs = (d.get("titles") or {}).get("pairs") or {}
    npairs = sum(pairs.values())
    pp26 = sum(v for k, v in pairs.items() if k[0] != "O") / npairs
    pp31 = sum(v for k, v in pairs.items() if k[1] != "O") / npairs
    agree = sum(v for k, v in pairs.items() if (k[0] == "O") == (k[1] == "O")) / npairs
    cpairs = ctrl.get("pairs") or {}
    ncp = sum(cpairs.values())
    cagree = sum(v for k, v in cpairs.items() if (k[0] == "O") == (k[1] == "O")) / ncp
    pics_y = lambda src, y: (lambda ks: sum(src[k]["fp_pol"] for k in ks) / max(1, sum(src[k]["fp_n"] for k in ks)))(
        [k for k in src if k[:4] == y and src[k].get("fp_n")])
    pyrs = [y for y in yrs if y < last[:4] or any(k[:4] == y for k in pics_t)]
    ratio = {y: pics_y(pics, y) / pics_y(pics_t, y) for y in pyrs if pics_y(pics_t, y)}
    close = [y for y in pyrs if y <= "2023" and abs(pics_y(pics, y) - pics_y(pics_t, y)) <= 0.011]
    late = [y for y in pyrs if y >= "2024"]

    # chart 1: r/videos' front page on the 26b and, from 2023, the 31b; r/pics on the 26b; titles naming Trump
    series1 = [{"name": "r/videos", "color": "--s1", "values": [by[k]["fp_share"] for k in mk]},
               {"name": "r/videos, production labeler", "color": "--s1", "dash": True,
                "values": [tit[k]["fp_share"] if k in tit else None for k in mk]},
               {"name": "r/pics", "color": "--s2", "values": [(pics.get(k) or {}).get("fp_share") for k in mk]},
               {"name": "“Trump” in the title", "color": "--s3", "values": [name(k) for k in mk]}]
    chart1 = line_chart("fp", mk, series1, ymax=1.0, ystep=0.2, events=marks, right=190)
    series2 = [{"name": "r/videos", "color": "--s1", "values": [by[k].get("ci") for k in mk]},
               {"name": "r/mildlyinteresting", "color": "--s2", "values": [by[k].get("ci_base") for k in mk]},
               {"name": "r/pics", "color": "--s3", "values": [by[k].get("ci_pics") for k in mk]}]
    chart2 = line_chart("ci", mk, series2, ymax=0.2, ystep=0.05, events=marks, right=190)

    t_front = table(["year", "posts", "front-page posts", "political", "production labeler", "titles naming Trump",
                     "random submissions political"],
                    [[y, f'{Y[y]["posts"]:,}', f'{Y[y]["fp_posts"]:,}', pc(Y[y]["fp_share"], 1),
                      pc(vt(both([y]), tit), 1) if both([y]) else "–",
                      f'{Y[y].get("fp_name", 0):,}', pc(Y[y]["sm_share"], 1) + f' <span class="mut">(n={Y[y]["sm_n"]})</span>']
                     for y in yrs], num=(1, 2, 3, 4, 5, 6))
    t_check = table(["year", "r/pics, this page’s labeler", "r/pics, production labeler", "r/videos, this page’s labeler",
                     "r/videos, production labeler"],
                    [[y, pc(pics_y(pics, y), 1), pc(pics_y(pics_t, y), 1)]
                     + ([pc(vt(both([y]), by), 1), pc(vt(both([y]), tit), 1)] if both([y]) else ["–", "–"])
                     for y in pyrs], num=(1, 2, 3, 4))
    t_votes = table(["year", "political share of the day's #1", "of the whole front page", "median score, political",
                     "median score, other"],
                    [[y, pc(Y[y]["top1_pol"]), pc(Y[y]["fp_share"]),
                      f'{Y[y]["med_pol"]:,.0f}' if Y[y]["med_pol"] else "–", f'{Y[y]["med_oth"]:,.0f}' if Y[y]["med_oth"] else "–"]
                     for y in yrs], num=(1, 2, 3, 4))
    tenure = [("2009–15", [str(y) for y in range(2009, 2016)]), ("2016–24", wide), ("2025", ["2025"]), ("2026", ["2026"])]
    t_tenure = table(["front-page posts", "by newcomers (first post under a year before)", "by regulars"],
                     [[nm, pc(pool(ys, "new_pol", "new_n"), 1) + f' <span class="mut">of {sum(Y[y]["new_n"] for y in ys):,}</span>',
                       pc(pool(ys, "reg_pol", "reg_n"), 1) + f' <span class="mut">of {sum(Y[y]["reg_n"] for y in ys):,}</span>']
                      for nm, ys in tenure], num=(1, 2))
    cr = d["crowd"]
    t_crowd = table(["half-year", "r/videos posters", "r/aww posters", "Fisher p"],
                    [[b, pc(c["me"], 1), pc(c["aww"], 1), "–" if c["p"] is None else f'{c["p"]:.2g}']
                     for b, c in sorted(cr.items()) if c["n"] >= 200 and c["aww"] is not None], num=(1, 2, 3))
    gap = json.loads(GAP.read_text())
    g0, g1 = gap["subs"]["videos"]["before"], gap["subs"]["videos"]["after"]
    assert "videos" in gap["hit"] and abs(g1["up"] / g0["up"] - 1) < .05
    t_mod = table(["year", "posts", "removed by moderators or Reddit", "flaired as removed under the no-politics rule",
                   "front page removed: political", "other"],
                  [[y, f'{Y[y]["posts"]:,}'] + (["–"] if y < "2019" else [pc(Y[y]["removed"] / Y[y]["posts"])])
                   + [f'{Y[y].get("rule_rm", 0):,}']
                   + (["–", "–"] if y < "2020" else [pc(Y[y]["rm_pol"], 1), pc(Y[y]["rm_oth"], 1)])
                   for y in yrs], num=(1, 2, 3, 4, 5))
    t_rule = table(["month", "political", "r/pics", "“Trump” in the title", "flaired as removed under the rule"],
                   [[k, pc(by[k]["fp_share"], 1), pc((pics.get(k) or {}).get("fp_share"), 1), pc(name(k), 1),
                     f'{by[k].get("rule_rm", 0):,}'] for k in mk
                    if "2015-09" <= k <= "2016-03" or "2016-09" <= k <= "2017-01" or k >= "2025-06"], num=(1, 2, 3, 4))
    ev_html = "".join(
        f'<li><div class="d">{n}. {esc(e["date"])} · u/{esc(e["author"])} · score {e["score"]:,}{upvoted(e)} · '
        f'{e["comments"]:,} comment{"" if e["comments"] == 1 else "s"}</div><b>{esc(e["title"])}</b><q>{esc(QUOTES[e["id"]][0])}</q></li>'
        for n, e in enumerate(ev, 1))

    ci_y = lambda key, a, b: (lambda v: sum(v) / len(v) if v else None)([by[k][key] for k in mk if a <= k <= b and by[k].get(key) is not None])
    ci_ruled, ci_ruled_b, ci_ruled_p = (ci_y(key, "2012-01", "2024-12") for key in ("ci", "ci_base", "ci_pics"))
    ci_p, ci_pb, ci_pp = (ci_y(key, paused[0], paused[-1]) for key in ("ci", "ci_base", "ci_pics"))
    ci08 = ci_y("ci", "2008-09", "2008-10")
    vr = lambda y: Y[y]["med_pol"] / Y[y]["med_oth"]
    v_old = [y for y in yrs if "2009" <= y <= "2017"]
    v_mid = [y for y in yrs if "2018" <= y <= "2024"]
    rm_years = [y for y in ("2020", "2021", "2022", "2023") if Y[y]["rm_p"] is not None and Y[y]["rm_p"] < 0.05]
    crb = lambda a, b: [k for k in sorted(cr) if a <= k <= b and cr[k]["aww"] is not None and cr[k]["n"] >= 200]
    c_old, c_pre, c_new = crb("2012H1", "2023H2"), crb("2024H1", "2025H1"), crb("2025H2", "9999")
    c_early = crb("0000", "2011H2")
    ruled_max = max(by[k]["fp_share"] for k in mk if "2010-01" <= k <= "2025-08" and by[k].get("fp_share") is not None)
    ex = lambda bs: sum(cr[b]["me"] - cr[b]["aww"] for b in bs) / len(bs)
    sig = lambda bs: sum(cr[b]["p"] is not None and cr[b]["p"] < 0.05 and cr[b]["me"] > cr[b]["aww"] for b in bs)
    pts = lambda v: f'{"+" if v >= 0 else "−"}{abs(100 * v):.1f} points'
    aww_gap = lambda v: f'{abs(100 * v):.1f} points {"above" if v >= 0 else "below"} r/aww’s'
    each = lambda bs: "in each half-year" if sig(bs) == len(bs) else f"in {sig(bs)} of {len(bs)} half-years"
    crowd_p = (f'<p><b>{"A more political crowd from 2024, before the pause" if ex(c_pre) > 0.05 and sig(c_pre) == len(c_pre) else "The crowd"}.</b> '
               f'The measure: of 400 posters sampled each half-year, the share who also posted in political subs that half-year, set against the same share for r/aww’s posters. '
               f'From 2012 to 2023 r/videos’ posters were a little more active there than r/aww’s ({pts(ex(c_old))} on average, significant {each(c_old)}). '
               f'From the first half of 2024 to the first half of 2025, while the rule still held, they were {aww_gap(ex(c_pre))} '
               f'({rng1(min(cr[b]["me"] for b in c_pre), max(cr[b]["me"] for b in c_pre))} against {rng1(min(cr[b]["aww"] for b in c_pre), max(cr[b]["aww"] for b in c_pre))}), significant {each(c_pre)}'
               + (f'; since the pause, {aww_gap(ex(c_new))}, significant {each(c_new)}' if c_new else "")
               + f'. The posters changed first: the front page stayed at {pc(Y["2024"]["fp_share"], 1)} political in 2024, no month from 2010 to August 2025 passed {pc(ruled_max, 1)}, and it moved only when the rule was paused. '
               f'Before 2012, when Reddit was small, both crowds’ shares were high ({rng1(min(min(cr[b]["me"], cr[b]["aww"]) for b in c_early), max(max(cr[b]["me"], cr[b]["aww"]) for b in c_early))}) and are shown for completeness.</p>')

    gone = late_rates("videos")
    content = f"""<title>r/videos, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/videos, in depth</h1>
<p class="lede">For most of its life r/videos banned political videos, and on its front page the ban held: from 2010 to 2024 about {pc(base)} of front-page posts touched politics, and from 2008 to 2024 only {names_ruled} of {fp_ruled:,} front-page titles named Donald Trump. On 18 September 2025 the moderators paused the rule for a trial of “about 4 to 6 weeks”, aiming to keep the day’s politics to “no more than ~10–20% of the top 50 posts”. The next month {pc(by["2025-10"]["fp_share"])} of the front page was political, and it has been {rng(p_lo, p_hi)} every month since.</p>
<div class="fig">
<div><b>{pc(base, 1)}</b><span>of the front page political, 2010–2024, as labeled</span></div>
<div><b>{pc(vt(tp, by))}</b><span>political, October 2025 to {mname(tp[-1])}, as labeled ({pc(vt(tp, tit))} by the production labeler)</span></div>
<div><b>{pc(n_pool)}</b><span>of front-page titles naming Trump since October 2025; {names_ruled} of {fp_ruled:,} in 2008–2024</span></div>
</div>
</div>
<div class="wide">
<h2>What reached the front page</h2>
<figure>{chart1}
<figcaption>Share of each month’s front page, the ten highest-scoring posts of every UTC day, about politics, labeled from the title by gemma-4-26b-a4b; from 2023 the same posts as labeled by gemma-4-31b, the labeler of the site’s screening (dashed). r/pics’ front page on the same 26b labeler, for comparison. The green line needs no model: the share of r/videos’ front-page titles containing the word “Trump”. Numbered lines mark the moderators’ announcements quoted below.</figcaption></figure>
<details><summary>Table: front page by year</summary>{t_front}</details>
</div>
<div class="wrap">
<p>In 2008, before the archive shows any rule, {pc(Y["2008"]["fp_share"])} of r/videos’ front page was political (r/pics’: {pc(pics_pool([k for k in mk if k[:4] == "2008"]))}), {rng(*sorted((by["2008-09"]["fp_share"], by["2008-10"]["fp_share"])))} in the September and October before the US election. By 2011 the moderators were reminding posters “No politics, please” (no. {nmark["h1eqf"]}), and from 2010 to 2015, under a rule the moderators later said targeted “only a very narrow set of content”, politicians and explicitly political videos, the front page ran {rng(min(Y[y]["fp_share"] for y in narrow), max(Y[y]["fp_share"] for y in narrow))} political a year. In November 2015 the moderators widened the rule to all political content, social issues included, and opened r/PoliticalVideo for it (no. {nmark["3sure8"]}). Posts flaired as removed under the rule went from about {pre_wide:,.0f} a month in 2015 to {post_wide:,.0f} a month in 2016, and through 2016–18 the front page was {rng1(min(Y[y]["fp_share"] for y in ("2016", "2017", "2018")), max(Y[y]["fp_share"] for y in ("2016", "2017", "2018")))} political while r/pics’ ran {rng(min(pics_y(pics, y) for y in ("2016", "2017", "2018")), max(pics_y(pics, y) for y in ("2016", "2017", "2018")))}. In November 2016, the month Trump was elected, it was {pc(by["2016-11"]["fp_share"], 1)} against r/pics’ {pc(pics["2016-11"]["fp_share"], 1)}.</p>
<p>From 2019 to 2024 it ran {rng(min(Y[y]["fp_share"] for y in wide if y >= "2019"), max(Y[y]["fp_share"] for y in wide if y >= "2019"))} a year, through 2024 when r/pics’ front page was {pc(pics_y(pics, "2024"))} political. In the first months of 2025 it rose to {rng(min(by[k]["fp_share"] for k in ("2025-01", "2025-02", "2025-03")), max(by[k]["fp_share"] for k in ("2025-01", "2025-02", "2025-03")))}, and in June–August it was back to {rng(min(by[k]["fp_share"] for k in pre), max(by[k]["fp_share"] for k in pre))}. Then the rule was paused: {pc(by["2025-09"]["fp_share"])} in September, {pc(by["2025-10"]["fp_share"])} in October, {rng(p_lo, p_hi)} in every month since{", more than r/pics’ in every one of them" if above else ""}. The titles alone show it without any model: from 2008 through August 2025, {names_ruled + sum(by[k].get("fp_name", 0) for k in mk if "2025-01" <= k <= "2025-08")} front-page titles named Trump; since October 2025, {rng(n_lo, n_hi)} of each month’s.</p>
<p>The rise is not only voters choosing among the same posts. Of 100 random submissions a month, {pc(mpool(pre, "sm_pol", "sm_n"))} were political in June–August 2025 and {pc(sm_paused)} since October: more political videos were posted, and the front page lifted them further.</p>

<h2>Which labeler read the titles</h2>
<p>The site’s other title labels come from gemma-4-31b on a home server. When this page was made only the smaller gemma-4-26b-a4b was loaded there, and it labeled every front-page title here. It is not as good. On the {len(V)} r/pics titles of the site’s reference set (gemma-4-31b reasoning on each title), the 26b missed {miss26} of the {len(ref_pol)} political ones where the 31b missed {miss31}, and called {false26} of {len(ref_o)} non-political titles political where the 31b called {false31}. So the shares on this page are floors. On r/videos’ front page from 2023, where the screening labeled the same {npairs:,} posts with the 31b, the 26b called {pc(pp26, 1)} political and the 31b {pc(pp31, 1)}, and they agreed on political-vs-not for {pc(agree, 1)}. On r/pics’ whole front page, {ncp:,} titles since 2008, the two agree on {pc(cagree, 1)} and their yearly shares are within about a point {f"in {len(close)} of the years before 2024" if len(close) < len([y for y in pyrs if y <= "2023"]) else "until 2024"}; from 2024, when r/pics turned political, the 26b reads {rng(min(1 - ratio[y] for y in late), max(1 - ratio[y] for y in late))} fewer posts as political. The pattern on this page does not depend on the labeler; its level since October 2025 does, by about {100 * (vt(tp, tit) - vt(tp, by)):.0f} points.</p>
<details><summary>Table: the two labelers on the same front pages, by year</summary>{t_check}</details>
<p><b>Sides are not reported.</b> The 26b reads the side of whoever a title names rather than the side it takes: of the reference set’s {sum(refL.values())} left-leaning titles it called {refL["L"]} left-leaning and {refL["R"]} right-leaning (the 31b: {refL31["L"]} and {refL31["R"]}).</p>

<h2>What the moderators said</h2>
<p>The rule stayed through the 2016 election, when the moderators sent posters to r/PoliticalVideo on election day with Reddit gold as prizes (no. {nmark["5bwfnl"]}), and in 2016 they flaired {rule_years["2016"]:,} posts as removed under it{", the most in any year" if peak_rule == "2016" else ""}. They made one exception of their own: a megathread for net neutrality in November 2017 (no. {nmark["7ejban"]}), which with a score of {by_id["7ejban"]["score"]:,} was the top post of its month; that month the front page was {pc(by["2017-11"]["fp_share"], 1)} political. On the evening a gunman fired at Donald Trump’s rally in Butler, Pennsylvania, in July 2024, they reminded the sub that it was “a politics-free and gore-free zone” (no. {nmark["1e2o25r"]}, {pc(by_id["1e2o25r"]["ratio"])} upvoted), and in January 2025 they let videos of Elon Musk stay up if they were not about politics (no. {nmark["1i040tn"]}).</p>
<p>The pause came on 18 September 2025 (no. {nmark["1nkffbv"]}). It allowed politicians in non-political videos, social-justice issues and policy outright, and the day’s politics up to a share of the top posts. Commenters were against it: the most upvoted replies were “Videos gonna turn into another politics sub even with restrictions” (264 points) and, an hour in, “almost every single post now is political” (124); the post itself was {pc(by_id["1nkffbv"]["ratio"])} upvoted. The moderators did not reply in the thread, and the archive holds no announcement from them since. Posts flaired as removed under the rule fell from {by["2025-09"].get("rule_rm", 0):,} in September to {by["2025-10"].get("rule_rm", 0):,} in October and none after. The labeler does not separate the day’s politics from the rest, but titles naming Trump alone have been {"above the 20% mark every month since October 2025" if n_lo > 0.2 else f"{rng(n_lo, n_hi)} of the front page since October 2025"}.</p>
<ol class="events">{ev_html}</ol>
<details><summary>Table: the rule at work around November 2015, the 2016 election, and the pause</summary>{t_rule}</details>

<h2>What the comments talk about</h2>
</div>
<div class="wide"><figure>{chart2}
<figcaption>Share of all comments naming US politics (a fixed list of 21 names and terms: trump, biden, republican, maga, congress, election…), counted by the archive over every comment, against r/mildlyinteresting and r/pics.</figcaption></figure></div>
<div class="wrap">
<p>Independent of the titles and of the model. The rule covered the videos, not the comments, and while it held r/videos’ commenters named US politics in {pc(ci_ruled, 2)} of comments (2012–24), more than r/mildlyinteresting’s {pc(ci_ruled_b, 2)} and less than r/pics’ {pc(ci_ruled_p, 2)}; in September and October 2008 it was {pc(ci08, 1)}. Since October 2025 it has been {pc(ci_p, 1)}, {ci_p / ci_ruled:.0f} times the earlier rate and {ci_p / ci_pp:.1f} times r/pics’ {pc(ci_pp, 1)} in the same months.</p>

<h2>Who posted it, and who voted it up</h2>
<p><b>Voters lift it.</b> From 2009 to 2017 a political front-page post’s median score was within {100 * max(abs(vr(y) - 1) for y in v_old):.0f}% of other posts’. From 2018 the few political posts that reached the front page scored more, {100 * (min(vr(y) for y in v_mid) - 1):.0f}–{100 * (max(vr(y) for y in v_mid) - 1):.0f}% more a year to 2024; in 2025 {vr("2025"):.1f} times as much, in 2026 {vr("2026"):.1f} times. A political post was the day’s #1 on {pc(Y[last[:4]]["top1_pol"])} of days in {last[:4]}, against {pc(Y[last[:4]]["fp_share"])} of the front page.</p>
<details><summary>Table: votes by year</summary>{t_votes}</details>
<p><b>{"Newcomers first, then regulars" if pool(["2025"], "new_pol", "new_n") - pool(["2025"], "reg_pol", "reg_n") > 0.05 else "Newcomers and regulars alike"}.</b> Until 2024 posters in their first year on the sub and regulars put about as much politics on the front page. In 2025 {pc(pool(["2025"], "new_pol", "new_n"))} of newcomers’ front-page posts were political against {pc(pool(["2025"], "reg_pol", "reg_n"))} of regulars’; in {last[:4]}, {pc(pool([last[:4]], "new_pol", "new_n"))} and {pc(pool([last[:4]], "reg_pol", "reg_n"))}.</p>
{t_tenure}
{crowd_p}
<details><summary>Table: crowd co-activity, 400 posters per half-year</summary>{t_crowd}</details>

<h2>What gets removed</h2>
<p>Removal flairs show the rule at work from 2013: “Political”, then “R1: political”, “Rule 1: Politics” and from August 2023 “R2: No Politics”, on {rule_years["2013"]:,} posts in 2013, {rule_years["2014"]:,} in 2014 and {rule_years[peak_rule]:,} in {peak_rule}, the year after the rule was widened. The archive records removals themselves from late 2019. In {", ".join(rm_years[:-1])} and {rm_years[-1]} political front-page posts were removed more often than others ({", ".join(f'{pc(Y[y]["rm_pol"])} against {pc(Y[y]["rm_oth"])} in {y}' for y in rm_years)}), so the rule reached even posts that had risen. From 2024 the archive marks almost no front-page post as removed, political or not, while it marks {pc(Y["2024"]["removed"] / Y["2024"]["posts"])} of all 2024 submissions. That is the archive, which stopped recording removals that come late, not the moderators. {BOT[0].upper() + BOT[1:]} saw at least {pc(gone["all"]["pol"])} of political front-page posts go between December 2023 and February 2026, against {pc(gone["all"]["oth"])} of the rest. <b>The pause shows there too:</b> from late November 2024 to 17 September 2025 it saw {gone["ruled"]["k_pol"]} of {gone["ruled"]["n_pol"]} political front-page posts go ({pc(gone["ruled"]["pol"])}), and from then to February 2026 {gone["paused"]["k_pol"]} of {gone["paused"]["n_pol"]:,} ({pc(gone["paused"]["pol"], 1)}).</p>
<details><summary>Table: removal by year</summary>{t_mod}<p class="mut">Don’t compare 2024 with the years after it. On the evening of 5 February 2025 the posts marked as removed by moderators dropped, from {g0["mod"]:,} in the two weeks before to {g1["mod"]:,} in the two after, while the posts left up stayed level ({g0["up"]:,} and {g1["up"]:,}). The same happened that evening on at least {len(gap["hit"]) - 1} other subs. Most likely the archive stopped catching posts that are removed as they come in.</p></details>

<h2>How this was measured</h2>
<p>Every r/videos post since January 2008 ({sum(Y[y]["posts"] for y in Y):,}) from the Arctic Shift archive; each UTC day’s ten highest-scoring posts by final score, removed posts included, plus 100 random posts a month, each title labeled O (not political), P (political, no US side), L or R by gemma-4-26b-a4b on a home server, 40 titles a request, the rubric and settings of the site’s screening. r/pics’ front page was labeled the same way as the control. The production labels for 2023 on are the screening’s, by gemma-4-31b. The moderators’ posts are every stickied or moderator-distinguished post in the archive; the removal flairs are every post whose flair names politics.</p>
<p>Limits: a title is not the video. A video about a politician with a neutral title is read as not political, and the 26b misses more of those than the production labeler does, so every share here is a floor. The Trump count is one word in a title, the plainest check there is, and it misses every other political subject. The comment count is keyword matching, comparable only against the other subs.</p>

<h2>Honest name</h2>
<p class="verdict">r/videos: since its moderators paused the no-politics rule in September 2025, mostly US political videos, voted to the top; until then, videos, with politics kept to about one front-page post in sixteen.</p>
<p class="mut">Data: Arctic Shift. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    site = publish(content, "videos")
    print(f"wrote {OUT} and {site} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
