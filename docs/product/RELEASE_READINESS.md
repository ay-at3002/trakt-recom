# Release readiness: gap register (CPTO)

Honest sweep of what a real launch needs that the foundry has not yet handled. P0 blocks release; P1 should ship in v1; P2 is v1.1 or later. Status is as of the end of the second fix round.

## P0: blocks release

| # | Gap | Why it matters | Owner | Status |
|---|---|---|---|---|
| G1 | Nothing is committed. The only restore point is a temporary snapshot outside the repo. | One bad edit has no undo; no history for review. | CPTO, on the CEO's go-ahead | Waiting for the CEO to say "commit" |
| G2 | The D14 and D15 product items are only partly built: the match-score legend and per-card breakdown, truthful first-run loading copy, the "how it works" explanation. | Core trust promise; all stakeholders asked for it. | Frontend and Backend teams (API needs a `breakdown`) | Not assigned yet |
| G3 | Performance was fixed structurally but never measured. The CEO reported lag. | Fix is unproven. | CPTO | **Measured, closed.** Desktop 1280x800, in-app Chromium, warm server: first paint 52 ms, largest paint 108 ms, DOMContentLoaded 34 ms, no long tasks at load or during a full-page scroll; scrolling the full 8,000 px page gave frame time p50 8.3 ms, p95 9.1 ms, worst 9 ms, 0 frames over 33 ms; collapse all, expand all, density and theme toggles each completed in one frame (16 to 17 ms); 682 DOM nodes at load (about 31 tiles mounted, up to about 180 after scrolling), JS heap 11 MB, 14 requests and 94 KB transferred. Caveat: one machine, one browser, no CPU throttling; re-measure on a slower profile before calling it final. |
| G4 | The accessibility checker has not been run by me on the final UI in both themes. | Release gate 2. | CPTO with A11y Enforcer | After the teams finish |
| G5 | Only one browser engine has been used (the in-app Chromium). The UI uses `:has()`, `inert`, `color-mix`, `@property`, `content-visibility`. | Safari or Firefox may render differently or break. | Cross-browser auditor | Starting now |
| G6 | The token refresh flow has never run against the real Trakt API (only unit tests). Trakt tokens expire, so a first-time failure would log the CEO out unexpectedly. | A silent failure months after launch. | Backend team | **Tested live, closed.** With a 0600 backup taken first, the real refresh path (PKCE, no client secret) succeeded: access and refresh tokens both rotated, `created_at` advanced, file mode stayed 0600, and an authenticated call worked afterwards. Finding: access tokens last 7 days (`expires_in` 604800), so refresh runs weekly, not rarely; the single-use token lock matters. A soak test (G18) should span at least two refresh cycles. |

## P1: should ship in v1

| # | Gap | Owner | Status |
|---|---|---|---|
| G7 | Legal and terms: Trakt API terms, attribution for Trakt images and branding, licences for the vendored Alpine.js (MIT) and Figtree (OFL). Not researched. | Compliance researcher | Starting now |
| G8 | Operations: no one-command start script, no runbook (start, stop, reset login, back up `feedback.json` and tokens, restore), no changelog or versioning, no local pre-commit checks. | Release engineer | Starting now |
| G9 | No real acceptance test with the CEO. Every persona so far is simulated. | UAT planner (script), CEO (session) | Script starting now |
| G10 | No automated frontend tests (state logic, chart builders) and no end-to-end browser test. | Backend and QA team, using Node and the webapp-testing skill | Planned |
| G11 | Scripted checks for deterministic review findings (class coverage, contrast ratios, pinned hash, seen-title invariant). | Backend and QA team | Planned |
| G12 | Real dates: PROGRAM.md has relative milestones only. | CPTO | After G1 to G6 are sized |
| G13 | Token and cost tracking for the whole foundry; per-session usage and timing were not captured. | CPTO | Capture from the next round |
| G19 | No graceful degradation when a script fails to load. Found by accident: if `directives.js` fails (for example a server restart mid-load), Alpine silently ignores the unknown `x-inview` and `x-reveal`, and rows render as empty placeholders with no error shown. | Frontend team | Found during measurement; not yet assigned |

## P2: v1.1 and later

| # | Gap | Source |
|---|---|---|
| G14 | `/api/health`, structured logging, feedback and cache schema versions beyond the cache version | D15 |
| G15 | "Tonight" mode, collapsed Tune panel, discovery and filter controls, editable taste weights | D16, D20 |
| G16 | Local-only opt-in event log and the north-star metric | D17 |
| G17 | Per-user state behind a profile key (growth seam) | D19 |
| G18 | Soak test: the server running for days (memory growth, poller drift, token expiry) | Ops |

## Open questions that only the CEO can answer

1. Is "acceptance" a live session with you using the app, or do you delegate it to me?
2. Is this a personal tool forever, or might a second user ever need it? (Affects G17.)
3. Any hard date you want the release by?
