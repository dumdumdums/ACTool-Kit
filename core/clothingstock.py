"""The stock ClothingBase ids of the client's portal dat, read for the Project panel's ClothingBase number
space: the shipped library has no stock ClothingBase ids, so ClothingBase ids were
checked against other projects only. When a client portal dat is set, the ids of its 0x10 files (the
ClothingBase tables, `core/dat/clothing.py`) from 0x10000000 to 0x10FFFFFF are taken as ACE's own in that
space: the Ranges page's Stock ACE-World bar, the next free ClothingBase id, a dragged range end, the
"ACE's own ... use N of these ids" line of the range window, and Overall project ranges' blocks. No Qt here.

**Where the read happens.** Not on the window's thread (CLAUDE.md, "Decide where bulk work happens"): on the
Project panel's own worker, the one that reads Base ACE's lists (`panels/projects/scanning.py`,
`projectbase.read`), and handed over with them (`BaseLists.clothing_ids`, `Projects.set_base`). The read walks the
dat's B-tree once (`SearchedDat`, which also says whether the tree is in order) and is kept in this module by the
file's path, size and time, so a second read of the same dat costs a `stat`. The dat is read in place and never
copied or kept: only the ids are, in memory. With no dat set, or one that cannot be read, the set is empty and
everything behaves as before. Nothing is written.
"""
import os
import threading

from .dat.container import DatError, SearchedDat

FIRST, LAST = 0x10000000, 0x10FFFFFF        # the ClothingBase ids (`core.dat.modjson`: what the mod adds above)
_cache = {}                                  # (path, size, mtime_ns) -> frozenset
_lock = threading.Lock()


def _key(path):
    st = os.stat(path)
    return (os.path.abspath(path), st.st_size, st.st_mtime_ns)


def read_ids(path):
    """The ids of the 0x10 files in the dat at `path`, a frozenset; empty for no path, no file, or a dat that
    cannot be read."""
    if not path or not os.path.isfile(path):
        return frozenset()
    try:
        key = _key(path)
    except OSError:
        return frozenset()
    with _lock:
        got = _cache.get(key)
    if got is not None:
        return got
    try:
        dat = SearchedDat(path)
        try:
            ids = frozenset(dat.ids_between(FIRST, LAST))
        finally:
            dat.close()
    except (DatError, OSError, ValueError):
        return frozenset()
    with _lock:
        _cache.clear()                       # one dat in use at a time
        _cache[key] = ids
    return ids
