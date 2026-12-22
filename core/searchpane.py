"""The Search pane: what the left pane shows while the icon bar's Search button is lit (step 13 of the
window's rebuild, his "go" of Dec 4 and Dec 5).

The shell makes it the first time Search is shown (or Tools ▸ Property search is used) and keeps it
(`shell/frameleft.py`, `_search_pane`), under the heading SEARCH with the pane's own pushpin, » and ×, and no
+ New or More. It holds two searches under two headings, one shown at a time (`SearchPane.show_search`):

- **By name or WCID** (`NameSearch`): one box and the results in the pane itself, weenies only: the
  current project's first, then Base ACE's under their own heading (with "No project", Base ACE's
  alone). Matching is `core/search.py`'s (`Haystack`): every word typed, letters and digits only, so a
  number matches the WCID. **Where the work happens**: the project's weenies are the project scans
  already in hand (`Projects.scans`, the ones the Explorer lists), a few hundred to a few thousand
  labels matched on the window's thread; Base ACE's 44,000 are matched on a short thread of the pane's
  (`_run`), which reads the base library's list once (`baselib.Library.list`), keeps its `Haystack`, and
  ends when no keystroke is waiting: the window's thread never walks them. A keystroke made while the
  thread is busy replaces the one waiting, and an answer to an older keystroke is dropped (`gen`).
  A double click opens a weenie as a tab: the project's by its file (`open_path`, given by the shell:
  its ordinary tab), Base ACE's read-only from the Library (`core.handoff.send_open_library`).
- **By property** (`PropertySearch`): what was the Property search panel, moved here whole (the
  question's boxes, the reader, the worker), searching the current project's folders, or Base ACE alone
  with "No project" (its folder chooser went with the panel). Its results are not in the pane: they
  are `Results`, a widget the shell gives the bottom dock under the heading "Search results" once a
  search has run (`results_shown`), until the next search replaces them or Close takes them away
  (`results_closed`). A double click on a row opens that weenie as a tab as By name or WCID does, and
  the results stay.

**Where the property search's work happens.** Reading the folders (`_Worker.scan`) and answering a
question (`_Worker.search`, which also makes the rows to show, in property-number order) both run on
a worker thread, posted to named slots with `QMetaObject.invokeMethod`: a plain call would run on the
thread drawing the window. The folders are read once into compact records the pane keeps; a question
after that is a loop over them (about 0.1s for 20,000 weenies when it matches few, longer when it
matches a property everywhere, and no more than 200,000 rows are kept). The window gets finished rows
and shows them through a model whose `data()` only returns what it holds. A header click sorts the
model's own rows and resets it: a proxy over tens of thousands of rows is a known trap. Nothing is read
until By property is first shown (`start`); a change of the current project reads again, and a save into
the project's folders (`Projects.watch_scans`) has the next Search read again first. Each file is
opened, read whole and closed at once (`propsearch.scan_file`; the cache's files likewise), so no file of
his is held open while he saves it.

**Base ACE's weenies too.** With "Include Base ACE weenies" ticked (remembered), the worker reads the
weenie folders of the one base ACE folder (`core.baseace`) after the project's, through the same cache,
and puts the two together by WCID (`propsearch.scan_with_base`). The "From" column, shown second, says
where each row's weenie is from. With no base ACE folder that has weenie files, base ACE's weenies are
the built-in base ACE library's (`core/baselib.py`; `propsearch.scan_library`), read on the worker and
cached under the library's identity.

**Nothing is changed.** The only thing written is the results' "Export results as .csv…", to the file
the user picks (`ask_save`, which a test replaces).

the words of the project's line, of the name search's hint and headings; the Types
button kept, under the second test; Close on the results; By name or WCID shown first, which one is
shown not remembered; 300 rows at most in each group of the name search.
"""
import os
import threading

from PySide6.QtCore import (QAbstractTableModel, QMetaObject, QModelIndex, QObject, QSize,
                            QStringListModel, Qt, QThread, Signal, Slot)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QCompleter,
                               QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QProgressBar, QPushButton,
                               QStackedWidget, QStyle, QTableView, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .counting import counted
from core import baseace, pathsay, safewrite, settings
from core import gcwindow
from core import librarytree as LT
from core import places
from core import projects as pj
from core import rightclick
from core import search as S
from core.projects import NO_PROJECT
from core.propmeta import PROPERTY_OWNERS, value_choices
from core.roomy import Flow, loose, narrow
from core.weenie import propsearch as ps
from core.weenie.index import names_said

HEADING = "SEARCH"                     # the pane's heading, as the Library's is "LIBRARY"
BY_NAME, BY_PROPERTY = "By name or WCID", "By property"
SEARCHES = (BY_NAME, BY_PROPERTY)
SEARCH_TIPS = {
    BY_NAME: "Find a weenie by its name or WCID: the current project's, then Base ACE's",
    BY_PROPERTY: "Find the weenies that have, or lack, a property, or whose value for it is a given "
                 "number, name or text",
}
K = "panel.propsearch."                # the settings it had as a panel: the boxes he filled come back
ROW = QSize(120, 22)
WIDTHS = (70, 160, 200, 90, 70, 170, 110, 170, 260, 170)   # File and From the last two
WIDTHS2 = (110, 170, 110, 170)                       # the four a second test adds
NO_FILE = "Base ACE, no file"                           # the File column for a weenie of the built-in library
FILE, FROM, KEY = 8, 9, 10                           # where a row keeps these
PROP_COLUMN = 4                                      # "Property number": the order results come in

EXPORT = "Export results as .csv…"
CLOSE = "Close"
CLOSE_TIP = "Close the search results: the bottom dock's Search results heading goes until the next search"
SEARCHES_PROJECT = "Searches {name}'s weenies"
SEARCHES_BASE = NO_PROJECT + ": searches Base ACE's weenies alone"
NO_OPENER = "Nothing here opens weenie tabs"
NO_LIBRARY = "Nothing here opens Base ACE's weenies"
# By name or WCID
NAME_HINT = "a WCID, or words of a name"
NAME_TIP = "Every word typed is looked for, letters and digits only; a number finds the WCID"
TYPE_SOMETHING = "Type a WCID or words of a name."
NOTHING_FOUND = "No weenie matched."
PROJECT_GROUP = "{name}'s weenies ({n})"
BASE_GROUP = "Base ACE ({n})"
MORE_GROUP = "{group}: the first {limit} shown"
BASE_SEARCHING = "Base ACE: searching…"
LIMIT = S.LIMIT                         # rows at most in each group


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
        rows.sort(key=lambda r: (r[PROP_COLUMN], r[0]))      # property-number order, then WCID (his)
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


class Results(QWidget):
    """A property search's results, as the bottom dock shows them under "Search results": the count,
    the table (sortable; property-number order as it arrives) and its Export results as .csv… and
    Close. The pane owns it; the shell only gives it to the dock."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.count = QLabel("")
        self.count.setWordWrap(True)
        loose(self.count)
        lay.addWidget(self.count)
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
        self.view.setWordWrap(False)
        self.view.setTextElideMode(Qt.ElideRight)
        self.view.setSortingEnabled(True)
        self.view.horizontalHeader().setSortIndicatorShown(False)
        self.view.horizontalHeader().moveSection(FROM, 1)     # From, seen beside the WCID
        lay.addWidget(self.view, 1)
        bar = QWidget()
        bf = QHBoxLayout(bar)
        bf.setContentsMargins(0, 0, 0, 0)
        self.export = QPushButton(EXPORT)
        self.export.setToolTip("Save the rows shown, in the order shown, as a .csv file")
        bf.addWidget(self.export)
        bf.addStretch(1)
        self.close_button = QPushButton(CLOSE)
        self.close_button.setToolTip(CLOSE_TIP)
        bf.addWidget(self.close_button)
        lay.addWidget(bar)


class PropertySearch(QWidget):
    """By property: today's Property search, in the pane (module docstring)."""
    results_shown = Signal()            # a search has put its rows in `results`: the dock shows them
    results_closed = Signal()           # Close pressed on the results

    def __init__(self, services):
        super().__init__()
        self.handoff = services.get("handoff")
        self.projects = services.get("projects")
        self.lookups = services.get("lookups")
        self.baseace = services.get("baseace")
        self.open_path = None               # the shell's: a weenie file's path -> what it did (its tab)
        self.scan = ps.Scan()               # the reading in hand
        self.records = []
        self.folders = []
        self.types = set()
        self.said = ""
        self.shown = None                   # the Result on screen
        self.started = False                # the project read once By property was first shown
        self.ended = False                  # stopped: the window is closing
        self._thread = self._worker = None
        self._busy = ""                     # "read", "search" or ""
        self._again = False                 # read again before searching: search once the reading is done
        self._stale = False                 # the project's files or the project changed since the reading
        self._base_alone = False            # "No project": Base ACE's weenies alone
        self._kept = None                   # the boxes' text when a reading began
        self._whose = ""                    # "<project>'s" when the folders read are the current project's

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(4)

        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        self.project_line = QLabel()
        self.project_line.setWordWrap(True)
        loose(self.project_line)
        tl.addWidget(self.project_line, 1)
        self.buttons = {}
        b = QPushButton("Stop reading")
        b.setToolTip("Stop reading the folder; what was read stays searchable")
        b.clicked.connect(lambda _=False: self.stop_reading())
        b.hide()
        tl.addWidget(b)
        self.buttons["stop"] = b
        outer.addWidget(top)
        self.progress = QProgressBar()
        self.progress.hide()
        outer.addWidget(self.progress)

        # the question, and an optional second one joined to it by "and", stacked
        q1 = QWidget()
        q1l = QVBoxLayout(q1)
        q1l.setContentsMargins(0, 0, 0, 0)
        q1l.setSpacing(2)
        self.row1 = TestRow(self, flow=q1l)
        outer.addWidget(q1)
        self.and_box = QCheckBox("And a second test")
        self.and_box.setToolTip("Also ask a second question of each weenie, joined by \"and\": a "
                                "weenie is listed only if it passes both. The rows are the first "
                                "question's, with what the second found beside them")
        outer.addWidget(self.and_box)
        q2 = QWidget()
        q2l = QVBoxLayout(q2)
        q2l.setContentsMargins(0, 0, 0, 0)
        q2l.setSpacing(2)
        self.row2 = TestRow(self, "and", flow=q2l)
        self.row2.bar = q2
        self.row2.bar.hide()
        self.and_box.toggled.connect(lambda on: self.row2.bar.setVisible(bool(on)))
        outer.addWidget(q2)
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
        outer.addWidget(self.type_button, 0, Qt.AlignLeft)
        go = QPushButton("Search")
        go.setDefault(True)
        go.setToolTip("Ask the question of the weenies read")
        go.clicked.connect(lambda _=False: self.search())
        outer.addWidget(go)
        self.buttons["search"] = go
        self.with_base = QCheckBox("Include Base ACE weenies")
        self.with_base.setToolTip(
            "Also search ACE's own weenies: from the Base ACE folder when it has weenie files, "
            "else from the table shipped with the program. Each row says where "
            "its weenie is from; a weenie your folder has too is shown once, as yours.")
        self.with_base.setChecked(settings.load_value(K + "base", False, bool))
        outer.addWidget(self.with_base)
        if self.baseace is not None:
            self.baseace.listen(self._base_changed)
        else:
            self.with_base.setEnabled(False)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        loose(self.status)
        outer.addWidget(self.status)
        outer.addStretch(1)

        # the results: the bottom dock shows them (the shell), the pane keeps them
        self.results = Results(self)
        self.model, self.view, self.count = self.results.model, self.results.view, self.results.count
        self._fit_headers()
        self.view.doubleClicked.connect(lambda _i: self.open_row())
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._enable())
        self.buttons["export"] = self.results.export
        self.results.export.clicked.connect(lambda _=False: self.export_csv())
        self.results.close_button.clicked.connect(lambda _=False: self.close_results())
        # a right click anywhere in the table: Export results as .csv… (core/rightclick.py)
        rightclick.attach(self.view, lambda hit: [self.buttons["export"]])

        self.row1.connect(self.search)
        self.row2.connect(self.search)
        self.row2._table_changed()

        self._restore()
        self._enable()
        self.with_base.toggled.connect(self._with_base_toggled)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            self.projects.watch_scans(self._scan_kept)
        self._say_project()

    # ---- the questions put to the user ----------------------------------------
    def ask_save(self, title, start=""):
        path, _ = QFileDialog.getSaveFileName(self, title, start, "Comma-separated values (*.csv)")
        return path or None

    def say(self, text):
        self.said = text
        self.status.setText(text)
        self.status.setToolTip(text)        # a long word is cut at the edge (`loose`)
        return text

    # ---- the project searched ----------------------------------------------------
    def current(self):
        return self.projects.current() if self.projects is not None else None

    def _say_project(self):
        name = self.current()
        self.project_line.setText(SEARCHES_PROJECT.format(name=name) if name else SEARCHES_BASE)

    def start(self):
        """By property shown for the first time: the current project read (or Base ACE alone)."""
        if self.started:
            return False
        self.started = True
        self.read_project()
        return True

    def _project_changed(self, _what):
        self._say_project()
        if not self.started or self.ended:
            return
        if self._busy:
            self._stale = True
        else:
            self.read_project()

    def _scan_kept(self, scan):
        """A folder of the current project read again (a save, a Rescan): the next Search reads first."""
        name = self.current()
        if not self.started or not name:
            return
        try:
            mine = self.projects.registry.get(name).folders
        except (KeyError, AttributeError):
            return
        if any(pj.norm(f) == pj.norm(scan.folder) for f in mine):
            self._stale = True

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
    def base_folders(self):
        """Base ACE's weenie folders, when they are to be searched too: [] when base
        ACE is the built-in library (`core.baseace.sources` decides)."""
        if not self.uses_base():
            return []
        return [f for f in self.baseace.sources(baseace.WEENIES) if f != baseace.LIBRARY]

    def uses_base(self):
        """Base ACE's weenies are wanted: ticked, or "No project" (Base ACE alone); from the folder
        when it has weenie files, else from the built-in library (or, with that missing, the table
        shipped with the program)."""
        return self.baseace is not None and (self.with_base.isChecked() or self._base_alone)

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
        if self.ended or (not self.uses_base() and not self.scan.base and not self.reading):
            return                              # nothing of base ACE's is in hand or wanted
        if self._busy:
            return self.say("Still working: search again when it is done, for the "
                            "change to Base ACE's weenies to show.")
        if self.folders or self.uses_base():
            self.read(self.folders, self._base_alone)
        else:
            self._scanned(ps.Scan())

    def read_project(self):
        """Read every folder of the current project; with "No project", Base ACE's weenies alone."""
        self._stale = False
        name = self.current()
        if not name:
            if self.baseace is None:
                return self.say(NO_PROJECT + ": there is nothing to search.")
            return self.read([], base_alone=True)
        folders = list(self.projects.registry.get(name).folders)
        if not folders:
            return self.say(f"The project \"{name}\" has no folders yet.")
        self.read(folders)

    def _project_of(self, folders):
        """"ScratchTest's" when these are the folders of the current project, else "": the status
        line then names the project rather than "your folder"."""
        name = self.current()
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
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._thread = QThread(self)
        self._worker.moveToThread(self._thread)
        self._worker.progress.connect(self._progress)
        self._worker.scanned.connect(self._scanned)
        self._worker.searched.connect(self._searched)
        self._thread.start()
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

    def read(self, folders, base_alone=False):
        """Read the folders on the worker thread; the weenies are searchable when it is done.
        `base_alone`: "No project", Base ACE's weenies with no folder."""
        if self._busy:
            return self.say("Still working; wait for it to finish.")
        self.started = True                 # read once: Search asks of this reading, not the project's first
        self.folders = list(folders)
        self._base_alone = bool(base_alone)
        self._whose = self._project_of(self.folders)
        self._ensure_worker()
        self._busy = "read"
        self._kept = self.boxes()           # what is typed stays typed through the reading
        self.records = []                   # the old reading is not kept beside the new one
        self.shown = None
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
            text += f" {counted(len(scan.unread), 'file')} could not be read{names_said(scan.unread)}."
        if scan.stopped:
            text += " Reading was stopped part-way."
        self.say(text)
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
        """End the worker, for good: nothing heard afterwards reads again (the window is closing).
        Safe to call again."""
        self.ended = True
        if self._worker is not None:
            self._worker.cancel = True
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(5000)
            self._thread = None

    # ---- asking ----------------------------------------------------------------
    def search(self):
        """Ask the question; the rows arrive from the worker. The project read again first when
        its files changed since the reading."""
        if self._busy:
            return self.say("Still working; wait for it to finish.")
        if self._stale or not self.started:
            self.started = True
            self._again = True
            self.read_project()
            if self._busy != "read":
                self._again = False
            return None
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
        text += f"; {counted(len(rows), 'row')}."
        if result.truncated:
            text += f" Only the first {len(rows):,} rows are kept: ask something narrower."
        self.count.setText(text)
        self.say("Done." if rows else "No weenie matched.")
        self._enable()
        self.results_shown.emit()

    def close_results(self):
        """Close on the results: they are let go, and the dock's heading with them."""
        self.shown = None
        self.model.show([])
        self.count.setText("")
        self._enable()
        self.results_closed.emit()

    # ---- using a row -----------------------------------------------------------
    def selected_row(self):
        rows = self.view.selectionModel().selectedRows()
        return self.model.rows[rows[0].row()] if rows else None

    def _enable(self):
        busy = bool(self._busy)
        self.buttons["search"].setEnabled(not busy)
        self.buttons["stop"].setVisible(self._busy == "read")
        b = self.buttons["export"]
        b.setEnabled(not busy and bool(self.model.rows))
        b.setToolTip("Save the rows shown, in the order shown, as a .csv file" if b.isEnabled()
                     else "Nothing to export: search first, and wait for a read to finish")

    def open_row(self, row=None):
        """The row double-clicked opens its weenie as a tab: Base ACE's read-only from the Library,
        the project's its ordinary tab. What was said."""
        row = row if row is not None else self.selected_row()
        if row is None:
            return self.say("Pick a row first.")
        return self.say(open_weenie(self, row[0], row[FILE], row[FROM] == ps.BASE))   # a stock row's From is Base ACE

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
        self.say(f"Wrote {counted(len(self.model.rows), 'row')} to {pathsay.said(path)}.")


def open_weenie(owner, wcid, path, base):
    """Open a weenie found as a tab: one of Base ACE's read-only from the Library (the hand-off), else
    the project's file as its ordinary tab (`owner.open_path`, the shell's). What it said."""
    if base:
        if owner.handoff is None:
            return NO_LIBRARY
        return owner.handoff.send_open_library(LT.item_path(LT.KIND[LT.WEENIES], int(wcid)))
    if owner.open_path is None:
        return NO_OPENER
    return owner.open_path(str(path)) or f"Opened {os.path.basename(str(path))}."


class NameSearch(QWidget):
    """By name or WCID (module docstring): the project's weenies matched here, Base ACE's on a short
    thread of its own."""
    based = Signal(int, object)         # (keystroke's number, [(wcid, name)] or why) from the thread

    def __init__(self, services, base=None):
        super().__init__()
        self.projects = services.get("projects")
        self.handoff = services.get("handoff")
        self.base = base or baseace.library       # the base library, or None; a suite gives its own
        self.open_path = None                     # the shell's, as PropertySearch's
        self.said = ""
        self.gen = 0                              # the keystroke whose answer is wanted
        self.base_done = threading.Event()        # set each time the thread has answered (a suite holds on it)
        self._lock = threading.Lock()
        self._pending = None
        self._thread = None
        self._hay = self._hay_of = None           # Base ACE's Haystack and [wcid], and the library they are of
        self._mine = None                         # the project's (Haystack, [(wcid, name, path)]), or None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        self.box = QLineEdit()
        self.box.setPlaceholderText(NAME_HINT)
        self.box.setToolTip(NAME_TIP)
        self.box.setClearButtonEnabled(True)
        lay.addWidget(self.box)
        self.line = QLabel(TYPE_SOMETHING)
        self.line.setWordWrap(True)
        lay.addWidget(self.line)
        self.list = QTreeWidget()
        self.list.setHeaderHidden(True)
        self.list.setRootIsDecorated(False)
        self.list.setUniformRowHeights(True)
        lay.addWidget(self.list, 1)
        self.mine_group = QTreeWidgetItem(self.list, [""])
        self.base_group = QTreeWidgetItem(self.list, [""])
        for g in (self.mine_group, self.base_group):
            g.setFlags(Qt.ItemIsEnabled)
            f = g.font(0)
            f.setBold(True)
            g.setFont(0, f)
            g.setHidden(True)
        self.box.textChanged.connect(self.find)
        self.list.itemDoubleClicked.connect(lambda it, _c: self.open_item(it))
        self.based.connect(self._took, Qt.QueuedConnection)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            self.projects.watch_scans(self._scan_kept)

    # ---- the project's weenies, in hand ------------------------------------------------
    def _project_changed(self, _what):
        self._mine = None
        if self.box.text().strip():
            self.find(self.box.text())

    def _scan_kept(self, _scan):
        self._mine = None

    def project(self):
        if self.projects is None:
            return None
        name = self.projects.current()
        return self.projects.registry.find(name) if name else None

    def mine(self):
        """(Haystack, [(wcid, name, path)]) of the current project's weenies, from its scans in hand."""
        if self._mine is None:
            p = self.project()
            seen, rows = set(), []
            for folder in (p.folders if p is not None else ()):
                scan = self.projects.scans.get(pj.norm(folder))
                for f in (scan.weenies if scan is not None else ()):
                    k = pj.norm(f.path)
                    if k not in seen:
                        seen.add(k)
                        rows.append((f.wcid, f.name or f.class_name or "", os.path.normpath(f.path)))
            rows.sort(key=lambda r: (r[0], r[2]))
            self._mine = (S.Haystack(f"{w}  {n}" for w, n, _p in rows), rows)
        return self._mine

    # ---- a keystroke ---------------------------------------------------------------------
    def find(self, text=None):
        """Match what is typed: the project's now, Base ACE's asked of the thread."""
        text = self.box.text() if text is None else text
        self.gen += 1
        words = text.strip()
        p = self.project()
        self._fill(self.mine_group, [], "", hide=True)
        if not words:
            self._fill(self.base_group, [], "", hide=True)
            self.line.setText(TYPE_SOMETHING)
            self.line.show()
            return self.gen
        self.line.hide()
        if p is not None:
            hay, rows = self.mine()
            hits = hay.search(words, LIMIT + 1)
            self._fill(self.mine_group, [("file", rows[i][2], rows[i][0], rows[i][1]) for i, _l in hits[:LIMIT]],
                       PROJECT_GROUP.format(name=p.name, n=len(hits[:LIMIT])), more=len(hits) > LIMIT)
        self.base_group.setText(0, BASE_SEARCHING)
        self.base_group.setHidden(False)
        self._post(self.gen, words)
        return self.gen

    def _fill(self, group, items, title, more=False, hide=False):
        group.takeChildren()
        group.setHidden(hide)
        if hide:
            return
        group.setText(0, MORE_GROUP.format(group=title, limit=LIMIT) if more else title)
        for kind, key, wcid, name in items:
            it = QTreeWidgetItem(group, [f"{wcid}  {name}"])
            it.setData(0, Qt.UserRole, (kind, key, wcid))
            it.setToolTip(0, key if kind == "file" else f"Base ACE's weenie {wcid}: opens read-only")
        group.setExpanded(True)

    # ---- Base ACE's, on a short thread ---------------------------------------------------
    def _post(self, gen, words):
        with self._lock:
            self._pending = (gen, words)
            if self._thread is None:
                gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
                self._thread = threading.Thread(target=self._run, name="search by name", daemon=True)
                self._thread.start()

    def _run(self):
        while True:
            with self._lock:
                job, self._pending = self._pending, None
                if job is None:
                    self._thread = None
                    return
            gen, words = job
            try:
                got = self._base_hits(words)
            except Exception as exc:   # noqa: BLE001 - said in the group's heading
                got = f"Base ACE cannot be searched: {type(exc).__name__}: {exc}"
            self.base_done.set()
            try:
                self.based.emit(gen, got)
            except RuntimeError:       # the window closed meanwhile: nobody to tell
                return

    def _base_hits(self, words):
        """[(wcid, name)] of Base ACE's weenies matching, LIMIT + 1 at most; on the thread."""
        lib = self.base()
        if lib is None:
            return "Base ACE: no library to search"
        ident = getattr(lib, "file", id(lib))
        if self._hay is None or self._hay_of != ident:
            rows = LT.name_rows(lib)
            self._hay = (S.Haystack(f"{w}  {n}" for w, n, _t in rows), rows)
            self._hay_of = ident
        hay, rows = self._hay
        return [rows[i][:2] + (rows[i][2],) for i, _l in hay.search(words, LIMIT + 1)]

    def _took(self, gen, got):
        if gen != self.gen:                 # an older keystroke's answer
            return
        if isinstance(got, str):
            self._fill(self.base_group, [], got)
        else:
            self._fill(self.base_group, [("base", w, w, f"{n}  {t}".rstrip()) for w, n, t in got[:LIMIT]],
                       BASE_GROUP.format(n=len(got[:LIMIT])), more=len(got) > LIMIT)
        if self.mine_group.childCount() == 0 and self.base_group.childCount() == 0:
            self.line.setText(NOTHING_FOUND)
            self.line.show()

    def hits(self, group=None):
        """The rows shown, [(kind, key, wcid)], of one group or both (a suite's)."""
        groups = (group,) if group is not None else (self.mine_group, self.base_group)
        return [g.child(i).data(0, Qt.UserRole) for g in groups if not g.isHidden() for i in range(g.childCount())]

    def open_item(self, item):
        what = item.data(0, Qt.UserRole) if item is not None else None
        if not what:
            return ""
        kind, key, wcid = what
        self.said = open_weenie(self, wcid, key, kind == "base")
        return self.said


class SearchPane(QWidget):
    """The pane: its two headings over the search shown (module docstring)."""

    def __init__(self, services, base=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        heads = QWidget()
        hl = QHBoxLayout(heads)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(2)
        self.heads = {}
        group = QButtonGroup(heads)
        group.setExclusive(True)
        from core.dock import heading_sheet
        for title in SEARCHES:
            b = QToolButton()
            b.setText(title)
            b.setCheckable(True)
            b.setToolTip(SEARCH_TIPS[title])
            b.setStyleSheet(heading_sheet())
            b.clicked.connect(lambda _c=False, t=title: self.show_search(t))
            group.addButton(b)
            hl.addWidget(b)
            self.heads[title] = b
        hl.addStretch(1)
        self._group = group
        lay.addWidget(heads)
        self.stack = QStackedWidget()
        self.by_name = NameSearch(services, base=base)
        self.by_property = PropertySearch(services)
        self.stack.addWidget(self.by_name)
        self.stack.addWidget(self.by_property)
        lay.addWidget(self.stack, 1)
        self.shown = None
        self.show_search(BY_NAME)

    def set_opener(self, method):
        """The shell's way to open a project's weenie file as its tab: path -> what it said."""
        self.by_name.open_path = self.by_property.open_path = method

    def show_search(self, title):
        """Show one of the two searches; By property reads the project the first time it is shown."""
        if title not in SEARCHES:
            return False
        self.shown = title
        self.heads[title].setChecked(True)
        self.stack.setCurrentWidget(self.by_name if title == BY_NAME else self.by_property)
        if title == BY_PROPERTY:
            self.by_property.start()
        else:
            self.by_name.box.setFocus()
        return True
