"""Trial: Cloudflare Clef (open weights, local) against Jev and gemma on the same 1,011 r/pics titles.

Replays the exact rows of scripts/typesafe_trial.py (data/out/frontpage/pics.typesafe.jsonl,
which carries each title's Jev answer, production gemma-fast label, and on the 261-title
validation set the gemma-with-reasoning label) through a local Clef server
(scripts/clef_serve.py) with the same QUESTION, via the unmodified honest_sub/typesafe.py
client. Nothing here is ground truth: the reference is gemma-with-reasoning, as before.

The question that decides whether Clef can stand in for Jev is not raw agreement but the
hybrid: Clef's answer where its confidence clears a gate, gemma's below it. Clef's confidence
is its own, so the gate is swept rather than assumed to be Jev's 0.8 (topic_jev.THRESH).

  uv run scripts/clef_serve.py &            # then:
  python3 scripts/clef_trial.py             # resumable; rows are appended per title
"""
import argparse, concurrent.futures as cf, json, os, pathlib, statistics, sys, threading, time
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:18090")
ap.add_argument("--model", default="clef-flash", help="names the output file; the server reports what ran")
ap.add_argument("--concurrency", type=int, default=2)
a = ap.parse_args()
os.environ["TYPESAFE_BASE_URL"] = a.url
os.environ["TYPESAFE_API_KEY"] = "local"  # the local server ignores it; never send the real key off to it

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.topic_jev import QUESTION, THRESH  # noqa: E402
from honest_sub.typesafe import TypeSafe  # noqa: E402
from typesafe_trial import era, kappa, pol  # noqa: E402

SRC = pathlib.Path("data/out/frontpage/pics.typesafe.jsonl")
OUT = pathlib.Path("data/out/frontpage") / f"pics.{a.model}.jsonl"
GATES = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95)


def score(pairs):
    b = [(pol(x), pol(y)) for x, y in pairs]
    return (sum(x == y for x, y in b) / len(b), kappa(b),
            sum(x == y for x, y in pairs) / len(pairs), kappa(pairs))


def line(name, pairs):
    p, pk, f, fk = score(pairs)
    return f"  {name:22s} n={len(pairs):4d}  political-vs-not {p:6.1%} (kappa {pk:.2f})  4-way {f:6.1%} (kappa {fk:.2f})"


def main():
    src = [json.loads(ln) for ln in SRC.read_text().splitlines()]
    done = {}
    if OUT.exists():
        for ln in OUT.read_text().splitlines():
            r = json.loads(ln); done[r["id"]] = r
    todo = [r for r in src if r["id"] not in done]
    ts = TypeSafe(model=a.model)
    print(f"server models: {ts.models()}; {len(src)} titles, {len(todo)} to label", flush=True)
    lock, t0 = threading.Lock(), time.time()

    def work(s):
        t = time.time()
        try:
            resp = ts.ask(s["title"], QUESTION)
        except Exception as e:
            print(f"  !! {s['id']}: {type(e).__name__}: {str(e)[:160]}", flush=True)
            return
        ans = resp["answers"]["label"]
        r = {k: s[k] for k in ("id", "month", "title", "flair", "fast", "slow", "jev")}
        r |= {"jev_conf": s["conf"], "clef": ans["choice"], "conf": round(ans.get("confidence", 0), 4),
              "p": ans.get("probabilities", {}), "ms": int((time.time() - t) * 1000),
              "tokens": (resp.get("usage") or {}).get("input_tokens"), "m": resp.get("model")}
        with lock, OUT.open("a") as f:
            f.write(json.dumps(r) + "\n")
            done[r["id"]] = r
            if len(done) % 100 == 0:
                print(f"  {len(done)}/{len(src)}  {time.time() - t0:.0f}s", flush=True)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(work, todo))
    wall = time.time() - t0

    rows = [done[s["id"]] for s in src if s["id"] in done]
    val = [r for r in rows if r["slow"]]
    ms = sorted(r["ms"] for r in rows)
    print(f"\n== {len(rows)} titles labeled by {rows[0]['m'] if rows else '?'}"
          + (f"; this run {len(todo)} in {wall:.0f}s at {a.concurrency} concurrent" if todo else ""))
    print(f"latency ms p50 {ms[len(ms) // 2]} p90 {ms[int(len(ms) * .9)]} max {ms[-1]}; "
          f"input tokens/title {statistics.mean(r['tokens'] for r in rows):.0f}")

    print(f"\n-- validation set (n={len(val)}) vs gemma-with-reasoning (reference)")
    print(line("clef", [(r["clef"], r["slow"]) for r in val]))
    print(line("jev", [(r["jev"], r["slow"]) for r in val]))
    print(line("gemma fast", [(r["fast"], r["slow"]) for r in val]))
    print(line(f"hybrid jev@{THRESH}", [(r["jev"] if r["jev_conf"] >= THRESH else r["fast"], r["slow"]) for r in val]))
    for e in ("2008-15", "2016-23", "2024-26"):
        sel = [r for r in val if era(r["month"]) == e]
        if sel:
            print(line(f"clef {e}", [(r["clef"], r["slow"]) for r in sel]))
    print("  confusion clef->slow:", Counter((r["clef"], r["slow"]) for r in val).most_common())

    print(f"\n-- all {len(rows)} rows vs production gemma-fast")
    print(line("clef", [(r["clef"], r["fast"]) for r in rows]))
    print(line("jev", [(r["jev"], r["fast"]) for r in rows]))
    print(line("clef vs jev", [(r["clef"], r["jev"]) for r in rows]))
    print("  label mix  fast:", dict(Counter(r["fast"] for r in rows)), " jev:", dict(Counter(r["jev"] for r in rows)),
          " clef:", dict(Counter(r["clef"] for r in rows)))
    fl = [r for r in rows if "politic" in r["flair"].lower()]
    if fl:
        print(f"  flair recall (mod flair says political): clef {sum(r['clef'] != 'O' for r in fl)}/{len(fl)}"
              f"  jev {sum(r['jev'] != 'O' for r in fl)}/{len(fl)}  fast {sum(r['fast'] != 'O' for r in fl)}/{len(fl)}")

    print("\n-- the hybrid by gate: model answers at confidence >= gate, gemma-fast below it")
    print("   'taken' = share of all rows the model answers (LAN calls saved); hybrid scored on the validation set vs slow")
    print(f"   {'gate':>5s}  {'model':5s}  {'taken':>6s}  {'agree w/ fast when taken':>24s}  {'hybrid pol':>10s}  {'hybrid 4-way':>12s}")
    for g in GATES:
        for m, c in (("clef", "conf"), ("jev", "jev_conf")):
            took = [r for r in rows if r[c] >= g]
            agree = sum(r[m] == r["fast"] for r in took) / len(took) if took else float("nan")
            p, _, f, _ = score([(r[m] if r[c] >= g else r["fast"], r["slow"]) for r in val])
            print(f"   {g:5.2f}  {m:5s}  {len(took) / len(rows):6.1%}  {agree:24.1%}  {p:10.1%}  {f:12.1%}")

    print("\n-- clef disagrees with BOTH gemma passes on political-vs-not (for a human to judge):")
    for r in [r for r in val if pol(r["clef"]) != pol(r["slow"]) and pol(r["clef"]) != pol(r["fast"])][:20]:
        print(f"  {r['month']} clef={r['clef']} ({r['conf']:.2f}) jev={r['jev']} gemma={r['fast']}/{r['slow']}  {r['title'][:95]}")
    print("\n-- clef disagrees with BOTH on the L/R side:")
    for r in [r for r in val if r["clef"] in "LR" and r["slow"] in "LR" and r["clef"] != r["slow"] and r["clef"] != r["fast"]][:20]:
        print(f"  {r['month']} clef={r['clef']} ({r['conf']:.2f}) jev={r['jev']} gemma={r['fast']}/{r['slow']}  {r['title'][:95]}")


if __name__ == "__main__":
    main()
