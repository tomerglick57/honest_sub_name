"""Posts taken down after they had climbed, for the pages: data/out/late_removals.json (scripts/late_removals.py)."""
import json
import math
import pathlib

SRC = pathlib.Path("data/out/late_removals.json")
BOT = "a bot that lists posts vanishing from Reddit’s overall top thousand"


def late_rates(sub):
    """{"before"|"after"|"all": rates}, around 20 January 2025; None without the data. Of the front page on the days the bot ran:
    pol, oth = share of political and of other posts taken down later, all_ = of both, with the counts behind them (n_*, k_*).
    r/videos also has "ruled" and "paused", around 18 September 2025, both inside the bot's second run.
    All are minimums, and the bot listed half as many posts from November 2024 on: never compare "before" with "after"."""
    if not SRC.exists() or sub not in (eras := json.loads(SRC.read_text())["eras"]):
        return None
    e, out = eras[sub], {}
    for k, parts in {"before": ["before"], "after": ["after"], "all": ["before", "after"], **{x: [x] for x in ("ruled", "paused") if f"{x}_on" in e}}.items():
        on, on_pol, gone, gone_pol = (sum(e.get(f"{p}_{f}", 0) for p in parts) for f in ("on", "on_pol", "gone", "gone_pol"))
        out[k] = {"n_pol": on_pol, "k_pol": gone_pol, "n_oth": on - on_pol, "k_oth": gone - gone_pol,
                  "pol": gone_pol / on_pol if on_pol else None, "oth": (gone - gone_pol) / (on - on_pol) if on > on_pol else None, "all_": gone / on if on else None}
    return out


def late_odds(sub):
    """{"n": [political gone, political, others gone, others], "odds": [ratio, low, high]} of posts of 2,000 points or more since late November 2024, or None"""
    return json.loads(SRC.read_text())["odds"].get(sub) if SRC.exists() else None


def odds(strata):
    """Mantel-Haenszel odds ratio with its 95% range (Robins-Breslow-Greenland), over strata of [political gone, political,
    others gone, others]; None where one kind never went"""
    n = m = p = q = s = 0
    for a, x, b, y in strata:
        if x and y:
            t = x + y
            r, z = a * (y - b) / t, b * (x - a) / t
            u, v = (a + y - b) / t, (b + x - a) / t
            n += r; m += z; p += u * r; q += u * z + v * r; s += v * z
    if not n or not m:
        return None
    se, mid = math.sqrt(p / (2 * n * n) + q / (2 * n * m) + s / (2 * m * m)), math.log(n / m)
    return [round(math.exp(v), 2) for v in (mid, mid - 1.96 * se, mid + 1.96 * se)]
