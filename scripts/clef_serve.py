# /// script
# requires-python = ">=3.11"
# dependencies = ["torch>=2.11", "torchvision", "transformers==5.10.2", "accelerate", "safetensors", "huggingface_hub", "pillow"]
# ///
"""Cloudflare Clef as a local, Jev-compatible POST /v1/systemone endpoint.

Clef (huggingface.co/Cloudflare/clef-flash, Apache-2.0) is an open-weights decision model
whose release ships a `systemone()` that takes a Jev request body and returns a Jev response
body, so honest_sub/typesafe.py talks to it unchanged with TYPESAFE_BASE_URL pointed here.
The bearer key the client sends is ignored. One request at a time on the GPU.

  uv run scripts/clef_serve.py                       # clef-flash (9B, ~19 GB BF16: fits the 3090)
  uv run scripts/clef_serve.py --model Cloudflare/clef   # 27B: ~54 GB BF16, does not fit a 24 GB card
"""
import argparse, json, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from huggingface_hub import snapshot_download


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Cloudflare/clef-flash")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18090)
    a = ap.parse_args()

    path = snapshot_download(a.model)
    sys.path.insert(0, path)
    from joint_schema_model import load_release_model, systemone  # the release's own code, reviewed 2026-10-06

    t = time.time()
    model, processor = load_release_model(path, device="cuda")
    name = a.model.split("/")[-1].lower()
    print(f"{a.model} loaded in {time.time() - t:.0f}s; serving http://{a.host}:{a.port}", flush=True)
    gpu = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body):
            b = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/readyz":
                self._send(200, {"ok": True})
            elif self.path == "/v1/models":
                self._send(200, {"models": [{"id": name, "name": name}]})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/v1/systemone":
                return self._send(404, {"error": "not found"})
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                req["model"] = name  # answers are tagged with what actually ran, not the client's default
                with gpu:
                    resp = systemone(model, processor, req)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
                return self._send(400, {"error": f"{type(e).__name__}: {e}"})
            self._send(200, resp)

        def log_message(self, *args):
            pass

    ThreadingHTTPServer((a.host, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
