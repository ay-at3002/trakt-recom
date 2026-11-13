"""Offline tests for the engine. No network: trakt.call is replaced with a function that raises.

    python3 -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import trakt  # noqa: E402
from support import NOW, all_titles, item, iso, make_state, rated, reset_engine_state, watched  # noqa: E402,F401

class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (feedback.FILE, engine.CACHE_DIR, trakt.call)
        feedback.FILE = Path(self.tmp.name) / "feedback.json"
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"

        def no_network(*a, **k):
            raise AssertionError("network used in an offline test")
        trakt.call = no_network
        reset_engine_state()
        engine.SEARCH_GAP = 0

    def tearDown(self):
        feedback.FILE, engine.CACHE_DIR, trakt.call = self.orig
        self.tmp.cleanup()
        reset_engine_state()
        engine.SEARCH_GAP = 0.15

    def recommend(self, state=None, **kw):
        engine._cache["shows"] = state or make_state()
        return engine.recommend("shows", include_pool=True, **kw)

    # ---- the invariant: never recommend anything already seen ----
    def test_seen_titles_are_never_recommended_by_any_identity(self):
        dupes = [
            item(901, "Different Name A", year=1999, imdb="tt1"),     # same IMDb id, new trakt id
            item(902, "Different Name B", year=1998, tmdb=22),        # same TMDB id
            item(903, "Different Name C", year=1997, tvdb=333),       # same TVDB id
            item(904, "Seen Drama", year=2020),                        # same title + year only
            item(905, "SEEN  ANIME!", year=2020),                      # title match ignores case and punctuation
        ]
        state = make_state(recs=make_state()["recs"] + dupes, popular=make_state()["popular"] + dupes)
        result = self.recommend(state)
        bad = {"Different Name A", "Different Name B", "Different Name C", "Seen Drama", "SEEN  ANIME!"}
        self.assertFalse(bad & set(all_titles(result)))
        self.assertFalse(bad & {i["title"] for i in result["pool"]})

    def test_watched_but_unrated_titles_are_excluded(self):
        extra = item(50, "Watched Only", imdb="tt50")
        state = make_state(watched=make_state()["watched"] + [watched(extra)],
                           recs=make_state()["recs"] + [item(951, "Same Id Other Name", imdb="tt50")])
        self.assertNotIn("Same Id Other Name", {i["title"] for i in self.recommend(state)["pool"]})

    # ---- feedback ----
    def test_dislike_and_seen_hide_a_title_like_keeps_it(self):
        target = self.recommend()["pool"][0]
        for action, hidden in (("dislike", True), ("seen", True), ("like", False)):
            feedback.record("shows", target["id"], action, target["tags"], target["title"])
            titles = {i["title"] for i in engine.recommend("shows", include_pool=True)["pool"]}
            self.assertEqual(target["title"] not in titles, hidden, action)
        feedback.record("shows", target["id"], "clear")
        self.assertIn(target["title"], {i["title"] for i in engine.recommend("shows", include_pool=True)["pool"]})

    def test_hidden_list_reports_dislikes_and_seen(self):
        pool = self.recommend()["pool"]
        feedback.record("shows", pool[0]["id"], "dislike", pool[0]["tags"], pool[0]["title"])
        feedback.record("shows", pool[1]["id"], "like", pool[1]["tags"], pool[1]["title"])
        hidden = engine.recommend("shows")["hidden"]
        self.assertEqual([h["title"] for h in hidden], [pool[0]["title"]])

    def test_dislike_lowers_the_score_of_similar_titles(self):
        pool = {i["title"]: i for i in self.recommend()["pool"]}
        # two dramas in the pool: dislike one, the other should score lower
        victim = pool["Fresh Drama"]
        neighbour_before = pool["Popular 20"]["score"]
        feedback.record("shows", victim["id"], "dislike", victim["tags"], victim["title"])
        after = {i["title"]: i for i in engine.recommend("shows", include_pool=True)["pool"]}
        self.assertLess(after["Popular 20"]["score"], neighbour_before)

    def test_like_raises_the_score_of_similar_titles(self):
        pool = {i["title"]: i for i in self.recommend()["pool"]}
        liked = pool["Fresh Drama"]
        before = pool["Popular 20"]["score"]
        feedback.record("shows", liked["id"], "like", liked["tags"], liked["title"])
        after = {i["title"]: i for i in engine.recommend("shows", include_pool=True)["pool"]}
        self.assertGreater(after["Popular 20"]["score"], before)

    def test_feedback_rejects_unknown_actions(self):
        with self.assertRaises(ValueError):
            feedback.record("shows", 1, "love")

    # ---- profile: decay and shrinkage ----
    def test_shorter_memory_weights_old_evidence_less(self):
        old_loved = item(70, "Old Loved", genres=("western",))
        new_hated = item(71, "New Hated", genres=("western",))
        w, r = [], [rated(old_loved, 10, days_ago=900), rated(new_hated, 2, days_ago=5)]
        short = engine.build_profile(w, r, "show", 30, {})["affinity"]["western"]
        lifetime = engine.build_profile(w, r, "show", 36500, {})["affinity"]["western"]
        self.assertLess(short, lifetime)  # recent dislike dominates when old evidence fades

    def test_decay_is_monotonic_in_halflife(self):
        # The recent rating is from today (no decay of its own), so only the old evidence's weight varies.
        old_loved = item(70, "Old Loved", genres=("western",))
        new_hated = item(71, "New Hated", genres=("western",))
        r = [rated(old_loved, 10, days_ago=900), rated(new_hated, 2, days_ago=0)]
        values = [engine.build_profile([], r, "show", d, {})["affinity"]["western"] for d in (30, 90, 365, 1095, 36500)]
        self.assertEqual(values, sorted(values))
        self.assertLess(values[0], values[-1])  # half-life really changes the profile

    def test_thin_evidence_is_shrunk_toward_zero(self):
        one = [rated(item(80, "One", genres=("noir",)), 10)]
        many = [rated(item(100 + i, f"M{i}", genres=("scifi",)), 10) for i in range(20)]
        affinity = engine.build_profile([], one + many, "show", 365, {})["affinity"]
        self.assertLess(affinity["noir"], affinity["scifi"])
        self.assertLess(abs(affinity["noir"]), 0.6)

    def test_residual_profile_is_zero_when_you_agree_with_the_crowd(self):
        agree = rated(item(90, "Agree", genres=("mystery",), rating=9.0), 9)
        above = rated(item(91, "Above", genres=("horror",), rating=5.0), 9)
        aff = engine.build_profile([], [agree, above], "show", 365, {}, residual=True)["affinity"]
        self.assertAlmostEqual(aff["mystery"], 0.0, places=6)
        self.assertGreater(aff["horror"], 0.1)

    # ---- rows ----
    def test_no_title_appears_in_two_rows(self):
        titles = all_titles(self.recommend())
        self.assertEqual(len(titles), len(set(titles)))

    def test_rows_have_the_contract_fields(self):
        result = self.recommend()
        self.assertTrue({"rows", "metrics", "profile", "chips", "hidden"} <= set(result))
        for row in result["rows"]:
            self.assertTrue({"id", "title", "subtitle", "strategy", "items"} <= set(row))
            for it in row["items"]:
                self.assertTrue({"id", "title", "year", "poster", "fanart", "logo", "tags", "rating", "votes", "overview", "url", "score", "why", "feedback"} <= set(it))
                self.assertFalse([k for k in it if k.startswith("_")])  # internals never leak

    def test_vibe_adds_a_row_and_only_when_requested(self):
        self.assertNotIn("vibe", [r["strategy"] for r in self.recommend()["rows"]])
        self.assertIn("vibe", [r["strategy"] for r in self.recommend(vibe_text="comedy overview")["rows"]])

    # ---- Trakt-side signals: hidden items, watchlist, anticipated ----
    def test_titles_hidden_on_trakt_are_never_recommended(self):
        state = make_state(hidden_trakt=[item(960, "Hidden On Trakt", imdb="tt960")],
                           recs=make_state()["recs"] + [item(961, "Reappears Under New Id", imdb="tt960")])
        pool = {i["title"] for i in self.recommend(state)["pool"]}
        self.assertFalse({"Hidden On Trakt", "Reappears Under New Id"} & pool)

    def test_watchlist_row_lists_saved_unseen_titles_only(self):
        saved = [item(970 + i, f"Saved {i}", genres=("horror",)) for i in range(6)]
        already_seen = item(980, "Saved But Seen", genres=("horror",), imdb="tt1")  # same IMDb id as a watched title
        rows = {r["strategy"]: r for r in self.recommend(make_state(watchlist=saved + [already_seen]))["rows"]}
        titles = {i["title"] for i in rows["watchlist"]["items"]}
        self.assertTrue(titles)
        self.assertNotIn("Saved But Seen", titles)
        self.assertTrue(all("On your Trakt watchlist" in i["why"] for i in rows["watchlist"]["items"]))

    def test_anticipated_and_theaters_rows_appear_when_data_exists(self):
        coming = [item(990 + i, f"Coming {i}", genres=("horror",)) for i in range(6)]
        playing = [item(1000 + i, f"Playing {i}", genres=("horror",)) for i in range(6)]
        strategies = [r["strategy"] for r in self.recommend(make_state(anticipated=coming, boxoffice=playing))["rows"]]
        self.assertIn("anticipated", strategies)
        self.assertIn("theaters", strategies)

    def test_profile_url_is_built_from_the_real_slug(self):
        self.assertEqual(self.recommend(make_state(user_slug="someone"))["profile_url"], "https://trakt.tv/users/someone")
        self.assertIsNone(self.recommend(make_state())["profile_url"])

    # ---- evaluation ----
    def test_auc_is_none_on_tiny_samples(self):
        self.assertIsNone(engine._auc([1, 2], [0]))
        self.assertIsNone(engine._auc(list(range(9)), list(range(20))))

    def test_auc_extremes(self):
        self.assertEqual(engine._auc(list(range(10, 30)), list(range(10))), 1.0)
        self.assertEqual(engine._auc(list(range(10)), list(range(10, 30))), 0.0)

    def test_evaluate_skips_tiny_histories(self):
        engine._cache["shows"] = make_state()
        result = engine.evaluate("shows")
        self.assertEqual(result["curves"], [])
        self.assertIsNone(result["best"])
        self.assertEqual(result["profile_target"], "absolute")

    def test_spearman_handles_ties_and_direction(self):
        self.assertEqual(engine._spearman(list(range(20)), list(range(20))), 1.0)
        self.assertEqual(engine._spearman(list(range(20)), list(range(20, 0, -1))), -1.0)
        self.assertIsNone(engine._spearman([1, 2, 3], [1, 2, 3]))

    def test_insights_actor_entries_carry_the_person_slug_for_trakt_links(self):
        people = [{"rating": 9, "rated_at": iso(10), "cast": [{"id": 5, "name": "Ada Actor", "slug": "ada-actor"}]} for _ in range(2)]
        engine._cache["shows"] = make_state(people=people)
        self.assertEqual(engine.insights("shows")["profile"]["actors"], [{"name": "Ada Actor", "n": 2, "slug": "ada-actor"}])

    # ---- title search ----
    def test_search_flags_seen_titles_and_scores_fit(self):
        engine._cache["shows"] = make_state()  # movies deliberately not cached
        fake = [{"type": "show", "score": 9, "show": item(1, "Seen Drama", imdb="tt1")},
                {"type": "show", "score": 8, "show": item(300, "Brand New", genres=("drama",))},
                {"type": "movie", "score": 7, "movie": item(400, "Some Movie")},
                {"type": "person", "score": 1, "person": {"name": "Ignored"}}]
        orig = (trakt.request, trakt.access_token)
        trakt.request, trakt.access_token = (lambda *a, **k: fake), (lambda: "token")
        try:
            results = {r["title"]: r for r in engine.search("anything")}
        finally:
            trakt.request, trakt.access_token = orig
        self.assertEqual(set(results), {"Seen Drama", "Brand New", "Some Movie"})  # people are dropped
        self.assertTrue(results["Seen Drama"]["seen"])
        self.assertFalse(results["Brand New"]["seen"])
        self.assertIsInstance(results["Brand New"]["fit"], int)
        self.assertIsNone(results["Some Movie"]["fit"])   # movies not cached: no fit, no seen flag
        self.assertIsNone(results["Some Movie"]["seen"])
        self.assertTrue(results["Brand New"]["url"].startswith("https://trakt.tv/shows/"))
        self.assertTrue(results["Some Movie"]["url"].startswith("https://trakt.tv/movies/"))

    def test_insights_reports_how_you_compare_with_the_crowd(self):
        engine._cache["shows"] = make_state()
        profile = engine.insights("shows")["profile"]
        self.assertIn("crowd_gap", profile)
        self.assertIn("agree_pct", profile)

    def test_insights_has_the_contract_keys(self):
        engine._cache["shows"] = make_state()
        result = engine.insights("shows")
        self.assertEqual(set(result), {"profile", "recs", "quality", "freshness"})
        self.assertTrue({"watched", "rated", "rating_hist", "genres", "subgenres", "decades", "languages", "actors", "activity"} <= set(result["profile"]))
        self.assertEqual(len(result["freshness"]["tiers"]), 3)


if __name__ == "__main__":
    unittest.main()
