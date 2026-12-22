"""A Quest row tab: one quest row of the project in a tab of the window's middle (step 7 of the window's
rebuild, piece 1, "mock ups look good", the drawing "Quest
row tab").

The Quests/Events SQL Editor offers it as its middle part "Quest row" (`meta.py`, `core.panes.MIDDLE`):
a double click on a row of Explorer ▸ Quests ▸ Quest rows (`core/questrows.py`) opens it as "Quest
row: <name>", or shows the tab already open on that file (`holds`); + New ▸ Quest row… asks the name
in a small window (`core.questrows.ask_name`) and opens a new one (`new`). The whole panel stays in the
panel list, working as before, until step 14.

**The middle** is today's quest form (`fields.py`'s words, fields, tips, Quick-Fill and the ACCOUNT_
line): the sentence saying what a quest row is, the name with the line saying which file Save writes
under it, Cooldown with its words, Quick-Fill, Max Solves with its words, Message, the plain-words line
and ACEForge's credit. No buttons of its own: saving is File's.

**The right pane**, "Inspector", one heading "Used by": the weenies and EmoteScript files of the tab's
project naming this quest (`core.questrows.quest_users`, `core/questuse.py`), read on a thread of its
own (`UseReader`) when the tab opens, after a save and at Reload from disk; "Reading the project…"
until it is in, the tab usable meanwhile. A double click opens a weenie as a weenie tab (the frame
lends `weenie_opener`) and an `.es` as its EmoteScript file tab (`es_opener`). After a saved rename the
line naming the old file and "Delete the old file too" (to the bin, after one question).

**The bottom dock**: SQL Preview is what Save writes (`sql_preview`, Last Modified the time it is
shown); Problems the row's ⚠ lines (`core.questevent.problems`), a name Save cannot write an error,
the rest warnings.

**Saving**: Save (Ctrl+S, the top bar's) never asks unless the file it writes is
another row's (a new row, or a rename, onto a file already in the folder), and then one question
naming it; a renamed row's new name is written as a new file beside the old, which stays until "Delete
the old file too"; Save quest row as… always asks, the file filled in; after every save one line on the
status bar says what was written and where; Save is never greyed, saying why when it cannot write.
Reload from disk asks before dropping changes (`core.fileact.may_reload`). "Save as template…" writes a
copy into the templates folder; "Quest row templates…" shows today's list in a small window, Use a
copy taking the template's values into this row (one step of Undo; the name kept), Edit this template
opening the template's file as a tab.

**Undo and Redo** (`core.history.History`, 200 steps): a state is the row; a burst of typing in one
box is one step. Modified is whether the row differs from its file (a new row always is), so undoing
back to it clears Modified.

**Edit ▸ Duplicate**: the Explorer's Duplicate from the tab (`duplicate`): the New
window filled from the row as its file holds it, the copy written beside the file and opened as its tab;
greyed on a new row with no file and on a read-only one. No key.

The tab stays on the project it opened on (the file's, else the current one when made): its Source
line, Used by and Save's folder are that project's, whatever the picker says later.

**An Event tab** (piece 2; the drawing "Event tab"): `EventTab`, the same shape over an event row,
the panel's middle part "Event", opened from Explorer ▸ Events (`core.questrows.EventFolder`) or + New
▸ Event…: today's four fields (Event Name with Save's line under it, Start Time and End Time each with
"None (-1)", State of ACE's names), and Used by under two headings, "Started or stopped by" (the
weenies whose emotes start or stop it and the loose `.es` files naming it) and "Generators following
it" (`core.questrows.event_users`, read as Events and signals reads them). Everything else as above.

**Base ACE's, from the Library** (step 13, piece 2): `new={"start": "base", "from": name, "read_only":
True, "library": path}` reads Base ACE's row (the base library's file) into a read-only tab: the banner
"Read-only: from Base ACE" with Make project copy, the fields greyed, Save and Save as… greyed, Source
"Base ACE", never Modified. Make project copy (greyed with a tip under No project, following the
picker) makes it the current project's under the same name: an ordinary new row, not saved.
A file from the Library's Other projects or Templates (pieces 3 and 5): `new={"start": "file", "from": path,
"whose": …, "template": …}`, the same under "Read-only: from <whose>", Source whose it is; a template's
banner has Edit this template, opening the template's own file as a tab (`edit_this_template`).
"""
import dataclasses
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSpinBox, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from core import fileact, history, pathsay, projectfolders, projectsql, safewrite, saveasks, templateproject
from core import questevent as qe
from core import questrows as QR
from core.fileact import FileRow
from core.problems import ERROR, WARNING, Problem
from core.projects import norm
from core.roomy import Flow, narrow, scrolling
from core.templatelist import TemplateList
from core import theme

from .fields import ACCOUNT_SAID, BIG, CREDIT, MAX_BYTES, WORDS, TimeRow

TITLE = "{tab}: {name}"
NEW_NAME = "new"
HEADING = "Used by"
NEW_WORDS, EXPORT_WORDS, SAVE_ALL_WORDS = "New ▸", "Export ▸", "Save everything not saved"
NEW_TIP = "New: a weenie, an NPC, a quest, a quest row, an event, an EmoteScript file or a project (+ New's rows)"
EXPORT_TIP = "Export ▸ has nothing in it yet: File ▸ Save as template… keeps the {noun} to make again"
SAVE_WORDS, SAVE_AS_WORDS = "Save {noun}", "Save {noun} as…"
SAVE_TIP = "Write this {noun} to {file}"
SAVE_AS_TIP = "Write this {noun} into a file you choose; this tab then holds that file"
RELOAD_TIP = "Read this {noun} again from {file}"
RELOAD_NEW = "A new {noun} has no file to read again"
DUP_NO_FILE = "Duplicate starts from this {noun}'s file: save it first"
TEMPLATE_WORDS = "Save as template…"
TEMPLATE_TIP = "Write a copy of this {noun} into your templates folder. The one open is not changed."
TEMPLATES_WORDS, TEMPLATES_TITLE = "{Noun} templates…", "{Noun} templates"
TEMPLATES_TIP = ("Your {noun} templates in a small window: Use a copy takes a template's values into this "
                 "{noun} (its name kept); Edit this template opens the template's own file as a tab")
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the {noun} is as it was opened or last read from its file"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
DISCARD_TIP = "Put the {noun} back as its file holds it; the file is not touched"
NO_DISCARD = "Nothing to discard: the {noun} is as its file holds it"
NO_DISCARD_NEW = "A new {noun} has no file to go back to: close the tab to drop it"
# what a step is called
STEP_WORDS = {"name": "Name", "min_delta": "Cooldown", "max_solves": "Max Solves", "message": "Message",
              "start": "Start Time", "end": "End Time", "state": "State"}
BURST = 2.0
# saving
WRITES = "Save writes {file}"
WRITES_BACK = "Save writes back into {file}"
WRITES_RENAMED = "Save writes {file}; {old} stays as it is until \"Delete the old file too\""
NO_FOLDER = "Save cannot write it: the project {name} has no folder. Project ▸ Project folders ▸ Assign to current project… gives it one"
NO_PROJECT = "Save cannot write it: there is no project. Use Save {noun} as… to choose a folder"
NOT_SAVED = "Not saved: {why}"
NOTHING_SAVED = "Nothing to save: {file} holds this {noun} as it is."
OVER_ASK = ("{file} is already in {folder}, and it is not this {noun}'s file{holds}.\n\nSave over it? Its row is "
            "replaced by this one.")
OVER_HOLDS = " (it holds the {noun} {name})"
NOT_WRITTEN = "Nothing was written."
SAVED = "Saved {file} in {folder}."
SAVED_RENAMED = "Saved {file} in {folder}. {old} is still there: \"Delete the old file too\" in the Inspector sends it to the bin."
UNDERSCORE = "a file name may have spaces, never underscores"
NOT_OPENED = "{file} could not be opened: {why}"
RELOADED = "Read {file} again from disk."
# the right pane
WHO = "Who in this project names {name}."
WHO_NONE = "No weenie, generator or EmoteScript file in this project names {name}."
WHO_PART = " (The project has more files than were read: the list may be short.)"
WHO_NO_PROJECT = "No project: nothing to look through."
OPENS = "A double click opens it as a tab."
OLD_LINE = "{file} is still in the folder."
DELETE_OLD = "Delete the old file too"
DELETE_OLD_TIP = "Send {file} to the bin, after one question. The {noun} on the server is not touched."
DELETE_OLD_ASK = "Send {file} to the bin? Only that file goes; the {noun} on the server is not touched."
DELETE_OLD_DONE = "Sent {file} to the bin. The {noun} on the server is yours to remove: the toolkit does not touch the server."
DELETE_OLD_LEFT = "Not deleted: {file} could not be sent to the bin, so it is left where it is."
RENAME_SAID = ("Type the new name: Save writes the {noun} as a new file, and the old file stays until "
               "\"Delete the old file too\".")
TEMPLATE_USED = "Took the values of the template {file}; the name is this {noun}'s."
# one of Base ACE's opened from the Library (step 13, piece 2): read-only until copied into the project
LIBRARY_BANNER = "Read-only: from Base ACE"
SOURCE_BASE = "Base ACE"
MAKE_COPY = "Make project copy"
MAKE_COPY_TIP = ("Make this {noun} project {name}'s own under the same name: editable, and Save writes it into "
                 "the project's folder, where it replaces Base ACE's on the server")
MAKE_COPY_NO_PROJECT = "Pick a project in the Project menu first: a project copy is saved into its folder"
READ_ONLY_SAVE = "This {noun} is Base ACE's and read-only: Make project copy first"
READ_ONLY_SAID = "Base ACE's {noun} {name}, read-only: Make project copy to edit it."
MADE_COPY = "A project copy of Base ACE's {noun} {name}, not saved: Save writes it into {project}."
NOT_IN_BASE = "Base ACE has no {noun} {name}"
# a file from the Library's Other projects or Templates (step 13, pieces 3 and 5): read-only the same way
FILE_BANNER = "Read-only: from {whose}"
FILE_SAVE = "This {noun} is {whose}'s and read-only: Make project copy first"
FILE_SAID = "{noun} {name} from {whose}, read-only: Make project copy to edit it."
FILE_COPY = "A project copy of {whose}'s {noun} {name}, not saved: Save writes it into {project}."
FILE_COPY_TIP = ("Make this {noun} project {name}'s own under the same name: editable, and Save writes it into "
                 "the project's folder. The file it came from is not changed")
EDIT_TEMPLATE = "Edit this template"
EDIT_TEMPLATE_TIP = "Open the template's own file as a tab, to edit the template itself"
PLACE = "{Tab}"


def _plain(row):
    return dataclasses.replace(row, last_modified="") if row is not None else None


def _copy(row):
    return dataclasses.replace(row)


class RowTab(QWidget):
    dock_changed = Signal()               # its problems or its SQL may have changed (the bottom dock)
    kind = qe.QUEST

    def __init__(self, services, path, tab_id, opener=None, new=None):
        super().__init__()
        self.services = services = services or {}
        self.tab_id, self.opener = tab_id, opener
        self.words = WORDS[self.kind]
        self.w = QR.words(self.kind)
        self.noun = self.w["noun"]
        self.projects = services.get("projects")
        self.weenie_opener = None         # (path, base WCID): a weenie tab; the frame lends it
        self.es_opener = None             # (path): an EmoteScript file tab; the frame lends it
        self.closed = False
        self.refused = ""
        self.path, self.newline = None, "\n"
        self.held = saveasks.Held()    # the file as this tab last read or wrote it
        self.saved = None                 # the row as its file holds it; None for a new row
        self.opened_name = None           # the name its file has
        self.old_file = None              # the file a saved rename left behind
        self.dropped = False              # a new row's changes discarded (the window closing)
        self._filling = False
        self._was = (None, None)
        self._side = None
        self._templates_win = None
        # every question a suite can reach is an attribute it replaces
        self.ask_yes = lambda text: QMessageBox.question(self, self.w["tab"], text) == QMessageBox.Yes
        self.ask_dup = lambda folder, start: QR.ask_name(self, self.kind, folder, start)   # Duplicate's window
        self.pick_save = lambda suggested: QFileDialog.getSaveFileName(
            self, SAVE_AS_WORDS.format(noun=self.noun), suggested, "SQL (*.sql)")[0]
        self.confirm_reload = None        # `core.fileact.may_reload`'s stand-in, for a suite
        self.bin = None                   # the bin: safewrite.trash unless a suite replaces it
        new = dict(new or {})
        self.read_only = False            # Base ACE's, from the Library, until Make project copy
        self.library_path = new.get("library") or ""
        self.whose = new.get("whose") or ""           # a file's from the Library: whose it is ("project MyProject")
        self.from_path = new.get("from") if new.get("start") == "file" else ""
        self.template = bool(new.get("template"))
        if path:
            self.path = os.path.normpath(path)
            self.held.take(self.path)
            try:
                row, self.newline = self._read(self.path)
            except Exception as exc:   # noqa: BLE001 - said, the tab not made
                self.refused = NOT_OPENED.format(file=os.path.basename(self.path), why=exc)
                row = self._blank("")
            self.saved, self.opened_name = _copy(row), row.name
            p = self.projects.project_of(self.path)[0] if self.projects is not None else None
            if p is None and self.projects is not None:
                p = self.projects.current_project()
        elif new.get("start") == "base":
            row = self._base_row(new.get("from"))
            self.read_only = not self.refused
            p = self.projects.current_project() if self.projects is not None else None
        elif new.get("start") == "file":            # a file from the Library: read-only until copied
            try:
                row = self._read(os.path.normpath(self.from_path))[0]
            except Exception as exc:   # noqa: BLE001 - said, the tab not made
                self.refused = NOT_OPENED.format(file=os.path.basename(self.from_path), why=exc)
                row = self._blank("")
            self.read_only = not self.refused
            p = self.projects.current_project() if self.projects is not None else None
        else:
            row = self._blank(new.get("name") or "")
            want = new.get("project")
            p = None
            if self.projects is not None:
                p = self.projects.registry.find(want) if want else self.projects.current_project()
        self.row = row
        self.project = p.name if p is not None else ""
        self.history = history.History(_copy, lambda a, b: _plain(a) == _plain(b), burst=BURST)
        self.history.start(self.row, saved=self.path is not None or self.read_only)
        self.reader = QR.UseReader(self._reader(), self)
        self.reader.done.connect(self._users_in)
        self._build()
        self._fill()
        self._show()
        self._build_rows()
        if self.refused:
            return
        history.claim_keys(self)
        unsaved = services.get("unsaved")
        if unsaved is not None:
            unsaved.register(self.tab_title, self.unsaved_work, self.save_unsaved, self.discard_unsaved,
                             files=self.held_files)
        fileact.offer(services, tab_id, self.file_rows, self.unsaved_work, self.edit_rows)
        fm = services.get("filemenu")
        if fm is not None:
            fm.set_source(tab_id, self._source_words()) if self.read_only else fm.set_source_project(tab_id, self.project)
        if self.read_only:
            self._sync_copy()
            if self.projects is not None and hasattr(self.projects, "listen"):
                self.projects.listen(self._sync_copy)
            self.tell(FILE_SAID.format(noun=self.w["tab"], name=self.row.name, whose=self.whose) if self.whose
                      else READ_ONLY_SAID.format(noun=self.noun, name=self.row.name))
        self.read_users()

    def _base_row(self, name):
        """Base ACE's row of that name (the base library's file), or a blank one with `refused` saying why."""
        try:
            from core import baselib
            text = baselib.open().text("quests" if self.kind == qe.QUEST else "events", name)
            if text is None:
                raise qe.RowError(NOT_IN_BASE.format(noun=self.noun, name=name))
            return qe.read(text.replace("\r\n", "\n"), self.kind)
        except Exception as exc:   # noqa: BLE001 - said, the tab not made
            self.refused = NOT_OPENED.format(file=str(name), why=exc)
            return self._blank(str(name or ""))

    def _reader(self):
        return QR.quest_users

    def _blank(self, name):
        return qe.Quest(name=name) if self.kind == qe.QUEST else qe.Event(name=name)

    def _read(self, path):
        """(row, newline) of a file, or raises with why in words."""
        if os.path.getsize(path) > MAX_BYTES:
            raise qe.RowError("it is over 1 MB: not a quest or event file")
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8-sig")
        return qe.read(text, self.kind), "\r\n" if "\r\n" in text else "\n"

    # ---- the middle: today's form ------------------------------------------------------------
    def _build(self):
        page = QWidget()
        pl = QVBoxLayout(page)
        self.banner = QFrame()            # Base ACE's, from the Library: read-only until copied
        self.banner.setFrameShape(QFrame.StyledPanel)
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(6, 4, 6, 4)
        self.banner_words = QLabel(FILE_BANNER.format(whose=self.whose) if self.whose else LIBRARY_BANNER)
        bold = self.banner_words.font()
        bold.setBold(True)
        self.banner_words.setFont(bold)
        bl.addWidget(self.banner_words, 1)
        self.banner_edit = QPushButton(EDIT_TEMPLATE)      # a template's: its own file as a tab
        self.banner_edit.setToolTip(EDIT_TEMPLATE_TIP)
        self.banner_edit.clicked.connect(lambda _c=False: self.edit_this_template())
        self.banner_edit.setVisible(self.template)
        bl.addWidget(self.banner_edit)
        self.banner_copy = QPushButton(MAKE_COPY)
        self.banner_copy.clicked.connect(lambda _c=False: self.make_project_copy())
        bl.addWidget(self.banner_copy)
        self.banner.setVisible(self.read_only)
        pl.addWidget(self.banner)
        self.form_box = QWidget()         # the fields: greyed while read-only
        pl.addWidget(self.form_box)
        about = QLabel(self.words["about"])
        about.setWordWrap(True)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setMinimumWidth(160)
        self.where = QLabel("")
        self.where.setWordWrap(True)
        self.where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if self.kind == qe.QUEST:
            self.name.setToolTip("The name quest emotes use. One word: no spaces. An underscore is "
                                 "fine (ACE takes a quest name as plain text).")
            form.addRow("Quest Name (one word)  (name)", self.name)
            form.addRow(self.where)
            self.account_said = QLabel(ACCOUNT_SAID)
            self.account_said.setWordWrap(True)
            self.account_said.setVisible(False)
            form.addRow(self.account_said)
            self.cooldown = QSpinBox()
            self.cooldown.setRange(0, BIG)
            self.cooldown.setGroupSeparatorShown(True)
            self.cooldown.setToolTip("Seconds a player waits after a solve before the next (min_Delta). "
                                     "The server's quest_mindelta_rate setting, where set, scales it.")
            self.cooldown_said = QLabel("")
            cool = QWidget()
            cf = Flow(cool)
            cf.addWidget(self.cooldown)
            cf.addWidget(self.cooldown_said)
            form.addRow("Cooldown (seconds)  (min_Delta)", cool)
            quick = QWidget()
            qf = Flow(quick)
            self.quick = {}
            for label, seconds in qe.QUICK_FILL:
                b = QPushButton(label)
                b.clicked.connect(lambda _c=False, s=seconds: self.cooldown.setValue(s))
                self.quick[label] = b
                qf.addWidget(b)
            form.addRow("Cooldown Quick-Fill", quick)
            self.solves = QSpinBox()
            self.solves.setRange(-BIG, BIG)
            self.solves.setToolTip("How many times it can ever be solved (max_Solves). -1 is unlimited: "
                                   "with a cooldown, a repeatable quest.")
            self.solves_said = QLabel("")
            sol = QWidget()
            sf = Flow(sol)
            sf.addWidget(self.solves)
            sf.addWidget(self.solves_said)
            form.addRow("Max Solves (-1 = unlimited)  (max_Solves)", sol)
            self.message = QLineEdit()
            self.message.setToolTip("A note kept with the row (message). The server shows players its own "
                                    "wording, not this text.")
            form.addRow("Message  (message)", self.message)
            self.cooldown.valueChanged.connect(lambda _v: self._edited("min_delta"))
            self.solves.valueChanged.connect(lambda _v: self._edited("max_solves"))
            self.message.textEdited.connect(lambda _t: self._edited("message"))
        else:
            self.name.setToolTip("The name generators and emotes use. One word: no spaces. An underscore is "
                                 "fine (ACE takes an event name as plain text).")
            form.addRow("Event Name  (name)", self.name)
            form.addRow(self.where)
            self.start = TimeRow(lambda: self._edited("start"))
            self.end = TimeRow(lambda: self._edited("end"))
            form.addRow("Start Time (-1 = any)  (start_Time)", self.start)
            form.addRow("End Time (-1 = any)  (end_Time)", self.end)
            self.state = narrow(QComboBox(), 12)
            for value, said in qe.STATES:
                self.state.addItem(said, value)
            self.state.setToolTip("ACE's GameEventState: Enabled 1, Disabled 2, Off 3, On 4. A new event "
                                  "that waits to be started is Off.")
            form.addRow("State  (state)", self.state)
            self.state.currentIndexChanged.connect(lambda _i: self._edited("state"))
        self.name.textEdited.connect(lambda _t: self._edited("name"))
        fl = QVBoxLayout(self.form_box)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(about)
        fl.addLayout(form)
        self.form_box.setEnabled(not self.read_only)
        self.said = QLabel("")
        self.said.setWordWrap(True)
        pl.addWidget(self.said)
        self.credit = theme.secondary(QLabel(CREDIT))
        self.credit.setWordWrap(True)
        pl.addWidget(self.credit)
        pl.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.page = scrolling(page)
        lay.addWidget(self.page)

    def _fill(self):
        row = self.row
        self._filling = True
        try:
            if self.name.text() != row.name:
                self.name.setText(row.name)
            if self.kind == qe.QUEST:
                self.cooldown.setValue(max(0, min(BIG, row.min_delta)))
                self.solves.setValue(max(-BIG, min(BIG, row.max_solves)))
                if self.message.text() != row.message:
                    self.message.setText(row.message)
            else:
                self.start.set_value(row.start)
                self.end.set_value(row.end)
                at = self.state.findData(row.state)
                if at < 0:                       # a state ACE has no name for: kept, shown as it is
                    self.state.addItem(f"State {row.state} - not a GameEventState", row.state)
                    at = self.state.count() - 1
                self.state.setCurrentIndex(at)
        finally:
            self._filling = False

    def _edited(self, field):
        if self._filling or self.closed or self.read_only:
            return
        row = self.row
        row.name = self.name.text()
        if self.kind == qe.QUEST:
            row.min_delta, row.max_solves = self.cooldown.value(), self.solves.value()
            row.message = self.message.text()
        else:
            row.start, row.end = self.start.value(), self.end.value()
            row.state = self.state.currentData()
        typing = field in ("name", "message", "min_delta", "max_solves", "start", "end")
        self.history.record(row, STEP_WORDS.get(field, field), key=field if typing else None)
        self._show()

    def _show(self):
        """Everything that follows the row: the words beside the fields, the line saying which file Save
        writes, the plain-words line, the title and Modified, the dock."""
        row = self.row
        if self.kind == qe.QUEST:
            self.cooldown_said.setText("no wait" if row.min_delta <= 0 else projectsql.span_text(row.min_delta))
            self.solves_said.setText(projectsql.solves_text(row.max_solves))
            self.account_said.setVisible(row.name.startswith("ACCOUNT_"))
        self.said.setText(qe.said(row))
        self._show_where()
        if getattr(self, "save_row", None) is not None:
            self._light_rows()
        now = (bool(self.unsaved_work()), self.tab_title())
        if now != self._was:
            self._was = now
            fileact.changed(self.services, self.tab_id)
        self.dock_changed.emit()

    def _project(self):
        return self.projects.registry.find(self.project) if self.projects is not None and self.project else None

    def _folder(self):
        """The folder Save writes a new name into: the file's own, else the project's for this kind."""
        if self.path:
            return os.path.dirname(self.path)
        return QR.folder_of(self._project(), self.kind)

    def target(self):
        """(the file Save writes, "") or (None, why it cannot)."""
        if self.path and self.row.name == self.opened_name:
            return self.path, ""
        folder = self._folder()
        if folder:
            return os.path.join(folder, qe.file_name(self.row)), ""
        p = self._project()
        if p is None:
            return None, NO_PROJECT.format(noun=self.noun)
        return None, NO_FOLDER.format(name=p.name)

    def _show_where(self):
        target, why = self.target()
        if self.read_only:
            said = self._ro_save()
        elif target is None:
            said = why
        elif self.path and target == self.path:
            said = WRITES_BACK.format(file=pathsay.said(target))
        elif self.path:
            said = WRITES_RENAMED.format(file=pathsay.said(target), old=os.path.basename(self.path))
        else:
            said = WRITES.format(file=pathsay.said(target))
        self.where.setText(said)
        self.where.setToolTip(said)

    def tell(self, text):
        """One line on the window's status bar (and Activity)."""
        self.last_said = text
        fm = self.services.get("filemenu")
        if fm is not None and text and not self.closed:
            fm.say(self.tab_id, text)
        return text

    def rename_asked(self):
        """The Explorer's Rename…: the name picked for typing, and what Save will do said."""
        self.name.setFocus()
        self.name.selectAll()
        return self.tell(RENAME_SAID.format(noun=self.noun))

    # ---- what the frame asks of a tab of one thing ---------------------------------------
    def holds(self, path):
        return bool(path and self.path and norm(path) == norm(self.path))

    @staticmethod
    def holds_base(_wcid):
        return False

    def tab_title(self):
        name = self.row.name or (os.path.splitext(os.path.basename(self.path))[0] if self.path else NEW_NAME)
        return TITLE.format(tab=self.w["tab"], name=name)

    def holds_library(self, path):
        """Whether this is the read-only tab the Library opened for that item ("quests:Name")."""
        return bool(self.read_only and path and path == self.library_path)

    @property
    def dirty(self):
        if self.read_only:
            return False
        if self.path is None:
            return not self.dropped
        return _plain(self.row) != _plain(self.saved)

    # ---- the right pane: Used by ---------------------------------------------------------------
    def side(self):
        if self._side is None:
            self._side = QWidget()
            v = QVBoxLayout(self._side)
            v.setContentsMargins(4, 2, 4, 4)
            self.side_pages = QTabWidget()      # its headings: a tool pane (Test levers) is lent one there
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.setContentsMargins(4, 4, 4, 4)
            self.who = QLabel("")
            self.who.setWordWrap(True)
            pl.addWidget(self.who)
            self.users = QTreeWidget()
            self.users.setHeaderHidden(True)
            self.users.setRootIsDecorated(False)
            self.users.itemDoubleClicked.connect(lambda item, _c: self.open_user(item))
            pl.addWidget(self.users, 1)
            self.opens_line = theme.secondary(QLabel(OPENS))
            pl.addWidget(self.opens_line)
            self.old_line = QLabel("")
            self.old_line.setWordWrap(True)
            pl.addWidget(self.old_line)
            self.delete_old_btn = QPushButton(DELETE_OLD)
            self.delete_old_btn.clicked.connect(lambda _c=False: self.delete_old())
            pl.addWidget(self.delete_old_btn, 0, Qt.AlignLeft)
            self.side_pages.addTab(page, HEADING)
            v.addWidget(self.side_pages, 1)
            self._show_users()
        return self._side

    def _user_name(self):
        return self.opened_name or self.row.name

    def read_users(self):
        """Read who names the row, on the reader's thread; "Reading the project…" until it is in."""
        self.users_in = None
        p = self._project()
        if p is None or not p.folders:
            self.users_in = ([], True)
            self._show_users()
            return False
        self.reader.read(list(p.folders), self._user_name())
        self._show_users()
        return True

    def _users_in(self, got, complete):
        if self.closed:
            return
        self.users_in = (list(got), complete)
        self._show_users()

    def _show_users(self):
        if self._side is None:
            return
        name = self._user_name()
        got = getattr(self, "users_in", None)
        self.users.clear()
        if got is None:
            self.who.setText(QR.READING)
        else:
            entries, complete = got
            if self._project() is None:
                said = WHO_NO_PROJECT
            else:
                said = (WHO if entries else WHO_NONE).format(name=name) + ("" if complete else WHO_PART)
            self.who.setText(said)
            heads = {}
            for e in entries:
                head = heads.get(e.heading)
                if head is None:
                    head = heads[e.heading] = QTreeWidgetItem([e.heading])
                    f = head.font(0)
                    f.setBold(True)
                    head.setFont(0, f)
                    head.setFlags(Qt.ItemIsEnabled)
                    self.users.addTopLevelItem(head)
                item = QTreeWidgetItem([e.text])
                item.setData(0, Qt.UserRole, e)
                item.setToolTip(0, pathsay.said(e.path))
                head.addChild(item)
            self.users.expandAll()
        self.opens_line.setVisible(bool(got and got[0]))
        old = self.old_file
        self.old_line.setText(OLD_LINE.format(file=os.path.basename(old)) if old else "")
        self.old_line.setVisible(bool(old))
        self.delete_old_btn.setVisible(bool(old))
        if old:
            self.delete_old_btn.setToolTip(DELETE_OLD_TIP.format(file=pathsay.said(old), noun=self.noun))

    def user_lines(self):
        """[(heading, [words])] shown under Used by, for a suite."""
        out = []
        for i in range(self.users.topLevelItemCount()):
            h = self.users.topLevelItem(i)
            out.append((h.text(0), [h.child(j).text(0) for j in range(h.childCount())]))
        return out

    def open_user(self, item):
        """A line double-clicked: a weenie that names this row (not a generator) as its weenie tab on its
        Emotes tab's Outline (the hand-off's `send_outline`; step 14), any other weenie as a plain weenie
        tab, or an `.es` as its tab."""
        e = item.data(0, Qt.UserRole) if item is not None else None
        if e is None:
            return None
        handoff = self.services.get("handoff")
        if e.weenie and e.wcid is not None and e.heading != QR.GENERATORS and handoff is not None:
            return handoff.send_outline({"wcid": e.wcid, "path": e.path}) or True   # the shell says what it did
        opener = self.weenie_opener if e.weenie else self.es_opener
        return opener(e.path) if opener is not None else None

    def delete_old(self, asked=False):
        """The file a saved rename left behind, to the bin after one question."""
        path = self.old_file
        if not path:
            return False
        name = os.path.basename(path)
        if not asked and not self.ask_yes(DELETE_OLD_ASK.format(file=name, noun=self.noun)):
            return False
        try:
            ok = (self.bin or safewrite.trash)(path)
            gone = bool(ok) and not os.path.exists(path)
        except Exception:   # noqa: BLE001 - a refusing bin is named, never raised
            gone = False
        if not gone:
            self.tell(DELETE_OLD_LEFT.format(file=name))
            return False
        self.old_file = None
        self._show_users()
        if self.projects is not None:
            self.projects.wrote(path)
        self.tell(DELETE_OLD_DONE.format(file=name, noun=self.noun))
        return True

    # ---- the bottom dock -----------------------------------------------------------------------
    def problems(self):
        """The row's ⚠ lines: a name Save cannot write an error, the rest warnings."""
        stops = set(qe.blocking(self.row))
        out = []
        for text in qe.problems(self.row):
            level = ERROR if text in stops else WARNING
            out.append(Problem(level, text, PLACE.format(Tab=self.w["tab"])))
        return out

    @staticmethod
    def go_to_problem(_where):
        return False

    def sql_preview(self):
        """What Save writes, Last Modified the time it is shown."""
        return qe.sql_of(dataclasses.replace(self.row, last_modified=qe.now()))

    # ---- File and Edit -------------------------------------------------------------------------
    def _build_rows(self):
        n = self.noun

        def row(words, slot=None, tip="", enabled=True, **kw):
            return FileRow(words, self, slot, tip=tip, enabled=enabled, layout=True, **kw)
        self.new_row = row(NEW_WORDS, tip=NEW_TIP, submenu="new")
        self.save_all_row = row(SAVE_ALL_WORDS, enabled=False)    # the shell's own row goes here
        self.export_row = row(EXPORT_WORDS, tip=EXPORT_TIP.format(noun=n), enabled=False)
        self.heading_row = row(self.w["tab"], heading=True)
        self.reload_row = row(fileact.RELOAD, self.reload)
        self.save_row = row(SAVE_WORDS.format(noun=n), self.save)
        self.save_as_row = row(SAVE_AS_WORDS.format(noun=n), self.save_as, tip=SAVE_AS_TIP.format(noun=n))
        self.template_row = row(TEMPLATE_WORDS, self.save_as_template, tip=TEMPLATE_TIP.format(noun=n))
        big = n[:1].upper() + n[1:]
        self.templates_row = row(TEMPLATES_WORDS.format(Noun=big), self.show_templates,
                                 tip=TEMPLATES_TIP.format(noun=n))
        self.undo_row = row("Undo", self.undo)
        self.redo_row = row("Redo", self.redo)
        self.dup_row = row(QR.DUPLICATE, self.duplicate)
        self.discard_row = row(fileact.DISCARD, self.discard)
        self._light_rows()

    def _light_rows(self):
        """Every row's tip as things stand; Save is never greyed (rule four)."""
        n = self.noun
        target, why = self.target()
        self.save_row.setEnabled(not self.read_only)
        self.save_row.setToolTip(self._ro_save() if self.read_only else
                                 SAVE_TIP.format(noun=n, file=pathsay.said(target)) if target else why)
        self.save_as_row.setEnabled(not self.read_only)
        self.save_as_row.setToolTip(self._ro_save() if self.read_only else SAVE_AS_TIP.format(noun=n))
        self.reload_row.setEnabled(bool(self.path))
        self.reload_row.setToolTip(RELOAD_TIP.format(noun=n, file=os.path.basename(self.path)) if self.path
                                   else RELOAD_NEW.format(noun=n))
        h = self.history
        self.undo_row.setEnabled(h.at > 0)
        self.undo_row.setToolTip(UNDO_TIP.format(words=h.undo_words()) if h.at > 0 else NO_UNDO.format(noun=n))
        can = h.redo_words() is not None
        self.redo_row.setEnabled(can)
        self.redo_row.setToolTip(REDO_TIP.format(words=h.redo_words()) if can else NO_REDO)
        has = bool(self.path) and not self.read_only
        self.dup_row.setEnabled(has)
        self.dup_row.setToolTip(self._ro_save() if self.read_only else
                                (QR.DUPLICATE_TIP if has else DUP_NO_FILE).format(noun=n))
        self.discard_row.setEnabled(bool(self.path) and self.dirty)
        self.discard_row.setToolTip(NO_DISCARD_NEW.format(noun=n) if not self.path else
                                    DISCARD_TIP.format(noun=n) if self.dirty else NO_DISCARD.format(noun=n))

    def file_rows(self):
        """File on a Quest row tab, laid out as a Quest tab's: New ▸, Save everything not saved, Export
        ▸; then under the tab's name Reload from disk, Save (Ctrl+S, the top bar's), Save as…
        (Ctrl+Shift+S), Save as template… and the templates' small window."""
        self._light_rows()
        return [(self.new_row, "new"), (self.save_all_row, "save_all"), self.export_row, None, self.heading_row,
                (self.reload_row, "reload"), (self.save_row, "save"), (self.save_as_row, "save_as"),
                self.template_row, self.templates_row]

    def edit_rows(self):
        self._light_rows()
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), self.dup_row, None, self.discard_row]

    def duplicate(self):
        """Edit ▸ Duplicate: the Explorer's Duplicate from this tab - the name asked in
        the New window filled from the row as its file holds it, the copy written beside the file
        (`core.questrows.write_copy`) and opened as its tab; this tab's changes not saved are not in it.
        The copy's path, or None with the line saying why."""
        if self.read_only or not self.path:
            self.tell(self._ro_save() if self.read_only else DUP_NO_FILE.format(noun=self.noun) + ".")
            return None
        try:
            start = QR.read_row(self.path, self.kind).name
        except Exception as exc:   # noqa: BLE001 - said, nothing made
            self.tell(QR.DUP_FAILED.format(why=f"{os.path.basename(self.path)} could not be read ({exc})"))
            return None
        folder = os.path.dirname(self.path)
        name = self.ask_dup(folder, start)
        if not name:
            self.tell(QR.DUP_NONE)
            return None
        try:
            new = QR.write_copy(self.path, self.kind, name)
        except Exception as exc:   # noqa: BLE001 - said, nothing made
            self.tell(QR.DUP_FAILED.format(why=getattr(exc, "strerror", None) or exc))
            return None
        if self.projects is not None:
            self.projects.wrote(new)              # the one door every save goes through
        if self.opener is not None:
            self.opener(new)
        self.tell(QR.DUP_DONE.format(file=os.path.basename(new), folder=pathsay.said(folder),
                                     old=os.path.basename(self.path)))
        return new

    # ---- Undo and Redo -------------------------------------------------------------------------
    def _restore(self, got, words):
        if got is None:
            return False
        self.row = got[0]
        self._fill()
        self._show()
        self.tell(words.format(words=got[1]))
        return True

    def undo(self):
        if not self._restore(self.history.undo(), UNDONE):
            self.tell(NO_UNDO.format(noun=self.noun) + ".")

    def redo(self):
        if not self._restore(self.history.redo(), REDONE):
            self.tell(NO_REDO + ".")

    def discard(self):
        """Edit ▸ Discard changes…: the row as its file holds it (one step of Undo)."""
        if not self.path or not self.dirty:
            return False
        self.row = _copy(self.saved)
        self.history.record(self.row, fileact.DISCARD.rstrip("…"))
        self._fill()
        self._show()
        return True

    # ---- saving --------------------------------------------------------------------------------
    def save(self):
        """Save (rule one: asks only before writing over another row's file, naming it). True when
        written. A read-only row (Base ACE's) writes nothing."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=self._ro_save()))
            return False
        stop = qe.blocking(self.row)
        if stop:
            self.tell(NOT_SAVED.format(why=stop[0]))
            return False
        target, why = self.target()
        if target is None:
            self.tell(NOT_SAVED.format(why=why))
            return False
        if target == self.path and not self.dirty:
            self.tell(NOTHING_SAVED.format(file=os.path.basename(target), noun=self.noun))
            return False
        if target != self.path and os.path.exists(target):
            try:
                other = self._read(target)[0].name
            except Exception:   # noqa: BLE001 - not a row: named without one
                other = ""
            holds = OVER_HOLDS.format(noun=self.noun, name=other) if other else ""
            if not self.ask_yes(OVER_ASK.format(file=os.path.basename(target), noun=self.noun, holds=holds,
                                                folder=pathsay.said(os.path.dirname(target)))):
                self.tell(NOT_WRITTEN)
                return False
        return self._write(target)

    def save_as(self):
        """Save as…: always asks, the file filled in. True when written."""
        if self.read_only:
            self.tell(NOT_SAVED.format(why=self._ro_save()))
            return False
        stop = qe.blocking(self.row)
        if stop:
            self.tell(NOT_SAVED.format(why=stop[0]))
            return False
        target, _why = self.target()
        made = []
        if target and not os.path.isdir(os.path.dirname(target)):
            made = projectfolders.make_for_dialog(os.path.dirname(target))
        try:
            path = self.pick_save(target or qe.file_name(self.row))
        finally:
            projectfolders.unmake(made)            # only ever an empty folder; a save makes it again
        if not path:
            self.tell(NOT_WRITTEN)
            return False
        if "_" in os.path.basename(path):
            self.tell(NOT_SAVED.format(why=UNDERSCORE))
            return False
        return self._write(os.path.normpath(path), keep_old=False)    # the dialog asked about a file there

    def ask_disk_changed(self, path):
        """The question before Save goes over the row's file changed on disk (a test answers in its place)."""
        return saveasks.ask_changed(self, path, f"this {self.noun}", reload=True)

    def _write(self, path, keep_old=True):
        if not saveasks.may_go_over(self.held, path, self.ask_disk_changed, lambda: self.reload(asked=True), self.tell):
            return False
        row = dataclasses.replace(self.row, last_modified=qe.now())
        text = qe.sql_of(row)
        if self.newline != "\n":
            text = text.replace("\n", self.newline)
        made = []
        try:
            folder = os.path.dirname(path)
            if folder and not os.path.isdir(folder):
                made = [folder]
                projectfolders.make_folder(folder)
            safewrite.write_text(path, text, newline="")
        except OSError as exc:
            projectfolders.unmake(made)
            self.tell(NOT_SAVED.format(why=f"{os.path.basename(path)} was not written ({exc.strerror or exc})"))
            return False
        was = self.path
        renamed = keep_old and was is not None and norm(was) != norm(path) and os.path.exists(was)
        self.row.last_modified = row.last_modified
        self.path, self.saved, self.opened_name = path, _copy(self.row), self.row.name
        self.held.take(path)
        self.dropped = False
        if renamed:
            self.old_file = was
        self.history.mark_saved()
        if self.projects is not None:
            self.projects.wrote(path)              # the one door every save goes through
        self._show()
        self.read_users()
        where = pathsay.said(os.path.dirname(path))
        self.tell((SAVED_RENAMED if renamed else SAVED).format(file=os.path.basename(path), folder=where,
                                                               old=os.path.basename(was or "")))
        return True

    def reload(self, asked=False):
        """File ▸ Reload from disk: the row read again, asking first when it has changes not saved."""
        if not self.path:
            return False
        if self.dirty and not asked and not fileact.may_reload(self, f"The {self.noun} {self.row.name}"):
            return False
        self.held.take(self.path)
        try:
            row, self.newline = self._read(self.path)
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            self.tell(NOT_OPENED.format(file=os.path.basename(self.path), why=exc))
            return False
        self.row, self.saved, self.opened_name = row, _copy(row), row.name
        self.history.start(self.row)
        self._fill()
        self._show()
        self.read_users()
        self.tell(RELOADED.format(file=os.path.basename(self.path)))
        return True

    def take_preview(self, path):
        """The Explorer's preview tab given the project's next file of its kind clicked: read as a tab opened on it reads it, shown as
        Reload shows it (the form and Used by filled again, as a freshly built tab fills them), its Undo begun
        again as saved, Used by read again for it, its project the new file's. True when it
        took it; False, with nothing changed, when this is not a project's row shown editable with no change
        (a path, never Base ACE's name: the Library's rows are closed and built), or the file does not read."""
        if not isinstance(path, str):
            return False
        path = os.path.normpath(path)
        if (self.read_only or self.whose or self.template or not self.path or self.dirty or self.closed
                or self.refused or norm(path) == norm(self.path)):
            return False
        try:
            row, newline = self._read(path)
        except Exception:   # noqa: BLE001 - not taken: the shell opens a tab, which says why
            return False
        self.path, self.newline, self.old_file, self.dropped = path, newline, None, False
        self.held.take(path)
        self.row, self.saved, self.opened_name = row, _copy(row), row.name
        if self.projects is not None:
            p = self.projects.project_of(path)[0] or self.projects.current_project()
            self.project = p.name if p is not None else ""
        self.history.start(self.row, saved=True)
        self._fill()
        self._show()
        self.read_users()
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        return True

    # ---- templates -----------------------------------------------------------------------------
    def save_as_template(self):
        stop = qe.blocking(self.row)
        if stop:
            return self.tell("Not saved as a template: " + stop[0])
        row = dataclasses.replace(self.row, last_modified=qe.now())
        try:
            path, project = templateproject.save_file(self.projects, self.words["folder"],
                                                      qe.file_name(row), qe.sql_of(row))
        except templateproject.TemplateError as exc:
            return self.tell(str(exc))
        return self.tell(f"Saved as a template in {project}: {pathsay.said(path)}")

    def show_templates(self):
        """The templates of this kind in a small window, not modal (until the Library, step 14)."""
        if self._templates_win is None:
            n = self.noun
            win = self._templates_win = QDialog(self)
            win.setWindowTitle(TEMPLATES_TITLE.format(Noun=n[:1].upper() + n[1:]))
            self.templates = TemplateList(self.projects, self.words["folder"], noun=n)
            self.templates.use.connect(self.use_template)
            self.templates.edit.connect(self.edit_template)
            QVBoxLayout(win).addWidget(self.templates)
            win.resize(380, 420)
        self._templates_win.show()
        self._templates_win.raise_()
        return self._templates_win

    def use_template(self, path):
        """A template's values taken into this row, its name kept: one step of Undo."""
        if self.read_only:
            return self.tell(self._ro_save())
        try:
            got = self._read(path)[0]
        except Exception as exc:   # noqa: BLE001
            return self.tell(NOT_OPENED.format(file=os.path.basename(path), why=exc))
        got.name, got.last_modified = self.row.name, self.row.last_modified
        self.row = got
        self.history.record(self.row, "Use a copy of " + os.path.basename(path))
        self._fill()
        self._show()
        if self._templates_win is not None:
            self._templates_win.hide()
        return self.tell(TEMPLATE_USED.format(file=os.path.basename(path), noun=self.noun))

    def edit_template(self, path):
        if self.opener is not None:
            return self.opener(path)
        return None

    # ---- one of Base ACE's, from the Library -------------------------------------------------------
    def _source_words(self):
        return self.whose[:1].upper() + self.whose[1:] if self.whose else SOURCE_BASE

    def _ro_save(self):
        """Why a read-only row saves nothing: Base ACE's, or the file's author's."""
        return FILE_SAVE.format(noun=self.noun, whose=self.whose) if self.whose else READ_ONLY_SAVE.format(noun=self.noun)

    def edit_this_template(self):
        """Edit this template, on a template from the Library: its own file opened as a tab of its own,
        editable (Save writes the template). The tab opened, or None."""
        if not (self.read_only and self.template and self.from_path) or self.opener is None:
            return None
        return self.opener(os.path.normpath(self.from_path))

    def _sync_copy(self, _what=None):
        """Make project copy lit while there is a current project to copy into, else greyed saying why."""
        if self.closed or not self.read_only:
            return
        p = self.projects.current_project() if self.projects is not None else None
        self.banner_copy.setEnabled(p is not None)
        self.banner_copy.setToolTip((FILE_COPY_TIP if self.whose else MAKE_COPY_TIP).format(noun=self.noun, name=p.name)
                                    if p is not None
                                    else MAKE_COPY_NO_PROJECT)

    def make_project_copy(self):
        """A read-only row made the current project's own under the same name: editable, a new row not
        saved (Save writes it into the project's folder). True when made."""
        if not self.read_only:
            return False
        p = self.projects.current_project() if self.projects is not None else None
        if p is None:
            self.tell(MAKE_COPY_NO_PROJECT)
            return False
        self.read_only = False
        self.project, self.dropped = p.name, False
        self.banner.setVisible(False)
        self.form_box.setEnabled(True)
        self.history.start(self.row, saved=False)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_project(self.tab_id, self.project)
        self._show()
        self.tell(FILE_COPY.format(whose=self.whose, noun=self.noun, name=self.row.name, project=self.project)
                  if self.whose else MADE_COPY.format(noun=self.noun, name=self.row.name, project=self.project))
        self.whose = self.from_path = ""
        self.template = False
        return True

    # ---- the window closing --------------------------------------------------------------------
    def unsaved_work(self):
        if self.closed or not self.dirty:
            return []
        return [f"the {self.noun} {self.row.name or '(no name)'}"
                + (f" ({os.path.basename(self.path)})" if self.path else " (new)")]

    def held_files(self):
        return [self.path] if self.path and self.dirty and not self.closed else []

    def save_unsaved(self):
        if not self.unsaved_work() or self.save():
            return []
        return [f"the {self.noun} {self.row.name}: {getattr(self, 'last_said', '')}"]

    def discard_unsaved(self):
        if self.path:
            self.row = _copy(self.saved)
        else:
            self.dropped = True

    def stop(self):
        self.reader.stop()

    def let_go(self):
        """The tab closed: its Undo ended, its keys let go, its reader stopped and waited for."""
        self.closed = True
        self.history.end()
        history.let_go(self)
        if self._templates_win is not None:
            self._templates_win.close()
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.stop)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.stop()


class EventTab(RowTab):
    """An "Event: <name>" tab (piece 2): an event's four fields, Used by under its two headings."""
    kind = qe.EVENT

    def _reader(self):
        return QR.event_users


def _built(tab):
    app = QApplication.instance()
    if app is not None:
        app.aboutToQuit.connect(tab.stop)
    return tab


def build(services, path, tab_id, opener=None, new=None):
    return _built(RowTab(services, path, tab_id, opener, new))


def build_event(services, path, tab_id, opener=None, new=None):
    return _built(EventTab(services, path, tab_id, opener, new))
