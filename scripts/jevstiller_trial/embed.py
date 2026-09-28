"""Encode every distinct title once with a Jevstiller encoder; replays reuse the matrix.

    python embed.py small     ->  emb_small.npy, emb_texts.json (row i of the matrix is text i)
"""
import json
import pathlib
import sys
import time

import numpy as np
from jevstiller import load_encoder

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
spec = sys.argv[1] if len(sys.argv) > 1 else "small"

texts = {}
for name in ("stream.jsonl", "newsubs.jsonl"):
    for ln in open(HERE / name):
        texts.setdefault(json.loads(ln)["text"], None)
texts = list(texts)
(HERE / "emb_texts.json").write_text(json.dumps(texts))

enc = load_encoder(spec, backend="onnx", device="cpu")
print(f"{enc.id} dim {enc.dim}; {len(texts):,} distinct texts", flush=True)
order = sorted(range(len(texts)), key=lambda i: len(texts[i]))   # similar lengths per batch: less padding
E = np.zeros((len(texts), enc.dim), np.float32)
t0, B = time.time(), 2048
for s in range(0, len(order), B):
    idx = order[s:s + B]
    E[idx] = enc.encode([texts[i] for i in idx])
    if (s // B) % 10 == 0:
        el = time.time() - t0
        print(f"  {s + len(idx):,}/{len(texts):,}  {(s + len(idx)) / el:,.0f} texts/s", flush=True)
np.save(HERE / f"emb_{spec}.npy", E)
(HERE / f"emb_{spec}.id").write_text(enc.id)
print(f"done in {time.time() - t0:,.0f}s -> emb_{spec}.npy", flush=True)
