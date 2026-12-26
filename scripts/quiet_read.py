"""Pictures from the subs that look quiet by their titles: did any of them turn political unseen?

The overview (scripts/overview_page.py) counts a sub as risen from its front page's titles, and on picture subs titles miss about half of the
politics (scripts/reaction_read.py). `list` finds the subs it could have missed: not among the risen, and at least half of last winter's front
page pictures. r/memes is one of them and is already measured from its images (scripts/deep_series.py). The others are read in two rounds:

  a: last winter only (December 2025 to February 2026), pictures whose titles were labeled "not political": 36 a sub, 16 on the subs of plain
     photos (PHOTO). Finds the subs with hidden politics
  b: the subs where round a found some (HIDDEN or more political pictures): both winters, new pictures with a title labeled not political, 48 a
     sub from the first winter and 24 from the last, which has round a's too; and, where a tenth of the pictures or more have a title labeled political
     (TITLED), 10 of those a winter. Subs where round a found a single one: 30 more from the last winter

Pictures lie on numbered sheets in mixed order with their title, without sub, date or label. The readers are separate runs of Claude, each with
its own sheets (PART) and some pictures of the one before it (AGAIN). A reading is one letter: P political by the labeler's own definition, H political only
in that it is about wars, rulers or states of the past, B borderline, O not. By hand into data/out/deep/quiet_read_<round>_<reader>.json:
{"<number>": "<letter>"}.

The political share of a sub's pictures is then: titles labeled political x the part of those that hold + the others x the part that hide politics.
Posts that are not pictures keep their title's label. Both parts are drawn from their beta distributions (Jeffreys prior) DRAWS times for the 95%
ranges, which cover the luck of the draw only, not a reader's mistakes. Where no titles labeled political were read, the part that holds is that of the
other subs together, without r/HistoryMemes, whose titles are mostly about the past (H). Galleries can't be opened (our copy has only their page's
address) and are taken to hide as much as single pictures; `score` also tries that they hide nothing, that borderline pictures are political, and round
b's pictures alone.

Usage: python3 scripts/quiet_read.py list          -> data/out/deep/quiet_subs.json
       python3 scripts/quiet_read.py fetch a|b     -> data/images/_quiet_read/<id>.jpg, <round>/<reader>_NN.jpg and key_<round>.json
       python3 scripts/quiet_read.py score         -> prints, and writes data/out/deep/quiet_read_score.json

Removed-unseen posts are left out (reaction_series.unseen). Only pictures on i.redd.it that still exist can be read, a GIF by its first frame; the next one
drawn takes a missing one's place.
"""
import json, pathlib, random, statistics as st, sys, textwrap
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import day_of, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.images import fetch_image, session
from music_series import labels
from overview_series import WINTERS
from reaction_series import unseen

PHOTO = ["itookapicture", "FoodPorn", "EarthPorn", "tattoos", "food", "rarepuppers", "cats", "aww"]
MEASURED = ["memes"]  # from its images, by scripts/deep_series.py
HIDDEN, TITLED = 2, 0.10
READERS, AGAIN = {"a": 4, "b": 5}, 15
DRAWS, PAST = 20000, "HistoryMemes"
MONTHS = {"w24": ("2023-12", "2024-01", "2024-02"), "w26": ("2025-12", "2026-01", "2026-02")}
DIR, OUT = pathlib.Path("data/images/_quiet_read"), pathlib.Path("data/out/deep")
LIST, SCORE = OUT / "quiet_subs.json", OUT / "quiet_read_score.json"
assert all((m[0], m[-1]) == tuple(WINTERS[w]) for w, m in MONTHS.items())
is_picture = lambda p: any(x in (p.get("url") or "") for x in ("//i.redd.it/", "/gallery/", "imgur.com"))


def front(sub, w):
    """the seen posts of a winter's front page, with their labels"""
    lab = labels(pathlib.Path(f"data/out/frontpage/{sub}.labels.jsonl"))
    ps = [p for m in MONTHS[w] for day in top_of_days(read_posts(pathlib.Path(f"data/census/{sub}/{m}.jsonl.zst")), 10).values() for p in day]
    return [p | {"label": lab.get(p["id"])} for p in ps]


def count(sub):
    out = {}
    for w in MONTHS:
        c = Counter()
        for p in front(sub, w):
            c["n"] += 1; c["pics"] += is_picture(p)
            if not unseen(p) and p["label"]:
                k = "pic" if is_picture(p) else "rest"
                c[k] += 1; c[k + "_pol"] += p["label"] != "O"
                if k == "pic" and "//i.redd.it/" not in p["url"]:  # a gallery or imgur: can't be read
                    c["closed"] += 1; c["closed_pol"] += p["label"] != "O"
        out[w] = dict(c)
    return sub, out


def listing():
    rows = [r for r in json.loads(pathlib.Path("data/out/overview.json").read_text())["rows"] if r["kind"] != "topical" and not r["rose"]]
    with ProcessPoolExecutor(4) as ex:
        got = dict(ex.map(count, [r["sub"] for r in rows if r["source"] == "full"]))
    subs = {s: c for s, c in got.items() if c["w26"]["pics"] >= c["w26"]["n"] / 2}
    LIST.write_text(json.dumps({"not_risen": len(rows), "no_links": sum(r["source"] != "full" for r in rows), "subs": subs}))
    print(len(rows), "not risen,", len(rows) - len(got), "without links,", len(subs), "of pictures:", *subs)


def hidden():
    """political pictures found in round a, per sub, those read twice counted once"""
    found = {t["id"]: t["sub"] for t, r in readings("a") if r == "P"}
    return Counter(found.values())


def jobs(name):
    """(sub, winter, political by title?, how many)"""
    if name == "a":
        return [(s, "w26", False, 16 if s in PHOTO else 36) for s in json.loads(LIST.read_text())["subs"] if s not in MEASURED]
    subs, out = json.loads(LIST.read_text())["subs"], []
    for s, n in sorted(hidden().items()):
        if n < HIDDEN:
            out += [(s, "w26", False, 30)]
            continue
        out += [(s, "w24", False, 48), (s, "w26", False, 24)]
        if any(c["pic_pol"] >= TITLED * c["pic"] for c in subs[s].values()):
            out += [(s, w, True, 10) for w in MONTHS]
    return out


def pool_of(job):
    sub, w, pol, _ = job
    ps = sorted((p for p in front(sub, w) if p["label"] and not unseen(p) and "//i.redd.it/" in p["url"] and (p["label"] != "O") == pol), key=lambda p: p["id"])
    random.Random(f"{sub}-{w}-{pol}-quiet").shuffle(ps)
    return [{"id": p["id"], "url": p["url"], "sub": sub, "winter": w, "label": p["label"], "day": day_of(p).isoformat(), "title": p["title"]} for p in ps]


def fetch(name):
    s = session()
    s.headers["User-Agent"] = "python-research"
    DIR.mkdir(parents=True, exist_ok=True)
    todo, old = jobs(name), {t["id"] for t in key("a")["tiles"]} if name == "b" else set()
    with ProcessPoolExecutor(4) as ex:
        pools = [[p for p in ps if p["id"] not in old] for ps in ex.map(pool_of, todo)]

    def picture(p):
        f = DIR / f"{p['id']}.jpg"
        if not f.exists():
            data, _ = fetch_image(s, p["url"])
            if not data:
                return False
            f.write_bytes(data)
        return True

    def draw(a):
        (sub, w, pol, per), pool = a
        got, i = [], 0
        while len(got) < per and i < len(pool):
            got += [pool[i]] if picture(pool[i]) else []
            i += 1
        return got, [sub, w, pol, len(got), i, len(pool)]

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(draw, zip(todo, pools)))
    tiles, tried = [t for got, _ in res for t in got], [r for _, r in res]
    for r in tried:
        print("sub, winter, political title, read, tried, pool:", *r)
    photo = [t for t in tiles if t["sub"] in PHOTO]
    tiles = [t for t in tiles if t["sub"] not in PHOTO]
    rnd = random.Random("quiet-" + name)
    rnd.shuffle(tiles); rnd.shuffle(photo)
    parts = [tiles[i::READERS[name]] for i in range(READERS[name])]
    piles = [p + rnd.sample(parts[i - 1], AGAIN) for i, p in enumerate(parts)]
    for p in piles:
        rnd.shuffle(p)
    piles = {f"{i + 1}": p for i, p in enumerate(piles)} | ({"photo": photo} if photo else {})
    (DIR / name).mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(sheets, *zip(*[(name, r, p, 4 if r == "photo" else 3) for r, p in piles.items()])))
    (DIR / f"key_{name}.json").write_text(json.dumps({"tiles": [t | {"reader": r, "number": i} for r, p in piles.items() for i, t in enumerate(p)], "tried": tried}, ensure_ascii=False))
    print({r: len(p) for r, p in piles.items()})


def sheets(name, reader, tiles, side):
    from PIL import Image, ImageDraw, ImageFont
    font, w = ImageFont.truetype("DejaVuSans.ttf", 16), 1560 // side
    for n in range(0, len(tiles), side * side):
        sheet = Image.new("RGB", (side * w, side * (w + 50)), "white")
        d = ImageDraw.Draw(sheet)
        for j, t in enumerate(tiles[n:n + side * side]):
            x, y = j % side * w, j // side * (w + 50)
            im = Image.open(DIR / f"{t['id']}.jpg")
            im.thumbnail((w - 8, w - 4))
            sheet.paste(im, (x + 4, y + 50))
            d.text((x + 4, y + 2), "\n".join(textwrap.wrap(f"[{n + j}] {t['title']}", w // 9)[:2]), fill="black", font=font)
        sheet.save(DIR / name / f"{reader}_{n // side ** 2:02d}.jpg", quality=88)


def key(name):
    return json.loads((DIR / f"key_{name}.json").read_text())


def readings(name):
    """(tile, letter) for every reading of a round, doubles included"""
    got = {f.stem.rsplit("_", 1)[1]: json.loads(f.read_text()) for f in OUT.glob(f"quiet_read_{name}_*.json")}
    return [(t, got[t["reader"]][str(t["number"])]) for t in key(name)["tiles"] if t["reader"] in got]


def score():
    out = {"list": json.loads(LIST.read_text()), "hidden": HIDDEN, "rounds": {}}
    for name in "ab":
        if not list(OUT.glob(f"quiet_read_{name}_*.json")):
            continue
        n, seen, pairs = defaultdict(Counter), {}, Counter()
        for t, r in readings(name):
            if t["id"] in seen:
                pairs["".join(sorted(seen[t["id"]] + r))] += 1
                continue
            seen[t["id"]] = r
            n[f"{t['sub']} {t['winter']} {'pol' if t['label'] != 'O' else 'oth'}"][r] += 1
        out["rounds"][name] = {"counts": {k: dict(v) for k, v in n.items()}, "twice": dict(pairs), "tried": key(name)["tried"]}
        for k, v in sorted(n.items()):
            print(name, f"{k:36}", dict(v))
        print(name, "read twice:", dict(pairs))
    out["estimates"] = estimates(out)
    if "b" in out["rounds"]:
        as_political = {n: x | {"counts": {k: {"P": v.get("P", 0) + v.get("B", 0), "O": v.get("O", 0) + v.get("H", 0)} for k, v in x["counts"].items()}} for n, x in out["rounds"].items()}
        print("-- borderline counted as political"); out["borderline_political"] = estimates(out | {"rounds": as_political})
        print("-- galleries hide nothing"); out["closed_nothing"] = estimates(out, False)
        print("-- the new pictures of round b alone"); out["round_b_only"] = estimates(out | {"rounds": {"b": out["rounds"]["b"]}})
    SCORE.write_text(json.dumps(out))


def estimates(d, closed_hide=True):
    """per sub with both winters read: the front page's political share by its titles and with the readings, and the change, each with a 95% range"""
    if "b" not in d["rounds"]:
        return {}
    total = lambda sub, w, kind: sum((Counter(r["counts"].get(f"{sub} {w} {kind}")) for r in d["rounds"].values()), Counter())
    subs = sorted({k.split()[0] for k in d["rounds"]["b"]["counts"] if " w24 " in k})
    holds = {s: total(s, "w24", "pol") + total(s, "w26", "pol") for s in subs}
    others = sum((c for s, c in holds.items() if s != PAST), Counter())
    rnd, out = random.Random(2026), {}
    beta = lambda c: [rnd.betavariate(c["P"] + .5, sum(c.values()) - c["P"] + .5) for _ in range(DRAWS)]
    part = lambda c: c["P"] / sum(c.values())
    cut = lambda xs: [sorted(xs)[int(DRAWS * q)] for q in (.025, .975)]
    for s in subs:
        hold, sims, row = holds[s] if holds[s] else others, {}, {}
        good = beta(hold)
        for w in MONTHS:
            c, o = d["list"]["subs"][s][w], total(s, w, "oth")
            closed = 0 if closed_hide else c.get("closed", 0) - c.get("closed_pol", 0)
            share = lambda g, m: (c["pic_pol"] * g + (c["pic"] - c["pic_pol"] - closed) * m + c.get("rest_pol", 0)) / (c["pic"] + c.get("rest", 0))
            sims[w] = [share(g, m) for g, m in zip(good, beta(o))]
            row[w] = {"title": (c["pic_pol"] + c.get("rest_pol", 0)) / (c["pic"] + c.get("rest", 0)), "read": share(part(hold), part(o)), "range": cut(sims[w]), "hidden": [o["P"], sum(o.values())]}
        diff = [b - a for a, b in zip(sims["w24"], sims["w26"])]
        row |= {"holds": [hold["P"], sum(hold.values())], "own": bool(holds[s]), "change": row["w26"]["read"] - row["w24"]["read"], "range": cut(diff),
                "over10": st.fmean(x >= .10 for x in diff)}
        out[s] = row
        print(f"{s:22} title {row['w24']['title']:.0%} -> {row['w26']['title']:.0%}  read {row['w24']['read']:.0%} -> {row['w26']['read']:.0%}  change {row['change']:+.0%}",
              [f"{x:+.0%}" for x in row["range"]], f"P(10 points or more) {row['over10']:.0%}", "hidden", row["w24"]["hidden"], row["w26"]["hidden"], "titles that hold", row["holds"])
    return out


if __name__ == "__main__":
    {"list": listing, "fetch": lambda: fetch(sys.argv[2]), "score": score}[sys.argv[1]]()
