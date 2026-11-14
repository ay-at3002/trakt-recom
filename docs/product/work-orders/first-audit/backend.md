# First audit work order: Backend and QA team

**You own ONLY these files:** server.py, engine.py, trakt.py, feedback.py, tests/ (new test files allowed). Never edit any other file.
Findings marked SHARED touch files owned by another team as well: do only the part that lives in YOUR files and leave the rest to the other team (their order lists the same finding).
Each item below came from an independent specialist reviewer and was triaged by the CPTO: verify by reading the code before changing it; if a finding is wrong or already fixed, say so in your report instead of changing anything.

Counts: 1 high, 7 med, 6 low.

## W1-BA-1 [HIGH]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 51-89, 92-96
- Problem: GET routes (/api/recs, /api/insights, /api/search, /api/status) have no Origin or Host check; only POST /api/feedback is guarded. (1) Any web page the user visits can fire cross-site GETs such as <img src=http://localhost:5173/api/recs?refresh=1>, and each one runs a forced full Trakt resync. engine.sync holds a per-kind lock but runs sequentially, so N hits become N full resyncs, which can exhaust Trakt's rate limit. (2) DNS rebinding (attacker.com resolving to 127.0.0.1) lets the attacker's JS read the user's full viewing taste profile and history, because the server never validates the Host header.
- Fix: At the top of do_GET and do_POST, reject any request whose Host header (lowercased) is not in {'localhost:5173','127.0.0.1:5173'} with 403. For /api/* GETs also reject requests where Sec-Fetch-Site is present and not 'same-origin' or 'none', and where Origin is present and != ORIGIN. Serialize and coalesce refresh=1/fresh=1: skip a forced resync if one finished in the last ~30 s (store a last_forced timestamp per kind in engine.sync).

## W1-BA-2 [MED]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py line 99-115
- Problem: access_token() has no lock, and Trakt refresh tokens are single-use. The shows and movies refresher threads, plus request threads, can all find the token near expiry and POST /oauth/token with the same refresh_token. The loser gets an HTTP error that is wrapped as NotLoggedIn, so the request returns 401 and app.js sets auth=false (login screen) even though tokens.json holds a valid new token. The same wrapping turns any transient network timeout or 5xx during refresh into NotLoggedIn, i.e. a false logout.
- Fix: Add a module-level threading.Lock around the whole read-check-refresh-save section in access_token, and re-read tokens.json inside the lock after acquiring it. Only raise NotLoggedIn when the refresh response is HTTPError 400/401; for other exceptions (URLError, timeout, 5xx) raise a distinct TransientError and have server.py map it to 503 {error:'Trakt unreachable'} without changing the UI's auth state.

## W1-BA-3 [MED]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 98-106
- Problem: POST body handling is unbounded and incompletely guarded. A Content-Length of -1 makes rfile.read(-1) block until the peer closes, pinning a thread. A huge Content-Length is read fully into memory. A JSON body of {"id": Infinity} (Python's json accepts it) makes int(inf) raise OverflowError, which is not in the except tuple, so the connection is dropped with a traceback and no response. Feedback ids are also unvalidated, so any integer, including negative or huge values, is stored. feedback.json grows without bound, and every record rewrites the whole file.
- Fix: Parse n = int(header) inside the try. Reject n < 0 or n > 8192 with 413/400 before reading. Add OverflowError to the except tuple, and require isinstance(body, dict) and 0 < id < 2**31. Optionally cap total feedback entries per kind, for example 5000.

## W1-BA-4 [MED]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 84-89
- Problem: Error mapping leaks internals and hides them from the operator. `except Exception as e: return json(500, {'error': str(e)})` sends raw messages to the client, e.g. FileNotFoundError with the absolute path of .env ('/Users/.../.env'), KeyError text, and RuntimeError('TRAKT_CLIENT_ID missing'). `except ValueError` returns str(e) as a 400, so any ValueError raised deep in engine (e.g. datetime.fromisoformat on bad Trakt data) is misreported as a client error. log_message is overridden to a no-op, so nothing is logged server-side.
- Fix: Catch ValueError only around the param parsing in params(), or raise a dedicated BadParam(ValueError) subclass and catch that. In the generic handler, call traceback.print_exc() (or logging.exception) and return a fixed message such as {'error': 'internal error'}. Map FileNotFoundError on .env to 500 {'error': 'server not configured'}. Keep log_message quiet for access logs but log errors.

## W1-BA-5 [MED]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py line 510-537
- Problem: /api/search has no server-side caching, throttle or dedupe. Every keystroke after the 250 ms debounce triggers a live Trakt call (extended=full,images, limit 8). The client's AbortController only cancels the browser fetch, so the server still completes the upstream call, and any cross-site GET can drive it too. With Trakt's 1000 GET per 5 minute limit this competes with the sync poller, and a 429 surfaces only as 'Trakt returned 429' (502) with no backoff. On top of that, every request rebuilds build_profile (a full pass over all watched and rated items, plus a feedback.json read) for each kind in the results, which is CPU wasted per keystroke.
- Fix: In engine.search add a small TTL cache {(normalized query.lower()): (time, results)} with 5 min TTL and ~200 entries max, guarded by a threading.Lock. Memoize build_profile per (kind, data['sig'], feedback mtime) in a dict. Add a global minimum-interval or semaphore (e.g. max 2 concurrent upstream searches, ≥150 ms apart). Map HTTPError 429 to a 429 response carrying Retry-After and show it in the UI.

## W1-BA-6 [MED]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py line 107-123, 212-244
- Problem: Two sync defects. (a) `_optional` swallows every error (including 429/5xx) and returns [], and sync then stamps the state as fresh and persists it. A transient failure while fetching the watchlist or hidden-recommendations list therefore silently empties them for up to 6 h (TTL['user']) or until the next activity change, so titles hidden on Trakt reappear in the rows and the 'From your watchlist' row vanishes. (b) sync() works on a copy `s`; if a later tier raises (e.g. _fetch_catalog 429 after _fetch_user succeeded), the exception discards the copy and the previous _cache entry keeps the old sig. Each 60 s poll then re-downloads the entire watched history again, amplifying rate-limit pressure. trakt.call has no 429/Retry-After handling.
- Fix: (a) Make _optional return None on failure, and in sync keep the previous s['watchlist']/s['hidden_trakt'] when the new value is None instead of overwriting. (b) Commit each tier as it succeeds (assign _cache[kind]=s and write the disk after the user tier, again after the catalog tier), or wrap each tier in try/except that preserves the prior values and keeps its timestamp unset. In trakt.call, on HTTPError 429 sleep for Retry-After (cap 30 s) and retry once. In refresher, back off exponentially after consecutive failures.

## W1-PR-5 [MED]  (Performance reviewer)
- File: server.py:104-115 and engine.py:322-440 line recs 104-115 / recommend 322
- Problem: `engine.recommend()` is not memoized. Every `/api/recs` request rebuilds the profile (twice when the residual profile applies), rescores the whole candidate pool (`score()` loops over all feedback items per candidate), and re-runs `_public` and `json.dumps`. All of it is pure Python holding the GIL on a ThreadingHTTPServer. When the client aborts a request (vibe keystroke, quick chip toggles, reaction followed by a reload), the server thread keeps computing, and the abandoned computations queue behind the live one. Estimated impact: server latency grows linearly with queued, abandoned requests, so a burst of 3 to 5 chip clicks can add seconds to the response the user is waiting for.
- Fix: In `recommend`, memoize the result keyed by `(kind, halflife, vibe_text, tuple(vibe_chips), data['sig'], feedback_version)` in a small dict capped at 8 entries, and invalidate it when `feedback.record` runs or `sync` updates state. Handle `BrokenPipeError` and `ConnectionResetError` around the final write in `send()` so aborted requests do not log or error. In the client, replace the debounce-then-fetch with a single serialized in-flight request: keep `this.ctrl`, and apply only the latest response.

## W1-PR-6 [MED]  (Performance reviewer)
- File: engine.py:386-396 line 386-396
- Problem: `_public()` ships `poster`, `fanart`, `logo`, `overview` (up to 240 chars), `tags`, `why`, `votes` and `url` for every item in every row, about 1 to 1.2 KB each. Only the first item (the hero) uses `fanart`, `logo` and the full overview. A response of 150 to 300 unique items is roughly 200 to 350 KB of JSON before gzip, about 60 to 90 KB after. It is re-downloaded and re-parsed after every like and every vibe change. Estimated impact: tens of ms of parse and transfer per request, and large reactive proxies created for each item.
- Fix: Emit `fanart` and `logo` only for `rows[0].items[0]` and set them to `None` elsewhere. Truncate `overview` to 120 chars for non-hero items. Drop `votes` and `_`-prefixed fields (already dropped). Send `tags` only if the client needs them for feedback, otherwise let the server look them up by id in `feedback.record`. Also pass `separators=(',', ':')` to `json.dumps`.

## W1-BA-10 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py line 47-49, 577-639
- Problem: _eval_cache is keyed (kind, sig) and never evicted, so each activity change leaves another result dict in memory for the life of the process. evaluate() is also not guarded, so concurrent first requests (/api/recs and /api/insights both call it) each run the full holdout computation in pure Python on request threads and race on the write (idempotent but wasteful).
- Fix: Store one entry per kind, `_eval_cache[kind] = (sig, result)`, and compute under a per-kind lock (reuse _locks or add _eval_locks) with a re-check after acquiring the lock.

## W1-BA-11 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 31-42
- Problem: Response header gaps. (1) Gzip is chosen with `'gzip' in Accept-Encoding`, which also matches 'gzip;q=0' (client refuses gzip); no `Vary: Accept-Encoding` is sent, so a shared cache or proxy can serve a gzipped body to a client that cannot decode it. (2) No X-Content-Type-Options, frame-ancestors or Referrer-Policy. Together with the same-origin Origin check this allows clickjacking of the feedback buttons from a framing page, and nothing limits damage if an x-html or Trakt-supplied string ever carries markup.
- Fix: Parse Accept-Encoding by splitting on ',' and splitting each token on ';', and gzip only if a 'gzip' token has no q=0. Always add Vary: Accept-Encoding. Add to every response X-Content-Type-Options: nosniff, X-Frame-Options: DENY (or CSP frame-ancestors 'none') and Referrer-Policy: no-referrer.

## W1-BA-7 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py line 519-530
- Problem: search()'s 'seen' and 'fit' are inconsistent with the recommendation rows. 'seen' uses only watched and rated keys, ignoring feedback actions ('seen', 'dislike' hide titles in rows) and Trakt-hidden items, so a title the user marked seen shows seen=False in the dropdown. 'fit' hardcodes halflife 365 instead of the user's selected memory, and ignores the residual profile (profile_target) that recommend() uses.
- Fix: Accept halflife as an optional /api/search param (the frontend already holds MEMORY_DAYS[memoryIdx]). Compute seen = bool(keys & (prof['seen_keys'] | blocked_keys)) or item id in {int(t) for t,f in fb.items() if f['action'] in HIDING}. Reuse recommend()'s score_aff selection (residual if evaluate(kind)['profile_target']=='residual').

## W1-BA-8 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py line 95-97
- Problem: File permission handling. tokens.json is created with the default umask (0644) by write_text and only chmodded afterwards, leaving a window where the access and refresh tokens are world-readable on first login. The write is also non-atomic, so a crash mid-write leaves corrupt JSON, and access_token then raises a JSONDecodeError (a 500 with the parse message) instead of re-login. cache/*.json (full watch history and ratings, ~8.7 MB, observed -rw-r--r--) and feedback.json are also created world-readable in a 0755 directory.
- Fix: Write tokens via tmp = TOKENS.with_suffix('.tmp'); fd = os.open(tmp, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600); write; os.replace(tmp, TOKENS). Apply the same 0o600 open in engine._write_disk and feedback.record, and CACHE_DIR.mkdir(mode=0o700, exist_ok=True). In access_token, treat a ValueError/KeyError when parsing tokens.json as NotLoggedIn.

## W1-BA-9 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py line 17, 32-34; server.py 64-70
- Problem: OAuth flow robustness. _pending has no TTL or size cap, and /login is a plain GET that any site can trigger repeatedly, so the dict grows unbounded. If the server restarts between /login and /callback, or the state is stale, finish_login raises NotLoggedIn and the browser tab navigates to a raw JSON page {"error":"login"} (401). A Trakt HTTPError during code exchange shows raw {"error":"Trakt returned 400"}.
- Fix: Store _pending[state] = (verifier, time.time()), purge entries older than 10 min and cap at ~20 on each login_url call. In server.py wrap the /callback branch separately: on NotLoggedIn or HTTPError, return a small text/html page 'Login failed or expired, <a href=/login>try again</a>' with status 400 instead of JSON.

## W1-PR-14 [LOW] SHARED  (Performance reviewer)
- File: static/index.html:246 and engine.py:386-393 line 246
- Problem: Posters are served at whatever size Trakt returns as the first poster URL, with no `srcset` or `sizes`, but are displayed at 160 px (118 px compact, 136 px on mobile). Whether the first variant is oversized cannot be verified from the code, since the size segment of the URL is not visible there. If it is a medium or full-size variant, each tile downloads and decodes several times the pixels it shows. `img` also has `opacity:0` until `@load`, so a slow image shows an empty grey box.
- Fix: Log a sample poster URL from `/api/recs` and check its size segment. If it is not already the smallest variant, build the poster URL server-side in `_public` using Trakt's thumb size where available. Alternatively add a `/img?u=` endpoint that resizes and caches with Pillow. Add `fetchpriority="low"` for tiles beyond the first 6 in each row, and keep `decoding="async"`.
