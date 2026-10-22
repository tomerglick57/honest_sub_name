# /// script
# requires-python = ">=3.11"
# dependencies = ["torch>=2.11", "torchvision", "transformers==5.10.2", "accelerate", "safetensors", "huggingface_hub", "pillow", "flash-linear-attention"]
# ///
"""Label titles with Cloudflare Clef in-process and in batches: the hybrid's Jev question, no server.

scripts/clef_serve.py answers one /v1/systemone request at a time (~2.6 titles/s on the 3090). This loads the
same release and runs the path of its systemone() -- encode_record, one forward pass, a softmax over each
option's logit, systemone_answer -- on several titles per forward pass, sorted by length so padding stays small.
Padding is on the right and the backbone is causal, so a title's answer does not depend on its batch-mates;
--check measures how close the answers stay to the ones the server gave in the r/pics trial.

Measured on the 3090 (2026-10-23, the first 300 trial titles): with --no-fla (the torch fallback the server ran)
batch 1 reproduces the served answers exactly, at 2.3 titles/s. flash-linear-attention's kernels run batch 16 at
10.2/s and batch 32 at 11.0/s (torch fallback 7.6-8.9/s), with 299-300 of 300 labels as served (the exception a
P/L near-tie, 0.382 vs 0.383) and confidences within 0.02. Their first run is slow (3.9/s at batch 16) while
Triton tunes them for each new padded length; the tuned kernels are cached on disk.

The state sent for a title is what honest_sub.topic_jev.label_one sends. Reads JSONL rows with "id" and "title",
appends {"id", "label", "conf", "p", "m"}; resumable by id.

  uv run scripts/clef_label.py IN.jsonl OUT.jsonl [--batch 32]
  uv run scripts/clef_label.py --check --batches 1,16 [--limit 300] [--no-fla]
"""
import argparse, json, pathlib, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from honest_sub.topic_jev import QUESTION  # noqa: E402

TRIAL = ROOT / "data/out/frontpage/pics.clef-flash.jsonl"  # scripts/clef_trial.py: the server's answers


def state_of(title):
    return " ".join((title or "").split())[:220] or "(untitled)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--model", default="Cloudflare/clef-flash")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--check", action="store_true", help="score against the served r/pics trial answers")
    ap.add_argument("--batches", default="1,16", help="--check: batch sizes to time, in order")
    ap.add_argument("--limit", type=int, default=0, help="--check: first N trial titles only")
    ap.add_argument("--no-fla", action="store_true", help="keep the torch fallback for the gated delta rule")
    a = ap.parse_args()
    if not a.check and not (a.inp and a.out):
        ap.error("IN.jsonl and OUT.jsonl are required unless --check")

    import torch
    import transformers.utils.import_utils as iu
    from huggingface_hub import snapshot_download

    if a.no_fla:  # before the Qwen3.5 modeling module is first imported
        iu.is_flash_linear_attention_available = lambda: False
    path = snapshot_download(a.model)
    sys.path.insert(0, path)
    from joint_schema_model import collate_records, encode_record, load_release_model, systemone_answer

    t = time.time()
    model, processor = load_release_model(path, device="cuda")
    tok, device = processor.tokenizer, next(model.parameters()).device
    name = a.model.split("/")[-1].lower()
    lm = model.language_model.model.language_model
    rule = next(l.linear_attn.chunk_gated_delta_rule for l in lm.layers if hasattr(l, "linear_attn"))
    print(f"{a.model} loaded in {time.time() - t:.0f}s; gated delta rule: {rule.__module__}.{rule.__name__}", flush=True)

    def encode(state):
        return encode_record(tok, {"model": name, "state": state, "questions": QUESTION}, processor=processor)

    @torch.inference_mode()
    def answer(encs):
        """Answers in the order given; a batch that runs out of memory is split in half."""
        try:
            logits = model(collate_records(encs, tok.pad_token_id, device))
        except torch.cuda.OutOfMemoryError:
            if len(encs) == 1:
                raise
            torch.cuda.empty_cache()
            h = len(encs) // 2
            return answer(encs[:h]) + answer(encs[h:])
        out = []
        for enc, rec in zip(encs, logits):
            (q, ql), = zip(enc.questions, rec)
            out.append(systemone_answer(QUESTION[q.question_id], dict(zip(q.option_ids, ql.float().softmax(-1).tolist()))))
        return out

    def run(items, batch, sink):
        """items: (id, state); sink(id, answer) per title. Longest first, so a batch that fits stays fitting."""
        encs = sorted(((i, encode(s)) for i, s in items), key=lambda x: -len(x[1].input_ids))
        t0, n = time.time(), 0
        for k in range(0, len(encs), batch):
            chunk = encs[k:k + batch]
            for (i, _), ans in zip(chunk, answer([e for _, e in chunk])):
                sink(i, ans)
            n += len(chunk)
            if n // 1000 != (n - len(chunk)) // 1000:
                print(f"  {n:,}/{len(encs):,}  {n / (time.time() - t0):.2f} titles/s", flush=True)
        return time.time() - t0

    if a.check:
        rows = [json.loads(ln) for ln in TRIAL.read_text().splitlines()]
        rows = rows[:a.limit] if a.limit else rows
        for b in (int(x) for x in a.batches.split(",")):
            got = {}
            wall = run([(r["id"], r["title"]) for r in rows], b, lambda i, ans: got.__setitem__(i, ans))
            same = sum(got[r["id"]]["choice"] == r["clef"] for r in rows)
            diff = sorted(abs(got[r["id"]]["confidence"] - r["conf"]) for r in rows)
            print(f"batch {b:3d}{' no-fla' if a.no_fla else ''}: {len(rows)} titles in {wall:.0f}s = "
                  f"{len(rows) / wall:.2f}/s; label = served {same}/{len(rows)}; |conf - served| "
                  f"p50 {diff[len(diff) // 2]:.4f} p99 {diff[int(len(diff) * .99)]:.4f} max {diff[-1]:.4f}; "
                  f"peak GPU {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB", flush=True)
            for r in [r for r in rows if got[r["id"]]["choice"] != r["clef"]][:10]:
                print(f"    {r['id']} served {r['clef']} ({r['conf']:.3f}) now {got[r['id']]['choice']} "
                      f"({got[r['id']]['confidence']:.3f})  {r['title'][:80]}", flush=True)
        return

    inp, out = pathlib.Path(a.inp), pathlib.Path(a.out)
    done = set()
    if out.exists():
        for ln in out.read_text().splitlines():
            try:
                done.add(json.loads(ln)["id"])
            except (json.JSONDecodeError, KeyError):
                pass  # a line cut short by a kill mid-write
    todo, seen = [], set()
    for ln in inp.read_text().splitlines():
        r = json.loads(ln)
        if r["id"] not in done and r["id"] not in seen:
            seen.add(r["id"]); todo.append((r["id"], state_of(r.get("title"))))
    print(f"{len(done):,} already labeled, {len(todo):,} to label at batch {a.batch}", flush=True)
    with out.open("a") as fh:
        def sink(i, ans):
            fh.write(json.dumps({"id": i, "label": ans["choice"], "conf": ans["confidence"],
                                 "p": ans["probabilities"], "m": name}) + "\n")
            fh.flush()
        wall = run(todo, a.batch, sink)
    print(f"clef_label done: {len(todo):,} in {wall:.0f}s ({len(todo) / max(wall, 1e-9):.2f}/s)", flush=True)


if __name__ == "__main__":
    main()
