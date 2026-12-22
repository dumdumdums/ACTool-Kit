"""A list of weenies to pick one from: every weenie there is, sorted into
libraries by kind, filtered as the user types, shown without one widget a row.

**Where the rows come from.** Two sources, put together by WCID:

* Base ACE (`base_rows`): every weenie of the shipped base ACE library
  (`core/baselib.py`), 43,916 of ACE-World and its patches and the 815 known only
  from PCAP data, each with its kind. The kind needs a look at each file's text
  (`core.weenie.index.facts_of`, the rule the Project panel sorts by,
  `core.projects.weenie_kind`): about 1.6s for the whole library on the
  container, so it is done on a worker's thread, once a run of the program, and
  kept here by the library's `identity()` (a new library, or a test's own, is never
  answered from another's). With no library, the lookups' names stand in, with no
  kind: they are found under "All" alone.
  **Kept on disk too** (`cache_root`, `KEPT_NAME`): his timing run of Nov 24 found the
  1.6 s paid on every opening of Encounters, warm or cold, and a folder read asked
  for meanwhile waited behind it. The file holds the rows with the library's
  identity and `KEPT_VERSION` (raised whenever the kind rule or the rows change), and
  a CRC-32 of the whole; any of them not as expected, or the file cut or changed, and
  the rows are made from the library again and the file written again.
* The folders read (`folder_rows`): a reader's weenies (`core.encounter.model.Part`,
  whose `facts` are the same bits read from the parsed weenie), each said to be
  new in the draft, in the project's folders, or in another folder read. A WCID
  there hides base ACE's of the same number, as the server's own does.

**The libraries** are the Project panel's kinds (`core.projects.KINDS`:
Creatures, NPCs, Items, Generators, Controllers (shown as Building blocks), Levers, Graphics, Placeholders,
Other), then `ALL`, which holds every row, whatever its kind - a weenie with no
model or no kind is reached there.

**Finding.** `Shelf.find` keeps the rows in one list with each name folded once,
and walks it once a keystroke: digits find WCIDs that start with them; anything
else finds names that hold every word typed, case ignored. 50,000 rows take a few
tens of milliseconds (`tests/test_encounter_add.py` times it). Own rows come first
(new, the project's, other folders), then base ACE's, each by WCID.

**Showing.** `RowsModel` is a table model over the rows found: the view asks for
the few rows in sight, every row is the same height (`SizeHintRole`), and a new
search is one model reset. A "placeholder" row may be put last.
"""
import json
import os
import threading
import zlib

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt

from . import projects as P

ALL = "All (by WCID or name)"
LIBRARIES = P.KINDS + (ALL,)


def shown(library):
    """A library as the drop-down says it ("Building blocks" for Controllers); `library_of`
    goes back, so what is stored (a picked library is kept in the settings) is the kind's own word."""
    return P.shown(library)


def library_of(text):
    return P.kind_name(text)


DEFAULT = {"creature": P.CREATURES, "item": P.ITEMS,      # the library a search starts in, until one is picked
           "npc": P.NPCS}
# what each kind is called on a row
ONE = {P.CREATURES: "Creature", P.NPCS: "NPC", P.ITEMS: "Item", P.GENERATORS: "Generator",
       P.CONTROLS: "Building block", P.LEVERS: "Lever", P.GRAPHICS: "Graphic", P.PLACEHOLDERS: "Placeholder",
       P.OTHER: "Other", "": ""}
NEW, PROJECT, READ, BASE, PCAP = ("new in this draft", "this project", "a folder read", "Base ACE",
                                  "Base ACE, PCAP data only")
_RANK = {NEW: 0, PROJECT: 1, READ: 2, BASE: 3, PCAP: 4}

_kept = {}                  # library identity -> base rows
_lock = threading.Lock()
KEPT_NAME = "base ace weenie kinds.json"
KEPT_VERSION = 1            # raised whenever what a row holds, or the kind rule, changes
_KEPT_MAGIC = b"ACTK base weenie kinds\n"


def _load_kept(path, key):
    """The rows kept at `path` for this library identity, or None: none kept, kept for
    another library or version, or the file damaged in any way."""
    try:
        with open(path, "rb") as fh:
            blob = fh.read()
    except OSError:
        return None
    body = blob[len(_KEPT_MAGIC) + 8:]       # another file's start fails the CRC below
    try:
        crc = int(blob[len(_KEPT_MAGIC):len(_KEPT_MAGIC) + 8], 16)
        if zlib.crc32(body) != crc:
            return None
        got = json.loads(body.decode("utf-8"))
        if got.get("version") != KEPT_VERSION or got.get("library") != key:
            return None
        return [(int(w), str(n), str(k), str(src)) for w, n, k, src in got["rows"]]
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def _save_kept(path, key, rows):
    """Keep the rows; nothing said when it cannot be written (the next run makes them again)."""
    from . import safewrite
    body = json.dumps({"version": KEPT_VERSION, "library": key, "rows": rows},
                      separators=(",", ":")).encode("utf-8")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_bytes(path, _KEPT_MAGIC + b"%08x" % zlib.crc32(body) + body)
    except OSError:
        pass


def base_rows(stock=None, should_stop=None, cache_root=None):
    """[(wcid, name, kind, source)] of every weenie in the base ACE library, by
    WCID; the work of a worker's thread (module docstring). Without a library,
    `stock` ({wcid: name}) with no kind, or nothing. `should_stop()` true between files
    ends it at once with nothing, and nothing kept. `cache_root`: the folder the rows
    are kept in on disk, read first."""
    from . import baselib
    from .weenie import index as ix
    try:
        lib = baselib.open()
        key = lib.identity()
    except (baselib.Missing, OSError):
        return sorted((int(w), str(n), "", BASE) for w, n in (stock or {}).items())
    with _lock:
        if key in _kept:
            return _kept[key]
    path = os.path.join(cache_root, KEPT_NAME) if cache_root else None
    got = _load_kept(path, key) if path else None
    if got is not None:
        with _lock:
            _kept[key] = got
        return got
    rows = {}
    for kind, source in (("pcap weenies", PCAP), ("weenies", BASE)):     # ACE-World's own last: it wins
        if not lib.has_kind(kind):
            continue
        names = dict(lib.list(kind))
        for wcid, raw in lib.each(kind):
            if should_stop is not None and should_stop():
                return []                   # stopped: nothing kept, the caller drops what it gets
            m = ix._WEENIE.search(raw)
            if not m:
                continue
            wtype = int(m.group(3))
            rows[int(wcid)] = (int(wcid), names.get(wcid) or "", P.weenie_kind(wtype, ix.facts_of(raw, wtype)),
                               source)
    out = [rows[w] for w in sorted(rows)]
    with _lock:
        _kept[key] = out
    if path:
        _save_kept(path, key, out)
    return out


def _within(path, folders):
    import os
    if not path:
        return False
    here = os.path.normcase(os.path.abspath(path))
    return any(here.startswith(os.path.join(os.path.normcase(os.path.abspath(f)), "")) for f in folders)


def folder_rows(enc, folders=(), new=()):
    """[(wcid, name, kind, source)] of a reader's weenies (`enc.parts`): new in the
    draft, in one of the project's `folders`, or in another folder read."""
    out = []
    for wcid, part in (enc.parts.items() if enc is not None else ()):
        source = NEW if wcid in new else PROJECT if _within(part.path, folders) else READ
        out.append((wcid, part.name or part.class_name or "", P.weenie_kind(part.type, part.facts), source))
    out.sort(key=lambda r: (_RANK[r[3]], r[0]))
    return out


class Shelf:
    """The rows one list picks from: own first, then base ACE's not already there."""

    def __init__(self, own=(), base=(), planned=None):
        """`planned` {WCID: library} the Plan's Kind of a row: a project's blank placeholder (kind
        Placeholders) is found in that library too, as well as in
        Placeholders and All; a row that is no placeholder any more is in its own."""
        self.planned = dict(planned or {})
        own = list(own)
        have = {r[0] for r in own}
        self.rows = own + [r for r in base if r[0] not in have]
        self._folded = [r[1].casefold() for r in self.rows]
        self._digits = [str(r[0]) for r in self.rows]
        self.counts = {lib: 0 for lib in LIBRARIES}
        for r in self.rows:
            if r[2] in self.counts:
                self.counts[r[2]] += 1
        self.counts[ALL] = len(self.rows)

    def find(self, text="", library=ALL):
        """The rows of a library that match what is typed, in the shelf's order."""
        text = str(text).strip()
        rows, mine = self.rows, library != ALL
        if text.isdigit():
            hit = (i for i, d in enumerate(self._digits) if d.startswith(text))
        elif text:
            words = text.casefold().split()
            folded = self._folded
            if len(words) == 1:
                w = words[0]
                hit = (i for i, f in enumerate(folded) if w in f)
            else:
                hit = (i for i, f in enumerate(folded) if all(w in f for w in words))
        else:
            hit = range(len(rows))
        if mine:
            plan = self.planned
            return [rows[i] for i in hit if rows[i][2] == library
                    or (rows[i][2] == P.PLACEHOLDERS and plan.get(rows[i][0]) == library)]
        return [rows[i] for i in hit]


class RowsModel(QAbstractTableModel):
    """The rows found, as a table: one reset a search, a fixed row height, and
    nothing made for a row until the view asks for it."""

    def __init__(self, headers, height, parent=None):
        super().__init__(parent)
        self.headers = list(headers)
        self.height = int(height)
        self.rows = []              # tuples of display texts, one a column
        self.values = []            # what each row stands for

    def set_rows(self, rows, values):
        self.beginResetModel()
        self.rows, self.values = list(rows), list(values)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return str(self.rows[index.row()][index.column()])
        if role == Qt.SizeHintRole:
            return QSize(-1, self.height)
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal and 0 <= section < len(self.headers):
            return self.headers[section]
        return None
