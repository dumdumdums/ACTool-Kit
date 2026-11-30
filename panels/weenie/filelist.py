"""The Weenie panel's list of files: WCID and name, a row to a weenie.

A view over the panel's own rows, not a table of items. As a `QTableWidget` every
row was two items made by hand, and clearing the search or typing one letter made
them all again: 73ms for 20,773 rows and 158ms for 41,546 (container, Nov 13),
on the window's thread, at each keystroke. A model hands Qt only the rows on
screen: 3ms to show the same 20,773, and under 30ms with the WCID column fitted.

`FileList` keeps the few calls the panel and its suites used on the old table
(`rowCount`, `item(row, column).text()`, `selectedItems()`, `selectRow`,
`clearSelection`, `itemSelectionChanged`), so what a click or a search does is
told the same way as before. Blocking its signals still silences a selection made
in code: the signal is the list's own, sent on from the selection model.

A WCID that more than one file in the list holds is a real clash the user needs
to see: each of those rows says so after its name, and its tooltip names the other
files (`dups`, {wcid: [paths]}, given by the panel). The same file read twice is
not listed twice: the panel keeps one row per file, however its path is spelled.
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTableView

HEADERS = ("WCID", "Name", "Class name")      # the third only where `Rows.classes` is given


class Rows(QAbstractTableModel):
    """(path, wcid, name) rows, shown as WCID and Name."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.dups = {}                  # {wcid: [paths]} held by more than one file
        self.classes = None             # {wcid: class name}: given, a third column tells same-named weenies apart

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else (3 if self.classes is not None else 2)

    def data(self, index, role=Qt.DisplayRole):
        if role not in (Qt.DisplayRole, Qt.ToolTipRole) or not index.isValid():
            return None
        row = self.rows[index.row()]
        others = [p for p in self.dups.get(row[1], ()) if p != row[0]]
        if role == Qt.ToolTipRole:
            return row[0] + "".join(f"\nWCID {row[1]} is also in {p}" for p in others)
        if index.column() == 0:
            return str(row[1])
        if index.column() == 2:
            return self.classes.get(row[1], "") if self.classes is not None else None
        if others:
            n = len(others)
            return f"{row[2]}   (WCID also in {n} other file{'s' if n != 1 else ''})"
        return row[2]

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return HEADERS[section]
        return None

    def show(self, rows, classes=None):
        """Show these rows and no others; with `classes`, the class name beside each name."""
        self.beginResetModel()
        self.classes = classes
        self.rows = list(rows)
        self.endResetModel()

    def add(self, rows):
        """Put these rows after the ones showing."""
        if not rows:
            return
        at = len(self.rows)
        self.beginInsertRows(QModelIndex(), at, at + len(rows) - 1)
        self.rows.extend(rows)
        self.endInsertRows()


class Cell:
    """One cell, as the old table's item was asked about: its text and its row."""

    def __init__(self, row, text):
        self._row, self._text = row, text

    def row(self):
        return self._row

    def text(self):
        return self._text


class FileList(QTableView):
    itemSelectionChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = Rows(self)
        self.setModel(self.rows)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.horizontalHeader().setStretchLastSection(True)
        self.selectionModel().selectionChanged.connect(
            lambda *_: self.itemSelectionChanged.emit())

    def show_rows(self, rows, classes=None):
        self.rows.show(rows, classes)
        self.resizeColumnToContents(0)

    def add_rows(self, rows):
        self.rows.add(rows)

    def rowCount(self):
        return self.rows.rowCount()

    def item(self, row, column):
        if not 0 <= row < len(self.rows.rows) or column not in (0, 1):
            return None
        return Cell(row, self.rows.data(self.rows.index(row, column)))

    def selectedItems(self):
        return [Cell(i.row(), self.rows.data(i)) for i in self.selectionModel().selectedIndexes()]
