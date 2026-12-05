# Recom: Standout Feature Proposals

Status: proposal for CEO and CPTO review. Nothing here is built. Owner: Product team lead.

**Honesty note.** Recom has one user and no usage events (see `METRICS.md`). Every success metric below is a proposed target for
one person, read as a trend, not a significance test. Effort is an engineer-day estimate in the `BACKLOG.md` sizes (S up to 0.5 d,
M 0.75 to 1.5 d, L 2 d or more). Facts about competitors come from background knowledge and are UNVERIFIED unless marked. Facts about
Trakt come from Trakt's API docs (the older apiary copy was read; the current docs are at docs.trakt.tv) and from `docs/ARCHITECTURE.md`
section 11. Nothing was run against a live account for this document. Code claims cite `engine.py` and `trakt.py` and were read, not tested.

## 1. Where Recom already stands, and the gap

Shipped: strategy rows, time-decayed taste profile, vibe text and chips, feedback that re-scores, never-watched guarantee, title search with
detail dialog, Insights. Vibe understanding has shipped (`vibes.py`: mood lexicon, comma-separated vibes, family expansion, keyword fallback). Already in `BACKLOG.md` and therefore not re-proposed:
Tonight mode (R-26), score breakdown (R-29), taste pin and mute (R-41), discovery slider (R-35), filters (R-43), rewatch row (R-46),
shareable shortlist (R-47), household epic (R-42).

The honest gap: community rating alone reaches holdout AUC 0.96 to 0.99 on the owner's data, so "a smarter model" is not what will set
Recom apart. What streaming and rating apps do not do is: (a) work from your whole history locally and privately, (b) say why and let you steer,
(c) say no, (d) plan around your time and your half-finished shows, (e) tell you where your taste differs from the crowd. The ideas below
lean on those five edges.

Competitor position (UNVERIFIED): Netflix and Prime rank for engagement and for what they own, and cannot say "skip this". JustWatch is about
where to stream. Letterboxd is a diary and social layer with thin recommendations. Trakt's own app tracks and lists, with generic recommendations.
Reelgood, Simkl, TV Time and Serializd track and discover with little explanation or steering. None combines private whole-history scoring, a
visible "no", time budgets and crowd-versus-you in one view. Recom cannot offer streaming availability (out of scope, PRD) and should not pretend to.

## 2. Constraints every idea must meet

Python stdlib server; Alpine.js with no build step; local-first; Trakt API only and read-only toward Trakt; no paid API; request path scores from
memory with no network call (new network reads go in the sync tier); anything touching ranking must clear the existing +0.02 blend AUC gate
(S17) or ship as a labelled row that does not change the score; the optional local model Laya may sharpen an idea but each idea needs a pure-stdlib
fallback. Trakt rate limit: 1000 GET per 5 minutes, 429 with Retry-After (R-15 is the open backlog item for backoff).

## 3. Ideas

Order here is by idea number, not rank. Ranking is in section 5.

### 1. Finish Line: a shelf of half-watched shows with time left
- **User problem.** Mid-season shows you stopped watching are the cheapest thing to watch tonight, and nothing surfaces them.
- **What it does.** A row above the recommendations. Each card: "S2E5 next, 38 min, 6 left to finish", a dot when the next episode aired in the last 7 days, and a local "Done with this" to drop it. Ordered by recency times your rating.
- **Why distinctive.** Netflix has Continue Watching only for what it hosts. Trakt shows progress but does not rank it against fresh picks or give time left. Recom can do this across all services because it reads Trakt.
- **How.** Watched episodes per show are already cached (`/sync/watched/shows`); aired episode counts come from `extended=full`; runtime is cached. Left = (aired - watched) x runtime. Only show a show with 0 < watched < aired and activity in the last 12 months; exclude shows with a low rating or a "not for me". The new-episode badge needs `GET /calendars/my/shows` (OAuth, read-only, 15 episodes in 7 days on the owner's account per ARCHITECTURE s11), added to the sync tier. The row deliberately includes partly watched titles, so it is labelled and exempt from the never-watched rule only for titles with unwatched aired episodes; fully watched shows stay excluded.
- **Data from Trakt.** `/sync/watched/shows`, show `extended=full` (aired_episodes, runtime), `/calendars/my/shows`. `/sync/playback` was empty on the owner's account, so movie resume is not offered.
- **Effort.** M. **Risk.** Low to medium: specials and season 0 drift the counts; deliberately dropped shows look unfinished. Mitigate with the exclusions above.
- **Success metric.** Share of sessions whose accepted pick comes from this shelf; fewer "forgot I was watching that" hides.

### 2. Steer with preview: tune the score and see what changed
- **User problem.** Sliders and chips change rows with no before and after, and you cannot tell what the engine weighs.
- **What it does.** Four plain controls on the score parts (taste, crowd rating, source, mood) plus the existing vibe and memory. While you drag, a diff strip shows "3 in, 2 out" on top picks; holding a key flips between before and after. A "your weights vs the tested best" line keeps users from wrecking the ranking.
- **Why distinctive.** Netflix offers thumbs only. Letterboxd has filters, not weights. Few recommenders let a user move the score and show the consequence.
- **How.** Weights are the `W_*` module constants in `engine.py`; per-term shares already exist (`engine._shares`). Add clamped `w_*` request parameters to `engine.recommend`, include them in its `memo_key` and renormalise (`total_w`). The diff is a client comparison of two `/api/recs` payloads. Reset button restores defaults. `_evaluate` already exposes `best_alpha` for the comparison line.
- **Data from Trakt.** None new.
- **Effort.** M. **Risk.** Low: a user can set quality to 0; keep reset and the comparison. Overlaps R-29 (breakdown) and R-41 (pin and mute): build as the control layer on top of R-29, and keep R-41 separate.
- **Success metric.** Fewer repeated back-and-forth slider moves per session; in a usability pass, the owner can say what a change did.

### 3. Crowd vs You: where your taste disagrees with the room
- **User problem.** The list is mostly consensus, so it shows what everyone already knows.
- **What it does.** A two-sided row: "Loved by you, so-so by the crowd" and "Crowd loves, you probably will not". Each card shows two dots, crowd and predicted you.
- **Why distinctive.** Letterboxd shows averages and your rating after the fact. Nobody predicts your gap before you watch.
- **How.** The residual profile already exists (`engine.build_profile(residual=True)`; `crowd_gap` in `engine.insights`). For a candidate, predicted residual is its mean tag residual affinity with shrinkage; show it when quality is below the median and predicted residual is above +1. Gate: the row appears only when mean `resid_corr` is at least 0.15 with at least 50 test items, reusing the S17 gate; otherwise show "weak signal" or hide.
- **Data from Trakt.** None new (ratings and community ratings are cached).
- **Effort.** M. **Risk.** Medium: the residual model is weak (tag-only, AUC 0.71 to 0.78), so predicted gaps are partly noise. The card must say "predicted".
- **Success metric.** Like rate and open rate on the first group compared with the trending row; top-decile precision of "rated at least crowd + 1" on the holdout.

### 4. Tonight budget: time and energy as a filter
- **User problem.** "I have 90 minutes" is the first real constraint and the rows ignore it.
- **What it does.** One pill row: under 100 min, one episode, movie night, no commitment. It filters all rows and the hero. An optional "light or demanding" toggle derived from genre and rating spread.
- **Why distinctive.** Streaming apps filter by service, not by your evening. Trakt has no time budget.
- **How.** Runtime is cached in items. Pure client or `/api/recs` filter over already scored rows; no model change. Build it as a view over R-26 and R-43, not a duplicate. "Demanding" is a labelled heuristic.
- **Data from Trakt.** Runtime already cached. Episode runtime for shows.
- **Effort.** S. **Risk.** Low. Runtime coverage gaps hide titles; show a count of hidden titles.
- **Success metric.** Pill used in more than a third of sessions; time from page open to first open-on-Trakt falls.

### 5. Taste DNA card with rhythm and drift
- **User problem.** People cannot see their taste as a story, and trust in a recommender follows self-recognition.
- **What it does.** One card: top genres, decades, "you rate harsh or generous", your gap to the crowd, rising and fading tags (taste drift), and a scrubber that replays the card through the memory windows. A "that is me / not me" pair feeds back. Local PNG export only.
- **Why distinctive.** Spotify Wrapped-style summaries come once a year and are not explainable. This is on demand and tied to the engine's actual profile.
- **How.** Fields already exist in `engine.insights`: genres, subgenres, decades, languages, actors, rating histogram, `crowd_gap`, activity by month. Add rewatch rate (plays above 1), runtime preference, contrarian label, and drift = L1 distance between 1-month and lifetime affinity vectors with the existing exposure shrinkage. Canvas export in the browser.
- **Data from Trakt.** None new for the base card. Time-of-day or weekday rhythm needs `/sync/history`, which is not cached and whose old timestamps include a bulk-import artefact, so rhythm is left out of the first version (see idea 14).
- **Effort.** M. **Risk.** Low technically; privacy if shared (keep export local, no sharing, R-47 stays separate).
- **Success metric.** Insights opens; "that is me" share; scrubber use.

### 6. Skip list: anti-recommendations with reasons
- **User problem.** A recommender that never says no is hard to trust, and popular titles you would dislike are invisible.
- **What it does.** A collapsed row "Probably not for you": high-consensus titles with low predicted fit and the reason ("heavy on genres you rate 5 of 10"). A "yes, I would skip" tap confirms and teaches the profile; a "no, I would watch" corrects it.
- **Why distinctive.** Netflix cannot be seen saying "skip this". The confirm taps give a free calibration number.
- **How.** Candidates in the top quality decile whose affinity is below 0.4 and that are not hidden or watched; reason from the two most negative tags (the liked-tag reason logic in `engine.recommend`, inverted). Offline check before shipping: among holdout titles in the top quality decile, the low-affinity group must have a clearly lower mean rating and at least twice the base rate of ratings at or below 6; otherwise do not ship.
- **Data from Trakt.** None new.
- **Effort.** M. **Risk.** Medium: with consensus dominating, most high-consensus titles you also rate high, so the set may be tiny or wrong; tag negatives are coarse (a loved horror film in a "disliked" genre).
- **Success metric.** Agreement rate on the confirm taps (target to be set after the first 30 taps).

### 7. Not tonight: snooze instead of hide
- **User problem.** "Not for me" is permanent, so good titles are either hidden for the wrong reason or reappear nightly.
- **What it does.** A fourth card action: snooze until tonight, the weekend or 30 days. The title leaves all rows and returns with a "back from snooze" tag.
- **Why distinctive.** Mainstream apps only have add or remove. It models intent, which is honest about why recommenders miss.
- **How.** Extend `feedback.json` with a `snoozed_until` entry (schema bump, after R-18 versioning and backup), filter in the same place as hidden titles in `recommend()`. Feedback does not train the profile while snoozed.
- **Data from Trakt.** None.
- **Effort.** S. **Risk.** Low, but touches the only irreplaceable file, so R-18 comes first.
- **Success metric.** Fewer permanent hides; share of snoozed titles opened later.

### 8. Why is it not here? Answers for missing titles
- **User problem.** A missing favourite breeds distrust ("the app is wrong").
- **What it does.** In the title details dialog from search: one line on why the title is not in your picks: you watched it, you hid it, low fit with the dominant reason, or below the row cut-off.
- **Why distinctive.** Counterfactual explanations are rare. It reuses the match breakdown that search already returns (`breakdown`).
- **How.** The decision tree already exists in `recommend()` and `search` (never-watched gate, feedback, score, row cut-off). Return a reason code from `/api/search`; render a single line in the dialog.
- **Data from Trakt.** None new.
- **Effort.** S. **Risk.** Low. Must match the real gate logic, so it needs tests that compare the explanation with actual row membership.
- **Success metric.** Fewer repeated searches for the same title; restore or like after viewing the line.

### 9. Worth it? A one-tap check after you watch
- **User problem.** The model never learns whether a pick landed, and Trakt ratings arrive late or never.
- **What it does.** When a sync notices a new watch of a title Recom showed, the next visit shows one line: "You watched X. Worth it? yes, meh, no." Answers stay local and tune the profile.
- **Why distinctive.** Closes the loop that streaming apps close with watch time and Recom cannot see otherwise. Not a Trakt write.
- **How.** The activity poller already detects new history. Compare the new watched ids with a small local record of shown titles (a few hundred ids, no free text). Store answers in `feedback.json` (needs the same schema care as idea 7). Gives the north-star metric (`METRICS.md`) its numerator without the full events pipeline.
- **Data from Trakt.** `/sync/last_activities` and `/sync/watched` (already used).
- **Effort.** M. **Risk.** Medium: attribution (you may have found it elsewhere); keep the wording neutral.
- **Success metric.** Answer rate; precision of titles answered yes.

### 10. Final four: "decide for me" in two taps
- **User problem.** More rows make choice paralysis worse.
- **What it does.** A button that pulls four candidates from the current view, runs a two-tap bracket, with a 30 second countdown that auto-picks the higher fit.
- **Why distinctive.** Netflix shuffles; this ends the browsing and shows why the winner won.
- **How.** Pure frontend over the current payload. Respects the Tonight budget pill (idea 4).
- **Data from Trakt.** None.
- **Effort.** S. **Risk.** Low (it can feel gimmicky; keep it a button, not a mode).
- **Success metric.** Time from tap to open-on-Trakt; share of sessions ended by it.

### 11. Blind spots: what you under-explore
- **User problem.** Users cannot see what they love but rarely watch.
- **What it does.** An Insights card: genres or decades you rate high but watch rarely, each with one low-risk entry title.
- **Why distinctive.** Discovery framed from your own gaps, not from popularity.
- **How.** Compare rating mean and exposure per genre or decade, both in `insights()` today. Entry title = highest consensus candidate in that cell.
- **Data from Trakt.** None new.
- **Effort.** S. **Risk.** Low; small cells are noisy, so require a minimum count.
- **Success metric.** Opens of entry titles; like rate versus normal rows.

### 12. Two of us: a blended pick for a pair
- **User problem.** Couples spend longer choosing than watching.
- **What it does.** Enter a partner's Trakt username; a "Both" row ranks by the lower of the two fits, excludes anything either has seen, and gives reasons for both ("you 82, Sam 76, neither has seen it").
- **Why distinctive.** The biggest differentiator on the list; no mainstream recommender blends two private histories.
- **How.** `trakt.call` adds the Authorization header only when a token is passed, so a public `/users/{slug}/ratings` works with the client id alone (a private profile probably answers 401 or 403; untested). Build the partner profile with the same `build_profile`, z-score each user's ratings, cache derived aggregates under `cache/` with a 24 hour TTL and a clear-on-request control. Offline check: treat a random half of the owner's ratings as "user B" and check the blend recovers held-out 8+ versus 6- better than either alone (this validates the maths only).
- **Data from Trakt.** `/users/{slug}/ratings`, `/users/{slug}/history` (public profiles only).
- **Effort.** L. **Risk.** High. It is cross-user data, which PRD section 4.2 puts out of scope and decision D10 and R-42 cover. It stores another person's data on disk. It needs an ADR and the partner's knowledge first. Not recommended before that decision.
- **Success metric.** Used at least weekly; Both hero accepted more often than the solo hero.

### 13. Vibe search that understands words (stdlib first, Laya optional)
- **User problem.** Moods the lexicon does not know ("cosy but a bit smart") fall back to flat keyword matching.
- **What it does.** Unknown words score by relevance instead of a flat hit, optionally get classified by Laya, and the vibe box autocompletes from the local tag vocabulary.
- **Why distinctive.** Plain-language mood search that runs on your machine with no paid API.
- **How.** Extend the shipped `vibes.py`, do not rebuild it: `LEXICON` and `resolve_all` already map moods and comma-separated vibes to weighted tags, and words that resolve to nothing fall back to plain keyword matching against title, tagline and overview. The gaps to close: (a) autocomplete in the vibe box from the local tag vocabulary; (b) a weighted keyword fallback (TF-IDF over cached overviews and taglines, standard library `Counter`) so unresolved words score better than a flat hit; (c) optional Laya: classify a word that resolves to nothing into the existing tag and mood set with probabilities, cached by query string and off the request path, falling back to the current behaviour when Laya is absent. Offline: build about 30 query-to-title pairs from the owner's own rated titles and measure recall at 20 for the shipped resolver, the TF-IDF fallback and Laya.
- **Data from Trakt.** None new.
- **Effort.** M. **Risk.** Medium: synonym coverage; tone words missing from overviews.
- **Success metric.** Recall at 20 on the gold pairs; vibe use rate.

### 14. Time-of-day and weekday mood (downgraded, test before building)
- **User problem.** What you want on Sunday night differs from Tuesday lunch.
- **What it does.** Re-orders rows by local day-part, for example shorter titles late at night.
- **Why distinctive.** Context-aware rows without any account setup.
- **How.** Needs `/sync/history` (per-play `watched_at`, not cached). Old timestamps include a bulk-import artefact, and Trakt times are UTC, so hour-of-day is noise for old data. Gate: a bucket profile must beat the global profile on `resid_corr` by at least 0.05 on non-import days. It will probably fail. Ship, if at all, only as a labelled row re-order, never in the score.
- **Data from Trakt.** `/sync/history/{kind}`.
- **Effort.** M. **Risk.** High: looks like personalisation and is noise.
- **Success metric.** Passing the offline gate first; otherwise do not build.

### Cut, with reasons
- **Calendar of upcoming episodes (full).** Trakt's own job and only for followed shows. Kept as the badge in idea 1.
- **Binge-time planner (full).** Over-engineering. Kept as the budget in idea 4.
- **Explain-and-steer sliders as new work.** Already R-29, R-41, R-35. Kept only as the preview and control layer (idea 2).
- **True natural-language vibe search with an LLM.** Needs a paid or off-device API. Covered by idea 13.
- **Cast and runtime affinity.** Cheap model experiments, not features: cast affinity (credits cached, thin coverage) and a runtime, language and decade prior. Run through the existing `variant()` ablation and ship only if blend AUC gains at least 0.02. Listed here so they are not lost.

## 4. Summary table

| # | Idea | Effort | Risk | Needs new Trakt call | Touches ranking |
|---|---|---|---|---|---|
| 1 | Finish Line | M | Low-Med | calendar | No |
| 2 | Steer with preview | M | Low | No | Yes (user weights) |
| 3 | Crowd vs You | M | Med | No | No (row, gated) |
| 4 | Tonight budget | S | Low | No | No |
| 5 | Taste DNA card | M | Low | No | No |
| 6 | Skip list | M | Med | No | Light (confirm taps) |
| 7 | Not tonight | S | Low | No | No |
| 8 | Why not here | S | Low | No | No |
| 9 | Worth it check | M | Med | No | Light |
| 10 | Final four | S | Low | No | No |
| 11 | Blind spots | S | Low | No | No |
| 12 | Two of us | L | High | public users/* | Row |
| 13 | Vibe words | M | Med | No | Yes (vibe term) |
| 14 | Time-of-day | M | High | /sync/history | Maybe |

## 5. Ranked top 5

Ranking weighs distinctiveness, effort, risk to the product principles (never-watched, privacy, read-only) and how much it builds on
what exists.

1. **Finish Line (idea 1).** The sharpest answer to "what do I watch tonight", it uses data already cached, and it is something Recom can do across services that no single streamer can. It answers the half-finished-show problem directly. The never-watched invariant needs one careful carve-out, which is its main risk.
2. **Steer with preview (idea 2).** It turns the engine's honesty (a visible score, a known best setting) into a feature, and the before and after diff is the part nobody else has. It is mostly existing code with request parameters and a client diff, so the effort is moderate and the risk low. It supersedes the slider half of R-29 and R-41 without duplicating them.
3. **Crowd vs You (idea 3).** The only surface that shows real personal lift over the crowd baseline, which is exactly the claim PRD principle 6 says Recom must earn. The existing holdout gate makes it safe: it appears only when the data supports it. Strong story, moderate effort.
4. **Tonight budget plus Final four (ideas 4 and 10).** Small, cheap and daily. A time budget is the first real constraint of an evening, and Final four ends browsing. Together they are a day or less of work and fold into R-26 and R-43. Worth shipping early for the feel of the product.
5. **Taste DNA card with drift (idea 5).** Highest shareable and self-recognition value, almost all fields already exist in `insights()`, and the drift detector is real (harness-testable). Local export only, which keeps the privacy story. Ranked fifth because it adds delight rather than a daily job.

Next, outside the top 5: Skip list (6) and Not tonight (7) for trust and intent; Why not here (8) as a cheap trust win; Two of us (12) is the biggest differentiator but waits on a cross-user ADR.

## 6. What to build first

Build **Tonight budget (4) first**, as a one-day slice: it needs no new Trakt call and no model change, and it forces the shared "view over R-26 and R-43" plumbing that Final four and Finish Line both use. Follow with **Finish Line (1)**, the headline feature, starting with shows only. In parallel, a data engineer should run the two offline gates that decide the risky rows before any UI is built: the `resid_corr` gate for Crowd vs You (3) and the top-decile test for the Skip list (6). Do not start Two of us (12) or Time-of-day (14) until the cross-user ADR and the offline gate respectively say yes. Before idea 7 or 9 touches `feedback.json`, land R-18 (schema version and backup).

## 7. Open decisions for the CEO

1. Is reading a partner's public Trakt profile acceptable (idea 12), given PRD section 4.2 and D10? If not, drop it.
2. Is a "labelled exception" to never-watched acceptable for partly watched shows on the Finish Line shelf?
3. Confirm Recom stays without streaming availability, so none of these ideas depend on it.
