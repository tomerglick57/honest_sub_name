"""Can a better prompt, or a second judging pass, make gemma-4-26b good enough to label titles?

The 26b failed the labeler check (scripts/labeler_check.py): it misses politics and flips sides. The prompts here
were written from its errors in that check, on the subs `errors` prints. They are compared on real front pages the
31b labeled alone since 2026-10-31 (the 47 finished subs of the 76), none of which were read for the prompts, sent
in the 31b's own batches: a title's label moves with its 39 batch-mates, so a set packed with politics misleads
(the old prompt scored 78% on the r/pics validation titles sent together, 88% in October's mixed batches).
Tuning subs choose the variant; held-out subs score it.

  python3 scripts/prompt_trial.py errors                    # what the prompts were written from
  python3 scripts/prompt_trial.py pages                     # the front-page batches -> data/out/prompt_trial/pages.jsonl
  python3 scripts/prompt_trial.py run VARIANT dev|test|ref  # -> data/out/prompt_trial/<variant>.<set>.jsonl
  python3 scripts/prompt_trial.py score dev|test|ref [VARIANT ...]
"ref" is the r/pics validation set (261 titles, 31b with reasoning) inside October's batches: accuracy, not agreement.
"""
import argparse, collections, concurrent.futures as cf, hashlib, json, math, os, pathlib, random, statistics, sys, threading, time
os.environ.setdefault("LMS_MODEL", "google/gemma-4-26b-a4b-qat")
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.harvest import read_posts  # noqa: E402
from honest_sub.llm import LMStudio, Truncated  # noqa: E402
from honest_sub.topic import SORT_SYSTEM, SYSTEM, schema  # noqa: E402
from labeler_check import FP, GEMMA, ITEMS, OUT as CHECK, by_id, load  # noqa: E402

OUT = ROOT / "data/out/prompt_trial"
PAGES = OUT / "pages.jsonl"
TAG31 = "gemma-4-31b-qat/no-reasoning/t0/v1"
SINCE = 1793405520  # 2026-10-31 02:12 IST, the start of the 31b-only run
pol = lambda l: l != "O"
_h = lambda x: int(hashlib.sha256(f"prompt-trial-{x}".encode()).hexdigest(), 16)

DEFS = """\
You label Reddit post titles by subject and US political stance. For each numbered title output exactly one label:
 O = not about politics
 P = political, but takes no clear US partisan side
 L = political and takes a US left-leaning side
 R = political and takes a US right-leaning side

Step 1, political or not. Politics is broad here. Political (never O):
 - governments, politicians, elections, laws, courts, taxes, public services, police conduct, protests, riots
 - war, armies in conflict, dictators, empires, revolutions, Nazis, the KKK, slavery, segregation: history counts as much as news, in any country and century, jokes about it included
 - issues people fight over politically: race and racism, gender, LGBT, abortion, guns, immigration, vaccines, climate, religion in public life, health-care bills, wages, billionaires, unions, housing
 - news media, tech owners or celebrities in a political role
 - a short or sarcastic title that only makes sense as a jab about any of these
Not political (O): animals, hobbies, art, games, sports, accidents, ordinary crime, personal stories, weather, science, products, and jokes about everyday life.

Step 2, the side. Ask who is being criticised, mocked or defended, NOT who is named:
 - against Trump, Republicans, conservatives, MAGA, the police, billionaires, racism or bigotry; or for Democrats, progressives, minorities' rights, public health care = L
 - against Biden, Democrats, liberals, "woke", immigrants; or for Trump, Republicans, gun rights = R
 - quoting or paraphrasing one side's words in order to ridicule them is a stance AGAINST that side
 - only reporting, or no US side = P"""

EXAMPLES = """

Examples:
 "Roman soldiers storming a Gallic village" = P
 "WCGW shoving a riot cop" = P
 "Soviet tank crew, winter 1942" = P
 "$9,000 for one night in an American hospital" = L
 "Conservatives when someone asks them for a source" = L
 "Republicans suddenly love big government" = L
 "But her emails!!!" = L
 "Trump swaps the flag for a banner of his own face" = L
 "Liberals melting down over a red hat" = R
 "Biden forgets where he is again" = R
 "Senate passes the budget bill 51-49" = P
 "He never learns" = O
 "My cat judging my life choices" = O
Label every item."""

JUDGE = DEFS + """

You are the second reader. Each title comes with a first reader's label in brackets. The first reader is quick and makes two mistakes: it calls political titles O (history, war, police, social issues, sarcastic jabs), and it gives the side of whoever is named instead of the side the title takes. Check every title yourself and output the correct label, the same one when it is right."""


MID = SORT_SYSTEM  # adopted for the sorting pass


def ask(lm, system, lines, n, think=False):
    """Labels, and the model's own probability of O for each title (None when it reasons)."""
    body = {"model": lm.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "labels", "strict": True, "schema": schema(n)}}}
    if think:  # at temperature 0 this model's reasoning loops until the budget is gone; one title at 1.0 does not
        body.update(temperature=1.0, seed=1, max_tokens=4000)
    else:  # drafted tokens carry no probabilities, so speculation is off
        body.update({"temperature": 0.0, "max_tokens": 3000, "reasoning_effort": "none", "logprobs": True, "top_logprobs": 8,
                     "chat_template_kwargs": {"enable_thinking": False}, "speculative.n_max": 0})
    r = lm.s.post(f"{lm.base}/v1/chat/completions", json=body, timeout=300)
    r.raise_for_status()
    r = r.json()
    assert r["model"] == lm.model, r["model"]
    c = r["choices"][0]
    if c["finish_reason"] == "length":
        raise Truncated("out of tokens")
    txt = c["message"]["content"]
    out = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    labs, po, seen = [out[str(i)] for i in range(n)], [], ""
    for k in ((c.get("logprobs") or {}).get("content") or []) if not think else []:
        if seen.endswith(': "'):
            q = {x["token"]: math.exp(x["logprob"]) for x in k["top_logprobs"]}
            po.append(round(q.get("O", 0) / (sum(q.get(l, 0) for l in "OPLR") or 1), 4))
        seen += k["token"]
    return labs, po if len(po) == n else [None] * n


clean = lambda t: " ".join((t or "").split())[:220]
plain = lambda xs, prev: [f"{i}. {clean(x['title'])}" for i, x in enumerate(xs)]
labeled = lambda xs, prev: [f"{i}. [{prev[x['id']]}] {clean(x['title'])}" for i, x in enumerate(xs)]
# name: (system, how lines are written, the labels it checks, batch, reasoning)
VARIANTS = {
    "base": (SYSTEM, plain, None, 40, False),
    "mid": (MID, plain, None, 40, False),
    "defs": (DEFS + "\nLabel every item.", plain, None, 40, False),
    "shots": (DEFS + EXAMPLES, plain, None, 40, False),
    "judge": (JUDGE, labeled, "base", 40, False),
    # a reasoning judge, one title at a time, only where base and mid together are unsure (0.02 < mean p(O) < 0.98)
    "think": (SYSTEM, plain, "unsure", 1, True),
    "thinkmid": (MID, plain, "unsure", 1, True),
}


def mean_po(which):
    a, b = (by_id(OUT / f"{v}.{which}.jsonl") for v in ("base", "mid"))
    return {i: (a[i]["po"] + b[i]["po"]) / 2 for i in a if i in b and a[i].get("po") is not None and b[i].get("po") is not None}


def cmd_errors(a):
    gem, old = by_id(GEMMA), by_id(CHECK / "gemma-4-26b-a4b-qat.jsonl")
    its = [it for it in load(ITEMS) if it["set"] == "sub" and it["sub"] != "pics" and _h(it["sub"]) % 100 >= 60]
    for it in its:
        it["t31"] = it["gemma"] or gem[it["id"]]["label"]
    rng = random.Random(1)
    conf = collections.Counter((it["t31"], old[it["id"]]["label"]) for it in its)
    for (x, y), n in conf.most_common():
        if x != y:
            xs = [it for it in its if (it["t31"], old[it["id"]]["label"]) == (x, y)]
            print(f"\n== 31b {x}, 26b {y}: {n}; {collections.Counter(i['sub'] for i in xs).most_common(5)}")
            for it in rng.sample(xs, min(14, n)):
                print(f"   [{it['sub']}] {it['title'][:150]}")


def cmd_pages(a):
    """Per sub, whole batches as the 31b got them: 40 consecutive rows of its labels file, spread over the file."""
    subs = [f.stem for f in sorted((ROOT / "data/out/screen").glob("*.json")) if f.stat().st_mtime >= SINCE]
    dev = set(sorted(subs, key=_h)[:len(subs) // 4])
    OUT.mkdir(parents=True, exist_ok=True)
    with PAGES.open("w") as fh:
        for sub in subs:
            rows = [r for r in load(FP / f"{sub}.labels.jsonl") if r.get("m") == TAG31]
            chunks = [rows[i:i + 40] for i in range(0, len(rows) - 39, 40)]
            n = 8 if sub in dev else 24
            picked = random.Random(f"pages-{sub}").sample(chunks, n)
            need = {r["id"] for c in picked for r in c}
            title = {q["id"]: (q["title"], f.name[:7]) for f in (ROOT / "data/census" / sub).glob("*.zst")
                     for q in read_posts(f) if q["id"] in need}
            for b, c in enumerate(picked):
                for r in c:
                    fh.write(json.dumps({"set": "dev" if sub in dev else "test", "sub": sub, "batch": f"{sub}/{b}", "id": r["id"],
                                         "month": title[r["id"]][1], "title": clean(title[r["id"]][0]), "t31": r["label"]}) + "\n")
    its = load(PAGES)
    for w in ("dev", "test"):
        xs = [i for i in its if i["set"] == w]
        print(w, len(xs), "titles,", f"{sum(pol(i['t31']) for i in xs) / len(xs):.1%} political;", *sorted({i["sub"] for i in xs}))


def pick(which):
    if which != "ref":
        return [it for it in load(PAGES) if it["set"] == which and int(it["batch"].split("/")[1]) < 12]
    # October's batches (its output file, 40 rows at a time) that hold a validation title
    T = {it["id"]: it for it in load(ITEMS)}  # a trial row wins: it comes first and carries the reference
    for it in load(ITEMS):
        if it.get("slow"):
            T[it["id"]] = it
    old = load(CHECK / "gemma-4-26b-a4b-qat.jsonl")
    out = []
    for k in range(0, len(old), 40):
        b = [T[r["id"]] for r in old[k:k + 40]]
        if any(it.get("slow") for it in b):
            out += [dict(it, batch=f"october/{k}") for it in b]
    return out


def cmd_run(a):
    name, which = a.args[:2]
    system, write, start, size, think = VARIANTS[name]
    f = OUT / f"{name}.{which}.jsonl"
    its, done = pick(which), by_id(f)
    prev = {i: r["label"] for i, r in by_id(OUT / f"base.{which}.jsonl").items()} if start == "base" else {}
    if think:
        po = mean_po(which)
        its = [it for it in its if 0.02 < po[it["id"]] < 0.98 and (which != "ref" or it.get("slow"))]
    by = collections.defaultdict(list)
    for it in its:
        if it["id"] not in done:
            by[it["batch"]].append(it)
    batches = [b[i:i + size] for b in by.values() for i in range(0, len(b), size)]
    lock, tls, t0 = threading.Lock(), threading.local(), time.time()
    out = f.open("a")

    def work(b):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio(timeout=300)
        try:
            labs, po = ask(tls.lm, system, write(b, prev), len(b), think)
        except (Truncated, ValueError, KeyError) as e:
            print(f"  !! batch of {len(b)} left out: {type(e).__name__} {e}", flush=True)
            return
        with lock:
            out.write("".join(json.dumps({"id": x["id"], "label": l, "po": q}) + "\n" for x, l, q in zip(b, labs, po)))
    with cf.ThreadPoolExecutor(2) as ex:  # the host is shared
        list(ex.map(work, batches))
    n, s = sum(map(len, batches)), time.time() - t0
    print(f"{name} {which}: {n} titles asked in {s:.0f}s ({n / s * 3600:,.0f}/hr)", flush=True)


def cmd_score(a):
    which, names = a.args[0], a.args[1:] or list(VARIANTS)
    its = pick(which)
    cands = {v: {i: r["label"] for i, r in by_id(OUT / f"{v}.{which}.jsonl").items()}
             for v in names if (OUT / f"{v}.{which}.jsonl").exists()}
    for v, first in (("think", "base"), ("thinkmid", "mid")):  # a judge's labels replace the first ones where it was asked
        if v in cands and first in cands:
            cands[f"{first}+judge"] = {**cands[first], **cands.pop(v)}
    if which == "ref":
        its = [it for it in its if it.get("slow")]
        cands["31b, fast"] = {it["id"]: it["gemma"] for it in its}
        print("accuracy: against the 31b with reasoning, r/pics validation titles")
        for v, lab in cands.items():
            xs = [(it["slow"], lab[it["id"]]) for it in its if it["id"] in lab]
            print(f"  {v:10} n={len(xs)} political-or-not {sum(pol(x) == pol(y) for x, y in xs) / len(xs):6.1%}  4 labels "
                  f"{sum(x == y for x, y in xs) / len(xs):6.1%}  political {sum(pol(y) for _, y in xs)} (reference {sum(pol(x) for x, _ in xs)})")
        return
    print(f"agreement with the 31b on {which} subs' front pages; a sub is off when its political share moves > 1 pt")
    for v, lab in cands.items():
        xs = [it for it in its if it["id"] in lab]
        by = collections.defaultdict(list)
        for it in xs:
            by[it["sub"]].append(it)
        mv, sure = {}, 0
        for sub, sit in by.items():
            d = [pol(lab[it["id"]]) - pol(it["t31"]) for it in sit]
            mv[sub] = 100 * statistics.mean(d)
            sure += abs(mv[sub]) - 1.96 * 100 * statistics.pstdev(d) / len(d) ** 0.5 > 1
        c = lambda f: sum(f(it["t31"], lab[it["id"]]) for it in xs)
        side = lambda s: f"{sum(lab[it['id']] == s for it in xs)}/{sum(it['t31'] == s for it in xs)}"
        flips = c(lambda x, y: {x, y} == {"L", "R"})
        worst = sorted(mv.items(), key=lambda x: -abs(x[1]))[:3]
        print(f"  {v:9} n={len(xs)} pol-or-not {c(lambda x, y: pol(x) == pol(y)) / len(xs):6.2%}  4 labels {c(lambda x, y: x == y) / len(xs):6.2%}  "
              f"missed {c(lambda x, y: pol(x) and not pol(y))}, false {c(lambda x, y: pol(y) and not pol(x))}  L {side('L')} R {side('R')} flips {flips}\n"
              f"            share move: mean {statistics.mean(mv.values()):+.2f}, typical {statistics.mean(map(abs, mv.values())):.2f} pt; "
              f"over 1 pt: {sum(abs(m) > 1 for m in mv.values())} of {len(mv)} subs ({sure} beyond chance); worst " + ", ".join(f"{s} {m:+.1f}" for s, m in worst))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    globals()[f"cmd_{a.cmd}"](a)
