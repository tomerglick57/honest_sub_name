"""Shared parts of the deep-dive pages (scripts/me_irl_page.py,
scripts/memes_page.py): styles, the hover script, the SVG line chart, tables,
and the labeler checks read from data/out/image_check/.

Charts are inline SVG drawn here; the script adds the hover readout from the
same numbers, embedded as JSON (escaped against </script>). Every value is
also in the tables beside the charts.
"""
from __future__ import annotations

import html
import json
import pathlib

from .site import BASE_CSS

esc = html.escape
pc = lambda v, d=0: "–" if v is None else f"{100 * v:.{d}f}%"
rng = lambda a, b: f"{100 * a:.0f}–{100 * b:.0f}%"

CSS = BASE_CSS + """
:root{--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--grid:#e1e0d9;--axis:#c3c2b7;--chartmut:#898781}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#3987e5;--s2:#d95926;--s3:#199e70;--grid:#2c2c2a;--axis:#383835}}
:root[data-theme="dark"]{--s1:#3987e5;--s2:#d95926;--s3:#199e70;--grid:#2c2c2a;--axis:#383835}
.lede{font-size:18px;color:var(--mut);margin:0 0 30px}
.fig{display:flex;flex-wrap:wrap;gap:14px 36px;margin:0 0 30px}
.fig div{min-width:130px;max-width:210px}
.fig b{display:block;font-size:30px;line-height:1.1;font-weight:650;letter-spacing:-.01em}
.fig span{color:var(--mut);font-size:14px}
.wide{max-width:980px;margin:0 auto}
figure{margin:18px 0 8px}
figcaption{font-size:14px;color:var(--mut);margin:6px 0 0}
.chart{position:relative;overflow-x:auto}
.chart svg{display:block;width:100%;min-width:560px;height:auto;font:13px system-ui,-apple-system,"Segoe UI",sans-serif}
.chart .gl{stroke:var(--grid);stroke-width:1}
.chart .ax{stroke:var(--axis);stroke-width:1}
.chart .tk{fill:var(--chartmut);font-variant-numeric:tabular-nums}
.chart .ln{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.chart .ev{stroke:var(--ink);stroke-width:1;opacity:.35}
.chart .evn{fill:var(--ink);font-size:11px;font-weight:600}
.chart .lbl{fill:var(--ink);font-size:12.5px}
.chart .xh{stroke:var(--ink);stroke-width:1;opacity:.45}
.tip{position:absolute;pointer-events:none;background:var(--paper);border:1px solid var(--line);border-radius:6px;
  padding:6px 9px;font-size:13px;line-height:1.45;box-shadow:0 2px 8px rgba(0,0,0,.12);white-space:nowrap}
.tip b{font-variant-numeric:tabular-nums}
.tip i{display:inline-block;width:12px;height:2px;margin:0 6px 3px 0;vertical-align:middle}
.legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:14px;color:var(--mut);margin:4px 0 0}
.legend i{display:inline-block;width:16px;height:2px;margin-right:6px;vertical-align:middle}
details{margin:10px 0 0}
summary{cursor:pointer;color:var(--mut);font-size:14px}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.events{list-style:none;padding:0;margin:14px 0}
.events li{padding:12px 0;border-top:1px solid var(--line)}
.events .d{font-size:13.5px;color:var(--mut)}
.events q{display:block;margin:4px 0 0;quotes:none}
.verdict{font-size:22px;line-height:1.35;font-weight:600;margin:10px 0}
"""

JS = r"""
document.querySelectorAll('.chart[data-key]').forEach(box => {
  const d = JSON.parse(document.getElementById(box.dataset.key).textContent);
  const svg = box.querySelector('svg'), xh = svg.querySelector('.xh'), tip = box.querySelector('.tip');
  box.scrollLeft = box.scrollWidth;  // on a narrow screen open at the latest months
  const show = ev => {
    const r = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal;
    const x = (ev.clientX - r.left) * vb.width / r.width;
    let i = Math.round((x - d.x0) / d.dx);
    if (i < 0 || i >= d.months.length) { hide(); return; }
    const px = d.x0 + i * d.dx;
    xh.setAttribute('x1', px); xh.setAttribute('x2', px); xh.style.display = '';
    tip.replaceChildren();
    const h = document.createElement('div'); h.textContent = d.months[i]; tip.append(h);
    d.series.forEach(s => {
      const row = document.createElement('div'), k = document.createElement('i'), b = document.createElement('b');
      k.style.background = s.dash ? `repeating-linear-gradient(90deg,var(${s.color}) 0 5px,transparent 5px 8px)` : `var(${s.color})`;
      const v = s.values[i];
      b.textContent = v == null ? '–' : (100 * v).toFixed(d.digits) + '%';
      row.append(k, b, document.createTextNode(' ' + s.name)); tip.append(row);
    });
    tip.style.display = 'block';
    const bx = box.getBoundingClientRect(), left = px * r.width / vb.width + (r.left - bx.left) + box.scrollLeft;
    tip.style.left = Math.min(left + 12, box.scrollWidth - tip.offsetWidth - 4) + 'px';
    tip.style.top = '8px';
  };
  const hide = () => { xh.style.display = 'none'; tip.style.display = 'none'; };
  svg.addEventListener('pointermove', show); svg.addEventListener('pointerleave', hide);
});
"""


def line_chart(key, months, series, ymax, ystep, events=(), digits=1, h=300, right=150, tick=0):
    """series: [{name, color (css var), values: [float|None] aligned to months,
    dash (optional)}];
    events: [(YYYY-MM-DD, number)], drawn as numbered hairlines; right: room
    for the end labels; tick: decimals on the axis."""
    W, L, R, T, B = 720, 46, right, 26, 30
    dx = (W - L - R) / (len(months) - 1)
    y = lambda v: T + (h - T - B) * (1 - v / ymax)
    parts = []
    v = 0.0
    while v <= ymax + 1e-9:
        parts.append(f'<line class="gl" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                     f'<text class="tk" x="{L - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{100 * v:.{tick}f}%</text>')
        v += ystep
    parts.append(f'<line class="ax" x1="{L}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    for i, m in enumerate(months):
        if m.endswith("-01") and int(m[:4]) % 2 == 0:
            parts.append(f'<text class="tk" x="{L + i * dx:.1f}" y="{h - 10}" text-anchor="middle">{m[:4]}</text>')
    for date, n in events:
        if date[:7] in months:
            i = months.index(date[:7]) + (int(date[8:10]) - 1) / 31
            x = L + i * dx
            parts.append(f'<line class="ev" x1="{x:.1f}" x2="{x:.1f}" y1="{T - 4}" y2="{y(0):.1f}"/>'
                         f'<text class="evn" x="{x:.1f}" y="{T - 8}" text-anchor="middle">{n}</text>')
    ends = []
    for s in series:
        d, pen = "", False
        for i, v in enumerate(s["values"]):
            if v is None:
                pen = False; continue
            d += f'{"L" if pen else "M"}{L + i * dx:.1f},{y(min(v, ymax)):.1f}'
            pen = True
        dash = ";stroke-dasharray:5 4" if s.get("dash") else ""
        parts.append(f'<path class="ln" d="{d}" style="stroke:var({s["color"]}){dash}"/>')
        last = max((i for i, v in enumerate(s["values"]) if v is not None), default=None)
        if last == len(months) - 1:  # a series that stops early is left to the legend
            v = s["values"][last]
            ends.append({"oy": y(min(v, ymax)), "x": L + last * dx, "name": s["name"], "v": v, "color": s["color"]})
    ends.sort(key=lambda e: e["oy"])
    for j, e in enumerate(ends):  # labels at least 16px apart; a leader line ties each to its line's end
        e["ly"] = max(e["oy"], ends[j - 1]["ly"] + 16) if j else e["oy"]
    for e in ends:
        parts.append(f'<path d="M{W - R + 2},{e["oy"]:.1f}L{W - R + 6},{e["oy"]:.1f}L{W - R + 10},{e["ly"]:.1f}" '
                     f'fill="none" stroke-width="1" style="stroke:var({e["color"]})"/>'
                     f'<text class="lbl" x="{W - R + 14}" y="{e["ly"] + 4:.1f}">{esc(e["name"])} {100 * e["v"]:.{digits}f}%</text>')
    parts.append(f'<line class="xh" x1="0" x2="0" y1="{T}" y2="{y(0):.1f}" style="display:none"/>')
    data = {"months": months, "x0": L, "dx": dx, "digits": digits,
            "series": [{"name": s["name"], "color": s["color"], "values": s["values"], **({"dash": True} if s.get("dash") else {})}
                       for s in series]}
    legend = "".join(f'<span><i style="background:{swatch(s)}"></i>{esc(s["name"])}</span>' for s in series)
    blob = json.dumps(data).replace("</", "<\\/")
    return (f'<div class="chart" data-key="{key}"><svg viewBox="0 0 {W} {h}" role="img" aria-label="{esc(", ".join(s["name"] for s in series))}">'
            + "".join(parts) + '</svg><div class="tip" style="display:none"></div></div>'
            + (f'<div class="legend">{legend}</div>' if len(series) > 1 else "")
            + f'<script type="application/json" id="{key}">{blob}</script>')


def span_chart(months, groups, events=(), label=110, row=20):
    """Bars in time: groups [(heading, [(name, [(from, to, open)])])], dates
    YYYY-MM-DD. An open bar is solid to its last date and pale to the end of
    the chart: nothing after it shows the period ending. Hover text is each
    bar's own <title>; the page gives the same dates in a table."""
    W, R, T = 720, 14, 26
    dx = (W - label - R) / len(months)
    x = lambda d: label + dx * (months.index(d[:7]) + (int(d[8:10]) - 1) / 31)
    parts, y = [], T
    for head, rows in groups:
        parts.append(f'<text class="tk" x="0" y="{y + 14}">{esc(head)}</text>')
        y += row
        for name, spans in rows:
            parts.append(f'<line class="gl" x1="{label}" x2="{W - R}" y1="{y + row / 2:.1f}" y2="{y + row / 2:.1f}"/>'
                         f'<text class="lbl" x="{label - 8}" y="{y + row / 2 + 4:.1f}" text-anchor="end">{esc(name)}</text>')
            for a, b, is_open in spans:
                x0, x1 = x(a), max(x(b), x(a) + 3)
                tip = f'<title>{esc(name)}: {a[:10]} to {"the end of the data; last held title " if is_open else ""}{b[:10]}</title>'
                if is_open:
                    parts.append(f'<rect x="{x0:.1f}" y="{y + 4}" width="{W - R - x0:.1f}" height="{row - 8}" rx="3" '
                                 f'style="fill:var(--s1);opacity:.3">{tip}</rect>')
                parts.append(f'<rect x="{x0:.1f}" y="{y + 4}" width="{x1 - x0:.1f}" height="{row - 8}" rx="3" style="fill:var(--s1)">{tip}</rect>')
            y += row
        y += 6
    for i, m in enumerate(months):
        if m.endswith("-01"):
            parts.append(f'<text class="tk" x="{label + i * dx:.1f}" y="{y + 14}" text-anchor="middle">{m[:4]}</text>')
    for date, n in events:
        parts.append(f'<line class="ev" x1="{x(date):.1f}" x2="{x(date):.1f}" y1="{T - 4}" y2="{y}"/>'
                     f'<text class="evn" x="{x(date):.1f}" y="{T - 8}" text-anchor="middle">{n}</text>')
    names = ", ".join(n for _, rows in groups for n, _ in rows)
    return (f'<div class="chart"><svg viewBox="0 0 {W} {y + 22}" role="img" aria-label="Periods on the list: {esc(names)}">'
            + "".join(parts) + "</svg></div>")


def swatch(s):
    """Legend key: a solid line, or dashed for a series drawn dashed (the same
    sub measured another way)."""
    c = f'var({s["color"]})'
    return f"repeating-linear-gradient(90deg,{c} 0 5px,transparent 5px 8px)" if s.get("dash") else c


def table(head, rows, num=()):
    th = "".join(f'<th class="{"n" if i in num else ""}">{esc(h)}</th>' for i, h in enumerate(head))
    tr = "".join("<tr>" + "".join(f'<td class="{"n" if i in num else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
                 for r in rows)
    return f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

def upvoted(e):
    return "" if e.get("ratio") is None else f" · {100 * e['ratio']:.0f}% upvoted"


def pol2(l):
    return "O" if l == "O" else "pol"


def checks(sub):
    """The labeler checks for one sub, read from data/out/image_check/
    (scripts/image_label_check.py) and its labels."""
    base = pathlib.Path("data/out/image_check")
    rows = lambda f: [json.loads(l) for l in (base / f).read_text().splitlines()] if (base / f).exists() else []
    merged = lambda f: _merge(rows(f))
    out = {}
    pil = merged(f"{sub}.pilot.jsonl")
    pr = [r for r in pil.values() if r.get("b4") and r.get("ref")]
    if pr:
        out["pilot"] = (len(pr), sum(pol2(r["b4"]) == pol2(r["ref"]) for r in pr) / len(pr))
        out["pilot_share"] = (sum(r["b4"] != "O" for r in pr) / len(pr), sum(r["ref"] != "O" for r in pr) / len(pr))
    val = merged(f"{sub}.validate.jsonl")
    lab = {r["id"]: r["label"] for r in map(json.loads, pathlib.Path(f"data/out/frontpage/{sub}.img_labels.jsonl").read_text().splitlines())}
    vr = [(lab[i], r["ref"]) for i, r in val.items() if r.get("ref") and i in lab]
    if vr:
        out["validate"] = (len(vr), sum(pol2(a) == pol2(b) for a, b in vr) / len(vr),
                           sum(1 for a, b in vr if a != "O" and b == "O"), sum(1 for a, b in vr if a == "O" and b != "O"))
    rep = merged(f"{sub}.repeat.jsonl")
    rr = [(lab[i], r["again"]) for i, r in rep.items() if r.get("again") and i in lab]
    if rr:
        out["repeat"] = (len(rr), sum(a == b for a, b in rr) / len(rr))
    aud = json.loads((base / f"{sub}.audit.json").read_text())["rows"] if (base / f"{sub}.audit.json").exists() else []
    if aud:
        st = {r["id"]: r["side"] for r in map(json.loads, pathlib.Path(f"data/out/frontpage/{sub}.img_stance.jsonl").read_text().splitlines())} \
            if pathlib.Path(f"data/out/frontpage/{sub}.img_stance.jsonl").exists() else {}
        polr = [r for r in aud if r["first"] != "O"]
        out["audit_pol"] = (len(polr), sum(r["human"] != "O" for r in polr))
        out["audit_o"] = (sum(r["first"] == "O" for r in aud), sum(r["first"] == "O" and r["human"] != "O" for r in aud))
        out["audit_r"] = (sum(r["first"] == "R" for r in aud), sum(r["first"] == "R" and r["human"] == "R" for r in aud),
                          sum(r["first"] == "R" and r["human"] == "L" for r in aud))
        sided = [r for r in polr if r["human"] != "O" and r["id"] in st]
        if sided:
            out["audit_stance"] = (len(sided), sum(st[r["id"]] == r["human"] for r in sided),
                                   sum(r["first"] == r["human"] for r in sided))
    return out


def _merge(rows):
    m = {}
    for r in rows:
        m.setdefault(r["id"], {}).update(r)
    return m
