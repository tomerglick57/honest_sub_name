"""Topic + US-stance labels for post images: honest_sub.topic for subs whose
titles carry nothing (r/me_irl titles nearly every post "me_irl").

Same four labels and rubric as the title labeler, read off the image instead
of the title, with one addition a picture needs: a politician's face used as
a reaction template for a joke about something else is O. Same throughput
settings (reasoning off, temperature 0, keyed-object schema), several images
per request, each preceded by its index.

The model is the LAN host's gemma-4-26b-a4b-qat (user's choice, 2026-10-26:
it was the model loaded there), not the 31b of the title labels, so image
shares are compared with image shares only. LMS_IMAGE_MODEL overrides it.
"""
from __future__ import annotations

import base64
import os

from .topic import LABELS, schema

MODEL = os.environ.get("LMS_IMAGE_MODEL", "google/gemma-4-26b-a4b-qat")
MODEL_TAG = f"{MODEL.split('/')[-1]}/vision/no-reasoning/t0/v1"

SYSTEM = """\
You label images posted to Reddit by subject and US political stance. Each image is one post: read any text in it and look at what it shows. For each numbered image output exactly one label:
 O = not about politics
 P = about politics, government, political figures, elections, protests, policy, war or international political conflict, but takes no clear US partisan side
 L = takes a US left-leaning side: critical of Trump, Republicans, conservatives, MAGA, or sympathetic to Democrats, progressives, the left
 R = takes a US right-leaning side: critical of Biden, Democrats, liberals, the left, or sympathetic to Trump, Republicans, the right
Judge only what the image itself shows and says. Mere appearance of a politician is P, not a side; a politician's face used only as a reaction template for a joke about something else is O. Label every item."""


def content(images: list[bytes]) -> list[dict]:
    parts = []
    for i, b in enumerate(images):
        parts.append({"type": "text", "text": f"Image {i}:"})
        parts.append({"type": "image_url",
                      "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}})
    return parts


def label_batch(lm, images: list[bytes], max_tokens: int = 2000, reasoning: bool = False) -> list[str]:
    extra = {} if reasoning else {"reasoning_effort": "none"}
    out = lm.chat_json(SYSTEM, content(images), schema(len(images)),
                       max_tokens=max_tokens if not reasoning else 12000,
                       temperature=0.0 if not reasoning else 0.6, extra=extra)
    labs = [out.get(str(i)) for i in range(len(images))]
    if any(l not in LABELS for l in labs):
        raise ValueError(f"schema violated: {labs}")
    return labs
