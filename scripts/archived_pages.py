"""Read the Internet Archive's copies of old.reddit.com subreddit pages, and label the titles on them with the 26b sorter.

The archive copied https://old.reddit.com/r/<sub>/ about once a day from 2023 to the end of August 2026 for many subs. A copy
shows the 25 posts then ranked highest, with score, comments and age, without posts marked NSFW (the archive wasn't logged
in). It is what readers saw, not the ten highest-scoring posts of a finished day, so its shares are compared only with other
copies' or after a check against the front-page share (scripts/askreddit_series.py does that by month).

Copies are kept as <time stamp>.html.gz under STORED, one folder a sub.

Usage: LMS_BASE=http://<host>:1234 LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/archived_pages.py FOLDER NAME
           labels every title in STORED/FOLDER, 2 requests at a time -> data/out/frontpage/NAME.sort26.jsonl
"""
import argparse, datetime as dt, gzip, html, json, pathlib, re, sys, threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from music_series import labels

UTC = dt.timezone.utc
STORED = pathlib.Path("/mnt/d/data_for_projects/honest_sub_name/wayback")


def page_posts(f):
    """The ranked posts of an archived old.reddit.com listing, without ads and pinned posts"""
    t, out = gzip.decompress(f.read_bytes()).decode("utf-8", "replace"), []  # whole at once: small reads from D: take minutes
    at = dt.datetime.strptime(f.name[:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    for m in re.finditer(r'<div[^>]*\bclass="([^"]*\bthing\b[^"]*)"[^>]*>', t):
        cls, a = m.group(1).split(), dict(re.findall(r'data-([\w-]+)="([^"]*)"', m.group(0)))
        if "link" not in cls or a.get("promoted") == "true" or "stickied" in cls:
            continue
        h = re.search(r'<a class="title[^>]*>(.*?)</a>', t[m.end():m.end() + 3000], re.S)
        score = a.get("score", "")
        out.append({"at": at.isoformat(timespec="minutes"), "id": a["fullname"][3:], "rank": len(out) + 1, "score": int(score) if score.lstrip("-").isdigit() else None,
                    "comments": int(a.get("comments-count") or 0), "age": round((at.timestamp() - int(a["timestamp"]) / 1000) / 3600, 2),
                    "title": html.unescape(re.sub("<[^>]+>", "", h.group(1))) if h else ""})
    return out


def label_pages(folder, out):
    from honest_sub.llm import LMStudio
    from honest_sub.topic import SORT_SYSTEM, SORT_TAG, label_batch
    done = labels(out) if out.exists() else {}
    with ProcessPoolExecutor(4) as ex:
        titles = {p["id"]: p["title"] for ps in ex.map(page_posts, sorted(folder.rglob("*.gz")), chunksize=8) for p in ps if p["title"]}
    todo = [(i, t) for i, t in titles.items() if i not in done]
    print(f"{len(titles)} titles on the pages, {len(todo)} to label", flush=True)
    lm, lock, n = LMStudio(), threading.Lock(), [0]

    def work(chunk):
        try:
            labs = label_batch(lm, [t for _, t in chunk], system=SORT_SYSTEM)
        except Exception as e:
            print(f"  !! {len(chunk)} titles: {type(e).__name__}: {str(e)[:120]}", flush=True)
            return
        with lock, open(out, "a") as fh:
            fh.writelines(json.dumps({"id": i, "label": l, "m": SORT_TAG}) + "\n" for (i, _), l in zip(chunk, labs))
            n[0] += len(chunk)
            if n[0] % 1000 < len(chunk):
                print(f"  {n[0]} labeled", flush=True)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(work, [todo[i:i + 40] for i in range(0, len(todo), 40)]))
    print(f"done: {n[0]} of {len(todo)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("name")
    a = ap.parse_args()
    label_pages(STORED / a.folder, pathlib.Path(f"data/out/frontpage/{a.name}.sort26.jsonl"))
