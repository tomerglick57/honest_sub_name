"""Build the r/technology deep-dive page from data/out/deep/technology.json
(scripts/word_filter.py technology): data/out/technology.html bare,
docs/technology.html on the site. Charts and tables: honest_sub/deep_page.py.

Usage: python3 scripts/technology_page.py
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, rng, span_chart, table
from honest_sub.late import BOT, late_rates
from honest_sub.site import publish

SRC = pathlib.Path("data/out/deep/technology.json")
RULES = pathlib.Path("data/out/sidebar_rules.json")
OUT = pathlib.Path("data/out/technology.html")
GROUPS = [("People and politics", ["Musk", "Zuckerberg", "Biden", "Trump", "GOP", "Russia", "Ukraine", "Nazi",
                                   "Kirk", "Hegseth", "Israel", "ICE", "Epstein", "Gates"]),
          ("Platforms", ["Twitter", "Spotify", "Bluesky"]),
          ("Crypto", ["crypto", "Bitcoin", "metaverse", "NFT"]),
          ("Other", ["want"])]
# titles held for letters inside a word, quoted on the page (ids checked against the data)
SHOW = {"elon": ["Reddit finally takes its API war where it belongs: to AI companies",
                 "Meta Drops 2,000 Content Moderators in Barcelona as It Scales Back Global Oversight",
                 "Here’s why teens don’t belong on dating apps"],
        "ice": ["New device lets blind football fans track ball with their fingers",
                "Apple releases iOS 26.3 with updates that mainly benefit non-Apple devices"],
        "gates": ["Germany investigates alleged sex assault using robot",
                  "UK investigates TikTok over child safety measures"]}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
day = lambda ts: f"{int(ts[8:10])} {MONTHS[int(ts[5:7]) - 1]} {ts[:4]}"
mname = lambda k: f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"


def main():
    d = json.loads(SRC.read_text())
    M = {m["month"]: m for m in d["months"]}
    mk = list(M)
    row = {r["word"]: r for r in d["words"]}
    ins = {r["letters"]: r for r in d["inside"]}
    site = {r["site"]: r for r in d["sites"]}
    ex, exa = d["explained"]["since"], d["explained"]["all"]
    B, A = d["before"], d["after"]
    add = lambda ks, key, f: sum(M[k][key][f] for k in ks)
    fp = lambda ks, key: sum(M[k][key] for k in ks)
    rngm = lambda a, b: [k for k in mk if a <= k <= b]
    first = lambda w, i=0: row[w]["periods"][i]
    for k, titles in SHOW.items():  # a quoted title must be one the data says was held
        have = {e["title"] for e in ins[k]["examples"]}
        assert all(t in have for t in titles), [t for t in titles if t not in have]

    # the switches, from the data; each is the first or last held title of the word that moved
    ev = [(first("Musk")["to"], "Musk, Twitter and Zuckerberg come off; Trump, Russia, Ukraine and Biden follow by 7 February"),
          (first("Musk", 1)["from"], "Musk, Bitcoin, Twitter and crypto go back on, within four days"),
          (first("Trump", 1)["from"], "Trump and Kirk go on, four days after Charlie Kirk was killed"),
          (first("ICE")["from"], "ICE and Epstein go on")]
    marks = [(ts[:10], n) for n, (ts, _) in enumerate(ev, 1)]
    ev_html = "".join(f'<li><div class="d">{n}. {day(ts)}</div>{esc(t)}.</li>' for n, (ts, t) in enumerate(ev, 1))

    spans = lambda ps: [(p["from"] if p["up_before"] else d["start"][:8] + "01", p["to"], p["open"]) for p in ps]  # already on: from the edge
    groups = [(h, [(w, spans(row[w]["periods"])) for w in ws]) for h, ws in GROUPS]
    groups.append(("Sites", [(s, spans(site[s]["periods"])) for s in site]))
    assert {w for _, ws in GROUPS for w in ws} == {r["word"] for r in d["words"] if r["listed"]}
    chart_list = span_chart(rngm(d["start"][:7], mk[-1]), groups, events=marks)

    share = lambda k, key: M[k][key] / M[k]["fp_posts"] if M[k]["fp_posts"] else None
    chart_fp = line_chart("fp", mk, [
        {"name": "political", "color": "--s1", "values": [M[k]["fp_pol"] / M[k]["fp_n"] if M[k]["fp_n"] else None for k in mk]},
        {"name": "naming Trump", "color": "--s2", "values": [share(k, "fp_a") for k in mk]},
        {"name": "naming Musk", "color": "--s3", "values": [share(k, "fp_b") for k in mk]}],
        ymax=0.8, ystep=0.2, events=marks, right=152)

    def when(p):
        return (f'{p["from"][:10]} to ' if p["up_before"] else "already on in July 2023, to ") + (f'now <span class="mut">(last held {p["to"][:10]})</span>' if p["open"] else p["to"][:10])
    up = lambda f: f'{f["up"]:,} of {f["n"]:,}' if f["n"] else "–"
    t_words = table(["word", "on the list", "stayed up while on it", "stayed up while off it"],
                    [[esc(w), "<br>".join(when(p) for p in row[w]["periods"]), up(row[w]["on"]),
                      up(row[w]["off"]) + (f' <span class="mut">({pc(row[w]["off"]["up"] / row[w]["off"]["n"])})</span>' if row[w]["off"]["n"] else "")]
                     for _, ws in GROUPS for w in ws]
                    + [[esc(s), "<br>".join(when(p) for p in r["periods"]), f'{r["since"]["up"]} of {r["since"]["n"]} <span class="mut">since 15 September 2025</span>', "–"]
                       for s, r in site.items()], num=(2, 3))
    comp = [r for r in d["words"] if r["compare"]]
    t_comp = table(["word", "titles", "stayed up", "held automatically"],
                   [[esc(r["word"]), f'{r["all"]["n"]:,}', pc(r["all"]["up"] / r["all"]["n"]), f'{r["all"]["held"]:,}'] for r in comp], num=(1, 2, 3))
    t_front = table(["month", "political", "political, not naming Trump", "naming Trump", "naming Musk", "submitted naming Trump: stayed up", "naming Musk: stayed up"],
                    [[k, pc(M[k]["fp_pol"] / M[k]["fp_n"]), pc(M[k]["fp_pol_not_a"] / M[k]["fp_n"]), str(M[k]["fp_a"]), str(M[k]["fp_b"]),
                      up(M[k]["a"]), up(M[k]["b"])] for k in mk], num=(1, 2, 3, 4, 5, 6))
    years = sorted({k[:4] for k in mk})
    Yk = {y: [k for k in mk if k[:4] == y and k > d["start"][:7]] for y in years}
    t_year = table(["year", "posts", "with a listed word", "of those, stayed up", "without one, stayed up", "without one, held automatically"],
                   [[y + (" from August" if y == years[0] else ""), f'{add(Yk[y], "all", "n"):,}', f'{add(Yk[y], "all", "n") - add(Yk[y], "off", "n"):,}',
                     f'{add(Yk[y], "all", "up") - add(Yk[y], "off", "up"):,}',
                     pc(add(Yk[y], "off", "up") / add(Yk[y], "off", "n")), f'{add(Yk[y], "off", "held"):,}'] for y in years], num=(1, 2, 3, 4, 5))

    off_m, on_m, hand = rngm("2024-02", "2024-04"), rngm("2024-06", mk[-1]), rngm("2023-01", "2023-06")
    rank = 1 + sum(f["score"] > max(o["score"] for o in d["misspelt"]) for f in d["front_after"])
    lb, ls = d["links_before"], d["links_since"]
    pres = d["pres"]
    p_b = [pres[k]["n"] for k in rngm("2025-01", "2025-08")]
    p_a = [pres[k]["n"] for k in rngm("2025-11", mk[-1])]
    odd = [o for o in d["misspelt"] if o["up"]]
    top_odd = max(odd, key=lambda o: o["score"])
    top_link = d["links_top"][0]
    rules = json.loads(RULES.read_text())["technology"]
    n_rules = sum(v["copies"] for v in rules)
    has = lambda s: [v for v in rules if any(s in x for x in v["lines"])]
    assert len(has("sufficiently within the context of technology")) == len(rules)
    assert all(has(s) == rules[:len(has(s))] and has(s)[-1]["last"] == "20250511" for s in ("configuration may be viewed here", "removal reason flair"))
    hit = lambda s: next(t for t in d["links_top"] if t["title"].startswith(s))
    cbs = hit("CBS Cuts President")
    j26 = M["2026-01"]
    ice, elon, gates = ins["ice"], ins["elon"], ins["gates"]
    ice_p = ice["periods"][0]
    ice_w = [w for w, _ in ice["words"]]
    sub_b, sub_a = rngm(*d["before_m"]), rngm(*d["after_m"])
    per = lambda ks, key: add(ks, key, "n") / len(ks)
    q = lambda t: f"“{esc(t)}”"
    s_b, s_a = B["pol"] / B["n"], A["pol"] / A["n"]
    n_b, n_a = B["pol_not_a"] / B["n"], A["pol_not_a"] / A["n"]
    vis = fp(on_m, "fp_b_up")

    gone = late_rates("technology")
    content = f"""<title>r/technology, in depth</title>
<style>{CSS}</style>
<div class="wrap">
<h1>r/technology, in depth</h1>
<p class="lede">r/technology has a list of words. A post with one of them in its title is held by an automatic filter, and almost none is let through: “Musk” since May 2024, “Trump” since 14 September 2025, and “Israel”, “Epstein”, “Bluesky”, “crypto” and, for some reason, “want”. We found no announcement of it. The list on this page is worked out from what happened to {d["posts"]:,} posts.</p>
<div class="fig">
<div><b>{ex["on"]["up"]} of {ex["on"]["n"]:,}</b><span>posts matching the list stayed up since 15 September 2025; of all others, {pc(ex["off"]["up"] / ex["off"]["n"])}</span></div>
<div><b>{pc(ex["held_on"] / ex["held"])}</b><span>of the {ex["held"]:,} posts the automatic filter held since then match the list</span></div>
<div><b>{pc(s_b)} → {pc(s_a)}</b><span>of the front page political, January–August 2025 and November 2025–August 2026</span></div>
</div>
</div>
<div class="wide">
<h2>The list, read from the outside</h2>
<figure>{chart_list}
<figcaption>When each word was on the list. A bar starts and ends at the first and last held title; a pale end means no title with the word has stayed up since, so nothing shows it coming off. The archive can show this only from 11 July 2023: words held from the left edge were already on the list. Numbered lines are the days several words moved together.</figcaption></figure>
</div>
<div class="wrap">
<ol class="events">{ev_html}</ol>
<p>The archive marks a post that Reddit’s AutoModerator tool held and no moderator approved. For each word we took the titles that contain it and no other listed word, in order, and looked for the moment they stop staying up. For most words it is a clean switch. The last “Trump” title to stay up before the change was posted on 14 September 2025 at 06:26 UTC. Of the {d["a_since"]["n"]:,} posted from the 15th on, {d["a_since"]["held"]:,} were held, {d["a_since"]["other"]:,} were removed another way or deleted by the poster, and {d["a_since"]["up"]} stayed up. For “Musk”, {d["b_since"]["up"]} of {d["b_since"]["n"]:,} have stayed up since 12 May 2024.</p>
<p>It is a list of words, not a ban on politics. Titles naming the White House, Congress, Republicans, Democrats, Vance or DOGE were hardly ever held. The name alone decides it: “Israel” titles stayed up until 6 November 2025, and only {row["Israel"]["on"]["up"]} of {row["Israel"]["on"]["n"]} has since.</p>
<details><summary>Table: every word found on the list</summary>{t_words}</details>
<details><summary>Table: words that were never on it, for comparison</summary>{t_comp}</details>

<h2>It matches letters, not meaning</h2>
<p><b>“ICE” also caught prices, devices and the police.</b> When the immigration agency’s name went on the list on 1 February 2026, so did every word with those three letters in it. Until {day(ice_p["to"])}, {ice["on"]["n"]} titles had “ice” inside a longer word and no listed word, and only {ice["on"]["up"]} stayed up. The words that sank them: {", ".join(esc(w) for w in ice_w[:9])}. Two of the held titles: {q(SHOW["ice"][0])} and {q(SHOW["ice"][1])}. Then “ICE” came off the list, and “price” and “device” with it.</p>
<p><b>“Elon” is in “belongs”.</b> While Musk’s first name has been on the list, {elon["on"]["n"]} titles had “elon” inside another word, and {"none" if not elon["on"]["up"] else elon["on"]["up"]} stayed up: b<b>elon</b>gs, f<b>elon</b>y, Barc<b>elon</b>a, Sentin<b>elOn</b>e, Ex<b>elon</b>. Held titles include {q(SHOW["elon"][0])}, {q(SHOW["elon"][1])} and {q(SHOW["elon"][2])}.</p>
<p><b>“Gates” is in “investigates”.</b> Since Bill Gates’s name went on the list in February 2026, {gates["on"]["n"]} titles had it inside another word and {"none" if not gates["on"]["up"] else gates["on"]["up"]} stayed up, among them {q(SHOW["gates"][0])} and {q(SHOW["gates"][1])}.</p>
<p>“Want” is the exception: only the exact word is caught. {row["want"]["on"]["up"]} of {row["want"]["on"]["n"]:,} titles with “want” stayed up since July 2023, against {pc(row["wants"]["all"]["up"] / row["wants"]["all"]["n"])} of titles with “wants”. We could not find out why it is there.</p>
</div>
<div class="wide">
<h2>What it did to the front page</h2>
<figure>{chart_fp}
<figcaption>Share of each month’s front page, the ten highest-scoring posts of every UTC day, removed posts included. Political: labeled from the title by gemma-4-31b, as in the site’s screening. The other two lines need no model: titles containing the name. Numbered lines as above.</figcaption></figure>
<details><summary>Table: the front page and the two names, by month</summary>{t_front}</details>
</div>
<div class="wrap">
<p><b>Musk shows what the list does, because he went off it and came back.</b> In February to April 2024, the three full months with his name off the list, {fp(off_m, "fp_b")} of {fp(off_m, "fp_posts")} front-page titles named him. In the {len(on_m)} months since it returned, {fp(on_m, "fp_b")} of {fp(on_m, "fp_posts"):,} have, and only {vis} of those stayed up. People kept submitting: {add(on_m, "b", "n"):,} titles naming him in that time. In the first half of 2023 few got through either: {add(hand, "b", "up")} of {add(hand, "b", "n")} stayed up, against {pc(add(hand, "rest", "up") / add(hand, "rest", "n"))} of titles naming neither him nor Trump. The archive can’t say whether that was the same list.</p>
<p><b>Trump’s name was a fifth of the front page.</b> From January to August 2025, {pc(B["a"] / B["n"])} of front-page titles named him, and {pc(s_b)} of the front page was political. From November 2025 to August 2026 it was {A["a"]} titles of {A["n"]:,}, and {pc(s_a)} political. Political titles that don’t name him did not move: {pc(n_b, 1)} before, {pc(n_a, 1)} after. So the whole drop is titles with his name. Fewer were submitted, too: {per(sub_b, "a"):.0f} a month before, {per(sub_a, "a"):.0f} after.</p>

<h2>What gets through</h2>
<p><b>“The President”.</b> Many links name Trump in their address while the title on Reddit does not. In January–August 2025, {lb["pres_up"]} of the {lb["up"]} that stayed up said “president” instead. Since the filter, {ls["pres_up"]} of {ls["up"]} do. Across the sub, titles that say “president” without his name went from {min(p_b)}–{max(p_b)} a month to {pres["2025-10"]["n"]} in October 2025, and {min(p_a)}–{max(p_a)} a month since. The highest-scoring of those links is titled {q(top_link["title"])} ({top_link["score"]:,} points); another is {q(cbs["title"].split(" | ")[0])} ({cbs["score"]:,}).</p>
<p><b>“El0n Msk”.</b> On 30 January 2026 a Guardian story went up as {q(top_odd["title"])}. It scored {top_odd["score"]:,}, the number {rank} political post on the front page from November 2025 on. It is one of {len(odd)} titles we found with a listed name deliberately misspelt, and {"all" if len(odd) == len(d["misspelt"]) else f'{len(odd)} of {len(d["misspelt"])}'} stayed up.</p>
<p><b>And a few with his name.</b> {len(d["a_up_since"])} titles naming Trump have stayed up since 15 September 2025. The biggest, in February 2026, scored {max(u["score"] for u in d["a_up_since"]):,}. The archive doesn’t say how they passed; a moderator approving them is the likeliest way.</p>

<h2>What the moderators said</h2>
<p>Nothing that the archive shows. It holds {len(d["mods"])} posts from January 2023 on that the moderators pinned or marked as theirs: AMAs, their adverts, and three help threads. None mentions a word list. We could not read the moderators’ comments, so an explanation may exist there, and a web search found no report of the current list.</p>
<p><b>The written rules don’t mention it either.</b> We read the ones beside the sub’s page in {n_rules} copies, one a month from January 2023 to August 2026. All allow politics that is “sufficiently within the context of technology”. None says that a word in the title can get a post held.</p>
<p><b>Two lines about removals disappeared in May 2025.</b> Until then the rules said “Our /u/AutoModerator configuration may be viewed here”, and that “Removed posts will either be given a removal reason flair and/or comment response”. Both were there <a href="https://web.archive.org/web/20250511050658/https://old.reddit.com/r/technology/">on 11 May 2025</a> and gone <a href="https://web.archive.org/web/20250602111654/https://old.reddit.com/r/technology/">by 2 June</a>. The first had linked to the same album of pictures since at least January 2023. We could open only its first page. It shows an old version of the filter’s settings, from when moderators had to send the bot a message to load a change.</p>
<p>The sub has been here before. In April 2014 <a href="https://dailydot.com/news/reddit-technology-banned-words">the Daily Dot reported</a> that r/technology was silently deleting posts by title words, after a user worked out the list by searching for what was missing. “We don’t have enough active mods,” a moderator told the paper. “So we’re stuck using a bot.” <a href="https://www.csoonline.com/article/546564/microsoft-subnet-reddit-penalizes-technology-subreddit-for-censoring-headlines-about-spying-nsa.html">The published list</a> had “NSA”, “Obama”, “White House”, “Net Neutrality” and “Bitcoin”. On 17 April 2014 <a href="https://dailydot.com/news/reddit-censorship-technology-drama-default/">Reddit took r/technology off its list of default subs</a>; a spokeswoman said the moderation team had “lost focus of what they were there to do: moderate effectively”. Nothing in the archive connects that list to today’s.</p>

<h2>What else gets removed</h2>
<p>Less and less, as far as the archive’s marks go. Of posts that don’t match the list, {pc(add(Yk["2023"], "off", "up") / add(Yk["2023"], "off", "n"))} stayed up in August–December 2023 and {pc(add(Yk["2026"], "off", "up") / add(Yk["2026"], "off", "n"))} in 2026. The automatic filter holds almost nothing else: {ex["off"]["held"]} of {ex["off"]["n"]:,} posts since 15 September 2025. The marks miss most posts taken down hours later, but there are few of those here: {BOT} saw only {pc(gone["all"]["all_"])} of the front page go between December 2023 and February 2026.</p>
<details><summary>Table: posts by year, with and without a listed word</summary>{t_year}</details>

<h2>How this was measured</h2>
<p>Every r/technology post from January 2023 to October 2026 in the Arctic Shift archive, {d["posts"]:,} of them, with the archive’s mark for how each was removed. “Stayed up” means the archive recorded no removal or deletion. It records what happens as a post comes in, which is when the automatic filter acts; a removal by hand hours later mostly goes unrecorded. The words were found by scanning, period by period, for title words held far more often than the rest. Each word’s periods come from one fixed rule applied to its titles in order, using only titles with no other listed word.</p>
<p>Limits: this is a reconstruction, not the filter’s own settings. The archive logged automatic holds differently until 10 July 2023, which we saw in other subs too, so nothing here dates the list’s beginning. A listed word that rarely appears in titles can’t be seen, and neither can a rule that looks at anything but the title or the site. A held post a moderator approved later than the archive’s last look counts as held. Words that share a title with a listed one can’t be told apart from it. We report what was held, not why: the archive has no reasons in it. This page has no comment or poster measurements like the site’s other deep dives, because the archive’s service was down when it was made.</p>

<h2>Honest name</h2>
<p class="verdict">r/technology: technology and the politics around it, as long as the title doesn’t say Trump, Musk or Israel.</p>
<p class="mut">Data: Arctic Shift. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "technology")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
