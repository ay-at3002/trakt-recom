# Second review work order: Design systems team

**You own ONLY these files:** static/style.css, static/tokens.css, static/favicon.svg, static/fonts.css. Never edit any other file.
SHARED findings touch files owned by another team as well: do only the part in YOUR files.
These came from cross-team peer reviewers, a security re-audit, an accessibility audit and a QA gap analysis. Verify each claim by reading the code before changing it; reject wrong ones with evidence.
Required: every HIGH and MED. LOW only where cheap.

Counts: 1 high, 7 med, 8 low.

## W3-FL-1 [HIGH] (Frontend lead reviews Design)
- File: static/style.css line 153-156, 202, 209
- Problem: Focus indicators are clipped, which risks release gate 2. `.collapsible-in{overflow:hidden}` fully clips the outline of `.track` (role=region, tabindex=0), because the track fills the clip box. `.row{content-visibility:auto}` applies paint containment while the row is on screen, so the `.collapse` button's outline (outline-offset 2px plus 2px width) is clipped on its top and left, where it touches the row edge. The scrollable carousel therefore shows no visible focus on keyboard Tab.
- Fix: Draw the rings inside the clip: `.track:focus-visible{outline-offset:-3px}` and `.row-head .collapse:focus-visible{outline-offset:-2px}`. Alternatively give `.row-head` and `.collapsible-in` 4px of padding and a matching negative margin.

## W3-AA-3 [MED] (Accessibility auditor)
- File: static/style.css line 105
- Problem: Release gate 2 miss. The `.badge.seen` text (--red-text #ff5159, 11px bold) sits on accent-soft over the dark `.sdrop li.active` background (surface-2). That composite is about #451f24, and the contrast is 4.40:1, below 4.5:1. It shows whenever a Watched result is the selected or hovered row. Light theme passes at 4.51:1, and the unselected dark row is 4.88:1.
- Fix: Use a lighter red for this badge in dark theme, for example `[data-theme="dark"] .sdrop li.active .badge.seen { color: #ff6a71 }` (5.06:1). Alternatively, change `.sdrop li.active` to --surface (4.88:1).

## W3-AA-8 [MED] (Accessibility auditor)
- File: static/style.css line 18-19
- Problem: Release gate 2 (focus indicators). `.hero-toggle` is a sibling of `.hero`, not a child, so the `.hero :focus-visible` white-outline rule does not apply. When the hero is open, the toggle sits top-right over fanart, where the scrim is only .12 at 100% width, and .72 uniform at 1100px and below. The red-text outline then measures: light theme #c4141b on near-black art 3.26:1, but 1.42:1 over the .72 scrim on bright art; dark theme #ff5159 about 2.7:1 over the .72 scrim on bright art, and 2.45:1 at the .12 desktop scrim. Both are below 3:1.
- Fix: Add `.hero-wrap:not(.hero-closed) .hero-toggle:focus-visible { outline-color: #fff; box-shadow: 0 0 0 4px rgba(0,0,0,.7); }`. It sits on the glass fill, so a white ring plus a dark halo holds on any art.

## W3-FL-2 [MED] (Frontend lead reviews Design)
- File: static/style.css line 214, 230
- Problem: The ring fill animation is truncated. The tile's `.enter` class is removed by `@animationend.self` when `rise` ends (640ms plus i*40ms), but `.tile.enter .ring{animation:fill .9s .2s}` runs until about 1100ms. Removing `.enter` drops the ring animation mid-flight, so the percentage ring jumps to full at about 49% progress for every tile.
- Fix: Make the ring finish first: `.tile.enter .ring{animation:fill .45s var(--ease) 0s both}`. Alternatively, in the tile's animationend handler, remove `.enter` only when `$event.animationName==='rise'` and also set the tile's animation duration to at least 1.1s.

## W3-FL-3 [MED] (Frontend lead reviews Design)
- File: static/style.css line 322
- Problem: `.hbars li:first-child .hb i{background:var(--red)}` never matches. The first child of `ul.hbars` is Alpine's `<template x-for>`, as the `.cloud-tag` rule's own comment notes. The top-decade bar is never highlighted red, so the intent is lost.
- Fix: Use `.hbars li:first-of-type .hb i`. The template is a different element type, so `li:first-of-type` targets the first li.

## W3-FL-4 [MED] (Frontend lead reviews Design)
- File: static/style.css line 370
- Problem: `.toast` is `position:fixed;left:50%` with no `right` or `max-width`. Its available width is 50vw, so on a 375px phone the toast shrinks to about 187px. Messages like 'Hidden. Undo' wrap awkwardly and the Undo button crowds the text. This is a mobile breakage.
- Fix: Add `max-width:calc(100vw - 2*var(--s4));width:max-content;` or switch to `left:var(--s4);right:var(--s4);margin-inline:auto;width:fit-content;transform:none`, and adjust `toast-in` to match.

## W3-FL-5 [MED] (Frontend lead reviews Design)
- File: static/style.css line 426-428
- Problem: The reduced-motion block makes `.spin` a single .001ms rotation, so the reload icon stops spinning and the only reload progress indicator disappears. Delays are not zeroed either: `.tile.enter .ring` still waits 200ms, `.hero-poster` 100ms, and `.hist-col>i`/`.hb i`/`.qt i` keep their calc(var(--i)*Nms) delays. Elements therefore sit in their pre-animation state for a while.
- Fix: Add `animation-delay:0s!important;transition-delay:0s!important` to the universal rule, but keep the `.collapsible-in` visibility delay. Give the loading state a non-motion cue, such as `@media (prefers-reduced-motion:reduce){.spin{animation:none;opacity:.5}}`, or exempt it with `.spin{animation-duration:.9s!important;animation-iteration-count:infinite!important}`.

## W3-FL-6 [MED] (Frontend lead reviews Design)
- File: static/style.css line 312, 344-345
- Problem: SVG chart text is sized in viewBox units, so it scales with the SVG. The radar's 12px `.c-label` renders at about 8px in a 290px mobile card (viewBox 420). The activity chart uses `preserveAspectRatio=none` with a 640-wide viewBox, so `.c-axis` text is squashed horizontally by about 0.5x on phones and stretched on wide screens. `--t-chart` therefore does not mean 12px.
- Fix: For the radar, raise `.c-label` to about 16-17px inside `@media (max-width:820px)`. For the activity chart, drop `preserveAspectRatio=none` (keep the viewBox aspect) or render the month ticks as HTML under the SVG. The charts.js change belongs to the frontend team.

## W3-AA-10 [LOW] (Accessibility auditor)
- File: static/style.css line 315-357
- Problem: Chart series are told apart by hue alone (1.4.1, 1.4.11). Activity lines in light theme: --c4 #767680 and --red #ed1c24 have luminance .184 and .190, a 1.03:1 ratio, with no dash, marker or direct label. Donut slices have no separators, and adjacent --c4 and --c5 are 1.66:1 dark and 1.52:1 light, so mapping a slice to its legend swatch is not possible by sight. The data is available via the sr-only table and aria-labels, so this is a sighted low-vision and colour-blind issue.
- Fix: Give the watched line `stroke-dasharray: 6 4` and add end labels or markers. Add a 2px `--surface` stroke between donut arcs (stroke-linecap butt with small gaps) and put the count or percent in the legend. Alternatively, swap --c5 for a hue-distinct token.

## W3-AA-9 [LOW] (Accessibility auditor)
- File: static/style.css line 178
- Problem: `.chips.scroller` applies a permanent `mask-image: linear-gradient(90deg, #000 92%, transparent)`. At scroll end the last chip's right edge is still inside the fade, so its text is partly transparent. Text-2 at about 50% alpha is about 3.4:1 on dark surface-2, and about 2.7:1 for light text on white. That fails 1.4.3 on the last chip, and the fade also hides that the list has ended.
- Fix: Add `padding-inline-end: 8%` to the scroller so the final chip scrolls clear of the fade. Alternatively, drop the mask and use a scroll-state-driven edge shadow.

## W3-DL-8 [LOW] (Design lead reviews Frontend)
- File: static/style.css line 214, 230 (with index.html:260)
- Problem: Ring fill animation is cut short. .tile.enter .ring runs 0.2 s delay plus 0.9 s (1.1 s), but app.js removes the .enter class on the tile's own animationend (rise, 0.64 s plus i*40 ms). Removing .enter cancels the ring animation, so the percent ring snaps to its final value partway through for every tile.
- Fix: Remove .enter only after the longest animation (use a timeout, or listen for the ring's animationend). Or shorten the ring animation to fit inside the rise duration.

## W3-FL-10 [LOW] (Frontend lead reviews Design)
- File: static/style.css line 202
- Problem: `contain-intrinsic-size:auto calc(var(--track-h)+64px)` assumes an open row. A collapsed row that has never been rendered while off-screen reserves about 436px but is about 40px tall once on screen, so the scrollbar and content jump when it scrolls into view.
- Fix: Add `.row:has(.collapsible.closed){contain-intrinsic-size:auto 48px}`.

## W3-FL-11 [LOW] (Frontend lead reviews Design)
- File: static/style.css line 206-207
- Problem: `.row-count` is opacity 0 until `:hover` or `:focus-within`, so on touch devices (hover:none) sighted users never see the title count.
- Fix: Add `@media (hover:none){.row-count{opacity:1}}` next to the existing hover:none block.

## W3-FL-7 [LOW] (Frontend lead reviews Design)
- File: static/style.css line 92, 247
- Problem: `@keyframes pop` is defined twice and the later definition wins for both users. `.sdrop` (intended 4px drop and fade) now zooms from scale(.6) with opacity 0 at its centre for 150ms, which looks like a glitch. The duplicate was already in the baseline and is still unfixed.
- Fix: Rename the dropdown keyframes to `drop-in` and use `animation:drop-in var(--d-fast) var(--ease)` on `.sdrop`.

## W3-FL-8 [LOW] (Frontend lead reviews Design)
- File: static/style.css line 146-147
- Problem: Hero toggle problems. (a) `.hero-wrap:has(...)` and `.hero-wrap.hero-closed` share one selector list. A browser without :has() drops the whole rule, so the `.hero-closed` fallback is useless exactly where it is needed. (b) The closed-state rule has specificity (0,3,0), equal to `.btn.glass:hover` and later in the file, so it kills the hover feedback. (c) The toggle's focus outline uses `--red-text` (#c4141b in the light theme) over the always-dark hero art, because the toggle is outside `.hero` and misses the white override. That gives low contrast in the open state.
- Fix: Split into two rules. Add `.hero-wrap:not(.hero-closed) .hero-toggle:focus-visible{outline-color:#fff}`. Add `.hero-wrap.hero-closed .hero-toggle:hover{border-color:var(--text-2)}`.

## W3-FL-9 [LOW] (Frontend lead reviews Design)
- File: static/style.css line 144-147, 416-417
- Problem: Hero toggle layout. On mobile (<=820px) the hero is a min-height of 400px but its content (logo box 130px, meta, tags, why list, overview, actions) is taller, so the copy grows to the top edge. The absolute toggle at top 12px, right 12px has no reserved space, so it can overlap the title when there is no logo. On expand, removing `.hero-closed` drops min-height from 34px to 0 instantly while the grid animates from 0fr, which makes a 34px dip and a toggle jump.
- Fix: Reserve space with `.hero-inner{padding-top:calc(var(--s4) + 40px)}` at <=820px, or move the toggle into normal flow above the hero. Keep `min-height:34px` until the transition ends, for example by delaying its removal with a 280ms transition on min-height.
