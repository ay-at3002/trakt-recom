# Release sign-off (CPTO)

**Recommendation: conditional GO for personal use.** The product meets its core promises with independent evidence. Three items are still in flight and two need your decision; none is a known defect in what you will see. This page is updated as they close.

## Release gates (from DECISIONS.md)

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Tests pass; zero watched, rated or hidden titles in any row or the full pool | **PASS** | 127 offline tests pass (28 at the start). Independent live check on your real data: 0 leaks across six views (shows and movies, three taste-memory and vibe settings each) against 1,594 seen keys for shows, 5,323 for movies and your titles hidden on Trakt. The runtime guard also reports `leaks_dropped` 0. |
| 2 | WCAG AA contrast in both themes; focus indicators visible | **PASS, with caveat** | I computed 12 text and UI pairs for both themes from the token values: all pass, lowest 4.91:1. Focus outlines are inset where a clipping container hid them. Caveat: the A11y Enforcer plugin could not run in this session, and no manual screen-reader test was done. |
| 3 | No console errors; no layout shift | **PASS** | Fresh browser tab: zero console errors across load, Insights, Movies and Shows. Cumulative layout shift 0 across load, scrolling and collapse. |
| 4 | Peer review by a different engineer than the author | **PARTIAL** | Two full rounds done (70 and 64 findings, no exploitable security issue). The latest round of changes (score breakdown, About dialog, notices, scripts, new tests) has not had a peer review yet. A final review runs before release. |
| 5 | Docs match shipped behaviour | **IN PROGRESS** | A technical writer is bringing README, ARCHITECTURE and LLD in line with the code and listing every discrepancy it fixes. |

## Extra release blockers decided later (D15, D23)

| Blocker | Status |
|---|---|
| Host and Origin validation on every route | **PASS**: wrong Host gets 403 on GET, static and POST; missing or cross-site Origin on POST gets 403; `127.0.0.1` works; traversal gets 404; oversized body gets 413. |
| Runtime seen-title leak guard | **PASS**: built, tested, reports `leaks_dropped`. |
| 429 backoff and transient-error handling | **PASS** in code and tests; not exercised against a real 429. |
| Honest first-run flow | **PASS**: styled login-failed page; loading copy says the first sync can take about 20 seconds. |
| Honest match score | **PASS**: hero shows "Match (crowd + taste)" with a labelled breakdown that sums to 100 and a plain "How match works" explanation. |
| Token refresh works for real | **PASS**: tested live against Trakt with a backup taken first. Both tokens rotate, file stays `0600`. Trakt access tokens last 7 days, so refresh runs weekly. |

## Other measured results

- Performance (one machine, one browser, no CPU throttling): first paint 52 ms, largest paint 108 ms, no long tasks, scrolling an 8,000 px page at p95 9 ms per frame, every toggle in one frame, 11 MB memory, 94 KB transferred.
- Privacy: the page contacts only `localhost` and Trakt's poster CDN. Alpine.js and the font are self-hosted with the pinned hash verified.
- Compliance: the required "not endorsed by Trakt" line and a third-party notices file are in the product.

## Still open before release

| Item | Owner | Blocking? |
|---|---|---|
| Backend team's last items: automated frontend tests and a test-runtime fix (suite slowed from about 1 s to about 9 s) | Backend and QA team | No; sign-off does not depend on them |
| Final peer review of the latest changes (gate 4) | CPTO, after the Backend team reports | **Yes** |
| Docs update (gate 5) | Technical writer | **Yes** |
| Your acceptance walkthrough, about 25 minutes (`UAT.md`) | CEO, or CPTO if delegated | **Yes** |
| First commit (nothing is committed; no undo history today) | CPTO, on your say-so | **Yes**, before any further changes |

## Known limits, stated plainly

- Only one browser engine was tested (the in-app Chromium). Safari and Firefox are untested and the compatibility matrix versions are unverified. A few CSS fallbacks were added defensively.
- Trakt's own terms and branding guide could not be read by the compliance researcher; that needs a manual read before sharing the app beyond you.
- On movies, your taste adds almost nothing beyond the crowd rating (measured). The app is honest about this; its value is the never-seen filter, the many ways in, search, feedback and the watchlist and Trakt signals.
- The shows personalisation evaluation is low confidence (10 low ratings in the test set).
- All personas and stakeholder reviews in `docs/product/` are simulated, not real user research.
- A single machine, no soak test over several days yet, and no end-to-end browser test suite.

## Decisions for the CEO

1. Run the 25-minute acceptance walkthrough yourself, or delegate it to me?
2. Approve the first local commit?
3. Pick a licence for Recom if you ever plan to share it (not needed for personal use).
