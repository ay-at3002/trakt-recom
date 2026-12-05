"""Recommendation engine: tiered data sync, time-decayed taste profile, strategy rows,
insights and offline evaluation.

Request paths read memory only. `sync()` does the network work and is driven by a
background poller (server.py), so page loads never wait on Trakt after warm-up.
"""
import json
import math
import os
import re
import sys
import threading
import time
import urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import feedback
import vibes
import trakt

KINDS = {"shows": "show", "movies": "movie"}
CACHE_DIR = Path(__file__).parent / "cache"
EXT = "extended=full,images"

# Freshness tiers (seconds). User history is event-driven by Trakt's activity watermark;
# the TTL is only a safety net.
TTL = {"user": 6 * 3600, "catalog": 30 * 60, "derived": 24 * 3600}
POLL_SECONDS = 60
STATE_VERSION = 3  # bump when the cached state's shape changes

# Scoring weights. Vibe and feedback weights drop out when there is no vibe / no feedback.
#   Consensus (quality) dominates: on this account community rating alone reaches holdout AUC 0.96-0.99
#   and the best consensus/personal blend puts 0.6-0.9 of its weight on consensus (see evaluate()).
W_AFFINITY, W_QUALITY, W_SOURCE, W_VIBE, W_FEEDBACK = 0.25, 0.40, 0.15, 0.25, 0.20
BAYES_C, BAYES_M = 6.8, 300  # prior community rating and its weight in votes
SHRINK = 1.0          # pseudo-count pulling thin tag evidence toward 0
UNRATED_SIGNAL = 0.3  # a watch with no rating counts as mildly positive
FEEDBACK_SIGNAL = {"like": 0.8, "dislike": -0.8, "seen": UNRATED_SIGNAL}
HIDING = ("dislike", "seen")  # feedback actions that remove a title for good

RELATED_SEEDS = 6
PEOPLE_TITLES = 40
TOP_PICKS, ROW_SIZE, MIN_ROW = 12, 20, 4

# Tag fill: a vibe that fits fewer than FILL_MIN titles in the pool asks for more titles carrying its strongest tags.
# They come from Trakt's most-played list filtered by that tag (tag slugs only; vibe text never leaves the machine),
# are fetched in the background and cached per tag. Bounds are sized against docs/product/COMPLIANCE.md ("do not grow
# the cache into a browsable catalog"): at most FILL_MAX_TAGS tags per kind, FILL_ITEMS titles each, evicted least recently used.
FILL_MIN, FILL_TAGS_PER_VIBE, FILL_MAX_TAGS, FILL_ITEMS, FILL_PER_RUN = 20, 3, 40, 50, 6
FILL_TTL, FILL_RETRY = 24 * 3600, 300     # a fetched tag is fresh for a day; a failed one is not retried for 5 minutes
FILL_FETCH = 100                          # one page: the 100 most played titles with the tag
FILL_MIN_VOTES = 100
FILL_BUDGET, FILL_WINDOW = 30, 600        # at most 30 fill requests per 10 minutes, across tags and kinds
# Tags whose fetched titles were too loose in QA (panel and travel shows, illness dramas, thin musical lists): a vibe led by
# one of them is never filled and keeps what the pool has, or an honest empty state.
FILL_SKIP = frozenset({"talk-show", "musical", "medical-drama"})
SLUG = re.compile(r"[a-z0-9-]+")
TAG_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Trakt's genre slugs (GET /genres/shows and /genres/movies); every other tag is a subgenre.
TRAKT_GENRES = frozenset("""action adventure animation anime biography children comedy crime documentary donghua drama family
    fantasy game-show history holiday home-and-garden horror mini-series music musical mystery news reality romance
    science-fiction short soap special-interest sporting-event superhero suspense talk-show thriller war western""".split())
MEMORY = [("1 month", 30), ("3 months", 90), ("1 year", 365), ("3 years", 1095), ("Lifetime", 36500)]


_cache = {}
_locks = {k: threading.Lock() for k in KINDS}  # shows and movies sync concurrently
_eval_cache = {}  # kind -> (sig, result): one entry per kind, replaced when the activity watermark moves
_eval_locks = {k: threading.Lock() for k in KINDS}
_last_forced = {}  # kind -> time of the last completed forced resync
FORCE_COOLDOWN = 30  # seconds: a refresh=1 inside this window is served from the last forced sync
_memo = {"profile": {}, "recs": {}, "score": {}}  # small memo tables, invalidated by object identity of the synced state
_memo_lock = threading.Lock()
MEMO_MAX = 8
SEARCH_TTL, SEARCH_MAX = 300, 200
_search_cache = {}  # normalized query -> (time, raw upstream rows)
_search_lock = threading.Lock()
_search_sem = threading.Semaphore(2)  # at most 2 upstream searches at once
_search_gap = threading.Lock()
_search_last = [0.0]
SEARCH_GAP = 0.15  # minimum seconds between upstream searches


# ---- helpers -------------------------------------------------------------

def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else datetime.now(timezone.utc)


def _genres(item):
    return {t.lower() for t in item.get("genres") or []}


def _subs(item):
    return {t.lower() for t in item.get("subgenres") or []}


def _vibe_words(item):
    return vibes.words(" ".join([item.get("title") or "", item.get("tagline") or "", item.get("overview") or ""]))


def _tags(item):
    return _genres(item) | _subs(item)


def _keys(item):
    """Every identity a title can be matched by: all external ids plus title+year."""
    keys = {f"{n}:{v}" for n, v in (item.get("ids") or {}).items() if n in ("trakt", "imdb", "tmdb", "tvdb") and v}
    title = re.sub(r"[^a-z0-9]+", "", (item.get("title") or "").lower())
    if title and item.get("year"):
        keys.add(f"title:{title}|{item['year']}")
    return keys


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def _quality(item):
    """Community rating as a Bayesian average mapped from 5..10 to 0..1; few votes shrink toward the prior."""
    votes = item.get("votes") or 0
    bayes = (votes * (item.get("rating") or 0) + BAYES_M * BAYES_C) / (votes + BAYES_M)
    return max(min((bayes - 5) / 5, 1), 0)


def _decay(when, now, halflife_days):
    return 0.5 ** (max((now - when).total_seconds() / 86400, 0) / halflife_days)


# ---- tiered sync ---------------------------------------------------------

def _activity_signature(kind, token):
    """Trakt's activity watermark: changes whenever the user watches or rates something."""
    a = trakt.request("/sync/last_activities", token=token)
    sections = ("movies",) if kind == "movies" else ("episodes", "shows")
    return json.dumps([(a[s].get("watched_at"), a[s].get("rated_at"), a[s].get("watchlisted_at")) for s in sections])


def _optional(fn, *args):
    """Extras (watchlist, hidden items) must never break the core sync. None means the fetch
    failed, so the caller keeps its previous value instead of treating the list as empty."""
    try:
        return fn(*args)
    except Exception:
        return None


def _fetch_user(kind, token):
    key = KINDS[kind]
    with ThreadPoolExecutor(4) as ex:
        w = ex.submit(trakt.paged, f"/sync/watched/{kind}?extended=full", token)
        r = ex.submit(trakt.request, f"/sync/ratings/{kind}?extended=full", None, token)
        wl = ex.submit(_optional, trakt.paged, f"/sync/watchlist/{kind}?{EXT}", token)
        hid = ex.submit(_optional, trakt.paged, f"/users/hidden/recommendations?type={key}", token)
        pick = lambda rows: None if rows is None else [x[key] for x in rows if key in x]
        return w.result(), r.result(), pick(wl.result()), pick(hid.result())


def _fetch_catalog(kind, token):
    key = KINDS[kind]
    get = lambda p: trakt.request(p, token=token)
    with ThreadPoolExecutor(5) as ex:
        recs = ex.submit(get, f"/recommendations/{kind}?limit=100&ignore_collected=true&{EXT}")
        trending = ex.submit(get, f"/{kind}/trending?limit=100&{EXT}")
        popular = ex.submit(get, f"/{kind}/popular?limit=100&{EXT}")
        anticipated = ex.submit(_optional, get, f"/{kind}/anticipated?limit=50&{EXT}")
        box = ex.submit(_optional, get, f"/movies/boxoffice?{EXT}") if kind == "movies" else None
        ant, bo = anticipated.result() or [], (box.result() or []) if box else []
        return (recs.result(), [x[key] for x in trending.result()], popular.result(),
                [x[key] for x in ant if key in x], [x["movie"] for x in bo if "movie" in x])


def _seeds(watched, ratings, key):
    """Titles whose neighbours we fetch: recent high ratings, topped up with recent watches."""
    loved = sorted((r for r in ratings if r["rating"] >= 8), key=lambda r: r["rated_at"], reverse=True)
    seeds = [(r[key], r["rating"]) for r in loved[:RELATED_SEEDS]]
    if len(seeds) < RELATED_SEEDS:
        recent = sorted(watched, key=lambda w: w["last_watched_at"], reverse=True)
        seeds += [(w[key], None) for w in recent[: RELATED_SEEDS - len(seeds)]]
    return seeds


def _fetch_derived(kind, token, seeds, ratings, key):
    """Related titles per seed, and the cast of the user's most recent high ratings."""
    get = lambda p: trakt.request(p, token=token)

    def cast(r):
        try:
            rows = get(f"/{kind}/{r[key]['ids']['trakt']}/people").get("cast") or []
        except Exception:
            rows = []
        return {"rating": r["rating"], "rated_at": r["rated_at"],
                "cast": [{"id": c["person"]["ids"]["trakt"], "name": c["person"]["name"], "slug": c["person"]["ids"].get("slug")}
                         for c in rows[:6]]}

    loved = sorted((r for r in ratings if r["rating"] >= 8), key=lambda r: r["rated_at"], reverse=True)[:PEOPLE_TITLES]
    with ThreadPoolExecutor(8) as ex:
        futures = [ex.submit(get, f"/{kind}/{s['ids']['trakt']}/related?limit=20&{EXT}") for s, _ in seeds]
        people = list(ex.map(cast, loved))
        related = [(s, r, f.result()) for (s, r), f in zip(seeds, futures)]
    return related, people, _fetch_credits(kind, token, people, key)


_SLIM = ("ids", "title", "year", "genres", "subgenres", "rating", "votes", "overview", "tagline", "runtime", "language")


def _fetch_credits(kind, token, people, key):
    """Filmographies of the actors that top the ranking at any taste-memory setting.
    Fetched here, in the derived tier, so the request path never touches the network."""
    now = datetime.now(timezone.utc)
    ids = {p["id"] for _, days in MEMORY for p in top_people({"people": people}, days, now)[:3]}

    def one(pid):
        try:
            rows = trakt.request(f"/people/{pid}/{kind}?{EXT}", token=token).get("cast") or []
        except Exception:
            return str(pid), []
        items = []
        for c in rows:
            it = c.get(key)
            if it and (it.get("votes") or 0) >= 100:
                slim = {k: it.get(k) for k in _SLIM}
                imgs = it.get("images") or {}
                slim["images"] = {k: (imgs.get(k) or [])[:1] for k in ("poster", "fanart", "logo")}
                items.append(slim)
        return str(pid), items

    with ThreadPoolExecutor(6) as ex:
        return dict(ex.map(one, ids))


# ---- tag fill (background) -----------------------------------------------

_fill_lock = threading.Lock()
_fill_wanted = {k: {} for k in KINDS}    # kind -> {tag: time asked}: set by recommend(), drained by the fill worker
_fill_used = {k: {} for k in KINDS}      # kind -> {tag: last time a request used it}: the LRU order
_fill_failed = {k: {} for k in KINDS}    # kind -> {tag: time of the last failed fetch}
_fill_running = {k: False for k in KINDS}
_fill_calls = []                         # times of recent fill requests (the global budget)


def _fetch_fill_tag(kind, tag):
    """The most played titles carrying one tag, slimmed. The call is public (client id only, no user token)."""
    if not TAG_SLUG.fullmatch(tag):
        raise ValueError("not a tag slug")
    key = KINDS[kind]
    param = "genres" if tag in TRAKT_GENRES else "subgenres"
    rows = trakt.request(f"/{kind}/played/all?{param}={tag}&limit={FILL_FETCH}&{EXT}")
    items = []
    for row in rows:
        it = row.get(key) if isinstance(row, dict) else None
        ids = (it or {}).get("ids") or {}
        votes = (it or {}).get("votes")
        slug = ids.get("slug")
        # a row the output builder cannot render (no str slug) or without a numeric vote count is skipped, not the whole tag
        if (it and ids.get("trakt") and isinstance(slug, str) and SLUG.fullmatch(slug)
                and isinstance(votes, (int, float)) and not isinstance(votes, bool) and votes >= FILL_MIN_VOTES):
            slim = {k: it.get(k) for k in _SLIM}
            imgs = it.get("images") or {}
            slim["images"] = {k: (imgs.get(k) or [])[:1] for k in ("poster", "fanart", "logo")}
            items.append(slim)
        if len(items) >= FILL_ITEMS:
            break
    return items


def fill_pending(kind):
    """Fetch the tags recommend() asked for (at most FILL_PER_RUN, and within the global request budget) and publish them
    as a new state object, so memoized results are recomputed. A failed fetch keeps the tag's previous items. Every
    attempted tag leaves the queue, and one that was not stored is stamped as failed (back-off), whatever went wrong.
    Returns the tags that were stored."""
    with _fill_lock:
        tags = sorted(_fill_wanted[kind], key=_fill_wanted[kind].get)[:FILL_PER_RUN]
    now, stored = time.time(), []
    try:
        with _fill_lock:
            _fill_calls[:] = [t for t in _fill_calls if t > now - FILL_WINDOW]
            allowed_n = max(FILL_BUDGET - len(_fill_calls), 0)
            _fill_calls.extend([now] * len(tags[:allowed_n]))
        fetch = tags[:allowed_n]
        results = {}
        if fetch:
            def one(tag):
                try:
                    return tag, _fetch_fill_tag(kind, tag)
                except Exception:
                    return tag, None
            with ThreadPoolExecutor(3) as ex:
                results = dict(ex.map(one, fetch))
        with _locks[kind]:
            s = dict(_cache.get(kind) or {})
            fill = dict(s.get("fill") or {})
            fetched = []
            for tag, items in results.items():
                if items is not None and s:
                    fill[tag] = {"at": now, "items": items}
                    fetched.append(tag)
            if fetched:
                used = _fill_used[kind]
                for tag in sorted(fill, key=lambda t: used.get(t, fill[t]["at"]))[: max(len(fill) - FILL_MAX_TAGS, 0)]:
                    del fill[tag]
                s["fill"] = fill
                _commit(kind, s, disk=True)
                stored = fetched              # only once the new state is published
    finally:
        with _fill_lock:
            for tag in tags:
                _fill_wanted[kind].pop(tag, None)
                if tag not in stored:
                    _fill_failed[kind][tag] = now
    return stored


def _run_fill(kind):
    try:
        while True:
            fill_pending(kind)
            with _fill_lock:
                if not _fill_wanted[kind]:
                    return
    except Exception as e:  # a background helper must never take the server down
        print(f"WARNING tag fill failed: {type(e).__name__}", file=sys.stderr)
    finally:
        with _fill_lock:
            _fill_running[kind] = False


def _start_fill(kind):  # the seam tests replace to run the worker inline
    threading.Thread(target=_run_fill, args=(kind,), daemon=True).start()


def _want_fill(kind, tags, data):
    """Queue tags that have no fresh fill yet and did not just fail; start the worker. Returns True if any is pending."""
    now, fill, pending = time.time(), data.get("fill") or {}, False
    with _fill_lock:
        for tag in tags:
            _fill_used[kind][tag] = now
            if (fill.get(tag) or {}).get("at", 0) > now - FILL_TTL:
                continue
            if now - _fill_failed[kind].get(tag, 0) < FILL_RETRY:
                continue
            if tag in _fill_wanted[kind] or len(_fill_wanted[kind]) < FILL_MAX_TAGS:
                _fill_wanted[kind].setdefault(tag, now)
                pending = True
        start = pending and not _fill_running[kind]
        if start:
            _fill_running[kind] = True
    if start:
        _start_fill(kind)
    return pending


def _fill_tags(resolved, fits, vocab):
    """The tags a thin vibe asks for: its strongest tags that count as a fit, at most FILL_TAGS_PER_VIBE each, and only
    slugs that are known (the lexicon's or the catalogue's)."""
    out = []
    for r, n in zip(resolved, fits):
        if n >= FILL_MIN:
            continue
        top = min((t for t, w in r["tags"].items() if w >= vibes.FIT), key=lambda t: (-r["tags"][t], t.count("-"), t), default=None)
        if top in FILL_SKIP:
            continue
        strong = sorted((t for t, w in r["tags"].items() if w >= vibes.FIT and t not in FILL_SKIP and TAG_SLUG.fullmatch(t) and (t in vibes.KNOWN_TAGS or t in vocab)),
                        key=lambda t: (-r["tags"][t], t.count("-"), t))
        out += [t for t in strong[:FILL_TAGS_PER_VIBE] if t not in out]
    return out


def _fill_fits(tags, r):
    """Whether a fetched title really belongs to vibe `r`: it carries the vibe's top tag and, when the vibe has two or more
    tags that count as a fit, at least one more of those. A vibe with a single fit tag (zombies, medical) needs only that tag."""
    strong = {t: w for t, w in r["tags"].items() if w >= vibes.FIT}
    top = min(strong, key=lambda t: (-strong[t], t.count("-"), t), default=None)
    if top is None or top not in tags:
        return False
    return len(strong) < 2 or any(t in tags for t in strong if t != top)


def _read_disk(kind):
    try:
        return json.loads((CACHE_DIR / f"{kind}.json").read_text())
    except (OSError, ValueError):
        return None


def _write_disk(kind, state):
    CACHE_DIR.mkdir(mode=0o700, exist_ok=True)
    os.chmod(CACHE_DIR, 0o700)
    feedback.write_private(CACHE_DIR / f"{kind}.json", json.dumps(state))


def _commit(kind, s, disk=False):
    """Publish a tier that just succeeded, so a later tier failing does not throw it away
    (the next poll would otherwise refetch the whole history again)."""
    s["version"] = STATE_VERSION
    _cache[kind] = dict(s)  # a copy: readers never see the dict we keep mutating
    if disk:
        _write_disk(kind, s)


def sync(kind, force=False):
    """Bring each freshness tier up to date; only refetch what is stale or changed."""
    with _locks[kind]:
        s = dict(_cache.get(kind) or _read_disk(kind) or {})  # copy-on-write: readers never see a half-updated state
        if s.get("version") != STATE_VERSION:  # cache written by older code: refetch everything
            s = {}
        token, key, now = trakt.access_token(), KINDS[kind], time.time()
        if force and now - _last_forced.get(kind, 0) < FORCE_COOLDOWN:
            force = False  # coalesce bursts of refresh=1 into one full resync
        sig = _activity_signature(kind, token)  # taken before fetching, so mid-fetch changes are caught next poll
        dirty = False

        if force or s.get("sig") != sig or now - s.get("user_at", 0) > TTL["user"]:
            watched, ratings, watchlist, hidden = _fetch_user(kind, token)
            s["watched"], s["ratings"] = watched, ratings
            # None = the optional fetch failed: keep the previous list rather than blanking it
            s["watchlist"] = watchlist if watchlist is not None else s.get("watchlist", [])
            s["hidden_trakt"] = hidden if hidden is not None else s.get("hidden_trakt", [])
            s["sig"], s["user_at"], dirty = sig, now, True
            _commit(kind, s, disk=True)
        if force or now - s.get("catalog_at", 0) > TTL["catalog"]:
            s["recs"], s["trending"], s["popular"], s["anticipated"], s["boxoffice"] = _fetch_catalog(kind, token)
            s["catalog_at"], dirty = now, True
            _commit(kind, s)
        seeds = _seeds(s["watched"], s["ratings"], key)
        seed_ids = [x["ids"]["trakt"] for x, _ in seeds]
        if force or s.get("seed_ids") != seed_ids or now - s.get("derived_at", 0) > TTL["derived"]:
            s["related"], s["people"], s["credits"] = _fetch_derived(kind, token, seeds, s["ratings"], key)
            s["seed_ids"], s["derived_at"], dirty = seed_ids, now, True

        if not s.get("user_slug"):  # for the "Your Trakt profile" link
            try:
                s["user_slug"] = trakt.request("/users/settings", token=token)["user"]["ids"]["slug"]
                dirty = True
            except Exception:
                pass
        if force:
            _last_forced[kind] = now
        cur = _cache.get(kind)
        if not dirty and cur and cur.get("verified"):  # nothing changed: keep the object so memoized results stay valid
            cur["checked"] = now
            return cur
        s["version"], s["checked"], s["verified"] = STATE_VERSION, now, True
        _cache[kind] = s
        if dirty:
            _write_disk(kind, s)
        return s


def load(kind, refresh=False, fresh=False):
    """Memory-only on the hot path. `fresh` re-checks the watermark; `refresh` refetches all."""
    s = _cache.get(kind)
    if s and s.get("verified") and not (refresh or fresh):
        return s
    return sync(kind, force=refresh)


# ---- taste profile -------------------------------------------------------

def build_profile(watched, ratings, key, halflife_days, fb, now=None, residual=False):
    """Per-tag affinity in [-1, 1]: decayed, signal-weighted mean shrunk toward 0.
    With residual=True a rating counts as (your rating - community rating) / 1.5, so the
    profile learns how you differ from consensus. Also returns identity keys of everything
    already watched or rated."""
    now = now or datetime.now(timezone.utc)
    entries = {}  # trakt id -> (item, signal, when)
    for w in watched:
        item = w[key]
        entries[item["ids"]["trakt"]] = (item, UNRATED_SIGNAL + (0.1 if w["plays"] > 1 else 0), _ts(w["last_watched_at"]))
    for r in ratings:  # a rating overrides a plain watch
        item = r[key]
        crowd = item.get("rating")
        sig = (r["rating"] - crowd) / 1.5 if residual and crowd else (r["rating"] - 5.5) / 4.5
        entries[item["ids"]["trakt"]] = (item, max(min(sig, 1), -1), _ts(r["rated_at"]))

    seen_keys, genres, subs = set(), set(), set()
    for item, _, _ in entries.values():
        seen_keys |= _keys(item)
        genres |= _genres(item)
        subs |= _subs(item)

    signals = list(entries.values())
    for f in fb.values():  # feedback acts like extra, fresh ratings
        signals.append(({"genres": f["tags"]}, FEEDBACK_SIGNAL[f["action"]], datetime.fromtimestamp(f["at"], timezone.utc)))

    num, den = {}, {}
    for item, sig, when in signals:
        d = _decay(when, now, halflife_days)
        for tag in _tags(item):
            num[tag] = num.get(tag, 0) + d * sig
            den[tag] = den.get(tag, 0) + d
    affinity = {t: num[t] / (den[t] + SHRINK) for t in num}
    return {"affinity": affinity, "exposure": den, "seen_keys": seen_keys, "genres": genres, "subs": subs, "entries": entries}


def _memo_get(table, key, data):
    with _memo_lock:
        hit = _memo[table].get(key)
    return hit[1] if hit and hit[0] is data else None  # valid only for the exact synced state object


def _memo_put(table, key, data, value):
    with _memo_lock:
        t = _memo[table]
        if key not in t and len(t) >= MEMO_MAX:
            t.pop(next(iter(t)))
        t[key] = (data, value)


def _profile(kind, data, halflife_days, fb, now=None, residual=False):
    """build_profile, memoized per synced state, memory setting and feedback version."""
    key = (kind, halflife_days, residual, feedback.signature(), str(feedback.FILE))
    hit = _memo_get("profile", key, data)
    if hit is None:
        hit = build_profile(data["watched"], data["ratings"], KINDS[kind], halflife_days, fb, now, residual)
        _memo_put("profile", key, data, hit)
    return hit


def top_people(data, halflife_days, now):
    """Cast members that recur across highly rated titles (at least two)."""
    agg = {}
    for p in data.get("people", []):
        d = _decay(_ts(p["rated_at"]), now, halflife_days)
        sig = (p["rating"] - 5.5) / 4.5
        for c in p["cast"]:
            a = agg.setdefault(c["id"], {"id": c["id"], "name": c["name"], "slug": c.get("slug"), "w": 0.0, "n": 0})
            a["w"] += d * sig
            a["n"] += 1
    return sorted((a for a in agg.values() if a["n"] >= 2 and a["w"] > 0), key=lambda a: -a["w"])


# ---- scoring and rows ----------------------------------------------------

def _shares(terms):
    """Integer percentage shares of the weighted score terms that sum to exactly 100 (largest remainder);
    all zero when there is nothing to share."""
    total = sum(terms.values())
    if total <= 0:
        return {k: 0 for k in terms}
    raw = {k: v / total * 100 for k, v in terms.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: 100 - sum(out.values())]:
        out[k] += 1
    return out


def _feedback(kind):
    """(feedback for a kind, error text). A corrupt or newer feedback file must not take every read endpoint down:
    reads continue without feedback and report why; writes still fail loudly and the file is never touched."""
    try:
        return feedback.get(kind), None
    except feedback.SchemaError as e:
        print(f"WARNING feedback ignored for reads: {e}", file=sys.stderr)
        return {}, f"{e}. Recommendations ignore your feedback until this is fixed (bin/recom backup, then restore a good copy)."


def _gate(item, hidden_ids, blocked):
    """The "never recommend watched" gate for one candidate."""
    return item["ids"]["trakt"] not in hidden_ids and not (_keys(item) & blocked)


def _guard_identities(data, fb):
    """Everything the user must never be shown again, rebuilt from the raw state. Deliberately shares no
    variable with the gate, so a path that forgets the gate is still caught by the guard."""
    keys = set()
    for coll in ("watched", "ratings"):
        for row in data.get(coll, []):
            for sub in row.values():
                if isinstance(sub, dict) and "ids" in sub:
                    keys |= _keys(sub)
    for it in data.get("hidden_trakt", []):
        keys |= _keys(it)
    return keys, {int(t) for t, f in fb.items() if f["action"] in HIDING}


def _public(item):
    return {k: v for k, v in item.items() if not k.startswith("_")}


def recommend(kind, halflife_days=365, vibe_text="", vibe_chips=(), refresh=False, fresh=False, include_pool=False):
    data = load(kind, refresh, fresh)
    memo_key = (kind, halflife_days, vibe_text, tuple(vibe_chips), feedback.signature(), str(feedback.FILE))
    if not include_pool:
        hit = _memo_get("recs", memo_key, data)
        if hit is not None:
            return hit
    key = KINDS[kind]
    fb, fb_error = _feedback(kind)
    now = datetime.now(timezone.utc)
    prof = _profile(kind, data, halflife_days, fb, now)
    affinity, seen_keys = prof["affinity"], prof["seen_keys"]  # what you like: rows, reasons, dashboard
    # What the score uses: the residual profile (how you differ from the crowd) when the holdout says it helps.
    score_aff = (_profile(kind, data, halflife_days, fb, now, residual=True)["affinity"]
                 if evaluate(kind)["profile_target"] == "residual" else affinity)
    hidden_ids = {int(tid) for tid, f in fb.items() if f["action"] in HIDING}
    blocked_keys = set()  # titles the user hid on Trakt itself
    for it in data.get("hidden_trakt", []):
        blocked_keys |= _keys(it)
    vibe_on, fb_on = bool(vibes.split_vibes(vibe_text, vibe_chips)), bool(fb)
    live = []      # the resolved vibes that match at least one candidate; only these weigh on the score
    resolved = []  # filled once the candidate pool (and so the tag vocabulary) is known
    # `vibe_on` below turns off again if no typed vibe matches any candidate: an unknown vibe ("xyzzy") must not add
    # weight to the denominator and so deflate every score.
    total_w = W_AFFINITY + W_QUALITY + W_SOURCE + (W_VIBE if vibe_on else 0) + (W_FEEDBACK if fb_on else 0)
    # (tags, signed weight, title) per feedback item, for direct title-to-title similarity
    fb_items = [(set(f["tags"]), FEEDBACK_SIGNAL[f["action"]] * _decay(datetime.fromtimestamp(f["at"], timezone.utc), now, halflife_days), f["title"])
                for f in fb.values()]

    def allowed(item):  # the "never recommend watched" gate: every identity, plus feedback and Trakt hides
        return _gate(item, hidden_ids, seen_keys | blocked_keys)

    fill_ids, base_fits, thin = set(), [], []   # fill-only titles; fits per vibe before any fill; vibes that asked for a fill

    def score(item, in_recs=False, related=(), trending=False, watchlist=False, anticipated=False, theaters=False):
        tags = _tags(item)
        affs = [score_aff.get(t, 0.0) for t in tags]
        aff01 = (sum(affs) / len(affs) + 1) / 2 if affs else 0.5
        votes = item.get("votes") or 0
        quality = _quality(item)
        source = 0.5 * in_recs + 0.5 * bool(related)
        vibe, vhits = None, ()
        if resolved:
            words = _vibe_words(item)
            vhits = tuple(vibes.score(tags, words, [v]) >= vibes.FIT for v in resolved)
            if vibe_on:
                vibe = vibes.score(tags, words, live)
        # Only when a fill is in the pool: titles it brought sort after pool titles for a vibe the pool already serves
        # (4 or more fits), and among the rest the ones that carry more of the vibe's tags come first.
        late = overlap = 0
        if fill_ids:
            late = int(item["ids"]["trakt"] in fill_ids and any(vhits) and all(base_fits[i] >= MIN_ROW for i, h in enumerate(vhits) if h))
            overlap = sum(1 for r in resolved for t, w in r["tags"].items() if w >= vibes.FIT and t in tags)

        fb_score, nearest = 0.5, None
        if fb_on:  # likes pull similar titles up, dislikes push them down
            contrib = [(w * _jaccard(tags, ft), title, w) for ft, w, title in fb_items]
            fb_score = (math.tanh(2 * sum(c for c, _, _ in contrib)) + 1) / 2
            best = max(contrib, key=lambda c: c[0])
            if best[2] > 0 and best[0] >= 0.25:
                nearest = best[1]

        total = (W_AFFINITY * aff01 + W_QUALITY * quality + W_SOURCE * source
                 + (W_VIBE * vibe if vibe_on else 0) + (W_FEEDBACK * fb_score if fb_on else 0)) / total_w

        terms = {"consensus": W_QUALITY * quality, "taste": W_AFFINITY * aff01, "source": W_SOURCE * source,
                 "vibe": W_VIBE * (vibe or 0) if vibe_on else 0.0,
                 # only a pull UP is a reason for the match: its lift above neutral. A pull down is a penalty, not a share.
                 "feedback": W_FEEDBACK * (fb_score - 0.5) if fb_on and fb_score > 0.5 else 0.0}
        breakdown = _shares(terms)  # the same weighted terms as `total`, except feedback, which counts only when it raises the match (a penalty is reported in the labels, never as a share)
        breakdown["labels"] = {
            "consensus": f"Community rating {round(item.get('rating') or 0, 1)}",
            "taste": f"Taste fit {round(aff01 * 100)}%",
            "source": "Trakt recommends it" if in_recs else "Related to a title you rated" if related else "Not suggested by Trakt",
            "vibe": f"Vibe match {round((vibe or 0) * 100)}%" if vibe_on else "No vibe set",
            "feedback": ("No feedback yet" if not fb_on else
                         ("Close to " + nearest + ", which you liked" if nearest else "Your likes raise the match") if fb_score > 0.5 else
                         "Close to something you hid: lowers the match" if fb_score < 0.5 else
                         "Your feedback does not change this title"),
        }

        why = []
        liked = sorted((t for t in tags if affinity.get(t, 0) > 0.05), key=lambda t: -affinity[t])[:2]
        if liked:
            why.append("Fits your taste for " + " & ".join(liked))
        if nearest:
            why.append(f"Close to {nearest}, which you liked")
        if related:
            title, rating = related[0]
            why.append(f"Similar to {title}" + (f" (you rated it {rating})" if rating else ""))
        if in_recs:
            why.append("Trakt recommends it for you")
        if vibe_on and any(vhits):
            fits = [v["text"] for v, hit in zip(resolved, vhits) if hit]
            why.append("Fits your vibe: " + ", ".join(fits) if len(resolved) > 1 else f"Vibe match {round(vibe * 100)}%")
        if watchlist:
            why.insert(0, "On your Trakt watchlist")
        if theaters:
            why.append("In theaters now")
        elif anticipated:
            why.append("Among the most anticipated")

        images = item.get("images") or {}
        pick = lambda kind: (images.get(kind) or [None])[0]
        poster, fanart, logo = pick("poster"), pick("fanart"), pick("logo")
        return {
            "id": item["ids"]["trakt"], "title": item["title"], "year": item.get("year"),
            "poster": f"https://{poster}" if poster else None,
            "fanart": f"https://{fanart}" if fanart else None,
            "logo": f"https://{logo}" if logo else None,
            "tags": sorted(tags), "rating": round(item.get("rating") or 0, 1), "votes": votes,
            "overview": (item.get("overview") or "")[:240], "runtime": item.get("runtime"),
            "url": f"https://trakt.tv/{kind}/{item['ids']['slug']}",
            "score": round(total * 100), "why": why, "breakdown": breakdown,
            "feedback": (fb.get(str(item["ids"]["trakt"])) or {}).get("action"),
            "_genres": _genres(item), "_subs": _subs(item), "_related": related,
            "_ikeys": _keys(item), "_trending": trending, "_vibe": vibe or 0, "_vhits": vhits, "_late": late, "_overlap": overlap, "_aff": aff01,
            "_watchlist": watchlist, "_anticipated": anticipated, "_theaters": theaters,
        }

    pool = {}
    def add(item, **flags):
        if not allowed(item):
            return
        if flags.get("fill") and item["ids"]["trakt"] not in pool:
            fill_ids.add(item["ids"]["trakt"])
        e = pool.setdefault(item["ids"]["trakt"], {"item": item, "in_recs": False, "related": [], "trending": False,
                                                    "watchlist": False, "anticipated": False, "theaters": False})
        for flag in ("in_recs", "trending", "watchlist", "anticipated", "theaters"):
            e[flag] |= flags.get(flag, False)
        if flags.get("related"):
            e["related"].append(flags["related"])
    for it in data["recs"]:
        add(it, in_recs=True)
    for seed, rating, items in data["related"]:
        for it in items:
            add(it, related=(seed["title"], rating))
    for it in data["trending"]:
        add(it, trending=True)
    for it in data["popular"]:
        add(it)
    for it in data.get("watchlist", []):
        add(it, watchlist=True)
    for it in data.get("anticipated", []):
        add(it, anticipated=True)
    for it in data.get("boxoffice", []):
        add(it, theaters=True)
    guard_keys, guard_ids = _guard_identities(data, fb)
    leaked = set()
    filling = False
    if vibe_on:
        def resolve_vibes():
            vocab = Counter(t for e in pool.values() for t in _tags(e["item"]))  # tag -> titles: orders equal-weight tags
            text_words = set().union(*(_vibe_words(e["item"]) for e in pool.values())) if pool else set()  # never "corrected"
            resolved[:] = vibes.resolve_all(vibe_text, vibe_chips, vocab, text_words)
            return vocab, [sum(vibes.score(_tags(e["item"]), _vibe_words(e["item"]), [r]) >= vibes.FIT for e in pool.values()) for r in resolved]
        vocab, fits = resolve_vibes()
        wanted = _fill_tags(resolved, fits, vocab)
        if wanted:  # a thin vibe: add what is already cached for its tags (through add(), so the gate applies) and queue the rest
            stored = data.get("fill") or {}
            before, base_fits = len(pool), list(fits)
            thin = [r for r, n in zip(resolved, fits) if n < FILL_MIN]
            for tag in wanted:
                for it in (stored.get(tag) or {}).get("items", ()):
                    if any(_fill_fits(_tags(it), r) for r in thin):  # a loosely tagged title does not come in at all
                        add(it, fill=True)
            filling = _want_fill(kind, wanted, data)
            if len(pool) != before:  # recount only: re-resolving would let fill titles' words and tags change how the typed text is read
                fits = [sum(vibes.score(_tags(e["item"]), _vibe_words(e["item"]), [r]) >= vibes.FIT for e in pool.values()) for r in resolved]
        live = [r for r, n in zip(resolved, fits) if n]
        vibe_on = bool(live)
        total_w = W_AFFINITY + W_QUALITY + W_SOURCE + (W_VIBE if vibe_on else 0) + (W_FEEDBACK if fb_on else 0)

    def leaks(c):  # c is a scored candidate; _ikeys came from its source item, so every id matches, not just the trakt id
        bad = c["id"] in guard_ids or bool(c["_ikeys"] & guard_keys)
        if bad and c["id"] not in leaked:
            leaked.add(c["id"])
            print(f"WARNING leak guard dropped {c['title']!r} (trakt {c['id']}) from {kind} recommendations", file=sys.stderr)
        return bad

    scored = sorted((score(e["item"], e["in_recs"], e["related"], e["trending"], e["watchlist"], e["anticipated"], e["theaters"])
                     for e in pool.values()), key=lambda r: -r["score"])
    scored = [c for c in scored if not leaks(c)]

    # ---- strategy rows (a title appears in at most one row) ----
    rows, used = [], set()
    def row(rid, title, subtitle, strategy, candidates, n=ROW_SIZE):
        picked = [i for i in candidates if i["id"] not in used and not leaks(i)][:n]
        if len(picked) < MIN_ROW and rid != "top":
            return
        used.update(i["id"] for i in picked)
        rows.append({"id": rid, "title": title, "subtitle": subtitle, "strategy": strategy, "items": [_public(i) for i in picked]})

    if resolved:
        # Built before the top picks so those cannot take every fitting title and leave the row empty, and shown first so
        # the hero is the best vibe match, not the no-vibe list. Only titles that
        # fit at least one vibe; titles that fit every vibe first. No filler when nothing fits.
        row("vibe", "Matches your vibe", "Titles that fit every vibe come first, then those that fit some", "vibe",
            sorted((r for r in scored if any(r["_vhits"])), key=lambda r: (r["_late"], -sum(r["_vhits"]), -r["_vibe"], -r["_overlap"], -r["score"])))
    row("top", "Top picks for you", "Your taste, community ratings and Trakt's own signals, blended", "blend", scored, TOP_PICKS)
    row("watchlist", "From your watchlist", "Titles you saved on Trakt, ranked by how well they fit you", "watchlist",
        [r for r in scored if r["_watchlist"]])
    for seed, rating, _ in data["related"]:
        if rating is None or sum(1 for r in rows if r["strategy"] == "because") >= 2:
            continue
        row(f"because-{seed['ids']['trakt']}", f"Because you rated {seed['title']} {rating}/10", "Titles Trakt links to it, ranked for your taste", "because",
            [r for r in scored if any(t == seed["title"] for t, _ in r["_related"])])
    top_genres = [g for g, a in sorted(affinity.items(), key=lambda kv: -kv[1]) if g in prof["genres"] and a > 0.15][:3]
    for g in top_genres:
        row(f"genre-{g}", f"Top {g.replace('-', ' ')} for you", f"One of your strongest genres (affinity {affinity[g]:.2f})", "genre",
            [r for r in scored if g in r["_genres"]])
    for p in top_people(data, halflife_days, now)[:3]:
        credits = [it for it in data.get("credits", {}).get(str(p["id"]), []) if allowed(it)]  # prefetched; no network here
        row(f"actor-{p['id']}", f"With {p['name']}", f"They appear in {p['n']} titles you rated highly", "actor",
            sorted((score(it) for it in credits), key=lambda r: -r["score"]))
    top_subs = [s for s, a in sorted(affinity.items(), key=lambda kv: -kv[1]) if s in prof["subs"] and s not in prof["genres"] and a > 0.15][:2]
    for s in top_subs:
        row(f"sub-{s}", f"More {s.replace('-', ' ')}", f"A niche you rate highly (affinity {affinity[s]:.2f})", "subgenre",
            [r for r in scored if s in r["_subs"]])
    row("trending", "Trending now, matched to you", "What people are watching this week, ranked for your taste", "trending",
        [r for r in scored if r["_trending"]])
    row("anticipated", "Most anticipated", "What Trakt users are waiting for, ranked for your taste", "anticipated",
        [r for r in scored if r["_anticipated"]])
    row("theaters", "In theaters now", "Current box office, ranked for your taste", "theaters",
        [r for r in scored if r["_theaters"]])
    row("gems", "Hidden gems", "Well rated by the few who've seen them, and close to your taste", "gems",
        [r for r in scored if r["rating"] >= 7.5 and r["votes"] < 2000 and r["_aff"] >= 0.55])

    # Only the hero (first title of the first row) renders fanart, logo and the full overview.
    for ri, r in enumerate(rows):
        for ii, it in enumerate(r["items"]):
            if ri > 0:  # the first row holds the current and next heroes, which need full detail
                it["fanart"] = it["logo"] = None
                it["overview"] = it["overview"][:120]

    # ---- recommendation health metrics ----
    picks = next((r["items"] for r in rows if r["id"] == "top"), [])
    pairs = [(a, b) for i, a in enumerate(picks) for b in picks[i + 1:]]
    in_rows = {g for r in rows for it in r["items"] for g in it["tags"]}
    wanted = [g for g, a in sorted(affinity.items(), key=lambda kv: -kv[1]) if a > 0][:10]
    metrics = {
        "leaks_dropped": len(leaked), "feedback_error": fb_error, "pool_size": len(scored), "rows": len(rows), "titles_shown": sum(len(r["items"]) for r in rows),
        "diversity": round(sum(1 - _jaccard(set(a["tags"]), set(b["tags"])) for a, b in pairs) / len(pairs), 2) if pairs else None,
        "coverage": round(sum(1 for g in wanted if g in in_rows) / len(wanted), 2) if wanted else None,
        "novelty": round(sum(1 - min(math.log10((it["votes"] or 0) + 1) / 5, 1) for it in picks) / len(picks), 2) if picks else None,
        "feedback": {a: sum(1 for f in fb.values() if f["action"] == a) for a in ("like", "dislike", "seen")},
    }
    ranked = sorted(affinity.items(), key=lambda kv: -kv[1])
    counts = {}
    for r in scored:
        for t in r["tags"]:
            counts[t] = counts.get(t, 0) + 1
    out = {
        "rows": rows,
        "profile_url": f"https://trakt.tv/users/{data['user_slug']}" if data.get("user_slug") else None,
        "metrics": metrics,
        "profile": {
            "loved": [{"tag": t, "affinity": round(a, 2)} for t, a in ranked[:8] if a > 0],
            "disliked": [{"tag": t, "affinity": round(a, 2)} for t, a in ranked[::-1][:3] if a < 0],
            "watched": len(data["watched"]), "rated": len(data["ratings"]),
        },
        "chips": [t for t, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:24]],
        # how each vibe was read and how many unseen titles fit it, so the UI can explain itself and never show filler
        "vibe": vibes.summary(resolved, [sum(1 for r in scored if r["_vhits"][i]) for i in range(len(resolved))]),
        "hidden": [{"id": int(tid), "title": f["title"], "action": f["action"]}
                   for tid, f in sorted(fb.items(), key=lambda kv: -kv[1]["at"]) if f["action"] in HIDING],
    }
    if filling:
        out["filling"] = True  # more titles for a thin vibe are being fetched; ask again in a few seconds
    if include_pool:
        out["pool"] = [_public(r) for r in scored]
    elif not fb_error:  # never memoize a degraded answer
        _memo_put("recs", memo_key, data, out)
        _memo_put("score", memo_key, data, lambda it: score(it))  # the full scored dict: score, breakdown, tags, why
    return out


# ---- title search (header dropdown) --------------------------------------

def _search_rows(query, token):
    """Raw upstream rows, cached 5 min per normalized query and rate-limited."""
    norm = " ".join(query.lower().split())
    now = time.monotonic()
    with _search_lock:
        hit = _search_cache.get(norm)
        if hit and now - hit[0] < SEARCH_TTL:
            return hit[1]
    with _search_sem:
        with _search_gap:  # space upstream calls out so typing bursts do not eat Trakt's rate limit
            wait = _search_last[0] + SEARCH_GAP - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _search_last[0] = time.monotonic()
        rows = trakt.request(f"/search/movie,show?query={urllib.parse.quote(query)}&extended=full,images&limit=8", token=token)
    with _search_lock:
        if len(_search_cache) >= SEARCH_MAX:
            _search_cache.pop(min(_search_cache, key=lambda k: _search_cache[k][0]))
        _search_cache[norm] = (time.monotonic(), rows)
    return rows


def search(query, halflife_days=365):
    """Search Trakt for shows and movies. This is an explicit interactive call, so it does use the
    network; 'seen' and 'fit' come from the cached state and are None when a kind is not cached yet.
    They follow the same rules as the rows: feedback and Trakt hides count as seen, and fit uses the
    chosen memory and the residual profile when the holdout selected it."""
    rows = _search_rows(query, trakt.access_token())
    ctx, out = {}, []
    for r in rows:
        typ = r.get("type")
        if typ not in ("show", "movie") or typ not in r:
            continue
        item, kind = r[typ], ("shows" if typ == "show" else "movies")
        if kind not in ctx:
            data = _cache.get(kind)
            if not data:
                ctx[kind] = None
            else:
                fb = _feedback(kind)[0]
                prof = _profile(kind, data, halflife_days, fb)
                use_residual = data.get("verified") and evaluate(kind)["profile_target"] == "residual"
                blocked = set()
                for it in data.get("hidden_trakt", []):
                    blocked |= _keys(it)
                scorer = None
                if data.get("verified"):  # the rows' own scorer (D14); skipped while the state is half-built
                    recommend(kind, halflife_days)  # memoized; also registers the scorer
                    scorer = _memo_get("score", (kind, halflife_days, "", (), feedback.signature(), str(feedback.FILE)), data)
                ctx[kind] = {"prof": prof, "blocked": blocked, "scorer": scorer, "fb": fb,
                             "aff": _profile(kind, data, halflife_days, fb, residual=True)["affinity"] if use_residual else prof["affinity"],
                             "hidden": {int(t) for t, f in fb.items() if f["action"] in HIDING}}
        seen = fit = breakdown = None
        c = ctx[kind]
        if c:
            seen = bool(_keys(item) & (c["prof"]["seen_keys"] | c["blocked"])) or item["ids"]["trakt"] in c["hidden"]
            if c["scorer"]:
                scored_item = c["scorer"](item)
                fit, breakdown = scored_item["score"], scored_item["breakdown"]
            else:  # state not ready: taste and community rating only
                affs = [c["aff"].get(t, 0.0) for t in _tags(item)]
                aff01 = (sum(affs) / len(affs) + 1) / 2 if affs else 0.5
                fit = round((W_AFFINITY * aff01 + W_QUALITY * _quality(item)) / (W_AFFINITY + W_QUALITY) * 100)
        images = item.get("images") or {}
        first = lambda name: (images.get(name) or [None])[0]
        poster, fanart, logo = first("poster"), first("fanart"), first("logo")
        out.append({
            "id": item["ids"]["trakt"], "type": typ, "title": item["title"], "year": item.get("year"),
            "poster": f"https://{poster}" if poster else None, "rating": round(item.get("rating") or 0, 1),
            "url": f"https://trakt.tv/{kind}/{item['ids']['slug']}", "seen": seen, "fit": fit,
            # detail view (D25): everything the title dialog shows, in the shapes the rows use
            "kind": kind, "overview": (item.get("overview") or "")[:240], "tagline": item.get("tagline") or "",
            "tags": sorted(_tags(item)), "genres": sorted(_genres(item)), "runtime": item.get("runtime"),
            "votes": item.get("votes") or 0,
            "fanart": f"https://{fanart}" if fanart else None, "logo": f"https://{logo}" if logo else None,
            "feedback": ((c["fb"].get(str(item["ids"]["trakt"])) or {}).get("action") if c else None),
            "breakdown": breakdown,
        })
    return out


# ---- offline evaluation --------------------------------------------------

def _auc(pos, neg):
    if len(pos) < 10 or len(neg) < 10:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return round(wins / (len(pos) * len(neg)), 3)


def _z(xs):
    m = sum(xs) / len(xs)
    sd = (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5 or 1.0
    return [(x - m) / sd for x in xs]


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks, i = [0.0] * len(xs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1  # ties share the average rank
        i = j + 1
    return ranks


def _spearman(xs, ys):
    if len(xs) < 10:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / den, 3) if den else None


def evaluate(kind):
    """Holdout evaluation, computed once per activity watermark and per kind (see _evaluate)."""
    data = load(kind)
    sig = data["sig"]
    hit = _eval_cache.get(kind)
    if hit and hit[0] == sig:
        return hit[1]
    with _eval_locks[kind]:  # concurrent first requests compute it once
        hit = _eval_cache.get(kind)
        if hit and hit[0] == sig:
            return hit[1]
        result = _evaluate(kind, data)
        _eval_cache[kind] = (sig, result)
        return result


def _evaluate(kind, data):
    """Temporal holdout: learn from the oldest 80% of ratings, predict the newest 20%.

    Reports, per taste-memory setting and per profile target (absolute rating vs residual
    from community rating):
      auc        chance a title you rated 8+ outranks one rated 6 or less, personal score only
      resid_corr Spearman between the personal score and (your rating - community rating):
                 does the profile know when you differ from the crowd?
      blend_auc  best AUC of alpha * consensus + (1 - alpha) * personal (z-scored), and that alpha
    The baseline is the community rating alone (alpha = 1)."""
    key = KINDS[kind]
    rated = sorted(data["ratings"], key=lambda r: r["rated_at"])
    cut = int(len(rated) * 0.8)
    train, test = rated[:cut], rated[cut:]
    result = {"holdout": len(test), "curves": [], "baseline": None, "best": None, "best_alpha": None,
              "low_confidence": True, "profile_target": "absolute"}
    if len(test) >= 20:
        cutoff = _ts(test[0]["rated_at"])
        test_ids = {r[key]["ids"]["trakt"] for r in test}
        watched = [w for w in data["watched"] if _ts(w["last_watched_at"]) < cutoff and w[key]["ids"]["trakt"] not in test_ids]
        community = [r[key].get("rating") or 0 for r in test]
        resid = [r["rating"] - c for r, c in zip(test, community)]
        cons = _z(community)
        pos = [i for i, r in enumerate(test) if r["rating"] >= 8]
        neg = [i for i, r in enumerate(test) if r["rating"] <= 6]
        pick = lambda s, idx: [s[i] for i in idx]
        result.update(positives=len(pos), negatives=len(neg), low_confidence=min(len(pos), len(neg)) < 30,
                      baseline=_auc(pick(cons, pos), pick(cons, neg)))

        def variant(days, residual):
            aff = build_profile(watched, train, key, days, {}, cutoff, residual=residual)["affinity"]
            mean_aff = lambda r: (lambda t: sum(aff.get(x, 0) for x in t) / len(t) if t else 0)(_tags(r[key]))
            per = _z([mean_aff(r) for r in test])
            best = (None, None)
            for a in (i / 10 for i in range(11)):
                v = _auc(pick([a * c + (1 - a) * p for c, p in zip(cons, per)], pos), pick([a * c + (1 - a) * p for c, p in zip(cons, per)], neg))
                if v is not None and (best[1] is None or v > best[1]):
                    best = (a, v)
            return {"auc": _auc(pick(per, pos), pick(per, neg)), "resid_corr": _spearman(per, resid),
                    "alpha": best[0], "blend_auc": best[1]}

        for label, days in MEMORY:
            result["curves"].append({"label": label, "days": days,
                                     "absolute": variant(days, False), "residual": variant(days, True)})
        # Model selection by holdout: use the residual profile only if it predicts deviation from
        # consensus clearly better than the absolute one.
        mean_corr = lambda name: sum(c[name]["resid_corr"] or 0 for c in result["curves"]) / len(result["curves"])
        if len(test) >= 50 and mean_corr("residual") - mean_corr("absolute") >= 0.05:
            result["profile_target"] = "residual"
        target = result["profile_target"]
        corrs = [(c["label"], c[target]["resid_corr"] or 0) for c in result["curves"]]
        # Name a winner only if it beats the runner-up by about 1.5 standard errors
        # (SE of a rank correlation is roughly 1 / sqrt(n)) and the test set is large enough to trust.
        ranked = sorted(corrs, key=lambda c: -c[1])
        if not result["low_confidence"] and ranked[0][1] - ranked[1][1] >= 1.5 / math.sqrt(len(test)):
            result["best"] = ranked[0][0]
        result["best_alpha"] = next(c for c in result["curves"] if c["label"] == "1 year")[target]["alpha"]
    return result


# ---- insights dashboard --------------------------------------------------

def insights(kind, halflife_days=365):
    data = load(kind)
    key = KINDS[kind]
    now = datetime.now(timezone.utc)
    prof = build_profile(data["watched"], data["ratings"], key, halflife_days, _feedback(kind)[0], now)
    aff, exp = prof["affinity"], prof["exposure"]
    items = [e[0] for e in prof["entries"].values()]

    hist = [0] * 10
    for r in data["ratings"]:
        hist[min(max(r["rating"], 1), 10) - 1] += 1
    months = {}
    for w in data["watched"]:
        months.setdefault(_ts(w["last_watched_at"]).strftime("%Y-%m"), [0, 0])[0] += 1
    for r in data["ratings"]:
        months.setdefault(_ts(r["rated_at"]).strftime("%Y-%m"), [0, 0])[1] += 1
    recent = sorted(months)[-18:]
    decades, langs = {}, {}
    for it in items:
        if it.get("year"):
            decades[it["year"] // 10 * 10] = decades.get(it["year"] // 10 * 10, 0) + 1
        if it.get("language"):
            langs[it["language"]] = langs.get(it["language"], 0) + 1
    runtimes = [it["runtime"] for it in items if it.get("runtime")]
    pairs = [(r["rating"], r[key]["rating"]) for r in data["ratings"] if r[key].get("rating")]
    crowd_gap = round(sum(a - b for a, b in pairs) / len(pairs), 2) if pairs else None       # your average minus the crowd's
    agree_pct = round(sum(1 for a, b in pairs if abs(a - b) <= 1) / len(pairs), 2) if pairs else None
    top = lambda names, n: [{"tag": t, "affinity": round(aff[t], 2), "exposure": round(exp[t], 1)}
                            for t in sorted((t for t in aff if t in names), key=lambda t: -aff[t])[:n]]

    rec = recommend(kind, halflife_days)
    tiers = [
        {"name": "Your history", "fetched_at": data["user_at"], "ttl": TTL["user"], "driver": "Refetched when Trakt's activity watermark changes"},
        {"name": "Catalog (recommendations, trending, popular)", "fetched_at": data["catalog_at"], "ttl": TTL["catalog"], "driver": "Time based"},
        {"name": "Related titles and cast", "fetched_at": data["derived_at"], "ttl": TTL["derived"], "driver": "Refetched when your top-rated titles change"},
    ]
    return {
        "profile": {
            "watched": len(data["watched"]), "rated": len(data["ratings"]),
            "avg_rating": round(sum(r["rating"] for r in data["ratings"]) / len(data["ratings"]), 2) if data["ratings"] else None,
            "avg_runtime": round(sum(runtimes) / len(runtimes)) if runtimes else None,
            "rating_hist": hist, "crowd_gap": crowd_gap, "agree_pct": agree_pct,
            "genres": top(prof["genres"], 10), "subgenres": top(prof["subs"], 8),
            "decades": [{"decade": d, "count": decades[d]} for d in sorted(decades)],
            "languages": [{"lang": l, "count": c} for l, c in sorted(langs.items(), key=lambda kv: -kv[1])[:5]],
            "actors": [{"name": p["name"], "n": p["n"], "slug": p["slug"]} for p in top_people(data, halflife_days, now)[:6]],
            "activity": [{"month": m, "watched": months[m][0], "rated": months[m][1]} for m in recent],
        },
        "recs": rec["metrics"],
        "quality": evaluate(kind),
        "freshness": {"tiers": tiers, "last_check": data["checked"], "poll_seconds": POLL_SECONDS, "now": time.time()},
    }
