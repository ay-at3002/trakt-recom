# Recom: architecture, scope freeze and plan

Recom is a personal recommendation system on top of a Trakt account. It reads your ratings and watch
history, builds a time-decayed taste profile, and serves many recommendation strategies as rows (the way a
streaming home page does), with feedback, an insights dashboard, and tiered data freshness.

Version 0.11.0 (`VERSION`). This document describes the code as it ships; where a number was measured earlier and
not re-run when this file was last revised, it says so. Anything that could not be checked is marked UNVERIFIED.

## 1. Goals and non-goals

Goals
- Rank unseen shows and movies for one user, with a plain-language reason on every card.
- **Never recommend anything already watched, rated, hidden or Trakt-hidden.** Hard invariant, tested, and re-checked at runtime by a leak guard before every response (section 8).
- Several strategies at once: blended top picks, vibe, watchlist, because-you-rated, genre, subgenre, actor, trending, most anticipated, in theaters, hidden gems.
- Explicit feedback (like, not for me, already seen) changes scoring, not only the display.
- A dashboard that shows the profile, recommendation health, offline quality and data freshness.
- Fast: the request path reads memory only; network work happens in the background. Exceptions, all explicit or rare: `/api/search`; `refresh=1` and `fresh=1` (and a cold start with no cache); and the weekly OAuth token refresh, which can run inside `/api/status`.
- Honest: the match percentage is labelled as crowd plus taste and every card can show what it is made of (section 6).

Non-goals (v1)
- No multi-user accounts, hosting, or remote deployment. One user, localhost.
- No writes to the Trakt account (no watchlist, ratings or history writes). The only POSTs sent to Trakt are OAuth token calls.
- No learned model (matrix factorisation or neural). Scoring is transparent and tunable; see section 9 for the upgrade path.
- No streaming-availability data and no poster hosting beyond Trakt's image URLs.

## 2. Scope freeze (v1)

Frozen. Anything not listed needs a new entry here before it is built.

| # | Capability | Status |
|---|---|---|
| S1 | Trakt OAuth PKCE login (no client secret), token refresh under a lock, tokens kept in `tokens.json` (0600) | built |
| S2 | Shows / movies toggle | built |
| S3 | Time-decayed taste profile over tags (genres + subgenres), rating-signal centred, shrinkage prior | built |
| S4 | Vibe input: comma-separated free text (up to 6 vibes with the chips), resolved to weighted tags through a mood lexicon (`vibes.py`); the response explains how each vibe was read | built |
| S5 | Taste memory control (half-life: 1 month to lifetime) | built |
| S6 | Feedback: like / not for me / already seen, undo, hidden list with restore | built |
| S7 | Feedback enters scoring (tag affinity and direct title similarity) | built |
| S8 | Never recommend watched: all ids plus title+year, activity watermark, feedback hides | built, tested |
| S9 | Strategy rows: top, vibe, watchlist, because-you-rated (2), genre (3), actor (3), subgenre (2), trending, most anticipated, in theaters (movies), hidden gems; titles deduped across rows | built |
| S10 | Insights dashboard: profile, recommendation health, offline evaluation, freshness | built |
| S11 | Tiered freshness plus background poller | built |
| S12 | Offline evaluation: temporal holdout AUC per memory setting vs community-rating baseline | built (shown on Insights) |
| S13 | Local git repo, no remote | done |
| S14 | Offline tests (fixtures, no network): Python unittest and Node unit tests for the frontend logic | built: 163 Python and 45 JS tests; 1 of the Python tests fails in the last run (section 11) |
| S15 | HLD, LLD docs | built (this file and LLD.md) |
| S16 | Residual-trained profile: affinity learned from (your rating minus community rating), consensus kept as a separate feature | built; auto-selected per kind by the holdout gate |
| S17 | Evaluation reports the community baseline, a consensus/personal blend, and a residual-correlation gate for S16 (NDCG@10 deferred) | built |
| S18 | Trakt-side signals: watchlist row, most anticipated, in theaters (movies), titles hidden on Trakt never recommended, real profile link from `/users/settings`, cache schema version | built |
| S19 | Title search dropdown in the header (`/api/search`): posters, year, type, watched badge, taste fit (same scorer as the rows), keyboard navigation, Cmd/Ctrl+K shortcut | built |
| S20 | Light and dark themes (tokens), persisted, following the OS preference by default | built |
| S21 | Collapsible widgets (rows, hero, Insights cards) and compact density mode, persisted | built |
| S22 | Insights bento: radar, donut, area chart, gauges, model-comparison bars, freshness rings, plain-language summary | built |
| S23 | Runtime seen-title leak guard with `metrics.leaks_dropped` | built, tested |
| S24 | Per-item score breakdown (integer shares summing to 100) in `/api/recs`, shown in the hero; "How match works" legend; honest label "Match (crowd + taste)" | built |
| S25 | Request hardening: Host, Origin and Sec-Fetch-Site validation, JSON-only feedback POST with an 8 KB cap, 10 s socket timeout, CSP and security headers | built, tested |
| S26 | Trakt 429 handling (one capped retry, then HTTP 429 with `Retry-After`), transient errors that never log the user out, poller backoff | built, tested offline only (never exercised against a real 429) |
| S27 | `feedback.json` schema version with migration hook, pre-migration backup and fail-loud policy; cache `STATE_VERSION` | built |
| S28 | Self-hosted Alpine.js 3.14.1 (SRI) and Figtree fonts, `static/notices.txt`, About dialog, "not endorsed by Trakt" line | built |
| S29 | Lazy row mounting, ETag and long-cache for static files, gzip, `content-visibility` rows | built |
| S30 | Accessibility features: live regions, ARIA combobox search, focus management, skip link, reduced motion, inert collapsed panels, Alt+Z undo | built; no screen-reader test was run (UNVERIFIED in practice) |
| S31 | Scripts: `bin/recom` (start, stop, status, logs, backup; pid check, log rotation, validated backups) and `bin/check [py|js|secrets]` (tests, syntax, secrets guard, opt-in pre-commit hook); `VERSION` and `CHANGELOG.md` with a test that they agree | built |
| S32 | Graceful degradation when `directives.js` or `charts.js` fails to load (banner, rows mount without lazy loading) | built |
| S33 | Corrupt or newer `feedback.json` no longer takes the read endpoints down: reads ignore feedback and report `metrics.feedback_error`; writes fail with a clear 500 and never overwrite the file; every entry is validated on load | built, tested |
| S34 | Scripted checks for deterministic findings: SHA-256 pins of the vendored files, SRI hash match, WCAG contrast of the tokens in both themes, every class in `index.html` has a CSS rule (`tests/test_assets.py`) | built |
| S35 | First-run and failure paths: styled OAuth error page, truthful first-sync copy, `<noscript>` notice and a static boot-failure banner outside Alpine, status live region for loading | built |
| S36 | Title details dialog: a plain click on a tile, the hero or a search result opens an in-page dialog (poster, type, year, runtime, rating, tags, overview, match breakdown, Like, Not for me, Already seen, Open on Trakt, Copy link); a modified click keeps the link's normal new-tab behaviour | in progress: markup, script and the search fields exist; its CSS rules are not written (the class coverage test fails); not seen in a browser (UNVERIFIED) |

Deferred and not built: `/api/health` and structured logging, the local event log (D17), the "Tonight" mode and collapsed Tune panel (D16),
NDCG@10, an automated end-to-end browser test, a soak test over several days.

Out of scope: S-extensions such as watchlist write-back, email digests, multi-profile, collaborative filtering across users.

## 3. High-level design

```mermaid
flowchart LR
  subgraph Browser["Browser (localhost:5173)"]
    SPA["SPA: Alpine.js<br/>For you rows | Insights tab<br/>vibe, memory, feedback, search"]
  end

  subgraph App["Local app process (Python stdlib)"]
    HTTP["HTTP server<br/>static, /api/*, /login, /callback"]
    POLL["Background poller<br/>every 60 s per kind"]
    subgraph Engine["engine.py"]
      SYNC["Tiered sync<br/>user | catalog | derived"]
      PROF["Taste profile<br/>decayed tag affinity"]
      SCORE["Scorer<br/>affinity, quality, source, vibe, feedback"]
      ROWS["Row builder<br/>strategies, dedupe, leak guard, metrics"]
      EVAL["Evaluator<br/>temporal holdout AUC"]
      INS["Insights"]
      SRCH["Search<br/>cached, rate limited"]
    end
    AUTH["trakt.py<br/>PKCE auth, HTTP client, pagination"]
    FB[("feedback.json")]
    CACHE[("cache/*.json")]
    TOK[("tokens.json")]
  end

  TRAKT["Trakt API<br/>api.trakt.tv"]
  CDN["Trakt image CDN<br/>*.trakt.tv"]

  SPA <-->|JSON| HTTP
  SPA -->|posters, artwork| CDN
  HTTP --> ROWS
  HTTP --> INS
  HTTP --> SRCH
  HTTP --> FB
  HTTP --> AUTH
  POLL --> SYNC
  SYNC --> AUTH
  SYNC <--> CACHE
  SRCH --> AUTH
  ROWS --> SCORE --> PROF
  ROWS --> FB
  INS --> EVAL
  INS --> ROWS
  AUTH <--> TOK
  AUTH <-->|HTTPS| TRAKT
```

### Request path versus refresh path

```mermaid
sequenceDiagram
  participant UI as Browser
  participant S as Server
  participant E as Engine (memory)
  participant P as Poller
  participant T as Trakt
  P->>T: GET /sync/last_activities (every 60 s)
  alt watermark changed or tier stale
    P->>T: refetch only the stale tier
    P->>E: swap in new state, write cache/
  end
  UI->>S: GET /api/recs?kind&halflife&vibe
  S->>E: recommend() (no network)
  E-->>S: rows, metrics, profile
  S-->>UI: JSON (gzip)
  UI->>S: tab regains focus after 30 s: GET /api/recs?fresh=1
  S->>T: watermark check, refetch if changed
```

### Frontend files and behaviour

The UI is one page, `static/index.html`, with no build step. Everything under `static/` is served by `server.py` from a suffix allowlist.

| File | Role |
|---|---|
| `index.html` | markup, Alpine bindings, two inline scripts (pre-paint theme, density and request prefetch; a 4 s boot check). Inline scripts are allowed by hash in the CSP |
| `app.js` | the Alpine component `app()`: state, loading, search, feedback, dialogs, helpers for Insights |
| `directives.js` | Alpine directives `x-reveal`, `x-inview` (lazy row mounting), `x-countup`; sets `window.__recomDirectives` |
| `charts.js` | SVG string builders: radar, donut, gauge ring, activity area chart (every value escaped) |
| `tokens.css`, `fonts.css`, `style.css` | design tokens for the dark (default) and light themes, font faces, component styles |
| `alpine.min.js`, `figtree-latin.woff2`, `figtree-latin-ext.woff2`, `favicon.svg`, `notices.txt` | vendored Alpine.js 3.14.1 (loaded with a Subresource Integrity hash), self-hosted Figtree, icon, third-party licence notices (linked from the About dialog) |

- **Boot.** Before first paint an inline script applies the saved theme and density and starts `/api/status` and the first `/api/recs`; `app.js` reuses those requests when the query matches.
- **Lazy row mounting.** Each row mounts its tiles only when it comes within 700 px of the viewport (`x-inview`); a placeholder track of the real height stands in. Without `IntersectionObserver`, or when a script failed to load, rows mount at once. Rows also use `content-visibility: auto`.
- **Persistence.** `localStorage` keeps theme, density, collapsed panels (hero, each row, each Insights card), last view, last kind and taste memory, and nothing else. Reads and writes are guarded, so a blocked store only loses persistence.
- **Accessibility.** Live regions for toasts, search state, loading status and the hidden-titles dialog; an ARIA combobox for search (arrow keys, Enter, Escape); Cmd+K or Ctrl+K focuses search and Alt+Z undoes the last feedback while its toast is up; focus moves to a neighbouring tile after a hide and returns after dialogs; collapsed panels are `inert`; reduced-motion support; a skip link; text alternatives for rings and charts; underlined links. Details are in LLD section 6.5. No screen-reader test was run.
- **Title details dialog (in progress).** `titleDlg` in `index.html` and `go()`, `openTitle()`, `titleReact()` and `copyLink()` in `app.js`. Titles opened from a row carry the row item; titles opened from search carry the extended search result (overview, tagline, tags, genres, runtime, votes, fanart, logo, breakdown, feedback), so both show the same detail. Not run in a browser; styling is missing, so how it looks is unknown.
- **Failure paths.** A `<noscript>` notice and a static banner that appears 4 s after load if Alpine, `app()` or `directives.js` is missing; an in-app banner when only the lazy loader or the charts failed.

## 4. Data freshness

| Tier | Contents | Trigger | Safety TTL |
|---|---|---|---|
| user | watched, ratings, watchlist, titles hidden on Trakt | Trakt `last_activities` watermark changed (watched, rated or watchlisted time of the kind) | 6 h |
| catalog | Trakt recommendations, trending, popular, anticipated, box office (movies) | time | 30 min |
| fill (optional, on demand) | most-played titles for the tags of vibes with fewer than 20 fits; tag names only, no token, no history; at most 50 titles for 40 tags (see LLD 4.3b) | a thin vibe, or 24 h | 24 h |
| derived | related titles of seed ratings, cast of top-rated titles, and the filmographies of the top actors at any memory setting ("credits", fetched inside this tier and stored on disk) | seed set changed, or time | 24 h |

Poll interval: `POLL_SECONDS = 60`, per kind, so an idle app makes two watermark calls a minute. Whether that fits Trakt's
rate limit is UNVERIFIED (Trakt's published limit was not re-checked here; Trakt signals a limit with HTTP 429 and
`Retry-After`, and no rate-limit headers were seen).
Worst-case staleness of "already watched" is the poll interval while Trakt answers; after failures the poller's wait doubles per
failure (120 s, 240 s, 480 s) and stops at 600 s from the fourth failure on; one success resets it. Returning to the tab after 30 s forces an immediate watermark
check (`fresh=1`). The Reload button (`refresh=1`) refetches every tier; bursts of reloads within 30 s of the last completed
forced resync are served by the normal watermark check instead.
The disk cache means a restart costs one watermark call, plus the catalog tier if its 30 minutes have passed and the user
tier if its 6 hours have passed or the watermark moved. A cold start with no cache is a full fetch (measured 12 to 15 s on
one account, see section 11).

## 5. Modeling approach (decision record)

**Decision.** v1 is a statistical, content-based hybrid ranker with a transparent score. It is not a trained ML model, and that is deliberate.

**Why not ML now.**
- Data: one user, about 290 rated shows and 1,320 rated movies (counts recorded at the time of the first review). There are no cross-user interactions, so collaborative filtering, matrix factorisation and two-tower models cannot be trained here.
- The collaborative signal still enters: Trakt's `/recommendations` and `/related` are computed over its whole user base. We use them as candidate generators and as a feature (`source`).
- Every card must say why it is shown. A transparent score gives reasons for free; a learned model needs a separate explanation layer.
- Cold-start free, tunable by the user (taste memory, vibe), and evaluable offline.

**Structure: baseline plus personal deviation** (the "baseline estimate + interaction" shape used by SVD++ style recommenders):
`interest(item) = consensus prior + personal tag affinity + direct feedback similarity + candidate-source prior (+ vibe)`.

**What the data said (measured on this account in the first review; not re-run when this file was revised).**
- Your rating correlates 0.76 (shows) and 0.78 (movies) with Trakt's community rating. This holds on both the bulk-import day and other days, so the import is genuine, not copied.
- A ranker using only the community rating scores holdout AUC 0.99 (shows) and 0.96 (movies) for "8 or higher vs 6 or lower". The personalised tag model scored 0.71 and 0.78.
- Conclusion: consensus is a very strong prior. Personalisation must be judged by **lift over that baseline**, and the profile should learn how you *differ* from consensus.

**Built (S16).** Tag affinity can be trained on the residual `(your rating - community rating) / 1.5` rather than the absolute rating, with the consensus term kept as a separate, explicit feature. `evaluate()` selects the residual profile per kind only if the test set has at least 50 titles and the residual variant's mean Spearman correlation beats the absolute variant's by at least 0.05 (S17).

**Pipeline.** Candidate generation (Trakt recommendations, related, trending, popular, watchlist, anticipated, box office, actor credits) then the never-seen gate then scoring (below) then re-ranking (strategy filters, cross-row dedupe) then the leak guard then the feedback loop (reactions update the profile and the direct-similarity term).

**Estimation.** Exponential time decay with a user-controlled half-life; Bayesian shrinkage (`+1` pseudo-count) so thin evidence stays near zero. The evaluator highlights a best taste-memory setting only when it beats the runner-up by about 1.5 standard errors on a large enough test set (D8); it never changes the slider.

**Evaluation.** Temporal holdout (oldest 80% train, newest 20% test, skipped under 20 test titles), AUC for 8+ vs 6-, always reported next to the community baseline. To add: NDCG@10, per-component ablations, and online signals from feedback (like rate, hide rate per row strategy).

**Roadmap, each step gated on measured holdout lift (at least +0.02 AUC, no coverage drop).**
1. Residual-trained profile (S16): done.
2. Learn the blend weights (logistic or pairwise ranking on the holdout) instead of the hand-set 0.25 affinity, 0.40 quality, 0.15 source, 0.25 vibe, 0.20 feedback.
3. More features: cast, network, year, runtime, language; a regularised linear model.
4. Text embeddings of overviews for semantic vibe and item-to-item similarity.
5. Contextual bandit (Thompson sampling) to balance exploration across rows using feedback.
6. If it ever becomes multi-user: ALS or two-tower collaborative models.

### Scoring details

Per item signal: rating `(r - 5.5) / 4.5` in [-1, 1]; an unrated watch is +0.3 (+0.1 if replayed);
feedback like +0.8, dislike -0.8, seen +0.3. Each signal decays by `0.5^(age / half-life)`.
Tag affinity = `sum(decay * signal) / (sum(decay) + 1)`; the `+1` pseudo-count shrinks thin evidence toward zero.

Candidate score (weights renormalised when a component is inactive):
`0.25 affinity + 0.40 quality + 0.15 source + 0.25 vibe + 0.20 feedback`.
Consensus (quality) carries the most weight because the holdout showed community rating alone reaching AUC 0.96 to 0.99 on this account,
and the best consensus/personal blend put 0.6 to 0.9 of its weight on consensus.
- affinity: mean tag affinity mapped to [0, 1]
- quality: Bayesian average `(v*R + 300*6.8) / (v + 300)` of the community rating, mapped from 5..10 to 0..1, so a low-vote title shrinks toward the prior instead of toward zero
- affinity profile used for scoring: the absolute profile, or the residual profile when the holdout gate selects it (at first review: shows residual, movies absolute; the current choice depends on live data and is not re-verified here)
- source: 0.5 if Trakt recommends it, 0.5 if related to one of your seeds
- vibe: mean over your vibes of the title's best match (mood lexicon, exact tag, family, keyword fallback); see LLD section 4.3a
- feedback: `tanh(2 * sum(signed weight * Jaccard(tags)))` over titles you reacted to, mapped to [0, 1]

The per-item `breakdown` converts five weighted terms into integer percentage shares that sum to exactly 100 (largest remainder);
inactive components read 0. Four terms are the ones summed into the score (consensus `0.40 quality`, taste `0.25 affinity`, source
`0.15 source`, vibe `0.25 vibe`). The feedback term is deliberately not: the score adds `0.20 * feedback`, where a neutral title sits at
0.5, but the breakdown uses only the lift above neutral, `0.20 * (feedback - 0.5)`, and only when it is positive. A pull down (you hid
something similar) or no effect therefore shows 0 instead of a misleading positive "your feedback" share (decision D14, honest score).
The shares are the proportions of the score's reasons, not a re-derivation of the score; the comment in `engine.py` that calls them "the
very terms summed into `total`" is inexact for feedback.

## 6. API contract

All responses are JSON unless noted. `kind` is `shows` or `movies`. The server listens on `localhost:5173` (port fixed in `server.py` and in the Trakt redirect URI). The standard library's default
address family is IPv4, so the socket is on 127.0.0.1 only (`HTTPServer.address_family` was read as `AF_INET`): nothing on the LAN can connect.

### Routes

| Route | Parameters | Success | Errors |
|---|---|---|---|
| `GET /` | none | `index.html` with a `Content-Security-Policy` header | |
| `GET /static/<name>` | `name` matches `[\w][\w.-]*` (no slash, no leading dot) and has suffix `.html .css .js .svg .woff2 .txt` | file, with `ETag` | 404 for anything else |
| `GET /favicon.ico`, `/favicon.svg` | none | `favicon.svg` | |
| `GET /login` | none | 302 to `trakt.tv/oauth/authorize` (PKCE, `state`) | 403 if `Sec-Fetch-Site` is present and not `same-origin` or `none` |
| `GET /callback` | `code`, `state` | 302 to `/` after the token is stored | 400 with a styled HTML page when `code` is missing, `state` is unknown or older than 10 min, or the exchange fails (never JSON) |
| `GET /api/status` | none | `{loggedIn: bool}`; `{loggedIn: true, transient: true}` when Trakt could not be reached during a token refresh | |
| `GET /api/recs` | `kind` (default `shows`), `halflife` days (default 365, clamped 7..36500, integer), `vibe` (cut to 200 characters), `chips` (comma list, first 10 used), `fresh=1`, `refresh=1` | rows, metrics, profile (below) | 400 bad `kind` or `halflife` |
| `GET /api/insights` | `kind`, `halflife` | profile stats, recommendation health, offline quality, freshness (below) | 400 as above |
| `GET /api/search` | `q` (trimmed, cut to 60 characters, fewer than 2 characters returns `{results: []}` without calling Trakt), `halflife` (as above) | `{results: [{id,type,title,year,poster,rating,url,seen,fit, kind,overview,tagline,tags,genres,runtime,votes,fanart,logo,feedback,breakdown}]}`, at most 8 (the second group of fields feeds the title details dialog, decision D25) | 400 bad `halflife` |
| `POST /api/feedback` | JSON body `{kind, id, action, tags, title}`; `action` is `like`, `dislike`, `seen` or `clear`; `id` an integer from 1 to 2^31-1; at most 30 tags of 40 characters kept; title cut to 200 | `{ok: true}` | see below |

`seen` in a search result is `true` or `false`, or `null` when that kind has no cached state yet; `fit` is the same 0..100 score the rows use
(`null` in the same case) and honours the selected taste memory. Feedback and Trakt hides count as seen. `breakdown` is the rows' breakdown for
that title, or `null` when the kind's state is not ready or has no scorer; `feedback` is your action on the title or `null`; `kind` is `shows` or
`movies`; `overview` is cut to 240 characters; `tags` is genres plus subgenres and `genres` genres only; `fanart` and `logo` are `https://` URLs or `null`.

Other methods (`HEAD`, `PUT`, `DELETE` and so on) are not implemented, and the standard library answers 501. Unknown paths give 404 `Not found`.

### Status codes and error bodies

Error bodies are `{"error": "<message>"}` with fixed messages; they never contain a stack trace or exception text. Unexpected errors print the traceback to stderr only.

| Code | When |
|---|---|
| 200 | success |
| 302 | `/login`; `/callback` success |
| 304 | static file whose `If-None-Match` equals the current `ETag` |
| 400 | bad `kind` or `halflife`; invalid feedback body (not an object, missing or unknown `kind` or `action`, bad `id`, non-list `tags`, bad JSON, non-numeric `Content-Length`, a missing one (read as an empty body), a body shorter than declared because the client closed early); `/callback` failure page. A client that stalls mid-body is cut off by the 10 s timeout |
| 401 | `{"error":"login"}`: no or unreadable `tokens.json`, token refresh rejected (400 or 401 from Trakt), or Trakt answered 401 to a data call (a token revoked before expiry) |
| 403 | wrong `Host` (`bad host`); cross-site request (`cross-site request blocked`); feedback POST without an exact local `Origin` (`bad origin`) |
| 404 | unknown path or static name; unknown POST path |
| 409 | feedback limit reached: a new id beyond 5000 entries for that kind (updates and `clear` still work) |
| 413 | feedback body over 8192 bytes or negative `Content-Length` |
| 415 | feedback `Content-Type` is not `application/json` |
| 429 | Trakt rate limit, after one retry; carries `Retry-After` (Trakt's value, clamped to 1..60 s, 5 if missing) |
| 500 | `server not configured` when `.env` is missing; `feedback.json is unreadable, so feedback was not saved. Restore a backup (bin/recom backup keeps copies).` when a feedback write meets a corrupt, non-object, malformed or newer `feedback.json` (a fixed message, never the parser's text); `internal error` for everything else, including a disk or permission error on the feedback write and any exception inside the engine |
| 502 | Trakt answered another HTTP error: `Trakt returned <code>` |
| 503 | `Trakt unreachable`: network error, timeout, or a failed token refresh that is not a rejection |
| 501 | HTTP method not implemented (stdlib default) |

### Request validation

- **Host.** Every route, GET and POST, requires `Host` to be `localhost:5173` or `127.0.0.1:5173` (case-insensitive); anything else is 403 `bad host`. This stops DNS rebinding. `[::1]` is deliberately not accepted: the server is IPv4 only, so a browser at `http://[::1]:5173` is refused at connection level, and a request that arrives with a `Host: [::1]:5173` header gets the 403.
- **Cross-site GETs.** On `/api/*`, a `Sec-Fetch-Site` other than `same-origin` or `none`, or an `Origin` that is not one of the two local origins, is 403. Every `/api/*` request must also carry `X-Recom: 1` (403 `missing X-Recom header` otherwise); the app's fetches send it, and a page on another site cannot send a custom header without a CORS preflight, which the server never answers. `/login` applies only the `Sec-Fetch-Site` check (so a web page cannot flood the pending OAuth states). `/callback` has no such check because it arrives as a cross-site navigation from trakt.tv; the unguessable `state` is its guard.
- **Feedback POST.** In order: Host, an unknown POST path (404), `Origin` must be exactly `http://localhost:5173` or `http://127.0.0.1:5173` (a missing Origin is rejected), `Sec-Fetch-Site`, `X-Recom: 1`, `Content-Type: application/json` (forces a CORS preflight cross-origin), `Content-Length` at most 8192, then body validation. Store failures (cap, corrupt file, disk errors) are reported as 409 or 500, never as 400. Reads are different: a corrupt `feedback.json` does not fail `/api/recs`, `/api/search` or `/api/insights`; they carry on without feedback and `/api/recs` reports why in `metrics.feedback_error` (below).
- **Timeouts.** Each connection has a 10 s socket timeout, so a client that declares a body and stalls cannot hold a thread.

### Response headers

Every response carries `Content-Type`, `Content-Length`, `Vary: Accept-Encoding`, `X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY` and `Referrer-Policy: no-referrer` (also on 403 and 404). `Cache-Control` is `no-store` for JSON and
`no-cache` for everything else, except fonts and `alpine.min.js`, which use `max-age=86400, must-revalidate`.

The HTML page also carries this Content-Security-Policy (the hash is computed from the inline `<script>` blocks of the current `index.html` on each request):

```
default-src 'self'; img-src 'self' https://*.trakt.tv data:;
script-src 'self' 'unsafe-eval' 'sha256-<inline script hash>'; style-src 'self' 'unsafe-inline';
connect-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'
```
`'unsafe-eval'` is there because Alpine's standard build evaluates expressions at run time (the security re-audit's reading; not
tested by removing it). `'unsafe-inline'` for styles covers Alpine's inline `style` bindings. The policy is therefore weak against injected
HTML; this is an accepted, documented risk (the `csp()` docstring). The mitigations are that Trakt text is rendered with `x-text` and links are
built from fixed `https://trakt.tv` prefixes. `x-html` is used in one place only, the Insights chart builders in `charts.js`, which escape every
dynamic value (tested); keep it out of other templates. Alpine's CSP build is a possible later change.

### Compression and conditional requests

Bodies over 1024 bytes are gzip-compressed (level 5) when `Accept-Encoding` allows `gzip`, `x-gzip` or `*` and does not give it `q=0`.
Static files carry `ETag` (first 16 hex characters of the SHA-256 of the file); a matching `If-None-Match` (a single value; no list parsing) returns 304 with no body.
The ETag is computed on the uncompressed bytes.

### Response shapes

`/api/recs`:
```
{ rows:[{id,title,subtitle,strategy,items:[Item]}],
  profile_url: string|null,
  metrics:{leaks_dropped,feedback_error,pool_size,rows,titles_shown,diversity,coverage,novelty,feedback:{like,dislike,seen}},
  profile:{loved:[{tag,affinity}],disliked:[{tag,affinity}],watched,rated},
  chips:[string],            # the 24 most common tags in the scored pool
  vibe:[{text,tags,keywords,matches}],   # how each vibe was read; [] when no vibe is set
  hidden:[{id,title,action}] }   # feedback hides, newest first
Item = {id,title,year,poster,fanart,logo,tags,rating,votes,overview,runtime,url,score,why:[string],
        breakdown:{consensus,taste,source,vibe,feedback,labels:{...}},feedback}
```
- Row `strategy` is one of `blend`, `vibe`, `watchlist`, `because`, `genre`, `actor`, `subgenre`, `trending`, `anticipated`, `theaters`, `gems`.
- `poster`, `fanart` and `logo` are `https://` URLs on Trakt's image host or `null`.
- `breakdown` values are integers summing to 100 (all 0 if there is nothing to share); `labels` holds one plain-language line per component.
- Only the first row keeps `fanart`, `logo` and the full 240-character `overview`; items in later rows have `fanart` and `logo` set to `null` and the overview cut to 120 characters.
- `metrics.leaks_dropped` counts titles the runtime guard removed (expected 0).
- `metrics.feedback_error` is `null`, or a message when `feedback.json` could not be read and the answer was computed without feedback (restore a backup with `bin/recom`). The text is built from the `SchemaError`, so it can include the JSON parser's message and the entry that failed; it travels in a normal 200 body. A degraded answer is never memoised. The UI does not display this field, and its feedback toast shows only a generic "Couldn't save feedback" when a write fails.
- The `breakdown.feedback` share counts only a pull up from your likes; see section 5.

`/api/insights`:
```
{ profile:{watched,rated,avg_rating,avg_runtime,rating_hist:[10],crowd_gap,agree_pct,
           genres:[{tag,affinity,exposure}],subgenres:[...],decades:[{decade,count}],
           languages:[{lang,count}],actors:[{name,n,slug}],activity:[{month,watched,rated}]},
  recs:<metrics above>,
  quality:{holdout,positives,negatives,low_confidence,baseline,best,best_alpha,profile_target,
           curves:[{label,days,absolute:{auc,resid_corr,alpha,blend_auc},residual:{...}}]},
  freshness:{tiers:[{name,fetched_at,ttl,driver}],last_check,poll_seconds,now} }
```
`languages` holds the top 5, `activity` the last 18 months, `genres` the top 10 and `subgenres` the top 8. `quality` has no curves when the
holdout has fewer than 20 titles.

## 7. Dashboard metrics

Profile: counts, average rating, rating histogram, you versus the crowd (average gap and share within one point), top genres and subgenres with affinity and exposure,
decades, languages, recurring actors, monthly activity.
Recommendation health: pool size, titles shown, diversity (1 minus mean pairwise tag overlap of top picks),
coverage (share of your top genres that appear in some row), novelty (inverse log popularity), feedback counts.
Quality: holdout AUC per taste-memory setting against a "community rating only" baseline; the best setting is highlighted only when the data supports one.
Freshness: per tier age, safety TTL, driver, last watermark check, poll interval.

## 8. Security and privacy

- Binds to `localhost` only. Every route validates `Host`; API routes validate `Origin` and `Sec-Fetch-Site` and require `X-Recom: 1`; feedback POST requires an exact local `Origin` and a JSON content type (section 6).
- Tokens in `tokens.json`, the cache in `cache/` (directory 0700) and `feedback.json` are written atomically through a fresh 0600 temporary file (created exclusively, so a pre-existing or linked file is never reused), then renamed. All are gitignored with `.env`. A file created by an earlier build keeps its old mode until Recom next writes it, and Recom never writes `.env`.
- PKCE: no client secret exists. A random 64-byte verifier per login, a random `state` checked and consumed on callback, at most 20 pending logins kept in memory, each valid 10 minutes.
- Refresh tokens are single use: refreshing returns a new access token and a new refresh token, and a lock serialises it. Trakt access tokens were observed to last 7 days (`expires_in` 604800, tested live; see `docs/product/RELEASE_READINESS.md`), and Recom refreshes when less than an hour is left, so a refresh happens about weekly.
- Static files come only from `static/`, by a validated name and a suffix allowlist (no dotfiles, no subdirectories).
- `bin/recom` runs under `umask 077`, so `.run/recom.pid`, the log and the backups are private; `.run/`, `*.tmp`, `*.bak`, `.env.*` and `tokens*.json` are gitignored, and `bin/check` fails if a secret-named file is tracked, staged or loose. The check does not read file contents or history.
- The one third-party script is self-hosted, pinned to an exact version and loaded with a Subresource Integrity hash. Fonts are self-hosted. Licences are in `static/notices.txt`.
- The CSP limits where the page can load images from (itself, `*.trakt.tv`, `data:`) and sends scripts' network calls to the local server only (`connect-src 'self'`). Links to trakt.tv open in a new tab with `rel="noopener"`.
- What leaves the machine: calls from the Python server to `api.trakt.tv` (history, ratings, watchlist, recommendations, related titles, search text, OAuth), and image requests from your browser to Trakt's image CDN. The browser also goes to `trakt.tv` for sign-in and for links you click. No analytics, no telemetry, no CDN scripts or fonts. Nothing is written to Trakt except OAuth token exchanges.
- Feedback stays in `feedback.json`. Browser `localStorage` holds only theme, density, collapsed panels, last view, last kind and taste memory.
- A local process on the same machine can call the API if it sends `X-Recom: 1`; that is accepted for a single-user local-first tool. Repeated `refresh=1` calls are coalesced by a 30 s cooldown, and search is rate limited (below).

## 9. Known limits and upgrade path

- Tag-level taste is coarse. Next step: add cast and network features to the profile, then item embeddings from overviews.
- Source mix is Trakt-only. Next step: more candidate generators such as `/shows/recommended/weekly` or `/shows/played/weekly`.
- Offline AUC measures ranking of rated titles, not the surfaced rows; add a click and like-rate log to evaluate rows online.
- Only one browser engine (the in-app Chromium) has been exercised. Supported-browser minimums come from `docs/product/BROWSER_COMPAT.md` and are UNVERIFIED. The audit's three small fallbacks (`color-mix`, `aspect-ratio`, `<dialog>` guard) are in the code; the `.row:has()` rule has none.
- The shows evaluation is low confidence (few low ratings in the holdout, 10 at the first review).
- No `/api/health`, no request timing or Trakt call counters, no automated end-to-end browser test.

## 10. Implementation plan (as executed)

| Step | Owner | Acceptance | Status |
|---|---|---|---|
| 1 Engine tiers, rows, insights, evaluation | main | `recommend()`, `insights()` return the contract above on real data | done |
| 2 Server: `/api/insights`, poller, params, gzip | main | endpoints return contract; poller refreshes without blocking requests | done |
| 3 UI: rows (carousels), compact cards, insights tab | subagent A | renders all strategies; feedback works optimistically; no console errors | done |
| 4 Offline tests | subagent B | fixtures only; covers watched-never-recommended, decay, feedback, rows, eval; all pass without network | done; grown to 163 Python and 45 JS tests (1 Python test fails in the last run, see section 11) |
| 5 End-to-end verification in browser | main | both kinds load; toggle, slider, vibe, feedback verified | done by hand, not automated |
| 6 LLD | main | module-by-module spec with data structures and algorithms | done |

## 11. Production-grade considerations

**Service levels (targets, and what was measured earlier; not re-run when this file was revised).**
- Warm `/api/recs`: p95 under 100 ms target (scoring measured at 5 to 9 ms; serialisation and gzip dominate).
- Cold start: first sync under 20 s target (measured 12 to 15 s with credits prefetch on one account); after that, a restart costs one watermark call plus any stale tier.
- Invariant: zero already-watched titles in any row. Measured 0 across rows and the whole candidate pool on real data, and enforced at run time by the leak guard.
- Browser performance on one machine and one browser (`docs/product/RELEASE_READINESS.md`, G3): first paint 52 ms, largest paint 108 ms, no long tasks. Not re-measured on a slower profile.

**Failure modes and degradation.**

| Failure | Behaviour |
|---|---|
| Trakt unreachable or 5xx during a poll | Keep serving the last good state (copy-on-write); the poller backs off (doubling per failure, 600 s from the fourth failure) |
| Trakt unreachable or failing during a request that needs the network | 503 `Trakt unreachable` (network, timeout) or 502 `Trakt returned <code>`; the UI shows an error banner with Try again |
| 401, rejected token refresh, unreadable `tokens.json` | 401 `login`; the UI shows the connect screen; the poller keeps polling at the normal cadence and notices a new login |
| Token refresh fails for another reason (5xx, timeout) | Not a logout: `/api/status` answers `{loggedIn: true, transient: true}`; data routes answer 503 |
| 429 | `trakt.call` waits `Retry-After` (at most 5 s, 1 s if missing) and retries once; a second 429 reaches the server, which answers 429 with `Retry-After` (Trakt's value clamped to 1..60 s, 5 if missing); the poller counts it as a failure and backs off. Never exercised against a real Trakt 429 |
| One tier fetch fails | The tiers that succeeded are kept and published; the failed tier keeps its previous value. Watchlist and Trakt-hidden fetches are optional: on failure the previous list is kept |
| Corrupt cache | Ignored and rebuilt by a full fetch (also when `STATE_VERSION` differs) |
| Corrupt, non-object, malformed-entry or newer `feedback.json` | `SchemaError`: the file is never overwritten. Reads (`/api/recs`, `/api/search`, `/api/insights`) continue without feedback and `/api/recs` sets `metrics.feedback_error`; feedback writes return 500 with a fixed "feedback.json is unreadable" message until a backup is restored (`bin/recom backup` only backs up a file the server would accept) |
| Feedback cap reached | 409 for new entries; updates and clears still work |
| Poster CDN missing | Typographic placeholder card |
| A script fails to load | A banner asks for a reload; rows mount without lazy loading |

**Consistency.** Per-kind lock, one writer; readers see an immutable snapshot because `sync()` builds a new dict and swaps it at the end.
Each tier that succeeds is published immediately, so a later tier failing does not discard it.

**Observability.** `/api/insights` exposes freshness and quality; `metrics.leaks_dropped` exposes the guard and `metrics.feedback_error` a degraded feedback read; leak-guard drops, ignored-feedback warnings and unexpected exceptions go to stderr (`.run/recom.log` under `bin/recom`, rotated at start above 5 MB, `bin/recom logs -n N` to read it). No `/api/health`, request timing or Trakt call counters yet.

**Testing.** 163 Python tests (`python3 -B -m unittest discover -s tests`, about 5 s) and 45 Node tests (`node --test tests/js/*.test.js`; the directory form `node --test tests/js/` fails on Node 22), all offline. `bin/check` runs both plus a compile check, a JS syntax check and a secrets guard, and `bin/check install-hook` installs it as a pre-commit hook. Python split: `test_engine.py` 26, `test_engine_extra.py` 22, `test_release.py` 42, `test_server.py` 54, `test_trakt.py` 11, `test_assets.py` 8. JS split: `app.test.js` 34, `charts.test.js` 11. All counts were taken by running the suites when this file was revised.

**State of the suites when this file was revised: Python 162 pass and 1 fail; JS 45 pass.** The tree was being edited by other sessions while this was written (135 tests became 147 and then 163 between runs, and a different set of tests failed each time), so this is a snapshot; re-run before relying on it. The one failure, `test_every_static_class_in_index_html_has_a_rule`, is real and open: the in-progress title details dialog uses classes (`title-chips`, `title-fanart` and others) with no CSS rule yet. Failures seen earlier in the same session and not present in the last run: three tests that lagged the code (a generic `internal error` body expectation, a literal command string in `bin/check`, a temporary repo without `feedback.py`), and two new `bin/` tests (`bin/recom stop` waiting for a stub process, and the secrets guard on an unignored file) that failed in one run and passed in the next; the cause was not investigated here (UNVERIFIED). `bin/check` stops at the first failing step.

Covered: never-recommend-seen through HTTP and in the engine, the guard, decay, feedback, row dedupe, AUC edge cases, every route's Host and Origin handling, status mapping, feedback limits, schema versions, token handling and 429 retry, the release scripts, vendored-file hashes, token contrast, CSS class coverage, and the frontend state logic and chart builders. No test touches the network. Not covered: a real browser (no end-to-end suite), real Trakt, a real 429, and the `breakdown`, `breakdownText` and `ringLabel` functions in `app.js` (no JS test). `tests/js/harness.js` still documents the directory form of the Node command.

**Threat model (STRIDE, short).** Spoofing: PKCE and `state`; Host check. Tampering: feedback POST requires an exact local `Origin` and JSON; static served by validated name. Repudiation: n/a (single user). Information disclosure: localhost bind, files 0600, gitignored, no Referer sent, no third-party requests. Denial of service: bounded parameters (vibe 200 characters, 10 chips, query 60 characters, feedback body 8 KB), 10 s socket timeout, search cache and rate limit (5 min cache of 200 queries, at most 2 upstream searches at once, 0.15 s apart), 30 s refresh cooldown. Elevation: no Trakt write scope used. The security re-audit found no exploitable issue (section 12).

**Schema versioning.** `feedback.json` carries `"version": 1`; a file without the key counts as version 1. A version bump needs an entry in `feedback.MIGRATIONS`; migrations run in memory on every read, and the old file is copied to `feedback.json.v<old>.bak` before the first write after a migration. The cache carries `STATE_VERSION` (3) and is discarded on mismatch. The feedback policy and a release blocker rule for unmigratable changes are in the `feedback.py` docstring and `CHANGELOG.md`.

**Path to multi-user (not in v1).** Per-user state in a database, a shared Trakt rate-limit budget with a job queue for syncs, Redis for hot caches, a feature store for profile vectors, a model registry with offline promotion gates, and per-user feedback logs for online evaluation.

## 12. Review log

### Early reviews (advisor model)

Reviewer: an independent advisor model, given the full working transcript, in two passes.

**Pass 1, architecture.** Approved the tiered freshness, background poller, copy-on-write state and dashboard. Required changes, all done:
1. Run the rewritten engine before freezing the API contract. Done: both kinds sync, every strategy row appears, 0 seen titles across rows and the full pool, insights keys match the contract.
2. Remove network access from the request path. Done: actor credits are prefetched in the derived tier and persisted; a test poisons `trakt.call` and `recommend` still works.
3. Make `sync()` copy-on-write. Done.
4. Check whether the bulk-imported ratings invalidate decay and the holdout. Done: 33% (shows) and 42% (movies) of ratings share one date, but they correlate 0.74 to 0.79 with community rating exactly like the rest, so they are genuine ratings with one timestamp.
5. Fix the Mermaid line breaks. Done.

**Pass 2, modeling.** Verdict: approve the statistical, content-based hybrid for one user with no cross-user data, with changes. Done:
1. The evaluator must test the model that ships: it now grid-searches `alpha * consensus + (1 - alpha) * personal` and reports baseline, personal-only and best blend side by side.
2. Judge personalisation on a residual target, not a noisy AUC lift: reported as Spearman of the personal score against `your rating - community rating`.
3. Replace the votes multiplier with a Bayesian average: done.
4. Re-set the weights from the evidence: consensus now carries 0.40 and affinity 0.25.

**What the data said (first review).** Community rating alone reached holdout AUC 0.985 (shows) and 0.961 (movies). For movies (265 held-out titles) tag taste added nothing beyond consensus (blend 0.963, residual correlation near 0), so the absolute profile was kept and taste memory showed no clear winner. For shows, a profile trained on the difference from the crowd had real signal (correlation about 0.27 to 0.30, blend 0.99), so it was selected automatically, but the test set had only 10 low ratings and was flagged low confidence. In practice personalisation here comes from candidate generation, the never-watched filter, strategy rows and feedback more than from tag scoring. These figures are not re-run here.

### Later review rounds

Source for this part: `docs/product/` (decision log, scorecard, release readiness, sign-off, the work orders) and the code. Counts below are the ones recorded there.

**Round 1: five-reviewer audit, 70 findings.** Five specialist reviewers audited the product (backend and security, frontend, design, performance, accessibility among them). The work orders handed to the three build teams (frontend, design, backend and QA) total 89 assigned items against 70 findings, because findings marked SHARED appear in more than one team's order; the difference was not reconciled item by item. Recorded outcomes (scorecard): Frontend 41 assigned (8 high, 20 medium, 13 low), all 8 high closed, 19 of 20 medium closed or handed off, about 11 of 13 low closed, tile rewrite deferred as unverifiable without a browser; Design 34 assigned (9, 21, 4), reported complete but not itemised; Backend and QA 14 assigned (1, 7, 6), 1 of 1 high, 7 of 7 medium and 5 of 6 low closed, the poster-URL item deferred. What it changed in the code: lazy row mounting after the lag report (D11), contrast tokens, Host and Origin validation, 429 handling, transient-error handling, feedback schema versioning and `version` key.

**Round 2: cross-team peer review, 64 findings.** Reviewers from a different team than the author reviewed each team's diff, plus a security re-audit, an accessibility audit and a QA gap analysis: 64 findings across six reviewers, 6 of them high (Frontend 21: 1 high, 11 medium, 9 low; Design 16: 1, 7, 8; Backend and QA 28: 4, 13, 11). The verdict on each team was approve with changes.
- **A missed release blocker.** The peer review found that the runtime seen-title leak guard, promised in D15, had never been built and had not been in any work order. It was then built (D23): `engine._guard_identities` rebuilds every seen, rated, hidden and Trakt-hidden identity from the raw state, deliberately sharing no variable with the per-candidate gate, and `recommend()` drops, logs and counts (`metrics.leaks_dropped`) any title that gets through, including actor-credit rows. The QA lead's high findings led to the HTTP-level tests that poison every candidate source, to Host and Origin tests on every route, and to the feedback cap and store-failure tests, which also fixed a real defect: a full or corrupt feedback store was reported as 400 and is now 409 or 500.
- **Security re-audit: no exploitable issue.** It raised nine hardening items (3 medium, 6 low): `/login` could be driven by any web page to evict pending OAuth states; no Content-Security-Policy; no socket timeout on handlers; an unlocked pending-login dict; predictable temporary file names for secret files; no content-type requirement on the feedback POST; dotfiles servable from `static/`; requests without `Origin` accepted. The code now has the `/login` Sec-Fetch check, the CSP, the 10 s timeout, the lock, exclusive 0600 temporary files and a 0700 cache directory, the JSON content type requirement, the suffix allowlist, and a refresh cooldown. The pinned Alpine.js hash was verified.
- **Accessibility audit.** 11 findings (1 high, 7 medium, 3 low) in the work orders. The accessibility behaviours in section 6 of LLD.md (live regions, combobox, focus return, Cmd/Ctrl+K in place of a single-key shortcut per D22) are what is in the code. A contrast check of 12 text and UI pairs in both themes passed (lowest 4.91:1, computed by the CPTO from token values). No screen-reader test was run and the accessibility checker plugin did not run, so conformance is not claimed.
- **QA gap analysis.** Found the central invariant untested through HTTP and the frontend logic untested. The Python suite grew from 28 to 61 tests in the first fix round and to 163 now; 45 Node tests for the frontend were added.
- **Fixes recorded:** Design high 1 of 1, medium 7 of 7, low 5 of 8 fixed and 3 rejected with evidence. Frontend high and medium done. Backend and QA's round was still running when the scorecard was written; the code and test counts above are the evidence for what landed.

**Final pass (a last review of the newest changes by integration, API, accessibility, release and security reviewers).** No total is recorded here: the work orders list the findings, and this document counts only what can be seen in the code. Visible in the code now:
- Release hygiene: `.run/`, `*.tmp`, `*.bak`, `.env.*` and `tokens*.json` are gitignored; `bin/recom` checks that a pid file belongs to this repo's `server.py` before trusting or signalling it, waits for exit on stop, polls the port on start, rotates the log, runs under `umask 077`, has `logs -n N`, and validates `feedback.json` before backing it up; the secrets guard also looks at untracked files and nine sample paths; `VERSION` falling back to `0.0.0` prints a warning.
- Feedback store: every entry is validated on load; reads degrade with `metrics.feedback_error`; a failed write returns a clear 500; the CSP weakness is documented in the `csp()` docstring.
- Scripted checks in `tests/test_assets.py`: vendored-file hashes, SRI match, contrast and class coverage.
- Honest score: the breakdown counts only a positive feedback lift, its labels are rendered in the hero, and the ring label says "largest parts" unless one part is a majority.
- Accessibility and first-run: the breakdown title is an `h2`, a `<noscript>` notice and a boot-failure banner outside Alpine, a `role=status` loading region, first-sync copy shown only before any data has arrived, `.link` underlined at rest, a visible chevron on the "How match works" legend which stays available in compact density, and Escape handling in the dialog fallback.

Not landed, as far as the code and tests show: JS tests for `breakdown()` and `ringLabel()` (none exist), and the `harness.js` comment still gives the directory form of the Node command. One reviewer reported a single unexplained 17 minute wall-clock run of the Python suite at 0% CPU; it did not reproduce and its cause is UNVERIFIED.

**Release status.** `docs/product/SIGNOFF.md` records a conditional go for personal use and lists 127 passing tests; the count at the last run is 163 with 1 failing (section 11), so that sign-off line is out of date. At the time of writing a final peer review of the latest changes and the owner's acceptance walkthrough were still open. The repository now has three commits (the sign-off says nothing was committed), and the working-tree changes described here were uncommitted when this file was revised.

### Open items and limits

- The research subagent could not run (auto mode rejected the Agent call because a hook rewrote its prompt), so the endpoint research was done directly: every endpoint below was called read-only with the user's token and returned data. Public third-party apps were not surveyed.

**Verified Trakt endpoints and what is built from them.**

| Endpoint | Result on this account | Status |
|---|---|---|
| `/sync/watchlist/{kind}` | 100 shows, 62 movies | built: watchlist row |
| `/users/hidden/recommendations` | 1 show hidden on Trakt | built: gate |
| `/{kind}/anticipated` | works | built: row |
| `/movies/boxoffice` | works | built: "In theaters now" row |
| `/users/settings` | returns the profile slug | built: profile link |
| `/shows/recommended/weekly`, `/shows/played/weekly` | work | not built: candidate generators |
| `/calendars/my/shows/...` | 15 episodes in 7 days, but only for shows already followed | not built: belongs to an "up next" feature, not recommendations |
| `/sync/playback/episodes` | empty | not built: "continue watching" |
| `/lists/trending`, `/genres/shows` | work | not built: curated-list rows, genre taxonomy |
| rate-limit headers | none returned; Trakt signals limits with 429 and `Retry-After` | handled: one capped retry, then 429 to the client |
- Shows evaluation is low confidence (10 negatives at the first review); revisit as more shows are rated.
- Deferred: `/api/health`, NDCG@10, and automated end-to-end browser tests (the UI was verified by hand; the JS logic has unit tests).
