# Second review work order: Backend and QA team

**You own ONLY these files:** server.py, engine.py, trakt.py, feedback.py and files under tests/. Never edit any other file.
SHARED findings touch files owned by another team as well: do only the part in YOUR files.
These came from cross-team peer reviewers, a security re-audit, an accessibility audit and a QA gap analysis. Verify each claim by reading the code before changing it; reject wrong ones with evidence.
Required: every HIGH and MED. LOW only where cheap.

Counts: 4 high, 13 med, 11 low.

## W3-FL-1 [HIGH] (Frontend lead reviews Backend)
- File: engine.py line recommend() ~396-575
- Problem: The runtime seen-title leak guard (D15 blocker, PROGRAM.md R-02/PR2: 'runtime leak_check with fail-safe drop', zero tolerance in gate 1) does not exist. grep for leak/guard finds nothing in engine.py or server.py. The only protection is the allowed() filter applied in add() while building the pool, with no final re-check of what is emitted. The work order omitted it, so the backend team did not build it, but the release gate stands unmet.
- Fix: In recommend(), after rows are built and before _memo_put/return, run one pass over rows[*].items and out['pool'] against `seen_keys | blocked_keys` (via _keys of the source item, so id and title+year matching is covered) and `hidden_ids`. Drop any match, bump a module counter, and log it to stderr. Keep a map id->source item so the check uses _keys(item) rather than the public dict, which has no ids. Add tests that inject a stale candidate and assert it is dropped. Cost is O(items), roughly 300, negligible.

## W3-QL-1 [HIGH] (QA lead)
- File: tests/test_engine.py:85-97, tests/test_server.py:100-108, engine.py:409-472
- Problem: Gate 1 and D5 (seen-title leak is zero across rows and the full pool) is tested only inside engine.recommend with duplicates injected into just `recs` and `popular`. Nothing checks it through GET /api/recs. The other candidate sources (`related`, `credits` for actor rows, `trending`, `anticipated`, `boxoffice`) get no seen duplicate. The movies kind, feedback-hidden titles (dislike/seen) and the hero item are not asserted either. D15 asks for a 'runtime seen-title leak guard', but grep finds no guard or final-output check in engine.py, only the per-candidate `allowed()` filter, and no test would notice if a code path bypassed it.
- Fix: Add test_server.test_recs_http_never_contains_seen_titles. Setup: state = make_state(); poison seen-by-IMDb, by-TMDB, by-title+year and by-feedback duplicates (new trakt ids) into recs, popular, trending, anticipated, boxoffice, watchlist, related[0][2] and credits['<person id>'], with a people entry so an actor row exists. Also record feedback dislike for trakt id 10. Call GET /api/recs?kind=shows&vibe=overview with and without chips. Assertion: no row item id, title, hero or `hidden` entry intersects the poisoned set, and every item's title is absent from the seen set. Repeat for kind=movies with a make_state variant keyed 'movie'. Also add a cheap output-stage assert or filter in recommend() (or document that `allowed()` is the guard) and a test that monkeypatches `allowed` to always True and expects the response to still exclude seen titles.

## W3-QL-2 [HIGH] (QA lead)
- File: tests/test_server.py:211-220,243-248,222-240
- Problem: Host/Origin validation 'on every route' (D15) is covered only partially. Wrong Host is tested only for GET on three paths (/, /api/recs, /api/status). Not tested: POST /api/feedback with a bad Host, /login, /callback, /static/*, /api/search and /api/insights with a bad Host, a missing Host header, case differences, 'localhost' without a port, and lookalikes ('localhost:PORT.evil', '127.0.0.1.evil:PORT', '[::1]:PORT'). Cross-site Sec-Fetch-Site/Origin is tested only on /api/recs. The actual attack in the backend work order (cross-site GET /api/recs?refresh=1 triggering a forced Trakt resync) has no test asserting that no sync happens. Origin 'null' and a cross-site Origin on POST that also carries a valid Host are untested. The existing Origin test never asserts that the rejected 403 responses carry the security headers.
- Fix: Add a table-driven test_every_route_enforces_host: for method,path in [GET /, /login, /callback?code=x&state=y, /static/app.js, /api/status, /api/recs, /api/insights, /api/search?q=abc, POST /api/feedback with a valid Origin and body]; for host in ['evil.example:PORT', 'localhost', 'localhost:PORT.evil', '127.0.0.1.evil:PORT', '']; assert status == 403 and body error == 'bad host'. Add test_cross_site_get_never_reaches_engine: monkeypatch engine.sync/recommend/insights/search to raise AssertionError, send Sec-Fetch-Site: cross-site and Origin: null to /api/recs?refresh=1, /api/insights, /api/search?q=abc, /api/status; assert 403 for all and zero calls. Add test_403_responses_carry_security_headers.

## W3-QL-3 [HIGH] (QA lead)
- File: server.py:128-135 (feedback.py:25-44), tests/test_server.py
- Problem: Feedback caps and store failures are untested, and there is a real defect: POST /api/feedback maps every ValueError to 400 'invalid feedback', so exceeding MAX_PER_KIND ('too many feedback entries') or a corrupt feedback.json (json.JSONDecodeError subclasses ValueError, raised by _read) returns a client error. That is the same misclassification the GET-side test test_a_value_error_inside_the_engine_is_a_500_not_a_400 was written to prevent. Tag truncation (30 tags, 40 chars each), title truncation (200), the 5000-per-kind cap including 'update an existing id at cap is allowed' and 'clear at cap is allowed', kind=movies, and the missing/zero Content-Length case have no tests.
- Fix: Tests. (1) test_feedback_cap: monkeypatch feedback.MAX_PER_KIND=3; POST ids 1..3 -> 200; id 4 -> not 200 (expect 409/507 or a distinct error body, not the generic 'invalid feedback'); re-POST id 2 with action dislike -> 200; POST clear id 1 then id 4 -> 200. (2) test_feedback_corrupt_store_is_500: write '{broken' to feedback.FILE; POST a valid body; expect 500 {'error':'internal error'}. (3) test_feedback_truncates_tags_and_title: POST 100 tags of 100 chars and a 1000-char title; read feedback.get('shows')[id]; assert len(tags)==30, all len<=40, len(title)==200. (4) test_feedback_movies_kind_and_empty_body: POST kind movies -> 200; POST with Content-Length 0 -> 400. Fix server.py: catch json.JSONDecodeError/KeyError/TypeError/BadParam-style validation separately from store errors, and let feedback's cap error and OSError flow to self.fail or a 409.

## W3-FL-2 [MED] SHARED (Frontend lead reviews Backend)
- File: static/app.js (frontend) / engine.py search() line app.js:228
- Problem: The backend added a halflife param to /api/search so 'fit' matches the rows (D14, W1-BA-7), but app.js still calls '/api/search?q=...' without halflife. The server defaults to 365, so the dropdown 'fit' ignores the user's memory slider and still disagrees with the row scores.
- Fix: Frontend: append `&halflife=` + MEMORY_DAYS[this.memoryIdx] in search(). Backend needs nothing further. Add a server test that halflife is honoured and that a non-numeric value gives 400, which the UI will show via say().

## W3-FL-3 [MED] (Frontend lead reviews Backend)
- File: server.py line 167-174, 169
- Problem: Callback with no `code` (user clicked Deny on Trakt, `?error=access_denied`) returns plain-text 400 'Login was cancelled or failed.' with no retry link, unlike the styled LOGIN_FAILED page. D15 requires an accurate first-run flow with a styled OAuth error page. Other callback failures (OSError in _save, bad JSON, FileNotFoundError .env) fall through to fail() and show raw JSON {"error":"internal error"} in a top-level tab.
- Fix: Serve LOGIN_FAILED (status 400, text/html) for the missing-code branch too, and wrap the whole callback in `except Exception` that logs the traceback and returns LOGIN_FAILED.

## W3-FL-4 [MED] (Frontend lead reviews Backend)
- File: server.py line 112-119
- Problem: A Trakt HTTP 401 on a data call (token revoked or invalidated server-side before expiry) maps to 502 'Trakt returned 401'. app.js only sets auth=false on status 401, so the user sees a persistent 'Couldn't load recommendations: Trakt returned 401' banner with no way back to login, and the refresher silently backs off forever. access_token() only detects rejection at refresh time.
- Fix: In fail(), map HTTPError 401 (and 403 invalid_grant style) to json(401, {"error":"login"}). Optionally delete or invalidate tokens.json so /api/status then reports loggedIn:false. Add a test.

## W3-FL-5 [MED] (Frontend lead reviews Backend)
- File: trakt.py line call() 52-63 and access_token() 133-153
- Problem: Two blocking hazards. (1) call() sleeps up to 30 s on a 429 and retries, inside engine.sync, which holds _locks[kind]; a cold /api/recs, /api/insights or the refresher then hangs for 30-60 s before the UI sees the 429/502, and with paged() each of 6 workers can sleep separately. (2) access_token() performs the refresh POST (30 s timeout) while holding _token_lock, and /api/status calls access_token() on every boot, so a hung Trakt blocks the boot status check and every other request thread for up to 30 s; the UI shows its loading state, not an error.
- Fix: Cap the in-call 429 sleep at about 5 s and surface the Retry-After to the caller. Do the refresh network call outside the lock after re-reading, or use a double-checked pattern with a short timeout (about 10 s) for /oauth/token. Let /api/status read tokens.json and expiry without refreshing, or reuse a cached result.

## W3-FL-6 [MED] (Frontend lead reviews Backend)
- File: engine.py line 539-544
- Problem: Payload trimming sets fanart=None, logo=None and overview[:120] for every item except rows[0].items[0]. app.js's hero getter is rows[0].items[0] and removeEverywhere() deletes the item client-side on a reaction, so the next pick instantly becomes the hero with no backdrop, no logo and a truncated overview until the quiet reload returns, which also causes layout shift in the hero (gate 3).
- Fix: Also keep fanart, logo and the full overview for rows[0].items[1] and [2] (the next heroes), or have the frontend refetch before swapping the hero. Lowest risk: leave rows[0] items untouched (about 10 items) and trim only other rows.

## W3-QL-4 [MED] (QA lead)
- File: tests/test_server.py:186-200, tests/test_trakt.py:119-140, server.py:112-125
- Problem: 429 and transient-error behaviour is tested on /api/search only. Not covered: /api/recs and /api/insights returning 503 or 429 when sync fails (the user-facing path in the frontend `load`), Retry-After clamping (missing -> 5, '0' -> 1, '999' -> 60, 'abc' or an HTTP-date -> 5), HTTPError 5xx -> 502 body, URLError -> 503, and a second consecutive 429 inside trakt.call re-raising HTTPError. The 429 test never asserts the error body, and the Retry-After header it checks passes through a plain dict, not a real http.client.HTTPMessage. trakt.call's 30 s sleep cap is untested. test_transient_trakt_failure_is_503_and_not_a_logout asserts /api/status loggedIn but not the `transient: true` flag.
- Fix: Parametrize test_server.test_trakt_failures_map_everywhere: for path in ('/api/recs?refresh=1', '/api/insights?fresh=1', '/api/search?q=abc'), stub engine._cache cleared and trakt.access_token or engine.sync to raise each of HTTPError 429 (Retry-After '999', '0', 'abc', absent), HTTPError 500 -> 502, URLError -> 503, TransientError -> 503; assert status, Retry-After in 1..60 and body error text. Add test_trakt.test_second_429_is_not_retried_forever (urlopen always raises 429; expect urllib.error.HTTPError after exactly 2 calls and slept == [wait]) and test_retry_after_capped_at_30 (Retry-After 999 -> slept == [30.0]). Add assertEqual(status body, {'loggedIn': True, 'transient': True}).

## W3-QL-5 [MED] (QA lead)
- File: server.py:167-174, tests/test_server.py:205-208
- Problem: D15 requires a styled OAuth error page. Only the unknown-state path (400 HTML, LOGIN_FAILED) is tested. /callback without `code` (the user clicks Cancel on Trakt, `?error=access_denied`) returns plain text 'Login was cancelled or failed.' with text/plain, with no retry link. finish_login failures other than NotLoggedIn/URLError (for example TimeoutError from the token exchange) fall through to fail() and return a JSON 500 to a browser navigation. The success path (valid state -> tokens saved with mode 0600 -> 302 Location /) and PRD US-1 'no token stored on failure' are untested.
- Fix: Add test_callback_cancel_is_html: GET /callback?error=access_denied -> expect 400, Content-Type text/html; charset=utf-8, body contains '/login' (and fix server.callback to return LOGIN_FAILED for the no-code case). Add test_callback_success: trakt._pending['s']=('v', time.time()); stub trakt.request to return a token dict; GET /callback?code=c&state=s -> 302 Location '/', tokens file exists with mode 0o600 and a second call with the same state returns 400. Add test_callback_failure_stores_no_token: unknown state -> assertFalse(trakt.TOKENS.exists()); stubbed request raising TimeoutError -> HTML page, not JSON.

## W3-QL-6 [MED] (QA lead)
- File: tests/test_engine.py:249-268, engine.py:607-648, docs/product/DECISIONS.md D14
- Problem: Search coverage is thin against D14 and US-5. Only watched-title seen=True is tested. Not tested: seen for feedback dislike/seen (engine uses `hidden` ids) and for Trakt-hidden items (`blocked`); movies cached (the `kind=movies` branch); fit using the residual profile; the q boundaries (whitespace-only, 1 char after strip, over 60 chars truncated, missing q); upstream 5xx; result cap and non-ASCII queries; the SEARCH_TTL/SEARCH_MAX eviction and SEARCH_GAP rate limiter. D14 says search 'fit' must use the same scorer as the rows, yet the only fit assertion is assertIsInstance(int). fit uses (W_AFFINITY, W_QUALITY) only and omits the source, feedback and vibe terms the rows use, so the two numbers can diverge and no test would catch it.
- Fix: Add EngineTest.test_search_seen_follows_feedback_and_trakt_hides: record dislike for id 300 -> results['Brand New']['seen'] is True; state with hidden_trakt=[item(960,'H',imdb='tt960')] and a search hit with imdb tt960 -> seen True. Add test_search_fit_matches_row_scorer: take pool item P from recommend(include_pool=True) with no vibe/feedback/source flags, feed the same item through search, assert abs(fit - P['score']) <= 1 (this will fail and so should force a decision on D14). Add ServerTest.test_search_query_boundaries: ' a ', '   ', 60+ chars (assert the upstream query is exactly 60 chars via a recording stub), missing q -> {'results': []} with zero upstream calls. Add test_search_cache_eviction: set engine.SEARCH_MAX=2, run 3 distinct queries, assert len(_search_cache)==2 and the oldest key is evicted.

## W3-QL-7 [MED] (QA lead)
- File: tests/test_engine.py:82-83,152-158; tests/test_server.py:195-200,62-71
- Problem: Vacuous or weak assertions. (a) test_hot_path_needs_no_network only asserts rows are non-empty; any recommend() call in the suite proves the same, because trakt.call is already stubbed in setUp. (b) test_decay_is_monotonic_in_halflife asserts values == sorted(values), which also passes if affinity ignores half-life entirely (all values equal) and has a dead loop variable `for d, _ in ((30,0)...)`. (c) test_trakt_rate_limit_is_429 never checks the response body or the 429 path through the real HTTPMessage. (d) The `req` helper sends Content-Length twice when a caller overrides it (once in the header loop, again from the `h.pop` fallback), so test_feedback_rejects_bad_content_length tests a duplicate-header request, and the 9000 case sends a 2-byte body. (e) test_old_cache_without_new_keys_still_works duplicates every other recommend() call because make_state already lacks the new keys. (f) test_index_and_favicon_are_served checks only `<html` in the body, not that /static/alpine.min.js, fonts.css and the woff2 files are served with correct types (D18 self-hosting).
- Fix: (b) add self.assertLess(values[0], values[-1]) in the half-life test. (a)/(e) delete or fold into test_rows_have_the_contract_fields. (d) in req(), build one header dict and set Content-Length only when absent, then add a raw-socket test for an exact length mismatch. (c) assert body['error'] and Retry-After through an email.message.Message headers object. (f) add test_self_hosted_assets_are_served: for /static/alpine.min.js (text/javascript, 44659 bytes), /static/fonts.css, /static/figtree-latin.woff2 (font/woff2), /static/figtree-latin-ext.woff2 assert 200 and the Content-Type; assert index.html contains no 'https://' src/href to a third-party host (D18).

## W3-QL-8 [MED] (QA lead)
- File: tests/test_trakt.py:119-140, tests/test_server.py:25-56, tests/test_engine.py:58-76
- Problem: Flakiness and isolation. (1) test_429 does `trakt.time.sleep = slept.append`, and trakt.time is the global `time` module, so it replaces time.sleep process-wide while other threads (ServerTest daemon handler threads, refresher threads) may run. (2) Reset is inconsistent: EngineTest and SyncFailureTest do not clear engine._memo, _search_cache, engine._search_last, or (SyncFailureTest) _eval_cache; test_engine.test_search_flags populates _search_cache['anything'] and leaves it for later classes. (3) Real sleeps: engine.SEARCH_GAP=0.15 s between upstream searches, time.sleep(0.05) in the concurrent-refresh test. (4) test_server's `from test_engine import ...` works only under `discover -s tests`, so `python -m unittest tests.test_server` from the repo root fails. (5) test_concurrent_refreshes relies on thread scheduling (all 6 threads must hit the lock while the first is inside the 50 ms sleep; it still passes if they run serially, so it can pass without testing concurrency). (6) The ServerTest class-level server uses setUp-mutated module globals, so any test run in parallel would race. (7) trakt.client_id is stubbed only in test_trakt; the server tests rely on the trakt.call stub to avoid reading the real .env, and a future test that calls trakt.request directly would read the real .env.
- Fix: Patch with unittest.mock.patch('trakt.time.sleep') scoped via a module-level `trakt._sleep = time.sleep` seam, or patch only the sleep reference used in trakt.call. Write one shared `reset_engine_state()` in tests/support.py (clear _cache, _eval_cache, _search_cache, *_memo.values(), _last_forced, _search_last[0]=0, trakt._pending) and call it from every setUp/tearDown. Set engine.SEARCH_GAP=0 in setUp. Move item/make_state/NOW into tests/support.py. Make the concurrency test deterministic with a threading.Barrier inside the stubbed refresh and assert max concurrent calls == 1.

## W3-SR-1 [MED] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 128-148
- Problem: GET /login and /callback sit outside the /api/ Sec-Fetch/Origin gate. Any website can load http://localhost:5173/login (img, iframe or top-level navigation); each hit creates a pending OAuth state, and trakt.login_url() evicts the oldest entry once 20 exist. A hostile page looping /login can flush the user's in-flight state, so the legitimate callback fails with 'Login failed'. It also lets a remote page trigger an arbitrary redirect chain start to trakt.tv without user intent.
- Fix: Apply api_origin_ok-style checks to /login: reject when Sec-Fetch-Site is present and not in ('same-origin','none'). Keep /callback lenient, since it arrives as a cross-site navigation from trakt.tv, and let its state check be the guard.

## W3-SR-2 [MED] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 62-80
- Problem: No Content-Security-Policy is sent. The page uses x-html with SVG strings and has an inline script. If any future chart field is left unescaped (activity/donut interpolate m.watched, m.rated and p.count raw, trusting the engine to supply numbers), there is no second layer. Alpine's standard build needs unsafe-eval, so the CSP is limited, but img-src, connect-src, frame-ancestors, base-uri and object-src can still be pinned.
- Fix: Add a CSP header on text/html: default-src 'self'; img-src 'self' https://*.trakt.tv data:; script-src 'self' 'unsafe-eval' 'sha256-<hash of the inline theme script>'; style-src 'self' 'unsafe-inline'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'. Alternatively move the inline script to a static file. Also coerce the numeric chart fields with Number() in charts.js (watched, rated, count, total) rather than relying on the server.

## W3-SR-3 [MED] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 176-190
- Problem: Handlers have no socket timeout and the server is an unbounded ThreadingHTTPServer. A POST that declares Content-Length 8000 and sends nothing pins a thread forever at rfile.read(n). Opening many idle connections exhausts threads. Reaching it needs a local process or a page already past the Host check, so impact is local DoS only.
- Fix: Set Handler.timeout = 10 (StreamRequestHandler applies it to the socket), and read the body in a bounded way. Optionally cap concurrent threads.

## W3-FL-10 [LOW] (Frontend lead reviews Backend)
- File: tests/test_server.py line 186-220
- Problem: Tests cover 503 and 429 mapping and Host and Origin checks, but nothing covers a callback with `error=` and no code, an HTTPError 401 from a data call, a missing Host header, uppercase Host, or a 413/negative Content-Length keep-alive case. None of the tests asserts the leak guard because none exists.
- Fix: Add cases for callback cancel (expects HTML 400), Trakt 401 -> 401, Host: LOCALHOST:port -> 200, and a leak-guard test once R-02 is implemented.

## W3-FL-7 [LOW] (Frontend lead reviews Backend)
- File: server.py line 57-70, 234-238
- Problem: Static files are sent with Cache-Control no-cache and no ETag or Last-Modified, so the self-hosted alpine.min.js (44 KB) and the two woff2 fonts are re-downloaded in full on every load. The font preload is also fetched crossorigin and revalidated each time. This works against the D11 performance goal and D18's self-hosting.
- Fix: Send ETag (hash of bytes or mtime+size) and honour If-None-Match with 304 for /static/*, or Cache-Control: max-age=86400, must-revalidate for .woff2 and alpine.min.js.

## W3-FL-8 [LOW] (Frontend lead reviews Backend)
- File: engine.py line sync() 241-282
- Problem: Because _commit publishes dict(s) copies and the final `_cache[kind] = s` installs a new object every poll, the identity-keyed memo (_memo recs and profile) is invalidated every 60 s poll even when nothing changed, and on a cold first sync a half-built state (no 'verified') is visible. Correctness holds, but the memoization is weaker than intended. Additionally refresh=1 inside the 30 s cooldown is silently downgraded to a normal sync, so a user who presses Refresh right after a first refresh gets no update with no feedback.
- Fix: In the final step skip `_cache[kind] = s` when nothing changed (not dirty and the same sig) so the object identity is preserved. Return a `coalesced:true` flag or just document the cooldown in the UI copy.

## W3-FL-9 [LOW] (Frontend lead reviews Backend)
- File: trakt.py line login_url() 84-100
- Problem: _pending is read and mutated from concurrent request threads (ThreadingHTTPServer) without a lock. The purge loop iterates the dict while another thread inserts, which can raise RuntimeError('dictionary changed size during iteration') and returns 500 from /login.
- Fix: Guard login_url and finish_login access to _pending with a threading.Lock, as _token_lock does for tokens.

## W3-QL-10 [LOW] (QA lead)
- File: tests/test_server.py:25-31, server.py:35-37,264
- Problem: The server tests bind 127.0.0.1 only, while the real server binds 'localhost', which can resolve to ::1. Local_hosts() accepts only localhost:PORT and 127.0.0.1:PORT, so a Host of [::1]:5173 is rejected and no test documents this either way. There is also no test of the process wiring: `server.py` main (PORT, refresher backoff, warm_up) and refresher's failure backoff arithmetic `min(POLL_SECONDS * 2**min(failures,4), 600)` are untested.
- Fix: Add test_ipv6_loopback_host_policy asserting the intended behaviour for Host '[::1]:PORT' (403 if deliberately unsupported, 200 otherwise). Extract the backoff into a pure function `refresh_delay(failures)` and add test_refresh_delay: 0 -> POLL_SECONDS, 1 -> 2x, 4 and 9 -> 16x, never above 600. Add test_refresher_swallows_not_logged_in using a stubbed engine.sync that raises once and a stubbed time.sleep that raises StopIteration to break the loop.

## W3-QL-11 [LOW] (QA lead)
- File: tests/test_engine.py (no coverage), engine.py:121-150,189-212
- Problem: Backend work-order items for the Trakt sync layer are covered only by two sync-failure tests. Not tested: `_optional` swallowing errors (only the watchlist/hidden carry-over is tested), STATE_VERSION mismatch refetching everything, the disk cache round trip (_write_disk/_read_disk with a corrupt or truncated cache file, and file mode), `_fetch_credits` partial failure, `trakt.paged` multi-page fetch (X-Pagination-Page-Count > 1, ordering of merged pages), the FORCE_COOLDOWN window ending (time-based; test uses real time and no clock injection), and evaluate() with a history large enough to produce curves (only the tiny-history skip is tested, so qualityBars/insights quality output is never exercised with real numbers).
- Fix: Add test_engine.test_corrupt_disk_cache_triggers_full_resync (write '{' to CACHE_DIR/shows.json, stub _fetch_* , assert sync() succeeds and rewrites a valid file), test_trakt.test_paged_merges_pages_in_order (stub trakt.call returning headers {'X-Pagination-Page-Count':'3'} and pages [[1],[2],[3]] -> [1,2,3]), and test_evaluate_with_a_large_history: build 150 rated items with a deterministic seed, assert len(curves)==5, every curve has 'absolute' and 'residual' keys, auc values are in [0,1] and best_alpha is not None. Inject a clock (monkeypatch engine.time.time via mock.patch) for the FORCE_COOLDOWN window test instead of relying on wall time.

## W3-SR-4 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py line 88-94
- Problem: _pending is mutated without a lock in login_url and finish_login. ThreadingHTTPServer handles requests concurrently, so a concurrent /login and /callback can raise 'dictionary changed size during iteration' in the eviction comprehension or KeyError in the min() eviction. The result is a 500 or a lost state.
- Fix: Guard _pending with a threading.Lock in both functions.

## W3-SR-5 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py line 110-120
- Problem: Secret files are opened with O_CREAT without O_EXCL and with a predictable tmp name (tokens.tmp, feedback.tmp, cache/<kind>.tmp). The 0o600 mode only applies on creation. If a world-readable or attacker-pre-created tmp file exists (or is a symlink), the token or cache is written with that mode or through the link, and os.replace then promotes it to tokens.json. cache/ is currently 0755; the 0o700 mkdir mode applies only on first creation. The preconditions need local write access to the repo directory.
- Fix: Use O_EXCL after unlinking any stale tmp (or tempfile.mkstemp in the same dir, which is 0600), and os.chmod(CACHE_DIR, 0o700) after mkdir. Apply the same to feedback.py and engine._save.

## W3-SR-6 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 181-182
- Problem: POST accepts any Content-Type and has no Sec-Fetch-Site check. It is protected only by the exact Origin match, which is sound for browsers (a cross-origin simple POST carries Origin). A non-browser client or an old browser omitting Origin is rejected, but the guard rests on a single header.
- Fix: Also require Content-Type: application/json, which forces a CORS preflight for cross-origin callers, and reuse api_origin_ok for the Sec-Fetch-Site check.

## W3-SR-7 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 234-238
- Problem: Static serving is safe: the name regex [\w.-]+ rejects slashes and %2f, and '..' fails is_file. However any file placed in static/ is served, including dotfiles such as .DS_Store and index.html aliases, and there is no allowlist tied to the new file set (alpine.min.js, fonts.css, woff2, tokens.css).
- Fix: Optionally reject names starting with '.' and restrict to suffixes in TYPES (unknown suffixes currently fall back to application/octet-stream).

## W3-SR-8 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/server.py line 96-102
- Problem: api_origin_ok allows requests that carry neither Sec-Fetch-Site nor Origin. DNS rebinding is still blocked by host_ok, so browsers are covered, but the 'same-site' value is rejected only because it is outside the allowlist, which is correct. A non-browser local process can freely call /api/recs?refresh=1&fresh=1 and /api/search, which drive Trakt calls. There is no per-client rate limit beyond engine._search_sem, so a local process can burn the user's Trakt quota.
- Fix: Acceptable for a local-first tool. Optionally throttle refresh=1/fresh=1 server-side to one upstream refetch per N seconds.
