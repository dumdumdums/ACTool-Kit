"""Reading a project's folders and base ACE's own content on the panel's
worker thread: the worker (`_Scanner`) and `Scanning`, the part of `ProjectsPanel`
that queues folders, starts and stops the worker, takes each folder it finishes and
says what was read, and stops it when the panel closes.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import atexit
import os
import weakref
from PySide6.QtCore import QMetaObject, QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication
from core import projectbase as pb
from core import projects as pj
from core import projectsql as psql
from core.pathsay import said as native
from core import settings


class _Scanner(QObject):
    """Reads one folder when asked. Touches no widget: results cross to the GUI
    thread as queued signals."""
    progress = Signal(str, int, int)
    done = Signal(object)
    base_done = Signal(object, object)     # (what was asked for, BaseLists)

    def __init__(self, cache_root):
        super().__init__()
        self.cache_root = cache_root
        self.folder = ""
        self.cancel = False
        self.base_ask = None               # (roots, recipe folders) for read_base
        self.base_cancel = False

    @Slot()
    def read_base(self):
        ask = self.base_ask
        try:
            got = pb.read(ask[0], ask[1], self.cache_root or settings.cache_dir("projects"),
                          should_stop=lambda: self.base_cancel)
        except Exception as err:           # a base folder that cannot be read is said, not fatal
            got = pb.BaseLists(said={k: f"Base ACE could not be read: {err}" for k in psql.LISTED})
        self.base_done.emit(ask, None if self.base_cancel else got)

    @Slot()
    def scan(self):
        folder = self.folder
        try:
            got = pj.scan_folder(folder, self.cache_root,
                                 on_progress=lambda d, t: self.progress.emit(folder, d, t),
                                 should_stop=lambda: self.cancel)
        except Exception:
            got = pj.FolderScan(folder, exists=os.path.isdir(folder), complete=False)
        self.done.emit(got)


class Scanning:
    # ---- scanning -------------------------------------------------------------------
    def rescan(self, everything=True):
        """Read the assigned folders again (`everything`), or only those with no
        scan yet. One folder at a time on a worker thread."""
        folders = [f for _p, f in self.projects.registry.all_folders()
                   if everything or pj.norm(f) not in self.projects.scans]
        if everything:
            self._cancel()
        self._queue(folders)

    def _cancel(self):
        self._pending = []
        if self._scanner is not None:
            self._scanner.cancel = True

    _scanner = None

    def _queue(self, folders):
        for f in folders:
            if pj.norm(f) not in [pj.norm(p) for p in self._pending]:
                self._pending.append(f)
        self._pump()

    def _ensure_worker(self):
        if self._thread is not None:
            return
        self._scanner = _Scanner(self.projects.cache_root)
        self._thread = QThread(self)
        self._scanner.moveToThread(self._thread)
        self._scanner.progress.connect(self._scan_progress)
        self._scanner.done.connect(self._scan_done)
        self._scanner.base_done.connect(self._base_read)
        self._thread.start()
        # The program now starts on this panel, so its worker is alive whenever the
        # program ends: stop it then, whichever way it ends (the window closed, or the
        # interpreter leaving with no event loop, as a suite does). A QThread destroyed
        # while running aborts the process.
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)
        me = weakref.ref(self)

        def _at_exit():
            panel = me()
            if panel is not None:
                try:
                    panel.stop()
                except RuntimeError:        # Qt's half already gone
                    pass
        atexit.register(_at_exit)

    def _pump(self):
        if self._busy:
            return
        if not self._pending:
            self.progress.hide()
            return
        self._ensure_worker()
        self._busy = True
        self._scanner.folder = self._pending.pop(0)
        self._scanner.cancel = False
        told = getattr(self.projects, "told", None)
        self._since = told(self._scanner.folder) if told is not None else None
        self.say(self._lead() + f"Reading {native(self._scanner.folder)}…")
        self.progress.setRange(0, 0)
        self.progress.show()
        QMetaObject.invokeMethod(self._scanner, "scan", Qt.QueuedConnection)

    def _scan_progress(self, folder, done, total):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)
        self.said = self._lead() + f"Reading {native(folder)}: {done:,} of {total:,} files"
        self.status.setText(self.said)

    def _scan_done(self, scan):
        if self.sender() is not None and self.sender() is not self._scanner:
            return          # from a worker that has been stopped
        self._busy = False
        if scan.complete:
            self._own = True
            try:
                kept = self.projects.set_scan(scan, self._since) is not False
            finally:
                self._own = False
            if kept:
                self.refresh(pick=self.current())
            else:
                self._queue([scan.folder])      # a save told the folder while it was read: read it again
                return
        if not self._pending:
            self._summed = self._lead() + self._summary()
            self.say(self._summed)
        self._pump()

    def _lead(self):
        """What a Delete said, with a space after it, for the reading that follows: the
        scan's "Reading ..." and its sum-up said over it at once, so nothing told him
        what had happened."""
        return self._result + " " if self._result else ""

    @property
    def scanning(self):
        return self._busy or bool(self._pending)

    def _folder_told(self, _scan):
        """A folder's scan changed outside this panel - a save in any panel told it
        (`Projects.wrote`), or another panel read it: the counts and tables follow,
        once for a burst, with no Rescan."""
        if not self._own:
            self._told_timer.start()

    def _refresh_told(self):
        self.refresh(pick=self.current())
        if not self.scanning and self.said == self._summed:
            self._summed = self._lead() + self._summary()       # the sum-up shown follows; anything else said stays
            self.say(self._summed)

    def _summary(self):
        s = self.projects.survey
        problems = len(self.projects.problems())
        more = [f"{len(s.rows(kind)):,} {word}" for kind, word in (
            (psql.EVENT, "event(s)"), (psql.QUEST, "quest(s)"), (psql.RECIPE, "recipe(s)"),
            (psql.TREASURE, "treasure table(s)")) if s.rows(kind)]
        return (f"{len(s.items):,} weenies in {len(self.projects.registry.all_folders())} folder(s); "
                + ("; ".join(more) + "; " if more else "")
                # the Project panel's own checks: Encounters and the other panels check
                # more, and are not counted here
                + (f"{problems} problem(s) to look at." if problems else "no problems found in the weenies."))

    # ---- base ACE's own events, quests, recipes and treasure ---------------------------
    def _base_want(self):
        """What base ACE is now: (its folders, its recipe folders)."""
        if self.baseace is None:
            return (), ()
        return tuple(self.baseace.folders), tuple(self.baseace.recipes())

    def read_base(self, again=False):
        """Read base ACE's lists on the worker, unless those of the folders set
        now are in hand (`again` reads them anyway)."""
        want = self._base_want()
        if not again and self.projects.base_key == want and self.projects.base_lists is not None:
            return
        if self._base_asked == want:
            return
        self._ensure_worker()
        self._base_asked = want
        self._scanner.base_ask = want
        self._scanner.base_cancel = False
        QMetaObject.invokeMethod(self._scanner, "read_base", Qt.QueuedConnection)

    def _base_read(self, ask, got):
        if self.sender() is not None and self.sender() is not self._scanner:
            return          # from a worker that has been stopped
        if ask != self._base_asked:
            return                         # read for folders set before: another read is coming
        self._base_asked = None
        if got is None:
            return
        self.projects.set_base(ask, got)
        self.refresh(pick=self.current())

    def _base_changed(self):
        self.read_base()

    @property
    def base_reading(self):
        return self._base_asked is not None

    def stop(self):
        """End the worker. Safe to call again."""
        self._pending = []
        if self._scanner is not None:
            self._scanner.cancel = True
            self._scanner.base_cancel = True
        if self._thread is not None:
            # Wait until the worker has really ended, never drop it running: both reads look at
            # their cancel flag between files, so this is short. What it queued before is
            # dropped (`_scan_done` and `_base_read` take only the current scanner's word).
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._old_scanner = self._scanner   # kept, so what it sent is known for what it is
            self._scanner = None
            self._busy = False
            self._base_asked = None
            self.progress.hide()

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)
