"""Build the r/Music deep-dive page from data/out/deep/Music.json
(scripts/music_series.py) and the titles read by eye (data/out/deep/Music_read.json):
data/out/music.html bare, docs/music.html on the site. Charts and tables:
honest_sub/deep_page.py. r/pics' months come from data/out/deep/videos.json.

Usage: python3 scripts/music_page.py
"""
import json, pathlib, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, rng, table
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/Music.json")
READ = pathlib.Path("data/out/deep/Music_read.json")
PICS = pathlib.Path("data/out/deep/videos.json")
OUT = pathlib.Path("data/out/music.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
day = lambda d: f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}"
# the periods the text compares; the breaks are where the monthly share steps up or down
PERIODS = [("December 2023–July 2024", "2023-12", "2024-07"), ("August–November 2024", "2024-08", "2024-11"),
           ("December 2024–September 2025", "2024-12", "2025-09"), ("October 2025–February 2026", "2025-10", "2026-02")]
# what the peaks are made of: the day, the news, and the front-page post quoted for it (found by its first words)
EVENTS = [("2024-09-11", "Taylor Swift endorses Kamala Harris", "Taylor Swift Drove Nearly 338,000"),
          ("2025-01-20", "Trump’s inauguration, and who sang at it", "Snoop Dogg loses half a million"),
          ("2025-05-14", "Bruce Springsteen opens his tour with a speech against Trump", "Bruce Springsteen Calls Donald Trump ‘Incompetent"),
          ("2025-09-29", "Bad Bunny is named for the Super Bowl halftime show", "Bad Bunny’s Super Bowl Gig Sparks MAGA Outrage"),
          ("2025-12-18", "The Kennedy Center’s board adds Trump’s name to it", "Once-Prestigious Kennedy Center"),
          ("2026-01-08", "The day after an ICE agent killed Renee Good in Minneapolis", "Spotify Confirms ICE Recruitment Ads")]
NAMED = {"themirror.com": "The Mirror US", "people.com": "People", "topthreeus.com": "Top Three US", "the-independent.com": "The Independent",
         "irishstar.com": "Irish Star", "metro.co.uk": "Metro"}  # the six largest, checked against the data on each build
KINDS = [("article", "articles"), ("thread", "threads"), ("song", "songs and videos")]
READS = [("against", "artists, or others, against Trump, his government, ICE or the right, or for Harris"),
         ("right", "the government or the right: what they did or said, or artists who sided with them"),
         ("law", "tickets, tax and the law"), ("song", "a protest song"), ("other", "other politics, half of it outside the US")]


def main():
    d = json.loads(SRC.read_text())
    M = {m["month"]: m for m in d["months"]}
    mk = list(M)
    add = lambda ks, f: sum(M[k][f] for k in ks)
    ks = lambda a, b: [k for k in mk if a <= k <= b]
    P = [(n, ks(a, b)) for n, a, b in PERIODS]
    share = lambda k: add(k, "fp_pol") / add(k, "fp_n")
    kshare = lambda k, x: sum(M[m]["fp_kind"].get(x, 0) for m in k) / add(k, "fp_posts")
    krate = lambda k, x: sum(M[m]["fp_pol_kind"][x] for m in k) / max(1, sum(M[m]["fp_kind"].get(x, 0) for m in k))
    S = {s["month"]: s for s in d["selection"]}
    through = lambda k, x: sum(S[m][f"{x}_fp"] for m in k) / sum(S[m][x] for m in k)
    pics = {m["month"]: m["fp_pol"] / m["fp_n"] for m in json.loads(PICS.read_text())["control"]["titles"] if m["fp_n"]}
    top = lambda start: next(p for p in d["political"] if p["title"].startswith(start))
    q = lambda t: f"“{esc(t)}”"
    read = Counter(r["read"] for r in json.loads(READ.read_text()))
    nread = sum(read.values())
    A, B, C, Z = (k for _, k in P)

    marks = [(dt, n) for n, (dt, _, _) in enumerate(EVENTS, 1)]
    ev_html = ""
    for n, (dt, what, start) in enumerate(EVENTS, 1):
        p = top(start)
        ev_html += (f'<li><div class="d">{n}. {day(dt)}</div>{esc(what)}.<q>{q(p["title"])} <span class="mut">'
                    f'{p["score"]:,} points, {day(p["day"])}</span></q></li>')
    chart1 = line_chart("fp", mk, [
        {"name": "r/Music", "color": "--s1", "values": [share([k]) for k in mk]},
        {"name": "r/pics", "color": "--s2", "values": [pics.get(k) for k in mk]},
        {"name": "Trump or ICE named", "color": "--s3", "values": [M[k]["fp_either"] / M[k]["fp_posts"] for k in mk]}],
        ymax=0.8, ystep=0.2, events=marks, right=190)
    chart2 = line_chart("kind", mk, [{"name": n, "color": f"--s{i}", "values": [kshare([k], x) for k in mk]}
                                     for i, (x, n) in enumerate(KINDS, 1)], ymax=1.0, ystep=0.2, right=170)
    t_front = table(["month", "posts", "political", "r/pics", "naming Trump", "naming ICE", "articles", "threads", "songs", "random submissions political"],
                    [[k, f'{M[k]["posts"]:,}', pc(share([k])), pc(pics.get(k)), str(M[k]["fp_trump"]), str(M[k]["fp_ice"])]
                     + [pc(kshare([k], x)) for x, _ in KINDS] + [f'{M[k]["sm_pol"]} of {M[k]["sm_n"]}'] for k in mk], num=tuple(range(1, 10)))
    names = [n for n, _ in sorted(sum((Counter(t) for t in d["themes"].values()), Counter()).items(), key=lambda x: (x[0] == "other", -x[1]))]
    th = lambda k, n: sum(d["themes"][m].get(n, 0) for m in k)
    t_theme = table(["what the title names (first match)"] + [n for n, _ in P],
                    [[esc(n)] + [f"{th(k, n)}" for _, k in P] for n in names] + [["<b>all political</b>"] + [f'<b>{add(k, "fp_pol")}</b>' for _, k in P]], num=(1, 2, 3, 4))
    t_kind = table(["period"] + [f"{n}: of the front page" for _, n in KINDS] + [f"{n}: political" for _, n in KINDS],
                   [[n] + [pc(kshare(k, x)) for x, _ in KINDS] + [pc(krate(k, x)) for x, _ in KINDS] for n, k in P], num=(1, 2, 3, 4, 5, 6))
    t_sel = table(["period", "articles sent in with a political word", "reached the front page", "other articles sent in", "reached the front page "],
                  [[n, f'{sum(S[m]["pol"] for m in k):,}', pc(through(k, "pol")), f'{sum(S[m]["oth"] for m in k):,}', pc(through(k, "oth"))] for n, k in P], num=(1, 2, 3, 4))
    t_read = table(["what the title is about", f"of {nread} read"], [[esc(n), str(read[k])] for k, n in READS], num=(1,))
    cr, po = d["crowd"], d["posters"]
    full = [h for h in cr if cr[h]["months"] == 6]
    sh = lambda c: c[0] / c[1]
    cell = lambda c: f'{pc(sh(c), 1)} <span class="mut">of {c[1]:,}</span>' if c[1] else "–"
    partial = lambda h: h + ("" if h in full else f' <span class="mut">({cr[h]["months"]} month{"s" if cr[h]["months"] > 1 else ""})</span>')
    t_crowd = table(["half-year", "r/Music, all posters", "r/aww", "r/mildlyinteresting", "r/Music: front page, not political", "front page, political"],
                    [[partial(h)] + [cell(cr[h][x]) for x in ("Music", "aww", "mildlyinteresting", "fp_oth", "fp_pol")] for h in cr], num=(1, 2, 3, 4, 5))
    t_post = table(["half-year", "front-page posts", "accounts behind them", "by the ten busiest", "political, those ten", "political, everyone else",
                    "articles posted by an account named after the site"],
                   [[partial(h), f'{p["fp"]:,}', f'{p["fp_accounts"]:,}', pc(p["busy"]["fp"] / p["fp"]), pc(p["busy"]["pol"] / p["busy"]["fp"]), pc(p["rest"][0] / p["rest"][1]),
                     f'{p["busy"]["own"]["own"]} of {p["busy"]["own"]["art"]:,}'] for h, p in po.items()], num=(1, 2, 3, 4, 5, 6))
    # how much of the rise is the change in what is posted, how much is politics inside each kind
    mix = sum(kshare(Z, x) * krate(A, x) for x, _ in KINDS)
    inside = sum(kshare(A, x) * krate(Z, x) for x, _ in KINDS)
    vals = {k: v for k, v in locals().items() if k in ("mix", "inside")}
    print(json.dumps({"share": {n: round(share(k), 3) for n, k in P}, "sm": {n: round(add(k, "sm_pol") / add(k, "sm_n"), 3) for n, k in P},
                      "pics": {n: round(sum(pics[m] for m in k) / len(k), 3) for n, k in P},
                      "through": {n: (round(through(k, "pol"), 3), round(through(k, "oth"), 4)) for n, k in P},
                      "kinds": {n: [(round(kshare(k, x), 3), round(krate(k, x), 3)) for x, _ in KINDS] for n, k in P},
                      "pts": {n: round(add(k, "pts_pol") / add(k, "pts"), 3) for n, k in P}, "com": {n: round(add(k, "com_pol") / add(k, "com"), 3) for n, k in P},
                      "top1": {n: round(add(k, "top1_pol") / add(k, "top1"), 3) for n, k in P}, "days10": add(mk, "days10"), **vals}, indent=1))

    j26, d23 = share(["2026-01"]), share(["2023-12"])
    best = max(mk, key=lambda k: share([k]))
    ten = sorted({p["day"] for p in d["political"]}, key=lambda x: -sum(p["day"] == x for p in d["political"]))
    full_days = sorted(x for x in ten if sum(p["day"] == x for p in d["political"]) == 10)
    mth = lambda k: f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"
    lohi = lambda k: rng(min(share([m]) for m in k), max(share([m]) for m in k))
    pmean = lambda k: sum(pics[m] for m in k) / len(k)
    f0, f1 = full[0], full[-1]
    D, SD = d["days"], d["songs"]["days"]
    s10, s11 = SD["2025-09-10"], SD["2025-09-11"]
    after = [x for x in s10 if x["at"] > "18:30"]
    normal = sorted(v["posts"] for k, v in D.items() if k[:7] == "2025-08")
    normal = normal[len(normal) // 2]
    ns = lambda x: sum(p["kind"] == "song" for p in x)
    missed = sum(p["kind"] == "song" and p["l"] == "O" for p in after + s11)
    one = [x for x in d["songs"]["one"] if x["fp"]]
    big = sorted(one, key=lambda x: -x["score"])[:3]
    psong = sum(M[m]["fp_pol_kind"]["song"] for m in mk)
    n26 = sum(d["pairs26"].values())
    p26 = lambda f: sum(v for k, v in d["pairs26"].items() if f(k)) / n26
    busy0, busy1 = po[f0]["busy"], po[f1]["busy"]
    rng1 = lambda v, n=1: f"{100 * min(v):.{n}f}–{100 * max(v):.{n}f}%"
    o0, o1 = busy0["own"], busy1["own"]
    word = lambda n: ["none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n]
    thr = [M[m]["all_kind"]["thread"] for m in mk]
    pm = lambda x: sum(M[m]["best100"][x] for m in Z) / len(Z)
    single = [e for h in (f1,) for e in po[h]["busy"]["each"] if e["top_site"][1] >= 0.9 * e["fp"]]
    t_song = table(["posted (UTC)", "points", "title", "labeled political"],
                   [[f'{x[8:].lstrip("0")} September, {p["at"]}', f'{p["score"]:,}', esc(p["title"]), "yes" if p["l"] != "O" else "no"] for x in SD for p in SD[x]], num=(1,))
    content = f"""<title>r/Music, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/Music, in depth</h1>
<p class="lede">In December 2023, {pc(d23)} of r/Music’s front page was political. In January 2026 it was {pc(j26)}, about as much as r/pics’ {pc(pics["2026-01"])}. The politics came in through the music: nearly every one of those titles names a musician, a song or a venue. And after killings in the news, people posted songs as their comment.</p>
<div class="fig">
<div><b>{pc(share(A))} → {pc(share(Z))}</b><span>of the front page political, December 2023–July 2024 and October 2025–February 2026</span></div>
<div><b>{pc(add(A, "sm_pol") / add(A, "sm_n"))} → {pc(add(Z, "sm_pol") / add(Z, "sm_n"))}</b><span>of random submissions political, same periods</span></div>
<div><b>{pc(kshare(A, "article"))} → {pc(kshare(Z, "article"))}</b><span>of the front page links to articles, same periods</span></div>
</div>
</div>
<div class="wide">
<h2>What reached the front page</h2>
<figure>{chart1}
<figcaption>Share of each month’s front page, the ten highest-scoring posts of every UTC day, about politics, labeled from the title by gemma-4-31b, as in the site’s screening. The green line needs no model: front-page titles naming Trump or ICE. The data runs from December 2023 to February 2026. Numbered lines are the days below.</figcaption></figure>
<details><summary>Table: the front page by month</summary>{t_front}</details>
</div>
<div class="wrap">
<p><b>It rose in steps, and the peaks have news behind them.</b> Until July 2024 it ran {lohi(A)} a month. During the 2024 campaign, August to November, {pc(share(B))} of the front page was political, then {pc(share(C))} until September 2025, and {pc(share(Z))} from October 2025 to February 2026. On {" and ".join(day(x) for x in full_days)} all ten posts were. r/pics was well ahead for most of this time, {pc(pmean(B))} during the campaign, and by the last five months the two were level: {pc(pmean(Z))} for r/pics.</p>
<ol class="events">{ev_html}</ol>

<h2>It is about musicians</h2>
<p>We read {nread} of the political titles since August 2024, picked at random. All but one, an interview with Eric Idle, name a musician, a song, a venue or the music business. In {read["against"]} of them an artist, or someone near one, speaks or acts against Trump, his government, ICE or the right, or for Kamala Harris. {read["right"]} are about the other side: what the government or its supporters did or said, or artists who sided with them. {read["law"]} are about tickets, tax and the law, {read["song"]} are protest songs, and {read["other"]} are other politics.</p>
<p>The subject moved with the news. In the campaign it was endorsements and songs played at rallies. From October 2025 it was ICE ({th(Z, "ICE and immigration")} titles, from {th(C, "ICE and immigration")} in the ten months before), the Super Bowl halftime show and the Kennedy Center.</p>
<details><summary>Table: what the {nread} titles are about</summary>{t_read}</details>
<details><summary>Table: what political titles name, by period</summary>{t_theme}</details>

<h2>When the song is the comment</h2>
<p><b>On 10 September 2025 Charlie Kirk was shot dead, and r/Music’s front page filled with songs that read as comments on it.</b> Of that day’s ten highest-scoring posts, {word(ns(s10))} are songs, all posted that evening: “Ironic”, “Protect Ya Neck” twice, “Hey Man, Nice Shot”, “Good Riddance”, “The Day the Nazi Died”. The next day all ten were songs, led by Childish Gambino’s “This Is America” with {s11[0]["score"]:,} points. The sub took {D["2025-09-10"]["posts"]:,} and {D["2025-09-11"]["posts"]:,} posts on those two days; a usual day that summer had about {round(normal, -1)}.</p>
<p>That “This Is America” post is the highest-scoring song on the front page in the 27 months. The second and third are the same song again: {big[1]["score"]:,} points on {day(big[1]["day"])}, the day after federal agents killed Alex Pretti in Minneapolis, and {big[2]["score"]:,} on {day(big[2]["day"])}, the day after an ICE agent killed Renee Good there. It was also on the front page the day after the 2024 election.</p>
<p>Titles like these hide politics from any count that reads titles. The labeler called {missed} of the {ns(after) + ns(s11)} songs of those two days not political, because nothing in “Alanis Morissette - Ironic” says otherwise. That they were comments is our reading, from the timing and the choice of songs.</p>
<details><summary>Table: the front page on 10 and 11 September 2025</summary>{t_song}</details>

<h2>The voters pick it</h2>
<p>Of 100 random submissions a month, {pc(add(A, "sm_pol") / add(A, "sm_n"))} were political until July 2024 and {pc(add(Z, "sm_pol") / add(Z, "sm_n"))} from October 2025. On the front page it went from {pc(share(A))} to {pc(share(Z))}. Most of what is sent to r/Music is songs that few people see, so the fairer test is among links to articles: from October 2025, {pc(through(Z, "pol"))} of articles with a political word in the title reached the front page, against {pc(through(Z, "oth"))} of all other articles.</p>
<p>Once there, they do better too. In those five months political posts were {pc(share(Z))} of the front page and took {pc(add(Z, "pts_pol") / add(Z, "pts"))} of its points and {pc(add(Z, "com_pol") / add(Z, "com"))} of its comments, and {pc(add(Z, "top1_pol") / add(Z, "top1"))} of the days’ top posts were political.</p>
<details><summary>Table: articles sent in, and how many made it</summary>{t_sel}</details>
</div>
<div class="wide">
<h2>From talk to articles</h2>
<figure>{chart2}
<figcaption>What each month’s front page is made of, from the link alone: threads have no outside link, songs link to a music or video site, articles to any other site.</figcaption></figure>
<details><summary>Table: kinds of post, and how political each is</summary>{t_kind}</details>
</div>
<div class="wrap">
<p><b>Politics came with the articles, and the articles pushed out the talk.</b> In December 2023, {M["2023-12"]["fp_kind"]["thread"]} of {M["2023-12"]["fp_posts"]} front-page posts were threads: questions, opinions, talk. In September 2024, {M["2024-09"]["fp_kind"]["article"]} of {M["2024-09"]["fp_posts"]} were links to articles, and articles have been {rng(min(kshare([m], "article") for m in mk if m > "2024-09"), max(kshare([m], "article") for m in mk if m > "2024-09"))} of the front page every month since. People did not stop starting threads: {min(thr):,}–{max(thr):,} a month throughout. The votes moved. The month’s hundred best threads had a median of {M["2023-12"]["best100"]["thread"]:,.0f} points in December 2023 and {pm("thread"):,.0f} on average from October 2025; the hundred best articles went from {M["2023-12"]["best100"]["article"]:,.0f} to {pm("article"):,.0f}. Articles sent in rose too, from {M["2023-12"]["all_kind"]["article"]:,} a month to {sum(M[m]["all_kind"]["article"] for m in Z) / len(Z):,.0f}. Part of that is accounts named after publishers, posting their own stories (below); why the votes moved, the data doesn’t show.</p>
<p>Threads are almost never political ({pc(krate(mk, "thread"))} on the front page), so the move to articles alone would have lifted the political share from {pc(share(A))} to about {pc(mix)}. The rest is the articles themselves: {pc(krate(A, "article"))} of them were political until July 2024 and {pc(krate(Z, "article"))} from October 2025.</p>

<h2>Who posts it</h2>
<p><b>The front page is written by fewer people.</b> In the first half of 2024, {po[f0]["fp_accounts"]:,} accounts were behind {po[f0]["fp"]:,} front-page posts, and the ten busiest had {pc(busy0["fp"] / po[f0]["fp"])} of them. In the second half of 2025 it was {po[f1]["fp_accounts"]:,} accounts for {po[f1]["fp"]:,} posts, and the ten busiest had {pc(busy1["fp"] / po[f1]["fp"])}; {word(len(single))} of those ten linked to a single site almost every time. Those ten were {"more political than the rest, " if busy1["pol"] / busy1["fp"] > po[f1]["rest"][0] / po[f1]["rest"][1] + 0.03 else "about as political as the rest, "}{pc(busy1["pol"] / busy1["fp"])} of their posts against {pc(po[f1]["rest"][0] / po[f1]["rest"][1])}, but {po[f1]["rest"][0]} of the {po[f1]["pol"]} political posts came from other accounts.</p>
<p><b>A quarter of the articles are posted under the publisher’s name.</b> In the first half of 2024, {pc(o0["own"] / o0["art"])} of front-page articles were posted by an account named after the site it linked to. In the second half of 2025 it was {pc(o1["own"] / o1["art"])}, {o1["own"]} posts from {o1["accounts"]} such accounts: {", ".join(esc(NAMED[s]) for s, _ in o1["sites"][:6])} and others. {pc(o1["own_pol"] / o1["own"])} of those were political, against {pc((o1["art_pol"] - o1["own_pol"]) / (o1["art"] - o1["own"]))} of the articles everyone else posted. We match the names; we can’t check who runs the accounts.</p>
<details><summary>Table: accounts behind the front page</summary>{t_post}</details>
<p><b>The sub’s posters did not turn political; the ones who reach the front page with politics are another matter.</b> Of everyone who posted in r/Music in a half-year, {rng1([sh(cr[h]["Music"]) for h in full])} also posted in one of nine political subs, about the same as r/mildlyinteresting’s posters ({rng1([sh(cr[h]["mildlyinteresting"]) for h in full])}). Among the accounts behind political front-page posts it was {rng1([sh(cr[h]["fp_pol"]) for h in full], 0)}, and among those behind the rest of the front page {rng1([sh(cr[h]["fp_oth"]) for h in full], 0)}. In the second half of 2025, {po[f1]["accounts"]} accounts were behind {po[f1]["pol"]} political front-page posts.</p>
<details><summary>Table: posters who also post in political subs</summary>{t_crowd}</details>

<h2>What the moderators said</h2>
<p>We don’t know. The data behind this page has no marks for removed posts, pinned posts or moderators’ posts, and we could not read the sub’s rules: Reddit refuses automated requests, and the copies we found did not load. So this page can’t say whether r/Music has a rule on politics, or what is taken down.</p>

<h2>How this was measured</h2>
<p>Every r/Music post from December 2023 to February 2026, {d["posts"]:,} of them, from a public copy of the Arctic Shift archive, whose own service was down. All {add(mk, "fp_n"):,} front-page titles were labeled by gemma-4-31b on a home server. We read a random {60 + 110} of its labels: of 60 titles it called political, 53 plainly are, 6 are protest songs and 1 is borderline; of 110 it called not political since December 2024, 2 are political and 2 are postings of a protest song it counts elsewhere. The random submissions were labeled by the smaller gemma-4-26b-a4b. On the front page the two agree on political or not for {pc(p26(lambda k: k[0] == k[1]), 1)} of titles, and call {pc(p26(lambda k: k[1] == "1"), 1)} and {pc(p26(lambda k: k[0] == "1"), 1)} of them political.</p>
<p>Limits: the data starts in December 2023, so “before” is eight months, not the sub’s history. It ends in February 2026, at the height of the rise, and can’t say whether it lasted. Scores on 1–5 January 2024 were recorded too early to rank those days well. Songs posted as comments are mostly missed, as above. The sides our labeler gives are not reported, because its check found them unreliable where a side is rare. We count accounts and don’t name them.</p>

<h2>Honest name</h2>
<p class="verdict">r/Music: music news, and what musicians think of Trump.</p>
<p class="mut">Data: Arctic Shift, through the open-index/arctic copy. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "music")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
