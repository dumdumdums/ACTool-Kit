"""Base ACE's creatures and items sorted into groups, for the Plan's "Start from…" window (note 42;
"in the starts from menu lets have each creature type under a collapsible heading. so all tuskers are grouped
together", and only Creatures and Items grouped: creatures by CreatureType, items by WeenieType). No Qt here.

**What the table holds.** For each of the two Kinds, every Base ACE weenie of that Kind (`core.projectmodel`'s
`weenie_kind`, the rule the Start from… window's `newweenie.base_kind` tells a weenie by) with its group key: a
creature's PropertyInt CreatureType (2) as its file has it, an item's WeenieType (the `weenie` row's type). A
creature with no CreatureType has the key None. Only named values are read; nothing here relies on what the
server does with them. Only the library's stock "weenies" kind, which is what the window searches.

**Where the work happens**: on a thread of its own, never the window's. Every weenie's bytes have to
be looked at (about 3.5 s for the 43,916 of the shipped library, in the container), so the table is made once and
**kept on disk** in the toolkit's cache folder (`settings.cache_dir()`, which `ACTK_CACHE` moves, so a suite
writes in its sandbox) as `KEPT_NAME`, with the library's `identity()` (its format, its sources' commits, the
file's size and time: a Base ACE update or a test's own library is a new identity) and `KEPT_VERSION` (raised
whenever the kind rule or what a row holds changes), and a CRC-32 of the whole. Any of them not as expected, the
file cut, changed or not JSON, and the table is made again and written again: never trusted. `app.py` asks for it
(`prepare`) a moment after the window first shows, so the toolkit's start pays nothing; a first start makes it
then, and every later start only reads the kept file (a few milliseconds, on the thread). The window asks too
(`prepare`) when it opens and finds none, and shows what it showed before until it is in (`table`, which never
waits). The thread cedes the interpreter between weenies (`time.sleep(0)`; CLAUDE.md, Traps: a worker's Python
loop takes the window's time otherwise), every `CEDE_EVERY` weenies and installs the window's collector first (`core/gcwindow.py`).

The names are the library's own list (`Library.list`, read with the table, kept in memory only).
"""
import atexit
import json
import os
import re
import threading
import time
import zlib

from core.enums._generated import ENUMS
from core.projectmodel import CREATURES, ITEMS, weenie_kind

KEPT_NAME = "base ace groups.json"
KEPT_VERSION = 1
_MAGIC = b"ACTK base ace groups\n"
CEDE_EVERY = 32                            # weenies between two cedes: a sleep(0) costs about 80 us here
GROUPED = (CREATURES, ITEMS)               # his: the two Kinds put under headings
ENUM_OF = {CREATURES: "CreatureType", ITEMS: "WeenieType"}
NO_TYPE = "(no type)"                     # the heading of those with no CreatureType
_CREATURE_TYPE = re.compile(rb"\(\s*\d+\s*,\s*%d\s*,\s*(-?\d+)" % ENUMS["PropertyInt"]["CreatureType"])

_kept = {}                                 # library identity -> Table
_lock = threading.Lock()
_running = {}                              # library identity -> the thread making it
_stop = threading.Event()


class Table:
    """`keys[kind]` {WCID: group key or None}; `names` {WCID: name} of every stock weenie; `identity`."""

    def __init__(self, identity, keys, names=None):
        self.identity, self.keys, self.names = identity, keys, dict(names or {})

    def groups(self, kind):
        """{group key: [WCID, ...] by WCID} of one grouped Kind."""
        out = {}
        for wcid in sorted(self.keys.get(kind, {})):
            out.setdefault(self.keys[kind][wcid], []).append(wcid)
        return out


def group_name(kind, key):
    """A heading's words: the enum's own name ("Tusker", "MeleeWeapon"), `NO_TYPE` for None, a number the enum
    does not have as the number."""
    if key is None:
        return NO_TYPE
    for name, value in (ENUMS.get(ENUM_OF.get(kind, ""), {}) or {}).items():
        if value == key:
            return name
    return str(key)


def creature_type(raw):
    """A weenie file's PropertyInt CreatureType, or None."""
    from core.weenie import index as ix
    m = ix._in_block(raw, ix._INT_TABLE, _CREATURE_TYPE)
    return int(m.group(1)) if m else None


def key_of(kind, raw):
    """(the file's kind, its group key) of one weenie file's bytes, read as `build` reads Base ACE's: a project's
    or a template's file under the same headings. (None, None) when the bytes hold no weenie."""
    from core.weenie import index as ix
    got = ix.type_and_facts(raw)
    if not got:
        return None, None
    wtype, facts = got
    own = weenie_kind(wtype, facts)
    return own, (creature_type(raw) if (kind or own) == CREATURES else wtype)


def key_of_file(kind, path):
    """`key_of` a file on disk; (None, None) when it does not read."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None, None
    return key_of(kind, raw)


def build(lib, should_stop=None):
    """The Table of a library, every stock weenie looked at once; None when stopped."""
    from core.weenie import index as ix
    keys = {k: {} for k in GROUPED}
    for n, (wcid, raw) in enumerate(lib.each("weenies")):
        if (should_stop is not None and should_stop()) or _stop.is_set():
            return None
        if not n % CEDE_EVERY:
            time.sleep(0)                      # cede the interpreter to the window's thread
        m = ix._WEENIE.search(raw)
        if not m:
            continue
        wtype = int(m.group(3))
        kind = weenie_kind(wtype, ix.facts_of(raw, wtype))
        if kind == CREATURES:
            keys[kind][int(wcid)] = creature_type(raw)
        elif kind == ITEMS:
            keys[kind][int(wcid)] = wtype
    return Table(lib.identity(), keys)


def kept_path(cache_root=None):
    from core import settings
    return os.path.join(cache_root or settings.cache_dir(), KEPT_NAME)


def load_kept(path, identity):
    """The Table kept at `path` for this library identity, or None: none kept, kept for another library or
    version, or the file damaged in any way."""
    try:
        with open(path, "rb") as fh:
            blob = fh.read()
    except OSError:
        return None
    if not blob.startswith(_MAGIC):
        return None
    body = blob[len(_MAGIC) + 8:]
    try:
        if zlib.crc32(body) != int(blob[len(_MAGIC):len(_MAGIC) + 8], 16):
            return None
        got = json.loads(body.decode("utf-8"))
        if got.get("version") != KEPT_VERSION or got.get("library") != identity:
            return None
        keys = {}
        for kind in GROUPED:
            keys[kind] = {int(w): (None if k is None else int(k)) for k, wcids in got["groups"][kind]
                          for w in wcids}
        return Table(identity, keys)
    except (ValueError, KeyError, TypeError, UnicodeDecodeError, AttributeError):
        return None


def save_kept(path, table):
    """Keep the table; nothing said when it cannot be written (the next start makes it again)."""
    from core import safewrite
    groups = {kind: [[k, w] for k, w in sorted(table.groups(kind).items(), key=lambda kv: (kv[0] is None,
                                                                                           kv[0] or 0))]
              for kind in GROUPED}
    body = json.dumps({"version": KEPT_VERSION, "library": table.identity, "groups": groups},
                      separators=(",", ":")).encode("utf-8")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_bytes(path, _MAGIC + b"%08x" % zlib.crc32(body) + body)
    except OSError:
        pass


def _library():
    from core import baselib
    try:
        lib = baselib.open()
        return lib, lib.identity()
    except (baselib.Missing, OSError):
        return None, None


def load_or_build(cache_root=None, should_stop=None):
    """The Table of the library in use: kept in memory, else read from the kept file, else made and kept. The
    work of `prepare`'s thread (or a test's); None with no library, or when stopped."""
    lib, ident = _library()
    if lib is None:
        return None
    with _lock:
        if ident in _kept:
            return _kept[ident]
    path = kept_path(cache_root)
    table = load_kept(path, ident)
    if table is None:
        table = build(lib, should_stop)
        if table is None:
            return None
        save_kept(path, table)
    table.names = {int(w): n or "" for w, n in lib.list("weenies")}
    with _lock:
        _kept[ident] = table
    return table


def table():
    """The Table of the library in use if it is in memory, else None; never waits, never reads."""
    lib, ident = _library()
    if lib is None:
        return None
    with _lock:
        return _kept.get(ident)


def busy():
    """Whether a thread is making or reading the table now."""
    with _lock:
        return any(t.is_alive() for t in _running.values())


def prepare(cache_root=None):
    """Start the thread that reads or makes the table of the library in use, unless it is in memory or being
    made. Returns at once: True when a thread was started."""
    lib, ident = _library()
    if lib is None:
        return False
    with _lock:
        if ident in _kept or (ident in _running and _running[ident].is_alive()):
            return False
    from core import gcwindow
    gcwindow.install()                       # a worker never collects (core/gcwindow.py)
    t = threading.Thread(target=load_or_build, args=(cache_root,), name="base-ace-groups", daemon=True)
    with _lock:
        _running[ident] = t
    t.start()
    return True


def forget():
    """Drop what is in memory (a test's fresh start); the kept file stays."""
    with _lock:
        _kept.clear()


@atexit.register
def _quit():
    _stop.set()
