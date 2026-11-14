"""Local feedback store (feedback.json). Never writes to the Trakt account.

File shape (schema version 1): {"version": 1, "<kind>": {"<trakt id>": {"action", "tags", "title", "at"}}}.

Schema policy. This file is the only data Recom cannot rebuild, so it is never discarded or silently rewritten:
  * A file without a "version" key is the original shape and counts as version 1. Unknown top-level keys are kept.
  * SCHEMA_VERSION is bumped only with a function in MIGRATIONS ({from_version: fn(data) -> data}); migrations
    run in order, in memory, on every read. Before the first write after a migration the old file is copied to
    feedback.json.v<old>.bak (mode 0600), so a migration can always be undone by hand.
  * A corrupt file, a non-object file, a bad version, or a version newer than this code raises SchemaError and
    nothing is written: the user restores a backup (bin/recom backup) instead of losing entries.
  * A change that cannot be expressed as a migration is a release blocker. Record the change in CHANGELOG.md.
"""
import json
import os
import threading
import time
from pathlib import Path

FILE = Path(__file__).parent / "feedback.json"
ACTIONS = {"like", "dislike", "seen"}
SCHEMA_VERSION = 1
MIGRATIONS = {}  # {from_version: function(data) -> data}; empty while version 1 is the only shape
MAX_PER_KIND = 5000
_lock = threading.Lock()


class SchemaError(Exception):
    """feedback.json is corrupt or from a newer Recom. Never overwritten: restore a backup or upgrade."""


class CapExceeded(Exception):
    """The per-kind feedback cap is reached; a server-side limit, not a bad request."""


def write_private(path, text):
    """Write a secret file atomically: a fresh 0600 temp file (never a pre-existing or linked one), then rename."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


VERSION = 0  # bumped on every write; lets engine invalidate memoized results


def _load():
    """(data migrated to SCHEMA_VERSION, version found on disk). Raises SchemaError instead of guessing."""
    if not FILE.exists():
        return {"version": SCHEMA_VERSION}, SCHEMA_VERSION
    try:
        data = json.loads(FILE.read_text())
    except ValueError as e:
        raise SchemaError(f"feedback.json is not valid JSON ({e}); restore a backup") from e
    if not isinstance(data, dict):
        raise SchemaError("feedback.json is not a JSON object; restore a backup")
    found = data.get("version", 1)
    if isinstance(found, bool) or not isinstance(found, int) or found < 1:
        raise SchemaError(f"feedback.json has an invalid version {found!r}")
    if found > SCHEMA_VERSION:
        raise SchemaError(f"feedback.json is version {found}, this Recom understands up to {SCHEMA_VERSION}; upgrade Recom")
    for kind in ("shows", "movies"):
        bucket = data.get(kind, {})
        if not isinstance(bucket, dict):
            raise SchemaError("feedback.json has a malformed kind section; restore a backup")
        for tid, f in bucket.items():  # a hand-edited entry must fail here, not as a 500 deep inside the engine
            if not (isinstance(f, dict) and f.get("action") in ACTIONS and isinstance(f.get("tags"), list)
                    and isinstance(f.get("title"), str) and isinstance(f.get("at"), (int, float))
                    and not isinstance(f.get("at"), bool) and str(tid).isdigit()):
                raise SchemaError(f"feedback.json has a malformed entry {kind}/{tid}; restore a backup")
    v = found
    while v < SCHEMA_VERSION:
        if v not in MIGRATIONS:
            raise SchemaError(f"no migration from feedback version {v}")
        data = MIGRATIONS[v](data)
        v += 1
    data["version"] = SCHEMA_VERSION
    return data, found


def signature():
    """Changes whenever feedback changes, including hand edits and restored backups: memo key for the engine."""
    try:
        st = FILE.stat()
        return (VERSION, st.st_mtime_ns, st.st_size)
    except OSError:
        return (VERSION, 0, 0)


def get(kind):
    """{trakt id (str): {action, tags, title, at}} for one kind."""
    with _lock:
        return dict(_load()[0].get(kind, {}))


def record(kind, tid, action, tags=(), title=""):
    """Store an action for a title; action 'clear' removes it."""
    if action != "clear" and action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    global VERSION
    with _lock:
        data, found = _load()
        bucket = data.setdefault(kind, {})
        if action == "clear":
            bucket.pop(str(tid), None)
        else:
            if str(tid) not in bucket and len(bucket) >= MAX_PER_KIND:
                raise CapExceeded("too many feedback entries")
            bucket[str(tid)] = {"action": action, "tags": list(tags), "title": title, "at": time.time()}
        if found < SCHEMA_VERSION:  # first write after a migration: keep the old file, backup first
            write_private(FILE.with_name(f"{FILE.name}.v{found}.bak"), FILE.read_text())
        write_private(FILE, json.dumps(data, indent=1))
        VERSION += 1
