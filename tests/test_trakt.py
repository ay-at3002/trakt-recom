"""Token refresh, OAuth state and sync-failure behaviour. No network."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import trakt  # noqa: E402
from support import make_state, reset_engine_state  # noqa: E402


class TraktTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (trakt.TOKENS, trakt.request, trakt.client_id)
        trakt.TOKENS = Path(self.tmp.name) / "tokens.json"
        trakt.client_id = lambda: "cid"

    def tearDown(self):
        trakt.TOKENS, trakt.request, trakt.client_id = self.orig
        self.tmp.cleanup()

    def write(self, **over):
        tok = {"access_token": "old", "refresh_token": "r1", "created_at": 0, "expires_in": 100, **over}
        trakt._save(tok)

    def test_tokens_are_private_and_corrupt_file_means_login(self):
        self.write()
        self.assertEqual(os.stat(trakt.TOKENS).st_mode & 0o777, 0o600)
        trakt.TOKENS.write_text("{broken")
        with self.assertRaises(trakt.NotLoggedIn):
            trakt.access_token()

    def test_rejected_refresh_is_a_logout_but_a_network_error_is_not(self):
        self.write()
        trakt.request = lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("u", 400, "bad", {}, None))
        with self.assertRaises(trakt.NotLoggedIn):
            trakt.access_token()
        for exc in (urllib.error.URLError("down"), TimeoutError(), urllib.error.HTTPError("u", 503, "x", {}, None)):
            trakt.request = lambda *a, e=exc, **k: (_ for _ in ()).throw(e)
            with self.assertRaises(trakt.TransientError):
                trakt.access_token()

    def test_concurrent_refreshes_use_the_single_use_token_once(self):
        self.write()
        calls = []

        active, peak, lock = [0], [0], threading.Lock()

        def refresh(path, body, token=None, timeout=30):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            calls.append(body["refresh_token"])
            time.sleep(0.02)  # long enough for the other threads to reach the lock
            with lock:
                active[0] -= 1
            return {"access_token": "new", "refresh_token": "r2", "created_at": time.time(), "expires_in": 604800}
        trakt.request = refresh
        out = []
        threads = [threading.Thread(target=lambda: out.append(trakt.access_token())) for _ in range(6)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(calls, ["r1"])  # the single-use refresh token is spent exactly once
        self.assertEqual(peak[0], 1)     # and never by two threads at once
        self.assertEqual(out, ["new"] * 6)

    def test_pending_login_states_expire_and_are_capped(self):
        trakt._pending.clear()
        for _ in range(trakt.PENDING_MAX + 10):
            trakt.login_url()
        self.assertLessEqual(len(trakt._pending), trakt.PENDING_MAX)
        state = next(iter(trakt._pending))
        trakt._pending[state] = ("v", time.time() - trakt.PENDING_TTL - 1)
        with self.assertRaises(trakt.NotLoggedIn):
            trakt.finish_login("code", state)
        trakt._pending.clear()

    def test_refresh_uses_a_short_timeout(self):
        self.write()
        seen = {}
        trakt.request = lambda path, body=None, token=None, timeout=30: seen.update(t=timeout) or {
            "access_token": "n", "refresh_token": "r", "created_at": time.time(), "expires_in": 604800}
        trakt.access_token()
        self.assertEqual(seen["t"], trakt.REFRESH_TIMEOUT)

    def test_paged_merges_pages_in_order(self):
        pages = {1: [1], 2: [2], 3: [3]}
        orig = trakt.call
        trakt.call = lambda path, body=None, token=None, timeout=30: ({"X-Pagination-Page-Count": "3"}, pages[int(path.rsplit("page=", 1)[1])])
        try:
            self.assertEqual(trakt.paged("/sync/watched/shows", "t"), [1, 2, 3])
        finally:
            trakt.call = orig


class RedirectTest(unittest.TestCase):
    """Credentials must never be re-sent to wherever a redirect points."""

    def test_a_redirect_is_not_followed_and_sends_no_credentials_elsewhere(self):
        import http.server
        seen = []

        class Target(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(dict(self.headers))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")
            log_message = lambda *a: None

        target = http.server.HTTPServer(("127.0.0.1", 0), Target)

        class Redirector(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{target.server_port}/stolen")
                self.end_headers()
            log_message = lambda *a: None

        origin = http.server.HTTPServer(("127.0.0.1", 0), Redirector)
        for srv in (target, origin):
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)
        saved = (trakt.API, trakt.client_id)
        trakt.API, trakt.client_id = f"http://127.0.0.1:{origin.server_port}", lambda: "client-id-value"
        self.addCleanup(lambda: setattr(trakt, "API", saved[0]) or setattr(trakt, "client_id", saved[1]))
        with self.assertRaises(urllib.error.HTTPError) as cm:
            trakt.call("/x", token="secret-token")
        self.assertEqual(cm.exception.code, 302)
        self.assertEqual(seen, [], "the redirect target must never be contacted")


class SyncFailureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (engine.CACHE_DIR, trakt.access_token, engine._activity_signature, engine._fetch_user,
                     engine._fetch_catalog, engine._fetch_derived, trakt.request)
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"
        trakt.access_token = lambda: "t"
        trakt.request = lambda *a, **k: {"user": {"ids": {"slug": "me"}}}
        reset_engine_state()

    def tearDown(self):
        (engine.CACHE_DIR, trakt.access_token, engine._activity_signature, engine._fetch_user,
         engine._fetch_catalog, engine._fetch_derived, trakt.request) = self.orig
        self.tmp.cleanup()
        reset_engine_state()

    def test_failed_optional_fetch_keeps_the_previous_watchlist_and_hides(self):
        old = make_state(watchlist=[{"ids": {"trakt": 77}, "title": "W"}], hidden_trakt=[{"ids": {"trakt": 88}, "title": "H"}],
                         version=engine.STATE_VERSION, seed_ids=[1])
        engine._cache["shows"] = old
        engine._activity_signature = lambda k, t: "changed"
        engine._fetch_user = lambda k, t: ([], [], None, None)  # watchlist and hidden fetches failed
        engine._fetch_catalog = lambda k, t: ([], [], [], [], [])
        engine._fetch_derived = lambda *a: ([], [], {})
        s = engine.sync("shows")
        self.assertEqual([x["ids"]["trakt"] for x in s["watchlist"]], [77])
        self.assertEqual([x["ids"]["trakt"] for x in s["hidden_trakt"]], [88])

    def test_user_tier_survives_a_later_tier_failing(self):
        old = make_state(version=engine.STATE_VERSION)
        engine._cache["shows"] = old
        engine._activity_signature = lambda k, t: "new-sig"
        engine._fetch_user = lambda k, t: ([], [], [], [])
        engine._fetch_catalog = lambda k, t: (_ for _ in ()).throw(urllib.error.HTTPError("u", 429, "x", {}, None))
        with self.assertRaises(urllib.error.HTTPError):
            engine.sync("shows")
        self.assertEqual(engine._cache["shows"]["sig"], "new-sig")  # the next poll will not refetch history

    def run_with_429s(self, retry_after, fail_times):
        calls, slept = [], []

        class Resp:
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, *a): return b"[]"

        def fake(req, timeout=0):
            calls.append(timeout)
            if len(calls) <= fail_times:
                raise urllib.error.HTTPError("u", 429, "x", {"Retry-After": retry_after}, None)
            return Resp()
        saved = (trakt._opener, trakt._sleep, trakt.request, trakt.client_id)
        trakt._opener = type("FakeOpener", (), {"open": staticmethod(fake)})()
        trakt._sleep, trakt.client_id = slept.append, (lambda: "cid")
        trakt.request = self.orig[6]  # the real request(), not the stub installed by setUp
        try:
            try:
                return trakt.request("/x"), calls, slept
            except urllib.error.HTTPError as e:
                return e, calls, slept
        finally:
            trakt._opener, trakt._sleep, trakt.request, trakt.client_id = saved

    def test_429_is_retried_once_after_retry_after(self):
        result, calls, slept = self.run_with_429s("2", 1)
        self.assertEqual((result, len(calls), slept), ([], 2, [2.0]))

    def test_second_429_is_not_retried_forever(self):
        result, calls, slept = self.run_with_429s("2", 99)
        self.assertIsInstance(result, urllib.error.HTTPError)
        self.assertEqual((len(calls), slept), (2, [2.0]))

    def test_retry_after_is_capped_so_sync_locks_are_not_held_long(self):
        for value in ("999", "abc", "-4"):
            _, _, slept = self.run_with_429s(value, 1)
            self.assertLessEqual(slept[0], trakt.RETRY_AFTER_CAP, value)
        self.assertEqual(self.run_with_429s("999", 1)[2], [float(trakt.RETRY_AFTER_CAP)])


if __name__ == "__main__":
    unittest.main()
