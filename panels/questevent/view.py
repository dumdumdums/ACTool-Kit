"""Quests and events: a form for one quest row or one event row, and its SQL.

So: two tabs, Quest and Event, each a small form over one row, the
SQL it will write shown under it as it is typed, and a list of the templates folder's
quests or events beside it (`core/templatelist.py`). What a field means, how the SQL is
written and what is checked are in `core/questevent.py`; this file is only the form.

The field names are ACEForge's, each with its SQL column beside it, as the Recipes
panel's are (MIT, (c) 2025 ACEForge Contributors; credited on the page and in the
README). One thing is not ACEForge's: its event form labels the state "2=On, 3=Off",
and 2 is Disabled in ACE (`GameEventState.cs:3-10`), so the State here is a drop-down
of ACE's own names.

**Saving.** Save and Save as… are plain buttons, always there. A new row is
written into the current project's `quests` or `events` folder as `<name>.sql`, with no
question and never over a file; a row opened from a file is written back into it; a row
opened from a file and then renamed is a new row to the server (the DELETE names the new
name), so it is written as a new file beside the old one, which stays, and the line says
so. Every write goes through `core/safewrite.py`, inside the `try` whole.

**Templates.** "Use a copy" starts a new row from a template, not saved; "Edit this
template" opens the template's own file; File ▸ "Save as template…" writes a copy of the row
into the templates folder's folder for its kind, never over a file.

**Where the work happens.** All of it on the window thread: a row is a few values, a
file one statement (files over 1 MB are refused as not a quest or event file).

Nothing with a least size of its own goes straight into the window: each tab's form
scrolls and its rows of buttons wrap (`core/roomy.py`).
"""
import dataclasses
import os

from PySide6.QtCore import QDateTime, QFile, Qt, QTimeZone
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFormLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox,
                               QSplitter, QTabWidget, QVBoxLayout, QWidget)

from core import pathsay, projectfolders, projectsql, questuse, safewrite, settings, sqlcolour, templateproject
from core import questevent as qe
from core.fileact import RELOAD, FileRow, changed, may_reload, offer
from core.filemenu import hint
from core.roomy import Flow, narrow, scrolling
from core.templatelist import TemplateList

K = "panel.questevent."
TITLE = "Quests/Events SQL Editor"
MAX_BYTES = 1 << 20
ACCOUNT_SAID = ("ACCOUNT_: on a server with an account-quest mod, as yours has, this quest is kept once for "
                "the whole account and shared by all its characters. ACE itself has no such rule: without "
                "the mod it is a quest like any other.")
DELETE_OLD = "Delete the old file too"
OPEN_NPC = "Open in the NPC Builder"
SAVE_BIN, SAVE_KEEP = "Save and send the old file to the bin", "Save and keep the old file"
SHOWN_USERS = 12
CREDIT = "Field names after ACEForge's quest and event editors (MIT licence, © 2025 ACEForge Contributors)"
AS_TEMPLATE = "Save as template…"


def open_words(noun):
    """File's New and Open rows for a quest or an event: ("New quest", "Open quest…")."""
    return f"New {noun}", f"Open {noun}\u2026"


def save_words(noun):
    """File's two rows for a quest or an event: ("Save quest",
    "Save quest as…")."""
    return f"Save {noun}", f"Save {noun} as\u2026"


def no_project(noun):
    return f"Pick a project in the Project menu, or use {hint(save_words(noun)[1])} to choose a folder"
BIG = 2 ** 31 - 1

WORDS = {
    qe.QUEST: dict(
        noun="quest", folder=projectfolders.QUESTS, tab="Quest",
        about="A quest row is the entry that a quest emote looks up by name (the emotes that mark, "
              "check or update a quest: StampQuest, InqQuest, UpdateQuest): how long a player waits "
              "between solves, and how many solves there can be. Without a row, after the first stamp "
              "the check always takes its success branch (QuestSuccess) and the quest cannot be done again."),
    qe.EVENT: dict(
        noun="event", folder=projectfolders.EVENTS, tab="Event",
        about="An event row is a switch with a name: generators that name it spawn only while it "
              "is On, and emotes (StartEvent, StopEvent) or the /event command turn it on and off."),
}


class TimeRow(QWidget):
    """An event's start or end time: none (-1), or a date in UTC with its seconds."""

    def __init__(self, changed, parent=None):
        super().__init__(parent)
        self.changed, self._filling = changed, False
        flow = Flow(self)
        self.none = QCheckBox("None (-1)")
        self.none.setToolTip("No time: -1 in the SQL. The server never turns the event on or off by this time.")
        self.when = QDateTimeEdit()
        self.when.setTimeZone(QTimeZone.utc())
        self.when.setDisplayFormat("yyyy-MM-dd HH:mm:ss 'UTC'")
        self.when.setCalendarPopup(True)
        self.seconds = QLineEdit()
        self.seconds.setMaximumWidth(130)
        self.seconds.setToolTip("The same time as the SQL holds it: seconds since 1970-01-01 00:00:00 UTC.")
        for w in (self.none, self.when, self.seconds):
            flow.addWidget(w)
        self.none.toggled.connect(self._none)
        self.when.dateTimeChanged.connect(self._dated)
        self.seconds.textEdited.connect(self._typed)
        self.set_value(-1)

    def value(self):
        return self._value

    def set_value(self, seconds):
        self._value = int(seconds)
        self._filling = True
        try:
            unset = self._value == -1
            self.none.setChecked(unset)
            self.when.setEnabled(not unset)
            if not unset and 0 <= self._value <= 253402300799:
                self.when.setDateTime(QDateTime.fromSecsSinceEpoch(self._value, QTimeZone.utc()))
            if self.seconds.text().strip() != str(self._value):
                self.seconds.setText(str(self._value))
        finally:
            self._filling = False

    def _take(self, seconds):
        self.set_value(seconds)
        self.changed()

    def _none(self, on):
        if self._filling:
            return
        # unticked: now, to the minute, as somewhere to start from
        self._take(-1 if on else QDateTime.currentSecsSinceEpoch() // 60 * 60)

    def _dated(self, when):
        if not self._filling:
            self._take(when.toSecsSinceEpoch())

    def _typed(self, text):
        try:
            seconds = int(text.strip())
        except ValueError:
            return                      # half typed: the row keeps the last whole number
        self._take(seconds)


class Creator(QWidget):
    """One tab: the form for a quest row, or for an event row."""

    def __init__(self, services, kind, parent=None):
        super().__init__(parent)
        self.services, self.kind, self.words = services, kind, WORDS[kind]
        self.projects = services.get("projects")
        self.row = self.saved = None
        self.copy = False
        self.path, self.newline, self.opened_name = None, "\n", None
        self._filling = False
        # every dialog a test can reach is an attribute it replaces
        self.ask_yes = lambda q: QMessageBox.question(self, TITLE, q) == QMessageBox.Yes
        self.pick_open = lambda start: QFileDialog.getOpenFileName(
            self, f"Open {self._a()} file", start, "SQL (*.sql);;All files (*)")[0]
        self.pick_save = lambda suggested: QFileDialog.getSaveFileName(
            self, f"Save the {self.words['noun']}", suggested, "SQL (*.sql)")[0]
        self.ask_rename = self._ask_rename      # a test answers: "bin", "keep" or None
        # the bin, as the Project panel's Delete uses it (QtCore's own call); a test replaces it
        self.bin = lambda path: QFile.moveToTrash(path)
        self.old_file = None          # the file a rename left behind, offered for the bin
        self.opened_before_rename = None

        lay = QVBoxLayout(self)
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        self.templates = TemplateList(self.projects, self.words["folder"], noun=self.words["noun"])
        self.templates.use.connect(self.open_template)
        self.templates.edit.connect(self.edit_template)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        mine_head = QLabel(f"This project's {self.words['noun']}s")
        f = mine_head.font()
        f.setBold(True)
        mine_head.setFont(f)
        ll.addWidget(mine_head)
        self.mine = QListWidget()
        self.mine.setUniformItemSizes(True)
        self.mine.setToolTip(f"The {self.words['noun']}s in the current project's {self.words['folder']} folder: "
                             "click one to open it")
        self.mine.itemClicked.connect(self._mine_clicked)
        ll.addWidget(self.mine, 1)
        self.mine_note = QLabel("")
        self.mine_note.setWordWrap(True)
        ll.addWidget(self.mine_note)
        head = QLabel(f"{self.words['tab']} templates")
        head.setFont(f)
        ll.addWidget(head)
        ll.addWidget(self.templates, 1)
        split.addWidget(left)

        page = QWidget()
        pl = QVBoxLayout(page)
        # New, Open…, Reload from disk, Save, Save as… and Save as template… are
        # rows of File while this tab is shown
        new_word, open_word = open_words(self.words["noun"])
        self.new_btn = FileRow(new_word, self, lambda: self.new_row(),
                               tip=f"Start a new {self.words['noun']}, not saved")
        self.open_btn = FileRow(open_word, self, lambda: self.open_dialog(),
                                tip=f"Open {self._a()} .sql file")
        self.reload_row = FileRow(RELOAD, self, lambda: self.reload())
        self.save_word, self.save_as_word = save_words(self.words["noun"])
        self.save_btn = FileRow(self.save_word, self, lambda: self.save(),
                                tip=f"Write this {self.words['noun']} into its file (the line under the "
                                "buttons says which)")
        self.save_as_btn = FileRow(self.save_as_word, self, lambda: self.save_as(),
                                   tip=f"Write this {self.words['noun']} into a file you choose")
        self.template_btn = FileRow(AS_TEMPLATE, self, lambda: self.save_as_template(),
                                    tip=f"Write a copy of this {self.words['noun']} into your templates folder. "
                                    "The one open is not changed.")
        about = QLabel(self.words["about"])
        about.setWordWrap(True)
        pl.addWidget(about)
        self.where = QLabel("")
        self.where.setWordWrap(True)
        pl.addWidget(self.where)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setMinimumWidth(160)
        if kind == qe.QUEST:
            self.name.setToolTip("The name quest emotes use. One word: no spaces, no underscores "
                                 "(the ACCOUNT_ prefix of an account-wide quest aside).")
            form.addRow("Quest Name (one word)  (name)", self.name)
            # The author's words, not re-verified here: his ACE fork (ACEmulator/ACE @ aadedb3) has
            # no rule for a quest named ACCOUNT_... (no "ACCOUNT_" in QuestManager or anywhere
            # quests are handled), so on stock ACE it is a quest like any other. On a server a
            # mod keeps a quest of that name once for the whole account (account-wide; the prefix
            # all capitals with its underscore, per the Project panel's notes).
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
            self.cooldown.valueChanged.connect(self._edited)
            self.solves.valueChanged.connect(self._edited)
            self.message.textEdited.connect(self._edited)
        else:
            self.name.setToolTip("The name generators and emotes use. One word: no spaces, no underscores.")
            form.addRow("Event Name  (name)", self.name)
            self.start, self.end = TimeRow(self._edited), TimeRow(self._edited)
            form.addRow("Start Time (-1 = any)  (start_Time)", self.start)
            form.addRow("End Time (-1 = any)  (end_Time)", self.end)
            self.state = narrow(QComboBox(), 12)
            for value, said in qe.STATES:
                self.state.addItem(said, value)
            self.state.setToolTip("ACE's GameEventState: Enabled 1, Disabled 2, Off 3, On 4. A new event "
                                  "that waits to be started is Off.")
            form.addRow("State  (state)", self.state)
            self.state.currentIndexChanged.connect(self._edited)
        self.name.textEdited.connect(self._edited)
        pl.addLayout(form)

        self.said = QLabel("")
        self.said.setWordWrap(True)
        pl.addWidget(self.said)
        self.delete_old_btn = QPushButton(DELETE_OLD)
        self.delete_old_btn.setVisible(False)
        self.delete_old_btn.clicked.connect(lambda _c=False: self.delete_old())
        pl.addWidget(self.delete_old_btn, 0, Qt.AlignLeft)
        self.users_said = QLabel("")
        self.users_said.setWordWrap(True)
        self.users_said.setVisible(False)
        pl.addWidget(self.users_said)
        self.users_row = QWidget()
        uf = Flow(self.users_row)
        self.users_pick = narrow(QComboBox(), 24)
        self.open_npc_btn = QPushButton(OPEN_NPC)
        self.open_npc_btn.setToolTip("Open the weenie picked, with its emotes, in the NPC Builder's advanced "
                                     "editor, to change the old name there")
        self.open_npc_btn.clicked.connect(lambda _c=False: self.open_user())
        uf.addWidget(self.users_pick)
        uf.addWidget(self.open_npc_btn)
        self.users_row.setVisible(False)
        pl.addWidget(self.users_row)
        self.users = []
        self.problems = QLabel("")
        self.problems.setWordWrap(True)
        pl.addWidget(self.problems)
        pl.addWidget(QLabel(f"The SQL that {hint(self.save_word)} writes (Last Modified is the time of the save):"))
        self.sql = QPlainTextEdit()
        self.sql.setReadOnly(True)
        self.sql.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.sql.setMinimumHeight(90)
        sqlcolour.attach(self.sql)
        pl.addWidget(self.sql, 1)
        self.credit = QLabel(CREDIT)
        self.credit.setWordWrap(True)
        self.credit.setEnabled(False)
        pl.addWidget(self.credit)
        split.addWidget(scrolling(page))
        split.setStretchFactor(1, 1)
        settings.restore_splitter(split, K + kind + ".split")
        split.splitterMoved.connect(lambda *_: settings.keep_splitter(split, K + kind + ".split"))

        self.status = QLabel("")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        lay.addWidget(self.status)

        if self.projects is not None:
            self.projects.listen(self._projects_changed)
            if hasattr(self.projects, "watch_scans"):
                self.projects.watch_scans(self._scanned)
        self.refresh_mine()
        self._take(qe.Quest() if kind == qe.QUEST else qe.Event(), None, "\n")
        self.say(f"A new {self.words['noun']}, not saved")

    def _a(self):
        return "an event" if self.kind == qe.EVENT else "a quest"

    # ---- the row and the form -------------------------------------------------------------
    @property
    def dirty(self):
        """Whether the row differs from what is on disk; a copy of a template always does."""
        return self.copy or self._plain(self.row) != self._plain(self.saved)

    @staticmethod
    def _plain(row):
        return dataclasses.replace(row, last_modified="")

    def _take(self, row, path, newline, saved=True):
        """Show `row`; `saved` False for one that is on no disk as it stands (a copy)."""
        self.row, self.path, self.newline = row, path, newline
        self.old_file = None
        self.delete_old_btn.setVisible(False)
        self._users_show([], "")
        self.opened_name = row.name if path else None
        self.saved, self.copy = dataclasses.replace(row), not saved
        self._fill()
        self._show()

    def _fill(self):
        row = self.row
        self._filling = True
        try:
            self.name.setText(row.name)
            if self.kind == qe.QUEST:
                self.cooldown.setValue(max(0, min(BIG, row.min_delta)))
                self.solves.setValue(max(-BIG, min(BIG, row.max_solves)))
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

    def _edited(self, *_):
        if self._filling:
            return
        row = self.row
        row.name = self.name.text()
        if self.kind == qe.QUEST:
            row.min_delta, row.max_solves = self.cooldown.value(), self.solves.value()
            row.message = self.message.text()
        else:
            row.start, row.end = self.start.value(), self.end.value()
            row.state = self.state.currentData()
        self._show()

    def _show(self):
        row = self.row
        if self.kind == qe.QUEST:
            self.cooldown_said.setText("no wait" if row.min_delta <= 0 else projectsql.span_text(row.min_delta))
            self.solves_said.setText(projectsql.solves_text(row.max_solves))
        if self.kind == qe.QUEST:
            self.account_said.setVisible(row.name.startswith("ACCOUNT_"))
        self.said.setText(qe.said(row))
        found = qe.problems(row)
        self.problems.setText("\n".join("⚠ " + p for p in found))
        self.problems.setVisible(bool(found))
        text = qe.sql_of(row)
        if self.sql.toPlainText() != text:
            self.sql.setPlainText(text)
        self._show_where()

    def _show_where(self):
        if self.path and self.row.name == self.opened_name:
            said = f"{hint(self.save_word)} writes back into {pathsay.said(self.path)}"
        else:
            target, why = self._target()
            said = f"{hint(self.save_word)} writes {target}" if target else why
            if self.path:
                said += f"  (renamed: {os.path.basename(self.path)} stays as it is)"
        self.where.setText(said)
        self.where.setToolTip(said)

    def say(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def _projects_changed(self, _what):
        self._show_where()
        self.refresh_mine()

    def _scanned(self, _scan):
        self.refresh_mine()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_mine()

    # ---- the project's own rows, listed on the left -----------------------------------------
    def _mine_files(self):
        """[(title, path)] of the .sql files in the current project's folder for this kind (and
        below it), by name; [] with no project or no folder yet."""
        _name, folder = projectfolders.for_current(self.projects, self.words["folder"])
        if not folder or not os.path.isdir(folder):
            return []
        found = []
        for root, _dirs, files in os.walk(folder):
            found += [(os.path.splitext(f)[0], os.path.join(root, f)) for f in files if f.lower().endswith(".sql")]
        return sorted(found, key=lambda t: (t[0].casefold(), t[1]))

    def refresh_mine(self):
        """List the project's own quests (or events) again."""
        found = self._mine_files()
        keep = self.path and os.path.normcase(os.path.normpath(self.path))
        self.mine.blockSignals(True)
        self.mine.clear()
        for title, path in found:
            item = QListWidgetItem(title)
            item.setData(Qt.UserRole, path)
            item.setToolTip(pathsay.said(path))
            self.mine.addItem(item)
            if keep and os.path.normcase(os.path.normpath(path)) == keep:
                self.mine.setCurrentItem(item)
        self.mine.blockSignals(False)
        name, folder = projectfolders.for_current(self.projects, self.words["folder"])
        noun = self.words["noun"]
        if name is None:
            said = f"No project is current: pick one in the Project menu to list its {noun}s here."
        elif not found:
            said = f"Project {name} has no {noun} files yet" + (
                f" (they go in {pathsay.said(folder)})." if folder else ".")
        else:
            said = f"{len(found)} {noun}{'s' if len(found) != 1 else ''} in project {name}"
        self.mine_note.setText(said)
        self.mine_note.setToolTip(said)

    def _mine_clicked(self, item):
        path = item.data(Qt.UserRole)
        if path and not self.open_file(path):
            self.refresh_mine()

    # ---- new, open ------------------------------------------------------------------------
    def _discard_ok(self):
        if not self.dirty:
            return True
        return self.ask_yes(f"The {self.words['noun']} {self.row.name} has changes not saved. "
                            "Put them aside?")

    def new_row(self):
        if not self._discard_ok():
            return False
        self._take(qe.Quest() if self.kind == qe.QUEST else qe.Event(), None, "\n")
        self.say(f"A new {self.words['noun']}, not saved")
        return True

    def _read(self, path):
        """(row, newline) of a file, or raises with why in words."""
        if os.path.getsize(path) > MAX_BYTES:
            raise qe.RowError(f"it is over 1 MB: not {self._a()} file")
        with open(path, "rb") as fh:
            data = fh.read()
        text = data.decode("utf-8-sig")
        newline = "\r\n" if "\r\n" in text else "\n"
        return qe.read(text, self.kind), newline

    def open_dialog(self):
        _name, folder = projectfolders.for_current(self.projects, self.words["folder"])
        path = self.pick_open(folder if folder and os.path.isdir(folder) else "")
        return self.open_file(path) if path else False

    def open_file(self, path):
        if not self._discard_ok():
            return False
        try:
            row, newline = self._read(path)
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            self.say(f"Not opened: {os.path.basename(path)}: {exc}")
            return False
        self._take(row, path, newline)
        self.say(f"Opened {os.path.basename(path)}")
        return True

    def reload(self):
        """File ▸ Reload from disk: the row read again from the file it was opened from,
        asking first when it has changes not saved. False when nothing was read."""
        if not self.path:
            return False
        if self.dirty and not may_reload(self, f"The {self.words['noun']} {self.row.name}"):
            return False
        try:
            row, newline = self._read(self.path)
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            self.say(f"Not read again: {os.path.basename(self.path)}: {exc}")
            return False
        self._take(row, self.path, newline)
        self.say(f"Read again from {os.path.basename(self.path)}")
        return True

    def reload_said(self):
        """Light or grey Reload from disk, its tip saying why."""
        self.reload_row.setEnabled(bool(self.path))
        self.reload_row.setToolTip(f"Read this {self.words['noun']} again from {os.path.basename(self.path)}"
                                   if self.path else f"A new {self.words['noun']} has no file to read again")

    # ---- the templates -------------------------------------------------------------
    def open_template(self, path):
        """A new row from a template, not saved; the template is not touched."""
        if not self._discard_ok():
            return False
        try:
            row, newline = self._read(path)
        except Exception as exc:   # noqa: BLE001
            self.say(f"Not opened: {os.path.basename(path)}: {exc}")
            return False
        row.last_modified = ""
        self._take(row, None, newline, saved=False)
        self.say(f"A copy of the template {os.path.basename(path)}, not saved: give it its own name")
        return True

    def edit_template(self, path):
        if not self.open_file(path):
            return False
        self.say(f"Editing the template {os.path.basename(path)} itself: {hint(self.save_word)} writes the template's own file")
        return True

    def save_as_template(self):
        """Write a copy into the templates folder's folder for the kind. Says what it did."""
        stop = qe.blocking(self.row)
        if stop:
            self.say("Not saved as a template: " + stop[0])
            return self.status.text()
        row = dataclasses.replace(self.row, last_modified=qe.now())
        try:
            path, project = templateproject.save_file(self.projects, self.words["folder"],
                                                      qe.file_name(row), qe.sql_of(row))
        except templateproject.TemplateError as exc:
            self.say(str(exc))
            return self.status.text()
        self.say(f"Saved as a template in {project}: {pathsay.said(path)}")
        return self.status.text()

    # ---- saving ---------------------------------------------------------------------------
    def _target(self):
        """(the file Save would write for a row with no file of its own, "") or (None, why)."""
        name, folder = projectfolders.for_current(self.projects, self.words["folder"])
        if self.path:                              # renamed: beside the file it came from
            return os.path.join(os.path.dirname(self.path), qe.file_name(self.row)), ""
        if name is None:
            return None, no_project(self.words["noun"])
        if folder is None:
            return None, (f"Project {name} has no folder for {self.words['noun']}s yet: assign one in the "
                          f"Project panel, or use {hint(self.save_as_word)}")
        return os.path.join(folder, qe.file_name(self.row)), ""

    def save(self):
        """Save: back into the row's own file, or as a new file in the project's folder."""
        stop = qe.blocking(self.row)
        if stop:
            self.say("Not saved: " + stop[0])
            return False
        if self.path and self.row.name == self.opened_name:
            return self._write(self.path, over=True)
        target, why = self._target()
        if target is None:
            self.say("Not saved: " + why)
            return False
        if os.path.exists(target):
            self.say(f"Not saved: {os.path.basename(target)} is already in {pathsay.said(os.path.dirname(target))} - "
                     "open that file to change it, or pick another name")
            return False
        was = self.path
        users, choice = [], None
        if was:
            users = self._users_of(self.opened_name)
            choice = self.ask_rename(self.opened_name, self.row.name, users, was)
            if choice is None:
                self.say("Not saved")
                return False
        if not self._write(target, over=False):
            return False
        if was:
            noun = self.words["noun"]
            saved = self.status.text()
            self.say(saved + f". {os.path.basename(was)} stays as it is. The old "
                     f"{noun} on the server is yours to remove: the toolkit does not touch the server")
            self.old_file = was
            self.delete_old_btn.setVisible(True)
            self.delete_old_btn.setToolTip(f"Send {pathsay.said(was)} to the bin. The server is not touched.")
            self._users_show(users, self.opened_before_rename or "")
            if choice == "bin":
                self.delete_old(asked=True)
                self.say(saved + ". " + self.status.text())
        return True

    # ---- who still names the old name -----------------------------------------------------
    def _project_folders(self):
        project = self.projects.current_project() if self.projects is not None and \
            hasattr(self.projects, "current_project") else None
        return list(project.folders) if project is not None else []

    def _users_of(self, name):
        """`questuse.Uses`: the weenies and EmoteScript files of the current project that name
        `name`."""
        self.opened_before_rename = name
        return questuse.find(self._project_folders(), name, emotes=self.kind == qe.QUEST)

    def _user_lines(self, users):
        lines = [u.label() for u in users[:SHOWN_USERS]]
        if len(users) > SHOWN_USERS:
            lines.append(f"... and {len(users) - SHOWN_USERS} more")
        return lines

    def _ask_rename(self, old, new, users, old_file):
        """One question before a renamed row is saved: what is renamed, who still names the old
        name, and whether the old file goes to the bin. "bin", "keep", or None to cancel."""
        noun = self.words["noun"]
        text = (f"The {noun} {old} is saved as {new}: a new file. {os.path.basename(old_file)} stays unless you "
                f"send it to the bin here; the {noun} on the server is yours to remove (the toolkit does not "
                f"touch the server).")
        if users:
            text += (f"\n\n{len(users)} weenie{'s' if len(users) != 1 else ''} or script"
                     f"{'s' if len(users) != 1 else ''} in this project still name{'s' if len(users) == 1 else ''} "
                     f"{old} and will not follow the rename:\n  " + "\n  ".join(self._user_lines(users))
                     + f"\n\n(After the save, {OPEN_NPC} takes you to each.)")
        else:
            text += f"\n\nNo weenie or script in the current project names {old}."
            if not self._project_folders():
                text += " (No project folder is current, so none was looked through.)"
        box = QMessageBox(self)
        box.setWindowTitle(TITLE)
        box.setIcon(QMessageBox.Question)
        box.setText(text)
        bin_b = box.addButton(SAVE_BIN, QMessageBox.AcceptRole)
        keep_b = box.addButton(SAVE_KEEP, QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(keep_b)
        box.exec()
        clicked = box.clickedButton()
        return "bin" if clicked is bin_b else "keep" if clicked is keep_b else None

    def _users_show(self, users, old):
        self.users = list(users)
        has = bool(users)
        handoff = self.services.get("handoff")
        if has:
            self.users_said.setText(
                f"{len(users)} weenie{'s' if len(users) != 1 else ''} or script{'s' if len(users) != 1 else ''} "
                f"in this project still name{'s' if len(users) == 1 else ''} {old}, which this save did not "
                f"change: " + "; ".join(self._user_lines(users)))
        self.users_said.setVisible(has)
        self.users_pick.clear()
        for u in users:
            self.users_pick.addItem(u.label(), u)
        openable = has and handoff is not None and any(u.sql and u.wcid is not None for u in users)
        self.users_row.setVisible(openable)

    def open_user(self):
        """Open the weenie picked in the list of users in the NPC Builder."""
        u = self.users_pick.currentData()
        handoff = self.services.get("handoff")
        if u is None or handoff is None or not u.sql or u.wcid is None:
            self.say("Nothing to open there: that is a script with no weenie file read")
            return False
        said = handoff.send_emotes({"wcid": u.wcid, "path": u.sql})
        self.say(said or f"Opened {os.path.basename(u.sql)} in the NPC Builder")
        return True

    def delete_old(self, asked=False):
        """Send the one file a rename left behind to the bin, after one question (`asked`: the
        save's own question already was it)."""
        path = self.old_file
        if not path:
            return False
        name = os.path.basename(path)
        if not asked and not self.ask_yes(f"Send {name} to the bin? Only that file goes; the {self.words['noun']} "
                            "on the server is not touched."):
            return False
        try:
            gone = os.path.exists(path) and not self.bin(path)
        except Exception:   # noqa: BLE001 - a refusing bin is named, never raised
            gone = True
        if gone:
            self.say(f"Not deleted: {name} could not be sent to the bin, so it is left where it is")
            return False
        self.old_file = None
        self.delete_old_btn.setVisible(False)
        self.say(f"Sent {name} to the bin. The {self.words['noun']} on the server is yours to remove: "
                 "the toolkit does not touch the server")
        return True

    def save_as(self):
        stop = qe.blocking(self.row)
        if stop:
            self.say("Not saved: " + stop[0])
            return False
        target, _why = self._target()
        made = []
        if target and not self.path:
            made = projectfolders.make_for_dialog(os.path.dirname(target))
        try:
            path = self.pick_save(target or qe.file_name(self.row))
        finally:
            projectfolders.unmake(made)            # only ever an empty folder; a save makes it again
        if not path:
            self.say("Not saved")
            return False
        if "_" in os.path.basename(path):
            self.say("Not saved: a file name may have spaces, never underscores")
            return False
        return self._write(path, over=True)        # the dialog has asked about a file already there

    def _write(self, path, over):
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
            safewrite.write_text(path, text, newline="", exclusive=not over)
        except OSError as exc:
            projectfolders.unmake(made)
            self.say(f"Not saved: {os.path.basename(path)} was not written ({exc.strerror or exc})")
            return False
        self._take(row, path, self.newline)
        self._read_again(path)
        self.say(f"Saved {pathsay.said(path)}")
        return True

    def _read_again(self, path):
        """Have the current project read the folder written into, so the Project
        panel's Quests and Events pages show the file at once."""
        if self.projects is not None:
            self.projects.wrote(path)              # the one door every save goes through

    # ---- the window closing ---------------------------------------------------------------
    def unsaved_work(self):
        if not self.dirty:
            return []
        return [f"{self.words['noun']} {self.row.name}"
                + (f" ({os.path.basename(self.path)})" if self.path else " (new)")]

    def save_unsaved(self):
        if not self.dirty or self.save():
            return []
        return [f"{self.words['noun']} {self.row.name}: {self.status.text()}"]

    def discard_unsaved(self):
        self.saved, self.copy = dataclasses.replace(self.row), False


class QuestEventPanel(QWidget):
    def __init__(self, services, parent=None):
        super().__init__(parent)
        self.services = services
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.quest, self.event = Creator(services, qe.QUEST), Creator(services, qe.EVENT)
        self.tabs.addTab(self.quest, WORDS[qe.QUEST]["tab"])
        self.tabs.addTab(self.event, WORDS[qe.EVENT]["tab"])
        lay.addWidget(self.tabs)
        at = settings.load_value(K + "tab", 0, int)
        self.tabs.setCurrentIndex(at if at in (0, 1) else 0)
        self.tabs.currentChanged.connect(lambda i: settings.save_value(K + "tab", i))
        if services.get("unsaved") is not None:
            services["unsaved"].register(TITLE, self.unsaved_work, self.save_unsaved, self.discard_unsaved)
        # File's rows: the Quest tab's or the Event tab's, whichever is shown
        offer(services, "questevent", self.file_rows, self.unsaved_work)
        self.tabs.currentChanged.connect(lambda _i: changed(services, "questevent"))

    def file_rows(self):
        """File's rows (core/filemenu.py) for the tab shown: New quest (Ctrl+N); Open
        quest… (Ctrl+O) and Reload from disk (F5); Save quest (Ctrl+S), Save quest as…
        (Ctrl+Shift+S) and Save as template… - or the event's."""
        c = self.tabs.currentWidget()
        c.reload_said()
        return [(c.new_btn, "new"), (c.open_btn, "open"), (c.reload_row, "reload"),
                (c.save_btn, "save"), (c.save_as_btn, "save_as"), c.template_btn]

    def creators(self):
        return (self.quest, self.event)

    def unsaved_work(self):
        return [w for c in self.creators() for w in c.unsaved_work()]

    def save_unsaved(self):
        return [w for c in self.creators() for w in c.save_unsaved()]

    def discard_unsaved(self):
        for c in self.creators():
            c.discard_unsaved()


def build(services):
    return QuestEventPanel(services)
