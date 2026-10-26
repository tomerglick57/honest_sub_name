"""Label the images of a sub's daily front page (and monthly sample) with the
LAN vision model: frontpage_label.py for subs whose titles say nothing.

Reads the images scripts/image_fetch.py cached in data/images/<sub>/ and the
census selection (honest_sub.frontpage). Batches are consecutive front-page
posts of one sub, in month and day order, as the title labeler batches them:
gemma's label for a borderline item moves with its batch-mates, so batching
is part of the method. Front-page items go first. With --follow it keeps
polling while the census and the fetch run. Resumable by id.

Output: data/out/frontpage/<sub>.img_labels.jsonl, {id, label, m, b}: b is
the first id of the item's batch, so batches can be replayed.
"""
import argparse, concurrent.futures as cf, json, pathlib, sys, threading, time
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import month_sample, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.image_topic import MODEL, MODEL_TAG, label_batch
from honest_sub.llm import LMStudio

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from frontpage_label import census_complete, load_done


def selection(cdir, sub, n, sample, since, until, cache=None):
    """(front page ids, sample ids), each in month, day, rank order. `cache`
    (month -> ids) keeps months already read, so a follower only reads the
    months the census has finished since."""
    cache = {} if cache is None else cache
    for f in sorted(cdir.glob("*.jsonl.zst")):
        k = f.name[:7]
        if k in cache or not since <= k <= until:
            continue
        posts = list(read_posts(f))
        cache[k] = ([p["id"] for ps in top_of_days(posts, n).values() for p in ps],
                    [p["id"] for p in month_sample(posts, sub, k, sample)])
    return ([i for k in sorted(cache) for i in cache[k][0]],
            [i for k in sorted(cache) for i in cache[k][1]])


def fetched(idir):
    st = {}
    log = idir / "_fetch.jsonl"
    for ln in log.read_text().splitlines() if log.exists() else []:
        try:
            r = json.loads(ln); st[r["id"]] = r["ok"]
        except (json.JSONDecodeError, KeyError):
            pass
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sub")
    ap.add_argument("--n", type=int, default=10, help="front-page posts per day")
    ap.add_argument("--sample", type=int, default=0, help="random submissions per month")
    ap.add_argument("--since", default="0000-00")
    ap.add_argument("--until", default="9999-99")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--concurrency", type=int, default=2, help="requests in flight (the host is shared)")
    ap.add_argument("--follow", action="store_true")
    args = ap.parse_args()

    cdir = pathlib.Path("data/census") / args.sub
    idir = pathlib.Path("data/images") / args.sub
    out = pathlib.Path("data/out/frontpage") / f"{args.sub}.img_labels.jsonl"
    done = load_done(out)
    months = {}
    fp, sm = selection(cdir, args.sub, args.n, args.sample, args.since, args.until, months)
    order = list(dict.fromkeys(fp + sm))
    lock, tls = threading.Lock(), threading.local()
    fails = defaultdict(int)
    print(f"{len(done):,} already labeled; {len(fp):,} front-page and {len(sm):,} sample posts selected", flush=True)

    def work(chunk):
        if not hasattr(tls, "lm"):
            tls.lm = LMStudio(model=MODEL)
        try:
            labs = label_batch(tls.lm, [(idir / f"{i}.jpg").read_bytes() for i in chunk])
            rows = [{"id": i, "label": l, "m": MODEL_TAG, "b": chunk[0]} for i, l in zip(chunk, labs)]
        except Exception as e:
            print(f"  !! batch of {len(chunk)}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            # one undecodable image must not sink its batch-mates: label them one by one
            rows = []
            for i in chunk:
                try:
                    l, = label_batch(tls.lm, [(idir / f"{i}.jpg").read_bytes()])
                    rows.append({"id": i, "label": l, "m": MODEL_TAG, "single": True})
                except Exception:
                    fails[i] += 1
        with lock, open(out, "a") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
                done.add(r["id"])
        return len(rows)

    t0, total = time.time(), 0
    while True:
        if args.follow:  # months the census finished since the last pass
            fp, sm = selection(cdir, args.sub, args.n, args.sample, args.since, args.until, months)
            order = list(dict.fromkeys(fp + sm))
        st = fetched(idir)
        pending = [i for i in order if st.get(i) and i not in done and fails[i] < 3]
        if pending:
            head = pending[:args.batch * 40]
            chunks = [head[k:k + args.batch] for k in range(0, len(head), args.batch)]
            with cf.ThreadPoolExecutor(args.concurrency) as ex:
                total += sum(ex.map(work, chunks))
            el = time.time() - t0
            print(f"  +{total:,} labeled ({len(done):,} total) {total / el * 3600:,.0f}/hr, "
                  f"{len(pending) - len(head):,} queued, {sum(i in st for i in order):,}/{len(order):,} fetched",
                  flush=True)
            continue
        if not args.follow or (census_complete(cdir) and all(i in st for i in order)):
            break
        time.sleep(60)
    print(f"frontpage_image_label r/{args.sub} done: {len(done):,} labeled", flush=True)


if __name__ == "__main__":
    main()
