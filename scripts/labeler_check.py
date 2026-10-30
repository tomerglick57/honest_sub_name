"""Which labeler for the subs still to screen: Jev (now jev-1.14.0), Clef-Flash, or gemma alone, checked per sub.

The ~76 subs on the audit page that were never screened need the screening's front-page labels, and the labeler
sets the cost: gemma alone on the shared LAN host does ~4,500 titles/hr at 2 concurrent. The screening used
gemma alone or the hybrid (Jev's answer at confidence >= 0.8, gemma fast below it), the last batch through
Jevstiller. Since then TypeSafe answers with jev-1.14.0, a version the 0.8 gate was not set on and Jevstiller's
students were not taught, and Clef-Flash -- open weights, Jev-compatible, about Jev's quality on r/pics
(scripts/clef_trial.py) -- labels ~11 titles/s in batches on the local GPU (scripts/clef_label.py). A candidate
is a hybrid: its first model's answer at confidence >= gate, gemma fast below. Two sets of items, both in
data/out/labeler_check/items.jsonl:

  * trial: the 1,011 r/pics titles of the TypeSafe and Clef trials. On their 261-title validation set gemma also
    ran with reasoning, the configuration that passed the project's gates: the reference (no human labels
    exist). Accuracy is read here.
  * sub: for each screened sub and r/pics, a seeded sample of front-page titles from the screening's window
    (2023-01 to 2026-08), stratified by period (2023 / 2024 on) and production label: up to 150 O and 60 each
    of P, L and R per period, each item weighted by its stratum's size. A candidate's estimate of the published
    numbers (political share 2023 and 2024 on; L and R since 2024) is compared with production's on the same
    items, so the difference is paired and its sampling error small. Comparability is read here.

Pass bar, set before the run (the Jevstiller trial's): no sub's political share moving more than 1 pp in
either period; L and R since 2024 within 10% wherever production has >= 100. A move beyond the bar fails only
when it stays beyond it after allowing for sampling error (95%); otherwise it is reported as unresolved.

  python3 scripts/labeler_check.py sample
  python3 scripts/labeler_check.py jev       # live Jev, straight to TypeSafe, not through Jevstiller: ~$0.02 per 1k titles
  uv run scripts/clef_label.py data/out/labeler_check/items.jsonl data/out/labeler_check/clef.jsonl
  python3 scripts/labeler_check.py gemma     # items without a gemma label, LAN host, 2 concurrent
  python3 scripts/labeler_check.py gemma --repeat 400   # production's gemma titles again: same labels today?
  python3 scripts/labeler_check.py context   # the same titles with other batch-mates (needs --repeat first)
  python3 scripts/labeler_check.py replay    # the first production batches of gemma-only subs, title for title
  python3 scripts/labeler_check.py stream WhitePeopleTwitter [--order shuffle]   # a whole front page, gemma alone
  LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/labeler_check.py model   # every item on another LAN model
  python3 scripts/labeler_check.py report    # also written to data/out/labeler_check/report.txt
"""
import argparse, concurrent.futures as cf, json, math, os, pathlib, random, statistics, sys, threading, time
from collections import Counter, defaultdict
from itertools import groupby

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from honest_sub.frontpage import top_of_days  # noqa: E402
from honest_sub.harvest import read_posts  # noqa: E402
from pics_monitor import REACTION  # noqa: E402
from typesafe_trial import kappa, pol  # noqa: E402

OUT = ROOT / "data/out/labeler_check"
ITEMS, JEV, CLEF, GEMMA, REPEAT = (OUT / f for f in ("items.jsonl", "jev.jsonl", "clef.jsonl", "gemma.jsonl",
                                                      "gemma_repeat.jsonl"))
FP = ROOT / "data/out/frontpage"
LO, HI = "2023-01", "2026-08"  # the screening's window
CAP = {"O": 150, "P": 60, "L": 60, "R": 60}
SEED = "labeler-check-v1"
GATES = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95)
GEMMA_PER_HOUR = 30000  # fast settings at 2 concurrent (the host is shared): 9,572 titles in 1,049 s on 2026-10-23
                        # (~4,500/hr in September; the same labels -- production batches replay identically)
period = lambda m: "2023" if m < "2024-01" else "2024+"


def load(path):
    rows = []
    if path.exists():
        for ln in path.read_text().splitlines():
            try:
                rows.append(json.loads(ln))
            except json.JSONDecodeError:
                pass  # a line cut short by a kill mid-write
    return rows


def by_id(path):
    return {r["id"]: r for r in load(path)}


def sub_items(sub):
    """One sub's sample and its stratum sizes (runs in a worker process)."""
    prod = by_id(FP / f"{sub}.labels.jsonl")
    pop = defaultdict(list)
    for f in sorted((ROOT / "data/census" / sub).glob("*.jsonl.zst")):
        m = f.name[:7]
        if LO <= m <= HI:
            for ps in top_of_days(read_posts(f), 10).values():
                for p in ps:
                    if p["id"] in prod:
                        pop[(period(m), prod[p["id"]]["label"])].append((p, m))
    items = []
    for (per, lab), xs in sorted(pop.items()):
        xs.sort(key=lambda x: x[0]["id"])
        pick = random.Random(f"{SEED}-{sub}-{per}-{lab}").sample(xs, min(CAP[lab], len(xs)))
        for p, m in pick:
            r = prod[p["id"]]
            mm = r.get("m", "")
            it = {"set": "sub", "sub": sub, "id": p["id"], "month": m, "period": per, "stratum": lab,
                  "w": len(xs) / len(pick), "title": " ".join((p.get("title") or "").split())[:220],
                  "prod": lab, "prod_m": mm, "gemma": lab if mm.startswith("gemma") else None}
            if mm.startswith("jev-"):  # Jev decided (the gemma rows of a hybrid sub keep Jev's answer as "jev")
                it["jev13"], it["jev13_conf"] = lab, r.get("conf")
            elif "jev" in r:
                it["jev13"], it["jev13_conf"] = r["jev"], r.get("conf")
            items.append(it)
    return sub, items, {f"{per} {lab}": len(xs) for (per, lab), xs in sorted(pop.items())}


def trial_items():
    clef = by_id(FP / "pics.clef-flash.jsonl")
    out = []
    for r in load(FP / "pics.typesafe.jsonl"):
        c = clef.get(r["id"], {})
        out.append({"set": "trial", "sub": "pics", "id": r["id"], "month": r["month"], "title": r["title"],
                    "flair": r.get("flair", ""), "prod": r["fast"], "prod_m": "gemma-4-31b-qat/no-reasoning/t0/v1",
                    "gemma": r["fast"], "slow": r.get("slow"), "jev13": r["jev"], "jev13_conf": r["conf"],
                    "clef_served": c.get("clef"), "clef_served_conf": c.get("conf")})
    return out


def cmd_sample(a):
    OUT.mkdir(parents=True, exist_ok=True)
    subs = sorted([f.stem for f in (ROOT / "data/out/screen").glob("*.json")] + ["pics"], key=str.lower)
    items, strata = trial_items(), {}
    with cf.ProcessPoolExecutor(a.workers) as ex:
        for sub, its, sizes in ex.map(sub_items, subs):
            items += its
            strata[sub] = sizes
            print(f"  r/{sub}: {len(its)} items from {sum(sizes.values()):,} front-page titles", flush=True)
    ITEMS.write_text("".join(json.dumps(it) + "\n" for it in items))
    (OUT / "strata.json").write_text(json.dumps(strata, indent=1))
    need = {it["id"] for it in items if it["gemma"] is None}
    print(f"{len(items):,} items, {len({it['id'] for it in items}):,} distinct titles, "
          f"{len(need):,} without a gemma label -> {ITEMS}")


def cmd_jev(a):
    if os.environ.get("TYPESAFE_BASE_URL"):
        sys.exit("unset TYPESAFE_BASE_URL: this asks Jev itself (Jevstiller's students learned jev-1.13.0)")
    from honest_sub.topic_jev import label_one
    from honest_sub.typesafe import TypeSafe
    titles = {}
    for it in load(ITEMS):
        titles.setdefault(it["id"], it["title"])
    done = set(by_id(JEV))
    todo = [(i, t) for i, t in titles.items() if i not in done]
    print(f"{len(done):,} done, {len(todo):,} to ask (about ${len(todo) * 501 * 0.042e-6:.2f})", flush=True)
    ts, lock, t0, n = TypeSafe(), threading.Lock(), time.time(), [0]

    def one(x):
        i, t = x
        try:
            lab, conf, tag = label_one(ts, t)
        except Exception as e:
            print(f"  !! {i}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            return
        with lock, JEV.open("a") as fh:
            fh.write(json.dumps({"id": i, "label": lab, "conf": round(conf, 4), "m": tag}) + "\n")
            n[0] += 1
            if n[0] % 2000 == 0:
                print(f"  {n[0]:,}/{len(todo):,}  {n[0] / (time.time() - t0):.1f}/s", flush=True)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(one, todo))
    print(f"jev done: {n[0]:,} in {time.time() - t0:.0f}s; versions {dict(Counter(r['m'] for r in load(JEV)))}")


def cmd_gemma(a):
    """Gemma fast for every item without a production gemma label: first the ones a candidate hybrid sends to
    gemma (Jev below 0.9 or Clef below 0.8, or no answer yet), then the rest, for the gemma-alone baseline.
    Batches of 40 titles from one sub, as the screening sent them. --repeat N instead labels N items that
    production already labeled with gemma (gemma_repeat.jsonl): is the host still giving production's labels?"""
    from honest_sub.llm import LMStudio
    from honest_sub.topic import MODEL_TAG, label_batch
    items = load(ITEMS)
    if a.repeat:
        out = REPEAT
        done = set(by_id(out))
        pool = sorted({it["id"]: it for it in items if it["set"] == "sub" and it["gemma"]}.values(), key=lambda it: it["id"])
        pick = random.Random(f"{SEED}-repeat").sample(pool, min(a.repeat, len(pool)))
        order = sorted((it for it in pick if it["id"] not in done), key=lambda it: (it["sub"], it["id"]))
        group = lambda it: it["sub"]
        print(f"repeat: {len(done):,} done, {len(order):,} to label", flush=True)
    else:
        out = GEMMA
        jev, clef, done = by_id(JEV), by_id(CLEF), set(by_id(out))
        need = {}
        for it in items:
            if it["gemma"] is None and it["id"] not in done:
                need.setdefault(it["id"], it)

        def urgent(it):
            j, c = jev.get(it["id"]), clef.get(it["id"])
            return not j or not c or j["conf"] < 0.9 or c["conf"] < 0.8

        order = sorted(need.values(), key=lambda it: (not urgent(it), it["sub"], it["id"]))
        group = lambda it: (urgent(it), it["sub"])
        print(f"{len(done):,} done, {len(order):,} to label ({sum(urgent(it) for it in order):,} needed by a "
              f"hybrid first)", flush=True)
    chunks = []
    for _, grp in groupby(order, key=group):
        grp = list(grp)
        chunks += [grp[k:k + 40] for k in range(0, len(grp), 40)]
    print(f"{len(chunks)} batches at {a.concurrency} concurrent", flush=True)
    lock, tls, t0, n = threading.Lock(), threading.local(), time.time(), [0]

    def work(chunk):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio()
        try:
            labs = label_batch(tls.lm, [c["title"] for c in chunk])
        except Exception as e:
            print(f"  !! batch of {len(chunk)} ({chunk[0]['sub']}): {type(e).__name__}: {str(e)[:120]}", flush=True)
            return
        with lock, out.open("a") as fh:
            for c, l in zip(chunk, labs):
                fh.write(json.dumps({"id": c["id"], "label": l, "m": MODEL_TAG}) + "\n")
            n[0] += len(chunk)
            print(f"  +{n[0]:,}/{len(order):,}  {n[0] / (time.time() - t0) * 3600:,.0f}/hr", flush=True)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(work, chunks))
    print(f"gemma done: {n[0]:,} in {time.time() - t0:.0f}s")


def cmd_model(a):
    """Every item, trial and sub, labeled by the LAN model LMS_MODEL names, in batches of 40 from one sub as the
    screening sent them; the report scores it as "<model> alone". Added 2026-10-30 for gemma-4-26b-a4b-qat, the
    model the host had loaded for r/videos' deep dive. -> data/out/labeler_check/<model>.jsonl"""
    from honest_sub.llm import MODEL
    from honest_sub.topic import MODEL_TAG
    out = OUT / f"{MODEL.split('/')[-1]}.jsonl"
    done = set(by_id(out))
    todo = sorted({it["id"]: it for it in load(ITEMS) if it["id"] not in done}.values(), key=lambda it: (it["sub"], it["id"]))
    chunks = []
    for _, grp in groupby(todo, key=lambda it: it["sub"]):
        grp = list(grp)
        chunks += [[(it["id"], it["title"], True) for it in grp[k:k + 40]] for k in range(0, len(grp), 40)]
    print(f"{MODEL}: {len(done):,} done, {len(todo):,} titles in {len(chunks)} batches at {a.concurrency} concurrent",
          flush=True)
    t0 = time.time()
    for k in range(0, len(chunks), 50):  # written every 50 batches, so a kill loses little
        got = gemma_batches(chunks[k:k + 50], a.concurrency)
        with out.open("a") as fh:
            fh.writelines(json.dumps({"id": i, "label": l, "m": MODEL_TAG}) + "\n" for i, l in got.items())
        print(f"  {min(k + 50, len(chunks))}/{len(chunks)} batches, {time.time() - t0:.0f}s", flush=True)


def gemma_batches(batches, concurrency):
    """batches: lists of (id, title, keep). Labels each batch with gemma; returns {id: label} for kept titles."""
    from honest_sub.llm import LMStudio
    from honest_sub.topic import label_batch
    got, lock, tls = {}, threading.Lock(), threading.local()

    def work(b):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio()
        for attempt in range(3):
            try:
                labs = label_batch(tls.lm, [t for _, t, _ in b])
                break
            except Exception as e:
                print(f"  !! batch ({attempt + 1}/3): {type(e).__name__}: {str(e)[:100]}", flush=True)
        else:
            return
        with lock:
            got.update({i: l for (i, _, keep), l in zip(b, labs) if keep})

    with cf.ThreadPoolExecutor(concurrency) as ex:
        list(ex.map(work, batches))
    return got


def cmd_context(a):
    """How much gemma's label for a title depends on the other 39 in its batch, on the --repeat titles:
    (A) the repeat's own batches again; (B) the same titles shuffled across subs; (C) each sub-period's titles
    four at a time among 36 draws from that sub-period's sample, weighted to its front page. -> context.json"""
    items = load(ITEMS)
    rep = by_id(REPEAT)
    if not rep:
        sys.exit("run `gemma --repeat 400` first")
    R = sorted({it["id"]: it for it in items if it["set"] == "sub" and it["gemma"] and it["id"] in rep}.values(),
               key=lambda it: (it["sub"], it["id"]))
    tri = lambda it: (it["id"], it["title"], True)
    A = [[tri(it) for it in g[k:k + 40]] for _, g in ((s, list(g)) for s, g in groupby(R, key=lambda it: it["sub"]))
         for k in range(0, len(g), 40)]
    S = R[:]
    random.Random("ctx-B").shuffle(S)  # the seeds of the first run, 2026-10-23
    B = [[tri(it) for it in S[k:k + 40]] for k in range(0, len(S), 40)]
    pool = defaultdict(list)
    for it in items:
        if it["set"] == "sub":
            pool[(it["sub"], it["period"])].append(it)
    rng, C = random.Random("ctx-C"), []
    for key, g in groupby(sorted(R, key=lambda it: (it["sub"], it["period"], it["id"])), key=lambda it: (it["sub"], it["period"])):
        g = list(g)
        for k in range(0, len(g), 4):
            keep = g[k:k + 4]
            ids = {it["id"] for it in keep}
            cand = [it for it in pool[key] if it["id"] not in ids]
            b = [(it["id"], it["title"], False) for it in rng.choices(cand, weights=[it["w"] for it in cand], k=36)]
            b += [tri(it) for it in keep]
            rng.shuffle(b)
            C.append(b)
    res = {}
    for name, batches in (("A", A), ("B", B), ("C", C)):
        res[name] = gemma_batches(batches, a.concurrency)
        print(f"  {name}: {len(res[name])} titles labeled", flush=True)
    (OUT / "context.json").write_text(json.dumps(res))


def cmd_replay(a):
    """The first five production batches of gemma-only subs, title for title: does the host still give
    production's labels? A batch of 40 is a contiguous block of rows in the labels file, in batch order."""
    out = {}
    for sub in a.subs or ["funny", "videos", "AdviceAnimals"]:
        rows = load(FP / f"{sub}.labels.jsonl")[:200]
        if not all(r.get("m", "").startswith("gemma") for r in rows):
            sys.exit(f"r/{sub}: its first 200 rows were not all labeled by gemma")
        title = {}
        for f in sorted((ROOT / "data/census" / sub).glob("*.jsonl.zst")):
            title.update((p["id"], p.get("title") or "") for p in read_posts(f))
        got = gemma_batches([[(r["id"], title[r["id"]], True) for r in rows[k:k + 40]] for k in range(0, 200, 40)],
                            a.concurrency)
        out[sub] = {"same": sum(got.get(r["id"]) == r["label"] for r in rows), "n": len(rows)}
        print(f"  r/{sub}: {out[sub]['same']}/{out[sub]['n']} labels as production", flush=True)
    (OUT / "replay.json").write_text(json.dumps(out))


def window_front_page(sub):
    """The window's front-page titles of one sub, in the order frontpage_label.py queues them: months in the
    census's completion order, each month's days in order, each day's top 10 by rank."""
    from frontpage_label import completion_order
    cdir = ROOT / "data/census" / sub
    out = []
    for m in completion_order(cdir):
        if LO <= m <= HI:
            for ps in top_of_days(read_posts(cdir / f"{m}.jsonl.zst"), 10).values():
                out += [{"id": p["id"], "title": p.get("title") or "", "month": m} for p in ps]
    return out


def cmd_stream(a):
    """A sub's whole front page in the window, gemma alone, in batches of 40 as frontpage_label.py --labeler gemma
    sends them (--order month), or shuffled within each month (--order shuffle) so every title gets new
    batch-mates. A sample cannot settle the 1 pp bar where labels move with their batch (see report), so this
    measures it on the published population itself. -> data/out/labeler_check/stream/<sub>.<order>.jsonl"""
    from honest_sub.llm import LMStudio
    from honest_sub.topic import MODEL_TAG, label_batch
    prod = by_id(FP / f"{a.sub}.labels.jsonl")
    fp = [x for x in window_front_page(a.sub) if x["id"] in prod]
    if a.order == "shuffle":  # same months in the same order, new batch-mates within each
        rng, months = random.Random(f"{SEED}-shuffle-{a.sub}"), defaultdict(list)
        for x in fp:
            months[x["month"]].append(x)
        fp = []
        for xs in months.values():
            rng.shuffle(xs)
            fp += xs
    out = OUT / "stream" / f"{a.sub}.{a.order}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set(by_id(out))
    chunks = [fp[k:k + 40] for k in range(0, len(fp), 40)]
    chunks = [c for c in chunks if any(x["id"] not in done for x in c)]
    print(f"r/{a.sub} ({a.order}): {len(fp):,} front-page titles, {len(chunks)} batches to label", flush=True)
    lock, tls, t0 = threading.Lock(), threading.local(), time.time()

    def work(chunk):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio()
        for attempt in range(3):
            try:
                labs = label_batch(tls.lm, [x["title"] for x in chunk])
                break
            except Exception as e:
                print(f"  !! batch ({attempt + 1}/3): {type(e).__name__}: {str(e)[:100]}", flush=True)
        else:
            return
        with lock, out.open("a") as fh:
            for x, l in zip(chunk, labs):
                fh.write(json.dumps({"id": x["id"], "label": l, "m": MODEL_TAG}) + "\n")

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(work, chunks))
    print(f"stream r/{a.sub} ({a.order}) done in {time.time() - t0:.0f}s", flush=True)


def agree(pairs):
    pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
    if not pairs:
        return "n=0"
    b = [(pol(x), pol(y)) for x, y in pairs]
    return (f"n={len(pairs):4d}  political-vs-not {sum(x == y for x, y in b) / len(b):6.1%} (kappa {kappa(b):.2f})  "
            f"4-way {sum(x == y for x, y in pairs) / len(pairs):6.1%} (kappa {kappa(pairs):.2f})")


def total(items, f):
    """Stratified estimate of the population total of f over (period, stratum) cells, and its variance."""
    cells = defaultdict(list)
    for it in items:
        cells[(it["period"], it["stratum"])].append(it)
    tot = var = 0.0
    for xs in cells.values():
        n, N = len(xs), xs[0]["w"] * len(xs)
        v = [f(it) for it in xs]
        m = sum(v) / n
        s2 = sum((x - m) ** 2 for x in v) / (n - 1) if n > 1 else 0.0
        tot += N * m
        var += N * N * s2 / n * (1 - n / N)
    return tot, var


def verdict(move, se, bar):
    if abs(move) <= bar:
        return "ok"
    return "FAIL" if abs(move) - 1.96 * se > bar else "unresolved"


def cmd_report(a):
    items = load(ITEMS)
    jev, clef, gem = by_id(JEV), by_id(CLEF), by_id(GEMMA)
    lines = []
    say = lambda s="": lines.append(s)

    def gemma_of(it):
        return it["gemma"] or (gem.get(it["id"]) or {}).get("label")

    def first(src):
        return lambda it: ((src.get(it["id"]) or {}).get("label"), (src.get(it["id"]) or {}).get("conf"))

    def hybrid(get, gate):
        def f(it):
            lab, conf = get(it)
            if conf is None:
                return None, False
            return (lab, True) if conf >= gate else (gemma_of(it), False)
        return f

    j13, j14, cl = (lambda it: (it.get("jev13"), it.get("jev13_conf"))), first(jev), first(clef)
    cands = {"gemma alone": lambda it: (gemma_of(it), False),
             "jev-1.14 >= 0.8": hybrid(j14, 0.8), "jev-1.14 >= 0.9": hybrid(j14, 0.9),
             "clef >= 0.7": hybrid(cl, 0.7), "clef >= 0.8": hybrid(cl, 0.8)}
    other = {f.stem: by_id(f) for f in sorted(OUT.glob("gemma-4-*.jsonl"))}  # cmd_model's files
    for name, got in other.items():
        cands[f"{name.removeprefix('gemma-4-').removesuffix('-qat')} alone"] = (
            lambda got: lambda it: ((got.get(it["id"]) or {}).get("label"), False))(got)

    T = [it for it in items if it["set"] == "trial"]
    V = [it for it in T if it.get("slow")]
    say(f"== Trial: {len(T)} r/pics titles; reference on the {len(V)}-title validation set = gemma with reasoning")
    labelers = [("gemma fast (production)", lambda it: it["gemma"]),
                ("jev-1.13.0 alone", lambda it: it["jev13"]),
                ("jev-1.14 alone", lambda it: j14(it)[0]),
                ("clef alone (served)", lambda it: it["clef_served"]),
                ("clef alone (batch)", lambda it: cl(it)[0]),
                ("hybrid jev-1.13 >= 0.8", lambda it: hybrid(j13, 0.8)(it)[0])]
    labelers += [(k if k.endswith(" alone") else f"hybrid {k}", (lambda f: lambda it: f(it)[0])(f))
                 for k, f in cands.items() if k != "gemma alone"]
    say("  vs the reference (validation set):")
    for name, f in labelers:
        say(f"    {name:24s} {agree([(f(it), it['slow']) for it in V])}")
    say("  vs production gemma fast (all trial titles):")
    for name, f in labelers[1:]:
        say(f"    {name:24s} {agree([(f(it), it['gemma']) for it in T])}")
    say("  gate table: 'taken' = share of titles the model answers itself; hybrid scored on the validation set")
    say(f"    {'gate':>5s}  {'model':9s} {'taken':>6s}  {'agree w/ fast when taken':>24s}  {'hybrid pol':>10s}  {'4-way':>6s}")
    for g in GATES:
        for name, get in (("jev-1.13", j13), ("jev-1.14", j14), ("clef", cl)):
            took = [it for it in T if get(it)[1] is not None and get(it)[1] >= g]
            ok = sum(get(it)[0] == it["gemma"] for it in took) / len(took) if took else float("nan")
            hv = [(hybrid(get, g)(it)[0], it["slow"]) for it in V]
            hv = [(x, y) for x, y in hv if x is not None]
            hp = sum(pol(x) == pol(y) for x, y in hv) / len(hv) if hv else float("nan")
            h4 = sum(x == y for x, y in hv) / len(hv) if hv else float("nan")
            say(f"    {g:5.2f}  {name:9s} {len(took) / len(T):6.1%}  {ok:24.1%}  {hp:10.1%}  {h4:6.1%}")
    both = [it for it in T if it["id"] in clef and it.get("clef_served")]
    if both:
        d = sorted(abs(clef[it["id"]]["conf"] - it["clef_served_conf"]) for it in both)
        say(f"  clef batch vs served: label {sum(clef[it['id']]['label'] == it['clef_served'] for it in both)}/{len(both)} "
            f"the same; |conf diff| p50 {d[len(d) // 2]:.4f} p99 {d[int(len(d) * .99)]:.4f} max {d[-1]:.4f}")

    J = [it for it in {it["id"]: it for it in items if it.get("jev13_conf") is not None}.values() if it["id"] in jev]
    if J:
        c13 = [it["jev13_conf"] for it in J]
        c14 = [jev[it["id"]]["conf"] for it in J]
        say(f"\n== Jev 1.13 -> 1.14 on the {len(J):,} titles with a recorded 1.13 answer "
            f"(versions now: {dict(Counter(jev[it['id']]['m'] for it in J))})")
        say(f"    {agree([(jev[it['id']]['label'], it['jev13']) for it in J])}")
        say(f"    confidence median {statistics.median(c13):.3f} -> {statistics.median(c14):.3f}; "
            f">= 0.8: {sum(c >= .8 for c in c13) / len(J):.1%} -> {sum(c >= .8 for c in c14) / len(J):.1%}; "
            f">= 0.9: {sum(c >= .9 for c in c13) / len(J):.1%} -> {sum(c >= .9 for c in c14) / len(J):.1%}")
        say(f"    label mix 1.13 {dict(Counter(it['jev13'] for it in J))}  1.14 {dict(Counter(jev[it['id']]['label'] for it in J))}")
    rep = by_id(REPEAT)
    if rep:
        R = [it for it in {it["id"]: it for it in items if it["set"] == "sub" and it["gemma"]}.values() if it["id"] in rep]
        say(f"\n== Gemma on the LAN host now vs its production label, {len(R)} titles labeled again")
        say(f"    {agree([(rep[it['id']]['label'], it['gemma']) for it in R])}")
        ctx = json.loads((OUT / "context.json").read_text()) if (OUT / "context.json").exists() else {}
        for name, what in (("A", "the same batches again"), ("B", "shuffled across subs"),
                           ("C", "among draws from its own sub's front page")):
            got = ctx.get(name, {})
            if got:
                moves = Counter((it["gemma"], got[it["id"]]) for it in R if it["id"] in got and got[it["id"]] != it["gemma"])
                say(f"  ({name}) {what:42s} vs production {agree([(got.get(it['id']), it['gemma']) for it in R])}")
                say(f"      {'':42s} vs repeat     {agree([(got.get(it['id']), rep[it['id']]['label']) for it in R])}; "
                    f"moves from production {moves.most_common(4)}")
    rp = json.loads((OUT / "replay.json").read_text()) if (OUT / "replay.json").exists() else {}
    if rp:
        say("\n== Production batches replayed title for title (gemma-only subs): "
            + ", ".join(f"r/{s} {v['same']}/{v['n']}" for s, v in rp.items()) + " labels as production")

    S = defaultdict(list)
    for it in items:
        if it["set"] == "sub":
            S[it["sub"]].append(it)
    subs = sorted(S, key=lambda s: (s in REACTION, s.lower()))
    say(f"\n== Per sub: front page {LO} to {HI}, {sum(map(len, S.values())):,} sampled titles in {len(S)} subs")
    say("   moves against production: political share in pp (+- 1 s.e.), L and R since 2024 in %; cov = share of "
        "titles the first model answers itself (the rest go to gemma)")
    summary = {}
    for cname, f in cands.items():
        say(f"\n-- {cname}")
        say(f"   {'sub':22s} {'2023':>6s} {'move':>12s} {'2024+':>6s} {'move':>12s} {'L':>5s} {'move':>7s} "
            f"{'R':>5s} {'move':>7s} {'cov':>5s}  verdict")
        res = summary[cname] = {}
        for sub in subs:
            xs = S[sub]
            lab = {it["id"]: f(it) for it in xs}
            missing = sum(v[0] is None for v in lab.values())
            if missing:
                say(f"   r/{sub:20s} pending: {missing} of {len(xs)} titles have no label yet")
                continue
            L = lambda it: lab[it["id"]][0]
            row, verdicts = {"kind": "reaction" if sub in REACTION else "general"}, []
            for per in ("2023", "2024+"):
                P = [it for it in xs if it["period"] == per]
                N = total(P, lambda it: 1)[0]
                prod = total(P, lambda it: it["prod"] != "O")[0] / N
                mv, var = total(P, lambda it: (L(it) != "O") - (it["prod"] != "O"))
                row[per] = (prod, mv / N, math.sqrt(var) / N)
                verdicts.append(verdict(100 * mv / N, 100 * math.sqrt(var) / N, 1.0))
            P = [it for it in xs if it["period"] == "2024+"]
            for side in "LR":
                n_prod = total(P, lambda it: it["prod"] == side)[0]
                mv, var = total(P, lambda it: (L(it) == side) - (it["prod"] == side))
                row[side] = (n_prod, mv / n_prod if n_prod else 0.0, math.sqrt(var) / n_prod if n_prod else 0.0)
                if n_prod >= 100:
                    verdicts.append(verdict(mv / n_prod, math.sqrt(var) / n_prod, 0.10))
            wsum = sum(it["w"] for it in xs)
            row["cov"] = sum(it["w"] for it in xs if lab[it["id"]][1]) / wsum
            row["verdict"] = "FAIL" if "FAIL" in verdicts else "unresolved" if "unresolved" in verdicts else "ok"
            res[sub] = row
            p23, p24 = row["2023"], row["2024+"]
            say(f"   r/{sub:20s} {p23[0]:6.1%} {100 * p23[1]:+5.1f}+-{100 * p23[2]:3.1f}  {p24[0]:6.1%} "
                f"{100 * p24[1]:+5.1f}+-{100 * p24[2]:3.1f}  {row['L'][0]:5.0f} {row['L'][1]:+7.1%} "
                f"{row['R'][0]:5.0f} {row['R'][1]:+7.1%} {row['cov']:5.0%}  {row['verdict']}")

    say("\n== Summary (bar: 1 pp per period, L/R 10% where >= 100; mean moves are over subs)")
    say(f"   {'candidate':18s} {'ok':>3s} {'unres':>5s} {'fail':>4s}  {'general 23/24+':>16s}  {'reaction 23/24+':>16s}  "
        f"{'worst':>24s}  {'L / R pooled':>14s}  {'cov gen/rea':>11s}  {'gemma h per 10k gen/rea':>23s}")
    for cname, res in summary.items():
        if not res:
            continue
        v = Counter(r["verdict"] for r in res.values())
        mean = lambda kind, per: statistics.mean([r[per][1] for r in res.values() if r["kind"] == kind] or [0])
        worst = max(((s, per, r[per][1]) for s, r in res.items() for per in ("2023", "2024+")), key=lambda x: abs(x[2]))
        pooled = lambda side: (sum(r[side][0] * (1 + r[side][1]) for r in res.values()) /
                               max(sum(r[side][0] for r in res.values()), 1) - 1)
        cov = lambda kind: statistics.mean([r["cov"] for r in res.values() if r["kind"] == kind] or [0])
        gh = lambda kind: 10000 * (1 - cov(kind)) / GEMMA_PER_HOUR
        say(f"   {cname:18s} {v['ok']:3d} {v['unresolved']:5d} {v['FAIL']:4d}  "
            f"{100 * mean('general', '2023'):+6.2f}/{100 * mean('general', '2024+'):+6.2f}  "
            f"{100 * mean('reaction', '2023'):+6.2f}/{100 * mean('reaction', '2024+'):+6.2f}  "
            f"{'r/' + worst[0] + ' ' + worst[1]:>17s} {100 * worst[2]:+5.1f}  {pooled('L'):+6.1%}/{pooled('R'):+6.1%}  "
            f"{cov('general'):4.0%}/{cov('reaction'):4.0%}  {gh('general'):10.1f} / {gh('reaction'):.1f}")
    streams = sorted((OUT / "stream").glob("*.jsonl")) if (OUT / "stream").exists() else []
    if streams:
        say("\n== Whole front pages relabeled by gemma alone (stream), every title in the window: published -> relabeled")
        say(f"   {'sub':22s} {'order':8s} {'published by':26s} {'2023':>13s} {'2024+':>13s} {'L since 2024':>13s} "
            f"{'R since 2024':>11s}  same label pol / 4-way")
        for f in streams:
            sub, order = f.name.split(".")[:2]
            prod, got = by_id(FP / f"{sub}.labels.jsonl"), by_id(f)
            fp = [x for x in window_front_page(sub) if x["id"] in prod]
            if any(x["id"] not in got for x in fp):
                say(f"   r/{sub:20s} {order:8s} pending: {sum(x['id'] not in got for x in fp):,} of {len(fp):,}")
                continue
            by = Counter(prod[x["id"]].get("m", "").split("/")[0] for x in fp)
            by = ", ".join(f"{k} {v / len(fp):.0%}" for k, v in by.most_common())

            def nums(lab):
                share = lambda per: (lambda xs: sum(lab(x) != "O" for x in xs) / len(xs))(
                    [x for x in fp if period(x["month"]) == per])
                post = [x for x in fp if period(x["month"]) == "2024+"]
                return share("2023"), share("2024+"), sum(lab(x) == "L" for x in post), sum(lab(x) == "R" for x in post)

            p, s = nums(lambda x: prod[x["id"]]["label"]), nums(lambda x: got[x["id"]]["label"])
            sb = sum((got[x["id"]]["label"] != "O") == (prod[x["id"]]["label"] != "O") for x in fp) / len(fp)
            s4 = sum(got[x["id"]]["label"] == prod[x["id"]]["label"] for x in fp) / len(fp)
            say(f"   r/{sub:20s} {order:8s} {by[:26]:26s} {p[0]:5.1%}->{s[0]:5.1%} {p[1]:5.1%}->{s[1]:5.1%} "
                f"{p[2]:5d}->{s[2]:5d} {p[3]:4d}->{s[3]:4d}  {sb:.1%} / {s4:.1%}")
    text = "\n".join(lines)
    print(text)
    (OUT / "report.txt").write_text(text + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("sample", "jev", "gemma", "model", "context", "replay", "stream", "report"))
    ap.add_argument("subs", nargs="*", help="stream: one sub; replay: gemma-only subs (default funny videos AdviceAnimals)")
    ap.add_argument("--order", choices=("month", "shuffle"), default="month", help="stream: batch order")
    ap.add_argument("--workers", type=int, default=6, help="sample: census readers")
    ap.add_argument("--concurrency", type=int, help="jev: 8; the gemma commands: 2 (the LAN host is shared)")
    ap.add_argument("--repeat", type=int, default=0, help="gemma: relabel N items production labeled with gemma")
    a = ap.parse_args()
    a.concurrency = a.concurrency or (8 if a.cmd == "jev" else 2)
    if a.cmd == "stream":
        if len(a.subs) != 1:
            ap.error("stream takes one sub")
        a.sub = a.subs[0]
    {"sample": cmd_sample, "jev": cmd_jev, "gemma": cmd_gemma, "model": cmd_model, "context": cmd_context,
     "replay": cmd_replay, "stream": cmd_stream, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
