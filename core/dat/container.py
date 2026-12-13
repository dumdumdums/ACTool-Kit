"""The dat file as a file system: header, directory tree, and block chains.

`client_portal.dat` is one file holding tens of thousands of others. Three things
make it its own format rather than an archive:

**The header is at 0x140, not 0**. The first 320 bytes are the client's own disk
cache record. `DatDatabase.DAT_HEADER_OFFSET` in ACE.

**Every file is a chain of blocks, and the chain is interleaved with the data.**
A block is `block_size` bytes; its first four are the offset of the *next* block,
or 0 at the end, so each block carries `block_size - 4` bytes of payload. A file's
bytes are therefore scattered through the dat and have to be walked, not sliced.

**The directory is a B-tree of those chains.** Each node is itself read through
the block chain, and holds up to 0x3E branch offsets, a count, and that many
entries of six uints. A node is a leaf when its first branch is 0; otherwise it
has `count + 1` children, and the entries sit between them.

Nothing here knows what any file *is*: that belongs to the readers for each type.
This part only has to be exactly right, because every one of them is built on it.
"""
import bisect
import os
import struct
import threading
from dataclasses import dataclass

HEADER_OFFSET = 0x140
BRANCH_COUNT = 0x3E
ENTRY_SIZE = 4 * 6
# 0x3E branches, a count, and 0x3D entries - the largest a node can be
DIRECTORY_SIZE = (4 * BRANCH_COUNT) + 4 + (ENTRY_SIZE * 0x3D)

# Header fields, in order, from DatDatabaseHeader.Unpack
_HEADER = struct.Struct("<15I16sI")

# `file_type` is not a type. Every dat carries 0x5442 - "BT", for the B-tree -
# and what distinguishes a portal dat from a cell dat is `data_set`. A real
# client_portal.dat was the only way to find that out, and a finder that filtered
# on file_type rejected every genuine dat it was shown.
MAGIC = 0x5442

PORTAL, CELL, LANGUAGE, HIGHRES = 1, 2, 3, 4


class DatError(Exception):
    """The file is not a dat, or its structure does not hold together."""


@dataclass(frozen=True)
class Entry:
    """One file inside the dat."""
    object_id: int
    offset: int
    size: int
    date: int
    iteration: int

    @property
    def kind(self):
        """The top byte, which is what decides a portal file's type."""
        return self.object_id >> 24


@dataclass
class Header:
    file_type: int
    block_size: int
    file_size: int
    data_set: int
    data_subset: int
    free_head: int
    free_tail: int
    free_count: int
    btree: int
    new_lru: int
    old_lru: int
    use_lru: bool
    master_map_id: int
    engine_pack_version: int
    game_pack_version: int
    version_major: bytes
    version_minor: int


def read_header(blob):
    """The header out of the first bytes of a dat."""
    if len(blob) < HEADER_OFFSET + _HEADER.size:
        raise DatError("too short to hold a dat header")
    got = _HEADER.unpack_from(blob, HEADER_OFFSET)
    return Header(
        file_type=got[0], block_size=got[1], file_size=got[2],
        data_set=got[3], data_subset=got[4],
        free_head=got[5], free_tail=got[6], free_count=got[7], btree=got[8],
        new_lru=got[9], old_lru=got[10], use_lru=bool(got[11]),
        master_map_id=got[12],
        # Two version numbers sit between the master map id and the 16-byte
        # version GUID. Skipping them puts the GUID eight bytes early, which
        # looks like a plausible-but-wrong GUID rather than like an error.
        engine_pack_version=got[13], game_pack_version=got[14],
        version_major=got[15], version_minor=got[16])


class Dat:
    """An open dat file: its header, its directory, and its bytes.

    **Read, not memory-mapped.** Mapping the file and touching it a block at a
    time looks ideal and is not: a dat's blocks are scattered, so every 1KB read
    faults in a page and the kernel reads ahead around it - 128KB on Linux,
    similar on Windows. Walking the directory and reading 20,684 texture headers
    that way put 900MB into the process's working set, which is what Task
    Manager shows the person, and what made opening the icon browser look like
    it had loaded the whole client.

    The same reads through a file handle cost 50MB, because the readahead lands
    in the operating system's cache rather than in this program. Positioned
    reads are also what lets a background thread decode while the window stays
    live: each thread gets its own handle, so no two seeks can cross.
    """

    def __init__(self, path):
        self.path = path
        if not os.path.exists(path):
            raise DatError(f"no dat file at {path}")
        self.size = os.path.getsize(path)
        # One handle per thread, keyed by threading.get_ident() - not held in a
        # threading.local. See _handle for why that difference matters.
        self._by_thread = {}
        self._handles = []
        self._lock = threading.Lock()
        self._closed = False
        self.header = read_header(self._read_at(0, HEADER_OFFSET + _HEADER.size))
        if self.header.block_size == 0 or self.header.block_size > 0x10000:
            self.close()
            raise DatError(
                f"block size {self.header.block_size} is not a dat's "
                f"(this is usually not a dat file at all)")
        self.files = {}
        try:
            self._walk(self.header.btree, set())
        except DatError:
            self.close()
            raise

    # ---- bytes ---------------------------------------------------------------
    def _handle(self):
        """This thread's own file handle, opened the first time it reads.

        Keyed by threading.get_ident() rather than kept in a threading.local.
        A threading.local only lasts for a thread Python started. The icon
        decoder runs on a QThread, and each queued slot call enters Python with
        a fresh thread state, so the local was empty on every call: 200 slot
        calls on one QThread found it empty 200 times, while get_ident()
        returned one value throughout. Every decode opened another handle on
        the 926MB dat and appended it to _handles, where it stayed open.

        Measured: 601 handles for 600 icons. On Windows, Python's descriptor
        table stops at 8,192, so the panel decoded 8,134 icons and then every
        read failed - 15,200 "would not decode", nothing on screen after the
        first stretch, and resident memory past 1.1GB from the read buffers.
        """
        key = threading.get_ident()
        fh = self._by_thread.get(key)
        if fh is None or fh.closed:
            if self._closed:
                raise DatError(f"{os.path.basename(self.path)} is closed")
            try:
                fh = open(self.path, "rb")
            except OSError as exc:
                raise DatError(f"could not read {self.path} - {exc}") from exc
            with self._lock:
                self._by_thread[key] = fh
                self._handles.append(fh)
        return fh

    def _read_at(self, offset, size):
        fh = self._handle()
        try:
            fh.seek(offset)
            return fh.read(size)
        except (OSError, ValueError) as exc:
            raise DatError(f"could not read {size} bytes at {offset:#x} - {exc}") from exc

    # ---- the block chain -----------------------------------------------------
    def chain(self, offset, size):
        """`size` bytes starting at `offset`, following the chain of blocks."""
        if size == 0:
            return b""
        block = self.header.block_size
        payload = block - 4
        out = bytearray()
        want = size
        seen = set()
        while want > 0:
            if offset == 0 or offset + 4 > self.size:
                raise DatError(f"chain runs off the end of the file at {offset:#x}")
            if offset in seen:
                raise DatError(f"chain loops back on itself at {offset:#x}")
            seen.add(offset)
            take = min(want, payload)
            if offset + 4 + take > self.size:
                raise DatError(f"block at {offset:#x} runs off the end of the file")
            # One read gets the next-block pointer and the payload together;
            # splitting them would double the number of reads for no gain.
            got = self._read_at(offset, 4 + take)
            if len(got) < 4 + take:
                raise DatError(f"block at {offset:#x} is short")
            nxt = struct.unpack_from("<I", got, 0)[0]
            out += got[4:]
            want -= take
            offset = nxt
        return bytes(out)

    # ---- the directory -------------------------------------------------------
    def _walk(self, offset, seen):
        """Read one directory node and everything under it."""
        if offset == 0:
            return
        if offset in seen:
            raise DatError(f"directory loops back on itself at {offset:#x}")
        seen.add(offset)
        node = self.chain(offset, DIRECTORY_SIZE)
        branches = struct.unpack_from(f"<{BRANCH_COUNT}I", node, 0)
        count = struct.unpack_from("<I", node, 4 * BRANCH_COUNT)[0]
        if count > 0x3D:
            raise DatError(f"directory node at {offset:#x} claims {count} entries")
        base = (4 * BRANCH_COUNT) + 4
        for i in range(count):
            _flags, oid, foff, size, date, iteration = struct.unpack_from(
                "<6I", node, base + i * ENTRY_SIZE)
            self.files[oid] = Entry(oid, foff, size, date, iteration)
        # A node with a first branch of 0 is a leaf. Otherwise it has one more
        # child than it has entries, which is what makes it a B-tree rather than
        # a list of blocks.
        if branches[0] != 0:
            for i in range(count + 1):
                self._walk(branches[i], seen)

    # ---- reading -------------------------------------------------------------
    def read(self, object_id):
        """One file's bytes, or None if the dat does not hold it."""
        entry = self.files.get(object_id)
        if entry is None:
            return None
        return self.chain(entry.offset, entry.size)

    def of_kind(self, kind):
        """Every entry whose id starts with this byte - 0x06 is every icon."""
        return [e for e in self.files.values() if e.kind == kind]

    def let_go_here(self):
        """Shut this thread's own handle, if it has one; the next read on this thread opens another. For a
        dat kept open while the threads reading it come and go (`core/iconpics.py`: a pool's thread a
        panel), so that each thread's handle does not stay open after it for as long as the dat."""
        key = threading.get_ident()
        with self._lock:
            fh = self._by_thread.pop(key, None)
            if fh is not None:
                self._handles = [h for h in self._handles if h is not fh]
        if fh is not None:
            try:
                fh.close()
            except OSError:
                pass

    def close(self):
        """Shut every handle, including the ones other threads opened."""
        self._closed = True
        with self._lock:
            handles, self._handles = self._handles, []
            self._by_thread = {}
        for fh in handles:
            try:
                fh.close()
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def __repr__(self):
        return (f"<Dat {os.path.basename(self.path)} "
                f"files={len(self.files):,} block={self.header.block_size}>")


class SearchedDat(Dat):
    """A dat whose directory is searched as the B-tree it is, not walked whole first.

    Why (the Landblock editor, Nov 24): his `client_cell_1.dat` holds 805,348 files,
    and walking its directory into `files` was most of the editor's 1.5-2.0 s to open
    on the user's machine - for a list that is the same every time. A lookup through the tree
    reads three or four nodes; the whole walk reads 13,000 and makes 805,348 entries.

    **Searching trusts the order.** A B-tree's entries are in id order, each node's
    between the two entries of its parent that bound it, and that is what lets a
    search skip a node. The walk does not need it and does not check it, so a dat
    whose tree were out of order would be read whole by the walk and not by a search.
    So `walk=False` is only for a dat already walked whole and found in order:
    `walk_all` checks every node against its bounds as it walks (`ordered`), and the
    one who asks keeps that answer with the file's size and time
    (`core/placelist.py`). Walked or not, `files` is there when asked for - asking
    walks the tree then - and `read` gives the same bytes.

    The walk puts the entries into `files` in the order `Dat` does, so nothing that
    goes through `files` can tell the two apart.
    """

    def __init__(self, path, walk=True):
        self._files = None
        self._nodes = {}                  # offset -> a node read for a search
        self.ordered = None               # True or False once walked whole
        super().__init__(path)
        if walk:
            self.walk_all()

    # `Dat.__init__` sets `files` to {} and walks it; here both wait for walk_all
    @property
    def files(self):
        if self._files is None:
            self.walk_all()
        return self._files

    @files.setter
    def files(self, value):
        pass                              # Dat.__init__'s empty dict: walk_all makes ours

    def _walk(self, offset, seen):
        pass                              # Dat.__init__'s walk: see walk_all

    def walked(self):
        return self._files is not None

    def walk_all(self):
        """Every entry into `files`, as `Dat` reads them, and whether every node keeps
        the B-tree's order (`ordered`)."""
        files, self._files = {}, None
        self.ordered = True
        try:
            self._walk_bounded(self.header.btree, set(), files, -1, 1 << 32)
        except DatError:
            self.close()
            raise
        self._files, self._nodes = files, {}

    def _read_node(self, offset):
        """(branches, [(id, offset, size, date, iteration)]) of one directory node."""
        node = self.chain(offset, DIRECTORY_SIZE)
        branches = struct.unpack_from(f"<{BRANCH_COUNT}I", node, 0)
        count = struct.unpack_from("<I", node, 4 * BRANCH_COUNT)[0]
        if count > 0x3D:
            raise DatError(f"directory node at {offset:#x} claims {count} entries")
        base = (4 * BRANCH_COUNT) + 4
        return branches, [struct.unpack_from("<6I", node, base + i * ENTRY_SIZE)[1:]
                          for i in range(count)]

    def _node(self, offset):
        """A node read for a search, kept: the few near the root are read again and again."""
        got = self._nodes.get(offset)
        if got is None:
            got = self._nodes[offset] = self._read_node(offset)
        return got

    def _walk_bounded(self, offset, seen, files, lo, hi):
        if offset == 0:
            return
        if offset in seen:
            raise DatError(f"directory loops back on itself at {offset:#x}")
        seen.add(offset)
        branches, rows = self._read_node(offset)     # the walk keeps no node
        last = lo
        for oid, foff, size, date, iteration in rows:
            files[oid] = Entry(oid, foff, size, date, iteration)
            if not last < oid < hi:
                self.ordered = False
            last = oid
        if branches[0] != 0:
            bounds = [lo] + [r[0] for r in rows] + [hi]
            for i in range(len(rows) + 1):
                self._walk_bounded(branches[i], seen, files, bounds[i], bounds[i + 1])

    def find(self, object_id):
        """The entry of one file, by a search through the tree; None if not there."""
        if self._files is not None:
            return self._files.get(object_id)
        offset, seen = self.header.btree, set()
        while offset:
            if offset in seen:
                raise DatError(f"directory loops back on itself at {offset:#x}")
            seen.add(offset)
            branches, rows = self._node(offset)
            i = bisect.bisect_left([r[0] for r in rows], object_id)
            if i < len(rows) and rows[i][0] == object_id:
                return Entry(*rows[i])
            if branches[0] == 0:
                return None
            offset = branches[i]
        return None

    def ids_between(self, lo, hi):
        """The ids of every file from lo to hi, both included, in order."""
        if self._files is not None:
            return sorted(oid for oid in self._files if lo <= oid <= hi)
        out = []
        self._ids_in(self.header.btree, lo, hi, out, set())
        return out

    def _ids_in(self, offset, lo, hi, out, seen):
        if offset == 0:
            return
        if offset in seen:
            raise DatError(f"directory loops back on itself at {offset:#x}")
        seen.add(offset)
        branches, rows = self._node(offset)
        leaf = branches[0] == 0
        for i in range(len(rows) + 1):
            # child i holds what lies between entry i-1 and entry i
            below = rows[i - 1][0] if i > 0 else -1
            above = rows[i][0] if i < len(rows) else 1 << 32
            if not leaf and below < hi and above > lo:
                self._ids_in(branches[i], lo, hi, out, seen)
            if i < len(rows) and lo <= above <= hi:
                out.append(above)

    def read(self, object_id):
        entry = self.find(object_id)
        if entry is None:
            return None
        return self.chain(entry.offset, entry.size)
