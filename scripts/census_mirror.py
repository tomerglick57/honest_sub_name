"""Posts for the screening from a mirror, for when the Arctic Shift API is down (it broke on 2026-12-21, no return date).

open-index/arctic on Hugging Face holds the same archive's monthly dumps as Parquet, every subreddit together, from
2023-12 to 2026-02. Only the columns the front page needs are read (HTTP ranges, about a quarter of each file); nothing
else is stored. Output: <out>/<sub>/<YYYY-MM>.jsonl.zst, the census's format with fewer fields. It is kept apart from
data/census on purpose: the census skips months it already has, and these lack fields the deep dives use.

  python3 scripts/census_mirror.py --out DIR [--months 2024-03 2024-04] -- nfl DIY ...

--extra adds columns, for a deep dive: author, url and link_flair_text are there (who posts, which sites); the marks of
removed, stickied and moderator posts are not. Give those files a folder of their own: a month already there is skipped.

Checked 2026-12-24 on 98 subs we had, 2023-12, 2024-03 and 2026-02: none of our posts missing, scores and titles equal,
daily top 10s 98.4-100% the same, political share 0.01 pt apart on average (0.5 at most).
"""
import argparse, concurrent.futures as cf, io, json, pathlib, threading, time

import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq
import requests
import zstandard as zstd

from census import strided

REPO = "open-index/arctic"
API = f"https://huggingface.co/api/datasets/{REPO}/tree/main/data/submissions"
FILE = f"https://huggingface.co/datasets/{REPO}/resolve/main/"
COLS = ["id", "subreddit", "title", "score", "created_utc", "num_comments"]
MONTHS = [f"{y}-{m:02d}" for y in range(2023, 2027) for m in range(1, 13) if "2023-12" <= f"{y}-{m:02d}" <= "2026-02"]
GAP = 4 << 20  # columns closer than this are fetched in one request
tls = threading.local()


def get(url, tries=6, **kw):
    if not hasattr(tls, "s"):
        tls.s = requests.Session()
    for i in range(tries):
        try:
            r = tls.s.get(url, timeout=60, **kw)
            if r.status_code in (200, 206):
                return r
            if r.status_code == 404:
                r.raise_for_status()
            wait = float(r.headers.get("Retry-After") or 5 * 2 ** i)
        except requests.HTTPError:
            raise
        except requests.RequestException:
            wait = 5 * 2 ** i
        time.sleep(min(wait, 300))
    raise RuntimeError(f"no answer from {url}")


class Ranges(io.RawIOBase):
    """The file as pyarrow sees it: only the byte ranges fetched beforehand exist."""

    def __init__(self, size):
        self.size, self.pos, self.parts = size, 0, []

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def read(self, n=-1):
        n = self.size - self.pos if n < 0 else n
        for start, data in self.parts:
            if start <= self.pos and self.pos + n <= start + len(data):
                out = data[self.pos - start:self.pos - start + n]
                self.pos += n
                return out
        raise OSError(f"bytes {self.pos}+{n} were not fetched")


def read_file(path, size, subs):
    """Rows of the wanted subs. The resolver is asked once; the ranges come from the storage link it answers with."""
    url = FILE + path
    tail = min(size, 1 << 18)
    r = get(url, headers={"Range": f"bytes={size - tail}-{size - 1}"})
    src, url = Ranges(size), r.url
    src.parts.append((size - tail, r.content))
    meta = pq.ParquetFile(src).metadata
    spans = []
    for g in range(meta.num_row_groups):
        rg = meta.row_group(g)
        for c in (rg.column(i) for i in range(rg.num_columns)):
            if c.path_in_schema in COLS:
                a = min(x for x in (c.dictionary_page_offset, c.data_page_offset) if x)
                spans.append([a, a + c.total_compressed_size])
    spans.sort()
    merged = [spans[0]]
    for a, b in spans[1:]:
        if a - merged[-1][1] <= GAP:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    for a, b in merged:
        d = get(url, headers={"Range": f"bytes={a}-{b - 1}"}).content
        if len(d) != b - a:
            raise RuntimeError(f"{path}: short range")
        src.parts.append((a, d))
    pf, out = pq.ParquetFile(src), []
    for g in range(meta.num_row_groups):
        t = pf.read_row_group(g, columns=COLS, use_threads=False)
        out.append(t.filter(pc.is_in(t["subreddit"], value_set=subs)))
    return pa.concat_tables(out), sum(b - a for a, b in merged)


def month(k, subs, out, workers):
    todo = [s for s in subs if not (out / s / f"{k}.jsonl.zst").exists()]
    if not todo:
        return
    t0 = time.time()
    files = [f for f in get(f"{API}/{k.replace('-', '/')}").json() if f["path"].endswith(".parquet")]
    want = pa.array(todo)
    with cf.ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(lambda f: read_file(f["path"], f["size"], want), files))
    rows = pa.concat_tables([t for t, _ in got])
    n = {}
    for s in todo:
        t = rows.filter(pc.equal(rows["subreddit"], s)).drop(["subreddit"]).sort_by("created_utc")
        d = out / s
        d.mkdir(exist_ok=True)
        part = d / f"{k}.jsonl.zst.part"
        with open(part, "wb") as fh, zstd.ZstdCompressor(level=10).stream_writer(fh) as w:
            for p in t.to_pylist():
                w.write((json.dumps(p, ensure_ascii=False) + "\n").encode())
        part.rename(d / f"{k}.jsonl.zst")
        n[s] = t.num_rows
    print(f"{k}: {len(files)} files, {sum(b for _, b in got) / 1e9:.1f} GB read in {time.time() - t0:.0f}s, "
          f"{sum(n.values()):,} posts" + (f"; none for {' '.join(s for s in n if not n[s])}" if 0 in n.values() else ""), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("subs", nargs="+")
    ap.add_argument("--out", required=True, type=pathlib.Path, help="an existing folder")
    ap.add_argument("--months", nargs="+", default=strided(MONTHS), help="default: all it has")
    ap.add_argument("--extra", nargs="+", default=[], choices=("author", "url", "link_flair_text", "selftext"), help="more columns")
    ap.add_argument("--workers", type=int, default=2, help="files at a time")
    args = ap.parse_args()
    COLS.extend(args.extra)
    if not args.out.is_dir():
        ap.error(f"{args.out} is not there")
    for s in args.subs:  # what frontpage_label --follow waits for
        (args.out / s).mkdir(exist_ok=True)
        (args.out / s / "_counts.json").write_text(json.dumps({k: 1 for k in sorted(args.months)}))
    left = args.months
    for _ in range(2):
        failed = []
        for k in left:
            try:
                month(k, args.subs, args.out, args.workers)
            except (requests.RequestException, RuntimeError, OSError, pa.ArrowException) as e:
                print(f"!! {k}: {type(e).__name__}: {str(e)[:160]}", flush=True)
                failed.append(k)
        left = failed
        if not left:
            break
    print("mirror done" + (f", without {' '.join(left)}" if left else ""), flush=True)
    raise SystemExit(1 if left else 0)


if __name__ == "__main__":
    main()
