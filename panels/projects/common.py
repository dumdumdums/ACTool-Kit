"""The words, constants and small pieces the Project panel's modules share:
the panel's settings key and its words on screen, the menu item a test can click
(`Item`), the ready-made table model and its filter (`RowsModel`, `TextFilter`),
a table made the panel's way (`_table`), the rows a table has selected, and the
right click's words.

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says how
the panel works and which module holds what).
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, QSortFilterProxyModel, Qt
from PySide6.QtGui import QAction, QBrush, QColor, QPalette, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QApplication, QSizePolicy, QTableView


K = "panel.projects."
ALL_RANGES = "All ranges…"
EXCLUDE, KEEP = "exclude", "keep"            # the answers to a range that conflicts
DELETE_PROJECT = "Delete project…"
NAME_COLUMN, FILE_COLUMN, FILE_WIDTH = 1, 5, 170      # the Weenies table
SHOW_FOLDERS, HIDE_FOLDERS = "Show Details\u2026", "Hide Details\u2026"
NEW_PROJECT_PROMPT = "projects.new"      # core/prompts.py: the confirmation that can be turned off
RANGE_NOTE = "projects.wcidrange"        # core/prompts.py: the explanation in the WCID range window, which can be turned off
DONT_SHOW = "Don't show this again"
# the panel's words where there is no project, or none current
NO_PROJECT_YET = "No project yet. Make one with Project \u25b8 New project\u2026"
NO_CURRENT = "No project is current: pick one in the Project menu."
ROW = QSize(120, 22)
GITHUB = "GitHub"                        # the drop-down last in the row, while GitHub is turned on
GITHUB_SIGN_IN, GITHUB_SIGN_OUT = "Sign in to GitHub…", "Sign out"
GITHUB_BY_BROWSER, GITHUB_BY_TOKEN = "(through your browser)", "(with an access token)"
# the repo rows; "Upload to a new repo…" for a project with none
GITHUB_UPLOAD, GITHUB_NEW, GITHUB_ATTACH, GITHUB_LATEST = (
    "Upload…", "Upload to a new repo…", "Attach to a repo…", "Get the latest")
# a first upload into a repo he made on GitHub himself
GITHUB_INTO = "Upload to a repo you made…"
# History; the right click on a weenie
GITHUB_HISTORY, GITHUB_FILE_HISTORY = "History…", "History on GitHub…"
# Base ACE updates; the way back is mine
GITHUB_BASE_ACE, GITHUB_SHIPPED = "Check for Base ACE updates…", "Use the library that shipped"


CLAIM_APART = "Ranges of their own (a run next to a range joins it)"


EXPORT = "Export weenie list as .csv\u2026"         # File's row

class Item(QAction):
    """A menu item that a test (or a caller) can `click()` as it clicked the
    button the item replaced (a disabled QAction does nothing when triggered)."""

    def click(self):
        self.trigger()


class RowsModel(QAbstractTableModel):
    """A table of ready-made rows. Nothing is computed while drawing: `rows` are
    tuples of values, `hay` the lower-case text a filter reads, made when the rows
    were set. Sorting uses the value itself (a WCID sorts as a number)."""

    def __init__(self, headers, numeric=(), parent=None):
        super().__init__(parent)
        self.headers, self.numeric = list(headers), set(numeric)
        self.rows, self.hay, self.tips, self.dim = [], [], [], []
        self.hues = {}          # a row's last value -> "#rrggbb": a small swatch beside its name
        self._swatches = {}
        self.grey = QBrush(QApplication.palette().color(QPalette.Disabled, QPalette.Text))

    def set_rows(self, rows, hay=None, tips=None, dim=None, order=None):
        """`tips` is each row's file (its tooltip, and what a selection acts on);
        `dim` marks the rows drawn grey: reference files. `order` (column, order)
        puts them in order as they are set: one reset, so the filter over this
        model reads every row once, not once for the rows and again for the sort."""
        self.beginResetModel()
        self.rows = list(rows)
        self.hay = list(hay) if hay is not None else [""] * len(self.rows)
        self.tips = list(tips) if tips is not None else [None] * len(self.rows)
        self.dim = list(dim) if dim is not None else [False] * len(self.rows)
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
        self.hay = [self.hay[i] for i in place]
        self.tips = [self.tips[i] for i in place]
        self.dim = [self.dim[i] for i in place]

    def sort_rows(self, column, order):
        """Put the rows in order by one column's own values (a WCID as a
        number). Done on the rows here, once, not by a proxy asking `data()` for
        two values at every comparison: that took 11s for 50,000 rows."""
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
        if role == Qt.ToolTipRole:
            return self.tips[index.row()]
        if role == Qt.ForegroundRole:
            return self.grey if self.dim[index.row()] else None
        if role == Qt.TextAlignmentRole and index.column() in self.numeric:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None


class TextFilter(QSortFilterProxyModel):
    """Keeps the rows whose prepared text holds every word typed: a number (part
    of a WCID) or part of a name, any case."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.words = []

    def set_text(self, text):
        """Filter by these words. The same words again do nothing: rows set or
        sorted since were filtered as the model was reset."""
        words = text.lower().split()
        if words != self.words:
            self.words = words
            self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        hay = self.sourceModel().hay[row]
        return all(w in hay for w in self.words)


def _giving(label):
    """A label that sets no least width for its page: cut short where the page is
    narrower than its words (a heading), or wrapped with any long word cut (a note),
    its whole text in its tooltip. On Windows the heading "WCID ranges"
    and a long word in the Problems page's note, drawn about 1.7 times as wide as
    here, made those pages twice as wide at the least as their widest control."""
    label.setSizePolicy(QSizePolicy.Ignored, label.sizePolicy().verticalPolicy())
    label.setToolTip(label.text())
    return label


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


PROJECT, EVERY, BASE = "project", "every", "base"
SCOPES = ((PROJECT, "This project"), (EVERY, "Every project"), (BASE, "Base ACE (read-only)"))


def selected_rows(view, proxy):
    """The model's rows selected in a table, in the order shown."""
    return [proxy.mapToSource(i).row() for i in sorted(view.selectionModel().selectedRows(),
                                                       key=lambda i: i.row())]


def selected_paths(view, proxy, model):
    out, seen = [], set()
    for r in selected_rows(view, proxy):
        p = model.tips[r]
        if p and p not in seen:
            seen.add(p)
            out.append(p)
    return out


OPEN_WEENIE = "Open in the Weenie panel"
MARK, UNMARK, DELETE, SHOW = "Mark as reference", "Unmark as reference", "Delete…", "Show in folder"
