"""Reading a project's folders and base ACE's own content on the panel's
worker thread: the worker (`_Scanner`) and `Scanning`, the part of `ProjectsPanel`
that queues folders, starts and stops the worker, takes each folder it finishes and
says what was read, and stops it when the panel closes.

The worker is handed its whole list at once, the current project's folders first. It reads them one after another on its own thread and sends each
scan back as it finishes; the window's thread keeps each and the panel refreshes, so
the current project's panel (and the Explorer's Weenies, which joins the same read,
`Projects.read_folder`) is ready while the other projects' folders are still read
behind it. Before, the worker was given one folder at a time, each hand-over crossing
to the window's thread and back (0.72 s of idle over 12 hand-overs on the user's machine,
cold). While the other projects' folders are read, every answer about them is what it
was before at the same point: a folder with no scan yet is listed as unread
(`Survey.unscanned`, `unread_folders`, `check_wcid`), nothing new is said.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import atexit
import os
import weakref
from PySide6.QtCore import QMetaObject, QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication
from core.counting import counted
from core import projectbase as pb
from core import gcwindow
from core import places as places_mod
from core import projects as pj
from core import projectsql as psql
from core.pathsay import said as native
from core import settings


class _Scanner(QObject):
    """Reads the list of folders it is handed, one after another, when asked. Touches no
    widget: results cross to the GUI thread as queued signals."""
    progress = Signal(str, int, int)
    begun = Signal(str)                    # a folder's read begins
    done = Signal(object, object)          # (FolderScan, `Projects.told` of the folder as its read began)
    passed = Signal(str)                   # a folder not read: asked for with join, and a scan of it kept meanwhile
    ended = Signal()                       # the list handed is through, or was cancelled
    base_done = Signal(object, object)     # (what was asked for, BaseLists)

    def __init__(self, cache_root, projects=None):
        super().__init__()
        self.cache_root = cache_root
        self.reader = getattr(projects, "read_folder", None)
        self.told = getattr(projects, "told", None)
        self.scans = getattr(projects, "scans", None)
        self.folders = []                  # [(folder, join)]: handed while the worker is idle (`Scanning._pump`)
        self.cancel = False
        self.base_ask = None               # (roots, recipe folders) for read_base
        self.base_cancel = False

    @Slot()
    def read_base(self):
        ask = self.base_ask
        try:
            got = pb.read(ask[0], ask[1], self.cache_root or settings.cache_dir("projects"),
                          should_stop=lambda: self.base_cancel, dat=ask[2] if len(ask) > 2 else None)
        except Exception as err:           # a base folder that cannot be read is said, not fatal
            got = pb.BaseLists(said={k: f"Base ACE could not be read: {err}" for k in psql.LISTED})
        self.base_done.emit(ask, None if self.base_cancel else got)

    @Slot()
    def scan(self):
        """Every folder handed, in order, with no turn of the window's thread between them.
        `join`: only a scan of it was wanted, so one another reader has kept meanwhile (the
        Explorer's, at the window's start) serves and nothing is read. The scans are looked
        at from this thread, a key looked up and never changed here. `told` is noted as each
        read begins: a save told after it makes the scan too old to keep (`set_scan`)."""
        for folder, join in list(self.folders):
            if self.cancel:
                break
            if join and self.scans is not None and pj.norm(folder) in self.scans:
                self.passed.emit(folder)
                continue
            since = self.told(folder) if self.told is not None else None
            self.begun.emit(folder)
            try:
                if self.reader is not None:
                    got = self.reader(folder, on_progress=lambda d, t, f=folder: self.progress.emit(f, d, t),
                                      should_stop=lambda: self.cancel, join=join)
                else:
                    got = pj.scan_folder(folder, self.cache_root,
                                         on_progress=lambda d, t, f=folder: self.progress.emit(f, d, t),
                                         should_stop=lambda: self.cancel)
            except Exception:
                got = pj.FolderScan(folder, exists=os.path.isdir(folder), complete=False)
            self.done.emit(got, since)
        self.ended.emit()


class Scanning:
    # ---- scanning -------------------------------------------------------------------
    def rescan(self, everything=True):
        """Read the assigned folders again (`everything`), or only those with no
        scan yet. On a worker thread, the current project's folders first. A folder with no
        scan yet is asked for with `join`: a read of it already under way (the Explorer's, at
        the window's start) serves, not a second read (`Projects.read_folder`)."""
        folders = [f for _p, f in self.projects.registry.all_folders()
                   if everything or pj.norm(f) not in self.projects.scans]
        if everything:
            self._cancel()
        self._queue(folders, join=not everything)

    def _cancel(self):
        self._pending = []
        self._joinable.clear()
        self._handed = []
        if self._scanner is not None:
            self._scanner.cancel = True

    _scanner = None

    def _queue(self, folders, join=False):
        """Read these folders, after those waiting. `join`: only to have a scan of each (a
        read under way elsewhere serves); without it, a read of its own, as after a change -
        which a folder asked for both ways gets."""
        for f in folders:
            key = pj.norm(f)
            waiting = key in [pj.norm(p) for p in self._pending]
            if not join:
                self._joinable.discard(key)
            elif not waiting:
                self._joinable.add(key)
            if not waiting:
                self._pending.append(f)
        self._pump()

    def _ensure_worker(self):
        if self._thread is not None:
            return
        self._scanner = _Scanner(self.projects.cache_root, self.projects)
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._thread = QThread(self)
        self._scanner.moveToThread(self._thread)
        self._scanner.progress.connect(self._scan_progress)
        self._scanner.begun.connect(self._scan_begun)
        self._scanner.done.connect(self._scan_done)
        self._scanner.passed.connect(self._scan_passed)
        self._scanner.ended.connect(self._scan_ended)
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
        """Hand the worker every folder waiting, as one list, the current project's first; what is asked for while it reads waits for the next list."""
        if self._busy:
            return
        if not self._pending:
            self.progress.hide()
            return
        mine = self._current_folders()
        folders = sorted(self._pending, key=lambda f: pj.norm(f) not in mine)   # stable: otherwise as asked
        asked = [(f, pj.norm(f) in self._joinable) for f in folders]
        self._pending = []
        self._joinable.clear()
        self._ensure_worker()
        self._busy = True
        self._handed = [f for f, _join in asked]
        self._scanner.folders = asked
        self._scanner.cancel = False
        self.progress.setRange(0, 0)
        self.progress.show()
        QMetaObject.invokeMethod(self._scanner, "scan", Qt.QueuedConnection)

    def _current_folders(self):
        """norm() of each folder of the current project."""
        p = self.projects.current_project()
        return {pj.norm(f) for f in p.folders} if p is not None else set()

    @property
    def current_reading(self):
        """True while a folder of the current project waits to be read here or is being
        read: once False, its panel and lists are whole, whatever other projects' folders
        are still read behind it (`scanning`)."""
        waiting = {pj.norm(f) for f in self._pending + self._handed}
        return bool(waiting & self._current_folders())

    def _handed_off(self, folder):
        """A folder of the list handed is answered for: read, or passed by."""
        key = pj.norm(folder)
        for k, f in enumerate(self._handed):
            if pj.norm(f) == key:
                del self._handed[k]
                return

    def _scan_begun(self, folder):
        if self.sender() is not None and self.sender() is not self._scanner:
            return          # from a worker that has been stopped
        self.say(self._lead() + f"Reading {native(folder)}…")
        self.progress.setRange(0, 0)

    def _scan_passed(self, folder):
        """Asked for only to have a scan of it, and another reader's is kept now (the
        Explorer's, at the window's start): no read, and this panel was told of it."""
        if self.sender() is not None and self.sender() is not self._scanner:
            return
        self._handed_off(folder)

    def _scan_ended(self):
        """The list handed is through: the next list, or the sum-up of what was read."""
        if self.sender() is not None and self.sender() is not self._scanner:
            return
        self._busy = False
        self._handed = []
        if not self._pending:
            self._summed = self._lead() + self._summary()
            self.say(self._summed)
        self._pump()

    def _scan_progress(self, folder, done, total):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)
        self.said = self._lead() + f"Reading {native(folder)}: {done:,} of {total:,} files"
        self.status.setText(self.said)

    def _scan_done(self, scan, since=None):
        if self.sender() is not None and self.sender() is not self._scanner:
            return          # from a worker that has been stopped
        self._handed_off(scan.folder)
        if scan.complete:
            self._own = True
            try:
                # one read served two (`Projects.read_folder`): kept already by the other, told once
                kept = (self.projects.scans.get(pj.norm(scan.folder)) is scan
                        or self.projects.set_scan(scan, since) is not False)
            finally:
                self._own = False
            if kept:
                self.refresh(pick=self.current())
            else:
                self._queue([scan.folder])      # a save told the folder while it was read: read it again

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
        more = [counted(len(s.rows(kind)), word) for kind, word in (
            (psql.EVENT, "event"), (psql.QUEST, "quest"), (psql.RECIPE, "recipe"),
            (psql.TREASURE, "treasure table")) if s.rows(kind)]
        return (f"{len(s.items):,} weenies in {counted(len(self.projects.registry.all_folders()), 'folder')}; "
                + ("; ".join(more) + "; " if more else "")
                # the Project panel's own checks: Encounters and the other panels check
                # more, and are not counted here
                + (f"{counted(problems, 'problem')} to look at." if problems else "no problems found in the weenies."))

    # ---- base ACE's own events, quests, recipes and treasure ---------------------------
    def _base_want(self):
        """What base ACE is now: (its folders, its recipe folders, the client portal dat set or "": its
        ClothingBase ids are read with them, on the worker, K132)."""
        dat = self._dat_path()
        if self.baseace is None:
            return (), (), dat
        return tuple(self.baseace.folders), tuple(self.baseace.recipes()), dat

    def _dat_path(self):
        """The client portal dat set in Folders, or "" (no places, none set)."""
        if self.places is None:
            return ""
        try:
            return self.places.get(places_mod.DAT) or ""
        except Exception:
            return ""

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

    def _place_changed(self, key):
        """A place was set: the client portal dat is the one that matters here (its ClothingBase ids are
        read again with Base ACE's lists, on the worker)."""
        if key == places_mod.DAT:
            self.read_base()

    @property
    def base_reading(self):
        return self._base_asked is not None

    def stop(self):
        """End the worker. Safe to call again."""
        self._pending = []
        self._handed = []
        self._joinable.clear()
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
