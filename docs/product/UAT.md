# Recom v1: user acceptance test (UAT) script

Gap G9. Runs on your own machine with your own Trakt account, about 25 minutes. Derived from `docs/product/PRD.md` section 5 (US-1 to US-14) and the release gates in `docs/product/DECISIONS.md`. Every earlier persona in this project was simulated; this session is the first real one.

Notes on how this script was written: steps use the control names found in `static/index.html` (Connect Trakt, Top pick, Tune recommendations, Taste memory, Compact, Collapse all, Hidden titles, Reload from Trakt). Items marked UNVERIFIED could not be confirmed in the source and need your eyes. Known in-flight gaps from `RELEASE_READINESS.md` (G2 match-score legend and breakdown, first-run loading copy, "how it works") may legitimately fail here; record them, do not stop.

## Before you start (3 min)

- [ ] `python3 server.py` is running; open `http://localhost:5173` in the browser you normally use.
- [ ] Write down 3 shows and 3 movies you know you have watched (ideally one recent, one old, one you rated low): ______________________
- [ ] Write down 1 title you have NOT watched but would like to find: ______________________
- [ ] Open the browser dev console (to watch for red errors) and keep it open throughout.
- [ ] Back up first: copy `feedback.json` and `tokens.json` aside, because this session will hide and restore titles.

Mark each scenario Pass, Fail or Skip. Severity if Fail: B = blocks release, M = should fix, L = cosmetic.

## Scenarios

### S1. First run and connect (US-1) ~2 min
Steps: 1) Delete or rename `tokens.json` only if you want to test fresh login, then reload the page. 2) Read the screen. 3) Click Connect Trakt and approve on Trakt. 4) Watch the loading state until rows appear.
Expected: Before login you see "Find what to watch next" and a Connect Trakt button, no data. After approving you land on For you. Loading text does not promise anything untrue (UNVERIFIED: first-run copy is still gap G2). No console errors.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S2. Tonight's pick from the hero (US-2, US-4) ~2 min
Steps: 1) Look only at the Top pick on For you. 2) Read the match percent, reasons and tags. 3) Click Open on Trakt.
Expected: Hero shows title, match percent, year, rating, runtime, tags and up to three reasons. Open on Trakt opens that title in a new tab. You can decide "watch / skip" in under 30 seconds. The match percent is understandable (a legend or breakdown is planned under D14; note if it is missing).
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S3. Browsing and collapsing rows (US-2, US-13) ~2 min
Steps: 1) Scroll through the rows; use the left and right arrows on one row. 2) Collapse one row with its chevron. 3) Click Collapse all, then Expand all. 4) Reload the page.
Expected: Rows carry a title and subtitle, no title appears twice across rows, and the hero is not repeated in Top picks. Collapse and expand work, and the collapsed state survives reload. Scrolling feels smooth (you reported lag earlier; note any stutter).
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S4. Vibe and taste memory (US-8, US-9) ~3 min
Steps: 1) In the Tune bar type a mood (for example "slow-burn" or "heist"), then click one or two chips. 2) Clear them. 3) Move Taste memory from "1 month" to "Lifetime", release the slider each time. 4) Switch Shows to Movies and back.
Expected: A vibe row appears with "Vibe match N%" reasons; clearing it removes the row; a nonsense word shows an empty state, not a blank page. The slider changes rows after release and the hint text changes. Kind switch resets vibe. The slider position is remembered after reload.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S5. Title search with the keyboard (US-5, D22) ~2 min
Steps: 1) Press Cmd+K (Mac) or Ctrl+K elsewhere; focus should land in the search box. 2) Type your wanted-but-unwatched title, then one of your known watched titles. 3) Use Down, Up, Enter, then Escape. 4) Type "zzzxq".
Expected: Dropdown after 2 characters, up to 8 results with type badge, year, rating. Your watched title shows a Watched badge and no fit; the unwatched one shows "N% fit". Enter opens Trakt in a new tab; Escape closes the list; nonsense shows "No titles match". Typing a plain "/" in the page no longer jumps to search (D22).
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S6. Like, Not for me, Already seen, and Undo (US-6) ~3 min
Steps: 1) Hover a card and click Like; click again. 2) Click Not for me on one card. 3) Click Already seen on another. 4) Click Undo in the toast within 6 seconds for one of them. 5) Wait about a second and look at neighbours of the hidden title.
Expected: Like toggles a liked badge. Hidden titles vanish from every row at once. Toast shows what happened with Undo; Undo restores the card. Similar titles move after the rescore (about 700 ms). Hidden count in the header increases.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S7. Hidden list and restore (US-7) ~1 min
Steps: 1) Click the eye-off button with the count. 2) Check each title shows its reason. 3) Restore one; restore the rest.
Expected: List shows "Already seen" or "Not for me" per title with a Restore button. Restored titles leave the list; the dialog closes when empty; the button is disabled at zero hidden; the title can reappear in rows.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S8. Never-see-a-watched-title check (US-3, D5, D23) ~4 min. Release blocker.
Steps: 1) Take the 6 watched titles you listed. 2) Check each one in the search box (should say Watched). 3) Scan every row on Shows and on Movies, in both kinds, for any of them, and for anything else you recognise as watched. 4) Also scan the Watchlist, Trending, Anticipated and Hidden gems rows, where recognised titles are most likely.
Expected: None of your known watched titles appears in any row or the hero. Any recognised watched title anywhere is an automatic Fail with severity B. Record the title and the row name.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Titles scanned: ______________  Leaks found (title, row): ______________________

### S9. Insights (US-10) ~2 min
Steps: 1) Open Insights. 2) Read each card: taste, at a glance, how you rate, decades, languages, activity, recommendation health, how well the model knows you, data freshness. 3) Collapse and expand one card. (UNVERIFIED: the source shows a For you / Insights switch but no sub-tabs; if you see tabs, test each.)
Expected: Every card renders with real numbers for you; the model-quality card is readable in plain language and says honestly when personal taste adds little over crowd rating. Charts are not blank or cut off. You could explain the verdict in one sentence.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S10. Light and dark themes (US-11, gate 2) ~2 min
Steps: 1) Click the sun or moon button on For you and on Insights. 2) Reload in each theme. 3) Read small grey text, chips, ring percentages and the search hint in each theme.
Expected: Whole UI switches, choice persists, no flash on reload. All text readable in both themes (formal contrast check is a separate release gate, G4).
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S11. Compact density (US-12) ~1 min
Steps: 1) Click Compact. 2) Scroll. 3) Click again (label becomes Comfortable). 4) Reload.
Expected: Cards and spacing shrink, more fits on screen, nothing overlaps or truncates badly, choice persists.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S12. Mobile width ~2 min
Steps: 1) Narrow the browser window to about 375 px (or use responsive mode). 2) Look at header, hero, rows, search, hidden dialog, Insights.
Expected: PRD says mobile is not a v1 target, so this is a quality check, not a gate: no horizontal page scroll, buttons tappable, text readable. Note whether you would ever use it this way (the server only binds to localhost, so a phone cannot reach it anyway).
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S13. Returning to the tab after watching something (US-3, US-14) ~3 min
Steps: 1) Leave the Recom tab. 2) On Trakt mark a title that appears in a Recom row as watched (or rate one); pick one you can undo afterwards. 3) Wait over 30 seconds, then return to the Recom tab. 4) Click Reload from Trakt if nothing changes.
Expected: Within a few seconds of returning, the title drops out of the rows (the app checks on tab focus after 30 s; otherwise within 60 s). Undo your Trakt change afterwards if you wish.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Notes: ____________________________________________

### S14. Console and stability sweep (gate 3) ~1 min
Steps: 1) After finishing S1 to S13, review the console. 2) Reload once more and watch for layout jumping.
Expected: Zero red errors; no visible layout shift on load.
Result: [ ] Pass  [ ] Fail  [ ] Skip   Severity: ____
Errors seen: ______________________________

## Is it actually useful? (answer in your own words, 1 minute)

1. Would you open this instead of scrolling a streaming app or Trakt itself tonight? Why or why not? ______________________
2. Did the top pick or a row give you a title you would genuinely watch, and did the reason shown make you trust it? (Name it.) ______________________
3. What one thing, if fixed, would make you use it weekly? ______________________

Rating, 1 to 5 (circle): overall usefulness 1 2 3 4 5; trust in the match percent 1 2 3 4 5; speed and feel 1 2 3 4 5.

## Sign-off form

Date: ________  Tester: CEO  Build or commit: ________ (G1: nothing is committed yet; record the file snapshot used)

### Results summary
Scenarios passed ___ / 14.  Failed ___ (B: ___  M: ___  L: ___).  Skipped ___.

### Release criteria (from DECISIONS.md D5, D14, D15, D22, D23, D24 and the release gates)

| # | Criterion | Source | Met? | Evidence or note |
|---|---|---|---|---|
| 1 | Zero watched, rated or hidden titles in any row (S8), Shows and Movies | D5, D23, gate 1 | [ ] Yes [ ] No | |
| 2 | Offline tests pass and a seen-title leak check is zero across rows and the full pool | Gate 1 | [ ] Yes [ ] No [ ] Not run in UAT | |
| 3 | Both themes readable; formal WCAG AA contrast and focus check done | D9, gate 2 | [ ] Yes [ ] No [ ] Not run in UAT | |
| 4 | No console errors and no layout shift on load (S1, S14) | Gate 3 | [ ] Yes [ ] No | |
| 5 | Match score is honest: labelled crowd plus taste, per-card breakdown, short legend; search fit agrees with rows | D14 | [ ] Yes [ ] No | |
| 6 | First-run flow accurate: styled OAuth error page, truthful loading copy, no unexpected logout | D15 | [ ] Yes [ ] No | |
| 7 | Cmd/Ctrl+K opens search; no bare single-key shortcut | D22 | [ ] Yes [ ] No | |
| 8 | UI no longer lags when scrolling rows (D11) | D11 | [ ] Yes [ ] No | |
| 9 | Nothing leaves the machine except Trakt calls and Trakt images (font and script self-hosted); UNVERIFIED by UAT, needs a network check | D10, D18 | [ ] Yes [ ] No [ ] Not run in UAT | |
| 10 | Every HIGH and MED review finding fixed or rejected with evidence | D24 | [ ] Yes [ ] No | |
| 11 | Peer review done for every changed file; docs match shipped behaviour | Gates 4, 5 | [ ] Yes [ ] No | |
| 12 | Answer to usefulness question 1 is yes or "yes with fixes" | Product value | [ ] Yes [ ] No | |

Not tested here and tracked separately: token refresh against live Trakt (G6), Safari and Firefox rendering (G5), long-running soak (G18).

### Decision
[ ] Accept for release   [ ] Accept after fixes listed below   [ ] Reject

Blocking fixes required: ____________________________________________
Accepted known gaps (with your initials): ____________________________
CEO signature: ______________________   CPTO signature: ______________________

## Follow-up actions

| Action | Suggested owner |
|---|---|
| Confirm whether UAT is a live CEO session (open question 1 in RELEASE_READINESS.md) and schedule 25 minutes | CPTO |
| Finish D14/D15 items (legend, breakdown, first-run copy, how it works) before the session so S1 and S2 are fairly testable (G2) | Frontend and Backend teams |
| Run the automated seen-title leak check across the full pool to back up S8 | Backend and QA team (G11) |
| Check whether Insights has sub-tabs and update S9 accordingly | UAT planner or Frontend team |
| Verify no third-party network requests in a fresh session to confirm criterion 9 | Cross-browser auditor |
| Run Safari and Firefox passes of S1 to S13 | Cross-browser auditor (G5) |
| Collect the CEO's file snapshot id and commit after sign-off | CPTO (G1) |
| Triage every Fail from this sheet into B, M, L and feed into the next round | CPTO |
