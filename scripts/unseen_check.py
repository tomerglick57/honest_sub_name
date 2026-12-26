"""Do posts nobody saw fill the front page? data/out/unseen.json, for the overview's limits (scripts/overview_page.py).

The front page is each UTC day's ten highest-scoring posts, removed ones included, because a post removed after it rose was still seen. On a
small sub that removes a lot, fewer than ten posts a day are left standing, and posts removed on arrival fill the other places at one point.
This recounts every sub that has the full census and labels without them (reaction_series.unseen: removed, under 10 points), over the
overview's windows. The mirror has no removal marks, so its subs can't be checked.

Usage: nice python3 scripts/unseen_check.py        (about a minute)
"""
import json, pathlib, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from honest_sub.frontpage import top_of_days
from honest_sub.harvest import read_posts
from music_series import labels
from overview_series import WINDOWS, window
from reaction_series import unseen

OUT = pathlib.Path("data/out/unseen.json")


def job(sub):
    f = pathlib.Path(f"data/out/frontpage/{sub}.labels.jsonl")
    if not f.exists():
        return sub, None
    lab, n = labels(f), {k: Counter() for k in WINDOWS}
    for f in sorted(pathlib.Path("data/census", sub).glob("*.zst")):
        if w := window(f.name[:7]):
            for ps in top_of_days(list(read_posts(f)), 10).values():
                for p in ps:
                    if p["id"] in lab:
                        pol, u = lab[p["id"]] != "O", unseen(p)
                        n[w].update(fp=1, pol=pol, unseen=u, unseen_pol=u and pol)
    return sub, {k: dict(c) for k, c in n.items() if c}


def main():
    subs = sorted((p.name for p in pathlib.Path("data/census").iterdir() if p.is_dir()), key=lambda s: -sum(f.stat().st_size for f in pathlib.Path("data/census", s).glob("*")))
    with ProcessPoolExecutor(4) as ex:
        out = {s: r for s, r in ex.map(job, subs) if r}
    OUT.write_text(json.dumps(out))
    share = lambda c, seen: (c["pol"] - seen * c["unseen_pol"]) / max(1, c["fp"] - seen * c["unseen"])
    for s, r in sorted(out.items()):
        if any(abs(share(c, 1) - share(c, 0)) > .05 and c["fp"] - c["unseen"] >= 100 for c in r.values()):
            print(f"{s:20}", " | ".join(f'{k} {share(c, 0):.0%} -> {share(c, 1):.0%} ({c["unseen"] / c["fp"]:.0%} unseen)' for k, c in r.items()))
    print(f"{len(out)} subs -> {OUT}")


if __name__ == "__main__":
    main()
