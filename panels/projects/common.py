"""The words, constants and small pieces the Project panel's modules share:
the panel's settings key and its words on screen, the menu item a test can click
(`Item`), the ready-made table model (`RowsModel`) and a table made the panel's way
(`_table`).

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says how
the panel works and which module holds what).
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QAction, QColor, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QTableView


K = "panel.projects."
ALL_RANGES = "All ranges…"
from core.rangeasks import EXCLUDE, KEEP     # noqa: F401  the answers to a range that conflicts
DELETE_PROJECT = "Delete project…"
NEW_PROJECT = "+ New project…"          # the button at the foot of the project list
SHOW_FOLDERS, HIDE_FOLDERS = "Show Details\u2026", "Hide Details\u2026"
NEW_PROJECT_PROMPT = "projects.new"      # core/prompts.py: the confirmation that can be turned off
MORE_RANGE_PROMPT = "projects.morerange"     # core/prompts.py: a kind with no free block left for a new project
RANGE_NOTE = "projects.wcidrange"        # core/prompts.py: the explanation in the WCID range window, which can be turned off
DONT_SHOW = "Don't show this again"
# the panel's words where there is no project, or none current
NO_PROJECT_YET = "No project yet. Make one with Project \u25b8 New project\u2026"
NO_CURRENT = "No project is current: pick one in the Project menu."
ROW = QSize(120, 22)

CLAIM_APART = "Ranges of their own (a run next to a range joins it)"


EXPORT = "Export weenie list as .csv\u2026"         # File's row

class Item(QAction):
    """A menu item that a test (or a caller) can `click()` as it clicked the
    button the item replaced (a disabled QAction does nothing when triggered)."""

    def click(self):
        self.trigger()


class RowsModel(QAbstractTableModel):
    """A table of ready-made rows. Nothing is computed while drawing: `rows` are
    tuples of values, made when the rows were set. Sorting uses the value itself (a
    WCID sorts as a number)."""

    def __init__(self, headers, numeric=(), parent=None):
        super().__init__(parent)
        self.headers, self.numeric = list(headers), set(numeric)
        self.rows = []
        self.hues = {}          # a row's last value -> "#rrggbb": a small swatch beside its name
        self._swatches = {}

    def set_rows(self, rows, order=None):
        """`order` (column, order) puts them in order as they are set: one reset, not one
        for the rows and another for the sort."""
        self.beginResetModel()
        self.rows = list(rows)
        if order is not None:
            self._order(*order)
        self.endResetModel()

    def _order(self, column, order):
        key = [r[column] if r[column] is not None else -1 for r in self.rows]
        if len({type(k) for k in key}) > 1:            # "full" beside numbers: numbers first
            key = [(isinstance(k, str), k if isinstance(k, str) else 0, 0 if isinstance(k, str) else k)
                   for k in key]
        place = sorted(range(len(key)), key=key.__getitem__,
                       reverse=order == Qt.DescendingOrder)
        self.rows = [self.rows[i] for i in place]

    def sort_rows(self, column, order):
        """Put the rows in order by one column's own values (a WCID as a number), on the
        rows here, once, not by a proxy asking `data()` for two values at every comparison."""
        self.beginResetModel()
        self._order(column, order)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        value = self.rows[index.row()][index.column()]
        if role == Qt.DisplayRole:
            return "" if value is None else str(value)
        if role == Qt.UserRole:
            return value if value is not None else -1
        if role == Qt.SizeHintRole:
            return ROW
        if role == Qt.DecorationRole and self.hues and index.column() == 1:
            row = self.rows[index.row()]
            hue = self.hues.get(row[-1]) if row[2] == "range" else None
            if hue:
                if hue not in self._swatches:
                    pm = QPixmap(12, 12)
                    pm.fill(QColor(hue))
                    self._swatches[hue] = pm
                return self._swatches[hue]
            return None
        if role == Qt.TextAlignmentRole and index.column() in self.numeric:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None


def _table(model, proxy=None, many=False):
    view = QTableView()
    view.setModel(proxy or model)
    view.setSelectionBehavior(QAbstractItemView.SelectRows)
    view.setSelectionMode(QAbstractItemView.ExtendedSelection if many
                          else QAbstractItemView.SingleSelection)
    view.setEditTriggers(QAbstractItemView.NoEditTriggers)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(ROW.height())
    view.horizontalHeader().setStretchLastSection(True)
    view.setWordWrap(False)
    view.setTextElideMode(Qt.ElideMiddle)
    return view
