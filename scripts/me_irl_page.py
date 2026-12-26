"""Build the r/me_irl deep-dive page from data/out/deep/me_irl.json
(scripts/deep_series.py me_irl): data/out/me_irl.html bare, docs/me_irl.html
on the site. Charts, tables and checks: honest_sub/deep_page.py.

Usage: python3 scripts/me_irl_page.py
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, checks, esc, line_chart, pc, rng, table, upvoted
from honest_sub.late import BOT, late_rates
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/me_irl.json")
OUT = pathlib.Path("data/out/me_irl.html")
FIRST = "2015-01"  # r/me_irl had under 1,500 posts a month before 2015


# The moderators' announcements, quoted from the posts (scripts/deep_series.py CONFIG);
# `mark` puts the event's number on the charts.
QUOTES = {
    "2maulm": ("The purpose of this sub is to post “selfies of the soul”, images or videos or other links that you find represent you.", False),
    "80ib9u": ("If your post is about sensitive subjects, like upsetting news stories or suicide, it isn't appropriate for me irl.", True),
    "gwdqsz": ("A post on George Floyd's murder and police violence at the protests, with a custom flair for donors.", True),
    "mg42qd": ("All screenshots (twitter, reddit, etc.) will be removed!", False),
    "1ablalf": ("me_irl is like 60-90% bots by volume … now this sub is set to allow posts from approved users only.", True),
    "1glgigy": ("Gloating over the election is not allowed. … you can't say anything nice about Trump here, because he's an asshole.", True),
    "1i9epxz": ("No screenshots from twitter or x are allowed because Elon Musk won't stop talking about how he likes nazis and hates Jewish people.", False),
    "1kb8cqu": ("First off, this has always been a leftist subreddit. … Second off, everything is politics. Most of the memes on here about being miserable are about capitalism.", True),
    "1p5uz88": ("We are setting the minimum account age for posting and commenting to 90 days.", False),
    "1qouihe": ("There's been a lot of threads lately about the US citizens being murdered in the streets by masked feds. … Saying [it was the victim's fault] here means you will be banned forever.", True),
    "1scqcco": ("Transphobia is extremely fucking against the rules here.", False),
    "1wjy2an": ("Yes, we don't like Trump as much as the rest of you, but anti-Trump posts aren't ‘selfies of the soul’.", True),
}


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
    mpool = lambda a, b: (lambda ms: sum(m.get("fp_pol", 0) for m in ms) / max(1, sum(m.get("fp_n", 0) for m in ms)))(
        [m for m in months if a <= m["month"] <= b])
    ck = checks("me_irl")

    base_years = [str(y) for y in range(2016, 2026)]
    base = pool(base_years, "fp_pol", "fp_n")
    lo_y = min(base_years, key=lambda y: Y[y]["fp_share"])
    hi_y = max(base_years, key=lambda y: Y[y]["fp_share"])
    peak = mpool("2026-02", "2026-06")
    late = mpool("2026-07", "2026-09")
    jan = by["2026-01"]["fp_share"]
    y26 = Y["2026"]
    top1_base = sum(Y[y]["top1_pol"] for y in base_years) / len(base_years)
    ci_rate = lambda key, a, b: (lambda v: sum(v) / len(v))([by[k][key] for k in mk if a <= k <= b and by[k].get(key) is not None])
    ci26, ci26b = ci_rate("ci", "2026-02", "2026-06"), ci_rate("ci_base", "2026-02", "2026-06")
    cib, cibb = ci_rate("ci", "2016-01", "2025-12"), ci_rate("ci_base", "2016-01", "2025-12")
    ci26p = ci_rate("ci_pics", "2026-02", "2026-06")
    sided26 = y26["fp_L"] + y26["fp_R"]

    series1 = [{"name": "r/me_irl", "color": "--s1", "values": [by[k]["fp_share"] for k in mk]}]
    # r/memes as first published here: its screening census, January 2023 to August 2026
    memes = {m["month"]: m["fp_share"] for m in (d.get("control") or {}).get("months", [])
             if "2023-01" <= m["month"] <= "2026-08"}
    if memes:
        series1.append({"name": "r/memes", "color": "--s2", "values": [memes.get(k) for k in mk]})
    chart1 = line_chart("fp", mk, series1, ymax=0.4, ystep=0.1, events=marks)
    series2 = [{"name": "r/me_irl", "color": "--s1", "values": [by[k].get("ci") for k in mk]},
               {"name": "r/mildlyinteresting", "color": "--s2", "values": [by[k].get("ci_base") for k in mk]},
               {"name": "r/pics", "color": "--s3", "values": [by[k].get("ci_pics") for k in mk]}]
    top2 = max(v for s in series2 for v in s["values"] if v is not None)
    chart2 = line_chart("ci", mk, series2, ymax=(int(top2 * 50) + 1) / 50, ystep=0.02, events=marks)

    yrs = [y for y in sorted(Y) if FIRST[:4] <= y]
    cov = lambda y: Y[y]["fp_img"] / Y[y]["fp_posts"] if Y[y]["fp_posts"] else None
    t_front = table(["year", "front-page posts", "with an image", "labeled", "political", "random submissions political"],
                    [[y, f'{Y[y]["fp_posts"]:,}', pc(cov(y)), f'{Y[y]["fp_n"]:,}', pc(Y[y]["fp_share"], 1),
                      pc(Y[y]["sm_share"], 1) + f' <span class="mut">(n={Y[y]["sm_n"]})</span>'] for y in yrs], num=(1, 2, 3, 4, 5))
    t_sides = table(["year", "political front-page posts", "with a side", "left", "right", "no US side"],
                    [[y, f'{Y[y]["fp_pol"]:,}', f'{Y[y]["fp_sided"]:,}', str(Y[y]["fp_L"]), str(Y[y]["fp_R"]), str(Y[y]["fp_P"])]
                     for y in yrs], num=(1, 2, 3, 4, 5))
    t_votes = table(["year", "political share of the day's #1", "of the whole front page", "median score, political", "median score, other"],
                    [[y, pc(Y[y]["top1_pol"]), pc(Y[y]["fp_share"]),
                      f'{Y[y]["med_pol"]:,.0f}' if Y[y]["med_pol"] else "–", f'{Y[y]["med_oth"]:,.0f}' if Y[y]["med_oth"] else "–"]
                     for y in yrs], num=(1, 2, 3, 4))
    eras = [("2016–19", ["2016", "2017", "2018", "2019"]), ("2020–23", ["2020", "2021", "2022", "2023"]),
            ("2024–25", ["2024", "2025"]), ("2026", ["2026"])]
    t_tenure = table(["front-page posts", "by newcomers (first post under a year before)", "by regulars"],
                     [[name, pc(pool(ys, "new_pol", "new_n"), 1) + f' <span class="mut">of {sum(Y[y]["new_n"] for y in ys):,}</span>',
                       pc(pool(ys, "reg_pol", "reg_n"), 1) + f' <span class="mut">of {sum(Y[y]["reg_n"] for y in ys):,}</span>']
                      for name, ys in eras], num=(1, 2))
    t_crowd = table(["half-year", "r/me_irl posters", "r/aww posters", "Fisher p"],
                    [[b, pc(c["me"], 1), pc(c["aww"], 1), "–" if c["p"] is None else f'{c["p"]:.2g}']
                     for b, c in sorted(d["crowd"].items()) if b >= "2016H1"], num=(1, 2, 3))
    t_mod = table(["year", "posts", "removed by moderators or Reddit", "front page removed: political", "other"],
                  [[y, f'{Y[y]["posts"]:,}'] + (["–", "–", "–"] if y < "2019" else  # not recorded by the archive before late 2019
                   [pc(Y[y]["removed"] / Y[y]["posts"]), pc(Y[y]["rm_pol"], 1), pc(Y[y]["rm_oth"], 1)])
                   for y in yrs], num=(1, 2, 3, 4))
    ev_html = "".join(
        f'<li><div class="d">{n}. {esc(e["date"])} · u/{esc(e["author"])} · score {e["score"]:,}{upvoted(e)} · '
        f'{e["comments"]:,} comment{"" if e["comments"] == 1 else "s"}</div><b>{esc(e["title"])}</b><q>{esc(QUOTES[e["id"]][0])}</q></li>'
        for n, e in enumerate(ev, 1))
    nmark = {e["id"]: n for n, e in enumerate(ev, 1)}

    cr = d["crowd"]
    ex = lambda bs: [cr[b]["me"] - cr[b]["aww"] for b in bs if b in cr]
    c_mid = ex(["2024H1", "2024H2", "2025H1"])
    c_26 = ex(["2026H1", "2026H2"])
    ctrl = d.get("control") or {}
    pairs = ctrl.get("pairs") or {}
    npairs = sum(pairs.values())
    img_pol = sum(v for k, v in pairs.items() if k[0] != "O") / npairs if npairs else None
    tit_pol = sum(v for k, v in pairs.items() if k[1] != "O") / npairs if npairs else None
    agree = sum(v for k, v in pairs.items() if (k[0] == "O") == (k[1] == "O")) / npairs if npairs else None
    mm = lambda a, b: [memes[k] for k in mk if a <= k <= b and memes.get(k) is not None]
    memes_base, memes_spike, memes_after = mm("2023-01", "2025-12"), mm("2026-02", "2026-03"), mm("2026-04", "2026-08")
    fetch = d["fetch"]
    n_fetch = sum(fetch.values())

    method = []
    if "pilot" in ck:
        method.append(f'In a seeded pilot of {ck["pilot"][0]} front-page images across the sub’s life, batches of four agreed with the same model reasoning on each image alone on {pc(ck["pilot"][1], 1)} of political-vs-not calls; batches of 4 were the best of 1, 4, 8 and 16.')
    if "validate" in ck:
        n, a, fp_, fn_ = ck["validate"]
        method.append(f'Against that reasoning reference on {n} images stratified by era and label (rare labels oversampled), production agreed on {pc(a, 1)} of political-vs-not calls; it called {fp_} political that the reference did not, and missed {fn_}.'
                      + (f' Weighted as the front page is, on the pilot’s random sample, the two give the same share: {pc(ck["pilot_share"][0], 1)} against {pc(ck["pilot_share"][1], 1)}.' if "pilot_share" in ck else ''))
    if "repeat" in ck:
        method.append(f'Re-running {ck["repeat"][0]} production images in their original batches returned '
                      + ("the same label for every one." if ck["repeat"][1] == 1 else f'the same label for {pc(ck["repeat"][1], 1)}.'))
    if "audit_pol" in ck:
        a, b = ck["audit_pol"]; o, om = ck["audit_o"]
        method.append(f'By eye: of {a} images the model called political, {b} were; of {o} random 2026 front-page images it called not political, {om} were political.')
    if "audit_r" in ck:
        r, rr, rl = ck["audit_r"]
        st = ck.get("audit_stance")
        method.append(f'The first pass’s side was wrong in a consistent way: of {r} images it labeled right-leaning, {rr} took the right’s side and {rl} the left’s, most by mocking the right. It names the side pictured. '
                      'Memes show the other side in order to mock it, so the side shown here comes from a second pass that asks only which side the image takes, image by image'
                      + (f'; on the {st[0]} political images audited by eye it matched the audit on {st[1]} (the first pass on {st[2]}).' if st else '.'))

    gone = late_rates("me_irl")
    content = f"""<title>r/me_irl, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/me_irl, in depth</h1>
<p class="lede">Nearly every r/me_irl post is titled “me_irl”, so this page reads the pictures instead. For a decade its front page was self-deprecating memes, {rng(Y[lo_y]["fp_share"], Y[hi_y]["fp_share"])} political in any year. In 2026 that changed: from February to June {pc(peak)} of it was political, and the posts that took a US side took the left’s {y26["fp_L"] / max(1, sided26) * 10:.0f} times in 10, after the moderators announced that politics were welcome.</p>
<div class="fig">
<div><b>{pc(base, 1)}</b><span>of the front page political, 2016–2025</span></div>
<div><b>{pc(peak)}</b><span>February–June 2026</span></div>
<div><b>{pc(y26["top1_pol"])}</b><span>of 2026’s daily #1 posts political ({pc(top1_base)} before)</span></div>
<div><b>{y26["fp_L"]}:{y26["fp_R"]}</b><span>left to right among 2026’s sided front-page posts</span></div>
</div>
</div>
<div class="wide">
<h2>What reached the front page</h2>
<figure>{chart1}
<figcaption>Share of each month’s front page, the ten highest-scoring posts of every UTC day, whose image is about politics, labeled by a vision model. r/memes, labeled the same way, January 2023 to August 2026. Numbered lines mark the moderators’ announcements quoted below.</figcaption></figure>
<details><summary>Table: front page by year</summary>{t_front}</details>
</div>
<div class="wrap">
<p>The 2026 rise began in January ({pc(jan)}), the month a moderator re-pinned “Politics are still not against the rules” (no. {nmark["1qouihe"]}). It held at 21–28% through June, then eased to {pc(late)} in July–September. The same news reached r/memes, read by the same model, but briefly: from {rng(min(memes_base), max(memes_base))} a month in 2023–25 it rose to {rng(min(memes_spike), max(memes_spike))} in February and March 2026, then went back to {rng(min(memes_after), max(memes_after))}. r/me_irl went twice as high and stayed there through June.</p>

<h2>What the moderators said</h2>
<p>The sub’s rules have described it since 2014 as a place for “selfies of the soul”, and in 2018 and again in 2021 the moderators asked for upsetting news to stay off it. The announcements since 2024 set a different line: no praise for Trump, “this has always been a leftist subreddit”, and, re-pinned at the start of 2026, politics welcome. Post flairs with political slogans (“antifa® approved”, “Be Gay Do Crime”, “I don’t dream of labor”) appear from 30 April 2025, the day of that announcement, and multiply from October; the user flairs the moderator pointed to (“☭”, “staunch marxist”) go back to at least 2016. In September 2026 a second moderator posted the opposite, that anti-Trump posts are not selfies of the soul; it is the only announcement here that most voters downvoted.</p>
<ol class="events">{ev_html}</ol>

<h2>What the comments talk about</h2>
</div>
<div class="wide"><figure>{chart2}
<figcaption>Share of all comments naming US politics (a fixed list of 21 names and terms: trump, biden, republican, maga, congress, election…), counted by the archive over every comment, against r/mildlyinteresting and r/pics.</figcaption></figure></div>
<div class="wrap">
<p>Independent of the images and of the model: for ten years r/me_irl’s commenters named US politics less often than r/mildlyinteresting’s ({pc(cib, 2)} of comments against {pc(cibb, 2)}, 2016–2025). From February to June 2026 it was {pc(ci26, 1)}, {ci26 / ci26b:.0f} times the baseline and {pc(ci26 / ci26p)} of r/pics’ rate in the same months. That talk is concentrated: in February 2026 the 4,334 matching comments sat in 208 threads, half of them in ten.</p>

<h2>Which side</h2>
<p>Of the {y26["fp_pol"]:,} political front-page posts in 2026, {sided26:,} take a US side, {y26["fp_L"]} the left’s and {y26["fp_R"]} the right’s. In the samples viewed for the audit, the left-leaning ones are about Trump, ICE, the Epstein files, the Iran war, billionaires and healthcare; those without a US side are mostly about war and foreign leaders. The sided posts leaned left in every earlier year too ({sum(Y[y]["fp_L"] for y in base_years)}:{sum(Y[y]["fp_R"] for y in base_years)} over 2016–25), at about {sum(Y[y]["fp_pol"] for y in base_years) / 10:.0f} political front-page posts a year against {y26["fp_pol"]} in 2026 so far. The side is the coarsest layer here: on {ck['audit_stance'][0]} political images checked by eye it matched on {ck['audit_stance'][1]}, most misses on the line between no side and the left’s, and it calls an image right-leaning about once in fifteen when none is.</p>
<details><summary>Table: sides by year</summary>{t_sides}</details>

<h2>Who posted it, and who voted it up</h2>
<p><b>Voters lifted it.</b> In 2026 a political post was the day’s #1 on {pc(y26["top1_pol"])} of days, against {pc(top1_base)} in a typical year before, and its median score was {y26["med_pol"] / y26["med_oth"]:.1f} times other front-page posts’. Among random submissions 2026 ran {pc(y26["sm_share"])} political, so the front page carried about {y26["fp_share"] / y26["sm_share"]:.1f} times the share posted.</p>
<details><summary>Table: votes by year</summary>{t_votes}</details>
<p><b>Newer posters more than regulars, both up.</b></p>
{t_tenure}
<p><b>Not a new crowd.</b> Unlike r/pics, whose 2024 change came with posters active in political subs, r/me_irl’s posters were about as active in political subs as r/aww’s through 2023, a few points more in 2024 and early 2025 (+{100 * sum(c_mid) / len(c_mid):.1f} points), and {"+" if sum(c_26) >= 0 else ""}{100 * sum(c_26) / len(c_26):.1f} in 2026, not significant. The people posting did not change; what they posted and what was let through did.</p>
<details><summary>Table: crowd co-activity, 400 posters per half-year</summary>{t_crowd}</details>

<h2>What gets removed</h2>
<p>The archive records removals from late 2019. Since January 2024 the sub has restricted who may post (approved users, then accounts at least 90 days old) against bots. Front-page removals are recorded in number only for 2020–24; in 2021–24 political front-page posts were removed more often than others (significantly in 2021 and 2024); from 2025 almost none are recorded for either. That is the archive, which stopped recording removals that come late: {BOT} saw at least {pc(gone["all"]["all_"])} of this sub’s front page go between December 2023 and February 2026.</p>
<details><summary>Table: removal by year</summary>{t_mod}</details>

<h2>How this was measured</h2>
<p>Every r/me_irl post since October 2012 ({sum(Y[y]["posts"] for y in Y):,}) from the Arctic Shift archive; each UTC day’s ten highest-scoring posts by final score, removed posts included, plus 100 random posts a month. The archive keeps no images, only links: each image was fetched from its link or Reddit’s preview (videos as a still frame); {pc(fetch.get("ok", 0) / n_fetch)} of {n_fetch:,} selected posts still have one, {rng(min(cov(y) for y in yrs), max(cov(y) for y in yrs))} of the front page in any year. Deleted images are gone, so every share is of the labeled images.</p>
<p>Labels come from gemma-4-26b-a4b on a home server, four images a request, O (not political), P (political, no US side), L or R, the rubric of the site’s title labels plus one rule for pictures: a politician’s face used as a template for a joke about something else is not political. {" ".join(method)}</p>
{f'<p>On r/memes, where titles carry content, the image labels and the screening’s title labels on the same {npairs:,} front-page posts agree on political-vs-not for {pc(agree, 1)}; images call {pc(img_pol, 1)} political, titles {pc(tit_pol, 1)}.</p>' if npairs else ''}
<p>Limits: a still image of a video, a meme about someone the model does not know, and a joke whose politics sit in the comments are all read as not political, so shares are floors. The side layer is coarser than the political share. The comment count is keyword matching, comparable only against the other subs.</p>

<h2>Honest name</h2>
<p class="verdict">r/me_irl: self-deprecating memes, plus, since January 2026 and at its moderators’ invitation, about one front-page post in five on politics, ten to one from the left.</p>
<p class="mut">Data: Arctic Shift. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    site = publish(content, "me_irl")
    print(f"wrote {OUT} and {site} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
