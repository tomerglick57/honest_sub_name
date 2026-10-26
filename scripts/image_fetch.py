"""Fetch the images of a sub's daily front page (and a monthly random sample)
into data/images/<sub>/ for the vision labeler. honest_sub.images has the
source order and the cache layout.

Selection is honest_sub.frontpage's, the same posts the title labeler uses.
Per month: the post's own link first, in threads; then, for whatever failed or
had no image link, the full posts from the archive (100 ids a call) and their
preview, gallery or crosspost image. Resumable by id; --retry tries earlier
failures again (a host that was down, not a deleted image).
"""
import argparse, concurrent.futures as cf, json, pathlib, sys, threading, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.arctic import ArcticShift
from honest_sub.frontpage import month_sample, top_of_days
from honest_sub.harvest import read_posts
from honest_sub.images import fetch_image, link_candidates, preview_candidates, session

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from frontpage_label import census_complete, completion_order

PERMANENT = ("removed", "http404", "http403", "http410", "no-link", "not-image", "tiny")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sub")
    ap.add_argument("--n", type=int, default=10, help="front-page posts per day")
    ap.add_argument("--sample", type=int, default=0, help="random submissions per month")
    ap.add_argument("--since", default="0000-00", help="first month (YYYY-MM)")
    ap.add_argument("--until", default="9999-99", help="last month (YYYY-MM)")
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--retry", action="store_true", help="retry failures that may be transient")
    ap.add_argument("--follow", action="store_true")
    args = ap.parse_args()

    cdir = pathlib.Path("data/census") / args.sub
    idir = pathlib.Path("data/images") / args.sub
    idir.mkdir(parents=True, exist_ok=True)
    log = idir / "_fetch.jsonl"
    state = {}
    if log.exists():
        for ln in log.read_text().splitlines():
            try:
                r = json.loads(ln); state[r["id"]] = r
            except (json.JSONDecodeError, KeyError):
                pass
    settled = lambda i: i in state and (state[i]["ok"] or not args.retry
                                        or state[i]["reason"].startswith(PERMANENT))
    api = ArcticShift(min_interval=0.6)
    tls, lock = threading.local(), threading.Lock()
    visited, t0, n_new = set(), time.time(), 0

    def sess():
        if not hasattr(tls, "s"):
            tls.s = session()
        return tls.s

    def attempt(item):
        pid, cands = item
        last = "no-link"
        for via, url in cands:
            data, why = fetch_image(sess(), url)
            if data:
                (idir / f"{pid}.jpg").write_bytes(data)
                return pid, {"id": pid, "ok": True, "via": via, "reason": ""}
            last = why
        return pid, {"id": pid, "ok": False, "via": "", "reason": last}

    def record(rows):
        with lock, open(log, "a") as fh:
            for r in rows:
                state[r["id"]] = r
                fh.write(json.dumps(r) + "\n")

    while True:
        months = [k for k in completion_order(cdir) if args.since <= k <= args.until and k not in visited]
        for k in months:
            posts = list(read_posts(cdir / f"{k}.jsonl.zst"))
            pick = [p for ps in top_of_days(posts, args.n).values() for p in ps]
            pick += month_sample(posts, args.sub, k, args.sample)
            todo = list({p["id"]: p for p in pick if not settled(p["id"])}.values())
            visited.add(k)
            if not todo:
                continue
            with cf.ThreadPoolExecutor(args.threads) as ex:
                first = dict(ex.map(attempt, [(p["id"], link_candidates(p)) for p in todo]))
            ok = [r for r in first.values() if r["ok"]]
            rest = [pid for pid, r in first.items() if not r["ok"]]
            full = {}
            for i in range(0, len(rest), 100):
                try:
                    for fp in api._get("/api/posts/ids", ids=",".join(rest[i:i + 100])) or []:
                        full[fp["id"]] = fp
                except Exception as e:
                    print(f"  !! {k} ids: {type(e).__name__}: {str(e)[:100]}", flush=True)
            with cf.ThreadPoolExecutor(args.threads) as ex:
                second = dict(ex.map(attempt, [(pid, preview_candidates(full.get(pid))) for pid in rest]))
            for pid, r in second.items():
                if not r["ok"]:
                    # keep the more telling reason: the link's own failure, unless there was no link
                    r["reason"] = first[pid]["reason"] if first[pid]["reason"] != "no-link" else r["reason"]
                    if pid in full and not (full[pid].get("url") or "").startswith("http"):
                        r["reason"] = f"blank-link:{full[pid].get('removed_by_category') or 'none'}"
            record(ok + list(second.values()))
            n_new += len(todo)
            got = len(ok) + sum(r["ok"] for r in second.values())
            print(f"{k}: {got:>4}/{len(todo):>4} images ({len(ok)} link, "
                  f"{got - len(ok)} preview) | {n_new:,} in {(time.time() - t0) / 60:.0f} min", flush=True)
        if months:
            continue
        if not args.follow or census_complete(cdir):
            break
        time.sleep(60)
    tot = [r for r in state.values()]
    print(f"image_fetch r/{args.sub} done: {sum(r['ok'] for r in tot):,} of {len(tot):,} posts have an image", flush=True)


if __name__ == "__main__":
    main()
