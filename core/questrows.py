"""Explorer ▸ Quests ▸ Quest rows: the current project's quest files, each a row that opens a "Quest
row" tab; the small window that names a new one; and the "Used by" read a Quest row tab shows in its
right pane (step 7 of the window's rebuild, piece 1,
"mock ups look good", the drawing "Quest row tab"); and Explorer ▸ Events, its event files, each opening an "Event" tab (piece 2, the
drawing "Event tab").

In `core` because the window builds the Explorer's parts as it starts and opens the New window
itself (+ New ▸ Quest row…): the shell imports no panel's code. The Quests/Events SQL Editor offers
the folder as a Content part (`panels/questevent/meta.py`) and the tab as its middle part "Quest row"
(`panels/questevent/rowtab.py`).

**What it lists**: the `.sql` files of the folder `core.projectfolders.folder_for(project, QUESTS)`
names for the current project, and of the folders under it, each under its folder, a row
`(folders, "", name, path)` (no WCID: the filter and the line are the file's name without
".sql"). It is the second group of the shelf Explorer ▸ Quests (`shelf`, `core/explorer.py`), after
Encounters' "Quests", folded until opened. Found, never made: with no quests folder the group reads
"Quest rows (0)" and its line says + New makes it.

**Where the work happens**: the listing on screen (a folder of small files, a millisecond), kept
and made again when the current project changes, at More ▸ Reload from disk, when a save into one
of the project's folders is told (`Projects.wrote`, through `watch_scans`), or when a folder it
listed has a new modified time. The "Used by" read (`UseReader`) on a thread of its own: it reads
every weenie and `.es` file of the project (`core/questuse.py`), a second or two on a large one. An event's (`event_users`, piece 2) reads the
project's weenies as Events and signals does (`core.encounter.model.read_folder`, through its
on-disk cache) and its loose `.es` files.

**A row's right click**: Open (bold); Rename…, which opens the row's tab with
its name picked for typing - a quest row's name is its file's, and Save writes the new name's file
and leaves the old one until "Delete the old file too" - so nothing is renamed on disk
from here; and Delete, the file to the bin after one question naming it, refused while a tab holds
its changes, a clean tab open on it closed with it. On a quest row and an event, Duplicate too (the treasure
tables' and recipes' folders share this class and copy by a number, `core/dupnumber.py`; `duplicates`): the New window titled "Duplicate quest
row" (or event), its name box holding the original's name; on Create the copy is written beside the
original as a new file (`write_copy`: the row as the original's file holds it under the new name, written
as ACE's writer writes it, Last Modified now, the original's line ending kept), never over a file there,
and opened as its tab. The Quest row and Event tabs' Edit ▸ Duplicate does the same (`rowtab.py`).

**A new row's name** (`NameWindow`): the row's own rules (`core.questevent.blocking`: one word,
CamelCase, an underscore fine in a quest's name or an event's, nothing a file name or the SQL cannot hold) and
no file of that name in the folder already (any case).
"""
import os
import threading

from PySide6.QtCore import QFile, QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout

from core import folderwalk, gcwindow, pathsay, questuse, rightclick, safewrite
from core import windowfit
from core import projectfolders as PF
from core import questevent as qe
from core.projectfolder import ProjectFolder
from core.questfolder import SHELF
from core.roomy import button_row

OWNER = "questevent"                  # the Quests/Events SQL Editor: a Quest row tab is "questevent:<n>"
QUEST_TITLE, QUEST_TAB = "Quest rows", "Quest row"
SUFFIX = ".sql"
NO_SERVICE = "No project list in this window."
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its {noun}s are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
NO_FOLDER = "No {folder} folder in {name} yet: + New ▸ {new} makes it with the first one."
NONE_FOUND = "No {noun}s in {name}'s {folder} folder yet. + New ▸ {new} starts one."
# a row's right click
OPEN, RENAME, DELETE = "Open", "Rename…", "Delete"
OPEN_TIP = "Open this {noun} as a tab"
RENAME_TIP = ("Open this {noun} with its name picked: type the new name, and Save writes it as a new file; the "
              "old file stays until \"Delete the old file too\"")
DELETE_TIP = "Move this {noun}'s file to the bin, after one question"
DELETE_TITLE = "Delete {noun}"
DELETE_ASK = ("Move {file} to the bin?\n\nIt is not deleted outright: it can be put back from the bin (the "
              "Recycle Bin on Windows). The {noun} on the server is not touched.")
DELETE_REFUSED = "Not deleted: {file} has changes not saved in {where}: save them, or Edit ▸ Discard changes…, there first."
DELETE_NONE = "Nothing was deleted."
DELETE_DONE = "Moved {file} to the bin."
DELETE_LEFT = "{file} could not be moved to the bin and was left where it is."
# the New window: a name only
NEW_TITLE = "New {noun}"
NAME = "Name"
NAME_HINT = "One word, CamelCase"
CREATE, CANCEL = "Create and open as a tab", "Cancel"
INTO = "Save writes {file} into {folder}"
INTO_MADE = "Save writes {file} into {folder}, made with it: the project has no {folder_word} folder yet."
WHY_EMPTY = "Type a name"
WHY_TAKEN = "{file} is already in the folder: open it from Explorer ▸ {where}, or pick another name"
NO_PROJECT_NEW = "{new} needs a project: pick one with the Project picker on the top bar"
NO_FOLDER_NEW = "{new} needs a project with a folder: Project ▸ Project folders ▸ Assign to current project… gives it one"
# Duplicate: the New window filled from the original, the copy written beside it
DUPLICATE = "Duplicate"
DUPLICATE_TIP = "A copy of this {noun} under a new name: written as a new file beside it, opened as a tab"
DUP_TITLE = "Duplicate {noun}"
DUP_NONE = "No copy made."
DUP_DONE = "Made {file} in {folder}, a copy of {old}."
DUP_FAILED = "No copy made: {why}."
MAX_BYTES = 1 << 20                   # as the tabs read a row's file (`panels/questevent/fields.py`)
# the right pane's Used by (`UseReader`)
READING = "Reading the project…"
WEENIE_WORDS = "{wcid} {name}"


def words(kind):
    """What the Explorer, the window and the tab call a kind of row."""
    if kind == qe.EVENT:
        return dict(noun="event", title="Events", tab="Event", folder=PF.EVENTS, new="Event…",
                    where="Events")
    return dict(noun="quest row", title=QUEST_TITLE, tab=QUEST_TAB, folder=PF.QUESTS, new="Quest row…",
                where="Quests ▸ Quest rows")


def folder_of(project, kind):
    """The project's folder for this kind of row (`core.projectfolders`), not made; None with no
    project or one with no folder."""
    if project is None:
        return None
    try:
        return PF.folder_for(project, words(kind)["folder"])
    except Exception:   # noqa: BLE001 - a project it cannot place has none
        return None


def listing(folder):
    """([(folders, "", name, path)] of the `.sql` files in `folder` and under it, {folder: modified
    time} of every folder read)."""
    def keep(f, path):
        if f.lower().endswith(SUFFIX) and not f.startswith("."):
            return f[:-len(SUFFIX)]
        return None
    return folderwalk.listing(folder, keep, sort_names=False)


class RowFolder(ProjectFolder):
    """The Explorer part (`core/projectfolder.py`: `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`; and `opens`, `shelf`), and a row's right click (`menu_rows`)."""
    kind = qe.QUEST
    owner = OWNER                      # the panel whose middle part a row opens in (Treasure tables: "treasure")
    shelf, shelf_at = "", 0
    no_service, no_project, no_folders = NO_SERVICE, NO_PROJECT, NO_FOLDERS
    no_folder, none_found = NO_FOLDER, NONE_FOUND
    listing = staticmethod(listing)        # a kind with a number in its file's name lists it (`core/treasurerows.py`)
    duplicates = False                     # Duplicate offered: not on a folder that says False
    dup_tip = DUPLICATE_TIP                # recipes and treasure tables say a new number (`core/dupnumber.py`)

    def __init__(self, services):
        super().__init__(services)
        self.w = words(self.kind)
        self.title, self.opens = self.w["title"], self.w["tab"]
        self.confirm = self._ask           # a suite answers for him by replacing these
        self.ask_name = lambda folder, start: ask_name(None, self.kind, folder, start)
        self.bin = lambda path: QFile.moveToTrash(path)

    def folder(self):
        return folder_of(self.project(), self.kind)

    def _said(self, text, project):
        w = self.w
        return text.format(noun=w["noun"], folder=w["folder"], new=w["new"],
                           name=project.name if project is not None else "")

    # ---- a row's right click ------------------------------------------------------------
    def _ask(self, text):
        return QMessageBox.question(None, DELETE_TITLE.format(noun=self.w["noun"].capitalize()),
                                    text) == QMessageBox.Yes

    def _action(self, text, tip, slot):
        act = QAction(text, self)
        act.setToolTip(tip.format(noun=self.w["noun"]))
        act.triggered.connect(lambda _c=False: slot())
        return act

    def menu_rows(self, path, host):
        """Open (bold), Duplicate (a quest row's and an event's, `duplicates`), Rename… and Delete. `host`
        is the window: it opens, finds and closes tabs and says a line."""
        opener = self._action(OPEN, OPEN_TIP, lambda: host.open_item(self.owner, path, part=self.opens))
        ren = self._action(RENAME, RENAME_TIP, lambda: self.rename(path, host))
        dele = self._action(DELETE, DELETE_TIP, lambda: self.delete(path, host))
        self._actions = [opener, ren, dele]   # they live as long as the menu they are in
        rows = [rightclick.Row(opener, bold=True)]
        if self.duplicates:
            dup = self._action(DUPLICATE, self.dup_tip, lambda: self.duplicate(path, host))
            self._actions.append(dup)
            rows.append(rightclick.Row(dup))
        return rows + [rightclick.Row(ren), rightclick.Row(dele)]

    def duplicate(self, path, host):
        """Duplicate: the name asked in the New window filled from this row, the copy written beside it
        (`write_copy`) and opened as its tab. The tab id, or None with the line saying why."""
        folder = os.path.dirname(path)
        try:
            start = read_row(path, self.kind).name
        except Exception as exc:   # noqa: BLE001 - said, nothing made
            host.say(DUP_FAILED.format(why=f"{os.path.basename(path)} could not be read ({exc})"))
            return None
        name = self.ask_name(folder, start)
        if not name:
            host.say(DUP_NONE)
            return None
        try:
            new = write_copy(path, self.kind, name)
        except Exception as exc:   # noqa: BLE001 - said, nothing made
            host.say(DUP_FAILED.format(why=getattr(exc, "strerror", None) or exc))
            return None
        projects = host.services.get("projects")
        if projects is not None and hasattr(projects, "wrote"):
            projects.wrote(new)              # the one door every save goes through
        self.touched()
        tid = host.open_item(self.owner, new, part=self.opens)
        host.say(DUP_DONE.format(file=os.path.basename(new), folder=pathsay.said(folder),
                                 old=os.path.basename(path)))
        return tid

    def rename(self, path, host):
        """The row's tab, opened or shown, its name picked for typing. The tab id, or None."""
        tid = host.open_item(self.owner, path, part=self.opens)
        entry = host.part_tabs.get(tid) if tid is not None else None
        if entry is not None and hasattr(entry[1], "rename_asked"):
            entry[1].rename_asked()
        return tid

    def delete(self, path, host):
        """The file to the bin after one question naming it; refused while a tab holds its changes; a
        clean tab open on it closed. Whether it went."""
        name = os.path.basename(path)
        unsaved = host.services.get("unsaved")
        where = unsaved.holds(path) if unsaved is not None else None
        if where:
            host.say(DELETE_REFUSED.format(file=name, where=where))
            return False
        if not self.confirm(DELETE_ASK.format(file=name, noun=self.w["noun"])):
            host.say(DELETE_NONE)
            return False
        try:
            gone = safewrite.to_bin(self.bin, path)   # tried again for about a second while a reader holds it (Windows)
        except OSError:
            gone = False
        if not gone:
            host.say(DELETE_LEFT.format(file=name))
            return False
        tid = host.find_item_tab(self.owner, path, self.opens)
        if tid is not None:
            host.close_tab(tid)
        self.touched()
        host.say(DELETE_DONE.format(file=name))
        return True


class QuestRowFolder(RowFolder):
    """Explorer ▸ Quests ▸ Quest rows."""
    kind = qe.QUEST
    shelf, shelf_at = SHELF, 1
    duplicates = True


class EventFolder(RowFolder):
    """Explorer ▸ Events (piece 2): a top folder of its own, after the Quests shelf."""
    kind = qe.EVENT
    duplicates = True


# ---- Duplicate: a copy of a row's file under a new name ---------------------------------------
def read_row(path, kind):
    """(the row a file holds). Raises with why in words, as the tabs read it."""
    if os.path.getsize(path) > MAX_BYTES:
        raise qe.RowError("it is over 1 MB: not a quest or event file")
    with open(path, "rb") as fh:
        return qe.read(fh.read().decode("utf-8-sig"), kind)


def write_copy(path, kind, name, folder=None):
    """A copy of the row file `path` under `name`, written as a new file into `folder` (the
    original's when None): the row as the file holds it, its name changed and Last Modified now,
    as ACE's writer writes it, with the original's line ending. Never over a file there
    (`FileExistsError`, said). Its path."""
    with open(path, "rb") as fh:
        text = fh.read().decode("utf-8-sig")
    if len(text) > MAX_BYTES:
        raise qe.RowError("it is over 1 MB: not a quest or event file")
    row = qe.read(text, kind)
    row.name, row.last_modified = name, qe.now()
    stop = qe.blocking(row)
    if stop:
        raise qe.RowError(stop[0])
    folder = folder or os.path.dirname(path)
    new = os.path.join(folder, qe.file_name(row))
    if os.path.exists(new):
        raise FileExistsError(WHY_TAKEN.format(file=os.path.basename(new), where=words(kind)["where"]))
    out = qe.sql_of(row)
    if "\r\n" in text:
        out = out.replace("\n", "\r\n")
    safewrite.write_text(new, out, newline="", exclusive=True)
    return new


# ---- the New window: a name only --------------------------------------------------------------
def check_name(text, kind, folder):
    """(the row's name, None), or (the name typed, why it is refused)."""
    name = (text or "").strip()
    if not name:
        return "", WHY_EMPTY
    row = qe.Quest(name=name) if kind == qe.QUEST else qe.Event(name=name)
    stop = qe.blocking(row)
    if stop:
        return name, stop[0]
    file = qe.file_name(row)
    try:
        there = {f.lower() for f in os.listdir(folder)} if folder and os.path.isdir(folder) else set()
    except OSError:
        there = set()
    if file.lower() in there:
        return name, WHY_TAKEN.format(file=file, where=words(kind)["where"])
    return name, None


class NameWindow(QDialog):
    """A new row's name, the file Save will write under it shown; Create greyed while the name is
    refused, the reason shown. `start`: Duplicate's, the original's name filled in, picked for typing,
    the window titled "Duplicate <noun>"."""

    def __init__(self, kind, folder, parent=None, start=None):
        super().__init__(parent)
        self.kind, self.folder, self.w = kind, folder, words(kind)
        self.answer = None
        title = DUP_TITLE if start is not None else NEW_TITLE
        self.setWindowTitle(title.format(noun=self.w["noun"]).capitalize().replace("new", "New"))
        v = QVBoxLayout(self)
        v.addWidget(QLabel(NAME))
        self.name = QLineEdit()
        self.name.setPlaceholderText(NAME_HINT)
        if start is not None:
            self.name.setText(start)
            self.name.selectAll()
        v.addWidget(self.name)
        self.where = QLabel("")
        self.where.setWordWrap(True)
        v.addWidget(self.where)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.why.setStyleSheet("color: #d9534f;")
        v.addWidget(self.why)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        self.ok = QPushButton(CREATE)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        v.addLayout(button_row(self.ok, self.cancel))
        self.name.textChanged.connect(lambda _t: self._check())
        windowfit.keep_room(self)
        self.resize(460, self.sizeHint().height())
        self._check()

    def _check(self):
        name, why = check_name(self.name.text(), self.kind, self.folder)
        file = qe.file_name(qe.Quest(name=name)) if name else "<name>.sql"
        said = (INTO if os.path.isdir(self.folder) else INTO_MADE).format(
            file=file, folder=pathsay.said(self.folder), folder_word=self.w["folder"])
        self.where.setText(said)
        self.why.setText(why or "")
        self.ok.setEnabled(why is None)
        return why is None

    def _done(self):
        if self._check():
            self.answer = check_name(self.name.text(), self.kind, self.folder)[0]
            self.accept()


def ask_name(parent, kind, folder, start=None):
    """Show the small window (`start`: Duplicate's, the original's name); the name chosen, or None."""
    box = NameWindow(kind, folder, parent, start)
    box.exec()
    return box.answer


# ---- Used by: who in the project names the row, read on a thread ------------------------------
class Entry:
    """One line under Used by: its heading, its words, the file a double click opens, and whether
    that is a weenie (a weenie tab) or an `.es` (an EmoteScript file tab)."""
    __slots__ = ("heading", "text", "path", "weenie", "wcid")

    def __init__(self, heading, text, path, weenie, wcid=None):
        self.heading, self.text, self.path, self.weenie = heading, text, path, weenie
        self.wcid = wcid                  # a weenie's WCID where known: its double click opens it on Outline

    def __repr__(self):
        return f"Entry({self.heading!r}, {self.text!r})"


WEENIES, SCRIPTS = "Weenies", "EmoteScript files"
# an event's two headings, in the words Events and signals uses (`panels/encounters/view.py`'s table)
STARTS, GENERATORS = "Started or stopped by", "Generators following it"


def weenie_words(use):
    """"<WCID> <name>" of a weenie that names the row, its name the file's (a file "900001 Quest
    Giver.sql" is "900001 Quest Giver")."""
    stem = os.path.splitext(os.path.basename(use.sql))[0]
    if use.wcid is None or stem.split(" ", 1)[0] == str(use.wcid):
        return stem
    return WEENIE_WORDS.format(wcid=use.wcid, name=stem)


def quest_users(folders, name, should_stop=None):
    """[Entry] of the weenies and `.es` files under `folders` that name the quest `name`, under the
    headings Weenies and EmoteScript files, and whether every file was read."""
    uses = questuse.find(folders, name, emotes=True, should_stop=should_stop)
    out = [Entry(WEENIES, weenie_words(u), u.sql, True, u.wcid) for u in uses if u.sql]
    out += [Entry(SCRIPTS, os.path.basename(u.es), u.es, False) for u in uses if not u.sql and u.es]
    return out, uses.complete


def event_users(folders, name, should_stop=None):
    """[Entry] of who in `folders` names the event `name`: under "Started or stopped by" the weenies
    whose emotes start or stop it and the loose `.es` files naming it; under "Generators following
    it" the generators bound to it (GeneratorEvent, as Events and signals finds them:
    `core.encounter.model.read_folder`, its `events[key].starts`, `stops` and `bound`). And whether
    every file was read."""
    from core import settings
    from core.encounter import model as em
    enc = em.read_folder(folders, should_stop=should_stop, cache_root=settings.cache_dir("encounters"))
    ev = enc.events.get(em.event_key(name)) if name and name.strip() else None
    out, seen = [], set()

    def weenie(heading, wcid):
        part = enc.parts.get(wcid)
        if part is None or (heading, wcid) in seen:
            return
        seen.add((heading, wcid))
        out.append(Entry(heading, enc.label(wcid), part.path, True, wcid))
    if ev is not None:
        for u in list(ev.starts) + list(ev.stops):
            weenie(STARTS, u.wcid)
    complete = enc.complete
    if name and name.strip() and not (should_stop is not None and should_stop()):
        uses = questuse.find(folders, name, emotes=True, should_stop=should_stop)
        out += [Entry(STARTS, os.path.basename(u.es), u.es, False) for u in uses if not u.sql and u.es]
        complete = complete and uses.complete
    if ev is not None:
        for wcid in ev.bound:
            weenie(GENERATORS, wcid)
    return out, complete


class UseReader(QObject):
    """Reads who names a row, on a thread of its own, a read at a time (a newer one asked for while
    one is under way wins). `done(entries, complete)` on the window's thread; `stop` stops and waits."""
    done = Signal(object, bool)
    _read = Signal(int, object, bool)

    def __init__(self, reader=quest_users, parent=None):
        super().__init__(parent)
        self.reader = reader               # (folders, name, should_stop) -> ([Entry], complete)
        self._job = 0
        self._threads = []
        self._stop = False
        self.busy = False
        self.reads = 0                     # reads started, for the suites
        self._read.connect(self._done)

    def read(self, folders, name):
        self._job += 1
        self.reads += 1
        self.busy = True
        self._stop = False
        number, folders, me = self._job, list(folders), self

        def run():
            try:
                got, complete = me.reader(folders, name, lambda: me._stop or me._job != number)
            except Exception:   # noqa: BLE001 - a folder gone mid-read: what was found is nothing
                got, complete = [], False
            if not me._stop:
                me._read.emit(number, got, complete)

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        t = threading.Thread(target=run, name="quest-row-used-by", daemon=True)
        self._threads = [x for x in self._threads if x.is_alive()] + [t]
        t.start()

    def _done(self, number, got, complete):
        if number != self._job or self._stop:
            return
        self.busy = False
        self.done.emit(got, complete)

    def stop(self):
        """Stop and wait for every read (the tab closed, or the application quitting)."""
        self._stop = True
        for t in self._threads:
            t.join(5)
        self._threads = []
        self.busy = False
