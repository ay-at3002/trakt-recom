"""Leak guard, search behaviour, evaluation with real numbers, disk cache and force cooldown. No network."""
import io
import json
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import trakt  # noqa: E402
from support import all_titles, item, iso, make_state, rated, reset_engine_state, watched  # noqa: E402

BAD = {"Dupe IMDb", "Dupe TMDB", "Seen Drama", "Hidden By Feedback", "Hidden On Trakt"}


def poisoned_state():
    base = make_state()
    dupes = [item(901, "Dupe IMDb", year=1999, imdb="tt1"), item(902, "Dupe TMDB", year=1998, tmdb=22),
             item(904, "Seen Drama", year=2020), item(910, "Hidden By Feedback"), item(911, "Hidden On Trakt", imdb="tt960")]
    people = [{"rating": 9, "rated_at": iso(5), "cast": [{"id": 5, "name": "Ada", "slug": "ada"}]},
              {"rating": 9, "rated_at": iso(6), "cast": [{"id": 5, "name": "Ada", "slug": "ada"}]}]
    return make_state(
        recs=base["recs"] + dupes, popular=base["popular"] + dupes, trending=base["trending"] + dupes,
        anticipated=dupes, boxoffice=dupes, watchlist=dupes, hidden_trakt=[item(960, "H", imdb="tt960")],
        related=[[base["related"][0][0], 9, base["related"][0][2] + dupes]], people=people,
        credits={"5": [{**d, "votes": 500} for d in dupes] + [item(920 + i, f"Ada Fresh {i}", genres=("drama",)) for i in range(6)]})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, trakt.access_token, engine.SEARCH_GAP, engine.time)
        feedback.FILE = Path(self.tmp.name) / "feedback.json"
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"
        trakt.call = lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used in an offline test"))
        trakt.access_token = lambda: "token"
        engine.SEARCH_GAP = 0
        reset_engine_state()

    def tearDown(self):
        (feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, trakt.access_token, engine.SEARCH_GAP, engine.time) = self.orig
        self.tmp.cleanup()
        reset_engine_state()

    def bypass_gate(self, fn):
        orig = engine._gate
        engine._gate = lambda *a: True  # a future code path that forgets the gate
        try:
            with redirect_stderr(io.StringIO()) as err:
                return fn(), err.getvalue()
        finally:
            engine._gate = orig


class LeakGuardTest(Base):
    def test_guard_is_quiet_when_the_gate_works(self):
        feedback.record("shows", 910, "dislike", ["drama"], "Hidden By Feedback")
        engine._cache["shows"] = poisoned_state()
        result = engine.recommend("shows", include_pool=True)
        self.assertEqual(result["metrics"]["leaks_dropped"], 0)
        self.assertFalse(BAD & set(all_titles(result)))
        self.assertTrue(any(r["strategy"] == "actor" for r in result["rows"]))  # the credits source was really exercised

    def test_guard_drops_and_counts_leaks_when_the_gate_is_bypassed(self):
        feedback.record("shows", 910, "dislike", ["drama"], "Hidden By Feedback")
        engine._cache["shows"] = poisoned_state()
        result, log = self.bypass_gate(lambda: engine.recommend("shows", vibe_text="overview", include_pool=True))
        self.assertFalse(BAD & set(all_titles(result)))
        self.assertFalse(BAD & {i["title"] for i in result["pool"]})
        self.assertFalse(BAD & {h["title"] for h in result["hidden"]} - {"Hidden By Feedback"})
        self.assertEqual(result["metrics"]["leaks_dropped"], 5)
        self.assertIn("leak guard dropped", log)

    def test_guard_covers_movies_too(self):
        movie = item(30, "Seen Movie", imdb="tt30")
        engine._cache["movies"] = make_state(
            watched=[{"plays": 1, "last_watched_at": iso(5), "movie": movie}], ratings=[{"rating": 9, "rated_at": iso(5), "movie": movie}],
            recs=[item(31, "Other Id Same Imdb", imdb="tt30"), item(32, "Fresh Movie")], popular=[], trending=[], related=[])
        result, _ = self.bypass_gate(lambda: engine.recommend("movies"))
        self.assertEqual(result["metrics"]["leaks_dropped"], 1)
        self.assertNotIn("Other Id Same Imdb", all_titles(result))

    def test_first_row_keeps_hero_detail_and_other_rows_are_trimmed(self):
        state = make_state()
        for it in state["popular"] + state["recs"] + state["trending"] + state["related"][0][2]:
            it["overview"] = "x" * 300
            it["images"] = {"fanart": ["f/f.jpg"], "logo": ["l/l.png"]}
        engine._cache["shows"] = state
        rows = engine.recommend("shows")["rows"]
        self.assertTrue(all(i["fanart"] and len(i["overview"]) == 240 for i in rows[0]["items"]))
        rest = [i for r in rows[1:] for i in r["items"]]
        self.assertTrue(rest and all(i["fanart"] is None and len(i["overview"]) <= 120 for i in rest))


class SearchTest(Base):
    def fake(self, hits):
        trakt.request = lambda *a, **k: hits

    def test_seen_follows_feedback_and_trakt_hides(self):
        engine._cache["shows"] = make_state(hidden_trakt=[item(960, "H", imdb="tt960")])
        self.fake([{"type": "show", "show": item(300, "Brand New")}, {"type": "show", "show": item(961, "Hidden Elsewhere", imdb="tt960")}])
        res = {r["title"]: r for r in engine.search("anything")}
        self.assertFalse(res["Brand New"]["seen"])
        self.assertTrue(res["Hidden Elsewhere"]["seen"])
        feedback.record("shows", 300, "dislike", [], "Brand New")
        self.assertTrue({r["title"]: r for r in engine.search("anything")}["Brand New"]["seen"])

    def test_movies_branch(self):
        movie = item(30, "Seen Movie", imdb="tt30")
        engine._cache["movies"] = make_state(watched=[{"plays": 1, "last_watched_at": iso(5), "movie": movie}], ratings=[], recs=[], popular=[], trending=[], related=[])
        self.fake([{"type": "movie", "movie": item(31, "Seen Movie Again", imdb="tt30")}])
        r = engine.search("seen movie")[0]
        self.assertTrue(r["seen"])
        self.assertIsInstance(r["fit"], int)
        self.assertTrue(r["url"].startswith("https://trakt.tv/movies/"))

    def test_fit_is_the_rows_score_for_the_same_title(self):
        engine._cache["shows"] = make_state()
        pool = engine.recommend("shows", 365, include_pool=True)["pool"]
        pick = next(p for p in pool if p["title"].startswith("Popular"))
        src = next(i for i in engine._cache["shows"]["popular"] if i["ids"]["trakt"] == pick["id"])
        self.fake([{"type": "show", "show": src}])
        self.assertEqual(engine.search("popular")[0]["fit"], pick["score"])

    def test_fit_follows_the_selected_memory(self):
        old, new = item(70, "Old Loved", genres=("western",)), item(71, "New Hated", genres=("western",))
        engine._cache["shows"] = make_state(ratings=[rated(old, 10, 900), rated(new, 2, 5)], watched=[],
                                            popular=[item(80, "Western Hit", genres=("western",))])
        self.fake([{"type": "show", "show": item(81, "Another Western", genres=("western",))}])
        short = engine.search("western", 30)[0]["fit"]
        lifetime = engine.search("western", 36500)[0]["fit"]
        self.assertLess(short, lifetime)

    def test_cache_eviction_keeps_the_newest(self):
        self.fake([])
        engine.SEARCH_MAX = 2
        try:
            for q in ("alpha", "bravo", "charlie"):
                engine.search(q)
        finally:
            engine.SEARCH_MAX = 200
        self.assertEqual(sorted(engine._search_cache), ["bravo", "charlie"])

    def test_cache_expires_after_the_ttl(self):
        calls = []
        trakt.request = lambda *a, **k: calls.append(1) or []
        engine.search("alpha")
        engine.search("alpha")
        key = next(iter(engine._search_cache))
        engine._search_cache[key] = (engine._search_cache[key][0] - engine.SEARCH_TTL - 1, [])
        engine.search("alpha")
        self.assertEqual(len(calls), 2)

    def test_upstream_errors_propagate_for_the_server_to_map(self):
        import urllib.error
        trakt.request = lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("u", 500, "x", {}, None))
        with self.assertRaises(urllib.error.HTTPError):
            engine.search("alpha")


class SearchDetailTest(Base):
    """D25: search results carry what the title detail dialog needs."""
    def hit(self, tid=300, title="Brand New", **kw):
        it = item(tid, title, genres=("drama", "crime"), subs=("Anime",), rating=8.04, votes=1234, **kw)
        it.update(overview="o" * 400, tagline="A tagline", runtime=52,
                  images={"poster": ["p.example/p.jpg"], "fanart": ["f.example/f.jpg"], "logo": ["l.example/l.png"]})
        return it

    def search(self, hits, q="brand"):
        trakt.request = lambda *a, **k: hits
        return engine.search(q)

    def test_detail_fields_and_types(self):
        engine._cache["shows"] = make_state()
        r = self.search([{"type": "show", "show": self.hit()}])[0]
        self.assertEqual((r["kind"], r["type"]), ("shows", "show"))
        self.assertEqual(r["tags"], ["anime", "crime", "drama"])      # genres + subgenres, lowercased, sorted like the rows
        self.assertEqual(r["genres"], ["crime", "drama"])
        self.assertEqual((r["tagline"], r["runtime"], r["votes"], r["rating"]), ("A tagline", 52, 1234, 8.0))
        self.assertEqual(len(r["overview"]), 240)
        self.assertEqual((r["fanart"], r["logo"], r["poster"]), ("https://f.example/f.jpg", "https://l.example/l.png", "https://p.example/p.jpg"))
        self.assertIsNone(r["feedback"])
        self.assertIsInstance(r["fit"], int)
        self.assertEqual(sum(r["breakdown"][k] for k in ("consensus", "taste", "source", "vibe", "feedback")), 100)
        self.assertTrue(all(isinstance(r[k], list) for k in ("tags", "genres")))

    def test_missing_optional_fields_become_safe_defaults(self):
        engine._cache["shows"] = make_state()
        bare = item(301, "Bare")
        for k in ("overview", "tagline", "runtime", "images", "votes"):
            bare.pop(k, None)
        bare["genres"] = None
        r = self.search([{"type": "show", "show": bare}], "bare")[0]
        self.assertEqual((r["overview"], r["tagline"], r["runtime"], r["votes"], r["genres"], r["tags"]), ("", "", None, 0, [], []))
        self.assertEqual((r["fanart"], r["logo"], r["poster"]), (None, None, None))

    def test_feedback_is_reflected_per_kind(self):
        engine._cache["shows"] = make_state()
        feedback.record("shows", 300, "like", [], "Brand New")
        feedback.record("shows", 301, "dislike", [], "Other")
        feedback.record("movies", 302, "seen", [], "A Movie")
        hits = [{"type": "show", "show": self.hit(300, "Brand New")}, {"type": "show", "show": self.hit(301, "Other")},
                {"type": "show", "show": self.hit(302, "Not A Show")}]
        res = {r["title"]: r for r in self.search(hits)}
        self.assertEqual((res["Brand New"]["feedback"], res["Other"]["feedback"], res["Not A Show"]["feedback"]), ("like", "dislike", None))
        self.assertTrue(res["Other"]["seen"])      # a dislike hides the title, as in the rows

    def test_unknown_kinds_are_skipped_and_uncached_kinds_degrade_gracefully(self):
        engine._cache["shows"] = make_state()      # movies deliberately not cached
        hits = [{"type": "person", "person": {"name": "Ada"}}, {"type": "episode", "episode": self.hit(9, "Ep")},
                {"type": "show"}, {"type": "movie", "movie": self.hit(400, "Some Movie")}]
        res = self.search(hits)
        self.assertEqual([r["title"] for r in res], ["Some Movie"])
        r = res[0]
        self.assertEqual((r["kind"], r["feedback"], r["fit"], r["seen"], r["breakdown"]), ("movies", None, None, None, None))
        self.assertEqual(r["tags"], ["anime", "crime", "drama"])

    def test_search_breakdown_equals_the_rows_breakdown_for_the_same_title(self):
        engine._cache["shows"] = make_state()
        pool = engine.recommend("shows", 365, include_pool=True)["pool"]
        pick = next(p for p in pool if p["title"].startswith("Popular"))
        src = next(i for i in engine._cache["shows"]["popular"] if i["ids"]["trakt"] == pick["id"])
        r = self.search([{"type": "show", "show": src}], "popular")[0]
        self.assertEqual(r["breakdown"], pick["breakdown"])
        self.assertEqual(r["fit"], pick["score"])
        self.assertEqual(r["tags"], pick["tags"])


class EvaluateAndSyncTest(Base):
    def test_evaluate_with_a_large_history(self):
        shows, rows, seen = [], [], []
        for i in range(150):
            it = item(1000 + i, f"T{i}", genres=(("drama", "comedy", "crime", "scifi", "horror")[i % 5],), rating=5 + (i % 5) * 0.5)
            rows.append(rated(it, (9, 4, 10, 3, 8, 5)[i % 6], days_ago=200 - i))
            seen.append(watched(it, days_ago=200 - i))
        engine._cache["shows"] = make_state(ratings=rows, watched=seen)
        q = engine.evaluate("shows")
        self.assertEqual(len(q["curves"]), 5)
        for c in q["curves"]:
            self.assertTrue({"absolute", "residual"} <= set(c))
            for v in (c["absolute"]["auc"], c["residual"]["auc"]):
                self.assertTrue(v is None or 0 <= v <= 1)
        self.assertIsNotNone(q["best_alpha"])
        self.assertIs(engine.evaluate("shows"), q)  # cached per kind and watermark

    def stub_sync(self, user_calls):
        engine._activity_signature = lambda k, t: "sig"
        engine._fetch_user = lambda k, t: user_calls.append(1) or ([], [], [], [])
        engine._fetch_catalog = lambda k, t: ([], [], [], [], [])
        engine._fetch_derived = lambda *a: ([], [], {})
        trakt.request = lambda *a, **k: {"user": {"ids": {"slug": "me"}}}
        self.addCleanup(lambda: [setattr(engine, n, f) for n, f in zip(("_activity_signature", "_fetch_user", "_fetch_catalog", "_fetch_derived"), self.fns)])

    fns = (engine._activity_signature, engine._fetch_user, engine._fetch_catalog, engine._fetch_derived)

    def test_corrupt_disk_cache_triggers_full_resync_and_a_private_rewrite(self):
        engine.CACHE_DIR.mkdir()
        (engine.CACHE_DIR / "shows.json").write_text("{")
        calls = []
        self.stub_sync(calls)
        engine.sync("shows")
        self.assertEqual(len(calls), 1)
        path = engine.CACHE_DIR / "shows.json"
        self.assertEqual(json.loads(path.read_text())["sig"], "sig")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(engine.CACHE_DIR.stat().st_mode & 0o777, 0o700)

    def test_old_state_version_refetches_everything(self):
        engine.CACHE_DIR.mkdir()
        (engine.CACHE_DIR / "shows.json").write_text(json.dumps({"version": engine.STATE_VERSION - 1, "sig": "sig", "user_at": 1e12}))
        calls = []
        self.stub_sync(calls)
        engine.sync("shows")
        self.assertEqual(len(calls), 1)

    def test_force_cooldown_window(self):
        clock, calls = [1000.0], []
        engine.time = types.SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0], sleep=lambda s: None)
        self.stub_sync(calls)
        engine.sync("shows", force=True)
        clock[0] = 1010
        engine.sync("shows", force=True)   # inside the 30 s window: coalesced
        self.assertEqual(len(calls), 1)
        clock[0] = 1031
        engine.sync("shows", force=True)   # window over: a real forced resync
        self.assertEqual(len(calls), 2)

    def test_unchanged_sync_keeps_the_state_object_so_memos_survive(self):
        self.stub_sync([])
        first = engine.sync("shows")
        self.assertIs(engine.sync("shows"), first)

    def test_optional_swallows_every_error_as_none(self):
        self.assertIsNone(engine._optional(lambda: 1 / 0))
        self.assertEqual(engine._optional(lambda: [1]), [1])


if __name__ == "__main__":
    unittest.main()
