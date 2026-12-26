"""Pictures from five reaction subs' front pages, to be read by eye: how much politics do the titles hide?

Five of the seven subs on scripts/reaction_page.py post pictures, mostly screenshots, and the labels come from the title alone. This draws
front-page pictures from each sub in four periods (fixed seed, whatever their label) and lays them out on numbered sheets in mixed order,
without sub, date or label. Three sets:

  a: 2023 and the first year from the inauguration, 24 a sub and period (240)
  b: the 2024 campaign and the summer of 2026, 16 a sub and period (160), with 60 of set a mixed in, for a second reader
  c: replacements, once posts removed before anybody voted no longer counted as front page (reaction_series.unseen): 13 of set a and 10 of
     set b were such posts. `score` leaves them out, and c fills their places from the same shuffled pools, 14 of set a mixed in

The readings go by hand to data/out/deep/reaction_read_<set>.json: {"<number>": "P" political by the labeler's own definition, "O" not,
"B" borderline}. `score` sets them against the labels and the two readers against each other.

Usage: python3 scripts/reaction_read.py fetch a|b|c -> data/images/_reaction_read/<id>.jpg, <set>/sheet_NN.jpg and key_<set>.json
       python3 scripts/reaction_read.py score      -> prints, and writes data/out/deep/reaction_read_score.json

Only pictures on i.redd.it that still exist can be read: a deleted post's picture is gone, so the next one drawn takes its place.
"""
import json, pathlib, random, sys, textwrap
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.images import fetch_image, session
from music_series import labels
from reaction_series import unseen

SUBS = ["therewasanattempt", "clevercomebacks", "AdviceAnimals", "MurderedByWords", "facepalm"]
WINDOWS = {"2023": ("2023-01-01", "2023-12-31"), "campaign": ("2024-07-22", "2024-11-05"), "after": ("2025-01-20", "2026-01-31"), "summer 2026": ("2026-06-01", "2026-09-30")}
SETS = {"a": (["2023", "after"], 24, 0), "b": (["campaign", "summer 2026"], 16, 60), "c": (list(WINDOWS), None, 14)}  # periods, pictures a sub and period, pictures of set a read again
TILES, SIDE = 9, 520
DIR = pathlib.Path("data/images/_reaction_read")
SCORE = pathlib.Path("data/out/deep/reaction_read_score.json")
reading = lambda s: pathlib.Path(f"data/out/deep/reaction_read_{s}.json")


def picture(s, p):
    f = DIR / f"{p['id']}.jpg"
    if not f.exists():
        data, _ = fetch_image(s, p["url"])
        if not data:
            return False
        f.write_bytes(data)
    return True


def target(w):
    return next(per for windows, per, _ in SETS.values() if w in windows)


def drawn(sets):
    return [t for s in sets for t in json.loads((DIR / f"key_{s}.json").read_text())["tiles"]]


def unseen_ids(tiles):
    ids, months = {t["id"] for t in tiles}, {(t["sub"], t["day"][:7]) for t in tiles}
    return {p["id"] for sub, m in months for f in pathlib.Path("data/census", sub).glob(f"{m}*.zst") for p in read_posts(f) if p["id"] in ids and unseen(p)}


def fetch(name):
    from PIL import Image, ImageDraw, ImageFont
    windows, per, again = SETS[name]
    (DIR / name).mkdir(parents=True, exist_ok=True)
    s = session()
    s.headers["User-Agent"] = "python-research"
    tiles, tried = [], {}
    old = {t["id"]: t for t in drawn("ab")} if name == "c" else {}
    gone = unseen_ids(old.values())
    for sub in SUBS:
        lab = labels(pathlib.Path(f"data/out/frontpage/{sub}.labels.jsonl"))
        for w, (a, b) in ((w, WINDOWS[w]) for w in windows):
            posts = [p for f in sorted(pathlib.Path("data/census", sub).glob("*.zst")) if a[:7] <= f.name[:7] <= b[:7] for p in read_posts(f)]
            pool = sorted((p for d, ps in top_of_days(posts, 10).items() if a <= d.isoformat() <= b for p in ps
                           if p["id"] in lab and "//i.redd.it/" in (p.get("url") or "") and not (name == "c" and (unseen(p) or p["id"] in old))), key=lambda p: p["id"])
            random.Random(f"{sub}-{w}-2026").shuffle(pool)
            if name == "c":
                per = target(w) - sum((t["sub"], t["window"]) == (sub, w) and t["id"] not in gone for t in old.values())
            got, i = [], 0
            while len(got) < per and i < len(pool):
                batch, i = pool[i:i + per - len(got)], i + per - len(got)
                with ThreadPoolExecutor(3) as ex:
                    for p, data in zip(batch, ex.map(lambda p: picture(s, p), batch)):
                        if data:
                            got.append({"id": p["id"], "sub": sub, "window": w, "label": lab[p["id"]], "day": day_of(p).isoformat(), "title": p["title"]})
            tried[f"{sub} {w}"] = [len(got), min(i, len(pool)), len(pool)]
            tiles += got
            print(sub, w, "read/tried/pool", tried[f"{sub} {w}"], flush=True)
    if again:
        tiles += random.Random("again" + name.replace("b", "")).sample(drawn("a"), again)
    random.Random(2026).shuffle(tiles)
    font = ImageFont.truetype("DejaVuSans.ttf", 16)
    for n in range(0, len(tiles), TILES):
        sheet = Image.new("RGB", (3 * SIDE, 3 * (SIDE + 50)), "white")
        d = ImageDraw.Draw(sheet)
        for j, t in enumerate(tiles[n:n + TILES]):
            x, y = j % 3 * SIDE, j // 3 * (SIDE + 50)
            im = Image.open(DIR / f"{t['id']}.jpg")
            im.thumbnail((SIDE - 8, SIDE - 4))
            sheet.paste(im, (x + 4, y + 50))
            d.text((x + 4, y + 2), "\n".join(textwrap.wrap(f"[{n + j}] {t['title']}", 58)[:2]), fill="black", font=font)
        sheet.save(DIR / name / f"sheet_{n // TILES:02d}.jpg", quality=88)
    (DIR / f"key_{name}.json").write_text(json.dumps({"tiles": tiles, "tried": tried}, ensure_ascii=False, indent=0))
    print(len(tiles), "tiles")


def score():
    """counts per period, and per sub and period: [read P, B, O] of the posts labeled political, then of the others"""
    n, tried, seen = defaultdict(lambda: {"pol": [0, 0, 0], "oth": [0, 0, 0]}), {}, {}
    both, twice = defaultdict(int), set()
    gone = unseen_ids(drawn([s for s in SETS if reading(s).exists()]))
    for s in SETS:
        if not reading(s).exists():
            continue
        key, read = json.loads((DIR / f"key_{s}.json").read_text()), json.loads(reading(s).read_text())
        tried |= key["tried"]
        for i, t in enumerate(key["tiles"]):
            r = read[str(i)]
            if t["id"] in seen:
                if t["id"] not in twice:  # the second reader saw three of them twice
                    both[seen[t["id"]] + r] += 1  # first reader, second reader
                    twice.add(t["id"])
                continue
            seen[t["id"]] = r
            if t["id"] in gone:
                continue
            for k in (t["window"], f"{t['sub']} {t['window']}"):
                n[k]["oth" if t["label"] == "O" else "pol"]["PBO".index(r)] += 1
    SCORE.write_text(json.dumps({"counts": n, "tried": tried, "again": both, "left_out": len(gone), "subs": SUBS, "windows": WINDOWS}))
    for k, v in sorted(n.items()):
        p, o = v["pol"], v["oth"]
        m = sum(p) + sum(o)
        print(f"{k:30} n {m:4}  by eye {(p[0] + o[0]) / m:.0%} (+borderline {(p[1] + o[1]) / m:.0%})  by title {sum(p) / m:.0%}  | labeled political {p}  labeled other {o}")
    print("read twice (first, second reader):", dict(both))


if __name__ == "__main__":
    fetch(sys.argv[2]) if sys.argv[1] == "fetch" else score()
