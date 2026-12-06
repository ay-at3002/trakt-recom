# Recom for Trakt

Personal recommendations from your Trakt ratings and watch history. It builds a time-decayed taste profile and shows
strategy rows (top picks, watchlist, because you rated X, top genres, actors, niches, trending, most anticipated, in
theaters, hidden gems), a vibe filter, feedback that changes the ranking, a title search, and an Insights dashboard.
It runs on your own machine. The server uses only the Python 3 standard library. Version: see `VERSION` (0.11.0).

**Vibe filter.** Type what you feel like watching into the vibe box. Separate several vibes with commas ("scary, funny"; `;`,
`/`, `+`, `|` and the words "and" and "but" also work, up to 6 including the chips). With no separator at all the text is split into
vibes for you, longest match first: "scary feel good" is *scary* plus *feel good*, "dark comedy" stays one vibe, filler such as
"something" is dropped, and words nothing recognises are grouped into one keyword vibe. Each vibe is understood in this order: an exact Trakt tag
("dark comedy" is `dark-comedy`), a mood word ("scary", "cozy", "mind-bending", "tearjerker" map to weighted tags such as `horror`
and its sub-genres, `iyashikei`, `surreal`), a two-word phrase ("feel good" is read as one phrase, not the word "good"), plurals
("zombies" is `zombie`; "sword and sorcery" stays one vibe) and parts of tags ("robot" finds `giant-robot`). A misspelt word one typo away from a word Recom knows is read as that word: two neighbouring letters swapped in a word of five letters or more ("scray" is *scary*), or one letter added, dropped or changed when the longer word has six or more ("horor" is *horror*, "thriler" is *thriller*). The first letter must match, and words Recom already understands or that appear in any candidate's title, tagline or overview are never changed, so "scarf" stays "scarf" and "stone age" is not read as *stoner*. The tags shown for a vibe are ordered by weight, then by how many candidate titles carry them, so "scary" leads with `horror` rather than a rare tag. Standard library, no model. The mood lexicon includes everyday words ("nervous" is *tense*, "lonely" is *sad*, "calm" is *cozy*), subjects people name a story by ("shark movies" is `animal-attack`, "cowboy stories" is `western`, "prison break", "dogs", "ninja", "casino"), kinds of programme ("standup", "nature documentary", "dating show") and situations ("date night", "family movie night", "rainy day", "something to fall asleep to", "late night"). "Late night" reads as dark and edgy (`psychological-thriller`, `horror`, `cult`) and also lists `talk-show` and `stand-up-comedy`, but it only shows what is in your candidate pool, which may hold no talk shows. Filler such as "movies", "shows", "story", "about" and "based" is dropped, so "based on a true story" is read as *true story* (`docudrama`, `true-crime`, `documentary`). A tag you type as such ("documentary") is always shown first, a specific word such as "heist", "spy" or "detective" fits only titles carrying its own tag and its closest siblings ("spy" also fits `spy-thriller`, "detective" fits `amateur-detective`, "documentary" its sub-documentary tags); broader related tags (`crime`, `organized-crime`...) still show and rank but stay below the fit line, so "heist" does not list every crime title, and tags of equal weight appear most common first, then general before specific. A word nothing recognises is searched for in the title,
tagline and overview at a lower weight. A title's vibe score is the mean, over your vibes, of how well it fits each one, so titles
that fit all of them rank first. The "Matches your vibe" row only lists titles that fit at least one vibe and is left out when fewer
than four fit, so it is never padded with unrelated titles; it is built before the top picks, so top picks cannot empty it, and it is shown first when a vibe matches something, so the first title is the best vibe match. A vibe
nothing matches is listed with 0 titles ("meditative" can show nothing for movies today, because the tags that mean it are rare there) and does not change any score. The page shows how each vibe was read (the tags and how many titles
fit) in plain words, also for chips on their own; screen readers get one spoken summary after you stop typing, not one per keystroke. While the server is still finding more titles for a thin vibe the page says "Still looking for more titles that fit", asks again after a few seconds (twice at most) and tells screen readers once. A title says "Fits your vibe: scary, funny" or "Vibe match N%". Everything is local; nothing is sent anywhere.

Recom never writes to your Trakt account. Like, not for me and already seen are stored locally in `feedback.json`.

A plain click on a poster, title, the hero or a search result opens a title details dialog in the page (overview, tags, the
match breakdown and feedback buttons); a modified click (Cmd/Ctrl/middle click) opens Trakt in a new tab.

Source: https://github.com/ay-at3002/trakt-recom (public). Local data and credentials never leave your machine; see Privacy and
Contributing.

## Screenshots

![Recom For you page, dark theme: top pick hero and the first recommendation rows](docs/images/for-you-dark.png)

*For you, dark theme (the default): the top pick with its match breakdown, the vibe and taste controls, and the first row.*

![Recom For you page, light theme](docs/images/for-you-light.png)

*The same page in the light theme.*

![Title details dialog showing the match breakdown and feedback buttons](docs/images/title-detail.png)

*Title details: overview, tags, what the match is made of (crowd rating, your taste, Trakt signals) and feedback buttons.*

![Insights dashboard with taste radar, rating histogram, decades, languages and activity](docs/images/insights.png)

*Insights: what the model learned about you, how you rate and how healthy the recommendations are.*

![Vibe box with the text "scary" re-ranking the rows](docs/images/vibe-scary.png)

*A vibe in action: typing `scary` shows how it was read (horror, supernatural-horror, psychological-horror and more) under the box, puts a "Matches your vibe" row first and adds a Vibe share to the match.*

<img src="docs/images/for-you-mobile.png" alt="Recom on a 375 px wide phone screen" width="280">

*The same page at phone width (375 px).*

Artwork is blurred in these screenshots; the app shows real posters from Trakt.

## Requirements

- Python 3.10 or later (standard library only, no `pip install`). Developed and tested on 3.13.9. The 3.10 floor is inferred from the
  single-argument `traceback.print_exception` calls in `server.py` and has not been tried on 3.10 (UNVERIFIED).
- A Trakt account and a Trakt API application (client id only; there is no client secret).
- A browser (see Supported browsers).
- Optional: Node.js and git, only for the JS tests and `bin/check` (the secrets guard needs git). The JS tests were run on Node 22.17.1;
  no older version was tried (UNVERIFIED).

## Setup

1. Create an app at https://trakt.tv/oauth/applications. Set the redirect URI to exactly
   `http://localhost:5173/callback` (the port and URI are hard-coded in `server.py` and `trakt.py`).
2. Create a file named `.env` in the repo root with one line. The line must start with `TRAKT_CLIENT_ID=`
   (no quotes, no `export`):

   ```
   TRAKT_CLIENT_ID=your_client_id
   ```
3. Start the server and open http://localhost:5173, then choose **Connect Trakt**:

   ```bash
   python3 server.py          # foreground
   bin/recom start            # or in the background, see below
   ```

The first sync can take up to about 20 seconds (measured at 12 to 15 s on one account, before the watchlist and box office fetches were
added). After that the cache in `cache/` is kept, so a restart costs one Trakt call (the activity check) plus any tier that has gone
stale: the catalog tier after 30 minutes, your history after 6 hours or when Trakt reports new activity, related titles and cast after
24 hours. While the server runs, a background poller checks Trakt's activity marker every 60 seconds, and the page re-checks it when you
return to the tab after 30 seconds, so titles you just watched drop out of the rows.

Use `http://localhost:5173` or `http://127.0.0.1:5173`. The server listens on IPv4 loopback only, so nothing on your network can reach
it and `http://[::1]:5173` is refused. A request that carries any other `Host` header gets HTTP 403 by design (a defence against DNS rebinding).

## Scripts

| Command | What it does |
|---|---|
| `bin/recom start` | Starts `python3 -B server.py` in the background under `umask 077`. Writes `.run/recom.pid` and `.run/recom.log` (the log is rotated to `recom.log.1` at start when it is over 5 MB). Refuses to start if `.env` is missing or port 5173 is in use, and waits up to 20 s for the port to answer. |
| `bin/recom stop`, `status` | Check that the pid file belongs to this repo's `server.py` first (a stale pid file is removed and nothing is signalled), then stop (waiting up to 5 s) or report pid and version. |
| `bin/recom logs`, `logs -n N` | Follow the log, or print the last N lines and return. |
| `bin/recom backup` | Copies `feedback.json` (the only data Recom cannot rebuild) to `~/Backups/recom/` (override with `RECOM_BACKUP_DIR`), mode 0600, keeps the last 5. Refuses a directory inside the repo and refuses a file that Recom itself would not load (corrupt, malformed or newer), so a bad file never replaces a good backup. |
| `bin/check`, `bin/check py`, `js`, `secrets` | Pre-commit checks, stopping at the first failure: Python tests plus a compile check (`py`), `node --check` on the JS files plus the JS unit tests (`js`), and a secrets guard (`secrets`; needs `git`). With no argument it runs all three (needs `node` and `git`). The guard fails if a secret-named file (`.env*`, `tokens*.json`, `feedback.json*`, `*.pem`, `*.bak`, `*.tmp`, `cache/`, `.run/`) is tracked, staged, or untracked and not ignored, and checks that nine sample paths are git-ignored. It then scans the staged diff and fails if it contains the Trakt client ID from `.env`, an OAuth token, or something shaped like an API key. Last, it warns (without failing) when code under `*.py`, `static/` or `bin/` is staged without a `README.md` change. It does not scan git history. The test runs get no `GIT_*` environment variables (git sets `GIT_DIR` and `GIT_INDEX_FILE` while a hook runs, and temp-repo tests that inherited them acted on the real repo); the compile check includes `vibes.py`; in a linked worktree (no `.env` of its own) the client-ID scan reads the main worktree's `.env`. |
| `bin/vibe-eval`, `--json`, `--min-recall X` | Offline evaluation of vibe understanding (standard library, no network, no cache): runs `vibes.resolve_all` on the 42 hand-labelled terms in `tests/data/vibe_eval.json` (moods, phrases, multi-vibes, plurals, typos, words outside the lexicon) and prints, per term and overall, whether it resolved, recall and precision of the tags the UI would show (top 6 per vibe) against the labels, P@3 and P@6 (labelled tags among each vibe's first 3 or 6, over 3 or 6), and the terms that resolve to nothing. A unit test keeps overall recall above a floor. Results and the decision on Laya: `docs/product/VIBE_EVAL.md`. |
| `bin/vibe-eval-laya` | Research probe, not used by the app or the tests: asks the local Laya classifier (needs `/opt/anaconda3` with the `laya` package) to pick a genre family for the same terms and prints accuracy, load time, latency and memory. The server never imports Laya. |
| `bin/check install-hook` | Installs `bin/check` as the git pre-commit hook; refuses to overwrite an existing hook. |

`.run/`, `cache/`, `tokens.json`, `feedback.json` and the other local files are in `.gitignore`.

## Tests

```bash
python3 -B -m unittest discover -s tests     # 163 tests, offline, about 5 s
node --test tests/js/*.test.js               # 45 tests, no npm packages
bin/check                                    # both, plus compile check and secrets guard
```

Use the glob form for Node: `node --test tests/js/` (a directory) fails with `MODULE_NOT_FOUND` on Node 22. Counts were taken by running
the suites while writing this file; the unittest run prints the current number. No test touches the network. There is no automated
end-to-end browser test.

**State when this file was revised: the 45 JS tests pass; of the 163 Python tests, 162 pass and 1 fails.** The tree was being edited by
other people while this was written (135 tests became 147 and then 163 between runs, and a different set failed each time), so treat these
numbers as a snapshot and re-run. The open failure is `test_every_static_class_in_index_html_has_a_rule`: the new title details dialog uses
CSS classes that have no rule yet. Other failures seen earlier in the same session (stale tests, and two new `bin/` tests) did not occur in
the last run.

## Supported browsers

Only one engine has been exercised: the Chromium in the development app (exact version not recorded). The minimums
below are the compatibility audit's conservative recommendation (`docs/product/BROWSER_COMPAT.md`) and are all
UNVERIFIED (taken from background knowledge, not checked against caniuse, and not tested in these browsers):

- Chrome and Edge 120 or later (UNVERIFIED)
- Firefox 121 or later (UNVERIFIED)
- Safari 17 or later, macOS and iOS (UNVERIFIED; the audit expects Safari 18 or later to render everything)

Phones and tablets are not a target. The server listens on `localhost` only.

## Privacy

What contacts the network:

- **`api.trakt.tv`**, from the Python server only: your history, ratings, watchlist, Trakt's recommendations and
  related titles, search text you type in the header search box, and the OAuth token exchange. Requests carry your
  client id and your access token. Recom only reads from Trakt; the only POSTs it sends are OAuth token calls.
  One more request shape is public and tokenless: when a vibe has fewer than 20 fitting titles, a background worker asks
  Trakt for `/{shows|movies}/played/all?genres=<tag>` (or `subgenres=<tag>`), `limit=100`, for that vibe's strongest tags
  (at most 3 per vibe, at most 6 per run). Only a tag name from Trakt's own tag list is ever sent: the words you typed, your
  history and your token never leave the machine on this path. The answer is cached in `cache/` as `fill`, kept to the
  50 best-voted titles for each of at most 40 tags (least recently used tags drop out) and refreshed after 24 hours, which
  keeps it a few hundred rows rather than a browsable catalogue. Fill titles pass the same seen/hidden gate and leak guard
  as every other candidate. `/api/recs` carries `filling: true` while a fetch is pending. Trakt can see which tag was
  requested (and, as with every call, your IP address and client id), so a vibe's tag names are the only thing this path
  discloses. At most 30 such requests go out per 10 minutes, and a vibe led by `talk-show`, `musical` or `medical-drama` is never filled (the fetched titles were too loose).
  A fetched title joins a vibe only if it carries the vibe's top tag and, when the vibe has two or more strong tags,
  one more of them; when the pool already holds 4 or more fits for the vibe, pool titles are listed before fetched ones.
- **`trakt.tv`**, from your browser: the OAuth sign-in page when you choose Connect Trakt, and any link you click
  (Open on Trakt, your profile, actor pages), which opens in a new tab.
- **Trakt's poster and artwork CDN** (`*.trakt.tv`), from your browser: poster, fanart and logo images. The page's
  Content-Security-Policy allows images only from itself, `*.trakt.tv` and `data:`, and sends no Referer.

The local API: Recom assumes one user on a machine they control. The server answers on `localhost` only and checks the
Host and Origin of each request. Every `/api/*` request (the page's own fetches send it) must also carry an
`X-Recom: 1` header; a request without it gets a 403, so `curl localhost:5173/api/recs` needs `-H 'X-Recom: 1'`. Anything
else running as you on the same machine can still call the API; that is outside what a local-first tool protects against.
Outbound requests to Trakt do not follow redirects, so your token and client id are only ever sent to `api.trakt.tv`.

What does not:

- No analytics, telemetry or event log (a local event log is planned, not built).
- No CDN scripts or fonts: Alpine.js 3.14.1 and the Figtree font are served from `static/`. The page's
  `connect-src` is `'self'`, so scripts on the page can only call the local server.
- Nothing is written to your Trakt account.

What is stored locally (all gitignored): `.env`, `tokens.json` (mode 0600), `feedback.json` (and `feedback.json.v<N>.bak`, written only
before a schema migration), `cache/` (directory 0700, files 0600), and `.run/` (pid file and log; the log holds server error output). In your browser's localStorage: theme, density, collapsed panels, last view, last kind and
taste memory.

Recom uses Trakt but is not endorsed or certified by Trakt. Licences for the bundled files are in
`static/notices.txt` (also linked from the About dialog).

## Licence and Trakt terms

Recom's own code and docs are under the [MIT licence](LICENSE). Bundled files keep their own licences (Alpine.js MIT, Figtree
SIL OFL 1.1; see `static/notices.txt`).

Trakt's rules still apply to anyone running it. Each user registers their own Trakt API app and uses it for personal,
non-commercial use (Trakt Terms of Use section 5 and the API Use Policy). The repo holds no Trakt data, posters or artwork:
`cache/` is git-ignored and test fixtures are synthetic. Do not commit or redistribute cached Trakt data or images, and do not use
the Trakt logo as Recom's identity. The name "Recom for Trakt" only says which service it works with. The UI's Trakt-like colour
scheme is an open trade-dress question (see `docs/product/COMPLIANCE.md`).

## Troubleshooting

| Symptom | Cause |
|---|---|
| "Login failed or expired" page | The sign-in was cancelled, took longer than 10 minutes, or the server restarted in between (pending sign-in states live in memory). Choose Try again. |
| Connect screen reappears | Trakt rejected the token refresh (HTTP 400 or 401), or `tokens.json` is unreadable. Sign in again. A network blip is not a logout: the app keeps working and retries. |
| "server not configured" | `.env` is missing. |
| Wrong host gives 403 | Open the app at `localhost:5173` or `127.0.0.1:5173`. |
| Liking or hiding a title fails with "Couldn't save feedback" | `feedback.json` may be corrupt, have a malformed entry, or come from a newer Recom (the API answers HTTP 500 "feedback.json is unreadable"; the page shows only its generic toast). The file is never overwritten. Recommendations still load, but without your feedback, and the page does not say so (`/api/recs` reports it in `metrics.feedback_error`). Copy a backup made earlier by `bin/recom backup` over `feedback.json`. |
| "feedback limit reached" (HTTP 409) | At most 5000 feedback entries per kind. Clear some entries (undo, or restore from the hidden titles list). |
| `bin/recom start` says the port is in use | Another process holds port 5173; the port is fixed. `lsof -nP -iTCP:5173 -sTCP:LISTEN` shows it. |
| `bin/check` stops at the Python tests | The failing tests listed under Tests, until they are fixed. |

## Contributing

- Branch from `main` (`feat/...`, `fix/...`, `chore/...`), push the branch and open a pull request into `main`. Keep `main` releasable.
- Run `bin/check install-hook` once per clone. The hook runs `bin/check` on every commit: tests, the secrets guard, a scan of the
  staged diff for the client ID, tokens and API keys, and a reminder when code changes without a README update.
- Never commit `.env`, `tokens*.json`, `feedback.json`, `cache/` or `.run/`. They are git-ignored and the hook refuses them.
- Update this README in the same change whenever behaviour, setup, scripts or endpoints change.

## Docs

- [Architecture, scope freeze and plan](docs/ARCHITECTURE.md)
- [Low-level design](docs/LLD.md)
- [QA checklist](docs/product/QA_CHECKLIST.md) (what QA runs on every PR, including browser acceptance)
- [Standout feature proposals](docs/product/STANDOUT_FEATURES.md) (14 ideas, top 5 ranked, and what to build first)
- [Release briefs](docs/product/releases/) and the release scoping process (`docs/product/PROGRAM.md` section 12)
- [Changelog](CHANGELOG.md) and the product docs in `docs/product/` (decision log, operations runbook, release gates)
