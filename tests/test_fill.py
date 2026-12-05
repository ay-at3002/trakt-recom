"""Offline tests for the tag fill: thin vibes fetch more titles in the background, through the same gate and leak guard
as every other candidate. No network.

    python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import trakt  # noqa: E402
from support import all_titles, item, make_state, rated, reset_engine_state, watched  # noqa: E402


def zombies(n, start=2000, **kw):
    return [item(start + i, f"Zombie {i}", genres=("drama",), subs=("zombie",), **kw) for i in range(n)]


def rows_for(items, key="show"):
    return [{"watcher_count": 1000 - i, "play_count": 5000 - i, key: it} for i, it in enumerate(items)]


class FillTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, engine._start_fill)
        feedback.FILE = Path(self.tmp.name) / "feedback.json"
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"
        reset_engine_state()
        engine.SEARCH_GAP = 0
        self.calls, self.served, self.down = [], {}, False

        def no_network(*a, **k):
            raise AssertionError("unexpected network call")

        def request(path, body=None, token=None, timeout=30):
            self.calls.append((path, token))
            if self.down:
                raise OSError("down")
            tag = path.split("=")[1].split("&")[0]
            return rows_for(self.served.get(tag, []))
        trakt.call, trakt.request = no_network, request
        engine._start_fill = lambda kind: engine._run_fill(kind)   # the worker runs inline

    def tearDown(self):
        feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, engine._start_fill = self.orig
        self.tmp.cleanup()
        reset_engine_state()
        engine.SEARCH_GAP = 0.15

    def state(self, popular=(), **over):
        base = make_state()
        return make_state(popular=base["popular"] + list(popular), **over)

    def recommend(self, state, vibe="", **kw):
        engine._cache["shows"] = state
        return engine.recommend("shows", vibe_text=vibe, **kw)

    def vibe_row(self, res):
        return next((r for r in res["rows"] if r["id"] == "vibe"), None)

    # ---- the fill itself ----
    def test_a_thin_vibe_fetches_its_tag_in_the_background_and_then_has_a_row(self):
        self.served["zombie"] = zombies(30)
        state = self.state(zombies(3, start=900))
        first = self.recommend(state, "zombies")
        self.assertTrue(first["filling"])
        self.assertEqual(first["vibe"][0]["matches"], 3)
        self.assertIsNone(self.vibe_row(first))          # three titles are below the row minimum
        self.assertEqual([c[0] for c in self.calls], [f"/shows/played/all?subgenres=zombie&limit=100&{engine.EXT}"])
        self.assertEqual([c[1] for c in self.calls], [None], "the public list is fetched without a user token")
        after = self.recommend(engine._cache["shows"], "zombies")   # the same request, a new state object
        self.assertNotIn("filling", after)
        self.assertEqual(after["vibe"][0]["matches"], 33)
        row = self.vibe_row(after)
        self.assertEqual(len(row["items"]), engine.ROW_SIZE)
        self.assertTrue(all("Zombie" in i["title"] for i in row["items"]))
        self.assertEqual(len(self.calls), 1, "a cached tag is not fetched again")
        self.assertEqual(len(json.loads((engine.CACHE_DIR / "shows.json").read_text())["fill"]["zombie"]["items"]), 30)

    def test_memoised_thin_result_is_replaced_once_the_fill_lands(self):
        engine._start_fill = lambda kind: None            # the fill is queued but has not run yet
        self.served["zombie"] = zombies(30)
        state = self.state(zombies(3, start=900))
        engine._cache["shows"] = state
        thin = engine.recommend("shows", vibe_text="zombies")
        self.assertIs(engine.recommend("shows", vibe_text="zombies"), thin, "the thin answer is memoised meanwhile")
        engine._run_fill("shows")                         # the worker finishes
        fresh = engine.recommend("shows", vibe_text="zombies")
        self.assertIsNot(fresh, thin)
        self.assertIsNotNone(self.vibe_row(fresh))

    def test_fill_titles_do_not_change_how_the_typed_text_is_read(self):
        fill = zombies(30)
        for it in fill:
            it["overview"] = "zombis everywhere"          # the typed word, misspelt, appears in every fill title
        self.served["zombie"] = fill
        state = self.state(zombies(3, start=900))
        engine._cache["shows"] = state
        before = engine.recommend("shows", vibe_text="zombis")["vibe"]
        after = engine.recommend("shows", vibe_text="zombis")["vibe"]
        self.assertGreater(after[0]["matches"], before[0]["matches"], "the fill landed")
        for key in ("text", "tags", "keywords"):
            self.assertEqual(after[0][key], before[0][key], f"fill titles must not change the readout ({key})")

    def test_genres_use_the_genres_filter_and_other_tags_the_subgenres_filter(self):
        self.recommend(self.state(), "western")
        self.recommend(self.state(), "zombies")
        paths = [c[0] for c in self.calls]
        self.assertTrue(any("/shows/played/all?genres=western&" in p for p in paths), paths)
        self.assertTrue(any("/shows/played/all?subgenres=zombie&" in p for p in paths), paths)

    def test_talk_show_musical_and_medical_are_never_filled(self):
        for vibe, tag in (("talk show", "talk-show"), ("musical", "musical"), ("medical", "medical-drama")):
            self.served[tag] = [item(3000 + i, f"Fill {i}", genres=(tag,), subs=(tag, "jukebox-musical")) for i in range(25)]
            engine._memo["recs"].clear()
            res = self.recommend(self.state(), vibe)
            self.assertEqual(self.calls, [], vibe)
            self.assertNotIn("filling", res, vibe)
            self.assertEqual(res["vibe"][0]["matches"], 0, vibe)

    # ---- which fetched titles count ----
    def christmas(self, n, start, subs, rating=7.5):
        return [item(start + i, f"Xmas {start + i}", subs=subs, rating=rating) for i in range(n)]

    def test_a_fill_title_needs_the_top_tag_and_when_there_are_several_one_more_fit_tag(self):
        self.served["christmas"] = (self.christmas(8, 3000, ("christmas", "christmas-eve"))      # fits
                                    + self.christmas(8, 3100, ("christmas",))              # one loose tag only
                                    + self.christmas(8, 3200, ("holiday",))                # no top tag
                                    + self.christmas(8, 3400, ("christmas", "holiday")))   # the second tag is below the fit line
        self.served["christmas-eve"] = self.christmas(8, 3300, ("christmas-eve", "christmas-thriller"))   # no top tag
        first = self.recommend(self.state(), "christmas", include_pool=True)
        after = self.recommend(engine._cache["shows"], "christmas", include_pool=True)
        self.assertEqual(after["vibe"][0]["matches"], 8)
        shown = {i["title"] for i in after["pool"]}
        self.assertTrue({f"Xmas {i}" for i in range(3000, 3008)} <= shown)
        self.assertFalse(shown & {f"Xmas {i}" for i in list(range(3100, 3108)) + list(range(3200, 3208)) + list(range(3300, 3308)) + list(range(3400, 3408))})
        self.assertTrue(first["filling"])

    def test_a_single_fit_tag_vibe_needs_only_that_tag(self):
        # "zombies" has one fit tag: a title carrying just `zombie` qualifies even though the vibe lists no other tag
        self.served["zombie"] = zombies(25)
        self.recommend(self.state(zombies(3, start=900)), "zombies")
        res = self.recommend(engine._cache["shows"], "zombies", include_pool=True)
        self.assertEqual(res["vibe"][0]["matches"], 28)
        self.assertTrue(any(i["title"] == "Zombie 0" for i in res["pool"]), "a title carrying only `zombie` is in the pool")
        self.assertEqual(len(self.vibe_row(res)["items"]), engine.ROW_SIZE, "and the vibe row is full")

    def test_fill_titles_with_more_of_the_vibes_tags_come_first(self):
        weak = self.christmas(6, 3000, ("christmas", "christmas-eve"), rating=9.0)
        strong = self.christmas(6, 3100, ("christmas", "christmas-eve", "christmas-thriller"), rating=6.0)
        self.served["christmas"] = weak + strong
        self.recommend(self.state(), "christmas")
        row = self.vibe_row(self.recommend(engine._cache["shows"], "christmas"))
        self.assertEqual({i["title"] for i in row["items"][:6]}, {f"Xmas {i}" for i in range(3100, 3106)})

    def test_pool_titles_stay_ahead_of_fill_titles_when_the_pool_already_serves_the_vibe(self):
        pool = [item(900 + i, f"Pool Zombie {i}", subs=("zombie",), rating=5.0, votes=150) for i in range(6)]
        self.served["zombie"] = [item(2000 + i, f"Fill Zombie {i}", subs=("zombie",), rating=9.9, votes=90000) for i in range(30)]
        self.recommend(self.state(pool), "zombies")
        row = self.vibe_row(self.recommend(engine._cache["shows"], "zombies"))
        titles = [i["title"] for i in row["items"]]
        self.assertEqual(len(titles), engine.ROW_SIZE)
        self.assertTrue(all(t.startswith("Pool") for t in titles[:6]), titles)
        self.assertTrue(all(t.startswith("Fill") for t in titles[6:]), titles)

    def test_fill_titles_may_lead_when_the_pool_has_fewer_than_four_fits(self):
        pool = [item(900 + i, f"Pool Zombie {i}", subs=("zombie",), rating=5.0, votes=150) for i in range(3)]
        self.served["zombie"] = [item(2000 + i, f"Fill Zombie {i}", subs=("zombie",), rating=9.9, votes=90000) for i in range(30)]
        self.recommend(self.state(pool), "zombies")
        row = self.vibe_row(self.recommend(engine._cache["shows"], "zombies"))
        self.assertTrue(row["items"][0]["title"].startswith("Fill"))

    # ---- what a fetched row must look like ----
    def test_rows_that_cannot_be_rendered_are_skipped_not_the_whole_tag(self):
        good = zombies(25)
        no_slug = item(7001, "No Slug", subs=("zombie",))
        del no_slug["ids"]["slug"]
        bad_slug = item(7002, "Bad Slug", subs=("zombie",))
        bad_slug["ids"]["slug"] = "Not A Slug!"
        str_votes = item(7003, "String Votes", subs=("zombie",))
        str_votes["votes"] = "99999"
        none_votes = item(7004, "No Votes", subs=("zombie",))
        none_votes["votes"] = None
        self.served["zombie"] = [no_slug, bad_slug, str_votes, none_votes] + good
        self.recommend(self.state(zombies(3, start=900)), "zombies")
        stored = engine._cache["shows"]["fill"]["zombie"]["items"]
        self.assertEqual([i["title"] for i in stored], [i["title"] for i in good])
        res = self.recommend(engine._cache["shows"], "zombies")     # the output builder does not raise
        self.assertEqual(res["vibe"][0]["matches"], 28)

    # ---- failure and budget ----
    def test_a_failure_outside_the_fetch_still_clears_the_queue_and_backs_off(self):
        engine._cache["shows"] = self.state(zombies(3, start=900))
        self.served["zombie"] = zombies(25)
        engine._fill_wanted["shows"]["zombie"] = 1.0
        real = engine._commit
        def boom(*a, **k):
            raise OSError("disk full")
        engine._commit = boom
        try:
            with self.assertRaises(OSError):
                engine.fill_pending("shows")
        finally:
            engine._commit = real
        self.assertEqual(engine._fill_wanted["shows"], {})
        self.assertIn("zombie", engine._fill_failed["shows"])
        self.assertFalse(engine._want_fill("shows", ["zombie"], engine._cache["shows"]), "not queued again inside the back-off")

    def test_at_most_thirty_fill_requests_per_ten_minutes(self):
        engine._cache["shows"] = self.state()
        old = engine.FILL_BUDGET
        engine.FILL_BUDGET = 4
        self.addCleanup(setattr, engine, "FILL_BUDGET", old)
        for i in range(6):
            engine._fill_wanted["shows"][f"t{i}"] = float(i)
        self.assertEqual(len(engine.fill_pending("shows")), 4)
        self.assertEqual(len(self.calls), 4)
        self.assertEqual(sorted(engine._fill_failed["shows"]), ["t4", "t5"], "the rest back off")
        engine._fill_wanted["shows"]["t9"] = 9.0
        self.assertEqual(engine.fill_pending("shows"), [], "the window is spent")
        self.assertEqual(len(self.calls), 4)

    def test_nothing_changes_when_no_fill_is_needed(self):
        state = self.state(zombies(30, start=900))
        with_fill = dict(state, fill={"zombie": {"at": 9e9, "items": zombies(5, start=5000)},
                                      "horror": {"at": 9e9, "items": [item(6000, "Horror X", subs=("horror",))]}})
        for vibe in ("", "zombies", "xyzzy"):
            a = json.dumps(self.recommend(state, vibe), sort_keys=True)
            b = json.dumps(self.recommend(with_fill, vibe), sort_keys=True)
            self.assertEqual(a, b, f"vibe {vibe!r}: a fill key must not change a no-vibe or well-stocked answer")
        self.assertEqual(self.calls, [], "no fetch for a no-vibe or well-stocked request")

    def test_unknown_vibes_and_keyword_vibes_fetch_nothing(self):
        for vibe in ("xyzzy", "plugh quux"):
            res = self.recommend(self.state(), vibe)
            self.assertNotIn("filling", res)
        self.assertEqual(self.calls, [], "only tag slugs ever leave the machine, never the typed text")

    def test_only_validated_tag_slugs_are_sent(self):
        for bad in ("Scary Movies", "a/b", "x&y=1", "", "-x", "x--y"):
            with self.assertRaises(ValueError):
                engine._fetch_fill_tag("shows", bad)
        self.assertEqual(self.calls, [])

    # ---- bounds ----
    def test_a_vibe_asks_for_at_most_three_tags(self):
        res = self.recommend(self.state(), "scary", include_pool=False)   # many strong horror tags, few titles in this small pool
        asked = {c[0].split("=")[1].split("&")[0] for c in self.calls}
        self.assertLessEqual(len(asked), engine.FILL_TAGS_PER_VIBE)
        self.assertTrue(asked)

    def test_the_cache_holds_at_most_forty_tags_and_fifty_titles_each_least_recently_used_first(self):
        old = {f"tag{i}": {"at": 100.0 + i, "items": []} for i in range(engine.FILL_MAX_TAGS)}
        state = self.state(fill=old)
        engine._cache["shows"] = state
        engine._fill_used["shows"]["tag0"] = 10 ** 10        # tag0 was used just now, so tag1 is the oldest
        engine._fill_wanted["shows"]["zombie"] = 1.0
        self.served["zombie"] = zombies(120)
        self.assertEqual(engine.fill_pending("shows"), ["zombie"])
        fill = engine._cache["shows"]["fill"]
        self.assertEqual(len(fill), engine.FILL_MAX_TAGS)
        self.assertIn("tag0", fill)
        self.assertNotIn("tag1", fill)
        self.assertEqual(len(fill["zombie"]["items"]), engine.FILL_ITEMS)

    def test_a_run_fetches_at_most_six_tags(self):
        for i in range(10):
            engine._fill_wanted["shows"][f"t{i}"] = float(i)
        engine._cache["shows"] = self.state()
        self.assertEqual(len(engine.fill_pending("shows")), engine.FILL_PER_RUN)
        self.assertEqual(len(engine._fill_wanted["shows"]), 4)

    def test_a_failed_fetch_keeps_the_old_fill_and_is_not_retried_at_once(self):
        old = {"zombie": {"at": 1.0, "items": zombies(4, start=7000)}}
        state = self.state(zombies(3, start=900), fill=old)
        engine._cache["shows"] = state
        self.down = True
        res = engine.recommend("shows", vibe_text="zombies")     # the cached tag is stale (at=1.0): it is queued, the fetch fails
        self.assertEqual(engine._cache["shows"]["fill"], old, "the old items survive a failed fetch")
        self.assertIn("zombie", engine._fill_failed["shows"])
        n = len(self.calls)
        engine._memo["recs"].clear()
        self.recommend(engine._cache["shows"], "zombies")
        self.assertEqual(len(self.calls), n, "no retry inside the back-off window")
        self.assertEqual(res["vibe"][0]["matches"], 3 + 4, "the stale fill still counts while a refresh is pending")

    def test_one_worker_per_kind(self):
        started = []
        engine._start_fill = lambda kind: started.append(kind)
        for vibe in ("zombies", "zombies", "sports"):
            self.recommend(self.state(), vibe)
            engine._memo["recs"].clear()
        self.assertEqual(started, ["shows"], "a second request does not start a second worker while one is running")

    # ---- the gate and the leak guard ----
    def never_shown(self):
        """Fill items the user must never see, each excluded for a different reason."""
        return {
            "watched": item(8001, "Zombie Watched", subs=("zombie",)),
            "rated": item(8002, "Zombie Rated", subs=("zombie",)),
            "by_imdb": item(8003, "Zombie Renamed", subs=("zombie",), imdb="tt1", tmdb=1, tvdb=1),     # same imdb as Seen Drama
            "by_title": item(8004, "Seen Anime", year=2020, subs=("zombie",)),                           # same title and year, no shared id
            "hidden_fb": item(8005, "Zombie Disliked", subs=("zombie",)),
            "hidden_trakt": item(8006, "Zombie Hidden On Trakt", subs=("zombie",)),
        }

    def state_with_blocked_fill(self):
        bad = self.never_shown()
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {"8005": {"action": "dislike", "tags": ["zombie"], "title": "Zombie Disliked", "at": 1700000000}}}))
        base = make_state()
        state = make_state(
            watched=base["watched"] + [watched(bad["watched"])],
            ratings=base["ratings"] + [rated(bad["rated"], 8)],
            hidden_trakt=[bad["hidden_trakt"]],
            popular=base["popular"] + zombies(2, start=900),
            fill={"zombie": {"at": 9e9, "items": list(bad.values()) + zombies(25, start=9000)}})
        return state, bad

    def test_blocked_titles_never_enter_through_the_fill(self):
        state, bad = self.state_with_blocked_fill()
        res = self.recommend(state, "zombies", include_pool=True)
        shown = set(all_titles(res)) | {i["title"] for i in res["pool"]}
        self.assertFalse(shown & {b["title"] for b in bad.values()}, shown & {b["title"] for b in bad.values()})
        self.assertEqual(res["vibe"][0]["matches"], 27)       # the 25 good fill titles and the 2 already in the pool
        self.assertEqual(res["metrics"]["leaks_dropped"], 0)  # the gate caught them before the guard had to

    def test_the_leak_guard_still_drops_them_when_the_gate_is_open(self):
        state, bad = self.state_with_blocked_fill()
        real = engine._gate
        engine._gate = lambda *a, **k: True                    # a path that forgot the gate
        self.addCleanup(setattr, engine, "_gate", real)
        with redirect_stderr(StringIO()):
            res = self.recommend(state, "zombies", include_pool=True)
        shown = set(all_titles(res)) | {i["title"] for i in res["pool"]}
        blocked = {b["title"] for b in bad.values()}
        self.assertFalse(shown & blocked, shown & blocked)
        self.assertEqual(res["metrics"]["leaks_dropped"], len(bad))


if __name__ == "__main__":
    unittest.main()
