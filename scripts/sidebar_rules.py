"""When did the text beside a sub's page change? The rules in old.reddit.com's sidebar, from the Internet Archive's saved copies:
data/out/sidebar_rules.json.

Reads every copy in a sub's folders (SUBS; Music_days has the extra copies that narrow a change down to a day) under archived_pages.STORED (<time stamp>.html.gz), takes the sidebar's own text, and
keeps each version with the first and last copy that has it; printed are the lines that came and went. A change is dated only to
the gap between two copies. Counts that move by themselves (readers, users here) are not part of that text.

Usage: python3 scripts/sidebar_rules.py [SUB ...]
"""
import argparse, gzip, html, json, pathlib, re, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from archived_pages import STORED

OUT = pathlib.Path("data/out/sidebar_rules.json")
SUBS = {"AskReddit": ["AskReddit_old"], "Music": ["Music_old", "Music_rules", "Music_days"], "technology": ["technology_rules"], "pics": ["pics_rules"]}


def sidebar(f):
    """the sidebar's lines, or None if this copy has none"""
    page = gzip.decompress(f.read_bytes()).decode("utf-8", "replace")
    i = page.find('<div class="md">', page.find('<div class="titlebox">') + 1 or len(page))
    text = page[i + 16:page.find("</form>", i)] if i > 0 else ""
    # block tags end a line; links and bold text don't
    text = re.sub(r"<[^>]+>", "", re.sub(r"</?(?:p|li|ul|ol|h\d|br|hr|td|tr|th|table|div|blockquote|pre)\b[^>]*>", "\n", text))
    return [" ".join(x.split()) for x in html.unescape(text).split("\n") if x.strip()] or None


def versions(files):
    """[(first copy, last copy, copies, lines)] in time order; a new entry when the lines differ from the copy before"""
    out, files = [], sorted(files, key=lambda f: f.name)
    with ThreadPoolExecutor(8) as ex:  # the time goes into opening files, not into reading them
        sides = list(ex.map(sidebar, files))
    for f, x in zip(files, sides):
        if x is None:
            continue
        if out and out[-1][3] == x:
            out[-1][1:3] = [f.name[:8], out[-1][2] + 1]
        else:
            out.append([f.name[:8], f.name[:8], 1, x])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("subs", nargs="*", help="default: all of SUBS")
    a = ap.parse_args()
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    for s in a.subs or SUBS:
        v = versions([f for d in SUBS[s] for f in (STORED / d).glob("*.html.gz")])
        out[s] = [dict(zip(("first", "last", "copies", "lines"), x)) for x in v]
        before = []
        for first, last, n, lines in v:
            print(f"== r/{s} {first} to {last}, {n} copies, {len(lines)} lines")
            print("\n".join([f"  - {x[:220]}" for x in before if x not in lines] + [f"  + {x[:220]}" for x in lines if x not in before and before]))
            before = lines
    OUT.write_text(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
