# Changelog

All notable changes to Recom are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/) for a local app (see `docs/product/OPERATIONS.md` section 5).
Every entry ends with a **Data** line: whether the upgrade resyncs the cache, migrates `feedback.json`, or touches no data.
The version in the top entry must equal the `VERSION` file (a test enforces this).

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
