# Changelog

All notable changes to Recom are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/) for a local app (see `docs/product/OPERATIONS.md` section 5).
Every entry ends with a **Data** line: whether the upgrade resyncs the cache, migrates `feedback.json`, or touches no data.
The version in the top entry must equal the `VERSION` file (a test enforces this).

## [0.11.0] - 2026-12-06

Thin vibes fill in the background, and the page says it is still looking while they do.

### Added
- Thin vibes fill in the background: when a vibe has fewer than 20 fitting titles, a worker fetches Trakt's most-played
  titles for that vibe's strongest tags (at most 3 per vibe; public call, client id only, no token, only tag names from
  Trakt's own list are sent) and caches at most 50 titles for each of 40 tags. They enter the pool through the same
  seen/hidden gate and leak guard. `/api/recs` gains `filling: true` while a fetch is pending; with no thin vibe the
  response is unchanged. The vibes that now fill a row are "zombies" and "sports". A fetched title joins a vibe only if
  it carries the vibe's top tag plus one more strong tag (when the vibe has two or more); pool titles stay ahead of fetched
  ones when the pool already has 4 or more fits; vibes led by `talk-show`, `musical` or `medical-drama` are never fetched
  (`FILL_SKIP`: too loose, see Known issues); fetched rows without a valid slug or a numeric vote count are skipped; at most
  30 requests per 10 minutes. **Data:** none to migrate; the cache gains an optional `fill` key (state version unchanged).
- "Still looking" line: while a thin vibe is being filled the page says "Still looking for more titles that fit", asks again
  after a few seconds (at most twice), announces it once to screen readers, and clears when filling is absent.
  **Data:** none.

### Known issues
- No fill for `musical`, `medical-drama` and `talk-show` vibes. This is deliberate, not an unknown cause: single-tag fill was too
  loose (QA measured `musical` at 0.25 fit and movie `medical` at 0.5), and `talk-show` filled with panel and travel shows. Owner:
  Data Science (the skip list in `engine.py`, with Backend).
- `christmas` shows no row: no fill title passes the two-tag rule. Owner: Data Science.
- Movies `zombies` fill is 0.6 fit (up from 0.4). Owner: Data Science.
- Movie `talk show` shows the empty state (nothing fits).
- The spoken status text stays in the hidden region until the next vibe change. Harmless.
- A failed load during filling does not clear the still-looking line. Rare.

## [0.10.0] - 2026-12-06

Vibe understanding: the vibe box now reads moods, phrases, subjects, formats, situations and several vibes at once, and the page
shows how each vibe was read.

### Added
- Vibe understanding. The vibe box takes several vibes separated by commas (also `;`, `/`, `+`, `|` and the words "and" and "but"),
  up to 6 with the chips. Each vibe is read as an exact Trakt tag ("dark comedy" -> `dark-comedy`), a mood ("scary" -> horror and
  its sub-genres, "feel good" -> slice-of-life and iyashikei), an adjacent-word phrase, a plural ("zombies" -> `zombie`) or part of
  a tag, with a keyword fallback on title, tagline and overview. `vibes.py` holds the mood lexicon and the pure functions.
- `/api/recs` returns a top-level `vibe` list (text, tags it was read as, plain keywords, number of unseen titles that fit), so the
  page shows what was understood, and a spoken summary for screen readers. Why-text "Fits your vibe: a, b" names the vibes a title fits.
- Typo tolerance: a word one typo away from a known word is read as that word (a swap from 5 letters, "scray" -> scary; an added,
  dropped or changed letter from 6, "horor" -> horror). Standard library, no model. Words in any candidate's title, tagline or
  overview are never corrected ("stone age" stays "stone age").
- 113 everyday mood words ("nervous" -> tense, "lonely" -> sad, "calm" -> cozy), new moods (pirates, cooking and baking, whimsical,
  unsettling, witty banter, cutthroat, revenge, friendship, campy, romantic comedy, war, anime, true stories) and phrases
  ("edge of your seat", "binge worthy").
- Subjects people name a story by ("shark movies" -> `animal-attack`, "cowboy stories" -> `western`, "con artists" -> `heist`,
  "prison break", "ninja", "casino", "dogs"); "story", "stories", "tale", "about" and "based" are filler.
- 20 formats and situations ("standup", "nature documentary", "dating show", "date night", "rainy day", "family movie night",
  "something to fall asleep to", "late night"). "Late night" also lists `talk-show` and `stand-up-comedy`, which only show when the
  candidate pool has such titles.
- `bin/vibe-eval` and `tests/data/vibe_eval.json`: an offline evaluation of vibe understanding with a test that holds a recall floor.
  `bin/vibe-eval-laya` is a research probe for the optional Laya classifier (`docs/product/VIBE_EVAL.md`).
- `tests/test_vibes.py`. Blurred screenshots in the README; MIT licence and Trakt terms review; commit-time secret scan.

### Changed
- The vibe score is the mean over vibes of the title's best match, not a word overlap. The "Matches your vibe" row lists only titles
  that fit at least one vibe (those fitting more vibes first), is omitted below 4, is built before the top picks and is shown first.
- Tags of equal weight are shown most common first (by how many candidate titles carry them), then general before specific. A tag
  typed as such ("documentary") is always shown first. Results no longer depend on Python's hash seed.
- Cozy, feel-good and calm lead with `slice-of-life` instead of the niche anime tag `iyashikei`. A genre word that is also a mood
  word ("romance", "mystery", "action") also gets its mood's three strongest tags.
- `/api/*` requests must carry `X-Recom: 1` (the app sends it); calls without it get 403. Calls to the Trakt API no longer follow
  redirects, and artwork URLs are validated. `bin/recom` only trusts a pid file when the process is this repo's `server.py`.

### Fixed
- A vibe no longer lets wrong titles in through one broad tag (found by a title-level audit): "heist" listed every crime title, "documentary" biopics, "meditative" crime dramas, "dreamy" horror and war films, "hopeful" teen and action films. A specific tag that is also a mood word now fits only its own titles; its related tags still show and rank, below the fit line, and broad genres are never merged into it. "documentary" has its own mood; "children" and "cartoon" still mean family and animation. A vibe whose tags are rare in the pool ("meditative" on movies today) now says nothing fits instead of listing unrelated titles. Title-level fit on 12 audited vibes 0.55 -> 0.70 (QA).
- The "You tend to skip" taste tags are no longer displaced by the page layout (a CSS fix).
- Moods that carried the wrong tags: "hopeful" no longer leads with sports, "meditative" with slow-burn-romance, "dreamy" with
  children and family. Broad genres sit below the fit threshold unless the genre is the mood, so "sad" no longer fits most dramas.
- "scary" used to match nothing and "feel good" matched "good" in random overviews. Filler (movies, shows, film) is dropped, "-ies"
  plurals match, tags with "and" ("sword and sorcery") survive the split, and unseparated vibes ("scary feel good") are split.
- A vibe that matches nothing no longer changes any score; it is listed with 0 matches.
- Generic tag parts ("post", "one", "man") no longer match alone ("post office" is not post-apocalyptic); pets no longer pull in
  `animal-attack`, and "prison" no longer pulls in `women-s-prison`.
- The pre-commit hook no longer touches the real repo (tests and `bin/check` strip `GIT_*`), and `bin/check` compiles `vibes.py`.
- "Late night" also covers late-night TV.

### Not adopted
- Laya as a request-time classifier: no-go (`docs/product/VIBE_EVAL.md`); `vibes.py` stays standard library.
- A synonym table from a local embedding model (BAAI/bge-small-en-v1.5): QA found 9-10% wrong entries against a 5% limit and no
  held-out gain, so the proposal was closed.

### Data
- No data touched: the cache and `feedback.json` are unchanged.

## [0.9.0] - 2026-11-14

First tracked version: everything that exists today, summarised. Pre-release; `1.0.0` follows once the release gates pass.

### Added
- Local web app on `http://localhost:5173` (Python standard library server, Alpine.js frontend) with a Trakt OAuth PKCE login
  and no client secret.
- Recommendation rows for shows and movies: top picks (hero first), vibe match, watchlist, because-you-rated, top genres,
  actors, niche subgenres, trending, most anticipated, in theatres, hidden gems.
- Time-decayed taste profile with five memory settings, and a residual profile chosen by temporal holdout evaluation.
- Per-item `breakdown` in `/api/recs`: integer shares of the score for consensus, taste, source, vibe and feedback, with labels.
- Like, dislike and already-seen feedback stored locally in `feedback.json` (never written to Trakt), with undo, a hidden-titles
  list and a 5000-entry cap per kind (HTTP 409 beyond it).
- Header title search with `seen` and `fit` that use the same scorer as the rows and the selected memory.
  Results also carry the detail-dialog fields (`kind`, `overview`, `tagline`, `tags`, `genres`, `runtime`, `votes`, `fanart`,
  `logo`, `feedback`, `breakdown`).
- Insights dashboard: taste radar, rating histogram, decades, languages, activity, crowd comparison, recommendation health,
  holdout quality and data freshness.
- Runtime seen-title leak guard: every response is re-checked against watched, rated, hidden and Trakt-hidden identities;
  offenders are dropped, logged and counted in `metrics.leaks_dropped`.
- Self-hosted Alpine.js 3.14.1 and Figtree fonts, `static/notices.txt` with their licences, a styled OAuth error page.
- `feedback.json` schema version (`"version": 1`) with tolerant reading of the old unversioned shape, a migration hook and a
  fail-loud policy for corrupt files.
- `bin/recom` (start, stop, status, logs, backup) and `bin/check` (Python tests, compile check, JS syntax and unit tests,
  secrets guard). `VERSION` file; the Trakt User-Agent now reads it.

### Changed
- Breakdown honesty: a title pulled down by feedback reports feedback share 0 and a plain label ("Close to something you hid:
  lowers the match"); shares sum to 100 over the positive terms.
- A corrupt or newer `feedback.json` no longer takes reads down: recommendations, search and insights continue without
  feedback and report `metrics.feedback_error`; writes still fail loudly and the file is never overwritten. Entries are
  validated on load.
- `bin/recom stop`, `status` and `start` verify that the pid belongs to this repo's server before trusting or signalling it,
  stop waits for exit, start waits for the port, the log rotates at 5 MB and is private; `backup` validates with the
  server's own loader. `bin/check` gained `py|js|secrets|install-hook` modes, a broader secrets guard and fails on an empty
  JS test glob. `.gitignore` covers `.run/`, `*.tmp`, `*.bak`, `.env.*`, `*.pem`, `tokens*.json`.
- Tiered, event-driven sync: Trakt's activity watermark is polled every 60 s and only stale tiers are refetched. A failed tier
  keeps the previous data, and the refresher backs off up to 10 minutes.
- Cache, token and feedback files are written atomically with mode 0600; the cache directory is 0700.

### Security
- Host and Origin validation on every route, `Sec-Fetch-Site` checks on the API and `/login`, JSON-only feedback POST with
  an 8 KB body cap, request timeout, Content-Security-Policy and other security headers, no static dotfiles.
- Single-use refresh token handled under a lock; transient Trakt failures return 503 and never log the user out.

### Data
- Fresh install: no data. `cache/` is rebuilt by a full sync on first run. `feedback.json` files from earlier builds (no
  `version` key) are read as version 1 and gain the key on the next write.
