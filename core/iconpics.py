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

**Which dat.** The Folders menu's "Client portal dat" (`core/places.py`; its
setting, read here rather than through the service), else the one found where the
client is installed (core.dat.locate), as `Places.get` finds it. With none, the
rows show no pictures and say why in their tooltips.
"""
import os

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


class _Decode(QRunnable):
    def __init__(self, owner, path, oid):
        super().__init__()
        self.owner, self.path, self.oid = owner, path, oid

    def run(self):
        o = self.owner
        try:
            if o._lib is None or o._lib_path != self.path:
                if o._lib is not None:
                    o._lib.close()
                o._lib, o._lib_path = None, self.path
                o._lib = Library(self.path)
            jpeg = o._lib.jpeg_bytes(self.oid)
            if jpeg is not None:
                got = ("jpeg", jpeg)
            else:
                w, h, rgba = o._lib.rgba(self.oid)
                got = ("rgba", w, h, bytes(rgba))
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
        self.pool.setMaxThreadCount(1)    # one thread: the dat is opened once, used by it alone
        self._lib, self._lib_path = None, ""
        self._decoded.connect(self._done, Qt.QueuedConnection)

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
        """Wait for what is being decoded, and close the dat."""
        self.pool.waitForDone(5000)
        if self._lib is not None:
            self._lib.close()
            self._lib, self._lib_path = None, ""
        self.asked.clear()
