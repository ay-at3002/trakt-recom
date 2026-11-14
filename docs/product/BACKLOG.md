# Recom: Prioritised Backlog (RICE)

Owner: Program Manager (scoring with Product Manager). Companion: `PROGRAM.md` (milestones, RACI, risks).

**Honesty note.** Every score below is an ESTIMATE under stated assumptions. There is no usage data (one user,
localhost, no telemetry) and none is invented. Stakeholder asks come from SIMULATED proto-personas (casual viewer,
cinephile, privacy/ops engineer, executive sponsor), the UX researcher's heuristic review, the PRD gap list and the
analytics PM's event plan. Items marked "verify" come from reviews of the code that must be confirmed by reading the
code before changing it.

## 1. How scores are computed

RICE = Reach x Impact x Confidence / Effort. Higher is better.

- **Reach (1 to 10).** Share of the owner's sessions that touch the item. 10 = every session or every request; 5 =
  about half; 2 = first run, rare flows, or a rare failure; 1 = only a second person, hypothetically. Because the
  real user count is one, reach measures frequency of exposure, not number of users. Hardening items get reach 10
  when they sit on every request path.
- **Impact (0.25, 0.5, 1, 2, 3).** 3 = protects or delivers the core promise (never-watched, privacy, no data loss);
  2 = clearly changes a core job (J1 find tonight, trust, understanding); 1 = noticeable improvement; 0.5 = small;
  0.25 = minimal.
- **Confidence (0.3 to 0.9).** 0.9 = defect confirmed in the PRD, docs or reviews with a known fix; 0.7 = well
  supported but the payoff is an assumption; 0.5 = depends on a simulated persona claim; 0.3 to 0.4 = speculative.
  Nothing is 1.0 because no item is validated with real users.
- **Effort (engineer-days).** One engineer who knows the codebase, from METRICS section 6 where it exists and
  otherwise a PM and engineering estimate. Size column: S = up to 0.5 d, M = 0.75 to 1.5 d, L = 2 d or more.

**Ordering rules.** (1) Items flagged **GATE** are release blockers or release-criteria items and ship regardless of
score. (2) Otherwise sort by RICE. (3) Tie or a dependency overrides score order (dependencies are listed). (4) A
product-owner override is allowed only with the reason written in the Notes column; one exists (R-26).

Role abbreviations: PdM Product Manager; PgM Program Manager; UXR UX Researcher; SD Staff Designer; FEL Frontend
Lead; FE Senior Frontend Engineer; DV Dataviz engineer; BE Backend engineer; QA QA engineer; A11y Accessibility
reviewer; Perf Performance reviewer; Sec Security reviewer; TW Tech writer; APM Analytics PM; CTO CTO/Foundry Head.

Milestones: MS0 D+0 to D+1, MS1 D+1 to D+5, MS2 D+5 to D+10, MS3 D+8 to D+14, MS4 D+14 to D+17, MS5 v1 release
D+18, MS6 v1.1 and growth decision D+19 onward (see `PROGRAM.md` section 3).

Source tags: **PRD** gap or open question; **UX** UX researcher issue; **CASUAL / CINE / OPS / EXEC** simulated
stakeholder ask; **MET** analytics instrumentation (METRICS section 6 item); **W1** first-audit reviewer work order.

## 2. Backlog

| Rank | ID | Item | Source | R | I | C | E (d) | RICE | Owner | Size | Milestone | Notes and dependencies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | R-01 | **GATE** Host header validation on every route, Origin / Sec-Fetch-Site check beyond POST, bind explicitly to 127.0.0.1, derive `REDIRECT_URI` from `PORT` (verify: `server.py` checks Origin only in `do_POST`) | OPS | 10 | 3 | 0.8 | 0.5 | 48.0 | BE (Sec accountable) | S | MS1 | Protects owner viewing history from DNS rebinding. Single writer of `server.py` and `trakt.py` |
| 2 | R-02 | **GATE** Runtime `leak_check` in `recommend()` with fail-safe drop and a red Insights banner (METRICS M4) | MET, PRD | 10 | 3 | 0.9 | 0.75 | 36.0 | BE | M | MS1 | Proves decision D5 on real data, not only fixtures. Works before the event writer exists; emits an event once R-16 lands |
| 3 | R-03 | **GATE** Safe token persistence: lock around read, refresh and write; create temp file with `os.open(...,0o600)`, fsync, `os.replace`; keep old tokens on transient refresh failure and surface the reason (verify) | OPS | 10 | 2 | 0.8 | 0.75 | 21.3 | BE | M | MS1 | Same file as R-15: do first. Add token tests (R-13) |
| 4 | R-04 | Toast accessibility: always-rendered live region, pause timer on hover and focus, 10 s or more when Undo is present, themed toast accent contrast (W1-AR-4, UX) | W1, UX | 5 | 2 | 0.9 | 0.5 | 18.0 | FEL (SD for tokens, A11y accountable) | S | MS1 | SHARED across `index.html`, `app.js`, `style.css`: split by file owner |
| 5 | R-05 | Contrast tokens: `--red-fill` for white text (4.38:1 now), themed `--warn-text`, light-theme button and chip audit (W1-AR-2, W1-AR-3, UX) | W1, UX | 10 | 1 | 0.9 | 0.5 | 18.0 | SD (A11y accountable) | S | MS1 | Blocks R-09 re-audit; do before new components |
| 6 | R-06 | **PdM decision plus copy:** label the hero button honestly ("Details on Trakt"); state that availability is out of scope; show runtime and one-line plot up front (already in the hero) | CASUAL, EXEC | 8 | 0.5 | 0.8 | 0.25 | 12.8 | PdM (FEL implements, TW doc) | S | MS0 and MS2 | Resolves the "where do I watch" question by stance, not feature |
| 7 | R-07 | **GATE** Fix docs drift: test count (28 vs 20), add `GET /api/search` to the API contract, register S19 to S22, README gets supported browsers and `feedback.json` backup (PRD section 8, R7) | PRD, EXEC | 10 | 1 | 0.9 | 0.75 | 12.0 | TW | M | MS1 | Release gate 5. Re-verify counts from the test files, do not copy numbers |
| 8 | R-08 | Explain and align the match percent: legend/tooltip, label "crowd + taste", short "How scoring works", reconcile `match` (rows) and `fit` (search) naming and, if decided, the formula and the fixed 365 day memory (UX high, PRD Q1, Q4, Q5) | UX, PRD, CASUAL, CINE, EXEC | 10 | 2 | 0.8 | 1.5 | 10.7 | FEL with BE (PdM accountable) | M | MS2 | Needs MS0 direction. Core trust issue because community rating alone reaches AUC 0.96 to 0.99. Formula change touches `engine.py` and needs QA scoring tests |
| 9 | R-09 | **GATE** Release audit: keyboard-only pass, contrast in both themes, Safari and Firefox smoke, console and layout shift run, all stories on Shows and Movies, light and dark, both densities (PRD 6.3, 6.4, section 8) | PRD, EXEC | 10 | 2 | 0.8 | 1.5 | 10.7 | QA (A11y, Perf accountable for their parts) | M | MS4 | Runs after R-04, R-05, R-10 |
| 10 | R-10 | Self-host Figtree and vendor Alpine.js so the page makes no third-party request; state the contacted hosts (`api.trakt.tv`, Trakt image CDN) (PRD Q3, R9) | OPS, PRD, EXEC, UX | 10 | 1 | 0.9 | 1.0 | 9.0 | FE (Sec accountable) | M | MS1 | Needs MS0 decision. Fixes offline rendering and the privacy claim. Check licences for bundled font |
| 11 | R-11 | Real logging and `/api/health`: sync start, duration, outcome, Trakt status codes, refresh events; last success per kind and tier, last error with time, 429 count, schema versions; "last error" in the freshness card (verify: `log_message` silenced, poller swallows exceptions) | OPS, PRD | 8 | 2 | 0.8 | 1.5 | 8.5 | BE (DV for the card) | M | MS3 | Serves the principle "degrade gracefully, never silently". Currently a known accepted gap |
| 12 | R-12 | Bound the OAuth state store (TTL and size cap in `_pending`), cap `POST /api/feedback` body size, guard concurrent `/login` flows (verify) | OPS | 10 | 0.5 | 0.8 | 0.5 | 8.0 | BE (Sec accountable) | S | MS1 | Cheap hygiene on a single-writer file |
| 13 | R-13 | Test expansion: token module (refresh, mode bits, corrupt file), `trakt.call` poison test during `/api/recs`, `feedback.json` corruption, search endpoint, pinned Python version; keep tests offline | OPS, PRD | 10 | 2 | 0.7 | 2.0 | 7.0 | QA | L | MS1 to MS4 | Confirm which of these already exist before writing (the guardrail table implies some do) |
| 14 | R-14 | Feedback semantics: say what Like, Not for me and Already seen teach, show a brief "rescored" cue, add a "Your feedback" dialog that lists likes as well as hides, with restore (UX high) | UX | 7 | 2 | 0.7 | 1.5 | 6.5 | FEL (UXR consulted) | M | MS2 | Reads versioned `feedback.json` after R-18. Reorders the same rows that currently reshuffle about 700 ms later |
| 15 | R-15 | Handle HTTP 429 and 5xx in `trakt.call`: Retry-After, capped exponential backoff with jitter, a shared concurrency cap across Shows and Movies (about 12 parallel today), circuit breaker for the poller (PRD R1) | OPS, PRD | 6 | 2 | 0.8 | 1.5 | 6.4 | BE | M | MS3 | After R-03 (same file). Most likely real-world failure on a cold sync |
| 16 | R-16 | Opt-in local event writer: `events.py` with allowlist schema, monthly rotation, retention sweep, size cap, kill switch (`RECOM_EVENTS` default off), `POST /api/event`, server timing events; owner decision first (METRICS M0 to M3) | MET, EXEC, OPS | 10 | 2 | 0.8 | 2.5 | 6.4 | APM (BE builds) | L | MS0 decision, MS3 build | Starts the 30 to 60 day data window, the longest lead time in the program. Overhead target under 1 ms added to `/api/recs` p95 (assumption) |
| 17 | R-17 | Move the tuning toolbar (vibe, taste memory, density, collapse all, chips) behind one collapsed "Tune" disclosure; keep a short mood chip row | CASUAL, UX | 9 | 1 | 0.7 | 1.0 | 6.3 | FEL | M | MS2 | UX adds: differentiate vibe box from header search. Prerequisite for R-26 |
| 18 | R-18 | `feedback.json` durability: schema version, rolling backup, clear corrupt-file message and startup check, export and import, README backup step (PRD R5) | OPS, CINE, EXEC, PRD | 3 | 3 | 0.7 | 1.0 | 6.3 | BE | M | MS3 | Only irreplaceable file. Low reach, catastrophic loss: kept high. Must be forward compatible for rollback |
| 19 | R-19 | Browser events: exposure, hero, open on Trakt, feedback set and undone, hidden restored, search viewed, opened, abandoned (METRICS M6, M7); supplies the north-star numerator | MET, EXEC | 10 | 2 | 0.6 | 2.0 | 6.0 | APM (FE implements) | L | MS3 | Needs R-16. Each card carries `strategy`, `row_id`, `position` |
| 20 | R-20 | First-screen speed: target for time from launch to a visible hero (cold and warm), single skeleton then hero before rows, accurate loading copy ("12 to 15 s" cold, not "a few seconds") | CASUAL, UX | 10 | 1 | 0.6 | 1.0 | 6.0 | FEL (Perf accountable) | M | MS2 | Warm target to be set from measured values; none exists today |
| 21 | R-21 | Tile actions with persistent or labelled affordances (not hover only), and larger tap targets for Like, Not for me, Already seen (UX med, CASUAL) | UX, CASUAL | 8 | 1 | 0.7 | 1.0 | 5.6 | FE | M | MS2 | Touch use stays unsupported unless R-27 reverses |
| 22 | R-22 | Tuning clarity: Reset button, selected count and clear-all for chips, announce resets, warn when the Shows/Movies switch clears the vibe, show what changed after a vibe or memory edit | UX | 4 | 1 | 0.7 | 0.5 | 5.6 | FE | S | MS2 | |
| 23 | R-23 | Hero quick "Already seen" that advances to the next candidate, a persistent "not something you have watched" cue, and plain wording of sync timing (60 s poll, immediate on tab focus) | CASUAL | 8 | 1 | 0.7 | 0.75 | 5.6 | FE | M | MS2 | Pairs with R-26 |
| 24 | R-24 | Insights plain language: replace AUC, Blend AUC and "Beats the crowd?" with short labels plus one example line; numbers stay in the details disclosure | UX | 3 | 1 | 0.8 | 0.5 | 4.8 | DV | S | MS2 | Keep the Small sample badge and the "no clear winner" rule (D8) |
| 25 | R-25 | Fewer default rows: 4 to 5 (top picks, because you rated, watchlist, trending, hidden gems), others under "More ways to browse"; keep the 4-title minimum | CASUAL | 8 | 1 | 0.6 | 1.0 | 4.8 | FEL | M | MS2 | Changes PRD US-2; needs a PRD edit and owner sign-off |
| 26 | R-26 | "Tonight" mode: one pick plus 2 to 3 alternates, "Show me another" cycles the next unseen candidate, shown above rows as the landing state | CASUAL | 8 | 3 | 0.5 | 3.0 | 4.0 | FEL (SD design) | L | MS2 to MS3 | **Override:** ranked below its CASUAL "must" label because confidence rests on one simulated persona; scheduled in MS2 anyway as the main answer to job J1. Depends on R-17, R-23, R-25, R-14. Needs a UX test task before release |
| 27 | R-27 | **Decision:** mobile, tablet or couch device access (Q8); server binds to localhost, so not reachable. Default recommendation: stay out of scope for v1 and record why | CASUAL, PRD | 2 | 1 | 0.5 | 0.25 | 4.0 | PdM | S | MS0 | If reversed, adds a binding and security design (affects R-01) |
| 28 | R-28 | First-run quality: styled OAuth error page with cause and retry (replace bare text, `server.py:68`), connect-screen note on read-only access and local data, message for a missing client id | UX | 2 | 2 | 0.9 | 0.5 | 3.6 | FE (BE for route) | S | MS2 | |
| 29 | R-29 | Score breakdown on hero and cards: consensus, tag affinity, feedback, source and vibe parts with real weights; state "mostly crowd rating" when consensus dominates | CINE | 6 | 2 | 0.6 | 2.0 | 3.6 | FEL with BE | L | MS6 (start in MS2 if R-08 shows demand) | R-08 first. Needs a stable score API contract; update LLD |
| 30 | R-30 | Search: label scope or honour the Shows/Movies toggle, do not pre-select the first result so Enter does not open Trakt immediately, add inline Like and hide, align fit with row match (Q4, Q5) | UX, CINE | 5 | 1 | 0.7 | 1.0 | 3.5 | FE | M | MS2 | Fit consistency is part of R-08 |
| 31 | R-31 | Server timing: `Server-Timing` header and `recs_served` timing, consistent static caching (METRICS M3) to evidence p95 under 100 ms | OPS, MET | 5 | 0.5 | 0.6 | 0.5 | 3.0 | BE (Perf accountable) | S | MS3 | Feeds gate 6 |
| 32 | R-32 | First-audit hero and performance high findings: collapsed hero toggle overlapping the toolbar (W1-FL-2), W1-PR-1 and the remaining first-audit items after triage | W1 | 8 | 1 | 0.7 | 2.0 | 2.8 | FE (Perf accountable) | L | MS1 to MS4 | Verify each finding in code first (work-order rule). Frontend performance is first-class (D11) |
| 33 | R-33 | Narrow-window header: collapse controls, no placeholder clipping, no "For you" wrapping | UX | 3 | 0.5 | 0.8 | 0.5 | 2.4 | SD with FE | S | MS2 | |
| 34 | R-34 | Operations docs: start and stop, launchd or systemd user service example, where state lives, how to wipe the cache, how to revoke the Trakt app token, a logout route (verify none exists), `.env` kept out of any packaging | OPS | 3 | 1 | 0.7 | 1.0 | 2.1 | TW (BE for logout) | M | MS4 | |
| 35 | R-35 | Discovery control: popularity or vote-count ceiling, "penalise consensus" slider, mainstream to niche toggle on top picks | CINE | 5 | 2 | 0.5 | 3.0 | 1.7 | BE with FEL | L | MS6 | Tests PRD R2. Candidate; needs a freeze entry |
| 36 | R-36 | Metrics reader (`metrics.py`, `GET /api/metrics`) and north-star job over a 30 day window (METRICS M9, M10) | MET | 6 | 1 | 0.5 | 2.5 | 1.2 | APM (BE builds) | L | MS6 | Needs R-16 and R-19 and real data |
| 37 | R-37 | One-page proof of value and competitive position (why not Trakt's own recommendations; why streaming availability is out of scope by choice) | EXEC | 1 | 1 | 0.6 | 0.5 | 1.2 | PdM | S | MS5 to MS6 | Uses only measured facts; says what is unmeasured |
| 38 | R-38 | Insights Product health card and ship bar for lift (METRICS M11) | MET, CINE | 3 | 1 | 0.5 | 1.5 | 1.0 | DV | M | MS6 | Needs R-36 |
| 39 | R-39 | Quality snapshots and NDCG@10 with rolling-origin holdout and bootstrap error (METRICS M8, M12) | MET, CINE | 3 | 1 | 0.7 | 2.25 | 0.9 | BE with APM | L | MS6 | Low confidence on shows (10 low ratings, R3) |
| 40 | R-40 | Optional events: taste controls, widget toggles, theme and density, shortcut use, `client_error` (METRICS M14) | MET | 3 | 0.5 | 0.6 | 1.0 | 0.9 | FE | M | MS6 | |
| 41 | R-41 | Direct taste editing: pin, boost, mute or lock a genre, actor or subgenre; "more or less like this" per row | CINE | 4 | 2 | 0.4 | 4.0 | 0.8 | FEL with BE | L | MS6 | Candidate; needs a freeze entry and design |
| 42 | R-42 | Growth ADR: record the seams a second user needs (per-profile state for tokens, feedback, cache; auth; hosting), keep Trakt writes off, name a household co-viewer epic with entry criteria | EXEC, PRD Q6, R8 | 1 | 1 | 0.4 | 0.5 | 0.8 | CTO with PdM | S | MS6 | Decision document only; no code. A real multi-user path is a separate product decision (D10) |
| 43 | R-43 | Filters and sort on rows and search: genre include/exclude, decade, runtime, language, rating, sort by match, rating, year, votes; persisted | CINE | 5 | 1 | 0.5 | 4.0 | 0.6 | FEL | L | MS6 | Candidate; needs a freeze entry |
| 44 | R-44 | Demo mode and 3 minute walkthrough (seeded or screenshot-ready) with simpler first-run setup | EXEC | 2 | 1 | 0.6 | 2.0 | 0.6 | PdM with FE | L | MS6 | Seeded data must never be presented as real viewing history |
| 45 | R-45 | Interleaving harness for within-person ranker comparison (METRICS M13) | MET | 2 | 1 | 0.3 | 2.0 | 0.3 | APM with BE | L | MS6 | Wait for enough opt-in data |
| 46 | R-46 | Cinephile discovery extras: director, writer, composer rows, "filmography I have not seen", rewatch row, seed picker for "because you rated", per-row load more and full grid | CINE | 3 | 1 | 0.4 | 4.0 | 0.3 | FEL with BE | L | MS6 | Candidate bundle; PRD puts cast and crew in v2 |
| 47 | R-47 | Shareable output: "what to watch tonight" shortlist or read-only Insights card | EXEC | 1 | 0.5 | 0.4 | 1.0 | 0.2 | FE | M | MS6 | Must stay local and read-only |

RICE arithmetic check: for each row, R x I x C / E rounded to one decimal (for example R-01: 10 x 3 x 0.8 / 0.5 = 48.0).

## 3. How the merge was done

- **PRD gaps** (known gaps accepted for v1 in PRD section 8, open questions Q1 to Q8, risks R1 to R11): R-07, R-08, R-10,
  R-11, R-15, R-18, R-27, R-39, R-42.
- **UX researcher's issues:** high issues map to R-08 (match percent), R-14 (feedback semantics), R-28 (first run);
  medium to R-24, R-22, R-21, R-30 and R-04; low to R-33, R-05 and R-10.
- **Stakeholder asks (simulated):** casual viewer to R-17, R-20, R-21, R-23, R-25, R-26, R-06, R-27; cinephile to R-08,
  R-29, R-30, R-35, R-41, R-43, R-46, R-18; privacy and ops to R-01, R-03, R-11, R-12, R-13, R-15, R-18, R-34; sponsor to
  R-06, R-08, R-16, R-37, R-42, R-44, R-47.
- **Analytics events (the proposed 39 events):** grouped into delivery items R-16 (writer, server timing, sync,
  health), R-02 (`leak_check`), R-19 (exposure, open, feedback, search), R-31, R-36, R-38, R-39 (snapshots) and R-40
  (optional UI events). Not every proposed event is committed: `card_exposed` and related events are scheduled only
  with R-19, and any event that would carry free text is rejected (never query text, never title strings).

Items deliberately not in this backlog: write-back to Trakt (non-goal), streaming availability data (out of scope, see R-06), accounts and hosting (D10).

## 4. Engineering review findings (to be merged)

<!-- BEGIN ENGINEERING REVIEW FINDINGS: CTO MERGE ZONE. Do not edit above this marker; do not delete. -->

**Status: PENDING. Five specialist engineering reviewers are in flight. The CTO merges their findings here.**

Merge protocol for the CTO:
1. Add each finding as a row using the same columns as section 2 and the next free ID (start at R-48), keeping the
   reviewer name in the Source column (for example `REV-SEC`).
2. De-duplicate against existing items before adding. Existing candidates that reviewers may confirm or refine: R-01
   to R-05, R-10 to R-13, R-15, R-18, R-32. Link rather than duplicate.
3. Re-score with the same RICE assumptions in section 1; any finding that breaks the never-watched promise, privacy or
   data durability is flagged GATE.
4. Then re-sort the whole table by RICE (GATE items first) and update the milestone column; the PgM updates the
   dependency map and risk register in `PROGRAM.md`.
5. Treat reviewer output as unverified until the code is read: first-audit work orders already require "verify before
   changing".

| ID | Finding | Reviewer | R | I | C | E | RICE | Owner | Size | Milestone | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| (pending) | | | | | | | | | | | |

<!-- END ENGINEERING REVIEW FINDINGS -->

## 5. Capacity check (assumption)

Sum of effort for ranks 1 to 34 (everything planned before MS5) is about 37 engineer-days. Across the roles above, with
parallel workstreams and the single-writer file rule, the D+0 to D+18 window is feasible only if the work is spread
over at least 4 to 5 people-lanes (BE, FEL plus FE, SD, QA, TW). If the team is smaller, cut in this order: R-26 (move
to MS6), R-19, R-29, R-30, R-33, R-34 keeping all GATE items and R-04, R-05, R-08, R-10. The PgM re-checks this at
each Monday planning review.
