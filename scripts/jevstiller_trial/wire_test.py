"""Wire test: honest_sub_name's own Jev client, unmodified, through `jevstiller serve`.

Runs honest_sub.topic_jev.label_one (the hybrid labeler's Jev call) over the first --n titles of the replay stream
with the hybrid's 8 threads, TYPESAFE_BASE_URL pointing at the proxy (which forwards to mock_jev.py). Local answers
are recognised by usage.input_tokens == 0 (the proxy's documented marker). Writes wire_rows.jsonl.

    TYPESAFE_BASE_URL=http://127.0.0.1:18991 TYPESAFE_API_KEY=tsk_test python wire_test.py --n 20000
"""
import argparse
import concurrent.futures as cf
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from honest_sub.topic_jev import QUESTION  # noqa: E402
from honest_sub.typesafe import BASE, TypeSafe  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--start", type=int, default=0, help="skip this many stream rows first")
    ap.add_argument("--out", default="wire_rows.jsonl")
    a = ap.parse_args()
    print("client base:", BASE, flush=True)
    rows = []
    for k, ln in enumerate(open(HERE / "stream.jsonl")):
        if k < a.start:
            continue
        rows.append(json.loads(ln))
        if len(rows) >= a.n:
            break
    ts = TypeSafe()

    def one(r):
        t0 = time.perf_counter()
        try:
            resp = ts.ask(r["text"], QUESTION)      # exactly what label_one sends
        except Exception as e:
            return r, None, str(e)[:200], (time.perf_counter() - t0) * 1000
        return r, resp, None, (time.perf_counter() - t0) * 1000

    out = open(HERE / a.out, "w")
    t0, done, local, agree, errs, n402 = time.time(), 0, 0, 0, 0, 0
    with cf.ThreadPoolExecutor(a.threads) as ex:
        for r, resp, err, ms in ex.map(one, rows):
            done += 1
            if resp is None:
                errs += 1
                n402 += "402:" in err
                out.write(json.dumps({"seq": r["seq"], "t": round(time.time() - t0, 2), "error": err}) + "\n")
                continue
            ans = resp["answers"]["label"]
            is_local = resp.get("usage", {}).get("input_tokens", 1) == 0
            local += is_local
            agree += ans["choice"] == r["jev"]
            out.write(json.dumps({"seq": r["seq"], "t": round(time.time() - t0, 2), "local": is_local, "choice": ans["choice"],
                                  "confidence": ans["confidence"], "jev": r["jev"], "jev_conf": r["conf"],
                                  "model": resp.get("model"), "ms": round(ms, 1)}) + "\n")
            if done % 1000 == 0:
                print(f"  {done:,}  {done / (time.time() - t0):5.1f}/s  local so far {local / done:.1%}  "
                      f"agree {agree / max(done - errs, 1):.2%}  errors {errs} (402: {n402})", flush=True)
    print(f"done: {done:,} titles, local {local:,} ({local / done:.1%}), agreement with Jev {agree / max(done - errs, 1):.2%}, "
          f"errors {errs} (402: {n402}), {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
