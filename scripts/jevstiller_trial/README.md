# Jevstiller trial (2026-09-27)

Would [Jevstiller](https://github.com/tomerglick57/Jevstiller) 0.3.4 in front of Jev stretch the TypeSafe credit
for the screening labeler (`frontpage_label.py --labeler hybrid`: one Jev Choice question per title, keep the answer
at confidence >= 0.8, else gemma) without moving the numbers we publish?

No credit was spent. The credit ran out on 2026-09-19, partway through r/clevercomebacks (402 billing_error; 2,913
of its 13,516 titles got a Jev answer); the 239,347
Jev answers the hybrid recorded before that (19 subs, jev-1.13.0, label + confidence) are replayed as the teacher.
`jev-latest` still dates from 2026-09-10, so they are the live model's answers.

**Update, same day: Jevstiller 0.4.0 fixes it.** Its `confidence_floor` (built after this trial) makes the guarantee
cover our gate. Floor 0.8 on bge-base keeps every published number within 0.5 pp (L −0.9%, R −1.1%) at 1.90x titles
per credit; see [0.4.0](#040-confidence-floor) below. The 0.3.4 results that follow are why it was needed.

## 0.4.0: confidence floor

`Task(..., confidence_floor=0.8)`: a local answer counts as a mistake when its label differs from Jev's or when Jev's
confidence was below 0.8, and local answers report at least 0.8. A no-floor 0.4.0 run reproduces 0.3.4 row for row
(first 60,000 titles), so the differences below are the floor's. Target 0.98.

| run | local | titles per credit | outcome agreement* | gemma labels lost at the gate | L / R since 2024 | reaction subs 2024+ | worst sub-period | new subs, day one |
|---|---:|---:|---:|---:|---|---|---|---:|
| 0.3.4 drop-in, bge-small (for reference) | 72.1% | 3.58x | 92.55% | 1,691 | −7.3% / −10.0% | −1.7 pp | 3.8 pp | 75.5% |
| floor 0.8, bge-small | 42.2% | 1.73x | 98.91% | 156 | −0.5% / −0.9% | −0.1 pp | 0.3 pp | 39.6% |
| **floor 0.8, bge-base** | 47.5% | **1.90x** | 98.74% | 219 | −0.9% / −1.1% | −0.2 pp | 0.5 pp | 32.2% |
| floor + calib_fraction 0.5, audit 5%, bge-small | 45.6% | 1.84x | 98.70% | 276 | −1.0% / −1.8% | −0.2 pp | 0.9 pp | 37.9% |
| floor + calib_fraction 0.5, audit 5%, bge-base | 45.4% | 1.83x | 98.32% | 458 | −1.9% / −2.7% | −0.5 pp | 1.2 pp | 40.2% |

\* the caller's outcome at our gate: the label when the confidence is >= 0.8, else "unsure" (gemma).

* **The numbers hold.** Both floor runs pass every fidelity bar (worst sub-period 0.3–0.5 pp, L/R within ~2%); they
  miss only the 2x credit bar, bge-base narrowly. Single sub-months can still move more (worst month 1.0 pp on
  bge-small, 4.2 pp on bge-base): the guarantee is an average over traffic, and interleaved lanes concentrate misses.
* **A bigger calibration set doesn't help here** (the Jevstiller session's hypothesis for the low early coverage):
  2.2x the calibration rows moved bge-small from 1.73x to 1.84x and bge-base down to 1.83x, moved the numbers more,
  and the 5% audit made the bge-base run fall back 8 times, each restarting calibration. After the first ~20k titles
  the limit is the reaction subs (7–33% local), where many titles sit near Jev's 0.8 line (15% of all titles are
  below it).
* **Wire test** (`jevstiller serve` 0.4.0, floor 0.8, `key_ttl_s = 300`, our client, 10,000-call budget): every
  local answer reported >= 0.8 (min 0.954), lost flags were 0.26% of titles, and local answering stopped exactly 300 s
  after Jev's last successful answer; every title after that got the 402, which our code sends to gemma. The cost:
  21% local before the credit ran out (0.3.4: ~84%), so the budget lasted ~12.7k titles.
* **To run it:** `jevstiller serve` 0.4.0 with `[manager] confidence_floor = 0.8`, `[encoder] spec = "base"`
  (`pip install "jevstiller[gpu]"` on the GPU box), `[proxy] key_ttl_s = 300` (see `proxy.toml`), then
  `TYPESAFE_BASE_URL` pointing at it. Recorded answers can't be imported yet, so each new task bootstraps on ~5k Jev
  answers. Adopting it changes the labeler: record it in docs/audience-methodology.md.

## 0.3.4 (the original trial)

### What runs

| script | what |
|---|---|
| `build_dataset.py` | joins the recorded answers with census titles, in the order the screening lanes ran them; rebuilds each distribution from the confidence (Jev's confidence is the peakedness `(4·pmax−1)/3`, so pmax is exact; the rest is split by the trial's mean split, L1 error 0.057 on the 1,011 trial rows) |
| `embed.py small\|base` | encodes every distinct title once with Jevstiller's encoder |
| `replay.py` | streams the titles through `Jevstiller.route` → recorded Jev answer → `complete` (what `classify_batch` does), proxy defaults (`Config()`), inline training |
| `analyze.py` | credit, agreement with Jev, then the hybrid gate re-run on what comes back (the proxy's local `confidence` is the student's peakedness) and the screening table recomputed on the same rows |
| `compare.py` | one table over the arms, with the pass bar set before the runs |
| `analyze_newsubs.py`, `newsubs_gated.py` | the final student on day one of the 12 subs labeled gemma-only after the credit ran out |
| `mock_jev.py`, `wire_test.py` | the unmodified `honest_sub/typesafe.py` client → `jevstiller serve` → a Jev stand-in replaying recorded answers, with an optional credit budget (402 after N paid calls) |

```bash
python3 scripts/jevstiller_trial/build_dataset.py
uv venv data/out/jevstiller_trial/.venv --python 3.12
uv pip install --python data/out/jevstiller_trial/.venv/bin/python "jevstiller==0.3.4" zstandard
data/out/jevstiller_trial/.venv/bin/python scripts/jevstiller_trial/embed.py small    # ~20 min on CPU
scripts/jevstiller_trial/run_arms.sh small                                           # six arms in parallel
python3 scripts/jevstiller_trial/compare.py
```

Wire test (the proxy for real, with an optional credit budget on the Jev stand-in):

```bash
V=data/out/jevstiller_trial/.venv/bin
$V/python scripts/jevstiller_trial/mock_jev.py 18990 [BUDGET] &
$V/jevstiller serve --port 18991 --data-dir /tmp/jvs-proxy --upstream http://127.0.0.1:18990 --encoder small &
TYPESAFE_BASE_URL=http://127.0.0.1:18991 TYPESAFE_API_KEY=tsk_test python3 scripts/jevstiller_trial/wire_test.py --n 40000
```

### Results

Pass bar (set before the runs): >= 2x titles per credit, >= 98% agreement, no sub's political share (2023 or
2024-Aug 2026) moving > 1 pp, L and R counts since 2024 within 10% where >= 100.

| arm | local | titles per credit | agreement | L kept | R kept | gemma labels lost at the gate | max political-share move | L / R since 2024 | pass |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| drop-in, defaults (98%) | 72.1% | 3.58x | 98.70% | 90.9% | 90.2% | 1,691 | 3.8 pp (WhitePeopleTwitter 2023) | −7.3% / −10.0% | no |
| hard labels | 72.9% | 3.70x | 98.96% | 91.4% | 91.0% | 1,950 | 4.3 pp | −8.6% / −10.4% | no |
| target 95% | 86.0% | 7.17x | 96.05% | 50.1% | 50.9% | 2,528 | 6.2 pp | −12.1% / −14.1% | no |
| target 99% | 70.2% | 3.36x | 99.40% | 97.5% | 96.3% | 1,297 | 3.8 pp | −5.0% / −7.9% | no |
| sub-by-sub order | 66.4% | 2.98x | 99.11% | 96.7% | 95.6% | 1,074 | 1.6 pp (MurderedByWords 2024+) | −4.3% / −6.1% | no |
| gated, library mode | 42.6% | 1.74x | 98.91%* | 99.5% | 99.5% | 258 | 1.1 pp (WhitePeopleTwitter 2023) | −0.9% / −1.5% | no (narrowly) |
| drop-in, bge-base | 78.6% | 4.67x | 98.57% | 87.7% | 87.6% | 1,830 | 3.4 pp (WhitePeopleTwitter 2023) | −7.9% / −10.2% | no |
| gated, bge-base | 50.3% | 2.01x | 98.73%* | 98.8% | 98.1% | 297 | 1.2 pp (WhitePeopleTwitter 2023) | −1.2% / −1.6% | no (narrowly) |

\* agreement with the hybrid's decision: Jev's label when its confidence is >= 0.8, else U ("unsure, ask gemma").
Production made 239,347 Jev calls ($5.11) and 36,031 gemma calls. Reaction subs' 2024+ political share moves
−1.7 pp on average with the default drop-in (−3.4..−0.4) and −0.2 pp with either gated arm (−0.6..0.0).
Whole table: `data/out/jevstiller_trial/compare.txt`.

Findings:

* **The drop-in keeps its contract and breaks our gate.** The student is confident where Jev was not: on the
  10,807 titles production sent to gemma that the default student answered instead, Jev's median confidence was
  0.66 and the student's 0.90. Those titles are where gemma finds most of the published L labels (8.5k of 10.3k),
  and the student calls them O. Every drop-in arm moves the numbers the same way, towards "not political".
  Tightening the target doesn't help (99.4% agreement still moves r/WhitePeopleTwitter by 3.8 pp), a bigger encoder
  buys credit but not fidelity (bge-base: 4.7x, same drift), and neither does a stricter bar on local answers in our
  client: cutting the loss to ~50 titles keeps 16% local and sends 4x the production load to gemma.
* **Gated** (library mode, a 5-class task O/P/L/R/U taught from a wrapper around Jev's answer) is the only setup that
  keeps the numbers: 1.74x credit on bge-small, 2.01x on bge-base, reaction subs within 0.6 pp for 2024+ and L/R
  within 2%; the one miss against the bar is r/WhitePeopleTwitter 2023 at −1.1/−1.2 pp. On the 12 new subs it
  answers ~38% on day one with labels 99.7% in agreement with gemma (the drop-in student: 75%, but it turns most of
  the L/R titles it answers into O).
* **Shifts between subs.** The IID calibration holds only until the stream changes sub: when r/memes and
  r/WhitePeopleTwitter started, the default student ran at 90–94% agreement for ~12,000 titles before the drift
  monitor (500-answer audit window at 2%) fell back to Jev.
* **Wire test** (real proxy, background training): drop-in works with our client unchanged; 83.1% local on the
  first 40,000 titles at 98.75% agreement (6,741 paid calls, ~5.9x on those subs), local p50 92 ms vs 354 ms
  forwarded. With the budget exhausted after 100 more calls, it kept answering 97.6% locally at 95.4% agreement
  over 20,000 titles; status BROKEN, but no fallback: audit calls failed with 402, so the audit never reached the
  200 answers the drift check needs. A 402 doesn't revoke the key (only 401/403 do), so this lasts up to `key_ttl_s`
  (1 h).
* **Trimming our question is a small lever.** 97% of the billed tokens per title are fixed (495 of 508; the title
  adds ~13), but our question is only ~810 characters of JSON (roughly 150–200 tokens), so most of the fixed part is
  TypeSafe's own per-call overhead. Halving our text would save roughly 15–20%, not half (an estimate: only one
  question size has recorded usage).

Limits: agreement is with the published labels, not ground truth. Jev's distributions are rebuilt from label +
confidence (the hard-label arm bounds that). Where a replayed gate asks gemma about a title production never sent to
gemma (6,751 titles in the default drop-in, 96 in gated bge-base), the published label stands in. For
r/WhitePeopleTwitter 2024+ those are 286 titles published O: if gemma had called every one political the −3.4 pp would
shrink to −0.4 pp, and gemma disagrees with confident Jev on ~4% of titles (r/pics trial), so the realistic correction
is a few tenths of a point. The stream order is rebuilt from the lane logs, and the replays train inline where the
proxy trains in the background; the wire test's first subs ran more local than the replay's (83% vs ~56% over the
first 40,000 titles), without the early fallback the replay had.
