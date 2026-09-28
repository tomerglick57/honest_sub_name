"""Per student version of a replay run: where in the stream it went into production, its calibration set and the
coverage it expected, and the local share it actually got. Reads the run's event log (samples.sqlite) and rows.npz.

    python versions.py runs/<name>
"""
import json
import pathlib
import sqlite3
import sys

import numpy as np

run = pathlib.Path(sys.argv[1])
db = sqlite3.connect(next((run / "state").glob("*/samples.sqlite")))
ev = [(kind, json.loads(d)) for kind, d in db.execute("SELECT kind, detail FROM events ORDER BY id")]
R = np.load(run / "rows.npz")
ver, local = R["version"], R["src_student"]
shadow = {d["version"]: d for k, d in ev if k == "shadow"}
promoted = [d for k, d in ev if k == "promoted"]
print(f"{run.name}: {len(promoted)} promotions, {sum(k == 'rejected' for k, _ in ev)} rejections, "
      f"{sum(k == 'fallback' for k, _ in ev)} fallbacks")
print(f"{'version':>12s} {'from row':>9s} {'rows':>7s} {'n_train':>7s} {'n_calib':>7s} {'expected cov':>12s} {'local share':>11s}")
for d in promoted:
    v = d["version"]
    n = int(v.split(":v")[-1])
    m = ver == n
    if not m.any():
        continue
    s = shadow.get(v, {})
    print(f"{v:>12s} {int(np.argmax(m)):9,d} {int(m.sum()):7,d} {s.get('n_train', 0):7,d} {s.get('n_calib', 0):7,d} "
          f"{s.get('expected_coverage', float('nan')):12.1%} {local[m].mean():11.1%}")
