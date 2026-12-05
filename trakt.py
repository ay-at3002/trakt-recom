"""Trakt API client: HTTP calls, pagination, and OAuth PKCE (no client secret)."""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import urllib.request
from pathlib import Path

from feedback import write_private

HERE = Path(__file__).parent
try:
    VERSION = (HERE / "VERSION").read_text().strip()
except OSError:
    VERSION = "0.0.0"
    print("WARNING: VERSION file missing or unreadable; User-Agent will say 0.0.0", file=__import__("sys").stderr)
API = "https://api.trakt.tv"
REDIRECT_URI = "http://localhost:5173/callback"  # must match the app's Settings on trakt.tv
TOKENS = HERE / "tokens.json"

_pending = {}  # oauth state -> (PKCE verifier, created at)
PENDING_TTL, PENDING_MAX = 600, 20
_token_lock = threading.Lock()  # refresh tokens are single-use
_pending_lock = threading.Lock()
_sleep = time.sleep  # seam: tests replace this, not the global time.sleep
RETRY_AFTER_CAP = 5  # never hold a sync lock longer than this on a 429
REFRESH_TIMEOUT = 10


class NotLoggedIn(Exception):
    pass


class TransientError(Exception):
    """Trakt unreachable or failing while refreshing the token; not a logout."""


def client_id():
    for line in (HERE / ".env").read_text().splitlines():
        if line.startswith("TRAKT_CLIENT_ID="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("TRAKT_CLIENT_ID missing from .env")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: urllib would re-send the Authorization and trakt-api-key headers to the new location.
    The API does not redirect in normal use, so a 3xx surfaces as an HTTPError."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def call(path, body=None, token=None, timeout=30):
    """Return (response headers, parsed JSON)."""
    headers = {
        "Content-Type": "application/json",
        "trakt-api-version": "2",
        "trakt-api-key": client_id(),
        "User-Agent": f"trakt-recom/{VERSION}",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, headers=headers)
    for attempt in (0, 1):
        try:
            with _opener.open(req, timeout=timeout) as resp:
                return resp.headers, json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt:
                raise
            try:
                wait = float(e.headers.get("Retry-After", 1))
            except (TypeError, ValueError):
                wait = 1.0
            _sleep(min(max(wait, 0), RETRY_AFTER_CAP))


def request(path, body=None, token=None, timeout=30):
    return call(path, body, token, timeout)[1]


def paged(path, token, limit=250):
    """Fetch every page of a paginated endpoint."""
    sep = "&" if "?" in path else "?"
    url = lambda p: f"{path}{sep}limit={limit}&page={p}"
    headers, first = call(url(1), token=token)
    pages = int(headers.get("X-Pagination-Page-Count", 1))
    if pages == 1:
        return first
    with ThreadPoolExecutor(min(pages - 1, 6)) as ex:  # remaining pages in parallel
        rest = list(ex.map(lambda p: call(url(p), token=token)[1], range(2, pages + 1)))
    return first + [row for page in rest for row in page]


# ---- OAuth PKCE ----------------------------------------------------------

def login_url():
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    now = time.time()
    with _pending_lock:
        for s in [s for s, (_, at) in _pending.items() if now - at > PENDING_TTL]:
            del _pending[s]
        while len(_pending) >= PENDING_MAX:
            del _pending[min(_pending, key=lambda s: _pending[s][1])]
        _pending[state] = (verifier, now)
    return "https://trakt.tv/oauth/authorize?" + urllib.parse.urlencode({
        "response_type": "code",
        "client_id": client_id(),
        "redirect_uri": REDIRECT_URI,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })


def finish_login(code, state):
    with _pending_lock:
        entry = _pending.pop(state, None)
    if entry is None or time.time() - entry[1] > PENDING_TTL:
        raise NotLoggedIn("unknown OAuth state")
    verifier = entry[0]
    tok = request("/oauth/token", {
        "code": code,
        "client_id": client_id(),
        "redirect_uri": REDIRECT_URI,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
    }, timeout=REFRESH_TIMEOUT)
    with _token_lock:
        _save(tok)


def _save(tok):
    write_private(TOKENS, json.dumps(tok))


def _read_tokens():
    if not TOKENS.exists():
        raise NotLoggedIn("no tokens.json")
    try:
        tok = json.loads(TOKENS.read_text())
        tok["created_at"], tok["expires_in"], tok["refresh_token"], tok["access_token"]
        return tok
    except (ValueError, KeyError, TypeError):
        raise NotLoggedIn("tokens.json unreadable")


def access_token():
    """Return a valid access token, refreshing when near expiry."""
    with _token_lock:  # re-read inside the lock: another thread may have just refreshed
        tok = _read_tokens()
        if time.time() > tok["created_at"] + tok["expires_in"] - 3600:
            try:
                tok = request("/oauth/token", {
                    "refresh_token": tok["refresh_token"],
                    "client_id": client_id(),
                    "redirect_uri": REDIRECT_URI,
                    "grant_type": "refresh_token",
                }, timeout=REFRESH_TIMEOUT)  # short: this runs under the lock that /api/status also takes
            except urllib.error.HTTPError as e:
                if e.code in (400, 401):
                    raise NotLoggedIn(f"token refresh rejected: {e.code}")
                raise TransientError(f"token refresh failed: HTTP {e.code}")
            except (OSError, ValueError) as e:  # URLError, timeout, bad JSON
                raise TransientError(f"token refresh failed: {e}")
            _save(tok)
        return tok["access_token"]
