"""The Landblock editor's list of landblocks, kept on disk with what it was made from.

Why: "Landblock editor: ready" took
1.5-1.9 s on every opening, warm the same as cold, whatever the project. Measured
in the container on a cell dat made to a real dat's counts (805,348 files): walking the
cell dat's directory was 1.4-2.0 s of it, and looking through the 805,348 ids twice
for the landblocks with cells and those with ground another 0.5 s - every time, for
a list that only changes when the dat does.

**What is kept**: the rows the worker sends (`(landblock, kind, cells)`, in order),
the landblocks with ground or cells, and whether the dat's directory keeps the
B-tree's order (`SearchedDat.ordered`, core/dat/container.py), which is what lets
the next opening search the directory instead of walking it.

**What it is keyed to**: the cell dat's own path (made real and case-folded, as
paths are compared, `os.path.normcase`), its size and its modification time to the
nanosecond, and `VERSION`, raised whenever what is kept or how it is worked out
changes. All four are written in the file and checked on reading; any that differs
and the list is made again from the dat, and written again.

**A damaged file is never used**: the file starts with `MAGIC`, its header says how
long the rest is, and a CRC-32 of everything after the header must match; a file cut
short, padded, or with one byte changed anywhere after `MAGIC` (the CRC-32 covers the
header and the rest) is read as missing (`load` gives None), and the list is made
from the dat as before.

Written as the caches are, to a temporary file beside it and swapped in
(`core/safewrite.py` says why); a write that fails leaves no cache, which costs the
next opening the walk and nothing else.
"""
import array
import hashlib
import json
import os
import struct
import sys
import zlib

from core import safewrite

MAGIC = b"ACTK landblock list\n"
VERSION = 1
_HEAD = struct.Struct("<III")          # header length, body length, CRC-32 of both


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def key_of(cell_path):
    """What a kept list is made from: {"version", "path", "size", "mtime_ns"}; None
    when the file cannot be looked at."""
    try:
        st = os.stat(cell_path)
    except OSError:
        return None
    return {"version": VERSION, "path": _real(cell_path), "size": st.st_size,
            "mtime_ns": st.st_mtime_ns}


def file_for(root, cell_path):
    """The kept list's file for this cell dat, in the folder `root`."""
    name = hashlib.sha1(_real(cell_path).encode("utf-8", "surrogatepass")).hexdigest()[:16]
    return os.path.join(root, f"landblock list {name}.bin")


class Kept:
    """A list read back: `rows` [(landblock, kind, cells)], `land` (a set) and
    `ordered` (the directory may be searched)."""

    def __init__(self, rows, land, ordered):
        self.rows, self.land, self.ordered = rows, land, ordered


def _ints(values):
    a = array.array("I", values)
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()


def _unints(raw):
    a = array.array("I")
    a.frombytes(raw)
    if sys.byteorder != "little":
        a.byteswap()
    return a


def save(root, cell_path, key, rows, land, ordered):
    """Keep the list made from the cell dat whose key (`key_of`, taken before it was
    read) is `key`. False when it could not be written (said nowhere: the next
    opening makes the list again)."""
    if not root or key is None:
        return False
    kinds = sorted({r[1] for r in rows})
    at = {k: i for i, k in enumerate(kinds)}
    flat = []
    for lb, kind, n in rows:
        flat += (lb, at[kind], n)
    land = sorted(land)
    body = _ints([len(rows), len(land)]) + _ints(flat) + _ints(land)
    head = json.dumps(dict(key, ordered=bool(ordered), kinds=kinds)).encode("utf-8")
    blob = MAGIC + _HEAD.pack(len(head), len(body), zlib.crc32(head + body)) + head + body
    try:
        os.makedirs(root, exist_ok=True)
        safewrite.write_bytes(file_for(root, cell_path), blob)
    except OSError:
        return False
    return True


def load(root, cell_path, key):
    """The list kept for this cell dat, or None: none kept, kept for another key
    (the dat changed, or `VERSION` did), or the file damaged in any way."""
    if not root or key is None:
        return None
    try:
        with open(file_for(root, cell_path), "rb") as fh:
            blob = fh.read()
    except OSError:
        return None
    try:
        if not blob.startswith(MAGIC):
            return None
        at = len(MAGIC)
        head_len, _body_len, crc = _HEAD.unpack_from(blob, at)
        at += _HEAD.size
        if zlib.crc32(blob[at:]) != crc:
            return None
        head = json.loads(blob[at:at + head_len].decode("utf-8"))
        body = blob[at + head_len:]
        if any(head.get(k) != v for k, v in key.items()):
            return None
        ints = _unints(body)
        n_rows = ints[0]
        kinds = head["kinds"]
        flat = ints[2:2 + 3 * n_rows]
        rows = [(flat[i], kinds[flat[i + 1]], flat[i + 2]) for i in range(0, len(flat), 3)]
        land = set(ints[2 + 3 * n_rows:])
        return Kept(rows, land, bool(head["ordered"]))
    except (ValueError, KeyError, IndexError, TypeError, struct.error, UnicodeDecodeError):
        return None
