"""A stand-in for api.typesafe.ai that answers from honest_sub_name's recorded Jev answers.

Jev's wire format (as in Jevstiller's own proxy tests): POST /v1/systemone -> {"model", "answers": {name: {"type":
"choice", "choice", "confidence", "probabilities"}}, "usage"} with an x-typesafe-request-id header; GET /v1/models.
Adds ~300 ms per answer (Jev's measured p50). Counts every billable call: GET /mock/stats.

    python mock_jev.py 18990 [BUDGET]     # BUDGET: billable answers before it replies 402 like an empty account
"""
import asyncio
import json
import pathlib
import sys

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

HERE = pathlib.Path(__file__).resolve().parents[2] / "data/out/jevstiller_trial"  # data: gitignored
ANS = {}
for ln in open(HERE / "stream.jsonl"):
    r = json.loads(ln)
    ANS[r["text"]] = r
stats = {"systemone": 0, "billed": 0, "billed_tokens": 0, "unknown_state": 0, "models": 0, "402": 0}
BUDGET = int(sys.argv[2]) if len(sys.argv) > 2 else 0


async def system_one(request: Request):
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer ") or len(auth) < 12:
        return JSONResponse({"detail": "invalid API key"}, 401, headers={"x-typesafe-request-id": "req_401"})
    body = await request.json()
    stats["systemone"] += 1
    if BUDGET and stats["billed"] >= BUDGET:
        stats["402"] += 1
        return JSONResponse({"detail": {"error_type": "billing_error", "message": "Your organization has no available "
                                        "TypeSafe credits (mock)."}}, 402,
                            headers={"x-typesafe-request-id": f"req_{stats['systemone']}"})
    await asyncio.sleep(0.3)
    r = ANS.get(body.get("state"))
    if r is None:
        stats["unknown_state"] += 1
        return JSONResponse({"detail": "mock: state not in the recorded answers"}, 400,
                            headers={"x-typesafe-request-id": f"req_{stats['systemone']}"})
    answers = {}
    for name, q in body["questions"].items():
        answers[name] = {"type": "choice", "choice": r["jev"], "confidence": r["conf"], "probabilities": r["probs"]}
    stats["billed"] += 1
    stats["billed_tokens"] += 508
    return JSONResponse({"model": "jev-1.13.0", "answers": answers, "usage": {"input_tokens": 508, "output_tokens": 45}},
                        headers={"x-typesafe-request-id": f"req_{stats['systemone']}"})


async def models(request: Request):
    stats["models"] += 1
    return JSONResponse({"models": [{"name": "jev-latest", "description": "mock", "release_date": "2026-09-10"}]},
                        headers={"x-typesafe-request-id": "req_models"})


async def get_stats(request: Request):
    return JSONResponse(stats)


app = Starlette(routes=[Route("/v1/systemone", system_one, methods=["POST"]),
                        Route("/v1/models", models, methods=["GET"]),
                        Route("/mock/stats", get_stats, methods=["GET"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning", timeout_keep_alive=75)
