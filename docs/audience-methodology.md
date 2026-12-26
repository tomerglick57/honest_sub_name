# Audience Signal Methodology

*Status: pre-registered 2026-08-29; G0 and Phase 1 executed 2026-08-30.*
*Outcomes are recorded in §10 below -- including a failed gate. The metric
definitions above are unchanged from pre-registration.*

## 1. Why moderation alone is not enough

The slant analysis produced a result that a moderation-only lens cannot even
express: r/conspiracy's **content** is 2.4:1 right-leaning (467 vs 197 sided
posts), while its **moderators** remove right-leaning posts *harder* (39.2% vs
26.9%, OR=0.57, p=0.0025). The community leans one way; the mod team pushes the
other. Whatever "the character of the sub" means, it is not decided at one gate.

A subreddit's visible character is produced by (at least) three filters in
series, and they can point in opposite directions:

```
submitted ──► survives mods ──► gets visibility ──► gets engagement
(posters)      (moderators)       (voters)            (commenters)
```

We have measured gate 2. This document specifies how to measure gates 3 and 4,
plus the population behind gate 1 — and how to combine them into an honest
description of **what a visitor actually sees**, which is the composition after
all filters, not at any single one.

It also fixes a vocabulary gap: today we cannot express "the mods are
even-handed but the audience buries dissent", which is a real and common
species of captured community — arguably more common than mod-driven capture,
because voting is free and invisible.

## 2. Who "the audience" is (three populations, mostly disjoint)

| population | observable? | via |
|---|---|---|
| **voters** | only in aggregate (votes are anonymous) | `score`, `upvote_ratio` per post |
| **commenters** | yes, individually | comment corpus (phase 2) |
| **posters** | yes, individually | `author` on posts |

Two consequences we must design around:

- **Votes on large subs come substantially from non-members** browsing r/all
  and r/popular. Vote-based metrics therefore measure a broader, more casual
  population than the community proper. For a sub like r/conspiracy the voters
  may partly be outsiders reacting. We cannot separate insider from outsider
  votes — this is a stated limitation, not a solvable one.
- The honest *name* should be about what determines visibility — the voters —
  because they decide what a visitor sees. Poster-population metrics (M5)
  characterise *who is there* instead. These answer different questions and are
  reported as separate fields, never blended.

## 3. Gate zero: score provenance (blocks everything else)

Measured on the current corpus: 42% of r/science posts sit at `score == 1`,
57% of r/conspiracy posts at `upvote_ratio == 1.0`, medians of 3–4 against
means of 62–709. Arctic Shift snapshots posts shortly after creation, so a
large fraction of scores were captured **before voting happened**. A post at
score 1 may be ignored or may simply have been photographed five minutes after
birth; the current data cannot tell, because our harvester drops
`retrieved_on` (the API *does* return it — it is in the 112-field full
response).

**No audience metric may be computed until snapshot age is verified.**

Decision procedure (G0):

1. Probe: fetch ~500 full posts per target sub, keep `retrieved_on`, and plot
   the distribution of `retrieved_on - created_utc`.
2. If a usable fraction (>60%) was snapshotted ≥24h after creation → add
   `retrieved_on` to `POST_KEEP`, re-harvest, and filter to mature snapshots.
3. Otherwise → re-fetch final scores live for exactly the post IDs we analyse.
   Reddit's `/api/info` accepts 100 fullnames per request (~10k posts ≈ 100
   requests), but requires OAuth app credentials the user must create. Fall
   back to checking whether Arctic Shift offers re-scanned score data.

Preference: live re-fetch even if (2) passes, because it yields *final* scores
for removed and surviving posts alike at a known common timepoint.

## 4. Metrics

Naming: M1–M5 reuse the existing post corpus and (for the three slant subs)
the ~11k stance labels already banked. M6 requires a new corpus.

### M1 — Vote asymmetry among survivors

*Do voters treat the two sides of the axis differently, where the mods let both
stand?*

- **Unit:** surviving (non-removed) post with a stance label A or B.
- **Computation:** score → percentile within its sub × month cohort (traffic
  grows over time; raw scores are incomparable across years). Compare percentile
  distributions of A vs B with Mann-Whitney U; report rank-biserial effect size.
- **Survivorship rule:** *only* survivors. Removed posts stop accruing votes;
  including them re-discovers the removal effect and mislabels it an audience
  effect.
- **Secondary signal:** `upvote_ratio` as a controversy measure, restricted to
  posts with `score ≥ 10` (the ratio is quantised and unreliable at low vote
  counts).
- **Free lunch:** for r/conspiracy, r/Conservative, r/politics the labels are
  already on disk — e.g. r/conspiracy has ≈144 surviving A and ≈284 surviving B
  posts. M1 costs zero new classification there.

### M2 — Visibility-weighted composition

*What does the front page actually look like?*

Raw composition weights a score-1 post equally with a score-20k post; visitors
experience neither equally. Two estimators, reported side by side:

- stance mix among the **top decile** of posts by within-month percentile
  (crude but assumption-free);
- stance mix weighted by `log10(1 + score)` (Reddit's hot ranking is
  logarithmic in score, so this approximates time-integrated visibility without
  simulating the decay term).

The gap between raw composition (what gets posted) and visibility-weighted
composition (what gets seen) is itself a finding: it is the audience's
editorial line, expressed in votes.

### M3 — Author attrition (chilling effect)

*Do dissenters stop coming back?*

The nastiest failure mode of gates 2–3: if hostile reception drives one side's
authors away, the sub grows **more** homogeneous while moderation grows
**lighter** — every per-post metric improves as capture deepens.

- **Unit:** (author, stance-labelled post) pair; author ≠ `[deleted]`.
- **Outcome:** does the author post again in the same sub within 90 days?
- **Comparison:** within stance, across reception (removed / bottom-quartile
  percentile / top-half); then across stances at matched reception. The
  double split matters: bad posts drive anyone away, so the signal is
  *differential* attrition at the *same* reception level.
- **Confound to state up front:** we observe leaving the sub, not leaving
  Reddit. An author who quits Reddit entirely inflates attrition everywhere.
  Mitigation: check the author's site-wide activity via Arctic Shift before
  counting them as chilled (they must post *somewhere* in the window).

### M4 — Self-deletion asymmetry

`removed_by_category == "deleted"` (author withdrew the post) is currently
discarded. Asymmetric self-deletion across stance is a pile-on proxy — people
deleting under hostile reception. Rates are meaningless alone (people delete
for many reasons); only the A-vs-B asymmetry, with the same Fisher +
permutation machinery as the moderation analysis, is reportable.

### M5 — Cross-sub author footprint

*Who is this community, independent of what they write here?*

Take the top ~300 non-bot posters of a target sub; for each, fetch their
posting distribution across all of Reddit (`/api/users/interactions/subreddits`
— **endpoint contract must be verified before building**, we have never called
it). Aggregate into: which other subs are over-represented among this sub's
core posters, versus the same statistic for a size-matched neutral baseline
sub. If r/conspiracy's core posters are disproportionately also r/Conservative
posters, that is an audience fingerprint no careful on-sub posting hides.

- Cheap: no classification, pure counting.
- Bot filter first: exclude `AutoModerator`, accounts with >X posts/day, and
  the sub's own mod list where retrievable.
- **Ethics constraint (hard):** aggregate statistics only. No per-user data in
  any output, ever. The published artefact is "N% of core posters are also
  active in r/X", never a list of names.

### M6 — Comment-level analysis (phase 2, separate corpus)

The biggest blind spot: a sub can allow dissenting posts and delete dissenting
*comments* — cheaper, less visible, probably where most real gatekeeping
lives. Everything above has a comment analogue: comment removal asymmetry,
comment vote asymmetry, commenter attrition.

Scoped as a separate project deliberately: r/conspiracy alone has 44.2M
comments against 1.85M posts (24×), and comment stance classification at our
measured ~1,000 labels/hr does not scale to that without aggressive sampling
design (per-thread sampling under stance-labelled posts is the likely shape).

## 5. Statistical discipline

- Scores are extremely heavy-tailed (median 4, mean 709 on r/science). **No
  means, no t-tests.** Rank-based everything; percentile-normalise within
  sub × month before any cross-time pooling.
- Every asymmetry claim ships with: effect size, exact test p, permutation p
  (5,000 shuffles of the stance labels), and achieved power at the observed
  group sizes for a target effect (OR=2 or rank-biserial 0.2).
- **Nulls are only reportable at ≥80% achieved power**, and are then stated as
  "no asymmetry detected at power P", never as "even-handed". Non-differential
  label noise (measured: 89% stability) biases toward null; findings are
  conservative, nulls are weak.
- Multiple comparisons: the family is (subs × metrics). With 3 subs × 3
  primary metrics (M1, M3, M4) that is 9 tests → Benjamini-Hochberg at
  q=0.05 for discovery, with the headline claims re-checked against Bonferroni.
  M2 and M5 are descriptive (no hypothesis test), reported with CIs only.
- This document is the pre-registration: metrics, thresholds, and controls are
  fixed *before* the runs. Anything exploratory that comes up later gets
  labelled exploratory in the output.

## 6. Validation gates (in order; a failed gate stops the line)

| gate | test | pass condition |
|---|---|---|
| G0 | score snapshot age probe | ≥60% mature snapshots, or live re-fetch working |
| G1 | positive control, M1 on r/Conservative | voters bury left-leaning content (direction known a priori), q<0.05 |
| G2 | permutation control | shuffled labels kill every significant result |
| G3 | label stability | already measured at 89%/3 passes; re-verify only if the classifier or prompt changes |
| G4 | power | ≥80% for the target effect before any null is interpreted |

G1 is the same logic that validated the moderation pipeline: a flaired-only
partisan sub's audience *must* show the expected vote asymmetry. If it does
not, the metric — not the sub — is broken.

## 7. Output schema change

The lesson of r/conspiracy is that collapsing gates into one "bias" number
produces confidently wrong labels. The per-sub record gains separate,
never-blended fields:

```json
{
  "content_lean":        {"ratio": "...", "n_A": 0, "n_B": 0},
  "moderation_asymmetry":{"odds_ratio": 0, "p": 0, "direction": "..."},
  "audience_asymmetry":  {"effect": 0, "p": 0, "direction": "...", "power": 0},
  "visibility_mix":      {"raw": "...", "weighted": "..."},
  "attrition":           {"differential": 0, "p": 0},
  "funnel_summary":      "one sentence per gate, sourced from the fields above"
}
```

The honest description then *cites the gates separately* ("posted content leans
X; moderators trim Y harder; voters amplify Z"), and the LLM keeps the job it
is good at — phrasing — while every load-bearing number stays measured.

## 8. Phasing and cost (measured rates: ~1,000 labels/hr, ~150 posts/sec harvest)

| phase | work | new classification | wall-clock |
|---|---|---|---|
| 0 | G0 probe + `retrieved_on` fix (+ optional live re-fetch) | none | hours |
| 1 | M1 + M2 + M4 on the three slant subs | none (labels banked) | < 1 day |
| 2 | M3 attrition (needs author post-history lookups) | none | ~1 day |
| 3 | M5 footprint (verify endpoint, then build) | none | ~1 day |
| 4 | new target subs through the full funnel | ~6k labels/sub ≈ 6h/sub | per sub |
| 5 | M6 comments | new corpus + sampling design | separate project |

## 9. Known limitations, stated rather than solved

- Voter identity is unobservable; insider/outsider votes cannot be separated.
- Brigading events (r/all spikes, external links to threads) inject foreign
  votes; month-level percentile normalisation dampens but does not remove this.
- `author == "[deleted]"` posts are invisible to M3/M5.
- Vote fuzzing: Reddit perturbs displayed scores anti-bot; harmless at rank
  level, another reason not to use raw values.
- Engagement ≠ endorsement: comment counts are excluded from all asymmetry
  metrics for exactly this reason; they return only in M6 where stance is known.

## 10. Execution log (what actually happened)

### G0: passed, and the score-provenance alarm was a false alarm

`retrieved_on` is ~36 seconds after creation for 100% of probed posts -- but
scores are **age-stationary**: posts 2 days old show the same medians and
thousands-scale maxima as posts 3 years old (r/politics medians 20-75 at every
age bucket). Arctic Shift refreshes scores after ingestion; `retrieved_on`
records only first contact. The low medians that triggered the alarm (42% of
r/science at score==1) are organic -- most posts genuinely die unvoted. Scores
are usable as-is. A live OAuth spot-check remains optional belt-and-braces
(anonymous `/api/info` returns 403).

### Phase 1 results (M1 + M2, survivors only, banked labels)

| sub | surviving A:B | median pctile A / B | rank-biserial | MW p | visibility mix (A) |
|---|---|---|---|---|---|
| r/politics | 827 : 144 | 0.71 / **0.13** | **0.77** | 2.8e-49 | 85% raw -> **96%** weighted |
| r/conspiracy | 144 : 284 | 0.455 / 0.455 | -0.05 | 0.42 | 34% raw -> 33% weighted |
| r/Conservative | 39 : 299 | 0.50 / 0.52 | 0.02 | 0.87 | -- |

r/politics: the audience buries surviving right-leaning content massively
(top decile: 142 left vs **1** right). Moderation and voting push the same
direction; the visible sub is ~96% left after both gates.

r/conspiracy: voters are neutral. Its right-lean is composition-driven --
posted 2.4:1 right, mods trim right harder, voters amplify neither side.

### G1: FAILED as pre-registered -- adjudicated by audit, metric semantics at fault

r/Conservative's audience showed no burial of "left" survivors (p=0.87).
Reading the titles resolves it: the top-upvoted "A-labelled" survivors are
right-wing posters **quoting the left to mock it** ("Biden: 'MAGA Republicans
are a threat'", "Keith Olbermann says RFK Jr. must withdraw"). The classifier
labels the stance the *title text expresses* -- correct per its instructions,
wrong for this use. **Title-stance != poster-stance under quotation**, and the
error concentrates precisely where the vote test needs precision: in-group
spaces, where out-group quotation is a dominant genre.

Consequences:

- The r/politics result stands: its B-labelled survivors were audited earlier
  and are genuine right-framed content, and the metric demonstrably detects
  vote asymmetry (it is not broken).
- The r/Conservative *moderation* OR (2.67) is if anything an underestimate:
  some "surviving A" is mock-quotation rather than genuine left content, so
  genuine-left survival is rarer than measured.
- The r/conspiracy vote-null carries unquantified quotation contamination;
  direction unknown.

### Required fix before M1 is trusted on in-group subs

Add a poster-stance pass: classify whether the title *advocates* the stance or
*quotes/showcases the out-group* (label Q), and run vote asymmetry on advocacy
posts only. Small job (~340 surviving sided posts for r/Conservative); needs
its own validation batch before use, since irony detection is harder than
stance detection. G1 is then re-run on advocacy-only labels; the gate remains
failed until it passes.

### Batch of 2026-09-04: advocacy-vs-quotation pass executed

Probe gate 16/16. All 3,077 sided titles q-labelled, plus ~2,400 additional
r/Conservative stance labels to grow the left-advocacy survivor sample
(70 ADV-A survivors, up from ~28). Finished in 5h48m against a 7h budget.

**Every moderation OR is robust to dropping quotation posts** (all-sided ->
advocacy-only): r/Conservative 2.67 -> 2.68, r/conspiracy 0.571 -> 0.58,
r/politics 0.404 -> 0.399. The moderation findings were not quotation
artifacts.

**r/politics vote asymmetry survives at full strength** on advocacy-only
(rank-biserial 0.757, p=8.7e-38). **r/conspiracy's vote-null persists** at
usable n (131 vs 257, rb=-0.03): its audience genuinely amplifies neither
side; the sub's right-lean remains composition-driven at every gate.

**G1 after the fix: direction correct, marginally underpowered.** Removing
quotation posts flipped r/Conservative's vote effect from +0.02 to -0.138
(left advocacy ranks lower, as a partisan sub's audience must behave), p=0.059
at n_A=70. The contamination hypothesis is confirmed directionally; the gate
formally remains open until p<0.05, which at the observed effect size needs
roughly 3x the ADV-A survivor sample (~4-5h more Conservative classification).

Genre map note: QUO share among surviving left-labelled posts in
r/Conservative is 28.6% overall but concentrates among top-scored posts
(the audited top-10 were mostly quotation) -- quotation is not just noise, it
is the sub's preferred way of engaging the out-group, and it earns upvotes
there.

### Batch of 2026-09-04 (second window): G1 closed; M3 and M4 executed

**G1 PASSES.** Survivors-only expansion tripled the left-advocacy sample
(70 -> 151): rank-biserial -0.115, MW p=0.019, perm p=0.02. All
pre-registered validation gates are now closed.

**M4 (self-deletion):** r/Conservative's author-deleted posts are 30% left vs
11% left among kept -- OR=3.27, p=3.3e-05: left posters withdraw their own
posts at ~3x the odds, the predicted pile-on signature. r/politics shows no
asymmetry (p=0.39). r/conspiracy's deleted arm was cut by the deadline and
remains to run (~20 min GPU).

**M3 (attrition, site-active authors only, 90-day window):**

- r/Conservative, removed stratum: left advocates return 42% vs right 68%
  (p=1.1e-08) -- removal drives the two sides away at very different rates.
- r/conspiracy, KEPT stratum: left 69% vs right 84% (p=0.0019). The first
  asymmetry found at any gate in r/conspiracy: neither mods nor voters enforce
  its lean, but left advocates disproportionately do not come back even when
  untouched. Composition-driven lean with a retention mechanism.
- r/politics, kept stratum: right advocates churn more (78% vs 91%, p=1.5e-4).

**Stated limitation (pre-specified confound, uncontrolled):** returning to the
sub conflates chilled regulars with drive-by visitors who never intended to
stay; cross-posting partisans are plausibly more often visitors. The fix is a
prior-activity stratification (author active in-sub before the post), one
additional API pass per author, not yet run. M3 directions are therefore
suggestive; magnitudes should not be quoted until that control exists.

**Process note:** the deadline correctly stopped M4 mid-stage, but the
analysis script crashed on the absent conspiracy file and, because it wrote
its report only at the end, an already-computed G1 PASS reached only the log.
Fixed: missing stage files now yield empty sections, and the run's data was
never at risk (all label writes are incremental).

### Final batch (2026-09-05): all queued work executed, project goal delivered

**M3 visitor control (pre-specified):** changes conclusions, as designed.
r/Conservative's removal-chilling survives strongly among established regulars
(left return 57% vs 82%, p=4.7e-06; left advocates are also 29% visitors vs
12% for right). r/politics survives (kept right regulars 82% vs 93%,
p=6.4e-4). r/conspiracy attenuates: kept-stratum regulars 76% vs 86%, p=0.03
-- direction holds, downgraded to suggestive; the earlier p=0.0019 was partly
drive-by visitors.

**M4 completed:** r/conspiracy shows no significant self-deletion asymmetry
(OR=0.52, p=0.12). r/politics is marginal (right posters self-delete at ~2x
odds, p=0.047) -- suggestive only.

**Deliverable:** the Honest Subreddit Audit page -- 100 ranked ledger entries
(honest name, description, measured gap score, removal evidence) plus
four-gate funnel profiles for r/politics, r/conspiracy, r/Conservative with
visitor-controlled retention. Deep-dive names were set deterministically after
the model twice echoed the sub's own name despite instruction.

### Night of 2026-09-07/08: r/PublicFreakout and r/pics (2025-26) through the funnel

**r/PublicFreakout** ("people freaking out in public", no political mandate):
92% of posts are not politically sided; the sided 8% run 5.9:1 LEFT (242 vs
41), the most lopsided composition audited. Moderation is direction-neutral
(OR=0.61, p=0.20). Voters bury surviving right advocacy (median percentile
.17 vs .64, rb=0.63, p=1.8e-05), and right-advocacy regulars quit even when
their posts are kept (47% vs 86% return, p=0.001, visitor shares equal at
22%). The character mechanism mirrors r/politics -- audience-enforced -- under
a name that promises no politics at all. Label audit: one visible mislabel in
14 sampled advocacy titles, consistent with measured noise.

**r/pics, time-resolved** (the audit's first era-split entry): the pooled
verdict ("no gap") is right for 2023-24 and wrong after. In 2025 removal
tripled to ~46% and removals now exceed keeps; political subjects rose from
3% to 33% of the top score decile by 2026 (keyword screen) while explicit
advocacy stayed rare (1.8% of posts, 49L:18R). Removal is direction-neutral
(p=0.78). The politicization is topical and vote-driven; the sided sample is
too thin (18 R) for any directional stance claim, and none is made.

**Methodology lesson recorded:** a pooled multi-year verdict can be clean
while the sub changes underneath it. Time-resolved checks (removal trajectory,
visibility-weighted topic share by year) belong in the standard pipeline.

### Crowd co-activity layer (2026-09-08): the pics agenda change came with new people

New metric M7: per half-year, the share of a sub's sampled posters (80/bucket)
also posting that half-year in a disclosed political-subreddit set, reported as
the EXCESS over a genre-matched baseline crowd (r/aww, harvested to 2008).
Title-independent by construction.

Validated behaviours: the baseline absorbs the small-Reddit era (2008-09 raw
shares of 25-58% on BOTH subs net to ~zero excess); the 2023 John Oliver
protest -- an in-community event -- correctly leaves no trace.

Finding: single buckets are noise-limited (band +/-7.5pt at n=80) and only
2025H1 clears it alone, but pooled over 2024H2-2026H1 the pics crowd is
politically co-active at 10.0% vs the baseline's 1.9% (OR 5.8, p=1.4e-05).
An auditability flaw was found and fixed by re-query: the runner stored only
a boolean, so positives were re-checked for WHICH sub triggered them --
70% are explicit political subs, and excluding the two borderline members
of the set (PublicFreakout, conspiracy) sharpens the result to 8.1% vs 1.2%
(OR 7.0, p=4e-05). Store the triggering subs, not a boolean, in future runs.

Verdict revision recorded honestly: the interim read (pics half only)
leaned "same crowd, new votes"; the completed baseline flipped it. The 2024-26
front-page politicization is accompanied by a measurable influx of politically
active posters -- the wedge and the crowd arrived together.

### Model migration validated (2026-09-09): gemma-4-31b-qat on 192.168.1.185

All three gates re-run on the new user-designated backend, same protocols as
the 26B baseline:

| gate | 26B (local) | 31B (remote) |
|---|---|---|
| Q-pass probe (16 titles) | 16/16 | **16/16** |
| stance stability, 3 passes x 36 titles | 89% identical | **100% identical** |
| positive control left-share (Conservative / democrats) | 22% / 94% | **12% / 94%** |

The 31B is cleaner on every axis: perfectly stable labels at temperature 0.6,
wider control separation (82pt vs 72pt), and no temperature-0 reasoning loops.
Cost: ~370-620 labels/hr vs ~1000/hr (the control batches ran at ~390/hr under
concurrent load). Existing measured results remain 26B-labeled; the two models
agree at the validation level, so cross-model pooling of labels is acceptable
for composition counts but re-labeling is preferred for any new asymmetry
test that pools old and new data.

### r/pics census and the front-page monitor (2026-09-12)

**Why the earlier r/pics series was replaced.** `harvest_subreddit` walks
each window ascending and stops at its quota, so every stratum is the opening
hours of its window: 37,000 of the 45,000 historical r/pics posts fall in the
first week of a quarter, most within hours of midnight on Jan 1 / Apr 1 /
Jul 1 / Oct 1. The "top decile" in `pics_timeseries.json` was the top of a few
hundred early-morning posts, not the front page. The "twelve flat years, then
the 2024 split" reading rests on that sample and does not survive the census.

**Census.** `scripts/census.py` walked every r/pics post, 2008-01 to 2026-09:
8,281,820 posts in 163 minutes (two workers, `limit=auto`), every completed
month within 0.13% of Arctic Shift's own monthly count.

**M8, front-page political share.** Each UTC day's ten highest-scoring posts
by final score, removed posts included, title labeled O / P / L / R by
gemma-4-31b-qat on the LAN host with reasoning off (`honest_sub/topic.py`,
`scripts/frontpage_label.py`). Ranking within the day cancels traffic growth
and score inflation. Submissions are a seeded random 100 posts per month drawn
from the census (`honest_sub/frontpage.py`, shared by labeler and analysis).

| label check | result |
|---|---|
| two passes, temperature 0 | 79/80 identical |
| 261 stratified titles re-labeled with reasoning on | political-vs-not 96.2% (κ 0.91; 92.0% on 2024–26), four-way 86.2% (κ 0.81) |
| side disagreements | fast labels err toward R (8 R→L vs 2 L→R): the L:R imbalance is understated |
| r/pics' own "Politics" flair on front-page posts | 79% labeled political; misses are image-only captions ("Mittens", "This is America") and people in the news after the model's training |

Titles only, never images: every share is a floor, most of all in the latest
months, where the model does not recognise the names.

**M9, comment index.** Share of ALL comments matching a fixed 21-term US
political vocabulary, counted server-side with Arctic Shift's aggregate
endpoint over ~125M r/pics comments, against r/mildlyinteresting. Two archive
behaviours had to be engineered around, both now in the README: windows not
starting at UTC midnight return HTTP 200 with zero-count buckets (the first
run undercounted about tenfold: 154 recorded vs 1,533 true for
mildlyinteresting 2024-01), and election-week days time out even as one-day
windows, so they are counted in hour-aligned 6-hour pieces (verified exact:
10+3+171+3 = 187). Verification: 12 months, six per sub, 2008–2024, recounted
day by day: 12/12 exact.

| period | r/pics comments naming US politics | × baseline |
|---|---|---|
| 2009–2015 | 0.3–0.7% | 2.5–4× |
| 2016 | 3.0% | 6× |
| 2017–2019 | 2.5–4.0% | ~10× |
| 2020 | 5.0% | 13× |
| 2022–2023 | 2.8–3.0% | 6–7× |
| 2024 | 9.0% (Jul–Nov 2024: 10.6–14.3%) | 17× |
| 2025 / 2026 | 7.9% / 5.5% | 14× / 13× |

**Moderation, from the census.** Removal is recorded in the archive from 2019.
Moderator removal of all submissions: 13% (2020), 24% (2022), 13% (2023), 15%
(2024), 41% (2025), 47% (2026). Locked posts 34% and 44% in 2025–26, mostly
alongside removal. Author self-deletion is not comparable across eras (23–34%
in 2020–22, under 5% after 2023: a change in archive capture, not behaviour)
and is not used.

**Front page, final** (every day 2008-01 to 2026-09; 90,148 titles labeled,
0 failed batches). A typical 2008–2015 month was 4.8% political (10th–90th
percentile 2.9–8.2%); years ran 3.7–6.3% in 2009–2016. Waves of 8–19% a year
followed in 2017–2023; then 34% in 2024, 44% in 2025, 41% in 2026 to date.
Every week since 15 January 2024, 138 in a row, has been above the 2008–2015
90th-percentile month; before 2016 a typical year had about eight such weeks.
Submissions went from ~4.6% political (2008–15) to 9–13% (2024–26): what gets
posted rose about 2×, what reaches the top about 7×, so the audience's lift
grew from ~1.2× to ~4×.

Sides: 2,121 left-sided vs 322 right-sided front-page posts overall; 186:77
before 2016, 1,155:139 since 2024.

Cross-checks independent of the model: a keyword screen and r/pics' own
"Politics" flair on the same front-page posts track the model's series month
by month (common peaks Aug 2024, Feb–Mar 2025, Jan 2026) and confirm a real
easing in Aug–Sep 2026 (model 23% / keyword 11% / flair 9% in August). The
John Oliver protest (June–July 2023) does not leak in: 22 of 385 front-page
titles naming him were labeled political.

Front-page removal by moderators, political vs other: no difference in
2020–21; 15.8% vs 9.3% pooled over 2022–23 (OR 1.83, Fisher p=6.8e-10); from
2024 almost no front-page removals are recorded for either (0.1–1.2%) while
all-submission removal reached 41–47%. That cross-era drop is archive
capture, not moderation (settled 2026-12-26, "Late removals" below): on r/pics
the r/undelete bot saw 10.2% of political front-page posts (189 of 1,852) and
5.3% of others (116 of 2,198) go from 20 January 2025 to February 2026.

**Newcomers vs regulars (tenure from the census).** Every author's first
r/pics post is known back to 2008, so each front-page post splits into
newcomer (first r/pics post under a year earlier, the first included) or
regular (a year or more); deleted accounts are left out, 2008 skipped.

| political share of front-page posts | 2010–15 | 2016–23 | 2024 on |
|---|---|---|---|
| newcomers | 4.5% | 12.9% | 42.9% |
| regulars | 4.8% | 12.5% | 35.4% |

Newcomers' submissions since 2024: 12.8% political vs 8.2% for regulars.
Posters who first appeared in 2024 or later made 69% of the 2025–26 political
front page while being 63% of the front page. Shift-share, 2010–15 to
2024–26 (+34.9 points): newcomers becoming more political +23.2, regulars
+10.2, change in who reaches the front page +1.8. Read together with the crowd
co-activity layer (M7): the change arrived with new, politically active
people and pulled the existing crowd along; it was not only an influx.

**Correlates of the change (census + labels, 2026-09-13).**

- Vote premium: political front-page posts scored the same as others in
  2010–15 (median 5,095 vs 5,047 in 2015) and ~3× in 2025–26 (29,951 vs
  10,431; 16,598 vs 6,112). They hold the day's #1 slot 50% of days since
  2024 (6% before 2016), against 36% of slots 4–10.
- Homogenising audience: upvote ratio on political front-page posts 0.85
  (2020–21) → 0.94 (2026); other posts flat at 0.92–0.96.
- Specialist posters: among authors with ≥3 front-page posts, ≥80%-political
  accounts went 0 (2010–15) → 31 → 154 (2024–26), supplying 22% of the
  political front page; never-political multi-posters 594 → 135. Political
  front-page posters now return within 90 days more than others (61% vs
  53%); in earlier eras equal or less.
- Structure: submissions ~90k/month (2012) → 10–16k (2024–26); comments per
  post 9 → 36–46. Monthly front-page share vs log submissions r=−0.49, vs
  log comments/post r=+0.73 (2016 on).
- Comment index and front page share: r=0.84 same month, no lead/lag at
  monthly resolution.
- Event weeks: 2020-06-03 74% (receded); 2024-07-08 57%, 2024-08-05 56%,
  2025-02-05 64%, 2026-01-22 67% (troughs since 2024 stay >30%).
- Co-activity (M7): at n=80 the 2026H2 bucket read 1.2% vs 3.8% and looked
  like the crowd receding; at n=400 (below) it is 3.2% vs 2.0%. Noise, as
  the band predicted.
- No signal: posting hour (identical UTC profiles) and image host. Mods lock
  political threads 2–4× more often (5–6% vs 2–3%).

**Subject of the political front page** (`honest_sub/subject.py`,
`scripts/subject_label.py`; all 9,249 political front-page titles, 2 concurrent
requests, 0 failed batches). Primary subject as share of political front-page
posts:

| | Trump admin | immigration/ICE | elections/politicians | protests | abroad | policy/social | history/other |
|---|---|---|---|---|---|---|---|
| 2009–15 | 1% | 1% | 14% | 9% | 39% | 15% | 20% |
| 2016–23 | 9% | 1% | 18% | 15% | 30% | 15% | 13% |
| 2024 | 24% | 1% | 27% | 9% | 20% | 8% | 11% |
| 2025 | 27% | 3% | 12% | 21% | 18% | 6% | 14% |
| 2026 | 17% | 8% | 9% | 22% | 30% | 6% | 8% |

As a share of the whole front page every subject grew (abroad 3.8% → 8–12%,
protests 1.9% → 9%, Trump 1.1% → 7–12%), so it is not a single-issue
takeover on the surface. But the top-scoring "protests" titles are anti-ICE
and anti-Trump demonstrations and the top "abroad" titles are the Iran war,
Israel/Gaza and Greenland, i.e. the administration's foreign policy: read
by what the photo is against rather than its nominal subject, most of the
2025–26 political front page concerns one administration. Policy/social
issues (healthcare, prices, guns) did not grow.

**Control sub (2026-09-14).** Same census + front-page labeling on
r/mildlyinteresting from 2022-01 (`census.py --since`, 490,745 posts, 16,710
titles, 0 failed batches; `scripts/control_series.py`):

| | r/pics front page | r/mildlyinteresting front page |
|---|---|---|
| 2022–23 | 14.9% | 3.1% |
| 2024 | 34.2% | 2.5% |
| 2025 | 44.4% | 2.9% |
| 2026 (to Aug) | 41.6% | 2.1% |

The control did not move (its sided posts run 31:10 left over the period, at
a rate of ~0.5 per month). The front-page change is r/pics' own, not a
Reddit-wide drift in what image subs elevate, matching the comment index
(control comments flat at 0.4–0.5%).

**M7 at 400 authors per bucket, 2023–26** (`crowd_run.py --per-bucket 400
--since 2023H1`; the seeded shuffle extends the n=80 sample; triggering subs
now stored). Share of sampled posters also posting in the political set that
half-year, r/pics vs r/aww:

| bucket | r/pics | r/aww | excess | Fisher p |
|---|---|---|---|---|
| 2023H1 | 7.0% | 3.0% | +4.0 | 0.014 |
| 2023H2 | 4.8% | 4.8% | 0.0 | 1 |
| 2024H1 | 6.0% | 2.0% | +4.0 | 0.006 |
| 2024H2 | 9.0% | 1.5% | +7.5 | 1.6e-06 |
| 2025H1 | 11.8% | 3.0% | +8.8 | 2.3e-06 |
| 2025H2 | 5.2% | 1.5% | +3.8 | 0.005 |
| 2026H1 | 7.2% | 1.5% | +5.8 | 8e-05 |
| 2026H2 | 3.2% | 2.0% | +1.2 | 0.38 |

Yearly odds ratios: 2023 1.5 (p=0.08), 2024 4.6, 2025 4.0, 2026 3.1 (all
p<3e-4). The excess is present in every half-year from 2024H1, the same
half-year the front page broke, and largest in 2024H2–2025H1 when the front
page was at its peak; across the eight half-years the excess tracks the
front-page political share at r=+0.74. Triggering subs are r/politics, r/politicalhumor,
r/democrats and r/conservative in roughly that order; excluding the two
borderline members (publicfreakout, conspiracy) leaves the pattern intact.

**M1 for r/pics (2026-09-15): vote asymmetry between sides.**
`scripts/vote_asym_label.py` + `vote_asym_analyze.py`: 2,500 seeded random
surviving submissions per month, 2025-09..2026-08 (30,000 titles, stance
O/P/L/R; the quotation pass on the 934 sided titles ran on the fast settings
after passing the probe set 16/16). Score percentile within month among all
survivors of that month (census).

| comparison | n | median percentile | rank-biserial | p | perm p | top decile | power (rb 0.2) |
|---|---|---|---|---|---|---|---|
| political vs not | 3,288 vs 26,712 | .83 vs .48 | +0.35 | 3.5e-231 | 2e-4 | 37% vs 7% | 100% |
| advocacy left vs right | 722 vs 147 | .85 vs .65 | **+0.27** | 3.5e-7 | 2e-4 | 41% vs 28% | 97% |

Right advocacy is lifted less than left, not buried: its median sits at the
65th percentile, above non-political photos (48th). Upvote ratios are equal
(.93 vs .94, score>=10), so the gap is fewer upvotes rather than more
downvotes. Composition among surviving submissions is 4.9:1 left (775:159);
the vote premium takes the front page to ~8:1. Compared with the other
audited subs (r/politics rb 0.76, r/PublicFreakout 0.63, r/Conservative
−0.12 against the left), r/pics' audience asymmetry is real but moderate;
its front-page tilt is mostly composition, amplified by votes.

Deliverable: `scripts/pics_monitor.py` builds the contact-sheet monitor page
(`data/out/pics_monitor.html`) from `scripts/pics_monitor_data.py`.

### TypeSafe Jev trial and the hybrid labeler (2026-09-17)

TypeSafe's Jev (`jev-1.13.0`, https://docs.typesafe.ai) answers typed
questions with a probability distribution instead of text. The front-page
rubric was posed as one Choice question per title (`honest_sub/topic_jev.py`)
and run on 1,011 r/pics front-page titles: the 261-title stratified
validation set, where gemma-4-31b ran both fast (production) and with
reasoning, plus a seeded random 750 (`scripts/typesafe_trial.py`).

| | Jev | gemma-4-31b on the LAN host |
|---|---|---|
| throughput | 25 titles/s at 8 concurrent | ~2/s at 4 concurrent |
| cost, all 90,148 production labels | $1.92 (508 input tokens/title) | host time, ~13 h |

Agreement on the 261 validation titles; the reference is gemma with
reasoning, the configuration that passed the project's gates. No human
truth exists for these rows.

| labeler | political vs not | 4-way O/P/L/R |
|---|---|---|
| gemma fast (production) | 96.2% (κ 0.91) | 86.2% (κ 0.81) |
| Jev, one Choice question | 88.9% (κ 0.76) | 69.3% (κ 0.56) |
| Jev, noul "political?" + Choice side | 83.9% | 69.0% |
| jev-preview, one Choice | 88.1% | 67.8% |
| hybrid: Jev if confidence ≥ 0.8, else gemma fast | 97.7% | 87.0% |

Jev alone under-detects stance: 36 of 261 titles are L for gemma and P for
Jev, and on the random 750 it found 32 L / 16 R against production's 92 /
44. The political share by era survives (2008-15 4.3% vs 6.4%, 2016-23
16.6% vs 16.6%, 2024-26 32.1% vs 27.5%, gemma vs Jev), flair recall is
89/108 vs 92/108. Its confidence is informative: at ≥ 0.8 (78% of titles)
Jev agrees with production 96%, below that ~50%. Where Jev disagrees with
both gemma passes, several look like gemma over-reaching ("Save the
Planet", "Pollution in China is out of control" labeled political).

Decision: `scripts/frontpage_label.py --labeler hybrid` sends every title
to Jev first and only the sub-threshold rows to gemma; each row records
which model decided (`m`) and Jev's confidence. Used from this date for the
sub screening (r/MadeMeSmile from its 6,900th label, r/OldSchoolCool,
r/aww); r/pics production labels stay all-gemma. On a non-political sub
Jev decides ~95% of titles, so the LAN host sees a twentieth of the load.

#### How the trial was built and read

**No ground truth.** Nobody hand-labeled these titles, so the trial
measures agreement between labelers, not correctness. The reference is
gemma-4-31b with reasoning on, because that configuration passed the
project's original gates (§10, 2026-09-09). Where Jev disagrees with both
gemma passes, the titles are printed for a human to judge rather than
scored either way; several of them read as gemma over-reaching.

**Two samples, two jobs.**

* *Stratified validation set, 261 titles.* Stratified sampling splits the
  population into groups first and draws a fixed number from each, instead
  of drawing at random from the whole. The groups are era (2008–15,
  2016–23, 2024–26) crossed with production label (O, P, L, R), twelve
  cells, up to 25 titles each (`scripts/frontpage_validate.py`, seed
  `validate-v1`). A plain random 261 would be ~80% "not political" and hold
  perhaps ten right-leaning titles, too few to test that class. The cost of
  stratifying is that the set no longer reflects the real label mix, so it
  is right for per-class agreement and wrong for estimating shares.
* *Random set, 750 titles.* A seeded random draw of front-page titles with
  production labels only (seed `typesafe-trial-v1`). Its mix is true to the
  front page, so it carries the era-by-era political share, flair recall,
  the label-mix comparison, and the cost and latency figures.

**Two views of the label.** The *4-way* label is the full O/P/L/R: not
political, political with no US partisan side, left-leaning, right-leaning.
*Political vs not* collapses P, L and R into one class. The binary drives
the load-bearing indicator (front-page political share); the 4-way drives
the secondary panels (left–right split, vote asymmetry, subjects). A
labeler can be good at one and weak at the other, and Jev is exactly that.

**Kappa.** Cohen's kappa is agreement corrected for chance: two labelers
that both say O 80% of the time agree often by luck, so kappa subtracts the
agreement their label mixes would produce on their own and rescales, 1.0 =
perfect, 0 = chance. Rough reading: > 0.8 near-identical, 0.6–0.8
substantial, 0.4–0.6 moderate. Gemma fast vs gemma reasoning: 0.91 binary,
0.81 4-way. Jev vs the reference: 0.76 binary, 0.56 4-way.

**Prompt and model variants tried.** *noul+side* follows TypeSafe's advice
to split a question into atomic parts: a "noul" (their yes/no primitive,
returning a probability the statement is true) asked "is this political?",
a separate Choice asked "which side, if any", and the two were combined
into O/P/L/R with the noul thresholded at 0.5. It scored below the single
Choice question (83.9% vs 88.9% binary) because the noul called more titles
political than gemma does. *jev-preview* is TypeSafe's newest-build alias
next to the stable *jev-latest*; both resolved to 1.13.0 and it scored the
same within noise. Each variant cost about a cent, so ruling them out was
cheap.

**Confidence gating.** Jev's confidence (how peaked its probability
distribution is) was binned against agreement with production on all
1,011 rows: ≥ 0.8 (78% of titles) agreed 96%; every bin below agreed
~45–60%. That step function is what makes the hybrid work: keep Jev's
answer when confident, send the rest to gemma. Re-scored on the 261
validation rows the rule gives 97.7% / 87.0%, above gemma-fast alone.

### Sub screening (2026-09-17 to 09-19): 24 subs, 2023 on

Same measure as the r/pics monitor (political share of each UTC day's top
10 by final score), censused from 2023-01 with `scripts/screen_subs.sh`
(two lanes, gemma at one request each), `data/out/screen/<sub>.json`.
Labels: gemma for r/mildlyinteresting, r/funny, r/interestingasfuck,
r/Damnthatsinteresting and r/facepalm; the Jev+gemma hybrid for the rest.
"Reaction" subs are those whose format is commentary on people and events.

| sub | 2023 | 2024–Aug 2026 | peak month | L:R since 2024 |
|---|---|---|---|---|
| **pics** | 14.9% | 39.9% | 64.2% (2025-03) | 1152:139 |
| interestingasfuck | 8.1% | 9.8% | 23.5% (2024-08) | 145:10 |
| Damnthatsinteresting | 7.8% | 6.3% | 20.4% (2023-02) | 43:1 |
| dankmemes | 3.9% | 5.7% | 11.7% (2024-06) | 87:48 |
| OldSchoolCool | 6.0% | 4.0% | 10.0% (2023-02) | 25:2 |
| WTF | 1.6% | 3.7% | 8.4% (2025-03) | 61:24 |
| memes | 1.3% | 2.7% | 11.3% (2025-01) | 48:18 |
| MadeMeSmile | 1.5% | 2.7% | 9.7% (2025-03) | 69:6 |
| mildlyinteresting (control) | 2.5% | 2.6% | 5.5% (2022-03) | 14:4 |
| mildlyinfuriating | 1.7% | 2.1% | 5.5% (2024-10) | 58:12 |
| nextfuckinglevel | 1.4% | 1.6% | 4.5% (2025-03) | 20:5 |
| BeAmazed | 1.0% | 1.3% | 2.6% (2024-01) | 16:3 |
| funny | 1.2% | 1.1% | 2.9% (2024-12) | 15:5 |
| Unexpected | 1.6% | 1.0% | 3.7% (2023-04) | 3:5 |
| itookapicture | 0.1% | 0.3% | 3.3% (2025-06) | 0:0 |
| oddlysatisfying | 0.2% | 0.2% | 1.0% (2026-04) | 5:0 |
| aww | 1.3% | 0.1% | 16.6% (2023-06, API protest) | 1:0 |
| EarthPorn | 0.0% | 0.0% | 0.3% (2025-03) | 1:1 |
| *reaction:* WhitePeopleTwitter | 47.8% | 48.8% | 60.7% (2023-05) | 2356:339 |
| *reaction:* PublicFreakout | 20.3% | 46.1% | 76.3% (2025-06) | 2287:161 |
| *reaction:* clevercomebacks | 11.0% | 36.4% | 54.5% (2026-05) | 1564:302 |
| *reaction:* facepalm | 15.2% | 35.4% | 57.4% (2025-10) | 1568:274 |
| *reaction:* therewasanattempt | 7.1% | 35.3% | 55.0% (2025-09) | 940:375 |
| *reaction:* MurderedByWords | 11.3% | 30.3% | 48.4% (2025-05) | 1338:249 |
| *reaction:* TikTokCringe | 11.3% | 14.8% | 49.7% (2024-10) | 593:107 |

Reading: of 17 general-audience image and video subs, none moved with
r/pics; the next-highest since 2024 is r/interestingasfuck at 9.8% and the
median sits at about 2%. r/WTF and r/memes doubled, but to 3-4%, with
peaks in the Jan-Mar 2025 inauguration months. Of the 7 reaction subs,
five doubled or better to 30-46% (r/WhitePeopleTwitter was already there
in 2023; r/TikTokCringe rose only in the election month). r/pics thus left
the general-audience group and now sits inside the reaction group, between
r/facepalm and r/PublicFreakout. Every sub's front page leans left; the
reaction subs run 5-8:1, r/pics 8:1. Rendered as the "screening" panel of
the monitor page.

Operational note: on the night of 09-17/18 the archive answered "Internal
server error" for 22 r/memes months in one burst; the census gave up and
the follower polled forever. census.py now retries in passes and writes
`_done.json`; screen_subs.sh skips a sub whose census dies before counts.

### Jevstiller in front of Jev (2026-09-28)

The TypeSafe credit ran out on 09-19, partway through r/clevercomebacks;
the subs screened after that went all-gemma. Jevstiller
(https://github.com/tomerglick57/Jevstiller) sits between our client and
Jev: it learns a small local model from Jev's own answers, answers the
titles it is sure of and forwards the rest, so the same credit labels more
titles. Its guarantee was about Jev's *label*; the hybrid also uses Jev's
*confidence* (below 0.8 the title goes to gemma), so it was tested on that.

**Test, no credit spent** (`scripts/jevstiller_trial/`, README there). The
239,347 Jev answers the hybrid recorded (19 subs, jev-1.13.0) were replayed
through Jevstiller in the order the screening lanes ran them; the hybrid's
gate was re-run on what came back and the screening numbers recomputed on
the same titles. Jev's confidence is the peakedness of its distribution,
`(4·pmax − 1)/3`, so its top probability was rebuilt exactly.

| Jevstiller | titles per credit | L / R since 2024 | reaction subs 2024+ | worst sub |
|---|---|---|---|---|
| 0.3.4, no floor | 3.6x | −7.3% / −10.0% | −1.7 pp | −3.8 pp |
| 0.4.0, floor 0.8, bge-small | 1.7x | −0.5% / −0.9% | −0.1 pp | −0.3 pp |
| 0.4.0, floor 0.8, bge-base | 1.9x | −0.9% / −1.1% | −0.2 pp | −0.5 pp |

Without a floor the local model reports its own confidence, which runs
higher than Jev's exactly where Jev hesitates (median 0.90 vs 0.66 on the
titles concerned), so titles the gate sends to gemma kept a confident local
"not political": the error always pointed one way. 0.4.0's
`confidence_floor` counts "Jev would have been below 0.8" as a mistake in
calibration and audit, and forwards those titles; with it every sub stayed
within 0.5 pp. The guarantee is an average over traffic, so a single
sub-month can still move more (up to 4.2 pp). A larger calibration set did
not help. A test of the real proxy with our unmodified client matched, and
with `key_ttl_s = 300` local answers stop 5 minutes after the credit runs
out, after which the 402s send titles to gemma as before.

Decision: from 2026-09-28 the hybrid's Jev calls go through
`jevstiller serve` 0.4.0 (`scripts/jevstiller.sh`, `scripts/jevstiller.toml`:
floor 0.8 = the gate, bge-base on the GPU, target agreement 0.98);
`screen_subs.sh` starts it, `JEVSTILLER=0` bypasses it. Rows its local
model decided are tagged `jevstiller/jev-1.13.0/choice-v1`, so every number
can say which labeler produced it. On reaction subs it answers only 11-33%
of titles itself; a new question bootstraps on ~5k Jev answers.

### Sub screening, batches 2 and 3 (2026-09-20 to 09-28): 24 more subs

Same measure and pipeline as above. Batch 2 (09-20 to 09-24) ran after the
Jev credit was gone, so its labels are all gemma. Batch 3 (09-28) ran the
hybrid through Jevstiller: 12–92% of a sub's labels came from the local model
(rows tagged `jevstiller/...`), the rest from Jev or, below Jev's 0.8, gemma.
Candidates were the largest unscreened subs with enough posts in every month
since 2023 to fill a daily top 10; subs political by charter
(r/LeopardsAteMyFace, r/ABoringDystopia, r/fuckcars) were left out.
r/NonPoliticalTwitter, whose rules ban politics, is a negative control.

| sub | batch | 2023 | 2024–Aug 2026 | peak month | L:R since 2024 |
|---|---|---|---|---|---|
| videos | 2 | 6.7% | 34.2% | 88.1% (2026-03) | 1535:97 |
| HistoryMemes | 3 | 17.3% | 16.0% | 25.8% (2023-08) | 121:40 |
| todayilearned | 2 | 11.0% | 10.7% | 15.8% (2023-03) | 21:2 |
| space | 3 | 5.0% | 7.6% | 21.3% (2025-07) | 93:9 |
| greentext | 3 | 2.6% | 5.5% | 9.0% (2024-12) | 59:63 |
| comics | 2 | 1.5% | 3.5% | 8.4% (2025-01) | 90:33 |
| Wellthatsucks | 3 | 0.9% | 2.7% | 7.7% (2025-03) | 76:11 |
| Art | 2 | 1.5% | 2.0% | 14.6% (2023-06, API protest) | 51:5 |
| gaming | 2 | 0.8% | 1.9% | 4.5% (2025-10) | 18:6 |
| creepy | 3 | 0.8% | 1.3% | 3.3% (2025-09) | 6:3 |
| cats | 2 | 0.2% | 0.3% | 1.1% (2026-02) | 2:0 |
| food | 3 | 0.0% | 0.1% | 1.0% (2026-03) | 0:0 |
| NatureIsFuckingLit | 3 | 0.1% | 0.1% | 0.7% (2023-02) | 0:0 |
| *reaction:* nottheonion | 3 | 33.4% | 43.4% | 64.7% (2025-04) | 832:223 |
| *reaction:* insanepeoplefacebook | 3 | 34.4% | 41.6% | 53.2% (2025-03) | 2385:545 |
| *reaction:* AdviceAnimals | 2 | 9.3% | 39.5% | 70.0% (2024-10) | 2015:275 |
| *reaction:* ThatsInsane | 2 | 14.3% | 20.9% | 48.4% (2026-03) | 419:95 |
| *reaction:* BlackPeopleTwitter | 2 | 9.0% | 15.3% | 24.5% (2025-01) | 723:101 |
| *reaction:* BrandNewSentence | 3 | 4.2% | 8.1% | 12.9% (2024-07) | 197:125 |
| *reaction:* SipsTea | 3 | 1.2% | 3.9% | 17.3% (2026-06) | 102:20 |
| *reaction:* Whatcouldgowrong | 2 | 1.7% | 2.8% | 6.7% (2024-10) | 50:17 |
| *reaction:* HolUp | 2 | 1.9% | 1.9% | 3.9% (2024-03) | 33:12 |
| *reaction:* NonPoliticalTwitter | 3 | 0.9% | 1.0% | 2.8% (2024-02) | 12:7 |
| *reaction:* KidsAreFuckingStupid | 2 | 0.5% | 0.7% | 1.9% (2026-03) | 7:2 |

Reading: r/videos changes the first batch's conclusion that no
general-audience sub moved with r/pics. It ran at 6–15% in a typical month
(4–23% overall, the peak in February 2025) through August 2025, reached 34% in
2025-09 and has been 57–88% political every month since 2025-10 (72–88% in all
but December 2025), mostly above r/pics' own peak; the mechanism is a
moderator decision, below (2026-10-22). A 20-title sample from 2026-03 reads as
political news clips (Epstein files, Iran, Trump, the SAVE Act). The other
new general-audience subs stay low, apart from r/HistoryMemes at a steady
16–17% (its subject is history, often political) and r/todayilearned at a
flat ~11%. Among reaction subs, r/nottheonion and r/insanepeoplefacebook sit
with the high group at 42–43%, and r/AdviceAnimals jumped from ~10% to 60–70%
in the 2024 election months and has stayed at 30–60% since. The negative
control holds: r/NonPoliticalTwitter stays at 1%. Most front pages lean left;
r/greentext is the first to lean right, narrowly (59:63), and
r/BrandNewSentence is the closest to even so far (197:125). r/greentext is
counted as general audience: its format is storytelling, not commentary on
people and events.

### r/videos: the rule change behind the jump (found 2026-10-22)

The batch 2–3 reading reports r/videos' front page turning political but gives
no mechanism. The census has one, without any labels: r/videos records its
removal reasons as post flairs, and its moderators announce rules in stickied
posts (`link_flair_text`, `stickied`, `distinguished`).

* **Removals under the no-politics rule stopped.** Removals flaired for it
  ("R2: Political", "R2: No Politics", "R1: Political" and four combined
  variants) ran at 98–560 a month from 2023-01 to 2025-09, about 9 a day
  (2–19) from 1 to 17 September 2025. After the announcement on the 18th they
  fell to about 3 a day (0–9) for the rest of September, 16 in all of October,
  and none from November 2025 to the end of the census (2026-09-22).
  Removal of all submissions fell from 42–49% a month (February–September 2025)
  to 28–39%.
* **The announcement.** 18 September 2025, stickied, u/ianjm, "Rethinking our
  approach to R2: No Politics" (284 comments, 47% upvoted): a trial of "about
  4 to 6 weeks" that pauses R2 removals of politicians in non-political
  contexts, of social-justice topics and of policy content, and allows
  "politics of the day" (Trump tariffs, the Epstein files, Ukraine, Gaza),
  aiming "at no more than ~10–20% of the top 50 posts". No later stickied or
  moderator post in the census reinstates the rule.
* **What the rule had been.** 13 July 2024, the evening of the Butler shooting:
  "REMINDER: r/videos is a politics-free and gore-free zone" (41% upvoted).
  13 January 2025: "r/videos is and always has been a politics-free and
  politician-free zone", with an exception for Elon Musk's non-political
  ventures.
* **Front page** (the screening's title labels, gemma): 4–23% a month through
  August 2025 (median 8%), 34% in September, then 57–88% every month from
  October 2025, 1,373:95 left to right. The trial's 10–20% was exceeded from its
  first full month.
* **The audience noticed.** 3 November 2025, a user post (595 points, 90%
  upvoted, 215 comments): "The sub is now almost ENTIRELY political videos --
  which, incidentally, is exactly the scenario the prior policy aimed to
  prevent."

Reading: on r/videos the change sits at the moderation gate, not in the
audience: the voters lifted political videos to the top as soon as they stopped
being removed. On r/pics the 2024 change came with new, politically active
posters. Removal-reason flairs and moderator stickies date
such decisions without labeling anything, and are worth reading on every
screened sub. (r/me_irl below is the same kind of case, from its moderators'
announcements; the r/videos deep dive, 2026-10-30, reads the whole history.)

Correction (2026-10-26): the batch 2–3 reading said r/videos ran at 6–15% a
month through mid-2025 and 72–88% every month since 2025-10. 6–15% is the 10th
to 90th percentile of its months, the range is 4–23%, and December 2025 was
57%. Corrected in place.

### Labeler for the next subs (2026-10-23): jev-1.14, Clef-Flash, gemma alone

The ~76 subs on the audit page that were never screened need the same
front-page labels, so the labeler came first: it sets the cost, and it decides
which published numbers the new ones are comparable with. The screening used
two: gemma alone (r/pics and 17 subs) and the Jev hybrid (31 subs, the last 12
through Jevstiller). Three things had changed since:

* TypeSafe's `jev-latest` now answers with **jev-1.14.0** (announced
  2026-10-14; a probe on 10-23). The 0.8 gate, the 239,347 recorded answers
  and Jevstiller's students are all 1.13's.
* **Clef-Flash** (Cloudflare, open weights, Apache-2.0, 9B on Qwen3.5) answers
  Jev's request format on the local RTX 3090 (`scripts/clef_serve.py`).
  Trialled on 2026-10-06 on the 1,011 r/pics trial titles
  (`scripts/clef_trial.py`): alone it scores 86.2% / 69.7% against the
  reference (Jev 88.9% / 69.3%); its confidence tops out near 0.95, so at the
  0.8 gate it answers 60% of titles itself (Jev 78%), agreeing with
  production on 98.5% of them. Served one title at a time it does 2.6
  titles/s. `scripts/clef_label.py` runs the release's own scoring path on 32
  titles per forward pass at 12 titles/s: 1,010 of the 1,011 trial labels as
  served, confidences within 0.03 (at batch 1 without the fast kernels the
  first 300 came back exactly as served).
* **The LAN host labels ~7x faster** than in September: ~33,000 titles/hr at
  2 concurrent (9,572 in 1,049 s), ~44,000/hr on whole front pages, against
  ~4,500. Its labels did not change: the first five production batches of
  r/funny, r/videos and r/AdviceAnimals, replayed title for title, came back
  600 of 600 identical, and 598 of 600 on a second run (`labeler_check.py
  replay`): the server batches concurrent requests together, which now and
  then tips a near-tie.

**The check** (`scripts/labeler_check.py`; data in `data/out/labeler_check/`).
Two sets. The 1,011 r/pics trial titles carry accuracy: the reference is gemma
with reasoning on the 261-title validation set. Comparability is carried by a
seeded sample of every screened sub's front page in the screening's window
(2023-01 to 2026-08), stratified by period (2023, 2024 on) and production label
(up to 150 O and 60 each of P, L and R per period; 24,526 titles in 49 subs),
weighted back to the published numbers, which the strata reproduce exactly.
Every title got live jev-1.14.0 (25,520 calls, $0.54) and Clef-Flash; titles
without a production gemma label got gemma fast (9,572). A candidate is a
hybrid: its first model's answer at confidence >= the gate, gemma fast below.
The pass bar was set before the run (the Jevstiller trial's): no sub's
political share moving more than 1 pp in either period, L and R since 2024
within 10% wherever production has at least 100. A move beyond the bar fails
when it stays beyond it after sampling error (95%), and is "unresolved"
otherwise.

| on the r/pics trial titles | vs reference: political-vs-not / 4-way | vs production | answers itself |
|---|---|---|---|
| gemma fast (production) | 96.2% / 86.2% | -- | -- |
| jev-1.13 >= 0.8 (the screening's hybrid) | 97.7% / 87.0% | 98.4% / 97.0% | 78.4% |
| jev-1.14 >= 0.8 | 96.6% / 85.1% | 98.4% / 97.0% | 78.3% |
| jev-1.14 >= 0.9 | 97.3% / 86.6% | 99.4% / 99.0% | 70.3% |
| Clef-Flash >= 0.7 | 96.2% / 86.2% | 98.3% / 98.1% | 71.4% |
| Clef-Flash >= 0.8 | 96.2% / 86.2% | 99.1% / 99.1% | 60.3% |

jev-1.14 is close to 1.13: on the 13,942 sampled titles with a recorded 1.13
answer it gives the same political-vs-not label on 95.9% (4-way 93.7%), and
its confidence moved slightly up (median 0.91 to 0.92).

| per sub (49) | ok | unresolved | fail | mean move, general / reaction 2024+ | worst sub-period | first model answers, general / reaction |
|---|---|---|---|---|---|---|
| gemma alone | 41 | 8 | 0 | +0.01 / +0.15 pp | +3.2 pp (insanepeoplefacebook 2023) | -- |
| jev-1.14 >= 0.8 | 36 | 8 | 5 | +0.13 / -0.77 pp | +5.0 pp (todayilearned 2024+) | 92% / 75% |
| jev-1.14 >= 0.9 | 41 | 8 | 0 | +0.05 / -0.19 pp | +2.8 pp (todayilearned 2024+) | 85% / 63% |
| Clef-Flash >= 0.7 | 35 | 12 | 2 | -0.33 / -1.04 pp | -3.2 pp (AdviceAnimals 2024+) | 87% / 64% |
| Clef-Flash >= 0.8 | 38 | 10 | 1 | -0.18 / -0.51 pp | +2.9 pp (insanepeoplefacebook 2023) | 78% / 45% |

The five jev-1.14 >= 0.8 failures are the screening's own two labelers
disagreeing: four are subs that gemma labeled (r/AdviceAnimals -3.2 pp
2024+, r/todayilearned +5.0, r/ThatsInsane, and r/clevercomebacks, 87% gemma)
and one is r/TikTokCringe's R count. On r/todayilearned Jev calls history
political (the Civil War, Pearl Harbor, Jefferson's Bible) where gemma says O.
The published table mixes labelers whose numbers differ by several points on
some subs.

**Gemma's label depends on its batch-mates.** Gemma labels 40 titles per
request, and a borderline title's label moves with the other 39. 400
sampled titles that production had labeled with gemma (politics-enriched by
the stratification) were labeled again (`labeler_check.py gemma --repeat`,
then `context`, run twice): in the same batches, 99.8-100% the same
political-vs-not; against production's labels, given in other batches, 92.0%;
shuffled across subs, 89.5-90.8%; each title among 36 weighted draws from its
own sub's front page, 91.2-91.5%. The moves run mostly from P, L or R to O when
a batch is dense with politics. Labels reproduce given their batches, so the
published numbers do, but a title's label is not a property of the title
alone, and that limits how precisely any sample-based check can compare
labelers.

**Whole front pages.** Because of that, the decisive comparison was run on
the published population itself: every front-page title of a sub in the window
relabeled by gemma alone, batched the way `frontpage_label.py --labeler gemma`
batches (`labeler_check.py stream`; 53,157 titles, no failed batches).

| sub (published by) | 2023 | 2024 on | L / R since 2024 | same label: political-vs-not / 4-way |
|---|---|---|---|---|
| r/WhitePeopleTwitter (Jev 56%, gemma 44%) | 47.8% -> 49.0% | 48.8% -> 48.5% | 2,356 -> 2,499 / 339 -> 376 | 91.6% / 85.2% |
| r/insanepeoplefacebook (gemma 42%, Jev 41%, Jevstiller 17%) | 34.4% -> 32.7% | 41.6% -> 40.3% | 2,385 -> 2,400 / 545 -> 506 | 91.0% / 85.4% |
| r/MadeMeSmile (gemma 55%, Jev 45%) | 1.5% -> 1.6% | 2.7% -> 2.7% | 69 -> 67 / 6 -> 3 | 99.4% / 99.3% |
| r/AdviceAnimals (gemma), batch-mates reshuffled within each month | 9.3% -> 9.5% | 39.5% -> 39.2% | 2,015 -> 1,928 / 275 -> 276 | 94.7% / 90.7% |

On the two reaction subs gemma alone and the Jev hybrid give a different
political-vs-not label to 8-9% of titles (0.6% on r/MadeMeSmile), and gemma
disagrees with itself on 5% of r/AdviceAnimals' titles when only the
batch-mates change; summed over a sub the moves largely cancel.
Batch context alone moves a published share by 0.2-0.3 pp. The two labelers
the screening mixed differ by up to 1.7 pp (r/insanepeoplefacebook 2023)
and, on L and R counts, by up to 11%. The sample put gemma alone at +3.2 pp
on that same sub-period, the opposite sign: there the fresh labels came from
politics-dense batches, which is why the per-sub table above reads as a
screen, not a measurement, for any candidate that leans on new gemma labels.

**Proposed (adopted 2026-10-31, batch 4 below):** gemma alone for the
next subs. It is free, reproducible given its batches, and it produced r/pics and 17 of the 48
screened subs; on whole front pages it lands within 1.7 pp of the Jev
hybrid's published shares (batch context alone moves them 0.2-0.3 pp). At the
host's current rate, the 76 subs' daily top 10 from 2023 (~1M titles) is
~23 hours at 2 concurrent, or ~8 hours labeling every third day. The
alternative is speed: jev-1.14 at a 0.9 gate (no sub failed in the sample)
does the same in ~8 hours for ~$21, with an external model that changes
version under its alias. Clef-Flash stays the free fallback if the LAN host is
unavailable: it needs ~23 hours of the local GPU for the same load and
resolved fewer subs. Optionally, relabeling the 31 hybrid subs with gemma
alone (~10 hours) would put the whole screening table on one labeler; on the
three subs above that moves shares by up to 1.7 pp and changes no reading.

### r/me_irl in depth (2026-10-25 to 10-26): images instead of titles

r/me_irl was not screened: nearly every post is titled "me_irl" (or "me irl",
"me🥲irl"), so the title labeler sees nothing there. The deep dive reads the
images. Page: `docs/me_irl.html` (`scripts/deep_series.py me_irl`,
`scripts/me_irl_page.py`).

**Census.** Every post from 2012-10 to 2026-10, 3,220,352, all 168 months
within 0.1% of the archive's own counts (`census.py me_irl`).

**Images.** The archive keeps links, not media. `scripts/image_fetch.py`
(`honest_sub/images.py`) fetched the image of each UTC day's top 10 and of 100
random posts a month (64,149 posts): the post's link when it is an image
(imgur ids asked for as `i.imgur.com/<id>h.jpg`, a <=1024 px still that also
exists for gifs and imgur pages), else Reddit's preview from the full archived
post (the only image for videos, a still frame, and for galleries and
crossposts). 51,042 of the 64,149 have an image (8,104 answer 404, 1,772 imgur-removed, 1,674 with no image link or preview, 655 blanked, 511 hosts that no longer answer); a retry of the transient failures recovered 3 of 963. Author-deleted posts have their link blanked in the
archive, deleted i.redd.it images answer 404 and imgur answers removed images
with a redirect to removed.png; none of these can be recovered. Front-page
coverage by year is 80–93% from 2015 (70% in 2012, 79% in 2013), and shares are of the labeled images.

**Labeler** (`honest_sub/image_topic.py`, `scripts/frontpage_image_label.py`).
The title rubric (O / P / L / R) read off the image, plus one rule a picture
needs: a politician's face used as a reaction template for a joke about
something else is O. Model: `google/gemma-4-26b-a4b-qat` on the LAN host, the
model loaded there at the time (the user's choice; the 31b of the title labels
was not loaded), reasoning off, temperature 0, 2 concurrent. Gemma 4 takes
~260 prompt tokens an image. Image shares are compared only with image shares.

| check | result |
|---|---|
| pilot, 240 front-page images, 60 per era, vs the same model reasoning on each image alone | batch 1: 97.1% political-vs-not (κ 0.71); **batch 4: 97.9% (κ 0.83)**, 5.1 images/s; batch 8: 97.5% (κ 0.77); batch 16: 96.2% (κ 0.62) |
| against the reasoning reference, 400 images stratified by era and production label (25 a cell) | political-vs-not 89.5% (κ 0.75); 93.0% (κ 0.83) in 2024–26. Of 300 production-political, the reference called 39 not political (83–91% agreement by era); of 100 production-O, 3 political |
| the same, on the pilot's random 240 (the population, not the strata) | political share 6.2% production vs 6.7% reference; by era 5.0/5.0, 6.7/5.0, 10.0/13.3, 3.3/3.3 |
| 60 production batches replayed as batched | 240/240 identical |
| by eye, 48 images labeled political (12 random 2026 R; 36 from 2024–26, 12 per label, blind) | 46 political; 2 were templates (Biden in a classroom, Kim Jong Un) |
| by eye, 36 random 2026 front-page images labeled O (blind) | 0 political |
| by eye, side of the 24 labeled R | **0 took the right's side**; 21 took the left's (most by mocking the right), 3 no US side |

The side was wrong in one direction. The first pass names the side *pictured*:
a MAGA soyjak, a Trump quote held up as absurd, a Trump–Vance sign reposted
during the Iran war, "slide to the left". Memes show the other side in order to
mock it, which titles rarely do. `scripts/image_stance.py` therefore asks
only the side, of the images the first pass called political, with that stated
in the prompt ("judge the point the meme makes, not who appears in it"; ICE
and "woke" named as targets). Tested on the 46 audited
images that are political by eye: one image a request, reasoning off, 33/46
agree with the audit (3 false R; most misses on the P/L line, where the audit
itself is a judgement); reasoning on 29/46 (7 L read as R); four a request
23/46 (12 L read as R); the first pass 15/46. Production: one image a
request, reasoning off, all 2,381 political images (12 min). The political share is the first
pass's; L/R/P on the page are the stance pass's.

**Control on the same instrument.** r/memes' front page 2023-01 to 2026-08
(census from the screening), images fetched and labeled the same way
(12,303 of 13,570 front-page images, 90.7%). On the same 12,303 posts the images call 5.6% political and the screening's
title labels 2.2% (political-vs-not agreement 93.6%; 601 image-only, 189
title-only, 86 both): on a meme sub the title misses most of the politics, and
the image misses some that the title carries. r/memes' image share ran 1–9% a
month in 2023–25, rose to 13.9% and 12.7% in February and March 2026, and was
4.7–8.8% from April to August; r/me_irl's rose to 26–27% in the same months and
stayed at 21–24% through June.

**Results** (front page, labeled images):

| year | front page political | L : R (stance pass) | no US side | #1 slot political | comments naming US politics (r/mildlyinteresting) |
|---|---|---|---|---|---|
| 2015 | 2.9% | 44 : 12 | 41 | 2% | 0.15% (0.16%) |
| 2016 | 6.2% | 92 : 11 | 92 | 4% | 0.28% (0.46%) |
| 2017 | 4.5% | 74 : 6 | 56 | 4% | 0.12% (0.42%) |
| 2018 | 3.7% | 47 : 10 | 61 | 2% | 0.05% (0.29%) |
| 2019 | 5.7% | 94 : 11 | 77 | 9% | 0.13% (0.26%) |
| 2020 | 7.6% | 139 : 16 | 84 | 11% | 0.37% (0.38%) |
| 2021 | 4.0% | 81 : 6 | 36 | 5% | 0.17% (0.30%) |
| 2022 | 2.1% | 28 : 5 | 34 | 2% | 0.13% (0.43%) |
| 2023 | 3.5% | 41 : 7 | 35 | 5% | 0.19% (0.42%) |
| 2024 | 2.6% | 44 : 5 | 29 | 6% | 0.23% (0.54%) |
| 2025 | 4.5% | 86 : 11 | 47 | 7% | 0.42% (0.59%) |
| 2026 (to 10-22) | 19.3% | 376 : 37 | 97 | 39% | 2.46% (0.44%) |

By month: 2–7% through December 2025, 14% in January 2026, 21–28% from
February to June, 11–15% from July to October. Random submissions ran 7.9%
political in 2026 (3.0% in 2025): the front page carried ~2.5x the share
posted. Political front-page posts' median score was 2.0x others' in 2026
(1.7x in 2025, ~1x before 2024). Newcomers' front-page posts (first r/me_irl
post under a year before) were 21.5% political in 2026, regulars' 13.4%
(3.3% and 4.6% in 2024–25).

Comment index (`comment_index.py me_irl mildlyinteresting`, the 21-term
vocabulary): r/me_irl's comments named US politics *less* often than
r/mildlyinteresting's in most years (0.21% vs 0.41% of comments, 2016–2025),
then 3.0% in February–June 2026 (baseline 0.45%; r/pics 5.2%). Verification:
8 months recounted day by day, 8/8 exact. The 4,334 matching comments of
February 2026, downloaded, equal the aggregate count exactly; they sit in 208
threads, 49% of them in the top 10 and 85% in the top 50.

Crowd co-activity (M7, 400 posters per half-year against r/aww, from 2015):
no excess before 2024; +3 to +4.5 points in 2024H1–2025H1 (p 0.005–0.03);
+2.3 (p 0.07) and +0.8 in 2026. Unlike r/pics, where the 2024 change arrived
with posters active in political subs, the 2026 change on r/me_irl did not
come with a new crowd.

**Mechanism: the moderators' own announcements** (stickied or mod-distinguished
posts in the census; full text from the archive). 2014-11: the sub is for
"selfies of the soul". 2018-02 and 2021-03: upsetting news stories are not
appropriate. 2024-01-26: posting limited to approved users ("60-90% bots by
volume"). 2024-11-07: "you can't say anything nice about Trump here". 2025-04-30:
'"Politics" are not against the rules … this has always been a leftist
subreddit', the day the first political post flair appears ("automated luxury
gay space communism"; "antifa® approved", "Be Gay Do Crime", "I don't dream of
labor" follow from October). 2026-01-27: the same post re-pinned, with bans for
blaming victims of the ICE shootings; the front page went from 4% in December
to 14% in January and 27% in February. 2026-09-18: a second moderator, "This
subreddit is not the place for 'Trump bad'", 27% upvoted; the front page had
already eased to 11–15% from July. User flairs such as "☭" and "staunch
marxist" exist from at least 2016, as the 2025 announcement says; the front
page was not political then. Same kind of case as r/videos (2026-10-22 entry): a
gate decision, not an audience shift.

### r/memes in depth (2026-10-26 to 10-27): images, with the titles and r/me_irl as checks

r/memes has had a no-politics rule since at least 2015, and its titles say
something, unlike r/me_irl's. The deep dive reads the images like r/me_irl's,
with two checks: the screening's title labels on the same posts (2023 on) and
r/me_irl, labeled by the same image model. Page: `docs/memes.html`
(`scripts/deep_series.py memes`, `scripts/memes_page.py`).

**Census.** Every post from 2008-07 to 2026-10, 11,857,158 in 198 months, each
within 0.2% of the archive's own count (the current month excepted). The first
run hit "Internal server error" from the archive for ~9 minutes in a row, which
outlasted all three of `census.py`'s passes: 32 months were missing, most of
2019–22 (r/memes' largest years, 6.6M posts) and 2026-09/10. A rerun the next
morning, with the archive answering again, fetched them (312 min); the fetcher
and labeler followed it month by month. The crowd buckets that had been drawn
from the partial census (2019H1–2022H2, 2026H2; 3,600 rows) were deleted and
redrawn, and the 3,814 author lookups that failed during the outage were
retried by the same rerun (`crowd_run.py` keeps no row for a failed author).
Pilot, validation and repeat checks were rerun on the full history.

**Images.** As for r/me_irl: each UTC day's top 10 and 100 random posts a
month, 71,585 posts; 52,348 have an image (8,241 answer 404, 3,636 link to
something that is not an image, 2,750 imgur-removed, 2,494 with no or a
blanked link, the rest dead hosts). Front-page coverage is 62–92% a year from
2013 (43% in 2012), so the page starts in 2013.

**Labeler.** The r/me_irl labeler unchanged (`gemma-4-26b-a4b-qat`, four
images a request, the O/P/L/R rubric plus the template rule), so the two subs
compare directly.

| check | result |
|---|---|
| pilot, 240 front-page images, 60 per era, vs the same model reasoning on each image alone | batch 1: 98.3% political-vs-not (κ 0.86); **batch 4: 97.5% (κ 0.79)**, 5.2 images/s; batch 8: 95.8%; batch 16: 96.2% |
| the same, political share | production 5.4%, reference 7.1% |
| against the reasoning reference, 400 images stratified by era and production label | political-vs-not 85.8% (κ 0.68), 83–88% by era. Of 300 production-political, the reference called 54 not political, 30 of them among the 100 production-P; of 100 production-O, 3 political |
| 60 production batches replayed as batched | 240/240 identical |
| **by eye, blind, 264 random front-page images**: per era 40 labeled political and 48 labeled O, drawn in two seeded rounds | political calls held: **31/40 in 2013–18, 20/40 in 2019–22, 32/40 in 2023–26**; O calls political: 0/48, 1/48, 1/48 |
| by eye, blind, 48 political images, 24 per stance-pass side | stance L: 3 L, 2 R, 16 P, 3 O. Stance R: 3 R, 2 L, 9 P, 10 O |

The reasoning reference and the eye disagree about direction: on the pilot's
random sample the reference called more images political than production did
(7.1% vs 5.4%); by eye, production calls too many. The audit is the ground
truth used on the page. Calls were kept consistent across rounds
and recorded in `data/out/image_check/memes.audit.json` with the rule set:
a politician or political scene used as a template for a joke about something
else is O (the Zelensky–Trump Oval Office photo as "me telling my wife
astrology isn't real"); jokes about US hospital bills, gun policy, nuclear
energy policy, wars and billionaires are P unless they take a US party side.
Most wrong political calls (23 of 37) were P: Elon Musk's Area 51 tweet, a
Canada Day meme, a parole story, "Government: work from home". The model also
read a "Joe Mama" joke and the Amber Heard trial as right-leaning.

On r/memes the labeler's error matters more than on r/me_irl: the true share
is ~5%, so a 50% precision halves it and a 1–2% miss rate on the 95% labeled O
adds as much again. Corrected share = labeled share × precision + (1 −
labeled share) × miss rate, with the miss rate pooled over eras (2/144) and
95% Wilson intervals on both:

| era | labeled political | corrected | range |
|---|---|---|---|
| 2013–18 | 8.1% | 7.6% | 5.4–11.7% |
| 2019–22 | 5.2% | 3.9% | 2.2–8.0% |
| 2023–26 | 5.6% | 5.8% | 4.0–9.7% |

Unlike on r/me_irl, the shares are not floors. The monthly chart shows the
labeled share; the page states the correction beside it.

**Sides are not reported.** The stance pass (`image_stance.py`, 3,410
political images) does not hold on r/memes (table above), and little of the
sub's politics takes a US side: in the random audit, 14 of 31 political images
from 2013–18 did (7 L, 7 R), 1 of 21 in 2019–22, 6 of 33 in 2023–26 (all L).
The rest are wars, US hospital bills, guns, billionaires and China.

**Titles as a check** (the screening's labels, 2023 on, on the same 12,303
front-page posts): images 5.6% political, titles 2.2%, agreement on
political-vs-not 93.6%; 601 image-only, 189 title-only, 86 both. With the
audit's 80% precision for 2023–26, the images still find about twice what the
titles do.

**Results** (front page, labeled images):

| year | front page political | random submissions | #1 slot political | median score, political / other | comments naming US politics (r/mildlyinteresting) |
|---|---|---|---|---|---|
| 2013 | 7.1% | 4.1% | 12% | 1.02 | 0.47% (0.14%) |
| 2014 | 5.9% | 5.3% | 6% | 0.94 | 0.37% (0.13%) |
| 2015 | 9.3% | 9.7% | 11% | 0.82 | 1.09% (0.16%) |
| 2016 | 13.8% | 14.9% | 13% | 0.90 | 3.16% (0.46%) |
| 2017 | 8.2% | 10.1% | 8% | 0.74 | 1.49% (0.42%) |
| 2018 | 5.9% | 7.7% | 7% | 0.87 | 0.47% (0.29%) |
| 2019 | 5.0% | 5.8% | 5% | 1.01 | 0.19% (0.26%) |
| 2020 | 5.6% | 8.2% | 6% | 0.92 | 0.14% (0.38%) |
| 2021 | 4.1% | 5.2% | 3% | 1.02 | 0.17% (0.30%) |
| 2022 | 6.0% | 9.2% | 4% | 1.01 | 0.20% (0.43%) |
| 2023 | 4.5% | 5.6% | 5% | 1.05 | 0.20% (0.39%) |
| 2024 | 4.8% | 5.9% | 5% | 0.87 | 0.27% (0.54%) |
| 2025 | 5.5% | 5.6% | 6% | 0.88 | 0.24% (0.59%) |
| 2026 (to 10-24) | 8.1% | 7.9% | 8% | 0.96 | 0.22% (0.44%) |

Three months stand out: November 2016 (22%), February 2022 (16%, the invasion
of Ukraine; March 10%) and February–March 2026 (13.9%, 12.7%; r/me_irl 27%,
26%). From April 2026 r/memes was back to 5–9% while r/me_irl stayed above 20%
through June. Comments: r/memes' rate in February–March 2026 was 0.35%
(r/mildlyinteresting 0.46%); r/me_irl's 3.2%, 15x its 2016–25 rate.

Crowd co-activity (400 posters per half-year against r/aww, from 2012): no
excess through 2024H1 (−0.1 points on average, 2017–2024H1; two significant
deficits, 2019H2 and 2022H1); +2.75 to +4.5 points from 2024H2 to 2026H1, p 0.001–0.03 in
each; 2026H2 so far +1.5 (p 0.28).

**Moderation.** The no-politics rule, from removal flairs and the moderators'
posts (stickied or mod-distinguished, from the census): the first removal flair
naming politics is "political - read the sidebar" (2015-01); "political
agenda" follow in 2015, "no politics" in November 2018, and from February 2019
the flairs name the rule, "Removed/Rule11" and later "!Rule 11 - NO MEMES ABOUT
POLITICS"; from April 2024, when the rules were cut and politics moved under "!Rule 2 - NO
MEMES ABOUT PROHIBITED TOPICS", "Removed/Rule2". `deep_series.py` counts those
(CONFIG `rule_flair`, by period): 13 in 2018, 574 in 2019, 1,598 in 2020,
1,478 in 2021, 1,109 in 2022, 955 in 2023, 1,782 in 2024, 891 in 2025, 494 in
2026 to date. Highest months: January 2021 (916) and November 2020 (719). These count the
removals the archive saw with a flair, not all removals. Announcements: 2019-05-29 rules
consolidated, politics kept; 2020-09-30, 2020-11-04 and 2021-01-07 (the day
after the Capitol riot, 14,087 points) Rule 11 reminders; 2021-01-22 a single
thread for Bernie Sanders memes; 2024-04-03 fewer rules (Rule 2); 2024-07-14 a
Rule 2 reminder; 2025-09-11 "zero tolerance"; 2026-02-14 "Don't make me tap the
sign", the sign reading "Politics" struck through, 62% upvoted, 1 comment.
Removals under the rule were 39 in February 2026 and 161 in March, the most
since January 2025; the front page fell to 6.5% in April.

War is Rule 10 ("!Rule 10 - NO MEMES ABOUT DEATHS/TERROR ATTACKS/WAR/ETC."),
whose removal flairs went from 232 in January 2022 to 663 in February. Of the
70 political front-page posts of February–March 2022, 29 (41%) were removed by
moderators, against 10% of the rest; of those 29, 21 carry no removal flair, 3
cite reposts, 3 Rule 10 (one also the politics rule), 1 the politics rule, 1
"must be memes".

Front-page removal (archive, from late 2019): political posts more often than
others in 2020 (27% vs 20%, p 0.015), 2021 (28% vs 17%, p 0.002), 2022 (40% vs
17%, p < 0.001) and 2023 (15% vs 8%, p 0.007); from 2024 almost none recorded
for either, though 61% of all 2024 submissions were removed. As on r/pics, the
archive may simply not see late removals there.

Labeled share and random-submission share track each other: the front page
does not amplify political posts on r/memes (contrast r/me_irl 2026, ~2.5x).

### r/videos in depth (2026-10-30): titles, on the smaller model

r/videos' titles describe the video, so the deep dive reads the titles, like
the r/pics monitor, from 2008 instead of the screening's 2023. Page:
`docs/videos.html` (`scripts/deep_series.py videos`, `scripts/videos_page.py`).
The rule change found on 2026-10-22 (above) is the reason for the page; this
entry measures the years before it as well.

**Census.** Every post from 2008-01 to 2026-10, 6,866,987 in 226 months; the
44 months from 2023 on came from the screening, the other 182 were fetched in
one run (478 min, no month flagged CHECK against the archive's own count,
none missing). The screening's 2026-09 was partial and was
refetched. Front page and random sample as for r/pics: each UTC day's top 10
by final score, removed posts included, and 100 random posts a month, 89,534
titles.

**Labeler.** The shared LAN host had only `gemma-4-26b-a4b-qat` loaded (the
production labeler is `gemma-4-31b-qat`), and the user chose to use it rather
than load the 31b. The production rubric and settings, 40 titles a request;
`frontpage_label.py --out` keeps its labels in their own file
(`videos.labels.gemma-4-26b-a4b-qat.jsonl`), and `honest_sub/topic.py`'s
model tag follows `LMS_MODEL`. Before labeling, `labeler_check.py model` ran
the 26b on the 25,520 check items (2026-10-23 entry):

| check | 26b | 31b (production) |
|---|---|---|
| vs the reasoning reference, 261 r/pics titles | political-vs-not 88.9% (κ 0.76), 4-way 76.2% | 96.2% (κ 0.91), 86.2% |
| reference-political titles called O (of 180) | 28 | 2 |
| reference-O titles called political (of 81) | 1 | 8 |
| reference-L titles (68) | 41 L, 15 R, 9 O, 3 P | 59 L, 8 R, 1 P |
| vs production, 1,011 r/pics titles | 93.9% (κ 0.84), 4-way 89.6% | – |
| per sub, 49 subs, the 1 pp / 10% bar | 24 ok, 6 unresolved, **19 FAIL** | – |
| mean move in political share, general / reaction subs, 2023 and 2024+ | −0.36 / −0.95 pp, −1.80 / −3.50 pp | – |
| L / R since 2024, pooled | −31.4% / +106.5% | – |
| r/videos | 2023 −2.2 pp, 2024+ −5.9 pp; L −23.7%, R +96.8%: FAIL | – |

It undercounts politics and reverses sides: it reads the side of whoever a
title names ("Trump replaces paper towels with shitty hats" → R), the failure
of the image labeler's first pass. (The 26b labeled the site's results before
2026-09-09, with the settings of that time; in production's fast batches of 40
it is the weaker model.) After the check the user chose to label
r/videos with it anyway, **political-vs-not only, no sides**, with the
undercount stated. Two checks on the full front pages:

* **r/pics, whole history** (90,148 front-page titles, both models): agreement
  on political-vs-not 97.1%; yearly shares within about a point through 2023,
  3–4 points lower from 2024, when r/pics turned political (26b / 31b ratio
  0.91–0.93):

| r/pics | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 26b | 10.6 | 6.8 | 5.3 | 5.2 | 4.6 | 4.4 | 5.9 | 5.9 | 7.2 | 11.6 | 8.5 | 12.5 | 18.3 | 15.4 | 14.6 | 14.6 | 31.4 | 40.3 | 37.9 |
| 31b | 10.8 | 6.1 | 5.0 | 4.8 | 3.7 | 3.9 | 4.8 | 5.5 | 6.3 | 11.6 | 8.3 | 12.2 | 18.7 | 15.9 | 14.8 | 14.9 | 34.2 | 44.4 | 40.8 |

* **r/videos, 2023 on** (13,543 posts labeled by both): 26b 24.9% political,
  31b 27.7%, agreement 94.4% (192 political only to the 26b, 566 only to the
  31b). October 2025 to August 2026, the months the screening labeled in full:
  71% against 77%.

So the page's shares are floors, a few points low where politics is common.
The chart shows the screening's 31b labels from 2023 beside the 26b's.

**A check with no model.** `deep_series.py` CONFIG `name` counts front-page
titles containing a word, here `\btrump`: 39 of 61,421 front-page titles in
2008–2024 (none in 2018 or 2019, one in 2016), 0 in June–August 2025, 29 in
September 2025, then 22–46% of each month's front page from October 2025.

**Results** (26b, front page; the production labeler on the months it
labeled in full):

| year | front page political | production labeler | random submissions | #1 slot political | median score, political / other | titles naming Trump | removal flairs naming politics | comments naming US politics (r/mildlyinteresting) |
|---|---|---|---|---|---|---|---|---|
| 2008 | 18.3% | – | 16.4% | 23% | 1.36 | 1 | 5 | 2.40% |
| 2009 | 10.1% | – | 7.6% | 10% | 0.95 | 4 | 0 | 0.76% |
| 2010 | 7.5% | – | 5.6% | 7% | 1.03 | 2 | 5 | 0.49% |
| 2011 | 7.3% | – | 5.3% | 5% | 1.04 | 5 | 0 | 0.44% |
| 2012 | 5.9% | – | 5.8% | 5% | 0.97 | 3 | 11 | 0.35% (0.13%) |
| 2013 | 5.6% | – | 5.9% | 4% | 0.98 | 3 | 244 | 0.30% (0.14%) |
| 2014 | 5.6% | – | 6.4% | 5% | 1.03 | 3 | 981 | 0.32% (0.13%) |
| 2015 | 6.0% | – | 6.5% | 5% | 0.97 | 4 | 2,947 | 0.36% (0.16%) |
| 2016 | 3.8% | – | 8.1% | 4% | 1.01 | 1 | 29,449 | 0.69% (0.46%) |
| 2017 | 3.6% | – | 5.8% | 4% | 1.04 | 1 | 24,149 | 0.76% (0.42%) |
| 2018 | 3.8% | – | 4.8% | 8% | 1.61 | 0 | 12,634 | 0.69% (0.29%) |
| 2019 | 7.3% | – | 3.8% | 8% | 1.06 | 0 | 11,818 | 0.95% (0.26%) |
| 2020 | 9.5% | – | 6.8% | 8% | 1.14 | 1 | 19,873 | 1.63% (0.38%) |
| 2021 | 6.3% | – | 4.6% | 7% | 1.26 | 3 | 8,049 | 1.00% (0.30%) |
| 2022 | 7.0% | – | 6.7% | 11% | 1.57 | 3 | 7,727 | 1.03% (0.43%) |
| 2023 | 6.2% | 6.7% | 4.6% | 8% | 1.66 | 3 | 3,932 | 1.05% (0.39%) |
| 2024 | 7.4% | 8.5% | 4.9% | 14% | 1.62 | 2 | 3,513 | 1.67% (0.54%) |
| 2025 | 25.0% | 28.8% | 11.3% | 33% | 3.33 | 324 | 2,413 | 6.12% (0.59%) |
| 2026 (to 10-26) | 75.6% | 80.8% | 28.1% | 86% | 1.84 | 1,123 | 0 | 15.40% (0.44%) |

Before November 2015 the rule, in the moderators' words then, "targeted only a
very narrow set of content which contained actual politicians or explicit
discussions of or references to national or international political
activity"; 2010–15 ran 5.6–7.5% a year. After it was widened to all political
content (2015-11-15), 2016–18 ran 3.6–3.8% while r/pics' front page, same
labeler, ran 7.2–11.6%; November 2016 5.0% against r/pics' 18.0%, January 2017
1.6% against 16.1%. 2019–24: 6.2–9.5%. January–March 2025: 12.6–16.1%;
June–August 6.8–11.0%. After the pause (2025-09-18): September 26.0%,
October 72.9%, then 49.0–80.3% a month (31b 56.8–88.1%), above r/pics in every
month. Random submissions rose from 7–9 of 100 a month (June–August 2025) to 18–35,
so the front page amplified a rise in what was posted: 2026's front page 75.6%
against 28.1% of submissions. Median scores: political and other posts within
5% of each other in 2009–17; political 1.06–1.66x in 2018–24 (the few that
survived the rule); 3.33x in 2025, 1.84x in 2026; the day's #1 political on
86% of 2026's days. Tenure: in 2025, 31.9% of newcomers' front-page posts were
political against 20.6% of regulars'; in 2026 77.9% and 73.0%.

Comments naming US politics: 0.30–1.67% a year in 2012–24 (r/mildlyinteresting
0.13–0.54%, r/pics 0.32–7.97%), 2.4% in 2008 (6.9–7.2% in September–October
2008); 11.3–17.3% every month since October 2025 against r/pics' 4.0–6.6%. The
rule never covered comments.

**Crowd** (M7, `crowd_run.py --since 2009H1`, 400 posters per half-year
2009H1–2026H2 against r/aww's; r/aww's archive holds only 189, 349 and 358
posters in 2009H1, 2009H2 and 2010H1). 2012–23: +1.9 points on average,
p < 0.05 (Fisher) in 6 of 24 half-years. 2024H1–2025H1, while the rule held:
10.0–12.8% against 1.5–3.0%, +9.0 points, p ≤ 2e-6 in each. Since the pause
(2025H2–2026H2): 11.3–14.8% against 1.5–2.0%, +10.9 points, p ≤ 1e-7 in each.
The posters changed a year and a half before the front page did: 7.4%
political in 2024, no month from 2010 to August 2025 above 17.7% (June 2020).
2009–11 both crowds read 9.0–46.0%, the small-Reddit era the baseline absorbs;
2009H1 is the one bucket where r/videos reads lower (30.0% vs 46.0%).

**Moderation.** Removal flairs naming politics (`rule_flair` regex
`politic`): "Political" (2013), "R1: political" (2014), "Rule 1: Politics"
(2015), "R1: Political" / "R1: No Politics" to July 2023, "R2: Political" /
"R2: No Politics" from August 2023. 173 a month in January–October 2015, 2,454
a month in 2016 (29,449 in the year, the most); 98–560 a month in 2023–25;
197 in September 2025, 16 in October, none since. Announcements (every stickied
or moderator-distinguished post in the census, 115): 2011-05-01 "No politics,
please" (the first mention of the rule); 2015-11-15 r/PoliticalVideo and the
widened rule; 2016-11-08 election day, political videos to r/PoliticalVideo
with gold as prizes; 2017-11-21 a net-neutrality megathread, the moderators'
own exception, score 155,689, the month's top post; 2023-06 the API blackout
and a month of joke rules voted by users (every video must include John
Oliver; profane titles; all caps), with removals under the politics rule
still flaired (119 in June, 98 in July); 2024-04-29 AI videos
banned; 2024-07-13 "a politics-free and gore-free zone" (41% upvoted);
2025-01-13 the Elon Musk exception; 2025-09-18 the pause. The pause thread
(752 comments, fetched): the moderators did not reply; the top comments were
"Videos gonna turn into another politics sub even with restrictions" (264) and
"1 hour into this, and almost every single post now is political" (124).

Front-page removal (archive, from late 2019): political posts removed more
often than others in 2020 (53% vs 12%), 2021 (31% vs 5%), 2022 (33% vs 5%) and
2023 (19% vs 6%), p < 0.001 each; from 2024 almost none recorded for either
(2% and 1%), though 63% of all 2024 submissions were removed.

Reading: the 26b changes the level, not the shape. Fourteen years of a rule
that held, through four US elections, show on the front page, in the titles
naming Trump and in the comments; all three moved in the month the rule was
paused, and the titles naming Trump alone passed the cap's 20% in every month
since. The crowd did not wait for the pause: posters active in political subs
arrived in 2024, and the front page did not follow until the rule was
lifted.

### Sub screening, batch 4 (2026-10-31 to 11-02): 47 more subs

The first 47 of the 76 subs on the audit page that had never been screened. Same
measure as batches 1–3 (each UTC day's top 10 by final score, from 2023-01), but one
labeler, gemma alone (`gemma-4-31b-qat`), as proposed on 2026-10-23: 633,377
front-page titles, every month of every sub complete. Shares below run to August
2026, like the earlier tables and the r/pics page, which now shows these subs
and r/europe (next entry).

| sub | 2023 | 2024–Aug 2026 | peak month |
|---|---|---|---|
| technology | 20.1% | 33.4% | 62.3% (2025-04) |
| Documentaries | 29.3% | 24.9% | 38.3% (2024-10) |
| UpliftingNews | 23.8% | 20.8% | 32.9% (2024-03) |
| TwoXChromosomes | 15.2% | 18.9% | 36.8% (2025-02) |
| Futurology | 11.9% | 16.2% | 24.5% (2026-01) |
| dataisbeautiful | 11.3% | 15.8% | 27.0% (2024-11) |
| stocks | 6.7% | 15.8% | 66.0% (2025-04) |
| history | 14.4% | 15.7% | 28.3% (2024-04) |
| science | 7.5% | 9.8% | 13.6% (2026-05) |
| IAmA | 5.8% | 8.7% | 15.8% (2024-10) |
| photoshopbattles | 6.2% | 8.0% | 21.4% (2026-01) |
| television | 6.8% | 7.4% | 25.0% (2025-09) |
| books | 6.0% | 7.0% | 11.4% (2026-02) |
| Bitcoin | 12.5% | 6.9% | 21.3% (2023-05) |
| explainlikeimfive | 5.6% | 5.5% | 10.7% (2024-11) |
| sports | 6.1% | 5.4% | 16.4% (2026-02) |
| gifs | 2.3% | 5.0% | 22.4% (2025-01) |
| philosophy | 6.2% | 4.8% | 9.0% (2023-01) |
| *reaction:* WatchPeopleDieInside | 4.3% | 8.7% | 24.2% (2025-03) |
| *politics or a country:* democrats | 89.7% | 86.0% | 95.5% (2023-07) |
| *politics or a country:* Palestine | 81.2% | 85.2% | 92.3% (2024-01) |
| *politics or a country:* Libertarian | 81.8% | 79.1% | 91.2% (2023-01) |
| *politics or a country:* Israel | 53.9% | 71.5% | 88.4% (2025-08) |

**Under 4% in both periods** (share since 2024, %): Jokes 3.3, gadgets 2.8,
dadjokes 2.5, InternetIsBeautiful 2.1, ContagiousLaughter 2.0, wholesomememes
1.8, LifeProTips 0.9, WritingPrompts 0.7, PS5 0.7, nosleep 0.7, listentothis
0.7, NetflixBestOf 0.6, AnimalsBeingDerps 0.6, confession 0.5, lifehacks 0.5,
tifu 0.4, GetMotivated 0.4, EatCheapAndHealthy 0.4, NintendoSwitch 0.3,
FunnyAnimals 0.2, rarepuppers 0.1, tattoos 0.1, Fitness 0.0, FoodPorn 0.0.

r/WatchPeopleDieInside is counted as a reaction sub. r/democrats, r/Libertarian,
r/Israel, r/Palestine and r/europe are a group of their own on the r/pics page: politics is
their subject, not a finding. They get no left/right there, because the rubric's L and
R are US sides: on r/Israel and r/Palestine it hands them to the two sides of the
war. For the other subs the left/right counts are in the chart's tooltips and are
rough, most of all for the rarer side ("Sides, read by eye", next entry). Subs
under 4% in both periods are listed under the chart, not drawn.

Reading:

* **Only r/stocks both doubled and passed 10%**, and it came in waves rather than as
  a lasting turn: 2–14% a month through 2024, 66% in April 2025 (tariffs), 10% by
  November, 37% in March 2026 (the war with Iran and oil), 5–12% from May to
  August 2026. So, besides r/pics, r/videos remains the one general sub with full data that
  moved and stayed;
  r/Music and r/AskReddit (next entry) are measured only to February 2026.
* **Most rises were short.** r/gifs 22% in January 2025 (mostly Elon Musk's salute) and back to
  1–6% in 2026; r/television 25% in September 2025 (Jimmy Kimmel's suspension) and 2–5%
  from May 2026.
* **r/technology's drop came with a filter.** It rose from 11–32% a month
  through September 2024 to 36–62% from October 2024 to October 2025, then fell to
  22–38%. From 15 September 2025 nearly every submission whose title names Trump is
  removed, most by the automatic filter (`removed_by_category`): 32% in the first half of
  that month, 166 of 166 in the second and 119 of 120 in October, while removal of all
  other titles stayed level (42%, 39%, 37%). Front-page titles naming Trump went
  from 32–90 a month to 0–5. That is the whole drop: from January–August 2025 to
  November 2025–August 2026 the political share fell from 48.1% to 27.5%, while
  political titles not naming Trump stayed at 27.5% and 27.2%. No stickied or moderator post in the
  months read announces it. (The deep dive below dates it to 14 September and
  finds “Trump” is one word on a longer list.) It is the reverse of r/videos, whose moderators paused their no-politics rule three days
  later.
* The rest hold their level: subs whose subject touches politics sit at 15–25%
  (r/Documentaries, r/UpliftingNews, r/TwoXChromosomes, r/Futurology,
  r/dataisbeautiful, r/history), r/Bitcoin halved, and 24 of the 47 are under 4%.

### Sub screening, batch 5 (2026-12-24 to 12-25, partial): sorted first, then labeled

The other 29 of the 76 subs. This entry is **partial**: only r/europe has the
screening's full period, so only it is on the r/pics page.

**Two steps.** The host serving the 31b had only `gemma-4-26b-a4b-qat` loaded
in December, so the smaller model now sorts and the 31b labels only what needs it
(`scripts/screen_nights.sh`, `control_series.py --sorted`). A sub under 4%
political in *every* calendar year is quiet: it keeps the 26b's share and gets
no left/right. Every year, because an average hides a late move (r/SipsTea is
3.3% overall and 12% in 2026). Any other sub goes to the 31b.

**Can a better prompt fix the 26b?** (`scripts/prompt_trial.py`, 2026-12-24.) The
prompts were written from its errors on the October check, then compared with the
31b's labels on front pages of batch 4's 47 subs, 40 titles a request in the 31b's own
batches: 11 subs to choose the prompt, 36 held out to score it (17,280 titles).
"Judge" is the 26b again with reasoning, one title at a time, only where two
prompts together were unsure.

| 26b with | political-vs-not agreement | mean move in share | worst sub | R labels (31b: 109) |
|---|---|---|---|---|
| the production prompt | 97.3% | −0.9 pp | −21.2 (Libertarian) | 105 |
| a rewritten prompt | 97.3% | −0.2 pp | −14.4 (Libertarian) | 249 |
| rewritten prompt + judge | 97.7% | −0.5 pp | −8.3 (Libertarian) | 217 |

Better, and still not a labeler: on political subs it stays many points off and
its sides are wrong. On subs under 5% politics the rewritten prompt is within
about 1 pp, which is all the sorting asks of it.

**Posts from a mirror.** The Arctic Shift API broke on 2026-12-21, with no
return date. `scripts/census_mirror.py` reads the same archive's monthly
dumps from Hugging Face (`open-index/arctic`), which hold December 2023 to
February 2026. On 98 subs we already had, in three months (2023-12, 2024-03,
2026-02): none of our posts missing, scores and titles equal, daily top 10s
98.4–100% the same, political share 0.01 pp apart on average and 0.5 at most.
So 28 of the 29 subs have 27 months, 8,210 front-page titles each. 2023 is
December alone, 2026 is January and February, and January 2026 is the peak month
of five of the 14 subs below: the 2026 column is not a year. The missing months are to be added when the archive is
back.

**Labels.** The 31b ran on 2026-12-25 with the production prompt and settings,
4 requests at a time (`scripts/label31.sh`): 120,560 titles, no failed batch.
Before the run it repeated 600 of 600 stored production labels.

| sub | 2023-12 | 2024 | 2025 | 2026-01/02 | peak month | titles naming Trump, 2024 / 2025 / 2026 |
|---|---|---|---|---|---|---|
| politics | 99.4% | 99.2% | 98.4% | 98.6% | 100% (2024-03) | 57.8 / 55.8 / 47.3% |
| worldnews | 92.6% | 90.6% | 89.9% | 88.5% | 96.3% (2024-11) | 3.5 / 22.2 / 25.9% |
| Conservative | 75.8% | 83.4% | 85.5% | 87.6% | 91.6% (2024-10) | 22.7 / 26.5 / 18.0% |
| europe (2023-01 to 2026-10) | 62.6% (year) | 67.7% | 77.4% | 77.6% (to Oct) | 86.1% (2026-01) | 2.5 / 9.7 / 2.6% |
| news | 46.8% | 37.5% | 59.9% | 74.2% | 82.9% (2026-01) | 3.9 / 12.7 / 5.4% |
| **Music** | 2.3% | 9.9% | 21.5% | 53.4% | 61.0% (2026-01) | 3.2 / 10.2 / 20.7% |
| conspiracy | 52.3% | 51.3% | 51.9% | 50.8% | 63.7% (2025-09) | 5.7 / 8.8 / 7.8% |
| **AskReddit** | 2.3% | 3.3% | 18.5% | 34.2% | 38.4% (2026-01) | 0.5 / 6.4 / 9.7% |
| CryptoCurrency | 17.4% | 17.0% | 18.9% | 19.5% | 27.7% (2025-03) | 2.5 / 6.3 / 4.9% |
| wallstreetbets | 9.0% | 8.4% | 13.5% | 15.8% | 34.3% (2025-04) | 1.3 / 4.7 / 6.6% |
| nba | 0.6% | 0.6% | 0.7% | 5.9% | 9.0% (2026-01) | 0 / 0 / 0% |
| ChatGPT | 1.6% | 3.7% | 4.2% | 5.4% | 8.1% (2025-01) | 0.6 / 0.8 / 1.9% |
| Showerthoughts | 4.2% | 3.5% | 4.3% | 4.7% | 8.4% (2024-12) | 0 / 0.3 / 0% |
| soccer | 2.3% | 2.2% | 4.0% | 3.9% | 8.1% (2025-07) | 0.1 / 1.0 / 1.0% |

The last column counts titles containing a word (`\btrump`), with no model.

**Probably quiet** (26b, provisional until the missing months are in; 2024 / 2025
/ January–February 2026): movies 2.0 / 2.7 / 3.2%, travel 2.5 / 2.7 / 1.9, Parenting
2.0 / 2.9 / 2.0, nfl 0.9 / 1.5 / 2.5, pcmasterrace 0.6 / 1.6 / 2.0, askscience 1.2 /
1.2 / 2.2, relationship_advice 1.4 / 1.3 / 1.0, personalfinance 0.7 / 1.0 / 0.9;
AmItheAsshole, Minecraft, DIY, buildapc, gardening, anime and leagueoflegends
under 1% throughout. r/movies is close enough to 4% to change sides.

**Did the sorting hold?** On the 14 subs both models labeled, they agree on
political-vs-not for 86.8% (r/conspiracy) to 99.4% (r/nba) of titles. The 26b
is 5–15 pp low on r/conspiracy, r/Conservative, r/europe and r/worldnews and,
from 2024 on, within 1.2 pp on r/nba, r/ChatGPT, r/Showerthoughts and r/soccer. By the
31b's count 13 of the 14 pass 4% in some year; r/soccer does not (3.97% in
2025), so it was labeled without needing it. The opposite error, a political sub
sorted as quiet, has not been tested on the 15.

**Sides, read by eye.** 262 titles labeled L or R since 2024, up to 30 per sub
and label (seeded), read once by one reader who could see the label. "That side's" =
the title voices or reports that side's view or acts, or criticises the other
side.

| sub, label | count since 2024 | that side's | the other side's | neither |
|---|---|---|---|---|
| Conservative R | 3,352 | 28 of 30 | 0 | 2 |
| Conservative L | 400 | 7 of 30 | 15 | 8 |
| conspiracy R | 1,216 | 16 of 30 | 2 | 12 |
| conspiracy L | 478 | 18 of 30 | 4 | 8 |
| Music L | 754 | 26 of 30 | 0 | 4 |
| Music R | 37 | 19 of 30 | 7 | 4 |
| news L | 651 | 23 of 30 | 0 | 7 |
| news R | 75 | 18 of 30 | 6 | 6 |
| AskReddit R | 22 (all read) | 4 of 22 | 12 | 6 |

A side label holds where that side is common and fails where it is rare: a few
misread titles are most of a small count. On r/AskReddit 12 of the 22 R titles
count against Trump or Republicans ("The president of peace, just launched another
war"); on r/Conservative half the L titles read are the right's own satire and
complaints about Democrats; on r/conspiracy 6 of the 12 "neither" R titles are
about vaccines or "globalists". In r/news "that side's" R
titles are acts of the administration or of Republican states reported straight,
which the rubric calls P. So this entry reports no L:R ratios. The small R
counts in the earlier tables were not read this way; take them as rough.

Reading:

* **r/Music and r/AskReddit moved, and they are general-audience subs** like
  r/videos (r/Music has its own entry below). r/Music ran at 2–7% through July 2024, 16–22% from August to
  November 2024, 7–22% until September 2025 and 23–61% since. The political
  titles read are mostly musicians on Trump and ICE, the Kennedy Center and the
  Super Bowl halftime show. r/AskReddit stayed at 2–6% through 2024, jumped to 33% in
  February 2025, the first full month of Trump's term, and has moved between 6%
  and 38% since. The count of titles naming Trump rises with both. Whether a
  rule, the posters or the voters changed has not been looked at here; r/Music has its own
  entry, and the overview entry looks at r/AskReddit.
* **The news subs** were political already. r/news went from 31–47% a month
  before 2025 to 51–83% since; r/europe from 63% in 2023 to 77% in 2025 and has
  stayed there through October 2026.
* **r/conspiracy's share is flat and its lean is not.** R fell from 22% of the
  front page (December 2023 to December 2024) to 7% (June 2025 to February 2026)
  while L rose from 4% to 10%. With the error rates above that is a direction,
  not a measurement.
* **r/nba's rise is one month:** 9% in January 2026, 2.3% at most in any month
  before it.

### r/technology in depth (2026-12-25): a word list, read from the removals

Batch 4 found that titles naming Trump are held automatically on r/technology.
This entry asks what else is, and since when. Page: `docs/technology.html`
(`scripts/word_filter.py technology`, `scripts/technology_page.py`). No model is
used except the screening's labels for the front page's political share.

**Data.** The census of batch 4: 180,966 posts, 2023-01 to 2026-10. The archive's
`removed_by_category` reads `automod_filtered` when AutoModerator held a post and
no moderator approved it. It is recorded at the archive's second look, 36 hours
after posting for nearly every post since July 2023. "Stayed up" means the field
is empty.

**Rule, fixed for all words.** A word's titles are those containing it and no other
listed word or site. Of these, only posts that stayed up or were held are read, in
order. A two-state Viterbi path (3% stay up while on the list, 97% while off, 10
nats per change) gives the periods; ends with fewer than 3 held in ten titles are
cut back; a period needs 8 held titles. Candidate words came from scanning the
vocabulary of held titles by period. With the listed words taken out, the scan
left fragments ("belongs", "investigates", "cryptography"), which led to the letter
test below. With those out too (`--scan`), only "rogan" is left (6 of 10 titles held
in January–September 2025), and since July 2026 the filter held 2 of 13,572 posts
that the list does not explain.

**An artifact, caught before publishing.** The first run dated the list's start to
10 July 2023. Other subs show the same jump in the same days: r/todayilearned's
automatically held share goes from 0.8% (6–10 July) to 9.8% (11–15 July),
r/Futurology's from 2.3% to 8.4%. So the archive began recording holds then, and
words already held have no known start. Nothing is dated before 11 July 2023, and a
sentence saying Musk titles were removed by hand before that was taken out. The
2024 gap in the list is not such an artifact: the second look covers February and
April 2024 in full, the other subs' held shares do not move, and most Musk titles
stayed up on both sides of March, the month without a second look.

**Results**

| word | on the list | stayed up while on | stayed up while off |
|---|---|---|---|
| Musk, Elon | to 2024-01-23; from 2024-05-12 | 25 of 3,432 | 206 of 275 |
| Trump | to 2024-02-03; from 2025-09-14 | 6 of 1,107 | 1,590 of 1,797 |
| Biden | to 2024-02-07 | 1 of 90 | 180 of 205 |
| Russia | to 2024-02-05 | 1 of 109 | 660 of 776 |
| Zuckerberg | to 2024-01-22 | 0 of 42 | 337 of 426 |
| Twitter | to 2024-01-23; from 2024-05-14 | 4 of 464 | 23 of 42 |
| crypto | to 2024-01-19; from 2024-05-16 | 4 of 685 | 26 of 59 |
| Bluesky | from 2024-11-25 | 1 of 222 | 79 of 90 |
| Kirk | from 2025-09-14 | 0 of 60 | 24 of 27 |
| Israel | from 2025-11-07 | 1 of 147 | 344 of 438 |
| ICE | 2026-02-01 to 03-11 | 0 of 102 | 302 of 365 |
| Epstein | from 2026-02-01 | 0 of 49 | 41 of 55 |
| Gates | from 2026-02-22 | 0 of 44 | 76 of 97 |
| want | whole period | 5 of 1,277 | – |

Also Ukraine, GOP, Nazi and Spotify (to winter 2023–24), Hegseth (from 2025-09-30),
Bitcoin, metaverse, NFT, and the sites electrek.co and bgr.com. Never on it: White
House, Congress, Republican, Democrat, Vance, DOGE, tariffs, China, Tesla, OpenAI,
Palantir, Kimmel (0–4 held each; China 13 of 5,048, OpenAI 6 of 3,370).

* **The list accounts for nearly all of it.** Since 2025-09-15, 2,844 of the 2,876
  held posts match the list. Of the 4,022 posts matching it, 15 stayed up; of the other
  44,728, 31,306 (70%) did and 32 were held. The words were chosen from the same
  posts, so this describes the filter; it is not a test of it. The letters are closer
  to a test.
* **It matches letters inside words.** With "elon" only inside a longer word
  (belongs, felony, Barcelona, SentinelOne), 0 of 128 titles stayed up while Musk was on
  the list. "ice" (price, device, police, office): 1 of 351 from 2026-02-01 to 03-15,
  against 126 of 212 in January. "gates" (investigates): 0 of 23. "want" is the
  exception, an exact word: 80% of titles with "wants" stayed up.
* **Front page.** Titles naming Musk: 68 of 900 in February–April 2024, off the list;
  76 of 8,800 since June 2024, of which 12 stayed up. Naming Trump: 501 of 2,430 in
  January–August 2025, 9 of 3,040 in November 2025–August 2026. Political share 48.1%
  to 27.5%; political without his name 27.5% to 27.2%.
* **Writing around it.** Of posts that stayed up with "trump" in the link and not in
  the title, 2 of 210 said "president" in January–August 2025 and 152 of 324 since
  2025-09-15. "El0n Msk had more extensive ties to Epstein…" scored 63,655.
* **No explanation found.** None of the 21 stickied or moderator-marked posts mentions
  it. The rules page and the moderators' comments could not be read (Reddit refused
  the request, the archive's service is down). In April 2014 the Daily Dot reported a
  similar list on the same sub, and Reddit removed it from the default subs on 17 April.

**Checks.** A second script with its own reader and word matching, sharing no code
with the first, reproduced the counts for Trump, Musk, the list since September 2025,
"elon", "gates", "want" and the front page. "elon", "ice" and "want" were matched a
little more widely there (0 of 140, 1 of 354, 5 of 1,300).

**Limits.** It is a reconstruction. A listed word that is rare in titles is invisible,
as is any rule on something other than the title or site. A hold approved after the
36 hours counts as held. The data says what was held, not why or by whom. There are no
comment or crowd series, unlike the other deep dives, until the archive returns.

### r/Music in depth (2026-12-25): the articles, the voters and the songs

Batch 5 found r/Music's front page going from 2% political (December 2023) to 61%
(January 2026). This entry asks what it is made of. Page: `docs/music.html`
(`scripts/music_series.py`, `scripts/music_page.py`).

**Data.** The archive's service is still down, so the months are the mirror's
(open-index/arctic, 2023-12 to 2026-02), read again with three more columns, author,
link and flair (`scripts/census_mirror.py --extra`): 396,454 posts. The mirror has
no marks for removed, pinned or moderators' posts and no comment texts were read, so
the page has no moderation or comment sections. Scores for 1–5 January 2024 were
recorded too early (top posts at 2–42 points on three of those days).

**Measures.** The front page is the site's (ten highest-scoring posts of each UTC
day), with batch 5's gemma-4-31b labels. The kind of post comes from the link alone:
a thread has none, a song goes to a music or video host, an article to any other
site. "Political word" is a fixed list of words for politicians, parties, ICE, deportation, Gaza and Israel; it
needs no model, so every submission is counted the same way. On the front page, 1,056
titles matched it and the labeler called 1,027 of them political, out of 1,472; of 50
submitted articles it picked, read by eye, 46 were political. Its first version
counted "trumpet", "FIFA President" and "Library of Congress"; those are out.

| period | front page political | random submissions political (26b) | front page: articles / threads / songs | political among those articles | articles with a political word that reached the front page | other articles that did |
|---|---|---|---|---|---|---|
| 2023-12 to 2024-07 | 111 of 2,440 (4.5%) | 13 of 800 | 36% / 50% / 13% | 10% | 23 of 83 | 864 of 5,629 |
| 2024-08 to 2024-11 | 239 of 1,220 (19.6%) | 7 of 400 | 82% / 10% / 7% | 21% | 163 of 339 | 838 of 6,167 |
| 2024-12 to 2025-09 | 508 of 3,040 (16.7%) | 31 of 1,000 | 73% / 15% / 12% | 20% | 326 of 690 | 1,892 of 13,577 |
| 2025-10 to 2026-02 | 614 of 1,510 (40.7%) | 22 of 500 | 82% / 10% / 9% | 47% | 492 of 979 | 740 of 7,028 |

**Labels, read by eye.** 170 labels, seeded, read once by one reader who could see the
label. Of 60 called political: 53 political, 6 postings of protest songs, 1 borderline.
Of 110 called not political (December 2024 on): 2 political, 2 postings of a protest
song that the labeler calls political elsewhere. A second set, 120 political titles
since August 2024, was sorted by subject: 63 against Trump, ICE or the right or for
Harris, 31 about what that side did or said, 10 on tickets, tax and the law, 7 protest
songs, 9 other. The random submissions carry the 26b sorter's labels; on the front page
it agrees with the 31b on political or not for 97.0% of 8,210 titles.

**A blind spot of title labels.** On 10 September 2025, the day Charlie Kirk was shot,
nine of the ten front-page posts were songs, all posted that evening; on the 11th, all
ten were. Their titles read as comments on the killing ("Ironic", "Protect Ya Neck",
"Hey Man, Nice Shot"), but the labeler called 15 of the 19 not political, rightly for a
title read on its own. Counting all 19 would move September 2025 from 21% to 26%. Any
sub where songs, images or quotes are posted as comments has the same hole.

**Posters.** The crowd measure of the other deep dives samples 400 posters a half-year.
The mirror allows all of them: the share of a sub's posters who also posted in one of
the nine political subs in the same half-year. For r/aww the two methods agree (samples:
2.0%, 1.5%, 3.0%, 1.5% for 2024H1 to 2025H2).

| half-year | r/Music posters | r/aww | r/mildlyinteresting | r/Music front page, not political | front page, political | front page by its ten busiest accounts |
|---|---|---|---|---|---|---|
| 2023H2 (1 mo.) | 1.6% of 7,658 | 2.1% of 6,594 | 1.7% of 6,635 | 5.1% of 255 | 28.6% of 7 | 14% |
| 2024H1 | 2.9% of 40,460 | 2.2% of 36,789 | 2.9% of 37,593 | 10.5% of 1,196 | 47.5% of 61 | 12% |
| 2024H2 | 4.6% of 36,832 | 2.2% of 41,784 | 4.2% of 40,067 | 24.6% of 605 | 45.4% of 141 | 33% |
| 2025H1 | 4.0% of 40,428 | 2.6% of 30,217 | 4.0% of 36,068 | 20.4% of 624 | 40.0% of 125 | 33% |
| 2025H2 | 3.4% of 40,203 | 2.1% of 25,525 | 3.2% of 33,496 | 23.4% of 534 | 45.0% of 151 | 33% |
| 2026H1 (2 mo.) | 3.6% of 12,836 | 2.0% of 7,845 | 2.4% of 11,809 | 24.0% of 154 | 37.4% of 91 | 44% |

**Publishers' accounts.** An article counts as posted by the publisher when the account
carries the name of the site it links to (letters and digits only, "the" dropped). By
half-year from 2024H1: 26 of 689 front-page articles (4%), 230 of 1,381 front-page articles (17%), 309 of 1,278 front-page articles (24%), 359 of 1,457 front-page articles (25%), 142 of 488 front-page articles (29%). All 39 account and site pairs were read: 38 are a news
or trade publisher's name, one a small site's. Who runs the accounts can't be checked, so
the page says "named after the site".

Reading:

* **Two moves, one on top of the other.** From early 2024 to September 2024 the front
  page went from threads to links to articles; the number of threads sent in did not
  fall, their scores did. Then the articles became political. Publishers posting their
  own stories are part of the first move; the data has no reason for the rest. A change in how Reddit ranks or shows posts would look the same
  as a change in what voters like.
* **The politics is about musicians.** 119 of the 120 titles read name one, or a song, a
  venue or the music business. So this is not a sub drifting off its subject, and a
  topic filter that keeps "music" would keep nearly all of it.
* **The crowd did not change; the accounts that reach the front page did.** All posters
  are as active in political subs as r/mildlyinteresting's. The front page is a small,
  busy group, and co-activity rises with how much an account posts, so compare the last
  three columns with each other and not with the first three.
* **Not known:** whether moderators remove politics here or have a rule on it, and what
  happened after February 2026. Both wait for the archive.
* **Not reported:** left and right shares, for the reason under "Sides, read by eye".

### Overview of every screened sub (2026-12-25): who moved, when, and by which door

Page: `docs/overview.html` (`scripts/overview_series.py`, `scripts/overview_page.py`). No new
labels: the screening's monthly series, r/pics' own, and the 26b's sorting labels for the
15 subs only sorted so far.

**Comparison.** December–February 2023–24 against December–February 2025–26, because
it is the only season all 125 subs have twice (the mirror's 28 run 2023-12 to 2026-02).
"Rose" = ten points or more, a round number chosen with the changes in view, not
registered beforehand. The ten subs about politics, the news or a country are kept apart, as on
the r/pics page. r/me_irl is not among the 125 (its titles say nothing); its image series is
shown beside them.

**Result.** 115 subs: 62 under 4% in every calendar year (15 of them provisional), 14 rose, 39
in between. The 14 carry 77% of the summed change. Averages over the three winters: the 14
12.5% / 32.8% / 40.4%; the other 101 4.0% / 5.5% / 5.2%. At 5 points 21 subs
would count, at 15 points 11.

| sub | 2023–24 | 2024–25 | 2025–26 | change in points (95%) | March–August 2023 → 2026 |
|---|---|---|---|---|---|
| videos | 7.5% | 17.7% | 74.1% | +66.6 (61.9–71.1) | 6.6% → 80.1% |
| pics | 14.9% | 49.9% | 47.4% | +32.5 (26.6–37.9) | 12.7% → 37.7% |
| Music | 2.4% | 13.6% | 46.6% | +44.1 (38.9–49.2) | – |
| technology | 18.9% | 47.8% | 30.2% | +11.3 (6.2–16.2) | 21.5% → 26.6% |
| AskReddit | 2.9% | 15.3% | 24.6% | +21.7 (17.4–26.5) | – |
| stocks | 5.3% | 11.1% | 16.2% | +10.9 (7.2–14.7) | 6.9% → 15.6% |
| nottheonion | 31.6% | 46.3% | 53.9% | +22.2 (16.9–27.8) | 34.9% → 42.6% |
| PublicFreakout | 16.4% | 41.6% | 51.8% | +35.4 (29.3–41.1) | 18.6% → 46.2% |
| therewasanattempt | 11.6% | 30.6% | 47.1% | +35.5 (31.0–39.3) | 5.2% → 42.8% |
| clevercomebacks | 12.5% | 37.7% | 41.2% | +28.7 (24.5–32.9) | 11.6% → 46.4% |
| facepalm | 17.1% | 42.3% | 38.2% | +21.1 (16.4–25.4) | 14.0% → 31.4% |
| AdviceAnimals | 10.4% | 45.9% | 35.6% | +25.2 (20.4–29.9) | 10.2% → 32.7% |
| MurderedByWords | 11.6% | 35.4% | 33.8% | +22.2 (18.0–26.4) | 12.9% → 33.9% |
| ThatsInsane | 11.3% | 24.3% | 24.4% | +13.1 (8.4–17.6) | 13.1% → 25.0% |

Ranges resample whole days (1,000 draws). r/stocks, r/technology and r/ThatsInsane reach
below ten; r/TwoXChromosomes (+9.3, 6.0–12.5) and r/photoshopbattles (+9.3, 5.5–13.4)
reach above it. Outside the comparison, r/SipsTea went from 3.2% to 14.3% after the last winter
(March–August 2026; next entry) and r/me_irl, by its images, from 1.1% to 14.7%, then 20.8%. Of the ten
political subs, r/news (+26.7), r/europe (+14.7) and r/Conservative (+11.7) rose and r/Israel fell (−15.4).

**Which door.** Two measures without a model, on titles with a "political word" (the
r/Music entry's list): their share of all submissions, and their *odds*, the rate at
which they make the day's top ten over the rate of all other titles. A removed post cannot make
it, so the odds hold the moderators' work as well as the voters'. The last columns give the
share removed by moderators, political/other, in per cent; compare them within a winter only
(the archive's capture of removals has changed over time).

| sub | share of submissions | odds 2023–24 (95%) | odds 2025–26 (95%) | removed 2023–24 | removed 2025–26 |
|---|---|---|---|---|---|
| videos | 0.9% → 11.2% | 0 of 273 | 6.02 (5.35–6.78) | 86/42 | 13/24 |
| pics | 1.3% → 5.5% | 3.52 (2.60–4.78) | 4.83 (4.16–5.62) | 17/14 | 55/50 |
| Music | 0.2% → 2.5% | 3.68 (1.89–7.20) | 24.99 (22.20–28.12) | – | – |
| technology | 3.5% → 8.6% | 2.03 (1.60–2.57) | 1.00 (0.80–1.25) | 18/38 | 9/23 |
| AskReddit | 1.2% → 3.0% | 0.76 (0.38–1.52) | 4.60 (3.78–5.60) | – | – |
| stocks | 0.6% → 2.3% | 2.49 (1.54–4.01) | 3.96 (3.25–4.82) | 31/62 | 41/60 |
| nottheonion | 13.9% → 29.3% | 0.54 (0.43–0.68) | 0.57 (0.48–0.66) | 40/33 | 35/32 |
| PublicFreakout | 8.5% → 20.3% | 0.75 (0.58–0.96) | 1.80 (1.59–2.04) | 20/29 | 5/14 |
| therewasanattempt | 5.9% → 11.6% | 0.56 (0.39–0.79) | 1.55 (1.33–1.80) | 34/33 | 16/15 |
| clevercomebacks | 1.5% → 11.4% | 1.20 (0.81–1.79) | 1.17 (1.00–1.37) | 27/39 | 4/7 |
| facepalm | 4.8% → 15.3% | 0.22 (0.12–0.41) | 1.32 (1.19–1.47) | 41/15 | 39/58 |
| AdviceAnimals | 1.9% → 9.8% | 1.73 (1.45–2.05) | 1.24 (1.09–1.42) | 18/43 | 6/14 |
| MurderedByWords | 1.7% → 10.3% | 0.92 (0.62–1.37) | 0.94 (0.76–1.15) | 9/28 | 2/6 |
| ThatsInsane | 4.0% → 7.2% | 0.24 (0.13–0.45) | 0.64 (0.50–0.82) | 58/18 | 42/12 |

* **The odds rose** on r/videos (rule paused), r/facepalm (below), r/AskReddit, r/Music,
  r/PublicFreakout, r/therewasanattempt and r/ThatsInsane. On r/PublicFreakout and
  r/therewasanattempt moderators removed political titles no more often than others in all three winters, so the
  removals do not explain it.
* **The odds did not move** by more than chance on r/clevercomebacks, r/MurderedByWords,
  r/nottheonion, r/pics and r/stocks; for the first two the first winter has only 16 and 14
  such front-page titles, so a moderate change would be missed. They fell on
  r/AdviceAnimals and, with the word list, r/technology.
* **More was sent in** on all 14. Among the other subs with at least 30 such titles in the first winter the
  share grew on 35 of 54 (median 1.43×). On the subs of "6 February 2025" below (r/videos, r/clevercomebacks and r/facepalm
  among the 14) the later counts of what was sent in lack most removed posts.
* **r/facepalm: a rule that probably stopped being applied.** Moderators removed 373 of 809 titles with a
  political word against 542 of 4,439 others from 1 January to 5 February 2025; by month the first figure is
  41–59% through 2024 (32% in December 2023). On 7 February the moderators asked "We're considering
  banning political content. What do you think?" (score 0, 42% upvoted, 134 comments); the archive keeps only
  the start of the text, and no later moderators' post in the census reports a decision. The written rule never
  changed in these months (entry on the written rules below). The front page was at
  39–40% from November 2024 to January 2025 and 45–51% from March to August. From
  November 2025 (a new rule against bots) the sub is down to a few hundred posts a month.
  *Corrected 2026-12-26:* this entry, the page and the entry on the written rules dated the end of enforcement to
  6 February 2025, from the marks (46% to 9% of political titles). That fall is on at least fourteen other
  subs the same evening. The case that remains is weaker and points to about 11 February; see "6 February 2025" below.
* **r/AskReddit: the odds, from the inauguration.** Of questions with a political word,
  0.14% reached the front page through December 2024 against 0.19% of others; from February 2025 0.87%
  against 0.20%. By week: at most 0.38% before 20 January 2025, 0.47% in that week, 0.74–1.02% in the five after.
  The mirror has no removal marks, so voters, moderators and Reddit's ranking cannot be told
  apart. This answers part of what batch 5 left open.

**Checks.** A second script with its own reader, top ten and label reading recounted all
569 sub-windows: 0 differences. (Its first run broke ties differently and differed on 251; the
rule, comments then id, is in `honest_sub/frontpage.py`.) Leaving out 1–5 January 2024, when the archive recorded scores
too early, gives the same 14 subs; no change moves by more than 1.2 points. Of 8,045 front-page
titles with a political word, the labeler calls 94% political.

**Limits.** Subs were picked over several rounds for size and enough daily posts, not drawn
from a ranking, and subs political by charter were mostly left out: the counts describe this
set, not Reddit. Titles miss politics in images and songs (r/memes 3.1% by title, 8.8% by
image in the last winter). The word list sees only names, so it says least on subs of
screenshots. For the 10 risers without a page of their own, only these counts and the moderators'
posts were read.

### r/SipsTea: the no-politics rule was rewritten (2026-12-25)

Told on the overview page (`docs/overview.html#sipstea`), not on a page of its own; counts from
`rule_change` in `scripts/overview_series.py`. No new labels.

**The rule, from the Internet Archive's copies of the sub's page** (the only layout that shows
rules; 36 readable copies from 13 July 2025 to 24 December 2026):

| copies | wording |
|---|---|
| 2025-07-13 to 2026-02-15 | "No Politics. Political posts and comments are not allowed on this subreddit." |
| 2026-03-01 | "Non-Funny Political Posts. All political posts must have a funny or lighthearted aspect to them, no combat footage or posts that push a political statement or agenda please." |
| 2026-03-18 to 03-29 | "Non-Satirical / Non-Meme Political Posts", the same text with "serious political statement" |
| 2026-06-09 to 12-24 | "Political Posts Limit. Political posts may be limited by mods, no combat footage or posts that push a serious political statement or agenda please." |

The rule was replaced between 15 February and 1 March 2026; a user's post of 26 February already
says it was taken out. The third wording came between 29 March and 9 June (the copies in between
show only a verification screen). No moderators' post in the census announces either change.

**The front page.** Political posts a week (of 70): 0–5 from 1 September 2025 to 1 March 2026,
4–17 (mean 10) from 2 March to 27 September. By half-year:

| | September–February | March–August |
|---|---|---|
| front page political | 36 of 1,810 (2.0%) | 263 of 1,840 (14.3%) |
| titles with a political word, of all sent in | 234 of 34,908 (0.67%) | 1,485 of 46,020 (3.23%) |
| of those, 1,000 points or more | 12 (5.1%) | 184 (12.4%) |
| of the other titles | 13.6% | 12.3% |
| ratio of the two (95%) | 0.38 (0.22–0.66) | 1.01 (0.88–1.16) |

The 1,000-point line is used instead of the front page because only 3 such titles made the front
page in the first half-year.

**Other explanations.**

* *News.* Of 66 other subs outside politics that were under 10% before and have both half-years, the
  largest rise is 3.2 points (r/Bitcoin), the median -0.1.
* *Newcomers.* 70 accounts made the front page in both half-years; 14 of their 504 posts there were
  political before, 43 of 407 after. After the change the share is the same for accounts first seen
  since March (158 of 1,086) and for older ones (105 of 754).
* *Moderators posting it themselves.* Accounts that ever made a post marked as a moderator's have 16
  of the 263 political front-page posts. Moderators who never made one cannot be seen.
* *Removals.* Under the old rule 3 of the 234 titles carry a moderator's removal mark (1.3%), against
  849 of 34,674 others (2.4%). So the marks do not show how the rule was kept: by people not posting, by a
  filter, or by removals the archive missed.

**The approval queue.** On 19 June 2026 the moderators put every new post in a queue. In the archive's copy 60% of titles
with a political word (317 of 525) and 56% of others (8,494 of 15,111) from July to September are still held,
and the front page stays at 13–15%: the queue does not single out politics.

**Checks.** A second script with its own reader, top ten and label reading gives the same
figures in the first four rows of the table. The word list is the overview's.

**Limits.** The timing and the lack of a rise elsewhere point to the rule; the data cannot show
who changed it or why. The sub also grew in the same months (4,925 posts in February, 10,195 in April 2026).

### The written rules of five risers (2026-12-25)

Told on the overview page. The rules were read from the Internet Archive's copies of each sub's
page, compared as words with digits, punctuation and links left out; the counts for
r/therewasanattempt are `formats` in `scripts/overview_series.py`. The question was whether a
dated rule change lines up with the rise, as it does on r/SipsTea and r/videos.

| sub | readable copies | rule on political posts | what changed |
|---|---|---|---|
| r/facepalm | 17, 2023-07-15 to 2026-03-09 | "No posts about politicians being politicians", "No posts attacking a political party or side" | both lines in all ten copies to 2025-08-21, absent from 2025-10-15 on |
| r/AskReddit | 8 of the page, 2023-07-15 to 2026-03-11; 8 of the detailed rules in the wiki, 2023-06-30 to 2025-09-12 | none; rule 5 bars loaded questions and promoting an agenda | page: same words in 7 copies from 2024-01-15 on. Wiki: same 3,548 words from 2024-08-22 to 2025-07-15 |
| r/PublicFreakout | 8, 2023-07-15 to 2026-03-09 | none | same words in 5 copies from 2024-07-15 to 2025-08-02; longer rules by March 2026 |
| r/therewasanattempt | 13, 2023-06-25 to 2026-03-06 | none | "Social media screenshots are not permitted" to 2023-09-30, gone by 2023-12-15; same words from 2024-07-15 to 2025-07-31 |
| r/ThatsInsane | 20, 2023-07-14 to 2026-03-09 | none | small edits by 2024-09-28 and by 2025-07-31 (hate speech, violence) |

* **r/facepalm: the rule stood while politics rose.** Moderators removed about half of the titles with a political
  word through 2024, and both lines were still in the rules in August 2025. (From about 11 February 2025 they
  probably no longer applied it; see "6 February 2025" below.) The October 2025 set bars
  "breaking news, opinions, memes" and does not mention politics; between 13 and 25 November it came to ban every screenshot, and the sub
  shrank to a few hundred posts a month.
* **r/AskReddit: no rule changed.** That rules out one version of "the moderators did it", not enforcement:
  rule 5 could have been applied before January 2025 and not after, and the mirror has no removal marks
  (tested on 2026-12-26 in "r/AskReddit in depth" below: it was applied after as before).
  The wiki lets moderators pool a news event into one thread; the mirror has two such political threads in
  27 months (5 November 2024, 4 March 2025), so an end to pooling does not explain the jump either.
* **r/therewasanattempt: the format opened first.** On 23 June 2023 the moderators announced the end of the ban on
  screenshots. Of the front page, pictures were 56 of 1,510 posts in January–May 2023 and 538 of 900 in December
  2025–February 2026; they hold 283 of the 424 political posts of that winter. Videos turned political as well, 80 of 1,318 against
  141 of 362, so the format is part of the cause at most. The moderators wrote on 12 November 2023 that political
  posts had always been allowed; on 5 November 2024 a post marked as a moderator's asked for votes for Harris.
* **r/PublicFreakout** put names on it later: post tags with "MAGA Freakout" first appear on 20 August 2025, as a set tag on
  9 October, and a new "Political Freakout" on 7 November 2025, after the rise (65% in February 2025). An older tag of that name,
  "Political (R) Freakout" included, was on 40 posts in 2023.

**Checks.** Each quoted line was searched for again in the raw copies with a plain search, without the
extractor: same dates. A separate recount of the pictures and videos found 47 videos filed under "other" (their domain field is
not v.redd.it); the type is now read from the link, and the two counts agree, as they do for r/facepalm's removals. **Limits.** A copy shows the rules on its day, so a change is dated only to the gap between two copies, and a
rule changed and changed back in between would be missed. Copies without a rules block (verification screens, error pages) were left out.

### The written rules of the other five risers (2026-12-26)

Same method. With these, ten of the fourteen subs that rose have had their written rules read; r/pics,
r/videos, r/Music and r/technology have a page of their own.

| sub | readable copies | rule on political posts | what changed |
|---|---|---|---|
| r/MurderedByWords | 22, 2023-08-09 to 2026-12-18 | "No politics. Posts about politics or relating to a United States politician are not allowed." | in all four copies to 2024-07-17, absent from all 18 copies from 2024-08-22 on |
| r/clevercomebacks | 9, 2023-07-14 to 2026-03-10 | none (a rule against circle-jerking, same words throughout) | nothing about politics |
| r/nottheonion | 8, 2024-01-14 to 2026-03-06 | none | nothing: one wording |
| r/AdviceAnimals | 13, 2023-07-15 to 2025-12-22 | none | nothing about politics; the same eleven rules |
| r/stocks | 6, 2023-07-11 to 2026-03-07 | "Stay on topic": stocks and investment, with "geopolitical or corporate events indicating risks"; "outside this is offtopic and can be removed" | politics isn't named, but the rule limits it to what bears on stocks |

* **r/MurderedByWords: a rule dropped after the rise began, beside a sub that never had one.** From 1 January to 17 July 2024, with
  the rule, 197 of 1,979 front-page posts were political (10%); from 22 August to 31 December, without it, 417 of
  1,320 (32%). r/clevercomebacks, the same kind of sub with no such rule, went from 310 of 1,990 (16%) to 394 of 1,320 (30%)
  over the same dates, and both start to climb in the week of 22 July. While the rule stood, moderators removed 6 of
  83 titles with a political word (7%) and 810 of 3,885 others (21%); those are marks made as posts come in, which miss later removals.
  Titles with a political word went from 2.1% to 6.8% of all posts there and from 2.7% to 5.8% on r/clevercomebacks, so the rule may
  have kept some people from posting politics. Much of the rise would probably have come without its end; how much, one pair of subs can't say. The weekly pair is
  `twins` in `scripts/overview_series.py`.

**Checks.** The quoted rule was looked for in every copy with a plain text search: same dates.

### Voters: the upvote ratio of political posts (2026-12-26)

`scripts/vote_series.py`, output `data/out/votes.json`, told in the overview's part on odds.

**Measure.** Reddit gives each post's share of upvotes among all votes. For the subs with the full census (it has the field; the mirror
does not) we compare the median of titles with a political word against the median of all others, in January 2023–June 2024
and July 2025–September 2026. Posts need at least 10 comments, and a sub at least 40 political posts in both periods: 39 of 92 subs qualify.
Titles naming Israel or Gaza are left out. Ranges are the middle 95% of 1,000 redraws of the posts.

**Correction during the work.** The first run counted ratios of exactly 1. They are posts the archive copied before anybody
voted: 90% of the posts of March 2024 in the typical sub, 15% in January 2024, close to none in other months. They are now
left out; none of the subs named here moved by more than 3 points, and no conclusion changed.

**Result.** The gap closed by 14 points on r/pics (range 11 to 18), 14 on r/PublicFreakout (12 to 15), 12 on
r/therewasanattempt (9 to 16) and 22 on r/videos (17 to 34; only 42 political posts before). On r/pics the monthly
median of political posts was 0.54–0.78 from July 2024 to January 2025 and 0.88–0.95 from February 2025 on. It is not a rule: on r/facepalm, r/clevercomebacks, r/nottheonion and
r/technology the gap was under 3 points to begin with, r/mildlyinfuriating's closed by 20 without its front page turning, and
on r/memes it opened by 14. Leaving out removed posts gives the same picture.

**Checks.** Five subs were recounted from the census files with separate code: identical counts and medians. **Limits.** The ratio is rounded and
slightly blurred by Reddit. It cannot tell a voter who changed their mind from one who left, or either from a change in what was posted.

### Late removals: what the archive's marks miss (2026-12-26)

`scripts/late_removals.py`, output `data/out/late_removals.json`; pages read it through `honest_sub/late.py`.

**The gap.** `removed_by_category` is what the archive saw when it last looked at a post. From 2024 on that catches removals at or
soon after posting and hardly any that come later. Of the posts the bot below saw vanish on the subs we hold, 13% carry a mark in December 2023 (302 of
2,310), 5–6% in January–March 2024, and 2% or less in every month since. So "almost no front-page post was removed from 2024 on",
which the r/pics, r/memes, r/videos and r/me_irl pages reported with a warning, was the archive. Their text now says so. Marks remain good for what
happens on arrival: the automatic filter on r/technology, or r/facepalm's removals by title word up to 5 February 2025.

**The source.** A bot (`FrontpageWatch2020`, then `front-page-watch`) watches the first thousand posts of r/all and lists every one that
vanishes, with rank, score and comments, in r/undelete (rank 1–100) and r/longtail. Both subs were taken from the mirror, December 2023 to February 2026: 150,332 posts.

**Is a listed post really gone?** Two tests. Its score stands still: the score at listing is 0.92–0.94 of the final one in the median month of its first run and
0.97–0.99 in its second. And it is gone from the page: of the listed questions seen on a saved copy of r/AskReddit's page, 109 were seen
before the listing and 4 more than ten minutes after it. The list does not say who removed a post. Of the 302 with a mark in December 2023, moderators
had removed 251, the poster 27, Reddit 14 and AutoModerator 10.

**What it can't do.**

* It misses posts below r/all's first thousand and some above it (the r/AskReddit sample below), so every rate is a minimum.
* It was silent from 30 June to 21 November 2024; those days are left out of every rate.
* After the pause it listed about half as many posts: 4–5% of all front-page posts on 125 subs until May 2024, 2–3% from November 2024. A rate before is not
  comparable with a rate after. Only political against other posts, inside one run, is.

**Are political posts taken down more?** Political posts score higher on many subs, and the bot only sees what gets into r/all's first thousand, so a plain
comparison would mislead (r/space: 9.4 plain, 3.1 matched). `odds` therefore takes front-page posts of 2,000 points or more from the bot's second run (22 November 2024 to
February 2026) and compares inside each month and score class (2,000, 4,000, 8,000, 16,000, 32,000), Mantel–Haenszel with a 95% range. Of 125 subs, 41 that aren't
about politics or a country have 100 such political posts. On 18 the range is above 1, on none below. On r/europe (0.6) and r/worldnews (0.5) it is below. The fourteen that rose:

| sub | political, taken down | others, taken down | odds (95% range) |
|---|---|---|---|
| r/AskReddit | 124 of 770 | 56 of 2,924 | 11.7 (8.0–17.1) |
| r/Music | 41 of 738 | 17 of 873 | 5.1 (2.5–10.7) |
| r/videos | 17 of 884 | 12 of 423 | 4.5 (1.8–11.2) |
| r/pics | 201 of 2,035 | 128 of 2,454 | 2.2 (1.7–2.8) |
| r/PublicFreakout | 76 of 2,490 | 32 of 1,622 | 1.9 (1.2–3.0) |
| r/ThatsInsane | 13 of 447 | 13 of 903 | 1.9 (0.9–4.3) |
| r/nottheonion | 340 of 1,947 | 163 of 1,494 | 1.8 (1.4–2.2) |
| r/stocks | 5 of 223 | 2 of 138 | 1.6 (0.3–8.2) |
| r/technology | 26 of 1,762 | 23 of 2,319 | 1.3 (0.7–2.4) |
| r/therewasanattempt | 24 of 1,853 | 27 of 2,352 | 1.1 (0.6–1.9) |
| r/clevercomebacks | 13 of 1,966 | 15 of 2,523 | 1.1 (0.5–2.2) |
| r/MurderedByWords | 143 of 1,755 | 231 of 2,835 | 1.0 (0.8–1.2) |
| r/AdviceAnimals | 71 of 1,710 | 75 of 1,535 | 0.9 (0.6–1.2) |
| r/facepalm | 106 of 1,839 | 112 of 1,961 | 0.9 (0.7–1.1) |

With 41 comparisons, one or two would pass by chance. On r/AskReddit the first run gives the same direction (14 of 64 political, 151 of 2,056 others).
On r/videos the pause of the no-politics rule on 18 September 2025 falls inside the second run: 45 of 389 political front-page posts were taken down before it, 8 of 1,206 after.

**Does it change the overview?** The front page counts posts voted up, removed or not. Leaving out every post the bot saw go, the same subs
rose by ten points or more, and no other. The largest difference is r/AskReddit's: 18.4 points instead of 21.7.

**Checks.** Nine subs were recounted with separate code (own reader, own top ten): three identical, the other six apart by 1 to 8 posts of 4,000, all tied scores at tenth place.

### r/AskReddit in depth (2026-12-26): the votes, not the rules or the moderators

Page: `docs/askreddit.html` (`scripts/askreddit_series.py`, `scripts/askreddit_page.py`). Data: the mirror, December 2023 to February 2026,
4.1 million questions with final score and comment count, no removal marks, no upvote ratio.

**Measures.** The front page and its labels are the screening's (gemma-4-31b). Everything else compares titles with a political word (the overview's list) with all others, no model:
how many were sent, drew 10 comments, reached 10 points, ended at zero, made the front page. Periods: before 20 January 2025; to June 2025; July 2025 to
February 2026. Zeros are counted from April 2024, when the archive began to record them.

| | before | to June 2025 | since July 2025 |
|---|---|---|---|
| political word: sent in | 34,046 | 25,448 | 31,442 |
| made the front page | 49 | 185 | 301 |
| drew 10 comments | 32% | 31% | 30% |
| of those, reached 10 points | 2.4% | 7.5% | 13.7% |
| others: drew 10 comments | 23% | 24% | 25% |
| of those, reached 10 points | 11% | 10% | 10% |

The front page went from 135 political of 4,160 to 870 of 4,050. No week of 70 before had more than 9; the five from 20 January 2025 had 14, 26, 20, 15 and 32.

**Is it r/AskReddit?** Odds of a political title to make the front page, twenty weeks before the inauguration against twenty-three after, on the 48 subs with
100 such titles in both and 30 on the front page: r/AskReddit 0.64 to 3.82, the largest change; r/stocks next; the median sub ×1.15; 16 of 48 fell.

**Did the rules change?** Not the ones beside the page: the sidebar of `old.reddit.com/r/AskReddit/` is the same, word for word, in all 783 copies from 2 January 2024 to
22 March 2026 (`scripts/sidebar_rules.py`). The change of 2 January is in the list of other subs; that of 23 March 2026 adds that content must be in English. The longer rules in the wiki were read in 8 copies (above).

**Was it the moderators?** Four tests, one answer.

* *On arrival.* A question removed as it is posted can't gather comments. The share that drew ten did not rise.
* *Later, by the bot.* It saw 14 of 64 political front-page questions go in its first run (22%, others 7%) and since February 2025 150 of 842 (18%, others 2%).
* *Later, on the page.* The Internet Archive saved the sub's page 977 times. Reddit orders it by log10(score) − age / 12.5 hours, so for each copy we can say which
  questions must have been on it: 4 to 20 hours old, and ahead of the third-last place even at the score a slow climber (the lowest tenth) has by that age.
  Missing were 31 of 81 political and 654 of 2,231 other cases before; 261 of 584 (45%) and 244 of 1,733 (14%) after. Titles about sex are left out, since the copies hide posts marked NSFW.
* *One by one.* 40 questions, drawn at random from those whose own page the Internet Archive copied a day or more after they were asked, had their own copy opened (`scripts/askreddit_missing.py`, `data/out/deep/AskReddit_missing.jsonl`):

| questions since the inauguration | looked up | removed by moderators | deleted by the asker | marked NSFW, not removed | nothing found |
|---|---|---|---|---|---|
| political, missing from the page, not on the bot's lists | 11 | 10 | 0 | 1 | 0 |
| political, missing, on the bot's lists | 8 | 7 | 1 | 0 | 0 |
| political, on the page | 10 | 0 | 0 | 0 | 10 |
| other, missing, not on the bot's lists | 11 | 0 | 1 | 7 | 3 |

  So a political question missing from the page was nearly always taken down, and one on another subject mostly wasn't: the copies hide questions marked NSFW. The 14% for the others is therefore too high as a
  measure of removals, and the gap to the political ones is, if anything, larger. The sample is small and holds only questions whose own page was saved.

**The labeler for saved pages** is gemma-4-26b-a4b. On the front page its monthly share is within 3 points of the 31b's in all 27 months; it misses 2.8% of what the 31b calls political and
calls 1.3% of the rest political.

**After February 2026** only the saved pages remain: 7.6% political in March–August 2026, 10.3% in the same months of 2025, 3.1% of 2024. Of the ten highest-scoring questions a day it
was 19% in March–August 2025, so the two series are not on one scale.

**What it asks.** 60 political front-page questions from before and 120 from after, drawn at random, were read by eye for subject and side (`data/out/deep/AskReddit_read.json`). The labeler's own sides are not used.

**Checks.** Counts, zeros, weeks, topics, askers, the odds of eight subs, the late removals and the saved pages were each recounted with separate code: identical, or apart by tied scores.
**Limits.** Nothing here separates voters from what Reddit chose to show them. "Before" is fourteen months.

### r/PublicFreakout in depth (2026-12-26): what the videos show, who posts them, how they were voted

Page: `docs/publicfreakout.html` (`scripts/freakout_series.py`, `scripts/freakout_page.py`). Data: all 118,665 posts of January 2023 to 18 September 2026 in
the Arctic Shift census, 13,531 of them on a front page, labeled in the screening (9,228 by Jev, 4,303 by gemma-4-31b).

| half-year | posts sent in | with a political word | front page | political | share |
|---|---|---|---|---|---|
| 2023 H1 | 26,853 | 1,232 | 1,771 | 348 | 20% |
| 2023 H2 | 20,292 | 2,824 | 1,840 | 384 | 21% |
| 2024 H1 | 15,384 | 1,389 | 1,820 | 441 | 24% |
| 2024 H2 | 13,520 | 1,509 | 1,840 | 628 | 34% |
| 2025 H1 | 12,238 | 2,499 | 1,810 | 1,122 | 62% |
| 2025 H2 | 12,749 | 2,776 | 1,840 | 1,081 | 59% |
| 2026 H1 | 12,529 | 2,161 | 1,810 | 918 | 51% |
| 2026 H2, to 18 September | 5,100 | 509 | 800 | 377 | 47% |

**What the posts show.** 120 front-page titles of 2023 and 120 of February 2025 to January 2026, drawn at random, were read by eye (`data/out/deep/PublicFreakout_read.json`):
people's own freakouts 93 and 40, a politician, official or pundit talking 8 and 31, immigration agents 0 and 22, protests and political rows 8 and 17, police 6 and 3, war and unrest abroad
3 and 4, political but unclear how 2 and 3. Titles only; the videos weren't watched. No title the labeler called political was read as a plain freakout; three it called not political were read as
police, war or protest.

**Subjects** are words in the political titles, no model, first match on a fixed list (`TOPICS`). **Accounts** are counted per quarter, deleted ones left out: the five busiest had 10% to 23% of the political front-page
posts in every quarter through 2024 and 39% in the first of 2025. Of the 3,444 since 20 January 2025 the three busiest sent 636.
Without all front-page posts of the ten accounts with the most political ones in each period, the share still goes from 18.9% (2023) to 53.6% (February 2025 to January 2026), against 20.3% and 63.1% with them. None of the twelve busiest ever posted with a moderator's mark. The page gives counts and no names.
**Posting elsewhere:** the share of authors who also posted in one of eight political subs (politics, Conservative, democrats, Libertarian, PoliticalHumor, worldpolitics, Political_Revolution, conspiracy) in the same half-year, from the mirror. Only the four
half-years of 2024 and 2025 are complete there, so only those are used. Someone who posts more often is more likely to be found, which raises the figure for busy accounts.

**Removals** point two ways. On arrival fewer political-word posts are marked removed than others (2025 7% against 14%; 2023 22% against 26%, when the marks also hold some later removals). After a post has risen the bot of the section above saw 76 of 2,490 political posts go and 32 of 1,622
others, matched odds 1.9 (1.2 to 3.0).

**Checks.** Posts sent, front pages, political counts, accounts and their shares, removal marks, upvote shares and posting elsewhere were recounted with separate code: identical but for tied scores. Nearly all of those are on 1 to 5 January 2024,
where the archive has a score of 1 for most posts, so the comments decide who makes the front page (January 2024: 278 labeled front-page posts against 310, 54 political against 58).
**Limits.** The 2025 rise has several causes at once (news, votes, posters) and nothing here weighs them against each other.

### An independent check before publishing (2026-12-26)

A second model run, with the pages, this methodology and the raw data at hand, recounted most figures of r/AskReddit, r/PublicFreakout and of the new parts of the overview, r/Music and r/technology with its own code,
using the same labels and word list. Figures from saved pages and those for r/pics it only compared with the derived files. The counts it made agreed, apart from the points below. What it caught, all corrected:

* the overview's draft gave 18 subs under 4% political in every year instead of 62 (a variable used twice);
* r/Music's rule had been reworded four times in 2025, not three, and the last one tightened it;
* r/stocks' votes had dipped before the inauguration (82% upvotes until June 2024, 46% from October to 19 January, 88% after), so that was a recovery;
* r/AskReddit's 76% and 63% ending at zero are of questions that drew ten comments, not of all sent; and past 100 points the odds did move, 28% to 41% to 31%;
* sentences that gave a cause where the data shows only a sequence, on r/MurderedByWords and on removals.

A second pass over the corrected sentences found six more, among them that r/Music's rule was loosened after a first jump and not, as the draft said, after the rise.

It did not check the labels (front page or saved pages), the matched odds, the sorting of the two samples read by eye, or 43 of the 48 subs in r/AskReddit's odds table.

### Rules day by day, and the months since February 2026 (2026-12-26): r/Music, r/technology, r/AskReddit, r/pics and 25 quiet or topical subs

The Internet Archive copied `old.reddit.com/r/<sub>/` about once a day up to 31 August 2026. A copy has the text beside the page, which on these four subs holds the rules, and the page's 25 posts.

**Rules** (`scripts/sidebar_rules.py`, `data/out/sidebar_rules.json`): each version of that text with its first and last copy.

| sub | copies | what they show |
|---|---|---|
| r/AskReddit | 977, daily | the same words in all 783 copies from 2 January 2024 to 22 March 2026 |
| r/Music | 452: daily since December 2025, every third day in March–August 2024 and 2025, weekly in between, daily around three changes | rule 12 on off-topic posts, reworded between 29 and 30 January, 17 and 18 May, 6 and 9 June, and 16 and 17 October 2025. The first three loosen it (June drops the ban on unrelated statements: "of genuine interest to the community"); October is firmer again ("music connection required", "off-topic ≠ permitted") |
| r/pics | 44, monthly from January 2023 | nothing on politics in any of them, and the same words in all 33 from 1 August 2023 to 1 April 2026; on 1 July 2023 the protest rules ("All posts must feature John Oliver") |
| r/technology | 43, monthly from January 2023 | politics "must be sufficiently within the context of technology" throughout; the link to the AutoModerator settings and the promise of a removal reason there on 11 May 2025, gone by 2 June |

The new layout keeps its own text of the rules. For r/Music six copies of it, January 2025 to April 2026, were compared: rule 12 says the same as the sidebar, except that between 9 June and 16 October 2025 the sidebar
asked for "genuine interest to the community" while the new layout still had "not relevant to the music community". This corrects the r/Music page, which had said its rules could not be read.

Political posts on r/Music's front page before each change: 37 of 100 from 20 to 29 January 2025 (8 of 100 in the ten days before), 13 of 40 from 14 to 17 May (1 of 100 before), 63 of 140 from 3 to 16 October (28 of 140 from 8 September). June had no jump:
20 of 100 from 30 May to 8 June, 32 of 100 in the ten days before that. So the loosenings of January and May and the tightening of October each came after a jump, and none of the four was followed at once by one.
The largest jumps, October 2025 and January 2026, came after the loosenings, so a slower effect is possible.

**Pages** (`scripts/archived_pages.py`, `scripts/late_pages.py`, `data/out/late_pages.json`): the posts on each copy labeled by gemma-4-26b-a4b. They are compared only with other copies of the same sub, since a page holds older and lower posts than the daily ten.

* r/Music, March to August: 4.9% political in 2024 (61 copies), 10.0% in 2025 (61), 9.9% in 2026 (184). January 2026: 33%.
* 25 of the 26 other subs whose data stops in February 2026 (r/Parenting has one readable copy): 7 to 18 copies each from December–February and from June–August 2026. None of those under 10% in the last winter reached 10%.
  The largest rise is r/soccer, 3.6% to 8.4%, most of it about the World Cup in the United States. Clear falls (whole copies redrawn 1,000 times, range below zero, five points or more): r/news 52% to 38%, r/conspiracy 46% to 33%, r/Conservative 85% to 75%, r/CryptoCurrency 20% to 12%.

### 6 February 2025: removed posts go missing on fifteen subs (2026-12-26)

`scripts/archive_gap.py`, output `data/out/archive_gap.json`. Found while fact-checking the reaction page.

Posts marked `moderator` fall by half or more from the two weeks to 5 February 2025 to the two weeks after on 15 of the 85 full-census subs with at least 50 such posts and 50 left up before; the break is at about 20:00 UTC on 5 February, in the same hours on the subs with enough posts to see it, which points to a technical cause.
Posts left up typically hardly change: median ×0.96 on the 15, against ×0.28 for the removed; on the other 70 it is ×0.97 and ×0.99.

| sub | removed, before → after | left up, before → after |
|---|---|---|
| r/cats | 5,066 → 674 | 10,454 → 10,171 |
| r/memes | 3,663 → 836 | 4,346 → 4,319 |
| r/democrats | 1,827 → 707 | 606 → 553 |
| r/videos | 1,216 → 593 | 1,304 → 1,288 |
| r/mildlyinfuriating | 1,182 → 414 | 3,499 → 3,824 |
| r/photoshopbattles | 666 → 152 | 68 → 48 |
| r/facepalm | 519 → 176 | 1,613 → 1,400 |
| r/nextfuckinglevel | 351 → 167 | 571 → 602 |
| r/clevercomebacks | 249 → 52 | 673 → 522 |
| r/television | 233 → 65 | 868 → 872 |

The rest: r/AnimalsBeingDerps, r/HistoryMemes, r/InternetIsBeautiful, r/WTF, r/lifehacks. Had moderators stopped removing, the posts would have stayed up and that column would have grown.
So it was not the moderators of any one sub. Most likely the archive stopped catching posts that are removed as they come in; that something stopped them before they were posted cannot be ruled out. The low level lasts on the subs looked at longer (r/memes, r/cats, r/HistoryMemes, r/clevercomebacks).

**r/facepalm changed as well, a few days later** (`ease` in the same file). The gap explains the drop in marks there from the 6th, but not what follows.

| | political titles marked as removed by moderators, 1 January–5 February | 11 February–31 March | other titles, before → after |
|---|---|---|---|
| r/facepalm | 373 of 809 (46%) | 104 of 1,259 (8%) | 12% → 8% |
| r/memes | 256 of 448 (57%) | 124 of 243 (51%) | 44% → 15% |
| r/videos | 148 of 243 (61%) | 170 of 249 (68%) | 36% → 26% |

r/memes and r/videos have the gap and a rule against politics, and political titles went on being marked there. On r/facepalm political titles left up went from 9.8 to 21.8 a day, on the other six reaction subs together from 21.9 to 28.2. The gap does not raise that number: on r/memes it went from 4.7 to 2.2 and on r/videos from 2.1 to 1.2. From 6 to 8 February
AutoModerator held 29 titles with a political word there, against one a day or fewer in the last week of January; the moderators' question is from the 7th. So they probably eased off from about 11 February. It is not proof: the news of February and March was heavy (on r/PublicFreakout, without such a rule, political titles left up went from 5.0 to 13.0 a day), and the gap may take more
removals by title word than others. In the two weeks after the 6th alone the number left up rose only from 156 to 189, which first led to the opposite reading.

**What it touches.** On these subs a removal rate, a count of everything sent in, or odds over everything sent in cannot be compared across that day. Front pages are not affected, since they count what got votes. Corrected: the date and the evidence for r/facepalm on the overview (twice above). Noted: the removal tables of r/memes and r/videos.
The reaction page takes its odds over posts not removed unseen, which the gap does not move. With that measure instead of the overview's, r/stocks and r/nottheonion would count as "odds rose" and r/technology and r/AdviceAnimals as "did not move"; r/facepalm still rises (0.35 to 1.10).
**Limits.** The cut at one half is a choice; subs with a smaller fall that day would be missed, and one with a real change that week would be counted. r/therewasanattempt (288 to 172, split at 20:00 UTC), r/me_irl (379 to 224) and r/Fitness (1,768 to 997, under 50 posts left up) are just outside it.

### Seven reaction subs side by side (2026-12-26): when, votes, accounts, rules, and what the titles hide

Page: `docs/reaction.html` (`scripts/reaction_series.py`, `scripts/reaction_read.py`, `scripts/reaction_page.py`). Data: all 641,480 posts of r/therewasanattempt, r/clevercomebacks, r/AdviceAnimals, r/nottheonion,
r/MurderedByWords, r/facepalm and r/ThatsInsane from January 2023 to 17–28 September 2026, depending on the sub, in the Arctic Shift census, with the screening's labels (gemma-4-31b alone on r/facepalm, r/AdviceAnimals and r/ThatsInsane and on 11,694 of r/clevercomebacks' 13,516; a mix with TypeSafe Jev on the others). No new labels and no model on the network.

**A flaw in the front-page measure, found on the way.** The front page is each UTC day's ten highest-scoring posts, removed ones included, since a post removed after it rose was still seen. When fewer than ten posts a day are left standing, posts removed on arrival
fill the other places at one point. On r/facepalm from June to September 2026 these were 595 of 955 labeled front-page posts, 18.7% political against 43.9% of the 360 others; on r/MurderedByWords 1,197 of 1,899 from 6 January to 14 July 2024. So this page leaves out posts removed with under 10 points (`unseen`).
`scripts/unseen_check.py` (`data/out/unseen.json`) repeats that for the 97 subs with the full census and labels, over the overview's windows:

| sub | winter 2023-24 | winter 2025-26 | March–August 2026 |
|---|---|---|---|
| r/facepalm | 17% → 17% | 38% → 49% | 31% → 47% |
| r/MurderedByWords | 12% → 16% | 34% → 34% | 34% → 34% |
| r/IAmA | 6% → 24% | 9% → 19% | 8% → 16% |
| r/Documentaries | 31% → 42% | 27% → 34% | 20% → 26% |
| r/history | 13% → 7% | 18% → 17% | 14% → 9% |
| r/photoshopbattles | 4% → 4% | 13% → 16% | 11% → 9% |

The twelve of the overview's fourteen that can be recounted still rise by ten points or more. r/history (10.6 points, on 164 posts in the first winter) and r/photoshopbattles (12.7) would join them between the winters; between the springs of 2023 and 2026 they moved by −0.5 and +3.0. That alone would not keep them out: r/nottheonion, r/technology and r/stocks are under ten points between the springs too. The overview keeps
its measure, so that all its subs are counted alike (the mirror has no removal marks), and names both subs among its limits. Of the subs with a page of their own, r/videos had 109 such posts of 1,790 in March–August 2023; r/Music and r/AskReddit cannot be checked. Two smaller changes: r/philosophy 7% → 12% in the last winter, r/Libertarian 79% → 86% in March–August 2026.

**When.** For each sub the week with the largest difference between the eight weeks from it and the eight before: r/AdviceAnimals 22 July 2024 (20% to 58%), r/MurderedByWords 30 September (24% to 38%), r/facepalm 28 October (24% to 39%), r/nottheonion 6 January 2025 (34% to 56%), r/therewasanattempt
(18% to 52%) and r/clevercomebacks (30% to 48%) 20 January, r/ThatsInsane 22 December 2025 (14% to 30%, back at 16% in summer). It names one step where some had two: r/clevercomebacks first climbed in the summer of 2024, r/facepalm rose again after the inauguration.

**What the titles hide.** Five of the seven post pictures. 400 front-page pictures, drawn with a fixed seed whatever their label, were read on numbered sheets with the title and without sub, date or label, by Claude (Opus 5.6), against the labeler's own definition of political. Set a (2023; 20 January 2025 to January 2026) by one run,
set b (22 July to 5 November 2024; June to September 2026) by a fresh one. 23 of these 400 had been removed unseen; the second run read replacements (set c).

| period | read | political | borderline | labeled political from the title |
|---|---|---|---|---|
| 2023 | 120 | 21 (18%) | 11 | 18 |
| campaign | 80 | 56 (70%) | 11 | 34 |
| year after the inauguration | 120 | 101 (84%) | 6 | 60 |
| summer 2026 | 80 | 54 (68%) | 6 | 32 |

The title labels found 127 of the 232 (55%), and 6 of the 144 they called political were not. 71 pictures were read by both runs: 66 the same, 5 borderline to one of them, none political to one and not to the other. Two runs of one model can share a mistake, and no person has checked them. Only pictures still on i.redd.it
could be read: 423 of the 520 tried opened, and the next one drawn took the place of each that didn't. The 95% range for 101 of 120 is 77% to 90%; for one sub's 24 pictures it is 15 points or more either way.
The shares of these subs on every page of this site are therefore too low. Other subs of pictures that count as quiet were checked the same day (last section).

**Votes.** Middle upvote ratio as in "Voters" above (10 comments, no ratios of exactly 1, no Gaza titles). r/therewasanattempt: 0.80 against 0.93 (2023, 128 political posts), 0.83 against 0.93 (6 January to 14 July 2024), 0.89 against 0.92 (campaign), 0.97 against 0.95 (year after). On r/ThatsInsane political posts were 7.5, 12 and 10 points behind in 2023, early 2024 and the campaign and 2 behind in the year after, on few posts. On the other five the gap was never over
3 points in any period. Odds of the front page are over posts not removed unseen. Titles with a political word are set against all others, and on the picture subs many of those are political too, which hides differences.

**Accounts.** Front-page posts by known authors, all seven subs pooled, per period. Political posts from accounts with one on two or more of the seven: 9% (2023) and 42% (year after); other posts, 20% and 37%. Without the 100 accounts with the most political front-page posts of each period the share goes from 12.3% to 38.1%, with them from
14.4% to 44.6%. Accounts seen on a sub before 1 July 2024 turned as much as later ones on every sub, and so did those with five or more earlier posts. "Newcomer" means first seen there since then, in data that starts in January 2023.

**Rules.** r/facepalm removed 373 of 809 titles with a political word from 1 January to 5 February 2025 (46%); after that the marks there are incomplete, and what stayed up suggests the moderators eased off (previous section). Its front page rose by 9 points from November–January to February–August and the mean of the other six by 12. r/MurderedByWords, with the periods of `TWINS`, counting only seen posts: 99 of 714 (14%) to 415 of 1,260 (33%),
r/clevercomebacks 285 of 1,836 (16%) to 394 of 1,320 (30%). On r/MurderedByWords Reddit's own filter (`removed_by_category` "reddit") had caught 73% of all posts from September 2023 to August 2024 (four in five of those stayed under 10 points; the rest were seen, so the mark is of the catch, not of a final removal); it was about 70% from 1 to 11 September 2024, under 5% from the 13th, and 5% from October on.
So the rule's end, the filter's and the campaign fall within a few weeks of each other there, and can't be told apart.

### Quiet by title, but full of pictures (2026-12-26): 30 subs read by eye

`scripts/quiet_read.py` (`list`, `fetch a|b`, `score`). On five reaction subs the titles had found about half of the politics in pictures (previous section), so the overview's 101 subs that did not rise could hide some that did. For 21 of them the mirror has no
links, so nothing can be said. Of the other 80, 31 had at least half pictures (i.redd.it, imgur, galleries) among last winter's front page. r/memes is measured from its images already (5% to 9%). The other 30 were read, only posts not removed unseen, with a picture still on i.redd.it.

**Round a**, last winter only, titles labeled not political: 36 pictures a sub, 16 on eight subs of plain photos. Nothing political on 15 subs: r/aww, r/cats, r/EarthPorn, r/food, r/FoodPorn, r/itookapicture, r/rarepuppers, r/tattoos (0 of 128 together), r/Bitcoin, r/creepy, r/mildlyinfuriating, r/mildlyinteresting,
r/NonPoliticalTwitter, r/OldSchoolCool and r/SipsTea (0 of 36 each, so up to 8% could be hidden, one-sided 95%). One picture on r/dataisbeautiful, r/Wellthatsucks and r/wholesomememes; with 30 more each it was 2, 1 and 1 of 66.

**Round b**, the twelve subs with two or more: new pictures, 48 from the winter of 2023-24 and 24 from the last one, and 10 a winter with titles labeled political on the five subs where those were a tenth or more. The table's last winter pools both rounds.

| sub | by title | hidden politics, 2023-24 | hidden politics, 2025-26 | front page with the readings | change (95%) | ten points or more | borderline as political | galleries hide nothing | round b alone |
|---|---|---|---|---|---|---|---|---|---|
| r/Art | 1% → 5% | 0 of 48 | 9 of 60 | 1% → 19% | +18 (+10 to +27) | 97% | 93% | 94% | 83% |
| r/photoshopbattles | 4% → 16% | 0 of 48 | 5 of 60 | 3% → 21% | +18 (+11 to +25) | 99% | 97% | 99% | 99% |
| r/BlackPeopleTwitter | 6% → 15% | 3 of 48 | 14 of 60 | 10% → 27% | +18 (+8 to +26) | 94% | 82% | 96% | 84% |
| r/comics | 1% → 4% | 2 of 48 | 11 of 60 | 5% → 21% | +16 (+5 to +27) | 85% | 82% | 10% | 86% |
| r/greentext | 4% → 5% | 1 of 48 | 8 of 60 | 5% → 17% | +12 (+3 to +22) | 62% | 42% | 60% | 55% |
| r/dankmemes | 4% → 7% | 4 of 48 | 11 of 60 | 12% → 23% | +11 (-1 to +23) | 56% | 87% | 57% | 66% |
| r/gifs | 1% → 6% | 1 of 48 | 3 of 60 | 2% → 10% | +7 (-0 to +14) | 18% | 19% | 25% | 24% |
| r/insanepeoplefacebook | 32% → 41% | 19 of 48 | 24 of 60 | 56% → 60% | +5 (-7 to +16) | 18% | 38% | 32% | 63% |
| r/BrandNewSentence | 7% → 7% | 2 of 48 | 5 of 60 | 10% → 14% | +4 (-5 to +12) | 7% | 33% | 7% | 5% |
| r/WhitePeopleTwitter | 49% → 51% | 44 of 48 | 58 of 60 | 96% → 98% | +3 (-2 to +8) | 0% | 0% | 1% | 0% |
| r/HolUp | 2% → 2% | 2 of 48 | 3 of 60 | 3% → 5% | +2 (-3 to +7) | 0% | 9% | 0% | 4% |
| r/HistoryMemes | 16% → 19% | 4 of 48 | 3 of 60 | 10% → 7% | -3 (-11 to +4) | 0% | 0% | 0% | 0% |

The share is: titles labeled political times the part of those that hold, plus the others times the part that hide politics; posts that are not pictures keep their title's label. Of the political titles read outside r/HistoryMemes 71 of 80 held; a sub with its own sample uses its own. The ranges come from 20,000 draws of the two parts (beta, Jeffreys prior) and cover sampling only.
The twelve were picked because round a found politics in last winter's pictures, which flatters that winter a little; the last column leaves round a out. "Likely" on the page means at least 80% in all four of the last columns, "can't settle" at least 50% in one of them.

Galleries (several pictures in one post) could not be read, because our copy has only their page's address and the archive that lists the pictures is down. The estimate takes them to hide as much as single pictures. That decides r/comics: they are 543 of its 897 picture posts last winter, and less political by title than single ones (12 of 543 against 21 of 354).
If they hide nothing, its front page goes from 3% to 10% instead of 5% to 21%. A first version of the page called r/comics likely; the independent check before publishing caught it, and that r/photoshopbattles belonged in the count. Of GIFs the first frame was read: all 108 of r/gifs, 16 of r/dankmemes, 11 of r/HistoryMemes, 7 elsewhere.
r/photoshopbattles had only 178 seen posts on last winter's front page. With its removed-unseen posts kept in, at their title's label, it still rises by about 11 points.

Readers: Claude (Opus 5.6). Nine fresh runs read the numbered sheets blind to sub, date and label (many screenshots show their own date); the run that wrote the page read the plain photos. P is the labeler's definition; H, wars and rulers before about 1990 with no link to today, is not counted, and is 91 of the 128 pictures read from r/HistoryMemes. 1,974 different pictures; 135 were read twice within a round, 133 the same, 2 borderline to one reader. Between the rounds no picture was read twice, but on the twelve subs' last winter both found the same share political (21% and 22%). Afterwards the 63 hidden political pictures of r/Art, r/BlackPeopleTwitter, r/comics, r/dankmemes and r/greentext were looked at again with their sub and winter: r/Art's nine are plain
(six about ICE, one each about Trump, Musk's salute and the country's leader), a few on r/comics and r/dankmemes are mild. No person has checked them. Seven pictures, nearly all of them text, were flagged by the readers as sexual material that should not be kept, and were deleted; their readings stand.

By month, r/Art's hidden politics is 3 of 27 in December 2025, 6 of 19 in January 2026 and 0 of 14 in February; its titles were 1%, 9% and 7% political in those months and 0-2% from March to September. So its rise may have been one winter's. Not read: any other period, videos, and the 49 subs with fewer pictures.
