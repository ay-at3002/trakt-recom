# Final work order: frontend

Required: every HIGH and MED. LOW only where cheap. SHARED = do only your files' part. Verify each claim by reading the code first; reject wrong ones with evidence.

## F-AA-1 [HIGH] SHARED (Accessibility auditor, final pass)
- File: static/style.css:290, static/index.html:505 style.css:290
- Problem: The About dialog's links ("Third-party notices", "trakt.tv") look like plain text. The global rule `a{color:inherit;text-decoration:none}` applies, and `.link` only has a :hover rule (underline and red). At rest each link has the same colour as the surrounding `.about-dlg p` text (text-2) and no underline. The only separator is a " · ". This fails WCAG 1.4.1 Use of Color (Level A). The third-party notices are the only route to the licence text, so sighted keyboard and low-vision users cannot tell the links exist.
- Fix: Give `.link` a resting style: `text-decoration: underline; text-underline-offset: 2px;`, and optionally `color: var(--text)`. Keep :hover as it is. Do the same for any other `.link` use.

## F-AE-1 [HIGH] (API engineer reviews the new interface and fallbacks)
- File: static/index.html 36 (body x-cloak), 17-21 (banner); static/app.js:51
- Problem: The script-failure banner lives inside the Alpine-controlled body, and the body carries x-cloak, which style.css hides with display:none !important until Alpine initialises. If alpine.min.js fails (404, SRI hash mismatch) or app.js fails to parse or define app(), Alpine never starts or aborts, x-cloak is never removed, and the user gets a blank page with no banner. `degraded` only detects a missing directives.js flag or Charts, the two cases where the page still works. The banner promises 'Part of the page did not load. Reload to fix it.' and cannot appear in the cases that matter.
- Fix: Add a failure path outside Alpine. For example a small inline script or noscript-style static banner, shown by a timeout or window load check when window.Alpine or window.app is undefined. Alternatively drop x-cloak from body and cloak only the dynamic sections. Add a test for the fallback.

## F-AA-2 [MED] SHARED (Accessibility auditor, final pass)
- File: static/index.html:36, static/style.css:4 ([x-cloak]) index.html:36
- Problem: The script-failure banner only covers directives.js and charts.js. It is an Alpine-rendered element that `app.init()` reveals. If alpine.min.js or app.js fails to load, `app()` throws, or JavaScript is off, `<body x-cloak>` stays `display:none !important`. The skip link, banner, footer and About button are all hidden. The user gets a blank page with no message, and the sighted and screen-reader experience is the same. There is no `<noscript>` and no static fallback outside Alpine. This is the most likely failure mode, and the new banner does not cover it.
- Fix: Add a `<noscript>` message. Add a small inline script, or a CSS animation timeout, that un-cloaks a static "Recom needs its scripts to load. Reload" notice (`role=alert`) if Alpine has not initialised after a few seconds. Put it outside the x-cloak body content.

## F-AA-4 [MED] (Accessibility auditor, final pass)
- File: static/index.html:248-254 index.html:248
- Problem: The new truthful loading copy ("Syncing your Trakt history... up to about 20 seconds") sits inside a `<section aria-busy="true" aria-label="Loading">` with no live region. `aria-busy` does not announce, and `say()` is never called for load start or load complete. A screen-reader user pressing Reload or opening the app after a 20 s first sync hears nothing at start or finish, which is a WCAG 4.1.3 Status Messages gap. The same applies to the 20 s sync message itself.
- Fix: Put the sync sentence in a `role="status"` element that is always in the DOM, with its text bound to the loading state. Call `say('Recommendations loaded')` when the first rows arrive.

## F-AE-3 [MED] (API engineer reviews the new interface and fallbacks)
- File: static/index.html 48-51, 137-160
- Problem: The breakdown is shown only for the hero. Tiles expose it only through the ring's aria-label and title, which are inaccessible to touch users and not visible on hover. The `labels` object that engine.py builds per item (for example 'Community rating 8.1' and 'Close to X') is never read by app.js: breakdown() puts it into `note`, and nothing renders `note`. The extra payload is dead data.
- Fix: Render `p.note` in the hero list as a title or secondary text, or stop sending `labels`.

## F-AE-4 [MED] (API engineer reviews the new interface and fallbacks)
- File: static/app.js 356-362
- Problem: ringLabel says 'mostly Crowd rating 31%, Your taste 29%', which is false when the top two parts are well below a majority. It also lists the feedback share with the generic label 'Your likes and dislikes' when feedback exists but has no similar title (fb_score is 0.5, a neutral term). Percentages are shown for it as if it were a real signal.
- Fix: Say 'largest parts: ...' or drop 'mostly'. Hide the feedback and vibe parts when they are neutral (fb_score of 0.5 with no nearest title).

## F-AA-5 [LOW] (Accessibility auditor, final pass)
- File: static/index.html:163,173,319 index.html:173
- Problem: The heading hierarchy skips levels. The hero title is h1, and the new breakdown title is `<h3>` with no h2 between them. The Insights view also has an h1 and the dialogs use h2. Heading-navigation users see h1 then h3 (WCAG 1.3.1 best practice, not a hard failure).
- Fix: Make `.breakdown-title` an h2, or a non-heading element with a `<p>` styled the same way plus `role="group"` and `aria-labelledby`.

## F-AA-8 [LOW] (Accessibility auditor, final pass)
- File: static/app.js:365-372 app.js:365
- Problem: The fallback path for browsers without `HTMLDialogElement.showModal` adds the `open` attribute only. There is no Escape handler, no focus move into the dialog, no focus trap and no inert background. `_opener` is also only restored on the Close button. Native dialogs, which all current browsers support, are fine, so this affects only an obsolete-browser fallback.
- Fix: Either drop the fallback and require native dialog, or add an Escape keydown handler, an initial focus call and focus return on every close path.

## F-AA-9 [LOW] (Accessibility auditor, final pass)
- File: static/index.html:122-126 index.html:122
- Problem: The banner text "Part of the page did not load." does not say which part failed (charts or the row loader), and it does not say the page is working in a reduced mode. The Reload button is keyboard-focusable, and `role=alert` on an element revealed after load announces correctly, so this is only a clarity gap for users who cannot see what is missing.
- Fix: Name what is degraded: "Charts did not load" or "Some rows may load slowly".

## F-AE-5 [LOW] (API engineer reviews the new interface and fallbacks)
- File: static/index.html 49
- Problem: Heading order. The hero h1 is followed directly by an h3 ('What this match is made of') with no h2 between them. The row titles are in h2 buttons (with an unbalanced </h2> in the markup around line 141 of the reviewed output, which is worth checking separately).
- Fix: Use a div or p with an aria-labelledby, or an h2. Verify that the row-head h2 open tag actually exists.

## F-AE-6 [LOW] (API engineer reviews the new interface and fallbacks)
- File: static/index.html 129
- Problem: The skeleton copy 'Syncing your Trakt history. The first sync can take up to about 20 seconds' shows whenever `loading && !rows.length`. That includes the first time the user switches to the other kind (movies or shows) or retries after an error, where it is not a first sync. The copy is only truthful on the very first load.
- Fix: Gate the sentence on a first-sync flag (profile null and no cache entry for any kind) and use neutral copy otherwise.

## F-AE-7 [LOW] (API engineer reviews the new interface and fallbacks)
- File: static/app.js 365-371
- Problem: In the no-<dialog> fallback, openDlg stores one shared `_opener`, but nothing handles Escape or backdrop close, so the fallback dialog can only be closed with the button. Focus is only restored from closeDlg.
- Fix: Add an Escape keydown handler for the fallback path, or accept that the legacy path has no Escape support and document it.

## F-RE-4 [LOW] (Release engineer, final pass)
- File: /Users/ayushatray/Documents/GitHub/trakt-recom/README.md 54
- Problem: The task's documented command 'node --test tests/js' fails on this machine with Node v22.17.1 (not ok 1 - tests/js, MODULE_NOT_FOUND for the directory, 0 pass 1 fail). A maintainer who types the directory form, as the review instructions did, sees a red suite. README and bin/check use the glob form tests/js/*.test.js, which works (45 pass). The test_release assertion on bin/check also hard-codes the glob string.
- Fix: Keep the glob everywhere, and state in README and CONTRIBUTING that the directory form fails on Node 22. Add an engines note (Node 18 or later, glob form), or add a tests/js/package.json test script.
