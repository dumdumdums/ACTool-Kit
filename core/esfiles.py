"""Explorer ▸ EmoteScript files: the loose `.es` files of the current project's "ES" folder,
and the small window that names a new one or renames one (step 2 of the window's rebuild,
piece 6; his list, Dec 2, and his "looks good" to question 77 of the design notes). In `core` because the window builds the Explorer's parts as it starts and opens
these windows itself: the shell imports no panel's code.

**What it lists.** The `.es` files in the folder `core.projectfolders.folder_for(project,
ES)` names for the current project - the folder a scripted fight's "Save .es…" starts in
(`panels/encounters/scriptpane.py`) and where the Quest builder keeps the emote sets a
replace removed (`panels/encounters/quests.py`) - and in the folders under it, each under
its folder. It is found, never made, to be listed: with no "ES" folder the heading still
reads "EmoteScript files (0)" and its line says how one is made. The `.es` copies beside
weenies (`<weenie folder>/EmoteScript/<file>.es`, `core/emotefiles.py`) are not listed:
they stay reached from each weenie's Emotes tab. Only a copy is passed over, a file whose
weenie stands beside its `EmoteScript` folder; any other `.es` there is listed.

A row is `(folders, "", file name, path)` for `core/explorer.py`: no WCID, so the filter
matches the file's name, the WCID sort is by name, and the line reads the file's name.

**Where the work happens:** on screen. An ES folder holds a handful of files, and listing a
folder is a millisecond; the listing is kept, and made again only when the current project
changes, after this window's own writes (`touched`), with More ▸ Reload from disk, or when a
folder it listed has a new modified time (one `stat` a folder each time the tree is made).
A file another panel writes there (a scripted fight's Save .es…) shows the next time the
tree is made, or at Reload from disk.

**A file's right click** (the same short set as a weenie's): Open (the
default, bold), Rename… and Delete. Delete moves the file to the bin after one question
naming it; refused, with the reason, while it holds changes not saved in a tab
(`Unsaved.holds`); a tab open on it with nothing unsaved closes with it. Rename… asks the new
name in the small window (`NameWindow`), with the same checks as a new file, and the open
tab, if any, follows the file. Duplicate: the New window titled "Duplicate EmoteScript file", its name box holding the original's
name; on Create the copy is written beside the original, byte for byte what its file holds, never over a
file there (the name window refuses a name the folder holds, and the write is exclusive), and opened as
its tab. The tab's Edit ▸ Duplicate is the same (`core/estab.py`).

**A name** (`check_name`): ".es" is added when it is not typed; a name already in the folder
(any case) is refused; an underscore is refused with the reason, as filenames may hold
spaces and never underscores (CLAUDE.md); so are the characters Windows refuses in a file
name, a name ending in a dot or a space, and the names Windows keeps for devices.
"""
import os

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout

from core import emotefiles, folderwalk, rightclick
from core import safewrite
from core import projectfolders as PF
from core.projectfolder import ProjectFolder

OWNER = "es"                          # the Explorer part's owner id, and a tab of one's "es:<n>"
TITLE = "EmoteScript files"
SUFFIX = ".es"
NO_SERVICE = "No project list in this window."
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its EmoteScript files are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
NO_ES = "No ES folder in {name} yet: + New ▸ EmoteScript file… makes it with the first file."
NONE_FOUND = "No EmoteScript files in {name}'s ES folder."
# a file's right click
OPEN, RENAME, DELETE = "Open", "Rename…", "Delete"
DUPLICATE = "Duplicate"
DUPLICATE_TIP = "A copy of this EmoteScript file under a new name: written beside it, opened as a tab"
DUP_NONE = "No copy made."
DUP_DONE = "Made {file} in {folder}, a copy of {old}."
DUP_FAILED = "No copy made: {why}."
OPEN_TIP = "Open this EmoteScript file as a tab"
RENAME_TIP = "A new name for this EmoteScript file (refused while it has changes not saved)"
DELETE_TIP = "Move this EmoteScript file to the bin"
DELETE_TITLE = "Delete EmoteScript file"
DELETE_ASK = ("Move {file} to the bin?\n\nIt is not deleted outright: it can be put back from the bin "
              "(the Recycle Bin on Windows).")
DELETE_REFUSED = ("Not deleted: {file} has changes not saved in {where}: save them, or Edit ▸ Discard "
                  "changes…, there first.")
DELETE_NONE = "Nothing was deleted."
DELETE_DONE = "Moved {file} to the bin."
DELETE_LEFT = "{file} could not be moved to the bin and was left where it is."
RENAME_REFUSED = ("Not renamed: {file} has changes not saved in {where}: save them, or Edit ▸ Discard "
                  "changes…, there first.")
RENAME_NONE = "Nothing was renamed."
RENAME_DONE = "Renamed {old} to {new}."
RENAME_FAILED = "Not renamed: {why}."
# the small window: a new file's name, or a file's new name
NEW_TITLE, RENAME_TITLE = "New EmoteScript file", "Rename EmoteScript file"
DUP_TITLE = "Duplicate EmoteScript file"
NAME = "Name"
NAME_HINT = "A name for the file: .es is added"
CREATE, RENAME_BUTTON, CANCEL = "Create and open as a tab", "Rename", "Cancel"
INTO = "Into {folder}"
INTO_MADE = "Into {folder}: the project has no ES folder yet, so it is made now."
BECOMES = "The file will be {file}"
# why a name is refused
WHY_EMPTY = "Type a name for the file"
WHY_UNDERSCORE = "A file name may hold spaces, never underscores: write a space instead"
WHY_CHARS = "A file name cannot hold any of  < > : \" / \\ | ? *"
WHY_END = "A file name cannot end in a dot or a space"
WHY_DEVICE = "{name} is a name Windows keeps for a device: pick another"
WHY_TAKEN = "{file} is already in the folder: pick another name"
WHY_SAME = "That is its name now"
_BAD = set('<>:"/\\|?*') | {chr(c) for c in range(32)}
_DEVICES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


def check_name(text, folder, old=None):
    """(the file name, None) for a name typed, ".es" added when it is not there, or (the
    file name or "", why it is refused). `old`: the file being renamed, whose own name is
    not "taken" when only its case changes."""
    name = (text or "").strip()
    if not name:
        return "", WHY_EMPTY
    if not name.lower().endswith(SUFFIX):
        name += SUFFIX
    stem = name[:-len(SUFFIX)]
    if "_" in name:
        return name, WHY_UNDERSCORE
    if any(c in _BAD for c in name):
        return name, WHY_CHARS
    if not stem.strip() or stem != stem.rstrip(". "):
        return name, WHY_END if stem.strip() else WHY_EMPTY
    if stem.split(".")[0].strip().lower() in _DEVICES:
        return name, WHY_DEVICE.format(name=stem)
    if old is not None and name == os.path.basename(old):
        return name, WHY_SAME
    try:
        there = {f.lower() for f in os.listdir(folder)} if folder and os.path.isdir(folder) else set()
    except OSError:
        there = set()
    mine = os.path.basename(old).lower() if old is not None else None
    if name.lower() in there and name.lower() != mine:
        return name, WHY_TAKEN.format(file=name)
    return name, None


def is_copy(path):
    """Whether this `.es` is a weenie's copy (`core/emotefiles.py`): in an `EmoteScript`
    folder with its weenie's `.sql` standing beside that folder."""
    folder, base = os.path.split(os.path.normpath(path))
    if os.path.basename(folder) != emotefiles.FOLDER:
        return False
    return os.path.isfile(os.path.join(os.path.dirname(folder), base[:-len(SUFFIX)] + ".sql"))


def listing(folder):
    """([(folders, "", name, path)] of the `.es` files in `folder` and under it, {folder:
    modified time} of every folder read)."""
    def keep(f, path):
        if not f.lower().endswith(SUFFIX) or f.startswith("."):
            return None
        if is_copy(path):
            return None
        return f
    return folderwalk.listing(folder, keep, sort_names=False)


class EsFolder(ProjectFolder):
    """The Explorer part (`core/projectfolder.py`: `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`), and a file's right click (`menu_rows`). Told by its own Rename and Delete, not by
    saves elsewhere."""
    title = TITLE
    folder_kind = PF.ES
    hears_saves = False
    no_service, no_project, no_folders = NO_SERVICE, NO_PROJECT, NO_FOLDERS
    no_folder, none_found = NO_ES, NONE_FOUND
    listing = staticmethod(listing)

    def __init__(self, services):
        super().__init__(services)
        self.confirm = self._ask           # a suite answers for him by replacing these
        self.ask_name = self._ask_name
        self.ask_copy = lambda path: ask_name(None, os.path.dirname(path), start=path)   # Duplicate's window
        self.bin = safewrite.trash

    # ---- a file's right click -----------------------------------------------------------
    @staticmethod
    def _ask(text):
        return QMessageBox.question(None, DELETE_TITLE, text) == QMessageBox.Yes

    @staticmethod
    def _ask_name(path):
        return ask_name(None, os.path.dirname(path), old=path)

    def _action(self, words, tip, slot):
        act = QAction(words, self)
        act.setToolTip(tip)
        act.triggered.connect(lambda _c=False: slot())
        return act

    def menu_rows(self, path, host):
        """Open (the default, bold), Duplicate, Rename… and Delete, for a file open or not. `host` is
        the window: it opens, finds and closes tabs and says a line."""
        opener = self._action(OPEN, OPEN_TIP, lambda: host.open_item(OWNER, path))
        dup = self._action(DUPLICATE, DUPLICATE_TIP, lambda: self.duplicate(path, host))
        ren = self._action(RENAME, RENAME_TIP, lambda: self.rename(path, host))
        dele = self._action(DELETE, DELETE_TIP, lambda: self.delete(path, host))
        self._actions = [opener, dup, ren, dele]   # they live as long as the menu they are in
        return [rightclick.Row(opener, bold=True), rightclick.Row(dup), rightclick.Row(ren),
                rightclick.Row(dele)]

    def duplicate(self, path, host):
        """Duplicate: a name asked in the New window filled from this file's, the copy written beside
        it as its file holds it (changes not saved in a tab are not in it) and opened as its tab. The
        tab id, or None with the line saying why."""
        typed = self.ask_copy(path)
        if not typed:
            host.say(DUP_NONE)
            return None
        folder = os.path.dirname(path)
        new_name, why = check_name(typed, folder)
        if why:
            host.say(DUP_FAILED.format(why=why))
            return None
        new = os.path.join(folder, new_name)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
            safewrite.write_bytes(new, data, exclusive=True)     # never over a file there
        except OSError as exc:
            host.say(DUP_FAILED.format(why=getattr(exc, "strerror", None) or exc))
            return None
        self.touched()
        tid = host.open_item(OWNER, new)
        host.say(DUP_DONE.format(file=new_name, folder=folder, old=os.path.basename(path)))
        return tid

    @staticmethod
    def _holder(path, host):
        unsaved = host.services.get("unsaved")
        return unsaved.holds(path) if unsaved is not None else None

    def delete(self, path, host):
        """The file to the bin after one question naming it; refused while a tab holds its
        changes unsaved; a clean tab open on it closed. Whether it went."""
        name = os.path.basename(path)
        where = self._holder(path, host)
        if where:
            host.say(DELETE_REFUSED.format(file=name, where=where))
            return False
        if not self.confirm(DELETE_ASK.format(file=name)):
            host.say(DELETE_NONE)
            return False
        try:
            gone = bool(self.bin(path)) and not os.path.exists(path)
        except OSError:
            gone = False
        if not gone:
            host.say(DELETE_LEFT.format(file=name))
            return False
        tid = host.find_item_tab(OWNER, path)
        if tid is not None:
            host.close_tab(tid)
        self.touched()
        host.say(DELETE_DONE.format(file=name))
        return True

    def rename(self, path, host):
        """A new name for the file, asked in the small window; refused while a tab holds its
        changes unsaved; an open tab follows the file. The new path, or None."""
        name = os.path.basename(path)
        where = self._holder(path, host)
        if where:
            host.say(RENAME_REFUSED.format(file=name, where=where))
            return None
        typed = self.ask_name(path)
        if not typed:
            host.say(RENAME_NONE)
            return None
        folder = os.path.dirname(path)
        new_name, why = check_name(typed, folder, old=path)
        if why:
            host.say(RENAME_FAILED.format(why=why))
            return None
        new = os.path.join(folder, new_name)
        try:
            if os.path.exists(new) and os.path.normcase(new) != os.path.normcase(path):
                raise FileExistsError(WHY_TAKEN.format(file=new_name))
            os.rename(path, new)
        except OSError as exc:
            host.say(RENAME_FAILED.format(why=getattr(exc, "strerror", None) or exc))
            return None
        tid = host.find_item_tab(OWNER, path)
        if tid is not None:
            host.part_tabs[tid][1].moved_to(new)
            host.show_frame()
        self.touched()
        host.say(RENAME_DONE.format(old=name, new=new_name))
        return new


class NameWindow(QDialog):
    """A name for an EmoteScript file: a new one in `folder` (made when missing, said so), or
    `old`'s new name, or (`start`, Duplicate's) a copy of `start`, its name filled in. Create (or
    Rename) greyed while the name is refused, the reason shown."""

    def __init__(self, folder, old=None, parent=None, start=None):
        super().__init__(parent)
        self.folder, self.old = folder, old
        self.answer = None
        self.setWindowTitle(RENAME_TITLE if old else DUP_TITLE if start else NEW_TITLE)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(NAME))
        self.name = QLineEdit()
        self.name.setPlaceholderText(NAME_HINT)
        if old or start:
            self.name.setText(os.path.basename(old or start)[:-len(SUFFIX)])
            self.name.selectAll()
        v.addWidget(self.name)
        self.becomes = QLabel("")
        v.addWidget(self.becomes)
        self.where = QLabel(INTO.format(folder=folder) if old or os.path.isdir(folder)
                            else INTO_MADE.format(folder=folder))
        self.where.setWordWrap(True)
        v.addWidget(self.where)
        self.why = QLabel("")
        self.why.setWordWrap(True)
        self.why.setStyleSheet("color: #d9534f;")
        v.addWidget(self.why)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        self.ok = QPushButton(RENAME_BUTTON if old else CREATE)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        row.addWidget(self.cancel)
        row.addWidget(self.ok)
        v.addLayout(row)
        self.name.textChanged.connect(lambda _t: self._check())
        self.resize(460, self.sizeHint().height())
        self._check()

    def _check(self):
        name, why = check_name(self.name.text(), self.folder, self.old)
        self.becomes.setText(BECOMES.format(file=name) if name else "")
        self.why.setText(why or "")
        self.ok.setEnabled(why is None)
        return why is None

    def _done(self):
        if self._check():
            self.answer = check_name(self.name.text(), self.folder, self.old)[0]
            self.accept()


def ask_name(parent, folder, old=None, start=None):
    """Show the small window (`start`: Duplicate's, the file copied); the file name chosen, or None."""
    box = NameWindow(folder, old, parent, start)
    box.exec()
    return box.answer
