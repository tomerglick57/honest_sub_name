"""Assemble the replay dataset from honest_sub_name's recorded Jev answers.

Writes (next to this file):
  stream.jsonl   one row per title Jev answered during the 09-17..19 screening, in production-time order:
                 seq, sub, id, month, text (exactly what was sent to Jev), jev, conf, probs (reconstructed),
                 prod (published label), prod_m ("jev" | "gemma"), gemma (gemma's label when gemma decided)
  prodonly.jsonl rows of the same subs that never went through Jev (gemma-only, e.g. after the credit ran out)
  newsubs.jsonl  the 12 subs labeled gemma-only after 09-19 (sub, id, month, text, prod)
  recon_check.json  how well the probs reconstruction matches Jev's real distributions on the 1,011 trial rows

Jev's confidence is the peakedness of its distribution, (4*pmax - 1)/3, so pmax is exact; the remaining mass
is split over the other three classes by the mean split seen for that top label in the trial.
"""
import datetime as dt
import json
import pathlib
import sys
from collections import defaultdict

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from honest_sub.harvest import read_posts  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
LAB = REPO / "data/out/frontpage"
CEN = REPO / "data/census"
LABELS = "OPLR"

T = lambda s: dt.datetime.fromisoformat(s).timestamp()
# [start, end] of each hybrid sub's labeling (lane logs + log mtimes); rows are spread evenly inside it
WINDOWS = {
    "MadeMeSmile": ("2026-09-17 12:22", "2026-09-17 12:37"),
    "OldSchoolCool": ("2026-09-17 12:37", "2026-09-17 13:11"),
    "aww": ("2026-09-17 13:11", "2026-09-17 13:40"),
    "BeAmazed": ("2026-09-17 23:30", "2026-09-18 00:08"),
    "Unexpected": ("2026-09-18 00:08", "2026-09-18 00:45"),
    "memes": ("2026-09-18 18:08", "2026-09-18 18:40"),
    "mildlyinfuriating": ("2026-09-18 18:40", "2026-09-18 19:11"),
    "itookapicture": ("2026-09-18 19:11", "2026-09-18 19:39"),
    "WTF": ("2026-09-18 19:39", "2026-09-18 20:18"),
    "EarthPorn": ("2026-09-18 20:18", "2026-09-18 20:32"),
    "oddlysatisfying": ("2026-09-18 20:32", "2026-09-18 20:54"),
    "WhitePeopleTwitter": ("2026-09-18 18:08", "2026-09-18 20:29"),
    "PublicFreakout": ("2026-09-18 20:29", "2026-09-18 22:05"),
    "MurderedByWords": ("2026-09-18 22:05", "2026-09-18 23:48"),
    "therewasanattempt": ("2026-09-18 23:48", "2026-09-19 01:14"),
    "TikTokCringe": ("2026-09-19 01:14", "2026-09-19 02:27"),
    "nextfuckinglevel": ("2026-09-19 00:41", "2026-09-19 01:07"),
    "dankmemes": ("2026-09-19 01:07", "2026-09-19 02:21"),
    "clevercomebacks": ("2026-09-19 02:27", "2026-09-19 02:35"),   # credit ran out after ~2.9k titles
}
NEW_SUBS = ["BlackPeopleTwitter", "videos", "AdviceAnimals", "todayilearned", "Art", "ThatsInsane", "gaming",
            "HolUp", "Whatcouldgowrong", "comics", "KidsAreFuckingStupid", "cats"]


def state(title):
    """What honest_sub.topic_jev.label_one sent to Jev."""
    return " ".join((title or "").split())[:220] or "(untitled)"


def census(sub):
    out = {}
    for f in sorted((CEN / sub).glob("*.jsonl.zst")):
        for p in read_posts(f):
            out[p["id"]] = (p.get("title") or "", f.name[:7])
    return out


def rows(sub):
    for ln in (LAB / f"{sub}.labels.jsonl").read_text().splitlines():
        try:
            yield json.loads(ln)
        except json.JSONDecodeError:
            pass


def residual_split():
    trial = [json.loads(l) for l in (LAB / "pics.typesafe.jsonl").read_text().splitlines()]
    acc = {t: defaultdict(float) for t in LABELS}
    n = defaultdict(int)
    for r in trial:
        z = sum(r["p"].values())
        rest = 1 - r["p"][r["jev"]] / z
        if rest > 1e-6:
            n[r["jev"]] += 1
            for c in LABELS:
                if c != r["jev"]:
                    acc[r["jev"]][c] += r["p"][c] / z / rest
    split = {t: {c: acc[t][c] / n[t] for c in LABELS if c != t} for t in LABELS}
    return split, trial


def reconstruct(label, conf, split):
    pmax = min(1.0, max(0.25, (3 * conf + 1) / 4))
    probs = {c: (pmax if c == label else (1 - pmax) * split[label][c]) for c in LABELS}
    z = sum(probs.values())
    return {c: round(v / z, 5) for c, v in probs.items()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    split, trial = residual_split()
    # reconstruction check on the trial rows (their real distributions are known)
    l1, second_ok, n2 = 0.0, 0, 0
    for r in trial:
        z = sum(r["p"].values())
        real = {c: r["p"][c] / z for c in LABELS}
        rec = reconstruct(r["jev"], r["conf"], split)
        l1 += sum(abs(real[c] - rec[c]) for c in LABELS)
        if 1 - real[r["jev"]] > 0.05:
            n2 += 1
            second_ok += max((c for c in LABELS if c != r["jev"]), key=real.get) == \
                max((c for c in LABELS if c != r["jev"]), key=rec.get)
    check = {"split": split, "mean_L1": l1 / len(trial), "second_choice_match": second_ok / max(n2, 1),
             "n_second": n2}
    (OUT / "recon_check.json").write_text(json.dumps(check, indent=1))
    print("reconstruction:", json.dumps(check))

    stream, prodonly = [], []
    for sub, (a, b) in WINDOWS.items():
        cen = census(sub)
        rs = list(rows(sub))
        jrows = [r for r in rs if r.get("m", "").startswith("jev") or "jev" in r]
        t0, t1 = T(a), T(b)
        miss = 0
        for i, r in enumerate(jrows):
            if r["id"] not in cen:
                miss += 1
                continue
            title, month = cen[r["id"]]
            decided_by_jev = r["m"].startswith("jev")
            jev = r["label"] if decided_by_jev else r["jev"]
            conf = float(r["conf"])
            stream.append({"t": t0 + (t1 - t0) * i / max(len(jrows), 1), "sub": sub, "id": r["id"], "month": month,
                           "text": state(title), "jev": jev, "conf": conf, "probs": reconstruct(jev, conf, split),
                           "prod": r["label"], "prod_m": "jev" if decided_by_jev else "gemma",
                           "gemma": None if decided_by_jev else r["label"]})
        other = [r for r in rs if not (r.get("m", "").startswith("jev") or "jev" in r)]
        for r in other:
            if r["id"] in cen:
                prodonly.append({"sub": sub, "id": r["id"], "month": cen[r["id"]][1], "prod": r["label"]})
        print(f"{sub:20s} jev rows {len(jrows):6,d}  gemma-only rows {len(other):6,d}  missing titles {miss}")
    stream.sort(key=lambda x: x["t"])
    with open(OUT / "stream.jsonl", "w") as f:
        for i, x in enumerate(stream):
            x["seq"] = i
            del x["t"]
            f.write(json.dumps(x) + "\n")
    with open(OUT / "prodonly.jsonl", "w") as f:
        for x in prodonly:
            f.write(json.dumps(x) + "\n")
    n_new = 0
    with open(OUT / "newsubs.jsonl", "w") as f:
        for sub in NEW_SUBS:
            cen = census(sub)
            for r in rows(sub):
                if r["id"] in cen:
                    title, month = cen[r["id"]]
                    f.write(json.dumps({"sub": sub, "id": r["id"], "month": month, "text": state(title),
                                        "prod": r["label"]}) + "\n")
                    n_new += 1
    print(f"stream {len(stream):,} rows, prodonly {len(prodonly):,}, newsubs {n_new:,}")


if __name__ == "__main__":
    main()
