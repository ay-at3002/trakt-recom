# Recom: UX Research (heuristic review, journeys, test plan)

Author role: UX Researcher. Status: draft for owner review.
Sources read: `README.md`, `docs/product/PRD.md`, `docs/product/DECISIONS.md`, `static/index.html`, `static/app.js`,
`static/style.css` (selected rules), `server.py` (error paths), and three screenshots of the current UI (hero in dark theme at
a narrow width; tune toolbar in light theme; Insights radar in light theme). `docs/ARCHITECTURE.md` and `docs/LLD.md` were
not re-read in full for this document; where a number comes from them it is quoted through the PRD.

> **Honesty note.** The personas below are SIMULATED proto-personas, built from the product, the PRD and the owner's own
> requests. They are NOT user research. No sessions were run, no usage data exists, and none is invented here. Emotions in the
> journey maps are hypotheses to test, not observations. Severity ratings are the reviewer's judgement from code and
> screenshots; nothing was run in a browser for this document. Items marked **(verify)** need a real look or a test session.
> The only real user is the owner, on one account (319 shows, 1,332 movies per the PRD).

---

## 1. Proto-personas (simulated)

### P1. "Owner" (the real user, represented here from their stated requests)

| Field | Content |
|---|---|
| Who | Single owner of the app, runs `python3 server.py`, has a Trakt account with a long history |
| Goal | Pick something good to watch within minutes, trust it is unseen, tweak it when it misses |
| Behaviours (from requests and docs) | Asked for light and dark themes, compact density, collapsible widgets, title search, undo; cares about speed (reported UI lag, D11) and about not seeing watched titles (D5) |
| Context | Desktop browser on localhost, evenings, sometimes with a partner (assumption) |
| Needs | Fast first screen, a pick with a reason, a one-click "no", no repeated suggestions |
| Frustrations (hypothesised) | Re-checking "have I seen this?", lists that ignore a mood, scores that look precise but mean little |
| Quote (illustrative, not real) | "Just tell me what to put on tonight, and don't show me what I have already watched." |

### P2. "Curious Tuner" (SIMULATED hypothesis, secondary)

| Field | Content |
|---|---|
| Who | A fellow Trakt power user who can run a Python script (PRD hypothesis H1) |
| Goal | Understand and steer the model: vibe, memory, chips, Insights |
| Behaviours (assumed) | Opens Insights, moves the memory slider, reads the quality card, tries chips |
| Needs | Plain-language explanations of metrics; evidence that tuning changes results |
| Frustrations (hypothesised) | Terms such as AUC and "Beats the crowd?" without a lay example; a slider that changes rows with no visible before and after |
| Evidence status | None. Assumption only |

### P3. "Light User" (SIMULATED hypothesis, secondary)

| Field | Content |
|---|---|
| Who | A Trakt user with under 100 ratings (PRD hypothesis H2) |
| Goal | A useful list on day one |
| Behaviours (assumed) | Connects, scans the hero, may never open Insights |
| Needs | Rows that are not empty, honest messaging when the model has too little data |
| Frustrations (hypothesised) | Rows hidden silently when under 4 titles; "Rate at least 100 titles" only found on Insights |
| Evidence status | None. The code does show rows need at least 4 titles and the quality card needs 100 ratings (PRD 5.2, 5.8) |

Out of scope for v1 per the PRD: a household co-viewer and a non-technical user (H3, H4). The app has no sharing and requires
a terminal.

---

## 2. Journey maps

Each step lists the user goal, what the UI shows (from the code), friction, and emotion (hypothesis). Friction items carry a
reference (F1, F2, ...) used in sections 3 to 5.

### J1. First run and connecting Trakt

Persona: P1 for the real flow; P2 and P3 only if they set it up themselves.

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. Create a Trakt app and `.env` | Get a client id | Nothing in the product. README only (`README.md` setup steps 1 to 2) | F1: setup is outside the UI. If `TRAKT_CLIENT_ID` is missing, the connect page does not say so (not checked in code; **verify**) | Slightly anxious, technical chore |
| 2. Start the server, open localhost | See the app | Header with logo and Shows/Movies toggle; main area "Find what to watch next", a one-sentence promise, a primary **Connect Trakt** button (`index.html` connect section) | Clear. The `x-cloak` and `auth === null` period shows nothing until `/api/status` returns | Curious, mildly hopeful |
| 3. Click Connect | Authorise | Full-page redirect to Trakt (`/login`) | F2: the page does not say that access is read-only or that data stays local, which is the product's main trust claim. It sits in the PRD, not on the connect screen | Cautious about handing over an account |
| 4. Approve on Trakt and return | Land in the app | `/callback` then the For you view | F3: on cancel or failure the server returns the plain text "Login was cancelled or failed." with HTTP 400 (`server.py` line 68). No styling, no retry link, no cause | Confused, stuck on a bare page |
| 5. Wait for first sync | See picks | Skeleton rows and the line "Loading your Trakt history. The first load takes a few seconds, then it stays fast." (`index.html`) | F4: the PRD measures a cold sync at 12 to 15 s, which is more than "a few seconds"; no progress detail, no count | Impatient, wondering if it is hung |
| 6. First view | Judge quality | Hero, tune toolbar, taste summary, rows | F5: a first-time user meets hero, toolbar, taste chips and rows at once with no orientation (**verify** with test T1) | Impressed or overloaded |

### J2. Finding something to watch tonight

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. Open app | See a good candidate fast | Hero: title, match %, year, rating, runtime, up to 4 tags, up to 3 reasons, overview, **Open on Trakt**, Like, Not for me, Already seen. Last view and kind are remembered locally | F6: choosing Shows or Movies depends on remembered state; no "tonight" intent (length, mood, who is watching) beyond vibe | Focused, ready to decide |
| 2. Judge the hero | Decide yes or no | Reasons such as "On your Trakt watchlist" (screenshot 1) and overview | F7: the "70% match" pill looks like a personal probability. The PRD and Insights say the community rating carries most of the weight, so the number is less personal than it looks | Trusting, then possibly misled |
| 3. Scan rows | Compare options | Rows of posters with a ring score, year, rating, one reason line; scroll arrows; row title doubles as a collapse button | F8: many rows (top picks, watchlist, because-you-rated, genre, actor, subgenre, trending, anticipated, theaters, gems) with no way to jump or see the list of rows; long page | Browsing pleasure, or paralysis |
| 4. Open a candidate | See more | Poster, title and "Open on Trakt" open a new tab on Trakt (`target="_blank"`) | F9: details live outside the app. The hover tooltip (`title` on the poster) holds the overview and is not available by touch or keyboard | Good enough, small detour |
| 5. Reject or skip | Narrow the field | Hover or focus overlay with three icon buttons (`.overlay`, shown on `:hover` and `:focus-within`) | F10: icon-only actions are hidden until hover on desktop; "Like" has no visible label until `title` tooltip appears | Slightly uncertain about what each icon does |
| 6. Commit | Start watching | Leaves the app | F11: no "I picked this" signal, so the product cannot know the pick worked (PRD 7.2 notes this) | Done, satisfied |

### J3. Tuning taste: vibe, memory, chips

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. Find the tune controls | Change the mood | Toolbar under the hero: vibe search box with placeholder "Set a vibe: slow-burn, witty, heist, cozy…", Taste memory slider, Compact, Collapse all, chips row (screenshot 2) | F12: the vibe box uses a search icon and is next to a header search that has the same icon and a similar placeholder, so two "search" boxes compete | Slight confusion about which is which |
| 2. Type a vibe | Steer | After 400 ms rows reload; a vibe row appears only when set; reasons say "Vibe match N%" | F13: no loading cue near the box other than rows dimming (`.stale`); results appear above or between existing rows, so the user may not see what changed | Curious, then unsure whether it worked |
| 3. Toggle chips | Add genre/tag filters | Pill buttons in a horizontal scroller, `aria-pressed` | F14: chips scroll sideways with no visible count or "N selected"; the cap is 10 (PRD) and is not shown; no "clear all" control (the Recom logo clears them as a side effect) | Playful, then stuck if many are on |
| 4. Move Taste memory | Decide how far back taste counts | Five stops: 1 month, 3 months, 1 year, 3 years, Lifetime; hint "A rating from 1 year ago counts half as much as one from today." (screenshot 2) | F15: "Taste memory" and "half as much" are accurate but abstract; changes apply on release and rows reload with no before/after comparison, so the user cannot see what the slider did | Experimental, uncertain of effect |
| 5. Switch Shows/Movies | Change media | Vibe and chips reset silently (`setKind`) | F16: reset is not announced; the user may think their tuning was lost or ignored | Mild annoyance |
| 6. Reset | Start over | Click the Recom logo (clears vibe, chips, search, scrolls to top and reloads) | F17: reset is hidden behind the logo; the toolbar has no "Reset" button | Searching for an exit |

### J4. Giving feedback and undoing it

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. React to a title | Say "no" or "yes" | Hero buttons with labels; tile overlay with icons. Not for me and Already seen remove the title from every row at once; Like marks it with a badge | F18: Not for me and Already seen both remove the card and both go to the same Hidden list; the difference matters for scoring (dislike affects neighbours) but the UI does not say so | Satisfied by speed, unsure what "Not for me" teaches |
| 2. See confirmation | Know it worked | Toast at the bottom: "Hidden: Title" with **Undo**, visible 6 s (`say`, 6000 ms) | F19: 6 s is short for a user who looks away; the toast is `aria-live="polite"` and has no pause on hover or focus (**verify**) | Relieved, then pressured by the timer |
| 3. See the effect | Trust that feedback changes scoring | About 700 ms later the rows reload and titles can move or vanish | F20: rows reorder under the pointer without explanation; "titles with similar tags move" (PRD) is not shown to the user | Surprised if a nearby card jumps |
| 4. Undo | Reverse a mistake | Undo button in the toast, or **Restore** in the Hidden dialog opened from the eye-off button (shows a count; disabled when empty) | F21: after 6 s the only route is the eye-off button in the header; Like has no equivalent list, so a liked title is only undone by finding the card again or pressing Like a second time | Anxious if the toast is missed |
| 5. Review hidden | Audit | Dialog: title, reason ("Already seen" or "Not for me"), Restore; Close | F22: the button is disabled with no tooltip when empty, so the user may not know what it is for; no way to see or undo Likes | Neutral |

### J5. Understanding why a title was recommended

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. Look at a tile | Know why | One reason line under the title (`it.why[0]`); hero shows up to 3 reasons; the overlay repeats the first reason on hover (hidden on touch devices per `@media (hover: none)`) | F23: only the first reason is shown on tiles; reasons are short fragments ("Fits your taste for epic & hand-drawn-animation", screenshot 1), not explained | Mostly reassured |
| 2. Interpret the score | Understand the ring | Ring with a number; `aria-label` "N% match" | F7 again: no legend, no hover that says what the number is. Search shows "N% fit", a different number for the same idea (PRD Q4, Q5) | Possible distrust if the same title shows two values |
| 3. Learn about the model | Check if it knows me | Insights tab: radar, niches, actors, "How well the model knows you", Recommendation health, Data freshness | F24: jargon (AUC, "Blend, AUC", "Beats the crowd?" holding a correlation) and a 0.5 to 1.0 scale; the card states plainly that the crowd rating carries weight, which is honest but undercuts the match percent on For you | Intrigued, then deflated or confused |
| 4. Return to picks | Act | Switch back with the For you tab | None noted | Neutral |

### J6. Using search

| Step | User goal | What the UI shows | Friction | Emotion (hypothesis) |
|---|---|---|---|---|
| 1. Focus the box | Check a title | Header search with a `/` hint; pressing `/` outside a field focuses it | F25: the box is global to shows and movies and ignores the Shows/Movies toggle (`/api/search` result badges say Show or Movie) | Efficient |
| 2. Type 2+ characters | See matches | Debounced 250 ms; "Searching Trakt…"; up to 8 results with poster, type badge, year, rating, and either **Watched** or "N% fit" | F26: a network call to Trakt; no latency target; the dropdown disappears on outside click, and Escape also blurs the input | Quick, then waiting if Trakt is slow |
| 3. Choose a result | Decide | Arrow keys and Enter, or click; opens Trakt in a new tab | F27: the first result is pre-selected (`sIdx = 0`), so pressing Enter right after typing opens that title in a new tab without a visible selection step; there is no way to Like, hide or mark seen from a result | Surprised by a new tab |
| 4. No result | Recover | "No titles match <query>. Try a different spelling." | None noted. On a Trakt failure a toast shows "Search failed: ..." | Mildly annoyed |
| 5. Narrow layout | Use on a small window | At the narrow width in screenshot 1 the placeholder is clipped ("Search shows and m") and the "For you" tab wraps onto two lines | F28: header crowding at about 560 px width; mobile is not a v1 target per the PRD, but narrow desktop windows are likely (**verify**) | Cramped |

---

## 3. Heuristic evaluation (Nielsen's 10)

Severity scale (Nielsen): 0 not a problem, 1 cosmetic, 2 minor, 3 major, 4 catastrophe. Findings are from code and screenshots;
none is a reproduced run. "(verify)" means a browser or test session is needed.

| # | Heuristic | Finding and evidence | Sev |
|---|---|---|---|
| 1 | Visibility of system status | Good: rows dim while loading (`.stale`), refresh icon spins (`loading || loadingInsights`), skeleton rows, "Live" badge and per-tier ages on Insights. Gaps: (a) the cold sync is 12 to 15 s per the PRD but the skeleton text says "a few seconds"; (b) For you shows no "data last updated" stamp, so the user cannot tell how fresh the picks are without opening Insights; (c) vibe, chip and memory changes give no local progress cue (F13, F15) | 2 |
| 2 | Match between system and real world | The product speaks in viewer terms in most places ("Not for me", "Already seen", "Vibe", "In theaters"). Gaps: "Taste memory" with a half-life hint is abstract; "% match" reads like personal probability; Insights uses AUC, "Blend, AUC", and a "Beats the crowd?" column that holds a correlation. One hypothesised remedy is to rename and add a one-line example | 3 |
| 3 | User control and freedom | Strong: optimistic feedback with a 6 s Undo toast, Hidden list with Restore, Like toggles, a rollback if a save fails. Gaps: Undo expires in 6 s with no pause; no Likes list; no toolbar Reset (only the logo clears vibe, chips and search); switching Shows/Movies silently resets vibe and chips (F16, F17, F19, F21) | 2 |
| 4 | Consistency and standards | Good: icon set, button styles, themes, tabs via `role="tablist"`. Gaps: two search boxes with the same icon and similar placeholders (F12); two scores for one idea, "match" on rows and "fit" in search (F7, PRD Q5); "Not for me" and "Already seen" look different but share one Hidden list (F18); the toggle button label flips between "Compact" and "Comfortable", naming the target state rather than the current one, which some users read as the current state | 3 |
| 5 | Error prevention | Good: debounce, input caps, per-kind rollback, Undo, `inert` on collapsed content. Gaps: Enter on a pre-selected first search result opens a tab without a visible choice (F27); "Not for me" and "Already seen" sit next to Like with identical styling in the hero, so a mis-click on the hero removes the top pick and shifts the layout (the hero's content is replaced when the row is rebuilt) (**verify**) | 2 |
| 6 | Recognition rather than recall | Good: reasons on every card, visible chips, placeholder text with examples, `/` hint on the search. Gaps: icon-only actions are hidden until hover or focus on desktop (F10); the user must remember that the logo resets filters (F17); the user must remember what a hidden title was (the Hidden dialog helps, but only by name) | 2 |
| 7 | Flexibility and efficiency of use | Good: `/` shortcut, arrow keys and Enter in search, compact density, collapse all, remembered view, kind and memory, row scroll buttons. Gaps: no keyboard shortcuts for hero actions or for moving between rows (**verify** keyboard-only pass); no way to jump to a row; no saved vibes | 1 |
| 8 | Aesthetic and minimalist design | Strong hero and clean cards (screenshots 1 and 2). Gaps: For you stacks hero, toolbar, taste summary and 5 to 12 rows before the user reaches the lower rows; the toolbar holds vibe, memory, density, collapse-all, chips and a hint line (screenshot 2); Insights has nine cards, several of them (Decades, Languages, Activity) not tied to any action. The radar leaves unused space below it (screenshot 3) | 2 |
| 9 | Help users recognise, diagnose, recover from errors | Good: alert banner with **Try again**; a 401 returns to the connect screen; search errors give a toast. Gaps: the OAuth failure page is bare text "Login was cancelled or failed." with no link back (F3, `server.py` line 68); HTTP failures surface as "Trakt returned 502" (`server.py` line 87) and the UI message "Check your connection" is misleading for a localhost app; a missing `.env` client id has no on-screen guidance (F1, verify) | 3 |
| 10 | Help and documentation | Good: hint under the slider, Insights explains the holdout and 0.5 versus 1.0 in plain words, empty states give next steps. Gaps: no in-app explanation of what the match ring means, what Like does to ranking, or what "Not for me" teaches; setup help is only in `README.md`; no "How it works" (a short one would also fix F7 and F18) | 2 |

### Accessibility notes (outside Nielsen, from the code)

Evidence for good practice: skip link, `aria-expanded` and `inert` on collapsibles, combobox with `aria-activedescendant`,
`role="status"` on the toast, `role="alert"` on errors, `aria-label` on icon buttons, native `dialog`, and a
`prefers-reduced-motion` block exists in `style.css` (line 377), which corrects the PRD's assumption that motion is unhandled
(the content of that block was not checked). To verify: colour contrast in light theme for muted chips and grey placeholder text
(screenshot 2 shows light grey chip text on a grey fill), contrast of white glass buttons on bright fanart, focus order across
the tile overlay, the toast's 6 s lifetime against WCAG timing guidance, and a screen-reader pass of the SVG radar and charts.

---

## 4. Top usability risks

Ranked by expected harm to the owner's main job (pick a title quickly and trust it). Each ties to heuristics and evidence.

| Rank | Risk | Why it matters | Evidence | Sev |
|---|---|---|---|---|
| 1 | The match percentage over-promises personalisation | The product's trust rests on honest signals; consensus drives most of the score (AUC 0.96 to 0.99 for community rating alone, PRD). A precise-looking "70% match" invites distrust once the user reads Insights | Hero pill and tile ring; Insights verdict text; PRD R2, Q1, Q5 | 3 |
| 2 | Feedback semantics are opaque and rows move after the click | Users cannot tell what Like, Not for me and Already seen teach, and rows reshuffle 700 ms later without explanation | `react()` in `app.js`; F18, F20 | 3 |
| 3 | Dead-end and unclear first-run states | OAuth failure is bare text; missing client id guidance is absent; cold sync of 12 to 15 s is described as "a few seconds" | `server.py` line 68; skeleton copy; PRD 6.1 | 3 |
| 4 | Jargon in Insights (AUC, blend, "Beats the crowd?") | Curious users (P2) will not act on numbers they cannot read; light users will be told to rate 100 titles with no context | Quality card in `index.html` | 2 |
| 5 | Hidden desktop actions and icon-only controls | Core actions appear only on hover or focus, and have no text label | `.overlay` rules; F10 | 2 |
| 6 | Tuning controls give no visible cause and effect | Vibe, chips and memory reload everything with no before/after or "N changes" cue; resets are hidden or silent | F13 to F17 | 2 |
| 7 | Search and vibe look alike; search ignores the Shows/Movies toggle | Wrong box, wrong scope | F12, F25 | 2 |
| 8 | Undo window is short and Likes are not reviewable | Mistakes made while distracted are hard to reverse; no audit for positives | `say()` 6000 ms; F21, F22 | 2 |
| 9 | Narrow window header crowding | Search placeholder clipped; tabs wrap (screenshot 1) | F28 | 1 |
| 10 | Third-party font and CDN dependencies | Offline or blocked networks break rendering; also a privacy statement mismatch (PRD 6.2, R9) | `index.html` head | 1 |

Assumption behind the ranking: the owner uses a desktop browser and mostly uses For you. If real use is mostly Insights, risk
4 moves up.

---

## 5. Usability test script (5 tasks)

Method (proposed, nothing has been run): moderated think-aloud sessions, 30 to 40 minutes each. Because the product has one
real user, run the first session with the owner and, if more people are wanted, recruit 3 to 5 Trakt users who have at least 100
ratings and can reach a clean run of the app (a separate local install per person, so no account data is shared; this
requires each tester to set up their own Trakt app, which is itself a finding). Treat any result from 1 to 5 participants as
qualitative. Do not report percentages as if they generalise. Record: time on task, path, errors, quotes, and the post-task
single ease question (1 to 7). After all tasks: System Usability Scale (SUS).

Pre-session: fresh clone, `.env` set up, app running, browser window at least 1280 px wide, dark theme default. Moderator notes
the moment of the first click on each task. Do not explain features beforehand.

| # | Task (give as a scenario) | Success criteria | What to observe |
|---|---|---|---|
| T1 | **First run.** "You have just installed this. Connect it to your Trakt account and tell me the first show it suggests." (Cover the cancel path in a second pass: ask the tester to click Cancel at the Trakt page, then recover.) | Connects without moderator help; names the hero title within 60 s of the redirect; recovers from the cancelled flow (finds Connect again) | Where they stop; reaction to the skeleton text and wait (12 to 15 s expected); whether they notice read-only or privacy; reaction to the bare "Login was cancelled or failed." page; whether they ask what the match percent is. Expect F1 to F5 to show here |
| T2 | **Tonight.** "It is Friday evening and you want a show for about an hour. Choose one you would actually watch and tell me why you picked it." | Picks a title from rows or hero within 3 minutes; states a reason that matches the card's reason or their own; does not choose a title they have already watched (invariant check by the moderator against Trakt) | Hero versus rows; whether they use the vibe box; row scroll behaviour; how they read the ring score; whether they trust "70% match"; do they open a title on Trakt in a new tab and come back; reaction to a hover-only overlay |
| T3 | **Tune.** "You are in the mood for something cosy and funny. Change the page so it shows more of that, then tell me whether it worked. Then make it count only your last 3 months of ratings." | Sets a vibe or chips and finds the vibe row; moves memory to 3 months; says what changed on the page in their own words; can clear the filters (via logo or by toggling each chip) | Which control they try first; whether they confuse the vibe box with the header search; whether they see the vibe row; do they understand "Taste memory" and the half-life hint; whether they can reset; surprise when switching Shows/Movies clears the vibe. Measures F12 to F17 |
| T4 | **Feedback and undo.** "This pick is not for you. Remove it. Now you realise you did like it; bring it back. Then mark one title you have already seen." | Uses Not for me on a title; finds the Undo toast or the Hidden dialog within 30 s; restores it; hides a seen title with Already seen; says what each button teaches the system | Whether they find the overlay icons on tiles; time to Undo against the 6 s toast; do they discover the eye-off button; do they notice rows moving after 700 ms; do they expect a Likes list; whether they can say how Not for me differs from Already seen. Measures F18 to F22 |
| T5 | **Why and search.** "Pick any title from the list and tell me why the app suggested it. Then check whether a title you have heard of, [moderator picks one the participant has watched and one they have not], is something you have seen and whether it would suit you. Finally open Insights and tell me how well the app knows you." | Explains a reason in their own words; correctly says Watched or fit for both titles; locates Insights and summarises the quality card (crowd versus own taste) within 2 minutes | Whether they use the dropdown or the For you page; what Enter does when the first result is highlighted; do they notice the "Watched" badge; do they understand "N% fit" versus "N% match"; their reading of AUC and "Beats the crowd?"; whether the Insights verdict changes how they see the match percent. Measures F7, F23 to F27 |

Post-test prompts: "What would you change first?", "What does the percentage mean to you?", "What did Like do?", "Would you
use this weekly?". Write findings as observed behaviour with quotes, and label them as such.

Decision rules (proposed): any task where the participant cannot complete it unaided without a workaround counts as a severity 3
finding to fix before release; any task where they completed it but expressed distrust of the match score is logged against
risk 1.

---

## 6. Recommended next steps (for the Product Manager and Design)

1. Add an on-screen "How it works" and an explanation for the match ring (fixes F7 and F18), and consider a label such as
   "Crowd and taste" next to the score. Reconcile "match" and "fit" (PRD Q5).
2. Replace the bare OAuth failure text with a styled page that names the cause and links back (F3); check the missing-client-id
   case (F1).
3. Make the Undo toast pause on hover or focus and last longer; add a Likes list or a combined "Your feedback" dialog (F19,
   F21, F22).
4. Add a toolbar **Reset** control, a "N selected" count on chips, and announce the reset on kind switch (F14, F16, F17).
5. Make the vibe box visually distinct from the header search (F12) and let search respect or at least label the Shows/Movies
   scope (F25).
6. Reword Insights jargon with a one-line example, and show a "data last updated" stamp on For you (heuristics 1 and 2).
7. Run the five-task test above with the owner, then with 3 to 5 volunteers if wanted, before changing the match score.

Not recommended without evidence: adding more rows or widgets. The measured weakness is explanation and control, not
quantity.
