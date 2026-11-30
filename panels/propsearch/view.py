"""The Property search panel: which weenies in a folder have a property, and with what.

All the logic is in `core/weenie/propsearch.py` (the question, the fast reader, the
cache, the .csv); this is the window on it.

**Where the work happens.** Reading the folder (`_Worker.scan`) and answering a
question (`_Worker.search`, which also makes the rows to show) both run on a worker
thread, posted to named slots with `QMetaObject.invokeMethod`: a plain call would run
on the thread drawing the window. The folder is read once into compact records the
panel keeps; a question after that is a loop over them (about 0.1s for 20,000 weenies
when it matches few, longer when it matches a property everywhere, and no more than
200,000 rows are kept). The window gets finished rows and shows them through a model
whose `data()` only returns what it holds. A header click sorts the model's own rows
and resets it: a proxy over tens of thousands of rows is a known trap.

**Base ACE's weenies too.** With "Include base ACE weenies" ticked (remembered), the
worker reads the weenie folders of the one base ACE folder (`core.baseace`, set in the
Folders menu's "Base ACE folder"; the panel's own button for it is gone, the author's
call) after the folder chosen, through
the same cache, and puts the two together by WCID (`propsearch.scan_with_base`). The
"From" column, shown second, says where each row's weenie is from: this project, base
ACE, or this project where it replaces base ACE's. With no folder chosen, base ACE alone
is searched. Ticking, unticking or changing the base folder reads again.
With **no base ACE folder that has weenie files**, base ACE's weenies are the built-in
base ACE library's (`core/baselib.py`; `propsearch.scan_library`), read on the worker
and cached under the library's identity, and the status line says so: "Base ACE: the
built-in library (…)". Measured (container, Nov 15, the real library, a process each):
43,916 weenies read 4.2s the first time per library, 0.43-0.48s from the cache after,
against 0.62s for the table shipped before (`core/data/stock weenies.json.gz`), the same
records, all 43,916. That table is read now only when the library is missing ("Base
ACE: the shipped table, built <date>"). A weenie from either has no file, so "Open in
the Weenie panel" says so for it.

**Nothing is changed.** The only thing written is File ▸ "Export results as .csv…", to the file the user
picks. "Open in the Weenie panel" goes through the handoff by the file's path.

Every question the user is asked goes through `ask_folder` and `ask_save`, so a test
can replace them.
"""
import os

from PySide6.QtCore import (QAbstractTableModel, QMetaObject, QModelIndex, QObject, QSize,
                            QStringListModel, Qt, QThread, Signal, Slot)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QCompleter, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QProgressBar, QPushButton, QStyle,
                               QTableView, QToolButton, QVBoxLayout, QWidget)

from core import baseace, pathsay, safewrite, settings
from core import places
from core.fileact import RELOAD, FileRow, offer
from core import rightclick
from core.projects import NO_PROJECT
from core.propmeta import PROPERTY_OWNERS, value_choices
from core.roomy import Flow, loose, narrow
from core.weenie import propsearch as ps
from core.weenie.index import names_said

K = "panel.propsearch."
ROW = QSize(120, 22)
WIDTHS = (70, 160, 200, 90, 70, 170, 110, 170, 260, 170)   # File and From the last two
WIDTHS2 = (110, 170, 110, 170)                       # the four a second test adds
NO_FILE = "Base ACE, no file"                           # the File column for a weenie of the built-in library
FILE, FROM, KEY = 8, 9, 10                           # where a row keeps these


EXPORT = "Export results as .csv\u2026"            # File's row
OPEN_FOLDER, OPEN_PROJECT = "Open folder\u2026", "Open the current project's folders"   # rows of File

class Rows(QAbstractTableModel):
    """The rows of an answer, one per (weenie, property). Each is the ten display
    fields of `propsearch.row_for`, then a key for sorting by the value, then (with a
    second test) the four fields `row_for` adds: `cell` skips the key."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.columns = ps.COLUMNS

    def cell(self, row, column):
        return row[column if column < KEY else column + 1]

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.columns[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            text = str(self.cell(self.rows[index.row()], index.column()))
            if index.column() == FILE and text.startswith(ps.STOCK_PREFIX):
                return NO_FILE            # Base ACE's own weenie from the built-in library: no file (display only)
            return text
        if role == Qt.SizeHintRole:
            return ROW
        return None

    def show(self, rows, columns=ps.COLUMNS):
        self.beginResetModel()
        self.rows = list(rows)
        self.columns = columns
        self.endResetModel()

    def sort(self, column, order=Qt.AscendingOrder):
        """Sort the rows themselves (numbers as numbers), then say they all changed."""
        if column == 6:
            def key(r):
                return r[KEY]
        elif column in (0, 4):
            def key(r):
                return r[column]
        else:
            def key(r):
                return str(self.cell(r, column)).casefold()
        self.beginResetModel()
        self.rows.sort(key=key, reverse=order == Qt.DescendingOrder)
        self.endResetModel()


def sort_key(value):
    """A value as something any two values can be sorted by: numbers, then text."""
    if value is None:
        return (2, 0)
    if isinstance(value, str):
        return (1, value.casefold())
    return (0, float(value))


class _Worker(QObject):
    """Reads folders and answers questions when asked. Touches no widget: results
    cross to the GUI thread as queued signals."""
    progress = Signal(int, int)
    scanned = Signal(object)
    searched = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.folders = []
        self.base_folders = []
        self.use_stock = False              # no base folder: the shipped table
        self.cache_root = None
        self.cancel = False
        self.records = []
        self.origin = None                  # a Scan's `origin`
        self.query = None
        self.query2 = None
        self.lookups = None

    @Slot()
    def scan(self):
        try:
            got = ps.scan_with_base(self.folders, self.base_folders, self.cache_root,
                                    on_progress=lambda d, t: self.progress.emit(d, t),
                                    should_stop=lambda: self.cancel,
                                    use_stock=self.use_stock)
        except Exception as err:            # a folder that vanished mid-read, say
            got = ps.Scan(stopped=True)
            got.unread.append(("", str(err)))
        self.scanned.emit(got)

    @Slot()
    def search(self):
        q, q2 = self.query, self.query2
        result = ps.run(self.records, q) if q2 is None else ps.run(self.records, q, q2=q2)
        rows = []
        for i, hit in enumerate(result.hits):
            row = ps.row_for(q.table, hit, self.lookups, self.origin(hit[0]),
                             result.also[i] if q2 is not None else None, q2.table if q2 is not None else None)
            rows.append(row[:KEY] + (sort_key(hit[2]),) + row[KEY:])
        self.searched.emit(result, rows)


def _pair(label, widget):
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    text = QLabel(label)
    lay.addWidget(text)
    lay.addWidget(widget)
    box.label = text
    return box


def _keep_place(box):
    """A value box that goes (a test that takes none) leaves its room, so Search stays where it was."""
    policy = box.sizePolicy()
    policy.setRetainSizeWhenHidden(True)
    box.setSizePolicy(policy)


def _completing(model, parent):
    comp = QCompleter(model, parent)
    comp.setCaseSensitivity(Qt.CaseInsensitive)
    comp.setFilterMode(Qt.MatchContains)
    return comp


class _Whole(QComboBox):
    """A drop-down that asks for room for its longest line ("Whole number (PropertyInt)" was
    cut to 14 letters) but can be given as little as `narrow` makes it: a row too narrow for
    it wraps and the box is shown cut short, its whole text in the list and the tooltip."""

    def __init__(self, letters):
        super().__init__()
        narrow(self, letters)
        self.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self._least = QComboBox()
        narrow(self._least, letters)

    def minimumSizeHint(self):
        return self._least.minimumSizeHint()


class TestRow:
    """One question's boxes: Look in, Property, the test and its value or two. The panel
    has two (the second optional, joined to the first by "and"); the first's boxes are
    also the panel's own attributes (`panel.prop`, `panel.value`...)."""

    def __init__(self, owner, lead="", flow=None):
        self.owner = owner
        self.bar = None
        if flow is None:                    # a row of its own; else the boxes go into this flow
            self.bar = QWidget()
            flow = Flow(self.bar)
        qf = flow
        if lead:
            self.lead = QLabel(lead)
            qf.addWidget(self.lead)
        self.table = _Whole(14)
        for name, _kind, label in ps.TABLES:
            self.table.addItem(label, name)
        self.table.setToolTip("Which of a weenie's seven property tables to look in")
        qf.addWidget(_pair("Look in", self.table))
        self.prop = QLineEdit()
        self.prop.setMinimumWidth(150)
        self.prop.setPlaceholderText("any property, or a name or number")
        self.prop.setToolTip("A property by ACE's name (case ignored) or by number; "
                             "leave blank for every property of the table")
        self.prop_names = QStringListModel(owner)
        self.prop.setCompleter(_completing(self.prop_names, owner))
        qf.addWidget(_pair("Property", self.prop))
        self.test = narrow(QComboBox(), 12)
        self.test.setToolTip("What to ask of the property")
        qf.addWidget(self.test)
        self.value = QLineEdit()
        self.value.setMinimumWidth(120)
        self.value_names = QStringListModel(owner)
        self.value.setCompleter(_completing(self.value_names, owner))
        self.value_box = _pair("", self.value)
        self.value_box.label.hide()
        qf.addWidget(self.value_box)
        _keep_place(self.value_box)
        self.value2 = QLineEdit()
        self.value2.setMinimumWidth(100)
        self.value2_box = _pair("and", self.value2)
        qf.addWidget(self.value2_box)
        _keep_place(self.value2_box)

    def connect(self, search):
        self.table.currentIndexChanged.connect(lambda _i: self._table_changed())
        self.test.currentIndexChanged.connect(lambda _i: self._test_changed())
        self.prop.textChanged.connect(lambda _t: self._prop_changed())
        self.prop.returnPressed.connect(search)
        self.value.returnPressed.connect(search)
        self.value2.returnPressed.connect(search)

    @property
    def table_name(self):
        return self.table.currentData()

    def _table_changed(self):
        table = self.table_name
        self.prop_names.setStringList([name for _n, name in ps.properties(table)])
        keep = self.test.currentData()
        self.test.blockSignals(True)
        self.test.clear()
        for test, label in ps.tests_for(table):
            self.test.addItem(label, test)
        i = self.test.findData(keep)
        self.test.setCurrentIndex(i if i >= 0 else 0)
        self.test.blockSignals(False)
        self._test_changed()
        self._prop_changed()

    def _test_changed(self):
        takes = ps.TAKES.get(self.test.currentData(), 1)
        self.value_box.setVisible(takes >= 1)
        self.value2_box.setVisible(takes == 2)

    def _prop_changed(self):
        """Offer ACE's names for the property's value when it has any."""
        names = []
        try:
            number = ps.find_property(self.table_name, self.prop.text())
        except ps.QueryError:
            number = None
        if number is not None:
            for _v, label in value_choices(PROPERTY_OWNERS[self.table_name], number):
                names.append(label.split(None, 1)[1] if "  " in label else label)
        self.value_names.setStringList(names)
        self.value.setPlaceholderText("a name from the list" if names else "")

    def make_query(self, types):
        return ps.make_query(self.table_name, self.prop.text(), self.test.currentData(),
                             self.value.text(), self.value2.text(), types)

    def typed(self):
        """What is typed in its boxes."""
        return {"prop": self.prop.text(), "value": self.value.text(), "value2": self.value2.text()}

    def put_back(self, typed):
        """Type again into a box that was emptied since `typed()`; one with something in it
        (typed since) is left alone."""
        for name, text in typed.items():
            box = getattr(self, name)
            if text and not box.text():
                box.setText(text)


class PropertySearchPanel(QWidget):
    def __init__(self, services):
        super().__init__()
        self.handoff = services.get("handoff")
        self.projects = services.get("projects")
        self.lookups = services.get("lookups")
        self.baseace = services.get("baseace")
        self.scan = ps.Scan()               # the reading in hand
        self.records = []
        self.folders = []
        self.types = set()
        self.said = ""
        self.shown = None                   # the Result on screen
        self._thread = self._worker = None
        self._busy = ""                     # "read", "search" or ""
        self._again = False                 # the Base ACE tick changed with rows shown: search again after reading
        self._kept = None                   # the boxes' text when a reading began
        self._whose = ""                    # "<project>'s" when the folders read are the current project's

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        bar = QWidget()
        flow = Flow(bar)
        self.buttons = {}
        # Open folder…, the current project's folders and Reload from disk are rows of File
        for key, label, tip, slot in (
                ("folder", OPEN_FOLDER, "Read every weenie .sql under a folder", self.choose_folder),
                ("again", RELOAD, "Read the same folders again", self.read_again),
                ("project", OPEN_PROJECT, "Read every folder of the current project (the Project menu's)",
                 self.read_project)):
            self.buttons[key] = FileRow(label, self, slot, tip=tip, section="open")
        b = QPushButton("Stop reading")
        b.setToolTip("Stop reading the folder; what was read stays searchable")
        b.clicked.connect(lambda _=False: self.stop_reading())
        flow.addWidget(b)
        self.buttons["stop"] = b
        self.with_base = QCheckBox("Include Base ACE weenies")
        self.with_base.setToolTip(
            "Also search ACE's own weenies: from the Base ACE folder when it has weenie files, "
            "else from the table shipped with the program. Each row says where "
            "its weenie is from; a weenie your folder has too is shown once, as yours.")
        self.with_base.setChecked(settings.load_value(K + "base", False, bool))
        flow.addWidget(self.with_base)
        if self.baseace is not None:
            self.baseace.listen(self._base_changed)
        else:
            self.with_base.setEnabled(False)
        outer.addWidget(bar)

        self.status = QLabel("Choose a folder of weenies, then ask which have a property.")
        self.status.setWordWrap(True)
        loose(self.status)
        self.status.setFixedHeight(40)
        outer.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.hide()
        outer.addWidget(self.progress)

        # the question, and an optional second one joined to it by "and"
        qbar = QWidget()
        qf = Flow(qbar)
        self.row1 = TestRow(self, flow=qf)
        self.row2 = TestRow(self, "and")
        self.row2.bar.hide()
        self.table, self.prop, self.test = self.row1.table, self.row1.prop, self.row1.test
        self.value, self.value2 = self.row1.value, self.row1.value2
        self.value_box, self.value2_box = self.row1.value_box, self.row1.value2_box
        self.prop_names, self.value_names = self.row1.prop_names, self.row1.value_names
        self.type_button = QToolButton()
        self.type_button.setText("Types: all")
        self.type_menu = QMenu(self.type_button)
        self.type_button.setMenu(self.type_menu)
        self.type_button.setPopupMode(QToolButton.InstantPopup)
        self.type_button.setToolTip("Only weenies of these types (the type on the weenie's own "
                                    "row); none ticked means every type")
        self.type_actions = {}
        clear = self.type_menu.addAction("All types")
        clear.triggered.connect(lambda _=False: self.set_types(()))
        self.type_menu.addSeparator()
        for number, name in ps.type_names():
            act = self.type_menu.addAction(name)
            act.setCheckable(True)
            act.toggled.connect(lambda _on: self._type_toggled())
            self.type_actions[number] = act
        qf.addWidget(self.type_button)
        go = QPushButton("Search")
        go.setDefault(True)
        go.setToolTip("Ask the question of the weenies read")
        go.clicked.connect(lambda _=False: self.search())
        qf.addWidget(go)
        self.buttons["search"] = go
        self.and_box = QCheckBox("And a second test")
        self.and_box.setToolTip("Also ask a second question of each weenie, joined by \"and\": a "
                                "weenie is listed only if it passes both. The rows are the first "
                                "question's, with what the second found beside them")
        self.and_box.toggled.connect(lambda on: self.row2.bar.setVisible(bool(on)))
        qf.addWidget(self.and_box)
        outer.addWidget(qbar)
        outer.addWidget(self.row2.bar)

        self.count = QLabel("")
        self.count.setWordWrap(True)
        self.count.setFixedHeight(34)
        outer.addWidget(self.count)

        self.model = Rows(self)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.view.verticalHeader().hide()
        self.view.verticalHeader().setDefaultSectionSize(ROW.height())
        self.view.horizontalHeader().setStretchLastSection(True)
        for i, w in enumerate(WIDTHS):
            self.view.setColumnWidth(i, w)
        self._fit_headers()
        self.view.setWordWrap(False)
        self.view.setTextElideMode(Qt.ElideRight)
        self.view.setSortingEnabled(True)
        self.view.horizontalHeader().setSortIndicatorShown(False)
        self.view.horizontalHeader().moveSection(FROM, 1)     # From, seen beside the WCID
        self.view.doubleClicked.connect(lambda _i: self.open_in_weenie_panel())
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._enable())
        outer.addWidget(self.view, 1)

        obar = QWidget()
        of = Flow(obar)
        for key, label, tip, slot in (
                ("open", "Open in the Weenie panel", "Open the picked weenie's file in the Weenie panel",
                 self.open_in_weenie_panel),):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            of.addWidget(b)
            self.buttons[key] = b
        outer.addWidget(obar)
        # the export is a row of File, its main one; Ctrl+S runs it
        self.buttons["export"] = FileRow(EXPORT, self, self.export_csv,
                                         tip="Save the rows shown, in the order shown, as a .csv file")
        offer(services, "propsearch", self.file_rows)
        # a right click on a result: Open in the Weenie panel; anywhere in the table, File's
        # Export results as .csv… (core/rightclick.py)
        rightclick.attach(self.view, lambda hit: ([self.buttons["open"], None] if hit is not None else [])
                          + rightclick.from_rows(self.file_rows, self.buttons["export"]))

        self.row1.connect(self.search)
        self.row2.connect(self.search)
        self.row2._table_changed()

        self._restore()
        self._enable()
        self.with_base.toggled.connect(self._with_base_toggled)
        last = settings.load_value(K + "folders", [])
        if isinstance(last, str):
            last = [last]
        last = [f for f in (last or []) if f and os.path.isdir(f)]
        if last or self.uses_base():
            self.read(last)

    # ---- the questions put to the user ----------------------------------------
    def ask_folder(self, title, start=""):
        path = QFileDialog.getExistingDirectory(self, title, start)
        return path or None

    def ask_save(self, title, start=""):
        path, _ = QFileDialog.getSaveFileName(self, title, start, "Comma-separated values (*.csv)")
        return path or None

    def say(self, text):
        self.said = text
        self.status.setText(text)
        self.status.setToolTip(text)        # a long word is cut at the edge (`loose`)

    # ---- the query row ---------------------------------------------------------
    @property
    def table_name(self):
        return self.row1.table_name

    def _type_toggled(self):
        self.types = {n for n, a in self.type_actions.items() if a.isChecked()}
        shown = sorted(ps.type_name(n) for n in self.types)
        if not shown:
            self.type_button.setText("Types: all")
        else:
            self.type_button.setText("Types: " + (", ".join(shown) if len(shown) <= 2
                                                  else f"{len(shown)} picked"))
        self._size_type_button()

    def _size_type_button(self):
        """The Types button as wide as its text, the menu arrow and the frame: Windows' font
        left the arrow clipped at "Types: all"."""
        b = self.type_button
        st = b.style()
        need = (b.fontMetrics().horizontalAdvance(b.text())
                + st.pixelMetric(QStyle.PM_MenuButtonIndicator, None, b)
                + 2 * st.pixelMetric(QStyle.PM_ButtonMargin, None, b) + 8)
        b.setMinimumWidth(max(need, b.sizeHint().width()))
        b.updateGeometry()

    def set_types(self, numbers):
        for n, act in self.type_actions.items():
            act.blockSignals(True)
            act.setChecked(n in numbers)
            act.blockSignals(False)
        self._type_toggled()

    def _restore(self):
        i = self.table.findData(settings.load_value(K + "table", ps.TABLE_NAMES[0]))
        self.table.setCurrentIndex(max(i, 0))
        self.row1._table_changed()
        self.prop.setText(settings.load_value(K + "prop", "") or "")
        i = self.test.findData(settings.load_value(K + "test", ps.HAS))
        self.test.setCurrentIndex(max(i, 0))
        self.value.setText(settings.load_value(K + "value", "") or "")
        self.value2.setText(settings.load_value(K + "value2", "") or "")
        want = str(settings.load_value(K + "types", "") or "")
        self.set_types({int(p) for p in want.split(",") if p.strip().isdigit()})

    def _remember(self):
        settings.save_value(K + "table", self.table_name)
        settings.save_value(K + "prop", self.prop.text())
        settings.save_value(K + "test", self.test.currentData())
        settings.save_value(K + "value", self.value.text())
        settings.save_value(K + "value2", self.value2.text())
        settings.save_value(K + "types", ",".join(str(n) for n in sorted(self.types)))

    def make_query(self):
        return self.row1.make_query(self.types)

    def make_query2(self):
        """The second question when it is ticked on, else None; a fault in it is said
        as the second test's."""
        if not self.and_box.isChecked():
            return None
        try:
            return self.row2.make_query(())     # the types are the first's: `run` reads them from it alone
        except ps.QueryError as err:
            raise ps.QueryError(f"Second test: {err}") from None

    def boxes(self):
        """What is typed in every box of both rows."""
        return (self.row1.typed(), self.row2.typed())

    def put_boxes_back(self, kept):
        """A box that was filled when `kept` was taken and is empty now is filled again."""
        self.row1.put_back(kept[0])
        self.row2.put_back(kept[1])

    # ---- reading ---------------------------------------------------------------
    def choose_folder(self):
        start = self.folders[0] if self.folders else ""
        folder = self.ask_folder("Folder of weenies to search", start)
        if folder:
            self.read([folder])

    def read_again(self):
        if not self.folders and not self.uses_base():
            return self.say("Choose a folder first.")
        self.read(self.folders)

    def base_folders(self):
        """Base ACE's weenie folders, when they are to be searched too: [] when base
        ACE is the built-in library (`core.baseace.sources` decides)."""
        if self.baseace is None or not self.with_base.isChecked():
            return []
        return [f for f in self.baseace.sources(baseace.WEENIES) if f != baseace.LIBRARY]

    def uses_base(self):
        """Base ACE's weenies are wanted: ticked, from the folder when it has weenie
        files, else from the built-in library (or, with that missing, the table
        shipped with the program)."""
        return self.baseace is not None and self.with_base.isChecked()

    def _with_base_toggled(self, on):
        settings.save_value(K + "base", bool(on))
        # rows on screen when the tick changes: ask the same question again once the reading is done
        self._again = self.shown is not None and not self._busy
        self._base_changed()
        if self._busy != "read":
            self._again = False

    def _base_changed(self):
        """The checkbox or the base ACE folder changed: what is read is no longer
        what was asked for, so it is read again."""
        if not self.with_base.isChecked() and not self.scan.base and not self.reading:
            return                              # nothing of base ACE's is in hand or wanted
        if self._busy:
            return self.say("Still working: File \u25b8 Reload from disk (F5) when it is done, for the "
                            "change to Base ACE's weenies to show.")
        if self.folders or self.uses_base():
            self.read(self.folders)
        else:
            self._scanned(ps.Scan())

    def read_project(self):
        """Read every folder of the current project, the Project menu's."""
        name = self.projects.current() if self.projects is not None else None
        if not name:
            return self.say(NO_PROJECT + " to read its folders.")
        folders = list(self.projects.registry.get(name).folders)
        if not folders:
            return self.say(f"The project \"{name}\" has no folders yet.")
        self.read(folders)

    def _project_of(self, folders):
        """"ScratchTest's" when these are the folders of the current project (what Read project
        reads), else "": the status line then names the project rather than "your folder"."""
        name = self.projects.current() if self.projects is not None else None
        if not name:
            return ""
        try:
            mine = list(self.projects.registry.get(name).folders)
        except (KeyError, AttributeError):
            return ""
        return f"{name}'s" if mine and mine == list(folders) else ""

    def _ensure_worker(self):
        if self._thread is not None:
            return
        self._worker = _Worker()
        self._worker.cache_root = settings.cache_dir()
        self._thread = QThread(self)
        self._worker.moveToThread(self._thread)
        self._worker.progress.connect(self._progress)
        self._worker.scanned.connect(self._scanned)
        self._worker.searched.connect(self._searched)
        self._thread.start()
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

    def read(self, folders):
        """Read the folders on the worker thread; the weenies are searchable when it is done."""
        if self._busy:
            return self.say("Still working; wait for it to finish.")
        self.folders = list(folders)
        self._whose = self._project_of(self.folders)
        settings.save_value(K + "folders", self.folders)
        self._ensure_worker()
        self._busy = "read"
        self._kept = self.boxes()           # what is typed stays typed through the reading
        self.records = []                   # the old reading is not kept beside the new one
        self.shown = None
        self.model.show([])
        self._worker.folders = list(folders)
        self._worker.base_folders = self.base_folders()
        self._worker.use_stock = self.uses_base() and not self._worker.base_folders
        self._worker.cancel = False
        self.say("Reading " + ", ".join(list(folders)
                                       + ["Base ACE's weenies"] * bool(self._worker.base_folders
                                                                   or self._worker.use_stock))
                 + "…")
        self.progress.setRange(0, 0)
        self.progress.show()
        self._enable()
        QMetaObject.invokeMethod(self._worker, "scan", Qt.QueuedConnection)

    @property
    def reading(self):
        return self._busy == "read"

    @property
    def busy(self):
        return bool(self._busy)

    def _fit_headers(self):
        """No column narrower than its own heading ("Property number" was cut): the width
        set for it, or what the heading needs with the sort arrow's room, the wider."""
        head = self.view.horizontalHeader()
        fm = head.fontMetrics()
        for i in range(self.model.columnCount()):
            need = fm.horizontalAdvance(str(self.model.columns[i])) + 30
            if self.view.columnWidth(i) < need:
                self.view.setColumnWidth(i, need)

    def _progress(self, done, total):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(done)

    def _scanned(self, scan):
        kept = self._kept if self._kept is not None else self.boxes()
        self._kept = None
        self._busy = ""
        self.progress.hide()
        self.scan = scan
        self.records = scan.records
        self.shown = None
        self.model.show([])
        # Base ACE's weenies from the built-in library are not files: count them as weenies
        from_library = bool(scan.base) and str(scan.base_source).startswith("the built-in library")
        if from_library:
            where = f"{self._whose} folders" if self._whose else "your folder"
            text = (f"Read {len(scan.records):,} weenies: {len(scan.records) - scan.base:,} "
                    f"from {where}, {scan.base:,} from the built-in library")
        else:
            text = f"Read {len(scan.records):,} weenies from {scan.files:,} .sql files"
        if scan.cached:
            text += f" ({scan.cached:,} from last time's reading)"
        text += "."
        if from_library:
            if scan.replaced:
                text += (f" {len(scan.replaced):,} more of Base ACE's are left out, "
                         "replaced by a file of yours.")
        elif scan.base or scan.replaced:
            text += f" {scan.base:,} of them are Base ACE's"
            if scan.replaced:
                text += (f"; {len(scan.replaced):,} more of Base ACE's are left out, "
                         "replaced by a file of yours")
            text += "."
        if scan.base_source == "folder":
            text += " Base ACE: the folder set."
        elif scan.base_source.startswith("the built-in library"):
            text += f" Base ACE: {scan.base_source}."
        elif scan.base_source:
            text += (f" Base ACE: the {scan.base_source}; to read a folder of it, "
                     + places.hint(places.BASEACE) + ".")
        if scan.unread:
            text += f" {len(scan.unread):,} file(s) could not be read{names_said(scan.unread)}."
        if scan.stopped:
            text += " Reading was stopped part-way."
        self.say(text)
        self.count.setText("")
        self.put_boxes_back(kept)
        self._enable()
        if self._again:
            self._again = False
            if self.records:
                self.search()

    def stop_reading(self):
        if self._worker is not None and self._busy == "read":
            self._worker.cancel = True

    def stop(self):
        """End the worker. Safe to call again."""
        if self._worker is not None:
            self._worker.cancel = True
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(5000)
            self._thread = None

    # ---- asking ----------------------------------------------------------------
    def search(self):
        """Ask the question; the rows arrive from the worker."""
        if self._busy:
            return self.say("Still working; wait for it to finish.")
        if not self.records:
            return self.say("Read a folder of weenies first.")
        try:
            q = self.make_query()
            q2 = self.make_query2()
        except ps.QueryError as err:
            return self.say(str(err))
        self._remember()
        self._busy = "search"
        self._worker.records = self.records
        self._worker.origin = self.scan.origin
        self._worker.query = q
        self._worker.query2 = q2
        self._worker.lookups = self.lookups
        self.say("Searching…")
        self._enable()
        QMetaObject.invokeMethod(self._worker, "search", Qt.QueuedConnection)

    def _searched(self, result, rows):
        self._busy = ""
        self.shown = result
        self.model.show(rows, ps.COLUMNS2 if self._worker.query2 is not None else ps.COLUMNS)
        for i, w in enumerate(WIDTHS2[:self.model.columnCount() - len(WIDTHS)]):
            self.view.setColumnWidth(len(WIDTHS) + i, w)
        self._fit_headers()
        self.view.horizontalHeader().setSortIndicatorShown(False)
        text = f"{result.weenies:,} weenies of {len(self.records):,} read"
        if result.looked != len(self.records):
            text += f" ({result.looked:,} of the types asked for)"
        text += f"; {len(rows):,} row(s)."
        if result.truncated:
            text += f" Only the first {len(rows):,} rows are kept: ask something narrower."
        self.count.setText(text)
        self.say("Done." if rows else "No weenie matched.")
        self._enable()

    # ---- using a row -----------------------------------------------------------
    def selected_row(self):
        rows = self.view.selectionModel().selectedRows()
        return self.model.rows[rows[0].row()] if rows else None

    def _enable(self):
        busy = bool(self._busy)
        self.buttons["search"].setEnabled(not busy)
        self.buttons["again"].setEnabled(not busy and bool(self.folders or self.uses_base()))
        self.buttons["folder"].setEnabled(not busy)
        self.buttons["stop"].setEnabled(self._busy == "read")
        self.buttons["project"].setEnabled(not busy and self.projects is not None)
        self.buttons["open"].setEnabled(not busy and self.selected_row() is not None
                                        and self.handoff is not None)
        self.buttons["export"].setEnabled(not busy and bool(self.model.rows))

    def open_in_weenie_panel(self):
        row = self.selected_row()
        if row is None:
            return self.say("Pick a row first.")
        if self.handoff is None:
            return self.say("The Weenie panel cannot be reached from here.")
        if row[FILE].startswith(ps.STOCK_PREFIX):
            # Base ACE's own, read from the built-in library: no file, so the Weenie panel is
            # asked for it by number and opens it read-only; what it says (a refusal too) is shown
            return self.say(self.handoff.send_open_weenie(int(row[FILE][len(ps.STOCK_PREFIX):])))
        self.say(self.handoff.send_open_file(row[FILE]))

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Open folder… (Ctrl+O), Open the
        current project's folders and Reload from disk (F5); Export results as .csv…
        (Ctrl+S); greyed, each says why."""
        b = self.buttons["export"]
        b.setToolTip("Save the rows shown, in the order shown, as a .csv file" if b.isEnabled()
                     else "Nothing to export: search first, and wait for a read to finish")
        busy = "Still working: wait for it, or Stop reading"
        self.buttons["folder"].setToolTip("Read every weenie .sql under a folder" if not self._busy else busy)
        self.buttons["again"].setToolTip("Read the same folders again" if self.buttons["again"].isEnabled()
                                         else busy if self._busy else "Open a folder first")
        self.buttons["project"].setToolTip("Read every folder of the current project (the Project menu's)"
                                           if not self._busy else busy)
        return [(self.buttons["folder"], "open"), self.buttons["project"], (self.buttons["again"], "reload"),
                (b, "save")]

    def export_csv(self):
        if not self.model.rows:
            return self.say("There is nothing to export: search first.")
        start = os.path.join(self.folders[0], "property search.csv") if self.folders else "property search.csv"
        path = self.ask_save("Save the rows as", start)
        if not path:
            return
        try:
            ps.write_csv(path, [r[:KEY] + r[KEY + 1:] for r in self.model.rows], self.model.columns)
        except OSError as err:
            return self.say(safewrite.why(err, path))
        self.say(f"Wrote {len(self.model.rows):,} row(s) to {pathsay.said(path)}.")


def build(services):
    return PropertySearchPanel(services)
