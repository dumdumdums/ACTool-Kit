"""The base ACE library: every stock file of ACE-World-16PY and its patches, shipped
with the toolkit, read-only. No Qt here.

Each entry is a whole file exactly as the repo
has it - a weenie, a recipe with its cook book rows, a landblock's instances, a
treasure table, a quest, an event, a spell, an encounter, a house portal, a misc
table, an EmoteScript - so a panel can show it and the user can copy it, byte for
byte, into a project folder.

**Where the work happens.** Opening costs one SQLite connection (no file is read
whole). `list` and `search` read the small entry table only, never a text. `data` and
`text` decode one compressed chunk (about 256KB of SQL, under a millisecond) and keep
the last few chunks per thread, so walking a folder's worth of entries in path order
decodes each chunk once. A panel's bulk work (every weenie's text) still belongs on
its worker, as with any reader.

**Threads.** SQLite connections are not shared between threads: each thread that asks
gets its own read-only connection, kept by `threading.get_ident()` (a
`threading.local` on a QThread leaked handles once; CLAUDE.md, Traps) with the thread
it belongs to, since an ended thread's ident is soon given to a new one; those of
threads that have ended are closed whenever a new one is made.

**Letting go of a file.** Windows will not remove a file another handle has open, and a
Base ACE update removes the library it replaces. So a Library closes every connection
it has when it is itself let go (`__del__`: an sqlite3 connection sits in a reference
cycle with its own statement cache, so without this it stayed open until the garbage
collector happened by, and the file with it), and `choose` lets go of the shared
Library when another library is put in use, closing at once its connections of this
thread and of threads that have ended. A connection of another thread still running
stays open for it, as does a Library someone still holds (`held` says whether any live
Library has a file open); `core/baseupdate.py` removes such a file at the next update or
the next start.

**Missing.** A toolkit without the file starts as before: `status()` says plainly
that the library is missing and how to rebuild it, `open()` raises `Missing` with the
same words, and nothing here runs at import. `ACTK_BASELIB` replaces the path of the
library that shipped.

**An updated library.** GitHub ▸ "Check for Base ACE updates…" (`core/baseupdate.py`)
builds a newer library into the toolkit's data folder and, once it reads, `choose`s it:
from then on `path()` names it and `open()` opens it, while the shipped file is never
written. `choose(None)` puts the shipped one back. Which one is chosen is kept by
`core/baseupdate.py` (this module has no Qt, so no settings) and chosen again as the
program starts.
"""
import os
import sqlite3
import threading
import weakref
from collections import OrderedDict
import lzma
import pathlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, "core", "data", "base ace library.db")
ENV = "ACTK_BASELIB"
FORMAT = 1
CACHED = 4                  # decoded chunks kept per thread


class Missing(Exception):
    """The library file is not there, or is not one this toolkit reads."""


_chosen = None              # an updated library in use (core/baseupdate.py), else None
_alive = weakref.WeakSet()  # every Library not yet let go, for held()


def shipped():
    """The library that shipped with the toolkit (or the one ACTK_BASELIB names)."""
    return os.environ.get(ENV) or DEFAULT


def path():
    """The library in use: an updated one chosen, while its file is there; else the shipped."""
    return _chosen if _chosen and os.path.isfile(_chosen) else shipped()


def chosen():
    """The updated library chosen, or None while the shipped one is in use."""
    return _chosen if _chosen and os.path.isfile(_chosen) else None


def choose(file):
    """Use the library `file` from now on (None: the shipped one). `open()` opens it at its
    next call. The shared Library of another file is let go: its connections of this
    thread and of ended threads are closed now; one still held elsewhere stays open for
    whoever holds it."""
    global _chosen, _shared
    _chosen = os.path.abspath(file) if file else None
    with _shared_lock:
        old = _shared if _shared is not None and _shared.file != path() else None
        if old is not None:
            _shared = None
    if old is not None:
        old.let_go()


def held(file):
    """Whether a Library not yet let go has a connection to `file` open."""
    want = os.path.normcase(os.path.abspath(file))
    return any(lib._conns and os.path.normcase(os.path.abspath(lib.file)) == want
               for lib in list(_alive))


def _missing_text(p):
    return (f"The Base ACE library is missing ({p}). Stock content cannot be shown "
            f"until it is rebuilt with tools/build base library.py.")


class Library:
    def __init__(self, file):
        self.file = file
        if not os.path.isfile(file):
            raise Missing(_missing_text(file))
        self._lock = threading.Lock()
        self._conns = {}
        self._chunks = {}
        _alive.add(self)
        db = self._db()
        try:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            kinds = db.execute("SELECT id, kind, label, numeric, count FROM kind "
                               "ORDER BY id").fetchall()
        except sqlite3.DatabaseError as exc:
            raise Missing(f"The Base ACE library ({file}) cannot be read: {exc}") from None
        if version != FORMAT:
            raise Missing(f"The Base ACE library ({file}) is format {version}; this "
                          f"toolkit reads format {FORMAT}. Rebuild it.")
        self._kinds = [(k, label, n) for _, k, label, _, n in kinds]
        self._ids = {k: i for i, k, _, _, _ in kinds}
        self._numeric = {k for _, k, _, num, _ in kinds if num}

    # connections, one a thread
    def _db(self):
        ident = threading.get_ident()
        me = threading.current_thread()
        held = self._conns.get(ident)
        if held is not None and held[0] is me:
            return held[1]
        uri = pathlib.Path(self.file).resolve().as_uri() + "?mode=ro&immutable=1"
        # each connection is only ever used by the thread that made it; another thread
        # may close it once that thread has ended, hence check_same_thread off
        db = sqlite3.connect(uri, uri=True, check_same_thread=False)
        with self._lock:
            alive = set(threading.enumerate())
            for old in [i for i, (t, _) in self._conns.items() if t not in alive or i == ident]:
                self._conns.pop(old)[1].close()
                self._chunks.pop(old, None)
            self._conns[ident] = (me, db)
        return db

    def close(self):
        """Close this thread's connection (others close as their threads end)."""
        with self._lock:
            held = self._conns.pop(threading.get_ident(), None)
            self._chunks.pop(threading.get_ident(), None)
        if held is not None:
            held[1].close()

    def let_go(self):
        """Close the connections of this thread and of threads that have ended; one of a
        thread still running is left to it."""
        ident = threading.get_ident()
        with self._lock:
            alive = set(threading.enumerate())
            gone = [i for i, (t, _) in self._conns.items() if t not in alive or i == ident]
            dbs = [self._conns.pop(i)[1] for i in gone]
            for i in gone:
                self._chunks.pop(i, None)
        for db in dbs:
            db.close()

    def __del__(self):
        # every connection, whichever thread made it: nothing can use them now
        for _t, db in list(getattr(self, "_conns", {}).values()):
            try:
                db.close()
            except Exception:  # noqa: BLE001 - closing at the end, nothing to say
                pass

    def _key(self, kind, key):
        """(the kind's id, the key as stored): a number kind takes "0x01AB" or "427"."""
        if kind in self._numeric and isinstance(key, str):
            try:
                key = int(key, 0)
            except ValueError:
                pass
        return self._ids.get(kind), key

    # what is in it
    def kinds(self):
        """[(kind, what it is in words, how many entries)] in the library's order."""
        return list(self._kinds)

    def has_kind(self, kind):
        """Whether the library has this kind at all (one built before a kind was
        added has not), with something in it."""
        return any(k == kind and n for k, _label, n in self._kinds)

    def list(self, kind):
        """[(key, name)] of one kind, by key; no text is read."""
        return self._db().execute("SELECT key, name FROM entry WHERE kind = ? ORDER BY key",
                                  (self._ids.get(kind),)).fetchall()

    def highest(self, kind):
        """The largest key of a number kind (the highest WCID of "weenies"), or None
        when the kind is empty or not a number kind. One query, no text read."""
        if kind not in self._numeric:
            return None
        got = self._db().execute("SELECT MAX(key) FROM entry WHERE kind = ?",
                                 (self._ids.get(kind),)).fetchone()
        return got[0] if got else None

    def rows(self, kind):
        """[(key, name, detail, rows)]: rows is a landblock's instances, a table's rows."""
        return self._db().execute("SELECT key, name, detail, rows FROM entry WHERE kind = ? "
                                  "ORDER BY key", (self._ids.get(kind),)).fetchall()

    def has(self, kind, key):
        return self._db().execute("SELECT 1 FROM entry WHERE kind = ? AND key = ?",
                                  self._key(kind, key)).fetchone() is not None

    def search(self, kind, words, limit=0):
        """[(key, name)] whose name, detail or key holds every word (case ignored)."""
        sql, args = "SELECT key, name FROM entry WHERE kind = ?", [self._ids.get(kind)]
        for w in str(words).split():
            sql += " AND (name LIKE ? ESCAPE '\\' OR detail LIKE ? ESCAPE '\\' OR " \
                   "CAST(key AS TEXT) LIKE ? ESCAPE '\\')"
            pat = "%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            args += [pat, pat, pat]
        sql += " ORDER BY key" + (f" LIMIT {int(limit)}" if limit else "")
        return self._db().execute(sql, args).fetchall()

    # one entry
    def _chunk(self, cid):
        ident = threading.get_ident()
        cache = self._chunks.get(ident)
        if cache is None:
            cache = self._chunks[ident] = OrderedDict()
        data = cache.get(cid)
        if data is None:
            blob = self._db().execute("SELECT data FROM chunk WHERE id = ?", (cid,)).fetchone()[0]
            data = cache[cid] = lzma.decompress(blob)
            while len(cache) > CACHED:
                cache.popitem(last=False)
        else:
            cache.move_to_end(cid)
        return data

    def data(self, kind, key):
        """The entry's file, as bytes exactly as the repo has it, or None."""
        row = self._db().execute("SELECT chunk, start, length FROM entry "
                                 "WHERE kind = ? AND key = ?",
                                 self._key(kind, key)).fetchone()
        if row is None:
            return None
        cid, start, length = row
        return self._chunk(cid)[start:start + length]

    def each(self, kind):
        """(key, bytes) for every entry of a kind, in the order they are stored, so each
        chunk is decoded once: a worker's bulk read (every weenie, every landblock)."""
        rows = self._db().execute("SELECT key, chunk, start, length FROM entry "
                                  "WHERE kind = ? ORDER BY chunk, start",
                                  (self._ids.get(kind),)).fetchall()
        for key, cid, start, length in rows:
            yield key, self._chunk(cid)[start:start + length]

    def text(self, kind, key):
        """The entry's file as text (UTF-8, line ends kept), or None."""
        data = self.data(kind, key)
        return None if data is None else data.decode("utf-8", "surrogateescape")

    def source(self, kind, key):
        """{repo, url, commit, date, licence, path} for an entry, or None."""
        row = self._db().execute(
            "SELECT s.name, s.url, s.commit_id, s.date, s.licence, f.path, e.file "
            "FROM entry e JOIN folder f ON f.id = e.folder JOIN source s ON s.id = f.source "
            "WHERE e.kind = ? AND e.key = ?", self._key(kind, key)).fetchone()
        if row is None:
            return None
        out = dict(zip(("repo", "url", "commit", "date", "licence"), row))
        out["path"] = row[5] + "/" + row[6] if row[5] else row[6]
        return out

    def paths(self, kind):
        """{key: the entry's path in its repo} for every entry of a kind, in one read."""
        rows = self._db().execute(
            "SELECT e.key, f.path, e.file FROM entry e JOIN folder f ON f.id = e.folder "
            "WHERE e.kind = ?", (self._ids.get(kind),)).fetchall()
        return {k: (p + "/" + f if p else f) for k, p, f in rows}

    def sources(self):
        """[{repo, url, commit, date, licence}], most authoritative first."""
        rows = self._db().execute("SELECT name, url, commit_id, date, licence FROM source "
                                  "ORDER BY id").fetchall()
        return [dict(zip(("repo", "url", "commit", "date", "licence"), r)) for r in rows]

    def meta(self):
        return dict(self._db().execute("SELECT name, value FROM meta").fetchall())

    def identity(self):
        """A short text that changes whenever the library does: its format, its
        sources' commits, and the file's size and modification time. What a reader
        makes from the library is cached under this, so a new library (or a test's
        own) is never answered from another one's cache."""
        st = os.stat(self.file)
        commits = "-".join(s["commit"][:12] for s in self.sources())
        return f"{FORMAT}-{commits}-{st.st_size}-{st.st_mtime_ns}"

    def said(self):
        """Which library this is, in words: "ACE-World-16PY-Patches f5edf9b,
        ACE-World-16PY 8bcf8f5"."""
        return ", ".join(f"{s['repo']} {s['commit'][:7]}" for s in self.sources())


_shared = None
_shared_lock = threading.Lock()


def open(file=None):  # noqa: A001 - the module's own verb, as baselib.open()
    """The shared Library (opened on first use), or one for `file`. Raises Missing."""
    global _shared
    if file is not None:
        return Library(file)
    with _shared_lock:
        p = path()
        if _shared is None or _shared.file != p:
            _shared = Library(p)
        return _shared


def status():
    """(True, what it holds) or (False, why it cannot be read), in plain words."""
    try:
        lib = open()
    except Missing as exc:
        return False, str(exc)
    src = ", ".join(f"{s['repo']} {s['commit'][:9]}" for s in lib.sources())
    n = sum(c for _, _, c in lib.kinds())
    return True, f"Base ACE library: {n:,} entries from {src}."
