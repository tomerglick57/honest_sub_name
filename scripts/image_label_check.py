"""Checks on the vision labels (honest_sub.image_topic).

  pilot     a seeded sample of fetched front-page images, stratified by era,
            labeled one at a time, in batches of 4, 8 and 16, and one at a
            time with reasoning on (the reference, as frontpage_validate.py
            uses for titles). Picks the production batch size.
  validate  after production: a sample stratified by era and production label
            (PER_CELL each), re-labeled one at a time with reasoning on.
  repeat    replays K production batches exactly (same images, same order).
  sheet     contact sheets of a stratified sample for a human audit:
            numbered tiles in data/out/image_check/sheets/, key in _key.json.

All write to data/out/image_check/<sub>.<mode>.jsonl and are resumable.
"""
import argparse, concurrent.futures as cf, json, pathlib, random, sys, threading, time
from collections import Counter, defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.image_topic import MODEL, label_batch
from honest_sub.llm import LMStudio

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from frontpage_image_label import fetched, selection
from frontpage_validate import kappa

OUT = pathlib.Path("data/out/image_check")
ERAS = ("2012-15", "2016-19", "2020-23", "2024-26")
era = lambda m: "2012-15" if m < "2016" else "2016-19" if m < "2020" else "2020-23" if m < "2024" else "2024-26"
pol = lambda l: "O" if l == "O" else "pol"


def month_of(cdir, ids):
    """id -> YYYY-MM for the selected posts (from the census selection)."""
    want, out = set(ids), {}
    from honest_sub.harvest import read_posts
    for f in sorted(cdir.glob("*.jsonl.zst")):
        for p in read_posts(f):
            if p["id"] in want:
                out[p["id"]] = f.name[:7]
    return out


def load(path):
    rows = {}
    for ln in path.read_text().splitlines() if path.exists() else []:
        try:
            r = json.loads(ln); rows[r["id"]] = r
        except (json.JSONDecodeError, KeyError):
            pass
    return rows


def agree(rows, a, b):
    pr = [(r[a], r[b]) for r in rows if r.get(a) and r.get(b)]
    if not pr:
        return "n=0"
    bp = [(pol(x), pol(y)) for x, y in pr]
    return (f"n={len(pr)} political-vs-not {sum(x == y for x, y in bp) / len(bp):.1%} (k {kappa(bp):.2f}), "
            f"4-way {sum(x == y for x, y in pr) / len(pr):.1%} (k {kappa(pr):.2f})")


def run_labels(idir, items, key, size, conc, reasoning, rows, outp, lock):
    """Label `items` (ids) in chunks of `size`, storing the result under `key`."""
    todo = [i for i in items if key not in rows.get(i, {})]
    tls = threading.local()
    secs = []

    def work(chunk):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio(model=MODEL)
        t = time.time()
        try:
            labs = label_batch(tls.lm, [(idir / f"{i}.jpg").read_bytes() for i in chunk], reasoning=reasoning)
        except Exception as e:
            print(f"  !! {key} {type(e).__name__}: {str(e)[:100]}", flush=True)
            return
        secs.append((time.time() - t, len(chunk)))
        with lock, open(outp, "a") as fh:
            for i, l in zip(chunk, labs):
                rows.setdefault(i, {"id": i})[key] = l
                fh.write(json.dumps({"id": i, key: l}) + "\n")

    with cf.ThreadPoolExecutor(conc) as ex:
        list(ex.map(work, [todo[k:k + size] for k in range(0, len(todo), size)]))
    if secs:
        print(f"  {key}: {len(todo)} images, {sum(n for _, n in secs) / sum(s for s, _ in secs) * conc:.1f} images/s "
              f"at {conc} concurrent", flush=True)


def merge(path):
    rows = defaultdict(dict)
    for ln in path.read_text().splitlines() if path.exists() else []:
        r = json.loads(ln); rows[r["id"]].update(r)
    return dict(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("pilot", "validate", "repeat", "sheet"))
    ap.add_argument("sub")
    ap.add_argument("--per-era", type=int, default=60)
    ap.add_argument("--per-cell", type=int, default=25)
    ap.add_argument("--batches", type=int, default=40)
    ap.add_argument("--concurrency", type=int, default=2)
    args = ap.parse_args()

    cdir = pathlib.Path("data/census") / args.sub
    idir = pathlib.Path("data/images") / args.sub
    OUT.mkdir(parents=True, exist_ok=True)
    outp = OUT / f"{args.sub}.{args.mode}.jsonl"
    rows, lock = merge(outp), threading.Lock()
    fp, _ = selection(cdir, args.sub, 10, 0, "0000-00", "9999-99")
    st = fetched(idir)
    have = [i for i in fp if st.get(i)]
    prod = load(pathlib.Path("data/out/frontpage") / f"{args.sub}.img_labels.jsonl")

    if args.mode == "pilot":
        mon = month_of(cdir, have)
        by = defaultdict(list)
        for i in have:
            by[era(mon[i])].append(i)
        rng, pick = random.Random("image-pilot-v1"), []
        for e in ERAS:
            ids = sorted(by[e]); rng.shuffle(ids); pick += ids[:args.per_era]
        for i in pick:
            rows.setdefault(i, {"id": i})["month"] = mon[i]
        print(f"pilot: {len(pick)} images, {Counter(era(mon[i]) for i in pick)}", flush=True)
        for key, size, reasoning in (("b1", 1, False), ("b4", 4, False), ("b8", 8, False),
                                     ("b16", 16, False), ("ref", 1, True)):
            run_labels(idir, pick, key, size, args.concurrency, reasoning, rows, outp, lock)
        sel = [rows[i] for i in pick]
        for key in ("b1", "b4", "b8", "b16"):
            print(f"{key:>4} vs reference: {agree(sel, key, 'ref')}")
            print(f"{key:>4} vs single:    {agree(sel, key, 'b1')}")
        print("labels:", {k: dict(Counter(r.get(k) for r in sel)) for k in ("b1", "b8", "ref")})

    elif args.mode == "validate":
        mon = month_of(cdir, [i for i in have if i in prod])
        cells = defaultdict(list)
        for i in mon:
            cells[(era(mon[i]), prod[i]["label"])].append(i)
        rng, pick = random.Random("image-validate-v1"), []
        for key in sorted(cells):
            ids = sorted(cells[key]); rng.shuffle(ids); pick += ids[:args.per_cell]
        print("cells:", {f"{e}/{l}": min(len(v), args.per_cell) for (e, l), v in sorted(cells.items())}, flush=True)
        run_labels(idir, pick, "ref", 1, args.concurrency, True, rows, outp, lock)
        sel = [{**rows[i], "fast": prod[i]["label"], "month": mon[i]} for i in pick if "ref" in rows.get(i, {})]
        for name, s in [("all", sel)] + [(e, [r for r in sel if era(r["month"]) == e]) for e in ERAS]:
            print(f"{name:8s} production vs reference: {agree(s, 'fast', 'ref')}")
        print("confusion production->reference:", Counter((r["fast"], r["ref"]) for r in sel).most_common())

    elif args.mode == "repeat":
        batches = defaultdict(list)
        for i, r in prod.items():
            if r.get("b"):
                batches[r["b"]].append(i)
        keys = sorted(batches); random.Random("image-repeat-v1").shuffle(keys)
        tls = threading.local()

        def work(b):
            if not hasattr(tls, "lm"):
                tls.lm = LMStudio(model=MODEL)
            ids = batches[b]
            labs = label_batch(tls.lm, [(idir / f"{i}.jpg").read_bytes() for i in ids])
            with lock, open(outp, "a") as fh:
                for i, l in zip(ids, labs):
                    rows.setdefault(i, {"id": i})["again"] = l
                    fh.write(json.dumps({"id": i, "again": l}) + "\n")

        todo = [b for b in keys[:args.batches] if any("again" not in rows.get(i, {}) for i in batches[b])]
        with cf.ThreadPoolExecutor(args.concurrency) as ex:
            list(ex.map(work, todo))
        sel = [{**rows[i], "fast": prod[i]["label"]} for b in keys[:args.batches] for i in batches[b] if i in rows]
        print(f"repeat of {args.batches} production batches: {agree(sel, 'fast', 'again')}")

    elif args.mode == "sheet":
        from PIL import Image, ImageDraw
        mon = month_of(cdir, [i for i in have if i in prod])
        cells = defaultdict(list)
        for i in mon:
            cells[(era(mon[i]), prod[i]["label"])].append(i)
        rng, pick = random.Random("image-sheet-v1"), []
        for key in sorted(cells):
            ids = sorted(cells[key]); rng.shuffle(ids); pick += ids[:args.per_cell]
        rng.shuffle(pick)  # the auditor must not see which label a tile carries
        sdir = OUT / "sheets" / args.sub
        sdir.mkdir(parents=True, exist_ok=True)
        key = {}
        for s in range(0, len(pick), 6):
            sheet = Image.new("RGB", (3 * 520, 2 * 560), "white")
            d = ImageDraw.Draw(sheet)
            for j, i in enumerate(pick[s:s + 6]):
                im = Image.open(idir / f"{i}.jpg"); im.thumbnail((510, 520))
                x, y = (j % 3) * 520, (j // 3) * 560
                sheet.paste(im, (x + 5, y + 35))
                d.rectangle([x, y, x + 60, y + 30], fill="black")
                d.text((x + 8, y + 6), str(s + j), fill="white", font_size=22)
                key[s + j] = {"id": i, "month": mon[i], "label": prod[i]["label"]}
            sheet.save(sdir / f"sheet_{s // 6:03d}.jpg", quality=80)
        (sdir / "_key.json").write_text(json.dumps(key, indent=0))
        print(f"{len(pick)} tiles in {sdir}", flush=True)


if __name__ == "__main__":
    main()
