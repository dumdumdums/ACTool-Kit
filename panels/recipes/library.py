"""The Recipes panel's "Library" page: every stock recipe, to sort, search and copy.

What a row is, where the recipes come from, searching and copying are
`core/recipe/library.py`; this is the table over it.

**Where the work happens.** The library is read on a thread (`_Read`), from where
`core.baseace.sources` says: the built-in base ACE library (parsed once, 0.85s, then
0.05s from the cache kept under the library's identity), a base ACE folder's recipe
folders when one with recipe files is set (parsed once, then from the cache), or,
with neither, the table shipped with the program (0.07s). The thread also makes every row's texts and sort keys, so the model's
`data()` only hands back what it holds. A header click sorts the model's own rows
and resets it, and a search filters the rows kept and resets it: no proxy model, no
Python `data()` called 7,000 times to sort (a known trap). The names matching a
search are found once per search, not per row.

**Where it is set.** The base ACE folder is the Folders menu's ("Base ACE
folder", `core/places.py`; the setting itself is `core.baseace`'s): the page listens
to it and reads again when it changes, as it did under its own "Base ACE folder…"
button before. The line over the table
says where the recipes came from, and while they are the shipped table, which
Folders entry reads a base ACE folder's own instead.

**Nothing here writes.** "Open a copy" and "Open as it is" put a recipe with no file
into the editor; the panel's own "Save as..." is the only way it reaches a disk.
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QSizePolicy, QSplitter, QTableView, QVBoxLayout, QWidget)

from core import baseace, rightclick, settings
from core import places
from core.recipe import library
from core.roomy import Flow, narrow

K = "panel.recipes.library."
ROW = QSize(120, 22)
WIDTHS = (70, 190, 190, 190, 50, 130)       # the columns before the last
SEARCH_MS = 120


class _Read(QThread):
    """Reads the library and makes its rows, off the GUI thread."""
    done = Signal(int, object, object)

    def __init__(self, serial, folders, names, cache_root, parent=None):
        super().__init__(parent)
        self.serial = serial
        self.folders, self.names, self.cache_root = list(folders), names, cache_root

    def run(self):
        lib = None
        if self.folders == [baseace.LIBRARY]:
            got = baseace.library()
            if got is not None:
                lib = library.read_library(got, self.cache_root,
                                           should_stop=self.isInterruptionRequested)
        elif self.folders:
            lib = library.read_folders(self.folders, self.cache_root,
                                       should_stop=self.isInterruptionRequested)
        if lib is None:                 # no folder and no library: the shipped table
            lib = library.read_shipped()
        rows = [library.row_of(e, self.names) for e in lib.entries]
        if not self.isInterruptionRequested():
            self.done.emit(self.serial, lib, rows)


class Rows(QAbstractTableModel):
    """The rows shown: `library.row_of`'s (texts, sort keys, Entry)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.sorted_by = (library.C_ID, False)       # (column, descending)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(library.COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return library.COLUMNS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return self.rows[index.row()][0][index.column()]
        if role == Qt.SizeHintRole:
            return ROW
        return None

    def show(self, rows):
        """Show these rows, in the order last sorted by."""
        column, down = self.sorted_by
        self.beginResetModel()
        self.rows = sorted(rows, key=lambda r: r[1][column], reverse=down)
        self.endResetModel()

    def sort(self, column, order=Qt.AscendingOrder):
        """Sort the rows themselves (numbers as numbers), then say they all changed."""
        self.sorted_by = (column, order == Qt.DescendingOrder)
        self.show(self.rows)


class LibraryPage(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.baseace = panel.services.get("baseace")
        self.lib = None                 # the library.Library read, or None while reading
        self.all_rows = []
        self.names = library.Names(panel.names)
        self._read = None
        self._serial = 0                # which reading is the one awaited

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QWidget()
        flow = Flow(bar)
        self.search = QLineEdit()
        self.search.setMinimumWidth(170)
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Find: a name, a weenie id, a recipe id")
        self.search.setToolTip(
            "Keeps the recipes whose crafting item, an item it is used on, or what a success "
            "or failure makes has this in its name or is this weenie id; digits also find "
            "a recipe by its own id.")
        self.skill = narrow(QComboBox(), 14)
        self.skill.setToolTip("Only the recipes rolled against this skill (recipe.skill, by "
                              "ACE's name)")
        self.copy_button = QPushButton("Open a copy")
        self.copy_button.setToolTip(
            "Put the picked recipe into the editor as a new recipe under the next free id. "
            "Nothing is written until you save it, and where is yours to say.")
        self.read_button = QPushButton("Open as it is")
        self.read_button.setToolTip(
            "Put the picked stock recipe into the editor under its own id, to read. It has "
            "no file: saving it makes a file of your own that would replace the stock "
            "recipe on a server that imports it.")
        for w in (self.search, self.skill, self.copy_button, self.read_button):
            flow.addWidget(w)
        if self.baseace is not None:
            self.baseace.listen(self.reload)
        lay.addWidget(bar)
        self.note = QLabel("Reading the stock recipes…")
        self.note.setFixedHeight(self.note.sizeHint().height())
        # cut short in a narrow window, whole in its tooltip: its words must not set
        # how narrow the page can be
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        lay.addWidget(self.note)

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
        self.view.horizontalHeader().setSortIndicator(library.C_ID, Qt.AscendingOrder)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.detail.setPlaceholderText("Pick a recipe to see every item it works on")
        self.detail.setMinimumHeight(40)
        self.split = QSplitter(Qt.Vertical)
        self.split.addWidget(self.view)
        self.split.addWidget(self.detail)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 1)
        settings.restore_splitter(self.split, K + "split")
        self.split.splitterMoved.connect(lambda *_a: settings.keep_splitter(self.split, K + "split"))
        lay.addWidget(self.split, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.apply)
        self.search.textChanged.connect(lambda _t: self._timer.start(SEARCH_MS))
        self.skill.currentIndexChanged.connect(lambda _i: self.apply())
        self.view.selectionModel().selectionChanged.connect(lambda *_a: self._picked())
        self.view.doubleClicked.connect(lambda _i: self.open_copy())
        # a right click on a recipe: the two buttons over the table (core/rightclick.py)
        rightclick.attach(self.view, lambda hit: [self.copy_button, self.read_button] if hit is not None else [])
        self.copy_button.clicked.connect(lambda _c=False: self.open_copy())
        self.read_button.clicked.connect(lambda _c=False: self.open_as_is())
        self._picked()
        self.reload()

    # ---- reading ---------------------------------------------------------------
    def folders(self):
        """Where the stock recipes are read from (`core.baseace.sources`): the base
        ACE folder's recipe folders, else `[baseace.LIBRARY]`, else [] for the table
        shipped with the program."""
        if self.baseace is not None:
            return self.baseace.sources(baseace.RECIPES)
        return [baseace.LIBRARY] if baseace.library() is not None else []

    def reload(self):
        """Read the library again, from wherever it now comes from."""
        self.stop()
        self.lib = None
        self._serial += 1
        self.note.setText("Reading the stock recipes…")
        self._read = _Read(self._serial, self.folders(), self.panel.names,
                           settings.cache_dir("recipe-library"), self)
        self._read.done.connect(self._arrived)
        self._read.start()

    def reading(self):
        return self.lib is None

    def _arrived(self, serial, lib, rows):
        if serial != self._serial:
            return                      # an older reading, overtaken
        self.lib, self.all_rows = lib, rows
        keep = self.skill.currentData()
        self.skill.blockSignals(True)
        self.skill.clear()
        self.skill.addItem(f"Every skill ({len(rows):,})", None)
        for number, count in lib.skills():
            self.skill.addItem(f"{library.skill_name(number)} ({count:,})", number)
        i = self.skill.findData(keep)
        self.skill.setCurrentIndex(i if i >= 0 else 0)
        self.skill.blockSignals(False)
        self.apply()
        hook = getattr(self.panel, "library_arrived", None)
        if hook is not None:
            hook()

    def stop(self):
        if self._read is not None:
            self._read.requestInterruption()
            self._read.wait()
            self._read = None

    # ---- the rows ----------------------------------------------------------------
    def apply(self):
        """Show the rows the search and the skill keep."""
        self._timer.stop()
        if self.lib is None:
            return
        rows = library.search(self.all_rows, self.search.text(), self.skill.currentData(),
                              self.names)
        self.model.show(rows)
        shown = "" if len(rows) == len(self.all_rows) else f"{len(rows):,} shown of "
        hint = ("" if not self.lib.shipped else
                " To read a Base ACE folder's own: " + places.hint(places.BASEACE) + ".")
        self.note.setText(shown + self.lib.said + "." + hint)
        where = (self.baseace.said(baseace.RECIPES) if self.baseace is not None
                 else "Base ACE: " + baseace.library_said())
        self.note.setToolTip(self.note.text() + "\n\n" + where)
        self._picked()

    def picked(self):
        """The Entry of the row picked, or None."""
        got = self.view.selectionModel().selectedRows()
        return self.model.rows[got[0].row()][2] if got else None

    def pick(self, recipe_id):
        """Pick the row of a recipe id, when it is shown. Returns whether it is."""
        for i, r in enumerate(self.model.rows):
            if r[2].id == recipe_id:
                self.view.selectRow(i)
                return True
        return False

    def _picked(self):
        e = self.picked()
        self.copy_button.setEnabled(e is not None)
        self.read_button.setEnabled(e is not None)
        self.detail.setPlainText(library.detail(e, self.panel.names) if e is not None else "")

    def open_copy(self):
        e = self.picked()
        return self.panel.open_stock(e, copy=True) if e is not None else False

    def open_as_is(self):
        e = self.picked()
        return self.panel.open_stock(e, copy=False) if e is not None else False
