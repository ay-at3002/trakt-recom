# Recom: low-level design

Companion to [ARCHITECTURE.md](ARCHITECTURE.md). That file says what and why; this one says how, module by
module, with the data structures, algorithms, concurrency rules and failure handling as built. Version 0.10.0
(`VERSION`). Everything here was read from the code. Numbers that were measured earlier and not re-run are labelled so;
anything that could not be checked is marked UNVERIFIED.

## 1. Module map

| File | Responsibility | Depends on |
|---|---|---|
| `trakt.py` | HTTP client, 429 retry, pagination, OAuth PKCE, token storage and refresh | `feedback.write_private` |
| `engine.py` | tiered sync, taste profile, scoring, rows, leak guard, search, evaluation, insights | `trakt`, `feedback` |
| `feedback.py` | local feedback store, schema policy, `write_private` (atomic 0600 writes) | stdlib |
| `server.py` | static files, JSON API, request validation, CSP, background refresher | `engine`, `feedback`, `trakt` |
| `static/index.html` | the single page: markup, Alpine bindings, two inline scripts (pre-paint setup, boot check) | the API |
| `static/app.js` | the Alpine component `app()` (state, loading, search, feedback, dialogs) | the API |
| `static/directives.js` | Alpine directives `x-reveal`, `x-inview`, `x-countup`; sets `window.__recomDirectives` | Alpine |
| `static/charts.js` | pure SVG string builders `Charts.radar`, `donut`, `ring`, `activity` | none |
| `static/tokens.css`, `fonts.css`, `style.css` | design tokens (both themes), self-hosted font faces, component styles | none |
| `static/alpine.min.js`, `figtree-latin.woff2`, `figtree-latin-ext.woff2`, `favicon.svg` | vendored Alpine.js 3.14.1 and Figtree; icon | none |
| `static/notices.txt` | third-party licence notices (linked from the About dialog) | none |
| `bin/recom`, `bin/check` | run and back up the app; pre-commit checks | none |
| `VERSION`, `CHANGELOG.md` | version string (also sent in the Trakt `User-Agent`) and its history | none |
| `tests/` | offline tests (section 10) | the modules above |

Runtime files, all gitignored: `.env` (client id), `tokens.json` (0600), `feedback.json`, `feedback.json.v<N>.bak`
(only after a migration), `cache/<kind>.json` (directory 0700, files 0600), `.run/` (pid file and log, created by `bin/recom`),
and `*.tmp` leftovers from an interrupted write.

## 2. Data structures

### 2.1 Cache state (one per kind, in `engine._cache[kind]` and `cache/<kind>.json`)

```
{ watched:  [ {plays, last_watched_at, show|movie: Item} ... ]      # /sync/watched/{kind}?extended=full, paged
  ratings:  [ {rating, rated_at, show|movie: Item} ... ]            # /sync/ratings/{kind}?extended=full
  watchlist:    [Item]        # /sync/watchlist (user tier, optional fetch)
  hidden_trakt: [Item]        # /users/hidden/recommendations: titles hidden on Trakt itself (user tier, optional fetch)
  recs:     [Item]            # /recommendations/{kind}?limit=100&ignore_collected=true
  trending: [Item]            # unwrapped from {watchers, show|movie}
  popular:  [Item]
  anticipated: [Item]         # /{kind}/anticipated?limit=50 (catalog tier, optional fetch)
  boxoffice:   [Item]         # /movies/boxoffice, movies only (catalog tier, optional fetch)
  related:  [ [seedItem, seedRating|null, [Item]] ... ]             # up to 6 seeds, 20 related each
  people:   [ {rating, rated_at, cast:[{id,name,slug}]} ... ]       # first 6 cast of up to 40 top-rated titles
  credits:  { "<person id>": [SlimItem] }                           # filmographies of top actors, votes >= 100
  fill:     { "<tag slug>": {at, items: [SlimItem]} }               # optional; thin-vibe candidates (4.3b), <= 40 tags, <= 50 items each
  sig, user_at, catalog_at, derived_at, seed_ids, checked, verified,
  version (STATE_VERSION = 3; a cache with another version is discarded), user_slug (from /users/settings) }
```

`Item` is Trakt's `extended=full,images` object. `SlimItem` keeps only `ids, title, year, genres, subgenres, rating, votes,
overview, tagline, runtime, language` and `images{poster, fanart, logo}` (one entry each). After a disk reload the tuples in
`related` are lists; code unpacks them positionally, so both forms work.

`sig` is the activity watermark (2.6). `verified` and `checked` are set only when a whole `sync()` finishes; a tier that
succeeded earlier in a failed sync is published by `_commit` without them (see 4.1).

### 2.2 Identity keys

`_keys(item)` returns a set of strings: `trakt:<id>`, `imdb:<id>`, `tmdb:<id>`, `tvdb:<id>` and
`title:<alphanumeric lowercase title>|<year>`. Two items are "the same title" if the sets intersect.

### 2.3 Feedback file (`feedback.py`)

```
{ "version": 1,
  "shows":  { "<trakt id>": {action: like|dislike|seen, tags:[...], title, at: epoch seconds} },
  "movies": { ... } }
```
- `clear` deletes the entry. A new id beyond `MAX_PER_KIND = 5000` raises `CapExceeded` (HTTP 409); updates and clears still work.
- Writes are atomic: a fresh `0600` temporary file created with `O_EXCL`, then `os.replace`, under one process-wide lock.
- A file without `version` is version 1 and gains the key on the next write. Unknown top-level keys are kept.
- `_load()` validates before anything is used: not JSON, not an object, a non-integer or `< 1` version, a version newer than
  `SCHEMA_VERSION`, a kind section that is not an object, or any entry that is not `{action in ACTIONS, tags: list, title: str,
  at: number, numeric id}` raises `SchemaError`. Nothing is written in that case.
- `SCHEMA_VERSION` rises only together with a function in `MIGRATIONS`. Migrations run in memory on every read; before the first
  write after a migration the old file is copied to `feedback.json.v<old>.bak` (0600).
- `signature()` is `(VERSION, mtime_ns, size)`: it changes on every write, hand edit or restored backup and is part of every memo key.

### 2.4 Profile (returned by `build_profile`)

`{affinity: {tag: float in [-1,1]}, exposure: {tag: float}, seen_keys: set, genres: set, subs: set, entries: dict}`.

### 2.5 Process-wide state

| Name | Holds | Bound |
|---|---|---|
| `engine._cache` | the synced state per kind | one per kind |
| `engine._memo` | three tables `profile`, `recs`, `score`; an entry is valid only while its stored state object is the current one (identity check) | 8 entries per table, oldest evicted |
| `engine._eval_cache` | `(sig, holdout result)` per kind | one per kind, replaced when the watermark moves |
| `engine._search_cache` | normalised query to `(time, raw rows)` | 200 entries, 300 s |
| `engine._last_forced` | time of the last completed forced resync per kind | one per kind |
| `trakt._pending` | OAuth `state` to `(PKCE verifier, created)` | 20 entries, 600 s |

### 2.6 Activity watermark

`/sync/last_activities`, reduced to a JSON string of `(watched_at, rated_at, watchlisted_at)` for `movies` (movies) or
`episodes` and `shows` (shows). It changes whenever you watch, rate or watchlist something of that kind.

## 3. `trakt.py`

- `call(path, body, token, timeout=30)` returns `(headers, json)`. It sends `trakt-api-key`, `trakt-api-version: 2`,
  `User-Agent: trakt-recom/<VERSION>` (`VERSION` file; `0.0.0` plus a stderr warning if the file is unreadable) and `Authorization`
  when a token is given. `request()` drops the headers. The client id is read from `.env` on every call, so editing it needs no
  restart. A missing `.env` raises `FileNotFoundError` (HTTP 500 `server not configured`); a `.env` without the key raises
  `RuntimeError` (HTTP 500 `internal error`).
- **429.** One retry: `call` sleeps `Retry-After` (1 s if missing or unparseable, never more than `RETRY_AFTER_CAP = 5` s, so a
  sync lock is not held long) and tries once more. A second 429 is raised to the caller. The sleep goes through the `_sleep` seam
  so tests do not wait. Never exercised against a real 429.
- `paged(path, token, limit=250)` fetches page 1, reads `X-Pagination-Page-Count`, then fetches pages 2..N concurrently (up to
  6 workers) and concatenates in order.
- **PKCE.** `login_url()` makes a 64-byte URL-safe verifier, challenge `base64url(sha256(verifier))` with method `S256`, a random
  `state`, stores `state -> (verifier, now)` under `_pending_lock` and returns the authorize URL. Expired entries (older than 600 s)
  are dropped first; at 20 pending logins the oldest is evicted. `finish_login(code, state)` pops the verifier (an unknown or expired
  state raises `NotLoggedIn`), posts to `/oauth/token` (`grant_type=authorization_code`, `code_verifier`, `client_id`,
  `redirect_uri`, no client secret, 10 s timeout) and saves the token JSON through `write_private` (0600) under `_token_lock`.
- **`access_token()`** runs under `_token_lock` and re-reads `tokens.json` inside the lock, so a second thread sees the first
  thread's refresh. When `now > created_at + expires_in - 3600` (less than an hour left) it refreshes with `grant_type=refresh_token`
  (10 s timeout, because `/api/status` takes the same lock) and saves the new JSON. Outcomes:

| Situation | Raises | HTTP |
|---|---|---|
| no `tokens.json`, or it is unreadable or lacks a required key | `NotLoggedIn` | 401 `login` |
| refresh answered 400 or 401 (token revoked or already used) | `NotLoggedIn` | 401 `login` |
| refresh answered another HTTP error, timed out, network error, bad JSON | `TransientError` | 503, or `/api/status` `{loggedIn: true, transient: true}` |

- Token facts. Trakt access tokens last 7 days (`expires_in` 604800), observed in a live test recorded in
  `docs/product/RELEASE_READINESS.md` (G6) and not re-run for this document, so a refresh happens about weekly. A refresh returns a
  new access token and a new refresh token and the old refresh token stops working, which is why refreshing is serialised by the lock.

## 4. `engine.py`

### 4.1 `sync(kind, force=False)`

```
with lock[kind]:                                      # shows and movies sync concurrently
  s = dict(cache[kind] or disk[kind] or {})           # copy-on-write; a state with another STATE_VERSION becomes {}
  force = False if the last forced resync of this kind finished less than 30 s ago
  sig = last_activities signature, taken before any fetch
  if force or sig != s.sig or age(user) > 6 h:        # 4 parallel fetches
        watched (paged) and ratings are required; watchlist and hidden_trakt are optional (None on failure = keep the old list)
        _commit(kind, s, disk=True)                   # publish and write the cache now
  if force or age(catalog) > 30 min:                  # 5 parallel fetches
        recs, trending, popular required; anticipated and (movies) boxoffice optional (empty on failure)
        _commit(kind, s)
  seeds = 6 most recent ratings >= 8, topped up with the most recent watches
  if force or seed ids changed or age(derived) > 24 h:
        related (up to 6 calls), cast of the 40 most recent ratings >= 8 (8 workers, a failed call gives no cast),
        credits: filmographies of the top 3 actors at each of the 5 memory settings (6 workers)
  if no user_slug: fetch /users/settings (failure ignored)
  if nothing was refetched and the cached object is verified: keep that same object (memos stay valid), update checked
  else: s.version, s.checked, s.verified = STATE_VERSION, now, true; cache[kind] = s; write the cache file if dirty
```

The signature is read before fetching, so a change that lands mid-fetch is caught on the next poll. `_commit` publishes a tier as
soon as it succeeds, so a later tier failing does not throw it away and the next poll does not refetch the whole history.
`load(kind, refresh, fresh)` returns the cached state without any network call when it is `verified` and neither flag is set;
otherwise it calls `sync` (`refresh` forces, `fresh` only re-checks the watermark).

Tier TTLs (`TTL`): user 6 h (a safety net, the watermark drives it), catalog 30 min, derived 24 h. `POLL_SECONDS = 60`.

### 4.2 `build_profile(watched, ratings, key, halflife_days, fb, now, residual)`

1. `entries[trakt id] = (item, signal, when)`.
   - Watched: signal `0.3` (`0.4` if `plays > 1`), when `last_watched_at`.
   - Rated (overrides a watch of the same id): signal `(r - 5.5) / 4.5`, or with `residual` and a known community rating `c`, `(r - c) / 1.5`; clamped to [-1, 1]; when `rated_at`.
2. Feedback entries are appended: like `+0.8`, dislike `-0.8`, seen `+0.3`, with their `tags` and the feedback time.
3. For each signal, `d = 0.5 ** (age_days / halflife)`; for each tag of the item `num[t] += d * s`, `den[t] += d`.
4. `affinity[t] = num[t] / (den[t] + 1)`. The `+1` pseudo-count shrinks thin evidence toward zero.
5. `seen_keys` is the union of `_keys` over every watched or rated item.

Memory settings (`MEMORY`): 30, 90, 365, 1095 and 36500 days. Cost is O(titles x tags per title); about 1,600 titles, tens of ms
(measured earlier, not re-run).

### 4.3 `recommend(kind, halflife_days, vibe_text, vibe_chips, refresh, fresh, include_pool)`

1. `data = load(...)`. The result is memoised on `(kind, halflife, vibe, chips, feedback.signature(), feedback path)` against the
   identity of `data`; the memo is skipped for `include_pool` and for a degraded answer (step 2).
2. `fb = _feedback(kind)`: if `feedback.json` is corrupt, non-object or newer, reads continue **without feedback** and the response
   carries `metrics.feedback_error` (the `SchemaError` text plus a hint to restore a backup). A warning goes to stderr. Writes still
   fail loudly (section 5).
3. `prof` (absolute) drives rows, reasons and the dashboard. `score_aff` is the residual profile if `evaluate(kind)["profile_target"]
   == "residual"`, else the absolute profile.
4. **Gate** `allowed(item)`: reject if the trakt id is in `hidden_ids` (dislike or seen feedback) or `_keys(item)` intersects
   `seen_keys` (watched or rated) or `blocked_keys` (hidden on Trakt).
5. **Pool.** Candidates from `recs` (flag `in_recs`), `related` (flag with seed title and rating), `trending`, `popular`,
   `watchlist`, `anticipated` and `boxoffice` (each with its flag); each passes the gate and is merged by trakt id.
6. **Score** per candidate, weights renormalised over the active components:

```
affinity01 = (mean over item tags of score_aff[tag] + 1) / 2            (0.5 when the item has no tags)
bayes      = (votes * rating + 300 * 6.8) / (votes + 300)
quality    = clamp((bayes - 5) / 5, 0, 1)
source     = 0.5 * in_recs + 0.5 * has_related
vibe       = mean over vibes of the best match of the title (section 4.3a)   (only when a vibe is set)
feedback   = (tanh(2 * sum(signal_i * decay_i * Jaccard(tags, tags_i))) + 1) / 2   (only when feedback exists)
score      = (0.25 affinity01 + 0.40 quality + 0.15 source + 0.25 vibe + 0.20 feedback) / sum(active weights)
```
   `item["score"]` is `round(score * 100)`. The vibe term is described in section 4.3a.
7. **Breakdown.** `item["breakdown"]` holds integer percentage shares of five weighted terms, summed to exactly 100 by largest
   remainder (all zero if the terms sum to zero), plus a `labels` object with one plain-language line per term. The terms are
   `consensus = 0.40 quality`, `taste = 0.25 affinity01`, `source = 0.15 source`, `vibe = 0.25 vibe` (0 when no vibe is set) and
   `feedback`. **The feedback term is not the one added into the score**: it is `0.20 * (feedback - 0.5)` and only when `feedback > 0.5`,
   so only a pull up counts as a reason; a pull down or a neutral 0.5 reads 0. The other four terms are the scorer's own. The shares
   are therefore the share of the score's reasons, and the code comment that calls them "the very terms summed into `total`" is
   inexact for feedback.
8. **Reasons** (`why`, in order): "Fits your taste for <top 2 positive tags>", "Close to <title>, which you liked" (feedback Jaccard
   >= 0.25 and a positive signal), "Similar to <seed> (you rated it N)", "Trakt recommends it for you", "Vibe match N%" (one vibe) or "Fits your vibe: a, b" (several vibes; the ones the title fits), then
   "In theaters now" or "Among the most anticipated"; "On your Trakt watchlist" is inserted first.
9. **Rows.** `row(id, title, subtitle, strategy, candidates, n)` takes the first `n` candidates not already `used`, requires at least
   4 (except `top`), and marks them used, so no title appears twice. The vibe row is the candidates that fit at least one vibe, those
   fitting more vibes first, then by vibe score, then by score (section 4.3a). Order on screen: vibe (only when a vibe is live), top (12), watchlist, because x2 (seeds that carry a
   rating), genre x3 (strongest absolute-affinity genres above 0.15 that you have seen), actor x3 (from prefetched credits, passing
   the gate), subgenre x2, trending, most anticipated, in theaters (movies only), hidden gems (rating >= 7.5, votes < 2000,
   affinity01 >= 0.55). Rows hold 20 items except top.
10. **Leak guard.** `_guard_identities(data, fb)` rebuilds, from the raw state, every identity key of every watched or rated item
    (all external ids and title plus year), every Trakt-hidden item, and every feedback hide id. It shares no variable with the gate.
    `leaks(candidate)` is applied to the whole scored list and again inside `row()`, so rows built from separately scored actor
    credits are covered. A drop is logged once per title to stderr (`WARNING leak guard dropped ...`) and counted in
    `metrics.leaks_dropped` (expected 0).
11. **Trim.** Only the first row keeps `fanart`, `logo` and the 240-character overview; later rows get `fanart` and `logo` set to
    `null` and the overview cut to 120 characters. Internal keys (leading `_`) are removed by `_public`.
12. **Metrics.** `leaks_dropped`, `feedback_error` (string or null), `pool_size` (candidates after the guard), `rows`, `titles_shown`,
    diversity (mean over pairs of top picks of `1 - Jaccard(tags)`), coverage (share of the ten strongest positive tags that appear in
    any shown item), novelty (mean `1 - min(log10(votes+1)/5, 1)`), and feedback counts per action.
13. The response also has `profile_url`, `profile` (`loved` top 8, `disliked` bottom 3, `watched`, `rated`), `chips` (24 most common
    tags in the scored pool) and `hidden` (feedback hides, newest first).

### 4.3b Thin-vibe fill (`engine._fill_*`)

The normal pool has only what Trakt recommends, relates, trends and lists as popular (the first 100 of about 750), so some vibes
("zombies", "talk show", "christmas") match under 20 titles. A vibe with fewer than `FILL_MIN = 20` fits asks for its up to
`FILL_TAGS_PER_VIBE = 3` strongest tags (weight >= `FIT`, shaped like a slug, and either in `vibes.KNOWN_TAGS` or on a pool title).

- **Fetch path.** `_want_fill` queues the tags it has no fresh fill for (24 h `FILL_TTL`; a failed tag waits `FILL_RETRY` = 5 min)
  and starts one daemon worker per kind (`_start_fill`, a test seam). `fill_pending` takes `_locks[kind]`, fetches at most
  `FILL_PER_RUN = 6` tags (3 at a time) with `trakt.request("/{kind}/played/all?{genres|subgenres}={tag}&limit=100&extended=full,images")`
  and no token, keeps titles with 100 or more votes, slims them (`_SLIM` plus one image each) to `FILL_ITEMS = 50`, stores them in
  `state["fill"][tag]`, evicts least recently used tags beyond `FILL_MAX_TAGS = 40`, and `_commit`s (new state object, so the memo
  is replaced and the disk cache written). A tag that returns nothing is stored empty (negative cache); a failed fetch keeps the
  old fill. Tags are validated against `TAG_SLUG`; `genres=` is used for slugs in `TRAKT_GENRES`, else `subgenres=`.
- **Use.** `recommend` adds cached fill items of the thin vibes' tags **only through `add()`**, so they pass the gate; the leak guard
  covers them as any candidate. A fill item is offered to `add()` only if `_fill_fits` holds for a thin vibe: it carries the vibe's
  top tag (strongest tag at `FIT` or more) and, when the vibe has two or more tags at `FIT` or more, at least one more of those. A vibe
  with a single fit tag ("zombies", "medical", "heist") has no second-tag check. Fill-only titles are remembered (`fill_ids`); when the base pool already had
  `MIN_ROW` or more fits for every vibe a title fits, the vibe row lists it after the pool titles (`_late`), and otherwise ties are
  broken by how many of the vibes' tags a title carries (`_overlap`); both terms are 0 when no fill title is in the pool, so every other
  answer is unchanged. A vibe whose top tag is in `FILL_SKIP` (`talk-show`, `musical`, `medical-drama`) is never filled; it keeps its pool titles or shows an empty state. A fetched row needs an `ids.trakt`, a `str` slug matching
  `[a-z0-9-]+` and a numeric `votes` of at least 100, else it is skipped. `fill_pending` takes at most `FILL_BUDGET` = 30 requests per
  `FILL_WINDOW` = 10 minutes (the rest back off like failures) and, in a `finally`, removes every attempted tag from the queue and
  stamps those not stored as failed. If the pool grew, only the per-vibe fit counts are recomputed; the vibes are not re-resolved, so fill titles' words and tags cannot change how the typed text is read (typo keep-words, segmentation, tag order). `filling: true` is on the response only while
  a wanted tag is still unfetched (the key is absent otherwise, so a response with no fill need is byte-identical to before).
- **Bounds.** The size caps follow docs/product/COMPLIANCE.md ("do not grow the cache into a browsable catalog").

### 4.3a Vibe understanding (`vibes.py`)

Constants: `FIT = 0.5` (a title fits a vibe at this weight or more), `KEYWORD_HIT = 0.5`, `FAMILY = 0.9`, `PART = 0.7`, `MAX_VIBES = 6`.

1. **Split.** `split_vibes(text, chips, known)` lower-cases the text, first joins spans that spell a known tag containing "and"
   ("sword and sorcery" -> `sword-and-sorcery`; `known` defaults to the lexicon's tags, `resolve_all` passes the vocabulary), splits
   it on `,` `;` `/` `+` `|` and the standalone word "and". When the text contains none of those separators it is segmented
   instead (`_segment`): scanning left to right, the longest run of up to 4 words that is an exact tag (`known`) or a lexicon
   phrase becomes one unit ("feel good", "dark comedy", "mind bending"), else a single word that resolves (tag, lexicon,
   singular form or tag part) becomes a unit; filler is dropped and the remaining words form ONE keyword vibe placed last.
   Text with explicit separators is not re-segmented. Then the chips are appended; empty parts and duplicates are dropped and the list is cut to 6 (text first, so chips are dropped first).
2. **Vocabulary.** `resolve_all(text, chips, vocab)` uses the tags present in the candidate pool plus every tag named in the lexicon,
   so a known tag resolves even when no candidate carries it (the summary then reports 0 matches).
3. **Resolve** one vibe into `{text, tags: {tag: weight}, keywords}`, first match wins:
   1. the vibe with spaces turned to hyphens is a tag ("dark comedy"): that tag at weight 1;
   2. the hyphenated vibe is in `LEXICON` (a mood word such as "scary" or "feel-good"): the mood's tag weights and keywords;
   3. otherwise word by word (stop words dropped): an adjacent pair that is a tag or a mood ("feel good", "true story") is taken as a
      phrase; a single word is tried as is and in every singular reading (`_singulars`: "-ies" gives both "-y" and "-ie") against tags (weight 1) and the lexicon; if neither
      matches, tags that contain it as one hyphen part get `PART` ("robot" -> `giant-robot`); if still nothing, a word of 3 or more
      letters becomes a keyword.
4. **Family expansion.** A resolved tag with weight >= 0.8 and no hyphen adds every catalogue tag that contains it as a part
   (`horror` -> `folk-horror`, `body-horror`) at `weight * FAMILY`. Weaker tags do not spread, so "sad" (`drama` 0.4) does not pull
   in every `*-drama`. Lexicon rule: a broad genre (drama, comedy, crime, ...) sits below `FIT` unless it is the mood itself
   (`tests/test_vibes.py` keeps every mood under about 40% of a realistic pool).
5. **Score.** `score(item_tags, text_words, resolved)` = mean over vibes of the best weight among the title's tags; if that best is
   below `KEYWORD_HIT` and any keyword of the vibe is among the words of the title, tagline and overview (`words()` singularises),
   the best becomes `KEYWORD_HIT` (`words()` returns every singular reading, so "zombies" yields `zombie`). `None` when there are no vibes.
   Only *live* vibes (at least one candidate fits, score >= `FIT`) enter the mean and the weight denominator, so "xyzzy" changes no score. The engine also records, per title, which vibes it fits
   (per-vibe score >= `FIT`).
6. **Row rule.** The vibe row holds only titles that fit at least one vibe, ordered by number of vibes fitted, then vibe score, then
   score; it follows the usual row rule (not already used by an earlier row, at least 4). With no fitting title there is no row,
   not a padded one. The vibe row is built before the top picks (so they cannot drain it) and is also shown first, so the hero is
   the best vibe match; with no live vibe the order is unchanged (top picks first). A vibe is *live* when at least one candidate
   fits it (per-vibe score >= `FIT`, the same threshold as `matches`); only live vibes weigh on the score.
7. **API field.** `vibes.summary(resolved, matches)` gives `vibe: [{text, tags, keywords, matches}]` in vibe order: `tags` are the
   six strongest (unhyphenated before hyphenated at equal weight, then alphabetical), `keywords` the first four, `matches` the
   number of unseen scored titles that fit that vibe. The list is `[]` when no vibe is set.

### 4.4 `evaluate(kind)` (cached per activity signature, one computation per kind at a time)

1. Sort ratings by `rated_at`; train = oldest 80%, test = newest 20%. Skip if the test set has fewer than 20 titles.
2. `cutoff` = first test `rated_at`. Training watches are those before the cutoff and not in the test set (no leakage).
3. `consensus` = z-scored community rating of test titles. Positives are user ratings >= 8, negatives <= 6.
4. For each memory setting and each variant (absolute, residual): build the profile as of `cutoff`; `personal` = z-scored mean tag
   affinity of each test title. Report `auc` (personal alone, positives vs negatives), `resid_corr` (Spearman of personal vs
   `user rating - community rating`), and the best `alpha` in 0..1 (step 0.1) for `alpha * consensus + (1 - alpha) * personal` with its `blend_auc`.
5. `baseline` is the AUC of consensus alone. `best_alpha` is the 1-year setting's alpha for the chosen target.
6. **Gates.** `profile_target = residual` only if the test set has at least 50 titles and the mean residual-variant `resid_corr` beats
   the absolute variant's by at least 0.05. `best` memory is reported only when the test set is not `low_confidence` and the top setting
   beats the runner-up on `resid_corr` by at least `1.5 / sqrt(holdout)`. `low_confidence` is true when positives or negatives number under 30.

`_auc` returns `None` below 10 positives or negatives; ties count one half. A per-kind lock makes concurrent first requests compute it once.

### 4.5 Search: `engine.search(query, halflife_days)`

- `_search_rows` calls `GET /search/movie,show?query=<quoted>&extended=full,images&limit=8`. The normalised query (lower-cased,
  whitespace collapsed) keys a 300 s cache of at most 200 entries (oldest evicted). Upstream calls are limited to 2 at once
  (semaphore) and are spaced at least 0.15 s apart.
- Rows whose `type` is not `show` or `movie` are skipped. Each result carries `id`, `type`, `title`, `year`, `poster`, `rating`, `url`, `seen`,
  `fit`, and (decision D25, for the title details dialog) `kind`, `overview` (240 characters), `tagline`, `tags` (genres plus subgenres),
  `genres`, `runtime`, `votes`, `fanart`, `logo`, `feedback` (your action on it, or null) and `breakdown`. For each kind present in the results, the context is built once: the
  profile at the chosen memory, the Trakt-hidden keys, the feedback hides, and the scorer.
- `seen` is true when the title's keys meet your seen keys or Trakt hides, or its id is a feedback hide. `fit` and `breakdown` come from the
  rows' own scorer (`recommend(kind, halflife)` is memoised and registers it; the memo holds the full scored dict, of which search uses
  `score` and `breakdown`) once that kind's state is `verified`; with no scorer it falls back to
  `(0.25 affinity + 0.40 quality) / 0.65` and `breakdown` is `null`. Both are `None` when the kind has no cached state yet. When the holdout selected the residual
  profile, `fit` uses it. This is an explicit, interactive call, so unlike the rows it does use the network.

### 4.6 `insights(kind, halflife_days)`

Computes the profile statistics (rating histogram, top genres (10) and subgenres (8) with exposure, decades, top 5 languages,
recurring actors (6), 18 months of activity, crowd gap and agreement within one point), calls `recommend` for the health metrics,
`evaluate` for quality, and reports three freshness tiers with their fetch times, TTLs and drivers, the last check time, `POLL_SECONDS`
and the server's `now`.

## 5. `server.py`

`ThreadingHTTPServer(("localhost", 5173), Handler)`. The standard library's default address family is IPv4, so the socket is on
127.0.0.1 only (`http.server.HTTPServer.address_family` was read as `AF_INET`); a browser asking for `[::1]` gets connection refused
and never reaches the Host check. Request logging is silenced. Each connection has a 10 s timeout (`Handler.timeout`).

### 5.1 Routes

| Route | Behaviour |
|---|---|
| `GET /` | `index.html` |
| `GET /static/<name>` | `name` must match `[\w][\w.-]*` (no slash, no leading dot), have a suffix in `.html .css .js .svg .woff2 .txt` and exist in `static/`; otherwise 404 |
| `GET /favicon.ico`, `/favicon.svg` | `favicon.svg` |
| `GET /login` | 403 if `Sec-Fetch-Site` is present and not `same-origin` or `none`; else 302 to `trakt.tv/oauth/authorize` |
| `GET /callback` | `code` missing, unknown or expired `state`, or a failed exchange: 400 with the styled "Login failed" HTML page, never JSON; success: 302 to `/` |
| `GET /api/status` | `{loggedIn}`; `{loggedIn: true, transient: true}` when Trakt could not be reached during a refresh |
| `GET /api/recs` | `kind`, `halflife`, `vibe` (200 characters), `chips` (comma list, first 10), `fresh=1`, `refresh=1` |
| `GET /api/insights` | `kind`, `halflife` |
| `GET /api/search` | `q` (trimmed, 60 characters; under 2 returns `{results: []}` with no Trakt call), `halflife` |
| `POST /api/feedback` | JSON `{kind, id, action, tags, title}`; see 5.3 |

`kind` defaults to `shows` and must be `shows` or `movies` (else 400 `kind must be shows or movies`). `halflife` defaults to 365, must
parse as an integer (else 400 `halflife must be a number of days`) and is clamped to 7..36500. Other methods are not implemented and the
standard library answers 501. Unknown paths give 404 `Not found`.

### 5.2 Validation order and headers

- **Every request** (GET and POST): `Host` must be `localhost:5173` or `127.0.0.1:5173` (case-insensitive) or the answer is 403
  `bad host`. This stops DNS rebinding. A `Host` of `[::1]:5173` is rejected on purpose.
- **GET `/api/*`**: a `Sec-Fetch-Site` other than `same-origin` or `none`, or an `Origin` that is not one of the two local origins, is
  403 `cross-site request blocked`. Then `X-Recom` must equal `1` (403 `missing X-Recom header`); the pages' fetches send it. `/login` applies only the `Sec-Fetch-Site`
  check. `/callback` has none, because it arrives as a cross-site navigation from trakt.tv; the unguessable `state` guards it.
- **POST**: an unknown path is 404 first. Then `Origin` must be exactly one of the two local origins (a missing `Origin` is 403 `bad
  origin`), then the `Sec-Fetch-Site` check, then `X-Recom: 1`, then `Content-Type: application/json` (415), then `Content-Length` (non-numeric 400,
  negative or over 8192 bytes 413), then the body.
- **Every response** carries `Content-Type`, `Content-Length`, `Vary: Accept-Encoding`, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`. `Cache-Control` is `no-store` for JSON and `no-cache` otherwise, except
  fonts and `alpine.min.js`: `max-age=86400, must-revalidate`.
- **Compression and ETag.** Bodies over 1024 bytes are gzip-compressed (level 5) when `Accept-Encoding` allows `gzip`, `x-gzip` or `*`
  and does not give it `q=0`. Static files carry `ETag` (first 16 hex characters of the SHA-256 of the uncompressed bytes); a matching
  `If-None-Match` (one value, no list parsing) returns 304 with no body.
- **CSP** on `index.html`, recomputed on each request from the current file:

```
default-src 'self'; img-src 'self' https://*.trakt.tv data:;
script-src 'self' 'unsafe-eval' 'sha256-<hash of each inline <script>>'; style-src 'self' 'unsafe-inline';
connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'
```
  `'unsafe-eval'` is needed by the standard Alpine build and `'unsafe-inline'` for styles by the `:style` bindings. This is an accepted
  and documented weakness (see the `csp()` docstring): Trakt text is rendered with `x-text` and links are built from fixed
  `https://trakt.tv` prefixes. `x-html` is used only for the chart builders in `charts.js`, which escape every value; keep it out of
  other templates. Alpine's CSP build is a possible later change.

### 5.3 `POST /api/feedback`

Body checks (any failure is 400 `invalid feedback`): a JSON object; `kind` in `shows`, `movies`; `action` in `like`, `dislike`,
`seen`, `clear`; `id` an integer value (not a boolean) from 1 to 2^31-1; `tags` a list (at most 30 kept, 40 characters each); `title`
cut to 200. A body shorter than its declared length (client closed early) is 400; a client that stalls hits the 10 s timeout. Store
errors are never 400: `CapExceeded` is 409 `feedback limit reached; clear some entries first`; `SchemaError` is 500 with a fixed
message that says `feedback.json` is unreadable and points to `bin/recom backup`; any other failure (disk full, permissions) is 500 `internal error`. Success is `{"ok": true}`.

### 5.4 Error mapping (`Handler.fail`)

Error bodies are `{"error": "<message>"}`. They never contain exception text or a stack trace; unexpected errors print the traceback to
stderr only.

| Exception | Response |
|---|---|
| `NotLoggedIn`, or `HTTPError` 401 from Trakt (a token revoked before expiry) | 401 `login` |
| `BadParam` | 400 with its fixed message |
| `feedback.SchemaError` (reachable on writes only; reads degrade) | 500 with the fixed `feedback.json is unreadable ...` message |
| `trakt.TransientError`, `URLError` | 503 `Trakt unreachable` |
| `HTTPError` 429 | 429 `Trakt rate limit, try again shortly` with `Retry-After` (Trakt's value clamped to 1..60 s, 5 if missing or unparseable) |
| other `HTTPError` | 502 `Trakt returned <code>` |
| `FileNotFoundError` for a file named `.env` | 500 `server not configured` |
| anything else | 500 `internal error` |

### 5.5 Background refresher

`warm_up()` starts one daemon thread per kind. `refresher(kind)` loops: `engine.sync(kind)`, then sleeps `refresh_delay(failures)`. On
`NotLoggedIn` it keeps the normal 60 s cadence (so a new login is noticed quickly); on any other exception it counts a failure.
`refresh_delay` is `60 s * 2^min(failures, 4)` capped at 600 s: 120 s, 240 s, 480 s, then 600 s. One success resets it.

## 6. UI (`static/`)

### 6.1 Loading order

`index.html` has an inline script in `<head>` that, before first paint, sets `data-theme` and `data-density` on `<html>` (from
`localStorage`, else the OS colour scheme) and starts `fetch("/api/status")` and the first `fetch("/api/recs?...")` for the remembered
kind and memory; `app.js` reuses them when its first request has the same query string. Then `directives.js`, `charts.js`, `app.js` and
`alpine.min.js` load with `defer` (Alpine last, with a Subresource Integrity hash). Fonts and Alpine are served by this server.

### 6.2 Component `app()`

State: `auth` (null while checking), `view` (`foryou` or `insights`), `kind`, `theme`, `density`, `collapsed`, `vibe`, `chips`,
`memoryIdx`, `rows`, `profile`, `chipsAvail`, `hidden`, `insights`, `loading`, `slow`, `error`, `toast`, search state (`sq`, `sRes`,
`sIdx`, `sOpen`, `sLoading`, `sError`), and a per-kind response `cache`.

- **Load.** `load()` aborts any in-flight request (`AbortController`), calls `/api/recs`, stores into `cache[kind]`, and applies it if the
  kind still matches. `apply()` merges the response into the existing row and item objects so unchanged tiles keep their identity. A 401
  sets `auth = false` (connect screen). The skeleton dims the rows only if loading takes more than 300 ms. The first-sync sentence
  ("can take up to about 20 seconds") is shown only while no data of any kind has arrived.
- **Debounce.** Search input 250 ms, vibe input 400 ms; the memory slider loads on `change`.
- **Toggle.** `setKind` applies `cache[kind]` immediately, then refreshes quietly.
- **Returning to the tab.** On `visibilitychange` to visible, if the last load is older than 30 s, load with `fresh=1` so recently watched
  titles drop out.
- **Feedback.** `react(it, action)` snapshots rows and hidden titles, updates the UI optimistically (a hide removes the title from every
  row and from the per-kind cache), POSTs, and on failure restores the snapshot and shows a toast with a generic "Couldn't save feedback" (the server's reason is not read; `metrics.feedback_error` is not displayed). On success it shows a toast with Undo
  (10 s; plain toasts 6 s; both pause on hover and focus) and schedules a quiet rescore load after 700 ms. A second like on a liked title
  clears it. `undo` posts the previous action (or `clear`) for the kind the reaction was made in. `restore` posts `clear` for a hidden title.
- **Search.** Combobox over `/api/search` with the selected memory. Choosing a result (click or Enter) now opens the title details
  dialog (below); it no longer opens a new tab. Stale responses are ignored (`sResQ` must equal the current query before Enter acts).
- **Title details dialog (in progress).** `go(ev, it, kind)` opens the native `<dialog ref="titleDlg">` on a plain click of a tile poster,
  tile title, hero poster or hero logo (a click with a modifier key or a non-primary button keeps the link's own new-tab behaviour); the
  hero has a Details button and `openResult` uses it for search results. `openTitle` sets `detail = {it, kind}`, locks page scroll and calls
  `openDlg(dialog, opener)`; `titleClosed` unlocks scroll and returns focus to the opener. Inside: poster, fanart, tagline, type, year, runtime,
  community rating and votes, up to 12 genre and tag chips, overview, "Match (crowd + taste)" with the same breakdown list, "You have watched
  this" when `seen` is true, Like, Not for me and Already seen (through `react`, so undo and the hidden list work), Open on Trakt, and Copy
  link (Clipboard API with a legacy fallback and a status message). Every field is hidden when absent. Search results now carry the same
  detail fields as row items (4.5), so a title opened from search shows the same content. State of the work: the CSS rules for the new
  classes (`title-*`) did not exist when this was revised (the class coverage test fails) and it was not looked at in a browser (UNVERIFIED).
- **Hero** is `rows[0].items[0]`; the top row's carousel starts after it (`visibleItems`) while the hero is expanded.
- **Match breakdown.** `breakdown(it)` reads `it.breakdown` (integers plus `labels`), drops zero and neutral parts ("No ..." notes), and
  returns nothing when the field is missing. The hero lists each part with its label as a note; each tile's ring carries
  `ringLabel(it)` ("N% match (crowd + taste): mostly|largest parts ...").
- **Insights.** Cards are drawn with SVG strings from `charts.js` (radar, donut, gauge rings, area chart) bound with `x-html`, plus CSS bars.
  Every dynamic string in the builders goes through `esc()`. The area chart also emits a visually hidden data table.

### 6.3 Directives (`directives.js`)

- `x-inview="flag"` sets `flag = true` once the element is within 700 px of the viewport (`IntersectionObserver`, `rootMargin: 700px 0px`),
  or immediately when `IntersectionObserver` is missing. Each row uses it to mount its tiles lazily (a placeholder track of the real
  height stands in), which keeps the initial DOM and binding count small. When a script failed to load (`degraded`), rows start mounted.
- `x-reveal` fades an element in when 8% is visible (instantly under reduced motion or without `IntersectionObserver`).
- `x-countup` animates a number over 900 ms (immediately under reduced motion); null shows a dash.

### 6.4 Persistence

Browser `localStorage` keys: `theme`, `density`, `collapsed` (map of panel id to true: `hero`, each row id, each Insights card id),
`view`, `kind`, `memoryIdx`. Every read and write is wrapped, so a blocked store only loses persistence. Nothing else is stored in the
browser; feedback lives in `feedback.json`.

### 6.5 Accessibility features (as built)

- Skip link; one `h1` per view; row, card and dialog headings are `h2`/`h3`; the hero breakdown title is an `h2`.
- Live regions: a permanent polite region for toasts (announces "Press Alt+Z to undo" while an undo is offered), one for search state
  ("Searching", "N results", "No titles match ..."), one (`role=status`) for load status and "Recommendations loaded", and one inside
  the Hidden titles dialog. Error banners use `role=alert`.
- Search is an ARIA combobox (`role=combobox`, `aria-controls`, `aria-expanded`, `aria-activedescendant`, listbox and options); Up and
  Down move, Enter opens, Escape closes the list and then clears the box. Cmd+K (macOS) or Ctrl+K focuses and selects it (ignored while a
  dialog is open; chosen over a single-key shortcut, decision D22). Alt+Z undoes the last feedback while its toast is up.
- Dialogs: Hidden titles, Title details and About are native `<dialog>` elements (the title dialog also closes on a click on its backdrop).
- Focus management: after a hide, focus moves to the neighbouring tile's action button (or the track); after restoring from the dialog it
  moves to the next entry or the search box; dialogs use native `<dialog>` with `showModal`, and a fallback that adds `open`, handles
  Escape and returns focus.
- Collapsed panels are `inert` and hidden after their transition. Toggles carry `aria-expanded` and `aria-controls`; pressed states use
  `aria-pressed`. Tile rings are `role=img` with a text equivalent. Charts have `role=img` and a text label.
- `prefers-reduced-motion` switches animation off in CSS and JS; text and field-border colours are tested for WCAG AA contrast in both
  themes (`tests/test_assets.py`); `.link` is underlined at rest.
- Failure paths outside Alpine: a `<noscript>` notice, and a static banner that appears 4 s after load if Alpine, `app()` or
  `directives.js` is missing. A `degraded` banner (inside Alpine) names a missing lazy loader or charts.
- No screen-reader test was run. Conformance is not claimed (UNVERIFIED in practice).

### 6.6 Pitfall found in testing

Alpine calls any function an expression evaluates to, so `x-show="toast && toast.undo"` ran Undo immediately. The expression is now
`Boolean(toast && toast.undo)`.

## 7. Concurrency

- One lock per kind guards `sync`; shows and movies sync concurrently.
- `sync` builds a new dict and assigns it to `_cache[kind]` (or publishes a copy in `_commit`); request threads read a consistent
  snapshot without locks.
- `_memo_lock` guards the memo tables; entries are keyed per synced state object, so a new sync invalidates them by identity.
- `evaluate` computes once per kind and watermark under a per-kind lock; concurrent first requests wait for the first.
- `feedback.py` serialises read-modify-write under one lock and writes atomically.
- `trakt._token_lock` serialises token reads, refreshes and the login save; `_pending_lock` guards the pending-login dict.
- Search uses a lock for its cache, a semaphore (2 upstream calls at once) and a gap lock (0.15 s spacing).

## 8. Failure handling

| Case | Result |
|---|---|
| Not logged in, rejected refresh, unreadable `tokens.json`, Trakt 401 | 401 `login`; the UI shows the connect screen; the poller keeps its normal cadence |
| Token refresh fails for another reason | not a logout: `/api/status` says `transient`, data routes answer 503 |
| Trakt error during a poll | the tier that failed keeps its previous value, the others are kept; the poller backs off to at most 600 s |
| Trakt error during a request-time sync | 503 `Trakt unreachable`, 502 `Trakt returned <code>` or 429 with `Retry-After`; the UI shows an error banner with Try again |
| 429 | one capped retry inside `trakt.call`; a second 429 reaches the client as 429 |
| Optional fetch fails (watchlist, hidden, anticipated, box office) | the previous list is kept; the core sync continues |
| Cast call fails for one title | that title contributes no cast; sync continues |
| Corrupt, missing or old-version `cache/<kind>.json` | ignored, full refetch |
| Corrupt, non-object or newer `feedback.json` | reads ignore feedback and set `metrics.feedback_error` (not memoised); feedback writes answer 500 with a fixed message; the file is never overwritten |
| Feedback POST fails in the browser | the UI rolls back its optimistic change and shows a toast |
| Poster fails to load | image hidden, placeholder letter remains |
| A script fails to load | banner; rows mount without lazy loading |

## 9. Measured performance (this account, 319 shows, 1,332 movies; earlier measurements, not re-run for this document)

Cold sync 12 to 15 s (about 70 Trakt calls, parallel; measured before the watchlist, hidden, anticipated and box office fetches existed,
so the current call count is UNVERIFIED); unchanged re-sync 0.4 s (one call); scoring and row building 5 to 9 ms; evaluation 0.5 to
0.7 s once per activity change; `/api/recs` response about 36 KB gzipped; warm endpoint latency 1 to 25 ms. Browser figures are in
`docs/product/RELEASE_READINESS.md` (G3).

## 10. Tests

All offline; no test touches the network. `trakt.call` is replaced or poisoned, state is injected into `engine._cache`, and
`feedback.FILE` and `engine.CACHE_DIR` point at a temporary directory (`tests/support.py` also resets every module-level cache).
Run `python3 -B -m unittest discover -s tests` and `node --test tests/js/*.test.js` (the glob form; the directory form fails on
Node 22), or `bin/check`.

| File | Tests | What it covers |
|---|---|---|
| `tests/test_engine.py` | 26 | seen titles excluded by every identity; hide and like semantics; decay, shrinkage, residual profile; rows contract and dedupe; Trakt hides, watchlist, anticipated, theaters; AUC and Spearman edge cases; insights contract; search seen and fit |
| `tests/test_engine_extra.py` | 22 | leak guard (quiet when the gate works, drops and counts when bypassed, movies); hero trimming; search flags and fit, cache eviction and TTL; large-history evaluation; corrupt cache and old `STATE_VERSION`; force cooldown; state object kept when unchanged |
| `tests/test_release.py` | 42 | breakdown shares; feedback schema policy and migrations; `VERSION`, changelog and user agent agree; `bin/recom` backup, logs, pid safety, stale and garbage pid files, start preconditions; `bin/check` gates, empty JS glob, secrets guard on tracked, loose and unignored files; `.gitignore` coverage |
| `tests/test_server.py` | 54 | every route; Host on every route; cross-site GET; feedback Origin, content type, body rules, cap, store failures; status mapping; CSP; ETag and cache policy; gzip; headers; static traversal and dotfiles; poisoned candidate sources over HTTP; refresher backoff |
| `tests/test_trakt.py` | 11 | private token file; rejected refresh versus network error; single-use refresh under concurrency; pending-login TTL and cap; short refresh timeout; paging; tier failure handling; 429 retry |
| `tests/test_assets.py` | 8 | SHA-256 pins of Alpine and the two font files; SRI hash matches `index.html`; Alpine version; WCAG contrast of the tokens in both themes; every class used in `index.html` has a CSS rule |
| `tests/js/app.test.js` | 34 | `app()` helpers and state logic in a Node `vm` sandbox: load, apply, feedback and undo, search, toasts, collapse |
| `tests/js/charts.test.js` | 11 | chart builders and escaping |

Python total 163, JS total 45, taken by running them for this document. **State of the Python suite when this was written: 162 pass,
1 fail.** The tree was still being edited by other sessions (135 tests became 147 and then 163 between runs, and a different set failed each
time), so this is a snapshot. The open failure is `test_every_static_class_in_index_html_has_a_rule`: the in-progress title details dialog uses
classes with no CSS rule yet. Failures seen earlier and not present in the last run: three tests that lagged the code (a generic `internal error`
body expectation, a literal command string in `bin/check`, a temporary repo without `feedback.py`) and two new `bin/` tests (stop waiting for a
stub process; the secrets guard on an unignored file) that failed in one run and passed in the next, cause not investigated (UNVERIFIED).
Not covered: the
`breakdown`, `breakdownText` and `ringLabel` functions in `app.js` have no JS test; no real browser (no end-to-end suite); real Trakt; a
real 429. `tests/js/harness.js` still documents the directory form `node --test tests/js/`, which fails on Node 22.

## 11. Scripts and configuration

`bin/recom start | stop | status | logs [-n N] | backup`:
- `start` refuses if `.env` is missing or port 5173 is in use, rotates `.run/recom.log` to `.run/recom.log.1` above 5 MB, runs
  `python3 -B server.py` with `nohup` under `umask 077`, writes `.run/recom.pid`, and waits up to 20 s for the port to answer.
- `stop` and `status` trust the pid file only if `ps` shows that pid running this repo's `server.py`; a stale file is removed and nothing is
  signalled. `stop` waits up to 5 s for exit.
- `logs` follows the log; `logs -n N` prints the last N lines and returns.
- `backup` copies `feedback.json` to `$RECOM_BACKUP_DIR` (default `~/Backups/recom`), mode 0600, keeping the last 5. It refuses a directory
  inside the repo, and refuses a file that `feedback._load()` would reject, so a bad file never rotates out a good backup.

`bin/check` runs, stopping at the first failure, three groups that can also be run alone as `bin/check py`, `js` or `secrets`: the Python
tests and a compile check with no `.pyc` (`py`); `node --check` on each `static/*.js` except Alpine and the JS tests, failing if no file matches
`tests/js/*.test.js` (`js`); and a secrets guard (`secrets`). The guard fails if a secret-named
file (`.env*`, `tokens*.json*`, `feedback.json*`, `*.pem`, `*.bak`, `*.tmp`, `cache/`, `.run/`) is tracked, staged or untracked and not
ignored, and checks that nine sample paths are git-ignored. It does not read file contents or history. `bin/check install-hook` installs it
as the git pre-commit hook and refuses to overwrite an existing hook.

Constants (`engine.py`): `TTL = {user: 6 h, catalog: 30 min, derived: 24 h}`, `POLL_SECONDS = 60`, `STATE_VERSION = 3`, weights
`0.25 / 0.40 / 0.15 / 0.25 / 0.20` (affinity, quality, source, vibe, feedback), `BAYES_C = 6.8`, `BAYES_M = 300`, `SHRINK = 1.0`,
`UNRATED_SIGNAL = 0.3`, feedback signals `+0.8 / -0.8 / +0.3`, `RELATED_SEEDS = 6`, `PEOPLE_TITLES = 40`, `TOP_PICKS = 12`,
`ROW_SIZE = 20`, `MIN_ROW = 4`, `FORCE_COOLDOWN = 30 s`, `MEMO_MAX = 8`, `SEARCH_TTL = 300 s`, `SEARCH_MAX = 200`, `SEARCH_GAP = 0.15 s`.
`feedback.py`: `MAX_PER_KIND = 5000`, `SCHEMA_VERSION = 1`. `server.py`: `PORT = 5173`, `MAX_BODY = 8192`. `trakt.py`: `PENDING_TTL = 600`,
`PENDING_MAX = 20`, `RETRY_AFTER_CAP = 5`, `REFRESH_TIMEOUT = 10`.
