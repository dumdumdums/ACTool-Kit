"""A weenie's icon pictures, decoded off the window's thread: for the Weenie
panel's Data ID tab - Icon (8), IconOverlay (50), IconOverlaySecondary (51) and
IconUnderlay (52), the DIDs an item's icon is stacked from (core.dat.iconlayers)
- and for the boxes of the Encounters panel's Build page, which show a creature's
or an item's own Icon. It is in `core` because two panels use it, and a panel
may not import another.

**Where the work happens.** Decoding a picture takes a few milliseconds and
opening the dat a tenth of a second or more, so neither is done on the window's
thread: a pool of one thread, the panel's own, opens the dat once, decodes what
it is asked for, and hands back the pixels. A pool rather than a QThread
because a pool is waited for when it goes, so a panel closed mid-decode never
leaves a thread running. The rows ask through `icon()`, which
answers from what is kept or asks and answers None; `changed` says when one
arrives, and the panel puts it on every row or box showing that id. A few ids a
weenie or a tree, so nothing is kept on disk.

**The dat is opened once, not once a tab**. Opening it walks its whole directory - about 2,000 nodes and 4,000 reads in Python for his portal
dat - and every weenie tab has its own `IconPictures`, so every open of a tab walked it again on that tab's
thread, while the window's thread was building the tab and waiting on Python's lock for it: 0.53 s became
0.70 s a weenie tab in the container with a dat of his directory's size (`tools/time the toolkit.py --only
preview`). So the `Library` opened is kept, one for the program (`_kept`), keyed by the dat's path, size
and time so a dat replaced is opened again, and every panel's thread decodes through it in turn under one
lock (a decode is a few milliseconds; the library's caches are not for two threads at once). Each panel
keeps its own pool, waited for when it stops, as before; after each decode its thread lets go of its own
file handle (`Dat.let_go_here`), so a thread gone leaves no handle open on the kept dat. The kept library
is closed as the application quits, and by `forget()`.

**Which dat.** The Folders menu's "Client portal dat" (`core/places.py`; its
setting, read here rather than through the service), else the one found where the
client is installed (core.dat.locate), as `Places.get` finds it. With none, the
rows show no pictures and say why in their tooltips.
"""
import os
import threading

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap

from . import settings
from . import gcwindow
from .dat import locate, texture
from .dat.container import DatError
from .dat.library import Library

DAT_KEY = "places/dat"                # the Folders menu's portal dat (core.places)
SIZE = 32


def dat_path():
    """The portal dat to read pictures from, or ""."""
    path = settings.load_value(DAT_KEY) or ""
    if path and os.path.isfile(path):
        return path
    found = locate.find_portal()
    return found.path if found else ""


_lock = threading.Lock()      # held for each decode: one thread at a time in the kept library
_kept = {}                    # "key": (path, size, mtime) of the dat open in "lib"; "lib": the Library


def _stamp(path):
    st = os.stat(path)
    return (path, st.st_size, st.st_mtime_ns)


def _library(path):
    """The kept library for `path`, opened (on the calling thread, a panel's pool) when it is not open yet
    or the file has changed. Call with `_lock` held."""
    key = _stamp(path)
    if _kept.get("key") != key:
        old = _kept.pop("lib", None)
        _kept.pop("key", None)
        if old is not None:
            old.close()
        _kept["lib"] = Library(path)
        _kept["key"] = key
    return _kept["lib"]


def forget():
    """Close the kept library: the next picture asked for opens the dat again. As the application quits,
    and for a test that wants the opening seen."""
    with _lock:
        lib = _kept.pop("lib", None)
        _kept.pop("key", None)
    if lib is not None:
        lib.close()


class _Decode(QRunnable):
    def __init__(self, owner, path, oid):
        super().__init__()
        self.owner, self.path, self.oid = owner, path, oid

    def run(self):
        o = self.owner
        try:
            with _lock:
                lib = _library(self.path)
                try:
                    jpeg = lib.jpeg_bytes(self.oid)
                    if jpeg is not None:
                        got = ("jpeg", jpeg)
                    else:
                        w, h, rgba = lib.rgba(self.oid)
                        got = ("rgba", w, h, bytes(rgba))
                finally:
                    lib.dat.let_go_here()        # no handle left open by a thread that may end
        except (DatError, OSError, texture.TextureError, KeyError, ValueError) as exc:
            got = ("none", f"0x{self.oid:08X} is not a picture in {os.path.basename(self.path)}: {exc}")
        try:
            o._decoded.emit(self.oid, got)
        except RuntimeError:
            # the panel that asked was closed while this was decoding: its Qt
            # object is gone, and there is nobody to give the picture to
            pass


class IconPictures(QObject):
    changed = Signal(int)             # a picture arrived, or was found not to be one
    _decoded = Signal(int, object)    # from the pool's thread

    def __init__(self, parent=None, path=None):
        super().__init__(parent)
        self.path = path              # None: found when first needed (dat_path)
        self.icons = {}               # id -> QIcon, or None when it is not a picture
        self.why = {}                 # id -> why there is no picture
        self.asked = set()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)    # one thread a panel: its pictures in the order asked
        self._decoded.connect(self._done, Qt.QueuedConnection)
        _quit_closes()

    def where(self):
        if self.path is None:
            self.path = dat_path()
        return self.path

    def icon(self, oid):
        """The picture for an id, if it is here; otherwise asked for, and None."""
        if oid in self.icons:
            return self.icons[oid]
        if oid not in self.asked:
            path = self.where()
            if not path:
                self.why[oid] = "No portal dat: open one in the icon viewer to see the pictures"
                self.icons[oid] = None
                return None
            self.asked.add(oid)
            self.pool.start(_Decode(self, path, oid))
        return None

    def tooltip(self, oid):
        return self.why.get(oid, "")

    def _done(self, oid, got):
        self.asked.discard(oid)
        img = None
        if got[0] == "jpeg":
            img = QImage.fromData(got[1])
        elif got[0] == "rgba":
            _k, w, h, rgba = got
            img = QImage(rgba, w, h, 4 * w, QImage.Format_RGBA8888).copy()
        else:
            self.why[oid] = got[1]
        if img is not None and not img.isNull():
            self.icons[oid] = QIcon(QPixmap.fromImage(img.scaled(SIZE, SIZE, Qt.KeepAspectRatio,
                                                                 Qt.SmoothTransformation)))
        else:
            self.icons[oid] = None
        self.changed.emit(oid)

    def stop(self):
        """Wait for what is being decoded. The dat stays open for the next panel (the module's docstring)."""
        self.pool.waitForDone(5000)
        self.asked.clear()


_quitting = []


def _quit_closes():
    """The kept library is closed as the application quits (once connected, by the first `IconPictures`)."""
    if _quitting:
        return
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(forget)
        _quitting.append(True)
