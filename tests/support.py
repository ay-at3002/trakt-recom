"""Shared fixtures and state reset for the offline tests."""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import engine  # noqa: E402
import trakt  # noqa: E402

def clean_env(**extra):
    """os.environ without GIT_* variables. Git runs hooks with GIT_DIR / GIT_INDEX_FILE pointing at the real repo, so a
    test that spawns git in a temp dir with those set would act on the real repo (it once flipped core.bare)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(extra)
    return env


NOW = datetime.now(timezone.utc)
iso = lambda days_ago: (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def item(tid, title, year=2020, genres=("drama",), subs=(), rating=7.5, votes=5000, **ids):
    return {"ids": {"trakt": tid, "slug": f"slug-{tid}", **ids}, "title": title, "year": year,
            "genres": list(genres), "subgenres": list(subs), "rating": rating, "votes": votes,
            "overview": f"{title} overview", "tagline": "", "runtime": 45, "language": "en", "images": {}}


def watched(it, days_ago=30):
    return {"plays": 1, "last_watched_at": iso(days_ago), "show": it}


def rated(it, score, days_ago=30):
    return {"rating": score, "rated_at": iso(days_ago), "show": it}


def make_state(**over):
    """A small, fully populated cache entry for kind 'shows'."""
    seen = [item(1, "Seen Drama", genres=("drama",), imdb="tt1", tmdb=11, tvdb=111),
            item(2, "Seen Anime", genres=("animation",), subs=("anime",), imdb="tt2", tmdb=22, tvdb=222),
            item(3, "Seen Comedy", genres=("comedy",), imdb="tt3", tmdb=33, tvdb=333)]
    state = {
        "watched": [watched(s) for s in seen],
        "ratings": [rated(seen[0], 9), rated(seen[1], 10), rated(seen[2], 4)],
        "recs": [item(10, "Fresh Drama", genres=("drama",)), item(11, "Fresh Anime", genres=("animation",), subs=("anime",))],
        "trending": [item(12, "Trending Comedy", genres=("comedy",))],
        "popular": [item(100 + i, f"Popular {i}", genres=("drama", "crime")) for i in range(20, 60)],  # big enough for several rows
        "related": [[seen[0], 9, [item(14, "Related Drama", genres=("drama",))]]],
        "people": [], "credits": {},
        "sig": "sig", "user_at": 1.0, "catalog_at": 1.0, "derived_at": 1.0, "checked": 1.0, "verified": True,
    }
    state.update(over)
    return state


def all_titles(result):
    return [i["title"] for row in result["rows"] for i in row["items"]]


def reset_engine_state():
    """Every module-level cache the engine and trakt keep, so no test sees another's leftovers."""
    for c in (engine._cache, engine._eval_cache, engine._search_cache, engine._last_forced, trakt._pending, *engine._memo.values()):
        c.clear()
    engine._search_last[0] = 0.0
    for table in (engine._fill_wanted, engine._fill_used, engine._fill_failed):
        for d in table.values():
            d.clear()
    engine._fill_running.update({k: False for k in engine.KINDS})
    engine._fill_calls.clear()
