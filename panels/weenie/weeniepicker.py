"""The weenie library: find a WCID by name.

Nobody remembers that 12820155 is the Magic Siraluun, and a generator row or a
create list is nothing but WCIDs. This lists every weenie the program knows -
ACE's own 44,731, the folder you have open, and any folder you have added - and
searches by name, by id, or by both.

It shares the shape of the spell library on purpose: search at the top, the list
below, and a button that puts the chosen one where you were working.
"""
import os

from PySide6.QtCore import QStringListModel
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QListView,
                               QPushButton, QVBoxLayout)

from core import theme
from core.search import Haystack
from core.theme import DIM


class WeeniePicker(QDialog):
    """Search the name library, pick one, hand back its WCID."""

    def __init__(self, parent, library, on_pick=None, title="Weenie library"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(700, 560)
        self.library = library
        self._on_pick = on_pick
        self.picked = None

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(
            "Search by name or WCID - \"siraluun\", \"pyreal\", 12820155")
        self.filter.textChanged.connect(self.set_filter)
        self.filter.returnPressed.connect(lambda: self.enter())

        # A view over a model rather than a widget full of items: forty thousand
        # QListWidgetItems take a fifth of a second to build and a list this size
        # is rebuilt on every keystroke. The model does the same thing in 25ms,
        # which is what makes showing every match affordable.
        self.model = QStringListModel()
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setAlternatingRowColors(True)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setUniformItemSizes(True)
        self.list.setEditTriggers(QAbstractItemView.NoEditTriggers)
        theme.mono(self.list)
        self.list.doubleClicked.connect(lambda _i: self.use_current())

        self.status = QLabel("")
        self.status.setStyleSheet(f"color: {DIM};")
        add = QPushButton("Add folder…")
        add.setToolTip("Read another folder of yours into the library")
        add.clicked.connect(lambda _c=False: self.add_folder())
        use = QPushButton("Use this one")
        use.clicked.connect(lambda _c=False: self.use_current())
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        # No button is the dialog's default: a QPushButton in a QDialog is one by
        # itself, the first ("Add folder…") taking Return, so Enter in the search box
        # with nothing to use opened the folder chooser. Enter is `enter`'s.
        for b in (add, use, close):
            b.setAutoDefault(False)
            b.setDefault(False)

        bar = QHBoxLayout()
        bar.addWidget(add)
        bar.addWidget(self.status, 1)
        bar.addWidget(use)
        bar.addWidget(close)

        lay = QVBoxLayout(self)
        lay.addWidget(self.filter)
        lay.addWidget(self.list, 1)
        lay.addLayout(bar)

        self.reload()
        self.filter.setFocus()

    # ---- the list ------------------------------------------------------------
    def reload(self):
        """Re-read the library - after adding a folder, or on opening."""
        self.rows = self.library.entries()
        self.labels = [f"{w:>9}  {n}" for w, n, _s in self.rows]
        self.sources = [s for _w, _n, s in self.rows]
        # Normalised once here rather than per keystroke. Thirty thousand names
        # is a third of a second per keypress otherwise, which is the only reason
        # this list was ever capped.
        self.hay = Haystack(self.labels)
        self.set_filter(self.filter.text())
        return len(self.rows)

    def set_filter(self, text):
        """Fill the list with everything that matches, best first.

        Everything, with no cap: a library that silently stops at the first few
        hundred is worse than a slow one, because the weenie you are looking for
        is simply not there and nothing says so. Building thirty thousand rows
        costs about a third of a second, and only when the box is empty - a real
        search narrows to a handful.
        """
        t = (text or "").strip()
        hits = self.hay.search(t)
        self.shown = [self.rows[i][0] for i, _label in hits]
        self.model.setStringList([f"{label}   ({self.sources[i]})"
                                  for i, label in hits])
        if self.shown:
            self.list.setCurrentIndex(self.model.index(0, 0))
        shown, total = len(self.shown), len(self.labels)
        trouble = getattr(self.library, "problem", "")
        if trouble:
            self.status.setText(trouble)
        else:
            self.status.setText(f"{shown:,} of {total:,}" if t
                                else f"{total:,} weenies")
        return shown

    def count(self):
        """How many rows are on offer - what a QListWidget called count()."""
        return len(getattr(self, "shown", []))

    def row_text(self, i):
        """One row's text, without rebuilding the whole list to get it.

        `stringList()` copies every row into a new Python list on each call, so
        reading n rows that way is quadratic - over forty thousand of them took
        long enough to look like a hang rather than a slow test.
        """
        return self.model.data(self.model.index(i, 0))

    def current(self):
        i = self.list.currentIndex().row()
        shown = getattr(self, "shown", [])
        return shown[i] if 0 <= i < len(shown) else None

    def enter(self):
        """Return in the search box: use the weenie picked, or, with nothing matching,
        say so here and do nothing else."""
        if self.current() is None:
            t = self.filter.text().strip()
            self.status.setText(f"No weenie matches \"{t}\" - nothing to use" if t
                                else "Nothing picked")
            return None
        return self.use_current()

    def use_current(self):
        wcid = self.current()
        if wcid is None:
            self.status.setText("Nothing picked")
            return None
        self.picked = wcid
        if self._on_pick is not None:
            self._on_pick(wcid)
        self.accept()
        return wcid

    # ---- growing the library -------------------------------------------------
    def add_folder(self, folder=None):
        if folder is None:
            folder = QFileDialog.getExistingDirectory(
                self, "Folder of weenie .sql files", "")
        if not folder:
            return (0, 0)
        got = self.library.add_folder(folder)
        self.reload()
        self.status.setText(
            f"Added {got[0]:,} name(s) from {os.path.basename(folder.rstrip(os.sep))}"
            if got[1] else "No weenies in that folder")
        return got


def picker_for(grid, column, title="Weenie library"):
    """The library dialog wired to one grid, without showing it.

    Separate from `pick_into` so the wiring - which row is written, what marks the
    file unsaved - can be exercised without a modal dialog, which a test cannot
    answer and which would hang the suite rather than fail it.
    """
    panel = grid.panel
    if panel.weenie is None:
        return None
    rows = grid.rows()
    picked = sorted({i.row() for i in grid.table.selectedItems()})
    if not picked:
        # nothing selected: work on the last row, making one if there are none
        if not rows:
            grid.add_row()
            rows = grid.rows()
        picked = [len(rows) - 1]
    row = picked[0]
    if row >= len(rows):
        return None

    def put(wcid):
        rows[row][column] = wcid
        panel._touch()
        grid.refresh()
        grid.table.selectRow(row)

    return WeeniePicker(grid, panel.name_library(), on_pick=put, title=title)


def pick_into(grid, column, title="Weenie library"):
    """Open the library and put the chosen WCID into the selected row."""
    dlg = picker_for(grid, column, title)
    if dlg is not None:
        dlg.exec()
    return dlg
