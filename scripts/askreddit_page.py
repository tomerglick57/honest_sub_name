"""Build the r/AskReddit deep-dive page from data/out/deep/AskReddit.json
(scripts/askreddit_series.py) and the questions read by eye
(data/out/deep/AskReddit_read.json): data/out/askreddit.html bare,
docs/askreddit.html on the site. Charts and tables: honest_sub/deep_page.py; the
weekly bars are drawn here.

Usage: python3 scripts/askreddit_page.py
"""
import datetime as dt, json, pathlib, statistics, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, table
from honest_sub.late import BOT
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/AskReddit.json")
READ = pathlib.Path("data/out/deep/AskReddit_read.json")
LATE = pathlib.Path("data/out/late_removals.json")
RULES = pathlib.Path("data/out/sidebar_rules.json")
MISSING = pathlib.Path("data/out/deep/AskReddit_missing.jsonl")
OUT = pathlib.Path("data/out/askreddit.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
day = lambda d: f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}"
mth = lambda m: f"{MONTHS[int(m[5:7]) - 1]} {m[:4]}"
# the news behind the taller weeks: the day, what happened, and the front-page question quoted for it (found by its first words)
EVENTS = [("2024-07-13", "Trump is shot at in Pennsylvania", "What do you think realistically would have happened if Trump got killed"),
          ("2024-11-05", "Election day", "Americans of Reddit, since today is Election Day"),
          ("2025-01-20", "Trump’s inauguration", "How do you feel about Elon Musk's salutes"),
          ("2025-07-22", "The House goes home early over the Epstein files", "How do you feel about Congress shutting down early"),
          ("2025-09-10", "Charlie Kirk is killed", "Why do you think President Trump ordered all US Flags"),
          ("2026-01-24", "Federal agents shoot a man dead in Minneapolis, 17 days after an ICE agent killed a woman there", "ICE just pinned a man to the ground")]


def week_bars(weeks, events, h=250):
    """One bar a week: political questions among its 70"""
    ks = list(weeks)
    W, L, R, T, B = 720, 40, 8, 26, 26
    first = dt.date.fromisoformat(ks[0])
    n = (dt.date.fromisoformat(ks[-1]) - first).days // 7 + 1
    dx = (W - L - R) / n
    x = lambda d: L + (dt.date.fromisoformat(d) - first).days / 7 * dx
    y = lambda v: T + (h - T - B) * (1 - v / .6)
    p = [f'<line class="gl" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text class="tk" x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{100 * v:.0f}%</text>' for v in (.2, .4, .6)]
    for k in ks:
        a, b = weeks[k]
        top = min(y(a / b), y(0) - 1)
        p.append(f'<rect x="{x(k) + .75:.1f}" y="{top:.1f}" width="{dx - 1.5:.1f}" height="{y(0) - top:.1f}" rx="1" style="fill:var({"--s1" if k >= "2025-01-20" else "--chartmut"})">'
                 f'<title>week of {day(k)}: {a} of {b} political</title></rect>')
    p.append(f'<line class="ax" x1="{L}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    for yr in ("2024", "2025", "2026"):
        p.append(f'<text class="tk" x="{x(yr + "-01-01"):.1f}" y="{h - 8}" text-anchor="middle">{yr}</text>')
    for d, i in events:
        p.append(f'<line class="ev" x1="{x(d):.1f}" x2="{x(d):.1f}" y1="{T - 4}" y2="{y(0):.1f}"/><text class="evn" x="{x(d):.1f}" y="{T - 8}" text-anchor="middle">{i}</text>')
    return f'<div class="chart"><svg viewBox="0 0 {W} {h}" role="img" aria-label="Political share of the front page by week">{"".join(p)}</svg></div>'


def main():
    d = json.loads(SRC.read_text())
    S = d["start"]
    W, M = d["weeks"], d["months"]
    c = lambda k, w, f: d["counts"][f"{k}|{w}"].get(f, 0)
    z = lambda k, w: d["zero"][f"{k}|{w}"]["zero"] / d["zero"][f"{k}|{w}"]["n"]
    seen = lambda k, w: c(k, w, "seen") / c(k, w, "sent")
    p10 = lambda k, w: c(k, w, "p10") / c(k, w, "seen")
    q = lambda t: f"“{esc(t.strip().replace('“', '‘').replace('”', '’'))}”"
    top = lambda start: next(p for p in d["political"] if p["title"].startswith(start))
    pol = lambda a, b: sum(p["day"] >= a and p["day"] < b for p in d["political"])
    days = {k: (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days for k, (a, b) in d["periods"].items()}
    per = lambda k, f: c(k, "w", f) / days[k]
    word = lambda r: "about twice" if 1.75 <= r < 2.25 else f"{r:.1f} times"
    fp = {k: c(k, "w", "fp") + c(k, "o", "fp") for k in d["periods"]}
    n_b, n_a = pol("2000", S), pol(S, "2100")
    b_n, a_n = fp["before"], fp["first"] + fp["last"]
    wb, wa = {k: v[0] for k, v in W.items() if k < S}, {k: v[0] for k, v in W.items() if k >= S}
    inaug = [wa[k] for k in list(wa)[:5]]
    peak = max(wa, key=wa.get)
    assert all(v[1] == 70 for v in W.values()) and min(inaug) > max(wb.values())
    marks = [(e[0], i) for i, e in enumerate(EVENTS, 1)]
    ch_week = week_bars(W, marks)
    ev = "".join(f'<li><span class="d">{i} · {day(a)}</span><br>{esc(what)}<q>{q(top(start)["title"])} <span class="mut">{top(start)["score"]:,} points</span></q></li>'
                 for i, (a, what, start) in enumerate(EVENTS, 1))

    mk = list(M)
    mp = lambda m, w: d["counts"][f"{m}|{w}"].get("p10", 0) / d["counts"][f"{m}|{w}"]["seen"]
    ch_up = line_chart("up", mk, [{"name": "political word", "color": "--s1", "values": [mp(m, "w") for m in mk]},
                                  {"name": "other questions", "color": "--s2", "values": [mp(m, "o") for m in mk]}],
                       .18, .06, events=[(S, 1)], digits=1, right=165)
    P = [("before", "December 2023–19 January 2025"), ("first", "20 January–June 2025"), ("last", "July 2025–February 2026")]
    t_rungs = table(["", *[n for _, n in P]],
                    [["Political word: sent in", *[f"{c(k, 'w', 'sent'):,}" for k, _ in P]],
                     ["… drew 10 comments or more", *[pc(seen(k, "w")) for k, _ in P]],
                     ["… of those, reached 10 points", *[pc(p10(k, "w"), 1) for k, _ in P]],
                     ["… of those, ended at zero points", *[pc(z(k, "w")) for k, _ in P]],
                     ["… made the front page", *[f"{c(k, 'w', 'fp'):,}" for k, _ in P]],
                     ["Other questions: sent in", *[f"{c(k, 'o', 'sent'):,}" for k, _ in P]],
                     ["… drew 10 comments or more", *[pc(seen(k, "o")) for k, _ in P]],
                     ["… of those, reached 10 points", *[pc(p10(k, "o"), 1) for k, _ in P]],
                     ["… of those, ended at zero points", *[pc(z(k, "o")) for k, _ in P]],
                     ["… made the front page", *[f"{c(k, 'o', 'fp'):,}" for k, _ in P]]], num=(1, 2, 3))
    climb = lambda k, w: c(k, w, "fp") / c(k, w, "p100")

    names = ["Trump", "Elon Musk", "immigration and ICE", "the parties", "Biden and Harris", "Israel and Gaza", "other politics"]
    tp = lambda n, k, f: d["topics"][f"{n}|{k}"].get(f, 0)
    t_topics = table(["what the title names"] + [x for _, n in P for x in (n + ": sent in", "front page")],
                     [[esc(n[0].upper() + n[1:]), *[f"{tp(n, k, f):,}" for k, _ in P for f in ("sent", "fp")]] for n in names], num=range(1, 7))
    after = lambda n, f: tp(n, "first", f) + tp(n, "last", f)

    rows = [(s, x["before"], x["after"]) for s, x in d["peers"].items()
            if all(x[k].get("w", 0) >= 100 for k in ("before", "after")) and x["before"].get("fp_w", 0) + x["after"].get("fp_w", 0) >= 30 and x["before"]["odds"]]
    rows.sort(key=lambda r: -r[2]["odds"] / r[1]["odds"])
    times = lambda r: r[2]["odds"] / r[1]["odds"]
    assert rows[0][0] == "AskReddit" and rows[1][0] == "stocks"
    t_peers = table(["sub", "odds before", "odds after", "change"], [[f"r/{s}", f'{a["odds"]:.2f}', f'{b["odds"]:.2f}', f'×{b["odds"] / a["odds"]:.1f}'] for s, a, b in rows], num=(1, 2, 3))
    mid = sorted(times(r) for r in rows)[len(rows) // 2]

    A = d["askers"]
    R = Counter((r["period"], r["read"]) for r in json.loads(READ.read_text()))
    rb, ra = [sum(v for (p, _), v in R.items() if p == k) for k in ("before", "after")]
    trump_b, trump_a = [R[(k, "against")] + R[(k, "about")] for k in ("before", "after")]
    share_t = [n_b / b_n * trump_b / rb, n_a / a_n * trump_a / ra]
    share_o = [n_b / b_n * (1 - trump_b / rb), n_a / a_n * (1 - trump_a / ra)]
    assert ("after", "for") not in R and share_t[0] < .01 and .15 < share_t[1] < .2

    # taken down after they had risen: the r/undelete bot (scripts/late_removals.py), and the archived copies of the page
    L, day_of = json.loads(LATE.read_text()), {p["id"]: p["day"] for p in d["political"]}
    run = Counter()
    for m, v in L["subs"]["AskReddit"].items():
        if m < "2024-07" or m > "2025-01":  # the bot's first run, and the months after the inauguration
            run.update({(m > "2025", k): v.get(k, 0) for k in ("on", "on_pol", "gone", "gone_pol")})
    g_pol = lambda w: run[w, "gone_pol"] / run[w, "on_pol"]
    g_oth = lambda w: (run[w, "gone"] - run[w, "gone_pol"]) / (run[w, "on"] - run[w, "on_pol"])
    assert g_pol(False) > 2 * g_oth(False) and g_pol(True) > 2 * g_oth(True)
    lost = [g for g in L["gone"]["AskReddit"] if g["pol"] and day_of[g["id"]] >= "2025-02"]
    assert len(lost) == run[True, "gone_pol"]
    mid_of = lambda k: statistics.median(g[k] for g in lost)
    K = d["kept"]
    off = lambda k: 1 - K[k]["on"] / K[k]["n"]
    six = top(EVENTS[5][2])
    assert not any(g["id"] == six["id"] for g in L["gone"]["AskReddit"])
    looked = [json.loads(x) for x in MISSING.read_text().splitlines()]
    seen_as = lambda g: (sum(x["removed"] for x in looked if x["group"] == g), sum(x["group"] == g for x in looked))
    (m_r, m_n), (o_r, o_n), (c_r, c_n) = map(seen_as, ("political missing, unlisted", "other missing, unlisted", "political on the page"))
    o_adult = sum(x["nsfw"] and not x["removed"] for x in looked if x["group"] == "other missing, unlisted")
    # the version of the sidebar's rules that was up at the inauguration
    rule = next(v for v in json.loads(RULES.read_text())["AskReddit"] if v["first"] <= "20250120" <= v["last"])
    iso = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:]}"
    assert not any("politic" in x.lower() for x in rule["lines"])
    pg = d["pages"]
    pshare = lambda a, b: sum(v["pol"] for m, v in pg.items() if a <= m <= b) / sum(v["labeled"] for m, v in pg.items() if a <= m <= b)
    fshare = lambda a, b: sum(v["pol"] for m, v in M.items() if a <= m <= b) / sum(v["fp"] for m, v in M.items() if a <= m <= b)
    pk = list(pg)
    ch_page = line_chart("page", pk, [{"name": "the page, once a day", "color": "--s1", "values": [v["pol"] / v["labeled"] if v["labeled"] > 200 else None for v in pg.values()]},
                                      {"name": "ten highest-scoring a day", "color": "--s2", "values": [M[m]["pol"] / M[m]["fp"] if m in M else None for m in pk]}],
                         .4, .1, events=[(S, 1)], digits=0, right=195)

    content = f"""<title>r/AskReddit, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/AskReddit, in depth</h1>
<p class="lede">People asked r/AskReddit about politics all through the 2024 campaign, {c("before", "w", "sent") // 1000},000 times in fourteen months, and almost nothing came of it. Then, in the week Trump took office, those questions began to reach the front page. The rules hadn’t changed, and the moderators went on taking such questions down. What changed is what the questions got when they arrived: votes.</p>
<div class="fig">
<div><b>{pc(n_b / b_n)} → {pc(n_a / a_n)}</b><span>of the front page political, before and since the inauguration on 20 January 2025</span></div>
<div><b>{max(wb.values())} of 70</b><span>political questions in the most political week before it; {" , ".join(map(str, inaug)).replace(" ,", ",")} in the five weeks after</span></div>
<div><b>×{times(rows[0]):.0f}</b><span>the odds of a political question against any other, the biggest jump of {len(rows)} subs; the typical one: ×{mid:.2f}</span></div>
</div>
</div>
<div class="wide">
<h2>It happened in a week</h2>
<figure>{ch_week}
<figcaption>Political share of each week’s front page: the ten highest-scoring questions of every UTC day, 70 a week. Blue from the week of the inauguration.</figcaption></figure>
</div>
<div class="wrap">
<ol class="events">{ev}</ol>
<p>The campaign had every kind of news: an attempt on Trump’s life, Biden’s withdrawal, a debate, an election. It never put more than {max(wb.values())} political questions into a week of 70, and {sum(v <= 2 for v in wb.values())} of those {len(wb)} weeks had two or fewer. The highest-scoring question about the shooting is number 1 in the list, and there were {W["2024-07-08"][0]} political questions in all that week and {W["2024-07-15"][0]} in the next.</p>
<p>It isn’t steady since then. It follows the news: {W["2025-05-12"][0]} questions in the week of 12 May 2025, {W["2025-12-01"][0]} in the first week of December, and {wa[peak]} of 70 in the week of {day(peak)}, when federal agents shot Alex Pretti dead in Minneapolis.</p>

<h2>The questions were there before</h2>
<p>We counted every question with a political word in its title, removed ones included. Between December 2023 and 19 January 2025 there were {c("before", "w", "sent"):,}, and {c("before", "w", "fp")} made the front page. In the five months that followed there were {c("first", "w", "sent"):,}, and {c("first", "w", "fp")} did. That is {word(per("first", "sent") / per("before", "sent"))} as many a day sent in, and {per("first", "fp") / per("before", "fp"):.0f} times as many on the front page.</p>
</div>
<div class="wide">
<figure>{ch_up}
<figcaption>Of the questions that drew at least 10 comments, the share that reached 10 points, by month. 1: the inauguration.</figcaption></figure>
</div>
<div class="wrap">
<p><b>The first step is where they used to fall.</b> Of the political questions that drew ten comments or more, {pc(p10("before", "w"), 1)} reached 10 points before the inauguration, {pc(p10("first", "w"), 1)} in the five months after it, and {pc(p10("last", "w"), 1)} from July 2025 on. For other questions it was {pc(p10("before", "o"))}, {pc(p10("first", "o"))} and {pc(p10("last", "o"))}. Past that step the change is smaller. A political question that got to 100 points made the front page {pc(climb("before", "w"))} of the time before, {pc(climb("first", "w"))} in the five months after and {pc(climb("last", "w"))} since. For others it was {pc(climb("before", "o"))}, {pc(climb("first", "o"))} and {pc(climb("last", "o"))}.</p>
<p><b>Most of those are still voted down to nothing.</b> Of the political questions with ten comments or more, {pc(z("before", "w"))} ended at zero points before. Since July 2025 it’s {pc(z("last", "w"))}, against {pc(z("last", "o"))} of other questions. So r/AskReddit didn’t come to like political questions in general. Most of those it talks about still end at the bottom, and a few go to the very top.</p>
<details><summary>Table: how far questions got, in three periods</summary>{t_rungs}<p class="mut">Zeros are counted from April 2024, when the archive began to record them.</p></details>

<h2>What they ask about</h2>
<p><b>Trump, and the people around him.</b> We read {rb} of the political front-page questions from before and {ra} from after, picked at random. Before, {trump_b} of {rb} were about Trump, his circle or what his government did. After, {trump_a} of {ra} were, and {R[("after", "against")]} of those took a side against him or his camp in the way they asked. We found none that took theirs. Put back to the whole front page, such questions went from under 1% to about {pc(share_t[1])}, and all other politics from {pc(share_o[0], 1)} to {pc(share_o[1], 1)}.</p>
<p>A typical one, from {day(top("Trump said today")["day"])}, with {top("Trump said today")["score"]:,} points: {q(top("Trump said today")["title"])} The highest-scoring of all, on {day(d["political"][0]["day"])}, had {d["political"][0]["score"]:,}: {q(d["political"][0]["title"])}</p>
<p><b>Not every subject was let in.</b> Questions about Israel and Gaza had {tp("Israel and Gaza", "before", "fp")} on the front page out of {tp("Israel and Gaza", "before", "sent"):,} sent in before, and {after("Israel and Gaza", "fp")} out of {after("Israel and Gaza", "sent"):,} since. Questions about immigration and ICE went from {tp("immigration and ICE", "before", "fp") or "none"} of {tp("immigration and ICE", "before", "sent"):,} to {after("immigration and ICE", "fp")} of {after("immigration and ICE", "sent"):,}.</p>
<details><summary>Table: questions by what they name</summary>{t_topics}<p class="mut">By words in the title, no model. A title counts once, under the first name on the list Trump, immigration and ICE, Israel and Gaza, Elon Musk, Biden and Harris, the parties.</p></details>

<h2>Was it all of Reddit?</h2>
<p>No. We compared the twenty weeks before the inauguration with the twenty-three after it on {len(rows)} subs with enough political posts. On r/AskReddit a political question had {rows[0][1]["odds"]:.1f} times the chance of any other to make the front page before, and {rows[0][2]["odds"]:.1f} times after. r/stocks came next ({rows[1][1]["odds"]:.1f} to {rows[1][2]["odds"]:.1f}). On the typical sub the odds went up by {pc(mid - 1)}, and on {sum(times(r) < 1 for r in rows)} of the {len(rows)} they fell. A change in how Reddit ranks posts everywhere would have shown everywhere.</p>
<p>How many of the votes were upvotes isn’t in our data for r/AskReddit. On r/pics, r/PublicFreakout and r/stocks the share of upvotes on political posts jumped in the same weeks: see <a href="overview.html">the overview</a>.</p>
<details><summary>Table: the odds of a political title on {len(rows)} subs</summary>{t_peers}<p class="mut">Odds: the chance of a title with a political word to make its day’s ten highest-scoring posts, divided by the chance of any other title. Before: 2 September 2024–19 January 2025. After: 20 January–29 June 2025.</p></details>

<h2>Who asks them</h2>
<p>Many people. The {A["after_pol"]["questions"]} political front-page questions since the inauguration came from {A["after_pol"]["accounts"]} accounts, and none had more than {A["after_pol"]["most"]}. Of those accounts, {pc(A["after_pol"]["politicos"] / A["after_pol"]["accounts"])} also posted, in the same half-year, in one of nine subs where politics is common, against {pc(A["after_oth"]["politicos"] / A["after_oth"]["accounts"])} of the people behind the other front-page questions. That was so before too ({A["before_pol"]["politicos"]} of {A["before_pol"]["accounts"]}).</p>

<h2>Did the moderators let them through?</h2>
<p><b>No. They went on taking them down.</b> A question removed as it’s posted can’t gather comments, and no more of the political ones got past that point than before: {pc(seen("before", "w"))} drew ten comments or more before the inauguration, {pc(seen("first", "w"))} in the five months after it and {pc(seen("last", "w"))} since July 2025.</p>
<p>The rules beside the page didn’t change either. They are the same, word for word, in all {rule["copies"]} copies the Internet Archive saved from {day(iso(rule["first"]))} to {day(iso(rule["last"]))}, and none is about politics.</p>
<p>Removals that come hours later leave no mark in our archive. But {BOT} shows many of them. From December 2023 to June 2024 it saw {pc(g_pol(False))} of the political front-page questions go, against {pc(g_oth(False))} of the others. Since February 2025 it saw {pc(g_pol(True))} go, against {pc(g_oth(True))}. Half of those had been up for {mid_of("hours"):.0f} hours or more, and half had {round(mid_of("at"), -2):,.0f} points or more.</p>
<p>The bot misses some. Question 6 in the list above isn’t on its lists, yet <a href="https://web.archive.org/web/20260126011938/https://www.reddit.com/r/AskReddit/comments/1qlt5nn/removed_by_moderator/">a copy saved two days later</a> says “Removed by moderator”, at 36,652 points.@@SAMPLE@@</p>
<p><b>So visitors saw less politics than the front-page figure says.</b> Our front page counts the day’s ten highest-scoring questions, removed or not. The Internet Archive saved the sub’s own page about once a day. Since the inauguration, {pc(off("after_pol"))} of the political questions that had the points to be on it weren’t there, against {pc(off("after_oth"))} of the others. From February 2025 to February 2026, {pc(pshare("2025-02", "2026-02"))} of the 25 questions on that page were political; of the ten highest-scoring it was {pc(fshare("2025-02", "2026-02"))}.</p>
<p>That leaves the voters, or who gets shown the questions. We can’t tell those two apart.</p>

<h2>Since February 2026</h2>
<p>Our archive ends there, but the copies of the page go on to the end of August. <b>Politics has eased and hasn’t gone.</b> From March to August it was {pc(pshare("2024-03", "2024-08"))} of the page in 2024, {pc(pshare("2025-03", "2025-08"))} in 2025 and {pc(pshare("2026-03", "2026-08"))} in 2026.</p>
</div>
<div class="wide">
<figure>{ch_page}
<figcaption>Political share by month: of the 25 questions on r/AskReddit’s page, as saved about once a day, and of each day’s ten highest-scoring questions, removed ones included. October 2024 has only {pg["2024-10"]["pages"]} saved copies. 1: the inauguration.</figcaption></figure>
</div>
<div class="wrap">
<h2>How this was measured</h2>
<p>Every question sent to r/AskReddit from December 2023 to February 2026, {sum(c(k, w, "sent") for k in d["periods"] for w in "wo") / 1e6:.1f} million, from a public copy of the Arctic Shift archive. The copy has each question’s final score and number of comments, removed or not. The {b_n + a_n:,} front-page questions were labeled from the title by gemma-4-31b, as in the site’s screening. The other counts use a fixed list of political words and no model. The list finds {d["words_missed"][0]} of the {d["words_missed"][1]:,} political questions on the front page; the rest, like “Americans how are you feeling right now?”, are political without naming anyone.</p>
<p>The questions on the {d["pages_read"]:,} saved copies of the page were labeled by the smaller gemma-4-26b-a4b. A question counts as having had the points for the page if, {d["kept_age"][0]} to {d["kept_age"][1]} hours after it was asked, even a slow climber with its final score would have ranked above the page’s third-last place in Reddit’s own order. Titles about sex are left out there, because the saved copies hide them.</p>
<p>Limits: we see what was voted up, not who voted or what Reddit showed them. The share of upvotes, which could tell more, isn’t in this data. The bot only lists questions that had reached Reddit’s top thousand, and it listed fewer of all kinds after a pause in the second half of 2024, so its two periods can’t be compared with each other, only political questions with others inside each. It doesn’t say who took a question down; where the archive’s marks still did, in December 2023, that was the moderators in about five of six cases, on all subs together. “Before” is fourteen months, not the sub’s history. Our labeler reads titles only, and the sides we give come from reading a sample by eye, not from the labeler.</p>

<h2>Honest name</h2>
<p class="verdict">r/AskReddit: open questions for everyone, and since January 2025 about one in five on American politics; when the news is bad, half.</p>
<p class="mut">Data: Arctic Shift and the Internet Archive. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    n = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
    num = lambda v: n.get(v, "none" if not v else str(v))
    content = content.replace("@@SAMPLE@@", "" if min(m_n, c_n) < 8 else f" We looked up {num(m_n)} such missing political questions, picked at random from those the Internet Archive copied again later: moderators had removed {num(m_r)}. Of {num(c_n)} that weren’t missing, they had removed {num(c_r)}."
                              + ("" if o_n < 8 else f" Missing questions on other subjects are a different matter: of {num(o_n)}, moderators had removed {num(o_r)}, and {num(o_adult)} were marked as adult, which keeps a question off the saved copies though nobody took it down."))
    OUT.write_text(content)
    out = publish(content, "askreddit")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
