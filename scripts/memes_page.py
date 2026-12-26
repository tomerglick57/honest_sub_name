"""Build the r/memes deep-dive page from data/out/deep/memes.json
(scripts/deep_series.py memes): data/out/memes.html bare, docs/memes.html on
the site. Charts, tables and checks: honest_sub/deep_page.py; the audit by eye:
data/out/image_check/memes.audit.json.

Usage: python3 scripts/memes_page.py
"""
import collections, json, math, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, checks, esc, line_chart, pc, rng, table, upvoted
from honest_sub.late import BOT, late_rates
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/memes.json")
AUDIT = pathlib.Path("data/out/image_check/memes.audit.json")
ME_IRL = pathlib.Path("data/out/deep/me_irl.json")  # its comment rate, for comparison
GAP = pathlib.Path("data/out/archive_gap.json")  # scripts/archive_gap.py
OUT = pathlib.Path("data/out/memes.html")
FIRST = "2013-01"  # before 2013 under 70% of front-page images survive

# The moderators' announcements, quoted from the posts (scripts/deep_series.py CONFIG);
# image posts are described. `mark` puts the event's number on the charts.
QUOTES = {
    "bulv4i": ("The rules, eleven until then, gathered under three values: “We have retained some red flag content to avoid, e.g. politics, gore, death, etc., to emphasize it's importance.”", False),
    "j2exqm": ("Breaking rule 11 will result in your post being removed, repeated offenses will result in a ban. You may feature a politician in your meme, but keep political posts to a more suitable subreddit such as r/PoliticalHumor.", False),
    "jo05dd": ("With the election in mid-swing in the U.S., an uptick in political posts is expected. Please remember that any and all political posts are disallowed by Rule 11, with the exception of absurd memes featuring politicians.", True),
    "ksm802": ("Posted the day after the Capitol riot. The image is a “no politics” sign: the word, struck through.", False),
    "l2rm9a": ("Normally we don’t allow political posts, and we don’t allow non-OC either. However, we want to give the people what they want. … Posting them outside this thread will result in removal.", False),
    "1bug5i6": ("A gif of Moses with the tablets. The new rules replace Rule 11 with Rule 2, “no memes about prohibited topics”, politics first on the list.", True),
    "1e2rfwg": ("A SpongeBob image: “I need you to read Rule 2: NO MEMES ABOUT POLARIZING/POLITICAL TOPICS, VULNERABLE GROUPS, VIOLENCE, etc”.", True),
    "1ne99pd": ("The image is gone; the title is the announcement.", False),
    "1r4jnof": ("The Simpsons’ bus driver: “Don’t make me tap the sign.” The sign: “Politics”, crossed out.", True),
}
ERAS = [("2013–18", 2013, 2018), ("2019–22", 2019, 2022), ("2023–26", 2023, 2026)]  # the audit's eras


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def main():
    d = json.loads(SRC.read_text())
    last = d["generated"][:7]
    months = [m for m in d["months"] if FIRST <= m["month"] < last]  # the current month is still filling
    mk = [m["month"] for m in months]
    by = {m["month"]: m for m in months}
    Y = {y["year"]: y for y in d["years"]}
    ev = [e for e in d["events"] if e["id"] in QUOTES]
    marks = [(e["date"], n) for n, e in enumerate(ev, 1) if QUOTES[e["id"]][1]]
    pool = lambda ys, num, den: sum(Y[y][num] or 0 for y in ys) / max(1, sum(Y[y][den] or 0 for y in ys))
    mpool = lambda ks, num, den: sum(by[k][num] for k in ks) / max(1, sum(by[k][den] for k in ks))
    ck = checks("memes")
    nmark = {e["id"]: n for n, e in enumerate(ev, 1)}

    early = [str(y) for y in range(2013, 2018)]   # the small sub, before 2018's growth
    big = [str(y) for y in range(2018, 2026)]     # the mass sub, 2018-2025
    base = pool(big, "fp_pol", "fp_n")
    sm_base = sum(Y[y]["sm_share"] * Y[y]["sm_n"] for y in big) / sum(Y[y]["sm_n"] for y in big)
    lo_y = min(big, key=lambda y: Y[y]["fp_share"])
    hi_y = max(big, key=lambda y: Y[y]["fp_share"])
    y16 = Y["2016"]
    spike = [by[k]["fp_share"] for k in ("2026-02", "2026-03")]
    after = [by[k]["fp_share"] for k in mk if "2026-04" <= k]
    war = ["2022-02", "2022-03"]
    war_rm = mpool(war, "fp_rm_pol", "fp_pol")
    war_oth = sum(by[k]["fp_rm_non"] for k in war) / sum(by[k]["fp_n"] - by[k]["fp_pol"] for k in war)
    ci_rate = lambda key, a, b: (lambda v: sum(v) / len(v))([by[k][key] for k in mk if a <= k <= b and by[k].get(key) is not None])
    ci16, ci16b = ci_rate("ci", "2016-01", "2016-12"), ci_rate("ci_base", "2016-01", "2016-12")
    ci_m, ci_mb = ci_rate("ci", "2019-01", "2025-12"), ci_rate("ci_base", "2019-01", "2025-12")
    ci26, ci26b = ci_rate("ci", "2026-02", "2026-03"), ci_rate("ci_base", "2026-02", "2026-03")
    me_ci = {m["month"]: m.get("ci") for m in json.loads(ME_IRL.read_text())["months"]} if ME_IRL.exists() else {}
    me_avg = lambda a, b: (lambda v: sum(v) / len(v) if v else None)([v for k, v in me_ci.items() if a <= k <= b and v is not None])
    me_ci0, me_ci26 = me_avg("2016-01", "2025-12"), me_avg("2026-02", "2026-03")
    rule_peak = max(mk, key=lambda k: by[k].get("rule_rm", 0))
    since26 = max((k for k in mk if k < "2026-03" and by[k].get("rule_rm", 0) >= by["2026-03"]["rule_rm"]), default=None)

    # the audit by eye: per era, how often the labeler's "political" holds, and how often its O misses
    aud = json.loads(AUDIT.read_text())["rows"]
    rand = [r for r in aud if "random" in r["set"]]
    miss_k, miss_n = sum(r["first"] == "O" and r["human"] != "O" for r in rand), sum(r["first"] == "O" for r in rand)
    m_lo, m_hi = wilson(miss_k, miss_n)
    eras = []
    for name, a, b in ERAS:
        rr = [r for r in rand if r["set"].startswith(name)]
        pol = [r for r in rr if r["first"] != "O"]
        k = sum(r["human"] != "O" for r in pol)
        s = pool([str(y) for y in range(a, b + 1)], "fp_pol", "fp_n")
        p_lo, p_hi = wilson(k, len(pol))
        hum = [r["human"] for r in rr if r["human"] != "O"]
        eras.append({"name": name, "s": s, "k": k, "n": len(pol), "fix": s * k / len(pol) + (1 - s) * miss_k / miss_n,
                     "lo": s * p_lo + (1 - s) * m_lo, "hi": s * p_hi + (1 - s) * m_hi,
                     "pol": len(hum), "L": hum.count("L"), "R": hum.count("R")})
    E = {e["name"]: e for e in eras}
    wrong = sum(r["first"] != "O" and r["human"] == "O" for r in rand)
    wrong_p = sum(r["first"] == "P" and r["human"] == "O" for r in rand)
    side = [r for r in aud if "side-pass" in r["set"]]
    sc = {s: collections.Counter(r["human"] for r in side if r["side"] == s) for s in "LR"}
    late_pol = E["2019–22"]["pol"] + E["2023–26"]["pol"]
    late_sided = sum(E[n]["L"] + E[n]["R"] for n in ("2019–22", "2023–26"))

    # chart 1: r/memes from its images and, from 2023, its titles; r/me_irl on the same image labeler
    tit = {m["month"]: m["fp_share"] for m in (d.get("titles") or {}).get("months", [])  # months the screening labeled in full
           if m["month"] >= "2023-01" and m["fp_share"] is not None and m.get("fp_n", 0) >= 0.8 * m["fp_posts"]}
    ctrl = d.get("control") or {}
    meirl = {m["month"]: m["fp_share"] for m in ctrl.get("months", []) if m["month"] >= "2015-01"}
    series1 = [{"name": "r/memes, images", "color": "--s1", "values": [by[k]["fp_share"] for k in mk]},
               {"name": "r/memes, titles", "color": "--s1", "dash": True, "values": [tit.get(k) for k in mk]},
               {"name": "r/me_irl, images", "color": "--s2", "values": [meirl.get(k) for k in mk]}]
    chart1 = line_chart("fp", mk, series1, ymax=0.3, ystep=0.05, events=marks, right=175)
    series2 = [{"name": "r/memes", "color": "--s1", "values": [by[k].get("ci") for k in mk]},
               {"name": "r/mildlyinteresting", "color": "--s2", "values": [by[k].get("ci_base") for k in mk]},
               {"name": "r/pics", "color": "--s3", "values": [by[k].get("ci_pics") for k in mk]}]
    top2 = max(v for s in series2 for v in s["values"] if v is not None)
    chart2 = line_chart("ci", mk, series2, ymax=(int(top2 * 50) + 1) / 50, ystep=0.02, events=marks)

    yrs = [y for y in sorted(Y) if FIRST[:4] <= y]
    cov = lambda y: Y[y]["fp_img"] / Y[y]["fp_posts"] if Y[y]["fp_posts"] else None
    t_front = table(["year", "posts", "front-page posts", "with an image", "labeled", "political", "random submissions political"],
                    [[y, f'{Y[y]["posts"]:,}', f'{Y[y]["fp_posts"]:,}', pc(cov(y)), f'{Y[y]["fp_n"]:,}', pc(Y[y]["fp_share"], 1),
                      pc(Y[y]["sm_share"], 1) + f' <span class="mut">(n={Y[y]["sm_n"]})</span>'] for y in yrs], num=(1, 2, 3, 4, 5, 6))
    t_audit = table(["years", "political, as labeled", "political calls that held", "corrected", "95% range"],
                    [[e["name"], pc(e["s"], 1), f'{e["k"]} of {e["n"]}', pc(e["fix"], 1), f'{pc(e["lo"], 1)}–{pc(e["hi"], 1)}'] for e in eras],
                    num=(1, 2, 3, 4))
    t_votes = table(["year", "political share of the day's #1", "of the whole front page", "median score, political", "median score, other"],
                    [[y, pc(Y[y]["top1_pol"]), pc(Y[y]["fp_share"]),
                      f'{Y[y]["med_pol"]:,.0f}' if Y[y]["med_pol"] else "–", f'{Y[y]["med_oth"]:,.0f}' if Y[y]["med_oth"] else "–"]
                     for y in yrs], num=(1, 2, 3, 4))
    tenure = [("2013–17", early), ("2018–21", ["2018", "2019", "2020", "2021"]), ("2022–25", ["2022", "2023", "2024", "2025"]), ("2026", ["2026"])]
    t_tenure = table(["front-page posts", "by newcomers (first post under a year before)", "by regulars"],
                     [[name, pc(pool(ys, "new_pol", "new_n"), 1) + f' <span class="mut">of {sum(Y[y]["new_n"] for y in ys):,}</span>',
                       pc(pool(ys, "reg_pol", "reg_n"), 1) + f' <span class="mut">of {sum(Y[y]["reg_n"] for y in ys):,}</span>']
                      for name, ys in tenure], num=(1, 2))
    t_crowd = table(["half-year", "r/memes posters", "r/aww posters", "Fisher p"],
                    [[b, pc(c["me"], 1), pc(c["aww"], 1), "–" if c["p"] is None else f'{c["p"]:.2g}']
                     for b, c in sorted(d["crowd"].items()) if b >= "2016H1" and c["n"] >= 200], num=(1, 2, 3))
    gap = json.loads(GAP.read_text())
    g0, g1 = gap["subs"]["memes"]["before"], gap["subs"]["memes"]["after"]
    assert "memes" in gap["hit"] and abs(g1["up"] / g0["up"] - 1) < .05
    t_mod = table(["year", "posts", "removed by moderators or Reddit", "flaired as removed under the no-politics rule",
                   "front page removed: political", "other"],
                  [[y, f'{Y[y]["posts"]:,}'] + (["–"] if y < "2019" else [pc(Y[y]["removed"] / Y[y]["posts"])])
                   + [f'{Y[y].get("rule_rm", 0):,}']
                   + (["–", "–"] if y < "2019" else [pc(Y[y]["rm_pol"], 1), pc(Y[y]["rm_oth"], 1)])
                   for y in yrs], num=(1, 2, 3, 4, 5))
    t_rule = table(["month", "front page political", "flaired as removed under the no-politics rule"],
                   [[k, pc(by[k]["fp_share"], 1), f'{by[k].get("rule_rm", 0):,}'] for k in mk
                    if "2020-09" <= k <= "2021-02" or "2022-01" <= k <= "2022-04" or k >= "2025-09"], num=(1, 2))
    ev_html = "".join(
        f'<li><div class="d">{n}. {esc(e["date"])} · u/{esc(e["author"])} · score {e["score"]:,}{upvoted(e)} · '
        f'{e["comments"]:,} comment{"" if e["comments"] == 1 else "s"}</div><b>{esc(e["title"])}</b><q>{esc(QUOTES[e["id"]][0])}</q></li>'
        for n, e in enumerate(ev, 1))

    cr = d["crowd"]
    c_new = [b for b in ("2024H2", "2025H1", "2025H2", "2026H1") if b in cr]
    c_old = [f"{y}H{h}" for y in range(2017, 2024) for h in (1, 2) if f"{y}H{h}" in cr] + ["2024H1"]
    ex = lambda bs: sum(cr[b]["me"] - cr[b]["aww"] for b in bs) / len(bs)
    pairs = (d.get("titles") or {}).get("pairs") or {}
    npairs = sum(pairs.values())
    img_pol = sum(v for k, v in pairs.items() if k[0] != "O") / npairs if npairs else None
    tit_pol = sum(v for k, v in pairs.items() if k[1] != "O") / npairs if npairs else None
    agree = sum(v for k, v in pairs.items() if (k[0] == "O") == (k[1] == "O")) / npairs if npairs else None
    img_only = sum(v for k, v in pairs.items() if k[0] != "O" and k[1] == "O")
    tit_only = sum(v for k, v in pairs.items() if k[0] == "O" and k[1] != "O")
    both = sum(v for k, v in pairs.items() if k[0] != "O" and k[1] != "O")
    me_spike = [meirl[k] for k in ("2026-02", "2026-03") if meirl.get(k) is not None]
    by_id = {e["id"]: e for e in ev}
    mname = lambda k: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][int(k[5:]) - 1] + " " + k[:4]
    ci_top = sorted(sorted((k for k in mk if k >= "2019-01" and by[k].get("ci") is not None), key=lambda k: -by[k]["ci"])[:2])
    vote_max = max(Y[y]["med_pol"] / Y[y]["med_oth"] for y in yrs[:-1] if Y[y]["med_pol"])
    top1_big = sum(Y[y]["top1_pol"] for y in big) / len(big)
    rm_years = [y for y in ("2020", "2021", "2022", "2023") if Y[y]["rm_p"] is not None and Y[y]["rm_p"] < 0.05]
    vote_low = [y for y in yrs[:-1] if Y[y]["med_pol"] and Y[y]["med_pol"] < Y[y]["med_oth"]]
    fetch = d["fetch"]
    n_fetch = sum(fetch.values())

    method = []
    if "pilot" in ck:
        method.append(f'In a seeded pilot of {ck["pilot"][0]} front-page images across the sub’s life, batches of four agreed with the same model reasoning on each image alone on {pc(ck["pilot"][1], 1)} of political-vs-not calls.')
    if "validate" in ck:
        n, a, fp_, fn_ = ck["validate"]
        method.append(f'Against that reasoning reference on {n} images stratified by era and label (rare labels oversampled), production agreed on {pc(a, 1)}; it called {fp_} political that the reference did not, and missed {fn_}.')
    if "repeat" in ck:
        method.append(f'Re-running {ck["repeat"][0]} production images in their original batches returned '
                      + ("the same label for every one." if ck["repeat"][1] == 1 else f'the same label for {pc(ck["repeat"][1], 1)}.'))
    method.append(f'By eye, blind to the label, on {len(rand)} random front-page images (in each of three eras, {E["2013–18"]["n"]} the model called political and {miss_n // len(ERAS)} it did not): its political calls held on '
                  + ", ".join(f'{e["k"]} of {e["n"]} in {e["name"]}' for e in eras[:-1]) + f' and {eras[-1]["k"]} of {eras[-1]["n"]} in {eras[-1]["name"]}'
                  + f', and {miss_k} of its {miss_n} not-political calls were political. Most of its wrong political calls ({wrong_p} of {wrong}) were P, political with no US side, among them Elon Musk’s Area 51 tweet, a Canada Day meme and a joke about working from home; the model also read a “Joe Mama” joke and the Amber Heard trial as right-leaning.')

    gone = late_rates("memes")
    content = f"""<title>r/memes, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/memes, in depth</h1>
<p class="lede">r/memes has banned political memes since at least 2015, and on its front page the ban mostly holds. Since the sub grew into one of Reddit’s largest in 2018, about one front-page post in twenty has touched politics, voters lifted those posts no higher than the rest, and since 2019 most of them have taken no US side. It slipped when the news was loud: in 2016, when the sub was small; in February 2022, when Russia invaded Ukraine; and in February and March 2026, until the moderators posted “don’t make me tap the sign”.</p>
<div class="fig">
<div><b>{pc(base, 1)}</b><span>of the front page political as labeled, 2018–2025</span></div>
<div><b>{pc(y16["fp_share"])}</b><span>in 2016, when the sub was small</span></div>
<div><b>{pc(by["2022-02"]["fp_share"])}</b><span>February 2022, the month Russia invaded Ukraine</span></div>
<div><b>{rng(min(spike), max(spike))}</b><span>February–March 2026</span></div>
</div>
</div>
<div class="wide">
<h2>What reached the front page</h2>
<figure>{chart1}
<figcaption>Share of each month’s front page, the ten highest-scoring posts of every UTC day, about politics: from the image, labeled by a vision model, and from 2023 from the title, the screening’s labels on the same posts (dashed). r/me_irl’s front page, labeled from its images the same way, for comparison. Numbered lines mark the moderators’ announcements quoted below.</figcaption></figure>
<details><summary>Table: front page by year</summary>{t_front}</details>
</div>
<div class="wrap">
<p>While the sub was small its front page ran {rng(min(Y[y]["fp_share"] for y in early), max(Y[y]["fp_share"] for y in early))} political a year, most in 2016, the US election year ({pc(by["2016-11"]["fp_share"])} that November). From 2018, as it grew past two million subscribers, it settled at {rng(Y[lo_y]["fp_share"], Y[hi_y]["fp_share"])} a year, and 100 random submissions a month, removed ones included, ran a little more political ({pc(sm_base, 1)} in 2018–25 against {pc(base, 1)} on the front page). Three months broke the pattern, and each had loud news. In February 2022 Russia invaded Ukraine and {pc(by["2022-02"]["fp_share"])} of the front page was about the war. In February and March 2026 it was {rng(min(spike), max(spike))}, the months r/me_irl’s front page, read by the same model, turned political ({rng(min(me_spike), max(me_spike))}); from April r/memes went back to {rng(min(after), max(after))} while r/me_irl stayed high.</p>
<p>Those are the model’s counts, and on a sub this lightly political its mistakes matter. Checked by eye, its political calls held about four times in five in 2013–18 and 2023–26 but only {E["2019–22"]["k"]} times in {E["2019–22"]["n"]} in 2019–22, and it rarely labeled a political image not political ({miss_k} of {miss_n}). Corrected for both, the front page was about {pc(E["2013–18"]["fix"])} political in 2013–18, {pc(E["2019–22"]["fix"])} in 2019–22 and {pc(E["2023–26"]["fix"])} in 2023–26; the flat line through 2019–22 overstates those years. The misses are too rare to count precisely, so each corrected share has a wide range.</p>
<details><summary>Table: the labels checked by eye, by era (misses: {miss_k} of {miss_n}, all years)</summary>{t_audit}</details>

<h2>What the moderators said</h2>
<p>The rule is old: the first removal flair naming politics, “political - read the sidebar”, is from January 2015, and when the rules were rewritten in 2019 politics stayed on the list. Through the 2020 US election and its aftermath the moderators reminded the sub three times (nos. {nmark["j2exqm"]}, {nmark["jo05dd"]} and {nmark["ksm802"]}, the last the day after the Capitol riot), and posts flaired as removed under the rule rose to {by["2020-11"]["rule_rm"]:,} in November 2020 and {by["2021-01"]["rule_rm"]:,} in January 2021{", the most in any month" if rule_peak == "2021-01" else ""}; the front page held at {pc(by["2020-11"]["fp_share"], 1)} and {pc(by["2021-01"]["fp_share"], 1)}. Two days after the inauguration they made one exception, a single thread for Bernie Sanders memes. In 2024 the rule became Rule 2, “no memes about prohibited topics”, politics first on the list, and in September 2025 “zero tolerance”. The last reminder, on 14 February 2026, was {"the least liked of these" if min(ev, key=lambda e: e["ratio"])["id"] == "1r4jnof" else "less liked than most"} ({pc(by_id["1r4jnof"]["ratio"])} upvoted), {pc(by["2026-02"]["fp_share"])} of the front page political that month; in March removals under the rule rose to {by["2026-03"]["rule_rm"]:,}, the most {f"since {mname(since26)}" if since26 else "on record"}, and in April the front page was back to {pc(by["2026-04"]["fp_share"])}.</p>
<p>The invasion of Ukraine tested a neighbouring rule, Rule 10, against memes about deaths, terror attacks and war. In February and March 2022 the moderators removed {pc(war_rm)} of the political front-page posts, most of them about the invasion, against {pc(war_oth)} of the rest. Most of those removals carry no reason; the few that do cite reposts, the politics rule or Rule 10.</p>
<ol class="events">{ev_html}</ol>
<details><summary>Table: the no-politics rule at work around the 2020 election, the invasion of Ukraine and 2026</summary>{t_rule}</details>

<h2>Images and titles</h2>
<p>r/memes titles, unlike r/me_irl’s, say something, so the site’s screening labeled them. On the same {npairs:,} front-page posts from 2023, the images call {pc(img_pol, 1)} political and the titles {pc(tit_pol, 1)}; they agree on political-vs-not for {pc(agree, 1)}. {img_only} posts are political only in the picture, {tit_only} only in the title, {both} in both. On a meme sub the title misses most of the politics, which is why this page reads the images.</p>

<h2>What the comments talk about</h2>
</div>
<div class="wide"><figure>{chart2}
<figcaption>Share of all comments naming US politics (a fixed list of 21 names and terms: trump, biden, republican, maga, congress, election…), counted by the archive over every comment, against r/mildlyinteresting and r/pics.</figcaption></figure></div>
<div class="wrap">
<p>Independent of the images and of the model: while the sub was small its commenters named US politics more than r/mildlyinteresting’s, {pc(ci16, 2)} of comments in 2016 against {pc(ci16b, 2)}. Since 2019 they have named it about half as often ({pc(ci_m, 2)} against {pc(ci_mb, 2)}), most in {" and ".join(f'{mname(k)} ({pc(by[k]["ci"], 2)})' for k in ci_top)}. February–March 2026 brought a smaller rise, to {pc(ci26, 2)}, still under r/mildlyinteresting’s {pc(ci26b, 2)}; {f"r/me_irl’s, in the same months, rose to {pc(me_ci26, 1)}, {me_ci26 / me_ci0:.0f} times their own 2016–25 rate." if me_ci26 else ""}</p>

<h2>Which side</h2>
<p>This site’s other pages split political posts by US side. On r/memes the side labels do not hold: of {sum(sc["L"].values())} front-page images the side pass called left-leaning, a blind look found {sc["L"]["L"]} taking the left’s side, {sc["L"]["R"]} the right’s, {sc["L"]["P"]} no US side and {sc["L"]["O"]} not political; of {sum(sc["R"].values())} it called right-leaning, {sc["R"]["R"]} took the right’s side, {sc["R"]["L"]} the left’s, {sc["R"]["P"]} none and {sc["R"]["O"]} were not political. Most of r/memes’ politics takes no side to find: wars, US hospital bills, guns, billionaires, China. In the random samples viewed for the audit, {E["2013–18"]["L"] + E["2013–18"]["R"]} of the {E["2013–18"]["pol"]} political images from 2013–18 took a US side, {E["2013–18"]["L"]} the left’s and {E["2013–18"]["R"]} the right’s; from 2019 on, {late_sided} of {late_pol}. So this page reports no sides.</p>

<h2>Who posted it, and who voted it up</h2>
<p><b>Voters did not lift it.</b> In {len(vote_low)} of the {len(yrs) - 1} full years since 2013 a political front-page post’s median score was below other posts’, and in no year more than {100 * (vote_max - 1):.0f}% above; a political post was the day’s #1 about as often as its share of the front page ({pc(top1_big, 1)} of days in 2018–25, against {pc(base, 1)} of the front page).</p>
<details><summary>Table: votes by year</summary>{t_votes}</details>
<p><b>Newcomers and regulars alike.</b></p>
{t_tenure}
<p><b>A more political crowd since late 2024.</b> Through the first half of 2024 r/memes’ posters were about as active in political subs as r/aww’s ({"+" if ex(c_old) >= 0 else "−"}{abs(100 * ex(c_old)):.1f} points on average, 2017 to mid-2024); from the second half of 2024 to the first half of 2026 they were {100 * ex(c_new):.1f} points more, significant in each half-year. The front page did not follow, except in February and March 2026.</p>
<details><summary>Table: crowd co-activity, 400 posters per half-year</summary>{t_crowd}</details>

<h2>What gets removed</h2>
<p>The archive records removals from late 2019. In {", ".join(rm_years[:-1])} and {rm_years[-1]} political front-page posts were removed more often than others ({", ".join(f'{pc(Y[y]["rm_pol"])} against {pc(Y[y]["rm_oth"])} in {y}' for y in rm_years)}), so the rule reached even posts that had risen. From 2024 the archive marks almost no front-page post as removed, political or not, while it marks {pc(Y["2024"]["removed"] / Y["2024"]["posts"])} of all 2024 submissions. That is the archive, which stopped recording removals that come late, not the moderators: {BOT} saw at least {pc(gone["all"]["all_"])} of the front page go between December 2023 and February 2026.</p>
<details><summary>Table: removal by year</summary>{t_mod}<p class="mut">Don’t compare 2024 with the years after it. On the evening of 5 February 2025 the posts marked as removed by moderators dropped, from {g0["mod"]:,} in the two weeks before to {g1["mod"]:,} in the two after, while the posts left up stayed level ({g0["up"]:,} and {g1["up"]:,}). The same happened that evening on at least {len(gap["hit"]) - 1} other subs. Most likely the archive stopped catching posts that are removed as they come in.</p></details>

<h2>How this was measured</h2>
<p>Every r/memes post since 2008 ({sum(Y[y]["posts"] for y in Y):,}) from the Arctic Shift archive; each UTC day’s ten highest-scoring posts by final score, removed posts included, plus 100 random posts a month. Each image was fetched from its link or Reddit’s preview (videos as a still frame); {pc(fetch.get("ok", 0) / n_fetch)} of {n_fetch:,} selected posts still have one, {rng(min(cov(y) for y in yrs), max(cov(y) for y in yrs))} of the front page in any year from {FIRST[:4]}. Deleted images are gone, so every share is of the labeled images.</p>
<p>Labels come from gemma-4-26b-a4b on a home server, four images a request, O (not political), P (political, no US side), L or R, the rubric of the site’s title labels plus one rule for pictures: a politician’s face used as a template for a joke about something else is not political. It is the labeler of the r/me_irl page, so the two subs compare directly. {" ".join(method)}</p>
<p>Limits: unlike on r/me_irl, the shares here are not floors; in 2019–22 the model’s wrong political calls outnumber its misses. A still image of a video, a meme about someone the model does not know, and a joke whose politics sit in the comments are all read as not political. The comment count is keyword matching, comparable only against the other subs.</p>

<h2>Honest name</h2>
<p class="verdict">r/memes: memes, under a no-politics rule that mostly holds; about one front-page post in twenty touches politics, more when a war or a US election is in the news, and little of it takes a side.</p>
<p class="mut">Data: Arctic Shift. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    site = publish(content, "memes")
    print(f"wrote {OUT} and {site} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
