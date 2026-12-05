# QA checklist

Owner: QA team. Run by the QA lead before the CPTO merges any PR. QA verifies; it does not rewrite. A finding goes to the CPTO with exact
repro steps and a proposed fix, and the owning team fixes it. Verdicts: **pass**, **pass with notes**, **fail**. Every report lists the
evidence (command and output, or what was seen) and what was **not** verified.

## 0. For every PR

Check out the PR head in a throwaway worktree (`git worktree add --detach <dir> origin/<branch>`), never in another team's checkout, and remove it after.

- [ ] `gh pr view <n> --json isDraft,mergeable,mergeStateStatus,files`: not a draft, mergeable, no unexpected files.
- [ ] `git merge-tree --write-tree origin/main HEAD` exits 0 (merges cleanly now). If it conflicts, report; do not fix.
- [ ] `bin/check` passes on the branch (Python tests, compile check, JS syntax, JS tests, secrets guard, staged scan). Record the exact test counts
      (`Ran N tests`, `# pass N`), not just "passed".
- [ ] No secret-named file in the diff (`.env*`, `tokens*.json`, `feedback.json*`, `cache/`, `.run/`, `*.pem`, `*.bak`, `*.tmp`), no client ID,
      token or key in the diff (`gh pr diff <n> | grep -nE 'client|token|secret|sk-|ghp_'`).
- [ ] Commit messages are conventional and carry no `Co-Authored-By` or "Generated with" line (`git log origin/main..HEAD --format=%B`).
- [ ] **FAIL if present:** the PR body or any commit message carries a `Generated with` footer or a `Co-Authored-By` line (owner's standing rule, commits
      and PR bodies alike): `gh pr view <n> --json body --jq .body | grep -iE 'generated with|co-authored'` must print nothing.
- [ ] README is in step with the change (the hook only warns). Behaviour changed, README unchanged: note it.
- [ ] The PR body says what changed and what was tested; the claims in it match the diff.
- [ ] Stale references: line numbers, backlog IDs (`R-nn`), decision IDs (`D-nn`) and file paths named in docs still exist on current main.

## 1. Backend PRs (`server.py`, `trakt.py`, `feedback.py`, `bin/`)

- [ ] New or changed behaviour has a test that fails without the change (revert the fix locally, run the test, expect red, restore).
- [ ] Request path stays offline: no network call added to `/api/recs`, `/api/search`, `/api/insights` (Trakt calls belong in the sync tier).
- [ ] Read-only toward Trakt: no POST, PUT or DELETE to Trakt added. Trakt rate limit respected (1000 GET per 5 minutes; 429 plus `Retry-After`).
- [ ] Every `/api/*` request needs the header `X-Recom: 1` (PR #10). Without it the server must answer 403, with it 200 (or 401 when logged out). Any new
      `fetch` in `static/` or call in a script must send it. Hand-made `curl` calls need `-H 'X-Recom: 1'`; POSTs also need a same-origin `Origin`.
- [ ] `/api/*` still refuses a foreign `Origin` or `Host` (see `api_origin_ok`); server still binds `localhost` only.
- [ ] Input limits and error codes: bad JSON, oversized body, unknown kind, empty query. Expect a clean 4xx JSON error, never a traceback.
- [ ] `feedback.json` is the only irreplaceable file: schema changes need a version bump and a backup path first (R-18). Writes stay atomic.
- [ ] No secret reaches the log (`bin/recom logs`) or an error message.
- [ ] Shell changes: `sh -n bin/recom bin/check`; `bin/recom status` only (never `stop` or `start` against the running app, see section 5).

## 2. Frontend PRs (`static/`)

- [ ] `node --check` on each changed `.js` (done by `bin/check js`); JS unit tests cover new logic.
- [ ] Browser acceptance (section 5) on the changed screen, in dark and light theme, at desktop width (1440) and phone width (375).
- [ ] Browser console: zero errors and zero warnings on load and after each interaction (`read_console_messages`).
- [ ] Keyboard: Tab order sensible, focus visible, dialog traps focus and closes on Escape, search shortcut works.
- [ ] No horizontal page scroll at 375 px; touch targets about 44 px; text readable at 200 percent zoom.
- [ ] Alpine.js only, no build step, no new third-party script or CDN, no network request off localhost except Trakt links the user clicks
      (`read_network_requests`).
- [ ] Empty, loading and error states each shown once (for example a vibe nothing recognises, a title with no overview).
- [ ] The user's original complaint, if the PR fixes one, is reproduced on main first, then shown fixed.

## 3. Model, scoring and vibe PRs (`engine.py`, `vibes.py`)

- [ ] Python tests plus any new offline evaluation; the PR states the metric, the baseline and the holdout size.
- [ ] Anything touching ranking clears the existing +0.02 blend AUC gate (S17), or ships as a labelled row that does not change the score.
- [ ] Never-watched guarantee: no watched title in any row, search suggestion or hero (spot check with real data through `/api/recs`).
- [ ] Scores deterministic for the same inputs; memo key includes every new input; score parts still sum to the shown percent
      (`breakdown` shares add to 100).
- [ ] Vibe inputs: `scary`, `scary, funny`, `scary feel good`, `dark comedy`, an unknown word, an empty box, 7 vibes (cap is 6), non-ASCII text.
      Each gives an honest read-out under the box and an honest empty state, never a silent no-op.
- [ ] Optional model (Laya) is optional: with it absent the stdlib fallback runs and nothing errors.
- [ ] Request time on a warm cache stays near the previous time (`curl -w '%{time_total}'` on `/api/recs`, three runs, before and after).

## 4. Docs PRs

- [ ] Every link and image path in the diff resolves (`for f in $(grep -o 'docs/[A-Za-z0-9_/.-]*' README.md); do [ -e $f ] || echo MISSING $f; done`).
- [ ] Rendered README read top to bottom through `gh pr diff <n>`; headings, lists and tables intact; captions match their images.
- [ ] Claims about shipped behaviour match the code and README on current main; claims about Trakt endpoints match Trakt's API docs
      (spot check at least three: auth requirement, path, limits). Note `developer.trakt.tv` and `trakt.docs.apiary.io` render with JavaScript, so
      use the browser tools, not a plain fetch.
- [ ] Proposals do not contradict a decision in `DECISIONS.md` or a scope item in `PRD.md` section 4.2 without saying so.
- [ ] Screenshots: open every PNG (Read), confirm no poster, backdrop, logo or other third-party artwork is recognisable, sizes sensible
      (a few hundred KB each), no token, username or email visible. Real titles and counts from the owner's account are personal data in a public
      repo: flag them to the CPTO for a decision.
- [ ] Docs only PR: confirm no code file changed (`gh pr view <n> --json files`).

## 5. Browser acceptance on http://localhost:5173

The running app is main, started by the owner. QA rules for it:

- Never stop, restart or reload-kill it (`bin/recom stop`, `kill`) without telling the CPTO first. Check `curl -s -o /dev/null -w '%{http_code}' http://localhost:5173/` (expect 200). API probes need `-H 'X-Recom: 1'` and are GET only: `curl -s -H 'X-Recom: 1' http://localhost:5173/api/status`.
- Port 5173 is hard-coded in `server.py`, so a PR branch cannot run beside main. A frontend or backend PR that needs a live check has two options:
  (a) ask the CPTO for a window to stop main, run the PR branch from its worktree, then restore main; (b) read-only checks on main for the baseline and
  the unit and JS-harness tests for the branch. A worktree has no `.env` or `tokens.json`, so it shows the logged-out screen; copy them in only for the
  test, never stage them.
- On the live app do not click Like, Not for me or Already seen, and do not use Reload from Trakt: they write the owner's `feedback.json` or hit Trakt.
  Read, scroll, open dialogs, type into the vibe and search boxes, change theme and taste memory only.

Smoke script (built-in browser tools, about 5 minutes):

1. Navigate to `http://localhost:5173/`; `get_page_text`: For you shows hero, "What this match is made of", rows, no error banner.
2. `read_console_messages` with `onlyErrors`: empty.
3. Vibe box: type `scary`; expect a read-out line ("read as ...") and a "Matches your vibe" row first with a Vibe share in the hero breakdown.
   Clear it (x); rows return to "Top picks for you".
4. Vibe box: `zzzz qqqq` gives an honest "nothing recognised" state, not a blank page.
5. Search (`Cmd+K`): a known title opens the details dialog with the match breakdown; Escape closes it.
6. Insights tab: radar, histogram, decades, languages, activity and health cards all render, no empty box.
7. Theme toggle: both themes readable, no unstyled flash.
8. `resize_window` to mobile (375x812), reload, repeat steps 1 and 3; reset to `desktop` when done.
9. `read_network_requests`: only `localhost:5173` requests; no third-party host.

## 6. Report format

```
PR: <n> <title>   Verdict: pass | pass with notes | fail
Evidence: <command -> output, counts, what was seen>
Findings: <id, severity (block / should fix / note), exact repro steps, proposed fix, owning team>
Not verified: <what was out of reach and why>
```

Findings of any size that need a long write-up go in the shared notes folder, with a pointer in the message.
