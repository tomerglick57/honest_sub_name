"""Build the overview page from data/out/overview.json (scripts/overview_series.py),
data/out/votes.json (scripts/vote_series.py) and data/out/deep/AskReddit.json
(scripts/askreddit_series.py):
data/out/overview.html bare, docs/overview.html on the site. Charts and tables:
honest_sub/deep_page.py; the scatter and the month grid are drawn here.

Usage: python3 scripts/overview_page.py
"""
import json, math, pathlib, statistics, sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.deep_page import CSS, JS, esc, line_chart, pc, rng, table
from honest_sub.late import BOT, late_rates
from honest_sub.site import publish

SRC = pathlib.Path("data/out/overview.json")
VOTES = pathlib.Path("data/out/votes.json")
ASK = pathlib.Path("data/out/deep/AskReddit.json")
PAGES = pathlib.Path("data/out/late_pages.json")
LATE = pathlib.Path("data/out/late_removals.json")
UNSEEN = pathlib.Path("data/out/unseen.json")                      # scripts/unseen_check.py
REACT = pathlib.Path("data/out/deep/reaction.json")                # scripts/reaction_series.py
EYE = pathlib.Path("data/out/deep/reaction_read_score.json")       # scripts/reaction_read.py
QUIET = pathlib.Path("data/out/deep/quiet_read_score.json")         # scripts/quiet_read.py
GAP = pathlib.Path("data/out/archive_gap.json")                    # scripts/archive_gap.py
OUT = pathlib.Path("data/out/overview.html")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
mth = lambda k: f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"
RISE = 0.10  # overview_series.RISE
WORDS = ["none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen"]
word = lambda n: WORDS[n] if n < len(WORDS) else str(n)
KIND = {"general": "general or one subject", "reaction": "reaction", "topical": "politics or a country"}
LINK = {"pics": "pics_monitor.html", "videos": "videos.html", "technology": "technology.html", "Music": "music.html", "AskReddit": "askreddit.html",
        "PublicFreakout": "publicfreakout.html",
        **{s: "reaction.html" for s in ("therewasanattempt", "clevercomebacks", "AdviceAnimals", "nottheonion", "MurderedByWords", "facepalm", "ThatsInsane")},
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
# the written rules of thirteen of the subs that rose, from the same archive: sub, what they say on politics, the copies linked
wb = lambda sub, ts, day: f'<a style="white-space:nowrap" href="https://web.archive.org/web/{ts}/https://{"old" if sub in OLD_LAYOUT else "www"}.reddit.com/r/{sub}/">{day}</a>'
WRITTEN = [("facepalm", "“No posts about politicians being politicians” and “No posts attacking a political party or side”. Still there on 21 August 2025, gone by 15 October.",
            [("20250115174655", "15 Jan 2025"), ("20250821044745", "21 Aug 2025"), ("20251015032218", "15 Oct 2025")]),
           ("AskReddit", "Nothing. The nearest is a ban on loaded questions. The same words from January 2024 to March 2026.",
            [("20250115034840", "15 Jan 2025"), ("20250310013907", "10 Mar 2025"), ("20260311200358", "11 Mar 2026")]),
           ("PublicFreakout", "Nothing. The same words from July 2024 to August 2025.",
            [("20240715003224", "15 Jul 2024"), ("20250802000911", "2 Aug 2025")]),
           ("therewasanattempt", "No limit on political posts, though two rules take a side, against supporting “Apartheid crimes” and against “bootlicking cops”. The same words from July 2024 to July 2025. A ban on social media screenshots was still there on 30 September 2023 and gone by 15 December.",
            [("20230930073123", "30 Sep 2023"), ("20231215041628", "15 Dec 2023"), ("20250731114040", "31 Jul 2025")]),
           ("ThatsInsane", "Nothing. Small changes in September 2024 and by July 2025, none about politics.",
            [("20230902120653", "2 Sep 2023"), ("20250310190021", "10 Mar 2025"), ("20260309110239", "9 Mar 2026")]),
           ("MurderedByWords", "“No politics. Posts about politics or relating to a United States politician are not allowed.” Still there on 17 July 2024, gone by 22 August.",
            [("20230809030643", "9 Aug 2023"), ("20240717052014", "17 Jul 2024"), ("20240822100144", "22 Aug 2024")]),
           ("clevercomebacks", "No limit on politics as such. Moderators may thin out repeats, for instance when “some politician tweets something incredibly stupid”. That rule has the same words from July 2023 to March 2026.",
            [("20230714160956", "14 Jul 2023"), ("20240715225929", "15 Jul 2024"), ("20260310133310", "10 Mar 2026")]),
           ("nottheonion", "Nothing. The same two rules from January 2024 to March 2026.",
            [("20240114070639", "14 Jan 2024"), ("20260306020157", "6 Mar 2026")]),
           ("AdviceAnimals", "Nothing. The same eleven rules from July 2023 to December 2025.",
            [("20230715002118", "15 Jul 2023"), ("20240716105246", "16 Jul 2024"), ("20251222025743", "22 Dec 2025")]),
           ("stocks", "“Stay on topic”: stocks and investment, with “geopolitical or corporate events indicating risks”. Anything else can be removed. The same rules from July 2023 to March 2026.",
            [("20230711050806", "11 Jul 2023"), ("20260307023651", "7 Mar 2026")]),
           ("Music", "“Statements and actions by musicians not relevant to their musical work are not allowed.” Loosened on 30 January and 18 May 2025, and by 9 June on the older version of the page. Since 17 October it’s firmer again: “music connection required”.",
            [("20250103034042", "3 Jan 2025"), ("20250301175855", "1 Mar 2025"), ("20251101065745", "1 Nov 2025")]),
           ("technology", "Politics “must be sufficiently within the context of technology”. The same demand from January 2023 to August 2026. The list of held title words isn’t mentioned.",
            [("20230107155732", "7 Jan 2023"), ("20250602111654", "2 Jun 2025"), ("20260801131345", "1 Aug 2026")]),
           ("pics", "Nothing. The same words from August 2023 to April 2026.",
            [("20230801015358", "1 Aug 2023"), ("20250101000008", "1 Jan 2025"), ("20260401002658", "1 Apr 2026")])]
# read from the old layout's sidebar (scripts/sidebar_rules.py), so the links go there
OLD_LAYOUT = {"technology", "pics"}

FACE_POST, MBW_POST = "1ik8n8w", "1gkvp1l"  # moderators' posts of 7 February 2025 and 6 November 2024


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
        "Music": "Articles replaced talk threads, then the articles turned political. The moderators loosened a rule against off-topic statements in 2025, after a first jump; the largest came later. Why the votes moved isn’t known.",
        "pics": "New, politically active posters from 2024; the regulars followed.",
        "AskReddit": "Since the week of the inauguration, political questions reach the front page several times as easily as others. No written rule changed, and moderators still take many of them down.",
        "technology": "Rose from October 2024; fell when “Trump” joined a list of held title words on 14 September 2025.",
        "stocks": "Waves that follow the news: tariffs, then the war with Iran and oil.",
        "facepalm": "More politics sent in, and better odds for it. Moderators probably eased off a rule against political posts in February 2025; it left the written rules that autumn.",
        "PublicFreakout": "More politics sent in, and better odds for it.",
        "therewasanattempt": "More politics sent in, and better odds for it. Most of it is pictures, since a ban on screenshots was dropped in 2023.",
        "ThatsInsane": "More politics sent in, and better odds for it, though still below other posts’.",
        "clevercomebacks": "More politics sent in, at the same odds.",
        "MurderedByWords": "More politics sent in, at the same odds. A no-politics rule was dropped in summer 2024. A sub without one rose at the same time.",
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
    ch_ask = line_chart("ask", ak, [{"name": "political word", "color": "--s1", "values": [aw(k) for k in ak]}, {"name": "other questions", "color": "--s2", "values": [ao(k) for k in ak]}],
                        ymax=0.012, ystep=0.003, digits=2, tick=1, right=170, events=[("2025-01-20", 1)])
    t_ask = table(["month", "questions sent in", "with a political word", "of those, reached the front page", "of the others"],
                  [[k, f'{ask[k]["sent"]:,}', f'{ask[k]["sent_w"]:,}', pc(aw(k), 2), pc(ao(k), 2)] for k in ak], num=(1, 2, 3, 4))
    before, after = [k for k in ak if k < "2025-01"], [k for k in ak if k >= "2025-01"]
    pool = lambda ks, a, b: sum(ask[k][a] for k in ks) / sum(ask[k][b] for k in ks)
    open_ = [k for k in fk if "2025-03" <= k <= "2025-08"]
    early = [r for r in rea if (r["w25"]["share"] - r["w24"]["share"]) / r["change"] >= 0.5]
    grow = [sent(r, "w26") / sent(r, "w24") for r in rose]
    base = [sent(r, "w26") / sent(r, "w24") for r in still if r["w24"]["sent_w"] >= 30]
    spr = [r for r in rose if r["spring_change"] is not None]
    held_up = [r for r in spr if r["spring_change"] >= 0.10]
    faded = [r for r in spr if r["spring_change"] < 0.10]
    # removals can't explain better odds where political titles were not removed more than the others
    even = [s for s in ("PublicFreakout", "therewasanattempt")
            if all(R[s][w]["mod_w"] / R[s][w]["sent_w"] <= (R[s][w]["mod"] - R[s][w]["mod_w"]) / (R[s][w]["sent"] - R[s][w]["sent_w"]) + 0.015 for w in ("w24", "w25", "w26"))]
    assert len(even) == 2
    # posts taken down after they had risen, from the r/undelete bot (scripts/late_removals.py): the rises without them
    gone = {s: late_rates(s)["after"] for s in ("AskReddit", *even)}
    L = json.loads(LATE.read_text())["subs"]
    # the subs' own pages, as the Internet Archive saved them, for what our archive hasn't got since February 2026
    pages = json.loads(PAGES.read_text())
    on_page = lambda s, y: (lambda v: sum(x["pol"] for x in v) / sum(x["posts"] for x in v))([x for m, x in pages["monthly"][s].items() if f"{y}-03" <= m <= f"{y}-08"])
    pw = {s: {k: x[k]["pol"] / x[k]["posts"] for k in ("winter", "summer")} for s, x in pages["subs"].items()}
    calm = [s for s in pw if R[s]["kind"] != "topical" and R[s]["w26"]["share"] < RISE]
    eased = sorted((s for s, x in pages["subs"].items() if x["range"][1] < 0 and x["change"] <= -0.05), key=lambda s: pages["subs"][s]["change"])
    up = max(calm, key=lambda s: pages["subs"][s]["change"])
    assert up == "soccer" and all(pages["subs"][s]["change"] < 0.05 and pw[s]["summer"] < RISE for s in calm), [(s, pw[s]) for s in calm if pw[s]["summer"] >= RISE]
    assert all(on_page(s, 2024) < on_page(s, 2026) < on_page(s, 2025) for s in ("Music", "AskReddit")), [(s, y, on_page(s, y)) for s in ("Music", "AskReddit") for y in (2024, 2025, 2026)]

    def left(s, w):  # the winter's political share of the front page without the posts the bot saw go
        c = Counter()
        for m in {"w24": ("2023-12", "2024-01", "2024-02"), "w26": ("2025-12", "2026-01", "2026-02")}[w]:
            c.update(L[s].get(m, {}))
        return (c["pol"] - c["gone_pol"]) / (c["fp"] - c["gone"])
    # is a political post that has risen taken down more often than another, on subs that aren't about politics or a country?
    un, tw_seen, eye = json.loads(UNSEEN.read_text()), json.loads(REACT.read_text())["twins"]["MurderedByWords"], json.loads(EYE.read_text())
    us = lambda s, w, drop: (un[s][w]["pol"] - drop * un[s][w]["unseen_pol"]) / (un[s][w]["fp"] - drop * un[s][w]["unseen"])
    seen_tw = lambda k: tw_seen[k][0] / tw_seen[k][1]
    grew = lambda s, a, b: us(s, b, 1) - us(s, a, 1)
    has = lambda s, *w: s in un and all(un[s].get(k, {}).get("fp", 0) > un[s].get(k, {}).get("unseen", 0) for k in w)
    assert all(grew(r["sub"], "w24", "w26") >= RISE for r in rose if has(r["sub"], "w24", "w26"))
    cross = [r["sub"] for r in d["rows"] if r["kind"] != "topical" and not r["rose"] and has(r["sub"], "w24", "w26") and grew(r["sub"], "w24", "w26") >= RISE]
    assert cross and all(grew(s, "s23", "s26") < RISE / 2 for s in cross)
    periods = list(eye["windows"])
    eye_n = sum(sum(eye["counts"][k]["pol"]) + sum(eye["counts"][k]["oth"]) for k in periods)
    eye_found = sum(eye["counts"][k]["pol"][0] for k in periods) / sum(eye["counts"][k]["pol"][0] + eye["counts"][k]["oth"][0] for k in periods)
    od = {s: x for s, x in json.loads(LATE.read_text())["odds"].items() if s in R and R[s]["kind"] != "topical" and x["n"][1] >= 100}
    of = lambda s: (od[s]["n"][0] / od[s]["n"][1], od[s]["n"][2] / od[s]["n"][3])
    down = sorted((s for s in od if od[s]["odds"] and od[s]["odds"][1] > 1), key=lambda s: -od[s]["odds"][0])
    assert not any(x["odds"] and x["odds"][2] < 1 for x in od.values()) and down[0] == "AskReddit"
    own = json.loads(LATE.read_text())["odds"]
    assert all(own[s]["odds"][2] < 1 for s in ("europe", "worldnews"))
    ruled = late_rates("videos")
    t_gone = table(["sub", "political", "taken down", "others", "taken down", "odds", "range"],
                   [[f"r/{s}", f'{od[s]["n"][1]:,}', pc(of(s)[0], 1), f'{od[s]["n"][3]:,}', pc(of(s)[1], 1), *([f'{od[s]["odds"][0]:.1f}', f'{od[s]["odds"][1]:.1f}\u2060–\u2060{od[s]["odds"][2]:.1f}'] if od[s]["odds"] else ["–", "–"])]
                    for s in sorted(od, key=lambda s: -(od[s]["odds"] or [0])[0])], num=range(1, 7))
    kept_up = {r["sub"]: left(r["sub"], "w26") - left(r["sub"], "w24") for r in d["rows"] if r["change"] is not None and r["sub"] in L}
    assert {s for s, v in kept_up.items() if v >= RISE} == {r["sub"] for r in d["rows"] if r["rose"]}
    most = max((r["sub"] for r in rose), key=lambda s: R[s]["change"] - kept_up[s])
    assert most == "AskReddit"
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

    t_written = "<ul>" + "".join(f'<li><b>r/{sub}:</b> {esc(text[0].lower() + text[1:])} <span class="mut">Copies: {", ".join(wb(sub, ts, day) for ts, day in links)}.</span></li>'
                                  for sub, text, links in WRITTEN) + "</ul>"
    # r/facepalm in 2024, before the archive's gap of 6 February 2025 (scripts/archive_gap.py): removed as they came in, political titles and others
    y24 = [fac[k] for k in fk if k[:4] == "2024"]
    f24_w, f24_o = sum(x["mod_w"] for x in y24) / sum(x["sent_w"] for x in y24), sum(x["mod"] - x["mod_w"] for x in y24) / sum(x["sent"] - x["sent_w"] for x in y24)
    assert .48 < f24_w < .54 and .12 < f24_o < .16  # "about half", "about one in seven"
    gap = json.loads(GAP.read_text())
    gf, med = gap["subs"]["facepalm"], gap["median"]["hit"]
    assert {"facepalm", "memes", "cats"} <= set(gap["hit"]) and med["mod"] < .35 and med["up"] > .9 and gf["after"]["up"] < gf["before"]["up"]
    ez = gap["ease"]
    e_day = lambda s, k: ez["subs"][s][k]["w_up"] / ez["days"][k]                    # political titles left up a day
    e_mod = lambda s, k, w="w": ez["subs"][s][k][w + "_mod"] / ez["subs"][s][k][w]   # share marked as removed by moderators
    six_up = sum(e_day(s, "after") for s in ez["six"]) / sum(e_day(s, "before") for s in ez["six"])
    assert 1.2 < six_up < 1.4 and e_day("facepalm", "after") > 2 * e_day("facepalm", "before") and abs(e_mod("facepalm", "after") - e_mod("facepalm", "after", "o")) < .02
    assert all(e_mod(s, "after") > .5 for s in ("memes", "videos"))
    f_rm = lambda w, k: R["facepalm"][w]["mod_w"] / R["facepalm"][w]["sent_w"] if k == "w" else (R["facepalm"][w]["mod"] - R["facepalm"][w]["mod_w"]) / (R["facepalm"][w]["sent"] - R["facepalm"][w]["sent_w"])
    # the voters: the typical post's share of upvotes before the 2024 campaign and in the last fifteen months (scripts/vote_series.py)
    votes, askc = json.loads(VOTES.read_text()), json.loads(ASK.read_text())["counts"]
    seen = lambda k: askc[f"{k}|w"]["seen"] / askc[f"{k}|w"]["sent"]
    vt = votes["subs"]
    turned = ["pics", "PublicFreakout", "therewasanattempt", "videos"]
    vp, vo = (lambda s, i: vt[s]["political"][i]), (lambda s, i: vt[s]["others"][i])
    mild = [s for s in ("facepalm", "clevercomebacks", "nottheonion", "technology") if abs(vp(s, 0) - vo(s, 0)) < 0.025]
    assert all(vp(s, 0) < vo(s, 0) - 0.08 and vp(s, 1) >= vo(s, 1) and vt[s]["range"][0] > 0.07 for s in turned) and len(mild) == 4
    assert all(vt[s]["range"][0] > 0.04 for s in ("mildlyinfuriating",)) and vt["memes"]["range"][1] < -0.07
    vturn = lambda s, k, w="political": votes["turn"][s][k][w][0]
    vm, VL = list(votes["months"]["pics"]), ["pics", "PublicFreakout", "therewasanattempt"]
    vline = lambda s, w: [x[w][0] if x[w][1] >= 15 else None for x in votes["months"][s].values()]
    ch_votes = line_chart("votes", vm, [{"name": f"r/{s}", "color": c, "values": vline(s, "political")} for s, c in zip(VL, ("--s1", "--s2", "--s3"))]
                          + [{"name": "other posts", "color": "--chartmut", "dash": True, "values": [statistics.mean(x) if None not in x else None for x in zip(*(vline(s, "others") for s in VL))]}],
                          1.0, .2, events=[("2025-01-20", 1)], digits=0, right=195)
    assert vturn("pics", "after") - vturn("pics", "before") > .18 and vturn("stocks", "after") - vturn("stocks", "before") > .35
    t_votes = table(["sub", "posts, before / after", "political, before", "others, before", "political, after", "others, after", "the gap’s change (95% range)"],
                    [[f"r/{s}", f"{x['n'][0]:,} / {x['n'][1]:,}", pc(x["political"][0]), pc(x["others"][0]), pc(x["political"][1]), pc(x["others"][1]),
                      f"{100 * x['change']:+.0f} ({100 * x['range'][0]:+.0f} to {100 * x['range'][1]:+.0f})"] for s, x in sorted(vt.items(), key=lambda kv: -kv[1]["change"])])
    # r/MurderedByWords with and without its rule, beside r/clevercomebacks, which had none
    tw = {s: {k: Counter(c) for k, c in v.items()} for s, v in d["twins"]["counts"].items()}
    tw_fp = lambda s, k: tw[s][k]["fp_pol"] / tw[s][k]["fp"]
    tw_w = lambda s, k: tw[s][k]["w"] / (tw[s][k]["w"] + tw[s][k]["o"])
    mbw, ccb = (tw[s]["with"] for s in ("MurderedByWords", "clevercomebacks"))
    assert mbw["mod_w"] / mbw["w"] < mbw["mod_o"] / mbw["o"] / 2 and tw_fp("clevercomebacks", "without") > 1.8 * tw_fp("clevercomebacks", "with")
    # r/therewasanattempt: pictures and videos before the ban on screenshots was dropped, and in the last winter
    fm = {k: Counter(c) for k, c in d["formats"]["counts"].items()}
    pic = lambda k: fm[k]["picture"] / (fm[k]["picture"] + fm[k]["video"] + fm[k]["other"])
    vid = lambda k: fm[k]["video_pol"] / fm[k]["video"]
    pic_part = fm["after"]["picture_pol"] / sum(fm["after"][t + "_pol"] for t in ("picture", "video", "other"))
    assert 0.63 < pic_part < 0.70

    # the subs of pictures among those that didn't rise, their front pages read by eye in both winters
    qr = json.loads(QUIET.read_text())
    est, Q1, Q2 = qr["estimates"], qr["rounds"]["a"], qr["rounds"]["b"]
    q_read = sum(sum(c.values()) for x in (Q1, Q2) for c in x["counts"].values())
    q_twice, q_same = sum(sum(x["twice"].values()) for x in (Q1, Q2)), sum(n for x in (Q1, Q2) for k, n in x["twice"].items() if k[0] == k[1])
    assert all(set(k) <= set("BO") for x in (Q1, Q2) for k in x["twice"] if k[0] != k[1])  # where two readers differ, one of them said borderline
    q_subs = qr["list"]["subs"]
    q_found = lambda s: [sum(x["counts"].get(f"{s} w26 oth", {}).get("P", 0) for x in (Q1, Q2)), sum(sum(x["counts"].get(f"{s} w26 oth", {}).values()) for x in (Q1, Q2))]
    q_calm = [s for s in q_subs if s != "memes" and s not in est]
    q_none = [s for s in q_calm if q_found(s)[0] == 0]
    q_photo = [s for s in q_none if q_found(s)[1] == 16]
    q_some = [s for s in q_calm if s not in q_none]
    assert qr["list"]["not_risen"] == len(still) and len(q_subs) == 31 and len(q_photo) == 8 and all(q_found(s)[1] == 36 for s in q_none if s not in q_photo) and all(q_found(s)[0] <= 2 and q_found(s)[1] == 66 for s in q_some)
    by = lambda s, w: est[s][w]["read"]
    # "likely": in all four ways of counting, that is also with borderline pictures as political, with galleries hiding nothing, and with the second round's pictures alone
    odds10 = {s: [qr[k][s]["over10"] for k in ("estimates", "borderline_political", "closed_nothing", "round_b_only")] for s in est}
    q_sure, q_open = [s for s in est if min(odds10[s]) >= .8], [s for s in est if min(odds10[s]) < .8 and max(odds10[s]) >= .5]
    assert sorted(q_sure) == ["Art", "BlackPeopleTwitter", "photoshopbattles"] and sorted(q_open) == ["comics", "dankmemes", "greentext", "insanepeoplefacebook"]
    assert all(max(odds10[s]) < .35 for s in est if s not in q_sure + q_open) and by("WhitePeopleTwitter", "w24") > .9 and .09 < est["greentext"]["change"] < .13 and .09 < est["dankmemes"]["change"] < .13
    ph = q_subs["photoshopbattles"]["w26"]
    assert 1.8 < (ph["pic"] + ph["rest"]) / 90 < 2.2
    art = R["Art"]
    assert art["s26"]["share"] < .02 and max(art["months"][f"2026-{m:02}"] for m in range(3, 10)) < .03
    pts = lambda v: f"{round(100 * v):+d}".replace("-", "−") if round(100 * v) else "0"
    assert {s for s in est if .03 <= est[s]["change"] < .08} == {"gifs", "insanepeoplefacebook", "BrandNewSentence"} and all(abs(est[s]["change"]) < .04 for s in ("HolUp", "HistoryMemes", "WhitePeopleTwitter")) and len(est) == 12
    t_quiet = table(["sub", "by titles, 2023–24", "by titles, 2025–26", "with the pictures read, 2023–24", "with the pictures read, 2025–26", "change", "95% range of the change"],
                    [[name(s), *(pc(est[s][w]["title"]) for w in ("w24", "w26")), *(pc(by(s, w)) for w in ("w24", "w26")), pts(est[s]["change"]), " to ".join(map(pts, est[s]["range"]))]
                     for s in sorted(est, key=lambda s: -est[s]["change"])], num=range(1, 7))

    content = f"""<title>Which subs turned political</title>
<style>{CSS}{CSS_X}</style>
<div class="wrap">
<h1>Which big subs turned political</h1>
<p class="lede">Most of big Reddit did not. Going by the titles on their front pages, {len(quiet)} of {len(N)} large subs that aren’t about politics stayed under 4% political in every year since 2023. {word(len(rose)).capitalize()} went up by ten points or more in two years, and by titles they account for {pc(part)} of the total rise. Three more, r/Art, r/BlackPeopleTwitter and r/photoshopbattles, likely did too, counting what their pictures show.</p>
<div class="fig">
<div><b>{len(rose)} of {len(N)}</b><span>subs whose front page rose by ten points or more between winter 2023–24 and winter 2025–26, by their titles</span></div>
<div><b>{pc(mean(rose, "w24"))} → {pc(mean(rose, "w26"))}</b><span>political, average of those {word(len(rose))}</span></div>
<div><b>{pc(mean(still, "w24"))} → {pc(mean(still, "w26"))}</b><span>average of the other {len(still)}, by their titles</span></div>
</div>
</div>
<div class="wide">
<h2>Two winters, side by side</h2>
<figure>{scatter(N)}
<figcaption>Each dot is a sub: the political share of its front page, the ten highest-scoring posts of every UTC day, in December–February two years apart. Dots above the dashed line rose. The {word(len(rose))} that rose by ten points or more are named, and two high ones that didn’t. Everything here goes by the title; pictures follow <a href="#pictures">below</a>. Reaction subs exist to comment on people and events, through clips, screenshots, headlines or memes. Subs about politics, the news or a country are left out.</figcaption></figure>
</div>
<div class="wrap">
<p><b>By their titles, the rest hardly moved.</b> The other {len(still)} averaged {pc(mean(still, "w24"), 1)} in the first winter, {pc(mean(still, "w25"), 1)} in the second, around the inauguration, and {pc(mean(still, "w26"), 1)} in the third. The largest fall was {fell_:.1f} points, on r/{fell['sub']}. The {len(quiet)} that never reached 4% in a year are mostly about food, animals, games, hobbies, jokes and advice.</p>
<p><b>{word(len(rea)).capitalize()} of the {word(len(rose))} are reaction subs.</b> Commenting on people and events is what they are for, so politics was always near. The other {word(len(gen))} are the surprising ones: pictures, videos, music, questions, technology and stocks.</p>
<details><summary>Table: all {len(d["rows"])} subs, by year</summary>{t_all}</details>

<h2 id="pictures">What the titles missed</h2>
<p>A post titled “It makes sense !” can be a screenshot about the president, and a label that sees only the title calls it not political. So we checked the subs where most could be hidden. Of the {len(still)} that didn’t rise, {len(q_subs)} had a front page of at least half pictures last winter. <a href="memes.html">r/memes</a> had been measured from its images before ({pc(mem["w24"]["share"])} to {pc(mem["w26"]["share"])}). From the other {len(q_subs) - 1}, Claude, an AI model, looked at {q_read:,} front-page pictures, {q_read - 16 * len(q_photo):,} of them in mixed order and without being told the sub or the date.</p>
<p><b>Three had likely risen by ten points or more after all.</b> r/BlackPeopleTwitter went from about {pc(by("BlackPeopleTwitter", "w24"))} political to about {pc(by("BlackPeopleTwitter", "w26"))}, of which its titles had shown only part, and r/Art from about {pc(by("Art", "w24"))} to about {pc(by("Art", "w26"))}. r/photoshopbattles went from about {pc(by("photoshopbattles", "w24"))} to about {pc(by("photoshopbattles", "w26"))}, though it removes so much that only about two posts a day of its front page last winter were ever seen.</p>
<p>On r/Art it may have been one winter’s news. We found {q_found("Art")[0]} political pictures under its other titles. Six are about ICE, and six are from January 2026, the month of the killings in Minneapolis. Its titles, which had risen a little too, were quiet again from March. For all of these subs we only have titles after February 2026; no later pictures were read.</p>
<p><b>Four more we can’t settle.</b> r/greentext and r/dankmemes rose by about ten points, and the sample is too small to say which side of the line they are on. On r/comics clearly more of the single pictures were political than before, but {pc(q_subs["comics"]["w26"]["closed"] / q_subs["comics"]["w26"]["pic"])} of its picture posts last winter hold several, and those we couldn’t open. r/insanepeoplefacebook was political already, about {pc(by("insanepeoplefacebook", "w24"))} in the first winter, and may or may not have risen further.</p>
<p><b>r/WhitePeopleTwitter was already there in the first winter.</b> By its titles about half of its front page is political. With the pictures read it was about {pc(by("WhitePeopleTwitter", "w24"))} then and {pc(by("WhitePeopleTwitter", "w26"))} last winter.</p>
<p><b>The other {len(q_subs) - 9} stay among the subs that didn’t rise.</b> On {word(len(q_none))} of them we found nothing political under the titles labeled not political. {word(len(q_photo)).capitalize()} of those post plain photos, such as r/cats, r/food and r/EarthPorn. On {lst([f"r/{s}" for s in sorted(q_some, key=str.lower)])} it was one or two pictures of {q_found(q_some[0])[1]}. r/HolUp and r/HistoryMemes hardly moved. r/gifs and r/BrandNewSentence may have risen by a few points; ten is unlikely.</p>
<details><summary>Table: the twelve subs read in both winters</summary>{t_quiet}<p class="mut">Political share of the front page. We read {est["Art"]["w24"]["hidden"][1]} pictures a sub from the first winter and {est["Art"]["w26"]["hidden"][1]} from the last, all with titles labeled not political, and on five subs twenty more with political ones. Posts that aren’t pictures keep their title’s label. Posts holding several pictures couldn’t be opened and are counted as if they hid as much as single ones. If they hide nothing, r/comics rises by {100 * qr["closed_nothing"]["comics"]["change"]:.0f} points instead of {100 * est["comics"]["change"]:.0f}; on the others it changes little. Posts removed with hardly a vote are left out, so the title shares can differ from the table above. The range covers the luck of the draw, not mistakes in reading. On r/HistoryMemes pictures about wars and rulers of the past, which are most of it, are not counted as political here.</p></details>
</div>
<div class="wide">
<h2>When it happened</h2>
<figure>{grid(months, G)}
<figcaption>Political share of each month’s front page. {" ".join(f"{n}: {esc(t)}." for n, (_, t) in enumerate(EVENTS, 1))} Blank months have no data: r/Music and r/AskReddit run from December 2023 to February 2026. * r/me_irl is measured from its images, since its titles all read “me_irl”; it has no posts in July 2023.</figcaption></figure>
<details><summary>Table: the months in numbers</summary>{t_month}</details>
</div>
<div class="wrap">
<p><b>The reaction subs turned together, during the 2024 campaign and the inauguration.</b> They averaged {pc(mean(rea, "w24"))} in the first winter, {pc(mean(rea, "w25"))} in the second and {pc(mean(rea, "w26"))} in the third; {"all" if len(early) == len(rea) else word(len(early))} {word(len(rea)) if len(early) == len(rea) else ""} had made at least half of their rise by the second. r/pics moved with them. The other general subs each have their own date.</p>
<p><b>Two others rose outside this comparison.</b> r/SipsTea was at {pc(sips["w26"]["share"])} in the last winter and {pc(sips["s26"]["share"])} from March to August 2026, after its moderators dropped a no-politics rule (<a href="#sipstea">below</a>). <a href="me_irl.html">r/me_irl</a>, read from its images, went from {pc(irl["w24"]["share"])} to {pc(irl["w26"]["share"])}, and to {pc(irl["s26"]["share"])} in the same spring and summer.</p>

<h2>Why, where we know it</h2>
<p>There is no single cause. In the subs we looked into we found four kinds of change, sometimes more than one at once.</p>
</div>
<div class="wide cause">{t_cause}
<p class="mut">Political share of the front page in three winters, December to February, and in the months since.</p></div>
<div class="wrap">

<h3>1. The moderators opened or closed it</h3>
<p>This is the clearest kind, because it has a date. <a href="videos.html">r/videos</a> held a no-politics rule for over a decade; its moderators paused it in September 2025 and the front page went from {pc(R["videos"]["months"]["2025-08"])} in August to {pc(R["videos"]["months"]["2025-10"])} in October. On <a href="me_irl.html">r/me_irl</a> the rise followed the moderators’ announcements. <a href="technology.html">r/technology</a> went the other way: once titles naming Trump were held automatically, its share fell by almost half. <a href="memes.html">r/memes</a> kept its rule and stayed low, {pc(mem["w26"]["share"])} by its images last winter.</p>
<p><b>On r/facepalm the rule stayed up, but it probably stopped being applied.</b> Since at least July 2023 its written rules had barred “posts about politicians being politicians” and “posts attacking a political party or side”. For all of 2024 its moderators removed about half of the posts with a political word in the title, and about one in seven of the rest. Even so, politics reached {pc(R["facepalm"]["months"]["2025-01"])} of the front page in January 2025. On 7 February the moderators <a href="https://www.reddit.com/r/facepalm/comments/{FACE_POST}/">asked users</a> whether to ban political posts altogether, and wrote: “We already kind of have a rule against this, rule 7, but we obviously have not been really enforcing it.” The question scored 0. No later post by the moderators in our data says what they decided, but the numbers suggest it. Political titles that stayed up went from {e_day("facepalm", "before"):.0f} a day (1 January to 5 February) to {e_day("facepalm", "after"):.0f} a day (11 February to 31 March). On six other reaction subs together they grew by about a third. And only {pc(e_mod("facepalm", "after"))} of the political titles sent to r/facepalm were marked as removed, the same as of other titles. On r/memes and r/videos, which had a rule against politics too, it was still {pc(e_mod("memes", "after"))} and {pc(e_mod("videos", "after"))}. Both lines were still in r/facepalm’s rules on 21 August. By 15 October a new set had replaced the old one, with nothing on politics. From March to August the front page ran at {rng(min(R["facepalm"]["months"][m] for m in open_), max(R["facepalm"]["months"][m] for m in open_))}.</p>
<p><b>Correction, 26 December 2026.</b> This page used to say that the moderators stopped on about 6 February 2025, because marks for removed posts drop then. That day was wrong. The drop is in our data: it starts the same evening on at least {word(len(gap["hit"]) - 1)} other subs, r/cats and r/memes among them, typically by {pc(1 - med["mod"])}, while the posts left up hardly change. Most likely the archive stopped catching posts that are removed as they come in. So we now go by what stayed up and by other subs with the same gap, and we say “probably”.</p>
<p id="sipstea"><b>On r/SipsTea the rule itself was rewritten.</b> It is a sub for memes and funny clips, and until February 2026 politics was banned. Copies of its page in the Internet Archive show the change:</p>
{t_rule}
<p>The last copy we read, from 24 December 2026, still has the third wording. The front page changed right after the rule. From September to February it had {min(wk["before"])} to {max(wk["before"])} political posts a week out of 70; from the week of 2 March to the end of September it had {min(wk["after"])} to {max(wk["after"])}, about {statistics.mean(wk["after"]):.0f} on average. On 26 February a user’s post had already noted that the no-politics rule was taken out, and asked whether the moderators had changed. We found no announcement by the moderators, so we don’t know their reasons.</p>
<p>More politics was sent in, and it did better. Between the two half-years, titles with a political word went from {pc(r_sent("before"), 1)} to {pc(r_sent("after"), 1)} of all posts. Before, {pc(r_k("before", "w"))} of them passed 1,000 points, against {pc(r_k("before", "o"))} of other posts; after, it was {pc(r_k("after", "w"))} for both. It wasn’t only new people: among the {ru["accounts"]} accounts that made the front page in both half-years, the political part of their posts there went from {pc(r_same("before"))} to {pc(r_same("after"))}. And it wasn’t only the news: of {len(peers)} other subs that were under 10% before, the largest rise over the same months was {100 * max(peers):.0f} points.</p>
<p>On 19 June the moderators announced that every new post would wait for their approval. The front page stayed at {rng(*(f(R["SipsTea"]["months"][m] for m in ("2026-07", "2026-08", "2026-09")) for f in (min, max)))} political from July to September.</p>
<p><b>r/MurderedByWords dropped a rule too, but much of its rise would probably have come anyway.</b> “No politics” was in its written rules on 17 July 2024 and gone by 22 August. Even with the rule, {pc(tw_fp("MurderedByWords", "with"))} of its front page was political from January to that July day; from 22 August to the end of the year it was {pc(tw_fp("MurderedByWords", "without"))}. But r/clevercomebacks, the same kind of sub, never had such a rule, and between the same dates it went from {pc(tw_fp("clevercomebacks", "with"))} to {pc(tw_fp("clevercomebacks", "without"))}. Both started to climb in the week after Biden dropped out. There is a catch in the first number: from July 2023 to mid-September 2024 Reddit’s own filter caught about seven in ten of the posts sent to r/MurderedByWords, and removed posts nobody saw filled places on its front page. Without those it was {pc(seen_tw("with"))} before and {pc(seen_tw("without"))} after. And while the rule stood, r/MurderedByWords’ moderators removed {mbw["mod_w"]} of {mbw["w"]} posts with a political word in the title, {pc(mbw["mod_w"] / mbw["w"])}, against {pc(mbw["mod_o"] / mbw["o"])} of the others. Those are the marks made as posts come in, so later removals are missing. Whether the rule kept people from sending politics in, we can’t tell: titles with a political word went from {pc(tw_w("MurderedByWords", "with"), 1)} to {pc(tw_w("MurderedByWords", "without"), 1)} of all posts there, and from {pc(tw_w("clevercomebacks", "with"), 1)} to {pc(tw_w("clevercomebacks", "without"), 1)} on r/clevercomebacks. The day after the election <a href="https://www.reddit.com/r/MurderedByWords/comments/{MBW_POST}/">they wrote</a> that “for the moment political posts will still be allowed”.</p>
<p><b>r/Music loosened its rule after a first jump.</b> Statements by musicians that had nothing to do with their music weren’t allowed. The moderators loosened that in January and in May 2025, both times right after political posts had jumped, and in June on the older version of the page. Since October the wording is firmer, though not as strict as at first. The largest jumps came later, in October and in January 2026, so the looser rule may have helped. <a href="music.html">Its page has the dates</a>.</p>
<p><b>The others dropped no rule on politics.</b> For all of the fourteen but r/videos we read the written rules in the Internet Archive’s copies. Besides r/facepalm, r/MurderedByWords and r/Music, two have a limit that bears on politics: r/technology wants it to be about technology, and r/stocks wants every post to be about stocks and what moves them. Neither has changed. The other eight have none.</p>
{t_written}

<h3>2. New people came</h3>
<p>On <a href="pics_monitor.html">r/pics</a> the change of 2024 came with posters who are active in political subs, and the regulars followed them. Posters like that reached r/videos in 2024 too, but its front page didn’t follow until the rule was paused.</p>

<h3>3. The odds changed</h3>
<p><b>On r/AskReddit, political questions were ordinary until the inauguration.</b> Through December 2024, {pc(pool(before, "fp_w", "sent_w"), 2)} of questions with a political word reached the front page, no better than the {pc((sum(ask[k]["fp"] - ask[k]["fp_w"] for k in before)) / sum(ask[k]["sent"] - ask[k]["sent_w"] for k in before), 2)} of all others. The change starts in the week of 20 January 2025, and from then on it was {pc(pool([k for k in after if k > "2025-01"], "fp_w", "sent_w"), 2)} against {pc((sum(ask[k]["fp"] - ask[k]["fp_w"] for k in after if k > "2025-01")) / sum(ask[k]["sent"] - ask[k]["sent_w"] for k in after if k > "2025-01"), 2)}. It wasn’t a new rule: the written rules are the same, word for word, from January 2024 to March 2026. Nor did the moderators start letting them through. A question removed as it’s posted can’t gather comments, and the share of political ones that drew ten or more was {pc(seen("before"))} before and {pc(seen("last"))} lately. They take down many of those that rise, too: since the inauguration at least {pc(gone["AskReddit"]["pol"])} of the political questions on the front page, against {pc(gone["AskReddit"]["oth"])} of the others. What changed is how many got past their first few votes. We can’t tell whether that was other people voting or the same people being shown other things. <a href="askreddit.html">r/AskReddit in depth</a> has the week by week, and what the questions ask.</p>
</div>
<div class="wide">
<figure>{ch_ask}
<figcaption>r/AskReddit: of the questions sent in each month, the share that reached the front page. 1: Trump’s inauguration.</figcaption></figure>
<details><summary>Table: r/AskReddit by month</summary>{t_ask}</details>
</div>
<div class="wrap">
<p>The odds of political titles also rose on r/PublicFreakout, r/therewasanattempt, r/facepalm and r/ThatsInsane, and on <a href="music.html">r/Music</a>, where articles also pushed out the talk. On r/PublicFreakout and r/therewasanattempt it wasn’t the removals. In all three winters moderators took down political titles no more often than others as they came in. Of the posts that had risen since the inauguration, at least {pc(gone["PublicFreakout"]["pol"])} of the political ones and {pc(gone["PublicFreakout"]["oth"])} of the others were taken down on r/PublicFreakout, and {pc(gone["therewasanattempt"]["pol"], 1)} and {pc(gone["therewasanattempt"]["oth"], 1)} on r/therewasanattempt. On r/facepalm removals did play a part: in the first winter moderators took down {pc(f_rm("w24", "w"))} of political titles as they came in and {pc(f_rm("w24", "o"))} of the others, in the last one {pc(f_rm("w26", "w"))} and {pc(f_rm("w26", "o"))}. Compare those only inside a winter, since our data misses many removals from February 2025 on.</p>
<p><b>On four subs we can see the voters change.</b> Reddit shows what part of a post’s votes were upvotes. Before the 2024 campaign, the typical post with a political word in its title had {pc(vp("pics", 0))} upvotes on r/pics, against {pc(vo("pics", 0))} for other posts. In the last fifteen months both had {pc(vp("pics", 1))}. The same happened on r/PublicFreakout, {pc(vp("PublicFreakout", 0))} against {pc(vo("PublicFreakout", 0))} then and {pc(vp("PublicFreakout", 1))} against {pc(vo("PublicFreakout", 1))} now, on r/therewasanattempt, {pc(vp("therewasanattempt", 0))} against {pc(vo("therewasanattempt", 0))} then and {pc(vp("therewasanattempt", 1))} against {pc(vo("therewasanattempt", 1))} now, and on r/videos, {pc(vp("videos", 0))} against {pc(vo("videos", 0))} then and {pc(vp("videos", 1))} against {pc(vo("videos", 1))} now. The people who voted politics down there stopped, or left, or were outnumbered by newcomers; or the posts themselves changed. The numbers can’t say which.</p>
</div>
<div class="wide">
<figure>{ch_votes}
<figcaption>The typical share of upvotes on posts with a political word in the title, by month, and on all other posts (the average of the three subs). Months with fewer than 15 such posts are left out, and so is March 2024, which the archive copied before the votes were in. 1: Trump’s inauguration.</figcaption></figure>
</div>
<div class="wrap">
<p><b>The turn came around the inauguration.</b> Between October 2024 and 19 January 2025 the typical political post on r/pics had {pc(vturn("pics", "before"))} upvotes; from 20 January to the end of March it had {pc(vturn("pics", "after"))}. On r/PublicFreakout it went from {pc(vturn("PublicFreakout", "before"))} to {pc(vturn("PublicFreakout", "after"))}. On r/stocks it was a recovery: {pc(vt["stocks"]["political"][0])} until June 2024, {pc(vturn("stocks", "before"))} in those last months before the inauguration, {pc(vturn("stocks", "after"))} after it. Those are the weeks in which r/AskReddit’s political questions broke through too.</p>
<p>That isn’t needed for a sub to turn, and it isn’t enough either. On {lst([f"r/{s}" for s in mild])} politics was never voted down by much. r/mildlyinfuriating warmed to it as well, {pc(vp("mildlyinfuriating", 0))} upvotes then and {pc(vp("mildlyinfuriating", 1))} now, and its front page is still only {pc(R["mildlyinfuriating"]["w26"]["share"])} political. And on r/memes the votes went the other way, from {pc(vp("memes", 0))} upvotes to {pc(vp("memes", 1))}. Posts about the war in Gaza are left out here, since they divided voters in their own way.</p>
<details><summary>Table: how voters treat political posts, {len(vt)} subs</summary>{t_votes}<p class="mut">The typical (median) share of upvotes, among posts with at least 10 comments. Before: January 2023–June 2024. After: July 2025–September 2026. Only subs with at least 40 such political posts in both.</p></details>
<p><b>On r/therewasanattempt the format changed first.</b> Its moderators wrote in November 2023 that they had always allowed politics. In June 2023 they had announced the end of a ban on screenshots, and it left the written rules that autumn. Pictures went from {pc(pic("before"))} of its front page in January–May 2023 to {pc(pic("after"))} last winter, and about two-thirds of its political posts are now pictures. That is only part of the reason, since its videos turned political too: {pc(vid("before"))} then, {pc(vid("after"))} last winter.</p>

<h3>4. More of it was sent in</h3>
<p><b>On r/clevercomebacks, r/MurderedByWords and r/nottheonion we see no change in the odds.</b> Against other posts, a political title did about as well in the last winter as in the first. But they were {sent(R["nottheonion"], "w26") / sent(R["nottheonion"], "w24"):.0f} to {sent(R["clevercomebacks"], "w26") / sent(R["clevercomebacks"], "w24"):.0f} times as large a share of what was sent in. On r/AdviceAnimals the odds fell and the share still rose fivefold.</p>
<p>All {word(len(rose))} were sent more politics: titles with a political word became {min(grow):.1f} to {max(grow):.0f} times as large a share of their posts. In the other subs with enough such titles to compare, that share grew in {sum(x > 1 for x in base)} of {len(base)}, typically {statistics.median(base):.1f} times.</p>
<details><summary>Table: what was sent in, and its odds</summary>{t_odds}</details>

<h2>What moderators take down</h2>
<p><b>On many subs, more politics than anything else.</b> {BOT[0].upper() + BOT[1:]} tells us what went after it had risen. We took the {len(od)} subs that aren’t about politics or a country and have enough political posts, from late November 2024 to February 2026, and compared posts of 2,000 points or more with others of the same month and about the same score. On {word(len(down))} of them political posts were clearly taken down more often than others. On none was it clearly less.</p>
<p>The most lopsided is r/AskReddit, {pc(of("AskReddit")[0])} of the political ones against {pc(of("AskReddit")[1])}. Of the {word(len(rose))} that rose, {lst([f"r/{s}" for s in down if R[s]["rose"] and s not in ("AskReddit", "videos")])} show it too. So on those subs politics rose although it was taken down more often than the rest. On r/videos that was clear only while its rule stood: until the pause at least {pc(ruled["ruled"]["pol"])} of the political posts on its front page were taken down, and since then {pc(ruled["paused"]["pol"], 1)}. On r/europe and r/worldnews, where politics is the subject, political posts were taken down less often than others.</p>
<p>The list doesn’t say why a post went. It may have been a repost or a misleading title, and some were deleted by their own posters.</p>
<details><summary>Table: posts of 2,000 points or more taken down, {len(od)} subs</summary>{t_gone}<p class="mut">Odds of a political post against any other, inside each month and score class, with the 95% range. That can differ from the plain shares: on r/videos most political posts came after the rule was paused, when hardly anything was removed. The bot misses some removals, so the shares are minimums.</p></details>

<h2>Did it last?</h2>
<p>Mostly. For {word(len(spr))} of the {word(len(rose))} we also have March–August 2026, to compare with March–August 2023. {word(len(held_up)).capitalize()} are still up by ten points or more. {lst(["r/" + r["sub"] for r in faded])} are up by less, {lst([f"{100 * r['spring_change']:.0f}" for r in faded])} points. r/stocks comes and goes with the news: {pc(R["stocks"]["months"]["2025-04"])} in April 2025, over tariffs, {pc(R["stocks"]["months"]["2025-11"])} by November, {pc(R["stocks"]["months"]["2026-03"])} in March 2026, {pc(R["stocks"]["months"]["2026-07"])} in July. For r/Music and r/AskReddit our archive ends in February 2026, near their peak, but the Internet Archive kept copies of the subs’ own pages. From March to August, politics was {pc(on_page("AskReddit", 2024))} of r/AskReddit’s page in 2024, {pc(on_page("AskReddit", 2025))} in 2025 and {pc(on_page("AskReddit", 2026))} in 2026. On r/Music’s it was {pc(on_page("Music", 2024))}, {pc(on_page("Music", 2025))} and {pc(on_page("Music", 2026))}. A sub’s page holds more posts than our daily ten, so these are lower than its shares elsewhere here.</p>
<p>The same copies answer another question: did any sub turn that we last saw as quiet? None that we could see. Of the {len([r for r in d["rows"] if r["source"] != "full"])} subs whose data stops in February 2026 we could compare {len(pw)} more, {min(x[k]["pages"] for x in pages["subs"].values() for k in ("winter", "summer"))} to 18 copies of each from last winter with as many from June to August. None of the {len(calm)} that were under ten percent then has got there since. The largest rise was r/{up}, from {pc(pw[up]["winter"])} to {pc(pw[up]["summer"])}, with the World Cup in the United States. A page holds 25 posts, and can run lower than the daily top ten, so these are compared only with each other. On {word(len(eased))} subs politics clearly eased: {lst([f'r/{s} from {pc(pw[s]["winter"])} to {pc(pw[s]["summer"])}' for s in eased])}.</p>

<h2>Subs about politics or a country</h2>
<p>{word(len(topical)).capitalize()} more are political by subject, so a high share is no finding. {word(len(t_up)).capitalize()} of them still rose by ten points or more between the same winters: {lst([f'r/{r["sub"]} from {pc(r["w24"]["share"])} to {pc(r["w26"]["share"])}' for r in t_up])}. {lst([f'r/{r["sub"]}' for r in t_down]) if len(t_down) > 1 else 'r/' + t_down[0]['sub']} fell, from {pc(t_down[0]["w24"]["share"])} in the first winter of the Gaza war to {pc(t_down[0]["w26"]["share"])}. All {word(len(topical))} are in the table of all subs above.</p>

<h2>How this was measured</h2>
<p>Every front-page title was labeled political or not by a model, the same way for every sub: gemma-4-31b, or a mix of it and TypeSafe Jev for part of the subs. December to February is used because it is the one season every sub has in both years. The Reddit archive we use has been down since 21 December 2026, so for {len([r for r in d["rows"] if r["source"] != "full"])} subs we only have December 2023 to February 2026, and {len(prov)} of those were checked with a smaller model, enough to see that they are quiet.</p>
<p>A “political word” is one on a fixed list, with no model involved: US politicians, parties and institutions, ICE and deportation, Gaza and Israel. It finds only titles that name them, so it says less on subs of screenshots. “Odds” is how often those titles reach the front page, divided by how often the others do; a post removed as it comes in can’t reach it, so removals lower the odds.</p>
<p>The front page here is what was voted up, so it includes posts taken down later. The archive’s own marks, which “removed by moderators” means on this page, cover removals at or soon after posting. From 2024 on they miss nearly all that come hours later, once a post has risen. For those we used {BOT}. It misses some too, so its figures are minimums. Leave out every post it saw go, and the same subs still rose by ten points or more. The largest difference is on r/AskReddit, {100 * kept_up["AskReddit"]:.0f} points instead of {100 * R["AskReddit"]["change"]:.0f}.</p>
<p>Limits:</p>
<ul>
<li>Ten points is a line we chose. At five points it would be {stats["5pt"]} subs, at fifteen {stats["15pt"]}. r/stocks, r/technology and r/ThatsInsane are just above it and {lst(["r/" + r["sub"] for r in near])} just below, both at {100 * near[0]['change']:.1f}; the data can’t say for sure which side of the line those five are on.</li>
<li>These are not Reddit’s {len(d["rows"])} largest subs in order. They are large subs with enough posts for a daily top ten, chosen over several rounds, and subs that are political by charter were mostly left out.</li>
<li>Titles miss politics in images and songs. r/memes reads {pc(R["memes"]["w26"]["share"])} by its titles and {pc(mem["w26"]["share"])} by its images. On five of the reaction subs that rose, {eye_n} front-page pictures were looked at one by one, by Claude, and the titles had found only {pc(eye_found)} of the political ones (<a href="reaction.html">more</a>).</li>
<li>The check of the <a href="#pictures">subs of pictures</a> is a sample, read by an AI model and not by a person. {q_twice} pictures were read twice by separate runs: {q_same} got the same answer, and the other {word(q_twice - q_same)} were borderline to one of the two. A screenshot often shows its own date, so the readers could sometimes guess the winter. Where 36 pictures showed no politics, up to about 8% could still be political; on the subs of plain photos, with 16 each, up to about 17%. Only single pictures still online could be read, and of a GIF only the first frame, which is nearly all there is of r/gifs. Of the other {len(still) - len(q_subs)} subs that didn’t rise, {qr["list"]["no_links"]} can’t be checked, because our copy of them has no links, and on {len(still) - len(q_subs) - qr["list"]["no_links"]} pictures were less than half; politics can hide in those too.</li>
<li>The daily ten includes removed posts, since many were seen before they went. But on a small sub that removes a lot, posts taken down with hardly a vote fill the empty places. We recounted {len(un)} subs without those posts, all we can check. The {word(sum(r["sub"] in un for r in rose))} of the fourteen that we could recount all still rose by ten points or more. r/facepalm was then {pc(us("facepalm", "w26", 1))} political last winter instead of {pc(us("facepalm", "w26", 0))}, and {pc(us("facepalm", "s26", 1))} from March to August 2026 instead of {pc(us("facepalm", "s26", 0))}. {lst([f"r/{s}" for s in cross])} would pass the ten points between the winters as well, though neither rose by more than about three points between spring and summer 2023 and 2026. They are not among the fourteen, since that count keeps one measure for every sub; r/photoshopbattles is one of the three its <a href="#pictures">pictures</a> add.</li>
<li>r/videos’ own page was labeled by a smaller model over its whole history and reads a few points lower than here.</li>
<li>Each winter has its own news. The last one had the killings by federal agents in Minneapolis and the release of the Epstein files.</li>
<li>For the causes, r/pics, r/videos, r/technology, r/Music, r/AskReddit, r/PublicFreakout, r/memes and r/me_irl have a page of their own, seven reaction subs share <a href="reaction.html">one</a>, and r/SipsTea’s is told in full above. For r/stocks we checked what was sent in, its odds, removals, moderators’ posts and the written rules, and nothing deeper. Written rules don’t show what moderators actually remove, as r/facepalm shows.</li>
</ul>

<h2>In one line</h2>
<p class="verdict">Most big subs didn’t turn political. {word(len(rose)).capitalize()} did by their titles, likely three more in their pictures, and not for one reason.</p>
<p class="mut">Data: Arctic Shift, partly through the open-index/arctic copy; the subs’ rules from the Internet Archive. Method and checks: <a href="methodology.html">methodology</a>. Built {esc(d["generated"][:10])}, corrected 2026-12-26.</p>
</div>
<script>{JS}</script>"""
    OUT.write_text(content)
    out = publish(content, "overview")
    print(f"wrote {OUT} and {out} ({len(content) // 1024} KB)")


if __name__ == "__main__":
    main()
