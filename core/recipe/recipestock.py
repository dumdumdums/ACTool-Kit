"""The stock recipes (Base ACE's) for the Recipe tab and the New recipe window, read once on a thread
of their own and shared (step 9 of the window's rebuild).

What is read, and from where, is `core.recipe.library.read_stock` (the Recipes panel's Library page reads
it so too): the built-in base ACE library, a base ACE folder's recipe folders, or the table shipped with
the program. In `core` because the New recipe window is the shell's and the tab is a panel's: both ask
`shared(baseace)`.

**Where the work happens.** On a `QThread` (`_Read`): 0.05s from the cache kept under the library's
identity, 0.85s the first time (`core/recipe/library.py`). `lib` is None until it is in; `arrived` says
when. A change of the Base ACE folder (`baseace.listen`) reads it again. The reader stops when the
application is about to quit, and `stop()` waits for it.
"""
from PySide6.QtCore import QCoreApplication, QObject, QThread, Signal

from core import gcwindow, settings
from core.recipe import library


class _Read(QThread):
    done = Signal(int, object)

    def __init__(self, serial, folders, parent=None):
        super().__init__(parent)
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.serial, self.folders = serial, list(folders)

    def run(self):
        lib = library.read_stock(self.folders, settings.cache_dir("recipe-library"),
                                 should_stop=self.isInterruptionRequested)
        if not self.isInterruptionRequested():
            self.done.emit(self.serial, lib)


class Stock(QObject):
    """The stock recipes, asked for (`ask`) and kept (`lib`); `arrived` once they are in."""
    arrived = Signal()

    def __init__(self, baseace=None):
        super().__init__()
        self.baseace = baseace
        self.lib = None
        self.reads = 0                  # times read, for the suites
        self._read, self._serial = None, 0
        if baseace is not None and hasattr(baseace, "listen"):
            baseace.listen(self._folder_changed)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

    def folders(self):
        from core import baseace as BA
        if self.baseace is not None:
            return self.baseace.sources(BA.RECIPES)
        return [BA.LIBRARY] if BA.library() is not None else []

    def ask(self):
        """Start reading when nothing is in hand and nothing is being read or waiting to be taken in (a read that
        has ended but whose answer is still queued is not replaced: its thread object would never be waited for).
        The library, or None."""
        if self.lib is None and self._read is None:
            self._serial += 1
            self._read = _Read(self._serial, self.folders())
            self._read.done.connect(self._in)
            self._read.start()
        return self.lib

    def reading(self):
        return self._read is not None and self._read.isRunning()

    def _in(self, serial, lib):
        if serial != self._serial:
            return                      # an older reading, overtaken
        if self._read is not None:
            self._read.wait()
            self._read = None
        self.lib = lib
        self.reads += 1
        self.arrived.emit()

    def _folder_changed(self, *_a):
        self.stop()
        self.lib = None
        self.ask()

    def stop(self):
        if self._read is not None:
            self._read.requestInterruption()
            self._read.wait()
            self._read = None


_shared = {}


def shared(baseace=None):
    """The one `Stock` for this Base ACE service (one per window), made when first asked."""
    key = id(baseace)
    got = _shared.get(key)
    if got is None or got[0] is not baseace:
        got = _shared[key] = (baseace, Stock(baseace))
    return got[1]
