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
from support import clean_env, item, make_state, reset_engine_state  # noqa: E402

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


class FeedbackTruthTest(Isolated):
    def pool(self):
        engine._cache["shows"] = make_state()
        return {p["title"]: p for p in engine.recommend("shows", include_pool=True)["pool"]}

    def test_a_disliked_neighbour_is_never_shown_as_a_positive_reason(self):
        feedback.record("shows", 10, "dislike", ["drama"], "Fresh Drama")
        near = self.pool()["Popular 20"]   # drama + crime: overlaps the disliked title's tags
        self.assertEqual(near["breakdown"]["feedback"], 0)
        self.assertEqual(near["breakdown"]["labels"]["feedback"], "Close to something you hid: lowers the match")
        self.assertEqual(sum(near["breakdown"][k] for k in PARTS), 100)
        self.assertNotIn("liked", near["breakdown"]["labels"]["feedback"])

    def test_a_liked_neighbour_shows_a_positive_share_and_names_it(self):
        feedback.record("shows", 10, "like", ["drama"], "Fresh Drama")
        near = self.pool()["Popular 20"]
        self.assertGreater(near["breakdown"]["feedback"], 0)
        self.assertEqual(near["breakdown"]["labels"]["feedback"], "Close to Fresh Drama, which you liked")
        self.assertEqual(sum(near["breakdown"][k] for k in PARTS), 100)

    def test_unrelated_titles_are_neutral_not_a_reason(self):
        feedback.record("shows", 10, "like", ["drama"], "Fresh Drama")
        far = self.pool()["Fresh Anime"]   # animation: no tag overlap with the liked title
        self.assertEqual(far["breakdown"]["feedback"], 0)
        self.assertEqual(far["breakdown"]["labels"]["feedback"], "Your feedback does not change this title")
        self.assertEqual(sum(far["breakdown"][k] for k in PARTS), 100)

    def test_the_penalty_still_lowers_the_score_while_its_share_reads_zero(self):
        before = self.pool()["Popular 20"]["score"]
        feedback.record("shows", 10, "dislike", ["drama"], "Fresh Drama")
        self.assertLess(self.pool()["Popular 20"]["score"], before)

    def test_every_item_sums_to_100_under_mixed_feedback(self):
        feedback.record("shows", 10, "like", ["drama"], "A")
        feedback.record("shows", 11, "dislike", ["animation"], "B")
        pool = self.pool()
        for p in pool.values():
            self.assertEqual(sum(p["breakdown"][k] for k in PARTS), 100, p["title"])


class FeedbackDegradeTest(Isolated):
    def setUp(self):
        super().setUp()
        self.trakt_orig = (trakt.request, trakt.access_token)
        engine._cache["shows"] = make_state()

    def tearDown(self):
        trakt.request, trakt.access_token = self.trakt_orig
        super().tearDown()

    def corrupt(self, text="{broken"):
        feedback.FILE.write_text(text)
        self.addCleanup(lambda: None)

    def test_reads_degrade_to_no_feedback_with_a_clear_message(self):
        import contextlib, io
        feedback.record("shows", 10, "dislike", ["drama"], "Fresh Drama")
        good = engine.recommend("shows")
        self.assertIsNone(good["metrics"]["feedback_error"])
        self.corrupt()
        with contextlib.redirect_stderr(io.StringIO()):
            res = engine.recommend("shows")
        self.assertIn("not valid JSON", res["metrics"]["feedback_error"])
        self.assertIn("ignore your feedback", res["metrics"]["feedback_error"])
        self.assertTrue(res["rows"])
        self.assertEqual(res["hidden"], [])          # feedback ignored, so nothing is reported as hidden
        self.assertEqual(feedback.FILE.read_text(), "{broken")

    def test_the_file_is_never_overwritten_by_reads_or_failed_writes(self):
        import contextlib, io
        self.corrupt('{"version": 99, "shows": {}}')
        with contextlib.redirect_stderr(io.StringIO()):
            engine.recommend("shows")
            engine.insights("shows")
        with self.assertRaises(feedback.SchemaError):
            feedback.record("shows", 1, "like")        # writes keep failing loudly
        self.assertEqual(feedback.FILE.read_text(), '{"version": 99, "shows": {}}')

    def test_insights_and_search_degrade_too(self):
        import contextlib, io
        self.corrupt()
        trakt.access_token = lambda: "t"
        trakt.request = lambda *a, **k: [{"type": "show", "show": item(300, "Brand New")}]
        with contextlib.redirect_stderr(io.StringIO()):
            ins = engine.insights("shows")
            res = engine.search("brand")
        self.assertIn("feedback_error", ins["recs"])
        self.assertIsNotNone(ins["recs"]["feedback_error"])
        self.assertEqual([r["title"] for r in res], ["Brand New"])

    def test_fixing_the_file_clears_the_error_without_a_restart(self):
        import contextlib, io
        self.corrupt()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertIsNotNone(engine.recommend("shows")["metrics"]["feedback_error"])
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {"10": {"action": "dislike", "tags": ["drama"], "title": "Fresh Drama", "at": 1.0}}}))
        res = engine.recommend("shows")                # same process, same data: the memo must not serve the degraded answer
        self.assertIsNone(res["metrics"]["feedback_error"])
        self.assertEqual([h["id"] for h in res["hidden"]], [10])

    def test_malformed_entries_are_a_schema_error_not_a_later_500(self):
        good = {"action": "like", "tags": [], "title": "T", "at": 1.0}
        bad_entries = [None, "x", {**good, "action": "bogus"}, {**good, "tags": "drama"}, {**good, "title": 5},
                       {**good, "at": "now"}, {**good, "at": True}, {k: v for k, v in good.items() if k != "at"}]
        for entry in bad_entries:
            feedback.FILE.write_text(json.dumps({"version": 1, "shows": {"1": entry}}))
            with self.assertRaises(feedback.SchemaError, msg=repr(entry)):
                feedback.get("shows")
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {"abc": good}}))
        with self.assertRaises(feedback.SchemaError):
            feedback.get("shows")
        feedback.FILE.write_text(json.dumps({"version": 1, "shows": {"1": good}}))
        self.assertEqual(feedback.get("shows")["1"]["title"], "T")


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
        orig, saved = trakt._opener, trakt.client_id
        trakt.client_id = lambda: "cid"

        class Resp:
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, *a): return b"[]"
        trakt._opener = type("FakeOpener", (), {"open": staticmethod(lambda req, timeout=0: sent.update(ua=req.get_header("User-agent")) or Resp())})()
        try:
            trakt.call("/x")
        finally:
            trakt._opener = orig
            trakt.client_id = saved
        self.assertEqual(sent["ua"], f"trakt-recom/{version}")

    def test_changelog_records_the_data_impact(self):
        self.assertIn("### Data", (ROOT / "CHANGELOG.md").read_text())

    def test_no_text_assumes_tokens_last_months(self):
        # Trakt access tokens last 7 days (expires_in 604800); refresh happens within an hour of expiry.
        for path in (ROOT / "trakt.py", ROOT / "tests" / "test_trakt.py"):
            text = path.read_text().lower()
            self.assertNotRegex(text, r"token[^\n]{0,60}\bmonths?\b")


class HookLeakTest(unittest.TestCase):
    """Git sets GIT_DIR and GIT_INDEX_FILE while a hook runs. The tests must not act on whatever repo those name:
    it once got core.bare flipped, a leaked user.name/user.email and a stray staged file."""

    def test_release_tests_leave_the_repo_named_by_git_env_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = Path(tmp) / "sentinel"
            sentinel.mkdir()
            run = lambda *a, **k: subprocess.run(a, cwd=sentinel, capture_output=True, text=True, check=True, env=clean_env(), **k)
            run("git", "init", "-q")
            (sentinel / "keep.txt").write_text("x\n")
            run("git", "add", "keep.txt")
            gitdir = sentinel / ".git"
            snap = lambda: ((gitdir / "config").read_bytes(), (gitdir / "index").read_bytes(), run("git", "status", "--porcelain").stdout)
            before = snap()
            env = clean_env(GIT_DIR=str(gitdir), GIT_INDEX_FILE=str(gitdir / "index"), GIT_WORK_TREE=str(sentinel))
            r = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q",
                                "tests.test_release.BinScriptsTest.test_secrets_guard_passes_on_a_clean_repo_and_says_what_it_checks",
                                "tests.test_release.BinScriptsTest.test_readme_freshness_warns_but_does_not_fail",
                                "tests.test_release.BinScriptsTest.test_secrets_guard_blocks_client_id_and_tokens_in_the_staged_diff"],
                               cwd=ROOT, capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            self.assertEqual(snap(), before, "a test acted on the repo named by GIT_DIR / GIT_INDEX_FILE")
            self.assertNotIn("[user]", (gitdir / "config").read_text())
            self.assertNotIn("bare = true", (gitdir / "config").read_text())


class BinScriptsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        (self.repo / "bin").mkdir(parents=True)
        for name in ("recom", "check"):
            shutil.copy(ROOT / "bin" / name, self.repo / "bin" / name)
        shutil.copy(ROOT / "feedback.py", self.repo / "feedback.py")   # backup validates with the server's own loader
        shutil.copy(ROOT / ".gitignore", self.repo / ".gitignore")
        (self.repo / "VERSION").write_text("0.0.1\n")
        self.backups = Path(self.tmp.name) / "backups"

    def tearDown(self):
        self.tmp.cleanup()

    def run_recom(self, *cmd, backup_dir=None):
        env = clean_env(RECOM_BACKUP_DIR=str(backup_dir or self.backups))
        return subprocess.run(["sh", str(self.repo / "bin" / "recom"), *cmd], capture_output=True, text=True, env=env, timeout=30)

    def run_check(self, mode, cwd=None):
        cwd = cwd or self.repo
        return subprocess.run(["sh", str(cwd / "bin" / "check"), mode], capture_output=True, text=True, cwd=cwd, timeout=60, env=clean_env())

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True, env=clean_env())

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

    def test_backup_refuses_files_the_server_would_refuse(self):
        for text in ('{"version": 99, "shows": {}}', "[]", '{"shows": {"1": {"action": "bogus"}}}'):
            (self.repo / "feedback.json").write_text(text)
            r = self.run_recom("backup")
            self.assertNotEqual(r.returncode, 0, text)
            self.assertFalse(list(self.backups.glob("*.json")) if self.backups.exists() else [], text)

    def test_logs_without_follow_returns(self):
        (self.repo / ".run").mkdir()
        (self.repo / ".run" / "recom.log").write_text("a\nb\nc\n")
        self.assertEqual(self.run_recom("logs", "-n", "2").stdout, "b\nc\n")

    # ---- pid safety ----
    def spawn(self, ours):
        """pid of a detached sleeping process whose command line does (ours) or does not contain this repo's server.py.
        Detached like the real server, so it is not our child and never lingers as a zombie."""
        extra = f" {self.repo.resolve() / 'server.py'}" if ours else ""
        r = subprocess.run(["sh", "-c", f'{sys.executable} -B -c "import time; time.sleep(60)"{extra} >/dev/null 2>&1 & echo $!'],
                           capture_output=True, text=True)
        pid = int(r.stdout.strip())
        self.addCleanup(self.reap, pid)
        return pid

    @staticmethod
    def pid_alive(pid):
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False

    def reap(self, pid):
        if self.pid_alive(pid):
            os.kill(pid, 9)

    def write_pid(self, pid):
        (self.repo / ".run").mkdir(exist_ok=True)
        (self.repo / ".run" / "recom.pid").write_text(f"{pid}\n")

    def test_stop_never_signals_an_unrelated_process_with_a_stale_pid_file(self):
        other = self.spawn(ours=False)
        self.write_pid(other)
        for cmd in ("status", "stop"):
            r = self.run_recom(cmd)
            self.assertIn("not running", r.stdout, cmd)
            self.assertIn("not Recom's server", r.stderr, cmd)
            self.assertTrue(self.pid_alive(other), f"{cmd} must not have killed pid {other}")
            self.assertFalse((self.repo / ".run" / "recom.pid").exists())
            self.write_pid(other)

    def spawn_cmdline(self, script):
        """pid of a detached sleeper started with the given shell command (a stand-in for a look-alike process)."""
        r = subprocess.run(["sh", "-c", f"{script} >/dev/null 2>&1 & echo $!"], capture_output=True, text=True)
        pid = int(r.stdout.strip())
        self.addCleanup(self.reap, pid)
        return pid

    def test_pid_check_needs_python_with_server_py_as_an_argument(self):
        server_py = self.repo.resolve() / "server.py"
        py = f'{sys.executable} -B -c "import time; time.sleep(60)"'
        lookalikes = {
            "not python, path is an exact argument": f"sh -c 'sleep 60' sh {server_py}",
            "python, path only inside another argument": f'{sys.executable} -B -c "import time; time.sleep(60); x = \'{server_py}\'"',
            "python, path with a suffix": f"{py} {server_py}.bak",
            "python, other repo's server.py": f"{py} /elsewhere/server.py",
        }
        for label, cmd in lookalikes.items():
            pid = self.spawn_cmdline(cmd)
            self.write_pid(pid)
            r = self.run_recom("stop")
            self.assertIn("not Recom's server", r.stderr, label)
            self.assertTrue(self.pid_alive(pid), f"{label}: must not be signalled")
        ours = self.spawn_cmdline(f"{py} {server_py}")
        self.write_pid(ours)
        self.assertIn(f"running pid {ours}", self.run_recom("status").stdout)

    def test_a_repo_path_containing_a_space_is_found_by_status_and_stop(self):
        spaced = Path(self.tmp.name) / "with space" / "repo"
        (spaced / "bin").mkdir(parents=True)
        shutil.copy(ROOT / "bin" / "recom", spaced / "bin" / "recom")
        (spaced / "VERSION").write_text("0.0.1\n")
        script = spaced.resolve() / "server.py"
        pid = self.spawn_cmdline(f'{sys.executable} -B -c "import time; time.sleep(60)" "{script}"')
        (spaced / ".run").mkdir()
        (spaced / ".run" / "recom.pid").write_text(f"{pid}\n")
        run = lambda cmd: subprocess.run(["sh", str(spaced / "bin" / "recom"), cmd], capture_output=True, text=True, env=clean_env())
        self.assertIn(f"running pid {pid}", run("status").stdout)
        self.assertIn("stopped", run("stop").stdout)
        self.assertFalse(self.pid_alive(pid))
        # a look-alike in the same spaced path is still refused
        other = self.spawn_cmdline(f'sh -c "sleep 60" sh "{script}"')
        (spaced / ".run" / "recom.pid").write_text(f"{other}\n")
        self.assertIn("not Recom's server", run("stop").stderr)
        self.assertTrue(self.pid_alive(other))

    def test_stop_terminates_our_server_and_waits_for_it(self):
        ours = self.spawn(ours=True)
        self.write_pid(ours)
        self.assertIn(f"running pid {ours}", self.run_recom("status").stdout)
        r = self.run_recom("stop")
        self.assertIn("stopped", r.stdout)
        self.assertFalse(self.pid_alive(ours), "stop returns only after the process has exited")
        self.assertFalse((self.repo / ".run" / "recom.pid").exists())

    def test_garbage_pid_files_are_treated_as_stale(self):
        for junk in ("", "abc", "12 34", "-1"):
            (self.repo / ".run").mkdir(exist_ok=True)
            (self.repo / ".run" / "recom.pid").write_text(junk)
            self.assertIn("not running", self.run_recom("status").stdout, junk)

    def test_start_requires_env_and_private_run_dir(self):
        r = self.run_recom("start")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing .env", r.stdout)
        self.assertEqual((self.repo / ".run").stat().st_mode & 0o777, 0o700)

    # ---- bin/check ----
    def test_an_empty_js_test_glob_fails_loudly_and_a_present_one_runs(self):
        (self.repo / "tests" / "js").mkdir(parents=True)
        r = self.run_check("js")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no JS test files match", r.stdout)
        (self.repo / "tests" / "js" / "a.test.js").write_text('require("node:test")("runs", () => {});\n')
        r = self.run_check("js")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("# pass 1", r.stdout)
        (self.repo / "tests" / "js" / "a.test.js").write_text('require("node:test")("fails", () => { throw new Error("x"); });\n')
        self.assertNotEqual(self.run_check("js").returncode, 0)

    def test_the_real_check_script_wires_every_gate(self):
        text = (ROOT / "bin" / "check").read_text()
        for must in ("unittest discover", "compile(", "node --check", 'node --test "$@"', "tests/js/*.test.js", "run_secrets", "feedback"):
            self.assertIn(must, text)
        for name in ("recom", "check"):
            self.assertTrue(os.access(ROOT / "bin" / name, os.X_OK), name)

    def init_git(self):
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")

    def test_secrets_guard_passes_on_a_clean_repo_and_says_what_it_checks(self):
        self.init_git()
        r = self.run_check("secrets")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("git history is not scanned", r.stdout)

    def test_secrets_guard_blocks_client_id_and_tokens_in_the_staged_diff(self):
        self.init_git()
        (self.repo / ".env").write_text("TRAKT_CLIENT_ID=abc123clientidvalue\n")
        # Fakes are built by concatenation so this file itself passes the scan it tests.
        cases = {"client ID": "id = 'abc123clientidvalue'\n",
                 "token": '{"access' + '_token": "' + "0123456789" * 3 + '"}\n',
                 "API key": "key = 'sk-" + "ant-api03-" + "abcdefghijkl'\n"}
        for label, body in cases.items():
            (self.repo / "leak.py").write_text(body)
            self.git("add", "leak.py")
            r = self.run_check("secrets")
            self.assertNotEqual(r.returncode, 0, label)
            self.assertIn("FAIL: the staged diff contains", r.stdout, label)
            self.git("rm", "-q", "--cached", "leak.py")

    def test_secrets_guard_reads_the_client_id_from_the_main_worktree(self):
        # A linked worktree has no .env; delegated commits there must still be scanned for the client ID.
        self.init_git()
        (self.repo / ".env").write_text("TRAKT_CLIENT_ID=abc123clientidvalue\n")
        (self.repo / "ok.txt").write_text("ok\n")
        self.git("add", "ok.txt", "bin", ".gitignore", "VERSION", "feedback.py")
        self.git("commit", "-q", "-m", "base")
        wt = Path(self.tmp.name) / "linked"
        self.git("worktree", "add", "-q", str(wt), "-b", "side")
        self.assertFalse((wt / ".env").exists())
        (wt / "leak.py").write_text("id = 'abc123clientidvalue'\n")
        subprocess.run(["git", "add", "leak.py"], cwd=wt, check=True, env=clean_env())
        r = self.run_check("secrets", cwd=wt)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("client ID", r.stdout)
        subprocess.run(["git", "rm", "-q", "--cached", "leak.py"], cwd=wt, check=True, env=clean_env())
        (wt / "leak.py").write_text("fine = 1\n")
        subprocess.run(["git", "add", "leak.py"], cwd=wt, check=True, env=clean_env())
        self.assertEqual(self.run_check("secrets", cwd=wt).returncode, 0)

    def test_clean_env_drops_every_git_variable(self):
        os.environ["GIT_DIR"], os.environ["GIT_INDEX_FILE"] = "/nonexistent/.git", "/nonexistent/index"
        self.addCleanup(os.environ.pop, "GIT_DIR", None)
        self.addCleanup(os.environ.pop, "GIT_INDEX_FILE", None)
        env = clean_env(X="1")
        self.assertFalse([k for k in env if k.startswith("GIT_")])
        self.assertEqual(env["X"], "1")

    def test_check_scripts_strip_git_env_for_test_runs(self):
        # The hook leak: GIT_DIR set by git must not reach the test runs, or temp-repo tests act on the real repo.
        text = (ROOT / "bin" / "check").read_text()
        self.assertIn("nogit python3 -B -m unittest", text)
        self.assertIn("nogit node --test", text)
        line = next(l for l in text.splitlines() if l.startswith("nogit()"))
        r = subprocess.run(["sh", "-c", line + "\nGIT_DIR=/x GIT_INDEX_FILE=/y nogit sh -c 'env | grep -c ^GIT_ || true'"],
                           capture_output=True, text=True, env=clean_env())
        self.assertEqual(r.stdout.strip(), "0", r.stderr)

    def test_readme_freshness_warns_but_does_not_fail(self):
        self.init_git()
        (self.repo / "app.py").write_text("x = 1\n")
        self.git("add", "app.py")
        r = self.run_check("secrets")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("WARNING: code changed but README.md is not staged", r.stdout)

    def test_secrets_guard_flags_tracked_and_loose_secret_names(self):
        self.init_git()
        for name in (".env.local", "tokens.json.bak", "tokens.json.tmp", "feedback.json.v1.bak", "key.pem", "cache/shows.json", ".run/recom.log"):
            path = self.repo / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("x")
            self.git("add", "-f", name)
            r = self.run_check("secrets")
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn(name, r.stdout)
            self.git("rm", "-q", "--cached", "-f", name)
            path.unlink()

    def test_secrets_guard_flags_unignored_loose_files_and_missing_ignore_rules(self):
        self.init_git()
        (self.repo / ".gitignore").write_text("cache/\n")          # an incomplete ignore file
        (self.repo / "tokens.json.bak").write_text("x")             # secret-named, untracked, not ignored
        r = self.run_check("secrets")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("untracked and not ignored", r.stdout)
        self.assertIn("tokens.json.bak", r.stdout)
        (self.repo / "tokens.json.bak").unlink()
        r = self.run_check("secrets")                               # nothing loose, but the rules are missing
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("is not git-ignored", r.stdout)

    def test_secrets_guard_fails_outside_git_instead_of_skipping(self):
        r = self.run_check("secrets")
        self.assertNotEqual(r.returncode, 0)

    def test_gitignore_covers_everything_the_tools_write(self):
        self.init_git()
        for name in (".run/recom.pid", ".run/recom.log", "tokens.json", "tokens.json.tmp", "feedback.json", "feedback.json.tmp",
                     "feedback.json.v1.bak", "cache/shows.json", "cache/shows.tmp", ".env", ".env.local", "server.pem"):
            r = subprocess.run(["git", "check-ignore", "-q", name], cwd=self.repo, env=clean_env())
            self.assertEqual(r.returncode, 0, f"{name} must be git-ignored")
        r = subprocess.run(["git", "check-ignore", "-q", ".env.example"], cwd=self.repo, env=clean_env())
        self.assertNotEqual(r.returncode, 0, ".env.example is meant to be committable")


if __name__ == "__main__":
    unittest.main()
