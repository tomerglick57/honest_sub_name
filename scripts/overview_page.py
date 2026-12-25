"""Build the overview page from data/out/overview.json (scripts/overview_series.py):
data/out/overview.html bare, docs/overview.html on the site. Charts and tables:
honest_sub/deep_page.py; the scatter and the month grid are drawn here.

Usage: python3 scripts/overview_page.py
"""
import json, math, pathlib, statistics, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, rng, table
from honest_sub.site import publish

SRC = pathlib.Path("data/out/overview.json")
OUT = pathlib.Path("data/out/overview.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
mth = lambda k: f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"
RISE = 0.10  # overview_series.RISE
WORDS = ["none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen"]
word = lambda n: WORDS[n] if n < len(WORDS) else str(n)
KIND = {"general": "general or one subject", "reaction": "reaction", "topical": "politics or a country"}
LINK = {"pics": "pics_monitor.html", "videos": "videos.html", "technology": "technology.html", "Music": "music.html",
        "me_irl": "me_irl.html", "memes": "memes.html"}
# where a label on the scatter goes: dx, dy, anchor (hand-placed so none overlap)
PLACE = {"clevercomebacks": (9, 1, "start"), "AdviceAnimals": (-9, 2, "end"), "MurderedByWords": (9, 8, "start"), "facepalm": (9, 6, "start"),
         "therewasanattempt": (9, 14, "start"), "pics": (9, -3, "start"), "Music": (9, 0, "start"), "AskReddit": (9, 2, "start"),
         "ThatsInsane": (9, 4, "start"), "stocks": (9, 2, "start"), "WhitePeopleTwitter": (-9, 4, "end")}
CSS_X = """
.dot{stroke:var(--paper);stroke-width:1.5}
.hit{fill:transparent}
.legend i.sw{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}
.legend i.sq{display:inline-block;width:14px;height:12px;border-radius:2px;margin-right:6px;vertical-align:-1px;background:var(--s1)}
.cause td:first-child,.cause th.n{white-space:nowrap}
.cause td:nth-child(2){min-width:200px}
@media (max-width:600px){.cause td:nth-child(2){min-width:150px}.cause td,.cause th{padding-inline:5px}}
"""
# the month grid's steps: from, opacity of one hue
STEPS = [(0, .12), (.05, .22), (.10, .35), (.20, .52), (.40, .75), (.60, 1)]
EVENTS = [("2024-07-13", "Trump is shot at a rally in Pennsylvania; eight days later Biden drops out"), ("2024-11-05", "the election"),
          ("2025-01-20", "Trump’s inauguration"), ("2025-09-10", "Charlie Kirk is shot dead")]

# r/SipsTea's politics rule as its page showed it, from the Internet Archive's copies: day, time stamp, the rule's text
SIPS_RULE = [("15 February 2026", "20260215175411", "No Politics. Political posts and comments are not allowed on this subreddit."),
             ("1 March 2026", "20260301015326", "Non-Funny Political Posts. All political posts must have a funny or lighthearted aspect to them, no combat footage or posts that push a political statement or agenda please."),
             ("9 June 2026", "20260609004819", "Political Posts Limit. Political posts may be limited by mods, no combat footage or posts that push a serious political statement or agenda please.")]


def scatter(rows):
    W, H, L, B, T, R = 720, 560, 50, 46, 14, 14
    x = lambda v: L + (W - L - R) * v / 0.6
    y = lambda v: T + (H - T - B) * (1 - v / 0.8)
    p = []
    for i in range(0, 9, 2):
        p.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{y(i / 10):.1f}" y2="{y(i / 10):.1f}"/><text class="tk" x="{L - 6}" y="{y(i / 10) + 4:.1f}" text-anchor="end">{i * 10}%</text>')
    for i in range(0, 7, 2):
        p.append(f'<text class="tk" x="{x(i / 10):.1f}" y="{H - B + 18}" text-anchor="middle">{i * 10}%</text>')
    p.append(f'<line class="ax" x1="{L}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>'
             f'<line class="ax" x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(.6):.1f}" y2="{y(.6):.1f}" stroke-dasharray="4 4"/>'
             f'<text class="tk" x="{x(.435):.1f}" y="{y(.365):.1f}">no change</text>'
             f'<text class="tk" x="{(L + W - R) / 2}" y="{H - 6}" text-anchor="middle">political share, December 2023–February 2024</text>'
             f'<text class="tk" x="{L + 6}" y="{T + 17}">political share, December 2025–February 2026</text>')
    for r in sorted(rows, key=lambda r: r["rose"]):
        cx, cy, c = x(r["w24"]["share"]), y(r["w26"]["share"]), "--s2" if r["kind"] == "reaction" else "--s1"
        p.append(f'<circle class="dot" cx="{cx:.1f}" cy="{cy:.1f}" r="{5.5 if r["rose"] else 4}" style="fill:var({c});fill-opacity:{1 if r["rose"] else .55}"/>')
    for r in rows:
        cx, cy = x(r["w24"]["share"]), y(r["w26"]["share"])
        if r["rose"] or r["sub"] in ("WhitePeopleTwitter", "Documentaries"):
            dx, dy, a = PLACE.get(r["sub"], (9, 4, "start"))
            p.append(f'<text class="lbl" x="{cx + dx:.1f}" y="{cy + dy:.1f}" text-anchor="{a}">{esc(r["sub"])}</text>')
        p.append(f'<circle class="hit" cx="{cx:.1f}" cy="{cy:.1f}" r="9"><title>r/{esc(r["sub"])}: {pc(r["w24"]["share"], 1)} to {pc(r["w26"]["share"], 1)}</title></circle>')
    return (f'<div class="chart"><svg viewBox="0 0 {W} {H}" role="img" aria-label="Political share of {len(rows)} subs in two winters">{"".join(p)}</svg></div>'
            '<div class="legend"><span><i class="sw" style="background:var(--s1)"></i>general or one subject</span>'
            '<span><i class="sw" style="background:var(--s2)"></i>reaction subs</span></div>')


def grid(months, groups):
    label, W, row, T = 142, 720, 19, 22
    dx = (W - label - 6) / len(months)
    step = lambda v: next(o for lo, o in reversed(STEPS) if v >= lo)
    p, y = [], T
    for head, rs in groups:
        p.append(f'<text class="tk" x="0" y="{y + 13}">{esc(head)}</text>'); y += row
        for name, ms in rs:
            p.append(f'<text class="lbl" x="{label - 8}" y="{y + 13}" text-anchor="end">{esc(name)}</text>')
            for i, m in enumerate(months):
                if ms.get(m) is not None:
                    p.append(f'<rect x="{label + i * dx:.2f}" y="{y + 1}" width="{dx - 1:.2f}" height="{row - 2}" rx="1.5" style="fill:var(--s1);fill-opacity:{step(ms[m])}">'
                             f'<title>r/{esc(name)}, {mth(m)}: {pc(ms[m], 0)}</title></rect>')
            y += row
        y += 5
    for i, m in enumerate(months):
        if m.endswith("-01"):
            p.append(f'<text class="tk" x="{label + i * dx:.1f}" y="{y + 12}">{m[:4]}</text>')
    for n, (d, _) in enumerate(EVENTS, 1):
        ex = label + dx * (months.index(d[:7]) + (int(d[8:]) - 1) / 31)
        p.append(f'<line class="ev" x1="{ex:.1f}" x2="{ex:.1f}" y1="{T - 4}" y2="{y}"/><text class="evn" x="{ex:.1f}" y="{T - 8}" text-anchor="middle">{n}</text>')
    cut = [round(100 * lo) for lo, _ in STEPS]
    names = [f"under {cut[1]}%"] + [f"{a}–{b}%" for a, b in zip(cut[1:], cut[2:])] + [f"{cut[-1]}% or more"]
    return (f'<div class="chart"><svg viewBox="0 0 {W} {y + 18}" role="img" aria-label="Political share by month and sub">{"".join(p)}</svg></div>'
            '<div class="legend">' + "".join(f'<span><i class="sq" style="opacity:{o}"></i>{n}</span>' for n, (_, o) in zip(names, STEPS)) + "</div>")


def main():
    d = json.loads(SRC.read_text())
    R = {r["sub"]: r for r in d["rows"]}
    N = [r for r in d["rows"] if r["kind"] != "topical"]
    rose = sorted((r for r in N if r["rose"]), key=lambda r: -r["w26"]["share"])
    quiet = [r for r in N if r["quiet"]]
    prov = [r for r in N if r["source"] == "sorted"]
    mid = [r for r in N if not r["rose"] and not r["quiet"]]
    still = [r for r in N if not r["rose"]]
    gen, rea = [r for r in rose if r["kind"] == "general"], [r for r in rose if r["kind"] == "reaction"]
    mean = lambda rs, w: statistics.mean(r[w]["share"] for r in rs)
    total = sum(r["change"] for r in N)
    part = sum(r["change"] for r in rose) / total
    sent = lambda r, w: r[w]["sent_w"] / r[w]["sent"]

    def odds(r, w):  # reach and the standard error of its log
        a, n, c, m = r[w]["fp_w"], r[w]["sent_w"], r[w]["fp"] - r[w]["fp_w"], r[w]["sent"] - r[w]["sent_w"]
        return r[w]["reach"], math.sqrt(1 / a - 1 / n + 1 / c - 1 / m) if a else None

    def moved(r):  # +1 / -1 when the odds changed by more than chance, else 0
        (a, sa), (b, sb) = odds(r, "w24"), odds(r, "w26")
        if not sa:
            return 1 if b * math.exp(-1.96 * sb) > 1 else 0
        z = (math.log(b) - math.log(a)) / math.hypot(sa, sb)
        return 0 if abs(z) < 1.96 else 1 if z > 0 else -1
    mv = {r["sub"]: moved(r) for r in rose}
    late = lambda r: r["s26"]["share"] if r.get("s26") else None

    CAUSE = {
        "videos": "Moderators paused the no-politics rule on 18 September 2025.",
        "Music": "Articles replaced talk threads, then the articles turned political. Why the votes moved isn’t known.",
        "pics": "New, politically active posters from 2024; the regulars followed.",
        "AskReddit": "Since the week of the inauguration, political questions reach the front page several times as easily as others.",
        "technology": "Rose from October 2024; fell when “Trump” joined a list of held title words on 14 September 2025.",
        "stocks": "Waves that follow the news: tariffs, then the war with Iran and oil.",
        "facepalm": "Moderators stopped removing politics more than other posts on about 6 February 2025.",
        "PublicFreakout": "More politics sent in, and better odds for it.",
        "therewasanattempt": "More politics sent in, and better odds for it.",
        "ThatsInsane": "More politics sent in, and better odds for it, though still below other posts’.",
        "clevercomebacks": "More politics sent in, at the same odds.",
        "MurderedByWords": "More politics sent in, at the same odds.",
        "nottheonion": "More politics sent in, at the same odds.",
        "AdviceAnimals": "More politics sent in, at lower odds than before.",
    }
    want = {"PublicFreakout": 1, "therewasanattempt": 1, "ThatsInsane": 1, "clevercomebacks": 0, "MurderedByWords": 0, "nottheonion": 0, "AdviceAnimals": -1,
            "AskReddit": 1, "videos": 1, "facepalm": 1, "technology": -1}
    assert set(CAUSE) == {r["sub"] for r in rose} and all(mv[s] == v for s, v in want.items()), mv  # the sentences above, checked against the counts
    name = lambda s: f'<a href="{LINK[s]}">r/{esc(s)}</a>' if s in LINK else f"r/{esc(s)}"
    x1 = lambda v: "0" if not v else f"{v:.1f}×"
    t_cause = table(["sub", "what we know about why", "2023–24", "2024–25", "2025–26", "Mar–Aug 2026"],
                    [[name(r["sub"]), esc(CAUSE[r["sub"]]), pc(r["w24"]["share"]), pc(r["w25"]["share"]), pc(r["w26"]["share"]), pc(late(r))]
                     for r in gen + rea], num=(2, 3, 4, 5))
    t_odds = table(["sub", "titles with a political word, of all sent in: 2023–24", "2025–26", "their odds of the front page against other titles: 2023–24", "2025–26", "odds changed by more than chance"],
                   [[name(r["sub"]), pc(sent(r, "w24"), 1), pc(sent(r, "w26"), 1), x1(r["w24"]["reach"]), x1(r["w26"]["reach"]),
                     {1: "up", 0: "no", -1: "down"}[mv[r["sub"]]]] for r in gen + rea], num=(1, 2, 3, 4))
    note = lambda r: ("26b labels, to February 2026" if r["source"] == "sorted" else "from December 2023 to February 2026" if r["source"] == "mirror" else "")
    t_all = table(["sub", "kind", "2023", "2024", "2025", "2026", "change between the winters", "note"],
                  [[name(r["sub"]), KIND[r["kind"]]] + [pc(r["years"][y], 1) for y in ("2023", "2024", "2025", "2026")] + [f'{100 * r["change"]:+.1f}', note(r)]
                   for r in sorted(d["rows"], key=lambda r: -r["change"])], num=(2, 3, 4, 5, 6))

    months = sorted({m for r in rose for m in r["months"]})
    imgs = d["images"]
    extra = [("SipsTea", R["SipsTea"]["months"]), ("me_irl *", imgs["me_irl"]["months"])]
    G = [("general or one subject", [(r["sub"], r["months"]) for r in gen]), ("reaction subs", [(r["sub"], r["months"]) for r in rea]), ("rose later, or in images", extra)]
    t_month = table(["month"] + [n for _, rs in G for n, _ in rs], [[m] + [pc(ms.get(m)) for _, rs in G for _, ms in rs] for m in months], num=tuple(range(1, 17)))

    ask, fac = d["monthly"]["AskReddit"], d["monthly"]["facepalm"]
    ak, fk = sorted(ask), sorted(fac)
    aw = lambda k: ask[k]["fp_w"] / ask[k]["sent_w"]
    ao = lambda k: (ask[k]["fp"] - ask[k]["fp_w"]) / (ask[k]["sent"] - ask[k]["sent_w"])
    fw = lambda k: fac[k]["mod_w"] / fac[k]["sent_w"]
    fo = lambda k: (fac[k]["mod"] - fac[k]["mod_w"]) / (fac[k]["sent"] - fac[k]["sent_w"])
    ch_ask = line_chart("ask", ak, [{"name": "political word", "color": "--s1", "values": [aw(k) for k in ak]}, {"name": "other questions", "color": "--s2", "values": [ao(k) for k in ak]}],
                        ymax=0.012, ystep=0.003, digits=2, tick=1, right=170, events=[("2025-01-20", 1)])
    ch_fac = line_chart("fac", fk, [{"name": "political word", "color": "--s1", "values": [fw(k) for k in fk]}, {"name": "other titles", "color": "--s2", "values": [fo(k) for k in fk]}],
                        ymax=0.8, ystep=0.2, digits=0, right=150, events=[("2025-02-07", 1), ("2025-11-19", 2)])
    t_ask = table(["month", "questions sent in", "with a political word", "of those, reached the front page", "of the others"],
                  [[k, f'{ask[k]["sent"]:,}', f'{ask[k]["sent_w"]:,}', pc(aw(k), 2), pc(ao(k), 2)] for k in ak], num=(1, 2, 3, 4))
    t_fac = table(["month", "posts", "with a political word", "of those, removed by moderators", "of the others"],
                  [[k, f'{fac[k]["sent"]:,}', f'{fac[k]["sent_w"]:,}', pc(fw(k)), pc(fo(k))] for k in fk], num=(1, 2, 3, 4))
    before, after = [k for k in ak if k < "2025-01"], [k for k in ak if k >= "2025-01"]
    pool = lambda ks, a, b: sum(ask[k][a] for k in ks) / sum(ask[k][b] for k in ks)
    held = [k for k in fk if "2024-01" <= k <= "2025-01"]
    open_ = [k for k in fk if "2025-03" <= k <= "2025-08"]
    g = d["gate"]; gr = lambda w, k: g[w]["mod_" + k] / g[w][k]
    r14 = lambda s: R[s]["w26"]["share"]
    early = [r for r in rea if (r["w25"]["share"] - r["w24"]["share"]) / r["change"] >= 0.5]
    grow = [sent(r, "w26") / sent(r, "w24") for r in rose]
    base = [sent(r, "w26") / sent(r, "w24") for r in still if r["w24"]["sent_w"] >= 30]
    same = [r["sub"] for r in rose if mv[r["sub"]] == 0]
    spr = [r for r in rose if r["spring_change"] is not None]
    held_up = [r for r in spr if r["spring_change"] >= 0.10]
    faded = [r for r in spr if r["spring_change"] < 0.10]
    # removals can't explain better odds where political titles were not removed more than the others
    even = [s for s in ("PublicFreakout", "therewasanattempt")
            if all(R[s][w]["mod_w"] / R[s][w]["sent_w"] <= (R[s][w]["mod"] - R[s][w]["mod_w"]) / (R[s][w]["sent"] - R[s][w]["sent_w"]) + 0.015 for w in ("w24", "w25", "w26"))]
    assert len(even) == 2
    lst = lambda xs: ", ".join(xs[:-1]) + " and " + xs[-1]
    near = sorted((r for r in still), key=lambda r: -r["change"])[:2]
    fell = min(N, key=lambda r: r["change"])
    topical = [r for r in d["rows"] if r["kind"] == "topical"]
    t_up = sorted((r for r in topical if r["change"] >= RISE), key=lambda r: -r["change"])
    t_down = [r for r in topical if r["change"] <= -RISE]
    assert [r["sub"] for r in t_down] == ["Israel"]
    stats = {"n": len(d["rows"]), "N": len(N), "rose": len(rose), "quiet": len(quiet), "prov": len(prov), "mid": len(mid), "part": round(part, 3),
             "still": [round(mean(still, w), 4) for w in ("w24", "w25", "w26")], "rea": [round(mean(rea, w), 4) for w in ("w24", "w25", "w26")],
             "early": len(early), "grow": (round(min(grow), 2), round(max(grow), 2)), "base": (len(base), round(statistics.median(base), 2)), "mv": mv,
             "held_up": [r["sub"] for r in held_up], "faded": [(r["sub"], round(r["spring_change"], 3)) for r in faded],
             "5pt": sum(r["change"] >= .05 for r in N), "15pt": sum(r["change"] >= .15 for r in N), "near": [(r["sub"], round(r["change"], 4)) for r in near]}
    print(json.dumps(stats))
    assert f"{100 * near[0]['change']:.1f}" == f"{100 * near[1]['change']:.1f}" and 4.5 < sent(R["AdviceAnimals"], "w26") / sent(R["AdviceAnimals"], "w24") < 5.5
    fell_, sips, irl, mem = -100 * fell["change"], R["SipsTea"], imgs["me_irl"], imgs["memes"]

    # r/SipsTea around the change of its rule
    ru = d["rule"]; rc = ru["counts"]
    wk = {k: [v[0] for w, v in ru["weeks"].items() if (w < ru["change"]) == (k == "before")] for k in ("before", "after")}
    r_sent = lambda k: rc[k]["w"] / (rc[k]["w"] + rc[k]["o"])
    r_k = lambda k, w: rc[k]["k_" + w] / rc[k][w]
    r_held = lambda w: rc["queue"]["held_" + w] / rc["queue"][w]
    r_same = lambda k: ru["same_accounts"][k][0] / ru["same_accounts"][k][1]
    r_months = lambda r, k: [r["months"].get(m) for m in ("%d-%02d" % (y, n) for y in (2025, 2026) for n in range(1, 13)) if ru[k][0] <= m <= ru[k][1]]
    peers = []  # other subs under 10% before, both half-years complete
    for r in N:
        a, b = r_months(r, "before"), r_months(r, "after")
        if r["sub"] != ru["sub"] and None not in a + b and statistics.mean(a) < 0.10:
            peers.append(statistics.mean(b) - statistics.mean(a))
    assert max(wk["before"]) <= 5 and min(wk["after"]) >= 4 and statistics.mean(wk["after"]) > 9 and max(peers) < 0.05 and abs(r_k("after", "w") - r_k("after", "o")) < 0.005
    t_rule = table(["archived copy", "the rule on politics"],
                   [[f'<a href="https://web.archive.org/web/{ts}/https://www.reddit.com/r/SipsTea/">{day}</a>', esc(text)] for day, ts, text in SIPS_RULE])

    content = f"""<title>Which subs turned political</title>
<style>{CSS}{CSS_X}</style>
<div class="wrap">
<h1>Which big subs turned political</h1>
<p class="lede">Most of big Reddit did not. Of {len(N)} large subs that aren’t about politics, {len(quiet)} stayed under 4% political in every year since 2023. {word(len(rose)).capitalize()} went up by ten points or more in two years, and they account for {pc(part)} of the total rise.</p>
<div class="fig">
<div><b>{len(rose)} of {len(N)}</b><span>subs whose front page rose by ten points or more between winter 2023–24 and winter 2025–26</span></div>
<div><b>{pc(mean(rose, "w24"))} → {pc(mean(rose, "w26"))}</b><span>political, average of those {word(len(rose))}</span></div>
<div><b>{pc(mean(still, "w24"))} → {pc(mean(still, "w26"))}</b><span>average of the other {len(still)}</span></div>
</div>
</div>
<div class="wide">
<h2>Two winters, side by side</h2>
<figure>{scatter(N)}
<figcaption>Each dot is a sub: the political share of its front page, the ten highest-scoring posts of every UTC day, in December–February two years apart. Dots above the dashed line rose. The {word(len(rose))} that rose by ten points or more are named, and two high ones that didn’t. Reaction subs exist to comment on people and events, through clips, screenshots, headlines or memes. Subs about politics, the news or a country are left out.</figcaption></figure>
</div>
<div class="wrap">
<p><b>The rest hardly moved.</b> The other {len(still)} averaged {pc(mean(still, "w24"), 1)} in the first winter, {pc(mean(still, "w25"), 1)} in the second, around the inauguration, and {pc(mean(still, "w26"), 1)} in the third. The largest fall was {fell_:.1f} points, on r/{fell['sub']}. The {len(quiet)} that never reached 4% in a year are mostly about food, animals, games, hobbies, jokes and advice.</p>
<p><b>{word(len(rea)).capitalize()} of the {word(len(rose))} are reaction subs.</b> Commenting on people and events is what they are for, so politics was always near. The other {word(len(gen))} are the surprising ones: pictures, videos, music, questions, technology and stocks.</p>
<details><summary>Table: all {len(d["rows"])} subs, by year</summary>{t_all}</details>
</div>
<div class="wide">
<h2>When it happened</h2>
<figure>{grid(months, G)}
<figcaption>Political share of each month’s front page. {" ".join(f"{n}: {esc(t)}." for n, (_, t) in enumerate(EVENTS, 1))} Blank months have no data: r/Music and r/AskReddit run from December 2023 to February 2026. * r/me_irl is measured from its images, since its titles all read “me_irl”; it has no posts in July 2023.</figcaption></figure>
<details><summary>Table: the months in numbers</summary>{t_month}</details>
</div>
<div class="wrap">
<p><b>The reaction subs turned together, during the 2024 campaign and the inauguration.</b> They averaged {pc(mean(rea, "w24"))} in the first winter, {pc(mean(rea, "w25"))} in the second and {pc(mean(rea, "w26"))} in the third; {"all" if len(early) == len(rea) else word(len(early))} {word(len(rea)) if len(early) == len(rea) else ""} had made at least half of their rise by the second. r/pics moved with them. The other general subs each have their own date.</p>
<p><b>Two more rose outside this comparison.</b> r/SipsTea was at {pc(sips["w26"]["share"])} in the last winter and {pc(sips["s26"]["share"])} from March to August 2026, after its moderators dropped a no-politics rule (<a href="#sipstea">below</a>). <a href="me_irl.html">r/me_irl</a>, read from its images, went from {pc(irl["w24"]["share"])} to {pc(irl["w26"]["share"])}, and to {pc(irl["s26"]["share"])} in the same spring and summer.</p>

<h2>Why, where we know it</h2>
<p>There is no single cause. In the subs we looked into we found four kinds of change, sometimes more than one at once.</p>
</div>
<div class="wide cause">{t_cause}
<p class="mut">Political share of the front page in three winters, December to February, and in the months since.</p></div>
<div class="wrap">

<h3>1. The moderators opened or closed it</h3>
<p>This is the clearest kind, because it has a date. <a href="videos.html">r/videos</a> held a no-politics rule for over a decade; its moderators paused it in September 2025 and the front page went from {pc(R["videos"]["months"]["2025-08"])} in August to {pc(R["videos"]["months"]["2025-10"])} in October. On <a href="me_irl.html">r/me_irl</a> the rise followed the moderators’ announcements. <a href="technology.html">r/technology</a> went the other way: once titles naming Trump were held automatically, its share fell by almost half. <a href="memes.html">r/memes</a> kept its rule and stayed low, {pc(mem["w26"]["share"])} by its images last winter.</p>
<p><b>r/facepalm is a new case.</b> For all of 2024 its moderators removed about half of the posts with a political word in the title, and about one in seven of the rest. In the five weeks to 5 February 2025 it was {pc(gr("before", "w"))} against {pc(gr("before", "o"))}. From 6 February to the end of March it was {pc(gr("after", "w"))} against {pc(gr("after", "o"))}. On 7 February the moderators asked users whether to ban political posts altogether; the question scored 0. No later post by the moderators in our data says what they decided. The front page had already reached {pc(R["facepalm"]["months"]["2025-01"])} in January, and then ran at {rng(min(R["facepalm"]["months"][m] for m in open_), max(R["facepalm"]["months"][m] for m in open_))} from March to August.</p>
</div>
<div class="wide">
<figure>{ch_fac}
<figcaption>r/facepalm: share of each month’s posts removed by moderators, for titles with a political word and for all others. 1: the moderators ask about banning politics. 2: they announce a new rule against bots. By then the sub was shrinking, from {fac["2025-08"]["sent"]:,} posts in August 2025 to {fac["2025-12"]["sent"]:,} in December, so its last months rest on few posts.</figcaption></figure>
<details><summary>Table: r/facepalm by month</summary>{t_fac}</details>
</div>
<div class="wrap">
<p id="sipstea"><b>On r/SipsTea the rule itself was rewritten.</b> It is a sub for memes and funny clips, and until February 2026 politics was banned. Copies of its page in the Internet Archive show the change:</p>
{t_rule}
<p>The last copy we read, from 24 December 2026, still has the third wording. The front page changed right after the rule. From September to February it had {min(wk["before"])} to {max(wk["before"])} political posts a week out of 70; from the week of 2 March to the end of September it had {min(wk["after"])} to {max(wk["after"])}, about {statistics.mean(wk["after"]):.0f} on average. On 26 February a user’s post had already noted that the no-politics rule was taken out, and asked whether the moderators had changed. We found no announcement by the moderators, so we don’t know their reasons.</p>
<p>More politics was sent in, and it did better. Between the two half-years, titles with a political word went from {pc(r_sent("before"), 1)} to {pc(r_sent("after"), 1)} of all posts. Before, {pc(r_k("before", "w"))} of them passed 1,000 points, against {pc(r_k("before", "o"))} of other posts; after, it was {pc(r_k("after", "w"))} for both. It wasn’t only new people: among the {ru["accounts"]} accounts that made the front page in both half-years, the political part of their posts there went from {pc(r_same("before"))} to {pc(r_same("after"))}. And it wasn’t only the news: of {len(peers)} other subs that were under 10% before, the largest rise over the same months was {100 * max(peers):.0f} points.</p>
<p>On 19 June the moderators announced that every new post would wait for their approval. The front page stayed at {rng(*(f(R["SipsTea"]["months"][m] for m in ("2026-07", "2026-08", "2026-09")) for f in (min, max)))} political from July to September.</p>
<h3>2. New people came</h3>
<p>On <a href="pics_monitor.html">r/pics</a> the change of 2024 came with posters who are active in political subs, and the regulars followed them. Posters like that reached r/videos in 2024 too, but its front page didn’t follow until the rule was paused.</p>

<h3>3. The odds changed</h3>
<p><b>On r/AskReddit, political questions were ordinary until the inauguration.</b> Through December 2024, {pc(pool(before, "fp_w", "sent_w"), 2)} of questions with a political word reached the front page, no better than the {pc((sum(ask[k]["fp"] - ask[k]["fp_w"] for k in before)) / sum(ask[k]["sent"] - ask[k]["sent_w"] for k in before), 2)} of all others. The change starts in the week of 20 January 2025, and from then on it was {pc(pool([k for k in after if k > "2025-01"], "fp_w", "sent_w"), 2)} against {pc((sum(ask[k]["fp"] - ask[k]["fp_w"] for k in after if k > "2025-01")) / sum(ask[k]["sent"] - ask[k]["sent_w"] for k in after if k > "2025-01"), 2)}. Voters may have started to lift them, the moderators may have stopped removing them, or Reddit may have begun to show them more. This sub’s data has no marks for removed posts, so we can’t tell which.</p>
</div>
<div class="wide">
<figure>{ch_ask}
<figcaption>r/AskReddit: of the questions sent in each month, the share that reached the front page. 1: Trump’s inauguration.</figcaption></figure>
<details><summary>Table: r/AskReddit by month</summary>{t_ask}</details>
</div>
<div class="wrap">
<p>The odds of political titles also rose on r/PublicFreakout, r/therewasanattempt and r/ThatsInsane, and on <a href="music.html">r/Music</a>, where articles also pushed out the talk. On r/PublicFreakout and r/therewasanattempt it wasn’t the removals: in all three winters moderators took down political titles no more often than others.</p>

<h3>4. More of it was sent in</h3>
<p><b>On r/clevercomebacks, r/MurderedByWords and r/nottheonion we see no change in the odds.</b> Against other posts, a political title did about as well in the last winter as in the first. But they were {sent(R["nottheonion"], "w26") / sent(R["nottheonion"], "w24"):.0f} to {sent(R["clevercomebacks"], "w26") / sent(R["clevercomebacks"], "w24"):.0f} times as large a share of what was sent in. On r/AdviceAnimals the odds fell and the share still rose fivefold.</p>
<p>All {word(len(rose))} were sent more politics: titles with a political word became {min(grow):.1f} to {max(grow):.0f} times as large a share of their posts. In the other subs with enough such titles to compare, that share grew in {sum(x > 1 for x in base)} of {len(base)}, typically {statistics.median(base):.1f} times.</p>
<details><summary>Table: what was sent in, and its odds</summary>{t_odds}</details>

<h2>Did it last?</h2>
<p>Mostly. For {word(len(spr))} of the {word(len(rose))} we also have March–August 2026, to compare with March–August 2023. {word(len(held_up)).capitalize()} are still up by ten points or more. {lst(["r/" + r["sub"] for r in faded])} are up by less, {lst([f"{100 * r['spring_change']:.0f}" for r in faded])} points. r/stocks comes and goes with the news: {pc(R["stocks"]["months"]["2025-04"])} in April 2025, over tariffs, {pc(R["stocks"]["months"]["2025-11"])} by November, {pc(R["stocks"]["months"]["2026-03"])} in March 2026, {pc(R["stocks"]["months"]["2026-07"])} in July. r/Music and r/AskReddit end in February 2026, near their peak.</p>

<h2>Subs about politics or a country</h2>
<p>{word(len(topical)).capitalize()} more are political by subject, so a high share is no finding. {word(len(t_up)).capitalize()} of them still rose by ten points or more between the same winters: {lst([f'r/{r["sub"]} from {pc(r["w24"]["share"])} to {pc(r["w26"]["share"])}' for r in t_up])}. {lst([f'r/{r["sub"]}' for r in t_down]) if len(t_down) > 1 else 'r/' + t_down[0]['sub']} fell, from {pc(t_down[0]["w24"]["share"])} in the first winter of the Gaza war to {pc(t_down[0]["w26"]["share"])}. All {word(len(topical))} are in the table of all subs above.</p>

<h2>How this was measured</h2>
<p>Every front-page title was labeled political or not by a model, the same way for every sub: gemma-4-31b, or a mix of it and TypeSafe Jev for part of the subs. December to February is used because it is the one season every sub has in both years. The Reddit archive we use has been down since 21 December 2026, so for {len([r for r in d["rows"] if r["source"] != "full"])} subs we only have December 2023 to February 2026, and {len(prov)} of those were checked with a smaller model, enough to see that they are quiet.</p>
<p>A “political word” is a fixed list of politicians, parties and institutions, with no model involved. It finds only titles that name them, so it says less on subs of screenshots. “Odds” is how often those titles reach the front page, divided by how often the others do; a removed post can’t reach it, so removals lower the odds.</p>
<p>Limits:</p>
<ul>
<li>Ten points is a line we chose. At five points it would be {stats["5pt"]} subs, at fifteen {stats["15pt"]}. r/stocks, r/technology and r/ThatsInsane are just above it and {lst(["r/" + r["sub"] for r in near])} just below, both at {100 * near[0]['change']:.1f}; the data can’t say for sure which side of the line those five are on.</li>
<li>These are not Reddit’s {len(d["rows"])} largest subs in order. They are large subs with enough posts for a daily top ten, chosen over several rounds, and subs that are political by charter were mostly left out.</li>
<li>Titles miss politics in images and songs. r/memes reads {pc(R["memes"]["w26"]["share"])} by its titles and {pc(mem["w26"]["share"])} by its images, so other image subs may be undercounted too.</li>
<li>r/videos’ own page was labeled by a smaller model over its whole history and reads a few points lower than here.</li>
<li>Each winter has its own news. The last one had the killings by federal agents in Minneapolis and the release of the Epstein files.</li>
<li>For the causes, r/pics, r/videos, r/technology, r/Music, r/memes and r/me_irl have a page of their own, and r/SipsTea’s is told in full above. For the rest we checked what was sent in, its odds, removals and moderators’ posts, and nothing deeper.</li>
</ul>

<h2>In one line</h2>
<p class="verdict">Most big subs didn’t turn political. {word(len(rose)).capitalize()} did, and not for one reason.</p>
<p class="mut">Data: Arctic Shift, partly through the open-index/arctic copy; r/SipsTea’s rules from the Internet Archive. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "overview")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
