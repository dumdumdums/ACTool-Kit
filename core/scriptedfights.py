"""Explorer ▸ Scripted fights: the current project's spawn trees, one row per top generator (step 6
of the window's rebuild, piece 1, and his answers of Dec 2). Encounters offers it as
its Content part (`panels/encounters/meta.py`); it lives in `core` because the window builds the
Explorer's parts as it starts, and the shell imports no panel's code then. A double click on a top
generator opens it as a "Scripted fight: <name>" tab (Encounters' own `MIDDLE` part,
`panels/encounters/fighttab.py`); one already open is shown.

**What it lists** is today's spawn tree list (the Encounters panel's tree, `model.build_trees`)
for the current project's folders: each root - a generator nothing in the project spawns - a row,
`(folders, wcid, name, path, under)` for `core/explorer.py`, opening to what it spawns
(`under`: `[(wcid, name, under)]`, the tree's own nodes, loot left out as the tree leaves it). A
line under a generator, double-clicked, opens that generator's tab with the box the line stands for
picked. The folder shows its count of top generators and starts folded until opened,
as every Explorer folder does.

**Where the work happens:** on a thread of its own (a daemon thread per read, its answer coming
back by a queued signal, as `core/weenie/explorer.py`'s), since a project's folders take seconds to
read the first time.
Reading goes through the Encounters panel's on-disk cache (`settings.cache_dir("encounters")`,
`model.read_folder`'s `cache_root`), so a folder read before is a moment and a file unchanged since
is not opened again, a refused one (a note, a broken file) included: a window's start with the cache
warm opens no file of the project here. The folder's scan (`Projects.read_folder`) is not used: it
does not hold the generator rows, emotes and events the trees are made of. While it reads, the
folder says so (`rows()` is None, `note()` the words); the finished list is kept and handed to the
Explorer as it is (a list of tuples, made on the thread). It is read again when the current
project changes, when a save into one of its folders is told (`Projects.wrote`, through
`watch_scans`), and at More ▸ Reload from disk.
A save told while a read is under way makes that read's rows older than the save: they are dropped and
the folder is read again (`_stale`), not kept.

**"Not spawned by anything here"**: a group at the foot of the list of the
project's weenies that are no generator and that nothing in it spawns (levers, signal senders, loose
weenies: `loose_of`, the old panel's `enc.loose`), each a row opening as the others do. `rows()` leaves the group out (`drawn()` is the Explorer's), since the
frame tells which of Encounters' two folders a right click is on by `rows()`. The group stands
after the top generators (`folders_last`) and the folder's count stays the top generators'.

**A right click** (step 6, piece 4): on a top generator, Open, bold, Duplicate and "Test
levers", which shows the window's Test levers pane (`core.panes.TOOL_PANE`; `shell/toolpanes.py`) filled with that
fight's own events and signals; on a
lever, a row or a line under one (`line_rows`), "Show event X" or "Show signal X" for each event or
signal its Use works (`core.encounter.levers.works`), which opens the Events and signals tab on that
row. Which weenies are levers is worked out with the read, on its thread.
"""
import os
import threading

from PySide6.QtCore import QCoreApplication, QObject, Signal
from PySide6.QtGui import QAction

from core import rightclick, settings
from core import gcwindow
from core.encounter import levers as lv
from core.encounter import model as em
from core.projects import norm

OWNER = "encounters"                    # Encounters' id: a Scripted fight tab is "encounters:<n>"
TITLE = "Scripted fights"
NO_SERVICE = "No project list in this window."
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its scripted fights are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
READING = "Reading {name}'s folders…"
NONE_FOUND = ("No generator in {name}'s folders that nothing else spawns. + New ▸ Scripted fight… starts "
              "one.")
FAILED = "{name}'s folders could not be read: {why}"
MISSING = "(not in the project)"
OPEN = "Open"
OPEN_TIP = "Open this generator's spawn tree as a Scripted fight tab"
EVENTS_TITLE = "Events and signals"     # Encounters' tab of its own (`panels/encounters/meta.py`)
LOOSE = "Not spawned by anything here"     # the group at the foot of the list
DUPLICATE = "Duplicate"
DUPLICATE_TIP = "A copy of this top generator alone, as a new weenie: it spawns the same creatures and generators"
DUPLICATE_NOTE = ("Copies the top generator only; it spawns the same creatures. Nothing else in the fight is "
                  "copied or renamed: its creatures, generators, events, signals and levers are shared with "
                  "the original.")
LEVERS_TITLE = "Test levers"            # Encounters' tool pane
LEVERS_ROW = "Test levers"
LEVERS_TIP = "Show the Test levers pane on the right, to make levers for the project's events and signals"
SHOW_ONE = "Show this {kind} in Events and signals"
SHOW_MANY = "Show {kind} \"{name}\" in Events and signals"
SHOW_TIP = "Open the Events and signals tab on the {kind} \"{name}\", which this lever works"


def under_of(enc, node):
    """[(wcid, name, under)] of what a tree node spawns, as the tree has it."""
    out = []
    for c in node.children:
        p = enc.part(c.wcid)
        name = p.name if p is not None else MISSING
        if c.cycle:
            name += " (spawns its own ancestor)"
        out.append((c.wcid, name, under_of(enc, c)))
    return out


def levers_of(enc):
    """{wcid: [(is_signal, name)]} of the project's levers and what each one's Use works."""
    out = {}
    for wcid, part in enc.parts.items():
        works = lv.works(part)
        if works:
            out[wcid] = works
    return out


def fights_of(enc):
    """The rows for the Explorer: one per root of the project's spawn trees."""
    rows = []
    for node in enc.roots:
        p = enc.part(node.wcid)
        if p is None:
            continue
        rows.append(((), node.wcid, p.name, os.path.normpath(p.path), under_of(enc, node)))
    return rows


def loose_of(enc):
    """The rows of the group at the foot, `LOOSE`: every weenie of the project that is no generator and
    that nothing in the project spawns - levers, signal senders, loose weenies (the old Encounters panel's
    "Not spawned by anything here", `model.Encounter.loose`)."""
    rows = []
    for wcid in enc.loose:
        p = enc.part(wcid)
        if p is not None:
            rows.append(((LOOSE,), wcid, p.name, os.path.normpath(p.path), []))
    return rows


class ScriptedFightFolder(QObject):
    """The Explorer part (`core/explorer.py`'s `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`), and a generator's right click (`menu_rows`)."""
    changed = Signal()
    _read = Signal(int, object, str)         # a read's number, its rows, why it failed (from its thread)

    title = TITLE
    folders_last = True                # the group stands after the top generators, and is not counted in the folder's
    thread_name = "explorer-fights"

    def __init__(self, services):
        super().__init__()
        self.projects = services.get("projects") if services is not None else None
        self._kept = None                  # (project name, folders, rows, why)
        self.levers = {}                   # wcid -> [(is_signal, name)] its Use works, from the last read
        self._job = 0                      # the newest read asked for
        self._asked = None                 # (project name, folders) of the read under way
        self._stale = False                # a save was told while the read under way was reading: its rows are older
        self._since = {}                   # norm(folder) -> `told` when the read began, for a folder with no scan then
        self.reads = 0                     # reads started, for the suites
        self._threads = []
        self._stop = False
        self._actions = []
        self._read.connect(self._done)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            if hasattr(self.projects, "watch_scans"):
                self.projects.watch_scans(self._scan_told)

    def project(self):
        return self.projects.current_project() if self.projects is not None else None

    def _project_changed(self, what):
        if what == "current" or self._kept is not None:
            self.touched()

    def _scan_told(self, scan):
        """A folder told of a save (any panel's): read again when it is, holds or lies in one of
        the project's folders."""
        p = self.project()
        at = getattr(scan, "folder", None)
        if p is None or not at:
            return
        if self._own_scan(at):
            return
        a = norm(at)
        for f in p.folders:
            f = norm(f)
            if a == f or f.startswith(a.rstrip("/\\") + os.sep) or a.startswith(f.rstrip("/\\") + os.sep):
                self.touched()
                return

    def _own_scan(self, folder):
        """Whether this is the first scan kept of a folder that had none when the read began, with no save
        told it since: the Weenies' own read of the folder, not a save, so nothing is read again."""
        key = norm(folder)
        since = self._since.get(key)
        if since is None or self.projects.told(folder) != since:
            return False
        del self._since[key]
        return True

    def arriving(self):
        """Whether a read is under way (`core.explorer.Explorer._asked`)."""
        return self._asked is not None

    def touched(self):
        self._kept = None
        self._stale = self._asked is not None      # a read under way began before this: read again when it ends
        self.changed.emit()

    def reload(self):
        """More ▸ Reload from disk."""
        self.touched()
        return 1

    def _start(self, name, folders):
        self._job += 1
        self._stale = False
        self._asked = (name, tuple(folders))
        self.reads += 1
        number, folders = self._job, list(folders)
        told, scans = getattr(self.projects, "told", None), getattr(self.projects, "scans", None)
        self._since = {} if told is None or scans is None else {norm(f): told(f) for f in folders if norm(f) not in scans}

        def run():
            try:
                rows, why = self.read_rows(folders), ""
            except Exception as exc:          # a folder gone mid-read: said, not raised
                rows, why = [], f"{type(exc).__name__}: {exc}"
            if not self._stop:
                self._read.emit(number, rows, why)

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        t = threading.Thread(target=run, name=self.thread_name, daemon=True)
        self._threads = [x for x in self._threads if x.is_alive()] + [t]
        t.start()

    def read_rows(self, folders):
        """The rows of these folders, on the read's own thread (Explorer ▸ Quests reads its own,
        `core/questfolder.py`)."""
        enc = em.read_folder(folders, should_stop=lambda: self._stop, cache_root=settings.cache_dir("encounters"))
        return fights_of(enc) + loose_of(enc), levers_of(enc)          # the levers too: a lever line's right click

    def _done(self, number, rows, why):
        if number != self._job or self._asked is None:
            return                          # an older read: a newer one is under way
        name, folders = self._asked
        self._asked = None
        if self._stale:                     # told of a save while it read: its rows may lack the save, so read again
            self._stale = False
            self.changed.emit()
            return
        if isinstance(rows, tuple):         # Scripted fights' own read: (rows, levers)
            rows, self.levers = rows
        self._kept = (name, folders, rows, why)
        self.changed.emit()

    def stop(self):
        """Stop and wait for every read (the application quitting)."""
        self._stop = True
        for t in self._threads:
            t.join(5)
        self._threads = []

    def busy(self):
        return self._asked is not None

    def rows(self):
        """The top generators' rows, or None while there is nothing to list yet (no project,
        no folder, still reading, or the read failed: `note()` says which). Not the group's: the
        frame finds which of Encounters' folders a right click is on by these (a quest's NPC may be
        in the group and is Quests' row)."""
        got = self._listed()
        return None if got is None else [r for r in got if not r[0]]

    def drawn(self):
        """What the Explorer draws: `rows()` and the group "Not spawned by anything here" after them."""
        got = self.rows()
        if got is None:
            return None
        kept = self._kept
        return got + ([r for r in kept[2] if r[0]] if kept is not None and not kept[3] else [])

    def _listed(self):
        p = self.project()
        if p is None or not p.folders:
            return None
        folders = tuple(p.folders)
        kept = self._kept
        if kept is not None and kept[0] == p.name and kept[1] == folders:
            return None if kept[3] else list(kept[2])
        if self._asked != (p.name, folders):
            self._start(p.name, folders)
        return None

    def note(self):
        if self.projects is None:
            return NO_SERVICE
        p = self.project()
        if p is None:
            return NO_PROJECT
        if not p.folders:
            return NO_FOLDERS.format(name=p.name)
        kept = self._kept
        if kept is not None and kept[0] == p.name and kept[3]:
            return FAILED.format(name=p.name, why=kept[3])
        if kept is None or kept[0] != p.name:
            return READING.format(name=p.name)
        return NONE_FOUND.format(name=p.name)

    def scope(self):
        p = self.project()
        return p.name if p is not None else None

    def settled(self):
        return self._asked is None

    def menu_rows(self, path, host):
        """Open, bold, Duplicate (a top generator's:, "6 yes": the New weenie
        window, with its line saying the copy is the top generator alone, still spawning the same creatures; no
        other part of the fight is copied or renamed) and Test levers, which shows the window's Test levers pane."""
        act = QAction(OPEN, self)
        act.setToolTip(OPEN_TIP)
        act.triggered.connect(lambda _c=False: host.open_item(OWNER, path))
        self._actions = [act]
        out = [rightclick.Row(act, bold=True)]
        if hasattr(host, "new_weenie") and self._wcid_at(path) is not None:    # a top generator, not a loose weenie
            dup = QAction(DUPLICATE, self)
            dup.setToolTip(DUPLICATE_TIP)
            dup.triggered.connect(lambda _c=False: host.new_weenie(path, note=DUPLICATE_NOTE))
            self._actions.append(dup)
            out.append(rightclick.Row(dup))
        if hasattr(host, "show_tool_pane"):
            lev = QAction(LEVERS_ROW, self)
            lev.setToolTip(LEVERS_TIP)
            lev.triggered.connect(lambda _c=False, w=self._wcid_at(path), h=host: self._levers_for(h, w))
            self._actions.append(lev)
            out.append(lev)
        return out

    def _wcid_at(self, path):
        """The WCID of the top generator whose file is `path`, or None."""
        want = os.path.normpath(path) if path else path
        for row in self.rows() or ():
            if row[3] == want:
                return row[1]
        return None

    def _levers_for(self, host, wcid):
        """Test levers on a top generator: the pane shown, then filled from that fight's names."""
        w = host.show_tool_pane(OWNER, LEVERS_TITLE)
        if w is not None and wcid is not None and hasattr(w, "lever_for_fight"):
            w.lever_for_fight(wcid)

    def line_rows(self, wcid, host):
        """A right click on a line under a generator: for a lever, a row for each event or signal its
        Use works, opening the Events and signals tab on it; nothing for any other weenie."""
        works = self.levers.get(wcid, [])
        out = []
        for is_signal, name in works:
            kind = "signal" if is_signal else "event"
            words = SHOW_ONE.format(kind=kind) if len(works) == 1 else SHOW_MANY.format(kind=kind, name=name)
            act = QAction(words, self)
            act.setToolTip(SHOW_TIP.format(kind=kind, name=name))
            act.triggered.connect(lambda _c=False, s=is_signal, n=name: host.open_tool(
                OWNER, EVENTS_TITLE, then=lambda w: w.show_row(s, n)))
            out.append(act)
        self._actions = out
        return out
