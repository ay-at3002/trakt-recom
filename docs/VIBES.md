# Vibe search: how it works

This page holds the details of the vibe box that the README keeps short. For the code-level design see
[LLD section 4.3a](LLD.md) (vibe understanding) and [4.3b](LLD.md) (thin-vibe fill); for how well it works see
[`product/VIBE_EVAL.md`](product/VIBE_EVAL.md). Release by release changes are in the [changelog](../CHANGELOG.md).

**Terms.** A *tag* is one of Trakt's genre or sub-genre labels (`horror`, `dark-comedy`, `iyashikei`). A *candidate* is a title Recom
could recommend to you (not yet seen, rated or hidden). *Fit* is how well a title matches one vibe, from 0 to 1.

## Typing several vibes

- Separate vibes with commas ("scary, funny"). `;`, `/`, `+`, `|` and the words "and" and "but" also work.
- At most 6 vibes count, including the tag chips you have selected.
- With no separator at all, the text is split into vibes for you, longest match first: "scary feel good" is *scary* plus
  *feel good*, and "dark comedy" stays one vibe.
- Tags that contain "and" ("sword and sorcery") stay one vibe.
- Filler is dropped (see below). Words nothing recognises are grouped into one keyword vibe.

## How one vibe is read

Each vibe is understood in this order:

1. **An exact Trakt tag.** "dark comedy" is `dark-comedy`. A tag you type as such ("documentary") is always shown first.
2. **A mood word.** "scary", "cozy", "mind-bending" and "tearjerker" map to weighted tags, for example `horror` and its sub-genres,
   `iyashikei` or `surreal`.
3. **A two-word phrase.** "feel good" is read as one phrase, not as the word "good".
4. **A plural.** "zombies" is `zombie`.
5. **Part of a tag.** "robot" finds `giant-robot`.
6. **Keywords.** A word nothing recognises is searched for in the title, tagline and overview, at a lower weight.

This uses the Python standard library only. There is no model.

## Typo tolerance

- A word one typo away from a word Recom knows is read as that word.
- Two neighbouring letters swapped, in a word of five letters or more: "scray" is *scary*.
- One letter added, dropped or changed, when the longer word has six or more letters: "horor" is *horror*, "thriler" is *thriller*.
- The first letter must match.
- Words Recom already understands, or that appear in any candidate's title, tagline or overview, are never changed. So
  "scarf" stays "scarf" and "stone age" is not read as *stoner*.

## What the lexicon covers

- **Everyday mood words.** "nervous" is *tense*, "lonely" is *sad*, "calm" is *cozy*.
- **Subjects** people name a story by. "shark movies" is `animal-attack`, "cowboy stories" is `western`; also "prison break",
  "dogs", "ninja", "casino".
- **Kinds of programme.** "standup", "nature documentary", "dating show".
- **Situations.** "date night", "family movie night", "rainy day", "something to fall asleep to", "late night".
- **"Late night"** reads as dark and edgy (`psychological-thriller`, `horror`, `cult`) and also lists `talk-show` and
  `stand-up-comedy`, but it only shows what is in your candidate pool, which may hold no talk shows.
- **Filler** such as "movies", "shows", "story", "about" and "based" is dropped, so "based on a true story" is read as *true story*
  (`docudrama`, `true-crime`, `documentary`).

## Specific words and tag order

- A specific word such as "heist", "spy" or "detective" fits only titles carrying its own tag and its closest siblings.
  "spy" also fits `spy-thriller`, "detective" fits `amateur-detective`, and "documentary" fits its sub-documentary tags.
- Broader related tags (`crime`, `organized-crime`...) still show and rank, but stay below the fit line, so "heist" does not list
  every crime title.
- The tags shown for a vibe are ordered by weight, then by how many candidate titles carry them (so "scary" leads with `horror`
  rather than a rare tag), then general before specific.

## Scoring and the "Matches your vibe" row

- A title's vibe score is the mean, over your vibes, of how well it fits each one. Titles that fit all of them rank first.
- The row only lists titles that fit at least one vibe, and is left out when fewer than four fit, so it is never padded with
  unrelated titles.
- It is built before the top picks, so top picks cannot empty it.
- It is shown first when a vibe matches something, so the first title on the page is the best vibe match.

## When nothing fits

- A vibe nothing matches is listed with 0 titles and does not change any score.
- "meditative" can show nothing for movies today, because the tags that mean it are rare there.

## What the page shows

- How each vibe was read (the tags, and how many titles fit) in plain words, also for chips on their own.
- Screen readers get one spoken summary after you stop typing, not one per keystroke.
- While the server is still finding more titles for a thin vibe the page says "Still looking for more titles that fit", asks again
  after a few seconds (twice at most) and tells screen readers once.
- A title says "Fits your vibe: scary, funny" or "Vibe match N%".

## Background fill for thin vibes

When a vibe has fewer than 20 fitting titles, a background worker fetches more from Trakt.

- It asks Trakt for `/{shows|movies}/played/all?genres=<tag>` (or `subgenres=<tag>`), `limit=100`, for that vibe's strongest tags:
  at most 3 per vibe and at most 6 per run. The call is public and tokenless.
- Only a tag name from Trakt's own tag list is ever sent. The words you typed, your history and your token never leave the
  machine on this path. Trakt can see which tag was requested (and, as with every call, your IP address and client id), so a
  vibe's tag names are the only thing this path discloses.
- The answer is cached in `cache/` as `fill`, kept to the 50 best-voted titles for each of at most 40 tags (least recently used
  tags drop out) and refreshed after 24 hours. That keeps it a few hundred rows rather than a browsable catalogue.
- At most 30 such requests go out per 10 minutes.
- Fill titles pass the same seen/hidden gate and leak guard as every other candidate. `/api/recs` carries `filling: true` while a
  fetch is pending.
- A fetched title joins a vibe only if it carries the vibe's top tag and, when the vibe has two or more strong tags, one more of
  them. When the pool already holds 4 or more fits for the vibe, pool titles are listed before fetched ones.
- A vibe led by `talk-show`, `musical` or `medical-drama` is never filled (the fetched titles were too loose).

## Privacy of vibes

The words you type into the vibe box stay on your machine. With fill, the only thing sent to Trakt for a vibe is a tag name from
Trakt's own list (see above).
