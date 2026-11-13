# Recom: Product Requirements Document (v1)

Status: draft for owner review. Owner: the single user of the app. Author role: Product Manager.
Sources: `README.md`, `docs/ARCHITECTURE.md` (scope freeze, modeling record, review log), `docs/LLD.md`,
`static/index.html`, `static/app.js`, `engine.py` (search function). Where this PRD says "shipped" it means the
code or docs show it; where it says "assumption" it is not verified.

> **Honesty note.** The personas and stakeholder views in this document are SIMULATED proto-personas, built
> from the product and the owner's own requests. They are not user research. No usage data exists for this
> product, and none is invented here. Every number quoted comes from `docs/ARCHITECTURE.md` or `docs/LLD.md`
> and was measured on the owner's own account (319 shows, 1,332 movies), so it may not generalise.

## 1. Vision and problem statement

**Vision.** Open one local page and see, within seconds, a short list of shows and movies worth watching next,
each with a plain-language reason, and never a title already watched.

**Problem.** A Trakt user with a long history (here, about 290 rated shows and 1,320 rated movies) has already
done the hard work of recording taste. Trakt's own lists are global (trending, popular) or generic
(`/recommendations`), they do not combine the user's ratings, a mood of the moment, and explicit "not for me"
feedback in one view, and they do not explain themselves. Picking something to watch still costs time and
repeated checks of "have I seen this?".

**Product.** Recom is a local-first web app on top of the owner's Trakt account. It reads ratings and watch
history, builds a time-decayed taste profile, and presents many recommendation strategies as rows, like a
streaming home page. It reads Trakt only; it never writes to it.

**Evidence the product is honest about.** Community rating alone reaches holdout AUC 0.96 (movies) to 0.99
(shows) for this user, so tag-level personalisation adds little on movies. The value of Recom is therefore
less "a clever model" and more: strong consensus ranking, a hard never-watched filter, many ways in
(strategy rows, vibe, search), fast feedback that visibly changes results, and transparency about how well
the model knows the user (Insights).

## 2. Users and jobs-to-be-done

### 2.1 Primary user: the owner (real)

One person, on one machine, with an existing Trakt account, ratings and watch history, who is comfortable
running `python3 server.py` and creating a Trakt API app. Not simulated: this is the person who asked for the
product. Their needs below are taken from the scope freeze and the features requested so far.

| # | Job to be done | Product answer |
|---|---|---|
| J1 | "When I sit down to watch, show me a few good candidates I have not seen, so I can decide quickly." | Hero top pick plus rows, never-watched invariant |
| J2 | "When I am in a specific mood, let me steer without starting a search." | Vibe text and chips |
| J3 | "When a suggestion misses, let me say so once and not see it or its neighbours again." | Not for me, already seen, like, undo, hidden list |
| J4 | "When I hear about a title, tell me whether I have seen it and whether it suits me." | Title search with Watched badge and fit percent |
| J5 | "Tell me why this is shown, so I can trust or reject it." | Reason line on every card, hero reasons |
| J6 | "Tell me whether the engine actually understands me, and whether its data is current." | Insights: profile, health, offline quality, freshness |
| J7 | "Let me tune how much my old taste counts." | Taste memory slider (1 month to lifetime) |
| J8 | "Let me read it comfortably, at night or at a glance." | Light and dark themes, compact density, collapsible widgets |

### 2.2 Secondary users (HYPOTHESES, simulated, not researched)

These are proto-personas used to pressure-test v1 scope. None is a v1 target; v1 is one user on localhost.

| Persona (hypothesis) | Hypothesised need | What it would imply | Evidence status |
|---|---|---|---|
| H1 "Fellow Trakt power user" with a large rated history who can run a Python script | Same jobs as the owner | Needs a setup guide, a stable cache format, and cross-platform checks | None; assumption |
| H2 "Light Trakt user" with under 100 ratings | Cold-start quality, fewer empty rows | Evaluation already says "rate at least 100 titles"; rows need fallbacks | None; assumption. Code shows rows need at least 4 titles |
| H3 "Household co-viewer" (partner or family) | One profile per person, or a blended profile | Violates the one-user non-goal; needs multi-profile (out of scope) | None; assumption |
| H4 "Non-technical Trakt user" | Install-free access | Needs hosting or packaging; conflicts with local-first | None; assumption |

### 2.3 Internal stakeholder views (SIMULATED)

For program management and review only; these are roles a full product would have, voiced from the documents.

| Role (simulated) | Cares about | Where it shows up in this PRD |
|---|---|---|
| Product owner / user | Fewer minutes to pick something; trust in the list | Sections 3, 7 |
| Engineering | Frozen scope, testability, no network on the hot path | Sections 4, 6, 8 |
| Design | Consistent themes, accessibility, density options | Sections 5.9 to 5.11, 6 |
| Data science | Lift over the community baseline is the only honest quality claim | Sections 6, 7 |
| Security / privacy | Localhost only, tokens kept private, no Trakt writes | Section 6.2 |
| Program management | Release gate, open items, risks with owners | Sections 8, 9 |

## 3. Product principles

1. **Never show a title already watched or rated.** Hard invariant, tested (S8). Matches by Trakt id, IMDb,
   TMDB, TVDB, and normalised title plus year; includes titles hidden on Trakt and titles the user hid here.
2. **Explain every pick.** Each card carries a reason (`why`); the hero shows up to three. A pick with no
   reason is a defect.
3. **Fast on the request path.** Rows are scored from memory, with no network call in `/api/recs`. Network work
   happens in the background poller or on explicit actions (search, reload).
4. **Local-first and private.** One user, localhost, no accounts, no analytics, no data leaves the machine
   except calls to `api.trakt.tv` and Trakt's poster CDN.
5. **Read-only toward Trakt.** No watchlist, rating or history writes. Feedback lives in `feedback.json`.
6. **Consensus is the prior, personalisation must earn its place.** Judge personalisation by lift over the
   community-rating baseline, and say so in the UI when it adds little.
7. **The user is in control.** Taste memory, vibe, hide and restore, undo, and the ability to reload at any
   time. Feedback changes scoring, not only the display.
8. **Degrade gracefully, never silently.** On Trakt failure keep serving the last good state and show its age.
   Corrupt feedback fails loudly rather than being overwritten.
9. **Calm, legible interface.** Both themes, keyboard operable, reduced clutter through collapse and density.

## 4. Scope

### 4.1 v1 contents (aligned to the frozen table in `docs/ARCHITECTURE.md` section 2)

| Scope ID | Capability | Status per docs |
|---|---|---|
| S1 | Trakt OAuth PKCE login, token refresh, tokens in `tokens.json` (0600) | built |
| S2 | Shows / movies toggle | built |
| S3 | Time-decayed taste profile over genres and subgenres | built |
| S4 | Vibe: free text plus tag chips | built |
| S5 | Taste memory (1 month to lifetime) | built |
| S6, S7 | Feedback (like / not for me / already seen), undo, hidden list with restore; feedback enters scoring | built |
| S8 | Never recommend watched | built, tested |
| S9, S18 | Strategy rows incl. watchlist, anticipated, in theaters (movies), trending, hidden gems | built |
| S10 | Insights dashboard | built |
| S11 | Tiered freshness plus background poller | built |
| S12, S16, S17 | Offline evaluation; residual-trained profile auto-selected by holdout gate | built |
| S13 to S15 | Local git repo, offline tests, HLD and LLD docs | done |
| UI (not in the freeze table) | Title search dropdown; light and dark themes; compact density; collapsible widgets | built in `static/` |

**Scope-register gap (action).** The search dropdown, themes, density and collapse features exist in
`static/index.html`, `static/app.js` and `engine.search`, but have no S-number in the frozen table, and the
route table in `docs/ARCHITECTURE.md` section 6 omits `GET /api/search`. Proposed: register them as S19 to S22
so "frozen" stays true. This is a documentation fix, not new scope.

### 4.2 Explicitly out of scope for v1

- Multi-user accounts, hosting, remote deployment, sharing.
- Any write to Trakt (watchlist add, rating, check-in, history).
- Learned collaborative models (matrix factorisation, two-tower) and cross-user data.
- Streaming-availability data; poster hosting beyond Trakt image URLs.
- Watchlist write-back, email digests, multi-profile (named as out in the freeze).
- "Up next" and "continue watching" (calendar and playback endpoints were verified but are not recommendations).
- Mobile app; browser extension.

### 4.3 Candidates (not committed; each needs a freeze entry first)

| Release | Candidate | Basis in docs | Gate |
|---|---|---|---|
| v1.1 | `Retry-After` backoff on HTTP 429 | listed TODO | None; reliability fix |
| v1.1 | `/api/health`, request timing, Trakt call and 429 counters | listed TODO | None |
| v1.1 | Schema version for `cache/*.json` and `feedback.json` | listed TODO (cache has `version`; feedback does not) | Migration test |
| v1.1 | NDCG@10 in evaluation; automated browser tests | deferred items | Tests run offline |
| v1.1 | Local like and hide log per row strategy (online signal) | "add a click and like-rate log" | Stays local |
| v1.1 | Show search `fit` using the user's selected memory instead of fixed 365 days | `engine.search` hard-codes 365 | Consistency check |
| v2 | Learned blend weights from holdout | roadmap step 2 | at least +0.02 AUC, no coverage drop |
| v2 | More features (cast, network, year, runtime, language) | roadmap step 3 | same gate |
| v2 | Text embeddings for semantic vibe | roadmap step 4 | same gate |
| v2 | Contextual bandit across rows | roadmap step 5 | needs enough feedback volume (assumption) |
| v2 | Additional candidate generators (`/shows/recommended/weekly`, `/lists/trending`) | verified, not built | Measured novelty or coverage gain |
| v2+ | Multi-user | Section 11 path to multi-user | Separate product decision |

## 5. User stories and acceptance criteria

Persona is the owner unless stated. Criteria are Given/When/Then, written from the shipped behaviour in the
code and docs. "Row" means a horizontal carousel with a title and subtitle.

### 5.1 Connect and session

**US-1** As the owner, I connect my Trakt account once so Recom can read my history.
- Given no valid token, when I open `http://localhost:5173`, then I see "Find what to watch next" and a Connect Trakt button and no data.
- Given I click Connect, when Trakt redirects to `/callback` with a valid `state`, then tokens are saved to `tokens.json` and I land on For you.
- Given a callback with an unknown `state` or no `code`, then login fails with an error and no token is stored.
- Given any API call returns 401 during use, then the UI returns to the connect screen.

### 5.2 Recommendation rows

**US-2** As the owner, I see a hero and strategy rows so I can scan many ways into the catalogue.
- Given I am logged in with synced data, when For you loads, then the hero shows the top-ranked title with match percent, year, rating, runtime, up to four tags, up to three reasons, and actions Open on Trakt, Like, Not for me, Already seen.
- Given rows exist, then they appear in this order where data allows: top picks, vibe (only when set), watchlist, because-you-rated (up to 2), genre (up to 3), actor (up to 3), subgenre (up to 2), trending, most anticipated, in theaters (movies only), hidden gems.
- Given a row would have fewer than 4 titles (except top picks), then it is not shown.
- Given a title appears in one row, then it appears in no other row, and the hero title is not repeated in the top-picks carousel.
- Given I toggle Shows and Movies, then the last result for that kind appears immediately and refreshes quietly.
- Given a card, then it shows poster (or a letter placeholder), title, year, rating, match ring, and a reason; hovering or focusing shows Like, Not for me, Already seen.

**US-3** As the owner, I never see something I have already watched.
- Given a title is watched or rated on Trakt (by any id or by title plus year), when rows are built, then it appears in no row and not in the candidate pool.
- Given a title is hidden on Trakt itself, then it is never recommended.
- Given I watched something on Trakt, when I return to the tab after more than 30 s, then the app checks Trakt immediately and the title drops out.
- Given I did not leave the tab, then staleness is at most the poll interval (60 s).

**US-4** As the owner, I understand why a title is shown.
- Given any card, then its reason names one of: top tags matched, closeness to a title I liked, similarity to a seed I rated (with my rating), a Trakt recommendation, or a vibe match percent.

### 5.3 Title search dropdown

**US-5** As the owner, I check any title for "seen?" and "fit".
- Given I type at least 2 characters (debounced 250 ms) in the header search, then a dropdown lists up to 8 shows and movies with poster, title, type badge, year, and community rating.
- Given a result I have watched or rated, then it shows a Watched badge and no fit; otherwise it shows a "N% fit".
- Given results, when I use Down, Up and Enter, then I can move through and open the highlighted title on Trakt in a new tab; Escape closes the list.
- Given I press `/` outside a text field, then the search box gains focus.
- Given no matches, then I see "No titles match ..." with a spelling hint; given Trakt fails, then a toast shows "Search failed".
- Given I have not synced a kind yet, then seen and fit are absent rather than wrong.
- Note: search is an explicit network call to Trakt, an intended exception to principle 3.

### 5.4 Feedback and undo

**US-6** As the owner, I tell the app what I think and it acts at once.
- Given a card, when I choose Not for me or Already seen, then the title disappears from every row immediately and is added to the hidden list.
- Given I choose Like, then the card is marked liked; choosing Like again clears it.
- Given a feedback action succeeds, then a toast shows what happened with an Undo button for 6 seconds, and rows are rescored about 700 ms later.
- Given I press Undo, then the previous state is restored (clear, or the earlier action) and rows reload.
- Given the save fails, then the UI rolls back and a toast says so.
- Given a like or a not-for-me, when rows rescore, then titles with similar tags move up or down (tag affinity and direct title similarity), not only the hidden title.

### 5.5 Hidden list

**US-7** As the owner, I can review and reverse my hides.
- Given at least one hidden title, then the header shows an eye-off button with a count; with none, it is disabled.
- Given I open it, then each title shows its reason ("Already seen" or "Not for me") and a Restore button.
- Given I restore a title, then it is removed from the list, the dialog closes when the list empties, and rows reload so the title can return.

### 5.6 Vibe

**US-8** As the owner, I steer by mood.
- Given I type text in the vibe box (debounced 400 ms, capped at 200 characters) or toggle chips (at most 10), then rows reload with a vibe row and a "Vibe match N%" reason where matched.
- Given the vibe and chips are cleared, then the vibe row disappears.
- Given nothing matches, then an empty state says to clear a tag or shorten the text.
- Given I switch kind or click the Recom logo, then vibe and chips reset.

### 5.7 Taste memory

**US-9** As the owner, I decide how far back my taste counts.
- Given the slider has five stops (1 month, 3 months, 1 year, 3 years, lifetime), when I release it, then rows and Insights recompute with that half-life.
- Given any stop except lifetime, then a hint says a rating from that long ago counts half as much; at lifetime, it says everything counts equally.
- Given I reload the page, then my last stop is remembered locally (default 1 year).

### 5.8 Insights

**US-10** As the owner, I see what the model learned, how it performs, and how fresh it is.
- Given the Insights tab, then it shows: Your taste (radar of genres, niche tags, recurring actors, one-sentence summary), At a glance (watched, rated, average rating, minutes per title, you versus the crowd), How you rate (histogram), Decades, Languages, Activity (last 18 months), Recommendation health (diversity, coverage, novelty, pool size, titles shown, feedback counts), How well the model knows you, and Data freshness.
- Given at least 100 rated titles and a usable holdout, then the model-quality card shows community-rating-alone AUC, taste-profile AUC, and blend AUC, a plain-language verdict, and per-memory detail.
- Given fewer than 30 positives or negatives in the holdout, then a "Small sample" badge shows.
- Given fewer than 100 rated titles, then the card says to rate more titles instead of showing numbers.
- Given the freshness card, then each tier (user, catalog, derived) shows fetch age, safety TTL, driver, and time to next refresh, plus the last activity check.
- Given no actors recur, then the actors list shows guidance instead of being empty.

### 5.9 Themes

**US-11** As the owner, I use light or dark.
- Given first visit with no stored choice, then the theme follows the OS setting; otherwise my last choice applies before first paint (no flash).
- Given I click the sun or moon button, then the whole UI switches and the choice persists in local storage.
- Given local storage is unavailable, then the app still works with defaults.

### 5.10 Density

**US-12** As the owner, I fit more on screen when I want.
- Given the Compact toggle, then card and spacing sizes shrink; the label and icon flip to Comfortable; the choice persists and `aria-pressed` reflects it.

### 5.11 Collapse

**US-13** As the owner, I hide widgets I do not need.
- Given a row title, the hero, or an Insights card, when I activate its chevron, then the content collapses, becomes inert (not focusable), and `aria-expanded` updates.
- Given Collapse all or Expand all on For you or Insights, then every widget in that view follows, and the button label reflects the state.
- Given I reload, then collapsed state persists per widget id (local storage).

### 5.12 Freshness and refresh

**US-14** As the owner, I trust the data is current without managing it.
- Given the app is running, then a background poller checks Trakt's activity marker every 60 s per kind and refetches only stale tiers.
- Given the server restarts, then the disk cache is used and the cost is one watermark call, not a full refetch.
- Given I click Reload, then data is refetched from Trakt and the icon spins until done.
- Given Trakt is unreachable, then the last good state keeps serving; if a request-time sync fails, a banner shows the error with Try again.

## 6. Non-functional requirements

### 6.1 Performance (targets from `docs/ARCHITECTURE.md` section 11; the measured values are the owner's)

| Metric | Target | Measured on owner's account |
|---|---|---|
| Warm `/api/recs` p95 | under 100 ms | scoring 5 to 9 ms; endpoint 1 to 25 ms |
| `/api/recs` payload | small | about 36 KB gzipped |
| Cold first sync | under 20 s | 12 to 15 s (about 70 parallel Trakt calls) |
| Unchanged re-sync | one Trakt call | 0.4 s |
| Evaluation | once per activity change | 0.5 to 0.7 s |
| Search dropdown | not specified | **not measured**; add a target (assumption: under 800 ms median, dominated by Trakt) |
| Interaction feedback | immediate | optimistic update; rescore after 700 ms |

### 6.2 Privacy and security

- Binds to `localhost` only. `tokens.json` is mode 0600; `.env`, `tokens.json`, `feedback.json`, `cache/` are gitignored.
- PKCE with checked `state`; no client secret exists.
- `POST /api/feedback` requires the exact `Origin: http://localhost:5173`; static files served only by validated name; query parameters bounded.
- Alpine.js pinned to an exact version with a Subresource Integrity hash.
- No analytics, no telemetry. Outbound traffic: `api.trakt.tv`, Trakt poster CDN, and Google Fonts (Figtree) loaded from `fonts.googleapis.com`.
- **Gap to decide:** the Google Fonts request means the page contacts a third party, which sits uneasily with "no data leaves the machine except Trakt." Either self-host the font or amend the statement (see section 9).
- No Trakt write scope used.

### 6.3 Accessibility (target: WCAG 2.2 AA as a goal, not yet audited)

Present in code: skip link; `role="tablist"` for kind switch; `aria-current` on views; combobox pattern on search with `aria-activedescendant`; `aria-expanded` and `aria-controls` on collapsibles; `inert` on collapsed content; `role="status"` toast; `role="alert"` errors; `aria-label` on icon buttons and the match ring; keyboard `/` shortcut; Escape closes search; native `dialog` for hidden titles.
Required for release: keyboard-only pass of every story; colour contrast check in both themes; reduced-motion behaviour check (assumption: not yet handled); screen-reader pass of the radar and charts (rendered by `charts.js` as inline SVG, textual alternatives unverified).

### 6.4 Browser support

Modern evergreen desktop browsers (current Chrome, Safari, Firefox, Edge) using `dialog`, `inert`, CSS custom properties and `fetch` with `AbortController`. Verified so far in the in-app browser only. Mobile layout has responsive classes (`hide-sm`, `show-sm`) but is not a v1 target. Assumption: no support for browsers older than about 2023.

### 6.5 Reliability

| Failure | Required behaviour |
|---|---|
| Trakt down or 5xx | Serve last good state; show data age |
| 401 or refresh failure | Show connect screen |
| 429 | **Not yet handled**: should honour `Retry-After` (v1.1; known gap) |
| One tier fails | Keep that tier's previous value |
| Corrupt cache | Ignore and rebuild |
| Corrupt feedback file | Fail loudly, never overwrite silently |
| Poster missing | Placeholder letter |
| Concurrency | Per-kind lock, copy-on-write snapshots, atomic file writes |

Data durability: `feedback.json` is the only irreplaceable file (everything else rebuilds from Trakt). Backup guidance is not documented (see section 9).

### 6.6 Maintainability and quality

Offline test suite (the file defines 28 tests; docs still say 20, a docs gap). No test touches the network. Not covered: browser UI, real Trakt, OAuth.

## 7. Success metrics

### 7.1 What can and cannot be measured

This is a single-user, local app with no telemetry by design. There is no usage data today, and "adoption" or
"retention" are meaningless for one person. Metrics below are therefore either (a) computable from state the app
already holds (`feedback.json`, Trakt history, evaluation), (b) a short self-report by the owner, or (c) a manual
test. Anything needing a log that does not exist is marked "needs instrumentation", and any such log must stay
local (principle 4).

| Cannot be measured today | Why |
|---|---|
| Which recommended titles the owner actually watched because of Recom | Trakt records watches, not their cause; no click log exists |
| Statistical significance of any change | One user, small samples (shows holdout has 10 low ratings) |
| Generalisation to other users | Not tested; all numbers are one account |
| Whether a pick was a good choice | Needs post-watch ratings linked to picks; not instrumented |

### 7.2 North-star metric

**Decision time to a pick the owner accepts**, proposed as: of the picks the owner opens on Trakt or likes from
For you, the share that are later watched and rated 8 or higher within 30 days ("accepted pick hit rate").
- Computable by joining a local log of "opened" and "liked" titles with Trakt history. **Needs instrumentation** (a local append-only log); until then use the owner's self-report in section 7.5.
- Why this one: it measures the product's purpose (a good watch) rather than activity, and it does not reward showing more titles.
- Caveat: with a few picks per month the rate is noisy; read it as a trend over quarters, not a score.

### 7.3 Input metrics

| Input metric | Source | Status |
|---|---|---|
| Like rate and hide rate per row strategy | `feedback.json` joined to row strategy | partly available (feedback has tags and time, not row) ; needs row id logged |
| Share of sessions ending in an Open on Trakt click | click log | needs instrumentation |
| Offline lift: blend AUC minus community-baseline AUC (holdout) | Insights quality card | available |
| Residual correlation (personal score versus rating minus community) | Insights quality card | available |
| Coverage, diversity, novelty | Insights health card | available |
| Candidate pool size and rows shown | Insights health card | available |
| Time to first rows after launch (cold and warm) | manual timing, or server timing log | manual today |

### 7.4 Guardrails (must not regress)

| Guardrail | Threshold | How checked |
|---|---|---|
| Watched or rated titles in any row | exactly 0 | `tests/test_engine.py` plus a pool check |
| Network calls on the `/api/recs` hot path | 0 | test that poisons `trakt.call` |
| Warm `/api/recs` p95 | under 100 ms | timing script or future `/api/health` |
| Staleness of "already watched" | at most 60 s, 0 s on tab focus | manual |
| Writes to Trakt | none | code review of `trakt.py` scopes and calls |
| Feedback loss | none; corrupt file never overwritten | test |
| Offline holdout AUC floor for blend | no lower than community baseline | evaluation as regression gate |
| Coverage drop when changing scoring | none (for any v2 model step) | Insights |
| Console errors in a full manual run | 0 | manual |

### 7.5 Owner check-in (self-report, simulated cadence)

A two-question note, monthly: "How many times did you pick something from Recom?" and "Did you re-check a title
for 'seen?' elsewhere?" The second is a direct test of principle 1. These are qualitative signals, not statistics.

## 8. Release criteria

v1 ships (to the owner's own machine, tagged in the local git repo) when all of the following hold.

**Functional**
- [ ] Every story in section 5 passes manually on both Shows and Movies, in light and dark, comfortable and compact.
- [ ] Zero watched or rated titles in rows and in the candidate pool, on both kinds (automated plus manual).
- [ ] Offline tests pass without network; test count in docs matches the file (28, not 20).
- [ ] Feedback round trip verified: hide, undo, like, restore, and that scoring changes for neighbours.

**Quality**
- [ ] Warm `/api/recs` p95 under 100 ms; cold first sync under 20 s.
- [ ] No console errors across a scripted manual run.
- [ ] Keyboard-only pass and contrast check completed (section 6.3).

**Documentation**
- [ ] `GET /api/search` added to the API contract; search, themes, density and collapse registered in the scope freeze (S19 to S22 proposed).
- [ ] README states supported browsers, the localhost port, and how to back up `feedback.json`.
- [ ] Privacy statement reconciled with the Google Fonts request (self-host or amend).

**Known gaps accepted for v1, with owner sign-off** (not blockers unless the owner says so): `Retry-After` backoff,
`/api/health`, feedback schema version, NDCG@10, automated browser tests, Shows evaluation marked low confidence.

## 9. Open questions and risks

### 9.1 Open questions

| # | Question | Why it matters | Proposed owner |
|---|---|---|---|
| Q1 | Is the owner happy that movies personalisation adds ~0 lift, or should the UI lean harder on consensus and on rows (watchlist, hidden gems) instead of "match percent"? | The match ring implies personal fit; Insights says it is mostly crowd opinion | Owner and product |
| Q2 | Should we add a local click and like log to measure the north star, given the "no telemetry" principle? | Without it the north star is self-report only | Owner |
| Q3 | Self-host the Figtree font or accept the Google Fonts request? | Privacy claim consistency | Engineering |
| Q4 | Should search `fit` use the user's selected memory setting rather than a fixed 365 days? | Fit in search can disagree with the same title's match elsewhere | Engineering |
| Q5 | Is the search `fit` (affinity and quality only, no source or feedback) acceptably comparable to row match percent? | Two different scores for one title confuse trust | Product and data science |
| Q6 | Do we want any path to share with a second person (H1 to H4)? | Determines whether local-first is permanent or a v1 constraint | Owner |
| Q7 | Does "Already seen" feedback also need a way to push the title back to Trakt as watched? | Currently read-only; hidden titles are known only to Recom | Owner (reopens the no-write non-goal) |
| Q8 | Mobile or tablet access on the home network? | Server binds to localhost, so it is not reachable from other devices | Owner |

### 9.2 Risks

| # | Risk | Likelihood (assumption) | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Trakt API change, outage, or rate limits (429 not handled) | Medium | Stale or empty rows | Last-good-state serving; add `Retry-After` backoff (v1.1) |
| R2 | Personalisation shows no lift over community rating, so the product feels like "Trakt popular with filters" | High for movies (measured) | Weak differentiation | Lean on rows, never-watched filter, feedback, vibe, search; report lift honestly in Insights |
| R3 | Small shows holdout (10 low ratings) gives noisy quality verdicts | High | Misleading Insights | "Small sample" badge; revisit as ratings grow |
| R4 | Bulk-imported ratings with one timestamp distort time decay | Medium (33% shows, 42% movies share a date) | Taste memory less meaningful | Reviewed: correlations match other days; keep monitoring |
| R5 | `feedback.json` lost or corrupted | Low | All hides and likes gone | Fail loudly; document backup; add schema version (v1.1) |
| R6 | Token or `.env` leaked through git | Low | Account access | Gitignore in place; keep checked in release criteria |
| R7 | Docs drift from code (test count, missing search in API contract and scope table) | Already occurring | Frozen scope not actually frozen | Release criteria in section 8 |
| R8 | Scope creep into write-back or multi-user | Medium | Breaks principles 4 and 5 | Freeze table requires an entry before building |
| R9 | CDN dependency (Alpine from cdnjs, fonts from Google) breaks offline use | Medium | App will not render offline | Consider vendoring Alpine and the font |
| R10 | Accessibility not yet audited | Medium | Hidden usability defects | Section 8 release criteria |
| R11 | Single-account evidence; other users' histories may behave differently | High | All tuned weights may not transfer | Do not claim generality; treat H1 to H4 as hypotheses |

### 9.3 Assumptions register

A1 The owner remains the only user. A2 Trakt's `last_activities` marker stays reliable. A3 Trakt image URLs stay
available. A4 Evergreen desktop browsers only. A5 Performance targets generalise from one account to similar
histories. All unverified.
