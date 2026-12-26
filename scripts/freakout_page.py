"""Build the r/PublicFreakout deep-dive page from data/out/deep/PublicFreakout.json (scripts/freakout_series.py), the posts read by
eye (data/out/deep/PublicFreakout_read.json), data/out/votes.json and data/out/late_removals.json: data/out/publicfreakout.html
bare, docs/publicfreakout.html on the site. Charts and tables: honest_sub/deep_page.py.

Usage: python3 scripts/freakout_page.py
"""
import json, pathlib, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, table
from honest_sub.late import BOT, late_odds
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/PublicFreakout.json")
READ = pathlib.Path("data/out/deep/PublicFreakout_read.json")
VOTES = pathlib.Path("data/out/votes.json")
OUT = pathlib.Path("data/out/publicfreakout.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
day = lambda d: f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}"
half = lambda m: f"{'January–June' if m[5:] <= '06' else 'July–December'} {m[:4]}"
EVENTS = [("2023-10-07", "Hamas attacks Israel, and the war in Gaza begins", "Palestinian Paramedic in Gaza"),
          ("2024-11-05", "The election; this one is from two days before", "Trump says there’s no empty seats"),
          ("2025-01-20", "Trump’s inauguration", "Elon (½POTUS) does Nazi salute"),
          ("2025-06-06", "Immigration raids in Los Angeles, and days of protest", "LAPD shot an Australian news reporter"),
          ("2026-01-07", "An ICE agent shoots Renee Good dead in Minneapolis", "“RISE UP, TAKE A STAND”")]
KINDS = [("F", "people’s own freakouts: fights, rows, road rage, accidents and the rest"), ("O", "a politician, an official or a pundit talking"),
         ("I", "ICE and other immigration agents at work"), ("R", "protests, and people arguing over politics"), ("C", "police"),
         ("W", "war and unrest abroad"), ("U", "political, but the title doesn’t say how")]


def main():
    d = json.loads(SRC.read_text())
    M, T, Q, S = d["months"], d["topics"], d["people"], "2025-01-20"
    mk = list(M)
    add = lambda a, b, f: sum(v.get(f, 0) for m, v in M.items() if a <= m <= b)
    share = lambda a, b: add(a, b, "pol") / add(a, b, "fp")
    q = lambda t: f"“{esc(t.strip().replace('“', '‘').replace('”', '’'))}”"
    first = lambda s: next(p for p in d["political"] if p["title"].startswith(s))
    quoted = [first(s) for *_, s in EVENTS]
    ev = "".join(f'<li><span class="d">{i} · {day(a)}</span><br>{esc(what)}<q>{q(p["title"])} <span class="mut">{p["score"]:,} points</span></q></li>'
                 for i, ((a, what, _), p) in enumerate(zip(EVENTS, quoted), 1))
    marks = [(e[0], i) for i, e in enumerate(EVENTS, 1)]
    ch_all = line_chart("all", mk, [{"name": "political", "color": "--s1", "values": [M[m]["pol"] / M[m]["fp"] for m in mk]}], .8, .2, events=marks, digits=0, right=110)
    names = {"Trump, Congress": ("Trump and his government", "Congress, parties and elections"), "ICE, immigration": ("ICE and immigration",), "Israel, Gaza": ("Israel and Gaza",)}
    ch_top = line_chart("topics", mk, [{"name": n, "color": f"--s{i}", "values": [sum(T.get(m, {}).get(x, 0) for x in xs) / M[m]["fp"] for m in mk]} for i, (n, xs) in enumerate(names.items(), 1)],
                        .5, .1, events=marks, digits=0, right=165)
    halves = list(dict.fromkeys(map(half, mk)))
    in_half = lambda h, f: sum(v.get(f, 0) for m, v in M.items() if half(m) == h)
    odds = lambda h: (in_half(h, "fp_w") / in_half(h, "sent_w")) / ((in_half(h, "fp") - in_half(h, "fp_w")) / (in_half(h, "sent") - in_half(h, "sent_w")))
    t_topics = table(["what the title names"] + [h.replace("January–June", "Jan–Jun").replace("July–December", "Jul–Dec") for h in halves],
                     [[esc(n[0].upper() + n[1:]), *[f"{sum(c.get(n, 0) for m, c in T.items() if half(m) == h):,}" for h in halves]] for n in d["topic_names"]], num=range(1, len(halves) + 1))
    t_sent = table(["", "posts sent in", "with a political word", "share", "its odds of the front page"],
                   [[h, f'{in_half(h, "sent"):,}', f'{in_half(h, "sent_w"):,}', pc(in_half(h, "sent_w") / in_half(h, "sent"), 1), f"{odds(h):.1f}"] for h in halves], num=range(1, 5))

    R = Counter((r["period"], r["read"]) for r in json.loads(READ.read_text()))
    n = sum(v for (p, _), v in R.items() if p == "before")
    assert n == sum(v for (p, _), v in R.items() if p == "after") == 120
    t_read = table(["what the post shows", "2023", "February 2025–January 2026"], [[x, str(R["before", k]), str(R["after", k])] for k, x in KINDS], num=(1, 2))

    V = json.loads(VOTES.read_text())
    v = V["subs"]["PublicFreakout"]
    vm = [m for m in V["months"]["PublicFreakout"]]
    vv = lambda k: [x[k][0] if x[k][1] >= 10 else None for x in V["months"]["PublicFreakout"].values()]
    ch_vote = line_chart("votes", vm, [{"name": "political word", "color": "--s1", "values": vv("political")}, {"name": "other posts", "color": "--chartmut", "values": vv("others"), "dash": True}],
                         1, .2, events=[(S, 1)], digits=0, right=160)

    top5 = lambda k, w: Q[k][w]["top5"] / Q[k][w]["posts"]
    early = [top5(k, "political") for k in Q if k < "2025"]
    busy = max((k for k in Q), key=lambda k: top5(k, "political"))
    lead = d["lead"]
    crowd = lambda h, k: d["crowd"][h][k][0] / d["crowd"][h][k][1]
    t_people = table(["quarter", "political posts", "accounts", "from the busiest five", "other posts", "accounts", "from the busiest five"],
                     [[k, x["political"]["posts"], x["political"]["accounts"], pc(top5(k, "political")), x["others"]["posts"], x["others"]["accounts"], pc(top5(k, "others"))] for k, x in Q.items()], num=range(1, 7))
    wo = lambda k: d["without"][k][0] / d["without"][k][1]
    tag = d["tags"]
    tagged = lambda k, a, b: sum(v for m, v in tag[k]["by_month"].items() if a <= m <= b)
    mark = lambda y, k: d["marks"][y][f"{k}_mod"] / d["marks"][y][f"{k}_n"]
    o = late_odds("PublicFreakout")
    wk, S1 = d["weeks"], "2025-01-27"
    camp = max((k for k in wk if k < S), key=lambda k: wk[k][0])
    peak = max(wk, key=lambda k: wk[k][0])
    low = min((k for k in wk if k >= S1), key=lambda k: wk[k][0])
    assert busy == "2025Q1" and share("2025-02", "2026-01") > .6 and late_sig(o) and all(x < .25 for x in early)

    content = f"""<title>r/PublicFreakout, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/PublicFreakout, in depth</h1>
<p class="lede">In 2023, r/PublicFreakout was mostly strangers losing it: fights, road rage, someone screaming at a cashier. By 2025 that was one front-page post in three. The rest was politicians talking, ICE making arrests, protests and war. No rule on politics came or went. The material changed and the votes changed. A few very busy accounts brought a good part of it, but it’s there without them too.</p>
<div class="fig">
<div><b>{pc(share("2023-01", "2023-12"))} → {pc(share("2025-02", "2026-01"))}</b><span>of the front page political, in 2023 and from February 2025 to January 2026</span></div>
<div><b>{pc(R["before", "F"] / n)} → {pc(R["after", "F"] / n)}</b><span>show people’s own freakouts, in {n} front-page posts picked at random from each period</span></div>
<div><b>{pc(sum(lead["top"][:3]) / lead["posts"])}</b><span>of the political front-page posts since the inauguration came from three accounts</span></div>
</div>
</div>
<div class="wide">
<h2>From one in five to more than three in five</h2>
<figure>{ch_all}
<figcaption>Political share of each month’s front page, the ten highest-scoring posts of every UTC day, labeled from the title. Numbered lines are the days below.</figcaption></figure>
</div>
<div class="wrap">
<ol class="events">{ev}</ol>
<p>The 2024 campaign had already lifted it, to {wk[camp][0]} of 70 posts in the week of {day(camp)}, and December took it back down. After the inauguration it went higher. The top is {wk[peak][0]} of 70 in the week of {day(peak)}, and no full week since then has had fewer than {wk[low][0]}. Single months have dipped since, to {pc(min(M[m]["pol"] / M[m]["fp"] for m in M if m >= "2025-02"))} in December 2025, but every one has stayed above 2023’s average. In the summer of 2026 it was {pc(share("2026-07", "2026-09"))}: less than in 2025, and still more than twice 2023.</p>

<h2>What the posts show</h2>
<p><b>Fewer people, more officials.</b> We read {n} front-page titles from 2023 and {n} from February 2025 to January 2026, picked at random. In 2023, {R["before", "F"]} were the thing the sub is named for. Later it was {R["after", "F"]}. A politician, official or pundit talking went from {R["before", "O"]} to {R["after", "O"]}, like {q(next(r["title"] for r in json.loads(READ.read_text()) if r["title"].startswith("Trump throws a tantrum")))}. Immigration agents went from none to {R["after", "I"]}.</p>
{t_read}
</div>
<div class="wide">
<figure>{ch_top}
<figcaption>Share of each month’s front page whose political title names one of these, by words in the title: Trump, his government, Congress and elections; ICE and immigration; Israel and Gaza. Same numbered days.</figcaption></figure>
</div>
<div class="wrap">
<p>It came in three waves: the war in Gaza from October 2023, Trump and his government from January 2025, and ICE from June 2025. Before those, in the first half of 2023, political titles were most often about the police.</p>
<details><summary>Table: political front-page posts by what the title names</summary>{t_topics}<p class="mut">By words, no model. A title counts once, under the first name on the list that fits. The last column ends in September 2026.</p></details>

<h2>Fewer posts, and better odds for politics</h2>
<p>The sub is getting quieter. People sent in {in_half(halves[0], "sent"):,} posts in the first half of 2023 and {in_half(halves[4], "sent"):,} in the first half of 2025. Posts with a political word in the title went the other way, from {in_half(halves[0], "sent_w"):,} to {in_half(halves[4], "sent_w"):,}. And they did better once there: in the first half of 2023 such a post had {odds(halves[0]):.1f} times the chance of any other to reach the front page, in the first half of 2025 {odds(halves[4]):.1f} times.</p>
<details><summary>Table: what was sent in, by half-year</summary>{t_sent}</details>
</div>
<div class="wide">
<figure>{ch_vote}
<figcaption>The typical post’s share of upvotes among all its votes, by month, for posts with at least 10 comments, without titles about Gaza. Months with fewer than 10 political posts have no value. 1: the inauguration.</figcaption></figure>
</div>
<div class="wrap">
<p><b>The voters used to mark politics down.</b> Until mid-2024 the typical political post had {pc(v["political"][0])} upvotes and the typical other post {pc(v["others"][0])}. Since July 2025 it’s {pc(v["political"][1])} against {pc(v["others"][1])}. The gap got smaller during 2024, and from February 2025 on politics was ahead every month.</p>

<h2>Who posts it</h2>
<p><b>A handful of accounts, more than before.</b> Until the end of 2024 the five busiest accounts of a quarter were behind {pc(min(early))} to {pc(max(early))} of its political front-page posts. In the first quarter of 2025 it was {pc(top5(busy, "political"))}. Among the other posts it was {pc(top5(busy, "others"))}. Of the {lead["posts"]:,} political front-page posts since the inauguration, three accounts sent in {sum(lead["top"][:3])} and ten sent in {sum(lead["top"][:10]):,}, and {lead["accounts"]} accounts share them all.</p>
<p><b>They add to the rise and don’t explain it.</b> Take out everything by the ten accounts with the most political posts on the front page, in each period, and what’s left still goes from {pc(wo("2023"))} political in 2023 to {pc(wo("2025"))} from February 2025 to January 2026.</p>
<p>The people behind political posts are often people who post about politics elsewhere. In the second half of 2025, {pc(crowd("2025H2", "political"))} of them also posted in one of eight political subs, up from {pc(crowd("2024H1", "political"))} in the first half of 2024. Among those behind the other front-page posts it went from {pc(crowd("2024H1", "others"))} to {pc(crowd("2025H2", "others"))}, and among everyone who posted here from {pc(crowd("2024H1", "all"))} to {pc(crowd("2025H2", "all"))}.</p>
<details><summary>Table: accounts behind the front page, by quarter</summary>{t_people}<p class="mut">The last quarter ends on {day(d["last"])}.</p></details>

<h2>What the moderators did</h2>
<p><b>They have no rule on politics.</b> None of the eight copies of the written rules we could read, from July 2023 to March 2026, limits it, and through the change they are the same, word for word, from <a href="https://web.archive.org/web/20240715003224/https://www.reddit.com/r/PublicFreakout/">July 2024</a> to <a href="https://web.archive.org/web/20250802000911/https://www.reddit.com/r/PublicFreakout/">August 2025</a>. In October 2023, twelve days into the war in Gaza, the moderators <a href="https://www.reddit.com/r/PublicFreakout/comments/17b8wi6/">wrote</a> that the sub “has historically covered world conflicts”, and explained how to hide those posts. The rules do say that posts must fit a sub about “people freaking out, melting down, losing their cool, or being weird in public”, and <a href="https://web.archive.org/web/20260309110242/https://www.reddit.com/r/PublicFreakout/">by March 2026</a> they add that posts that don’t fit “will be removed”.</p>
<p><b>They made room for it.</b> A post tag for the “US government” first appears on {day(tag["US government"]["first"])}, and {tagged("US government", "2025-02", "2025-09"):,} posts carried it by the end of September. In October 2025 a new set of tags came in, among them “ICE/DHS Freakout” and “MAGA Freakout”, and in November a new “Political Freakout”. An older tag of that name was on {tagged("Political", "2023-01", "2023-12")} posts in all of 2023; from November 2025 to January 2026 it was {tagged("Political", "2025-11", "2026-01")}. On 29 July 2025 the moderators pinned <a href="https://www.reddit.com/r/PublicFreakout/comments/1mcbpns/">a post of their own</a>, “Gaza is Being Starved”.</p>
<p><b>What they take down points both ways.</b> As posts come in, fewer of the political ones are removed: in 2025, {pc(mark("2025", "w"))} of those with a political word against {pc(mark("2025", "o"))} of the rest, and in 2023 {pc(mark("2023", "w"))} against {pc(mark("2023", "o"))}, when the marks still caught some later removals. But once a post has risen it’s the other way round. {BOT[0].upper() + BOT[1:]} saw {o["n"][0]} of {o["n"][1]:,} political posts of 2,000 points or more go, and {o["n"][2]} of {o["n"][3]:,} others. Matched by month and score, that is {o["odds"][0]:.1f} times the odds. The bot doesn’t say who took them down.</p>

<h2>How this was measured</h2>
<p>Every r/PublicFreakout post from January 2023 to {day(d["last"])} in the Arctic Shift archive, {d["posts"]:,} of them. Front-page titles were labeled political or not by two models, TypeSafe Jev and, where it was unsure, gemma-4-31b, as in the site’s screening. The front page counts posts that were voted up, removed or not. A “political word” is one on a fixed list: US politicians, parties and institutions, ICE and deportation, Gaza and Israel. The figures on posting elsewhere cover January 2024 to December 2025, for which we have the other subs’ posts.</p>
<p>Limits: titles only, nobody watched the videos. The reading of {2 * n} titles is ours, and a few could be sorted differently. The police and the war are often political and often not, and the labeler has to choose. We can’t tell a voter who changed their mind from one who left. Which tag a post gets is up to the poster and the moderators, so the tags’ dates show when they became available, not what was posted. We count accounts and don’t name them.</p>

<h2>Honest name</h2>
<p class="verdict">r/PublicFreakout: half politics on video, half public freakouts. In 2025 it was three to two.</p>
<p class="mut">Data: Arctic Shift and the Internet Archive. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "publicfreakout")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


late_sig = lambda o: o and o["odds"] and o["odds"][1] > 1


if __name__ == "__main__":
    main()
