"""Score breakdown, feedback schema versioning, version metadata and the bin/ scripts. No network."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import trakt  # noqa: E402
from support import item, make_state, reset_engine_state  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("consensus", "taste", "source", "vibe", "feedback")


class Isolated(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (feedback.FILE, engine.CACHE_DIR, trakt.call, feedback.MIGRATIONS, feedback.SCHEMA_VERSION)
        feedback.FILE = Path(self.tmp.name) / "feedback.json"
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"
        trakt.call = lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used in an offline test"))
        reset_engine_state()

    def tearDown(self):
        feedback.FILE, engine.CACHE_DIR, trakt.call, feedback.MIGRATIONS, feedback.SCHEMA_VERSION = self.orig
        self.tmp.cleanup()
        reset_engine_state()


class BreakdownTest(Isolated):
    def pool(self, **kw):
        engine._cache["shows"] = make_state()
        return engine.recommend("shows", include_pool=True, **kw)["pool"]

    def assert_sums(self, items):
        self.assertTrue(items)
        for it in items:
            b = it["breakdown"]
            self.assertEqual(sum(b[k] for k in PARTS), 100, it["title"])
            self.assertTrue(all(isinstance(b[k], int) and 0 <= b[k] <= 100 for k in PARTS))
            self.assertEqual(set(b["labels"]), set(PARTS))
            self.assertTrue(all(isinstance(v, str) and v for v in b["labels"].values()))

    def test_shares_sum_to_100_for_every_item_in_rows_and_pool(self):
        engine._cache["shows"] = make_state()
        res = engine.recommend("shows", vibe_text="overview", vibe_chips=["drama"], include_pool=True)
        self.assert_sums(res["pool"])
        self.assert_sums([i for r in res["rows"] for i in r["items"]])

    def test_inactive_components_read_zero(self):
        for it in self.pool():  # no vibe, no feedback
            self.assertEqual((it["breakdown"]["vibe"], it["breakdown"]["feedback"]), (0, 0), it["title"])
            self.assertEqual(it["breakdown"]["labels"]["vibe"], "No vibe set")
            self.assertEqual(it["breakdown"]["labels"]["feedback"], "No feedback yet")
        vibes = self.pool(vibe_text="overview")
        self.assertTrue(any(it["breakdown"]["vibe"] > 0 for it in vibes))
        self.assertTrue(all(it["breakdown"]["feedback"] == 0 for it in vibes))
        feedback.record("shows", 10, "like", ["drama"], "Fresh Drama")
        liked = self.pool()
        self.assertTrue(any(it["breakdown"]["feedback"] > 0 for it in liked))
        self.assertTrue(all(it["breakdown"]["vibe"] == 0 for it in liked))

    def test_source_share_is_zero_for_titles_no_source_suggested(self):
        by = {it["title"]: it["breakdown"] for it in self.pool()}
        self.assertGreater(by["Fresh Drama"]["source"], 0)       # in Trakt's recommendations
        self.assertEqual(by["Popular 20"]["source"], 0)           # popular only
        self.assertEqual(by["Popular 20"]["labels"]["source"], "Not suggested by Trakt")
        self.assertEqual(by["Fresh Drama"]["labels"]["source"], "Trakt recommends it")

    def test_breakdown_uses_the_scorers_own_terms(self):
        # consensus share must track the community rating when everything else is equal
        a, b = item(500, "High", rating=9.5, votes=9000), item(501, "Low", rating=5.5, votes=9000)
        engine._cache["shows"] = make_state(recs=[], popular=[a, b], trending=[], related=[])
        by = {it["title"]: it["breakdown"] for it in engine.recommend("shows", include_pool=True)["pool"]}
        self.assertGreater(by["High"]["consensus"], by["Low"]["consensus"])

    def test_shares_helper_edge_cases(self):
        self.assertEqual(engine._shares({"a": 0.0, "b": 0.0}), {"a": 0, "b": 0})
        self.assertEqual(engine._shares({"a": 1.0, "b": 0.0}), {"a": 100, "b": 0})
        out = engine._shares({"a": 1.0, "b": 1.0, "c": 1.0})
        self.assertEqual(sum(out.values()), 100)
        self.assertEqual(sorted(out.values()), [33, 33, 34])

    def test_search_fit_still_matches_the_rows_score(self):
        engine._cache["shows"] = make_state()
        pool = engine.recommend("shows", 365, include_pool=True)["pool"]
        pick = next(p for p in pool if p["title"].startswith("Popular"))
        src = next(i for i in engine._cache["shows"]["popular"] if i["ids"]["trakt"] == pick["id"])
        orig = (trakt.request, trakt.access_token)
        trakt.request, trakt.access_token = (lambda *a, **k: [{"type": "show", "show": src}]), (lambda: "t")
        try:
            self.assertEqual(engine.search("popular")[0]["fit"], pick["score"])
        finally:
            trakt.request, trakt.access_token = (orig[0], orig[1])


class FeedbackSchemaTest(Isolated):
    def test_new_files_carry_the_version_key(self):
        feedback.record("shows", 1, "like", ["drama"], "T")
        data = json.loads(feedback.FILE.read_text())
        self.assertEqual(data["version"], feedback.SCHEMA_VERSION)
        self.assertEqual(data["shows"]["1"]["action"], "like")
        self.assertEqual(feedback.FILE.stat().st_mode & 0o777, 0o600)

    def test_old_unversioned_files_read_as_version_1_and_gain_the_key_on_write(self):
        old = {"shows": {"7": {"action": "dislike", "tags": ["x"], "title": "Old", "at": 1.0}}}
        feedback.FILE.write_text(json.dumps(old))
        self.assertEqual(feedback.get("shows")["7"]["title"], "Old")
        self.assertEqual(feedback.get("movies"), {})
        feedback.record("shows", 8, "like", [], "New")
        data = json.loads(feedback.FILE.read_text())
        self.assertEqual((data["version"], sorted(data["shows"])), (1, ["7", "8"]))

    def test_unknown_top_level_keys_are_kept(self):
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {}, "future_kind": {"x": {}}}))
        feedback.record("shows", 1, "like")
        self.assertIn("future_kind", json.loads(feedback.FILE.read_text()))

    def test_corrupt_or_odd_files_fail_loudly_and_are_never_overwritten(self):
        bad = ["{broken", "", "[1, 2]", "null", '{"version": "2"}', '{"version": 0}', '{"version": true}',
               '{"shows": []}', '{"version": 99, "shows": {}}']
        for text in bad:
            feedback.FILE.write_text(text)
            with self.assertRaises(feedback.SchemaError, msg=text):
                feedback.get("shows")
            with self.assertRaises(feedback.SchemaError, msg=text):
                feedback.record("shows", 1, "like")
            self.assertEqual(feedback.FILE.read_text(), text, "the file must be left exactly as it was")
        self.assertEqual(list(feedback.FILE.parent.glob("*.bak")), [])

    def test_migration_runs_in_order_and_backs_up_before_the_first_write(self):
        feedback.SCHEMA_VERSION = 3
        feedback.MIGRATIONS = {1: lambda d: {**d, "m1": True}, 2: lambda d: {**d, "m2": True}}
        original = json.dumps({"version": 1, "shows": {"1": {"action": "like", "tags": [], "title": "A", "at": 1.0}}})
        feedback.FILE.write_text(original)
        self.assertEqual(feedback.get("shows")["1"]["title"], "A")             # reading migrates in memory only
        self.assertEqual(feedback.FILE.read_text(), original)
        feedback.record("shows", 2, "like")
        data = json.loads(feedback.FILE.read_text())
        self.assertEqual((data["version"], data["m1"], data["m2"]), (3, True, True))
        backup = feedback.FILE.with_name("feedback.json.v1.bak")
        self.assertEqual(backup.read_text(), original)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        feedback.record("shows", 3, "like")                                       # already current: no second backup churn
        self.assertEqual(backup.read_text(), original)

    def test_missing_migration_is_an_error_not_a_guess(self):
        feedback.SCHEMA_VERSION = 2
        feedback.MIGRATIONS = {}
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {}}))
        with self.assertRaises(feedback.SchemaError):
            feedback.get("shows")


class VersionTest(unittest.TestCase):
    def test_version_file_changelog_and_user_agent_agree(self):
        version = (ROOT / "VERSION").read_text().strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(trakt.VERSION, version)
        top = re.search(r"^## \[([^\]]+)\]", (ROOT / "CHANGELOG.md").read_text(), re.M).group(1)
        self.assertEqual(top, version)
        sent = {}
        orig, saved = trakt.urllib.request.urlopen, trakt.client_id
        trakt.client_id = lambda: "cid"

        class Resp:
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, *a): return b"[]"
        trakt.urllib.request.urlopen = lambda req, timeout=0: sent.update(ua=req.get_header("User-agent")) or Resp()
        try:
            trakt.call("/x")
        finally:
            trakt.urllib.request.urlopen = orig
            trakt.client_id = saved
        self.assertEqual(sent["ua"], f"trakt-recom/{version}")

    def test_changelog_records_the_data_impact(self):
        self.assertIn("### Data", (ROOT / "CHANGELOG.md").read_text())

    def test_no_text_assumes_tokens_last_months(self):
        # Trakt access tokens last 7 days (expires_in 604800); refresh happens within an hour of expiry.
        for path in (ROOT / "trakt.py", ROOT / "tests" / "test_trakt.py"):
            text = path.read_text().lower()
            self.assertNotRegex(text, r"token[^\n]{0,60}\bmonths?\b")


class BinScriptsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        (self.repo / "bin").mkdir(parents=True)
        shutil.copy(ROOT / "bin" / "recom", self.repo / "bin" / "recom")
        (self.repo / "VERSION").write_text("0.0.1\n")
        self.backups = Path(self.tmp.name) / "backups"

    def tearDown(self):
        self.tmp.cleanup()

    def run_recom(self, cmd, backup_dir=None):
        env = {**os.environ, "RECOM_BACKUP_DIR": str(backup_dir or self.backups)}
        return subprocess.run(["sh", str(self.repo / "bin" / "recom"), cmd], capture_output=True, text=True, env=env, timeout=30)

    def test_backup_is_private_outside_the_repo_and_keeps_five(self):
        (self.repo / "feedback.json").write_text(json.dumps({"version": 1, "shows": {}}))
        for _ in range(7):
            r = self.run_recom("backup")
            self.assertEqual(r.returncode, 0, r.stderr)
            files = sorted(self.backups.glob("feedback-*.json"))
            self.assertTrue(files)
        self.assertEqual(len(files), 5)
        for f in files:
            self.assertEqual(f.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(f.read_text())["version"], 1)

    def test_backup_refuses_a_directory_inside_the_repo(self):
        (self.repo / "feedback.json").write_text("{}")
        r = self.run_recom("backup", backup_dir=self.repo / "backups")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("inside the repo", r.stdout)
        self.assertFalse(list((self.repo / "backups").glob("*.json")) if (self.repo / "backups").exists() else [])

    def test_backup_refuses_a_corrupt_file_and_handles_a_missing_one(self):
        r = self.run_recom("backup")
        self.assertEqual(r.returncode, 0)
        self.assertIn("nothing to back up", r.stdout)
        (self.repo / "feedback.json").write_text("{broken")
        r = self.run_recom("backup")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(list(self.backups.glob("*.json")) if self.backups.exists() else [])

    def test_status_and_usage(self):
        self.assertIn("not running", self.run_recom("status").stdout)
        r = self.run_recom("bogus")
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stdout)

    def test_scripts_are_executable_and_check_covers_every_gate(self):
        for name in ("recom", "check"):
            self.assertTrue(os.access(ROOT / "bin" / name, os.X_OK), name)
        check = (ROOT / "bin" / "check").read_text()
        for must in ("unittest discover", "compile(", "node --check", "node --test tests/js/*.test.js", "Secrets guard", "feedback.json"):
            self.assertIn(must, check)


if __name__ == "__main__":
    unittest.main()
