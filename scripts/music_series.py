"""r/Music's deep dive: every series for scripts/music_page.py, in data/out/deep/Music.json.

Usage: python3 scripts/music_series.py [--store DIR]

Built from the mirror's months (scripts/census_mirror.py --extra author url link_flair_text; 2023-12 to 2026-02) while
the archive is down, so there is nothing here on removals, moderators' posts or comment texts. What each part is:

  * front page: each UTC day's top 10 by score (honest_sub.frontpage), labeled O/P/L/R from the title by gemma-4-31b
    (data/out/frontpage/Music.labels.jsonl, the site's production labels)
  * kind of post, from the link alone, no model: a thread (no outside link), a song (a music or video host), or an
    article (any other site)
  * words: titles naming Trump, ICE and so on; no model
  * submissions: the seeded 100 a month, labeled by the 26b sorter (Music.sort26.jsonl). It misses some politics, so on
    the front page the two labelers are compared
  * selection: of all submitted articles naming politics (POLITICS, words only), the share that made the front page,
    against all other articles
  * song days: the front page of 10 and 11 September 2025, when songs were posted as comments on the news. A title label
    can't see that, so every day's count of songs on the front page is kept as well
  * posters: how many accounts are behind the political front page. Accounts are counted, never named
  * crowd: the share of a sub's posters who also posted in one of nine political subs in the same half-year
    (scripts/crowd_run.py's list), here from every post in the mirror rather than a sample of 400 posters
"""
import argparse, datetime as dt, json, pathlib, re, statistics, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlsplit

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from honest_sub.frontpage import month_sample, top_of_days
from honest_sub.harvest import read_posts

UTC = dt.timezone.utc
STORE = pathlib.Path("/mnt/d/data_for_projects/honest_sub_name/mirror_full")
OUT = pathlib.Path("data/out/deep/Music.json")
POLITICAL = ["politics", "Conservative", "democrats", "Libertarian", "PoliticalHumor", "worldpolitics",
             "Political_Revolution", "conspiracy", "PublicFreakout"]
BASE = ["aww", "mildlyinteresting", "AskReddit"]
SONG = re.compile(r"(^|\.)(youtube\.com|youtu\.be|spotify\.com|spotify\.link|soundcloud\.com|bandcamp\.com|apple\.com|tidal\.com|deezer\.com|"
                  r"vimeo\.com|music\.amazon\.\w+|audiomack\.com|song\.link|album\.link|odesli\.co|lnk\.to|ffm\.to|distrokid\.com|"
                  r"hypeddit\.com|linktr\.ee|tiktok\.com|instagram\.com|facebook\.com|dailymotion\.com|mixcloud\.com|untitled\.stream|"
                  r"suno\.com|streamable\.com|archive\.org|genius\.com|last\.fm|discogs\.com|"
                  r"bandlab\.com|pixabay\.com|unitedmasters\.com|slaps\.com|googleapis\.com|drive\.google\.com|twitch\.tv|imgur\.com|audacy\.com)$")
REDDIT = re.compile(r"(^|\.)(reddit\.com|redd\.it)$")
# subjects of political titles, first match wins; "ICE" is case-sensitive and skips Ice-T
THEMES = [("ICE and immigration", re.compile(r"\bICE\b(?!-T)|\bI\.C\.E\b|\bDHS\b|[Ii]mmigra|[Dd]eport|Minneapolis|Minnesota|Renee Good|Homeland Security")),
          ("Super Bowl", re.compile(r"super ?bowl|half-?time|bad bunny", re.I)),
          ("Kennedy Center", re.compile(r"kennedy cent", re.I)),
          ("the 2024 campaign", re.compile(r"\bharris\b|\bkamala|\bwalz\b|endors|\bvot(?:e|ers?|ing)\b|\bDNC\b|\bRNC\b", re.I)),
          ("Trump and his government", re.compile(r"\btrump(?!et)|\bmaga\b|white house|\bvance\b|\bmusk\b|melania|inaugurat|president", re.I)),
          ("tickets and the law", re.compile(r"live nation|ticketmaster|ticket|antitrust|copyright|lawsuit|\bsu(?:e|es|ed|ing)\b", re.I)),
          ("Israel and Gaza", re.compile(r"israel|gaza|palestin|kneecap|bob vylan|\bIDF\b", re.I))]
ICE = r"(?<!VANILLA )(?<!BLACK )\bICE\b(?!-T\b| T\b| NINE| CUBE| SPICE| CREAM| MC)|\bI\.C\.E\b"
NAMES = {"trump": re.compile(r"\btrump(?!et)", re.I), "ice": re.compile(ICE), "either": re.compile(r"\b(?:[Tt]rump(?!et)|TRUMP(?!ET))|" + ICE)}
# words that make a submitted title political without a model, for counting every submission the same way
POLITICS = re.compile(r"\btrump(?!et)|\bmaga\b|\bkamala|\bharris(?:-walz| campaign| rally| presiden| endorse)|(?:endors\w+|for|vote) harris\b|\bbiden\b|white house|"
                      r"\bvance\b(?! joy)|kennedy cent|republican|\bdemocrats?\b|\bGOP\b|\belon\b|\bmusk\b|melania|inaugurat|\b(?:u\.?s\.? president|presidential|"
                      r"president (?:trump|biden|obama|of the united))\b|\bfascis|\bpolitics\b|\bpolitical\b|\bimmigra|\bdeport|charlie kirk|turning point usa|"
                      r"(?<!library of )\bcongress(?:man|woman|ional)?\b|\bsenat(?:e|or)\b|\bgaza\b|\bpalestin|\bisrael", re.I)
is_politics = lambda t: bool(POLITICS.search(t) or NAMES["ice"].search(t))
host = lambda p: urlsplit(p.get("url") or "").netloc.lower().removeprefix("www.").removeprefix("m.")
half = lambda m: f"{m[:4]}H{1 if m[5:] <= '06' else 2}"
med = lambda v: statistics.median(v) if v else None


SONG_DAYS = ("2025-09-10", "2025-09-11")  # the day Charlie Kirk was shot, and the day after
ONE_SONG = re.compile(r"gambino.*this is america\b|this is america\b.*gambino", re.I)
utc = lambda p: dt.datetime.fromtimestamp(p["created_utc"], UTC).isoformat()


def grouped(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out


def kind(p):
    h = host(p)
    return "thread" if not h or REDDIT.search(h) else "song" if SONG.search(h) else "article"


def own_site(p):
    """An article posted by an account named after the site it links to: a publisher's account, or one that says so."""
    if kind(p) != "article" or not real(p.get("author")):
        return False
    plain = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    site = plain(re.sub(r"\.(co\.uk|com|net|org|co|us|uk|ie|io|news)$", "", host(p))).removeprefix("the")
    name = plain(p["author"]).removeprefix("the")
    return len(site) >= 4 and (site in name or (len(name) >= 5 and name in site))


def authors(job):
    store, sub, m = job
    f = store / sub / f"{m}.jsonl.zst"
    return sub, m, {p["author"] for p in read_posts(f) if real(p.get("author"))} if f.exists() else None


def real(a):
    return bool(a) and a not in ("[deleted]", "AutoModerator") and not a.lower().endswith("bot")


def labels(path):
    return {r["id"]: r["label"] for r in map(json.loads, filter(str.strip, path.read_text().split("\n")))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", type=pathlib.Path, default=STORE)
    args = ap.parse_args()
    lab = labels(pathlib.Path("data/out/frontpage/Music.labels.jsonl"))
    lab26 = labels(pathlib.Path("data/out/frontpage/Music.sort26.jsonl"))
    files = sorted((args.store / "Music").glob("*.jsonl.zst"))
    mk = [f.name[:7] for f in files]
    months, FP, poster_of, sel, pairs, submitted = [], [], defaultdict(set), [], Counter(), {}
    for m, f in zip(mk, files):
        P = submitted[m] = list(read_posts(f))
        fp = [{**p, "day": str(d), "rank": i, "month": m, "l": lab.get(p["id"]), "kind": kind(p)}
              for d, ps in top_of_days(P, 10).items() for i, p in enumerate(ps, 1)]
        FP += fp
        pol = [p for p in fp if p["l"] not in (None, "O")]
        oth = [p for p in fp if p["l"] == "O"]
        ids = {p["id"] for p in fp}
        smp = month_sample(P, "Music", m, 100)
        pairs.update((lab26[p["id"]] != "O", p["l"] != "O") for p in fp if p["id"] in lab26 and p["l"])
        art = [p for p in P if kind(p) == "article"]
        for p in P:
            if real(p.get("author")):
                poster_of[m].add(p["author"])
        pa, oa = [p for p in art if is_politics(p["title"])], [p for p in art if not is_politics(p["title"])]
        sel.append({"month": m, "pol": len(pa), "pol_fp": sum(p["id"] in ids for p in pa),
                    "oth": len(oa), "oth_fp": sum(p["id"] in ids for p in oa)})
        one = lambda ps: {k: sum(p["l"] not in (None, "O") for p in ps if p["kind"] == k) for k in ("article", "thread", "song")}
        months.append({
            "month": m, "posts": len(P), "fp_posts": len(fp), "fp_n": len(pol) + len(oth), "fp_pol": len(pol),
            "fp_labels": Counter(p["l"] for p in fp), "fp_kind": Counter(p["kind"] for p in fp), "fp_pol_kind": one(fp),
            "all_kind": Counter(kind(p) for p in P), "words": sum(is_politics(p["title"]) for p in P),
            "fp_words": sum(is_politics(p["title"]) for p in fp), "fp_words_pol": sum(is_politics(p["title"]) for p in pol),
            **{f"{k}": sum(bool(r.search(p["title"])) for p in P) for k, r in NAMES.items()},
            **{f"fp_{k}": sum(bool(r.search(p["title"])) for p in fp) for k, r in NAMES.items()},
            "sm_n": sum(p["id"] in lab26 for p in smp), "sm_pol": sum(lab26.get(p["id"], "O") != "O" for p in smp),
            "top1": sum(p["rank"] == 1 for p in fp), "top1_pol": sum(p["rank"] == 1 for p in pol),
            "pts": sum(p["score"] for p in fp), "pts_pol": sum(p["score"] for p in pol),
            "best100": {k: med(sorted((p["score"] for p in P if kind(p) == k), reverse=True)[:100]) for k in ("article", "thread", "song")},
            "days10": sum(n == 10 for n in Counter(p["day"] for p in pol).values()),
            "com": sum(p["num_comments"] or 0 for p in fp), "com_pol": sum(p["num_comments"] or 0 for p in pol),
            "med_pol": med([p["score"] for p in pol]), "med_oth": med([p["score"] for p in oth]),
            "med_oth_article": med([p["score"] for p in oth if p["kind"] == "article"])})

    fp_ids = {p["id"] for p in FP}
    # subjects, by period; sites and accounts behind the political front page
    pol = [p for p in FP if p["l"] not in (None, "O")]
    theme = lambda t: next((n for n, r in THEMES if r.search(t)), "other")
    themes = {m: Counter(theme(p["title"]) for p in pol if p["month"] == m) for m in mk}
    posters = {}
    for h in sorted({half(m) for m in mk}):
        X = [p for p in pol if half(p["month"]) == h]
        Y = [p for p in FP if half(p["month"]) == h]
        top = lambda ps: sorted(Counter(p["author"] for p in ps if real(p["author"])).values(), reverse=True)
        # the busiest ten accounts on the front page: how much of it, how political, how many sites each links to
        busy = [a for a, _ in Counter(p["author"] for p in Y if real(p["author"])).most_common(10)]
        Z = [p for p in Y if p["author"] in busy]
        sent = [p for m in mk if half(m) == h for p in submitted[m] if p["author"] in busy]
        busy_d = {"fp": len(Z), "pol": sum(p["l"] != "O" for p in Z), "kinds": Counter(p["kind"] for p in Z), "sent": len(sent),
                  "each": [{"fp": sum(p["author"] == a for p in Z), "pol": sum(p["author"] == a and p["l"] != "O" for p in Z),
                            "sent": sum(p["author"] == a for p in sent),
                            "top_site": Counter(host(p) for p in Z if p["author"] == a).most_common(1)[0]} for a in busy]}
        rest = [p for p in Y if p["author"] not in busy]
        art, own = [p for p in Y if p["kind"] == "article"], [p for p in Y if own_site(p)]
        sent_art = [p for m in mk if half(m) == h for p in submitted[m] if kind(p) == "article"]
        busy_d["own"] = {"art": len(art), "own": len(own), "own_pol": sum(p["l"] != "O" for p in own), "art_pol": sum(p["l"] != "O" for p in art),
                         "sent": len(sent_art), "sent_own": sum(map(own_site, sent_art)), "accounts": len({p["author"] for p in own}),
                         "sites": Counter(host(p) for p in own).most_common(12)}
        posters[h] = {"busy": busy_d, "rest": [sum(p["l"] != "O" for p in rest), len(rest)], "pol": len(X), "accounts": len(top(X)), "top10": sum(top(X)[:10]), "top1": (top(X) or [0])[0],
                      "fp": len(Y), "fp_accounts": len(top(Y)), "fp_top10": sum(top(Y)[:10]), "fp_top1": top(Y)[0]}
    cols = ("id", "title", "score", "num_comments", "day", "rank", "l", "kind", "month")
    slim = lambda p: {k: p[k] for k in cols} | {"host": host(p), "theme": theme(p["title"])}

    # songs as comments: how many of a day's ten are songs, how many posts the day had, and one song's whole record
    posts_day = Counter(utc(p)[:10] for m in mk for p in submitted[m])
    days = {x: {"pol": sum(p["l"] != "O" for p in ps), "song": sum(p["kind"] == "song" for p in ps), "posts": posts_day[x]}
            for x, ps in grouped(FP, "day").items()}
    songs = {"days": {x: [{"at": utc(p)[11:16], "score": p["score"], "l": p["l"], "kind": p["kind"], "title": p["title"]}
                          for p in FP if p["day"] == x] for x in SONG_DAYS},
             "one": [{"day": utc(p)[:10], "score": p["score"], "fp": p["id"] in fp_ids, "title": p["title"]}
                     for m in mk for p in submitted[m] if ONE_SONG.search(p["title"])]}

    # crowd: every poster of the sub in the half-year, and whether they posted in a political sub in the same half-year
    jobs = [(args.store, s, m) for s in POLITICAL + BASE for m in mk]
    who = defaultdict(set)
    lost = []
    with ProcessPoolExecutor(4) as ex:
        for s, m, a in ex.map(authors, jobs, chunksize=4):
            if a is None:
                lost.append(f"{s} {m}")
            else:
                who["political" if s in POLITICAL else s, half(m)] |= a
    for m, a in poster_of.items():
        who["Music", half(m)] |= a
    fp_auth = defaultdict(set)
    for p in FP:
        if real(p["author"]):
            fp_auth["pol" if p["l"] != "O" else "oth", half(p["month"])].add(p["author"])
    crowd = {}
    for h in sorted({half(m) for m in mk}):
        c = lambda A: [len(A & who["political", h]), len(A)]
        crowd[h] = {s: c(who[s, h]) for s in ["Music"] + BASE} | {f"fp_{k}": c(fp_auth[k, h]) for k in ("pol", "oth")}
        crowd[h]["fp_all"] = c(fp_auth["pol", h] | fp_auth["oth", h])
        crowd[h]["months"] = sum(half(m) == h for m in mk)

    d = {"generated": dt.datetime.now(UTC).isoformat(timespec="seconds"), "store": args.store.name, "missing": lost,
         "posts": sum(m["posts"] for m in months), "months": months, "themes": themes, "selection": sel, "posters": posters,
         "sites": Counter(host(p) for p in pol if p["kind"] == "article").most_common(25),
         "crowd": crowd, "days": days, "songs": songs, "pairs26": {f"{int(a)}{int(b)}": n for (a, b), n in pairs.items()},
         "political": [slim(p) for p in sorted(pol, key=lambda p: -p["score"])]}
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    n = sum(m["fp_n"] for m in months)
    print(f"r/Music: {len(mk)} months, {d['posts']:,} posts, front page {n:,}, political {len(pol):,}; "
          f"missing author files: {len(lost)}; wrote {OUT}")


if __name__ == "__main__":
    main()
