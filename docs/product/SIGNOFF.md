# Release sign-off (CPTO)

**Recommendation: GO for personal use, pending your acceptance walkthrough.** The product meets its core promises with independent evidence, and every release blocker decided along the way is closed. What remains is yours to run (`UAT.md`, about 25 minutes) and a short list of accepted limits, stated plainly below.

## Release gates

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Tests pass; zero watched, rated or hidden titles in any row or the full pool | **PASS** | 163 offline Python tests and 60 Node tests pass. Independent live check on your real data, run after the last code change: 0 leaks across six views (shows and movies at three taste-memory and vibe settings each) against 1,594 seen keys for shows, 5,323 for movies and your titles hidden on Trakt. The runtime guard reports `leaks_dropped` 0. |
| 2 | WCAG AA contrast in both themes; focus visible | **PASS, with caveat** | 12 text and UI pairs computed from the tokens after the last style change: all pass in both themes (text pairs 4.91:1 or better; the lowest figure, 4.09:1, is the light theme's input border, which needs 3:1). Keyboard focus is visible and returns to the opener after the title dialog closes. Caveat: the A11y Enforcer plugin could not run in this session, and no screen-reader test was done. |
| 3 | No console errors; no layout shift | **PASS** | Fresh-tab console clean; layout shift 0; first paint 52 ms, largest paint 108 ms; scrolling a full page at p95 9 ms per frame (one machine, one browser, no CPU throttling). |
| 4 | Peer review by a different engineer than the author | **PASS, with accepted risk** | Three independent review rounds (70, 64 and 38 findings; no exploitable security issue; every HIGH and MED fixed or rejected with evidence). Not independently reviewed: the title detail dialog and the final fixes that followed. I tested those end to end in the browser instead (below). |
| 5 | Docs match shipped behaviour | **PASS** | A technical writer audited README, ARCHITECTURE and LLD against the code and corrected about 25 discrepancies; stale product docs and the internal round labels were cleaned afterwards. |

## Additional blockers (D15, D23): all closed

| Blocker | Evidence |
|---|---|
| Host and Origin validation on every route | Wrong Host gets 403 on GET, static and POST; missing or cross-site Origin on POST gets 403; `127.0.0.1` works; traversal 404; oversized body 413. |
| Runtime seen-title leak guard | Built and tested; reports `leaks_dropped`. |
| 429 backoff, transient errors | Implemented and tested; a real 429 has never been observed. |
| Honest first-run flow | Styled login-failed page; truthful loading copy; script-failure banner that works even if Alpine fails to load. |
| Honest match score | "Match (crowd + taste)" with a labelled breakdown that sums to 100 and a "How match works" explanation that also shows in compact mode. |
| Token refresh in real life | Tested live against Trakt: both tokens rotate, the file stays `0600`. Trakt access tokens last 7 days. |

## The title detail view, tested end to end in the browser (D25)

- Opens from a search result (keyboard Enter), a tile and the hero; each shows the correct title, metadata, chips, overview, match label and the breakdown rows.
- A watched title shows "You have watched this" with only Open on Trakt and Copy link; an unwatched one also shows Like, Not for me and Already seen.
- Escape closes it, page scrolling is restored, and focus returns to the tile link or the hero poster (or, from search, to the search box or the page's main region).
- The actions are a sticky footer: visible at 1280×800 and at 375 px, where the dialog is a full-screen sheet with no horizontal overflow.

## Other results

- Privacy: the page contacts only `localhost` and Trakt's poster CDN; Alpine.js and the font are self-hosted and the hash is pinned and tested. The README states exactly what contacts the network.
- Compliance: the required "not endorsed by Trakt" line, a third-party notices file and an About dialog are in the product.
- Version 0.9.0, a changelog, a start/stop/backup script and a pre-commit check exist.
- Git: three commits plus the commits for this final round, no remote, no co-author lines, no secrets in any commit.

## Known limits (accepted)

- Only one browser engine was tested (the in-app Chromium). Safari and Firefox are untested; the minimum versions in the compatibility matrix are unverified.
- Trakt's own terms and branding guide could not be read automatically; they need a manual read before the app is shared beyond you.
- On movies your taste adds almost nothing beyond the crowd rating (measured), so the score is honest about being mostly the crowd. The product's value is the never-seen filter, search, feedback, the watchlist and Trakt signals, and the many ways in. The shows evaluation is low confidence (10 low ratings in the test set).
- No automated end-to-end browser test and no multi-day soak test yet.
- One low-priority inconsistency: after closing the title dialog opened from search, focus sometimes lands on the main region instead of the search box (it is never lost).
- All personas and stakeholder reviews in `docs/product/` are simulated, not real user research.

## What the CEO does next

1. Run the acceptance walkthrough (`UAT.md`, about 25 minutes) and sign the sheet, or tell me what failed.
2. Decide whether to read Trakt's terms yourself or delegate it to me before sharing the app with anyone.
3. Pick a licence for Recom if you ever share it.
