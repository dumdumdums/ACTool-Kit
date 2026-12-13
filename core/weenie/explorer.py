"""Explorer ▸ Weenies: the current project's weenies, for the left pane's tree
(`core/explorer.py`). The Weenie panel offers it as its Content part (`panels/weenie/
meta.py`); it lives in `core` because the window builds it as it starts, and the shell
imports no panel's code then.

**What it lists.** Every weenie the project scans hold for the current project's
folders (`core.projects.Projects.scans`, the same scans the Project panel, the Weenie
panel's project view and every "next free" number read; a save in any panel puts its
file in them through `Projects.wrote`, so the tree follows without a reload). Each
weenie is under the folders it is in on disk, from the folder assigned to the project
down. a
leading `Weenies` (or ACE's `sql/weenies`) folder is left out, since the tree's own top
folder is "Weenies"; an assigned folder that is not the project's root and is not named
`Weenies` is a folder of its own name; a file two assigned folders both hold is listed
once, under the deeper.

**Where the work happens.** A folder of the current project with no scan yet is read on
a thread of this object's own (`core.projects.scan_folder`, through the scans' on-disk
cache, so a folder unchanged since last time is not read again), and the scan handed to
the service on the window's thread (`set_scan` with `since`, so a save made meanwhile
wins); a read that is no longer wanted (the project changed) is dropped when it comes
back. "Reload from disk" reads every folder of the project again the same way. A folder
with no scan yet is asked for with `join` (`Projects.read_folder`): at the window's start
the Project panel's worker asks for the same folder (the current project's come first in
its list, `panels/projects/scanning.py`), and whichever began first is the one read, its
scan handed to both. The rows
are made on the window's thread from the scans in hand: no file is opened there.
"""
import os
import threading

from PySide6.QtCore import QCoreApplication, QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMessageBox

from core import emotefiles, rightclick
from core import safewrite
from core import gcwindow
from core import projects as pj

TITLE = "Weenies"
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its weenies are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
READING = "Reading {name}'s folders…"
NONE_FOUND = "No weenies in {name}'s folders."
NO_SERVICE = "No project list in this window."
# a weenie's right click
OPEN, DUPLICATE, RENAME, DELETE = "Open", "Duplicate", "Rename\u2026", "Delete"
OPEN_TIP = "Open this weenie as a tab"
# step 12, piece 1: the Batch maker on the weenie's tab, offered while the window has one to lend (`batch_tool`)
BATCH = "Batch maker\u2026"
BATCH_TIP = "Open this weenie's tab on its Batch maker heading: copies of it, each with its own WCID"
DUPLICATE_TIP = ("The New weenie window, starting from this weenie: a new WCID and name, into the current "
                 "project, opened as a tab")
RENAME_TIP = ("A new name and a new WCID for this weenie and its file, and the references to its old WCID in "
              "the current project's weenies (refused while it has changes not saved)")
DELETE_TIP = "Move this weenie's file, and its EmoteScript copy if it has one, to the bin"
DELETE_ASK = ("Move {file} to the bin?{es}\n\nIt is not deleted outright: it can be put back from the bin "
              "(the Recycle Bin on Windows).")
DELETE_ES = "\n\nIts EmoteScript copy {es} goes with it."
DELETE_REFUSED = ("Not deleted: {file} has changes not saved in {where}: save them, or Edit \u25b8 Discard "
                  "changes\u2026, there first.")
DELETE_NOT = "Not deleted: {file} is {why}."
DELETE_NONE = "Nothing was deleted."
DELETE_DONE = "Moved {file} to the bin{es}."
DELETE_LEFT = "{file} could not be moved to the bin and was left where it is."


def _drop_lead(parts):
    """The folders under the tree's own "Weenies": a leading Weenies, or sql/weenies, left out."""
    low = [p.casefold() for p in parts]
    if len(low) >= 2 and low[0] == "sql" and low[1] == "weenies":
        return parts[2:]
    if low and low[0] == "weenies":
        return parts[1:]
    return parts


class WeenieFolder(QObject):
    changed = Signal()
    arrived = Signal()                       # a read ended with nothing for `changed` to say (the scan was kept already)
    _read = Signal(object, int, object)      # (FolderScan, since, the generation it was asked for)

    title = TITLE

    def __init__(self, services):
        super().__init__()
        self.projects = services.get("projects")
        self.reading = set()                 # norm(folder) being read on a thread
        self.generation = 0                  # a read asked for an older project is dropped
        self.dropped = 0                     # reads dropped so, for the suites
        self._threads = []
        self._stop = False
        self.confirm = self._ask             # a suite answers for him by replacing this
        self.bin = safewrite.trash    # the panel's own bin path (`panels/weenie/view.py`)
        self._read.connect(self._arrived)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            self.projects.watch_scans(self._scan_kept)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)
        self.read_missing()

    # ---- the current project and its scans -----------------------------------------
    def project(self):
        if self.projects is None:
            return None
        name = self.projects.current()
        return self.projects.registry.find(name) if name else None

    def _project_changed(self, _what):
        self.generation += 1
        self.read_missing()
        self.changed.emit()

    def _scan_kept(self, scan):
        p = self.project()
        if p is not None and any(pj.norm(f) == pj.norm(scan.folder) for f in p.folders):
            self.changed.emit()

    def read_missing(self):
        """Read on a thread each folder of the current project that has no scan yet."""
        p = self.project()
        if p is None:
            return 0
        started = 0
        for folder in p.folders:
            key = pj.norm(folder)
            if key not in self.projects.scans and key not in self.reading:
                self._start(folder, join=True)
                started += 1
        return started

    def reload(self):
        """More ▸ Reload from disk: every folder of the current project read again."""
        p = self.project()
        if p is None:
            return 0
        n = 0
        for folder in p.folders:
            if pj.norm(folder) not in self.reading:
                self._start(folder)
                n += 1
        if n:
            self.changed.emit()
        return n

    def _start(self, folder, join=False):
        key = pj.norm(folder)
        self.reading.add(key)
        since = self.projects.told(folder)
        gen = self.generation
        root = self.projects.cache_root

        reader = getattr(self.projects, "read_folder", None)

        def run():
            try:
                if reader is not None:         # a read of it already under way (the Project panel's) serves
                    got = reader(folder, should_stop=lambda: self._stop, join=join)
                else:
                    got = pj.scan_folder(folder, root, should_stop=lambda: self._stop)
            except Exception:                 # a folder that cannot be read: an empty scan, said as none found
                got = pj.FolderScan(folder, exists=False)
            if not self._stop:
                self._read.emit(got, since, gen)

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        t = threading.Thread(target=run, name="explorer-weenies", daemon=True)
        self._threads.append(t)
        t.start()

    def _arrived(self, scan, since, gen):
        self.reading.discard(pj.norm(scan.folder))
        self._threads = [t for t in self._threads if t.is_alive()]
        if gen != self.generation:
            self.dropped += 1
            self.read_missing()
            self.changed.emit()
            return
        if scan.complete:
            if self.projects.scans.get(pj.norm(scan.folder)) is scan:
                self.arrived.emit()           # one read served two (`Projects.read_folder`): the other kept it
                return
            if not self.projects.set_scan(scan, since=since):
                self._start(scan.folder)      # a save told the folder meanwhile: read it again
            # kept: `_scan_kept`, told by the service, has said changed (once, the Explorer held:
            # a second word here made the tree again for nothing)
            return
        self.changed.emit()

    def stop(self):
        """Stop and wait for every read (the application quitting)."""
        self._stop = True
        for t in self._threads:
            t.join(5)
        self._threads = []

    # ---- a weenie's right click ---------------------------------------------------------
    @staticmethod
    def _ask(text):
        return QMessageBox.question(None, "Delete weenie", text) == QMessageBox.Yes

    def _action(self, words, tip, slot=None, enabled=True):
        act = QAction(words, self)
        act.setToolTip(tip)
        act.setEnabled(enabled)
        if slot is not None:
            act.triggered.connect(lambda _c=False: slot())
        return act

    def menu_rows(self, path, host):
        """The rows a right click on this weenie offers: Open (the default, bold),
        Duplicate, Batch maker\u2026 (while the window can show it), Rename\u2026, Delete and History on
        GitHub\u2026, for a weenie open or not.
        `host` is the window (`shell/frame.py`): it finds the weenie's tab, opens and closes
        tabs, says a line and has the History row.

        Duplicate opens the New weenie window starting from this weenie's file, and Rename\u2026
        the Rename\u2026 window (step 2, piece 4, his "c", Dec 2): both the window's
        (`new_weenie`, `rename_weenie`), for a weenie open or not; Rename\u2026 says why when it
        is refused."""
        keep = []                            # the actions live as long as the menu they are in
        opener = self._action(OPEN, OPEN_TIP, lambda: host.open_item("weenie", path))
        dup = self._action(DUPLICATE, DUPLICATE_TIP, lambda: host.new_weenie(path))
        ren = self._action(RENAME, RENAME_TIP, lambda: host.rename_weenie(path))
        dele = self._action(DELETE, DELETE_TIP, lambda: self.delete(path, host))
        keep += [opener, dup, ren, dele]
        rows = [rightclick.Row(opener, bold=True), rightclick.Row(dup)]
        if getattr(host, "batch_lent", None) is not None and host.batch_lent():
            batch = self._action(BATCH, BATCH_TIP, lambda: host.batch_tool(path))
            keep.append(batch)
            rows.append(rightclick.Row(batch))
        self._kept = keep
        rows += [rightclick.Row(ren), rightclick.Row(dele)]
        history = host.history_row(path)
        if history is not None:
            rows.append(history)
        return rows

    def delete(self, path, host):
        """Move a weenie's file, and its EmoteScript copy, to the bin after one question
        naming the file; refused, with the reason, while any panel holds changes not saved
        to it. A tab open on it, with nothing unsaved, is closed. Returns whether it went."""
        name = os.path.basename(path)
        unsaved = host.services.get("unsaved")
        where = unsaved.holds(path) if unsaved is not None else None
        if where:
            host.say(DELETE_REFUSED.format(file=name, where=where))
            return False
        ok, no = pj.deletable(self.projects.registry, [path])
        if not ok:
            host.say(DELETE_NOT.format(file=name, why=no[0][1]))
            return False
        scripts = emotefiles.for_delete([path])
        es = "".join(DELETE_ES.format(es=os.path.basename(e)) for e, _edited in scripts)
        if not self.confirm(DELETE_ASK.format(file=name, es=es)):
            host.say(DELETE_NONE)
            return False
        try:
            gone = bool(self.bin(path)) and not os.path.exists(path)
        except OSError:
            gone = False
        if not gone:
            host.say(DELETE_LEFT.format(file=name))
            return False
        left = []
        for e, _edited in scripts:           # a copy goes only where its weenie went
            try:
                done = bool(self.bin(e)) and not os.path.exists(e)
            except OSError:
                done = False
            if not done:
                left.append(os.path.basename(e))
        self.projects.wrote(path)            # every list of the project's weenies follows
        tid = host.find_item_tab("weenie", path)
        if tid is not None:
            host.close_tab(tid)
        host.say(DELETE_DONE.format(file=name, es=(f"; {', '.join(left)} could not be moved and was left"
                                                    if left else (" with its EmoteScript copy" if scripts else ""))))
        return True

    # ---- what the tree remembers of it --------------------------------------------------
    def scope(self):
        """What the folders left open are kept under: the current project's name (the
        Explorer remembers them per project, his "b", Dec 1), or None with no project."""
        p = self.project()
        return p.name if p is not None else None

    def settled(self):
        """Whether every folder of the project has been read: only then is a folder kept
        open that is no longer there forgotten."""
        p = self.project()
        return p is not None and not any(pj.norm(f) in self.reading for f in p.folders)

    def arriving(self):
        """Whether a folder of the project is being read on a thread (`core.explorer.Explorer._asked`)."""
        p = self.project()
        return p is not None and any(pj.norm(f) in self.reading for f in p.folders)

    # ---- what the tree shows --------------------------------------------------------
    def note(self):
        """Why there is nothing to list, in plain words."""
        if self.projects is None:
            return NO_SERVICE
        p = self.project()
        if p is None:
            return NO_PROJECT
        if not p.folders:
            return NO_FOLDERS.format(name=p.name)
        if any(pj.norm(f) in self.reading for f in p.folders):
            return READING.format(name=p.name)
        return NONE_FOUND.format(name=p.name)

    def rows(self):
        """[(folders, wcid, name, path)] of the current project's weenies, or None while
        there is nothing to list (`note` says why)."""
        p = self.project()
        if p is None or not p.folders:
            return None
        root = None
        try:
            from core import projectfolders
            root = projectfolders.root_of(p)
        except Exception:
            pass
        seen, out = set(), []
        # the deeper folder first, so a file two assigned folders hold is under the deeper
        for folder in sorted(p.folders, key=lambda f: len(pj.norm(f)), reverse=True):
            scan = self.projects.scans.get(pj.norm(folder))
            if scan is None:
                continue
            own = os.path.basename(os.path.normpath(folder))
            lead = () if (root and pj.norm(folder) == pj.norm(root)) or own.casefold() == "weenies" else (own,)
            base = os.path.normpath(folder)
            for f in scan.weenies:
                k = pj.norm(f.path)
                if k in seen:
                    continue
                seen.add(k)
                rel = os.path.relpath(os.path.dirname(os.path.normpath(f.path)), base)
                parts = tuple(x for x in rel.replace("\\", "/").split("/") if x and x != ".")
                out.append((lead + tuple(_drop_lead(list(parts))), f.wcid, f.name or f.class_name or "",
                            os.path.normpath(f.path)))
        if not out and any(pj.norm(f) in self.reading for f in p.folders):
            return None
        return out or None
