"""Which weenies have a property, and with what value: a question put to a folder.

No Qt here; `panels/propsearch` is the window over it.

What is asked. One of the seven property tables a weenie file carries (below), one
property of it by number or by ACE's name (or any), and a test: has it, does not have
it, equals, does not equal, above, below, at least, at most, between, text contains.
Optionally only weenies of some types (the `type` on the file's `weenie` row, a
`WeenieType`).

The tables, as ACE's schema names them (`Database/Base/WorldBase.sql`, each with
`object_Id`, `type`, `value`) and the enum that names each one's `type` column
(`core.propmeta.PROPERTY_OWNERS`):

    weenie_properties_int       PropertyInt        value int          (WorldBase.sql:1126-1130)
    weenie_properties_int64     PropertyInt64      value bigint       (:1144-1148)
    weenie_properties_bool      PropertyBool       value bit(1)       (:901-905)
    weenie_properties_float     PropertyFloat      value double       (:1056-1060)
    weenie_properties_string    PropertyString     value text         (:1247-1251)
    weenie_properties_d_i_d     PropertyDataId     value int unsigned (:941-945)
    weenie_properties_i_i_d     PropertyInstanceId value int unsigned (:1108-1112)

What a value is. ACE's `WeenieSQLWriter.cs` (fork at 212e05e, `Source/ACE.Database/
SQLFormatters/World/`) writes: an int or int64 as a plain number (:225-248); a bool
as `True` or `False` (:250-257); a float with `ToString("0.###")`, so at most three
decimals (:259-266, a value compared here is the value in the file, which is what the
server loads); a string between quotes with each `'` doubled (:268-275,
`SQLWriter.cs:80-86`); a data id in hex (`0x02000001`) unless
`PropertyDataId.IsHexData()` says decimal (:277-293, `PropertyDataId.cs:150`; ported
as `sqlwrite.did_is_hex`), and an instance id in hex (:305-311). So a value is read
from the row, never from the comment after it, and a data id is shown and accepted
in hex or decimal.

Where the work happens. Parsing a weenie fully is about 3 ms, 60 seconds for 20,000
files, so `scan_file` reads only the rows of those seven tables with regular
expressions over the file's bytes (the way `index.py` and `appearance.py` read
theirs) and hands any file whose rows are not in exactly the form ACE writes
(a comment inside a row, a backslash in a string, a signed number with a space, a
column list that is not `object_Id, type, value`, a bad encoding) to `parse_file`,
the one reader proved to round-trip. `tools/check propsearch.py` reads a folder both
ways and says where they differ; they agree on all of ACE-World-16PY-Patches.
A folder is read once, on a worker thread, into compact records the caller keeps;
every question after is a loop over them. The records are also cached per file by
size and mtime (`scan_folders`), as the index's are, written with `marshal` (about 4
times faster to read back than JSON: 0.8s against 2.4s for 20,773 weenies, container;
the key carries the Python version, as marshal's format follows it). Each file's
record is marshalled on its own, so reading the cache back is many short calls and not
one long one that would hold the window's thread (the interpreter lock) for half a
second.

Base ACE's weenies beside the folder's (`scan_with_base`). The folders asked about
are read, then base ACE's weenie folders (`core.baseace`, the most authoritative
first) the same way and through the same cache, and the two are put together by
WCID, a weenie's `class_Id` being its key on the server (WorldBase.sql:743-750, its primary key): a
weenie the folder has is the folder's, marked as replacing base ACE's when base ACE
has that WCID too, and base ACE's own copy is left out; of two base folders that both
have a WCID, the first's is kept (the patches before ACE-World). Two files of the
folder itself with one WCID are both kept, as they always were. Where each record is
from is `Scan.origin(rec)`, shown as the "From" column.

A fault outside the seven tables (in an emote, say) is never seen, so such a weenie is
listed here as the index lists it; opening it in the Weenie panel says what is wrong.

**Base ACE's weenies with no folder: the shipped table.** `core/data/stock weenies.json.gz`,
made by `tools/build stock weenies.py` from ACE-World-16PY and its patches (the patches
winning by WCID, as above), holds exactly what this module's reader keeps of each of
their weenies - WCID, class name, type and the rows of the seven tables - and nothing
a search does not use (no file text, no emotes). It is gzipped JSON, which any Python
reads,
with a header saying what it was made from and when (`built`, `commits`).
`scan_with_base(..., use_stock=True)` uses it when no base folder is given: loaded by
`load_stock` on the worker's thread, once per run of the program (kept by file and
mtime), and its weenies are base ACE's, put together with the folder's by WCID exactly
as a base folder's are. A stock weenie has no file here: its `path` is `stock:<WCID>`
(`STOCK_PREFIX`), so the panel can say so instead of opening one. A base folder that
has weenie files is read as before, and is the newer truth: the table is only the
fallback. `tools/check stock weenies.py` asks the same questions of the table and of
the two repositories read as folders and compares the rows.

Nothing here edits a file.
"""
import csv
from .. import safewrite
import gzip
import io
import json
import marshal
import os
import re
import sys
from dataclasses import dataclass, field

from ..enums._generated import ENUMS
from ..propmeta import PROPERTY_OWNERS, describe, value_choices, value_enum_for, is_flags
from .comments import MISSING, value_comment
from .csfmt import enum_get_name
from .index import _WEENIE, cache_path_for, iter_sql_files
from .sqlread import MAX_FILE_BYTES, SqlParseError, parse, parse_file
from .sqlwrite import did_is_hex

CACHE_VERSION = 1
STOCK_VERSION = 1
STOCK_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "stock weenies.json.gz")
STOCK_PREFIX = "stock:"
PROJECT, BASE, REPLACES = "this project", "Base ACE", "this project, replaces Base ACE's"

# (table, kind, what it is called on screen); the order is the order shown
TABLES = (
    ("weenie_properties_int", "int", "Whole number (PropertyInt)"),
    ("weenie_properties_int64", "int", "Big whole number (PropertyInt64)"),
    ("weenie_properties_bool", "bool", "Yes or no (PropertyBool)"),
    ("weenie_properties_float", "float", "Decimal number (PropertyFloat)"),
    ("weenie_properties_string", "string", "Text (PropertyString)"),
    ("weenie_properties_d_i_d", "did", "Data id (PropertyDataId)"),
    ("weenie_properties_i_i_d", "iid", "Instance id (PropertyInstanceId)"),
)
TABLE_NAMES = tuple(t[0] for t in TABLES)
KIND = {t[0]: t[1] for t in TABLES}
LABEL = {t[0]: t[2] for t in TABLES}
_INDEX = {t: i for i, t in enumerate(TABLE_NAMES)}

HAS, LACKS, EQ, NE, GT, LT, GE, LE, BETWEEN, CONTAINS, ALL_BITS, ANY_BITS = (
    "has", "lacks", "eq", "ne", "gt", "lt", "ge", "le", "between", "contains", "allbits", "anybits")
TESTS = (
    (HAS, "has the property"),
    (LACKS, "does not have the property"),
    (EQ, "is"),
    (NE, "is not"),
    (GT, "is above"),
    (LT, "is below"),
    (GE, "is at least"),
    (LE, "is at most"),
    (BETWEEN, "is between"),
    (CONTAINS, "contains the text"),
    (ALL_BITS, "has all of these flags"),
    (ANY_BITS, "has any of these flags"),
)
TEST_LABEL = dict(TESTS)
NUMBER_TESTS = (GT, LT, GE, LE, BETWEEN)
# what a table's values can be tested with
TESTS_FOR = {
    "int": (HAS, LACKS, EQ, NE, GT, LT, GE, LE, BETWEEN, ALL_BITS, ANY_BITS),
    "float": (HAS, LACKS, EQ, NE, GT, LT, GE, LE, BETWEEN),
    "did": (HAS, LACKS, EQ, NE, GT, LT, GE, LE, BETWEEN),
    "iid": (HAS, LACKS, EQ, NE, GT, LT, GE, LE, BETWEEN),
    "bool": (HAS, LACKS, EQ, NE),
    "string": (HAS, LACKS, EQ, NE, CONTAINS),
}
TAKES = {HAS: 0, LACKS: 0, BETWEEN: 2}      # how many values a test wants; others 1

# no more rows than this are kept from one question: "has any property" over his
# 50,000 weenies is a million rows, and nobody reads those
MOST_ROWS = 200_000


def tests_for(table):
    """[(test, label)] the tests that make sense for this table's values."""
    ok = TESTS_FOR[KIND[table]]
    return [(t, label) for t, label in TESTS if t in ok]


def table_kind(table):
    return KIND[table]


def properties(table):
    """[(number, ACE's name)] this table's properties, by number."""
    from ..propmeta import available_properties
    return available_properties(PROPERTY_OWNERS[table])


def type_names():
    """[(WeenieType number, name)] for the narrowing by weenie type."""
    seen, out = set(), []
    for name, value in (ENUMS.get("WeenieType") or {}).items():
        if value == 0 or value in seen:
            continue
        seen.add(value)
        out.append((value, name))
    return sorted(out)


def type_name(value):
    return enum_get_name("WeenieType", value) or str(value)


# ---- one weenie's rows -------------------------------------------------------------

class Rec:
    """The facts kept of one weenie: who it is and the rows of its seven tables.

    `rows[i]` is a tuple of (type, value) in file order for TABLES[i]."""
    __slots__ = ("path", "wcid", "class_name", "wtype", "name", "rows")

    def __init__(self, path, wcid, class_name, wtype, rows):
        self.path = path
        self.wcid = wcid
        self.class_name = class_name
        self.wtype = wtype
        self.rows = rows
        self.name = ""
        for t, v in rows[_INDEX["weenie_properties_string"]]:
            if t == 1:
                self.name = v if isinstance(v, str) else ""
                break

    def packed(self):
        """What the cache keeps: plain tuples, which `marshal` writes and reads in C."""
        return (self.wcid, self.class_name, self.wtype, self.rows)


def _norm(table, value):
    """One value the way both readers keep it, so they can be compared."""
    kind = KIND[table]
    if value is None:
        return None
    if kind == "bool":
        return bool(value)
    if kind == "float":
        return float(value)
    return value


# ---- the fast reader ---------------------------------------------------------------

_HEADER = re.compile(
    rb"INSERT\s+INTO\s+`(weenie_properties_(?:int64|int|bool|float|string|d_i_d|i_i_d))`"
    rb"\s*\(\s*`object_Id`\s*,\s*`type`\s*,\s*`value`\s*\)\s*VALUES", re.I)
_VALUE = (rb"('(?:[^'\\]|'')*'|0[xX][0-9A-Fa-f]+|[+-]?\d+\.\d+(?:[eE][+-]?\d+)?"
          rb"|[+-]?\d+(?:[eE][+-]?\d+)?|True|False|true|false)")
_ROW = re.compile(rb"\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*" + _VALUE + rb"\s*\)\s*"
                  rb"(?:/\*(?:[^*]|\*(?!/))*\*/\s*)*([,;])")
_ANY_INSERT = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_(?:int64|int|bool|float|string|d_i_d|i_i_d)`", re.I)


class _Fallback(Exception):
    """This file is not in the form the fast reader knows: read it the long way."""


def _value(kind, tok):
    if tok[:1] == b"'":
        body = tok[1:-1]
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise _Fallback from None
        return text.replace("''", "'").replace("\r\n", "\n")
    low = tok.lower()
    if low in (b"true", b"false"):
        return low == b"true"
    if low[:2] == b"0x":
        return int(tok, 16)
    if tok.lstrip(b"+-").isdigit():
        return int(tok)
    return float(tok)


def scan_bytes(raw, path=""):
    """A Rec read from a file's bytes, None when it is no weenie. _Fallback when the
    file is not written the way ACE writes it."""
    m = _WEENIE.search(raw)
    if m is None:
        return None
    rows = [[] for _ in TABLES]
    pos = 0
    # One pass over the file finds every INSERT into the seven; each must begin
    # past the rows of the one before and have the header the pattern takes.
    for found in _ANY_INSERT.finditer(raw):
        h = None if found.start() < pos else _HEADER.match(raw, found.start())
        if h is None:
            raise _Fallback
        table = h.group(1).decode("ascii").lower()
        kind = KIND[table]
        out = rows[_INDEX[table]]
        pos = h.end()
        while True:
            r = _ROW.match(raw, pos)
            if r is None:
                raise _Fallback
            tok = r.group(3)
            try:
                value = _value(kind, tok)
            except ValueError:
                raise _Fallback from None
            if kind == "string" and not isinstance(value, str):
                raise _Fallback
            out.append((int(r.group(2)), _norm(table, value)))
            pos = r.end()
            if r.group(4) == b";":
                break
    try:
        class_name = m.group(2).decode("utf-8").replace("''", "'")
    except UnicodeDecodeError:
        raise _Fallback from None
    return Rec(path, int(m.group(1)), class_name, int(m.group(3)),
               tuple(tuple(t) for t in rows))


def rec_from_parsed(path, weenie):
    """The same Rec from what `parse_file` made."""
    rows = []
    for table in TABLE_NAMES:
        rows.append(tuple((r["type"], _norm(table, r.get("value")))
                          for r in weenie.tables.get(table, [])))
    return Rec(path, weenie.class_id, weenie.class_name, weenie.type, tuple(rows))


def scan_slowly(path):
    """(Rec or None, error text or None) by the full parser."""
    try:
        w = parse_file(path)
    except (SqlParseError, OSError, ValueError) as err:
        return None, str(err)
    return rec_from_parsed(path, w), None


def scan_file(path):
    """(Rec or None, error or None). A Rec of None with no error: not a weenie."""
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return None, f"larger than {MAX_FILE_BYTES // 1_000_000} MB"
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as err:
        return None, str(err)
    try:
        return scan_bytes(raw, path), None
    except _Fallback:
        return scan_slowly(path)


# ---- a folder ----------------------------------------------------------------------

@dataclass
class Scan:
    """Every weenie read from some folders."""
    records: list = field(default_factory=list)
    unread: list = field(default_factory=list)      # [(path, why)]
    files: int = 0                                  # .sql files looked at
    cached: int = 0                                 # of them taken from the cache
    stopped: bool = False
    base: int = 0                                   # records that are base ACE's own
    replaced: frozenset = frozenset()               # WCIDs the folder has and base ACE too
    base_paths: frozenset = frozenset()             # the paths of base ACE's records
    base_source: str = ""                           # "", "folder", or "shipped table, built ..."

    def origin(self, rec):
        """Where a record is from, in the words of the "From" column."""
        if rec.path in self.base_paths:
            return BASE
        return REPLACES if rec.wcid in self.replaced else PROJECT


def _unpack(path, blob):
    wcid, class_name, wtype, rows = blob
    if len(rows) != len(TABLES):
        raise ValueError("cache rows of another shape")
    return Rec(path, wcid, class_name, wtype, rows)


def scan_folders(folders, cache_root=None, on_progress=None, should_stop=None):
    """A Scan of every .sql under the folders, cached by file size and mtime.

    `on_progress(done, total)` is called every 1,000 files. A file under two of the
    folders (a project's folder and one inside it) is read once, for the first: each
    file read twice was a duplicate weenie in every answer."""
    scan = Scan()
    seen = set()
    for folder in folders:
        paths = []
        for path in iter_sql_files(folder):
            key = os.path.normcase(os.path.abspath(path))
            if key not in seen:
                seen.add(key)
                paths.append(path)
        cache_file = cache_path_for(folder, cache_root) + ".bin" if cache_root else None
        old = {}
        if cache_file:
            try:
                with open(cache_file, "rb") as fh:
                    blob = marshal.load(fh)
                if blob[0] == (CACHE_VERSION, sys.version_info[:2]):
                    old = blob[1]
            except (OSError, ValueError, EOFError, TypeError, IndexError):
                old = {}
        new = {}
        fresh = 0
        for i, path in enumerate(paths):
            if should_stop is not None and should_stop():
                scan.stopped = True
                return scan
            try:
                st = os.stat(path)
            except OSError:
                continue
            scan.files += 1
            key = [st.st_size, st.st_mtime_ns]
            hit = old.get(path)
            taken = False
            if hit is not None and hit[0] == key:
                try:
                    rec = None if hit[1] is None else _unpack(path, marshal.loads(hit[1]))
                    err = hit[2]
                    blob = hit[1]
                    taken = True
                    scan.cached += 1
                except (ValueError, TypeError, KeyError, EOFError):
                    pass
            if not taken:
                rec, err = scan_file(path)
                blob = None if rec is None else marshal.dumps(rec.packed())
                fresh += 1
            new[path] = [key, blob, err]
            if rec is not None:
                scan.records.append(rec)
            elif err:
                scan.unread.append((path, err))
            if on_progress is not None and (i + 1) % 1000 == 0:
                on_progress(i + 1, len(paths))
        # written only when it would say something new, as the index's cache is
        if cache_file and (fresh or new.keys() != old.keys()):
            try:
                os.makedirs(os.path.dirname(cache_file), exist_ok=True)
                tmp = cache_file + ".tmp"
                with open(tmp, "wb") as fh:
                    marshal.dump(((CACHE_VERSION, sys.version_info[:2]), new), fh)
                os.replace(tmp, cache_file)
            except (OSError, ValueError, TypeError):
                pass
        if on_progress is not None:
            on_progress(len(paths), len(paths))
    return scan


_stock_cache = {}                                   # (path, size, mtime) -> (records, info)


def pack_stock(records, made_from, built, commits=None):
    """The bytes of the shipped table: gzipped JSON lines, a header line and then one
    line a weenie [WCID, class name, type, rows], so it is read a line at a time and
    never held whole as parsed lists (that peaked at 240MB for 53MB kept)."""
    head = {"version": STOCK_VERSION, "from": made_from, "built": built, "commits": commits or {}}
    lines = [json.dumps(head, separators=(",", ":"), ensure_ascii=False)]
    for r in sorted(records, key=lambda r: r.wcid):
        lines.append(json.dumps(list(r.packed()), separators=(",", ":"), ensure_ascii=False))
    return gzip.compress(("\n".join(lines) + "\n").encode("utf-8"), 9, mtime=0)


def load_stock(path=None):
    """(records, info) from the shipped table; info is its header (`from`, `built`,
    `commits`). Read once and kept, by the file's size and mtime. Raises OSError or
    ValueError when the table is missing or is not one this version reads."""
    path = path or STOCK_PATH
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime_ns)
    hit = _stock_cache.get(key)
    if hit is not None:
        return hit
    try:
        recs = []
        pairs = {}              # one (type, value) tuple for all the weenies that have it
        with gzip.open(path, "rb") as fh:
            blob = json.loads(fh.readline().decode("utf-8"))
            if blob.get("version") != STOCK_VERSION:
                raise ValueError("it is of another version")
            for line in fh:
                wcid, class_name, wtype, rows = json.loads(line.decode("utf-8"))
                if len(rows) != len(TABLES):
                    raise ValueError("a weenie of another shape")
                out = []
                for table in rows:
                    one = []
                    for t, v in table:
                        # 1, 1.0 and True are not one value, nor are 0.0 and -0.0
                        pk = (t, repr(v), type(v))
                        pair = pairs.get(pk)
                        if pair is None:
                            pair = pairs[pk] = (t, v)
                        one.append(pair)
                    out.append(tuple(one))
                recs.append(Rec(f"{STOCK_PREFIX}{wcid}", wcid, class_name, wtype, tuple(out)))
    except (EOFError, TypeError, KeyError, IndexError, UnicodeError, AttributeError) as err:
        raise ValueError(str(err)) from None
    info = {k: blob.get(k) for k in ("from", "built", "commits")}
    _stock_cache.clear()
    _stock_cache[key] = (recs, info)
    return recs, info


LIB_CACHE_VERSION = 1
_lib_cache = {}                                     # the library's identity -> records


def _shared(rec, pairs):
    """The record with each (type, value) one tuple for every weenie that has it, as
    `load_stock` keeps them (1, 1.0 and True are not one value, nor 0.0 and -0.0)."""
    out = []
    for table in rec.rows:
        one = []
        for t, v in table:
            pk = (t, repr(v), type(v))
            pair = pairs.get(pk)
            if pair is None:
                pair = pairs[pk] = (t, v)
            one.append(pair)
        out.append(tuple(one))
    return Rec(rec.path, rec.wcid, rec.class_name, rec.wtype, tuple(out))


def scan_library(lib, cache_root=None, on_progress=None, should_stop=None):
    """A Scan of the base ACE library's weenies (`core/baselib.py`), each read by this
    module's own reader from its text exactly as a file's would be, the full parser
    taking any the quick reader will not. A record's path is `stock:<WCID>`, as the
    shipped table's are. Kept in memory for the run and in the cache folder under the
    library's identity (and the Python version, marshal's format following it), each
    record marshalled on its own as `scan_folders` keeps them, so reading it back is
    many short calls, never one that holds the interpreter lock for long."""
    from .. import baseace
    ident = lib.identity()
    hit = _lib_cache.get(ident)
    scan = Scan()
    if hit is not None:
        scan.records, scan.files, scan.cached = list(hit), len(hit), len(hit)
        return scan
    cache_file = os.path.join(cache_root, "base ace library weenies.bin") if cache_root else None
    pairs, recs = {}, []
    blobs = None
    stop = should_stop or (lambda: False)
    if cache_file:
        try:
            with open(cache_file, "rb") as fh:
                head, blobs = marshal.load(fh)
            if head != (LIB_CACHE_VERSION, ident, sys.version_info[:2]):
                blobs = None
        except (OSError, ValueError, EOFError, TypeError):
            blobs = None
    if blobs is not None:
        try:
            for i, b in enumerate(blobs):
                if stop():
                    scan.stopped = True
                    return scan
                packed = marshal.loads(b)
                recs.append(_shared(_unpack(f"{STOCK_PREFIX}{packed[0]}", packed), pairs))
                if on_progress is not None and (i + 1) % 5000 == 0:
                    on_progress(i + 1, len(blobs))
            scan.cached = len(recs)
        except (ValueError, TypeError, EOFError, IndexError):
            recs, blobs = [], None
    if blobs is None:
        total = sum(n for k, _l, n in lib.kinds() if k == baseace.WEENIES)
        blobs = []
        for i, (wcid, raw) in enumerate(lib.each(baseace.WEENIES)):
            if stop():
                scan.stopped = True
                return scan
            path = f"{STOCK_PREFIX}{wcid}"
            try:
                rec = scan_bytes(raw, path)
            except _Fallback:
                try:
                    w = parse(raw.decode("utf-8-sig").replace("\r\n", "\n"), path)
                    rec = rec_from_parsed(path, w)
                except (SqlParseError, ValueError, UnicodeDecodeError) as err:
                    scan.unread.append((path, str(err)))
                    continue
            if rec is None:
                continue
            blobs.append(marshal.dumps(rec.packed()))
            recs.append(_shared(rec, pairs))
            if on_progress is not None and (i + 1) % 5000 == 0:
                on_progress(i + 1, total)
        if cache_file and not scan.unread:
            try:
                os.makedirs(os.path.dirname(cache_file), exist_ok=True)
                tmp = cache_file + ".tmp"
                with open(tmp, "wb") as fh:
                    marshal.dump(((LIB_CACHE_VERSION, ident, sys.version_info[:2]), blobs), fh)
                os.replace(tmp, cache_file)
            except (OSError, ValueError, TypeError):
                pass
    recs.sort(key=lambda r: r.wcid)
    scan.records, scan.files = recs, len(recs)
    _lib_cache.clear()
    _lib_cache[ident] = tuple(recs)
    return scan


def scan_with_base(folders, base_folders, cache_root=None, on_progress=None,
                   should_stop=None, use_stock=False):
    """A Scan of the folders with base ACE's weenies added: every record of the
    folders, then each base weenie whose WCID the folders do not have, the first
    base folder that has a WCID winning. With no base folder and `use_stock`, base
    ACE's weenies are the built-in base ACE library's (`scan_library`), or, when the
    library is missing, the shipped table's. Stopped part-way, what was read stays."""
    from .. import baseace
    scan = scan_folders(folders, cache_root, on_progress, should_stop)
    if scan.stopped or not (base_folders or use_stock):
        return scan
    lib = None if base_folders else baseace.library()
    if base_folders:
        base = scan_folders(base_folders, cache_root, on_progress, should_stop)
        source = "folder"
    elif lib is not None:
        base = scan_library(lib, cache_root, on_progress, should_stop)
        source = baseace.library_said()
    else:
        base = Scan()
        try:
            base.records, info = load_stock()
            source = f"shipped table, built {info.get('built') or 'on an unknown date'}"
        except (OSError, ValueError) as err:
            scan.unread.append((STOCK_PATH, f"the shipped table of Base ACE's weenies: {err}"))
            return scan
    mine = {rec.wcid for rec in scan.records}
    seen, replaced, paths = set(), set(), set()
    for rec in base.records:
        if rec.wcid in mine:
            replaced.add(rec.wcid)
        elif rec.wcid not in seen:
            seen.add(rec.wcid)
            paths.add(rec.path)
            scan.records.append(rec)
    scan.base = len(paths)
    scan.replaced, scan.base_paths = frozenset(replaced), frozenset(paths)
    scan.base_source = source
    scan.unread += base.unread
    scan.files += base.files
    scan.cached += base.cached
    scan.stopped = base.stopped
    return scan


# ---- the question ------------------------------------------------------------------

class QueryError(ValueError):
    """What is wrong with a question, in words for the person who asked it."""


@dataclass
class Query:
    table: str = "weenie_properties_int"
    prop: object = None             # a property number, or None for any of the table
    test: str = HAS
    value: object = None            # as parsed (an int, a float, a bool, a str)
    value2: object = None
    types: frozenset = frozenset()  # WeenieType numbers; empty means all


def find_property(table, text):
    """The property number for what was typed: a number or an ACE name (case ignored).

    None for blank. QueryError for a name this table does not have."""
    text = (text or "").strip()
    if not text:
        return None
    if text.lower().startswith("0x"):
        try:
            number = int(text, 16)
        except ValueError:
            raise QueryError(f"\"{text}\" is not a property number") from None
    elif text.isdecimal():
        number = int(text)
    else:
        low = text.lower()
        # a label read back from the box: "Name (1)" or "1  Name"
        m = re.fullmatch(r"(.*?)\s*\((\d+)\)", text)
        if m:
            low = m.group(1).lower()
        for number, name in properties(table):
            if name.lower() == low:
                return number
        raise QueryError(f"{LABEL[table]} has no property called \"{text}\"")
    if describe(PROPERTY_OWNERS[table], number) is None:
        raise QueryError(f"{LABEL[table]} has no property number {number}")
    return number


def property_name(table, number):
    return describe(PROPERTY_OWNERS[table], number) or f"#{number}"


def _int_text(kind, text):
    text = text.strip()
    try:
        if text.lower().startswith(("0x", "-0x")):
            return int(text, 16)
        return int(text)
    except ValueError:
        raise QueryError(f"\"{text}\" is not a whole number" +
                         (" (decimal, or hex like 0x02000001)" if kind in ("did", "iid") else "")) from None


def parse_value(table, prop, text):
    """What was typed in the value box, as the value a row holds.

    A number (decimal or 0x hex) for number tables; for a property whose values ACE
    names (an enum), the member's name too, case ignored, and for a flags property
    several names joined with a comma or |. True/False/yes/no/1/0 for a bool; text
    as it is for a string."""
    kind = KIND[table]
    text = "" if text is None else str(text)
    if kind == "string":
        if not text:
            raise QueryError("Type the text to look for")
        return text
    if not text.strip():
        raise QueryError("Type a value")
    if kind == "bool":
        low = text.strip().lower()
        if low in ("true", "yes", "1", "on"):
            return True
        if low in ("false", "no", "0", "off"):
            return False
        raise QueryError("A yes or no property takes True or False")
    if kind == "float":
        try:
            return float(text)
        except ValueError:
            raise QueryError(f"\"{text}\" is not a number") from None
    names = {}
    if prop is not None and re.search(r"[A-Za-z_]", text) and not text.lower().startswith(("0x", "-0x")):
        owner = PROPERTY_OWNERS[table]
        for value, label in value_choices(owner, prop):
            names[label.split(None, 1)[1].lower() if "  " in label else label.lower()] = value
    if names:
        parts = [p.strip() for p in re.split(r"[,|+]", text) if p.strip()]
        if parts and all(p.lower() in names for p in parts):
            if len(parts) > 1 and not is_flags(owner, prop):
                raise QueryError(f"{property_name(table, prop)} takes one name, not several")
            total = 0
            for p in parts:
                total |= names[p.lower()]
            return total if len(parts) > 1 else names[parts[0].lower()]
        bad = next((p for p in parts if p.lower() not in names), text)
        raise QueryError(f"\"{bad}\" is not a value ACE names for {property_name(table, prop)}")
    return _int_text(kind, text)


def make_query(table, prop_text, test, text1="", text2="", types=()):
    """A Query from what the window holds, or QueryError saying what to change."""
    if table not in KIND:
        raise QueryError("Pick a property table")
    prop = find_property(table, prop_text)
    if test not in TESTS_FOR[KIND[table]]:
        raise QueryError(f"\"{TEST_LABEL.get(test, test)}\" does not fit {LABEL[table]}")
    if test in (ALL_BITS, ANY_BITS) and prop is None:
        raise QueryError("To ask about flags, say which property")
    if test in (ALL_BITS, ANY_BITS) and not is_flags(PROPERTY_OWNERS[table], prop):
        raise QueryError(f"{property_name(table, prop)} is not a set of flags: its value is one thing, "
                         f"so ask whether it \"is\" that")
    if test == LACKS and prop is None:
        raise QueryError("To find weenies without a property, say which property")
    q = Query(table, prop, test, types=frozenset(types))
    want = TAKES.get(test, 1)
    if want >= 1:
        q.value = parse_value(table, prop, text1)
    if test in (ALL_BITS, ANY_BITS) and q.value <= 0:
        raise QueryError("Name at least one flag (several joined with a comma), or its number")
    if want == 2:
        q.value2 = parse_value(table, prop, text2)
        if q.value > q.value2:
            raise QueryError("The first value is above the second: put the smaller first")
    return q


def _matches(q, value):
    t = q.test
    if t == HAS:
        return True
    if q.test == CONTAINS:
        return isinstance(value, str) and q.value.lower() in value.lower()
    if value is None:
        return False
    if t in (EQ, NE):
        # the file's number and the typed one are read by the same float(), so a
        # decimal means the same number in both: no tolerance is wanted
        return (value == q.value) == (t == EQ)
    if t == ALL_BITS:
        # a flags value is the OR of its members: every bit asked for is set
        return isinstance(value, int) and value & q.value == q.value
    if t == ANY_BITS:
        return isinstance(value, int) and value & q.value != 0
    if t == GT:
        return value > q.value
    if t == LT:
        return value < q.value
    if t == GE:
        return value >= q.value
    if t == LE:
        return value <= q.value
    return q.value <= value <= q.value2         # BETWEEN, both ends in


@dataclass
class Result:
    hits: list = field(default_factory=list)    # [(Rec, type number, value or None)]
    also: list = field(default_factory=list)    # with a second test: one per hit, (type, value, more)
    weenies: int = 0                            # weenies with at least one hit
    looked: int = 0                             # weenies asked (after narrowing by type)
    truncated: bool = False


def _rows_matching(rec, q):
    """[(type number, value)] the weenie has that pass the test; for "does not have it"
    one (property, None) when it lacks the property, and nothing when it has it."""
    rows = rec.rows[_INDEX[q.table]]
    if q.test == LACKS:
        return [] if any(t == q.prop for t, _ in rows) else [(q.prop, None)]
    return [(t, v) for t, v in rows if (q.prop is None or t == q.prop) and _matches(q, v)]


def run(records, q, limit=None, q2=None):
    """Ask the question of the records. A row a hit: one per matching property;
    no more than `limit` (MOST_ROWS) are kept, the weenies still counted.

    With a second question `q2` (joined by "and"), a weenie is a hit only if it passes
    both, decided per weenie: one that lacks property B has no row of B, and still
    passes "does not have B". The hits are the first question's, as without the
    second; `Result.also` says beside each what the second found in that weenie: its
    first matching property and value, and how many more matched. The types come from
    `q` alone."""
    limit = MOST_ROWS if limit is None else limit
    idx = _INDEX[q.table]
    res = Result()
    for rec in records:
        if q.types and rec.wtype not in q.types:
            continue
        res.looked += 1
        if q2 is not None:
            other = _rows_matching(rec, q2)
            if not other:
                continue
            more = (other[0][0], other[0][1], len(other) - 1)
        rows = rec.rows[idx]
        if q.test == LACKS:
            if not any(t == q.prop for t, _ in rows):
                res.weenies += 1
                if len(res.hits) < limit:
                    res.hits.append((rec, q.prop, None))
                    if q2 is not None:
                        res.also.append(more)
                else:
                    res.truncated = True
            continue
        got = False
        for t, v in rows:
            if q.prop is not None and t != q.prop:
                continue
            if not _matches(q, v):
                continue
            got = True
            if len(res.hits) < limit:
                res.hits.append((rec, t, v))
                if q2 is not None:
                    res.also.append(more)
            else:
                res.truncated = True
        res.weenies += got
    return res


# ---- showing a result --------------------------------------------------------------

def value_text(table, number, value):
    """The value as the Weenie panel shows it: a data id or instance id in hex where ACE
    writes it so, a bool as True or False, a float as it is."""
    if value is None:
        return ""
    kind = KIND[table]
    if kind == "bool":
        return "True" if value else "False"
    if kind == "iid":
        return f"0x{value:08X}"
    if kind == "did":
        return f"0x{value:08X}" if did_is_hex(number) else str(value)
    if kind == "float":
        return repr(value)
    return str(value)


def value_name(table, number, value, lookups=None):
    """What ACE names this value (its enum member, or the weenie or spell a value points
    at), or "". `lookups` are core.weenie.comments.Lookups; without them the names that
    need them are left out."""
    if value is None or KIND[table] in ("bool", "string", "float"):
        return ""
    owner = PROPERTY_OWNERS[table]
    if lookups is None:
        if value_enum_for(owner, number) is None:
            return ""
        from .csfmt import enum_to_string
        target = value_enum_for(owner, number)
        return enum_to_string(target, value) or ""
    try:
        got = value_comment(owner, number, value, lookups)
    except Exception:           # a table of ours that is not whole; no name then
        return ""
    return "" if got is None or got is MISSING else str(got)


COLUMNS = ("WCID", "Name", "Class name", "Type", "Property number", "Property",
           "Value", "Value's name", "File", "From")
# the four a second test adds, after those: what it found in the same weenie
COLUMNS2 = COLUMNS + ("And property number", "And property", "And value", "And value's name")


def row_for(table, hit, lookups=None, origin=PROJECT, also=None, table2=None):
    """One display row: (wcid, name, class name, type, prop number, prop name, value,
    value's name, path, where it is from).

    With a second test (`also` from `Result.also`, and its table `table2`) four more:
    the second test's property number, property, value and value's name, the property
    saying "(+N more)" when N others matched too."""
    rec, number, value = hit
    row = (rec.wcid, rec.name, rec.class_name, type_name(rec.wtype), number,
           property_name(table, number), value_text(table, number, value),
           value_name(table, number, value, lookups), rec.path, origin)
    if also is None:
        return row
    n2, v2, more = also
    name2 = property_name(table2, n2) + (f" (+{more:,} more)" if more else "")
    return row + (n2, name2, value_text(table2, n2, v2), value_name(table2, n2, v2, lookups))


def write_csv(path, rows, columns=COLUMNS):
    """The rows (as row_for makes them) as a .csv, with a header, UTF-8. `columns` is
    COLUMNS2 for rows made with a second test."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(columns)
    for r in rows:
        w.writerow(r)
    safewrite.write_text(path, buf.getvalue(), "utf-8-sig")
