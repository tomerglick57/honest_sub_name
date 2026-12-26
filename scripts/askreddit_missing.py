"""Why were front-page questions missing from r/AskReddit's own page? A random sample since the inauguration, looked up one by
one: data/out/deep/AskReddit_missing.jsonl, one line per question, resumable.

scripts/askreddit_series.py finds the questions that had the points to be on an archived copy of the page and were not
(AskReddit_cases.json). That alone doesn't say why. The Internet Archive also copied many questions' own pages, and a copy taken
a day or more after the question was asked says whether moderators had removed it by then. Four groups (GROUPS), shuffled with a
fixed seed and read in that order, the groups in turn, until each has its number: missing political questions the r/undelete bot had not listed,
the same for other questions, political ones it had listed, and political ones that were on the page, as the control: what the
test says of questions nobody missed. Questions without such a copy are passed over, so the sample is of those the Internet
Archive holds. Titles and counts only; no user is recorded.

One request every 14 seconds, on top of nothing else. Usage: nice python3 scripts/askreddit_missing.py [--until HOUR]
"""
import argparse, datetime as dt, gzip, json, pathlib, random, re, time, urllib.error, urllib.request
from collections import Counter

CASES = pathlib.Path("data/out/deep/AskReddit_cases.json")
OUT = pathlib.Path("data/out/deep/AskReddit_missing.jsonl")
START = "2025-01-20"
GROUPS = {"political missing, unlisted": (25, lambda r: r["pol"] and not r["on"] and not r["listed"]),
          "other missing, unlisted": (12, lambda r: not r["pol"] and not r["on"] and not r["listed"]),
          "political on the page": (15, lambda r: r["pol"] and r["on"]),
          "political missing, listed": (8, lambda r: r["pol"] and not r["on"] and r["listed"])}
REMOVED = re.compile(r"removed by the moderators of|\[ ?Removed by moderator ?\]|removed_by_moderator")
DELETED = re.compile(r"deleted by the person who|\[deleted by user\]|deleted_by_user")
NSFW = re.compile(r"<shreddit-post\b[^>]*\bnsfw\b")  # hidden from the saved page, though nobody removed it
KINDS = ("removed", "deleted", "nsfw")
last = [0.]


def get(url):
    for n in range(12):  # the site is often down for minutes: wait, or a question would be passed over by chance
        time.sleep(max(0, last[0] + 14 - time.time())); last[0] = time.time()
        try:
            d = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-research"}), timeout=90).read()
            d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
            if b"Temporarily Offline" not in d[:400]:
                return d.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
        except OSError:
            pass
        time.sleep(60 + 30 * n)
    return ""


def kinds(page):
    return {"removed": bool(REMOVED.search(page)), "deleted": bool(DELETED.search(page)), "nsfw": bool(NSFW.search(page))}


def look_up(r):
    asked = dt.datetime.fromisoformat(r["at"]).timestamp() - r["age"] * 3600
    day = time.strftime("%Y%m%d%H%M%S", time.gmtime(asked + 86400))
    rows = [x.split() for x in get(f"https://web.archive.org/cdx/search/cdx?url=reddit.com/r/AskReddit/comments/{r['id']}/*&output=txt"
                                   f"&fl=timestamp,length,statuscode,original&filter=statuscode:200&from={day}&limit=60").splitlines()]
    rows = sorted((x for x in rows if len(x) == 4 and x[0].isdigit() and int(x[1]) > 8000), key=lambda x: ("comment/" in x[3], x[0]))
    page = get(f"https://web.archive.org/web/{rows[0][0]}id_/{rows[0][3]}") if rows else ""
    return {"copy": rows[0][0], "url": rows[0][3], **kinds(page)} if len(page) > 20000 else None


def main():
    a = argparse.ArgumentParser(); a.add_argument("--until", type=int, default=7); a = a.parse_args()
    cases = [r for r in json.loads(CASES.read_text()) if r["at"] >= START]
    done = {x["id"]: x for x in map(json.loads, OUT.read_text().splitlines())} if OUT.exists() else {}
    tally, queue = Counter(), {}
    for g, (_, f) in GROUPS.items():
        queue[g] = sorted({r["id"]: r for r in cases if f(r)}.values(), key=lambda r: r["id"])
        for x in done.values():  # what an earlier run read counts, whatever its order: also a random draw
            if x["group"] == g:
                tally[g, "read"] += 1
                for k in KINDS:
                    tally[g, k] += x[k]
        random.Random(2026).shuffle(queue[g])
    while any(queue.values()):  # the groups in turn, so that an early stop leaves all of them with some
        for g, (want, _) in GROUPS.items():
            while queue[g] and tally[g, "read"] < want:
                r = queue[g].pop(0)
                if r["id"] in done or time.localtime().tm_hour >= a.until or not (x := look_up(r)):
                    continue
                with OUT.open("a") as out:
                    out.write(json.dumps({"id": r["id"], "group": g, **x, "title": r["title"], "score": r["score"]}, ensure_ascii=False) + "\n")
                print(time.strftime("%H:%M"), g, *(k for k in KINDS if x[k]), "|", r["title"][:60], flush=True)
                tally[g, "read"] += 1
                for k in KINDS:
                    tally[g, k] += x[k]
                break
            else:
                queue[g] = []
    for g in GROUPS:
        print(f"{g}: {tally[g, 'removed']} of {tally[g, 'read']} removed by moderators, {tally[g, 'deleted']} deleted by the asker, {tally[g, 'nsfw']} marked NSFW")


if __name__ == "__main__":
    main()
