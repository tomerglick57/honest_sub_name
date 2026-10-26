"""Second pass on the political images: which US side does the meme take?

Why: the first pass (honest_sub.image_topic) decides political-vs-not well,
but its side is the side *pictured*. Audit, 2026-10-26: of 12 random r/me_irl
2026 front-page images it labeled R, none took the right's side and 11 mocked
it (a MAGA soyjak, a Trump-Vance sign reposted during the Iran war, "slide to
the left"). Memes show the other side in order to mock it, which a title
rarely does. This pass asks only the side, image by image, with that stated,
for posts the first pass labeled P, L or R; the political share is unchanged.

Output: data/out/frontpage/<sub>.img_stance.jsonl, {id, side, m}. --ids FILE
labels just those ids (for checks).
"""
import argparse, concurrent.futures as cf, json, pathlib, sys, threading, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.image_topic import MODEL, content
from honest_sub.llm import LMStudio

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from frontpage_label import load_done

SIDES = ("L", "R", "P")
SYSTEM = """\
Each image was posted to Reddit and is about politics. Decide which US side it takes: whose view it supports, or whom it mocks. Memes often show the other side in order to mock it: a MAGA character drawn as foolish, a Trump quote presented as absurd, a Republican sign or slogan reposted ironically, a "they said this, then did that" contrast. Judge the point the meme makes, not who appears in it.
 L = supports the left, or mocks or criticizes Trump, Republicans, conservatives, MAGA, ICE or the right
 R = supports the right, or mocks or criticizes Biden, Democrats, liberals, progressives, "woke" or the left
 P = takes no US partisan side: neutral news, foreign politics without a US side, or mocking both sides"""


def schema(n):
    return {"type": "object",
            "properties": {str(i): {"type": "string", "enum": list(SIDES)} for i in range(n)},
            "required": [str(i) for i in range(n)], "additionalProperties": False}


def side_batch(lm, images, reasoning=False):
    extra = {} if reasoning else {"reasoning_effort": "none"}
    out = lm.chat_json(SYSTEM, content(images), schema(len(images)),
                       max_tokens=12000 if reasoning else 2000,
                       temperature=0.6 if reasoning else 0.0, extra=extra)
    labs = [out.get(str(i)) for i in range(len(images))]
    if any(l not in SIDES for l in labs):
        raise ValueError(f"schema violated: {labs}")
    return labs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sub")
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--reasoning", action="store_true")
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--ids", help="file of ids to label instead of every political image")
    ap.add_argument("--out", help="output file (default data/out/frontpage/<sub>.img_stance.jsonl)")
    args = ap.parse_args()

    idir = pathlib.Path("data/images") / args.sub
    out = pathlib.Path(args.out or f"data/out/frontpage/{args.sub}.img_stance.jsonl")
    tag = f"{MODEL.split('/')[-1]}/vision/{'reasoning/t0.6' if args.reasoning else 'no-reasoning/t0'}/stance-v1/b{args.batch}"
    if args.ids:
        ids = [l.strip() for l in pathlib.Path(args.ids).read_text().split() if l.strip()]
    else:
        first = pathlib.Path("data/out/frontpage") / f"{args.sub}.img_labels.jsonl"
        ids = [r["id"] for r in map(json.loads, first.read_text().splitlines()) if r["label"] != "O"]
    done = load_done(out)
    todo = [i for i in dict.fromkeys(ids) if i not in done]
    print(f"{len(todo):,} political images to label ({len(done):,} done)", flush=True)
    lock, tls = threading.Lock(), threading.local()

    def work(chunk):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio(model=MODEL)
        try:
            labs = side_batch(tls.lm, [(idir / f"{i}.jpg").read_bytes() for i in chunk], args.reasoning)
        except Exception as e:
            print(f"  !! {type(e).__name__}: {str(e)[:120]}", flush=True)
            return 0
        with lock, open(out, "a") as fh:
            for i, l in zip(chunk, labs):
                fh.write(json.dumps({"id": i, "side": l, "m": tag}) + "\n")
        return len(chunk)

    t0 = time.time()
    with cf.ThreadPoolExecutor(args.concurrency) as ex:
        n = sum(ex.map(work, [todo[k:k + args.batch] for k in range(0, len(todo), args.batch)]))
    print(f"image_stance r/{args.sub}: {n:,} labeled in {(time.time() - t0) / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
