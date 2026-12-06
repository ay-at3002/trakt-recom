# Recom for Trakt

**Personal movie and TV recommendations from your own Trakt history, running on your own machine.**

![Recom For you page, dark theme: top pick hero and the first recommendation rows](docs/images/for-you-dark.png)

- **Learns your taste** from your Trakt ratings and watch history, with recent ratings counting more.
- **Rows for every mood:** top picks, your watchlist, "because you rated X", trending, hidden gems and more.
- **Vibe search:** type "scary", "date night" or "scray" and the rows re-rank to fit.
- **Feedback that sticks:** like, "not for me" and "already seen" change what you are shown.
- **Local and read-only:** nothing is written to your Trakt account, and there is no analytics.

Version: see `VERSION` (0.11.0). Source: <https://github.com/ay-at3002/trakt-recom> (public, [MIT](LICENSE)).

## Quick start

You need Python 3.10 or later (no `pip install`), a free Trakt account and a recent browser (only Chromium has been tried; see [supported browsers](docs/REFERENCE.md#supported-browsers)).

1. **Create a Trakt app** at <https://trakt.tv/oauth/applications>. Set the redirect URI to exactly
   `http://localhost:5173/callback`. You only need the client id; there is no client secret.
2. **Save the client id** in a file named `.env` in the repo root, as one line with no quotes:

   ```
   TRAKT_CLIENT_ID=your_client_id
   ```
3. **Start the server** in the background:

   ```bash
   bin/recom start      # or: python3 server.py (runs in the foreground)
   ```
4. **Open <http://localhost:5173>** and choose **Connect Trakt**. The first sync takes up to about 20 seconds.

Stop it with `bin/recom stop`. More on setup, caching and troubleshooting: [docs/REFERENCE.md](docs/REFERENCE.md).

## Using it

### Rows

- **Shows / Movies** switch at the top. Each has its own rows: top picks (the hero at the top), watchlist, because you rated X,
  top genres, actors, niches, trending, most anticipated, in theatres and hidden gems.
- Every title shows a **match percentage**. It is mostly the community rating; your taste, Trakt's own signals, any vibe and your
  likes and hides adjust it. It is not a promise you will enjoy a title.
- Click a poster or title for **details**: overview, tags, what the match is made of, and feedback buttons. Cmd/Ctrl-click opens Trakt.

![Title details dialog showing the match breakdown and feedback buttons](docs/images/title-detail.png)

### Vibe search

Type what you feel like watching into the vibe box.

- Use commas for several vibes ("scary, funny"), or just type them and Recom splits them.
- It understands **moods, tags, phrases, subjects, kinds of show and situations**, and forgives small typos.
- A **"Matches your vibe"** row appears first when enough titles fit, and the page tells you how it read each vibe.
- If a vibe fits few titles, Recom **fetches more from Trakt in the background** and says it is still looking.
- If nothing fits, it says so instead of showing unrelated titles.
- Vibe text never leaves your machine; for the background fetch only tag names are sent. (The header title search does send its text to Trakt.)

| You type | Recom reads it as |
|---|---|
| `scary` | horror and its sub-genres (`horror`, `supernatural-horror`...) |
| `scary, funny` | two vibes; titles that fit both rank first |
| `scray` | a typo, read as *scary* |
| `date night` | a situation: romantic comedy, romantic drama |
| `zombies` | the tag `zombie`; fetches more titles if few fit |
| `xyzzy` | unknown word: searched in titles, and "nothing fits" if nothing matches |

![Vibe box with the text "scary" re-ranking the rows](docs/images/vibe-scary.png)

All the rules (typos, tag order, scoring, fill limits) are in [docs/VIBES.md](docs/VIBES.md).

### Feedback

- **Like**, **Not for me** and **Already seen** change the ranking. Hidden titles can be restored from the hidden list.
- Feedback is stored only on your machine, in `feedback.json`. Back it up with `bin/recom backup`.

### Search

- The search box in the header finds any show or movie and shows how well it fits you, using the same scoring as the rows.

### Insights

- The **Insights** tab shows what Recom learned about you: taste radar, rating histogram, decades, languages, activity and
  how healthy the recommendations are.

![Insights dashboard with taste radar, rating histogram, decades, languages and activity](docs/images/insights.png)

Light theme and phone width also work:

<img src="docs/images/for-you-light.png" alt="Recom For you page, light theme" width="480"> <img src="docs/images/for-you-mobile.png" alt="Recom on a 375 px wide phone screen" width="150">

Artwork is blurred in these screenshots; the app shows real posters from Trakt.

## Privacy and safety

- **Read-only:** Recom never writes to your Trakt account.
- **Local:** your token, ratings, feedback and cache stay in files on your machine (all git-ignored).
- **No tracking:** no analytics, telemetry, CDN scripts or fonts. The page can only call the local server.
- **Network:** the server talks to `api.trakt.tv`; your browser loads posters from Trakt's image servers.
- **Local only:** the server listens on `localhost`, checks the `Host` header and needs an `X-Recom: 1` header on API calls.
- Full detail, including what is stored where: [docs/REFERENCE.md](docs/REFERENCE.md#privacy-in-detail).

## Scripts and tests

| Command | What it does |
|---|---|
| `bin/recom start` / `stop` / `status` | Run the server in the background, stop it, or show its state. |
| `bin/recom logs` | Follow the log (`logs -n 50` prints the last 50 lines). |
| `bin/recom backup` | Copy `feedback.json` to `~/Backups/recom/`. |
| `bin/check` | Run all tests, the compile check and the secrets guard (needs `node` and `git`). |
| `bin/check install-hook` | Run `bin/check` before every commit. |
| `bin/vibe-eval` | Offline score of vibe understanding on a labelled word list. |

```bash
python3 -B -m unittest discover -s tests     # 278 tests, offline
node --test tests/js/*.test.js               # 73 tests
```

Every option and what each script checks: [docs/REFERENCE.md](docs/REFERENCE.md#scripts).

## Licence and Trakt terms

- Recom's own code and docs are under the [MIT licence](LICENSE). Bundled files (Alpine.js, Figtree) keep their own; see `static/notices.txt`.
- Trakt's rules still apply: register your own Trakt app and use Recom for personal, non-commercial use.
- Recom is not endorsed by Trakt. It holds no Trakt posters or data, and you should not commit or share cached Trakt data.
- Use is personal and non-commercial under Trakt's terms; don't use the Trakt logo as Recom's identity (see [COMPLIANCE.md](docs/product/COMPLIANCE.md)).
- Details and open questions: [docs/product/COMPLIANCE.md](docs/product/COMPLIANCE.md).

## Contributing

- Branch from `main`, open a pull request, and keep `main` releasable.
- Run `bin/check install-hook` once per clone. Never commit `.env`, `tokens*.json`, `feedback.json`, `cache/` or `.run/`.
- Update this README when behaviour, setup or scripts change.

## More docs

- [Vibe search in detail](docs/VIBES.md) and [reference: setup, scripts, privacy, troubleshooting](docs/REFERENCE.md)
- [Architecture](docs/ARCHITECTURE.md) and [low-level design](docs/LLD.md)
- [QA checklist](docs/product/QA_CHECKLIST.md), [standout feature ideas](docs/product/STANDOUT_FEATURES.md) and [release briefs](docs/product/releases/)
- [Changelog](CHANGELOG.md) and the other product docs in [docs/product/](docs/product/)
