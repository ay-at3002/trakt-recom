# Second review work order: Frontend team

**You own ONLY these files:** static/index.html, static/app.js, static/charts.js, static/directives.js. Never edit any other file.
SHARED findings touch files owned by another team as well: do only the part in YOUR files.
These came from cross-team peer reviewers, a security re-audit, an accessibility audit and a QA gap analysis. Verify each claim by reading the code before changing it; reject wrong ones with evidence.
Required: every HIGH and MED. LOW only where cheap.

Counts: 1 high, 11 med, 9 low.

## W3-AA-1 [HIGH] (Accessibility auditor)
- File: static/app.js line 49-56
- Problem: The bare "/" shortcut still fails WCAG 2.1.4 (Level A). The keydown handler only guards modifiers, inputs and open dialogs. There is no way to turn it off, no remap, and it is not limited to a focused component. The work order asked for a setting or an Alt+/ combo, and neither was done. The hint `kbd` is aria-hidden, so there is no aria-keyshortcuts either. Speech-input and single-key-collision users cannot opt out.
- Fix: Require a modifier (for example `e.altKey && e.key === '/'`, and drop the early return on altKey), or add a 'Keyboard shortcuts' toggle persisted via store() and checked in the handler. Add `aria-keyshortcuts` to the search input.

## W3-AA-2 [MED] (Accessibility auditor)
- File: static/index.html line 73-82
- Problem: The search combobox never closes when focus leaves it by keyboard. Only `@click.outside`, Escape and selection set sOpen=false. After Tab or Shift+Tab, the listbox stays open over the page and aria-expanded stays true on an input that no longer has focus, so the live region keeps announcing. Focus then also re-opens it via `@focus`.
- Fix: On the `.tsearch` wrapper add `@focusout="$nextTick(() => { if (!$el.contains(document.activeElement)) sOpen = false })"`. Optionally also close on Tab in the input keydown handler.

## W3-AA-4 [MED] (Accessibility auditor)
- File: static/index.html line 271-273
- Problem: The tile action buttons have identical accessible names on every tile: `aria-label="Like"`, `"Not for me"` and `"Already seen"`. The `<article>` has no name, and in DOM order the buttons come before the title link. In a button list or focus mode, a screen-reader user hears `Like, toggle button` with no title (2.4.6, 4.1.2).
- Fix: Add the title to each name: `:aria-label="`Like ${it.title}`"`, `:aria-label="`Hide ${it.title}, not for me`"`, `:aria-label="`Mark ${it.title} as already seen`"`. Give the article `:aria-labelledby` pointing at its title h3.

## W3-AA-5 [MED] (Accessibility auditor)
- File: static/app.js line 264-286
- Problem: Keyboard flow after hiding a title is broken. react('dislike' or 'seen') removes the tile that holds focus, with no focus management, so the focus position is lost (2.4.3). The Undo button lives in the toast at the very end of the DOM and auto-dismisses after 10s. Keyboard users cannot reach it in time (2.1.1, 2.2.1). The pause on `focusin` only helps once focus is already inside the toast.
- Fix: After a hide, `$nextTick` focus the next tile's first overlay button, or the row's track if none is left. Do not auto-dismiss a toast that has Undo when the last input was keyboard, or add a documented key such as Alt+Z for undo. The Hidden dialog remains the fallback.

## W3-AA-6 [MED] (Accessibility auditor)
- File: static/index.html line 467-478
- Problem: The Restore flow in the hidden-titles dialog has two gaps. First, clicking Restore removes the focused button and no focus is moved, so a keyboard user loses their place inside the modal. Second, success gives no announcement. restore() calls say() only on failure, and the permanent status region sits outside the dialog, which is inert while the modal is open, so it would not be announced anyway. Screen-reader users hear nothing when a title is restored.
- Fix: Add `<p class="sr-only" role="status" x-text="dlgMsg">` inside the dialog and set it to `Restored ${h.title}` on success. After removal, `$nextTick` focus the next Restore button, or Close if none is left.

## W3-AA-7 [MED] (Accessibility auditor)
- File: static/index.html line 179-181
- Problem: The hero toggle's accessible name flips between `Hide` and `Show top pick` while aria-expanded also flips. A screen reader announces `Show top pick, collapsed`, so the state is signalled twice and conflicts. `Hide` names no object. There is no aria-controls.
- Fix: Keep one constant name, for example visible and accessible text `Top pick` with the chevron, and let aria-expanded carry the state. Add `aria-controls` pointing at an id on the collapsible. Do not use aria-label to override differing visible text (2.5.3).

## W3-DL-1 [MED] (Design lead reviews Frontend)
- File: static/index.html line 260-280
- Problem: Tile action buttons are named only 'Like', 'Not for me', 'Already seen'. The <article> has no accessible name, and the overlay buttons sit before the title heading in DOM order. A screen-reader or keyboard user tabbing a row hears the same three names 20 times with no idea which title they act on. The title only appears afterwards in the toast ('Liked: X').
- Fix: Name the buttons with the title: :aria-label="`Like ${it.title}`", `Not for me: ${it.title}`, `Mark ${it.title} as seen`. Alternatively set aria-labelledby on the <article> pointing at the h3 and keep the short names.

## W3-DL-2 [MED] (Design lead reviews Frontend)
- File: static/app.js line 126-135, 284-285
- Problem: react() never updates this.cache, and the 700 ms rescore timer calls this.load({quiet:true}) with the current this.kind, not the kind captured at react time. If the user hides a title and switches Shows/Movies within 700 ms, the old kind's cache keeps the hidden title. Switching back runs apply(this.cache[kind]) and flashes that title (and a stale hidden list) until the fresh non-quiet load returns. That is a transient breach of the D5 'never recommend a hidden title' promise, and the extra quiet load hits the wrong kind.
- Fix: In react() call removeEverywhere on the cached response too (or drop this.cache[kind] when feedback is sent). Capture kind and have the timer do `if (this.kind === kind) this.load({quiet:true}); else delete this.cache[kind];`.

## W3-DL-3 [MED] (Design lead reviews Frontend)
- File: static/app.js line 203-219
- Problem: loadInsights() never clears this.error. If it fails, the 'Something didn't load' banner appears. Clicking Try again in the 'Insights didn't load' empty state calls loadInsights() alone; on success the cards render but the red error banner stays until some other load() runs.
- Fix: Set this.error = '' at the start of loadInsights() (or after the successful assignment), as load() does.

## W3-DL-4 [MED] (Design lead reviews Frontend)
- File: static/index.html line 72-83, 296-306 (react/undo flow in app.js 264-293)
- Problem: Keyboard flow for hide and undo is incoherent. After Dislike or Seen the focused button is removed and no focus target is set. Undo lives in a fixed toast at the very end of the DOM, so a keyboard user cannot reach it within the 10 s window (focus pause only helps once focus is already inside the toast). The announcement does not say undo is available, and a successful undo or restore is silent because the toast is cleared and the live region emptied.
- Fix: After a hide, move focus to the next tile's title link or the row's collapse button. Add an announced hint ('Press U to undo') with a keyboard shortcut, or make the toast reachable. On undo success call say('Restored: X') without an undo action.

## W3-FL-2 [MED] SHARED (Frontend lead reviews Backend)
- File: static/app.js (frontend) / engine.py search() line app.js:228
- Problem: The backend added a halflife param to /api/search so 'fit' matches the rows (D14, W1-BA-7), but app.js still calls '/api/search?q=...' without halflife. The server defaults to 365, so the dropdown 'fit' ignores the user's memory slider and still disagrees with the row scores.
- Fix: Frontend: append `&halflife=` + MEMORY_DAYS[this.memoryIdx] in search(). Backend needs nothing further. Add a server test that halflife is honoured and that a non-numeric value gives 400, which the UI will show via say().

## W3-QL-9 [MED] (QA lead)
- File: static/app.js:12,317-363,146-169,255-290; static/charts.js:3-65
- Problem: No frontend tests exist (no package.json, no JS test file, nothing in tests/). Pure logic that could be unit-tested in Node (stub `document`/`matchMedia`/`localStorage` and load app.js with vm) is untested. In app.js: listOf, barPct, fmt, dur, ago, freshPct, nextRefresh, langParts, histLabel, cloudWeight, tasteSentence, crowdText, crowdPos, qualityBars, qualityVerdict, allCollapsed/collapseAll, visibleItems, removeEverywhere, apply (the row/item identity-merge diff), react (optimistic update, snapshot rollback and undo, including the hero-removal case), undo, restore, sMove (wrap-around), sGo (stale-query guard), send (body shape), stored/store (try/catch fallbacks). In charts.js: esc, radar (n<3 -> empty, all-negative affinity, max=0.01 floor), donut (empty total, more than 5 parts and palette wrap), ring (null vs 0, clamp, aria-label vs visible text) and activity (<2 months -> empty, duplicated gradient ids gw/gr if rendered twice, month.slice on a malformed month).
- Fix: Add tests/js/app.test.mjs run with `node --test` (no dependencies), loading the file via vm.runInNewContext with stubs. Concrete cases: esc('<img onerror="x">&') has no raw < > " '; radar([{tag:'<b>',affinity:1},...3 items]) aria-label and <title> contain '&lt;b&gt;' and no '<b>'; radar of 2 items === ''; donut([]) === ''; ring(null,'x') contains '–' and aria 'x: 0%'; ring(2,'x') clamps to 100; activity([{month:'2025-01',watched:0,rated:0}]) === ''; dur(3599)==='60 min' (rounding edge) and dur(3600)==='1 h'; crowdPos clamps to [4,96] for crowd_gap ±99 and null; qualityBars with curves lacking q.profile_target key throws TypeError (guard it) and with [] returns []; langParts of 7 languages returns 5 parts with 'Other' count summed; react() with a stubbed failing send restores rows to the snapshot, hidden to hiddenBefore and it.feedback to previous; react('dislike') on the hero removes it from every row; apply() keeps object identity for unchanged items and replaces row.items when membership changes.

## W3-AA-11 [LOW] (Accessibility auditor)
- File: static/index.html line 278
- Problem: Ratings and shortcuts lack text alternatives. The tile and hero rating is `<span>year</span><span class="rate">[aria-hidden star] 8.1</span>`, read as `2019 8.1` with no meaning. Search results use a literal `★ 8.1`, read as `black star`. The `/` hint is aria-hidden. Neither a hero nor a tile rating is labelled (1.3.1).
- Fix: Add `<span class="sr-only">Rating </span>` before the value in the tile, hero and search result. Wrap the `★` glyph in aria-hidden.

## W3-DL-10 [LOW] (Design lead reviews Frontend)
- File: static/app.js line 295-306
- Problem: Hidden dialog: restoring an item removes the focused Restore button, so focus drops to the dialog root and the user loses their place in the list. A successful restore is silent. Restoring the last item closes the dialog and calls $refs.search.focus(), whose @focus handler can reopen a stale dropdown if the search box still holds text.
- Fix: After a restore, focus the next Restore button (or the Close button) in $nextTick. Announce 'Restored: X' via a role=status inside the dialog. On the last restore let the dialog return focus naturally instead of forcing the search box.

## W3-DL-11 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 144-182
- Problem: Collapsing the hero hides the top pick with no substitute: visibleItems() still drops items[0] from the 'top' row whenever a hero exists, and the collapsed hero is inert. The best recommendation becomes unreachable until the hero is re-expanded, and 'Collapse all' does this to everyone by default.
- Fix: Make visibleItems() skip the first item only when !isCollapsed('hero'), so the title returns to the carousel while the hero is collapsed.

## W3-DL-12 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 348-353, 453
- Problem: Duplicate or ambiguous labelling in Insights. The crowd meter has role=img with the same aria-label as the adjacent <p>, so the sentence is read twice. The freshness ring is labelled '<tier>: N%' where N is the fraction of the TTL elapsed (age), so a screen reader hears a bare percentage with no meaning.
- Fix: Make the meter aria-hidden (the paragraph carries the text). Pass a descriptive label to Charts.ring for freshness, e.g. `${t.name}: ${pct}% of refresh interval used`, or mark those rings aria-hidden because the adjacent text already states the fetch time.

## W3-DL-5 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 186-188
- Problem: The density button combines aria-pressed with a label that flips between 'Compact' and 'Comfortable'. When compact is active it reads 'Comfortable, toggle button, pressed', which says the opposite of what the button does and is ambiguous. The hero toggle has the same pattern (static aria-expanded plus a label that flips 'Hide'/'Show top pick', where 'Hide' has no object).
- Fix: Use a fixed label ('Compact layout') with aria-pressed, and let the icon and title change. For the hero use a fixed name such as 'Top pick' with aria-expanded and add aria-controls to the .collapsible.

## W3-DL-6 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 83-101
- Problem: Search status copy is wrong in two cases. (1) After a no-results query, sOpen stays true, so while the next query is debounced (250 ms, sLoading false, sRes empty) the dropdown and the live region show 'No titles match <new query>' before any request has run. (2) On a fetch error search() sets sRes=[] and sOpen=true, so a network failure is shown as 'No titles match … Try a different spelling'.
- Fix: Track a 'searched' query (sResQ === sq.trim()) and show/announce the no-match text only when it matches; add an sError flag that renders 'Search failed' in the dropdown and status.

## W3-DL-7 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 73-101
- Problem: Combobox details. The dropdown closes only via click.outside and Escape, so Tabbing to the next header control leaves the listbox covering it. Each role=option wraps a focusable-looking <a> (tabindex -1), which is nested interactive content inside an option that assistive tech treats as presentational.
- Fix: Add @focusout on .tsearch (close if relatedTarget is outside it) or @keydown.tab="sOpen=false". Render the option as plain content, with sGo()/click handling navigation (window.open), instead of an inner anchor.

## W3-DL-9 [LOW] (Design lead reviews Frontend)
- File: static/index.html line 106
- Problem: At 820 px and below the 'Your Trakt profile' text is display:none and the link shows a play-triangle glyph. Its only accessible name is the title attribute (weakly exposed, no touch tooltip), and the play icon implies media playback rather than a profile.
- Fix: Keep a visually-hidden label (class sr-only) alongside the icon, or add aria-label, and use a user or external-link icon.

## W3-SR-9 [LOW] (Security re-auditor)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/static/index.html line 14-23
- Problem: The inline bootstrap script builds the request as "kind=" + kind from localStorage without encoding. Only same-origin script can write that value, so this is self-injection, not cross-site. A tampered value can only smuggle extra query parameters; the server validates kind and returns 400.
- Fix: Whitelist kind against ['shows','movies'] and wrap it in encodeURIComponent.
