# Recom: Metrics, Event Taxonomy and Experimentation Plan (v1)

Status: draft for owner review. Author role: Analytics PM. Companion to `PRD.md` (section 7) and `docs/ARCHITECTURE.md`.
Sources read: `README.md`, `docs/ARCHITECTURE.md`, `docs/LLD.md`, `docs/product/PRD.md`, `docs/product/DECISIONS.md`,
`static/app.js`, `static/index.html` (Insights card ids), `server.py`, `feedback.py`, and the row definitions in `engine.py`.

> **Honesty note.** Recom has exactly one user, the owner, on localhost, and today it records no usage events at all.
> There is no usage data in this document and none is invented. Every number quoted as "measured" comes from
> `docs/ARCHITECTURE.md` and was measured on the owner's account (319 shows, 1,332 movies). Every other number is a
> **target** (a proposal for the owner to accept or change) or an **assumption** (marked as such). Stakeholder
> viewpoints here are simulated, not research. Statistical language is used loosely on purpose: with one user and a
> handful of events a week, these are trend signals for one person, not experiment results.

## 0. Ground rules that shape everything below

1. **One user, no cohort.** Retention, funnels across users, and significance tests are meaningless. Metrics are
   per-owner, read as trends, and always shown with their sample size `n`.
2. **Local only.** Principle 4 and decision D10: no analytics vendor, no outbound telemetry. Events go to a file on
   the owner's disk and are read by the owner's own tools (Insights, a script).
3. **Never trade the trust promise for a metric.** D5 (never recommend a watched, rated, hidden or Trakt-hidden
   title) is a release blocker, so the leak rate is a guardrail with target exactly zero, not a KPI to optimise.
4. **Judge personalisation by lift over the community baseline** (PRD principle 6, D6). Measured: community rating
   alone reaches holdout AUC 0.985 (shows) and 0.961 (movies); movies show no lift from tag taste.
5. **Do not reward volume.** More rows opened or more titles shown is not success; a faster, better pick is.

## 1. North-star metric

### Definition

**Accepted-pick hit rate (30 day).** Of the titles the owner *accepted* from Recom in a calendar month, the share that
the owner then watched and rated 8 or higher on Trakt within 30 days of acceptance.

- **Accepted** = a title the owner opened on Trakt from a Recom surface (hero, row card, search result) or liked in
  Recom, counted once per title per month. Surfaces and the `open_trakt` / `feedback_set` events are defined in section 3.
- **Hit** = Trakt history shows a watch of that title (or, for a show, its first episode) after the acceptance
  timestamp, and the title carries a rating of at least 8 within the 30 day window. Rating 8 or higher matches the
  positive class already used by the offline evaluation ("8 or higher vs 6 or lower").
- `rate = hits / accepted`, reported with `n = accepted` and the denominator never hidden. Shown by kind.

### Why this metric

| Reason | Detail |
|---|---|
| Measures the product's purpose | PRD vision: "a short list worth watching next". A hit is a good watch, not a click. |
| Hard to game | Showing more titles or adding rows cannot raise it. Opening a title and not enjoying it lowers it. |
| Uses ground truth the owner already produces | Trakt ratings and history, read-only. No new owner effort. |
| Connects online and offline | Offline AUC asks "does the model rank rated titles well"; this asks "do the picks surfaced turn out well". |
| Respects the community-prior finding | If consensus ranking alone is excellent, this metric will still be high, and it should be: success is not defined as beating consensus, only as helping the owner choose well. |

### Limits (stated, not hidden)

- **Volume.** If the owner accepts roughly 5 to 15 titles a month (assumption, not measured), the monthly rate has a
  very wide interval. Report it as a rolling 90 day value with `n`, and read direction over quarters.
- **Attribution.** An opened title may have been planned anyway. The metric credits Recom for acceptance, not for
  causing the watch. It is a quality-of-picks measure, not a causal lift measure.
- **Right-censoring.** A pick accepted in the last 30 days is "pending" and is excluded from the rate until its
  window closes.
- **Rating latency.** A watched title that is never rated is counted as "watched, unrated" and reported separately,
  not as a miss.
- **Needs instrumentation.** Until `open_trakt` and `feedback_set` exist (section 6), the fallback is the PRD's
  monthly two-question self-report (section 7.5 of the PRD).

### Companion qualitative metric

**Decision time** (seconds from first `rows_rendered` to the first accepted action in a session). It is the human
experience of "find something quickly" (J1). It is a supporting metric, not the north star, because a long session
can be a good session (browsing) and a short one a bad one (giving up).

## 2. Input metrics and guardrails

All definitions are over the local event log (section 3) unless the source column says otherwise. "Session" is
one page load (`session_id` changes on each load) with a 30 minute idle timeout. "Surface" is one of
`hero`, `row:<strategy>`, `search`, `hidden_dialog`.

### 2.1 Input metrics (drive the north star)

| ID | Metric | Exact definition | Target | Source | Status |
|---|---|---|---|---|---|
| I1 | Like rate per row strategy | `feedback_set(action=like)` count on cards whose `strategy = s` divided by `card_exposed` count for strategy `s`, over a 28 day window | Directional: no target; flag a strategy whose rate is under half the median of strategies with at least 30 exposures (assumption: threshold) | event log | needs instrumentation |
| I2 | Hide rate per row strategy | `feedback_set(action in {dislike, seen})` split in two series: **not-for-me rate** (`dislike`) and **already-seen rate** (`seen`), each over exposures of that strategy | Not-for-me rate at most 5 percent for `blend` and `trending` rows (assumption); **already-seen rate target 0 for a correctly synced account** (see below) | event log | needs instrumentation |
| I3 | Open rate per surface | `open_trakt` events from surface `x` divided by exposures of surface `x` (hero counts one exposure per render) | Directional; compare rows against each other, not against a number | event log | needs instrumentation |
| I4 | Search-to-open rate | Sessions with at least one `search_executed` that returned results, in which a `search_result_opened` follows within 60 s, divided by sessions with at least one such search | Target 60 percent or more (assumption: a search that ends without an open usually means "not found" or "just checking seen status", so the number is a prompt for review, not a pass/fail) | event log | needs instrumentation |
| I5 | Search seen-check rate | `search_result_viewed` with `watched = true` divided by all `search_result_viewed`, shown as information | Information only (J4: "have I seen this?" answered without leaving the app) | event log | needs instrumentation |
| I6 | Offline AUC lift over community baseline | `blend_auc - baseline_auc` on the temporal holdout (oldest 80 percent train, newest 20 percent test), per kind, at the best taste-memory setting | **Floor 0.00** (blend never below baseline, matches PRD guardrail); **ship bar for any model change +0.02 AUC with no coverage drop** (ARCHITECTURE section 5 roadmap gate) | `/api/insights` `quality` | available today |
| I7 | Residual correlation | Spearman of personal score vs `your rating - community rating` | Information; near 0 means "tags add nothing beyond the crowd" (movies today) | `/api/insights` `quality.curves[*].*.resid_corr` | available today |
| I8 | Coverage | Share of the owner's top genres that appear in at least one row | At least 0.80 (assumption); no drop against the previous version | `/api/insights` `recs.coverage` | available today |
| I9 | Diversity | 1 minus mean pairwise tag overlap of top picks | No drop against previous version (target is relative, not absolute) | `/api/insights` `recs.diversity` | available today |
| I10 | Novelty | Inverse log popularity of shown titles | Information; do not optimise upward on its own (hidden gems vs trending are meant to differ) | `/api/insights` `recs.novelty` | available today |
| I11 | Taste-control use | Per session: count of `memory_changed`, `vibe_changed`, `chip_toggled` | Information; low use is not a defect, it means defaults suit the owner | event log | needs instrumentation |
| I12 | Explanation coverage | Share of exposed cards with a non-empty `why` | 100 percent (PRD principle 2: "a pick with no reason is a defect") | event log (`why_count`) or test | partly testable now |

On I2 and the "already seen" series: `seen` feedback means the owner told Recom they had watched it. Because rows
exclude all Trakt-watched ids, a `seen` click means one of: a title watched off Trakt, a title watched but not yet
logged, or a title the engine failed to match. Count these separately as **seen-by-owner reports** and review each;
a rising count is a data-quality signal about the owner's Trakt logging as much as about the engine.

### 2.2 Guardrails (must not regress)

| ID | Guardrail | Exact definition | Target | How checked | Source |
|---|---|---|---|---|---|
| G1 | **Seen-title leak rate** | Count of titles in any `rows[*].items` (and, in the test, the full candidate pool) that match a watched or rated title on any id (Trakt, IMDb, TMDB, TVDB) or normalised title plus year, or a title hidden on Trakt, or a title hidden in Recom. Rate = leaks / titles shown | **Exactly 0, always.** Any non-zero is a release blocker (D5). Not averaged, not given a tolerance. | `tests/test_engine.py` plus the pool check; runtime check below | tests today; runtime counter needs instrumentation |
| G2 | Request-path network calls | Trakt calls made while serving `/api/recs` | 0 (test poisons `trakt.call`) | test | available today |
| G3 | p95 recs latency | 95th percentile of `server_ms` for warm `/api/recs`, rolling 7 days of `recs_served` events, per kind | **under 100 ms** (ARCHITECTURE section 11). Measured: scoring 5 to 9 ms, endpoint 1 to 25 ms. Alert at 80 ms (assumption: early warning) | `recs_served.server_ms` | needs instrumentation; timing script meanwhile |
| G4 | Search latency | p50 and p95 of `search_ms` from `search_executed` | Not specified in the PRD. Proposed: p50 under 800 ms, p95 under 2 s (assumption; dominated by Trakt) | `search_executed.search_ms` | needs instrumentation |
| G5 | Cold start | Time from process start to first successful `sync_finished` for a kind with an empty cache | under 20 s (measured 12 to 15 s) | `sync_finished.duration_ms` where `cold = true` | needs instrumentation |
| G6 | **Freshness staleness** | Age of the `user` tier (watched, ratings) at the moment `/api/recs` is served: `now - tier.fetched_at`, but for the *watched-state* what matters is the lag since the last Trakt activity change, defined as `now - last_check` where `last_check` is the last successful watermark call | **at most 60 s while the tab is open** (poll interval); **at most 5 s after a tab-focus refresh completes**; also report `ttl_ratio = age / ttl` per tier and flag above 1.0 | `recs_served.staleness_s`, `sync_finished`, Insights freshness card | `last_check` available today; log needs instrumentation |
| G7 | Sync failure rate | `sync_finished(ok=false)` divided by all `sync_finished`, per tier | Under 2 percent over 7 days (assumption); any 429 counted separately (backoff is a known gap, PRD R1) | event log | needs instrumentation |
| G8 | Writes to Trakt | Count of non-GET Trakt calls | 0 | code review of `trakt.py` and scopes | available today |
| G9 | Feedback loss | Feedback actions acknowledged by the UI but absent from `feedback.json`; corrupt file overwritten | 0; corrupt file fails loudly | test plus `feedback_set.ok` vs file | test today |
| G10 | Offline blend floor | `blend_auc` at least `baseline_auc` | No regression below baseline | evaluation as regression gate | available today |
| G11 | Coverage drop | Change in I8 after any scoring change | 0 drop | Insights | available today |
| G12 | Client errors | `client_error` events and console errors in a scripted manual run | 0 in the scripted run; 0 uncaught per week of use | event log, manual | needs instrumentation |
| G13 | Event-log hygiene | Events containing a field outside the schema allowlist, a free-text field, or an entry older than the retention window | 0 | log self-check at startup | needs instrumentation |

**Runtime leak check (G1) in production, not only in tests.** The unit tests prove the invariant on fixtures. A
runtime guard is the only thing that proves it on the owner's real data: before `recommend()` returns, the engine
compares the ids and normalised titles of every item in the response against the same seen set it already builds,
and emits one `leak_check` event per response with `checked` and `leaks` counts. If `leaks > 0` the engine drops the
offending items from the response (fail safe) and the event records `leaks > 0`, which is surfaced as a red banner
on the Insights health card. The dashboard value is the **all-time leak count**, not a rate, and any non-zero value
is investigated before further work.

## 3. Event taxonomy (local, privacy-preserving)

### 3.1 Storage and transport

- **File:** `events/events.jsonl` under the app directory (a new gitignored folder), one JSON object per line,
  append-only, UTF-8, newline terminated, written by `server.py` under a lock with `os.fsync` batching (assumption:
  fsync every N lines is enough; this is a convenience log, not a ledger). Rotation: one file per month,
  `events/events-YYYY-MM.jsonl`; `events.jsonl` is the current month and a symlink or just the live name.
- **Browser events** are posted to a new `POST /api/event` route (batch of up to 50 events), protected by the same
  exact-`Origin` check as `/api/feedback`. Use `fetch(..., {keepalive: true})` rather than `navigator.sendBeacon`,
  because the Origin header behaviour of `sendBeacon` differs across browsers (assumption, verify before relying).
- **Server events** (`recs_served`, `sync_finished`, `leak_check`, `search_executed`) are written directly by the
  server with no HTTP hop.
- **Failure mode:** event writing must never break a request. Wrap in try/except, drop the event on any error, and
  keep a counter `events_dropped` visible in Insights. An unavailable or full disk degrades to "no metrics", not
  "no recommendations".
- **Kill switch:** environment variable `RECOM_EVENTS=off`, and a toggle in a future settings dialog, disable all
  emission. Default for a fresh install: **off until the owner opts in**, because the PRD's principle 4 says "no
  analytics" (see section 3.5).

### 3.2 Common envelope (every event)

| Field | Type | Meaning | Notes |
|---|---|---|---|
| `v` | int | Schema version, starts at 1 | Bump on any breaking change; readers skip unknown versions |
| `ts` | float | Unix seconds, UTC, server clock | One clock, so browser clock skew never matters |
| `event` | string | Event name from the table below | Snake case, past tense for facts |
| `sid` | string | Random 8 hex chars, new on every page load | Not derived from anything; not a device id |
| `kind` | string or null | `shows` or `movies` | Where relevant |
| `props` | object | Event specific properties | Allowlisted keys only (section 3.4) |

There is **no** user id, name, email, Trakt username or slug, IP address, user agent string, token, or machine
identifier anywhere in the log. The log has one implicit user.

### 3.3 Events

**Session and navigation**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `app_opened` | Page load, after `/api/status` returns | `logged_in` (bool), `theme` (dark/light), `density` (comfortable/compact), `view` (foryou/insights), `viewport_w` (int, rounded to 100) | session count, G12 context |
| `view_changed` | Switching between For you and Insights | `from`, `to` | Insights use |
| `kind_changed` | Shows / Movies toggle | `from`, `to` | split metrics by kind |
| `theme_changed` | Theme toggle | `to` | design/QA context |
| `density_changed` | Density toggle | `to` | design/QA context |
| `widget_toggled` | Row, hero or Insights card collapse or expand | `widget_id` (e.g. `i-health`, `hero`, `row:gems`), `collapsed` (bool) | which widgets the owner hides (I11) |
| `collapse_all_used` | Collapse all or Expand all | `view`, `to_collapsed` (bool) | same |
| `tab_refocused` | Tab becomes visible after hidden | `hidden_s` (int, rounded to 10) , `triggered_fresh` (bool) | G6 |

**Recommendations**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `recs_served` | Server finishes a `/api/recs` response | `server_ms` (int), `payload_kb` (int), `rows` (int), `titles` (int), `pool_size` (int), `halflife_days` (int), `vibe_len` (int, characters only), `chip_count` (int), `fresh` (bool), `refresh` (bool), `staleness_s` (int, age of user tier), `profile_target` (`absolute`/`residual`) | G3, G6, I8 to I10 context |
| `rows_rendered` | Client finished painting rows after a response | `render_ms` (int, response end to first row painted), `rows` (int), `strategies` (list of strategy names in order) | decision time, perceived speed |
| `card_exposed` | A card first becomes at least 50 percent visible for 500 ms (IntersectionObserver), once per card per response | `title_id` (int Trakt id), `strategy`, `row_id`, `position` (int, 0 based within row), `score` (float 2 dp), `has_why` (bool), `why_type` (enum: `tags`, `liked_similar`, `seed`, `trakt_rec`, `vibe`, `other`) | I1 to I3, I12, interleaving (section 5) |
| `hero_exposed` | Hero rendered with a title | `title_id`, `score`, `reason_count` (int) | I3 |
| `row_scrolled` | Carousel arrow used or horizontal scroll settles | `row_id`, `strategy`, `max_position_seen` (int) | depth of engagement |
| `leak_check` | Server, once per `/api/recs` response | `checked` (int items), `leaks` (int), `pool_checked` (int), `pool_leaks` (int) | **G1** |
| `empty_row_suppressed` | Server drops a row below the 4 title minimum | `row_id`, `strategy`, `n` | coverage context |
| `empty_state_shown` | Vibe returns no matches or rows are empty | `reason` (`vibe_no_match`, `no_rows`, `not_synced`) | I11 |

**Acting on a title**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `open_trakt` | Owner clicks Open on Trakt (hero, card) or opens a search result | `title_id`, `surface` (`hero`/`row`/`search`), `strategy` (null for search), `row_id`, `position`, `score` | **north star** (accepted), I3 |
| `feedback_set` | A `/api/feedback` POST succeeds (client) and the server confirms the write | `title_id`, `action` (`like`/`dislike`/`seen`/`clear`), `previous` (action or null), `strategy`, `row_id`, `position`, `surface` (`hero`/`row`/`undo`/`hidden_dialog`), `ok` (bool) | I1, I2, G9, north star |
| `feedback_undone` | Undo pressed in the toast | `title_id`, `undid` (action) , `within_ms` (int) | quality of hides; mis-click rate |
| `hidden_dialog_opened` | Hidden list opened | `count` (int) | J3 |
| `hidden_restored` | Restore pressed | `title_id`, `original_action` (`dislike`/`seen`) | regret signal for hides |

**Search**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `search_executed` | `/api/search` returns (server) | `q_len` (int), `n_results` (int), `search_ms` (int), `ok` (bool) | G4, I4 |
| `search_result_viewed` | Dropdown rendered with results | `n_results`, `n_watched` (int), `top_fit` (int percent or null) | I5 |
| `search_result_opened` | Enter or click on a result | `title_id`, `type` (`show`/`movie`), `position` (int), `watched` (bool), `fit` (int percent or null), `via` (`keyboard`/`mouse`) | I4, north star |
| `search_abandoned` | Dropdown closed with no open, after a result set was shown | `n_results`, `dwell_ms` (int) | I4 |
| `search_shortcut_used` | The `/` key focuses search | none | discoverability |

**Taste controls**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `memory_changed` | Taste-memory slider released | `from_days`, `to_days` | I11 |
| `vibe_changed` | Vibe text settles (debounced 400 ms, same as UI) | `len` (int), `empty` (bool) | I11 (text itself is never logged) |
| `chip_toggled` | A tag chip toggled | `chip` (value from the engine's fixed chip vocabulary), `on` (bool) | I11 |
| `reload_clicked` | Reload pressed | `view` | G6 context |

**Insights**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `insights_served` | Server finishes `/api/insights` | `server_ms`, `quality_ms` (eval time) , `n_rated` (int), `low_confidence` (bool) | G3-like latency for Insights |
| `insights_card_viewed` | An Insights card is at least 50 percent visible for 1 s | `card_id` (`i-taste`, `i-glance`, `i-rating`, `i-decades`, `i-lang`, `i-activity`, `i-health`, `i-quality`, `i-fresh`) | which cards the owner reads (section 4) |
| `quality_snapshot` | Server, once per evaluation run, deduplicated by activity watermark | `holdout` (int), `positives` (int), `negatives` (int), `baseline_auc`, `personal_auc`, `blend_auc`, `lift` (blend minus baseline), `best_alpha`, `profile_target`, `halflife_days`, `low_confidence` (bool) | **I6, I7, G10**, trend over time |
| `health_snapshot` | Server, once per `recommend()` with default params, deduplicated per day | `diversity`, `coverage`, `novelty`, `pool_size`, `titles_shown`, `rows` | I8 to I10 trend |

**Freshness and system**

| Event | Emitted when | Properties | Feeds |
|---|---|---|---|
| `sync_finished` | A tier sync completes or fails (poller or on demand) | `tier` (`user`/`catalog`/`derived`/`credits`), `trigger` (`watermark`/`ttl`/`manual`/`focus`/`startup`), `ok` (bool), `duration_ms` (int), `cold` (bool), `http_calls` (int), `status` (int or null, for 429 and 5xx), `fetched_age_s` (int) | G5, G6, G7 |
| `watermark_checked` | Poller checks `last_activities` | `changed` (bool), `ok` (bool), `duration_ms` | G6 |
| `login_state_changed` | 401 returns UI to connect screen, or login completes | `to` (`logged_in`/`logged_out`) | G12, reliability |
| `client_error` | Uncaught JS error or failed `/api/*` fetch (non 401, non abort) | `where` (`recs`/`insights`/`search`/`feedback`/`js`), `status` (int or null), `error_class` (short enum, never a message string) | G12 |
| `events_dropped` | Event writer failed | `count` | G13 |

This is 37 events. v1 instrumentation (section 6) needs only 14 of them to measure every metric in section 2; the
rest are optional and listed so the schema is designed once.

### 3.4 Privacy rules (binding)

1. **Local only.** The event log never leaves the machine. No network call is added for analytics, no SDK, no
   third-party endpoint, no webhook. The existing outbound allowlist (Trakt API, Trakt poster CDN, Google Fonts for
   Figtree until self-hosted; PRD section 6.2) does not grow.
2. **Opt-in.** Off by default. The owner turns it on once (`RECOM_EVENTS=on` or a settings toggle). Turning it off
   stops emission immediately; it does not delete history (use rule 8).
3. **Allowlisted fields only.** The server validates each event against an in-code schema (names, types, enums,
   max lengths). Unknown properties are dropped and counted in `events_dropped`. This is what G13 checks.
4. **No free text.** Search query text, vibe text, titles, overviews, taglines, actor names and error message strings
   are **never** logged. Only lengths, counts, booleans and enum values. Rationale: a search for a title is a
   statement of taste; hashing short text is reversible by dictionary, so a hash is not accepted as anonymisation.
5. **Titles by id only.** A Trakt numeric `title_id` identifies a title. Titles are not logged. (`feedback.json`
   already stores titles and tags because scoring needs them; the event log does not duplicate that.)
6. **No identifiers of the person or machine.** No Trakt username or slug, no IP, no user agent, no token or code,
   no file paths. `sid` is random per page load and links nothing across loads.
7. **Coarse timing.** `ts` is stored to the second; durations to the millisecond. No sub-second wall-clock
   fingerprinting is needed. Viewport width is rounded to the nearest 100.
8. **Retention and deletion.** Rolling retention of **180 days** for events (assumption: long enough to see two
   quarters of the north star and its 30 day window; the owner can shorten). Monthly files older than the window are
   deleted at server startup. File size cap 20 MB total (assumption); when exceeded the oldest month is dropped
   first. `python3 server.py --purge-events` (or deleting the `events/` folder) deletes everything immediately. The
   `quality_snapshot` and `health_snapshot` aggregates are small and may be kept in a separate `events/snapshots.jsonl`
   for up to 2 years, since they hold no title ids.
9. **File safety.** `events/` is gitignored (add to `.gitignore`), created mode 0700, files 0600, matching how
   `tokens.json` is treated. Never included in a bug report or commit.
10. **Derived data is not exported.** Any report that joins events with Trakt history (the north star) is computed
    on the machine and shown only in Insights; it is not written back to Trakt.
11. **Reading is explicit.** The only readers are the Insights endpoints and the owner's own script. Claude Code
    agents treat the log as data, not instructions.

### 3.5 Tension with the existing privacy principle

PRD principle 4 and decision D10 say "no analytics". A local, opt-in, allowlisted event log is not third-party
analytics and sends nothing anywhere, but it is a policy change the **owner must approve**. Proposed wording for the
README: "Recom can keep an optional local usage log on your machine to measure its own recommendations. It is off by
default, contains no search text or titles, never leaves your computer, and you can delete it any time."

## 4. How each Insights card maps to a metric

Card ids come from `static/index.html`. "Shows today" means the card already presents the quantity; "Gap" means
what is missing to serve as a metric.

| Insights card (id) | What it shows today | Metric(s) it serves | Gap or change proposed |
|---|---|---|---|
| Your taste (`i-taste`) | Genre radar, niche tags, recurring actors, one sentence summary | Context for I1 to I3 (which genres should do well); **taste-coverage** input to I8 | None required. Optional: tag each genre with its row like rate once I1 exists |
| At a glance (`i-glance`) | Watched, rated, average rating, minutes per title, you vs the crowd | Context for I6 and I7 (`crowd_gap`, `agree_pct` explain why consensus is so strong) | None |
| How you rate (`i-rating`) | Rating histogram | Context: sizes the positive (8 plus) and negative (6 minus) classes behind I6 | Show positives and negatives counts next to the histogram |
| Decades (`i-decades`) | Decade counts | Descriptive only | None |
| Languages (`i-lang`) | Language counts | Descriptive only | None |
| Activity (`i-activity`) | Watched and rated per month, last 18 months | Denominator context for the north star (how many watches could be hits); also a cheap proxy trend if events are off | Add a small overlay of "accepted from Recom" per month once `open_trakt` exists |
| Recommendation health (`i-health`) | Diversity, coverage, novelty, pool size, titles shown, feedback counts (like, dislike, seen) | **I8, I9, I10**, pool size, **G11**; feedback counts are a coarse version of **I1 and I2** | (1) Add **leak count** line (G1, red if non-zero). (2) Replace raw feedback counts with like and hide rate per row strategy (I1, I2) once exposures are logged. (3) Show `n` beside each rate |
| How well the model knows you (`i-quality`) | Community-alone AUC, taste-profile AUC, blend AUC, verdict, per-memory detail, small-sample badge | **I6** (lift = blend minus baseline), **I7**, **G10**, `best_alpha`, confidence | Show **lift** as its own number with the +0.02 ship bar and the sample size (holdout, positives, negatives). Add a lift-over-time sparkline from `quality_snapshot`. Keep D8 behaviour: no "best memory" claim when the holdout cannot support one |
| Data freshness (`i-fresh`) | Per tier age, safety TTL, driver, time to next refresh, last activity check | **G6** (staleness), G5, G7 context | Add `last_check` age with the 60 s target colour, and a 7 day sync failure rate (G7) |
| (new) Product health card, proposed | Not built | North star with `n`, **G3** p95 latency, G4 search latency, G1 all-time leak count, search-to-open rate (I4) | Single new card at the top of Insights, hidden when the event log is off |

Reading rule for the owner: a card never shows a percentage without its sample size, and never colours a number as
good or bad when `n` is under the threshold for that metric (default 30 exposures, assumption).

## 5. Experimentation approach for a single-user app

### 5.1 What is possible and what is not

| Possible | Not possible |
|---|---|
| Offline comparison of scoring variants on the owner's historical ratings | A/B test with two user groups (there is one user) |
| Within-person comparisons across rows (which strategy gets more likes per exposure) | Statistical significance in the usual sense for small effects |
| Before and after comparisons around a release, shown with `n` | Generalising to other users (PRD R11) |
| Interleaving candidate rankings inside one row | Causal claims about acceptance without a randomised control |

### 5.2 Methods, in order of preference

1. **Offline ablations (primary, cheap, repeatable).** The evaluator already runs a temporal holdout (oldest 80
   percent train, newest 20 percent test) and reports AUC for 8 plus vs 6 minus, per taste-memory setting, with the
   community baseline, the personal model and the best blend. An ablation drops or adds one component at a time
   (affinity, quality, source, vibe, feedback; residual vs absolute profile; each roadmap step) and reports
   `blend_auc - baseline_auc` with its confidence. Add NDCG@10 (deferred item) so ranking quality at the top is
   measured, not just pairwise separation. **Decision rule** (from the architecture gate): adopt a variant only if
   lift improves by at least +0.02 AUC with no coverage drop, and the improvement exceeds about 1.5 standard errors
   (D6). Use a bootstrap over held-out titles for the standard error.
2. **Rolling-origin holdout, not one split.** Because one 80/20 split is noisy (shows have 10 low ratings), also
   evaluate on several cut dates and average. Report the spread. If the spread exceeds the claimed lift, the
   verdict is "no clear winner" (consistent with D8).
3. **Interleaving across rows (online, within-person).** For a row that can be ranked two ways (A: current scorer,
   B: variant), build the row by team-draft interleaving: alternate picks from A's and B's ranking, skipping titles
   already chosen, and log which ranker each card came from (`ranker` property added to `card_exposed`). The online
   signal is which ranker's cards receive more `feedback_set(like)` and `open_trakt` per exposure. Interleaving needs
   far fewer events than an A/B split because each owner action is a direct preference between rankers. It still
   needs on the order of tens of actions per variant to say anything, which at a plausible handful of actions a week
   is months (assumption). Use it to *detect large regressions*, not to fine-tune.
4. **Holdout rows and a canary (guardrail experiments).** Ship a new strategy row behind a flag for a defined
   window; compare its like and hide rate with the median of existing rows. Pull it if the not-for-me rate is
   clearly worse (the I2 threshold) or if `leak_check` ever reports a leak.
5. **Shadow mode.** For a new scorer, compute its ranking silently alongside the current one and log only the rank
   disagreement (`shadow_overlap_at_10`) and, later, how many of its disagreed-with titles the owner accepted. No
   change to what the owner sees.
6. **Before and after with annotation.** Each release writes a `release` marker (version string) into snapshots, so
   Insights trends can be read across a change. Never present a before and after as an experiment; it is a
   description with confounds (new ratings, different season of releases, Trakt's own lists changing).

### 5.3 Limits to state every time

- **One user, small n.** Typical online comparisons will have tens of events. Treat results as hints and prefer
  offline evidence for decisions.
- **Selection bias.** The owner only rates what they chose to watch, so the holdout evaluates ranking *among watched
  titles*, not among everything shown (ARCHITECTURE section 9 says this). A model that helps discover unwatched
  titles can look flat offline.
- **Positional bias.** Items earlier in a row are seen more. Always compare within position bands or use
  interleaving, which controls for it by construction.
- **Feedback loop.** Likes and hides change scoring (S7), so later exposures reflect the owner's earlier actions.
  Do not compare like rates across time without noting feedback volume.
- **Novelty and mood.** The owner's mood and the vibe box change the context for every session; log `vibe_len`
  and `chip_count` and segment on them before comparing.
- **Metric gaming risk.** Optimising I1 (likes) pushes toward safe picks and may lower novelty and the north star
  over time. Always read I1 beside I10 and the north star.
- **Ceiling effect.** With community-rating AUC already 0.96 to 0.99, there is little headroom; a lift of +0.02 may
  be mathematically impossible for shows. Say so instead of chasing it.

## 6. Instrumentation plan

Effort in engineer-days for one engineer who knows the codebase (assumption: estimates, not commitments). Order is
the recommended build order; each step is independently shippable and stays behind the opt-in switch.

| # | Item | What it delivers | Touches | Effort | Depends on |
|---|---|---|---|---|---|
| M0 | Owner decision on section 3.5 (opt-in local log, retention 180 days) | Policy cleared | Docs only (README wording, PRD principle 4 note) | 0.25 | none |
| M1 | Event writer: `events.py` with envelope, allowlist schema validator, monthly rotation, retention sweep at startup, size cap, kill switch, `events_dropped` counter; `.gitignore` entry | Safe local log | new `events.py`, `.gitignore` | 1.0 | M0 |
| M2 | `POST /api/event` batch route with Origin check, size and count limits, schema validation; client helper `track()` with batching and `keepalive` | Browser events reach the log | `server.py`, `static/app.js` | 0.75 | M1 |
| M3 | Server timing: `recs_served`, `insights_served`, `search_executed` (adds `server_ms`) | **G3, G4** measured | `server.py` | 0.5 | M1 |
| M4 | **Runtime leak guard**: `leak_check` in `recommend()` with fail-safe drop and red Insights banner | **G1** proven on real data, not only fixtures | `engine.py`, `static/index.html` | 0.75 | M1 |
| M5 | Sync and freshness events: `sync_finished`, `watermark_checked`, `staleness_s` in `recs_served`, `tab_refocused` | **G5, G6, G7** | `engine.py`, `static/app.js` | 0.75 | M1, M3 |
| M6 | Card exposure and action events with row context: `card_exposed`, `hero_exposed`, `open_trakt`, `feedback_set`, `feedback_undone`, `hidden_restored`. Requires each item to carry `strategy`, `row_id` and `position` in the client (rows already have `strategy`) | **I1, I2, I3, I12**; north star inputs | `static/app.js`, `static/index.html` | 1.5 | M2 |
| M7 | Search events: `search_result_viewed`, `search_result_opened`, `search_abandoned` | **I4, I5** | `static/app.js`, `static/index.html` | 0.5 | M2, M3 |
| M8 | Snapshots: `quality_snapshot`, `health_snapshot` (deduplicated), separate longer-retained file | **I6 to I10** trend over time | `engine.py` | 0.75 | M1 |
| M9 | Metrics reader: `metrics.py` computing every metric in section 2 from the log, returning `n` with each; new `GET /api/metrics`; unit tests on a fixture log (no network) | Single source of metric definitions | new `metrics.py`, `server.py`, `tests/` | 1.5 | M1 to M8 |
| M10 | **North star job**: join accepted picks (M6) with Trakt history from the already-synced state (read-only, no extra calls) over a 30 day window, pending-pick handling | Accepted-pick hit rate | `metrics.py` | 1.0 | M6, M9 |
| M11 | Insights changes from section 4: leak line, lift display with ship bar, per-strategy like and hide rates with `n`, freshness colour, new Product health card | Owner can see the metrics | `static/index.html`, `static/app.js`, `static/charts.js` | 1.5 | M9 |
| M12 | NDCG@10 and rolling-origin holdout with bootstrap error in the evaluator | Better offline evidence (section 5.2) | `engine.py`, tests | 1.5 | none |
| M13 | Interleaving harness (`ranker` tag, team-draft builder for one row, comparison report) | Online within-person comparison | `engine.py`, `metrics.py` | 2.0 | M6, M9 |
| M14 | Optional events not needed for the first release (taste controls, widget toggles, theme and density, shortcut, `client_error`) | Complete schema | `static/app.js` | 1.0 | M2 |
| M15 | Tests and release checks: event schema allowlist test (G13), log never contains free text (property test on fixtures), retention sweep test, event writer failure does not fail a request, docs updated (API table gains `/api/event`, `/api/metrics`, `/api/search`) | Gates | `tests/`, docs | 1.0 | M1 to M10 |

**Total about 15.5 engineer-days.** A useful first release is **M0 to M5 plus M8, about 4.5 days**, which measures
every guardrail (G1 to G7, G10, G11) and the offline lift (I6) without any browser event. **M6 and M7 (about 2
days)** add the per-row and search metrics. **M9 to M11 (about 4 days)** make them visible. M12 and M13 are the
experimentation layer and can wait for the owner's go-ahead.

### Rollout and exit criteria

- Ship behind `RECOM_EVENTS` default off; the owner enables it after reading the README text.
- Release gate for this workstream: G1 runtime check live and zero; `server_ms` p95 reported; event writer overhead
  measured (target: under 1 ms added to `/api/recs` p95; assumption), because a metric that breaks the 100 ms
  latency target defeats its purpose.
- Review at 90 days of enabled use: are the metrics read at all? If the owner never opens the Product health card,
  prune events to those feeding guardrails (the honest outcome for a one-person tool).

### Risks to the metrics plan

| Risk | Effect | Mitigation |
|---|---|---|
| Very few events | Metrics too noisy to act on | Always show `n`; use offline ablations as primary evidence |
| Event writer slows the request path | Breaks G3 | Write outside the request lock, batch fsync, measure in M15 |
| Log grows without bound | Disk use | Rotation, size cap, retention sweep |
| Privacy drift (someone adds a free-text field) | Breaks section 3.4 | Allowlist validator and the G13 test |
| Accepted-pick join mis-attributes | Wrong north star | Define match on Trakt id; mark pending; report unmatched count |
| Google Fonts request contradicts "nothing leaves the machine" | Privacy claim inconsistent (PRD Q3) | Self-host the font before claiming it |
| Owner does not want any telemetry | Plan unused | Items M3, M4, M5, M8 are server-side and need no browser tracking; the offline metrics need none at all |

## 7. Open questions for the owner

| # | Question | Default if unanswered |
|---|---|---|
| MQ1 | Approve an opt-in local event log, default off (section 3.5)? | Log stays off; only offline metrics and G1 to G3 timing |
| MQ2 | Is 180 day retention right, or shorter? | 180 days |
| MQ3 | Is "accepted" (open on Trakt or like) the right definition of the north star numerator, or should it be only "added to watchlist on Trakt" (a Trakt write, which is out of scope)? | Open or like |
| MQ4 | Is a search without an open a failure, or fine ("just checking seen")? | Treated as information, not failure |
| MQ5 | Should a runtime leak drop the title silently or also block the response and show an error? | Drop the title and show a red banner |
