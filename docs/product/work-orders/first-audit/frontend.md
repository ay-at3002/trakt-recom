# First audit work order: Frontend team

**You own ONLY these files:** static/index.html, static/app.js, static/charts.js, static/directives.js. Never edit any other file.
Findings marked SHARED touch files owned by another team as well: do only the part that lives in YOUR files and leave the rest to the other team (their order lists the same finding).
Each item below came from an independent specialist reviewer and was triaged by the CPTO: verify by reading the code before changing it; if a finding is wrong or already fixed, say so in your report instead of changing anything.

Counts: 8 high, 20 med, 13 low.

## W1-AR-1 [HIGH]  (Accessibility reviewer)
- File: static/charts.js; static/index.html:337-342 line charts.js:24,39,60; index.html:337
- Problem: Charts expose no data to assistive tech (WCAG 1.1.1). Radar, donut and activity are role=img with a generic label ('Activity chart', 'Language split'), and their per-point values live only in <title> tooltips inside the img, which are presentational. The rating histogram is role=img with a static label, so its numbers (.hist-n, .hist-x, avg) are hidden from AT.
- Fix: Build the label from the data. Radar: aria-label="Strongest genres: Drama 0.82, Thriller 0.74, ...". Donut: "Languages: EN 120, FR 8, ...". Activity: put a visually hidden <table class=sr-only> (month, watched, rated) next to the svg and mark the svg aria-hidden=true. Histogram: drop role=img and aria-label from .hist, or set aria-label="Ratings 1 to 10: 1:0, 2:1, ... average 7.4" built from rating_hist.

## W1-AR-4 [HIGH] SHARED  (Accessibility reviewer)
- File: static/index.html:454-458; static/app.js:248-252; static/style.css:335-336 line index.html:454
- Problem: The toast live region is toggled with x-show (display:none to block) in the same tick as its text, so the container is not in the accessibility tree before the content changes. NVDA and JAWS commonly drop the announcement, so feedback ('Hidden: X', 'Search failed', Undo) is silent for screen-reader users. The toast also auto-dismisses after 6s with no pause on hover or focus (WCAG 2.2.1), which is a real problem because Undo is only offered inside it. The Undo button colour is #ed1c24 on #fff in dark theme (4.38:1) and on #17171a in light theme (4.08:1).
- Fix: Render a permanent <div class="toast-live sr-only" role="status" aria-live="polite" aria-atomic="true" x-text="toast && toast.msg"></div> and keep the visible toast as a separate aria-hidden copy. Alternatively, keep one always-rendered .toast and toggle a class or hidden via CSS, not display:none. In say(): pause the timer on mouseenter and focusin of the toast and extend to 10s or more when undo is set. Add a themed --toast-accent token: #c4141b in dark theme (white toast), #ff5159 in light theme (dark toast), and use it on .toast button.

## W1-FL-1 [HIGH]  (Frontend lead)
- File: static/app.js (nudge) + static/index.html:240-241 line app.js:115-118
- Problem: nudge() uses closest('.row').querySelector('.track'). The first '.track' in each row is the placeholder <div class="track track-ph" x-show="!live">, which precedes the real track. Once the row is live the placeholder is display:none, so scrollBy() on it does nothing and the left/right arrows never scroll the real carousel.
- Fix: Target the real track: ev.currentTarget.closest('.row').querySelector('.track:not(.track-ph)'). Alternatively add x-ref="track" to the real track and use $refs, or drop the 'track' class from the placeholder.

## W1-FL-2 [HIGH] SHARED  (Frontend lead)
- File: static/style.css:113,137,144 + static/index.html:129-166 line style.css:137
- Problem: When the hero is collapsed, .collapsible.closed gives grid-template-rows:0fr, so .hero-wrap has about zero height. The absolutely positioned .hero-toggle (top:12px, z-index:2, about 34px tall) then overflows onto the toolbar below and covers its top-right area, which holds the Compact and Collapse all buttons.
- Fix: Reserve space for the toggle when collapsed, for example .hero-wrap:has(.collapsible.closed){min-height:46px}. Or make the toggle position:static, right-aligned, when closed, e.g. toggle a 'closed' class on .hero-wrap from isCollapsed('hero').

## W1-FL-3 [HIGH]  (Frontend lead)
- File: static/app.js line 148,166,185
- Problem: The abort guard in the finally blocks is wrong. When request B replaces in-flight A, A's finally checks this.ctrl (now B's controller, not aborted), so it sets loading, loadingInsights or sLoading to false while B is still pending. Effects: the skeleton vanishes and the 'Nothing matches yet' empty state flashes on kind switch with an empty cache, the 'No titles match' message flashes while typing in search, and the refresh spinner stops early.
- Fix: Capture the controller locally in each function, e.g. const ctrl = this.ctrl = new AbortController(). Pass ctrl.signal to fetch and use `finally { if (ctrl === this.ctrl) this.loading = false; }`. Do the same in loadInsights (insCtrl) and search (sCtrl). Also pass ctrl.signal where you currently read this.ctrl.signal.

## W1-PR-2 [HIGH]  (Performance reviewer)
- File: static/app.js:127-150 (apply, load), 229-230 (react), index.html:221 line 121-150,229,221
- Problem: After every like, dislike or seen, `setTimeout(() => this.load(), 700)` refetches and replaces `this.rows` with brand-new objects. The vibe box (400ms debounce) and the chip buttons do the same. Each tile's scope (`it`) gets a new object, so all of its roughly 22 effects re-run. For 100 to 240 mounted tiles that is 2000 to 5000 effect runs, and each `x-text` assigns `textContent`, a DOM mutation. `:style` re-sets the style attribute. Meanwhile `section :class="{stale: loading}"` dims the whole list to opacity .55 and back, repainting every tile and flickering on every like. Estimated impact: a visible 100 to 400 ms main-thread stall plus a flicker after each interaction.
- Fix: In `apply(res)`, merge into the existing row and item objects instead of replacing them. Keep the existing item when the incoming one has the same `id`, and update only fields that changed (`score`, `why`, `feedback`, `rating`). Reuse existing row objects by `row.id`, and assign `row.items` only when the id order differs. Show `.stale` only when `loading` stays true for more than 300 ms: set `this.slow = true` from a `setTimeout` inside `load()` and clear it in `finally`, and bind `:class="{stale: slow}"` on the section. For `react()`, skip the immediate reload; call `load({quiet:true})`, which does not set `loading`.

## W1-PR-3 [HIGH] SHARED  (Performance reviewer)
- File: static/index.html:242 and static/style.css:191,203 line 242 / 191,203
- Problem: After a rescore, `x-for` reorders existing tile nodes by moving them in the DOM. A moved node is removed and re-inserted, and the browser restarts its CSS animations. Moved tiles replay `rise` (opacity and translateY, 640 ms plus `--i`*40 ms delay) and the ring `fill` animation. The ring animates the registered custom property `--p` in a `conic-gradient`. That runs on the main thread and repaints the gradient every frame, and it cannot be composited. Each Like therefore re-flashes many tiles. Estimated impact: dropped frames for about 1 s after every reaction and on the first paint of each row.
- Fix: Make the entrance animation one-shot. Add an `.enter` class only for the first mount of a tile, by setting `x-init="$el.classList.add('enter')"` and removing it on `animationend`. Move the animation rules to `.tile.enter{animation:rise ...}` and `.tile.enter .ring{animation:fill ...}`. Better, drop the `@property` animation and render the ring as an SVG circle with `stroke-dasharray="${score} 100"`, or a static `conic-gradient`, with no animation. In either case cap the animation to tiles currently in view.

## W1-SD-3 [HIGH] SHARED  (Staff designer)
- File: static/index.html (tile img @error) + static/style.css (.noposter) line index.html:246-247
- Problem: When a poster URL 404s, @error only sets display:none on the img. The .noposter fallback is bound to `!it.poster`, which stays false, so the tile shows an empty grey box with no initial and nothing to tell it from a loading state. The hero img has no error handling at all.
- Fix: Change to `@error="it.poster=null"` on the tile img. On the hero img, use `@error="hero.poster=null"`. Also give the noposter a title-initial treatment: `.noposter{background:linear-gradient(160deg,var(--surface-3),var(--surface-2));font-size:var(--t-xl);}`.

## W1-AR-10 [MED] SHARED  (Accessibility reviewer)
- File: static/index.html:241-262; static/style.css:209-211 line index.html:245-260
- Problem: Each tile has 5 tab stops: the poster <a>, 3 overlay buttons, and the title <a>. The poster and title links are redundant (same href), so a row of 20 titles is about 100 stops, with no bypass inside a row. The .track scroller (tabindex=0) has aria-label on a role-less div, which is not exposed, so keyboard and AT users get an unnamed scroll region. .liked-badge has aria-label on a role-less span, which is ignored.
- Fix: Add tabindex="-1" and aria-hidden="true" to a.poster (keep the title link as the single link). Set role="region" on the .track, keeping its aria-label (or role="list" with role="listitem" tiles). Replace the .liked-badge aria-label with a visually hidden text 'Liked' or drop it, since the overlay button's aria-pressed already conveys the state.

## W1-AR-11 [MED] SHARED  (Accessibility reviewer)
- File: static/style.css:59,6; static/index.html:51 line style.css:59
- Problem: The header is position:sticky (z-index 30, about 64px tall, wrapping to taller at narrow widths) and there is no scroll-padding-top. Keyboard focus moving down the page (tile buttons, collapse buttons) can land underneath the bar and be obscured (WCAG 2.2 SC 2.4.11 Focus Not Obscured). The fixed bottom toast with its Undo button can likewise cover the focused element.
- Fix: Add html { scroll-padding-top: 88px; scroll-padding-bottom: 80px; }. Keep the 820px rule where .bar becomes static, and drop the top padding there if you like.

## W1-AR-12 [MED] SHARED  (Accessibility reviewer)
- File: static/style.css:117,132; static/index.html:140-148 line style.css:117
- Problem: The hero copy is white over a user fanart image. The scrim is a left-to-right gradient (.95 at 0, .72 at 42%, .12 at 100%) plus a bottom gradient. At 1100px and below the poster is hidden and .hero-copy spans nearly the full width, so the overview and meta text sit where the scrim is as light as .12-.3 over arbitrary bright artwork. That cannot guarantee 4.5:1 (1.4.3).
- Fix: In the @media (max-width:1100px) block override .hero-scrim to a uniform background: linear-gradient(0deg, rgba(6,6,8,.92), rgba(6,6,8,.72)). Or add .hero-copy { background: rgba(6,6,8,.55); } with padding and a radius.

## W1-AR-13 [MED] SHARED  (Accessibility reviewer)
- File: static/charts.js:4,28-39; static/style.css:292,281 line charts.js:4,35
- Problem: The donut's PALETTE has 5 colours indexed by i % 5. With 6 or more languages, slices and legend swatches repeat colours, so legend-to-slice mapping is ambiguous (color-only, 1.4.1). Non-text contrast is also low: dark c5 #5a5a62 is 2.62:1 on the surface and 2.06:1 on the track, and in light theme c4 #8e8e93 on the --surface-3 track (.qt .base, .hb) is 2.53:1, below 3:1 (1.4.11).
- Fix: Cap the donut at 4 languages plus a grouped 'Other' slice (also in the legend list) so colours never repeat. Raise the chart colours: dark --c5 #8a8a93, light --c4 #767680 (3.48:1 on --surface-3, which clears 3:1). Rely on the legend text counts, which already exist.

## W1-AR-5 [MED] SHARED  (Accessibility reviewer)
- File: static/style.css:84,153; static/index.html:173 line style.css:153
- Problem: The Vibe input has no ::placeholder rule, so it uses the UA default grey (about #757575 in Chrome), which is 4.19:1 on --bg #0e0e10 and 4.19:1 on light --bg #f4f4f6. Both fail the 4.5:1 minimum (1.4.3). The header search placeholder is fine (var(--muted) is 5.75:1 dark and 4.91:1 light on surface-2).
- Fix: Add .vibe input::placeholder { color: var(--muted); opacity: 1; }, which gives 6.9:1 dark and 5.17:1 light on --bg.

## W1-AR-7 [MED]  (Accessibility reviewer)
- File: static/index.html:65-93; static/app.js:188-196,224 line index.html:75-92
- Problem: The search combobox pattern is broken. (1) The <ul role=listbox> contains <li class=sstate> status items that are not options, which is invalid, and 'Searching' and 'No titles match' are never announced because there is no live region. (2) Each option wraps a focusable <a href>, so Tab moves into the links, which defeats aria-activedescendant. (3) sIdx stays >=0 after Esc or close, so aria-activedescendant points at a display:none option. (4) The listbox has no accessible name. (5) Escape runs $el.blur(), which dumps focus to body (2.4.3) instead of just closing the popup.
- Fix: Add tabindex="-1" to a.sitem. Move the .sstate messages outside the listbox into <div role="status" aria-live="polite" class="sr-only"> with result-count text ('5 results' or 'No titles match X'). Add aria-label="Search results" to the listbox. Bind :aria-activedescendant="sOpen && sIdx>=0 ? 'sr-'+sIdx : null". Change the Escape handler to: if sOpen then close and preventDefault, else clear sq; never blur.

## W1-AR-8 [MED] SHARED  (Accessibility reviewer)
- File: static/index.html:55-58; static/style.css:68-71 line index.html:55
- Problem: The Shows/Movies control is role=tablist/role=tab with no tabpanel, no aria-controls, no roving tabindex, and no arrow-key handling, so it violates the ARIA tabs contract. Screen readers announce 'tab 1 of 2' and expect a panel and arrow navigation. Both tabs are also always in the Tab order.
- Fix: It filters the same view, so make it a toggle group: <div class="seg" role="group" aria-label="What to recommend"> with plain <button :aria-pressed="kind==='shows'">. Remove role=tablist and role=tab, and keep the .on class. Do not add tabpanels.

## W1-AR-9 [MED] SHARED  (Accessibility reviewer)
- File: static/app.js:88,117; static/style.css:377-380 line app.js:88,117
- Problem: The reduced-motion CSS block sets scroll-behavior:auto !important, but home() and nudge() pass an explicit behavior:'smooth' to scrollTo and scrollBy, which overrides CSS. Users with prefers-reduced-motion still get smooth scrolling. In directives.js, reduce is read once at load, so toggling the OS setting mid-session does not take effect for count-up or reveal.
- Fix: In app.js add const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches, and use behavior: reduced() ? 'auto' : 'smooth' in both calls. In directives.js replace the const with a function and call it inside the countup callback and the reveal directive.

## W1-FL-4 [MED]  (Frontend lead)
- File: static/index.html:27 + static/app.js:41 line index.html:27
- Problem: Alpine automatically calls an x-data object's init() method, and the body also has x-init="init()", so init() runs twice. The double run fetches /api/status twice, starts two loads (the first is aborted) and, most seriously, registers the visibilitychange and keydown listeners on document twice. Returning to the tab fires two load({fresh:true}) calls, which makes the server re-check Trakt twice.
- Fix: Remove x-init="init()" from <body> (Alpine calls init() itself), or rename the method to boot() and keep x-init. As a guard, add `if (this._inited) return; this._inited = true;` at the top of init().

## W1-FL-5 [MED]  (Frontend lead)
- File: static/app.js line 200-206,233-247
- Problem: send() reads this.kind at call time. The undo closure (toast lasts 6 s) and restore() therefore send feedback for whatever kind is current when they run. If the user switches Shows/Movies after hiding a title, Undo posts {kind:'movies', id:<show id>} and clears or likes the wrong record, while the real hide stays in place.
- Fix: Capture the kind: send(it, action, kind = this.kind). In react(), build the undo closure with const kind = this.kind and call this.send(it, ..., kind) and then this.load(). Alternatively clear this.toast in setKind. Store the kind on each hidden entry or capture it in restore() the same way.

## W1-FL-6 [MED]  (Frontend lead)
- File: static/app.js line 95-101,121-125
- Problem: setKind() calls apply(this.cache[kind]), and apply(undefined) only sets rows=[]. profile, chipsAvail, hidden and profileUrl keep the previous kind's values until the new response arrives. The taste summary, vibe chips and Hidden-titles dialog (with its count) therefore show the other kind's data. restore() on such a stale hidden entry posts with the new kind and a foreign id.
- Fix: In apply(), for a falsy res reset everything: rows=[]; profile=null; chipsAvail=[]; hidden=[]. Alternatively key hidden, profile and chips per kind inside cache.

## W1-FL-7 [MED] SHARED  (Frontend lead)
- File: static/style.css:49-50 + static/index.html:164 line style.css:49
- Problem: .btn.glass is hard-coded white text on a 14% white background, intended for the dark hero. When the hero is collapsed, the 'Show top pick' toggle sits on the page background instead. In the light theme (bg #f4f4f6) it is white on near-white, so it is effectively invisible and fails contrast, which leaves the control for re-expanding the hero undiscoverable.
- Fix: Style the toggle when closed with token colours, e.g. .hero-wrap:has(.collapsible.closed) .hero-toggle{background:var(--surface-2);border-color:var(--line-strong);color:var(--text)}. Or give the toggle a non-glass variant.

## W1-FL-8 [MED]  (Frontend lead)
- File: static/index.html:454-458 + static/index.html:442 line index.html:454
- Problem: The toast (role=status) uses x-show, so it toggles display:none to block together with its text. Many screen readers do not announce a live region that is created or shown at the same time as its content. Its Undo button disappears after 6 s and is not reachable by keyboard in that time (WCAG 2.2.1). The toast also renders in the page layer, not the top layer, so restore() failure messages are hidden behind the open modal <dialog>.
- Fix: Keep the live region always rendered (visually hidden when empty with an opacity or class toggle, not display:none) and set its text from toast.msg. Extend the timeout to at least 10 s or pause it on hover and focus. For dialog errors, add a role=alert paragraph inside the <dialog> and set it from restore()'s catch.

## W1-PR-10 [MED] SHARED  (Performance reviewer)
- File: static/style.css:189,182 and static/index.html:240-241 line 182,189 / 240-241
- Problem: Layout shift when a row mounts. The placeholder `.track-ph` is `min-height: 330px`, but a live `.track` is taller. It holds a 240 px poster, a 2-line title, a meta line, a 2-line reason and gaps, plus `padding: var(--s2) var(--s1) var(--s4)`, roughly 360 to 380 px. In compact density the tiles are shorter and `.t-why` is hidden, so the height changes again. When `live` flips for rows near or above the viewport, content below them moves, and scroll anchoring can make the page jump. `contain-intrinsic-size: auto 420px` also disagrees with both heights.
- Fix: Make the placeholder match the real height exactly with one variable: `.track, .track-ph{min-height: var(--track-h)}` where `--track-h` is about 372px comfortable and about 250px compact (set in the `[data-density=compact]` block), and `.row{contain-intrinsic-size:auto calc(var(--track-h) + 64px)}`. Measure the real heights once in the browser and set the numbers. Also set a fixed height on `.t-why` (2 lines) so tiles do not differ in height by content.

## W1-PR-4 [MED]  (Performance reviewer)
- File: static/index.html:243-262 line 243-262
- Problem: Each tile creates about 22 Alpine effects plus 5 listeners: `:class` and `:style` on the article, 3 attributes on the poster link, `x-show`, `:src` and `:alt` on the img, `x-show` and `x-text` on `.noposter`, `:style`, `:aria-label` and `x-text` on `.ring`, `x-show` on the liked badge, `x-text` on `.ov-why`, `:class` and `:aria-pressed` on the like button, `:href` and `x-text` on the title link, and `x-text` on year, rating and `.t-why`. With up to 12 rows of 20 tiles, 240 tiles mean about 5000 effects. Rows never unmount once live. Estimated impact: roughly 15 to 60 ms of main-thread work per row mounted, and a heavy re-render cost on every `apply()`.
- Fix: Cut the reactive surface per tile. Most fields never change after load (`url`, `title`, `year`, `rating`, `poster`, `why[0]`, `score`), so use `x-text` only where needed. Better, render static tiles as a single HTML string from a pure function, `rowHtml(row)`, and set it with `x-html` (or `el.innerHTML`) once per row. Keep reactivity only for the like state. Use one delegated `@click` on `.track` that reads `data-id` and `data-act`, instead of 3 listeners per tile plus `@load` and `@error` on every image.

## W1-PR-7 [MED]  (Performance reviewer)
- File: static/index.html:27 and 22-25; static/app.js:41-47 line 27,22-25 / 41-47
- Problem: Rendering is a serial waterfall. `<body x-cloak>` stays hidden until the Alpine script from the CDN has loaded and initialized. Then `init()` awaits `/api/status`, and only after that calls `load()` for `/api/recs`. The hero fanart is a CSS `background-image` set by Alpine after the recs arrive, so the browser discovers it last, with no preload and no priority. The Figtree stylesheet is also render-blocking. Estimated impact: 300 ms to over 1 s of avoidable delay before the first content, longer on a slow connection.
- Fix: Start both requests in an inline script in `<head>`: `window.__recs = fetch('/api/recs?kind=' + kind + ...)` and `window.__status = fetch('/api/status')`, using the stored `kind` and `memoryIdx`. In `init()`, await `window.__status` and use `window.__recs` for the first `load()`. Skip `/api/status` entirely and treat a 401 from `/api/recs` as logged out. Replace the `background-image` with an `<img class="hero-bg" fetchpriority="high" decoding="async">` so the preload scanner and priority hints apply. Self-host the font, or add `media="print" onload="this.media='all'"` to the Google stylesheet.

## W1-PR-9 [MED] SHARED  (Performance reviewer)
- File: static/style.css:143-145 and static/app.js:78-82 line 143-145 / 78-82
- Problem: `.collapsible` animates `grid-template-rows` (1fr to 0fr), which triggers layout on every frame. `collapseAll()` does this for the hero and up to 17 rows at once, so the whole page lays out for 280 ms while every row also holds tiles with `contain: layout style`. Rows with `content-visibility:auto` jump their `contain-intrinsic-size` when toggled. Estimated impact: dropped frames during Collapse all, or Expand all with many mounted rows.
- Fix: Keep the animation for single-row toggles, but make `collapseAll` instant: add a class `no-anim` on `.view` for one frame, with `.no-anim .collapsible{transition:none}`, set it before the state change, and remove it in `requestAnimationFrame`. Also set `.collapsible.closed .collapsible-in{visibility:hidden}` so hidden content is not rendered or hit-tested.

## W1-SD-12 [MED] SHARED  (Staff designer)
- File: static/index.html (empty and error states) + static/style.css (.empty, .alert) line index.html:119-123,272-275; style.css:109,225
- Problem: The empty state tells the user to 'Clear a vibe tag' but offers no button. It has no icon, so it looks unfinished. The error alert prints a raw `error` string with a full red border and no title. Insights has no error or empty state of its own: if the fetch fails, the skeleton hides and the page below the header is blank. The 'Live' dot on Insights uses a hard-coded green and pulses forever.
- Fix: Add a button in the empty state: `<button class="btn primary" @click="vibe='';chips=[];load()">Clear filters</button>` and a 48px search-off icon above the h2. Style the alert as `.alert{border-color:var(--line-strong);border-left:3px solid var(--red)}` with a bold lead-in 'Couldn't reach Trakt'. Add `<section class="empty" x-show="!loadingInsights && !insights">` with a retry button. Make `.live i` use `--c3` or stop the pulse after 3 iterations.

## W1-SD-4 [MED] SHARED  (Staff designer)
- File: static/style.css (.cloud-tag) + static/app.js cloudWeight line style.css:246-248; app.js:267-269
- Problem: Niche tags are oversized (screenshot). The size ranges from 0.85em to 1.5em of the 15px base, so up to about 22px at weight 600, inside a pill with 2px 10px padding. They are bigger than the 17px card title, they all share one fill, and they shout over the radar. Size is the only signal and it is exaggerated.
- Fix: Switch to a narrow type range and carry rank with colour: `.cloud{gap:var(--s2)}` and `.cloud-tag{font-size:calc(var(--t-sm) + (var(--w,1) - .85) * 4px); font-weight:500; padding:var(--s1) var(--s3); background:color-mix(in srgb, var(--red) calc(8% + (var(--w,1) - .85) * 40%), transparent); color:var(--text);}`. In cloudWeight keep the 0.85-1.5 output (the formula above maps it to 13-16px), or use plain 13/14/15px steps. Cap the list at 12 tags with `.cloud-tag:nth-child(n+13){display:none}`.

## W1-SD-9 [MED] SHARED  (Staff designer)
- File: static/index.html (toolbar) + static/style.css (.toolbar, .tools) line index.html:170-194; style.css:150-166
- Problem: The tune card mixes four different jobs in one box: free-text vibe, a slider, two layout/view controls (Compact, Collapse all) and a tag row, plus a hint. Layout controls sit beside taste controls with the same ghost styling, so the toolbar looks busy and has no primary action. The 'Taste memory' label, slider and '1 year' output look detached (screenshot).
- Fix: Move `.tools` out of the card into the page header right side, or into the hero-toggle area. Leave the toolbar as vibe + memory + chips. Set `.toolbar{grid-template-columns:minmax(240px,1fr) auto}` and `.memory{justify-content:flex-end}`. Style the slider with `.memory input{height:4px}` and a larger 20px thumb via `::-webkit-slider-thumb`. Add a fade mask on the chip scroller: `.chips.scroller{mask-image:linear-gradient(90deg,#000 92%,transparent)}`.

## W1-AR-14 [LOW]  (Accessibility reviewer)
- File: static/index.html:442-452,98; static/app.js:~232 line index.html:447-448,98
- Problem: Every Restore button in the hidden-titles dialog has the same name 'Restore', so a screen-reader list of buttons is ambiguous. When the last title is restored, dialog.close() returns focus to the 'Hidden titles' button, which is now :disabled, so focus drops to body. The same button's aria-label='Hidden titles' replaces its content, so the count badge is never announced.
- Fix: Use :aria-label="`Restore ${h.title}`" on the Restore button. In restore(), after close() call this.$refs.search.focus(). Set the header button to :aria-label="`Hidden titles, ${hidden.length}`".

## W1-AR-15 [LOW]  (Accessibility reviewer)
- File: static/app.js:52-57 line app.js:52
- Problem: The '/' global single-character shortcut is active whenever focus is not in an input (and also fires on any focused button or link). WCAG 2.1.4 (Level A) requires that it can be turned off or remapped, or is only active while a component has focus. There is no way to disable it. It also ignores modifier keys and calls focus() on the search box while a modal dialog is open.
- Fix: Guard the handler: ignore it if e.ctrlKey||e.metaKey||e.altKey, if document.querySelector('dialog[open]') exists, or if the target is contenteditable. Add a setting 'Keyboard shortcuts' (default on, stored via store()) that disables it, or switch the key to a modifier combo such as Alt+/ .

## W1-BA-12 [LOW]  (Backend and security reviewer)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/docs/ARCHITECTURE.md line 179-208 (section 6)
- Problem: The API contract no longer matches the server. GET /api/search?q= (response {results:[{id,type,title,year,poster,rating,url,seen,fit}]}, 401 on no login) is undocumented. The Item shape omits `logo`, which engine.score() returns and index.html uses for hero.logo. insights.profile.actors is documented as {name,n} but also returns `slug`, which index.html uses for the people link. The `/api/search` 'q' limits (min 2, max 60 chars after strip) are not specified.
- Fix: Add a /api/search row and response schema to section 6, add logo and fanart to Item, add slug to actors, and note the q length limits and 401 behaviour.

## W1-FL-10 [LOW]  (Frontend lead)
- File: static/app.js line 212-238
- Problem: Undo logic for hide actions: for an item that was previously 'like', react(it,'dislike'|'seen') records previous='like'. Undo then sends 'clear' (the condition only restores previous when done==='clear'), so the original like is silently lost.
- Fix: In undo(): const restore = previous ? previous : 'clear'; await this.send(it, restore) for every done value. A previous value of 'like' restores like and an undefined previous clears.

## W1-FL-11 [LOW]  (Frontend lead)
- File: static/app.js line 212-231
- Problem: react() does not abort any in-flight load. A load started before the feedback POST (tab return with fresh, vibe typing, a chip toggle) can resolve after the optimistic hide. It overwrites rows and hidden with server data that predates the feedback, so the hidden title reappears and disappears again at the 700 ms rescore.
- Fix: At the start of react() call if (this.ctrl) this.ctrl.abort(), and apply the loading-flag fix from the loading-flag finding. Alternatively ignore responses older than the last feedback timestamp.

## W1-FL-12 [LOW]  (Frontend lead)
- File: static/index.html:55-58 line index.html:55
- Problem: The Shows/Movies control uses role=tablist and role=tab, but there is no tabpanel, aria-controls or roving tabindex, and arrow keys do not move between tabs. Screen readers announce a tab pattern that does not behave like one.
- Fix: Drop the tablist and tab roles and use <div role="group" aria-label="What to recommend"> with buttons using :aria-pressed="kind==='shows'". Alternatively implement the full tabs pattern.

## W1-FL-13 [LOW]  (Frontend lead)
- File: static/app.js line 42-43
- Problem: A failed /api/status fetch (server down, network error) is converted to {loggedIn:false}, so the user sees the 'Connect Trakt' screen and may restart OAuth instead of seeing a connection error.
- Fix: On fetch failure set this.auth = null and this.error = "Can't reach Recom. Check that the server is running.". Render the error outside the auth-gated div (or show it while auth === null) with a retry button that re-calls init-status.

## W1-FL-14 [LOW]  (Frontend lead)
- File: static/index.html:7 + static/app.js:61-65 line index.html:7
- Problem: <meta name="theme-color"> is a static #0e0e10 and is not updated by the pre-paint script or toggleTheme(). In the light theme, mobile browser chrome stays near-black.
- Fix: In the head script and toggleTheme(), set document.querySelector('meta[name=theme-color]').content = theme==='light' ? '#f4f4f6' : '#0e0e10'.

## W1-FL-15 [LOW]  (Frontend lead)
- File: static/index.html:53,286,321,340 (classes with no CSS rule) line 53,286,321,340
- Problem: CSS classes used in index.html with no rule in style.css or tokens.css: brand-name (line 53), skeleton-bento (line 286), crowd (line 321), hist-x (line 340). All are harmless unstyled hooks today. brand-name and hist-x receive no styling, so the 'Recom' wordmark and histogram axis labels rely on inheritance only. charts.js emits no unstyled classes; every c-* class it emits (c-grid, c-poly, c-dot, c-label, c-arc, c-track, c-center, c-ring, c-axis, c-line, c-hit) has a rule.
- Fix: Delete the four unused class names, or add rules for them. For example, .hist-x{font-variant-numeric:tabular-nums} and .skeleton-bento{pointer-events:none}, and style .brand-name if the wordmark needs its own treatment.

## W1-FL-9 [LOW]  (Frontend lead)
- File: static/app.js + static/index.html:73 line app.js:194-197
- Problem: Enter calls sGo() immediately, but sRes updates only after the 250 ms debounce plus the fetch. If the user types a new query and presses Enter quickly, sGo opens sRes[sIdx] from the previous query's results in a new tab. It also acts on stale results while sLoading is true.
- Fix: Record the query that produced sRes (this.sResQ = q on success). In sGo() return early unless this.sResQ === this.sq.trim() && !this.sLoading. Alternatively clear sRes and sIdx at the start of search().

## W1-PR-11 [LOW] SHARED  (Performance reviewer)
- File: static/index.html:138,156-157 and static/style.css:114,120 line 138,157
- Problem: Hero shift. `.hero-logo` has no width or height and loads after the recs arrive. The hero copy block is already close to the 470 px min-height (logo up to 130 px, 3 why lines, 3 overview lines, buttons and padding), so when the logo loads the hero grows and everything below shifts. The hero poster `<img>` is not `fetchpriority="high"`, so it competes with tile images.
- Fix: Wrap the logo in a fixed-size box: `.hero-logo-box{height:130px;display:flex;align-items:flex-end}` rendered only when `hero.logo` is set. Set `fetchpriority="high"` and `loading="eager"` on the hero poster and logo. Raise `.hero{min-height}` so the content never exceeds it.

## W1-PR-12 [LOW]  (Performance reviewer)
- File: static/directives.js:5-23 line 5-23
- Problem: The `x-reveal` and `x-inview` directives create an IntersectionObserver per row and register no `cleanup`. When a row leaves the list before it intersects (vibe, because-seed or genre rows change), its observer stays attached to the detached element for the life of the page. Each load can strand a few observers.
- Fix: Take `cleanup` from the directive's utilities: `Alpine.directive('reveal', (el, _, { cleanup }) => { ...; cleanup(() => io.disconnect()); })`, and the same in `inview`. Better, use one shared IntersectionObserver per directive with a `WeakMap` from element to callback, and `unobserve` after the first hit.

## W1-PR-14 [LOW] SHARED  (Performance reviewer)
- File: static/index.html:246 and engine.py:386-393 line 246
- Problem: Posters are served at whatever size Trakt returns as the first poster URL, with no `srcset` or `sizes`, but are displayed at 160 px (118 px compact, 136 px on mobile). Whether the first variant is oversized cannot be verified from the code, since the size segment of the URL is not visible there. If it is a medium or full-size variant, each tile downloads and decodes several times the pixels it shows. `img` also has `opacity:0` until `@load`, so a slow image shows an empty grey box.
- Fix: Log a sample poster URL from `/api/recs` and check its size segment. If it is not already the smallest variant, build the poster URL server-side in `_public` using Trakt's thumb size where available. Alternatively add a `/img?u=` endpoint that resizes and caches with Pillow. Add `fetchpriority="low"` for tiles beyond the first 6 in each row, and keep `decoding="async"`.
