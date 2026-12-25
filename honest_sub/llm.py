"""Client for LM Studio's OpenAI-compatible server running on the Windows host.

WSL2 in NAT mode cannot reach the Windows host on its gateway address when the
Hyper-V firewall is on (`firewall=true` in .wslconfig) -- but the host's LAN
address works.  That address comes from DHCP and can change, so rather than
hard-coding it we probe the host's interfaces and cache whatever answers.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import time

import requests

class Truncated(RuntimeError):
    """Generation hit max_tokens. Content may be absent OR partial.

    Partial content is the dangerous case: it is a valid string but invalid
    JSON, so without this it surfaces far away as a JSONDecodeError rather than
    as the budget problem it is -- which killed a 5-hour overnight run.
    """


class WrongModel(RuntimeError):
    """The server does not serve the model asked for.

    LM Studio refuses such a request, but llama.cpp's llama-server ignores the
    request's model name and answers with whatever it has loaded: since late
    2026 the LAN host answers a request for the 31b with the 26b, HTTP 200.
    Labels are tagged with the model asked for, so this must stop a run.
    """


MODEL = os.environ.get("LMS_MODEL", "google/gemma-4-31b-qat")
# Preferred server: LM Studio on the second PC (user-designated 2026-09-08).
# Measured there: gemma-4-31b-qat does ~618 labels/hr (vs ~1000/hr for the
# 26B MoE on the Windows host) and, unlike the 26B, does NOT hit degenerate
# reasoning loops at temperature 0. Falls back to the local host if down.
REMOTE_HOSTS = ["http://192.168.1.185:1234"]
PORT = int(os.environ.get("LMS_PORT", "1234"))
CACHE = pathlib.Path.home() / ".cache" / "honest_sub_lms_endpoint"
IPCONFIG = "/mnt/c/Windows/System32/ipconfig.exe"


def _windows_ips() -> list[str]:
    try:
        out = subprocess.run([IPCONFIG], capture_output=True, text=True, timeout=25).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    ips = []
    for ln in out.replace("\r", "").splitlines():
        if "IPv4 Address" in ln and ":" in ln:
            ips.append(ln.split(":", 1)[1].strip())
    return ips


def _models(base: str, timeout: float = 5) -> list[str] | None:
    """Model ids the server lists, or None when nothing answers there."""
    try:
        r = requests.get(f"{base}/v1/models", timeout=timeout)
        return [m["id"] for m in r.json()["data"]] if r.ok else None
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def discover(force: bool = False, model: str = MODEL) -> str:
    """Return the base URL of a server that lists `model`.

    LMS_BASE, when set, is the only host considered: a run pointed at one
    machine must not drift to another."""
    env = os.environ.get("LMS_BASE")
    if env:
        ids = _models(env)
        if ids is None:
            raise RuntimeError(f"LMS_BASE={env} does not answer")
        if model not in ids:
            raise WrongModel(f"LMS_BASE={env} does not serve {model}; it lists {', '.join(ids)}")
        return env
    if not force and CACHE.exists():
        cached = CACHE.read_text().strip()
        if cached and model in (_models(cached) or []):
            return cached
    other = []
    for base in REMOTE_HOSTS + [f"http://127.0.0.1:{PORT}"] + [f"http://{ip}:{PORT}" for ip in _windows_ips()]:
        ids = _models(base)
        if ids and model in ids:
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(base)
            return base
        if ids is not None:
            other.append(f"{base} lists {', '.join(ids)}")
    if other:
        raise WrongModel(f"no server lists {model}: " + "; ".join(other))
    raise RuntimeError(
        "No LM Studio server found. Check it is running (`lms status` on Windows) "
        "and that its Developer tab is set to serve on the local network."
    )


class LMStudio:
    def __init__(self, model: str = MODEL, base: str | None = None, timeout: int = 900):
        self.base = base or discover(model=model)
        self.model = model
        self.timeout = timeout
        self.s = requests.Session()

    def chat(self, system: str, user: str, temperature: float = 0.2,
             max_tokens: int = 3000, json_schema: dict | None = None,
             retries: int = 3, want_reasoning: bool = False,
             extra: dict | None = None):
        """Gemma 4 is a reasoning model: it spends part of `max_tokens` on
        `reasoning_content` before emitting any answer.  Budget generously --
        too small a cap returns an empty string rather than an error.

        `extra` is merged into the payload, e.g. {"reasoning_effort": "none"},
        which LM Studio honours for Gemma 4 (the chat_template_kwargs and
        nested `reasoning` forms were measured to be silently ignored).
        llama-server is the other way round, so "none" is sent in both forms."""
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        payload.update(extra or {})
        if payload.get("reasoning_effort") == "none":
            payload.setdefault("chat_template_kwargs", {"enable_thinking": False})
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "honest_name", "strict": True,
                                "schema": json_schema},
            }
        last = None
        for attempt in range(retries):
            try:
                r = self.s.post(f"{self.base}/v1/chat/completions",
                                json=payload, timeout=self.timeout)
                if r.status_code >= 500:
                    last = RuntimeError(f"{r.status_code}: {r.text[:300]}")
                    time.sleep(2 * (attempt + 1)); continue
                r.raise_for_status()
                body = r.json()
                # LM Studio numbers extra instances of a model ("<id>:2")
                served = re.sub(r":\d+$", "", body.get("model") or self.model)
                if served != self.model:
                    raise WrongModel(f"asked {self.base} for {self.model}, {served} answered")
                choice = body["choices"][0]
                msg = choice["message"]
                content = (msg.get("content") or "").strip()
                reasoning = (msg.get("reasoning_content") or "").strip()
                if choice.get("finish_reason") == "length":
                    where = "all of it on reasoning" if not content else "mid-output"
                    raise Truncated(
                        f"hit max_tokens={max_tokens} ({where}); raise the budget")
                if not content:
                    raise RuntimeError(f"empty content (finish={choice.get('finish_reason')})")
                return (content, reasoning) if want_reasoning else content
            except requests.RequestException as e:
                last = e
                time.sleep(2 * (attempt + 1))
                # the LAN address may have moved; re-probe once
                if attempt == 1:
                    try:
                        self.base = discover(force=True, model=self.model)
                    except WrongModel:
                        raise
                    except RuntimeError:
                        pass
        raise RuntimeError(f"LM Studio call failed after {retries} attempts: {last}")

    def chat_json(self, system: str, user: str, json_schema: dict, **kw) -> dict:
        txt = self.chat(system, user, json_schema=json_schema, **kw)
        try:
            return json.loads(txt)
        except json.JSONDecodeError:
            # structured output occasionally arrives fenced despite the schema
            t = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
            return json.loads(t.strip())
