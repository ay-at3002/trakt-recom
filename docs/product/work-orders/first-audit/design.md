# First audit work order: Design systems team

**You own ONLY these files:** static/style.css, static/tokens.css, static/favicon.svg. Never edit any other file.
Findings marked SHARED touch files owned by another team as well: do only the part that lives in YOUR files and leave the rest to the other team (their order lists the same finding).
Each item below came from an independent specialist reviewer and was triaged by the CPTO: verify by reading the code before changing it; if a finding is wrong or already fixed, say so in your report instead of changing anything.

Counts: 9 high, 21 med, 4 low.

## W1-AR-2 [HIGH]  (Accessibility reviewer)
- File: static/tokens.css:20; static/style.css:21,45,51,70,127,165 line tokens.css:20
- Problem: White text on the brand fill #ed1c24 is 4.38:1 in both themes, below the 4.5:1 AA minimum for small text. It affects .btn.primary, .btn.on, .seg button.on, .chip.on, .pill.match (12px), .skip, and the .ov-actions .on state. The text is 12-15px, so the large-text 3:1 allowance does not apply.
- Fix: Add a token --red-fill: #d9141b (white 5.16:1) or #e0191f (4.85:1) and use it as the background of those components. Keep #ed1c24 for logo and decorative use. Hover can stay --red-hover with a dark-enough value, or use #e0191f for hover.

## W1-AR-3 [HIGH]  (Accessibility reviewer)
- File: static/style.css:101; static/tokens.css:21 line style.css:101
- Problem: In the light theme, .badge.warn (the 'Small sample' badge) uses color var(--c3) #f5b942 on rgba(245,185,66,.18) over a white card. That is 1.59:1 for 11px bold text, which is unreadable.
- Fix: Add a themed token. Dark: --warn-text: #f5b942 (6.9:1). Light: --warn-text: #7a5200 (6.24:1 on the tint). Use it as the color of .badge.warn.

## W1-AR-4 [HIGH] SHARED  (Accessibility reviewer)
- File: static/index.html:454-458; static/app.js:248-252; static/style.css:335-336 line index.html:454
- Problem: The toast live region is toggled with x-show (display:none to block) in the same tick as its text, so the container is not in the accessibility tree before the content changes. NVDA and JAWS commonly drop the announcement, so feedback ('Hidden: X', 'Search failed', Undo) is silent for screen-reader users. The toast also auto-dismisses after 6s with no pause on hover or focus (WCAG 2.2.1), which is a real problem because Undo is only offered inside it. The Undo button colour is #ed1c24 on #fff in dark theme (4.38:1) and on #17171a in light theme (4.08:1).
- Fix: Render a permanent <div class="toast-live sr-only" role="status" aria-live="polite" aria-atomic="true" x-text="toast && toast.msg"></div> and keep the visible toast as a separate aria-hidden copy. Alternatively, keep one always-rendered .toast and toggle a class or hidden via CSS, not display:none. In say(): pause the timer on mouseenter and focusin of the toast and extend to 10s or more when undo is set. Add a themed --toast-accent token: #c4141b in dark theme (white toast), #ff5159 in light theme (dark toast), and use it on .toast button.

## W1-FL-2 [HIGH] SHARED  (Frontend lead)
- File: static/style.css:113,137,144 + static/index.html:129-166 line style.css:137
- Problem: When the hero is collapsed, .collapsible.closed gives grid-template-rows:0fr, so .hero-wrap has about zero height. The absolutely positioned .hero-toggle (top:12px, z-index:2, about 34px tall) then overflows onto the toolbar below and covers its top-right area, which holds the Compact and Collapse all buttons.
- Fix: Reserve space for the toggle when collapsed, for example .hero-wrap:has(.collapsible.closed){min-height:46px}. Or make the toggle position:static, right-aligned, when closed, e.g. toggle a 'closed' class on .hero-wrap from isCollapsed('hero').

## W1-PR-1 [HIGH]  (Performance reviewer)
- File: static/style.css:115 and :49 line 115,49
- Problem: `.hero-bg` runs an infinite 30s `drift` animation (scale and translate on an element inset -4%, with `will-change: transform`). It never stops, even when the hero is scrolled off screen or collapsed. Four `.btn.glass` buttons and `.hero-toggle` sit on top of it with `backdrop-filter: blur(8px)`. Every drift frame forces the browser to re-blur the backdrop behind each of them, so the GPU and compositor work continuously, mostly at the top of the page. Estimated impact: the largest steady cost at the top of the page, and the main cause of fan and battery drain.
- Fix: Delete the `drift` animation and `will-change` from `.hero-bg`, or keep it only while the hero is in view. In the second case set `animation-play-state: paused` by default and add `.hero.is-visible .hero-bg{animation-play-state:running}`, toggled by an IntersectionObserver. Replace `backdrop-filter: blur(8px)` on `.btn.glass` with a solid `background: rgba(20,20,24,.55)` and keep `border-color`. Also pause the animation when `.collapsible.closed` is set.

## W1-PR-3 [HIGH] SHARED  (Performance reviewer)
- File: static/index.html:242 and static/style.css:191,203 line 242 / 191,203
- Problem: After a rescore, `x-for` reorders existing tile nodes by moving them in the DOM. A moved node is removed and re-inserted, and the browser restarts its CSS animations. Moved tiles replay `rise` (opacity and translateY, 640 ms plus `--i`*40 ms delay) and the ring `fill` animation. The ring animates the registered custom property `--p` in a `conic-gradient`. That runs on the main thread and repaints the gradient every frame, and it cannot be composited. Each Like therefore re-flashes many tiles. Estimated impact: dropped frames for about 1 s after every reaction and on the first paint of each row.
- Fix: Make the entrance animation one-shot. Add an `.enter` class only for the first mount of a tile, by setting `x-init="$el.classList.add('enter')"` and removing it on `animationend`. Move the animation rules to `.tile.enter{animation:rise ...}` and `.tile.enter .ring{animation:fill ...}`. Better, drop the `@property` animation and render the ring as an SVG circle with `stroke-dasharray="${score} 100"`, or a static `conic-gradient`, with no animation. In either case cap the animation to tiles currently in view.

## W1-SD-1 [HIGH]  (Staff designer)
- File: static/tokens.css + static/style.css (.btn.primary, .seg button.on, .pill.match, .chip.on, .btn.on, .toast button) line tokens.css:20; style.css:45,70,127,165,336
- Problem: White 13-15px semibold text on --red #ed1c24 has a contrast ratio of about 4.4:1, below the AA threshold of 4.5:1 for normal text. This hits the primary CTA, the match pill, the active segment tab and active chips. In both themes the toast Undo button (var(--red) on the inverse background) is about 4.4:1 too.
- Fix: Add a darker fill token, for example `--red-ink:#d6121a` (about 5.2:1 with white), and use it for every filled-red background: .btn.primary, .btn.on, .seg button.on, .chip.on, .pill.match, .liked-badge, .ov-actions button.on. Hover goes to `--red-hover`, press to `--red-press`. Keep `--red` #ed1c24 for non-text uses (logo, bars, rings). In .toast button use `color:var(--red-text)` in the dark theme (white toast), and in the light theme (dark toast) use `#ff5159` via a theme-scoped rule.

## W1-SD-2 [HIGH]  (Staff designer)
- File: static/style.css (.views button, .seg button) and the 820-1100px header line style.css:69,73,81
- Problem: The header has no wrapping guard between 821px and about 1100px. In the hero screenshot the 'For you' tab breaks onto two lines ('For' over 'you'). The search placeholder is also truncated ('Search shows and m'), and the 'Your Trakt profile' label still takes space.
- Fix: Add `.views button, .seg button, .btn { white-space: nowrap; }`. Add `@media (max-width:1100px){ .hide-sm{display:none} .show-sm{display:inline} .tsearch{flex:1 1 180px;min-width:180px} }`. Keep the 820px rule as it is.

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

## W1-AR-6 [MED]  (Accessibility reviewer)
- File: static/style.css:81,150-153; static/tokens.css:31,54 line style.css:81,151
- Problem: The text-input boundaries use var(--line). The header search (.tsearch) and the Vibe field (.vibe) rely on that border plus a near-identical fill. Measured boundary contrast is 1.28:1 (dark) and 1.23:1 (light), far below the 3:1 needed for UI components (1.4.11). --line-strong is also only 1.81:1 dark and 1.60:1 light. The field is only identifiable by its icon and placeholder.
- Fix: Add a --field-border token: dark #8a8a93 (5.2:1 on surface), light #767680 (4.5:1 on white). Use it for the .tsearch, .vibe and .memory input borders. Keep the red focus-within border.

## W1-AR-8 [MED] SHARED  (Accessibility reviewer)
- File: static/index.html:55-58; static/style.css:68-71 line index.html:55
- Problem: The Shows/Movies control is role=tablist/role=tab with no tabpanel, no aria-controls, no roving tabindex, and no arrow-key handling, so it violates the ARIA tabs contract. Screen readers announce 'tab 1 of 2' and expect a panel and arrow navigation. Both tabs are also always in the Tab order.
- Fix: It filters the same view, so make it a toggle group: <div class="seg" role="group" aria-label="What to recommend"> with plain <button :aria-pressed="kind==='shows'">. Remove role=tablist and role=tab, and keep the .on class. Do not add tabpanels.

## W1-AR-9 [MED] SHARED  (Accessibility reviewer)
- File: static/app.js:88,117; static/style.css:377-380 line app.js:88,117
- Problem: The reduced-motion CSS block sets scroll-behavior:auto !important, but home() and nudge() pass an explicit behavior:'smooth' to scrollTo and scrollBy, which overrides CSS. Users with prefers-reduced-motion still get smooth scrolling. In directives.js, reduce is read once at load, so toggling the OS setting mid-session does not take effect for count-up or reveal.
- Fix: In app.js add const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches, and use behavior: reduced() ? 'auto' : 'smooth' in both calls. In directives.js replace the const with a function and call it inside the countup callback and the reveal directive.

## W1-FL-7 [MED] SHARED  (Frontend lead)
- File: static/style.css:49-50 + static/index.html:164 line style.css:49
- Problem: .btn.glass is hard-coded white text on a 14% white background, intended for the dark hero. When the hero is collapsed, the 'Show top pick' toggle sits on the page background instead. In the light theme (bg #f4f4f6) it is white on near-white, so it is effectively invisible and fails contrast, which leaves the control for re-expanding the hero undiscoverable.
- Fix: Style the toggle when closed with token colours, e.g. .hero-wrap:has(.collapsible.closed) .hero-toggle{background:var(--surface-2);border-color:var(--line-strong);color:var(--text)}. Or give the toggle a non-glass variant.

## W1-PR-10 [MED] SHARED  (Performance reviewer)
- File: static/style.css:189,182 and static/index.html:240-241 line 182,189 / 240-241
- Problem: Layout shift when a row mounts. The placeholder `.track-ph` is `min-height: 330px`, but a live `.track` is taller. It holds a 240 px poster, a 2-line title, a meta line, a 2-line reason and gaps, plus `padding: var(--s2) var(--s1) var(--s4)`, roughly 360 to 380 px. In compact density the tiles are shorter and `.t-why` is hidden, so the height changes again. When `live` flips for rows near or above the viewport, content below them moves, and scroll anchoring can make the page jump. `contain-intrinsic-size: auto 420px` also disagrees with both heights.
- Fix: Make the placeholder match the real height exactly with one variable: `.track, .track-ph{min-height: var(--track-h)}` where `--track-h` is about 372px comfortable and about 250px compact (set in the `[data-density=compact]` block), and `.row{contain-intrinsic-size:auto calc(var(--track-h) + 64px)}`. Measure the real heights once in the browser and set the numbers. Also set a fixed height on `.t-why` (2 lines) so tiles do not differ in height by content.

## W1-PR-8 [MED]  (Performance reviewer)
- File: static/style.css:59 line 59
- Problem: The sticky header uses `backdrop-filter: blur(16px) saturate(160%)` across the full width. While scrolling over many poster tiles, the blur and saturate must be recomputed every frame behind the header. Estimated impact: a few ms of GPU work per scroll frame, noticeable on integrated GPUs and large displays.
- Fix: Replace it with an opaque or near-opaque background: `--bar: rgba(12,12,14,.96)` in dark and `rgba(255,255,255,.96)` in light, and delete both `backdrop-filter` lines. If a frosted look is required, keep `blur(8px)` without `saturate` and set `contain: paint` on `.bar`.

## W1-PR-9 [MED] SHARED  (Performance reviewer)
- File: static/style.css:143-145 and static/app.js:78-82 line 143-145 / 78-82
- Problem: `.collapsible` animates `grid-template-rows` (1fr to 0fr), which triggers layout on every frame. `collapseAll()` does this for the hero and up to 17 rows at once, so the whole page lays out for 280 ms while every row also holds tiles with `contain: layout style`. Rows with `content-visibility:auto` jump their `contain-intrinsic-size` when toggled. Estimated impact: dropped frames during Collapse all, or Expand all with many mounted rows.
- Fix: Keep the animation for single-row toggles, but make `collapseAll` instant: add a class `no-anim` on `.view` for one frame, with `.no-anim .collapsible{transition:none}`, set it before the state change, and remove it in `requestAnimationFrame`. Also set `.collapsible.closed .collapsible-in{visibility:hidden}` so hidden content is not rendered or hit-tested.

## W1-SD-10 [MED]  (Staff designer)
- File: static/style.css (compact density) line style.css:340-349
- Problem: At the 118px compact tile the overlay shows three buttons about 30px wide each, below a usable touch target, and the 38px match ring takes a third of the poster width. Compact mode also leaves the full-height toolbar and the titles' two-line clamp, so it saves little vertical space.
- Fix: Add inside the compact block: `.ring{width:28px;height:28px;font-size:var(--t-xs)} .ring::before{inset:3px} .ov-actions button{height:36px} .ov-why{display:none} .t-title{-webkit-line-clamp:1} .toolbar{padding:var(--s3)} .chips{display:none}` (or collapse chips behind a toggle). Reduce `.hero{min-height:200px}`.

## W1-SD-11 [MED]  (Staff designer)
- File: static/style.css (.kpi, .card nesting) line style.css:233,250
- Problem: Insights reads as a uniform grid of identical white cards with the same chevron-and-title header. KPI tiles then add a second bordered box inside the card, which is card-in-card and visually heavy. There is no lead card, so the bento is not really composed: every module has the same weight.
- Fix: Remove the nested box: `.kpi{background:none;border:0;border-left:2px solid var(--line);border-radius:0;padding:var(--s1) var(--s4)}` and `.kpi b{font-size:var(--t-2xl);}` for 'titles watched' only (`.kpi:first-child b`). Make the Your taste card the anchor with `.card.lead{background:linear-gradient(160deg,var(--accent-soft),transparent 60%),var(--surface)}`. Drop the collapse chevron from cards under 240px tall (At a glance, Decades, Languages) to cut noise.

## W1-SD-12 [MED] SHARED  (Staff designer)
- File: static/index.html (empty and error states) + static/style.css (.empty, .alert) line index.html:119-123,272-275; style.css:109,225
- Problem: The empty state tells the user to 'Clear a vibe tag' but offers no button. It has no icon, so it looks unfinished. The error alert prints a raw `error` string with a full red border and no title. Insights has no error or empty state of its own: if the fetch fails, the skeleton hides and the page below the header is blank. The 'Live' dot on Insights uses a hard-coded green and pulses forever.
- Fix: Add a button in the empty state: `<button class="btn primary" @click="vibe='';chips=[];load()">Clear filters</button>` and a 48px search-off icon above the h2. Style the alert as `.alert{border-color:var(--line-strong);border-left:3px solid var(--red)}` with a bold lead-in 'Couldn't reach Trakt'. Add `<section class="empty" x-show="!loadingInsights && !insights">` with a retry button. Make `.live i` use `--c3` or stop the pulse after 3 iterations.

## W1-SD-4 [MED] SHARED  (Staff designer)
- File: static/style.css (.cloud-tag) + static/app.js cloudWeight line style.css:246-248; app.js:267-269
- Problem: Niche tags are oversized (screenshot). The size ranges from 0.85em to 1.5em of the 15px base, so up to about 22px at weight 600, inside a pill with 2px 10px padding. They are bigger than the 17px card title, they all share one fill, and they shout over the radar. Size is the only signal and it is exaggerated.
- Fix: Switch to a narrow type range and carry rank with colour: `.cloud{gap:var(--s2)}` and `.cloud-tag{font-size:calc(var(--t-sm) + (var(--w,1) - .85) * 4px); font-weight:500; padding:var(--s1) var(--s3); background:color-mix(in srgb, var(--red) calc(8% + (var(--w,1) - .85) * 40%), transparent); color:var(--text);}`. In cloudWeight keep the 0.85-1.5 output (the formula above maps it to 13-16px), or use plain 13/14/15px steps. Cap the list at 12 tags with `.cloud-tag:nth-child(n+13){display:none}`.

## W1-SD-5 [MED]  (Staff designer)
- File: static/style.css (Insights charts and bars) line style.css:260,270,292,317
- Problem: Red is the only data colour. The rating histogram, decade bars, radar, quality bars, rings and the meter are all red, so no chart has a focal point. Red also doubles as the interactive and selected colour (chips, tabs, CTA), which dilutes both meanings. This works against the minimal, restrained Trakt look.
- Fix: Make the neutral colour the default for bar fills and reserve red for the one datum that matters. `.hb i{background:var(--c4)} .hbars li:first-child .hb i{background:var(--red)}` for decades. For the histogram, `.hist-col > i{background:var(--surface-3);}` and set the red gradient only on the tallest column or the bar at the average, using a `.peak` class from barPct. Rings keep red. Keep the radar polygon red since it is the hero chart of the page.

## W1-SD-6 [MED]  (Staff designer)
- File: static/style.css (.radar, .taste-grid) line style.css:241-243,312
- Problem: In the Insights screenshot there is about 80px of dead space under the radar before 'Niches you rate highest'. The 420-unit SVG viewBox has padding that scales with the column. The polygon animation uses a hard-coded `transform-origin:210px 210px`, which only works for that viewBox.
- Fix: Crop the viewBox in Charts.radar to the label extents, for example `0 20 420 380`. In CSS use `.radar svg{max-width:400px;margin-inline:auto;display:block}` and `.taste-grid{align-items:start}`. Replace the pixel origin with `transform-box:fill-box;transform-origin:center`.

## W1-SD-7 [MED]  (Staff designer)
- File: static/style.css (light theme badge.warn, .c-axis, chips) line style.css:101,311; tokens.css:48-69
- Problem: Light-theme gaps. `.badge.warn` is #f5b942 text on a pale yellow tint, about 1.7:1 contrast. `.c-axis` is 10px muted, which is too small. `.chip` and `.tag` use --surface-2 #eeeef2 on white (about 1.15:1) with a 9% border, so they barely read as controls. Shadows are the only separation on cards.
- Fix: Add `[data-theme="light"] .badge.warn{color:#8a5a00;background:rgba(245,185,66,.28)}`. Set `.c-axis{font-size:11px}`. Add `[data-theme="light"] .chip{border-color:var(--line-strong);background:var(--surface)}` and `[data-theme="light"] .chip.on{background:var(--red-ink)}`. In light, change `--line` to rgba(0,0,0,.12).

## W1-SD-8 [MED]  (Staff designer)
- File: static/style.css (spacing audit vs tokens.css claim) line style.css:56,99,126,172,173,247,250,69,63,28
- Problem: The 4px scale is broken in many places despite the header comment saying nothing is hard-coded. Examples: .count `0 7px`, .badge `1px 7px`, .pill `2px 10px`, .tag `1px 9px`, .tag.love `3px 10px`, .cloud-tag `2px 10px`, .seg `padding:3px` and `6px`, .chip `4px`, .kbd `3px 6px`, 11px/10px/12px/22px font sizes outside --t-*. The result is slightly uneven pill heights on the same row (chips vs tags vs pills).
- Fix: Use two pill sizes only. `.pill,.badge,.tag{padding:var(--s1) var(--s3);font-size:var(--t-xs);line-height:16px}` (24px tall) and `.chip{padding:var(--s1) var(--s3);min-height:32px}`. Set `.seg{padding:var(--s1)}` and `.seg button{padding:var(--s2) var(--s4)}`. Add `--t-2xs:11px` for .kbd and .badge and `--t-chart:12px`. Replace the .count padding with `0 var(--s2)`.

## W1-SD-9 [MED] SHARED  (Staff designer)
- File: static/index.html (toolbar) + static/style.css (.toolbar, .tools) line index.html:170-194; style.css:150-166
- Problem: The tune card mixes four different jobs in one box: free-text vibe, a slider, two layout/view controls (Compact, Collapse all) and a tag row, plus a hint. Layout controls sit beside taste controls with the same ghost styling, so the toolbar looks busy and has no primary action. The 'Taste memory' label, slider and '1 year' output look detached (screenshot).
- Fix: Move `.tools` out of the card into the page header right side, or into the hero-toggle area. Leave the toolbar as vibe + memory + chips. Set `.toolbar{grid-template-columns:minmax(240px,1fr) auto}` and `.memory{justify-content:flex-end}`. Style the slider with `.memory input{height:4px}` and a larger 20px thumb via `::-webkit-slider-thumb`. Add a fade mask on the chip scroller: `.chips.scroller{mask-image:linear-gradient(90deg,#000 92%,transparent)}`.

## W1-PR-11 [LOW] SHARED  (Performance reviewer)
- File: static/index.html:138,156-157 and static/style.css:114,120 line 138,157
- Problem: Hero shift. `.hero-logo` has no width or height and loads after the recs arrive. The hero copy block is already close to the 470 px min-height (logo up to 130 px, 3 why lines, 3 overview lines, buttons and padding), so when the logo loads the hero grows and everything below shifts. The hero poster `<img>` is not `fetchpriority="high"`, so it competes with tile images.
- Fix: Wrap the logo in a fixed-size box: `.hero-logo-box{height:130px;display:flex;align-items:flex-end}` rendered only when `hero.logo` is set. Set `fetchpriority="high"` and `loading="eager"` on the hero poster and logo. Raise `.hero{min-height}` so the content never exceeds it.

## W1-PR-13 [LOW]  (Performance reviewer)
- File: static/style.css:195-197,199-201 line 195-201
- Problem: `.tile:hover .poster-wrap` transitions `box-shadow` to `--shadow-3` (22px 56px blur), and `.poster img` transitions `transform` and `opacity`. Animating a large blur shadow repaints the tile every frame, and `.tile.liked` stacks a second shadow. It is one tile at a time, so the cost is modest, but it is a paint cost rather than a composite-only one.
- Fix: Put the heavy shadow on a `.poster-wrap::after` pseudo-element with `opacity:0; box-shadow: var(--shadow-3)` and transition only its `opacity` and the wrapper's `transform`. Add `will-change: transform` only on `.tile:hover .poster-wrap`, not permanently.

## W1-SD-13 [LOW]  (Staff designer)
- File: static/style.css (.hero-meta / .hero-tags / .hero-why / .hero-overview) line style.css:122-132
- Problem: The hero stacks five text layers above the CTAs: meta row, tag pills, three bullet reasons, overview and buttons. Tag pills use the same pill style as the red match pill and repeat what the reasons already say (screenshot: 'epic' in tags and in the reasons). The poster is rotated 1.5deg with hover straighten, which reads as a template flourish on a premium surface.
- Fix: Drop `.hero-tags` from the hero (it duplicates `hero.why`) or merge the first tag into the meta row as plain text separated by a dot. Show only two reasons (`hero.why.slice(0,2)`). Set `.hero-poster{transform:none}` and `.hero-poster:hover{transform:translateY(-4px)}`. Make the overview `-webkit-line-clamp:2`. Make .hero-actions `.btn.glass` a quieter outline so only 'Open on Trakt' is filled.

## W1-SD-14 [LOW]  (Staff designer)
- File: static/style.css (.row-head, .row-count) line style.css:183-187
- Problem: Row headers carry four items at the same visual weight (collapse title, subtitle, '12 titles' count, arrows). The count is noise because the track length is obvious. The h2 sits at 20px/700 while Insights card h2s are 17px with a heavier 800 weight from .collapse, so type weights differ between the two main views.
- Fix: Remove `.row-count` (or show it only on hover via `.row:hover .row-count`). Set `.collapse{font-weight:700}` to match the row h2. Make the subtitle `font-size:var(--t-xs)` and `color:var(--muted)` on a second line: `.row-head .sub{flex-basis:100%;order:3;margin-top:calc(var(--s1) * -1)}`.
