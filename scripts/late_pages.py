"""The subs whose data stops in February 2026: did any of them turn since? data/out/late_pages.json.

Arctic Shift has been down since 21 December 2026 and its mirror ends in February 2026. For those subs the Internet Archive's
copies of the sub's own page stand in (scripts/archived_pages.py): about 18 copies of 25 posts each from December 2025-February 2026
(STORED/winter) and from June-August 2026 (STORED/late), read the same way and labeled by the same model, the 26b sorter. The two
are compared with each other, not with the front-page shares elsewhere. r/AskReddit has every day instead, r/Music every
day since December 2025, every third day of March-August 2024 and 2025, and one a week in between (Music_rules).

Usage: LMS_BASE=... LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/archived_pages.py late late_pages   (and: winter winter_pages, Music_old Music_pages, Music_rules Music_pages)
       python3 scripts/late_pages.py
"""
import datetime as dt, json, pathlib, random, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from archived_pages import STORED, page_posts
from music_series import labels

OUT = pathlib.Path("data/out/late_pages.json")
LAB = lambda name: labels(pathlib.Path(f"data/out/frontpage/{name}.sort26.jsonl"))


def read(folder, lab):
    """[(month, political, posts)] per copy, only copies with at least 15 labeled posts"""
    out, files = [], sorted(folder.glob("*.gz"))
    with ThreadPoolExecutor(8) as ex:
        pages = list(ex.map(page_posts, files))
    for f, page in zip(files, pages):
        ps = [p for p in page if p["id"] in lab]
        if len(ps) >= 15:
            out.append((f.name[:4] + "-" + f.name[4:6], sum(lab[p["id"]] != "O" for p in ps), len(ps)))
    return out


def pool(x):
    return {"pages": len(x), "posts": sum(n for *_, n in x), "pol": sum(k for _, k, _ in x)}


def change(a, b, draws=1000):
    """Summer's share minus winter's, with the middle 95% of redraws of whole copies: posts stay up for days, so copies
    are the unit, not posts"""
    share = lambda x: sum(k for _, k, _ in x) / sum(n for *_, n in x)
    r = random.Random(2026)
    d = sorted(share(r.choices(b, k=len(b))) - share(r.choices(a, k=len(a))) for _ in range(draws))
    return round(share(b) - share(a), 4), [round(d[int(draws * .025)], 4), round(d[int(draws * .975)], 4)]


def main():
    out = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "subs": {}, "monthly": {}}
    win, late = LAB("winter_pages"), LAB("late_pages")
    for d in sorted((STORED / "late").iterdir()):
        a, b = read(STORED / "winter" / d.name, win), read(d, late)
        if min(len(a), len(b)) >= 6:
            c, r = change(a, b)
            out["subs"][d.name] = {"winter": pool(a), "summer": pool(b), "change": c, "range": r}
    for s, folders in {"Music": ("Music_old", "Music_rules"), "AskReddit": ("AskReddit_old",)}.items():
        m = defaultdict(list)
        for f in folders:
            for x in read(STORED / f, LAB(f"{s}_pages")):
                m[x[0]].append(x)
        out["monthly"][s] = {k: pool(v) for k, v in sorted(m.items())}
    OUT.write_text(json.dumps(out))
    for s, x in sorted(out["subs"].items(), key=lambda kv: -kv[1]["change"]):
        print(f"{s:22s} winter {x['winter']['pol'] / x['winter']['posts']:.1%} summer {x['summer']['pol'] / x['summer']['posts']:.1%} change {x['change']:+.1%} {x['range']}")


if __name__ == "__main__":
    main()
