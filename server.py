"""Local web server: static UI plus JSON API on http://localhost:5173.

    python3 server.py
"""
import base64
import gzip
import hashlib
import json
import re
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import engine
import feedback
import trakt

PORT = 5173
ORIGIN = f"http://localhost:{PORT}"
STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".txt": "text/plain; charset=utf-8"}
LONG_CACHE = (".woff2",)  # fonts never change; alpine.min.js is pinned
LONG_CACHE_FILES = ("alpine.min.js",)
MAX_BODY = 8192
MAX_CHIP = 40
LOGIN_FAILED = (b"<!doctype html><meta charset=utf-8><title>Login failed</title>"
                b"<p>Login failed or expired. <a href=/login>Try again</a></p>")


class BadParam(ValueError):
    """A client-side mistake in a query parameter or request body (HTTP 400)."""


def csp(html):
    """Content-Security-Policy for the page; inline scripts are allowed by hash, computed from the current file.
    Accepted risk (documented, not fixed): 'unsafe-eval' is required by the standard Alpine build and style-src
    'unsafe-inline' by the :style bindings, so the policy is weak against injected HTML. The mitigation is that Trakt
    text is only rendered with x-text and hrefs are built from fixed https://trakt.tv prefixes; keep x-html out of
    templates, and consider Alpine's CSP build later."""
    hashes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(m.encode()).digest()).decode() + "'"
                      for m in re.findall(r"<script>(.*?)</script>", html, re.S))
    return ("default-src 'self'; img-src 'self' https://*.trakt.tv data:; "
            f"script-src 'self' 'unsafe-eval' {hashes}; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
            "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'")


def refresh_delay(failures):
    """Seconds the refresher waits before its next poll: normal cadence, doubling per failure up to 16x and 10 minutes."""
    if not failures:
        return engine.POLL_SECONDS
    return min(engine.POLL_SECONDS * 2 ** min(failures, 4), 600)


def local_hosts():
    return {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}


def local_origins():
    return {f"http://{h}" for h in local_hosts()}


def accepts_gzip(header):
    for token in header.split(","):
        name, _, rest = token.strip().partition(";")
        if name.strip().lower() in ("gzip", "x-gzip", "*"):
            q = re.search(r"q\s*=\s*([\d.]+)", rest)
            try:
                if q and float(q.group(1)) == 0:
                    continue
            except ValueError:
                continue
            return True
    return False


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # an idle or stalled client cannot pin a thread

    def log_message(self, *args):
        pass

    # -- responses --
    def send(self, status, body, ctype, headers=()):
        if len(body) > 1024 and accepts_gzip(self.headers.get("Accept-Encoding", "")):
            body = gzip.compress(body, 5)
            headers = (*headers, ("Content-Encoding", "gzip"))
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            if not any(k.lower() == "cache-control" for k, _ in headers):
                self.send_header("Cache-Control", "no-store" if ctype.startswith("application/json") else "no-cache")
            self.send_header("Vary", "Accept-Encoding")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client gave up (aborted fetch); nothing to report

    def json(self, status, obj, headers=()):
        self.send(status, json.dumps(obj, separators=(",", ":")).encode(), "application/json", headers)

    def redirect(self, url):
        self.send(302, b"", "text/plain", (("Location", url),))

    def host_ok(self):
        """Rejects DNS-rebinding: only our own host names may talk to us."""
        if self.headers.get("Host", "").lower() in local_hosts():
            return True
        self.json(403, {"error": "bad host"})
        return False

    def api_origin_ok(self):
        """Cross-site pages must not read or trigger the API."""
        site = self.headers.get("Sec-Fetch-Site")
        origin = self.headers.get("Origin")
        if (site and site not in ("same-origin", "none")) or (origin and origin not in local_origins()):
            self.json(403, {"error": "cross-site request blocked"})
            return False
        return True

    def api_header_ok(self):
        """Every /api/* request must carry X-Recom: 1. Our own pages add it to each fetch; a page on another site cannot
        send a custom header without a CORS preflight, which this server never answers."""
        if self.headers.get("X-Recom") == "1":
            return True
        self.json(403, {"error": "missing X-Recom header"})
        return False

    def fail(self, e):
        """Map an exception to a response without leaking internals."""
        if isinstance(e, trakt.NotLoggedIn) or (isinstance(e, urllib.error.HTTPError) and e.code == 401):
            return self.json(401, {"error": "login"})  # includes a token Trakt revoked before it expired
        if isinstance(e, BadParam):
            return self.json(400, {"error": str(e)})
        if isinstance(e, feedback.SchemaError):  # only reachable on writes: reads degrade instead
            traceback.print_exception(e, file=sys.stderr)
            return self.json(500, {"error": "feedback.json is unreadable, so feedback was not saved. Restore a backup (bin/recom backup keeps copies)."})
        if isinstance(e, trakt.TransientError):
            return self.json(503, {"error": "Trakt unreachable"})
        if isinstance(e, urllib.error.HTTPError):
            if e.code == 429:
                try:
                    wait = str(max(1, min(int(float(e.headers.get("Retry-After", 5))), 60)))
                except (TypeError, ValueError):
                    wait = "5"
                return self.json(429, {"error": "Trakt rate limit, try again shortly"}, (("Retry-After", wait),))
            return self.json(502, {"error": f"Trakt returned {e.code}"})
        if isinstance(e, urllib.error.URLError):
            return self.json(503, {"error": "Trakt unreachable"})
        traceback.print_exception(e, file=sys.stderr)
        if isinstance(e, FileNotFoundError) and Path(str(e.filename or "")).name == ".env":
            return self.json(500, {"error": "server not configured"})
        return self.json(500, {"error": "internal error"})

    # -- routes --
    def do_GET(self):
        if not self.host_ok():
            return
        url = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
        if url.path.startswith("/api/") and not (self.api_origin_ok() and self.api_header_ok()):
            return
        try:
            if url.path == "/":
                return self.static("index.html")
            if url.path.startswith("/static/"):
                return self.static(url.path[len("/static/"):])
            if url.path in ("/favicon.ico", "/favicon.svg"):
                return self.static("favicon.svg")
            if url.path == "/api/search":
                term = q.get("q", "").strip()[:60]
                halflife = self.halflife(q)
                return self.json(200, {"results": engine.search(term, halflife) if len(term) >= 2 else []})
            if url.path == "/login":
                if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
                    return self.json(403, {"error": "cross-site request blocked"})  # a page must not flood OAuth state
                return self.redirect(trakt.login_url())
            if url.path == "/callback":
                return self.callback(q)
            if url.path == "/api/status":
                try:
                    trakt.access_token()
                    return self.json(200, {"loggedIn": True})
                except trakt.NotLoggedIn:
                    return self.json(200, {"loggedIn": False})
                except trakt.TransientError:  # a network blip is not a logout
                    return self.json(200, {"loggedIn": True, "transient": True})
            if url.path == "/api/recs":
                return self.recs(q)
            if url.path == "/api/insights":
                kind, halflife = self.params(q)
                return self.json(200, engine.insights(kind, halflife))
        except Exception as e:
            return self.fail(e)
        self.send(404, b"Not found", "text/plain")

    def callback(self, q):
        try:
            if "code" not in q:
                raise trakt.NotLoggedIn("login cancelled")
            trakt.finish_login(q["code"], q.get("state", ""))
        except Exception as e:  # a browser navigation: always answer with the styled page, never raw JSON
            if not isinstance(e, (trakt.NotLoggedIn, urllib.error.URLError)):
                traceback.print_exception(e, file=sys.stderr)
            return self.send(400, LOGIN_FAILED, "text/html; charset=utf-8")
        return self.redirect("/")

    def do_POST(self):
        if not self.host_ok():
            return
        if self.path != "/api/feedback":
            return self.send(404, b"Not found", "text/plain")
        if self.headers.get("Origin") not in local_origins():  # blocks cross-site requests to localhost
            return self.json(403, {"error": "bad origin"})
        if not (self.api_origin_ok() and self.api_header_ok()):
            return
        if self.headers.get_content_type() != "application/json":  # also forces a CORS preflight cross-origin
            return self.json(415, {"error": "content type must be application/json"})
        try:
            n = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self.json(400, {"error": "invalid feedback"})
        if n < 0 or n > MAX_BODY:
            return self.json(413, {"error": "body too large"})
        try:
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                raise ValueError("body")
            kind, action = body["kind"], body["action"]
            if kind not in engine.KINDS or (action != "clear" and action not in feedback.ACTIONS):
                raise ValueError("kind or action")
            tid = body["id"]
            if isinstance(tid, bool) or not isinstance(tid, (int, float)) or tid != int(tid) or not 0 < int(tid) < 2**31:
                raise ValueError("id")
            raw_tags = body.get("tags", [])
            if not isinstance(raw_tags, list):
                raise ValueError("tags")
            tags = [str(t)[:40] for t in raw_tags][:30]
            title = str(body.get("title", ""))[:200]
        except (KeyError, ValueError, TypeError, OverflowError):  # parsing and validation only: store errors are not 400s
            return self.json(400, {"error": "invalid feedback"})
        except Exception as e:  # e.g. the client stalled mid-body
            return self.fail(e)
        try:
            feedback.record(kind, int(tid), action, tags, title)
        except feedback.CapExceeded:
            return self.json(409, {"error": "feedback limit reached; clear some entries first"})
        except Exception as e:  # corrupt feedback.json, disk full, permissions
            return self.fail(e)
        return self.json(200, {"ok": True})

    def halflife(self, q):
        try:
            return min(max(int(q.get("halflife", 365)), 7), 36500)
        except ValueError:
            raise BadParam("halflife must be a number of days")

    def params(self, q):
        kind = q.get("kind", "shows")
        if kind not in engine.KINDS:
            raise BadParam("kind must be shows or movies")
        return kind, self.halflife(q)

    def recs(self, q):  # inputs are capped: vibe text 200 characters, 10 chips of at most MAX_CHIP characters each
        kind, halflife = self.params(q)
        result = engine.recommend(
            kind,
            halflife_days=halflife,
            vibe_text=q.get("vibe", "")[:200],
            vibe_chips=[c[:MAX_CHIP] for c in q.get("chips", "").split(",") if c][:10],
            refresh=q.get("refresh") == "1",
            fresh=q.get("fresh") == "1",
        )
        self.json(200, result)

    def static(self, name):
        path = STATIC / name
        if not re.fullmatch(r"[\w][\w.-]*", name) or path.suffix not in TYPES or not path.is_file():
            return self.send(404, b"Not found", "text/plain")
        data = path.read_bytes()
        etag = '"' + hashlib.sha256(data).hexdigest()[:16] + '"'
        long = path.suffix in LONG_CACHE or name in LONG_CACHE_FILES
        headers = [("ETag", etag), ("Cache-Control", "max-age=86400, must-revalidate" if long else "no-cache")]
        if path.suffix == ".html":
            headers.append(("Content-Security-Policy", csp(data.decode())))
        if self.headers.get("If-None-Match") == etag:
            return self.send(304, b"", TYPES[path.suffix], headers)
        self.send(200, data, TYPES[path.suffix], headers)


def refresher(kind):
    """Keep one kind fresh: check Trakt's activity watermark every POLL_SECONDS and
    refetch only what is stale, so page requests never wait on the network."""
    failures = 0
    while True:
        try:
            engine.sync(kind)
            failures = 0
        except trakt.NotLoggedIn:
            pass  # not logged in yet; keep the normal cadence so login is noticed quickly
        except Exception:
            failures += 1  # Trakt unreachable or failing: back off; the UI reports it on demand
        time.sleep(refresh_delay(failures))


def warm_up():
    for kind in engine.KINDS:
        threading.Thread(target=refresher, args=(kind,), daemon=True).start()


if __name__ == "__main__":
    warm_up()
    print(f"Recom running at {ORIGIN}")
    ThreadingHTTPServer(("localhost", PORT), Handler).serve_forever()
