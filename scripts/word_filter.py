"""Which words does a sub's automatic filter hold, and since when? Read from the
census alone, for scripts/technology_page.py: data/out/deep/<sub>.json.

Usage: python3 scripts/word_filter.py technology

No list is published, so it is inferred from what happens to the posts. The
archive marks a post "automod_filtered" when AutoModerator held it and no
moderator approved it; nothing in the mark says why. For every word in WORDS:

  * its titles are the ones containing it and no other word on the list (nor a
    listed site), so one word's removals are not credited to another;
  * of those, only the posts that stayed up and the ones held automatically
    are read, in order of posting. A two-state Viterbi path splits them into
    periods with the word on the list (3% stay up) and off it (97%), a change
    costing SWITCH nats, about three posts in a row the other way. Ends where
    fewer than TRIM of ten neighbouring titles were held are cut back, so a
    stray early removal does not date the period;
  * a period on the list counts with at least MIN_HELD held titles;
  * nothing is read before CONFIG "start". Until 2023-07-10 the archive logged
    held posts mostly under other marks (r/todayilearned: 0.8% of posts held in
    the five days before, 9.8% in the five after), so a word already held at the
    start has no known date ("up_before" is null).

WORDS came from scanning the vocabulary of held titles, period by period, for
words held far more often than the rest (--scan repeats it with the listed words
taken out). A listed word that is rare in titles cannot be seen this way.

Also: the front page (each UTC day's top 10, removed posts included) with the
screening's labels, the share naming Trump and Musk; the listed letters inside a
longer word ("elon" in "belongs", "ice" in "price"); links that name Trump under titles that do not; the moderators'
stickied or distinguished posts.
"""
import argparse, datetime as dt, json, math, pathlib, re, sys
from collections import Counter, defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import top_of_days
from honest_sub.harvest import read_posts

UTC = dt.timezone.utc
MATURE = 3 * 86400
STAY_ON, STAY_OFF, SWITCH, MIN_HELD, TRIM = 0.03, 0.97, 10.0, 8, 3
HELD = "automod_filtered"
W = lambda *ws: re.compile(r"\b(?:" + "|".join(ws) + r")\b", re.I)
CONFIG = {"technology": {
    "words": {
        "Trump": re.compile(r"\btrump(?!et|s\b| card)", re.I), "Musk": W("musk", "elon"),
        "Biden": W("biden"), "Russia": W("russia", "russian", "russians"), "Ukraine": W("ukraine", "ukrainian"),
        "Zuckerberg": W("zuckerberg"), "Nazi": W("nazis?"), "GOP": W("gop"),
        "Israel": W("israel", "israeli", "israelis"), "Kirk": W("kirk"), "Hegseth": W("hegseth"),
        "Epstein": W("epstein"), "Gates": W("gates"), "ICE": W("ice"),
        "Twitter": W("twitter"), "Bluesky": W("bluesky"), "Spotify": W("spotify"),
        "crypto": W("crypto", "cryptocurrency", "cryptocurrencies"), "Bitcoin": W("bitcoin"),
        "metaverse": W("metaverse"), "NFT": W("nfts?"), "want": W("want"),
    },
    # subjects as political or as common, for comparison: none was ever on it
    "compare": {
        "White House": W("white house"), "Congress": W("congress"), "Republican": W("republicans?"),
        "Democrat": W("democrats?", "democratic"), "Vance": W("vance"), "China": W("china", "chinese"),
        "Tesla": W("tesla"), "OpenAI": W("openai"), "wants": W("wants"), "DOGE": W("doge"), "tariffs": W("tariffs?"),
        "Putin": W("putin"), "Kimmel": W("kimmel"), "Palantir": W("palantir"), "Truth Social": W("truth social"),
    },
    "start": "2023-07-11",
    "sites": ["electrek.co", "bgr.com"],
    "name_a": "Trump", "name_b": "Musk",
    # letters looked for inside longer words, with the word whose periods apply
    "inside": {"elon": "Musk", "musk": "Musk", "ice": "ICE", "gates": "Gates", "crypto": "crypto", "trump": "Trump", "want": "want"},
    "misspelt": r"\b(el0n|e1on|el\*n|msk|m[*@$]sk|mu[*@$5]k|trmp|tr[*@0]mp|t\*+p)\b",
    # the front page before and after the filter took in name_a (whole months on both sides)
    "before": ("2025-01", "2025-08"), "after": ("2025-11", "2026-08"), "since": "2025-09-15",
}}


def periods(titles):
    """On-the-list periods of one word, from all its titles in order of posting."""
    posts = [p for p in titles if p["fate"] != "other"]
    lo = [(math.log(STAY_ON if p["up"] else 1 - STAY_ON), math.log(STAY_OFF if p["up"] else 1 - STAY_OFF)) for p in posts]
    if not lo:
        return []
    on, off, back = lo[0][0], lo[0][1], []
    for a, b in lo[1:]:
        n_on, n_off = max((on, 1), (off - SWITCH, 0)), max((off, 0), (on - SWITCH, 1))
        back.append((n_on[1], n_off[1]))
        on, off = n_on[0] + a, n_off[0] + b
    s = 1 if on > off else 0
    path = [s]
    for b_on, b_off in reversed(back):
        s = b_on if s else b_off
        path.append(s)
    path.reverse()
    out, i = [], 0
    while i < len(path):
        j = i
        while j + 1 < len(path) and path[j + 1] == path[i]:
            j += 1
        if path[i]:
            seg = trim(trim([p for p in titles if posts[i]["ts"] <= p["ts"] <= posts[j]["ts"]])[::-1])[::-1]
            held = sum(p["fate"] == "held" for p in seg)
            if held >= MIN_HELD:
                a, b = seg[0]["ts"], seg[-1]["ts"]
                out.append({"from": a, "to": b, "held_run": held, "up_run": sum(p["up"] for p in seg),
                            "up_before": max((p["ts"] for p in posts if p["up"] and p["ts"] < a), default=None),
                            "up_after": min((p["ts"] for p in posts if p["up"] and p["ts"] > b), default=None)})
        i = j + 1
    return out


def trim(seg):
    """Start at the first held title with at least TRIM held among its next ten."""
    while seg and (seg[0]["fate"] != "held" or sum(p["fate"] == "held" for p in seg[:10]) < min(TRIM, len(seg))):
        seg = seg[1:]
    return seg


def fate(ps):
    c = Counter(p["fate"] for p in ps)
    return {"n": len(ps), "up": c["up"], "held": c["held"], "other": c["other"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sub", nargs="?", default="technology")
    ap.add_argument("--scan", action="store_true", help="words still held often once the listed ones are taken out")
    a = ap.parse_args()
    cfg = CONFIG[a.sub]
    words, sites, NA, NB = cfg["words"], set(cfg["sites"]), cfg["name_a"], cfg["name_b"]
    every = {**words, **cfg["compare"]}
    any_word = re.compile("|".join(r.pattern for r in every.values()), re.I)
    files = sorted((pathlib.Path("data/census") / a.sub).glob("*.jsonl.zst"))
    P, cutoff = [], {}
    for f in files:
        cutoff[f.name[:7]] = f.stat().st_mtime - MATURE
        P += read_posts(f)
    P.sort(key=lambda p: (p["created_utc"], p["id"]))
    for p in P:
        t, rc = p.get("title") or "", p.get("removed_by_category")
        p["ts"] = dt.datetime.fromtimestamp(p["created_utc"], UTC).strftime("%Y-%m-%d %H:%M")
        p["up"] = rc is None
        p["fate"] = "up" if rc is None else "held" if rc == HELD else "other"
        p["w"] = {k for k, r in every.items() if r.search(t)} if any_word.search(t) else set()
        p["site"] = p.get("domain") in sites
    last = P[-1]["ts"][:7]

    # periods, each word on its own titles; two passes: which words are ever listed, then the solo titles against those only
    Q = [p for p in P if p["ts"] >= cfg["start"]]
    has = {k: [p for p in Q if k in p["w"] and not p["site"]] for k in every}
    solo = lambda k, others: [p for p in has[k] if not (p["w"] & others) - {k}]
    listed = {k for k in words if periods(solo(k, set(words)))}
    spans = {k: periods(solo(k, listed)) for k in listed}
    listed = {k for k in listed if spans[k]}
    for sp in spans.values():
        for x in sp:  # no title with the word stayed up after it: not seen to come off the list
            x["open"] = x["up_after"] is None
    within = lambda ts, sp: any(x["from"] <= ts and (x["open"] or ts <= x["to"]) for x in sp)
    rows = []
    for k in every:
        X, sp = solo(k, listed), spans.get(k) if k in listed else []
        rows.append({"word": k, "listed": k in listed, "compare": k in cfg["compare"], "periods": sp, "all": fate(X),
                     "on": fate([p for p in X if within(p["ts"], sp)]), "off": fate([p for p in X if not within(p["ts"], sp)])})

    # sites, whatever the title says
    site_rows = []
    for d in cfg["sites"]:
        X = [p for p in Q if p.get("domain") == d]
        site_rows.append({"site": d, "periods": [{**x, "open": x["up_after"] is None} for x in periods(X)],
                          "all": fate(X), "since": fate([p for p in X if p["ts"] >= cfg["since"]])})

    # the listed letters inside a longer word, in titles with no listed word of their own: does the filter match letters?
    ice, letters = [], {}
    for k, of in cfg["inside"].items():
        rx = re.compile(rf"\w{k}|{k}\w", re.I)
        I = [p for p in Q if k in p["title"].lower() and rx.search(p["title"]) and not p["w"] & (listed | {of}) and not p["site"]]
        # ICE's own periods are short: date the letters from these titles themselves
        sp = [{**x, "open": False} for x in periods(I)] if k == "ice" else spans.get(of, [])
        on = [p for p in I if within(p["ts"], sp)]
        c = Counter(w for p in on if p["fate"] == "held" for w in set(re.findall(r"[a-z]+", p["title"].lower())) if k in w)
        letters[k] = sp
        ice.append({"letters": k, "word": of, "periods": sp, "on": fate(on), "off": fate([p for p in I if not within(p["ts"], sp)]),
                    "words": c.most_common(12), "examples": [{"ts": p["ts"], "title": p["title"], "domain": p["domain"]} for p in on if p["fate"] == "held"]})
    by_letters = lambda p: any(k in p["title"].lower() and within(p["ts"], sp) for k, sp in letters.items() if k != "want")

    # how much of what the filter holds the list accounts for
    on_list = lambda p: p["site"] or by_letters(p) or any(within(p["ts"], spans[k]) for k in p["w"] & listed)
    for p in P:
        p["on"] = on_list(p)
    explained = {}
    for nm, x, y in (("since", cfg["since"], "9999"), ("all", cfg["start"], "9999")):
        E = [p for p in P if x <= p["ts"] < y]
        h = [p for p in E if p["fate"] == "held"]
        explained[nm] = {"held": len(h), "held_on": sum(p["on"] for p in h), "on": fate([p for p in E if p["on"]]),
                         "off": fate([p for p in E if not p["on"]])}

    if a.scan:
        for x, y in (("2023-07-11", "2024-02-09"), ("2024-02-09", "2024-05-13"), ("2024-05-13", "2025-01"),
                     ("2025-01", "2025-09-14"), ("2025-09-14", "2026-02"), ("2026-02", "2026-07"), ("2026-07", "9999")):
            n, h, au = Counter(), Counter(), defaultdict(set)
            E = [p for p in P if x <= p["ts"] < y and not p["on"]]
            for p in E:
                for w in set(re.findall(r"[a-z0-9]+", p["title"].lower())):
                    n[w] += 1; h[w] += p["fate"] == "held"
                    if p["fate"] == "held":
                        au[w].add(p["author"])
            top = sorted((w for w in n if h[w] >= 5 and h[w] / n[w] >= 0.4 and len(au[w]) >= 4), key=lambda w: -h[w])[:20]
            print(f"{x}..{y}: held {sum(p['fate'] == 'held' for p in E)} of {len(E)} off the list | " + "; ".join(f"{w} {h[w]}/{n[w]}" for w in top))
        return

    # months: submissions and the front page
    lab = {}
    for ln in (pathlib.Path("data/out/frontpage") / f"{a.sub}.labels.jsonl").read_text().split("\n"):
        if ln.strip():
            r = json.loads(ln); lab[r["id"]] = r["label"]
    by = defaultdict(list)
    for p in P:
        by[p["ts"][:7]].append(p)
    months, front = [], []
    for m, ps in sorted(by.items()):
        A, B = [p for p in ps if NA in p["w"]], [p for p in ps if NB in p["w"]]
        fp = [p for d, top in top_of_days(ps, 10).items() for p in top
              if dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() + 86400 <= cutoff[m]]
        L = [p for p in fp if p["id"] in lab]
        for p in L:
            front.append({"m": m, "id": p["id"], "ts": p["ts"], "title": p["title"], "score": p.get("score") or 0, "pol": lab[p["id"]] != "O",
                          "a": NA in p["w"], "b": NB in p["w"], "up": p["up"], "domain": p.get("domain"),
                          "alude": bool(re.search(r"\b(president|white house|administration)\b", p["title"], re.I)) and NA not in p["w"]})
        pol = [p for p in L if lab[p["id"]] != "O"]
        months.append({"month": m, "all": fate(ps), "a": fate(A), "b": fate(B), "rest": fate([p for p in ps if not p["w"] & {NA, NB}]),
                       "off": fate([p for p in ps if not p["on"]]),
                       "fp_posts": len(fp), "fp_n": len(L), "fp_pol": len(pol), "fp_pol_not_a": sum(NA not in p["w"] for p in pol),
                       "fp_a": sum(NA in p["w"] for p in fp), "fp_b": sum(NB in p["w"] for p in fp),
                       "fp_a_up": sum(NA in p["w"] and p["up"] for p in fp), "fp_b_up": sum(NB in p["w"] and p["up"] for p in fp)})

    def pool(x, y):
        R = [f for f in front if x <= f["m"] <= y]
        pol = [f for f in R if f["pol"]]
        return {"n": len(R), "pol": len(pol), "pol_not_a": sum(not f["a"] for f in pol), "a": sum(f["a"] for f in R), "b": sum(f["b"] for f in R),
                "alude": sum(f["alude"] for f in R), "alude_pol": sum(f["alude"] for f in pol)}

    # the link names Trump, the title does not
    link = re.compile(NA, re.I)
    LK = [p for p in P if link.search(p.get("url") or "") and NA not in p["w"] and not p["on"]]
    since = cfg["since"]
    pres = re.compile(r"\b(president|potus)\b", re.I)
    refer = lambda X: {**fate(X), "pres_up": sum(p["up"] and bool(pres.search(p["title"])) for p in X)}
    pres_m = {m: fate([p for p in ps if NA not in p["w"] and pres.search(p["title"])]) for m, ps in sorted(by.items())}
    odd = re.compile(cfg["misspelt"], re.I)
    odd_rows = [{"ts": p["ts"], "id": p["id"], "title": p["title"], "score": p["score"], "up": p["up"], "domain": p["domain"]}
                for p in P if odd.search(p["title"]) and p["ts"] >= spans[NB][0]["from"]]
    up_a = [{"ts": p["ts"], "id": p["id"], "title": p["title"], "score": p["score"]} for p in P if NA in p["w"] and p["up"] and p["ts"] >= since]
    up_b_from = max(s["from"] for s in spans[NB])
    lag = sorted(p["r2"] - p["created_utc"] for p in P if p.get("r2"))
    mods = [{"ts": p["ts"], "id": p["id"], "title": p["title"], "author": p["author"], "distinguished": p.get("distinguished"),
             "text": (p.get("selftext") or "")[:4000]} for p in P if p.get("distinguished") or p.get("stickied")]
    out = pathlib.Path("data/out/deep") / f"{a.sub}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "sub": a.sub, "generated": dt.datetime.now(UTC).isoformat(timespec="minutes"), "last": P[-1]["ts"], "posts": len(P),
        "months": months, "words": rows, "sites": site_rows, "inside": ice, "explained": explained,
        "before": pool(*cfg["before"]), "after": pool(*cfg["after"]), "before_m": cfg["before"], "after_m": cfg["after"], "since": since, "start": cfg["start"],
        "a_since": fate([p for p in P if NA in p["w"] and p["ts"] >= since]), "a_up_since": up_a,
        "b_since": fate([p for p in P if NB in p["w"] and p["ts"] >= up_b_from]), "b_from": up_b_from,
        "links_before": refer([p for p in LK if cfg["before"][0] <= p["ts"][:7] <= cfg["before"][1]]),
        "links_since": refer([p for p in LK if p["ts"] >= since]), "pres": pres_m, "misspelt": odd_rows,
        "links_top": [{"ts": p["ts"], "id": p["id"], "title": p["title"], "score": p["score"]}
                      for p in sorted((p for p in LK if p["ts"] >= since and p["up"]), key=lambda p: -(p["score"] or 0))[:12]],
        "front_after": sorted((f for f in front if f["m"] >= cfg["after"][0] and f["pol"]), key=lambda f: -f["score"])[:60],
        "mods": mods, "r2_lag_days": lag[len(lag) // 2] / 86400 if lag else None}))
    print(f"wrote {out}: {len(P):,} posts to {P[-1]['ts']}")
    for r in rows:
        o, f = r["on"], r["off"]
        print(f"{r['word']:13} on: up {o['up']:>3} of {o['n']:<5} held {o['held']:<5}| off: up {f['up']:>4} of {f['n']:<5} held {f['held']:<4}| "
              + "; ".join(f"{s['from']} → {'now' if s['open'] else s['to']} (up before {s['up_before']}, after {s['up_after']})" for s in r["periods"]))
    for r in site_rows:
        print(f"{r['site']:13} {r['all']} since {r['since']} " + "; ".join(f"{s['from']} → {'now' if s['open'] else s['to']}" for s in r["periods"]))
    for x in ice:
        print("inside:", x["letters"], "on", x["on"], "off", x["off"], x["words"][:8])
    print("explained", json.dumps(explained))


if __name__ == "__main__":
    main()
