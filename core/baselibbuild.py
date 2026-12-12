"""Building the base ACE library: every stock file of ACE-World-16PY and its patches,
merged as the server sees them, in one read-only SQLite file. No Qt here.

`tools/build base library.py` is the command; `core/baselib.py` reads what this
writes. The logic lives here, not in the tool, so `tests/test_baselib.py` builds a
small library from bundled fixture files with exactly the code that builds the real
one.

**What goes in, and how a file is told.** Each repo root is walked in path order. A
file's kind is read from what it holds, never from its folder's name: the first
statement of every keyed file ACE's SQL writers produce is
``DELETE FROM `<table>` WHERE `<key column>` = <value>;`` (WeenieSQLWriter,
RecipeSQLWriter, LandblockInstanceWriter, ... under
`Source/ACE.Database/SQLFormatters/`), and `TABLES` maps that table to a kind and
its key. A `.es` file is an EmoteScript (the server never reads one; the toolkit
does), keyed by its path in the repo. A `.sql` file with rows but no keyed DELETE (the
patches' `Z Misc`: points of interest, the loot gem and colour tables) is kept whole
as "other tables", keyed by its file name. Anything else is skipped, with its reason.

Four folders are skipped by name, because what they are is the repos' own layout,
not content: `1-Base` (WorldBase.sql, the schema the server's own release ships),
`2-BaseUpdates` (schema changes), `compiled` (the batch files that concatenate the
repo into one script) and the patches' `zz-Cleanup` (one file of sweeping DELETEs
over every weenie's server-only property types; the patches' own
`compile-patches.bat` leaves it out, so a released world database never ran it).
`.git` is not walked at all.

**Merged as the server sees them.** The release is ACE-World's files and then the
patches' (`compile-world.bat`, `compile-patches.bat`): each keyed file deletes its key
and inserts it again, so a later file for the same key replaces the earlier one, and
a file that only deletes removes it. So roots are given most authoritative first (the
patches, then ACE-World, as `tools/build index.py`'s are) and applied last first;
within one root files go in path order, and two files there with the same key are
reported (the later wins). Every file walked ends with one fate - kept, replaced,
deleted by a patch, a delete applied, or skipped with a reason - and `Build.check`
refuses a build where the fates do not add up to the files walked.

**The PCAP supplement**. ACEmulator's older world, `ace-world`, was exported from packet
captures of retail and holds some weenies the two repos never took up. Given as
`supplement`, its weenies **whose WCID the merged library does not have** are kept as
a kind of their own, "pcap weenies" (`PCAP`) - never among "weenies", so everything
that reads the stock weenies reads exactly what a stock server's database has - and
every other file of it is skipped with its reason (a weenie the two repos have, or not
a weenie at all). It is a source like the others: its URL, commit, date and licence
are recorded, last.

**Carried PCAP weenies**. Given as `carried` - (the source as a library recorded it,
[`Carried`]) - in place of `supplement`, the PCAP entries of a library already built are
taken as they are: the same bytes, name, detail, row count and path, the same source
record. ace-world is then never walked, so `files walked` counts each carried entry once
and the fates add one of their own, `CARRIED`. A carried weenie whose WCID the merged
library now has is left out, as the supplement leaves it (`HAVE_IT`). So a library built
this way is the tool's own from the same commits but for the `meta` table's counts of
files (`files walked`, `files carried …`, and the supplement's skipped files, which are
not there) and the ace-world source's date, which keeps the form the carried library
wrote it in.

**Format.** One SQLite file (stdlib `sqlite3`). Entries are grouped by kind, in path
order (so like files sit together: a folder of levers, a folder of drudges), into
chunks of about `CHUNK` bytes, each compressed with LZMA; an entry is its chunk,
offset and length. Measured on the real repos (container, Nov 15): weenies in
chunks of 256KB compress about 25 to 1 against about 6 to 1 a file at a time, and a
chunk decodes in about half a millisecond. Nothing in the file says when it was
built: the sources' commits and commit dates are its only dates, entries and chunks
are written in a fixed order, and the file is VACUUMed, so the same inputs give the
same bytes on the same SQLite.

**Folders or archives.** A source is a folder (`root`, a clone, as the tool gives) or a
zip archive of one (`archive`, as GitHub's "Download a repository archive (zip)" gives
it: every file under one top folder, which is dropped), read in place without being
unpacked - the Base ACE update (`core/baseupdate.py`) builds from what it downloaded,
and on Windows an unpacked repo would meet paths that differ only in case and paths
longer than the system allows. Both are walked in the same order (a folder's own files
by name, then each folder under it by name), so the same files give the same library.
`tell(walked)`, if given, is called after each file walked; whatever it raises (a
Cancel) stops the build, and the readers are closed either way.
"""
import lzma
import os
import re
import sqlite3
import zipfile

from . import safewrite

FORMAT = 1
CHUNK = 256 * 1024
PRESET = 6

WEENIES, RECIPES, LANDBLOCKS, ENCOUNTERS = "weenies", "recipes", "landblocks", "encounters"
SPELLS, WIELDED, DEATH = "spells", "wielded treasure", "death treasure"
QUESTS, EVENTS, HOUSES = "quests", "events", "house portals"
OTHER, SCRIPTS = "other tables", "emote scripts"
PCAP = "pcap weenies"            # the supplement's: from PCAP data alone, in no stock database

# table its first DELETE names -> (kind, key column)
TABLES = {
    "weenie": (WEENIES, "class_Id"),
    "recipe": (RECIPES, "id"),
    "landblock_instance": (LANDBLOCKS, "landblock"),
    "encounter": (ENCOUNTERS, "landblock"),
    "spell": (SPELLS, "id"),
    "treasure_wielded": (WIELDED, "treasure_Type"),
    "treasure_death": (DEATH, "treasure_Type"),
    "quest": (QUESTS, "name"),
    "event": (EVENTS, "name"),
    "house_portal": (HOUSES, "house_Id"),
}
# kinds in the order they are listed, with what each is, in words
KINDS = (
    (WEENIES, "Weenies", True),
    (RECIPES, "Recipes and their cook book rows", True),
    (LANDBLOCKS, "Landblock instances", True),
    (ENCOUNTERS, "Encounters (outdoor spawns)", True),
    (SPELLS, "Spells", True),
    (WIELDED, "Wielded treasure tables", True),
    (DEATH, "Death treasure tables", True),
    (QUESTS, "Quests", False),
    (EVENTS, "Events", False),
    (HOUSES, "House portals", True),
    (OTHER, "Other tables", False),
    (SCRIPTS, "EmoteScript files", False),
    (PCAP, "Weenies from PCAP data alone (not in a stock server's database)", True),
)
SKIP_DIRS = {
    "1-Base": "the schema, which ACE's release ships with the server",
    "2-BaseUpdates": "schema changes",
    "compiled": "the batch files that join the repo into one script",
    "zz-Cleanup": "sweeping deletes over every weenie, left out of the patches' own compile",
}

NOT_A_WEENIE = "the PCAP supplement adds weenies alone"
HAVE_IT = "a PCAP copy of a weenie the library already has"
KEPT, REPLACED, DELETED, APPLIED = "kept", "replaced", "deleted by a patch", "a delete applied"
CARRIED = "carried from a library already built"

_KEYED = re.compile(r"\A\s*(?:/\*.*?\*/\s*)*DELETE\s+FROM\s+`(\w+)`\s+WHERE\s+`(\w+)`\s*=\s*"
                    r"(0x[0-9A-Fa-f]+|-?\d+|'(?:[^'\\]|''|\\.)*')\s*;", re.S)
_ROWS = re.compile(r"\b(?:INSERT|REPLACE)\s+INTO\b", re.I)
_INSERT = re.compile(r"^\s*(?:INSERT|REPLACE)\s+INTO\s+`(\w+)`", re.I)
_TUPLE = re.compile(r"^(?:VALUES\s*|\s*,\s*)\(")
_NAME = re.compile(r"^(?:VALUES\s*|\s*,\s*)\(\s*\d+,\s*1,\s*'((?:[^'\\]|''|\\.)*)'\)", re.M)
_CLASS = re.compile(r"INSERT\s+INTO\s+`weenie`[^\n]*\n\s*VALUES\s*\(\s*\d+,\s*'((?:[^'\\]|''|\\.)*)'")
_LEAD = re.compile(r"^\d+\s*")
_DELETED = re.compile(r"\s*-\s*DELETED$", re.I)


LICENCES = {"GNU AFFERO GENERAL PUBLIC LICENSE": "AGPL-3.0"}


class BuildError(Exception):
    pass


def licence_of(text):
    """A repo's licence from its LICENSE file's text: the first line that is not blank,
    named short when it is one this knows ("AGPL-3.0")."""
    first = next((ln.strip() for ln in (text or "").splitlines() if ln.strip()), "")
    return LICENCES.get(first, first)


class _Folder:
    """A source that is a folder on disk."""

    def __init__(self, root):
        self.root = root

    def files(self):
        out = []
        for dp, dn, fn in os.walk(self.root):
            dn[:] = sorted(d for d in dn if d != ".git")
            for f in sorted(fn):
                p = os.path.join(dp, f)
                out.append(os.path.relpath(p, self.root).replace(os.sep, "/"))
        return out

    def read(self, rel):
        with open(os.path.join(self.root, rel), "rb") as fh:
            return fh.read()

    def close(self):
        pass


class _Archive:
    """A source that is a zip of a repo: everything under one top folder, dropped."""

    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        try:
            names = [i.filename for i in self.zip.infolist() if not i.is_dir()]
            tops = {n.split("/", 1)[0] for n in names}
            if len(tops) != 1 or any("/" not in n for n in names):
                raise BuildError(f"{os.path.basename(path)} does not hold one repo's folder")
            self.top = tops.pop() + "/"
            self.names = {n[len(self.top):]: n for n in names}
        except BaseException:
            self.zip.close()
            raise

    def files(self):
        # the order os.walk gives a folder: its own files by name, then each folder by name
        tree = {}
        for rel in self.names:
            node = tree
            parts = rel.split("/")
            for d in parts[:-1]:
                node = node.setdefault(d + "/", {})
            node[parts[-1]] = None
        out = []

        def walk(node, at):
            for name in sorted(k for k, v in node.items() if v is None):
                out.append(at + name)
            for name in sorted(k for k, v in node.items() if v is not None):
                if name != ".git/":
                    walk(node[name], at + name)
        walk(tree, "")
        return out

    def read(self, rel):
        return self.zip.read(self.names[rel])

    def close(self):
        self.zip.close()


def reader(source):
    """The files of a source: its `archive` (a zip) if it has one, else its `root` folder."""
    return _Archive(source["archive"]) if source.get("archive") else _Folder(source["root"])


def _unquote(s):
    if s.startswith("'"):
        return re.sub(r"''|\\(.)", lambda m: m.group(1) or "'", s[1:-1])
    return int(s, 16) if s.lower().startswith("0x") else int(s)


def classify(data, rel):
    """(kind, key, deletes only) for one file's bytes, or (None, why, False)."""
    name = rel.rsplit("/", 1)[-1]
    if name.lower().endswith(".es"):
        return SCRIPTS, rel, False
    if not name.lower().endswith(".sql"):
        return None, "not SQL", False
    head = data[:4096].decode("utf-8", "replace")
    m = _KEYED.match(head)
    if m and m.group(1) in TABLES and m.group(2) == TABLES[m.group(1)][1]:
        kind = TABLES[m.group(1)][0]
        return kind, _unquote(m.group(3)), not _ROWS.search(data.decode("utf-8", "replace"))
    if _ROWS.search(data.decode("utf-8", "replace")):
        return OTHER, name[:-4], False
    return None, "no rows and no table the library keeps", False


def rows_of(text, table):
    """How many rows the file inserts into `table` (its main table): a landblock's
    instances, a treasure table's rows, a recipe's one row."""
    n, current = 0, None
    for line in text.splitlines():
        m = _INSERT.match(line)
        if m:
            current = m.group(1).lower()
            line = line[m.end():]
            if "VALUES" not in line:
                continue
            line = line[line.index("VALUES"):]
        if current == table and _TUPLE.match(line):
            n += 1
    return n


def describe(kind, key, rel, text):
    """(display name, detail) for an entry."""
    stem = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    if kind == WEENIES:
        m = _NAME.search(text)
        c = _CLASS.search(text)
        cls = _unquote("'" + c.group(1) + "'") if c else ""
        return (_unquote("'" + m.group(1) + "'") if m else cls), cls
    if kind in (QUESTS, EVENTS):
        return key, ""
    if kind in (OTHER, SCRIPTS):
        return stem, ""
    if kind in (LANDBLOCKS, ENCOUNTERS):
        return "", f"0x{key:04X}"
    return _DELETED.sub("", _LEAD.sub("", stem)), ""


class Carried:
    """One PCAP entry of a library already built, to carry as it is (`Build(carried=...)`)."""
    __slots__ = ("key", "name", "detail", "rows", "rel", "data")

    def __init__(self, key, name, detail, rows, rel, data):
        self.key, self.name, self.detail, self.rows, self.rel, self.data = key, name, detail, rows, rel, data


class Entry:
    __slots__ = ("kind", "key", "source", "rel", "data", "name", "detail", "rows")


class Build:
    """The merged entries of the roots given, and the fate of every file walked.

    `sources`: one dict a root, most authoritative first, each with `root` (the
    folder) and what is recorded of it: `name`, `url`, `commit`, `date`, `licence`."""

    def __init__(self, sources, supplement=None, tell=None, carried=None):
        self.sources = list(sources)
        self.entries = {}          # (kind, key) -> Entry
        self.fates = {}            # (source index, rel) -> fate
        self.walked = 0
        self.notes = []            # same key twice in one root, and the like
        self._tell = tell or (lambda _walked: None)
        for i in reversed(range(len(sources))):
            self._apply(i)
        if supplement is not None:
            self.sources.append(supplement)
            self._supplement(len(self.sources) - 1)
        if carried is not None:
            source, entries = carried
            self.sources.append(source)
            self._carry(len(self.sources) - 1, entries)

    def _walk(self, i):
        """(rel, its reader) for every file of source i, in walking order; each file
        counted as walked, and told once it has been dealt with."""
        src = reader(self.sources[i])
        try:
            for rel in src.files():
                self.walked += 1
                yield rel, src
                self._tell(self.walked)
        finally:
            src.close()

    def _supplement(self, i):
        """The PCAP supplement (module docstring): its weenies the merged library
        lacks, as `PCAP` entries; every other file skipped, saying why."""
        for rel, src in self._walk(i):
            parts = rel.split("/")
            skip = next((why for folder, why in SKIP_DIRS.items() if folder in parts[:-1]), None)
            if skip:
                self.fates[(i, rel)] = "skipped: " + skip
                continue
            data = src.read(rel)
            kind, key, delete_only = classify(data, rel)
            if kind != WEENIES or delete_only:
                self.fates[(i, rel)] = "skipped: " + NOT_A_WEENIE
                continue
            if (WEENIES, key) in self.entries:
                self.fates[(i, rel)] = "skipped: " + HAVE_IT
                continue
            if (PCAP, key) in self.entries:
                self.notes.append(f"{self.sources[i]['name']}: {rel} has the same WCID as "
                                  f"{self.entries[(PCAP, key)].rel}; the first is kept")
                self.fates[(i, rel)] = "skipped: " + HAVE_IT
                continue
            e = Entry()
            e.kind, e.key, e.source, e.rel, e.data = PCAP, key, i, rel, data
            text = data.decode("utf-8", "replace")
            e.name, e.detail = describe(WEENIES, key, rel, text)
            e.rows = rows_of(text, "weenie")
            self.entries[(PCAP, key)] = e
            self.fates[(i, rel)] = KEPT

    def _carry(self, i, entries):
        """PCAP entries of a library already built (module docstring), each counted as a
        file walked: kept as they are, unless the merged library now has the WCID."""
        for c in entries:
            self.walked += 1
            if (WEENIES, c.key) in self.entries or (PCAP, c.key) in self.entries:
                self.fates[(i, c.rel)] = "skipped: " + HAVE_IT
            else:
                e = Entry()
                e.kind, e.key, e.source, e.rel, e.data = PCAP, c.key, i, c.rel, c.data
                e.name, e.detail, e.rows = c.name, c.detail, c.rows
                self.entries[(PCAP, c.key)] = e
                self.fates[(i, c.rel)] = CARRIED
            self._tell(self.walked)

    def _apply(self, i):
        seen = {}
        for rel, src in self._walk(i):
            parts = rel.split("/")
            skip = next((SKIP_DIRS[p] for p in parts[:-1] if p in SKIP_DIRS), None)
            if skip:
                self.fates[(i, rel)] = "skipped: " + skip
                continue
            data = src.read(rel)
            kind, key, delete_only = classify(data, rel)
            if kind is None:
                self.fates[(i, rel)] = "skipped: " + key
                continue
            k = (kind, key)
            if k in seen:
                self.notes.append(f"{self.sources[i]['name']}: {rel} has the same "
                                  f"{kind} key as {seen[k]}; the later file wins")
            seen[k] = rel
            old = self.entries.pop(k, None)
            if old is not None:
                self.fates[(old.source, old.rel)] = DELETED if delete_only else REPLACED
            if delete_only:
                self.fates[(i, rel)] = APPLIED
                continue
            e = Entry()
            e.kind, e.key, e.source, e.rel, e.data = kind, key, i, rel, data
            text = data.decode("utf-8", "replace")
            e.name, e.detail = describe(kind, key, rel, text)
            table = next((t for t, (kk, _) in TABLES.items() if kk == kind), None)
            e.rows = rows_of(text, table) if table else 0
            self.entries[k] = e
            self.fates[(i, rel)] = KEPT

    def tally(self):
        """{fate: count}, every file walked counted once."""
        out = {}
        for fate in self.fates.values():
            out[fate] = out.get(fate, 0) + 1
        return out

    def counts(self):
        out = {}
        for kind, _ in self.entries:
            out[kind] = out.get(kind, 0) + 1
        return out

    def check(self):
        """Refuse a build whose fates do not account for every file walked."""
        if len(self.fates) != self.walked:
            raise BuildError(f"{self.walked} files walked, {len(self.fates)} accounted for")
        kept = sum(1 for f in self.fates.values() if f in (KEPT, CARRIED))
        if kept != len(self.entries):
            raise BuildError(f"{kept} files kept, {len(self.entries)} entries")

    def ordered(self):
        """Entries in the order they are chunked: by kind, then by source and path."""
        order = {k: n for n, (k, _, _) in enumerate(KINDS)}
        return sorted(self.entries.values(), key=lambda e: (order[e.kind], e.source, e.rel))

    def write(self, path, chunk=CHUNK, preset=PRESET):
        """Write the library to `path` (replaced whole; written beside it first)."""
        self.check()
        tmp, fd = safewrite.make_temp(path)       # a name of this write's own: two builds never share one
        os.close(fd)                              # SQLite opens the empty file itself
        try:
            db = sqlite3.connect(tmp)
            try:
                self._fill(db, chunk, preset)
                db.commit()
                db.execute("VACUUM")
            finally:
                db.close()
            safewrite.replace(tmp, path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def _fill(self, db, chunk, preset):
        db.executescript("""
            PRAGMA page_size = 4096;
            CREATE TABLE meta (name TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID;
            CREATE TABLE source (id INTEGER PRIMARY KEY, name TEXT, url TEXT,
                                 commit_id TEXT, date TEXT, licence TEXT);
            CREATE TABLE kind (id INTEGER PRIMARY KEY, kind TEXT, label TEXT,
                               numeric INTEGER, count INTEGER);
            CREATE TABLE folder (id INTEGER PRIMARY KEY, source INTEGER, path TEXT);
            CREATE TABLE chunk (id INTEGER PRIMARY KEY, data BLOB);
            CREATE TABLE entry (kind INTEGER, key, name TEXT, detail TEXT, rows INTEGER,
                                folder INTEGER, file TEXT, chunk INTEGER, start INTEGER,
                                length INTEGER, PRIMARY KEY (kind, key)) WITHOUT ROWID;
        """)
        db.execute(f"PRAGMA user_version = {FORMAT}")
        tally = self.tally()
        meta = {"format": str(FORMAT), "chunk": str(chunk), "compression": f"lzma {preset}",
                "files walked": str(self.walked)}
        meta.update({"files " + f: str(n) for f, n in tally.items()})
        db.executemany("INSERT INTO meta VALUES (?, ?)", sorted(meta.items()))
        db.executemany("INSERT INTO source VALUES (?, ?, ?, ?, ?, ?)",
                       [(i, s.get("name", ""), s.get("url", ""), s.get("commit", ""),
                         s.get("date", ""), s.get("licence", ""))
                        for i, s in enumerate(self.sources)])
        counts = self.counts()
        db.executemany("INSERT INTO kind VALUES (?, ?, ?, ?, ?)",
                       [(n, k, label, int(num), counts.get(k, 0))
                        for n, (k, label, num) in enumerate(KINDS)])
        kid = {k: n for n, (k, _, _) in enumerate(KINDS)}
        folders = {}
        for e in sorted(self.entries.values(), key=lambda e: (e.source, e.rel)):
            folders.setdefault((e.source, e.rel.rpartition("/")[0]), len(folders))
        db.executemany("INSERT INTO folder VALUES (?, ?, ?)",
                       [(n, src, f) for (src, f), n in folders.items()])
        rows, buf, cid, kind = [], [], 0, None

        def flush():
            nonlocal buf, cid
            if buf:
                db.execute("INSERT INTO chunk VALUES (?, ?)",
                           (cid, lzma.compress(b"".join(buf), preset=preset)))
                cid += 1
                buf = []

        size = 0
        for e in self.ordered():
            if e.kind != kind or size >= chunk:
                flush()
                kind, size = e.kind, 0
            folder, _, file = e.rel.rpartition("/")
            rows.append((kid[e.kind], e.key, e.name, e.detail, e.rows,
                         folders[(e.source, folder)], file, cid, size, len(e.data)))
            buf.append(e.data)
            size += len(e.data)
        flush()
        rows.sort(key=lambda r: (r[0], r[1]))
        db.executemany("INSERT INTO entry VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
