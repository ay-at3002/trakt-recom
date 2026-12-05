# Vibe understanding: evaluation and the Laya decision

Owner: Data Science team. Re-run: `bin/vibe-eval` (offline, a second) and `/opt/anaconda3/bin/python3 bin/vibe-eval-laya --wrap`.

## Recommendation

**Do not wire Laya into the server (no-go at request time).** Fix the cheap, deterministic gaps in `vibes.py` first
(typos, 7 missing lexicon entries). Then, if the long tail still matters, use Laya **offline, at build time**, to propose
lexicon entries that a human reviews (conditional go). Laya stays optional, off by default and out of `server.py`.

Why: on the 12 terms the lexicon cannot resolve, Laya picks the right genre family 7 times (58%, chance is 10%) but it
only answers with one of 10 coarse families, never with specific tags; it is confidently wrong on typos ("thrillar" ->
fantasy at 0.71); it costs 5 to 10 s to start and 1.6 to 3 GB of memory; and the server must stay stdlib-only. Three of the 12
unresolved terms are typos that `difflib` fixes in the stdlib, and most of the others are words a human adds to the lexicon in a
minute.

## Current headline: QA's held-out set v2 (57 terms)

QA's private set v2 (57 terms; DS sees scores and failure classes only): recall **0.531 -> 0.535** after the frequency
tie-break (baseline: main after the typo change, precision 0.524, 43 of 57 resolve; before the typo change 0.430).
Neutral: typos up, moods slightly down. With 57 terms a 0.05 gain is about three terms. This replaces the old 18-term
set as the headline. Open failure classes from QA: (a) everyday mood words missing from the lexicon (moods are the
weakest kind, 0.35 to 0.38); (b) short noun-plus-noun subject phrases; (c) situations (a time of day, an event) and
format words (a type of programme); (d) corrected common genre words whose tag sets are too narrow.

Two limits of `bin/vibe-eval` (the dev set): it does not pass `text_words`, so the never-correct-catalogue-words guard
is covered only by unit tests (one of them engine-level); and it orders equal-weight tags by `tag_counts` from Trakt's
public lists, while the app orders them by the counts of its own candidate pool, so the tags the app shows can differ.

## Update: title-level audit and specific reads

QA labelled the top 10 titles of the vibe row for 12 vibes (movies): P@10 0.55, 54 titles not fit. 35 of the 54 came
from the vibe being read too broadly through ONE tag at FIT or more: heist -> `crime` (a regression from the genre-word
mood merge), documentary -> `docudrama`, meditative -> `psychological-drama`, dreamy -> `surreal`, hopeful ->
`coming-of-age`. 19 came from noisy or conflicting title tags (a matching problem, next proposal), and a few from too
few candidates (Backend).

Fix: a broad genre word ("romance", "crime", "action", ...) still adds its mood's 3 strongest tags; a specific tag that
is also a mood word ("heist", "spy", "detective") adds its mood's related tags scaled to 0.45 x weight, below FIT, so a
title fits it only through the tag itself; broad genres (`BROAD_GENRES`) are never merged into another word. On main,
10 words broke that rule (heist, gangster, mafia -> crime; detective -> mystery; haunting, nightmare -> horror;
suspense -> thriller; magic -> fantasy; children -> family; cartoon -> animation); a test now checks every such word.
"documentary" has its own mood with `docudrama` at 0.4; the three broad mood tags are below FIT.

Two words name a broad genre in other words, so they keep it (`SAME_AS`): "children" keeps `family`, "cartoon" keeps
`animation` (QA's re-label found them at 0 and 4 titles without it).

**QA re-label on the first version (b104c11):** title P@10 0.55 -> 0.70 over the 12 vibes (heist 0.1 -> 1.0,
documentary 0.2 -> 1.0, dreamy 0.4 -> 0.75, hopeful 0.5 -> 0.5 with a new list, meditative 0.3 -> no matches, counted
0). Held-out v2 recall 0.575 -> 0.579, P@3 0.515 -> 0.520; v3 recall flat, P@3 0.583 -> 0.567, P@6 flat. "meditative"
now finds nothing in the movie pool: the tags that mean it (slice-of-life, iyashikei) are rare on movies, and the one
that matched (psychological-drama) brought crime dramas. An honest empty row instead of wrong titles; the open question
is for the noisy-tags proposal.

Dev set (secondary; its labels include broad genres such as `crime` for heists, which the title audit showed are
wrong): recall 0.791 -> 0.783, P@3 0.690 -> 0.683, P@6 0.441 -> 0.437.

## Update: formats and situations (proposal 03, QA class c)

20 hand-written lexicon entries (code, no data file, no loader; approved by the COO in that form): 7 formats (standup,
sketch, nature and wildlife documentaries, travel, concerts, cartoons for adults, dating shows) and 13 situations (date
night, rainy day, late night, lazy sunday and weekend, sleepover, family movie night, girls night, comfort watch,
background and bedtime, halloween night, summer, short episodes). Situations are judgement calls; weights keep broad
genres below FIT, and strong tags that would pull in unrelated families are kept below the spread threshold (wildlife
does not bring in `crime-documentary`, family movie night not `family-drama`). Known gap: "miniseries" and "limited
series" have no tag. Dev set has no such terms (unchanged).

**QA, main -> ddc7112.** Held-out v2: recall 0.570 -> 0.575, out-of-dictionary 0.50 -> 0.52, P@3 0.509 -> 0.515, P@6
0.342 -> 0.345 (÷k). QA's private format/situation/subject set: recall 0.510 -> 0.557 (situations 0.46 -> 0.61, formats
0.61 -> 0.63), P@3 0.517 -> 0.583, P@6 0.342 -> 0.379; no term worse anywhere. Blind review of the 20 entries: 19 ok, 0
wrong, 1 borderline ("late night" read only as thriller and horror). Fixed after the review: "late night" and
"midnight" also carry `talk-show` (0.5) and `stand-up-comedy` (0.4) for the late-night-TV meaning.

## Update: subject phrases (QA class b)

Short noun-plus-noun subject phrases often resolved to nothing when neither noun was a mood or tag word. Added 13
hand-written subject entries (sharks, animals and pets, racing and cars, cowboys, small town, con artists, ninjas,
royalty, the sea and islands, jail and prison breaks, weddings, cops, casinos); "story", "stories", "tale", "about", "based" are
filler ("based on a true story" no longer shows a dead "based" vibe); tag parts too generic to match alone ("post", "one", "man", "making", "eve", "based") are ignored. The dev set has
no subject-phrase terms, so it is unchanged (recall 0.791, P@3 0.690, P@6 0.441). **Held-out v2 (QA): recall 0.566 ->
0.570 (one more term resolved), P@3 0.509 flat, P@6 0.339 -> 0.342; precision over tags shown 0.521 -> 0.514.** The gain
is within one term, so most subject entries are not exercised by the held-out set. QA's blind check of the 13 entries
found 2 wrong (pets pulled in `animal-attack`; prison pulled in `women-s-prison`); both tags are removed, and
`women-s-prison` is no longer spread to from `prison`. On QA's new private subject and format set, subject recall went
0.39 -> 0.49 with precision up. The small dip in shown-precision is not
yet traced (either the filler words or the generic tag parts).

## Update: lexicon mood repair

Fixed on main's lexicon: "hopeful" led with sports and boxing, "meditative" with slow-burn-romance, "dreamy" with children
and family; each now has its own mood. Cozy, feel-good and calm lead with `slice-of-life`, not the niche `iyashikei`.
A genre tag that is also a mood word ("romance", "mystery", "action") adds its mood's 3 strongest tags
(`GENRE_MOOD_CAP`), on every path; an exact tag is always shown first ("documentary" before `docudrama`); `action`
keeps `action-comedy` in its top 6. 113 new mood words, mostly everyday ones (QA class a), plus war and anime moods.

`bin/vibe-eval` now reports P@3 and P@6 in the standard form (labelled tags among each vibe's first k, over k), so
showing more tags is not penalised as such. Dev set, main -> this change: recall 0.775 -> 0.791, precision (over tags
shown) 0.529 -> 0.533, P@3 0.671 -> 0.690, P@6 0.431 -> 0.441. Uncapped, the mood merge gave recall 0.803 but precision
0.509; capping at 4 gave 0.525, at 3 0.533, so 3 is the largest cap that keeps every precision measure at or above main.
**Held-out v2 (57 terms, QA), main -> this change: recall 0.535 -> 0.566, P@3 0.480 -> 0.509, P@6 0.322 -> 0.339,
zero-recall terms 8 -> 5.** Precision over tags shown: P@3 0.626 -> 0.632, P@6 0.541 -> 0.535 (a dip within noise at
57 terms). Deterministic across hash seeds. The uncapped first version scored recall 0.570 but precision 0.526 -> 0.507,
which failed the gate and led to the cap. Still open on held-out: terms with no lexicon entry and no close catalogue word
(5 at zero recall), short subject phrases, and situation and format requests.

## Synonym table: tried, not adopted (proposal 01)

Idea: map extra words to existing hand-written mood words with a small local embedding model (BAAI/bge-small-en-v1.5,
MIT, pinned, run offline at build time) and ship only a JSON table read with the standard library. Security cleared the
build; the PR (#15) was closed by COO decision. Why:

- **Precision failed twice.** QA's blind reviews found 6 of 59 entries wrong (10%), then 6 of 67 (9%), against a 5%
  limit; five of the six were the same entries both times.
- **The similarity score cannot separate good from bad.** Wrong entries scored as high as good ones ("optimistic" ->
  hopeful at 0.897), for two reasons: the nearest mood word is right but its mood carries tags the viewer does not want
  (hopeful -> sports and boxing), or the embedding picks a near-neighbour or antonym (nervous -> uneasy, which lands on
  horror). A higher threshold removes good entries as fast as bad ones.
- **Held-out unchanged: 0.535 -> 0.535.** The table mostly covered inflected or near forms of moods the lexicon already
  knew ("scariest", "spine-chilling"); none of QA's held-out terms used a table word. Situation and format words (class
  c) mostly did not map at all: they are closest to tags, not moods.
- **Bug found on the way:** a synonym of a word that is also an exact tag ("surreal") resolved to the whole mood instead
  of the tag. Moot now, but any future table must resolve exactly like the word it maps to.

What it exposed is kept: several hand-written moods carry the wrong tags ("hopeful" -> sports, "meditative" ->
slow-burn-romance first, "dreamy" -> children and family). That lexicon repair is the next piece of work. A table that
maps format words to tags (class c) would need a new schema and a Security review; it stays a proposal.

## Update: frequency tie-break and catalogue words (proposal 02, first part)

Equal-weight tags are ordered by how many catalogue titles carry them (then general before specific, then lexicon order),
and a word found in any candidate's title, tagline or overview is never typo-corrected. The evaluation now passes
`tag_counts` (tag -> titles in Trakt's public trending, popular, anticipated and box-office lists, 510 titles; no watch
history), close to how the app orders them (see the limits under the headline).

Dev set (secondary): recall 0.781 -> 0.775, precision 0.531 -> 0.529. Up: dark and gritty crime 0.50 -> 0.75, uplifting
sports 0.75 -> 1.00. Down: slow burn 1.00 -> 0.67, eerie but warm 0.40 -> 0.20, creepy kids 0.80 -> 0.60, all because
`haunting` or `neo-noir` (rare in the catalogue) left the top 6 for commoner tags. Neutral on recall; the gain is that the
first tags shown are the ones most titles carry. Held-out: QA re-baselines. Live check on the real cache, offline
(no network, no feedback file): "stone age" now reads as `coming-of-age` for "age" plus a keyword "stone" (before:
`stoner-comedy`); "scary" leads with `horror`. The `coming-of-age` match for "age" is the older tag-part rule, unchanged
here. Co-occurrence expansion (the second part of proposal 02) stays on hold.

## Update: typo tolerance and lexicon gaps (vibes.py only)

**Headline at the time: QA's held-out set, 18 terms** (20 minus the 2 disclosed to DS in a fix brief; QA scores it, DS never sees
the terms; PYTHONHASHSEED=0, and results no longer depend on the seed): recall **0.519 -> 0.574** (+0.055), precision
0.508 -> 0.541, resolved 16 -> 17 of 18, zero-recall terms 1 -> 1. The set is small: one term moves recall by about 0.05.
QA is rebuilding it with 50+ new terms after this PR, and from now on sends DS scores and failure classes only.

Other cuts of the same set, for reference:

| held-out set | recall before | recall after | precision after |
|---|---|---|---|
| **18 terms (headline)** | 0.519 | **0.574** | 0.541 |
| all 20 terms, including the 2 disclosed | 0.467 | 0.554 | 0.512 |
| 16 terms: also without 2 whose wording overlaps lexicon or tag names | 0.547 | 0.609 | n/a |

The first, difflib version of the typo pass scored 0.517 on all 20. Not moved on held-out: plurals and words outside any
dictionary. The dev-set gain below is much
larger because most of it comes from lexicon entries written for the dev terms themselves: lexicon growth, not
generalisation.

Dev set (secondary):

| group | terms | resolved | recall before | recall after | precision before | precision after |
|---|---|---|---|---|---|---|
| all | 42 | 30 -> **42** | 0.522 | **0.781** | 0.406 | 0.531 |
| mood | 10 | 10 -> 10 | 0.658 | 0.708 | 0.550 | 0.583 |
| phrase | 6 | 4 -> 6 | 0.569 | 0.792 | 0.500 | 0.611 |
| multi | 6 | 6 -> 6 | 0.750 | 0.792 | 0.311 | 0.325 |
| plural | 3 | 3 -> 3 | 0.778 | 0.778 | 0.722 | 0.722 |
| typo | 3 | 0 -> 3 | 0.000 | 0.778 | 0.000 | 0.333 |
| oov | 14 | 7 -> 14 | 0.364 | 0.825 | 0.323 | 0.550 |

What changed: (1) a word one typo from a lexicon or tag word is read as that word: Damerau-Levenshtein distance 1, same
first letter, an adjacent swap from 5 letters ("scray" -> scary), an added, dropped or changed letter only when the longer
word has 6+ ("horor" -> horror, "dramma" -> drama); words already understood are never changed, so "scarf", "silence",
"funy" and "xyzzy" stay. A first version used `difflib` ratio >= 0.84; QA showed it missed common typos of short words
("scray", "horrer", "comdey" score 0.80 to 0.83) and corrected real words ("silence" -> science). On a random 20,000 words
of 5 to 10 letters from the system dictionary, the distance-1 rule changes 76 (0.4%) vs 138 (0.7%) for difflib; most are
rare words ("beking" -> baking), a few are real misreads ("banner" -> banter, "stone" -> stoner, "slinging" -> singing); (2) "but" splits
vibes like "and"; (3) moods for pirates, cooking/baking, whimsical, unsettling, witty banter, cutthroat, revenge, friendship,
campy and "romantic comedy", plus "edge of your seat", "binge worthy" and "uplifting" (now inspiring, not cozy); (4) tags
that tie in weight keep the lexicon's order in the summary, so "scary" shows `horror` first, not `haunting`; (5) family
and tag-part lookups walk the vocabulary in sorted order. Before, they walked a set, so with the new tie-break the tags shown
(and recall: 0.773 or 0.781) depended on Python's hash seed; that is why QA and the team saw different numbers. A test now
runs the evaluation under six hash seeds and requires identical output.

**These numbers are optimistic.** The new entries were written while looking at this set's failures, so this set no longer
measures generalisation. QA's held-out set is the honest number (above; now v2, at the top). Still missing: "romantik comedie" reads "comedie" as "comedic" (both comedy), so the two words are not joined into
the "romantic comedy" phrase.

## Method

`tests/data/vibe_eval.json`: 42 hand-written terms with the Trakt tags a good answer should include (generic labels, no
watch history or ratings) and the catalogue's 267-tag vocabulary (names only; the file holds generic tag names, nothing from any watch history), so the evaluation needs no `cache/`.
Kinds: 10 moods, 6 phrases, 6 multi-vibes ("scary, funny"), 3 plurals, 3 typos, 14 terms outside or at the edge of the
lexicon. `bin/vibe-eval` runs `vibes.resolve_all` and compares what the UI shows (`vibes.summary`: top 6 tags per vibe)
with the labels. Recall = labelled tags shown / labelled tags. Precision = labelled tags shown / tags shown; it is low by
construction (labels list a few good tags, not every acceptable one), so use it to compare versions, not as a grade.
"Resolved" = every vibe in the term maps to at least one tag.

Caveat: the labels are one person's judgement. Several terms the brief expected to be outside the lexicon are inside it
("eerie", "warm", "melancholy", "bleak", "uplifting", "creepy", "kids", "sports" all have lexicon entries), so they are
labelled `oov` for the combination, not the word.

## Baseline (vibes.py at main, c5bd761)

| group | terms | resolved | recall | precision | zero recall |
|---|---|---|---|---|---|
| all | 42 | 30 | **0.522** | 0.406 | 9 |
| mood | 10 | 10 | 0.658 | 0.550 | 0 |
| phrase | 6 | 4 | 0.569 | 0.500 | 1 |
| multi | 6 | 6 | 0.750 | 0.311 | 0 |
| plural | 3 | 3 | 0.778 | 0.722 | 0 |
| typo | 3 | 0 | 0.000 | 0.000 | 3 |
| oov | 14 | 7 | 0.364 | 0.323 | 5 |

Terms that resolve to nothing (12): edge of your seat, binge worthy, sceary, thrillar, romantik comedie, eerie but warm,
whimsical, unsettling, pirates, witty banter, baking shows, cutthroat office politics.

Findings that need no model:
1. **Typos resolve to nothing** (3/3 fail). A `difflib.get_close_matches` pass over lexicon words and tags would fix them.
2. **"scary" shows `haunting` before `horror`.** Many tags tie at weight 1 and `summary` breaks ties by hyphen count and
   then alphabet, so the UI's first tag is not the obvious one and the top 6 hide `supernatural-horror`,
   `psychological-horror`, `haunted-house` (scary recall 0.25). Breaking ties by how many catalogue titles carry the tag
   would put `horror` first and show the families people expect.
3. **Missing lexicon entries**: edge of the seat, binge worthy (the word "worthy" splits the vibe), pirates, baking,
   whimsical, unsettling, witty banter. Each is a one-line `_m(...)` entry.
4. **Some resolved terms are noisy**: "uplifting sports" pulls in cozy tags (christmas, holiday), "creepy kids" adds
   `children`, "found family" matches `found-footage`.

The unit test (`tests/test_vibe_eval.py`) holds overall recall at 0.50 or more (baseline 0.522); raise the floor as
`vibes.py` improves.

## Laya

Setup: Laya English checkpoint (421M), Apple GPU (mps), one `choice` question over 10 genre families (horror, comedy,
sad-drama, romance, crime-thriller, sci-fi, fantasy, action-adventure, family-cozy, real-world). Right = top choice is a
family of a labelled tag. `bin/vibe-eval-laya` has the mapping and criteria. Single run each; Laya is deterministic for a
given input but the labels are my judgement, and 12 terms is a small sample.

| input to Laya | all 42 top-1 | lexicon-unresolved (12) top-1 | mean p when right / wrong |
|---|---|---|---|
| bare term ("whimsical") | 16/42 (38%) | 4/12 | 0.39 / 0.22 |
| wrapped ("I want to watch something whimsical") | **28/42 (67%)** | **7/12 (58%)** | 0.71 / 0.38 |

The wrapped prompt is the fair number; the bare term is biased towards "comedy". On the unresolved 12 it got right: sceary,
romantik comedie, eerie but warm, whimsical, unsettling, witty banter, cutthroat office politics. It got wrong: edge of
your seat (horror), binge worthy (fantasy), thrillar (fantasy, p 0.71), pirates (fantasy), baking shows (comedy). Where it
and the lexicon both answer, it is right on 21/30; it is not better than the lexicon on known terms, so it is only useful
as a fallback. Probability separates right from wrong on average (0.71 vs 0.38) but not per item: p 0.71 was a wrong answer.

Cost:

| | mps | cpu |
|---|---|---|
| cold start (import + load + first call) | 5 to 10 s (5.5 s here, 9.1 s measured by QA, 10 s on a fresh process) | about 5 s |
| warm call | median 51 ms, max 282 ms | median 140 ms |
| peak memory (resident) | 1.6 to 3.1 GB (3.1 GB here, 1.6 GB measured by QA; torch included) | about 3.1 GB |

The earlier "2 s per call" probe is explained by loading: warm calls are 50 to 140 ms.

Limits that matter for Recom: it returns a family, not tags, so every answer still needs a hand-written family -> weighted
tags table; the 11+ option cut-off for calibrated choice means one question cannot cover our 267 tags; it needs
`/opt/anaconda3` and torch, which the local-first stdlib server must not depend on.

## Options

| option | verdict |
|---|---|
| A. Request time, in the server | No. 1.6 to 3 GB and a 5 to 10 s first request for one fallback that is right about half the time and confidently wrong on typos. |
| B. Request time, separate optional helper with a disk cache | Only if A-less fixes leave real misses. Design below. |
| C. Build time: Laya proposes lexicon entries, a human reviews | Conditional go. No runtime cost, no new dependency, the lexicon stays the single reviewed source of truth. |
| D. Deterministic fixes first (typos, ties, 7 entries) | Do now. Expected to lift recall from 0.52 towards 0.65 on this set without any model (estimate, not measured). |

### If B is wanted later (off by default)

- Off unless `RECOM_LAYA=1` (also needs `RECOM_LAYA_PYTHON=/opt/anaconda3/bin/python3`). `server.py` and `vibes.py` never import
  `laya`; they call a subprocess helper (`bin/vibe-laya`, reads one JSON line, returns family and probability).
- Only for a vibe that `resolve` could not turn into tags, after the typo pass. Result is cached on disk in
  `cache/vibe_laya.json` (private, git-ignored, keyed by the normalised vibe), so each phrase is paid for once.
- Never blocks a request: a 3 s timeout, and the first miss answers with the keyword fallback while the helper warms; the
  next request finds the cached answer. The helper process exits after 60 s idle so the memory is not held.
- Family -> tags uses weight 0.5 (same as `KEYWORD_HIT`), accepted only at p >= 0.6, and the UI labels it "guessed", so the
  honest "nothing fits" message stays for low confidence.
- Acceptance gate: it must raise `bin/vibe-eval` recall on the unresolved set without lowering the resolved set, measured
  with `--min-recall`.

### If C (build time)

A dev-only script reads a list of phrases (typed by hand or opted-in from a local log; the app does not log vibe text
today and should not start without the CEO's say), asks Laya for the family, and prints candidate `_m(...)` lines with the
family's tags for review. Nothing is written automatically.

## Not verified

- Labels are single-annotator; no inter-rater check. 42 terms, 12 unresolved: differences of one or two terms are noise.
- Laya was run once per setting; no seed or prompt sweep beyond the two input forms. A longer criteria text or two-stage
  (family, then tag) question might do better; not tried.
- Memory is peak resident size from `getrusage` for the whole process, measured on one Mac.
- The estimate for option D is a projection, not a measurement.
- The `laya` MCP server was not used; the Python API was called directly.
