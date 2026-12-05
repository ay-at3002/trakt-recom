# Compliance review: Trakt terms, images, and third-party licences (gap G7)

Status: research complete, no code changed. Date of research: 2026-11-14. Items I could not confirm are marked UNVERIFIED. This is a product-compliance read, not legal advice.

## 1. Verdict

Recom as a personal, local-first tool is permitted by Trakt's API Use Policy. Nothing blocks a personal release. Three things are missing and cheap to fix: the Trakt "not endorsed" notice, a THIRD_PARTY_NOTICES file (MIT and OFL both require the licence text to travel with the files), and a licence decision for Recom itself. Image caching is the one place the code may not match the policy (section 3).

## 2. Trakt API Use Policy

Primary source: developer.trakt.tv/docs/api-use-policy (fetched). Recent expansion merged 2026-10-20: github.com/trakt/trakt-api/pull/1037 (fetched). Trakt's general terms at app.trakt.tv/terms could NOT be fetched (header overflow), so the consumer Terms of Use are UNVERIFIED. The policy says the Terms cover Trakt's own user-facing services and the API policy covers integrators.

| Topic | What the policy says | Recom today | Result |
|---|---|---|---|
| Personal and self-hosted tools | Permitted, with your own credentials. Same rules as published apps. A personal tool in regular use is an active app even with one user. | Single user, own client id, OAuth PKCE, read-only | OK |
| Standard vs Premium | Standard is free, commercial or not. Premium adds higher rate limits, Limited Access endpoints, and exemption from the Community Apps limit. Creating an app needs a verified GitHub account in the developer portal. | Uses Standard | OK. Confirm the app is registered under the GitHub-verified developer flow (UNVERIFIED: README still points to trakt.tv/oauth/applications) |
| "Development" app status | The policy page does not mention a Development status or a promotion step to production. It says no individual approval is needed, and that registering is not a Trakt review or endorsement. | n/a | UNVERIFIED whether the portal still shows a status label. Low risk. |
| Inactivity | App registrations are deleted after 30 consecutive days with no usage, and test-only apps in their first 30 days. Deletion removes API access only, not the account. | Local tool used on demand | Real operational risk: if Recom is not opened for 30 days, the client id may be deleted and login breaks. Runbook item for G8. |
| Attribution | Include "[App name] uses Trakt but is not endorsed or certified by Trakt" on an About, Settings or equivalent page (and in an app-store description if any). No per-item credit needed. | No About page, no notice anywhere (grep of static/index.html found none) | MISSING |
| Logo | Optional. If used, only the approved Branding Guide assets, unmodified, with clear space, and never as part of your own identity or implying endorsement. | Own logo; Trakt logo not used. The product name is "Recom for Trakt". | OK. Branding Guide page not fetchable (404), so the "for Trakt" name is UNVERIFIED against it. Keeping the not-endorsed line next to the name is the mitigation. |
| Caching responses | Encouraged, on device or backend. No fixed maximum or refresh interval, but keep refresh proportionate. | Disk cache `cache/*.json` with TTLs 6h, 30min, 24h, plus activity-watermark polling | OK |
| Reusable catalog copy | Prohibited: scraping, bulk harvesting, mirroring. | Caches only the user's own history plus recommendation, trending, popular and related rows needed for ranking | OK, but do not grow the cache into a browsable catalog |
| After integration ends | Cannot keep using Trakt catalog metadata and artwork. User's own history, ratings and lists are exempt. | `cache/` holds catalog metadata | Document: delete `cache/` if the app is retired or the Trakt link is removed |
| Redistribution | No selling or sharing Trakt data as a dataset or feed to other services. | Local only | OK. Do not ship `cache/`, `tokens.json` or `feedback.json` in any release bundle (already in .gitignore) |
| Privacy | Collect only needed data. Apps need their own privacy information: what is collected, why, how long kept, how to disconnect and delete. Never ask for Trakt passwords. | Read-only OAuth, nothing leaves the machine except Trakt calls and image loads | Partly covered. Add a short privacy note (see actions) |
| Rate limits | Respect limits and 429 handling. The policy page gives no numbers. Do not evade limits. | `trakt.py` honours `Retry-After` on 429 (capped at 5 s, one retry), search is cached and throttled | OK. The widely quoted figure of 1000 GET calls per 5 minutes comes only from a third-party mirror (apis.guru), so it is UNVERIFIED |
| User agent | Not addressed by the policy. | Sends `trakt-recom/0.2` | OK |
| Combined scores | Allowed if sources are named and the result is labelled as your own score, not a Trakt rating. | Match score is Recom's own; Trakt's community rating is also displayed | OK. Keep the match-score legend (G2) clear that it is not a Trakt score |
| Piracy | Trakt data must not feed apps that promote infringement. | No such features | OK |

## 3. Images behind media.trakt.tv

- The policy says API-returned images may be displayed in free and paid apps, that images "must be cached", and that Trakt grants no ownership of images or other third-party content.
- The policy does not name the upstream image providers and I found no official statement of one. Third-party sources suggest Trakt artwork historically derived from TMDB and fanart.tv, but that is secondhand and UNVERIFIED. The `media.trakt.tv` hostname and its terms were not confirmed from an official source.
- No Trakt attribution or per-image credit is required by the policy. If the upstream is TMDB, TMDB's own terms ask for a "uses TMDB" notice when you use TMDB's API directly. Recom does not call TMDB, so that obligation is UNVERIFIED as not applicable.
- Code reading: `engine.py` builds `https://<path>` image URLs from the API payload and the browser loads them directly. The CSP allows `img-src https://*.trakt.tv`. The server does not proxy or store image bytes. Whether browser HTTP caching satisfies "must be cached" is UNVERIFIED. Posters are `loading="lazy"` and the browser cache is the only cache. This is the one policy point that may need a code change, if Trakt's CDN does not send long cache headers (check the response headers on one poster).
- Posters, fanart and logos are third-party copyrighted artwork. Display for the user's own recommendations fits the policy. Never bundle them into the repo, README screenshots or a release.
- `Referrer-Policy: no-referrer` is set, so image requests send no referrer. This is privacy-positive. UNVERIFIED whether Trakt's CDN rejects requests without a referrer (the app works today, so evidently not).

## 4. Vendored third-party files

| File | Licence | Verified how | Notice required |
|---|---|---|---|
| `static/alpine.min.js` (Alpine.js 3.14.1) | MIT, "Copyright (c) 2019-2021 Caleb Porzio and contributors" | LICENSE.md at tag v3.14.1 on raw.githubusercontent.com/alpinejs/alpine (fetched). The local file contains the string "3.14.1" and no licence header (grep for Copyright or MIT returned 0). | MIT requires the copyright notice and permission text in "all copies or substantial portions". The minified file carries none, so the text must ship separately. |
| `static/figtree-latin.woff2`, `figtree-latin-ext.woff2` | SIL Open Font License 1.1, "Copyright 2022 The Figtree Project Authors (https://github.com/erikdkennedy/figtree)", designer Erik Kennedy | OFL.txt and METADATA.pb in github.com/google/fonts ofl/figtree (fetched). No Reserved Font Name is declared. | OFL condition 2: each copy of the font must keep the copyright notice and the licence text (a text file is acceptable). Cannot sell the font by itself. Must stay under OFL. |

Caveats: the woff2 files are Google Fonts subsets (latin and latin-ext) of the variable font. Subsetting is a modification, which OFL permits without a rename because no Reserved Font Name exists. I did not open the woff2 name table to confirm an embedded licence string (the `strings` check printed nothing), so the embedded metadata is UNVERIFIED. The exact upstream origin of the local woff2 files (Google Fonts CDN) is inferred from the `fonts.css` unicode-range blocks and is UNVERIFIED.

## 5. What a THIRD_PARTY_NOTICES file must contain

(From the licence texts above; general practice, not a separate legal source.)
1. For every bundled component: name, version, upstream URL, copyright holder line, licence name (SPDX id).
2. The full licence text, once per distinct licence (MIT text once, OFL 1.1 text once), or a clear pointer to a file in the same bundle.
3. For MIT: the verbatim copyright line plus the permission notice.
4. For OFL: the verbatim copyright line, the full OFL 1.1 text including the "no Reserved Font Name" statement, and no claim that Recom or its authors endorse or sell the font.
5. A line for non-bundled third-party services: "Trakt" (not endorsed) and the artwork source note, saying those are loaded at runtime and are not licensed to Recom.
6. Where it lives: repo root, linked from the in-app About page so it travels with any copy of `static/`.

## 6. Exact notices and UI changes needed

1. Add an About section (settings-style page or footer link) containing exactly: "Recom uses Trakt but is not endorsed or certified by Trakt." Also state that posters, backdrops and logos are third-party content shown via Trakt and that Trakt holds no responsibility for Recom.
2. Add `THIRD_PARTY_NOTICES.md` at the repo root with the Alpine.js MIT entry and text and the Figtree OFL entry and text (section 5). Link it from About and from README.
3. Add `static/licenses/` (or the same file served at `/static/THIRD_PARTY_NOTICES.txt`) so the licence text is distributed with the vendored files. Update `fonts.css`, which already says "SIL Open Font License", to include the Figtree copyright line.
4. Add a README section: Trakt policy summary, the 30-day inactivity deletion risk, and "delete `cache/` if you stop using Trakt".
5. Add a short privacy note in About or README: what is stored locally (`tokens.json`, `feedback.json`, `cache/`), that nothing is sent anywhere but Trakt and its image CDN, how to disconnect (revoke the app at Trakt and delete `tokens.json`), how to delete local data.
6. Pick a licence for Recom itself (there is no LICENSE file), or state "all rights reserved, personal use". Needed before any sharing.
   DONE 2026-12-05: MIT (`LICENSE`), scoped to Recom's own code and docs. The repo went public at github.com/ay-at3002/trakt-recom.
   Trakt Terms of Use (app.trakt.tv/terms, last updated 2026-10-27) were read in full that day. They govern use of Trakt's services
   and content: personal, non-commercial use (section 5), no redistribution of Trakt Contents, no use of Trakt trademarks or trade
   dress without permission. Nothing in them forbids publishing the source of a client that each user runs with their own API app.
   Publishing the code is consistent with that because the repo contains no Trakt data or artwork, uses no Trakt logo, and
   carries the not-endorsed line.
   OPEN, not closed: section 5 also bars imitating Trakt's trade dress, and the UI deliberately uses Trakt's red and a similar
   dark look. That was fine for a private tool; in a public repo it is a risk to review (options: keep, soften to a distinct
   accent, or ask Trakt). Also open: the Branding Guide check of the "for Trakt" name (page was not reachable earlier).
7. Do not add the Trakt logo unless the approved Branding Guide asset is used unmodified. Current text-only use is compliant.
8. Verify and, only if needed, fix image caching: inspect `Cache-Control` on one poster from `media.trakt.tv`. If it is short or absent, add a small local disk cache or a proxy route so images are cached as the policy requires.
9. Keep `cache/`, `tokens.json` and `feedback.json` out of any release artefact (already in .gitignore).

## 7. Follow-up actions

| Priority | Action | Suggested owner |
|---|---|---|
| P0 for any sharing | Add the Trakt not-endorsed line to an About page (item 1) | Frontend team |
| P1 | Create THIRD_PARTY_NOTICES.md and serve it with static files (items 2 and 3) | Release engineer |
| P1 | Check poster response cache headers and decide whether a local image cache is needed (item 8) | Backend team |
| P1 | Re-read app.trakt.tv/terms and the Branding Guide manually (both unreachable for me) and confirm the "Recom for Trakt" name is acceptable | CPTO |
| P1 | Confirm the developer-portal registration (GitHub-verified) and look for any Development status label | CEO |
| P1 | Add the 30-day inactivity warning and the privacy and delete-data steps to the runbook (G8) | Release engineer |
| P2 | Choose Recom's own licence (item 6) | CEO |
| P2 | Check the woff2 name tables for embedded licence metadata | Frontend team |
