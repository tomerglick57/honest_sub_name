# honest_sub_name

Generating an *honest* name and description for a subreddit — what it actually is,
rather than what its name claims — by measuring the gap between a sub's stated
subject and its observed content and moderation.

## Data source

**[Arctic Shift](https://github.com/ArthurHeitmann/arctic_shift)** — the live
successor to Pushshift. Used via its HTTP API (`arctic-shift.photon-reddit.com`),
no bulk download required.

Chosen over the bulk torrents because it retains **`removed_by_category`**: Arctic
Shift ingests posts shortly after creation, so it holds the original title and body
of content moderators later deleted. What a sub *removes* is a sharper signal of its
real editorial line than what it keeps, and no other accessible source has it.

### API constraints (measured, not documented)

| Constraint | Value |
|---|---|
| `limit` | max **100** per request |
| `sort` | `asc` / `desc` on date only — **no score sort, no `min_score`** |
| Throughput | ~150 posts/sec at 0.4 s between requests |
| Payload | ~4.8 KB/post full, ~1.3 KB slim |
| `fields=` whitelist | **excludes `removed_by_category`**, `upvote_ratio`, `domain`, `stickied`, `locked`, `permalink` |
| `limit=auto` | returns 100–1000 per page (measured 167–330 on r/pics) at the same latency: ~2–3× throughput for a census |
| `/search/aggregate` | only `created_utc`, `author`, `subreddit`; `body=` accepts `OR`. Windows **must start at UTC midnight**: any other `after` returns HTTP 200 with zero-count buckets and no error |
| `/api/time_series` | `key=r/<sub>/posts/count` or `/comments/count`, monthly: the archive's own totals, used to check census completeness |

**Sampling caveat.** `harvest_subreddit` takes the *first* N posts of each
window, so each stratum covers only the opening hours of its window (New
Year's Day, April 1st...). Fine for vocabulary; wrong for anything that ranks
posts within a period. Time series that need "what was on top" use the
month-by-month census in `scripts/census.py` instead.

The last row drives a design choice: we fetch **full** posts and project fields
client-side in `harvest.py`, because the `fields` parameter would strip the
moderation signal. The extra bandwidth is negligible.

Because there is no score sort, `harvest.py` samples **stratified by time window**
rather than taking "top posts" — which also surfaces drift, since a sub's character
can change substantially over a few years.

### Alternative, if full history is ever needed

Watchful1's per-subreddit dumps on Academic Torrents (`2005-06 to 2025-12`,
infohash `3e3f64dee22dc304cdd2546254ca1f8e8ae542b4`) — top 40k subreddits as
selectively-downloadable zstd ndjson, ~3.97 TB total. Parsing scripts:
[Watchful1/PushshiftDumps](https://github.com/Watchful1/PushshiftDumps).
Note these dumps carry much weaker removal data than the API.

## Pipeline

```
discover  →  harvest          →  signals            →  local model
top subs     stratified        cheap statistics       reads the one-page
by subs      sample → zstd     → evidence sheet       sheet, not the corpus
```

`signals.py` exists for token economy. Feeding a local model 5,000 raw posts per
sub would be the bottleneck; instead each sub is reduced to a short evidence sheet
(distinctive vocabulary, removal rate and its vocabulary, link sources, author
concentration, flair mix). Distinctive terms use log-odds with an informative
Dirichlet prior (Monroe, Colaresi & Quinn 2008).

## Model

`google/gemma-4-31b-qat` served by **LM Studio on a second PC on the LAN**
(`192.168.1.185:1234`, since 2026-09-08), over its OpenAI-compatible server.
`honest_sub/llm.py` probes it first; `LMS_BASE` and `LMS_MODEL` override it.
It uses only a server that lists the model asked for, and stops if another model
answers: llama.cpp's server ignores the model name in a request.
The host is shared, so batch jobs run at 2 concurrent requests. The earlier
setup, `google/gemma-4-26b-a4b-qat` in LM Studio on the Windows host, is the
fallback; results labeled before 2026-09-09 came from it, and the
methodology's model-migration entry has both models through the same gates.

Things about this setup worth writing down, because none is obvious:

**Reaching the Windows host from WSL** (the fallback). With
`networkingMode=nat` and `firewall=true` in `.wslconfig`, the WSL default
gateway (`172.23.96.1`) is blocked even though LM Studio binds `0.0.0.0`. The
host's **LAN address** works. That address is DHCP-assigned, so `llm.py`
enumerates the host's interfaces via `ipconfig.exe` and caches whichever one
answers rather than hard-coding it. The second PC answers on 1234 but drops
ICMP: test it with a TCP probe, not `ping`.

**Gemma 4 is a reasoning model.** It emits `reasoning_content` alongside
`content` and spends part of `max_tokens` on it. Too small a budget returns an
empty `content` string with `finish_reason: "length"` and no error — so the
client treats that case as a failure rather than passing empty output downstream.
Bulk title labeling turns reasoning off and sends 40 titles a request with a
keyed-object schema; `honest_sub/topic.py` records what that changed.

**TypeSafe Jev as a first pass (2026-09-17).** `honest_sub/typesafe.py` calls
TypeSafe's System One API (key in `.env` as `TYPESAFE_API_KEY`), which returns
a label plus a probability per option instead of text, at ~25 titles/s for
about $0.02 per thousand. Measured against gemma-with-reasoning it matches on
political-vs-not but calls most sided titles "P", so it is not used alone for
stance. Its confidence is well calibrated, so `scripts/frontpage_label.py
--labeler hybrid` lets Jev decide titles at confidence ≥ 0.8 and sends the
rest to gemma; that hybrid scored above gemma-fast on both metrics with a
fifth of the LAN calls (docs/audience-methodology.md, 2026-09-17 entry).
Since 2026-09-28 `scripts/screen_subs.sh` sends those Jev calls through a
local [Jevstiller](https://github.com/tomerglick57/Jevstiller) proxy
(`scripts/jevstiller.sh`), which answers the titles it is sure of from a small
model distilled from Jev's own answers, with a confidence floor equal to the
gate, so the same credit labels ~1.9x the titles with the numbers unchanged.
`jev-latest` has answered with jev-1.14.0 since about 2026-10-21; the gate,
the recorded answers and Jevstiller's students are 1.13's (methodology,
2026-10-23 entry).

**Clef-Flash, a local stand-in for Jev (2026-10).** Cloudflare's open-weights
[Clef-Flash](https://huggingface.co/Cloudflare/clef-flash) (9B, Apache-2.0)
answers Jev's request format on the local RTX 3090. `scripts/clef_serve.py`
serves it at Jev's endpoint, so `honest_sub/typesafe.py` works unchanged
(~2.6 titles/s); `scripts/clef_label.py` runs the release's own scoring path
on 32 titles at a time (~12 titles/s). `scripts/labeler_check.py` compares
it, jev-1.14 and gemma alone sub by sub against the published screening.

**Images, for subs whose titles say nothing (2026-10).** r/me_irl titles
nearly every post "me_irl", so its front page is labeled from the image.
`honest_sub/images.py` fetches each post's image once into `data/images/<sub>/`
(the link itself, else Reddit's preview from the full archived post: the only
image for videos, galleries and crossposts), and `honest_sub/image_topic.py`
labels it O/P/L/R with the title rubric on the LAN host's vision model,
`google/gemma-4-26b-a4b-qat` (the model loaded there at the time; the user's
choice), four images a request. The archive keeps no media: deleted images are
gone, so coverage is reported beside every share. r/memes is labeled the same
way although its titles say something: on a meme sub the picture carries most
of the politics (on its 2023–26 front page, images call 2.5x as many posts
political as titles do). Where politics is rare the labeler's errors weigh more:
checked by eye on r/memes, 50–80% of its political calls hold depending on the
era, so that page reports the share corrected by the audit
(`data/out/image_check/memes.audit.json`) beside the labeled one.

## Severity is measured, not asked

Asking the model to rate `gap_severity` did not survive contact with the data.
Across two runs on identical input, **23 of 100 verdicts changed**. r/stocks
swung from `none`/`moderate` at temperature 0.3 to `severe` at temperature 0.0.
Determinism did not rescue it: temperature 0 was stable but *wrong*, rating
r/Fitness `none` while it removes 77% of posts, targeting `help`, `weight`,
`muscle`, `gym`.

Part of that instability was our own fault — see the reproducibility note below.

`gap.py` therefore derives severity from two reproducible quantities:

    gap_score = sqrt(removal_rank × identity_rank)

`removal_rank` is how heavily a sub's moderators remove; `identity_rank` is how
closely what they remove resembles what the sub claims to be, by embedding
similarity between the sidebar text and the distinctive vocabulary of removed
posts. Both are percentile ranks within the cohort, since cosine similarity over
short texts occupies a narrow band. A geometric mean is used so that a gap needs
*both* terms — either alone is unremarkable.

Removing off-topic content scores low, which is moderation working as intended
(r/worldnews, 0.13 — it removes `stabbing`, `synagogue`). Removing your own
subject scores high (r/Fitness 0.91, r/stocks 0.94).

### Where this metric is wrong

**It over-fires on about 30% of what it flags.** Of 37 subs scored
severe/moderate, 11 have descriptions in which the model states the community
does what its name says. The metric cannot separate two things:

- *strict gatekeeping within an honest topic* — r/books removes "help me find a
  book" requests but is still a books forum; the name is honest
- *the sub not being what its name says* — r/nosleep removes claims of being
  true, because it is fiction; r/AmItheAsshole advertises moral philosophy and
  delivers interpersonal drama

Both produce heavy removal of on-topic-looking vocabulary. Distinguishing them
needs to know whether the removed content would be *expected* under the name,
which is a semantic judgement the score does not make. Treat `gap_score` as a
**screen for what to look at**, not a verdict, and surface the disagreement
between the score and the description rather than hiding it behind one number.

**It measures gatekeeping, not slant.** It does not detect ideological capture,
the case that motivated the project. Those subs score low: r/Israel 0.33,
r/Palestine 0.24, r/TwoXChromosomes 0.08. Slant would need a different signal —
asymmetric removal across competing positions, not removal volume.

## Slant: asymmetric moderation (prototype, underpowered)

`slant.py` asks the different question `gap.py` cannot: are competing positions
moderated evenly? Stance is classified by the language model, then removal rates
are compared across sides.

**Embeddings cannot do this.** On a probe set, "Trump is a hero who saved
America" and "Trump is a criminal who destroyed democracy" projected to -0.0098
and -0.0096 on a left/right axis: indistinguishable, 2/6 accuracy, chance.
Sentence embeddings encode topic, not stance. Axis projection would have
produced clean-looking asymmetry numbers that were pure noise.

**Temperature 0 does not work here.** Greedy decoding sends the model into
degenerate reasoning loops: at 0.0 and 0.2 it spent a full 12k budget and
emitted nothing; at 0.6 it answered in 32s. Labels are therefore sampled, and
their stability measured: 89% identical across three passes, majority in 36/36.

### Validation

| check | result |
|---|---|
| label stability, 3 passes | 89% identical |
| r/Conservative left-share of sided posts | 22% |
| r/democrats left-share of sided posts | 94% |
| Fisher implementation vs scipy, 400 tables | max error 1.5e-13 |

The classifier is explicitly forbidden from using the source subreddit as a cue,
so the 72-point separation is a real test rather than a tautology.

### Results — no conclusion is supported

| sub | odds ratio | Fisher p | power for OR=2 |
|---|---|---|---|
| r/politics | 0.35 (right removed more) | 0.033 | 26% |
| r/Conservative | 1.99 (left removed more) | 0.069 | 46% |
| r/conspiracy | 1.23 | 0.778 | 21% |

**The positive control did not reach significance.** r/Conservative is a
flaired-users-only sub that visibly removes left-leaning content, and the method
could not confirm it at p<0.05. That makes this a power problem, not a set of
findings. With three tests the Bonferroni threshold is 0.0167 and **nothing
survives it**, r/politics included.

The r/conspiracy null is uninformative: at 21 left and 36 right sided posts,
there is 21% power to detect a doubling of removal odds -- it would be missed
four times in five. Separately, 46% of its sampled posts were labelled as not
about US politics at all, so the partisan axis fits only part of that community.

One confound was tested and does not explain the r/politics result: removed
posts are ~21% mainstream-sourced and kept posts ~38%, *identically for both
stances*, so source-quality rules bear on each side equally.

Reaching 80% power for OR=2 needs roughly 200 sided posts per side. At the
observed ~9% sided rate that is ~4,400 classifications per subreddit, about four
hours each on this hardware.

## Published pages

The findings are a small static site under `docs/`, served by GitHub Pages
at `https://tomerglick57.github.io/honest_sub_name/`. One command rebuilds
all of it:

    python3 scripts/build_site.py

| page | built by | source |
|---|---|---|
| `docs/index.html` | `scripts/build_site.py` | headline figures from `data/out/pics_monitor.json` |
| `docs/overview.html` | `scripts/overview_page.py` | `data/out/overview.json` (`scripts/overview_series.py`, every screened sub), `data/out/votes.json` (`scripts/vote_series.py`), `data/out/late_removals.json` (`scripts/late_removals.py`, which most deep dives read too), `data/out/deep/quiet_read_score.json` (`scripts/quiet_read.py`, pictures from subs that look quiet by title, read by Claude) |
| `docs/pics_monitor.html` | `scripts/pics_monitor.py` | `data/out/pics_monitor.json` |
| `docs/me_irl.html` | `scripts/me_irl_page.py` | `data/out/deep/me_irl.json` (`scripts/deep_series.py me_irl`) |
| `docs/memes.html` | `scripts/memes_page.py` | `data/out/deep/memes.json` (`scripts/deep_series.py memes`) |
| `docs/videos.html` | `scripts/videos_page.py` | `data/out/deep/videos.json` (`scripts/deep_series.py videos`) |
| `docs/technology.html` | `scripts/technology_page.py` | `data/out/deep/technology.json` (`scripts/word_filter.py technology`) |
| `docs/music.html` | `scripts/music_page.py` | `data/out/deep/Music.json` (`scripts/music_series.py`, from the mirror's months) |
| `docs/askreddit.html` | `scripts/askreddit_page.py` | `data/out/deep/AskReddit.json` (`scripts/askreddit_series.py`, from the mirror's months and the Internet Archive's copies of the sub's page) |
| `docs/publicfreakout.html` | `scripts/freakout_page.py` | `data/out/deep/PublicFreakout.json` (`scripts/freakout_series.py`) |
| `docs/reaction.html` | `scripts/reaction_page.py` | `data/out/deep/reaction.json` (`scripts/reaction_series.py`), `data/out/deep/reaction_read_score.json` (`scripts/reaction_read.py`, front-page pictures read by Claude), `data/out/archive_gap.json` (`scripts/archive_gap.py`) |
| `docs/honest_audit.html` | `scripts/build_report.py` | `data/out/*.jsonl` |
| `docs/methodology.html` | `scripts/build_methodology.py` | `docs/audience-methodology.md` |

`honest_sub/site.py` wraps each page's content in a document skeleton and
the shared navigation, so the same content serves as a Claude artifact
(bare, in `data/out/`) and as a site page. Everything is inlined, so the
pages also open from disk. The markdown methodology is the source of
record; rebuild and commit its HTML view in the same commit as any change
to it. Pages is configured as Settings → Pages → "Deploy from a branch",
`main`, `/docs`; every push touching `docs/` redeploys within a minute.

## Reproducibility

`log_odds_prior` iterated a Python `set`. String hash randomisation varies per
process, so tie-breaking in the sort reshuffled the distinctive-vocabulary lists
**between runs on identical data**, making every evidence sheet subtly different
and the whole pipeline non-reproducible. Fixed by iterating `sorted()` and
breaking ties on the word itself; verified identical across three processes.

The `confidence` field is currently useless: it returns `high` for all 100 subs.
An earlier `number` version was worse — the model answered on a 1-5 scale in 73
of 100 rows, and adding `minimum`/`maximum` changed nothing, because LM Studio's
constrained decoding enforces types and enum membership but not numeric bounds.
Drop the field or calibrate it; do not trust it.

## Pilot result

720 posts/sub, 6 quarterly windows, ~5 s per subreddit:

| | mod-removal | top-20 author share | tell |
|---|---|---|---|
| r/science | 22.5% | **41.4%** | `psypost.org` is the #1 domain, above `nature.com`; a press-release feed, not discussion |
| r/TrueUnpopularOpinion | 23.3% | 15.2% | **33% of posts flaired `Political`**; removals cluster on `male, black, women, gay, left, white` |
| r/conspiracy | 12.4% | 15.2% | `rumble.com` in top hosts; `tpusa, epstein, musk, cia` distinctive |

## Run

The ledger of honest names (the first pipeline, 2026-08):

```bash
python3 scripts/harvest_all.py   # top 100 subs + r/Palestine + r/Israel -> data/raw/
python3 scripts/analyze_all.py   # -> data/sheets/*.md and data/out/honest_names.jsonl
```

Both are resumable: `harvest_all.py` skips subs already in
`data/meta/harvest_log.jsonl`, and `analyze_all.py` skips subs already in
`honest_names.jsonl`.

The front-page measure (census, then each UTC day's ten highest-scoring posts
labeled), as run for r/pics and the screened subs:

```bash
python3 scripts/census.py pics                          # every post, month by month -> data/census/pics/
python3 scripts/frontpage_label.py pics --sample 100    # daily top 10 + 100 random submissions a month
SUBS="videos funny" scripts/screen_subs.sh              # other subs from 2023-01: census, hybrid labels, data/out/screen/
scripts/screen_nights.sh status                         # the rest of the 76-sub screening; `sort` (nightly) has the 26b sort subs, `run` adds the 31b; new posts go to D: (CENSUS_STORE); while the archive is down, `sort` uses a mirror (scripts/census_mirror.py)
scripts/label31.sh                     # the 31b labels the political ones on the LAN host, only while that host's own model is switched off; HOST31 (SSH alias) and SWITCH31 (the switch file there) go in local.env
python3 scripts/build_site.py                           # every page under docs/
```

The r/Music deep dive, from the mirror's months (authors, links and flair, for it
and the subs its posters are compared with; about 10 minutes and 0.5 GB):

```bash
python3 scripts/census_mirror.py --out DIR --extra author url link_flair_text -- Music aww mildlyinteresting AskReddit \
    politics Conservative democrats Libertarian PoliticalHumor worldpolitics Political_Revolution conspiracy PublicFreakout
python3 scripts/music_series.py --store DIR && python3 scripts/music_page.py
```

The r/AskReddit deep dive uses the same `--store` folder's months (`STORE` in
`scripts/music_series.py`) and, for removals and for the months after February
2026, the Internet Archive's daily copies of `old.reddit.com/r/AskReddit/`,
saved as `<time stamp>.html.gz` (`STORED` in `scripts/archived_pages.py`):

```bash
LMS_BASE=http://<host>:1234 LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/archived_pages.py AskReddit_old AskReddit_pages
python3 scripts/sidebar_rules.py                                      # when the rules beside the page changed
python3 scripts/askreddit_series.py && python3 scripts/askreddit_missing.py && python3 scripts/askreddit_page.py
```

The r/PublicFreakout deep dive needs nothing new, only the screening's posts and
labels, `votes.json` (`scripts/vote_series.py`) and `late_removals.json` (below):

```bash
python3 scripts/freakout_series.py && python3 scripts/freakout_page.py
```

The page on seven reaction subs needs the same, plus the mirror's political subs. The pictures were drawn once
(`reaction_read.py fetch a|b|c`) and read by Claude; `score` sets the readings against the labels:

```bash
python3 scripts/reaction_series.py && python3 scripts/reaction_read.py score && python3 scripts/reaction_page.py
python3 scripts/quiet_read.py score   # for the overview: subs of pictures that look quiet by title (drawn once with `list` and `fetch a|b`, read by Claude)
python3 scripts/unseen_check.py       # for the overview: every sub's shares without posts removed before anybody voted
python3 scripts/archive_gap.py        # subs whose removed posts go missing on 6 February 2025; before overview_, memes_, videos_ and reaction_page.py
```

The months after February 2026, for the subs whose data stops there: copies of
their own pages, last winter against June to August, and r/Music by month:

```bash
export LMS_BASE=http://<host>:1234 LMS_MODEL=google/gemma-4-26b-a4b-qat
python3 scripts/archived_pages.py late late_pages && python3 scripts/archived_pages.py winter winter_pages
python3 scripts/archived_pages.py Music_old Music_pages && python3 scripts/archived_pages.py Music_rules Music_pages
python3 scripts/late_pages.py && python3 scripts/sidebar_rules.py     # then music_page.py, technology_page.py, overview_page.py
```

Posts taken down after they had risen, for every screened sub. The archive's own
marks miss nearly all of these from 2024 on, so they come from the lists of a bot
that reports what vanishes from r/all (`BOT` in the script):

```bash
python3 scripts/census_mirror.py --out DIR --extra author url link_flair_text -- undelete longtail
python3 scripts/late_removals.py                                      # 5 minutes; after overview_series.py
```

The r/me_irl and r/memes deep dives, from images instead of titles (r/memes
the same way, `--since 2012H1` for its crowd; each is the other's control):

```bash
python3 scripts/census.py me_irl                                      # 2012-10 on
python3 scripts/image_fetch.py me_irl --sample 100                    # images -> data/images/me_irl/
python3 scripts/frontpage_image_label.py me_irl --sample 100 --batch 4
python3 scripts/image_label_check.py validate me_irl                  # also: pilot, repeat, sheet
python3 scripts/comment_index.py me_irl mildlyinteresting
python3 scripts/crowd_run.py --subs me_irl aww --per-bucket 400 --since 2015H1
python3 scripts/deep_series.py me_irl && python3 scripts/me_irl_page.py
```

The r/videos deep dive reads titles, from 2008, on `gemma-4-26b-a4b-qat`
(the model loaded on the LAN host at the time; political-vs-not only, since
it reverses sides). Labels from any model but the production 31b go to their
own file, and `labeler_check.py model` measures that model first:

```bash
python3 scripts/census.py videos
LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/labeler_check.py model && python3 scripts/labeler_check.py report
LMS_MODEL=google/gemma-4-26b-a4b-qat python3 scripts/frontpage_label.py videos --sample 100 \
    --out data/out/frontpage/videos.labels.gemma-4-26b-a4b-qat.jsonl   # and r/pics, the control
python3 scripts/comment_index.py videos mildlyinteresting
python3 scripts/crowd_run.py --subs videos aww --per-bucket 400 --since 2009H1
python3 scripts/deep_series.py videos && python3 scripts/videos_page.py
```

All of them resume where they stopped.
