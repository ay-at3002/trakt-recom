# Changelog

All notable changes to Recom are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/) for a local app (see `docs/product/OPERATIONS.md` section 5).
Every entry ends with a **Data** line: whether the upgrade resyncs the cache, migrates `feedback.json`, or touches no data.
The version in the top entry must equal the `VERSION` file (a test enforces this).

## Unreleased

### Fixed
- Vibes that let in wrong titles through one broad tag (found by a title-level audit): "heist" listed every crime title
  (it pulled in `crime` at full weight since the genre-word change), "documentary" listed biopics (`docudrama` led),
  "meditative" crime dramas (`psychological-drama`), "dreamy" horror and war films (`surreal`), "hopeful" teen and
  action films (`coming-of-age`). A specific tag that is also a mood word now fits only its own titles; its related
  tags still show and rank, below the fit line; broad genres are never merged into it. "documentary" has its own mood,
  and the three broad mood tags are below the fit line. "children" and "cartoon" still mean family and animation.
  Title-level fit on 12 audited vibes: 0.55 -> 0.70 (QA). **Data:** none.

### Added
- Vibe formats and situations (proposal 03, QA class c): 20 hand-written entries map a kind of programme ("standup",
  "sketch show", "nature documentary", "travel show", "concert", "cartoons for adults", "dating show") or a situation
  ("date night", "rainy day", "late night", "lazy sunday", "sleepover", "family movie night", "girls night in", "comfort
  watch", "something to fall asleep to", "halloween night", "summer", "short episodes") to tags. "miniseries" still has
  no tag to map to. Held-out recall 0.570 -> 0.575; QA's format and situation set 0.510 -> 0.557. **Data:** none.

### Added
- Vibe subjects: nouns people name a story by now resolve to tags ("shark movies" -> `animal-attack`, "cowboy stories" ->
  `western`, "con artists" -> `heist`, "cop show" -> `police-procedural`, "small town", "prison break", "ninja", "royal",
  "ocean", "wedding", "racing", "talking animals", "casino"). "story", "stories", "tale", "about" and "based" are filler, and
  generic tag parts ("post", "one", "man") no longer match on their own ("post office" is not post-apocalyptic). Pets
  never pull in `animal-attack`, and "prison" no longer pulls in the niche `women-s-prison` tag.
  **Data:** none.

### Fixed
- Vibe moods that carried the wrong tags: "hopeful" no longer leads with sports and boxing, "meditative" no longer
  leads with slow-burn-romance, "dreamy" no longer reads as children and family; each now has its own mood. A genre word
  that is also a mood word ("romance", "mystery", "action") now also gets its mood's three strongest tags ("romance" now
  includes `romantic-drama`), on every path; a tag typed as such ("documentary") is always shown first. 113 new mood words, mostly everyday ones, join
  existing moods ("nervous" -> tense, "lonely" -> sad, "calm" -> cozy), plus new moods for war and anime and
  "documentary" for true stories. Cozy, feel-good and calm now lead with `slice-of-life` instead of the niche anime tag
  `iyashikei` (still included). Held-out recall 0.535 -> 0.566, P@3 0.480 -> 0.509 (QA, 57 terms). **Data:** none.

### Changed
- Vibe tags of equal weight are shown most common first (by how many candidate titles carry them), then general before
  specific. A word that appears in any candidate's title, tagline or overview is never typo-corrected, so "stone age" is no
  longer read as `stoner-comedy`. `engine.recommend` passes tag counts and catalogue words to `vibes.resolve_all`.
  `tests/data/vibe_eval.json` gains `tag_counts` from Trakt's public lists. Dev set recall 0.781 -> 0.775 (neutral; rare
  tags such as `haunting` drop out of the top 6); held-out re-baseline by QA. **Data:** none.

### Added
- Vibe typo tolerance and lexicon gaps. A word one typo away from a known word is read as that word (Damerau-Levenshtein
  distance 1, same first letter; a swap from 5 letters, "scray" -> scary; an added, dropped or changed letter from 6, "horor"
  -> horror; no model); "but" separates vibes like "and"; new moods for pirates, cooking and baking, whimsical,
  unsettling, witty banter, cutthroat, revenge, friendship, campy and romantic comedy; "edge of your seat" and "binge worthy"
  resolve; "uplifting" now means inspiring. Tags that tie in weight are shown in lexicon order, so "scary" shows `horror` first.
  Vibe results no longer depend on Python's hash seed (tag order was set order).
  Held-out recall (the headline: QA's set without the 2 terms disclosed to DS, 18 terms, small): 0.519 -> 0.574, precision
  0.508 -> 0.541; all 20 terms 0.467 -> 0.554. Team dev set: 0.522 ->
  0.781, mostly from lexicon entries written for those terms; the test floor is now 0.75. **Data:** none.
- `bin/vibe-eval` and `tests/data/vibe_eval.json`: an offline evaluation of vibe understanding (42 labelled terms; recall and
  precision of the top 6 tags, terms that resolve to nothing) with a test that holds a recall floor. `bin/vibe-eval-laya` is a
  research probe for the optional Laya classifier; findings and a no-go for request-time use are in `docs/product/VIBE_EVAL.md`.
- Vibe understanding. The vibe box takes several vibes separated by commas (also `;`, `/`, `+`, `|` and the word "and"), up to 6
  with the chips. Each vibe is read as a mood ("scary" -> horror and its sub-genres, "feel good" -> iyashikei, slice-of-life,
  ...), an exact Trakt tag ("dark comedy" -> `dark-comedy`), an adjacent-word phrase, a plural ("zombies" -> `zombie`) or part of
  a tag, with a keyword fallback on title, tagline and overview. `vibes.py` holds the mood lexicon and the pure functions.
- `/api/recs` returns a top-level `vibe` list: for each vibe, the text, the tags it was read as, any plain keywords and how many
  unseen titles fit it, so the page can show what was understood.
- Why-text "Fits your vibe: a, b" names the vibes a title fits when there are several.
- `tests/test_vibes.py`.

### Changed
- The vibe score is the mean over vibes of the title's best match, not a word overlap, and the "Matches your vibe" row lists only
  titles that fit at least one vibe (those fitting more vibes first) and is omitted below 4. It no longer pads with zero-score titles.
  "scary" used to match nothing because tags say `horror`, and "feel good" matched "good" in random overviews.

### Changed (hardening)
- `/api/*` requests must carry `X-Recom: 1` (the app sends it); calls without it get 403.
- Calls to the Trakt API no longer follow redirects, so credentials are never re-sent elsewhere.
- `bin/recom` only trusts a pid file when the process is a python running this repo's `server.py` as an argument.

### Fixed (vibe)
- The vibe row is built before the top picks, so top picks can no longer take every fitting title: whenever 4 or more titles fit
  a vibe there is a row (and it is shown first, so the hero is the best vibe match; with no live vibe top picks stay first).
- "-ies" plurals: `vibes.words` and unknown-word keywords keep both readings (city/cities, zombie/zombies), so "zombies" matches.
- Broad genres (drama, comedy, crime, science-fiction, mystery, thriller) in the mood lexicon now sit below the fit threshold unless
  the genre is the mood, so "sad" no longer fits most dramas. A test keeps every mood under about 40% of a realistic pool.
- A vibe that matches no candidate ("xyzzy") no longer adds weight to the score denominator; scores equal those with no vibe.
  It is still listed with 0 matches.
- Filler words (movies, shows, film) are dropped before matching, so "scary movies" is one vibe, not a second empty one.
- Vibes typed with spaces and no separator ("scary feel good") are split into vibes, longest tag or phrase first, instead of being
  read as one vibe from the first word only.
- Tags with "and" in them ("sword and sorcery") are protected from the split on "and".

### Fixed (tooling)
- The pre-commit hook no longer touches the real repo: git runs hooks with `GIT_DIR` and `GIT_INDEX_FILE` set, and the release
  tests' temp-repo git calls inherited them (this flipped `core.bare`). Tests and `bin/check` now strip `GIT_*` for test runs.
- `bin/check` compiles `vibes.py` and finds `.env` in the main worktree, so commits made in a linked worktree get the client-ID scan.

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
