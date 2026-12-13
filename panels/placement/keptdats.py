"""The client's dats opened once for every landblock tab's worker, not once a tab.

**Why**: each landblock tab runs a worker of its own (`view.py`), and
each worker opened both dats again as its tab opened - the portal dat's whole directory walked
(about 2,000 nodes for his, `Dat.__init__`), and the cell dat's searched or walked
(`SearchedDat`) - on its thread while the window's thread was building the tab and waiting on
Python's lock for it: the trap `core/iconpics.py` met for the weenie tab's pictures (`Traps.md`).
So an opened dat is kept here, one for the program a kind and path, keyed by the file's path,
size and time so a dat replaced on disk is opened again, and every worker reads through it.

**Not `core/iconpics.py`'s kept dat.** That one is a `Library` (a dat with its textures listed
and a decode cache, serialised under one lock and closed by `forget()` whoever reads it); a
landblock worker reads cells, Setups and models straight from the dat, at the same time as other
workers, and holds it from its tab's opening to its close. Sharing that one would change what
`iconpics.forget()` and its file-change reopen may close under a reader. So the two stay apart:
at most one more open portal dat in the program, not one a tab.

**Reading from several threads.** `Dat` keeps a file handle per thread and its directory is read
once and never changed, so workers read one kept dat at once without a lock (`SearchedDat`'s
search adds nodes to a dict, one key at a time). A worker's thread lets go of its own handles as
it ends (`Worker.let_go_here`, run on that thread as it finishes), so a tab gone leaves no handle
open - Windows' 8,192-handle ceiling (CLAUDE.md, "Where things are"): open handles stay at one a
dat for each worker alive, as before.

**When a dat is closed.** Never while a worker holds it: `take` counts the worker in, `give_back`
out. A kept dat stays open for the next tab when its last worker gives it back; one replaced (the
file changed on disk, or `forget`) is closed when its last worker gives it back, or at once with
none. `forget` runs as the application quits.
"""
import os
import threading

from core.dat.container import DatError

_lock = threading.Lock()
_kept = {}          # (kind, path) -> Kept now handed out
_held = {}          # id(dat) -> Kept, for every dat handed out and not yet closed


class Kept:
    __slots__ = ("stamp", "dat", "users", "retired")

    def __init__(self, stamp, dat):
        self.stamp, self.dat, self.users, self.retired = stamp, dat, set(), False


def _stamp(path):
    try:
        st = os.stat(path)
    except OSError as exc:
        raise DatError(f"could not read {path} - {exc}") from exc
    return (os.path.normcase(os.path.abspath(path)), st.st_size, st.st_mtime_ns)


def take(kind, path, opener, user):
    """The dat of `kind` at `path`, kept, with `user` counted as holding it: opened by
    `opener(path)` on the calling thread (a worker's) when none is kept or the file has changed
    since. A DatError from the opener goes to the caller and nothing is kept."""
    stamp = _stamp(path)
    key = (kind, stamp[0])
    with _lock:
        k = _kept.get(key)
        if k is not None and k.stamp == stamp:
            k.users.add(user)
            return k.dat
    dat = opener(path)               # outside the lock: a walk takes time, and other workers may read meanwhile
    spare = None
    with _lock:
        k = _kept.get(key)
        if k is not None and k.stamp == stamp:
            spare = dat              # another worker opened it first: theirs is kept
        else:
            if k is not None:
                _retire(k)
            k = _kept[key] = Kept(stamp, dat)
            _held[id(dat)] = k
        k.users.add(user)
        got = k.dat
    if spare is not None:
        spare.close()
    return got


def give_back(dat, user):
    """`user` no longer holds `dat`: closed if it was replaced and nobody else holds it."""
    if dat is None:
        return
    close = False
    with _lock:
        k = _held.get(id(dat))
        if k is None or k.dat is not dat:
            return
        k.users.discard(user)
        if k.retired and not k.users:
            _held.pop(id(dat), None)
            close = True
    if close:
        dat.close()


def _retire(k):
    """Call with `_lock` held: no longer handed out; closed once nobody holds it."""
    k.retired = True
    for key, v in list(_kept.items()):
        if v is k:
            del _kept[key]
    if not k.users:
        _held.pop(id(k.dat), None)
        k.dat.close()


def forget():
    """Hand out no kept dat any more: each is closed now when nobody holds it, else when its last
    worker gives it back. As the application quits, and for a test that wants a dat opened anew."""
    with _lock:
        for k in list(_kept.values()):
            _retire(k)


def kept_count():
    """How many dats are kept and handed out now (for the suites)."""
    with _lock:
        return len(_kept)


_quitting = []


def quit_closes():
    """`forget` as the application quits (connected once, by the first worker's tab)."""
    if _quitting:
        return
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(forget)
        _quitting.append(True)
