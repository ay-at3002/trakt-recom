# Final work order: backend

Required: every HIGH and MED. LOW only where cheap. SHARED = do only your files' part. Verify each claim by reading the code first; reject wrong ones with evidence.

## F-IE-1 [MED] (Integration engineer reviews the score breakdown and API)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/tests/js/app.test.js whole file; app.js:348-362
- Problem: No Node test touches `breakdown()`, `breakdownText()` or `ringLabel()`. A grep for `breakdown` and `ringLabel` in tests/js returns nothing. The missing-field path (item with no `breakdown`, null, non-object, NaN or string values, all zeros) is untested on the frontend, and so is the ring aria-label text and the sort-by-pct top-two selection. Only the Python side of the field is tested.
- Fix: Add node:test cases. Item without `breakdown` returns [] and `ringLabel` has no ': mostly' suffix. Valid shares filter out zeros. Top-two ordering is correct. `ringLabel` includes '(crowd + taste)'. Non-numeric values are dropped.

## F-IE-2 [MED] (Integration engineer reviews the score breakdown and API)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py 474-480; static/app.js:348-355
- Problem: `breakdown.labels` (the 'Close to X', 'Trakt recommends it' and 'Taste fit 62%' strings) is built and tested for every item but never rendered. `breakdown()` reads `v.label` only when `v` is an object, and the API sends ints, so `note` is always ''. The UI never uses `p.note`. The API payload therefore carries unused data. The UI also accepts shapes the server never emits (`share`, `pct`, `value`), which hides contract drift.
- Fix: Either show `labels[key]` as the hero row tooltip or detail (`p.note = b.labels?.[key]`), or drop `labels` from the payload and its tests. Remove the unused object-shape branches in `breakdown()`.

## F-IE-3 [MED] (Integration engineer reviews the score breakdown and API)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/engine.py 466-468
- Problem: The feedback share is `W_FEEDBACK * fb_score`, where `fb_score` is 0.5 when neutral and below 0.5 when dislikes dominate. A title close to something you disliked therefore shows a positive 'Your feedback N%' as if it were a reason for the match, while its real effect is a penalty. The same applies to a neutral 0.5 once feedback exists. This is a truthfulness gap against D14 ('honest score').
- Fix: Show the feedback share only when `fb_score > 0.5`, with its excess folded into the other terms. Or label it 'Your feedback' only when `nearest` is set (the positive case). Add a test with a disliked neighbour.

## F-RE-1 [MED] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/.gitignore 1-5
- Problem: .gitignore lists .env, tokens.json, feedback.json, cache/ and __pycache__/ but not .run/. OPERATIONS.md section 1 says to add it. bin/recom start writes .run/recom.pid and .run/recom.log, which show up as untracked once the server runs. The secrets guard in bin/check checks only four paths, so it will not flag them. The log holds tracebacks, and the first commit ('git add .') would pick it up.
- Fix: Add '.run/' to .gitignore. Add .run to the 'for p in .env tokens.json feedback.json cache' check-ignore loop in bin/check and to the tracked-files regex. Optionally add a test that runs git check-ignore on every path bin/recom writes.

## F-RE-2 [MED] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/bin/recom stop) branch and alive()
- Problem: alive() only runs kill -0 on the PID in the file, and stop sends SIGTERM to that PID. After a crash, a reboot or a SIGKILL the PID file is stale, and if macOS has reused the PID for another process, 'bin/recom stop' kills that unrelated process, and 'status' and 'start' report it as running or already running. Stop also does not wait for exit, so 'stop && start' (the documented upgrade step) can race and hit 'port 5173 in use'. None of start, stop or the stale-PID path is covered by BinScriptsTest, which tests only backup, status-when-stopped and usage.
- Fix: Before killing, check that the PID's command line is this repo's server (for example 'ps -p $pid -o command=' contains 'server.py'); otherwise drop the stale file. After kill, poll up to about 5 s for exit. Add a test with a stub or sleep process and a stale PID file.

## F-RE-3 [MED] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/tests/test_server.py 157
- Problem: OPERATIONS.md section 6 step 4 and the sign-off say the self-hosted alpine.min.js SHA-256 is pinned and enforced. The only check is a byte length (44659), and no test hashes it. Likewise there is no automated check of the WCAG contrast pairs in tokens.css (gate 2), nor of the CSS classes used in index.html, nor of the new banner, About dialog and breakdown markup. A same-length corruption or a token edit that breaks AA passes bin/check.
- Fix: Add a test that compares hashlib.sha256 of alpine.min.js and the font files to recorded values. Add a small stdlib contrast test over the token hex values in both themes. Add a test that every class= used in index.html exists in style.css.

## F-SA-1 [MED] (Security auditor, final pass)
- File: bin/recom alive/stop (lines 8, 22-24)
- Problem: alive() only runs kill -0 on the PID in .run/recom.pid. After a reboot or crash the PID file is stale, and the PID may now belong to an unrelated process of the same user. `bin/recom stop` then kills it, and `status` and `start` report 'running' or 'already running' wrongly.
- Fix: Confirm the process is ours before trusting or killing it, for example `ps -p "$pid" -o command= | grep -q 'server.py'` inside alive(). Remove the PID file when the check fails.

## F-SA-2 [MED] (Security auditor, final pass)
- File: .gitignore 1-5
- Problem: Local-state paths are not ignored: .run/ (pid and log; the log holds server tracebacks), *.tmp (tokens.json.tmp and feedback.json.tmp, left behind if a crash happens mid-write), and feedback.json.v*.bak (a full copy of the user data). A `git add .` after a crash or migration would stage them. Only the .bak files are caught by the check script, and only once tracked or staged.
- Fix: Add `.run/`, `*.tmp`, `feedback.json.v*.bak`, `.env.*` and `*.bak` to .gitignore.

## F-SA-3 [MED] (Security auditor, final pass)
- File: bin/check Secrets guard block
- Problem: The guard's coverage is narrower than its success message claims ('nothing secret is tracked'). The regex anchors exact names, so `.env.local`, `.env.bak`, `tokens.json.tmp` and `tokens.json.bak` pass. It looks only at the index, so untracked, non-ignored secret files pass. It never inspects content or history. It also hard-codes `check-ignore -q cache`, which may fail spuriously on a fresh clone where cache/ does not exist yet (pattern `cache/` matches directories only; I could not confirm this).
- Fix: Broaden the regex to `(^|/)(\.env(\..*)?|tokens\.json.*|feedback\.json.*)$|^cache/|^\.run/`. Also fail if `git status --porcelain --untracked-files=all` lists any of those names. Check `cache/` with `git check-ignore -q cache/x` or create the dir first.

## F-SA-4 [MED] (Security auditor, final pass)
- File: feedback.py _load (corrupt/newer-schema path), get()
- Problem: SchemaError is raised from feedback.get(), which engine.recommend, search and insights call on every request (engine.py lines 425, 681 and 832). server.fail() has no SchemaError branch, so a corrupt or newer-version feedback.json makes /api/recs, /api/search and /api/insights return a generic 500 'internal error'. The whole app is unusable, and the actionable message ('restore a backup') only reaches the log. The data is correctly never overwritten, but the failure mode is opaque.
- Fix: Map feedback.SchemaError in server.fail() to a 500 or 503 with a clear message such as 'feedback.json unreadable; run bin/recom backup / restore'. Optionally degrade reads to empty feedback while still refusing writes.

## F-AE-8 [LOW] (API engineer reviews the new interface and fallbacks)
- File: tests/js/app.test.js n/a
- Problem: No JS tests exercise breakdown(), breakdownText(), ringLabel(), the degraded flag, or the missing-breakdown case. README says 45 JS tests and the suite reports 46. The same release gate (docs match behaviour) is slightly off.
- Fix: Add tests for breakdown with missing, object-valued, NaN and zero values, for degraded when window.__recomDirectives is unset, and for the ringLabel output. Update the README count.

## F-IE-4 [LOW] (Integration engineer reviews the score breakdown and API)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/tests/js/harness.js 2
- Problem: The documented command `node --test tests/js/` fails on Node 22.17.1 with MODULE_NOT_FOUND for the directory ('tests 1, fail 1'). Only the glob form `node --test tests/js/*.test.js` (used by `bin/check` and the README) works. Anyone following the harness comment, or the review brief's command, sees a false failure.
- Fix: Change the comment to the glob form. Optionally make `bin/check` fail loudly if the glob matches no files.

## F-RE-5 [LOW] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/bin/check Secrets guard section
- Problem: The guard runs only inside a git repository and skips with a green 'not a git repository: guard skipped'. It checks git ls-files --cached, so it catches tracked files but not working-tree files that would be added later. The OPERATIONS.md checklist step 3 also requires a compile check that writes no .pyc. That is satisfied via compile(), but nothing installs bin/check as a pre-commit hook (OPERATIONS marks the hook P1). The checks are therefore opt-in and easy to forget before the first commit.
- Fix: Add a one-line 'git config core.hooksPath' or a .git/hooks/pre-commit installer step to the README. Make the guard also scan 'git status --porcelain' for untracked non-ignored secret-named files.

## F-RE-6 [LOW] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/trakt.py 18-21
- Problem: If the VERSION file is missing or unreadable, VERSION silently falls back to '0.0.0' and the User-Agent becomes trakt-recom/0.0.0. The consistency test reads the repo's own VERSION, so it cannot catch a broken or relocated file. Bumping the version also has no single enforced step: VERSION, the top CHANGELOG heading and the STATE_VERSION or feedback-version policy are linked only by convention and one test.
- Fix: Keep the fallback but log a warning once, or fail the test if trakt.VERSION == '0.0.0'. Add a release checklist item 'bump VERSION, CHANGELOG, Data line' to OPERATIONS.md.

## F-RE-7 [LOW] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/bin/recom logs) and start) branches
- Problem: Documented, not fixed: the log is appended forever with no size cap or rotation. 'logs' tails with -f, so it never returns in scripts. 'start' relies on 'sleep 1' to detect a failed launch, so a slow import or late bind error is reported as success. Backup keeps five files by mtime ordering via 'ls -1t | tail', which depends on filenames with no spaces, an assumption that currently holds.
- Fix: After start, poll the port with curl or nc for a few seconds instead of a fixed sleep. Rotate or truncate the log on start when it exceeds a size threshold, and give 'logs' a '-n' mode with no -f.

## F-RE-8 [LOW] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/tests/test_server.py 500
- Problem: UNVERIFIED hang signal. My first Python suite run printed 'Ran 127 tests in 2.575s OK' but the shell's time reported about 17 minutes wall time at 0% CPU, and the call had exceeded the 120 s timeout. The second run completed normally (1.6 s). This may have been machine sleep or the tool, but it can also mean a non-daemon thread or socket lingers at interpreter exit. I could not re-time because the classifier refused further runs. The test that sets server.Handler.timeout = 0.1 and the stalled-socket test are the likeliest source of slow teardown, though the original is restored in tearDown.
- Fix: Run 'time python3 -B -m unittest discover -s tests' a few times on the maintainer's machine. If wall time exceeds CPU time substantially, find the lingering thread with faulthandler.dump_traceback_later.

## F-SA-5 [LOW] (Security auditor, final pass)
- File: feedback.py _load validation
- Problem: Validation checks only that the 'shows' and 'movies' sections are dicts. A hand-edited or partially written entry that is not a dict, or has a non-list tags field, passes the schema check and fails later inside engine as a 500.
- Fix: Validate each entry (dict with an action in ACTIONS and list tags) in _load, raising SchemaError, or make the engine tolerant of malformed entries.

## F-SA-6 [LOW] (Security auditor, final pass)
- File: bin/recom backup (python3 -c json.load check)
- Problem: The backup validity check accepts any JSON, such as `[]` or `{"version":99}`. A file the server would refuse to load is backed up, rotates out good backups (only the last 5 are kept), and the user is told it succeeded.
- Fix: Validate with the same rules as the server, for example `python3 -B -c 'import feedback; feedback._load()'` run from the repo root, or at least check that the top level is an object with an int version.

## F-SA-7 [LOW] (Security auditor, final pass)
- File: bin/recom start (nohup ... >>"$LOG")
- Problem: The log file is created with the default umask (0644) and grows without bound or rotation. Server tracebacks go there, and they can include Trakt URLs and error bodies. It lives in the repo tree but is not gitignored (see the .gitignore finding).
- Fix: Run `umask 077` before creating .run and the log, and truncate or rotate the log on start or in the backup command.

## F-SA-8 [LOW] (Security auditor, final pass)
- File: server.py csp() (line 45)
- Problem: The policy includes 'unsafe-eval' (needed by the standard Alpine build) and style-src 'unsafe-inline' (needed by the :style bindings), so the CSP gives weak protection if any injected HTML reaches an x-html or attribute sink. Trakt-supplied text is rendered with x-text, and href values are built from https://trakt.tv prefixes, so I found no exploitable path today.
- Fix: Document the accepted risk. Consider the Alpine CSP build later, and keep x-html out of the templates.
