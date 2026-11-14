# Operations runbook and release-engineering plan (gap G8, with G18)

Scope: running Recom on one Mac for one user. Grounded in `server.py`, `engine.py`, `trakt.py`, `feedback.py` and `README.md` as read. Anything not verified is marked UNVERIFIED. Scripts below are proposals only; none exist yet.

Facts the runbook relies on:
- One process: `python3 server.py`, listening on `localhost:5173` (`PORT` is a constant in `server.py`; the redirect URI in `trakt.py` is hard-coded to match). Two daemon threads (`refresher`) poll Trakt every `POLL_SECONDS` = 60.
- Local state, all gitignored: `.env`, `tokens.json` (0600), `feedback.json`, `cache/shows.json`, `cache/movies.json` (dir 0700). Writes go through `feedback.write_private` (temp file, then `os.replace`), so a crash mid-write does not leave a half file.
- `log_message` is silenced. The only log output is to stderr: a traceback for unexpected errors, `WARNING leak guard dropped ...` from `engine.py`, and the startup line `Recom running at http://localhost:5173`. There is no `/api/health` (that is G14) and no log file.
- The repo has zero commits (G1). Nothing below that needs git works until the first commit.

## 1. One-command start and stop (shipped as `bin/recom`)

Status: `bin/recom` and `bin/check` now exist and are the source of truth; the script text below is the original proposal and may differ in detail. `.run/` and other local files are listed in `.gitignore`.

Proposed `bin/recom` (about 25 lines; chmod +x). Foreground-safe, background by default, PID file in `.run/` (add `.run/` to `.gitignore`):

```sh
#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p .run
PID=.run/recom.pid; LOG=.run/recom.log
alive() { [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2>/dev/null; }
case "${1:-start}" in
  start)
    alive && { echo "already running (pid $(cat $PID))"; exit 0; }
    [ -f .env ] || { echo "missing .env (see docs/product/OPERATIONS.md section 2)"; exit 1; }
    lsof -nP -iTCP:5173 -sTCP:LISTEN >/dev/null 2>&1 && { echo "port 5173 in use"; exit 1; }
    nohup python3 -B server.py >>"$LOG" 2>&1 & echo $! >"$PID"
    sleep 1; alive && echo "Recom at http://localhost:5173 (log: $LOG)" || { echo "failed, see $LOG"; exit 1; } ;;
  stop)   alive && kill "$(cat "$PID")"; rm -f "$PID"; echo stopped ;;
  status) alive && echo "running pid $(cat $PID)" || echo "not running" ;;
  logs)   tail -n 100 -f "$LOG" ;;
  *) echo "usage: recom start|stop|status|logs"; exit 2 ;;
esac
```

Notes: `kill` sends SIGTERM; the server has no signal handler and all writes are atomic, so stopping is safe at any time. The log grows without bound; rotate by `mv .run/recom.log .run/recom.log.1` while stopped (a launchd or soak run will want a size cap, see section 8).

Optional launchd agent (proposal, `~/Library/LaunchAgents/local.recom.plist`, not created): `Label local.recom`, `ProgramArguments` = `/usr/bin/env python3 -B /Users/ayushatray/Documents/GitHub/trakt-recom/server.py`, `WorkingDirectory` = repo path, `RunAtLoad` true, `KeepAlive` true, `StandardErrorPath` and `StandardOutPath` = `.run/recom.log`. Load with `launchctl bootstrap gui/$(id -u) <plist>`, unload with `launchctl bootout gui/$(id -u)/local.recom`. Use the agent OR the script, never both (port clash). Use an absolute python path if launchd's PATH lacks the right 3.x (UNVERIFIED which Python it would pick).

## 2. First-run checklist

1. Python 3 installed (developed on 3.13.9). No pip dependencies.
2. Create a Trakt app at https://trakt.tv/oauth/applications. Redirect URI must be exactly `http://localhost:5173/callback` (matches `REDIRECT_URI` in `trakt.py`; `127.0.0.1` will not match). No client secret is needed (PKCE).
3. Create `.env` containing one line `TRAKT_CLIENT_ID=<id>` (parsed by line prefix, no quotes, no spaces around `=`). The file is re-read on every API call, so editing it needs no restart.
4. `bin/recom start` (or `python3 server.py`), open http://localhost:5173, click **Connect Trakt**, approve. The callback writes `tokens.json`.
5. Verify: `curl -s localhost:5173/api/status` returns `{"loggedIn":true}`. First load runs a full history fetch for shows and movies in the background; recommendations return once the first sync finishes. Duration for a large account is UNVERIFIED (G3 will measure it).
6. Check permissions: `ls -l tokens.json` shows `-rw-------`.

Missing `.env` shows as HTTP 500 `server not configured` on API calls, with a `FileNotFoundError` traceback on stderr.

## 3. Reset login, back up, restore, what is safe to delete

| File | Holds | If deleted | Back up? |
|---|---|---|---|
| `tokens.json` | Trakt access and refresh token | Logged out; log in again. Safe. | Not needed; treat as a secret, never copy to cloud or git |
| `feedback.json` | Your likes, dislikes, seen, with tags and titles (the only data that cannot be rebuilt) | Taste adjustments lost permanently | Yes |
| `cache/*.json` | Copy of Trakt data | Rebuilt by a full refetch on next sync (slower first load). Safe. | No |
| `.env` | Client id | App returns 500 until restored. Safe to recreate from the Trakt app page. | Note the id elsewhere |

- Reset login: stop the server, `rm tokens.json`, start, click Connect Trakt. Also revoke in Trakt settings (Connected apps) if the machine is shared. A corrupt or incomplete `tokens.json` is already treated as logged out (`_read_tokens`).
- Backup (server can stay running; writes are atomic renames): `mkdir -p ~/Backups/recom && cp feedback.json ~/Backups/recom/feedback-$(date +%Y%m%d).json`. Propose adding this to `bin/recom backup`. Keep the last 5.
- Restore: stop the server, copy the backup over `feedback.json`, start. Validate first with `python3 -c "import json;json.load(open('feedback.json'))"`. A corrupt `feedback.json` makes every feedback POST return 500 and recommendations fail on read (the store does not catch parse errors); restoring fixes it.
- Cache reset: stop server, `rm -r cache/`, start. Safe at any time; `cache/` is recreated 0700.
- Feedback cap: 5000 entries per kind; beyond that POST returns 409 `feedback limit reached`.

## 4. Upgrade procedure and schema version policy

Procedure: (1) `bin/recom backup`; (2) `git pull` or checkout the tag; (3) run the section 6 checks; (4) `bin/recom stop && bin/recom start`; (5) hard-refresh the browser (HTML is `no-cache`, `alpine.min.js` and fonts are cached 1 day with revalidation; the CSP hashes are recomputed per request, so editing inline scripts needs no extra step); (6) check `/api/status` and open both Shows and Movies. Rollback: checkout the previous tag and restore the backup (cache is disposable).

Schema versions today:
- Cache: `STATE_VERSION = 3` in `engine.py`. On mismatch `sync()` discards the cached state and refetches everything. This is a safe, self-healing policy. Rule: bump it in the same commit as any change to the cached state shape; mention it in the changelog ("first load after upgrade is a full resync").
- Feedback: NO version field (`feedback.json` is `{kind: {trakt_id: {action, tags, title, at}}}`). Because this file is irreplaceable, propose (G14, small): write a top-level `"_v": 1` key, have `_read` ignore unknown top-level keys that are not in `engine.KINDS`, and require a one-way, backup-first migration function for any future shape change. Never auto-discard feedback the way the cache is discarded. Until that lands, any change to the feedback shape is a release blocker unless it is backward compatible.
- Tokens: shape is dictated by Trakt (`access_token`, `refresh_token`, `created_at`, `expires_in`); unreadable means logged out, which is acceptable.

## 5. Changelog and semantic versioning proposal

- Add `CHANGELOG.md` in Keep a Changelog format (Added, Changed, Fixed, Removed, plus a mandatory "Data" line: cache resync, feedback migration, or none).
- Semantic versioning for a local app: MAJOR = a change that needs manual action or can lose local data (feedback format, redirect URI or port change, Python minimum); MINOR = user-visible features; PATCH = fixes. First release `1.0.0` once P0 gaps close; tag `v1.0.0`.
- Single source of truth: add `VERSION = "1.0.0"` in `server.py`, and use it in `trakt.py`'s User-Agent (currently hard-coded `trakt-recom/0.2`, which is stale) and, with G14, in `/api/health`. Ship a test that the changelog top entry equals `VERSION`.
- Commit style: conventional prefixes (`feat:`, `fix:`, `docs:`, `chore:`) so the changelog is derivable. No commit exists yet (G1), so start history with one baseline commit.

## 6. Local pre-commit and test-run checklist

Run from the repo root; all must exit 0. Propose a single `bin/check` wrapper and a git `pre-commit` hook that calls it (setup-pre-commit skill can generate it).

1. Offline Python tests: `python3 -B -m unittest discover -s tests` (test files: `test_engine.py`, `test_engine_extra.py`, `test_server.py`, `test_trakt.py`). Must be 100% pass; no network or tokens needed. Runtime UNVERIFIED.
2. Compile check: `python3 -B -m py_compile server.py engine.py trakt.py feedback.py`.
3. JS syntax: `for f in static/*.js; do node --check "$f"; done` (Node is at `/usr/local/bin/node`; `alpine.min.js` can be skipped or checked against its pinned hash).
4. Scripted checks from G11 (to be written as `tests/test_release_checks.py`): pinned `alpine.min.js` SHA-256 equals the recorded value; every class used in `index.html` exists in `style.css`; theme contrast ratios from `tokens.css` meet WCAG AA in light and dark; the seen-title invariant (no watched or "seen" title appears in any recommendation row). Gate until they exist: UNVERIFIED, mark pre-commit as incomplete.
5. Secrets guard: `git diff --cached --name-only | grep -E '(^|/)(\.env|tokens\.json|feedback\.json)$'` must be empty; `git check-ignore .env tokens.json feedback.json cache` must list all four.
6. Docs: if a cache or feedback shape changed, `STATE_VERSION` bumped and `CHANGELOG.md` has a Data line.
7. Before a release tag only: manual smoke (start, login, both tabs, give feedback, restart, feedback persists) and the G4 and G5 accessibility and cross-browser passes.

## 7. Failure modes and diagnosis

Quick triage: `curl -si localhost:5173/api/status`, then `tail .run/recom.log` (or terminal output).

| Symptom | Cause in code | Diagnose | Fix |
|---|---|---|---|
| Server will not start, `OSError: [Errno 48] Address already in use` | Port 5173 taken (often a stale Recom) | `lsof -nP -iTCP:5173 -sTCP:LISTEN` | `bin/recom stop` or kill that pid. Changing the port also needs `PORT` and `REDIRECT_URI` edited and the Trakt app updated |
| API returns 401 `{"error":"login"}`; UI shows login | No or unreadable `tokens.json`, refresh rejected (400/401), or Trakt revoked the token | `/api/status` says `loggedIn:false` | Section 3 reset login. Refresh happens within 1h of expiry, polled every 60s, so an always-on server renews tokens by itself; a machine off for longer than the refresh token's life must log in again (lifetime UNVERIFIED, read `expires_in` in `tokens.json`; G6 is the live test) |
| 503 `Trakt unreachable` | Network error, timeout, or token refresh failing transiently (`TransientError`) | `/api/status` returns `loggedIn:true, transient:true` (not a logout); `curl -I https://api.trakt.tv`; check https://status.trakt.tv (UNVERIFIED reachable) | Wait. The refresher backs off 60, 120, 240, 480, 600 s (cap 10 min) and stays silent in the log. Cached data still serves |
| 429 `Trakt rate limit` with `Retry-After` (1 to 60 s) | Trakt throttling; client retries once (waits at most 5 s) then surfaces it | Response header, repeated hits after burst `refresh=1` calls | Stop clicking Refresh; forced refreshes are coalesced by `FORCE_COOLDOWN` |
| 502 `Trakt returned <code>` | Non-401/429 HTTP error from Trakt (5xx, 403 for a bad client id) | Code in the message; 403 or 401 on all calls with a fresh login means a wrong `TRAKT_CLIENT_ID` | Fix `.env` or wait out the outage |
| Stale data (new ratings missing) | Cache refreshes on Trakt's activity watermark each 60 s; TTLs: user 6 h, catalog 30 min, derived 24 h | Insights view shows per-tier `fetched_at` and `last_check` | Use the UI Refresh (`refresh=1`), or `rm -r cache/` and restart. If `last_check` is old, the refresher is backing off or the server was asleep |
| 500 `server not configured` | `.env` missing | traceback on stderr | Section 2 |
| 500 `internal error` on recs or feedback | Corrupt `feedback.json` or cache read, disk full, permissions | Traceback in log | Restore feedback from backup; delete `cache/` |
| 403 `bad host` or `cross-site request blocked` | Opened via a name other than `localhost:5173` or `127.0.0.1:5173`, or from another site | Address bar | Use `http://localhost:5173` |
| 409 on feedback | 5000-entry cap | Message text | Clear entries |
| Login page says "Login failed or expired" | Unknown or expired OAuth state (pending logins live 10 min and are lost on restart), cancelled approval, redirect URI mismatch | Retry `/login`; compare the Trakt app's redirect URI | Do not restart the server mid-login |

Recommendation: because the log is nearly silent, the largest diagnosability gain is the G14 `/api/health` (version, token expiry, last successful sync per kind, consecutive failures) plus one log line per sync failure. Currently refresher exceptions are swallowed, so a permanently failing sync is invisible in the log.

## 8. Soak-test plan (G18)

Goal: show the server runs 7 days unattended with bounded memory, correct polling, and uninterrupted auth. Run after the G1 commit and with the script from section 1 (or launchd). Do not run until a live-token test (G6) has passed.

Setup: start with `bin/recom start`; keep the Mac awake (`caffeinate -s` or Energy settings); a sampler script (proposal, `bin/soak-sample`, cron or launchd every 10 min) appends one CSV row: timestamp, `ps -o rss=,etime=,nlwp -p <pid>` (RSS and uptime; thread count via `ps -M` on macOS, UNVERIFIED flag), `lsof -p <pid> | wc -l` (open fds), size of `cache/*.json` and `.run/recom.log`, and the result of `curl -s localhost:5173/api/status`.

Daily scripted load (3 times a day): `/api/recs` and `/api/insights` for both kinds, `/api/search?q=...`, one feedback POST then clear, so memo tables (`_memo`, search cache capped at 200 entries) are exercised.

Pass criteria after 7 days:
- RSS growth under 20% of the hour-1 baseline after the first day, no steady upward slope; thread and fd counts flat (a leak in `ThreadPoolExecutor` or sockets would show here).
- `tokens.json` `created_at` advances at least once with no manual login (proves auto-refresh; may need a longer window if token lifetime exceeds 7 days, in which case also test by editing a COPY of tokens to near expiry, never the real file, UNVERIFIED approach).
- Cache `checked` timestamps (visible in Insights) never older than about 10 minutes while network is up; poll cadence drift under 10 s over a day.
- Network-cut drill on day 3: disable Wi-Fi 30 min; expect 503s and `transient`, no crash; after reconnect, sync resumes within 10 minutes (backoff cap) and no re-login needed.
- Sleep and wake drill: close the lid overnight; after wake, status is healthy within 2 minutes.
- Zero unexpected tracebacks in the log, log under 5 MB; feedback survives a mid-run restart.

Output: a short `docs/product/SOAK_RESULTS.md` with the CSV summary and pass or fail per criterion.

## Follow-up actions

| Pri | Action | Suggested owner |
|---|---|---|
| P0 | Make the first commit (G1) so tags, changelog and rollback exist | CPTO, on CEO go-ahead |
| P1 | Add `bin/recom` (start, stop, status, logs, backup) and `.run/` to `.gitignore` | Release engineer |
| P1 | Add `bin/check` plus git pre-commit hook running section 6 steps 1 to 5 | Release engineer |
| P1 | Add `VERSION`, `CHANGELOG.md`, fix the stale `trakt-recom/0.2` User-Agent | Backend team |
| P1 | Add feedback `_v` schema version and tolerant read (blocker for any future feedback change) | Backend team |
| P1 | Run G6 live token-refresh test before any soak | Backend team |
| P1 | Write G11 scripted checks so `bin/check` step 4 is real | Backend and QA team |
| P2 | Log one line per sync failure and add `/api/health` (G14) | Backend team |
| P2 | Execute the 7-day soak and record results (G18) | Release engineer |
| P2 | Optional launchd plist after the script proves stable | Release engineer |
