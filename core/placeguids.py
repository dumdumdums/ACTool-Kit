"""The landblock instance GUIDs a server's own landblock files already use, so a new
instance is never given one of them. No Qt.

**Why.** A new instance's GUID is picked as ACE's own content commands pick one
(core/placeedit.py, `Building.next_guid`): one past the highest of the landblock's
instances, else the first number in its range no instance has. ACE counts the
instances in its database; here the rows loaded stand in for that, and a GUID used
only in a file on the server - another copy of the landblock, an older one, a file
of his own - would be handed out again. The GUID is the table's primary key
(Database/Base/WorldBase.sql:120, 133), so a second row with it will not go into
the database, and it is the spawned object's own GUID
(ACE.Server/Factories/WorldObjectFactory.cs:293-302).

**What counts as taken on a landblock.** Every `landblock_instance` row in the
folders whose cell is on that landblock (obj_Cell_Id >> 16, WorldBase.sql:121), and
every GUID - an instance's, or a parent's or child's named in a
`landblock_instance_link` row (WorldBase.sql:145-154) - that lies in the
landblock's static range, 0x7LLLL000-0x7LLLLFFF (DeveloperContentCommands.cs:
1503-1535). The rows are read with `core.placement`'s own reader, so a GUID is
whatever that reader reads in any file it reads.

**Where the work happens.** On the Landblock editor's worker thread, never the
window's. A file holding no `landblock_instance` text is passed over unparsed (a
weenie folder pointed at by mistake costs a read of each file, not a parse). What
each file gave is kept per folder in the cache folder, keyed by the file's size and
mtime (in nanoseconds), the way core/weenie/index.py keeps its index, so a folder
read again re-reads only what changed.

**A file that will not read** - it cannot be opened, is not UTF-8, is over the
parser's size limit, or holds SQL the reader gives up on part way - is counted and
named (`unread`), with what was read from it before it stopped kept.

**Which file holds a landblock** (`read_base`, `BaseIndex`) - for the map filling
itself from base ACE's landblock files. It is asked of the rows, not of a file's
name: the same reading of a file (`read_file`) gives each instance's cell, and a
file holds the landblocks its instances' cells are on. Folders are taken in the
order given and **the first folder that has a landblock wins** (the patches listed
before ACE-World, as `tools/build_index.py`'s roots are most-authoritative first);
within a folder, the first file found (a folder's own files in name order, then its
subfolders'). This is the worker's work too. What
is kept per folder is its own, smaller cache - each file's size, mtime and
{landblock: instances}, not every row's place - so a folder of hundreds of
thousands of instances is read back as one short entry a file; it is keyed and
invalidated the same way.
"""
import hashlib
import json
import os
import re
import struct

from core import placement as P
from core import safewrite
from core.weenie.sqlread import MAX_FILE_BYTES, SqlParseError, read_text

STATIC_FIRST = 0x70000000
CACHE_VERSION = 1
BASE_CACHE_VERSION = 1
INSTANCE, LINK = "instance", "link"
PLACE = ("origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X", "angles_Y", "angles_Z")
_HAS_INSTANCES = re.compile(rb"landblock_instance", re.I)


def static_landblock(guid):
    """The landblock whose static range a GUID is in, or None for a GUID in none."""
    if not isinstance(guid, int) or (guid & 0xF0000000) != STATIC_FIRST:
        return None
    return (guid >> 12) & 0xFFFF


def _single(v):
    return struct.unpack("<f", struct.pack("<f", float(v)))[0]


def place_of(text):
    """(cell, x, y, z, w, ax, ay, az) of a row's texts, each number as the single
    ACE holds it, so the same place written two ways is the same; None if a field
    is not a number."""
    cell = P.value_of(text.get("obj_Cell_Id"))
    vals = [P.value_of(text.get(c)) for c in PLACE]
    if not isinstance(cell, int) or not all(isinstance(v, (int, float))
                                            and not isinstance(v, bool) for v in vals):
        return None
    return (cell,) + tuple(_single(v) for v in vals)


class Seen:
    """One place a GUID is used in the server's files."""
    __slots__ = ("guid", "kind", "path", "line", "wcid", "place")

    def __init__(self, guid, kind, path, line, wcid=None, place=None):
        self.guid, self.kind, self.path, self.line = guid, kind, path, line
        self.wcid, self.place = wcid, place

    def where(self):
        return f"{os.path.basename(self.path)} line {self.line}"

    def same_row(self, text):
        """Whether a row's texts are this instance: the same weenie and place."""
        return (self.kind == INSTANCE and self.wcid == P.value_of(text.get("weenie_Class_Id"))
                and self.place is not None and self.place == place_of(text))


def read_file(path):
    """([[guid, kind, line, wcid, place]], why it did not read whole or None)."""
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return [], f"over the {MAX_FILE_BYTES / 1e6:g} MB a file may be"
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as err:
        return [], f"could not be opened - {err.strerror or err}"
    if not _HAS_INSTANCES.search(raw):
        return [], None
    try:
        text, _nl = read_text(path)
    except (OSError, UnicodeDecodeError, ValueError, SqlParseError) as err:
        return [], f"could not be read - {err}"
    got = P.read_sql(text, path)
    out = []
    for row in got.instances:
        guid = row.value("guid")
        if isinstance(guid, int):
            place = place_of(row.text)
            out.append([guid, INSTANCE, row.line, row.value("weenie_Class_Id"),
                        list(place) if place is not None else None])
    for row in got.links:
        for col in ("parent_GUID", "child_GUID"):
            guid = row.value(col)
            if isinstance(guid, int):
                out.append([guid, LINK, row.line, None, None])
    why = None
    if got.problems:
        why = got.problems[0].split(": ", 1)[-1]
        if len(got.problems) > 1:
            why += f" (and {len(got.problems) - 1} more)"
    return out, why


class ServerGuids:
    """What the server folders use: `by_guid` {guid: [Seen]}, `files` read, and
    `unread` [(path, why)] for each file that did not read whole."""

    def __init__(self, folders=()):
        self.folders = list(folders)
        self.by_guid = {}
        self.files = 0
        self.unread = []
        self._taken = {}                # landblock -> its GUIDs

    def add(self, path, entries):
        for guid, kind, line, wcid, place in entries:
            self.by_guid.setdefault(guid, []).append(
                Seen(guid, kind, path, line, wcid, tuple(place) if place else None))
            lb = static_landblock(guid)
            if lb is not None:
                self._taken.setdefault(lb, set()).add(guid)
            if kind == INSTANCE and place:
                self._taken.setdefault((place[0] >> 16) & 0xFFFF, set()).add(guid)

    def taken(self, landblock):
        """Every GUID the folders use on the landblock."""
        return self._taken.get(landblock, set())

    def seen(self, guid):
        return self.by_guid.get(guid, [])


def _cache_path(folder, root):
    full = os.path.abspath(folder)
    safe = re.sub(r"[^0-9A-Za-z]+", "-", full).strip("-")
    stamp = hashlib.sha1(full.encode("utf-8")).hexdigest()[:10]
    return os.path.join(root, f"{safe[-60:]}-{stamp}.json")


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return {}
    if isinstance(blob, dict) and blob.get("version") == CACHE_VERSION \
            and isinstance(blob.get("files"), dict):
        return blob["files"]
    return {}


def _save(path, files):
    """Never raises: a folder that cannot be cached is read again, not lost."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_text(path, json.dumps({"version": CACHE_VERSION, "files": files}))
    except (OSError, ValueError, TypeError):
        pass


def sql_files(folder):
    """Every .sql file under a folder, in a stable order, skipping dot-folders."""
    for dirpath, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for name in sorted(names):
            if name.lower().endswith(".sql"):
                yield os.path.join(dirpath, name)


def _each_file(folders, cache_root, should_stop, on_progress, load, save, read):
    """Every .sql file under the folders, each read once and then kept: yields
    (folder, path, what `read(path)` gave or the cache kept, why it did not read
    whole or None). A folder that is not there, or a file that cannot be seen, is
    yielded with a path of None or a reading of None. What `read` gives must go
    into JSON; `load` and `save` are the cache's own."""
    for folder in folders:
        if should_stop is not None and should_stop():
            break
        if not os.path.isdir(folder):
            yield folder, None, None, "the folder is not there"
            continue
        cache_file = _cache_path(folder, cache_root) if cache_root else None
        old = load(cache_file) if cache_file else {}
        new, changed = {}, False
        paths = list(sql_files(folder))
        for i, path in enumerate(paths, 1):
            if should_stop is not None and should_stop():
                break
            try:
                st = os.stat(path)
            except OSError as err:
                yield folder, path, None, f"could not be opened - {err.strerror or err}"
                continue
            kept = old.get(path)
            if kept is not None and len(kept) == 4 and kept[0] == st.st_size \
                    and kept[1] == st.st_mtime_ns:
                entries, why = kept[2], kept[3]
            else:
                entries, why = read(path)
                changed = True
            new[path] = [st.st_size, st.st_mtime_ns, entries, why]
            yield folder, path, entries, why
            if on_progress is not None and i % 200 == 0:
                on_progress(i, len(paths))
        if cache_file and (changed or len(new) != len(old)):
            save(cache_file, new)


def read_folders(folders, cache_root=None, should_stop=None, on_progress=None):
    """A ServerGuids of every .sql file under the folders. A folder that is not
    there is counted as a file that did not read, by its own name."""
    out = ServerGuids(folders)
    for folder, path, entries, why in _each_file(folders, cache_root, should_stop,
                                                 on_progress, _load, _save, read_file):
        if entries is None:
            out.unread.append((path or folder, why))
            continue
        out.files += 1
        out.add(path, entries)
        if why is not None:
            out.unread.append((path, why))
    return out


# ---- which file holds a landblock: base ACE's landblock files ------------------
def landblocks_of(entries):
    """{landblock: how many instances} of one file's entries (`read_file`)."""
    out = {}
    for _guid, kind, _line, _wcid, place in entries:
        if kind == INSTANCE and place:
            lb = (int(place[0]) >> 16) & 0xFFFF
            out[lb] = out.get(lb, 0) + 1
    return out


class BaseFile:
    """The file a landblock's base placements are read from."""
    __slots__ = ("landblock", "path", "folder", "count", "others", "twins")

    def __init__(self, landblock, path, folder, count):
        self.landblock, self.path, self.folder, self.count = landblock, path, folder, count
        self.others = []                # files passed over: a later folder's, or a later name
        self.twins = []                 # those of them in the very folder that won

    def said(self):
        """"02D9.sql in <folder>"."""
        return f"{os.path.basename(self.path)} in {self.folder}"

    def also(self):
        """What else holds this landblock, in words, or "". Two files in one folder
        is a fault to look at (the server runs both, and the later deletes what the
        earlier placed); a later folder's copy is what listing folders in order is
        for, and is only mentioned."""
        later = [p for p in self.others if p not in self.twins]
        out = []
        if self.twins:
            names = ", ".join(os.path.basename(p) for p in self.twins[:3])
            more = f" and {len(self.twins) - 3} more" if len(self.twins) > 3 else ""
            out.append(f"WARNING: the same folder has this landblock in {names}{more} too; "
                       f"the first found was used")
        if later:
            out.append(f"{len(later)} later folder's cop{'y' if len(later) == 1 else 'ies'} "
                       f"passed over")
        return "; ".join(out)


class BaseIndex:
    """Which file holds each landblock: `of(landblock)` is a BaseFile or None;
    `files` read; `unread` [(path, why)]."""

    def __init__(self, folders=()):
        self.folders = list(folders)
        self.where = {}
        self.files = 0
        self.unread = []

    def add(self, folder, path, counts):
        for lb, n in counts.items():
            have = self.where.get(lb)
            if have is None:
                self.where[lb] = BaseFile(lb, path, folder, n)
            else:
                have.others.append(path)
                if folder == have.folder:
                    have.twins.append(path)

    def of(self, landblock):
        return self.where.get(landblock)


def _load_base(path):
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return {}
    if isinstance(blob, dict) and blob.get("base") == BASE_CACHE_VERSION \
            and isinstance(blob.get("files"), dict):
        return blob["files"]
    return {}


def _save_base(path, files):
    """Never raises, as `_save`."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safewrite.write_text(path, json.dumps({"base": BASE_CACHE_VERSION, "files": files}))
    except (OSError, ValueError, TypeError):
        pass


def _base_of_file(path):
    """`read_file`, kept as {landblock: instances} with the landblock as JSON's
    text key."""
    entries, why = read_file(path)
    return {str(lb): n for lb, n in landblocks_of(entries).items()}, why


def read_base_library(lib, folders):
    """A BaseIndex of the base ACE library's landblock entries: each is one file,
    keyed by the landblock its first statement deletes (core/baselibbuild.py), with
    its instance count as the builder counted it. One read of the entry table: no
    text is decoded until a landblock is picked. `folders` is what the index is for
    (the `[LIBRARY]` the panel asked with), kept so a late answer can be told."""
    from . import baseace
    out = BaseIndex(folders)
    where = baseace.library_said()
    paths = lib.paths(baseace.LANDBLOCKS)
    for key, _name, _detail, n in lib.rows(baseace.LANDBLOCKS):
        out.files += 1
        out.add(where, baseace.LibPath(baseace.LANDBLOCKS, key, paths[key]), {int(key): n})
    return out


def read_base(folders, cache_root=None, should_stop=None, on_progress=None):
    """A BaseIndex of every .sql file under the folders, the first folder that has
    a landblock winning. A folder that is not there is named in `unread`."""
    out = BaseIndex(folders)
    for folder, path, counts, why in _each_file(folders, cache_root, should_stop,
                                                on_progress, _load_base, _save_base,
                                                _base_of_file):
        if counts is None:
            out.unread.append((path or folder, why))
            continue
        out.files += 1
        out.add(folder, path, {int(lb): n for lb, n in counts.items()})
        if why is not None:
            out.unread.append((path, why))
    return out
