"""HTTP-level tests: the real Handler on an ephemeral port, engine and trakt stubbed (no network).

    python3 -B -m unittest discover -s tests
"""
import gzip
import hashlib
import http.client
import io
import json
import re
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from contextlib import redirect_stderr
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import feedback  # noqa: E402
import server  # noqa: E402
import trakt  # noqa: E402
from support import iso, item, make_state, reset_engine_state  # noqa: E402

DEFAULT = object()
STATIC = Path(server.__file__).parent / "static"


def http_error(code, retry_after=None):
    """A real HTTPError with a real http.client.HTTPMessage, as urllib produces."""
    msg = http.client.HTTPMessage()
    if retry_after is not None:
        msg["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://api.trakt.tv/x", code, "x", msg, None)


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = (feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, trakt.access_token, trakt.client_id,
                     server.PORT, server.ORIGIN, engine.SEARCH_GAP, server.Handler.timeout)
        self.addCleanup(self.restore)
        feedback.FILE = Path(self.tmp.name) / "feedback.json"
        engine.CACHE_DIR = Path(self.tmp.name) / "cache"
        server.PORT, server.ORIGIN = self.port, f"http://localhost:{self.port}"
        trakt.call = lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used in an offline test"))
        trakt.access_token = lambda: "token"
        trakt.client_id = lambda: "cid"  # never read the real .env
        engine.SEARCH_GAP = 0
        reset_engine_state()
        engine._cache["shows"] = make_state()

    def tearDown(self):
        pass  # global state is restored by a cleanup registered in setUp, so it runs after every patch() cleanup

    def restore(self):
        (feedback.FILE, engine.CACHE_DIR, trakt.call, trakt.request, trakt.access_token, trakt.client_id,
         server.PORT, server.ORIGIN, engine.SEARCH_GAP, server.Handler.timeout) = self.orig
        self.tmp.cleanup()
        reset_engine_state()

    # ---- helpers ----
    def req(self, method, path, body=None, headers=None, host=DEFAULT):
        h = dict(headers or {})
        if path.startswith("/api/") and "X-Recom" not in h:
            h["X-Recom"] = "1"          # what the app's own fetches send; pass {"X-Recom": None} to omit it
        h = {k: v for k, v in h.items() if v is not None}
        if host is DEFAULT:
            h["Host"] = f"localhost:{self.port}"
        elif host is not False:
            h["Host"] = host
        data = body if isinstance(body, bytes) else (json.dumps(body).encode() if body is not None else None)
        if data is not None:
            h.setdefault("Content-Length", str(len(data)))
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in h.items():
            conn.putheader(k, v)
        conn.endheaders(data)
        r = conn.getresponse()
        raw = r.read()
        conn.close()
        return r, raw

    def get_json(self, path, **kw):
        r, raw = self.req("GET", path, **kw)
        return r.status, json.loads(raw)

    def post(self, body, origin=True, headers=None, host=DEFAULT):
        h = {"Content-Type": "application/json", **(headers or {})}
        if origin is True:
            h["Origin"] = server.ORIGIN
        elif origin:
            h["Origin"] = origin
        return self.req("POST", "/api/feedback", body, h, host)

    def quiet(self):
        return redirect_stderr(io.StringIO())

    def patch(self, obj, name, value):
        orig = getattr(obj, name)
        setattr(obj, name, value)
        self.addCleanup(setattr, obj, name, orig)

    # ---- static files ----
    def test_static_path_traversal_is_404(self):
        for path in ("/static/../server.py", "/static/..%2fserver.py", "/static/%2e%2e/server.py",
                     "/static/....//server.py", "/static/", "/static/nope.js", "/static/..", "/nothing"):
            self.assertEqual(self.req("GET", path)[0].status, 404, path)

    def test_dotfiles_and_unknown_suffixes_are_not_served(self):
        (STATIC / ".probe-dotfile").write_text("x")
        (STATIC / "probe.log").write_text("x")
        try:
            self.assertEqual(self.req("GET", "/static/.probe-dotfile")[0].status, 404)
            self.assertEqual(self.req("GET", "/static/probe.log")[0].status, 404)
        finally:
            (STATIC / ".probe-dotfile").unlink()
            (STATIC / "probe.log").unlink()

    def test_notices_file_is_served_as_text(self):
        r, raw = self.req("GET", "/static/notices.txt")
        self.assertEqual((r.status, r.getheader("Content-Type")), (200, "text/plain; charset=utf-8"))
        text = raw.decode()
        for must in ("MIT License", "Caleb Porzio", "SIL OPEN FONT LICENSE Version 1.1", "The Figtree Project Authors", "not endorsed or certified by Trakt"):
            self.assertIn(must, text)

    def test_index_and_favicon_are_served(self):
        r, raw = self.req("GET", "/")
        self.assertEqual((r.status, r.getheader("Content-Type")), (200, "text/html; charset=utf-8"))
        self.assertIn(b"<html", raw.lower())
        r, _ = self.req("GET", "/favicon.ico")
        self.assertEqual((r.status, r.getheader("Content-Type")), (200, "image/svg+xml"))
        self.assertEqual(self.req("GET", "/favicon.svg")[0].status, 200)

    def test_self_hosted_assets_are_served_with_the_right_types(self):
        for name, ctype in (("alpine.min.js", "text/javascript; charset=utf-8"), ("fonts.css", "text/css; charset=utf-8"),
                            ("figtree-latin.woff2", "font/woff2"), ("figtree-latin-ext.woff2", "font/woff2"),
                            ("app.js", "text/javascript; charset=utf-8"), ("style.css", "text/css; charset=utf-8")):
            r, raw = self.req("GET", f"/static/{name}")
            self.assertEqual((r.status, r.getheader("Content-Type")), (200, ctype), name)
            self.assertEqual(raw, (STATIC / name).read_bytes())
        self.assertEqual(len((STATIC / "alpine.min.js").read_bytes()), 44659)
        html = (STATIC / "index.html").read_text()
        self.assertEqual(re.findall(r'<(?:script|link|img|iframe|source)\b[^>]*\b(?:src|href)="https?://[^"]+"', html), [])  # nothing third-party loads on its own (plain <a> links are user clicks)

    def test_static_etag_304_and_cache_policy(self):
        r, _ = self.req("GET", "/static/figtree-latin.woff2")
        etag = r.getheader("ETag")
        self.assertTrue(etag)
        self.assertIn("max-age=86400", r.getheader("Cache-Control"))
        r, raw = self.req("GET", "/static/figtree-latin.woff2", headers={"If-None-Match": etag})
        self.assertEqual((r.status, raw), (304, b""))
        r, _ = self.req("GET", "/static/app.js")
        self.assertEqual(r.getheader("Cache-Control"), "no-cache")  # app code revalidates every load
        self.assertEqual(self.req("GET", "/static/app.js", headers={"If-None-Match": r.getheader("ETag")})[0].status, 304)

    def test_index_has_a_csp_that_allows_its_inline_script_by_hash(self):
        r, raw = self.req("GET", "/")
        policy = r.getheader("Content-Security-Policy")
        for must in ("default-src 'self'", "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'", "connect-src 'self'"):
            self.assertIn(must, policy)
        for body in re.findall(r"<script>(.*?)</script>", raw.decode(), re.S):
            import base64
            self.assertIn("sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode(), policy)
        self.assertIsNone(self.req("GET", "/static/app.js")[0].getheader("Content-Security-Policy"))

    # ---- API contract ----
    def test_recs_contract(self):
        status, body = self.get_json("/api/recs?kind=shows&halflife=90&vibe=quiet&chips=drama,crime")
        self.assertEqual(status, 200)
        for k in ("rows", "profile", "hidden", "chips", "profile_url", "metrics"):
            self.assertIn(k, body)
        self.assertEqual(body["metrics"]["leaks_dropped"], 0)
        self.assertTrue(body["rows"] and {"top", "vibe"} <= {r["id"] for r in body["rows"]})
        self.assertEqual(body["rows"][0]["id"], "vibe")  # a live vibe goes first
        for k in ("id", "title", "year", "poster", "fanart", "logo", "tags", "rating", "votes", "overview", "url", "score", "why", "feedback"):
            self.assertIn(k, body["rows"][0]["items"][0])
        self.assertTrue(any(r["id"] == "vibe" for r in body["rows"]))

    def test_other_rows_are_trimmed_and_the_first_row_is_not(self):
        state = make_state()
        for it in state["popular"] + state["recs"] + state["trending"] + state["related"][0][2]:
            it["overview"] = "x" * 300
            it["images"] = {"fanart": ["f.example/f.jpg"], "logo": ["l.example/l.png"], "poster": ["p.example/p.jpg"]}
        engine._cache["shows"] = state
        _, body = self.get_json("/api/recs?kind=shows")
        self.assertTrue(all(i["fanart"] and i["logo"] for i in body["rows"][0]["items"]))
        rest = [i for r in body["rows"][1:] for i in r["items"]]
        self.assertTrue(rest and all(i["fanart"] is None and i["logo"] is None and len(i["overview"]) <= 120 for i in rest))

    def test_insights_contract(self):
        status, body = self.get_json("/api/insights?kind=shows")
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"profile", "recs", "quality", "freshness"})
        for k in ("watched", "rated", "genres", "actors", "activity", "rating_hist"):
            self.assertIn(k, body["profile"])

    def test_search_contract_and_short_query(self):
        trakt.request = lambda *a, **k: [{"type": "show", "score": 9, "show": item(1, "Seen Drama", imdb="tt1")},
                                         {"type": "show", "score": 8, "show": item(300, "Brand New")}]
        status, body = self.get_json("/api/search?q=seen&halflife=90")
        self.assertEqual(status, 200)
        OLD = {"id", "type", "title", "year", "poster", "rating", "url", "seen", "fit"}   # app.js consumes these: never remove
        DETAIL = {"kind", "overview", "tagline", "tags", "genres", "runtime", "votes", "fanart", "logo", "feedback", "breakdown"}
        self.assertEqual(set(body["results"][0]), OLD | DETAIL)
        self.assertTrue(body["results"][0]["seen"])

    def test_search_honours_halflife_with_the_usual_clamping(self):
        seen = []
        self.patch(engine, "search", lambda q, h=365: seen.append(h) or [])
        for q, want in (("", 365), ("&halflife=30", 30), ("&halflife=1", 7), ("&halflife=999999", 36500)):
            self.get_json(f"/api/search?q=abc{q}")
            self.assertEqual(seen[-1], want, q)
        self.assertEqual(self.get_json("/api/search?q=abc&halflife=soon")[0], 400)

    def test_search_query_boundaries(self):
        queries = []
        trakt.request = lambda path, *a, **k: queries.append(path) or []
        for q in ("%20a%20", "%20%20%20", "", ):
            self.assertEqual(self.get_json(f"/api/search?q={q}"), (200, {"results": []}))
        self.assertEqual(self.get_json("/api/search"), (200, {"results": []}))
        self.assertEqual(queries, [])  # nothing under 2 characters reaches Trakt
        self.get_json("/api/search?q=" + "x" * 100)
        self.assertIn("query=" + "x" * 60 + "&", queries[0])
        self.assertNotIn("x" * 61, queries[0])
        self.get_json("/api/search?q=am%C3%A9lie%20%E6%9D%B1%E4%BA%AC")  # non-ASCII is percent-encoded upstream
        self.assertIn("am%C3%A9lie", queries[1])

    def test_search_is_cached_upstream(self):
        calls = []
        trakt.request = lambda *a, **k: calls.append(a) or []
        self.get_json("/api/search?q=Dark%20Matter")
        self.get_json("/api/search?q=dark%20%20matter")
        self.assertEqual(len(calls), 1)

    def test_bad_parameters_are_400(self):
        for path in ("/api/recs?kind=books", "/api/recs?halflife=abc", "/api/insights?kind=x",
                     "/api/insights?halflife=1.5", "/api/search?q=abc&halflife=zz"):
            status, body = self.get_json(path)
            self.assertEqual(status, 400, path)
            self.assertIn("error", body)

    def test_internal_errors_do_not_leak_details(self):
        def boom(*a, **k):
            raise RuntimeError("secret /Users/x/.env path")
        self.patch(engine, "recommend", boom)
        with self.quiet():
            self.assertEqual(self.get_json("/api/recs"), (500, {"error": "internal error"}))

    def test_a_value_error_inside_the_engine_is_a_500_not_a_400(self):
        self.patch(engine, "recommend", lambda *a, **k: (_ for _ in ()).throw(ValueError("bad trakt date")))
        with self.quiet():
            status, body = self.get_json("/api/recs")
        self.assertEqual((status, body["error"]), (500, "internal error"))

    def test_missing_env_file_is_server_not_configured(self):
        self.patch(engine, "recommend", lambda *a, **k: open("/nonexistent/dir/.env"))
        with self.quiet():
            self.assertEqual(self.get_json("/api/recs"), (500, {"error": "server not configured"}))

    # ---- the seen-title invariant over HTTP (gate 1) ----
    def poisoned(self, kind):
        key = "show" if kind == "shows" else "movie"
        base = make_state()
        seen = [item(1, "Seen Drama", imdb="tt1", tmdb=11), item(2, "Seen Anime", imdb="tt2", tmdb=22)]
        dupes = [item(901, "Dupe IMDb", year=1999, imdb="tt1"), item(902, "Dupe TMDB", year=1998, tmdb=22),
                 item(904, "Seen Drama", year=2020), item(910, "Hidden By Feedback"), item(911, "Hidden On Trakt", imdb="tt960")]
        people = [{"rating": 9, "rated_at": iso(d), "cast": [{"id": 5, "name": "Ada", "slug": "ada"}]} for d in (5, 6)]
        fresh = [item(920 + i, f"Ada Fresh {i}", genres=("drama",)) for i in range(6)]
        state = make_state(
            watched=[{"plays": 1, "last_watched_at": iso(30), key: s} for s in seen],
            ratings=[{"rating": 9, "rated_at": iso(30), key: seen[0]}, {"rating": 10, "rated_at": iso(31), key: seen[1]}],
            recs=base["recs"] + dupes, popular=base["popular"] + dupes, trending=base["trending"] + dupes,
            anticipated=dupes, boxoffice=dupes, watchlist=dupes, hidden_trakt=[item(960, "H", imdb="tt960")],
            related=[[seen[0], 9, base["related"][0][2] + dupes]], people=people,
            credits={"5": [{**d, "votes": 500} for d in dupes] + fresh})
        engine._cache[kind] = state
        feedback.record(kind, 910, "dislike", ["drama"], "Hidden By Feedback")
        return {"Dupe IMDb", "Dupe TMDB", "Seen Drama", "Seen Anime", "Hidden By Feedback", "Hidden On Trakt"}

    def assert_no_leaks(self, kind, query, expect_dropped=0):
        bad = self.poisoned(kind)
        _, body = self.get_json(f"/api/recs?kind={kind}{query}")
        titles = [i["title"] for r in body["rows"] for i in r["items"]]
        self.assertTrue(titles)
        self.assertFalse(bad & set(titles), query)
        self.assertEqual(body["rows"][0]["items"][0]["title"] in bad, False)  # the hero too
        self.assertEqual(body["metrics"]["leaks_dropped"], expect_dropped)
        return body

    def test_recs_http_never_contains_seen_titles(self):
        for kind in ("shows", "movies"):
            for query in ("", "&vibe=overview", "&vibe=overview&chips=drama,crime", "&halflife=30"):
                self.assert_no_leaks(kind, query)

    def test_recs_http_guard_catches_a_bypassed_gate(self):
        self.patch(engine, "_gate", lambda *a: True)  # a code path that forgets the gate
        with self.quiet():
            body = self.assert_no_leaks("shows", "&vibe=overview", expect_dropped=5)
        self.assertFalse(any(h["title"] in ("Seen Drama",) for h in body["hidden"]))

    # ---- auth mapping ----
    def test_not_logged_in_maps_to_401(self):
        engine._cache.clear()
        self.patch(trakt, "access_token", lambda: (_ for _ in ()).throw(trakt.NotLoggedIn("no tokens")))
        for path in ("/api/recs", "/api/insights", "/api/search?q=abc"):
            self.assertEqual(self.get_json(path), (401, {"error": "login"}), path)
        self.assertEqual(self.get_json("/api/status"), (200, {"loggedIn": False}))

    def test_a_revoked_token_on_a_data_call_is_a_401_login(self):
        self.patch(engine, "recommend", lambda *a, **k: (_ for _ in ()).throw(http_error(401)))
        self.assertEqual(self.get_json("/api/recs"), (401, {"error": "login"}))

    def test_transient_trakt_failure_is_503_and_not_a_logout(self):
        self.patch(trakt, "access_token", lambda: (_ for _ in ()).throw(trakt.TransientError("timeout")))
        self.assertEqual(self.get_json("/api/search?q=abc"), (503, {"error": "Trakt unreachable"}))
        self.assertEqual(self.get_json("/api/status"), (200, {"loggedIn": True, "transient": True}))

    def test_status_logged_in(self):
        self.assertEqual(self.get_json("/api/status"), (200, {"loggedIn": True}))

    CASES = [("429 Retry-After 999", lambda: http_error(429, "999"), 429, "60", "Trakt rate limit, try again shortly"),
             ("429 Retry-After 0", lambda: http_error(429, "0"), 429, "1", None),
             ("429 Retry-After 7", lambda: http_error(429, "7"), 429, "7", None),
             ("429 Retry-After abc", lambda: http_error(429, "abc"), 429, "5", None),
             ("429 Retry-After http-date", lambda: http_error(429, "Wed, 21 Oct 2026 07:28:00 GMT"), 429, "5", None),
             ("429 no Retry-After", lambda: http_error(429), 429, "5", None),
             ("500", lambda: http_error(500), 502, None, "Trakt returned 500"),
             ("URLError", lambda: urllib.error.URLError("down"), 503, None, "Trakt unreachable"),
             ("TransientError", lambda: trakt.TransientError("t"), 503, None, "Trakt unreachable")]

    def test_trakt_failures_map_the_same_on_every_data_route(self):
        for path in ("/api/recs?refresh=1", "/api/insights?fresh=1", "/api/search?q=abc"):
            for label, make, status, retry, text in self.CASES:
                engine._cache.clear()
                engine._search_cache.clear()
                self.patch(trakt, "request", lambda *a, m=make, **k: (_ for _ in ()).throw(m()))
                self.patch(engine, "sync", lambda *a, m=make, **k: (_ for _ in ()).throw(m()))
                r, raw = self.req("GET", path)
                body = json.loads(raw)
                self.assertEqual(r.status, status, (path, label))
                self.assertEqual(r.getheader("Retry-After"), retry, (path, label))
                if text:
                    self.assertEqual(body["error"], text, (path, label))
                self.assertIn("error", body)

    # ---- OAuth callback ----
    def test_callback_failures_are_a_friendly_html_page(self):
        for query in ("?code=abc&state=unknown", "?error=access_denied", "", "?code=abc"):
            r, raw = self.req("GET", "/callback" + query)
            self.assertEqual((r.status, r.getheader("Content-Type")), (400, "text/html; charset=utf-8"), query)
            self.assertIn(b"/login", raw)
        self.assertFalse(hasattr(trakt, "TOKENS") and trakt.TOKENS.name == "never")

    def test_callback_unexpected_errors_are_html_not_json(self):
        self.patch(trakt, "finish_login", lambda *a: (_ for _ in ()).throw(TimeoutError("slow")))
        with self.quiet():
            r, raw = self.req("GET", "/callback?code=c&state=s")
        self.assertEqual((r.status, r.getheader("Content-Type")), (400, "text/html; charset=utf-8"))
        self.assertIn(b"Try again", raw)

    def test_callback_success_stores_a_private_token_once(self):
        self.patch(trakt, "TOKENS", Path(self.tmp.name) / "tokens.json")
        trakt._pending["s"] = ("verifier", time.time())
        self.patch(trakt, "request", lambda *a, **k: {"access_token": "a", "refresh_token": "r", "created_at": time.time(), "expires_in": 604800})  # Trakt access tokens last 7 days
        r, _ = self.req("GET", "/callback?code=c&state=s")
        self.assertEqual((r.status, r.getheader("Location")), (302, "/"))
        self.assertEqual(trakt.TOKENS.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.req("GET", "/callback?code=c&state=s")[0].status, 400)  # a state is single-use

    def test_failed_login_stores_no_token(self):
        self.patch(trakt, "TOKENS", Path(self.tmp.name) / "tokens.json")
        self.req("GET", "/callback?code=c&state=unknown")
        trakt._pending["s"] = ("verifier", time.time())
        self.patch(trakt, "request", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("slow")))
        with self.quiet():
            r, _ = self.req("GET", "/callback?code=c&state=s")
        self.assertEqual(r.getheader("Content-Type"), "text/html; charset=utf-8")
        self.assertFalse(trakt.TOKENS.exists())

    # ---- Host / Origin on every route ----
    ROUTES = [("GET", "/"), ("GET", "/favicon.ico"), ("GET", "/static/app.js"), ("GET", "/login"), ("GET", "/callback?code=x&state=y"),
              ("GET", "/api/status"), ("GET", "/api/recs"), ("GET", "/api/insights"), ("GET", "/api/search?q=abc"),
              ("POST", "/api/feedback"), ("POST", "/nope")]

    def test_every_route_enforces_host(self):
        body = {"kind": "shows", "id": 10, "action": "like"}
        bad_hosts = ["evil.example:%d", "localhost", "localhost:%d.evil", "127.0.0.1.evil:%d", "[::1]:%d", "", "localhost:1", False]
        for method, path in self.ROUTES:
            for h in bad_hosts:
                host = h % self.port if isinstance(h, str) and "%d" in h else h
                headers = {"Origin": server.ORIGIN, "Content-Type": "application/json"} if method == "POST" else None
                r, raw = self.req(method, path, body if method == "POST" else None, headers, host=host)
                self.assertEqual((r.status, json.loads(raw)), (403, {"error": "bad host"}), (method, path, host))
        self.assertEqual(feedback.get("shows"), {})

    def test_host_is_case_insensitive_and_loopback_ip_works(self):
        self.assertEqual(self.req("GET", "/api/status", host=f"LOCALHOST:{self.port}")[0].status, 200)
        self.assertEqual(self.req("GET", "/api/status", host=f"127.0.0.1:{self.port}")[0].status, 200)

    def test_cross_site_get_never_reaches_the_engine(self):
        def forbidden(*a, **k):
            raise AssertionError("engine reached by a cross-site request")
        for name in ("sync", "recommend", "insights", "search", "load"):
            self.patch(engine, name, forbidden)
        self.patch(trakt, "access_token", forbidden)
        for headers in ({"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}, {"Origin": "null"},
                        {"Origin": "http://evil.example"}, {"Origin": "http://localhost:1"}):
            for path in ("/api/recs?refresh=1", "/api/recs?fresh=1", "/api/insights", "/api/search?q=abc", "/api/status"):
                r, raw = self.req("GET", path, headers=headers)
                self.assertEqual((r.status, json.loads(raw)["error"]), (403, "cross-site request blocked"), (headers, path))

    def test_api_requires_the_x_recom_header(self):
        def forbidden(*a, **k):
            raise AssertionError("engine reached without the X-Recom header")
        for name in ("sync", "recommend", "insights", "search", "load"):
            self.patch(engine, name, forbidden)
        self.patch(trakt, "access_token", forbidden)
        body = {"kind": "shows", "id": 1, "action": "like", "tags": [], "title": "T"}
        for bad in (None, "0", "", "true"):
            hdr = {"X-Recom": bad}  # None omits the header
            for path in ("/api/recs", "/api/insights", "/api/search?q=abc", "/api/status"):
                r, raw = self.req("GET", path, headers=hdr)
                self.assertEqual((r.status, json.loads(raw)["error"]), (403, "missing X-Recom header"), (bad, path))
            r, raw = self.post(body, headers=hdr)
            self.assertEqual((r.status, json.loads(raw)["error"]), (403, "missing X-Recom header"), bad)
        self.assertFalse(feedback.FILE.exists(), "a header-less POST must not write feedback")

    def test_pages_and_static_files_do_not_need_the_header(self):
        for path in ("/", "/static/app.js", "/favicon.svg"):
            self.assertEqual(self.req("GET", path, headers={"X-Recom": None})[0].status, 200, path)
        self.assertEqual(self.req("GET", "/login", headers={"X-Recom": None})[0].status, 302)
        r, _ = self.req("GET", "/callback?code=c&state=unknown", headers={"X-Recom": None})
        self.assertEqual(r.status, 400)  # reaches the handler; trakt.tv redirects here without our header

    def test_every_fetch_to_the_api_sends_the_header(self):
        root = Path(__file__).resolve().parent.parent / "static"
        found = 0
        for name in ("app.js", "index.html"):
            text = (root / name).read_text()
            for m in re.finditer(r"fetch\(\s*[\"']/api/", text):
                depth, i = 1, m.end()
                while depth:  # the call's own parentheses
                    depth += {"(": 1, ")": -1}.get(text[i], 0)
                    i += 1
                found += 1
                self.assertRegex(text[m.start():i], r"X-Recom|API_HEADERS", f"{name}: {text[m.start():m.start() + 70]}")
        self.assertGreaterEqual(found, 7)  # status, recs, insights, search, feedback in app.js; status and recs in index.html

    def test_vibe_inputs_are_capped(self):
        seen = {}
        self.patch(engine, "recommend", lambda kind, **kw: seen.update(kw) or {"rows": [], "profile": {}, "hidden": [], "chips": [],
                                                                                "profile_url": None, "metrics": {}, "vibe": []})
        chips = ",".join(["x" * 500] + [f"c{i}" for i in range(20)])
        status, _ = self.get_json(f"/api/recs?kind=shows&vibe={'v' * 1000}&chips={chips}")
        self.assertEqual(status, 200)
        self.assertEqual(len(seen["vibe_text"]), 200)
        self.assertEqual(len(seen["vibe_chips"]), 10)
        self.assertEqual(seen["vibe_chips"][0], "x" * server.MAX_CHIP)
        self.assertTrue(all(len(c) <= server.MAX_CHIP for c in seen["vibe_chips"]))

    def test_same_origin_requests_pass(self):
        for headers in ({"Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "none"}, {"Origin": server.ORIGIN}, {}):
            self.assertEqual(self.req("GET", "/api/recs", headers=headers)[0].status, 200, headers)

    def test_cross_site_login_is_blocked_but_the_callback_is_not(self):
        self.assertEqual(self.req("GET", "/login", headers={"Sec-Fetch-Site": "cross-site"})[0].status, 403)
        self.assertEqual(self.req("GET", "/login", headers={"Sec-Fetch-Site": "same-origin"})[0].status, 302)
        r, _ = self.req("GET", "/callback?code=c&state=unknown", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status, 400)  # reached the handler (trakt.tv redirects here cross-site); the state check is its guard

    def test_403_responses_carry_security_headers(self):
        for r, _ in (self.req("GET", "/api/recs", host="evil.example"), self.req("GET", "/api/recs", headers={"Sec-Fetch-Site": "cross-site"}),
                     self.post({"kind": "shows", "id": 1, "action": "like"}, origin="http://evil.example")):
            self.assertEqual(r.status, 403)
            self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
            self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
            self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")

    def test_ipv6_loopback_host_is_deliberately_unsupported(self):
        self.assertEqual(self.req("GET", "/api/status", host=f"[::1]:{self.port}")[0].status, 403)

    def test_refresh_bursts_are_coalesced_into_one_resync(self):
        calls = []
        saved = (engine._fetch_user, engine._activity_signature, engine._fetch_catalog, engine._fetch_derived)
        self.addCleanup(lambda: [setattr(engine, n, f) for n, f in zip(("_fetch_user", "_activity_signature", "_fetch_catalog", "_fetch_derived"), saved)])
        engine._fetch_user = lambda *a: calls.append(a) or ([], [], [], [])
        engine._activity_signature = lambda k, t: "sig"
        engine._fetch_catalog = lambda *a: ([], [], [], [], [])
        engine._fetch_derived = lambda *a: ([], [], {})
        engine._cache.clear()
        for _ in range(3):
            engine.sync("shows", force=True)
        self.assertEqual(len(calls), 1)

    # ---- feedback POST ----
    def test_feedback_rejects_bad_origin(self):
        good = {"kind": "shows", "id": 10, "action": "like"}
        for origin in (False, "http://evil.example", "http://localhost:1", "null"):
            r, _ = self.post(good, origin=origin)
            self.assertEqual(r.status, 403, origin)
        r, _ = self.post(good, headers={"Sec-Fetch-Site": "cross-site"})  # right Origin but a cross-site fetch
        self.assertEqual(r.status, 403)
        self.assertEqual(feedback.get("shows"), {})

    def test_feedback_requires_json_content_type(self):
        r, _ = self.post({"kind": "shows", "id": 10, "action": "like"}, headers={"Content-Type": "text/plain"})
        self.assertEqual(r.status, 415)
        self.assertEqual(feedback.get("shows"), {})

    def test_feedback_rejects_bad_bodies(self):
        bad = [b"not json", b"[1,2]", b"null", b"", b'{"kind":"shows","action":"like"}',
               {"kind": "books", "id": 1, "action": "like"}, {"kind": "shows", "id": 1, "action": "explode"},
               {"kind": "shows", "id": "x", "action": "like"}, {"kind": "shows", "id": -5, "action": "like"},
               {"kind": "shows", "id": 0, "action": "like"}, {"kind": "shows", "id": 2**31, "action": "like"},
               {"kind": "shows", "id": 1.5, "action": "like"}, {"kind": "shows", "id": True, "action": "like"},
               b'{"kind":"shows","id":Infinity,"action":"like"}', {"kind": "shows", "id": 1, "action": "like", "tags": "drama"}]
        for body in bad:
            r, raw = self.post(body)
            self.assertEqual((r.status, json.loads(raw)), (400, {"error": "invalid feedback"}), body)
        self.assertEqual(feedback.get("shows"), {})

    def test_feedback_body_length_rules(self):
        self.assertEqual(self.post(b"{}", headers={"Content-Length": "-1"})[0].status, 413)
        self.assertEqual(self.post(b"{}", headers={"Content-Length": "abc"})[0].status, 400)
        self.assertEqual(self.post(b"x" * 9000)[0].status, 413)  # really oversized, not just a header lie
        r, _ = self.post(b"", headers={"Content-Length": "0"})
        self.assertEqual(r.status, 400)

    def test_feedback_length_mismatch_and_stalled_clients_do_not_hang(self):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        s.sendall((f"POST /api/feedback HTTP/1.1\r\nHost: localhost:{self.port}\r\nOrigin: {server.ORIGIN}\r\n"
                   "X-Recom: 1\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{}").encode())
        s.shutdown(socket.SHUT_WR)  # declared 100 bytes, sent 2, then closed
        self.assertIn(b" 400 ", s.recv(4096).split(b"\r\n")[0])
        s.close()
        server.Handler.timeout = 0.1
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        s.sendall((f"POST /api/feedback HTTP/1.1\r\nHost: localhost:{self.port}\r\nOrigin: {server.ORIGIN}\r\n"
                   "X-Recom: 1\r\nContent-Type: application/json\r\nContent-Length: 50\r\n\r\n").encode())
        started = time.time()
        with self.quiet():
            s.recv(4096)  # the server gives up on the stalled body instead of pinning a thread
        self.assertLess(time.time() - started, 3)
        s.close()

    def test_feedback_good_body_is_stored_and_changes_recs(self):
        before = self.get_json("/api/recs")[1]
        r, raw = self.post({"kind": "shows", "id": 10, "action": "dislike", "tags": ["drama"], "title": "Fresh Drama"})
        self.assertEqual((r.status, json.loads(raw)), (200, {"ok": True}))
        self.assertEqual(feedback.get("shows")["10"]["action"], "dislike")
        after = self.get_json("/api/recs")[1]  # the memoized result must be invalidated by the write
        self.assertEqual(after["hidden"][0]["id"], 10)
        self.assertNotEqual(before["hidden"], after["hidden"])
        self.assertEqual(self.post({"kind": "shows", "id": 10, "action": "clear"})[0].status, 200)
        self.assertEqual(feedback.get("shows"), {})

    def test_feedback_movies_kind(self):
        self.assertEqual(self.post({"kind": "movies", "id": 7, "action": "like"})[0].status, 200)
        self.assertEqual(feedback.get("movies")["7"]["action"], "like")
        self.assertEqual(feedback.get("shows"), {})

    def test_feedback_truncates_tags_and_title(self):
        self.post({"kind": "shows", "id": 5, "action": "like", "tags": ["t" * 100] * 60, "title": "T" * 1000})
        rec = feedback.get("shows")["5"]
        self.assertEqual(len(rec["tags"]), 30)
        self.assertTrue(all(len(t) == 40 for t in rec["tags"]))
        self.assertEqual(len(rec["title"]), 200)

    def test_feedback_cap_is_a_distinct_409_and_still_allows_updates_and_clears(self):
        self.patch(feedback, "MAX_PER_KIND", 3)
        for i in (1, 2, 3):
            self.assertEqual(self.post({"kind": "shows", "id": i, "action": "like"})[0].status, 200)
        r, raw = self.post({"kind": "shows", "id": 4, "action": "like"})
        self.assertEqual(r.status, 409)
        self.assertNotEqual(json.loads(raw)["error"], "invalid feedback")
        self.assertNotIn("4", feedback.get("shows"))
        self.assertEqual(self.post({"kind": "shows", "id": 2, "action": "dislike"})[0].status, 200)  # update at the cap
        self.assertEqual(self.post({"kind": "movies", "id": 4, "action": "like"})[0].status, 200)     # caps are per kind
        self.assertEqual(self.post({"kind": "shows", "id": 1, "action": "clear"})[0].status, 200)     # clear at the cap
        self.assertEqual(self.post({"kind": "shows", "id": 4, "action": "like"})[0].status, 200)

    def test_feedback_store_failures_are_500_not_400_without_leaking_internals(self):
        feedback.FILE.write_text("{broken")
        with self.quiet():
            r, raw = self.post({"kind": "shows", "id": 1, "action": "like"})
        body = json.loads(raw)
        self.assertEqual(r.status, 500)
        self.assertIn("feedback.json is unreadable", body["error"])
        self.assertIn("Restore a backup", body["error"])
        for leak in (self.tmp.name, "/Users", "Traceback", "line 1", "Expecting"):
            self.assertNotIn(leak, raw.decode())
        self.assertEqual(feedback.FILE.read_text(), "{broken", "a corrupt file is never overwritten")
        feedback.FILE.unlink()
        self.patch(feedback, "write_private", lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device", str(feedback.FILE))))
        with self.quiet():
            r, raw = self.post({"kind": "shows", "id": 1, "action": "like"})
        self.assertEqual((r.status, json.loads(raw)), (500, {"error": "internal error"}))
        self.assertNotIn(self.tmp.name, raw.decode())

    def test_reads_survive_a_corrupt_feedback_file_while_writes_fail_loudly(self):
        feedback.FILE.write_text("{broken")
        with self.quiet():
            for path in ("/api/recs", "/api/insights", "/api/search?q=abc"):
                if path.startswith("/api/search"):
                    trakt.request = lambda *a, **k: []
                status, body = self.get_json(path)
                self.assertEqual(status, 200, path)
            _, recs = self.get_json("/api/recs")
            self.assertIn("feedback_error", recs["metrics"])
            self.assertIn("not valid JSON", recs["metrics"]["feedback_error"])
            self.assertEqual(self.post({"kind": "shows", "id": 1, "action": "like"})[0].status, 500)
        self.assertEqual(feedback.FILE.read_text(), "{broken")

    def test_unknown_post_path_is_404(self):
        self.assertEqual(self.req("POST", "/api/other", b"{}", {"Origin": server.ORIGIN})[0].status, 404)

    # ---- response headers and compression ----
    def test_gzip_applied_above_1kb_only(self):
        r, raw = self.req("GET", "/api/recs", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(r.getheader("Content-Encoding"), "gzip")
        self.assertIn("rows", json.loads(gzip.decompress(raw)))
        self.assertEqual(r.getheader("Vary"), "Accept-Encoding")
        r, raw = self.req("GET", "/api/status", headers={"Accept-Encoding": "gzip"})  # tiny body
        self.assertIsNone(r.getheader("Content-Encoding"))
        self.assertEqual(json.loads(raw), {"loggedIn": True})

    def test_gzip_respects_the_client(self):
        r, raw = self.req("GET", "/api/recs")
        self.assertIsNone(r.getheader("Content-Encoding"))
        json.loads(raw)
        for header in ("gzip;q=0", "identity", "deflate, gzip ; q=0.0"):
            self.assertIsNone(self.req("GET", "/api/recs", headers={"Accept-Encoding": header})[0].getheader("Content-Encoding"), header)
        r, _ = self.req("GET", "/api/recs", headers={"Accept-Encoding": "br, gzip;q=0.5"})
        self.assertEqual(r.getheader("Content-Encoding"), "gzip")

    def test_security_headers_on_every_response(self):
        for path in ("/", "/api/status", "/nothing"):
            r, _ = self.req("GET", path)
            self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff", path)
            self.assertEqual(r.getheader("X-Frame-Options"), "DENY", path)
            self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer", path)

    # ---- process wiring ----
    def test_refresh_delay_backoff(self):
        p = engine.POLL_SECONDS
        self.assertEqual([server.refresh_delay(n) for n in (0, 1, 2, 4, 9)], [p, 2 * p, 4 * p, 600, 600])  # 16x of 60 s would be 960 s: the 10 minute cap wins
        self.assertTrue(all(server.refresh_delay(n) <= 600 for n in range(50)))

    def test_refresher_swallows_not_logged_in_and_backs_off_on_other_errors(self):
        errors = iter([trakt.NotLoggedIn("x"), RuntimeError("boom"), RuntimeError("boom")])
        sleeps = []

        def sync(kind):
            raise next(errors)

        def sleep(s):
            sleeps.append(s)
            if len(sleeps) == 3:
                raise StopIteration

        self.patch(engine, "sync", sync)
        self.patch(server.time, "sleep", sleep)
        with self.assertRaises(StopIteration):
            server.refresher("shows")
        p = engine.POLL_SECONDS
        self.assertEqual(sleeps, [p, 2 * p, 4 * p])  # not-logged-in keeps the normal cadence


if __name__ == "__main__":
    unittest.main()
