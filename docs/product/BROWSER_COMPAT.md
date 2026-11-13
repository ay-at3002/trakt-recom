# Browser compatibility audit (gap G5)

Scope: static read of `static/index.html`, `app.js`, `directives.js`, `charts.js`, `style.css`, `tokens.css`, `fonts.css`. No browser was run. Line numbers are as of this audit.

**Evidence status.** Web search was not used. All version numbers below come from the auditor's background knowledge of caniuse/MDN data, not from a live lookup. Treat every version as UNVERIFIED until checked at caniuse.com. Behaviour claims about *this code* (what happens when unsupported) were read from the source and are firm; claims about *engine behaviour* in a real Safari/Firefox are UNVERIFIED until the manual pass in action 1.

**Bottom line.** Every feature the register worried about already degrades acceptably on current engines. No P0 blocker found. Current stable Safari 18+/26, Firefox 128+, Chrome/Edge 120+ should render the whole app. The real risk is not missing features but untested rendering differences (Safari image loading, `content-visibility`, `@property` animation), which only a manual pass can close.

## Baseline assumption
"Current" means the last two stable releases of each browser (approx. Chrome/Edge 130+, Firefox 130+, Safari/iOS 18+). Recom is served on `localhost:5173`, so the user controls the browser; iOS is only relevant if the server is exposed on the LAN (UNVERIFIED that it is; bind address not checked here).

## Support matrix

Min versions = first stable release with support. Chr/Edge share Chromium.

| Feature | Used at | Chrome/Edge | Safari (mac/iOS) | Firefox | Unsupported behaviour | Severity |
|---|---|---|---|---|---|---|
| `:has()` | style.css:149,151,153,217 | 105 | 15.4 | 121 | Lines 149-153 have a `.hero-closed` class twin (index.html:147), so hero is fine. Line 217 (`.row:has(.closed)` intrinsic size) has none: collapsed rows keep a tall placeholder when off-screen | Low |
| `inert` attribute (via Alpine `:inert`) | index.html:148,258,324-452 | 102 | 15.5 | 112 | Collapsed content stays focusable, but `.collapsible-in` gets `visibility:hidden` after the transition (style.css:164), so it is not tabbable either | Low (covered) |
| `content-visibility:auto` | style.css:213 | 85 | 18 | 125 | Property ignored; all rows render at once. Perf only, no visual change | Low |
| `contain-intrinsic-size` with `auto` | style.css:213,217 | 83 (`auto` 107) | 17.4 (UNVERIFIED) | 107 | Ignored; same as above | Low |
| `@property --p` + `conic-gradient` ring | style.css:241,245,246 | 85 | 16.4 | 128 | Unregistered `--p`: the ring still draws the correct static value from the inline `--p`; only the fill-in animation is lost (jumps). `conic-gradient` itself: 69 / 12.1 / 83 | Low |
| `color-mix()` | style.css:205,290,349,350 | 111 | 16.2 | 113 | Whole declaration dropped: affinity fill on `.tag.love i` and `.cloud-tag` background vanish, pulse glow lost. No fallback declaration present | Medium (cosmetic, pre-2023 browsers only) |
| `backdrop-filter` on `::backdrop` | style.css:375 | 76 | 18 unprefixed (`-webkit-` before) | 103 | No blur behind dialog; scrim colour still applies | Cosmetic |
| `<dialog>.showModal()` | index.html:110,470; app.js:317-324 | 37 | 15.4 | 98 | `showModal` is undefined, click throws, Hidden titles dialog never opens | Medium on old only, none on current |
| `IntersectionObserver` (`threshold`, `rootMargin`) | directives.js:8,20 | 51 | 12.1 | 55 | Feature-detected (lines 7,19): falls back to instant reveal / immediate mount | None |
| `scrollbar-width`, `scrollbar-color` | style.css:189,221 | 121 | 18.2 (`scrollbar-color` UNVERIFIED) | 64 | Default OS scrollbar on tracks. `.chips` has a `::-webkit-scrollbar` fallback (line 190); `.track` has none | Cosmetic |
| `text-wrap: balance` / `pretty` | style.css:114,128,280 | 114 / 117 | 17.5 / 26 | 121 / no | Ignored; normal wrapping | Cosmetic |
| `aspect-ratio` | style.css:142,230 | 88 | 15 | 89 | `.poster-wrap` is sized only by aspect-ratio and its poster is `position:absolute`, so tile collapses to 0 height. Needs <2021 browser | Low |
| `grid-template-rows: 1fr`/`0fr` transition | style.css:161-164 | 107 | 16 | 66 | Collapse snaps instead of animating; still functions | Cosmetic |
| `dvh` / `svh` units | not used (only `vh`: style.css:112,378) | n/a | n/a | n/a | n/a. On iOS the `50vh` dialog list and `14vh` connect margin ignore the dynamic toolbar; harmless | None |
| `font-variant-numeric: tabular-nums` | style.css:295,306,335,345 | 52 | 9.1 | 34 | Ignored; digits slightly jitter | None |
| `fetchpriority` | index.html:156,175,266 | 101 | 17.2 | 132 | Attribute ignored; image still loads. Bound as `null` for off-screen tiles (index.html:266) so Alpine removes it | None |
| `loading="lazy"`, `decoding="async"` | index.html:91,156,175,266 | 77 / 65 | 15.4 / 11.1 | 75 / 63 | Eager load of all posters on old engines | Low |
| `inset`, flex `gap`, `:focus-visible` | style.css throughout (e.g. 122,38,18) | 87 / 84 / 86 | 14.1 / 14.1 / 15.4 | 66 / 63 / 85 | `:focus-visible` rule at style.css:19 is a selector list, so an unsupported selector drops the whole rule; default ring is used. `gap` loss removes spacing on <2021 Safari | Low |
| `mask-image` | style.css:189 | 120 (prefixed earlier) | prefixed present | 53 | `-webkit-` twin is present; fade edge only | None |
| Range slider styling | style.css:181-185 | pseudo `-webkit-` | `-webkit-` | `::-moz-range-*` present | Both engines are styled; checked | None |
| `-webkit-line-clamp` box | style.css:140,251,260,263 | all | all | 68 | Unprefixed `line-clamp` is not used; prefixed form works everywhere current | None |
| Optional catch binding, `?.` | app.js:9,251 | 80 / 91 | 13.1 | 58 / 74 | Syntax error on older engines, whole script fails. Alpine 3.14 has similar floor | None |
| Alpine `@click.outside` | index.html:75 | JS, no browser dep | JS | JS | Document-level click listener. Known iOS Safari quirk: clicks on non-interactive elements may not reach `document` (UNVERIFIED). A `@focusout` backup exists on the same element | Low |
| `matchMedia`, `prefers-reduced-motion`, `prefers-color-scheme`, `(hover: none)` | index.html:13; directives.js:3; style.css:268,440 | all | all | all | none | None |
| Self-hosted WOFF2 variable font | fonts.css:2-3 | 36+ | 12+ | 39+ | `font-weight: 400 800` range syntax needs variable-font support (Chrome 62, Safari 11, Firefox 62); else falls back to system font | None |

## Findings that matter

1. **Where degradation is not graceful:** `color-mix` (no fallback declaration), `aspect-ratio` posters (collapse), `showModal` (throws). All only affect browsers from before about 2021 to 2023, so none is a release blocker for a CEO on a current Mac.
2. **Good as built:** IntersectionObserver is feature-detected, hero `:has()` has a class fallback, collapsed content hides via `visibility`, slider has both engine pseudos, both `mask-image` prefixes exist.
3. **Image reveal in Safari is UNVERIFIED.** Posters start at `opacity:0` and rely on a `.loaded` class (style.css:237) combined with `loading="lazy"` inside `content-visibility:auto` rows. This combination is the likeliest place for an engine-specific bug (never-loaded images staying invisible). Needs a real Safari and Firefox look.
4. **`@property` fill animation** (style.css:245-246): runs on the main thread by design (comment at line 242); in Safari 16.4+ and Firefox 128+ it should work, jump-cut otherwise. UNVERIFIED visually.
5. **`color-mix` with a nested `calc()` percentage** (style.css:290) is the least common syntax here. Whether Safari and Firefox accept it identically is UNVERIFIED.
6. `.track` scrollbar: no `::-webkit-scrollbar` styling, so Safari before 18.2 shows the native scrollbar in the tile rows. Cosmetic.

## Prioritised fix list

| Pri | Fix | Concrete change | Effort |
|---|---|---|---|
| P1 | Run the manual cross-browser pass (no code change) | Safari macOS, Firefox, Chrome, Edge: home rows, hero collapse, Collapse all, hidden-titles dialog, search dropdown, Insights page (rings, gauges, radar), dark and light theme, reduced motion. Include a cold-cache load to check poster reveal | 1-2 h |
| P1 | Poster reveal safety net | Verify the `.loaded` path on cached images in Safari and Firefox; if any stay invisible, set it also in an `img.complete` check on mount | Small, only if the test fails |
| P2 | `color-mix` fallback | Put a plain `rgba()` declaration before each `color-mix` line (style.css:205,290) so unsupported engines keep a tint; `@supports (background: color-mix(in srgb, red, blue))` for the dynamic cloud weights | 15 min |
| P2 | `aspect-ratio` fallback | `@supports not (aspect-ratio: 1)` block with `padding-top: 150%` on `.poster-wrap` and `.hero-poster` | 15 min |
| P2 | `showModal` guard | In the click handler, `$refs.hiddenDlg.showModal?.() ?? $refs.hiddenDlg.setAttribute('open','')` | 10 min |
| P2 | Declare supported browsers | Add a "Supported browsers" line to README: Safari 17+/18, Firefox 121+, Chrome/Edge 120+ (conservative, covers `:has`, `text-wrap`, `scrollbar-width`) | 10 min |
| P3 | `.row:has()` fallback | Add a `.row-closed` class from `isCollapsed(row.id)` (as already done for hero) | 15 min |
| P3 | Track scrollbar | Add `::-webkit-scrollbar` styling for `.track` | 10 min |
| P3 | iOS `@click.outside` | Test on a real iPhone if the server is ever exposed on LAN; the `focusout` backup probably covers it | 20 min |
| P3 | Dynamic viewport units | Optional: swap `vh` for `dvh` with a `vh` fallback line at style.css:112,378 | 10 min |

## Follow-up actions

| # | Action | Suggested owner |
|---|---|---|
| 1 | Run the manual cross-browser pass in Safari, Firefox and Edge and record results in this file | Cross-browser auditor / QA team |
| 2 | Verify every version in the matrix against caniuse (web search was unavailable) | Cross-browser auditor |
| 3 | Add the three small fallbacks (`color-mix`, `aspect-ratio`, `showModal` guard) | Frontend engineer |
| 4 | Add the supported-browser statement to README and RELEASE_READINESS (close G5) | Release engineer |
| 5 | Decide whether iOS or LAN access is in scope for v1; if yes, test on a real device | CPTO |
| 6 | Add a browser smoke test to the G10 end-to-end suite (WebKit and Firefox via Playwright) | Backend and QA team |
