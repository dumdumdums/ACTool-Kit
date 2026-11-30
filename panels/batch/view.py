"""The batch maker: one weenie in, N numbered copies out.

All the logic is in `core/weenie/batch.py` (what a copy changes, the text rules, the
checks, with the ACE facts they rest on); this is the window on it.

**Where the work happens.** The source weenie is one file, read on the GUI thread. The
preview is `batch.plan`, which never copies the weenie: it runs the rules over the
string values only, so it is recomputed 150 ms after the last keystroke on the GUI
thread. The one bulk job is reading the target folder (its WCIDs and class names, for
the checks): `core.projects.scan_folder` on a `QThread`, posted to a named slot; its
answer is one list per folder. Reading the client dat's character creation table (for
Gender and heritage) is a few milliseconds and is done when the dat is set. Nothing
computes while drawing.

**The dat is the Folders menu's** "Client portal dat" (`core/places.py`, the `places`
service): read when the panel is made and again whenever it changes there, as its
own "Choose the client's dat…" button did before. The line under Gender and Heritage names the dat by its file name, or
says which Folders entry sets one.

**The rule it starts with** is the weenie's own name made to count
(`batch.default_rule`: find "Magic Tusker", replace with "Magic Tusker {n}"), set when a
weenie is chosen and again when another is, for as long as the rules are still the one
row the panel put there; a rule he has typed, added or removed is never replaced. Before
any weenie is chosen the row is an example of the shape ("Copy 1", "Copy {n}").

**What writes a file.** Only File ▸ "Write the files" (Ctrl+S; a row of the window's
File menu, `file_rows`), after the checks: a WCID problem is a
warning he may accept; a file that is there already is never overwritten without its own
yes, and declining writes nothing at all. Previewing writes nothing. Files are named
`<WCID> <Name>.sql` (`identity.filename_for`, as "Save as" names them) in the folder he
chose.

**The current project** (the Project menu's, one for every panel): while there is one,
the copies go into its Weenies folder of the kind the weenie copied is
(`core/projectfolders.py`: the kind told from its properties as the folder index tells
a file; found as he spelt it, or made when the copies are written), shown before
anything is written, and the first WCID is the project's next free number of that
kind's band. A folder he chooses himself wins until the Project menu changes; with no
current project the folder is his, remembered, as before.

Every question asked of him goes through one method of the panel (`ask_source`,
`ask_folder`, `confirm`, `tell`), so a test can replace them.
"""
import dataclasses
import os

from PySide6.QtCore import QFile, QMetaObject, QObject, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtCore import Q_ARG
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QFileDialog, QFormLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from core import places as places_mod
from core import projectfolders
from core.projects import NO_PROJECT
from core import projects as pj
from core import emotefiles, safewrite, settings
from core.enums._generated import ENUMS
from core.fileact import FileRow, offer
from core import rightclick
from core.filemenu import hint as file_hint
from core.roomy import Flow, loose, narrow, scrolling
from core.weenie import batch
from core.weenie.sqlread import parse_file
from core.weenie.sqlwrite import WeenieWriter

K = "panel.batch."
REFRESH_MS = 150
MOST_COPIES = 500


WRITE = "Write the files"          # File's row
OPEN_SOURCE = "Open a weenie file\u2026"   # File's Open row, once "Choose a weenie file…"

HOLD_KEY = "batch"                  # `Projects.hold`: the numbers of copies not written


class _Folder(QObject):
    """Reads a folder's weenies off the GUI thread."""
    done = Signal(str, object)
    cancel = False                             # set by the panel's `stop`: the scan lets go at its next file

    @Slot(str)
    def scan(self, folder):
        try:
            got = pj.scan_folder(folder, should_stop=lambda: self.cancel)
        except Exception:                      # a folder that cannot be read is no finding
            got = None
        self.done.emit(folder, got)


def _names(owner):
    return {v: k for k, v in ENUMS[owner].items()}


class BatchPanel(QWidget):
    def __init__(self, services):
        super().__init__()
        self.services = services
        self.handoff = services["handoff"]
        self.projects = services.get("projects")
        self.lookups = services.get("lookups")
        self.source = None            # the parsed weenie
        self.source_path = ""
        self.folder = ""
        self.folder_scan = None       # (folder, FolderScan) once read
        self.from_project = False     # the folder is the current project's, not one he chose
        self.bodies = {}
        self.dat_path = ""
        self.plan = None
        self.written = []             # paths of the last write
        self._written_key = None      # `_key()` when the copies shown were last written or let go (core/unsaved.py)
        self._first_touched = False
        # asking him: a test answers in his place
        self.ask_source = lambda: QFileDialog.getOpenFileName(
            self, "Choose a weenie", self.source_path or self.folder, "Weenie SQL (*.sql)")[0]
        self.ask_folder = lambda: QFileDialog.getExistingDirectory(
            self, "Write the copies into", self.folder)
        self.confirm = lambda title, text: QMessageBox.question(
            self, title, text, QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No) == QMessageBox.Yes
        self.tell = lambda text: QMessageBox.information(self, "Batch maker", text)

        self.thread = QThread(self)
        self.reader = _Folder()
        self.reader.moveToThread(self.thread)
        self.reader.done.connect(self._folder_read)
        self.thread.start()
        self._stopped = False
        # The window closing does not close this panel (no `closeEvent`), so its thread is
        # stopped when the program ends, as the other panels' are: a QThread destroyed while
        # running aborts the process.
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(REFRESH_MS)
        self.timer.timeout.connect(self.refresh)
        if services.get("unsaved") is not None:       # copies made and not written (core/unsaved.py)
            services["unsaved"].register("Batch maker", self.unsaved_work, self.save_unsaved,
                                         self.discard_unsaved)
        offer(services, "batch", self.file_rows, self.unsaved_work)
        if getattr(self.projects, "hold", None) is not None:
            self.projects.hold(HOLD_KEY, self.held_wcids)     # the copies' numbers not written, for every panel

        inner = QWidget()
        lay = QVBoxLayout(inner)
        # ---- source
        lay.addWidget(self._heading("1. The weenie to copy"))
        row = Flow()
        # the file to copy is opened from File
        self.open_row = FileRow(OPEN_SOURCE, self, self.choose_source, tip="Choose the weenie .sql file to copy")
        use = QPushButton("Use the weenie open in the Weenie panel")
        use.clicked.connect(self.use_open)
        row.addWidget(use)
        lay.addLayout(row)
        self.source_label = QLabel(f"No weenie chosen: {file_hint(OPEN_SOURCE)} (Ctrl+O), or the weenie open "
                                   "in the Weenie panel")
        self.source_label.setWordWrap(True)
        lay.addWidget(self.source_label)
        # ---- numbers
        lay.addWidget(self._heading("2. How many, and which numbers"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.count = QSpinBox()
        self.count.setRange(1, MOST_COPIES)
        self.count.setValue(9)
        self.first = QLineEdit("1")
        self.first.setToolTip("The WCID of the first copy: a whole number from 1 to 4,294,967,295")
        self.step = QSpinBox()
        self.step.setRange(1, 1000000)
        self.start_n = QSpinBox()
        self.start_n.setRange(0, 1000000000)
        self.start_n.setValue(1)
        form.addRow("Number of copies", self.count)
        form.addRow("WCID of the first copy", self.first)
        form.addRow("Each next WCID is higher by", self.step)
        form.addRow("{n} counts up from", self.start_n)
        lay.addLayout(form)
        self.first_note = QLabel("")
        self.first_note.setWordWrap(True)
        lay.addWidget(self.first_note)
        # ---- text rules
        lay.addWidget(self._heading("3. Text to change in each copy"))
        hint = QLabel("Each rule replaces its text in every string value of the weenie: names, "
                      "descriptions, emote messages, quest names and the rest. Numbers are "
                      "never changed. Rules run from the top, and capitals matter. In the "
                      "replacement, {n} is the copy's number and {wcid} its WCID. The first rule "
                      "starts as the chosen weenie's own name with the copy's number after it: "
                      "change it to whatever part of the text should count up.")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.rules = QTableWidget(0, 2)
        self.rules.setHorizontalHeaderLabels(["Find", "Replace with"])
        self.rules.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.rules.setMinimumHeight(110)
        self.rules.setMaximumHeight(170)
        self.rules.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.rules.itemChanged.connect(self.changed)
        lay.addWidget(self.rules)
        rr = Flow()
        self.rule_buttons = {}           # words -> the button under the rules
        for label, fn in (("Add a rule", self.add_rule), ("Remove the rule", self.remove_rule),
                          ("Move up", lambda: self.move_rule(-1)),
                          ("Move down", lambda: self.move_rule(1))):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, f=fn: f())
            rr.addWidget(b)
            self.rule_buttons[label] = b
        # a right click on a rule: Remove the rule, Move up, Move down; on empty space, Add a
        # rule (core/rightclick.py)
        rb = self.rule_buttons
        rightclick.attach(self.rules, lambda hit: [rb["Remove the rule"], None, rb["Move up"], rb["Move down"]]
                          if hit is not None else [rb["Add a rule"]])
        lay.addLayout(rr)
        self._auto_rule = None             # the rule the panel put there, while it is still the only one
        self._default_rule()
        # ---- name, body
        lay.addWidget(self._heading("4. Also set on every copy (all optional)"))
        form2 = QFormLayout()
        form2.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Leave empty to keep what the rules make")
        self.name.setToolTip("Every copy's Name, after the rules. {n} and {wcid} work here too.")
        self.gender = narrow(QComboBox(), 14)
        self.heritage = narrow(QComboBox(), 14)
        form2.addRow("Name", self.name)
        form2.addRow("Gender", self.gender)
        form2.addRow("Heritage group", self.heritage)
        lay.addLayout(form2)
        self.body_label = QLabel("")
        self.body_label.setWordWrap(True)
        lay.addWidget(self.body_label)
        # ---- folder
        lay.addWidget(self._heading("5. Where to write them"))
        fr = Flow()
        fb = QPushButton("Choose the folder…")
        fb.clicked.connect(lambda _=False: self.choose_folder())
        fr.addWidget(fb)
        lay.addLayout(fr)
        self.folder_label = QLabel("No folder chosen")
        self.folder_label.setWordWrap(True)
        lay.addWidget(self.folder_label)
        # ---- preview
        lay.addWidget(self._heading("What will be written"))
        self.shared_label = QLabel("")
        self.shared_label.setWordWrap(True)
        loose(self.shared_label)
        lay.addWidget(self.shared_label)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["WCID", "Name", "Class name", "File name",
                                              "Problems"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(220)
        self.table.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(self.table)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setFixedHeight(80)
        lay.addWidget(self.notes)
        # ---- write
        go = Flow()
        # a row of File, its main one
        self.write_button = FileRow(WRITE, self, lambda: self.write(),
                                    tip="Write every copy in the table into the folder chosen, after the checks")
        self.open_button = QPushButton("Open the first in the Weenie panel")
        self.open_button.clicked.connect(lambda _=False: self.open_first())
        self.open_button.setEnabled(False)
        go.addWidget(self.open_button)
        lay.addLayout(go)
        self.status = QLabel("Nothing written")
        self.status.setWordWrap(True)
        loose(self.status)
        lay.addWidget(self.status)
        lay.addStretch(1)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolling(inner))

        for w in (self.count, self.step, self.start_n):
            w.valueChanged.connect(self.changed)
        self.first.textEdited.connect(self._first_typed)
        self.first.textChanged.connect(self.changed)
        self.name.textChanged.connect(self.changed)
        self.gender.currentIndexChanged.connect(self.changed)
        self.heritage.currentIndexChanged.connect(self.changed)

        folder = settings.load_value(K + "folder") or ""
        if folder and os.path.isdir(folder):
            self.set_folder(folder, remember=False)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
        self._follow_project(True)
        # the dat: the Folders menu's (core/places.py), heard when it changes
        self.places = services.get("places") or places_mod.Places()
        self.places.listen(self._place_changed)
        self.set_dat(self.places.get(places_mod.DAT))
        self.refresh()

    # ---- small helpers ---------------------------------------------------------
    def _heading(self, text):
        label = QLabel(text)
        f = label.font()
        f.setBold(True)
        label.setFont(f)
        return label

    def stop(self):
        """End the reader's thread and wait until it has really ended, however long a scan
        under way takes to notice (it looks between files). What it queued before is dropped
        (`_folder_read`). Safe to call again."""
        self._stopped = True
        try:
            self.timer.stop()
            self.reader.cancel = True
            self.thread.quit()
            self.thread.wait()
        except RuntimeError:                   # Qt's half already gone: nothing is running
            pass

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)

    def changed(self, *_):
        if hasattr(self, "status") and self.status.text().startswith("Wrote "):
            self.status.setText("")       # "Wrote 2 weenie file(s)..." is about the rows as they were
        self.timer.start()

    def _first_typed(self, _text):
        self._first_touched = True
        self.first_note.setText("")

    # ---- the source ------------------------------------------------------------
    def choose_source(self):
        path = self.ask_source()
        if path:
            self.load_source(path)

    def use_open(self):
        path = self.handoff.fetch_weenie_file()
        if not path:
            self.tell("There is no weenie file to take from the Weenie panel: open a weenie "
                      "there that was read from a file.")
            return False
        return self.load_source(path)

    def load_source(self, path):
        try:
            w = parse_file(path)
        except Exception as exc:
            self.tell(f"{os.path.basename(path)} could not be read as a weenie: {exc}")
            return False
        self.source, self.source_path = w, path
        self.source_label.setText(f"{w.class_id} {w.name} ({w.class_name}) - {path}")
        self._default_rule()
        self._follow_project(False)
        self.refresh()
        return True

    # ---- rules -----------------------------------------------------------------
    def _default_rule(self):
        """Start the rules from the weenie chosen (module docstring), unless he
        has changed them from what the panel last put there."""
        now = [(r.find, r.replace) for r in self.rule_list()]
        if now != ([self._auto_rule] if self._auto_rule else []):
            return
        self._auto_rule = batch.default_rule(self.source.name if self.source is not None else "")
        self.rules.setRowCount(0)
        self.add_rule(*self._auto_rule)

    def add_rule(self, find="", replace=""):
        r = self.rules.rowCount()
        self.rules.blockSignals(True)
        self.rules.insertRow(r)
        self.rules.setItem(r, 0, QTableWidgetItem(find))
        self.rules.setItem(r, 1, QTableWidgetItem(replace))
        self.rules.blockSignals(False)
        self.changed()

    def remove_rule(self):
        r = self.rules.currentRow()
        if r >= 0:
            self.rules.removeRow(r)
            self.changed()

    def move_rule(self, by):
        r = self.rules.currentRow()
        t = r + by
        if r < 0 or not 0 <= t < self.rules.rowCount():
            return
        self.rules.blockSignals(True)
        for c in (0, 1):
            a, b = self.rules.item(r, c), self.rules.item(t, c)
            ta, tb = a.text(), b.text()
            a.setText(tb)
            b.setText(ta)
        self.rules.blockSignals(False)
        self.rules.setCurrentCell(t, 0)
        self.changed()

    def rule_list(self):
        out = []
        for r in range(self.rules.rowCount()):
            a, b = self.rules.item(r, 0), self.rules.item(r, 1)
            out.append(batch.Rule(a.text() if a else "", b.text() if b else ""))
        return out

    # ---- the body table --------------------------------------------------------
    def _place_changed(self, key):
        """The Folders menu's dat changed: read its bodies, as the old button did."""
        if key == places_mod.DAT:
            self.set_dat(self.places.get(places_mod.DAT))

    def set_dat(self, path):
        self.dat_path = path or ""
        self.bodies = batch.load_bodies(path) if path else {}
        gender, heritage = _names("Gender"), _names("HeritageGroup")
        for combo, keys, names in ((self.gender, {g for _h, g in self.bodies}, gender),
                                   (self.heritage, {h for h, _g in self.bodies}, heritage)):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("Leave as it is", 0)
            for k in sorted(keys):
                combo.addItem(names.get(k, f"Number {k}"), k)
            combo.blockSignals(False)
            combo.setEnabled(bool(self.bodies))
        if self.bodies:
            self.body_label.setText(
                "Heritage and gender come with their Setup from the client dat's character "
                f"creation table (Dat: {os.path.basename(path)}).")
        else:
            self.body_label.setText(
                "Gender and heritage group are off: they need the client's portal dat, to "
                "find the Setup that goes with each, and none was found or readable - "
                + places_mod.hint(places_mod.DAT) + ".")
        self.body_label.setToolTip(path or "")
        self.changed()

    # ---- the folder ------------------------------------------------------------
    def choose_folder(self):
        folder = self.ask_folder()
        if folder:
            self.from_project = False
            self.set_folder(folder)

    def set_folder(self, folder, remember=True):
        self.folder, self.folder_scan = folder, None
        if remember:
            settings.save_value(K + "folder", folder)
        self._default_first()
        if os.path.isdir(folder):
            self.folder_label.setText(f"{folder} (reading what is in it…)")
            self.scan_folder()
        else:
            self.folder_label.setText(f"{folder} (not there yet: made when the copies are written)")
        self.refresh()

    def kind(self):
        """What kind of weenie the one copied is (`core.projects.KINDS`), or None."""
        if self.source is None:
            return None
        return projectfolders.kind_of_sql(WeenieWriter(self.lookups).write(self.source), self.source.type)

    def _follow_project(self, force):
        """Point the folder at the current project's Weenies folder of the source's
        kind: always when `force` (the panel made, the Project menu changed), else
        only while the folder is still the project's own (a new source, another kind)."""
        if self.projects is None or not (force or self.from_project):
            return
        name, folder = projectfolders.for_current(self.projects, projectfolders.WEENIES, self.kind())
        if folder:
            self.from_project = True
            self._first_touched = False
            self.set_folder(folder, remember=False)
        elif self.from_project:
            self.from_project = False
            self.folder, self.folder_scan = "", None
            self.folder_label.setText(NO_PROJECT + ", or choose a folder")
            self.refresh()

    def _project_changed(self, what):
        if what == "current":
            self._follow_project(True)

    def scan_folder(self):
        if self._stopped:
            return
        self.reader.cancel = False
        told = getattr(self.projects, "told", None)
        self._since = told(self.folder) if told is not None else None
        QMetaObject.invokeMethod(self.reader, "scan", Qt.QueuedConnection,
                                 Q_ARG(str, self.folder))

    @Slot(str, object)
    def _folder_read(self, folder, scan):
        if folder != self.folder or self._stopped:
            return
        self.folder_scan = (folder, scan)
        # a project's folder not read yet knows nothing: what was just read tells the
        # registry too, so the next free number is right
        if scan is not None and scan.complete and self.owner() is not None:
            self.projects.set_scan(scan, getattr(self, "_since", None))   # dropped if a save told it since
            clean = self._written_key is not None and self._key() == self._written_key
            self._default_first()
            if clean:
                # the next free number it offers after a write is the next plan, not an edit
                self._written_key = self._key()
        n = len(scan.weenies) if scan is not None else 0
        self.folder_label.setText(f"{folder} ({n} weenies in it)" if scan is not None
                                  else f"{folder} (could not be read)")
        self.refresh()

    def owner(self):
        """The project whose folders hold the folder written into (the deepest), or None."""
        if self.projects is None or not self.folder:
            return None
        return self.projects.project_of(self.folder)[0]

    def _default_first(self):
        """The first WCID the project's next free number, until he types one."""
        owner = self.owner()
        if owner is None or not owner.ranges or self._first_touched:
            return
        nxt = self.projects.next_free(owner.name, kind=self.kind(), by=HOLD_KEY)
        if nxt is None:
            self.first_note.setText(f"Project \"{owner.name}\" has no free number left in its "
                                    "ranges.")
            return
        self.first.blockSignals(True)
        self.first.setText(str(nxt))
        self.first.blockSignals(False)
        self.first_note.setText(f"Starts at {nxt}, the next free number in project "
                                f"\"{owner.name}\" (the folder belongs to it).")

    # ---- the plan --------------------------------------------------------------
    def spec(self):
        try:
            first = int(self.first.text().strip().replace(",", ""))
        except ValueError:
            first = 0
        return batch.Spec(self.count.value(), first, self.step.value(), self.start_n.value(),
                          self.rule_list(), self.name.text(),
                          self.gender.currentData() or 0, self.heritage.currentData() or 0,
                          self.bodies)

    def lookup(self):
        pr, owner = self.projects, self.owner()
        in_folder, classes = {}, {}
        if self.folder_scan and self.folder_scan[1] is not None:
            for f in self.folder_scan[1].weenies:
                in_folder.setdefault(f.wcid, []).append(f.path)
                classes[f.class_name] = f.wcid
        who = other = None
        if pr is not None:
            def who(wcid):
                return [(i.found.name or i.found.class_name, i.found.path)
                        for i in pr.who_has(wcid)]

            def other(wcid):
                return sorted({p for p, _r in pr.range_of(wcid)
                               if not owner or p != owner.name})
            for i in pr.survey.items:
                classes.setdefault(i.found.class_name, i.found.wcid)
        return batch.Lookup(who_has=who, stock_name=pr.stock_name if pr else None,
                            project=owner.name if owner else "",
                            ranges=list(owner.ranges) if owner else [],
                            other_range=other, in_folder=in_folder, class_names=classes)

    def refresh(self):
        self.timer.stop()
        if self.source is None:
            self.plan = None
            self.table.setRowCount(0)
            self.shared_label.setText("")
            self.notes.setPlainText("Choose a weenie to copy.")
            return
        spec = self.spec()
        self.plan = batch.plan(self.source, spec, self.folder, self.lookup())
        t = self.table
        t.setRowCount(len(self.plan.rows))
        for i, r in enumerate(self.plan.rows):
            for c, text in enumerate((str(r.wcid), r.name, r.class_name, r.filename, r.says())):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                t.setItem(i, c, item)
        for c in range(4):
            t.resizeColumnToContents(c)       # the columns take their text; the last takes the rest
        said = [f"Every copy: {w.text}." for w in self.plan.shared]
        self.shared_label.setText("\n".join(said))
        lines = list(self.plan.notes) + said
        own = sum(1 for r in self.plan.rows if r.warnings)
        if own:
            lines.append(f"{own} of {len(self.plan.rows)} copies have problems: see the last "
                         "column.")
        for i in self.plan.empty_rules:
            lines.append(f"Rule {i + 1} has nothing to find and does nothing.")
        for i in self.plan.unused_rules:
            lines.append(f"Rule {i + 1} (\"{spec.rules[i].find}\") matches nothing in any "
                         "copy - check it for a typo.")
        if not self.folder:
            lines.append("No folder chosen yet.")
        if not own and not said:
            lines.append("No problems found.")
        self.notes.setPlainText("\n".join(lines))

    # ---- writing ---------------------------------------------------------------
    def write(self):
        """The one thing that writes. Returns the paths written."""
        if self.source is None:
            self.tell("Choose a weenie to copy first.")
            return []
        if self.from_project and self.folder and not os.path.isdir(self.folder):
            try:
                projectfolders.make_folder(self.folder)       # the project's, made when first needed
            except OSError as err:
                self.status.setText(f"Nothing written: {self.folder} could not be made ({err.strerror or err})")
                return []
        if not self.folder or not os.path.isdir(self.folder):
            self.tell("Choose the folder to write into first.")
            return []
        owner = self.owner()
        if owner is not None and hasattr(self.projects, "reread"):
            self.projects.reread(owner.name)    # what the copies would clash with, from the files on disk now
        self.refresh()
        plan, spec = self.plan, self.spec()
        if plan.blocked:
            bad = next(r for r in plan.rows if r.blocked)
            self.status.setText(f"Nothing written: {bad.says()}")
            return []
        if plan.overwrites:
            names = ", ".join(r.filename for r in plan.overwrites[:5])
            more = f" and {len(plan.overwrites) - 5} more" if len(plan.overwrites) > 5 else ""
            if not self.confirm("Replace files?",
                                f"{len(plan.overwrites)} of these files already exist: "
                                f"{names}{more}. Replace them?"):
                self.status.setText("Nothing written: the files that exist were not to be "
                                    "replaced.")
                return []
        others = [r for r in plan.rows if any(w.kind != "exists" for w in r.warnings)]
        if others or plan.shared:
            first = plan.shared[0].text if plan.shared else others[0].says()
            if not self.confirm("Write with problems?",
                                f"{len(plan.rows) if plan.shared else len(others)} of "
                                f"{len(plan.rows)} copies have problems "
                                f"(first: {first}). Write them anyway?"):
                self.status.setText("Nothing written.")
                return []
        if len(plan.rows) > 1 and not self.confirm(
                "Write the files?",
                f"Write {len(plan.rows)} weenie files into {self.folder}?\n\n"
                + "\n".join(r.filename for r in plan.rows[:12])
                + (f"\n... and {len(plan.rows) - 12} more" if len(plan.rows) > 12 else "")):
            self.status.setText("Nothing written.")
            return []
        writer = WeenieWriter(self.lookups)
        done, es_done = [], []
        try:
            for r in plan.rows:
                w = batch.make_copy(self.source, r.k, spec)
                text = writer.write(w)
                # each copy with its own EmoteScript copy, or neither (core/emotefiles.py)
                nl, to_bin = getattr(w, "newline", "\n") or "\n", lambda q: QFile.moveToTrash(q)
                p = emotefiles.write_pair(r.path, text, nl, w.emotes, bin=to_bin)
                done.append(r.path)
                if p.action != "nothing" or p.error:
                    es_done.append((r.path, p))
        except Exception as exc:
            self.status.setText(f"Stopped after {len(done)} of {len(plan.rows)}: "
                                f"{type(exc).__name__}: {exc}")
        else:
            es_said = emotefiles.said(es_done)
            self.status.setText(f"Wrote {len(done)} weenie file(s) into {self.folder}"
                                + (f"; {es_said}" if es_said else ""))
        self.written = done
        if done and len(done) == len(plan.rows):
            self._written_key = self._key()
        self.open_button.setEnabled(bool(done))
        if done:
            if self.projects is not None and hasattr(self.projects, "wrote"):
                self.projects.wrote(*done)      # the one door every save goes through
            self.scan_folder()
        return done

    # ---- the window closing: copies shown and not written (core/unsaved.py) --------------
    def _key(self):
        """What the copies shown are made from: the weenie, the folder and every box (the
        body table left out). None with no weenie chosen."""
        if self.source is None:
            return None
        return (self.source_path, self.folder, repr(dataclasses.replace(self.spec(), bodies={})))

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Open a weenie file… (Ctrl+O);
        Write the files (Ctrl+S)."""
        return [(self.open_row, "open"), (self.write_button, "save")]

    def held_wcids(self):
        """The WCIDs of the copies in the table while they are not written: no other panel
        offers them (`Projects.hold`)."""
        if not self.unsaved_work():
            return ()
        return [r.wcid for r in self.plan.rows if r.wcid]

    def unsaved_work(self):
        """The copies in the table, when they have not been written as they now stand."""
        if self.source is None or self.plan is None or not self.plan.rows or self._key() == self._written_key:
            return []
        n = len(self.plan.rows)
        return [f"{n} cop{'ies' if n != 1 else 'y'} of {self.source.name}, not written"
                + (f" (into {self.folder})" if self.folder else " (no folder chosen yet)")]

    def save_unsaved(self):
        """Save all writes the copies as File ▸ Write the files does, asking what it asks (files
        that exist, copies with problems); [what was not written]."""
        if not self.unsaved_work():
            return []
        if not self.folder:
            return [f"{len(self.plan.rows)} copies of {self.source.name} not written: choose the folder "
                    "to write into on the Batch maker"]
        done = self.write()
        if self.plan is not None and len(done) == len(self.plan.rows):
            return []
        return [f"{len(self.plan.rows)} copies of {self.source.name} not written: " + self.status.text()]

    def discard_unsaved(self):
        self._written_key = self._key()

    def open_first(self):
        if not self.written:
            return ""
        said = self.handoff.send_open_file(self.written[0])
        self.status.setText(str(said))
        return said


def build(services):
    return BatchPanel(services)
