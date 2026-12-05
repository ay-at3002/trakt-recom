# Recom: Program Plan (v1 release, v1.1 and the growth decision)

Owner of this document: Program Manager. Status: draft for CTO sign-off.

**Honesty note.** Personas, stakeholder views and the reviews summarised here are SIMULATED proto-personas grounded in the
code, `docs/ARCHITECTURE.md`, `docs/product/PRD.md`, `UX_RESEARCH.md`, `METRICS.md` and the owner's own requests. They are
not user research. No usage data exists for this product (one user, localhost, no telemetry), and none is invented
here. Timeboxes are relative (D+n = n working days after kickoff) and are estimates, not commitments. Effort figures
are engineer-days for one engineer who knows the codebase and are assumptions. Test counts and file claims below are
quoted from the PRD and review inputs and must be re-verified at the release gate.

Companion documents: `PRD.md`, `UX_RESEARCH.md`, `METRICS.md`, `DECISIONS.md` (decision log D1 to D11), `BACKLOG.md`
(prioritised work, RICE), `work-orders/first-audit/*.md` (the first round of reviewer work orders).

---

## 1. Program goal and scope

**Goal.** Take Recom from a working owner tool to a trustworthy, measurable, polished v1 that the owner would
confidently show to others, and decide with evidence whether it should ever grow beyond one user.

**In scope.** Release blockers and hardening, UX clarity fixes, accessibility and performance gates, opt-in local
instrumentation, documentation, a staged roadmap with a growth decision point.

**Out of scope (unchanged from the frozen scope table).** Writing back to Trakt, accounts, hosting, streaming
availability, mobile or TV as a v1 target (Q8 stays an open decision), third-party analytics. A scope change needs a
freeze-table entry first (PRD R8, decision D10).

**Success definition for this program** (see PRD section 7 and METRICS for metric definitions):
1. Release gates in section 8 below all green, signed by the CTO.
2. Zero seen-title leaks, proven at runtime and not only on fixtures (decision D5).
3. Time from launch to a visible hero is measured, cold and warm (target cold under 20 s from PRD 6.1; warm target to
   be set at M2, assumption).
4. The owner can read, from local data, whether picks are being accepted (north-star numerator needs M6 events).

## 2. Workstreams and owning roles

Org chart in use: CTO/Foundry Head; Product Manager; Program Manager; UX Researcher; Staff Designer; Frontend Lead
with two senior frontend engineers; Dataviz engineer; Backend engineer; QA engineer; Accessibility reviewer;
Performance reviewer; Security reviewer; Tech writer; Analytics PM.

| WS | Workstream | Lead role | Contributors | Key backlog items | Files touched (strict single-writer rule, D4) |
|---|---|---|---|---|---|
| WS1 | Trust and security hardening | Backend engineer | Security reviewer, QA | R-01, R-02, R-03, R-12, R-15, R-18 | `server.py`, `trakt.py`, `feedback.py`, `engine.py` |
| WS2 | Reliability and observability | Backend engineer | Performance reviewer, QA | R-11, R-15, R-31 | `server.py`, `trakt.py`, `engine.py` |
| WS3 | Home experience and clarity | Frontend Lead | FE1, FE2, Staff Designer, UX Researcher | R-08, R-14, R-17, R-20 to R-23, R-25, R-26, R-30, R-33 | `static/index.html`, `static/app.js` |
| WS4 | Visual system and accessibility | Staff Designer | Accessibility reviewer, FE2 | R-04, R-05, R-09, R-32 | `static/style.css`, `static/tokens.css` |
| WS5 | Insights and dataviz | Dataviz engineer | Analytics PM, UX Researcher | R-24, R-36, R-38, R-39 | `static/charts.js`, Insights part of `static/index.html` |
| WS6 | Measurement and instrumentation | Analytics PM | Backend engineer, FE1, QA | R-16, R-19, R-36, R-40, R-45 | new `events.py`, `metrics.py` (event allowlist owned by Analytics PM) |
| WS7 | Quality and release | QA engineer | all engineers | R-09, R-13, release gates | `tests/` |
| WS8 | Documentation and ops | Tech writer | Backend engineer, Product Manager | R-06, R-07, R-34 | `README.md`, `docs/**` |
| WS9 | Product strategy and growth | Product Manager | CTO, UX Researcher | R-27, R-37, R-42, R-44, R-47 | `docs/product/**` |
| WS0 | Program management | Program Manager | all | cadence, risks, dependencies, release | `docs/product/PROGRAM.md`, `BACKLOG.md` |

Note on shared files: `static/index.html` and `static/app.js` are the contention points (WS3, WS5, WS6 all edit them).
The Frontend Lead is the single merge owner for both; FE1 owns `app.js`, FE2 owns `index.html` and `style.css`
coordination, and the Dataviz engineer is limited to the Insights markup region and `charts.js`. Any item listed as
SHARED in a work order is split by file, as done in the first audit.

## 3. Milestones (relative timeboxes)

Gating principle: no milestone starts building a feature whose decision is still open; each milestone ends with a
CTO review and a stakeholder demo (section 9).

| Milestone | Window | Theme | Exit criteria | Backlog items |
|---|---|---|---|---|
| MS0 Kickoff and decisions | D+0 to D+1 | Decide before building | Owner decisions recorded in `DECISIONS.md`: opt-in local event log (METRICS M0, PRD Q2), self-host font and Alpine (Q3), mobile/TV stance (Q8), match-percent relabel direction (Q1/Q4/Q5), button wording. First audit work orders triaged. Backlog baselined | R-27, decisions behind R-08, R-10, R-16 |
| MS1 Foundation hardening | D+1 to D+5 | Close blockers and cheap high-value fixes | Host/Origin checks, atomic token write and refresh lock, runtime leak guard, toast accessibility, contrast tokens, OAuth state and body caps, self-hosted font and Alpine, docs drift fixed. All offline tests green | R-01 to R-07, R-10, R-12, R-13 (part) |
| MS2 Clarity and first-screen experience | D+5 to D+10 | Make the home page answer "what tonight" | Match percent explained and consistent across rows and search, feedback semantics explained with a feedback list, Tune disclosure, hero quick actions, reduced default rows, time-to-hero target measured, Insights wording plain | R-08, R-14, R-17, R-20 to R-25, R-28, R-30, R-33 |
| MS3 Measure | D+8 to D+14 (overlaps MS2) | Instrument opt-in, locally | Event writer behind `RECOM_EVENTS` default off, server timing, sync events, `/api/health`, durable `feedback.json`, 429 backoff, browser events M6 and M7 | R-11, R-15, R-16, R-18, R-19, R-31 |
| MS4 Release candidate | D+14 to D+17 | Prove it | Keyboard-only, contrast, Safari and Firefox pass done, full manual story run on Shows and Movies in both themes and densities, perf targets measured, docs match code, rollback rehearsed | R-09, R-13, R-32, R-34 |
| MS5 v1 release | D+18 | Tag and hand over | CTO sign-off on all gates, local git tag, backup of `feedback.json` taken before upgrade, release notes | all gates |
| MS6 v1.1 and growth decision | D+19 to D+30 | Evidence and a decision | 30 to 60 days of opt-in event data needed for the north star (calendar time, not effort: the decision review is dated D+60, assumption). Interim: metrics reader and Insights product health card, NDCG@10, proof-of-value one-pager, growth ADR | R-35 to R-47 |

Critical path: MS0 decisions -> R-02 (leak guard needs the event writer's `leak_check` event only optionally, so it can
ship first on its own) -> R-16 event writer -> R-19 browser events -> R-36 metrics reader -> north star after the
data window. The data window (30 to 60 days of use) is the longest lead time in the whole program and starts only
when R-16 and R-19 ship, so they are pulled forward within MS3.

## 4. Dependency map

```
MS0 decisions (opt-in log, self-host, mobile, relabel, wording)
  |
  +--> R-10 self-host font/Alpine ----------------------------+
  +--> R-08 match percent relabel -- needs --> R-29 breakdown (optional, later)
  |        \--> R-04/R-05 tokens (Staff Designer) must land before any new component styling
  +--> R-16 event writer (M1..M3) --> R-19 browser events (M6, M7) --> R-36 metrics reader (M9, M10) --> R-38 health card (M11)
  |                \--> R-11 health endpoint reuses the writer's sync events (M5)
  |                \--> R-02 leak guard emits leak_check when writer exists (works without it)
  +--> R-26 Tonight mode --> needs R-25 (fewer rows), R-17 (Tune disclosure), R-23 (hero actions), R-14 (feedback semantics)
  +--> R-03 token lock --> blocks R-15 429 backoff (both touch trakt.py; single writer: Backend engineer)
R-18 feedback schema/backup --> R-14 feedback list dialog (reads versioned file) --> R-41 taste editing (later)
R-07 docs drift --> R-13 tests count --> R-09 audit --> release gate 5
R-05/R-04 tokens --> R-09 contrast audit (audit runs after fixes, or it just re-finds them)
R-20 time-to-hero target --> needs R-31 Server-Timing (measure) --> R-09 perf measurement
```

Cross-team contention: `trakt.py` (R-03, R-15, R-12, R-01 redirect derive), `server.py` (R-01, R-11, R-12, R-16, R-31),
`static/app.js` (R-14, R-17 to R-26, R-19). Sequencing rule: one writer per file per day; the program board tracks
file locks and the Frontend Lead or Backend engineer merges.

External dependency: the Trakt API (rate limits, terms, image URLs: assumptions A2 and A3 in the PRD). No dependency
on any other third party after R-10.

## 5. RACI

R = does the work, A = single accountable owner, C = consulted, I = informed. One A per row.

| Activity | CTO | PdM | PgM | UXR | Designer | FE Lead | FE1/FE2 | Dataviz | BE | QA | A11y | Perf | Sec | TW | APM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Scope and freeze table changes | A | R | C | C | I | C | I | I | C | I | I | I | C | I | C |
| Backlog and RICE scoring | C | A | R | C | C | C | I | I | C | I | I | I | I | I | C |
| Schedule, risks, cadence | C | C | A/R | I | I | C | I | I | C | I | I | I | I | I | I |
| Simulated research, test plan | I | C | I | A/R | C | I | I | I | I | C | C | I | I | I | I |
| Visual system, tokens, themes | C | C | I | C | A/R | C | R | C | I | C | C | C | I | I | I |
| Home page UI (rows, hero, tune) | C | C | I | C | C | A | R | I | C | C | C | C | I | I | C |
| Insights dashboard | C | C | I | C | C | C | I | A/R | C | C | C | C | I | I | C |
| Backend: sync, scoring, API | C | I | I | I | I | I | I | I | A/R | C | I | C | C | C | C |
| Security hardening | C | I | I | I | I | C | I | I | R | C | I | I | A | I | I |
| Instrumentation and metrics | C | C | I | C | I | C | R | C | R | C | I | C | C | C | A |
| Test suite and regression | C | I | C | I | I | C | C | C | C | A/R | C | C | C | I | I |
| Accessibility audit | C | I | I | C | R | C | R | C | I | C | A | I | I | I | I |
| Performance measurement | C | I | I | I | I | C | R | I | R | C | I | A | I | I | C |
| Documentation | C | C | C | I | I | C | C | C | C | C | I | I | I | A/R | C |
| Release gate sign-off | A | R | R | C | C | R | I | I | R | R | R | R | R | C | C |
| Rollback decision | A | C | R | I | I | C | I | I | R | C | I | I | I | I | I |
| Growth decision (multi-user) | A | R | C | C | C | C | I | I | C | I | I | I | C | I | C |

Above the CTO: the owner (the real user) holds final say on direction. Per the owner's standing rules, any
workflow fan-out of more than 3 subagents, any move to a higher model or effort tier, and any Trakt, Databricks or
workspace write needs the owner's explicit approval in that turn. This program does not assume that approval; each
round requests it (decision D2 and D3 record the earlier delegation and the Sonnet default).

## 6. Risk register (top 10)

Likelihood and impact are assumptions on a Low / Medium / High scale. IDs map to PRD risks where one exists.

| # | Risk | Likelihood | Impact | Mitigation | Owner | Trigger / early signal |
|---|---|---|---|---|---|---|
| PR1 | Value story is weak: community rating alone gives AUC 0.96 to 0.99, personalisation adds ~0 on movies (PRD R2, D6) and the match ring over-promises | High (measured) | High | Relabel and explain the score (R-08); lead with never-watched, feedback, rows, vibe, search; show lift honestly; breakdown later (R-29) | Product Manager | Owner or a sponsor asks "is this just Trakt popular?" |
| PR2 | Seen-title leak reaches the UI, breaking the core promise (D5) | Low | High | Runtime `leak_check` with fail-safe drop (R-02), tests incl. hidden and title-plus-year matching, release blocker | Backend engineer | Any non-zero `leak_check` or a screenshot report |
| PR3 | DNS rebinding or local-page read of owner viewing history through unauthenticated GET routes | Low (localhost) | High (privacy) | Host validation and Origin/Sec-Fetch-Site on all routes, bind to 127.0.0.1 (R-01) | Security reviewer | Security review confirmation; first item shipped |
| PR4 | Token loss or forced re-login from non-atomic write or concurrent single-use refresh race | Medium | Medium | Lock around refresh, `os.open` 0600, fsync plus `os.replace`, keep old tokens on transient failure (R-03) | Backend engineer | Unexpected "Connect Trakt" screen |
| PR5 | Trakt 429 or outage aborts syncs; cold sync runs about 12 parallel calls (PRD R1) | Medium | Medium | Retry-After backoff, shared concurrency cap, circuit breaker, last-good-state serving kept (R-15) | Backend engineer | Empty rows after cold sync |
| PR6 | Silent staleness: poller swallows errors and logs are disabled, data ages while UI looks healthy | Medium | Medium | Logging, `/api/health`, last error in the freshness card (R-11) | Backend engineer | Freshness card shows age over threshold |
| PR7 | `feedback.json` lost or corrupted, the one irreplaceable file (PRD R5) | Low | High | Schema version, rolling backup, clear corrupt-file message, README backup step, export/import (R-18) | Backend engineer | A 500 on `/api/recs` after an edit or crash |
| PR8 | Scope creep into write-back, multi-user or streaming availability, driven by sponsor and persona asks | Medium | Medium | Freeze table entry required (PRD R8); growth ADR and decision date (R-42); "Where can I watch" answered by wording and a stated non-goal (R-06) | Product Manager | Requests without a freeze entry |
| PR9 | Instrumentation conflicts with the "no telemetry" principle and slows `/api/recs`; or the owner never reads it | Medium | Medium | Opt-in, local, allowlisted fields, no free text, default off, overhead target under 1 ms p95 (assumption), 90 day read review, prune if unused | Analytics PM | Event writer overhead above target or no reads at day 90 |
| PR10 | Polish and accessibility gaps surface at demo time: contrast below AA, hover-only actions, Google Fonts and CDN Alpine break offline, only one browser verified (PRD R9, R10) | Medium | Medium | Contrast tokens (R-05), toast live region (R-04), self-host (R-10), keyboard and contrast and cross-browser audit (R-09), frontend perf first-class (D11) | Accessibility reviewer | Audit findings above AA tolerance |

Additional tracked risks (below top 10): docs drift (PRD R7, R-07), single-account evidence (R11, do not claim
generality), small shows holdout (R3, keep the Small sample badge), merge conflicts on `app.js` and `index.html`
(single merge owner), and reviewer findings that turn out to be wrong (work orders say verify before changing).

## 7. Definition of Done

**Per item (all must hold):**
1. Acceptance criteria in the backlog item or PRD story are met and demonstrated.
2. Offline tests added or updated and passing: `python3 -B -m unittest discover -s tests`; no network on the hot path.
3. Never-recommend-watched check is zero across rows and the full pool for any change touching scoring or the pool.
4. Peer review by a different engineer than the author for every changed file (release gate 4).
5. Both themes checked: text and focus indicators meet WCAG AA; compact and comfortable density checked for UI changes.
6. No console errors in a fresh browser session; no layout shift on load.
7. Keyboard path works for any interactive element added or changed.
8. Docs updated in the same change (README, ARCHITECTURE, LLD, PRD or product docs as applicable).
9. If it adds an event, the field is on the allowlist, carries no free text or title strings, and the schema test passes.
10. The item is recorded in `DECISIONS.md` if it changes a decision, and the PM has accepted it.

**Per release:** section 8 gates plus PRD section 8 release criteria.

## 8. Release plan

Distribution is the owner's own machine, tagged in the local git repository. There is no deploy pipeline and no
staging environment, so rehearsal is local.

**Release gates (CPTO sign-off required; from `DECISIONS.md`, extended here):**
1. All offline tests pass; the seen-title leak check is zero across rows and the full pool, both kinds.
2. Both themes pass WCAG AA contrast for text and focus indicators.
3. No console errors in a fresh browser session; no layout shift on load.
4. Peer review by a different engineer than the author for every changed file.
5. Docs match the shipped behaviour (including the test count, `GET /api/search`, S19 to S22, README backup and
   supported browsers, reconciled privacy statement).
6. Added by this program: warm `/api/recs` p95 under 100 ms and cold first sync under 20 s measured and recorded;
   Host/Origin checks verified; token write atomic and mode 0600 verified; `feedback.json` backup and restore
   procedure exercised once.
7. Added by this program: Safari and Firefox smoke pass (only the in-app browser is verified today).

**Sequence:**
1. D+14: code freeze for features. Only blocker fixes after this point.
2. D+15: take a dated copy of `feedback.json` and note the local git commit that is currently running.
3. D+15 to D+17: manual story run (Shows and Movies, light and dark, comfortable and compact), audits, perf run.
4. D+17: CTO review against the gates; owner demo.
5. D+18: tag `v1.0.0` locally; update README and release notes.
6. D+19 onward: v1.1 backlog; growth decision review dated about D+60 after the event data window (assumption).

**Rollback.**
- Code: each release is a git tag; roll back with `git checkout <previous-tag>` and restart `python3 server.py`.
  Every milestone merges as small commits so a single item can be reverted with `git revert`.
- Data: caches are rebuildable (a cold sync takes about 12 to 15 s). `tokens.json` loss means reconnecting once.
  `feedback.json` is restored from the pre-release copy; this is why step 2 is mandatory. Any schema change (R-18)
  must be forward compatible or ship with a one-way migration note, so the previous tag can still read the file;
  if it cannot, that item is held out of v1.0 (decision for the CTO).
- Instrumentation: `RECOM_EVENTS` unset disables the log immediately; the log file can be deleted without
  affecting the app.
- Trigger for rollback: any seen-title leak, console errors on first load, a failed login or refresh path, or
  `/api/recs` p95 above 100 ms that was not present on the previous tag.

## 9. Cadence: reviews and stakeholder demos

All stakeholder views are simulated; real sign-off is the CTO and the owner.

| When | Meeting | Attendees | Output |
|---|---|---|---|
| Daily, 15 min | Stand-up (async note allowed) | Workstream leads, PgM | Blockers, file-lock conflicts, status per item |
| Twice weekly | Triage | PgM, PdM, CTO, QA | New findings ranked into the backlog (RICE), round scope |
| Weekly, Monday | Planning and risk review | CTO, PdM, PgM, leads | Week plan, top 10 risks re-scored, scope changes via freeze table |
| Weekly, mid-week | Design and accessibility review | Staff Designer, A11y, UXR, FE Lead | Visual and a11y decisions, heuristic findings closed |
| Weekly, mid-week | Engineering and security review | BE, Sec, Perf, QA, FE Lead | Review findings merged into backlog section; peer review assignments |
| Weekly, Friday | Stakeholder demo (30 min) | Owner, CTO, PdM, and the simulated stakeholder lenses (casual viewer, cinephile, privacy-ops, sponsor) | Demo of completed items against the four lenses; asks recorded in the backlog |
| Per milestone | Gate review | CTO, owner | Go or no-go to the next milestone |
| D+30, D+60 | Measurement and growth checkpoint | Owner, CTO, PdM, APM | Read events (if enabled), review north star and guardrails, growth decision |

Demo scripts (3 minutes each, no real user data shown beyond the owner's own): hero and Tonight path, vibe and feedback
visibly re-ranking, Insights verdict, then search with the Watched badge. Each demo ends with a "what we have not
measured" slide so the honesty rule holds.

Status reporting: the PgM keeps the plan in the multi-task progress tracker and posts a brief status after each task
(done, remaining) as the owner's rules require; subagent tasks report step progress on their own task.

## 10. Engineering review findings (placeholder)

Five specialist reviewer findings are in flight and the CTO merges them into `BACKLOG.md` section
"Engineering review findings (to be merged)". Until then, the first-audit work orders in `docs/product/work-orders/first-audit/` are the
only reviewed engineering input, and the security and operations items in this plan come from the simulated
stakeholder review of the code, to be verified by reading the code before any change.

## 11. Open decisions needed from the owner (blocking MS0)

1. Opt-in local event log, 180 day retention (METRICS section 3.5, PRD Q2): yes or no.
2. Self-host Figtree and Alpine (PRD Q3): yes or amend the privacy statement.
3. Mobile or tablet access on the home network (Q8): confirm out of scope for v1, or open a freeze entry.
4. Score label direction (Q1, Q4, Q5): relabel to "crowd + taste" or similar, and search fit made consistent with rows.
5. Streaming availability stays out of scope: confirm, with the "Open on Trakt" wording change.
6. Permission for the next round: number of agents, model tier, and whether to proceed.

## 12. Release scoping

Owner: Product team with the CPTO. Purpose: stop releases drifting into open-ended development. Every release is built to a
one-page brief that is signed off before work starts; when its "done" lines are met, the release ships and everything else goes to
the backlog. Briefs live in `docs/product/releases/` (one file per release).

**The brief has five parts.**
1. **Frozen core scope.** What is in, and explicitly what is out. Anything not listed in is out.
2. **Done line.** One acceptance criterion per in-scope item, testable by QA without asking the author.
3. **Gates.** Blocking gates are only: safety, privacy, never-recommend-watched, and regressions against the previous release.
   Everything else (quality targets, tuning, polish, accessibility refinements that are not regressions) is informing: it is
   measured and recorded, and it does not hold the release.
4. **Fix-round cap.** At most one fix round per PR for non-blocking misses. A second miss goes to the backlog.
5. **Known issues and backlog destination.** Where anything below target is recorded: the release's known-issues list (for the
   changelog and release notes) and the backlog rows it becomes.

**Process.**
1. Product drafts the brief from the CEO's choice of scope; the CPTO signs it off before any branch starts.
2. Teams build to the done lines. Product watches for scope creep: a proposal for extra tuning gets "backlog" unless it is blocking.
3. When every done line is met and no blocking gate is red, Product calls "ship". The CPTO merges and tags, Docs writes the
   release notes from the brief, and the "#shipped" message goes out.
4. Candidate scopes for the next release are drafted as small, shippable releases (one to a few days of work each) and the CEO
   picks after testing the current one.

**Rules of thumb.** A release should be explainable in two sentences. A change that needs a schema migration, a new Trakt endpoint
or a model change says so in its brief, and only one open PR may touch `engine.py` at a time (see `CLAUDE.md`). A held-out
evaluation score is measured by QA and is informing unless the release's stated purpose is to move it.
