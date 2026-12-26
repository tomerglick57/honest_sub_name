"""Build the whole site under docs/: index, the three report pages, methodology.

    python3 scripts/build_site.py            # everything
    python3 scripts/build_site.py --index    # just the index

The index pulls its headline figures from data/out/pics_monitor.json so the
front door always states the current number; when that file is absent the
index still builds, without the figures.
"""
import argparse, datetime as dt, json, pathlib, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.site import BASE_CSS, REPO, publish

ROOT = pathlib.Path(__file__).resolve().parent.parent
MON = ROOT / "data" / "out" / "pics_monitor.json"

CSS = BASE_CSS + """
.lede{font-size:18px;color:var(--mut);margin:0 0 40px;max-width:60ch}
.pages{list-style:none;padding:0;margin:0}
.pages li{padding:18px 0;border-top:1px solid var(--line)}
.pages li:last-child{border-bottom:1px solid var(--line)}
.pages a.t{font-size:19px;font-weight:650;text-decoration:none}
.pages a.t:hover{text-decoration:underline}
.pages p{margin:4px 0 0;color:var(--mut)}
.fig{display:flex;flex-wrap:wrap;gap:12px 36px;margin:0 0 40px}
.fig div{min-width:120px}
.fig b{display:block;font-size:30px;line-height:1.1;font-weight:650;letter-spacing:-.01em}
.fig span{color:var(--mut);font-size:14px}
.foot{margin-top:44px;color:var(--mut);font-size:14px}
"""


def figures():
    if not MON.exists():
        return "", ""
    import importlib
    pm = importlib.import_module("scripts.pics_monitor")
    d = json.loads(MON.read_text())
    for r in d["months"]:
        r["partial"] = r["month"] >= d["generated"][:7]
    k = pm.kpis(d)
    upd = dt.datetime.fromisoformat(d["generated"]).strftime("%b %Y")
    pc = lambda v: f"{100 * v:.0f}%"
    figs = (f'<div class="fig">'
            f'<div><b>{pc(k["fp_recent"])}</b><span>of r/pics’ front page was political<br>in the last 12 months</span></div>'
            f'<div><b>{pc(k["fp_base"])}</b><span>in 2008–2015</span></div>'
            f'<div><b>{k["streak"]}</b><span>consecutive weeks above the<br>old normal, since {k["streak_start"]}</span></div>'
            f'</div>')
    return figs, upd


def build_index():
    figs, upd = figures()
    n_screen = len(list((ROOT / "data" / "out" / "screen").glob("*.json")))  # one row each in the monitor's panel
    compare = f", and how {n_screen} other large subs compare" if n_screen else ""
    content = f"""<title>Honest Subreddit</title>
<style>{CSS}</style>
<div class="wrap">
<h1>Honest Subreddit</h1>
<p class="lede">What a subreddit actually is, measured from every post it ever had: its content, its moderation, and what its voters put on top.</p>
{figs}
<ul class="pages">
<li><a class="t" href="overview.html">Which big subs turned political</a>
<p>125 large subs side by side: most never turned political, fourteen did, and likely three more counting what their pictures show. When each one moved, and why, where we know it.</p></li>
<li><a class="t" href="pics_monitor.html">The r/pics Contact Sheet</a>
<p>A monitor of the political share of r/pics’ front page since 2008: who posts it, who votes it up, what the moderators remove, what the comments say{compare}.</p></li>
<li><a class="t" href="me_irl.html">r/me_irl, in depth</a>
<p>A meme sub whose titles all read “me_irl”, measured from its images: a decade of self-deprecating memes, then the moderators’ own announcements and what reached the front page after them.</p></li>
<li><a class="t" href="memes.html">r/memes, in depth</a>
<p>One of Reddit’s largest subs, under a no-politics rule, measured from its images since 2013: how well the rule holds, what got through, and what its moderators did when it didn’t.</p></li>
<li><a class="t" href="videos.html">r/videos, in depth</a>
<p>A no-politics rule that held on the front page from at least 2011, read from every title since 2008, and what reached the front page after the moderators paused it in September 2025.</p></li>
<li><a class="t" href="technology.html">r/technology, in depth</a>
<p>An unannounced list of title words that get a post held automatically, worked out from what happened to 180,966 posts: “Trump” and “Musk” are on it, and for six weeks so was every word containing “ice”.</p></li>
<li><a class="t" href="music.html">r/Music, in depth</a>
<p>From 2% of the front page political to 61% in two years, and nearly all of it about musicians: how articles pushed out the talk, who posts them, and the two days the songs were the comment.</p></li>
<li><a class="t" href="askreddit.html">r/AskReddit, in depth</a>
<p>Political questions were sent in all through the 2024 campaign and went nowhere, until the week of Trump’s inauguration: how far they got before and after, what they ask, who asks them, and why it wasn’t the rules or the moderators.</p></li>
<li><a class="t" href="publicfreakout.html">r/PublicFreakout, in depth</a>
<p>From strangers losing it in public to politicians, ICE arrests and wars: what its front page showed in 2023 and since 2025, how its voters came round, and how few accounts bring much of it.</p></li>
<li><a class="t" href="reaction.html">Seven reaction subs, side by side</a>
<p>r/facepalm, r/clevercomebacks, r/nottheonion and four more turned political too: which went first, whether it was the voters, the same few accounts or the rules, and how much of it the titles hide.</p></li>
<li><a class="t" href="honest_audit.html">The Honest Subreddit Audit</a>
<p>Every subreddit run through the funnel, with an honest name and description for each, and deep dives where the gap between the name and the content is largest.</p></li>
<li><a class="t" href="methodology.html">Methodology</a>
<p>How every number was measured: the pre-registered metric definitions, the validation gates, the model checks, and the execution log with its failures.</p></li>
</ul>
<p class="foot">{f'Figures updated {upd}. ' if upd else ''}Data from the <a href="https://github.com/ArthurHeitmann/arctic_shift">Arctic Shift</a> archive of Reddit. Titles (and, for r/me_irl and r/memes, images) labeled by open models on a home network and by TypeSafe Jev; every label and gate is described on the methodology page. Source and data pipeline: <a href="{REPO}">GitHub</a>.</p>
</div>"""
    out = publish(content, "index")
    print(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", action="store_true", help="only the index")
    a = ap.parse_args()
    build_index()
    if a.index:
        return
    for s in ("scripts/pics_monitor.py", "scripts/me_irl_page.py", "scripts/memes_page.py", "scripts/videos_page.py",
              "scripts/technology_page.py", "scripts/music_page.py", "scripts/askreddit_page.py", "scripts/freakout_page.py", "scripts/reaction_page.py", "scripts/overview_page.py",
              "scripts/build_report.py", "scripts/build_methodology.py"):
        r = subprocess.run([sys.executable, s], cwd=ROOT, capture_output=True, text=True)
        print(("ok  " if r.returncode == 0 else "FAIL") + f" {s}: {(r.stdout or r.stderr).strip().splitlines()[-1][:110]}")


if __name__ == "__main__":
    main()
