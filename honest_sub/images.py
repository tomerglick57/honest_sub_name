"""The image a post showed, fetched once and cached for the vision labeler.

Meme subs title nearly every post the same way (r/me_irl: "me_irl"), so the
title-based front-page measure sees nothing there; the content is the image.
The archive keeps no media, only links, so each image is fetched from where
the post pointed, in this order:

  * the post's own link when it is an image: i.redd.it, imgur (any imgur id is
    asked for as i.imgur.com/<id>h.jpg, a <=1024 px still that also exists for
    gifs and page links), or any other host answering with an image;
  * Reddit's preview of the post (`preview.images[0].source`, from the full
    post in the archive): the only image for videos (v.redd.it: a still frame),
    galleries (first item), crossposts and YouTube links, and sometimes a
    surviving copy of an imgur image removed since.

Measured on r/me_irl's front page: author-deleted posts have their link blanked
in the archive and deleted i.redd.it images answer 404, so neither can be
recovered; imgur answers a removed image with a redirect to removed.png.
Missing images are recorded with a reason, never silently dropped, because
their share differs by era and by removal status.

Cache: data/images/<sub>/<id>.jpg (RGB, longest side <= 1024, JPEG q85) and
data/images/<sub>/_fetch.jsonl, one row per post: {id, ok, via, reason}.
"""
from __future__ import annotations

import html
import io
import re

import requests
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True
Image.MAX_IMAGE_PIXELS = 200_000_000
MAX_SIDE = 1024
UA = "honest-sub-name/0.1 (research; subreddit characterisation)"
IMGUR_ID = re.compile(r"imgur\.com/(?:r/\w+/)?(\w{5,8})(?:[a-z]?\.\w{3,4})?(?:[?#].*)?$")


def link_candidates(p: dict) -> list[tuple[str, str]]:
    """(via, url) to try from the post's own link, before any preview."""
    u = (p.get("url") or "").strip()
    dom = (p.get("domain") or "").lower()
    if not u.startswith("http"):
        return []
    if "imgur.com" in dom:
        if "/a/" in u or "/gallery/" in u:
            return []  # albums need imgur's API; the preview is tried instead
        m = IMGUR_ID.search(u)
        return [("imgur", f"https://i.imgur.com/{m.group(1)}h.jpg")] if m else []
    if dom in ("v.redd.it", "youtube.com", "youtu.be", "m.youtube.com") or dom.startswith("self."):
        return []
    if "reddit.com" in dom:
        return []  # galleries and crossposts: preview or media_metadata
    return [("link", u)]


def preview_candidates(full: dict | None) -> list[tuple[str, str]]:
    """(via, url) from the full archived post: preview, gallery, crosspost parent."""
    if not full:
        return []
    out = []
    for f in [full] + list(full.get("crosspost_parent_list") or [])[:1]:
        imgs = (f.get("preview") or {}).get("images") or []
        if imgs and (imgs[0].get("source") or {}).get("url"):
            out.append(("preview", html.unescape(imgs[0]["source"]["url"])))
        meta = f.get("media_metadata") or {}
        order = [it.get("media_id") for it in ((f.get("gallery_data") or {}).get("items") or [])]
        for mid in [m for m in order if m in meta] or list(meta)[:1]:
            src = (meta[mid].get("s") or {})
            if src.get("u"):
                out.append(("gallery", html.unescape(src["u"])))
                break
    return out


def fetch_image(s: requests.Session, url: str) -> tuple[bytes | None, str]:
    """Download and normalise one image. Returns (jpeg bytes, "") or (None, reason)."""
    try:
        r = s.get(url, timeout=30, allow_redirects=True)
    except requests.RequestException as e:
        return None, f"error:{type(e).__name__}"
    if "removed.png" in r.url or "/removed" in r.url:
        return None, "removed"
    if r.status_code != 200:
        return None, f"http{r.status_code}"
    if not (r.headers.get("content-type") or "").startswith("image"):
        return None, "not-image"
    try:
        im = Image.open(io.BytesIO(r.content))
        im.seek(0)
        im = im.convert("RGB")
    except Exception as e:
        return None, f"decode:{type(e).__name__}"
    if im.width < 20 or im.height < 20:
        return None, "tiny"
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    bio = io.BytesIO()
    im.save(bio, "JPEG", quality=85)
    return bio.getvalue(), ""


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    return s
