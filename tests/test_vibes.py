"""Offline tests for vibe understanding (vibes.py and its use in engine.recommend). No network.

    python3 -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import trakt  # noqa: E402
import vibes  # noqa: E402
from support import all_titles, item, make_state, reset_engine_state, watched  # noqa: E402

VOCAB = {"horror", "folk-horror", "body-horror", "comedy", "buddy-comedy", "dark-comedy", "zombie", "giant-robot",
         "iyashikei", "slice-of-life", "drama"}


class SplitVibesTest(unittest.TestCase):
    def test_text_without_separators_is_segmented_longest_match_first(self):
        cases = {
            "scary feel good": ["scary", "feel good"],          # a lexicon phrase is one unit
            "dark comedy": ["dark comedy"],                    # an exact tag beats its two words
            "something mind bending": ["mind bending"],        # filler dropped, phrase kept
            "slow burn zombies": ["slow burn", "zombies"],
            "scary funny sad": ["scary", "funny", "sad"],
            "i want something cozy": ["cozy"],
            "sword and sorcery": ["sword-and-sorcery"],
            "Scary   Feel-Good": ["scary", "feel-good"],   # already hyphenated: one word that resolves
            "something": [],
        }
        for text, want in cases.items():
            self.assertEqual(vibes.split_vibes(text), want, text)

    def test_filler_words_are_dropped_before_they_can_match_tag_parts(self):
        # "movies", "shows" and "film" are parts of tags (b-movie, show-business, film-noir)
        self.assertEqual(vibes.split_vibes("scary movies"), ["scary"])
        self.assertEqual(vibes.split_vibes("funny shows"), ["funny"])
        self.assertEqual(vibes.split_vibes("a scary film"), ["scary"])
        big = vibes.KNOWN_TAGS | {"b-movie", "show-business", "film-noir"}
        self.assertEqual(vibes.split_vibes("scary movies", known=big), ["scary"])
        self.assertEqual(vibes.split_vibes("film noir", known=big), ["film noir"])  # a real tag still wins
        self.assertEqual([len(r["tags"]) > 0 for r in vibes.resolve_all("scary movies", [], big)], [True])

    def test_unresolved_words_form_one_keyword_vibe(self):
        self.assertEqual(vibes.split_vibes("xyzzy plugh scary"), ["scary", "xyzzy plugh"])
        self.assertEqual(vibes.split_vibes("xyzzy"), ["xyzzy"])
        r = vibes.resolve_all("xyzzy plugh", [], VOCAB)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["keywords"], ["plugh", "xyzzy"])

    def test_vocabulary_tags_segment_too(self):
        self.assertEqual(vibes.split_vibes("giant robot zombie", known=VOCAB | vibes.KNOWN_TAGS), ["giant robot", "zombie"])

    def test_explicit_separators_keep_the_old_behaviour(self):
        self.assertEqual(vibes.split_vibes("scary, feel good"), ["scary", "feel good"])
        self.assertEqual(vibes.split_vibes("dark comedy, scary feel good"), ["dark comedy", "scary feel good"])  # parts are not re-segmented
        self.assertEqual(vibes.split_vibes("scary feel good and funny"), ["scary feel good", "funny"])

    def test_a_tag_with_and_in_it_is_not_split(self):
        self.assertEqual(vibes.split_vibes("sword and sorcery"), ["sword-and-sorcery"])
        self.assertEqual(vibes.split_vibes("Sword  and Sorcery, funny and scary"), ["sword-and-sorcery", "funny", "scary"])
        self.assertEqual(vibes.split_vibes("scary and sword and sorcery"), ["scary", "sword-and-sorcery"])
        self.assertEqual(vibes.split_vibes("arts and crafts", known={"arts-and-crafts"}), ["arts-and-crafts"])
        self.assertEqual(vibes.split_vibes("arts and crafts"), ["arts", "crafts"])  # not a known tag: still split
        self.assertEqual(vibes.split_vibes("pirates and swords"), ["pirates", "swords"])

    def test_splits_on_commas_and_other_separators(self):
        self.assertEqual(vibes.split_vibes("Scary, funny; dark comedy / zombies + robots | cozy"),
                         ["scary", "funny", "dark comedy", "zombies", "robots", "cozy"])
        self.assertEqual(vibes.split_vibes("scary and funny"), ["scary", "funny"])

    def test_a_phrase_without_separators_stays_one_vibe(self):
        self.assertEqual(vibes.split_vibes("feel good"), ["feel good"])
        self.assertEqual(vibes.split_vibes("  Dark   Comedy!! "), ["dark comedy"])

    def test_chips_follow_the_text_and_duplicates_are_dropped(self):
        self.assertEqual(vibes.split_vibes("scary, funny", ["Funny", "zombie", "zombie", ""]), ["scary", "funny", "zombie"])

    def test_empty_input_gives_no_vibes(self):
        self.assertEqual(vibes.split_vibes("", ()), [])
        self.assertEqual(vibes.split_vibes(None), [])
        self.assertEqual(vibes.split_vibes(" , ; "), [])

    def test_capped_at_max_vibes(self):
        got = vibes.split_vibes(", ".join(f"v{i}" for i in range(10)), ["chip"])
        self.assertEqual(len(got), vibes.MAX_VIBES)
        self.assertEqual(got, [f"v{i}" for i in range(vibes.MAX_VIBES)])


class ResolveTest(unittest.TestCase):
    def test_exact_tag_beats_the_lexicon(self):
        r = vibes.resolve("dark comedy", VOCAB)
        self.assertEqual(r["tags"], {"dark-comedy": 1.0})  # not the "dark" mood, not "comedy"
        self.assertEqual(r["keywords"], [])

    def test_mood_word_resolves_to_the_horror_family(self):
        r = vibes.resolve("scary", VOCAB)
        self.assertEqual(r["tags"]["horror"], 1.0)
        self.assertGreaterEqual(r["tags"]["folk-horror"], vibes.FIT)
        self.assertIn("body-horror", r["tags"])
        self.assertIn("haunted", r["keywords"])

    def test_adjacent_words_read_as_a_phrase(self):
        r = vibes.resolve("feel good", VOCAB)
        self.assertEqual(r["tags"]["slice-of-life"], 1.0)  # the common tag leads, not the niche anime one
        self.assertIn("iyashikei", r["tags"])
        self.assertNotIn("good", r["keywords"])  # "good" alone is never searched for

    def test_plural_resolves_to_the_tag(self):
        self.assertEqual(vibes.resolve("zombies", VOCAB)["tags"]["zombie"], 1.0)

    def test_strong_tag_spreads_to_its_family(self):
        r = vibes.resolve("western", {"western", "neo-western"})  # exact tag, weight 1: neo-western follows at FAMILY
        self.assertEqual(r["tags"]["western"], 1.0)
        self.assertAlmostEqual(r["tags"]["neo-western"], vibes.FAMILY)
        r = vibes.resolve("horror", VOCAB)  # also a mood word now, but a genre tag adds only its mood's 3 strongest tags
        self.assertEqual(r["tags"]["horror"], 1.0)
        self.assertAlmostEqual(r["tags"]["folk-horror"], vibes.FAMILY)

    def test_weak_tag_does_not_spread(self):
        r = vibes.resolve("sad", {"drama", "family-drama", "tragedy"})
        self.assertEqual(r["tags"]["drama"], 0.4)  # below FIT, so "sad" cannot pull in every drama
        self.assertEqual(r["tags"]["family-drama"], 0.7)  # its own mood weight, not a spread from drama

    def test_tag_part_match(self):
        r = vibes.resolve("giant", {"giant-robot", "drama"})
        self.assertEqual(r["tags"], {"giant-robot": vibes.PART})

    def test_unknown_word_becomes_a_keyword(self):
        r = vibes.resolve("xyzzy", VOCAB)
        self.assertEqual(r["tags"], {})
        self.assertEqual(r["keywords"], ["xyzzy"])

    def test_filler_words_are_ignored(self):
        r = vibes.resolve("something really scary", VOCAB)
        self.assertEqual(r["tags"], vibes.resolve("scary", VOCAB)["tags"])

    def test_resolve_all_knows_lexicon_tags_missing_from_the_catalogue(self):
        got = vibes.resolve_all("zombies", [], set())
        self.assertIn("zombie", got[0]["tags"])


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.r = vibes.resolve_all("scary, funny", [], VOCAB)

    def test_no_vibes_scores_none(self):
        self.assertIsNone(vibes.score({"horror"}, set(), []))

    def test_mean_over_vibes_of_the_best_match(self):
        self.assertAlmostEqual(vibes.score({"horror", "comedy"}, set(), self.r), 1.0)
        self.assertAlmostEqual(vibes.score({"horror"}, set(), self.r), 0.5)
        self.assertAlmostEqual(vibes.score({"drama"}, set(), self.r), 0.0)

    def test_best_tag_per_vibe_not_a_sum(self):
        self.assertAlmostEqual(vibes.score({"horror", "folk-horror", "body-horror"}, set(), self.r), 0.5)

    def test_keyword_in_text_counts_at_keyword_hit(self):
        r = vibes.resolve_all("xyzzy", [], VOCAB)
        self.assertEqual(vibes.score(set(), {"xyzzy"}, r), vibes.KEYWORD_HIT)
        self.assertEqual(vibes.score(set(), {"other"}, r), 0.0)

    def test_keyword_never_lowers_a_better_tag_match(self):
        r = vibes.resolve_all("scary", [], VOCAB)
        self.assertEqual(vibes.score({"horror"}, {"haunted"}, r), 1.0)

    def test_keyword_hit_is_a_fit_but_weaker_than_a_tag(self):
        self.assertGreaterEqual(vibes.KEYWORD_HIT, vibes.FIT)
        r = vibes.resolve_all("scary", [], VOCAB)
        self.assertLess(vibes.score(set(), {"haunted"}, r), vibes.score({"horror"}, set(), r))

    def test_words_singularises(self):
        self.assertTrue({"cat", "and", "city", "boss"} <= vibes.words("Cats and Cities, Boss"))

    def test_words_agree_for_singular_and_plural_of_ie_words(self):
        # "-ies" is ambiguous (city/cities vs zombie/zombies): the plural yields both readings
        self.assertIn("zombie", vibes.words("zombies"))
        self.assertIn("zombie", vibes.words("zombie"))
        self.assertIn("city", vibes.words("cities"))
        self.assertIn("cookie", vibes.words("cookies"))

    def test_unknown_plural_keyword_matches_the_singular_in_a_text(self):
        r = vibes.resolve_all("zombies", [], {"horror"} - {"zombie"})
        self.assertIn("zombie", {k for x in r for k in x["keywords"]} | {t for x in r for t in x["tags"]})
        r = [vibes.resolve("cookies", {"horror"})]
        self.assertEqual(vibes.score(set(), vibes.words("a cookie thief"), r), vibes.KEYWORD_HIT)


class LexiconBreadthTest(unittest.TestCase):
    """A mood must not fit most of the catalogue. Genre frequencies below are rounded from a real 576-title Trakt pool
    (drama 72%, fantasy/crime/sci-fi/comedy/action/adventure about a quarter each, mystery 19%)."""
    FREQ = {"drama": 72, "fantasy": 27, "crime": 26, "science-fiction": 26, "comedy": 26, "action": 25, "adventure": 24,
            "mystery": 19, "psychological-drama": 14, "epic": 11, "psychological-thriller": 11, "sitcom": 10}

    def pool(self):
        # 100 titles; a stride coprime with 100 gives each tag exactly its share, spread differently per tag
        strides = (3, 7, 9, 11, 13, 17, 19, 21, 23, 27, 29, 31)
        return [{t for t, k in zip(self.FREQ, strides) if (i * k) % 100 < self.FREQ[t]} for i in range(100)]

    def test_no_mood_fits_much_more_than_forty_percent_of_a_realistic_pool(self):
        pool = self.pool()
        vocab = set().union(*pool) | vibes.KNOWN_TAGS
        for tag, pct in self.FREQ.items():  # the synthetic pool really has the intended shape
            self.assertEqual(sum(tag in p for p in pool), pct, tag)
        for alias in sorted(vibes.LEXICON):
            r = vibes.resolve(alias, vocab)
            share = sum(vibes.score(p, set(), [r]) >= vibes.FIT for p in pool) / len(pool)
            self.assertLessEqual(share, 0.42, f"{alias!r} fits {share:.0%} of a realistic pool")

    def test_sad_does_not_fit_every_drama(self):
        r = vibes.resolve("sad", vibes.KNOWN_TAGS | {"drama"})
        self.assertLess(vibes.score({"drama"}, set(), [r]), vibes.FIT)
        self.assertGreaterEqual(vibes.score({"tragedy"}, set(), [r]), vibes.FIT)

    def test_a_broad_genre_never_sits_at_or_above_fit_unless_it_is_the_mood(self):
        broad = {"drama", "comedy", "crime", "action", "adventure", "mystery", "science-fiction", "fantasy", "thriller"}
        allowed = {  # (first alias, tag): the genre IS what the mood asks for
            ("scary", "x"), ("funny", "comedy"), ("tense", "thriller"), ("mystery", "mystery"), ("action", "action"),
            ("adventure", "adventure"), ("space", "science-fiction"), ("magic", "fantasy"), ("crime", "crime")}
        for aliases, tags, _ in vibes._MOODS:
            first = aliases.split()[0]
            for t, w in tags.items():
                if t in broad and w >= vibes.FIT:
                    self.assertIn((first, t), allowed, f"{first!r} lists broad genre {t!r} at {w} (>= FIT {vibes.FIT})")


class TypoAndGapTest(unittest.TestCase):
    def test_misspelt_words_are_read_as_the_nearest_known_word(self):
        known = vibes.KNOWN_TAGS
        self.assertEqual(vibes._correct("sceary", known), "scary")
        self.assertEqual(vibes._correct("thrillar", known), "thriller")
        self.assertEqual(vibes._correct("romantik", known), "romantic")
        for typo, word in {"scray": "scary", "horrer": "horror", "comdey": "comedy", "scarey": "scary",
                           "horor": "horror", "thriler": "thriller", "dramma": "drama"}.items():
            self.assertEqual(vibes._correct(typo, known | {"drama"}), word, typo)  # swap, change, add, drop
        self.assertEqual(vibes.split_vibes("sceary"), ["scary"])
        r = vibes.resolve_all("sceary, funy", [], VOCAB)
        self.assertIn("horror", r[0]["tags"])

    def test_typo_correction_leaves_real_and_short_words_alone(self):
        known = vibes.KNOWN_TAGS
        for w in ("scarf", "silence", "schooled", "alite", "skart", "xyzzy", "plugh", "funy", "noir", "scary", "zombies",
                  "something"):
            self.assertEqual(vibes._correct(w, known), w, w)  # too short, too far, or already understood
        self.assertEqual(vibes.resolve_all("xyzzy plugh", [], VOCAB)[0]["keywords"], ["plugh", "xyzzy"])

    def test_summary_breaks_weight_ties_in_lexicon_order(self):
        r = vibes.resolve_all("scary", [], vibes.KNOWN_TAGS)
        self.assertEqual(vibes.summary(r, [0])[0]["tags"][0], "horror")  # not "haunting", which sorts first by name

    def test_typo_kind_is_damerau_levenshtein_distance_one(self):
        self.assertEqual(vibes._typo_kind("scray", "scary"), "swap")
        self.assertEqual(vibes._typo_kind("horrer", "horror"), "edit")
        self.assertEqual(vibes._typo_kind("horor", "horror"), "edit")
        self.assertEqual(vibes._typo_kind("horror", "horor"), "edit")
        self.assertIsNone(vibes._typo_kind("silence", "science"))  # two edits
        self.assertIsNone(vibes._typo_kind("scary", "scary"))
        self.assertIsNone(vibes._typo_kind("ab", "abcd"))

    def test_a_word_from_catalogue_text_is_never_corrected(self):
        known = vibes.KNOWN_TAGS | {"stoner-comedy"}
        self.assertEqual(vibes._correct("stone", known), "stoner")  # one typo away, and long enough
        self.assertEqual(vibes._correct("stone", known, keep={"stone"}), "stone")
        r = vibes.resolve_all("stone age", [], VOCAB | {"stoner-comedy"}, text_words={"stone", "age", "the"})
        self.assertFalse(any("stoner" in t for x in r for t in x["tags"]), r)
        self.assertEqual(vibes.resolve_all("horor", [], VOCAB, text_words={"stone"})[0]["tags"].get("horror"), 1.0)

    def test_equal_weight_tags_are_shown_most_frequent_first(self):
        vocab = {"horror": 100, "haunting": 3, "possession": 40, "supernatural-horror": 50}
        tags = vibes.summary(vibes.resolve_all("scary", [], vocab), [0])[0]["tags"]
        self.assertEqual(tags[:4], ["horror", "supernatural-horror", "possession", "haunting"])
        vocab["haunting"] = 500  # the counts decide, not the names
        self.assertEqual(vibes.summary(vibes.resolve_all("scary", [], vocab), [0])[0]["tags"][0], "haunting")
        # a set (no counts) still works: general before specific, then lexicon order
        self.assertEqual(vibes.summary(vibes.resolve_all("scary", [], set(vocab)), [0])[0]["tags"][0], "horror")

    def test_but_separates_vibes_like_and(self):
        self.assertEqual(vibes.split_vibes("eerie but warm"), ["eerie", "warm"])
        self.assertEqual(vibes.split_vibes("scary but funny"), ["scary", "funny"])

    def test_new_lexicon_entries_resolve(self):
        cases = {"pirates": "swashbuckler", "baking shows": "cooking-competition", "whimsical": "fairy-tale",
                 "unsettling": "psychological-horror", "witty banter": "screwball-comedy", "revenge": "revenge-thriller",
                 "edge of your seat": "thriller", "binge worthy": "murder-mystery", "romantic comedy": "romcom",
                 "campy": "b-movie", "uplifting": "sports-drama"}
        for text, tag in cases.items():
            r = vibes.resolve_all(text, [], vibes.KNOWN_TAGS)
            self.assertTrue(r and all(x["tags"] for x in r), text)
            self.assertIn(tag, {t for x in r for t in x["tags"]}, text)


class MoodRepairTest(unittest.TestCase):
    def top(self, text):
        return vibes.summary(vibes.resolve_all(text, [], vibes.KNOWN_TAGS), [0])[0]["tags"]

    def test_hopeful_meditative_and_dreamy_lead_with_their_own_mood(self):
        self.assertFalse({"sports", "boxing", "mountaineering"} & set(self.top("hopeful")[:3]), self.top("hopeful"))
        self.assertNotEqual(self.top("meditative")[0], "slow-burn-romance")
        self.assertFalse({"children", "family"} & set(self.top("dreamy")), self.top("dreamy"))
        self.assertEqual(self.top("dreamy")[0], "magic-realism")

    def test_a_tag_that_is_also_a_mood_word_gets_the_mood_on_every_path(self):
        alone = vibes.resolve_all("romance", [], vibes.KNOWN_TAGS)[0]["tags"]
        self.assertIn("romantic-drama", alone)  # before: only romance and *-romance
        self.assertNotIn("romcom", alone)  # capped: only the mood's GENRE_MOOD_CAP strongest tags
        self.assertEqual(alone, vibes.resolve_all("romance please", [], vibes.KNOWN_TAGS)[0]["tags"])  # word path agrees
        self.assertIn("detective", vibes.resolve_all("mystery", [], vibes.KNOWN_TAGS)[0]["tags"])

    def test_an_exact_tag_is_shown_first_and_action_keeps_action_comedy(self):
        vocab = {"documentary": 30, "docudrama": 132, "action": 1728, "one-man-army": 205, "action-hero": 30,
                 "martial-arts": 150, "kung-fu": 31, "combat": 32, "action-comedy": 8}
        self.assertEqual(vibes.summary(vibes.resolve_all("documentary", [], vocab), [0])[0]["tags"][0], "documentary")
        self.assertIn("action-comedy", vibes.summary(vibes.resolve_all("action", [], vocab), [0])[0]["tags"])

    def test_everyday_mood_words_resolve(self):
        cases = {"nervous": "thriller", "lonely": "tragedy", "fun": "comedy", "calm": "slice-of-life", "sinister": "horror",
                 "gloomy": "tragedy", "anime": "shounen", "war": "military", "documentary": "biographical-documentary"}
        for word, tag in cases.items():
            self.assertIn(tag, vibes.resolve_all(word, [], vibes.KNOWN_TAGS)[0]["tags"], word)


class SubjectPhraseTest(unittest.TestCase):
    def tags(self, text):
        return [vibes.summary([r], [0])[0]["tags"] for r in vibes.resolve_all(text, [], vibes.KNOWN_TAGS)]

    def test_subject_nouns_resolve_to_their_tags(self):
        cases = {"shark movies": "animal-attack", "cowboy stories": "western", "con artists": "heist",
                 "prison break": "prison", "cop show": "police-procedural", "ninja fights": "martial-arts",
                 "small town": "slice-of-life", "talking animals": "family", "car racing": "extreme-sports"}
        for text, tag in cases.items():
            got = self.tags(text)
            self.assertTrue(all(got), (text, got))  # no vibe of the phrase is left with nothing
            self.assertIn(tag, {t for g in got for t in g}, text)

    def test_pets_are_not_horror_and_prison_is_not_exploitation(self):
        for text in ("dogs", "pets", "cats", "talking animals"):
            self.assertNotIn("animal-attack", {t for g in self.tags(text) for t in g}, text)
        vocab = vibes.KNOWN_TAGS | {"prison", "women-s-prison"}
        for text in ("prison break", "jail", "prison"):
            got = {t for r in vibes.resolve_all(text, [], vocab) for t in r["tags"]}
            self.assertIn("prison", got, text)
            self.assertNotIn("women-s-prison", got, text)

    def test_story_words_are_filler_and_generic_tag_parts_do_not_match_alone(self):
        self.assertEqual(vibes.split_vibes("cowboy stories"), ["cowboy"])
        self.assertEqual(vibes.split_vibes("a true story"), ["true story"])  # the phrase still wins
        self.assertEqual(vibes.split_vibes("based on a true story"), ["true story"])  # no dead "based" vibe
        self.assertEqual(vibes.split_vibes("based on true story"), ["based on true story"])  # the alias phrase wins
        self.assertNotIn("post-apocalyptic-future", {t for g in self.tags("post office") for t in g})


class FormatSituationTest(unittest.TestCase):
    def tags(self, text):
        return [vibes.summary([r], [0])[0]["tags"] for r in vibes.resolve_all(text, [], vibes.KNOWN_TAGS)]

    def test_formats_and_situations_resolve_to_one_vibe_with_their_tags(self):
        cases = {"standup": "stand-up-comedy", "sketch show": "sketch-comedy", "nature documentary": "science-documentary",
                 "travel show": "travelogue", "concert": "concert-film", "cartoons for adults": "adult-animation",
                 "dating show": "reality", "date night": "romcom", "something for a rainy day": "slice-of-life",
                 "late night": "psychological-thriller", "lazy sunday": "slice-of-life", "sleepover": "teen-comedy",
                 "family movie night": "children", "girls night in": "romcom", "comfort watch": "sitcom",
                 "something to fall asleep to": "sitcom", "halloween night": "halloween", "summer": "coming-of-age",
                 "short episodes": "sitcom"}
        for text, tag in cases.items():
            got = self.tags(text)
            self.assertEqual(len(got), 1, (text, got))
            self.assertIn(tag, got[0], text)

    def test_situations_do_not_drag_in_unrelated_families(self):
        late = vibes.summary(vibes.resolve_all("late night", [], vibes.KNOWN_TAGS | {"talk-show"}), [0])[0]["tags"]
        self.assertIn("talk-show", late)  # late-night TV, not only dark and edgy
        self.assertIn("stand-up-comedy", late)
        vocab = vibes.KNOWN_TAGS | {"crime-documentary", "family-drama", "documentary", "family"}
        self.assertNotIn("crime-documentary", vibes.resolve_all("wildlife", [], vocab)[0]["tags"])
        self.assertNotIn("family-drama", vibes.resolve_all("family movie night", [], vocab)[0]["tags"])


class SpecificReadTest(unittest.TestCase):
    """The title audit: a vibe let in wrong titles through ONE broad tag at FIT or more."""
    def at_fit(self, text, vocab=vibes.KNOWN_TAGS):
        return {t for r in vibes.resolve_all(text, [], vocab) for t, w in r["tags"].items() if w >= vibes.FIT}

    def test_a_word_that_is_a_tag_never_pulls_in_another_broad_genre_at_fit(self):
        vocab = vibes.KNOWN_TAGS | vibes.BROAD_GENRES
        for word in sorted(w for w in vibes.LEXICON if w in vocab):
            extra = (self.at_fit(word, vocab) & vibes.BROAD_GENRES) - {word, vibes.SAME_AS.get(word)}
            self.assertEqual(extra, set(), word)  # "heist" once pulled in crime at 1.0 (every crime title fit)

    def test_children_and_cartoon_still_mean_family_and_animation(self):
        vocab = vibes.KNOWN_TAGS | vibes.BROAD_GENRES
        self.assertIn("family", self.at_fit("children", vocab))
        self.assertIn("animation", self.at_fit("cartoon", vocab))

    def test_heist_fits_only_heist_titles(self):
        vocab = vibes.KNOWN_TAGS | {"crime"}
        self.assertEqual(self.at_fit("heist", vocab), {"heist"})
        self.assertIn("organized-crime", vibes.resolve_all("heist", [], vocab)[0]["tags"])  # still shown, below FIT

    def test_documentary_meditative_dreamy_hopeful_do_not_fit_on_one_broad_tag(self):
        doc = vibes.summary(vibes.resolve_all("documentary", [], vibes.KNOWN_TAGS), [0])[0]["tags"]
        self.assertEqual(doc[0], "documentary")
        self.assertNotIn("docudrama", self.at_fit("documentary"))
        for text, tag in {"meditative": "psychological-drama", "dreamy": "surreal", "hopeful": "coming-of-age"}.items():
            self.assertNotIn(tag, self.at_fit(text), text)


class SummaryTest(unittest.TestCase):
    def test_shape_and_order(self):
        r = vibes.resolve_all("scary, xyzzy", [], VOCAB)
        s = vibes.summary(r, [3, 0])
        self.assertEqual([v["text"] for v in s], ["scary", "xyzzy"])
        self.assertEqual([v["matches"] for v in s], [3, 0])
        self.assertEqual(set(s[0]), {"text", "tags", "keywords", "matches"})
        self.assertLessEqual(len(s[0]["tags"]), 6)
        self.assertIn("horror", s[0]["tags"][:3])  # unhyphenated tags before their sub-tags at equal weight
        self.assertEqual(s[1]["tags"], [])
        self.assertEqual(s[1]["keywords"], ["xyzzy"])

    def test_keywords_are_capped_at_four(self):
        self.assertLessEqual(len(vibes.summary(vibes.resolve_all("scary", [], VOCAB), [0])[0]["keywords"]), 4)


class VibeRecommendTest(unittest.TestCase):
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

    def state(self, extra):
        base = make_state()
        return make_state(popular=base["popular"] + extra)

    def recommend(self, extra, text="", chips=()):
        engine._cache["shows"] = self.state(extra)
        return engine.recommend("shows", vibe_text=text, vibe_chips=chips, include_pool=True)

    def vibe_row(self, result):
        return next((r for r in result["rows"] if r["id"] == "vibe"), None)

    def horror_titles(self, n=20, subs=("folk-horror",), start=300, name="Horror"):
        return [item(start + i, f"{name} {i}", genres=("drama",), subs=subs) for i in range(n)]

    def test_scary_ranks_horror_tagged_titles_into_the_vibe_row(self):
        res = self.recommend(self.horror_titles(), "scary")
        row = self.vibe_row(res)
        self.assertIsNotNone(row)
        self.assertEqual(len(row["items"]), 20)  # the vibe row is built first, so top picks cannot drain it; every item is a real fit
        self.assertTrue(all(i["title"].startswith("Horror") for i in row["items"]))
        self.assertEqual(res["vibe"][0]["text"], "scary")
        self.assertIn("horror", res["vibe"][0]["tags"])
        self.assertEqual(res["vibe"][0]["matches"], 20)
        why = next(i for i in row["items"])["why"]
        self.assertTrue(any(w.startswith("Vibe match") for w in why))

    def test_feel_good_is_one_phrase_not_the_word_good(self):
        cozy = self.horror_titles(16, subs=("iyashikei",), start=400, name="Cozy")
        decoy = [item(500 + i, f"Decoy {i}", genres=("drama",)) for i in range(5)]
        for d in decoy:
            d["overview"] = "A good man does good things"
        res = self.recommend(cozy + decoy, "feel good")
        self.assertEqual(len(res["vibe"]), 1)
        self.assertEqual(res["vibe"][0]["tags"][:2], ["slice-of-life", "iyashikei"])
        self.assertEqual(res["vibe"][0]["keywords"], [])
        titles = {i["title"] for i in self.vibe_row(res)["items"]}
        self.assertTrue(titles)
        self.assertFalse([t for t in titles if t.startswith("Decoy")])  # "good" in an overview is not a match

    def test_two_vibes_and_a_title_fitting_both_ranks_first(self):
        # 14 titles fit both and must come first in the vibe row, ahead of the 20 that fit only one vibe
        both = [item(600 + i, f"Both {i}", genres=("comedy",), subs=("horror",)) for i in range(14)]
        scary = self.horror_titles(10, start=650, name="OnlyScary")
        funny = [item(670 + i, f"OnlyFunny {i}", genres=("comedy",)) for i in range(10)]
        res = self.recommend(both + scary + funny, "scary, funny")
        self.assertEqual([v["text"] for v in res["vibe"]], ["scary", "funny"])
        titles = [i["title"] for i in self.vibe_row(res)["items"]]
        self.assertTrue(all(t.startswith("Both") for t in titles[:14]), titles)
        self.assertFalse(any(t.startswith("Both") for t in titles[14:]), titles)
        by_title = {i["title"]: i for i in self.vibe_row(res)["items"]}
        self.assertIn("Fits your vibe: scary, funny", by_title[titles[0]]["why"])
        self.assertIn("Fits your vibe: scary", next(i for t, i in by_title.items() if t.startswith("OnlyScary"))["why"])
        self.assertEqual([v["matches"] for v in res["vibe"]], [24, 25])  # the fixture's "Trending Comedy" also fits funny

    def test_dark_comedy_is_the_exact_tag(self):
        res = self.recommend([item(700 + i, f"DC {i}", genres=("comedy",), subs=("dark-comedy",)) for i in range(5)]
                             + [item(720 + i, f"Plain {i}", genres=("comedy",)) for i in range(5)], "dark comedy")
        self.assertEqual(res["vibe"][0]["tags"], ["dark-comedy"])  # the exact tag, not the "dark" or "comedy" moods
        self.assertEqual(res["vibe"][0]["matches"], 5)  # plain comedies do not fit

    def test_plural_zombies_resolves_to_zombie(self):
        res = self.recommend([item(800 + i, f"Z {i}", genres=("drama",), subs=("zombie",)) for i in range(5)], "zombies")
        self.assertEqual(res["vibe"][0]["tags"], ["zombie"])
        self.assertEqual(res["vibe"][0]["matches"], 5)

    def test_unknown_word_gives_no_vibe_row_and_no_filler(self):
        res = self.recommend(self.horror_titles(), "xyzzy")
        self.assertIsNone(self.vibe_row(res))
        self.assertEqual(res["vibe"], [{"text": "xyzzy", "tags": [], "keywords": ["xyzzy"], "matches": 0}])

    def test_keyword_fallback_matches_overview_text(self):
        extra = [item(900 + i, f"Kw {i}", genres=("drama",)) for i in range(5)]
        for e in extra:
            e["overview"] = "A xyzzy appears"
        res = self.recommend(extra, "xyzzy")
        self.assertEqual(res["vibe"][0]["matches"], 5)
        self.assertEqual(res["vibe"][0]["keywords"], ["xyzzy"])

    def test_row_is_omitted_when_fewer_than_the_minimum_remain(self):
        # 3 fits (< MIN_ROW): no vibe row, and no filler to pad it
        res = self.recommend(self.horror_titles(engine.MIN_ROW - 1), "scary")
        self.assertIsNone(self.vibe_row(res))
        self.assertEqual(res["vibe"][0]["matches"], engine.MIN_ROW - 1)

    def test_vibe_row_exists_whenever_at_least_min_row_titles_fit(self):
        for n in (engine.MIN_ROW, 10, 14, 30):
            res = self.recommend(self.horror_titles(n), "scary")
            self.assertEqual(res["vibe"][0]["matches"], n)
            row = self.vibe_row(res)
            self.assertIsNotNone(row, n)
            self.assertEqual(len(row["items"]), min(n, engine.ROW_SIZE), n)
            ids = [i["id"] for r in res["rows"] for i in r["items"]]
            self.assertEqual(len(ids), len(set(ids)), "a title is in at most one row")

    def test_vibe_row_comes_first_when_a_vibe_is_live_and_top_picks_otherwise(self):
        res = self.recommend(self.horror_titles(30), "scary")
        self.assertEqual([r["id"] for r in res["rows"][:2]], ["vibe", "top"])
        self.assertTrue(res["rows"][0]["items"][0]["title"].startswith("Horror"))  # the hero is a vibe match
        ids = [i["id"] for r in res["rows"] for i in r["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.recommend(self.horror_titles(30), "")["rows"][0]["id"], "top")
        self.assertEqual(self.recommend(self.horror_titles(30), "xyzzy")["rows"][0]["id"], "top")

    def test_a_weakly_matching_vibe_is_not_live(self):
        # "sad" reads drama at 0.4 (< FIT): the UI says nothing fits, so the score must not move either
        weak = [item(960 + i, f"Weak {i}", genres=("drama",)) for i in range(6)]
        plain = self.recommend(weak, "")
        sad = self.recommend(weak, "sad")
        score = lambda res: {i["id"]: (i["score"], i["breakdown"]["vibe"]) for r in res["rows"] for i in r["items"]}
        self.assertEqual(score(plain), score(sad))
        self.assertEqual(sad["vibe"][0]["matches"], 0)
        self.assertLess(vibes.resolve("sad", {"drama"})["tags"]["drama"], vibes.FIT)

    def test_unknown_vibe_does_not_change_any_score(self):
        plain = self.recommend(self.horror_titles(), "")
        junk = self.recommend(self.horror_titles(), "xyzzy")
        score = lambda res: {i["id"]: (i["score"], i["breakdown"]["vibe"]) for r in res["rows"] for i in r["items"]}
        self.assertEqual(score(plain), score(junk))
        self.assertEqual(junk["vibe"][0]["matches"], 0)  # still reported, so the UI can say it found nothing

    def test_unknown_vibe_next_to_a_known_one_is_ignored_in_the_blend(self):
        scary = self.recommend(self.horror_titles(), "scary")
        both = self.recommend(self.horror_titles(), "scary, xyzzy")
        top = lambda res: next(r for r in res["rows"] if r["id"] == "vibe")["items"][0]["score"]
        self.assertEqual(top(scary), top(both))

    def test_space_separated_vibes_are_each_understood(self):
        pool = (self.horror_titles(6, name="Spooky") + self.horror_titles(6, subs=("iyashikei",), start=400, name="Cozy"))
        res = self.recommend(pool, "scary feel good")
        self.assertEqual([v["text"] for v in res["vibe"]], ["scary", "feel good"])
        self.assertIn("horror", res["vibe"][0]["tags"])
        self.assertEqual(res["vibe"][1]["tags"][:2], ["slice-of-life", "iyashikei"])
        self.assertEqual([v["matches"] for v in res["vibe"]], [6, 6])

    def test_sword_and_sorcery_is_one_vibe(self):
        pool = [item(950 + i, f"SS {i}", genres=("fantasy",), subs=("sword-and-sorcery",)) for i in range(6)]
        res = self.recommend(pool, "sword and sorcery")
        self.assertEqual([v["text"] for v in res["vibe"]], ["sword-and-sorcery"])
        self.assertEqual(res["vibe"][0]["tags"][0], "sword-and-sorcery")
        self.assertEqual(res["vibe"][0]["matches"], 6)

    def test_stone_age_is_not_read_as_stoner_when_the_catalogue_says_stone(self):
        cave = [item(700 + i, f"Cave {i}", subs=("history",)) for i in range(3)]
        cave[0]["overview"] = "A stone age tribe fights to survive."
        stoner = [item(720 + i, f"Bud {i}", genres=("comedy",), subs=("stoner-comedy",)) for i in range(6)]
        vibe = self.recommend(cave + stoner, text="stone age")["vibe"]
        self.assertFalse(any("stoner" in t for v in vibe for t in v["tags"]), vibe)

    def test_no_vibe_means_empty_summary_and_no_row(self):
        res = self.recommend(self.horror_titles())
        self.assertEqual(res["vibe"], [])
        self.assertIsNone(self.vibe_row(res))

    def test_chips_and_text_combine_and_dedupe(self):
        res = self.recommend(self.horror_titles(), "scary", chips=["Scary", "comedy"])
        self.assertEqual([v["text"] for v in res["vibe"]], ["scary", "comedy"])

    def test_more_than_six_vibes_are_capped(self):
        res = self.recommend(self.horror_titles(), "scary, funny, sad, epic, cozy, weird, romantic, spy", chips=["zombie"])
        self.assertEqual(len(res["vibe"]), vibes.MAX_VIBES)
        self.assertEqual(res["vibe"][-1]["text"], "weird")

    def test_watched_horror_title_never_appears_with_a_vibe_set(self):
        seen = item(1000, "Seen Horror", genres=("drama",), subs=("horror",), imdb="tt1000")
        clone = item(1001, "Seen Horror Clone", genres=("drama",), subs=("horror",), imdb="tt1000")  # same IMDb id
        base = make_state()
        state = make_state(watched=base["watched"] + [watched(seen)],
                           popular=base["popular"] + self.horror_titles(20) + [seen, clone],
                           recs=base["recs"] + [clone])
        engine._cache["shows"] = state
        res = engine.recommend("shows", vibe_text="scary", include_pool=True)
        self.assertEqual(res["vibe"][0]["matches"], 20)
        bad = {"Seen Horror", "Seen Horror Clone"}
        self.assertFalse(bad & set(all_titles(res)))
        self.assertFalse(bad & {i["title"] for i in res["pool"]})
        self.assertEqual(res["metrics"]["leaks_dropped"], 0)


if __name__ == "__main__":
    unittest.main()
