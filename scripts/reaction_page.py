"""Build the page on seven reaction subs from data/out/deep/reaction.json (scripts/reaction_series.py), the pictures read by eye
(data/out/deep/reaction_read_score.json, scripts/reaction_read.py), data/out/late_removals.json and data/out/archive_gap.json (scripts/archive_gap.py): data/out/reaction.html bare, docs/reaction.html on the site. Charts and tables: honest_sub/deep_page.py.

Usage: python3 scripts/reaction_page.py
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, table
from honest_sub.late import late_odds
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/reaction.json")
READ = pathlib.Path("data/out/deep/reaction_read_score.json")
GAP = pathlib.Path("data/out/archive_gap.json")
OUT = pathlib.Path("data/out/reaction.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
day = lambda d: f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}"
CAMPAIGN, INAUG, NEITHER = ["AdviceAnimals", "MurderedByWords", "facepalm"], ["therewasanattempt", "clevercomebacks", "nottheonion"], "ThatsInsane"
EVENTS = [("2024-07-21", 1), ("2024-11-05", 2), ("2025-01-20", 3)]
HEAD = {"2023": "2023", "early 2024": "early 2024", "campaign": "campaign", "after": "year after inauguration", "summer 2026": "summer 2026"}


def main():
    d, E = json.loads(SRC.read_text()), json.loads(READ.read_text())
    M, P, O, S, subs = d["months"], d["periods"], d["overlap"], d["steps"], d["subs"]
    ks = list(HEAD)
    share = lambda s, k: P[s][k]["pol"] / P[s][k]["fp"]
    sent = lambda s, k: P[s][k]["sent_w"] / P[s][k]["sent"]
    slots = lambda s, k: P[s][k]["fp_up"] / P[s][k]["up"]
    span = ("2023", "after", "summer 2026")
    month = lambda s, k: P[s][k]["sent"] / P[s][k]["days"] * 30.4
    gap_ = json.loads(GAP.read_text())
    ez = gap_["ease"]
    e_day = lambda s, k: ez["subs"][s][k]["w_up"] / ez["days"][k]                    # political titles left up a day
    e_mod = lambda s, k, w="w": ez["subs"][s][k][w + "_mod"] / ez["subs"][s][k][w]   # share marked as removed by moderators
    six_more = sum(e_day(s, "after") for s in ez["six"]) / sum(e_day(s, "before") for s in ez["six"])
    assert 1.2 < six_more < 1.4 and e_day("facepalm", "after") > 2 * e_day("facepalm", "before") and abs(e_mod("facepalm", "after") - e_mod("facepalm", "after", "o")) < .02
    assert all(e_mod(s, "after") > .5 for s in ("memes", "videos"))
    assert [s for s in subs if s in gap_["hit"]] == ["clevercomebacks", "facepalm"]
    pool = lambda k, n="0": O[k]["without"][n][0] / O[k]["without"][n][1]
    r = lambda s: f"r/{s}"
    row = lambda s: M[s]
    mk = sorted(M[subs[0]])
    line = lambda s, c, **k: {"name": r(s), "color": c, "values": [row(s)[m]["pol"] / row(s)[m]["fp"] for m in mk], **k}
    chart = lambda key, names, **k: line_chart(key, mk, [line(s, f"--s{i}") for i, s in enumerate(names, 1)], .8, .2, events=EVENTS, digits=0, right=190, **k)
    t_share = table(["sub"] + [HEAD[k] for k in ks] + ["largest step", "eight weeks before → after"],
                    [[r(s)] + [pc(share(s, k)) for k in ks] + [day(S[s]["week"]), f'{pc(S[s]["before"])} → {pc(S[s]["after"])}'] for s in CAMPAIGN + INAUG + [NEITHER]], num=range(1, 6))
    # the group each sub is put in, checked: the week of its largest step
    assert all("2024-07-15" <= S[s]["week"] <= "2024-11-04" for s in CAMPAIGN) and all("2025-01-06" <= S[s]["week"] <= "2025-01-20" for s in INAUG) and S[NEITHER]["week"] > "2025-12"

    spike_week = max(d["weeks"][NEITHER], key=lambda k: d["weeks"][NEITHER][k][0])
    spike = d["weeks"][NEITHER][spike_week]
    assert spike_week == "2026-03-02"
    C = E["counts"]
    n = lambda k: sum(C[k]["pol"]) + sum(C[k]["oth"])
    eye = lambda k: C[k]["pol"][0] + C[k]["oth"][0]
    edge = lambda k: C[k]["pol"][1] + C[k]["oth"][1]
    title = lambda k: sum(C[k]["pol"])
    W = list(E["windows"])  # 2023, campaign, after, summer 2026
    found = sum(C[k]["pol"][0] for k in W) / sum(map(eye, W))
    t_eye = table(["", "political by title", "by eye", "borderline", "pictures read"], [[HEAD[k], f"{title(k)} ({pc(title(k) / n(k))})", f"{eye(k)} ({pc(eye(k) / n(k))})", edge(k), n(k)] for k in W], num=range(1, 5))
    t_eye2 = table(["sub, year after inauguration", "political by title", "by eye", "borderline", "pictures read"], [[r(s), title(f"{s} after"), eye(f"{s} after"), edge(f"{s} after"), n(f"{s} after")] for s in E["subs"]], num=range(1, 5))
    vid = lambda k: P["therewasanattempt"][k]["video"] / P["therewasanattempt"][k]["fp"]
    A = E["again"]
    again = sum(A.values()); same = sum(v for k, v in A.items() if k[0] == k[1])
    assert not A.get("PO") and not A.get("OP")
    low_eye = min(eye(f"{s} after") for s in E["subs"])

    up = lambda s, k, w: P[s][k][f"votes_{w}"][0]
    gap = lambda s, k: round(100 * (up(s, k, "o") - up(s, k, "w")), 1)
    six = [s for s in subs if s != "therewasanattempt"]
    wide = [s for s in six if gap(s, "2023") > 3]
    assert wide == ["ThatsInsane"] and all(gap(s, "after") <= 2.01 for s in six) and all(gap(s, k) <= 3.01 for s in six if s != "ThatsInsane" for k in ks)
    low = [gap(NEITHER, k) for k in ("2023", "early 2024", "campaign")]
    od = lambda s, k: P[s][k]["odds"]
    assert min(low) > 7 and all(.45 < od(s, "2023") < .6 and od(s, "campaign") > .9 and od(s, "after") > .9 for s in ("facepalm", NEITHER))
    assert all(od(s, "after") < od(s, "2023") * 1.2 for s in ("clevercomebacks", "AdviceAnimals", "nottheonion", "MurderedByWords"))
    v = d["votes"]
    lead = next(m for m in v if all(x[0][0] and x[0][0] > x[1][0] for k, x in v.items() if k >= m))
    assert lead == "2025-02"
    t_votes = table(["sub", "upvotes, political word: 2023", "other posts: 2023", "political word: year after inauguration", "other posts: year after", "odds of the front page: 2023", "odds: year after"],
                    [[r(s), pc(up(s, "2023", "w")), pc(up(s, "2023", "o")), pc(up(s, "after", "w")), pc(up(s, "after", "o")), f'{P[s]["2023"]["odds"]:.1f}', f'{P[s]["after"]["odds"]:.1f}'] for s in subs], num=range(1, 7))
    assert [s for s in subs if month(s, "after") > month(s, "2023")] == ["AdviceAnimals", "nottheonion", "MurderedByWords"] and all(month(s, "summer 2026") < month(s, "2023") for s in subs)
    odd = lambda s, k: f'{P[s][k]["odds"]:.1f}'

    times = {s: sent(s, "after") / sent(s, "2023") for s in subs}
    t_sent = table(["sub", "with a political word: 2023", "campaign", "year after inauguration", "summer 2026", "posts a month: 2023", "year after", "summer 2026", "of those left up, on the front page: summer 2026"],
                   [[r(s)] + [pc(sent(s, k), 1) for k in ("2023", "campaign", "after", "summer 2026")] + [f'{month(s, k):,.0f}' for k in span] + [pc(slots(s, "summer 2026"))] for s in subs], num=range(1, 9))

    two = lambda k, w: O[k][w]["in2"] / O[k][w]["posts"]
    top = lambda k, w, m=100: O[k][w][f"top{m}"] / O[k][w]["posts"]
    t_acc = table(["", "political posts", "accounts", "from accounts on two or more subs", "three or more", "from the busiest 100", "other posts: two or more", "three or more", "busiest 100"],
                  [[HEAD[k], f'{O[k]["political"]["posts"]:,}', f'{O[k]["political"]["accounts"]:,}'] + [pc(x) for w in ("political", "others") for x in (two(k, w), O[k][w]["in3"] / O[k][w]["posts"], top(k, w))] for k in ks], num=range(1, 9))
    H = d["hands"]
    h = lambda s, k: H[s][k][0] / H[s][k][1]
    assert all(h(s, "old") > 1.5 * h(s, "old_before") for s in subs)
    t_hands = table(["sub", "old hands, before July 2024", "the same people, year after inauguration", "newcomers, year after", "part of posts sent in by newcomers"],
                    [[r(s), pc(h(s, "old_before")), pc(h(s, "old")), pc(h(s, "new")), pc(H[s]["sent_new"] / H[s]["sent"])] for s in subs], num=range(1, 5))
    assert all(h(s, "old5") > 1.5 * h(s, "old5_before") for s in subs)
    crowd = lambda hh, w: d["crowd"][hh][w][0] / d["crowd"][hh][w][1]
    acc = O["after"]["political"]

    G = d["gate"]
    g = lambda a, b, k: sum(x.get(k + "_mod", 0) for m, x in G.items() if a <= m <= b) / sum(x.get(k, 0) for m, x in G.items() if a <= m <= b)
    over = lambda s, a, b: sum(x["pol"] for m, x in M[s].items() if a <= m <= b) / sum(x["fp"] for m, x in M[s].items() if a <= m <= b)
    mean6 = lambda a, b: sum(over(s, a, b) for s in subs if s != "facepalm") / 6
    a1, b1 = ("2024-11", "2025-01"), ("2025-02", "2025-08")
    gate_up, six_up = over("facepalm", *b1) - over("facepalm", *a1), mean6(*b1) - mean6(*a1)
    assert abs(six_up - gate_up) < .05 and gate_up > 0
    twin = lambda s, k: d["twins"][s][k][0] / d["twins"][s][k][1]
    H_ = d["held"]
    held = lambda a, b: sum(x.get("reddit", 0) for m, x in H_.items() if a <= m <= b) / sum(x["sent"] for m, x in H_.items() if a <= m <= b)
    assert held("2024-09-01", "2024-09-11") > .7 and held("2024-09-13", "2024-09-30") < .05
    late = [x for m, x in M["facepalm"].items() if m >= "2025-12"]
    gone_fp = sum(x.get("w_mod", 0) + x.get("o_mod", 0) for x in late) / sum(x["sent"] for x in late)
    o = late_odds("nottheonion"); rest = [late_odds(s)["odds"] for s in subs if s != "nottheonion"]
    assert o["odds"][1] > 1 and all(x[1] < 1 for x in rest)
    fell = [s for s in subs if share(s, "summer 2026") < share(s, "after") - .06]
    assert fell == ["therewasanattempt", "AdviceAnimals", "nottheonion", "ThatsInsane"] and all(0 < share(s, "after") - share(s, "summer 2026") < .06 for s in ("MurderedByWords", "facepalm")) and abs(share("clevercomebacks", "after") - share("clevercomebacks", "summer 2026")) < .01

    content = f"""<title>Seven reaction subs, side by side</title>
<style>{CSS}</style>
<div class="wrap">
<h1>Seven reaction subs, side by side</h1>
<p class="lede">Seven of the fourteen big subs that turned political exist to react to things: a comeback, a facepalm, a headline too odd to be true. We put them side by side to see whether one thing turned them all. We found no single day, rule or group of accounts behind it. Politics became a larger part of what people sent in, regulars and newcomers alike. And where the posts are pictures, there has been far more of it since the 2024 campaign than the titles say.</p>
<p class="mut">An eighth, <a href="publicfreakout.html">r/PublicFreakout</a>, has a page of its own.</p>
<div class="fig">
<div><b>{pc(pool("2023"))} → {pc(pool("after"))}</b><span>of the seven front pages political, going by titles, in 2023 and in the year after the inauguration</span></div>
<div><b>{pc(eye("2023") / n("2023"))} → {pc(eye("after") / n("after"))}</b><span>of the front-page pictures on five of them, when we looked at the pictures</span></div>
<div><b>{pc(two("2023", "political"))} → {pc(two("after", "political"))}</b><span>of their political front-page posts came from accounts that had one on at least two of the seven</span></div>
</div>
<h2>Three moved in the campaign, three around the inauguration</h2>
</div>
<div class="wide">
<figure>{chart("camp", CAMPAIGN)}
<figcaption>Moved most during the 2024 campaign. Political share of each month’s front page, the ten highest-scoring posts of every UTC day or fewer where fewer were seen, labeled from the title. 1: Biden leaves the race, 21 July 2024. 2: the election. 3: Trump’s inauguration.</figcaption></figure>
<figure>{chart("inaug", INAUG)}
<figcaption>Moved most around the inauguration. Same measure, same days.</figcaption></figure>
</div>
<div class="wrap">
<p><b>r/AdviceAnimals went first and furthest.</b> It began to climb in mid-July 2024, in the week that began after the shooting at Trump’s rally in Pennsylvania and ended with Biden leaving the race. In the eight weeks before {day(S["AdviceAnimals"]["week"])} {pc(S["AdviceAnimals"]["before"])} of its front page was political. In the eight weeks after it was {pc(S["AdviceAnimals"]["after"])}. r/MurderedByWords took its largest step around the end of September, and r/facepalm in the last week before the election.</p>
<p><b>The other three moved in January.</b> r/therewasanattempt made the biggest jump of the three, from {pc(S["therewasanattempt"]["before"])} to {pc(S["therewasanattempt"]["after"])}, in the week of the inauguration itself. r/clevercomebacks stepped up that week too, after a first climb in the summer of 2024. r/nottheonion, which posts real headlines and was a third politics to begin with, started two weeks earlier.</p>
<p><b>r/ThatsInsane never made a step that lasted.</b> It jumps and falls back. The last time was from January to April 2026, up to {spike[0]} of {spike[1]} posts in the week of {day(spike_week)}. By that summer it was at {pc(share(NEITHER, "summer 2026"))}, close to where it began.</p>
{t_share}
<p class="mut">Political share of the front page, going by titles. Early 2024 is January to mid-July, the campaign is 22 July to 5 November 2024, the year after inauguration runs to the end of January 2026, and summer 2026 is June to September. The step is the week with the largest difference between the eight weeks from it and the eight before it. Some of it rests on few posts: r/MurderedByWords had two to six a day that people could see until August 2024 (<a href="#rules">why</a>), r/nottheonion two to four from July to October 2023, r/facepalm three to six since December 2025.</p>

<h2>Since the campaign the pictures are far more political than their titles</h2>
<p><b>On these subs the title is often half of a joke.</b> “To have a spine.” is a screenshot about a congressman and the Epstein files. “Remind us who pays.” is a reply to Charlie Kirk about tariffs. A label that sees only the title calls both of them not political. So Claude, the AI model that wrote this page, looked at {sum(map(n, W))} front-page pictures from r/therewasanattempt, r/clevercomebacks, r/AdviceAnimals, r/MurderedByWords and r/facepalm, each with its title, but without the sub, the date or the label.</p>
{t_eye}
<p><b>The titles find about half of it.</b> Of the {sum(map(eye, W))} pictures that were political by eye, {pc(found)} were labeled political from their title. In the other direction there’s little to correct: {sum(C[k]["pol"][2] for k in W)} of the {sum(map(title, W))} labeled political turned out not to be, nearly all of them from 2023. In the year after the inauguration politics was the clear majority on all five, at least {low_eye} of 24 pictures on each.</p>
<p>So the shares in the charts are low for these five, and the rise is steeper than drawn. r/nottheonion isn’t affected, since its titles are the headlines. Most of r/ThatsInsane is videos, which we didn’t watch, and so is much of r/therewasanattempt: {pc(vid("2023"))} of its front page in 2023 and {pc(vid("after"))} in the year after the inauguration. Pictures came in there once a ban on screenshots ended in 2023.</p>
<details><summary>Table: the year after the inauguration, sub by sub</summary>{t_eye2}<p class="mut">24 pictures a sub is few: a share here can be off by 15 points or more either way.</p></details>

<h2>Voters warmed to politics on one, and minded it less on another</h2>
<p>On <a href="askreddit.html">r/AskReddit</a> and r/PublicFreakout, political posts did much better with voters from around the inauguration on. <b>r/therewasanattempt comes closest to that.</b> In 2023 its typical post with a political word in the title had {pc(up("therewasanattempt", "2023", "w"))} upvotes and its typical other post {pc(up("therewasanattempt", "2023", "o"))}. In the year after the inauguration it was {pc(up("therewasanattempt", "after", "w"))} against {pc(up("therewasanattempt", "after", "o"))}, and since February 2025 politics has been ahead every month. But most of the gap had closed earlier: by the 2024 campaign it was down to {gap("therewasanattempt", "campaign"):.0f} points.</p>
<p><b>On r/ThatsInsane voters stopped marking it down as much.</b> Politics was {min(low):.0f} to {max(low):.0f} points behind until the 2024 election and {gap(NEITHER, "after"):.0f} behind in the year after the inauguration, on few posts. <b>On the other five there was little to change:</b> politics was never more than three points behind in any of these periods.</p>
<p>The front page says much the same. In 2023 a political title on r/therewasanattempt had {odd("therewasanattempt", "2023")} times another post’s chance of getting there, and in the year after the inauguration {odd("therewasanattempt", "after")} times. On r/facepalm and r/ThatsInsane it went from about half to even, and had done so by the campaign. On the other four it shows no lasting rise. On the subs of pictures this is a blunt test, since many of the posts without a political word are political too.</p>
<details><summary>Table: votes and odds</summary>{t_votes}<p class="mut">Upvotes: the typical (median) post’s share of upvotes among all votes, for posts with at least 10 comments, without titles about Gaza. Odds: how often titles with a political word reach the front page, divided by how often the others do, among posts that weren’t removed before anybody saw them. The overview counts those as well, so its odds are lower on subs that remove many political posts, such as r/nottheonion.</p></details>

<h2>What changed is what people sent in</h2>
<p><b>Everywhere, more of it was politics.</b> Titles with a political word became {min(times.values()):.0f} to {max(times.values()):.0f} times as large a share of all posts between 2023 and the year after the inauguration: on r/AdviceAnimals from {pc(sent("AdviceAnimals", "2023"), 1)} to {pc(sent("AdviceAnimals", "after"), 1)}, on r/nottheonion from {pc(sent("nottheonion", "2023"), 1)} to {pc(sent("nottheonion", "after"), 1)}.</p>
<p><b>And fewer posts come in than before.</b> In the year after the inauguration three of the seven still got more than in 2023, and r/clevercomebacks probably did too, since our data misses many of the posts removed there. By the summer of 2026 the other six got fewer. r/facepalm went from {month("facepalm", "2023"):,.0f} a month to {month("facepalm", "summer 2026"):,.0f}, r/AdviceAnimals from {month("AdviceAnimals", "2023"):,.0f} to {month("AdviceAnimals", "summer 2026"):,.0f}. A day’s top ten still has ten places, so on r/facepalm {pc(slots("facepalm", "summer 2026"))} of the posts that weren’t removed made it that summer, and on r/AdviceAnimals {pc(slots("AdviceAnimals", "summer 2026"))}. On subs that small the voters hardly choose anymore: what gets sent in and left up is the front page.</p>
<details><summary>Table: what was sent in</summary>{t_sent}<p class="mut">By words in the title, no model, so on subs of pictures it’s a minimum. Since 6 February 2025 most removed posts are missing from our data on r/facepalm and r/clevercomebacks (<a href="#rules">below</a>), so their later counts are too low, r/clevercomebacks’ by about a third in the year after the inauguration.</p></details>

<h2>The same accounts, on several subs</h2>
<p><b>Yes, more than before.</b> In 2023, {pc(two("2023", "political"))} of the political front-page posts came from accounts that had one on at least two of the seven. In the year after the inauguration it was {pc(two("after", "political"))}, and {acc["accounts3"]} accounts had one on three or more. The other posts went the same way, from {pc(two("2023", "others"))} to {pc(two("after", "others"))}. So posting across these subs became common in general, and politics went from less shared than the rest to slightly more.</p>
<p><b>They add to the rise and don’t explain it.</b> The hundred busiest of {acc["accounts"]:,} accounts brought {pc(top("after", "political"))} of the political posts in that year. Leave out everything by the hundred busiest in each period, and the seven still go from {pc(pool("2023", "100"))} to {pc(pool("after", "100"))}, against {pc(pool("2023"))} to {pc(pool("after"))} with them.</p>
<p><b>The regulars turned as much as the newcomers.</b> Take the people who had posted on a sub before July 2024 and did again after the inauguration. On r/therewasanattempt {pc(h("therewasanattempt", "old_before"))} of their front-page posts were political before that July, and {pc(h("therewasanattempt", "old"))} after the inauguration; newcomers were at {pc(h("therewasanattempt", "new"))}. The other subs look much the same, and it holds as well for those who had posted there five times or more.</p>
<p>In the first half of 2025, {pc(crowd("2025H1", "political"))} of the people behind the political posts also posted in one of eight political subs, up from {pc(crowd("2024H1", "political"))} a year earlier. Among those behind the other posts it was {pc(crowd("2025H1", "others"))}, up from {pc(crowd("2024H1", "others"))}.</p>
<details><summary>Table: accounts across the seven</summary>{t_acc}<p class="mut">Longer periods give an account more chances to turn up twice, so compare the political posts with the others in the same row.</p></details>
<details><summary>Table: old hands and newcomers</summary>{t_hands}<p class="mut">Political share of their front-page posts. Old hands posted on the sub between January 2023 and June 2024.</p></details>

<h2 id="rules">Two had a rule against politics</h2>
<p><b>r/facepalm’s rule didn’t keep politics out, and then it probably wasn’t applied.</b> It barred “posts about politicians being politicians” and “posts attacking a political party or side”, and was still in the written rules in August 2025. From 1 January to 5 February 2025 moderators removed {pc(g("2025-01-01", "2025-02-05", "w"))} of titles with a political word and {pc(g("2025-01-01", "2025-02-05", "o"))} of the others. Even so, {pc(over("facepalm", *a1))} of its front page was political from November to January. On 7 February the moderators <a href="https://www.reddit.com/r/facepalm/comments/1ik8n8w/">asked</a> whether to ban politics altogether, and wrote that they had “not been really enforcing” the rule they had. The question ended at a score of zero.</p>
<p>From February to August its front page was {pc(over("facepalm", *b1))} political. The other six went from {pc(mean6(*a1))} to {pc(mean6(*b1))} on average over the same months. Did the moderators let more through? Probably, from about 11 February. Political titles that stayed up went from {e_day("facepalm", "before"):.0f} a day (1 January to 5 February) to {e_day("facepalm", "after"):.0f} a day (11 February to 31 March). On the other six together they grew by about a third. We can’t prove it, because from the evening of 5 February our data misses many removed posts there and on at least {len(gap_["hit"]) - 1} other subs. <a href="overview.html">The overview</a> has more on that.</p>
<p><b>r/MurderedByWords dropped its rule, and its twin without one rose too.</b> “No politics” left its written rules between 17 July and 22 August 2024. Its front page went from {pc(twin("MurderedByWords", "with"))} political before to {pc(twin("MurderedByWords", "without"))} in the rest of the year. r/clevercomebacks, which never had such a rule, went from {pc(twin("clevercomebacks", "with"))} to {pc(twin("clevercomebacks", "without"))} over the same dates. Something else changed on r/MurderedByWords a few weeks later. From September 2023 to August 2024 Reddit’s own filter caught {pc(held("2023-09", "2024-08"))} of everything sent in, and most of that never got past a few points. On about 12 September 2024 that stopped, and from October on it caught {pc(held("2024-10", "2026-09"))}. So a sub where only a few posts a day got through opened up in the middle of a campaign. The day after the election its moderators <a href="https://www.reddit.com/r/MurderedByWords/comments/1gkvp1l/">wrote</a> that “for the moment political posts will still be allowed”.</p>
<p>The other five had no such rule in any copy of their rules we could read. <a href="overview.html">The overview</a> has the dates and links.</p>
<p><b>Banning screenshots didn’t bring the old r/facepalm back.</b> New rules in the autumn of 2025 no longer mention politics, and by 25 November they forbid every screenshot. Since that December moderators have removed at least {pc(gone_fp)} of what is sent in, and the sub is down to a few hundred posts a month. Its front page was {pc(over("facepalm", "2025-10", "2025-10"))} political in October 2025, {pc(over("facepalm", "2025-12", "2026-02"))} last winter and {pc(share("facepalm", "summer 2026"))} in the summer, against {pc(share("facepalm", "2023"))} in 2023.</p>
<p>r/nottheonion is the one sub of the seven where risen political posts are clearly taken down more often than others: {o["n"][0]} of {o["n"][1]:,} against {o["n"][2]} of {o["n"][3]:,} among posts of 2,000 points or more since late November 2024, or {o["odds"][0]:.1f} times the odds at the same month and about the same score. It turned political all the same.</p>

<h2>Did it last?</h2>
<p>Mostly. By title, r/clevercomebacks hasn’t moved since the year after the inauguration, and r/MurderedByWords and r/facepalm are down a few points. {", ".join(r(s) for s in fell[:-1])} and {r(fell[-1])} fell by more, r/nottheonion nearly all the way back to where it was. By eye, {pc(eye("summer 2026") / n("summer 2026"))} of the pictures from the summer of 2026 were political, against {pc(eye("after") / n("after"))} the year before and {pc(eye("2023") / n("2023"))} in 2023.</p>

<h2>How this was measured</h2>
<p>Every post on the seven subs from January 2023 to between {day(min(d["last"].values()))[:-5]} and {day(max(d["last"].values()))}, depending on the sub, in the Arctic Shift archive, {d["posts"]:,} of them. Front-page titles were labeled political or not in the site’s screening: by gemma-4-31b on r/facepalm, r/AdviceAnimals, r/ThatsInsane and most of r/clevercomebacks, and by TypeSafe Jev together with gemma-4-31b on the others. The front page counts posts still up, and removed ones that had reached {d["unseen"]} points. The site’s other pages also count posts that were removed with fewer than that. Hardly anybody saw those, but on days when few posts are left standing they fill the empty places in the top ten. That matters for r/MurderedByWords until mid-September 2024, for r/facepalm since November 2025, for r/nottheonion from June to October 2023, and for r/AdviceAnimals from October 2023 to July 2024 and since February 2026. Elsewhere it seldom moves a month by more than two or three points. A “political word” is one on a fixed list: US politicians, parties and institutions, ICE and deportation, Gaza and Israel.</p>
<p>The pictures were drawn at random from the front pages, the same number for each of the five subs, and read by Claude, the AI model that also wrote this page, not by a person. One run read most of 2023 and the year after the inauguration, a second run the campaign, the summer of 2026 and some replacements. The second also read {again} of the first one’s pictures without being told. They gave the same answer on {same}, and none was political to one and not political to the other; the rest were borderline to one of them. The sub, date and label weren’t shown, though a title or a screenshot can give the first two away.</p>
<p>Limits: only pictures that are still online could be read, so posts whose authors deleted them are missing. The five subs count equally in the picture shares. The accounts, votes and front-page shares all go by title, so they miss the politics that only the picture shows. We can’t tell people who changed their mind from people who left. We count accounts and don’t name them.</p>

<h2>Honest name</h2>
<p class="verdict">Six subs for reacting to politics, and r/ThatsInsane.</p>
<p class="mut">Data: Arctic Shift and the Internet Archive. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "reaction")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
