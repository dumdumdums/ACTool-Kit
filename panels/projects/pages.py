"""The Events, Quests, Recipes and Treasure pages' list (`ListPage`: a search,
a count, whose rows to show, buttons on the selected rows' files, a sorted table)
and the right click and Delete key every table of files shares (`RowMenu`).

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says how
the panel works and which module holds what).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget
from core import rightclick
from core import settings
from core.roomy import Flow, narrow

from .common import (BASE, DELETE, K, MARK, PROJECT, RowsModel, SCOPES, SHOW, TextFilter, UNMARK, _table,
                     selected_paths, selected_rows)


class ListPage(QWidget):
    """A page of rows: a search box, a count, which rows to show (the project
    picked, every project, or base ACE's own), buttons that act on the selected
    rows' files, and a table sorted on the model's own rows. `changed` is called
    when the choice of rows changes. On base ACE every button but "Show in folder"
    is off: those files are not his."""

    def __init__(self, headers, numeric, word, buttons, changed=None):
        super().__init__()
        self.word = word
        self.scope_box = narrow(QComboBox(), 10)
        for key, label in SCOPES:
            self.scope_box.addItem(label, key)
        self.scope_box.setToolTip(f"Whose {word}s to show: the project picked, every project's, "
                                  "or Base ACE's own (ACE-World and its patches), to look through")
        want = settings.load_value(K + "scope." + word, PROJECT)
        self.scope_box.setCurrentIndex(max(0, self.scope_box.findData(want)))
        self.scope_box.currentIndexChanged.connect(lambda _i: self._scope_changed(changed))
        lay = QVBoxLayout(self)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(f"Search the {word}s")
        self.filter.setClearButtonEnabled(True)
        lay.addWidget(self.filter)
        self.count = QLabel("")
        self.count.setWordWrap(True)
        self.count.setFixedHeight(34)
        lay.addWidget(self.count)
        self.note = ""
        bar = QWidget()
        flow = self.flow = Flow(bar)
        flow.addWidget(self.scope_box)
        self.buttons = {}
        for key, label, tip, slot in buttons:
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s(self.paths()))
            flow.addWidget(b)
            self.buttons[key] = b
        lay.addWidget(bar)
        self.model = RowsModel(headers, numeric=numeric)
        self.proxy = TextFilter()
        self.proxy.setSourceModel(self.model)
        self.view = _table(self.model, self.proxy, many=True)
        self.sorted_by = (0, Qt.AscendingOrder)
        head = self.view.horizontalHeader()
        head.setSortIndicatorShown(True)
        head.setSortIndicator(0, Qt.AscendingOrder)
        head.setDefaultSectionSize(130)
        head.sectionClicked.connect(self._header_clicked)
        self.filter.textChanged.connect(self._filtered)
        lay.addWidget(self.view)
        slots = {key: slot for key, _label, _tip, slot in buttons}
        self.menu = RowMenu(self.view, self.proxy, self.model, lambda paths, on: slots["markref" if on else "unmarkref"](paths),
                            slots["delete"], lambda: ((SHOW, lambda: slots["show"](self.paths())), None),
                            lambda: self.scope != BASE)
        self._scope_changed(None)

    @property
    def scope(self):
        return self.scope_box.currentData()

    def set_scope(self, scope):
        self.scope_box.setCurrentIndex(self.scope_box.findData(scope))

    def _scope_changed(self, changed):
        settings.save_value(K + "scope." + self.word, self.scope)
        for key, b in self.buttons.items():
            b.setEnabled(self.scope != BASE or key == "show")
        if changed is not None:
            changed()

    def set_rows(self, rows, hay, tips, dim, note=""):
        self.note = note
        self.model.set_rows(rows, hay, tips, dim, self.sorted_by)
        self._filtered()

    def _header_clicked(self, column):
        again = self.sorted_by[0] == column and self.sorted_by[1] == Qt.AscendingOrder
        self.sort(column, Qt.DescendingOrder if again else Qt.AscendingOrder)

    def sort(self, column, order):
        self.sorted_by = (column, order)
        self.view.horizontalHeader().setSortIndicator(column, order)
        self.model.sort_rows(column, order)
        self._filtered()

    def _filtered(self):
        self.proxy.set_text(self.filter.text())
        shown, total = self.proxy.rowCount(), self.model.rowCount()
        word = self.word if total == 1 else self.word + "s"
        said = f"{total:,} {word}" if shown == total else f"{shown:,} of {total:,} {word}"
        self.count.setText(said + (". " + self.note if self.note else ""))
        self.count.setToolTip(self.count.text())       # the label has room for two lines

    def paths(self):
        """The files of the selected rows, each once, in the order shown."""
        return selected_paths(self.view, self.proxy, self.model)

    def shown(self):
        return [[self.proxy.data(self.proxy.index(r, c)) for c in range(self.model.columnCount())]
                for r in range(self.proxy.rowCount())]


class RowMenu:
    """A table's right-click menu and its Delete key: what the row of
    buttons over the table does, where the hand already is. A right click on a row
    that is not selected picks it first, as a file manager does, and one on a
    selected row keeps the whole selection. "Reference" offers only what the
    selection calls for: Mark where some row is not reference, Unmark where some
    row is. The Delete key asks the same question the button asks.

    `entries()` gives the rest of the menu, (label, slot) pairs or None for a line,
    each time it opens; `mark(paths, on)` and `delete(paths)` are the panel's own.
    With `can_change()` false (base ACE's rows) nothing that changes a file is
    offered and the key does nothing."""

    def __init__(self, view, proxy, model, mark, delete, entries=None, can_change=None, more=None):
        self.view, self.proxy, self.model = view, proxy, model
        self.mark, self.delete, self.entries = mark, delete, entries
        self.more = more        # the panel's own rows added last (core/rightclick.py), or None
        self.can_change = can_change or (lambda: True)
        self.show = lambda menu, pos: menu.exec(pos)        # a test puts its own here
        view.setContextMenuPolicy(Qt.CustomContextMenu)
        view.customContextMenuRequested.connect(self.asked)
        self.key = QShortcut(QKeySequence(QKeySequence.Delete), view)
        self.key.setContext(Qt.WidgetWithChildrenShortcut)
        self.key.activated.connect(self.delete_key)

    def paths(self):
        return selected_paths(self.view, self.proxy, self.model)

    def delete_key(self):
        if not self.can_change() or not self.paths():
            return False
        self.delete(self.paths())
        return True

    def asked(self, pos):
        index = self.view.indexAt(pos)
        if index.isValid() and not self.view.selectionModel().isRowSelected(index.row(), index.parent()):
            self.view.clearSelection()
            self.view.selectRow(index.row())
        menu = self.build()
        if menu is not None:
            self.show(menu, self.view.viewport().mapToGlobal(pos))
        return menu

    def build(self):
        """The menu for the rows selected now; None with none selected."""
        paths = self.paths()
        if not paths:
            return None
        menu = QMenu(self.view)
        n = len(paths)
        some = "" if n == 1 else f" ({n} files)"
        for entry in (self.entries() if self.entries else ()):
            if entry is None:
                menu.addSeparator()
            else:
                menu.addAction(entry[0]).triggered.connect(lambda _c=False, s=entry[1]: s())
        if self.can_change():
            dim = [self.model.dim[r] for r in selected_rows(self.view, self.proxy)]
            ref = menu.addMenu("Reference")
            menu.reference = ref    # reachable without QAction.menu(), which on PySide6 6.8 deletes its actions
            ref.setToolTipsVisible(True)
            on = ref.addAction(MARK + some)
            on.setToolTip("Kept to look at: raises no problem and takes no number")
            on.setEnabled(any(not d for d in dim))
            on.triggered.connect(lambda _c=False: self.mark(self.paths(), True))
            off = ref.addAction(UNMARK + some)
            off.setToolTip("Counts as the project's content again")
            off.setEnabled(any(dim))
            off.triggered.connect(lambda _c=False: self.mark(self.paths(), False))
            menu.addSeparator()
            gone = menu.addAction(DELETE + some)
            gone.setShortcut(QKeySequence(QKeySequence.Delete))
            gone.triggered.connect(lambda _c=False: self.delete(self.paths()))
        if self.more is not None:
            rightclick.add(menu, self.more(), self.view)
        return menu
