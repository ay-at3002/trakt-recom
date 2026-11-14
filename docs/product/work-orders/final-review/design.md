# Final work order: design

Required: every HIGH and MED. LOW only where cheap. SHARED = do only your files' part. Verify each claim by reading the code first; reject wrong ones with evidence.

## F-AA-1 [HIGH] SHARED (Accessibility auditor, final pass)
- File: static/style.css:290, static/index.html:505 style.css:290
- Problem: The About dialog's links ("Third-party notices", "trakt.tv") look like plain text. The global rule `a{color:inherit;text-decoration:none}` applies, and `.link` only has a :hover rule (underline and red). At rest each link has the same colour as the surrounding `.about-dlg p` text (text-2) and no underline. The only separator is a " · ". This fails WCAG 1.4.1 Use of Color (Level A). The third-party notices are the only route to the licence text, so sighted keyboard and low-vision users cannot tell the links exist.
- Fix: Give `.link` a resting style: `text-decoration: underline; text-underline-offset: 2px;`, and optionally `color: var(--text)`. Keep :hover as it is. Do the same for any other `.link` use.

## F-AA-2 [MED] SHARED (Accessibility auditor, final pass)
- File: static/index.html:36, static/style.css:4 ([x-cloak]) index.html:36
- Problem: The script-failure banner only covers directives.js and charts.js. It is an Alpine-rendered element that `app.init()` reveals. If alpine.min.js or app.js fails to load, `app()` throws, or JavaScript is off, `<body x-cloak>` stays `display:none !important`. The skip link, banner, footer and About button are all hidden. The user gets a blank page with no message, and the sighted and screen-reader experience is the same. There is no `<noscript>` and no static fallback outside Alpine. This is the most likely failure mode, and the new banner does not cover it.
- Fix: Add a `<noscript>` message. Add a small inline script, or a CSS animation timeout, that un-cloaks a static "Recom needs its scripts to load. Reload" notice (`role=alert`) if Alpine has not initialised after a few seconds. Put it outside the x-cloak body content.

## F-AA-3 [MED] (Accessibility auditor, final pass)
- File: static/style.css:463 style.css:463
- Problem: The "How match works" disclosure has no visible marker. `.score-legend summary` sets `display:inline-block`, which removes the native disclosure triangle in Chrome, Firefox and Safari. No replacement chevron is added, so there is nothing to show it is expandable or whether it is open. It reads as 12 px muted caption text. The role and state are still exposed to assistive tech, but the control is hard to discover. This is the only way to read the honesty explainer required by D14.
- Fix: Keep the default `list-item` display, or add a `::before`/`::after` chevron that rotates on `details[open]`. Raise the summary colour from --muted to --text-2.

## F-AE-2 [MED] (API engineer reviews the new interface and fallbacks)
- File: static/style.css 481
- Problem: `[data-density="compact"] .breakdown, [data-density="compact"] .score-legend { display: none; }` removes the 'How match works' disclosure and the hero breakdown entirely in compact mode. Compact is a persisted preference, so those users lose the only explanation of the score. The 'Match (crowd + taste)' pill and ring label still say the score blends crowd and taste, but the 'it is not a prediction' disclaimer becomes unreachable.
- Fix: Keep the legend visible in compact mode, and render the breakdown as a smaller version instead of hiding it.

## F-AA-6 [LOW] (Accessibility auditor, final pass)
- File: static/style.css:481 style.css:481
- Problem: In compact density the breakdown, the "How match works" legend, the hero reasons and the hint are all `display:none`. Compact users keep the "Match (crowd + taste)" label but lose the only explanation of what the percentage means. This partly undoes D14 for a user-selected mode. The same applies to tile rings in screen-reader terms: only the aria-label gives the breakdown, and there is no visible per-card breakdown.
- Fix: Keep `.score-legend` visible in compact mode. It is one collapsed line. Alternatively, show the legend link inside the About dialog.

## F-AA-7 [LOW] (Accessibility auditor, final pass)
- File: static/style.css:467-476 style.css:467
- Problem: Neighbouring bar segments are hard to tell apart without colour. Contrast between neighbours: consensus #ff5159 and taste #ff7a45 is 1.24:1, and vibe #b4b4bc and feedback #8a8a93 is 1.66:1. The swatch-to-segment mapping in the list relies on that colour alone. No information is lost, because the bar is aria-hidden and the list has every value as text. The segment `title` tooltips are mouse-only.
- Fix: Optional: add a 1 px dark gap or a pattern per segment, and drop the title attributes.

## F-IE-5 [LOW] (Integration engineer reviews the score breakdown and API)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/static/style.css 470
- Problem: Each segment has `min-width:3px` alongside `width:{pct}%` and 2px flex gaps. With 5 components and 1% shares the sum of widths can exceed the bar, so flex shrink distorts the proportions slightly. The bar is aria-hidden and the list carries the numbers, so this is cosmetic.
- Fix: Use `flex: <pct> 1 0` with `min-width:0` or drop `min-width`.
