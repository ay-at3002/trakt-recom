"""The vibe synonym table: the shipped file, the stdlib loader against bad and hostile files, and that the app never
imports the build-time model stack. Offline.

    python3 -m unittest discover -s tests
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import vibes  # noqa: E402
from support import clean_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text, name="s.json"):
        p = Path(self.tmp.name) / name
        p.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
        return p

    def load(self, doc):
        return vibes.load_synonyms(self.write(doc if isinstance(doc, (str, bytes)) else json.dumps(doc)))

    def test_valid_entries_load(self):
        self.assertEqual(self.load({"version": 1, "words": {"ghostly": {"alias": "ghost", "score": 0.94}}}),
                         {"ghostly": "ghost"})

    def test_missing_malformed_or_wrong_shape_gives_nothing(self):
        self.assertEqual(vibes.load_synonyms(Path(self.tmp.name) / "absent.json"), {})
        for doc in ("{not json", "", "[]", '"words"', "null", '{"version": 2, "words": {}}', '{"version": 1}',
                    '{"version": 1, "words": []}', '{"version": true, "words": {}}', b"\xff\xfe{}"):
            self.assertEqual(self.load(doc), {}, doc)

    def test_oversized_file_is_refused(self):
        big = {"version": 1, "words": {"ghostly": {"alias": "ghost", "score": 0.9}}, "pad": "x" * (300 * 1024)}
        self.assertEqual(self.load(big), {})

    def test_entries_beyond_the_cap_are_ignored(self):
        words = {f"w{i:05d}": {"alias": "ghost", "score": 0.9} for i in range(vibes.SYNONYMS_MAX_ENTRIES + 50)}
        self.assertEqual(len(self.load({"version": 1, "words": words})), vibes.SYNONYMS_MAX_ENTRIES)

    def test_hostile_and_invalid_entries_are_skipped(self):
        good = {"alias": "ghost", "score": 0.9}
        words = {
            "ghostly": good,
            "../x": good, "__proto__": good, "a b": good, "Ghostly": good, "x": good, "z" * 41: good,
            "ghosté": good, "1ghost": good,
            "scary": {"alias": "funny", "score": 0.9},          # never replaces a hand-written alias
            "eerier": {"alias": "../../etc/passwd", "score": 0.9},
            "eeriest": {"alias": "not-an-alias", "score": 0.9},
            "boolish": {"alias": "ghost", "score": True},
            "intish": {"alias": "ghost", "score": 1},
            "toobig": {"alias": "ghost", "score": 1.5},
            "negative": {"alias": "ghost", "score": -0.1},
            "listy": ["ghost", 0.9],
            "nullish": None,
            "aliasnum": {"alias": 7, "score": 0.9},
        }
        doc = {"version": 1, "model": "../../etc/passwd", "revision": "$(rm -rf /)", "words": words}
        self.assertEqual(self.load(doc), {"ghostly": "ghost"})

    def test_nan_infinity_and_huge_numbers_are_refused(self):
        for score in ("NaN", "Infinity", "-Infinity", "1e999", "1" + "0" * 5000):
            text = '{"version": 1, "words": {"ghostly": {"alias": "ghost", "score": %s}}}' % score
            self.assertEqual(self.load(text), {}, score[:12])

    def test_deep_nesting_does_not_crash(self):
        self.assertEqual(self.load("[" * 100000 + "]" * 100000), {})


class ShippedTableTest(unittest.TestCase):
    def test_the_shipped_table_is_small_valid_and_fully_loaded(self):
        raw = (ROOT / "vibe_synonyms.json").read_bytes()
        self.assertLess(len(raw), vibes.SYNONYMS_MAX_BYTES)
        doc = json.loads(raw)
        self.assertEqual(doc["revision"], "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a")
        self.assertEqual(len(vibes.SYNONYMS), len(doc["words"]))  # nothing in the shipped file is skipped
        for w, a in vibes.SYNONYMS.items():
            self.assertIn(a, vibes.BASE_ALIASES, w)
            self.assertNotIn(w, vibes.LEXICON, w)  # the hand-written lexicon is never changed by the table

    def test_a_synonym_resolves_like_its_alias(self):
        w, a = "spine-chilling", vibes.SYNONYMS["spine-chilling"]  # "chilling": an alias, not also an exact tag
        self.assertEqual(vibes.resolve_all(w, [], vibes.KNOWN_TAGS)[0]["tags"],
                         vibes.resolve_all(a, [], vibes.KNOWN_TAGS)[0]["tags"])
        r = vibes.resolve_all("spine chilling", [], vibes.KNOWN_TAGS)
        self.assertEqual(len(r), 1)
        self.assertIn("horror", r[0]["tags"])

    def test_every_synonym_resolves_exactly_like_its_alias(self):
        # invariant: typing the word gives the same tags as typing the alias, on every path. "surreal" is also an exact
        # tag, so its synonym must give the exact tag too, not the whole "weird" mood.
        vocab = set(json.loads((ROOT / "tests" / "data" / "vibe_eval.json").read_text())["vocab"])
        for w, a in vibes.SYNONYMS.items():
            for typed in (w, w.replace("-", " ")):
                self.assertEqual(vibes.resolve_all(typed, [], vocab)[0]["tags"], vibes.resolve_all(a, [], vocab)[0]["tags"],
                                 typed)
        r = vibes.resolve_all("spine chilling ghosts", [], vocab)  # inside a longer vibe too
        self.assertIn("horror", {t for x in r for t in x["tags"]})

    def test_synonyms_are_never_typo_targets(self):
        self.assertTrue(vibes.BASE_ALIASES.isdisjoint(vibes.SYNONYMS))
        self.assertEqual(vibes._correct("ghostlu", vibes.KNOWN_TAGS), "ghostlu")  # one typo from "ghostly"


class NoModelInTheAppTest(unittest.TestCase):
    def test_importing_the_app_loads_no_model_stack(self):
        code = ("import sys; import server, engine, vibes; "
                "print(sorted(m for m in sys.modules if m.split('.')[0] in ('torch', 'transformers', 'huggingface_hub', 'tools')))")
        p = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True,
                           env=clean_env(), timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), "[]")

    def test_no_app_module_imports_the_build_script(self):
        for f in ("server.py", "engine.py", "vibes.py", "trakt.py", "feedback.py"):
            imports = re.findall(r"^\s*(?:import|from)\s+([\w.]+)", (ROOT / f).read_text(), re.M)
            for mod in imports:
                self.assertNotIn(mod.split(".")[0], ("tools", "build_vibe_synonyms", "torch", "transformers",
                                                     "huggingface_hub"), f)


if __name__ == "__main__":
    unittest.main()
