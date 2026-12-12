"""The "Use on the open weenie" window: which open weenie tabs a treasure table's type goes on (step 8
of the window's rebuild, piece 3, "go" and "good to build").

A Treasure table tab's button asks the shell (`core.handoff.send_use_on_weenies`); with one weenie tab
open nothing is asked, with none the status bar says so, and with several this small window asks. Its
words: "Put wielded treasure table [type] on which open weenies?" (a death row: "death treasure table");
under it a list, a tick for each open weenie tab and its words "[WCID] [name]" (a new NPC's tab reads as
its tab's title); the weenie tab shown last is ticked and first; a weenie that already points at a table
of this kind has small muted words at the right, "has [type] now"; under the list "All" and "None" and,
at the right, "N of M ticked"; the line "It is set on each tab as an edit, not saved there: one Undo step
a tab."; OK and Cancel, OK greyed while nothing is ticked.

In `core`, as `core.treasurenew` is, so the shell imports no panel's code. Where the work happens: on
screen; a row is a line of words the shell has already made.

the muted words are the palette's secondary grey (`core.theme.secondary_colour`);
the list has no header and no grid; the window opens as wide as its words need and no wider.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from core import theme

TITLE = "Use on the open weenie"
ASK = "Put {what} on which open weenies?"
ALL, NONE = "All", "None"
COUNT = "{n} of {m} ticked"
LINE = "It is set on each tab as an edit, not saved there: one Undo step a tab."
OK, CANCEL = "OK", "Cancel"
WIDEST = 640      # the most the list's words are made wide for


class UseWindow(QDialog):
    """`what` ("wielded treasure table 5921"), `rows` [{"id", "text", "has"}] in the order shown, the first
    ticked. `answer` is the list of ticked ids, in the order shown, once OK."""

    def __init__(self, what, rows, parent=None):
        super().__init__(parent)
        self.rows, self.answer = list(rows), None
        self.setWindowTitle(TITLE)
        v = QVBoxLayout(self)
        self.ask = QLabel(ASK.format(what=what))
        self.ask.setWordWrap(True)
        v.addWidget(self.ask)
        self.table = QTableWidget(len(self.rows), 2)
        self.table.horizontalHeader().hide()
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.StrongFocus)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        grey = theme.secondary_colour(self.table.palette())
        for i, r in enumerate(self.rows):
            it = QTableWidgetItem(r["text"])
            it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            it.setCheckState(Qt.Checked if i == 0 else Qt.Unchecked)
            it.setToolTip(r["text"])
            self.table.setItem(i, 0, it)
            has = QTableWidgetItem(r.get("has") or "")
            has.setFlags(Qt.ItemIsEnabled)
            has.setForeground(grey)
            has.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(i, 1, has)
        v.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.all_btn, self.none_btn = QPushButton(ALL), QPushButton(NONE)
        self.all_btn.clicked.connect(lambda: self._set_all(True))
        self.none_btn.clicked.connect(lambda: self._set_all(False))
        self.count = QLabel("")
        row.addWidget(self.all_btn)
        row.addWidget(self.none_btn)
        row.addStretch(1)
        row.addWidget(self.count)
        v.addLayout(row)
        self.line = QLabel(LINE)
        self.line.setWordWrap(True)
        v.addWidget(self.line)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.ok = QPushButton(OK)
        self.ok.setDefault(True)
        self.ok.clicked.connect(self._done)
        self.cancel = QPushButton(CANCEL)
        self.cancel.clicked.connect(self.reject)
        buttons.addWidget(self.ok)
        buttons.addWidget(self.cancel)
        v.addLayout(buttons)
        self.table.itemChanged.connect(lambda _i: self._check())
        self._check()
        self.table.resizeRowsToContents()
        self._fit()

    def _fit(self):
        """As tall as the rows need (eight at most, then it scrolls; three at least) and as wide as the
        longest words need (up to WIDEST), measured in the window's own font."""
        n = len(self.rows)
        rh = self.table.rowHeight(0) if n else 24
        frame = 2 * self.table.frameWidth()
        self.table.setFixedHeight(min(n, 8) * rh + frame)
        fm = self.table.fontMetrics()
        left = max((fm.horizontalAdvance(r["text"]) for r in self.rows), default=0) + 40
        right = max((fm.horizontalAdvance(r.get("has") or "") for r in self.rows), default=0) + 16
        self.table.setMinimumWidth(min(left + right + 24, WIDEST))
        self.layout().activate()
        hint = self.sizeHint()
        words = max(fm.horizontalAdvance(self.ask.text()), fm.horizontalAdvance(self.line.text())) + 40
        self.resize(max(hint.width(), min(words, WIDEST + 40)), hint.height())     # the two sentences on one line each
        self.table.setMinimumHeight(min(n, 3) * rh + frame)
        self.table.setMaximumHeight(n * rh + frame)

    def ticked(self):
        """The ids ticked, in the order shown."""
        return [r["id"] for i, r in enumerate(self.rows) if self.table.item(i, 0).checkState() == Qt.Checked]

    def _set_all(self, on):
        self.table.blockSignals(True)
        for i in range(len(self.rows)):
            self.table.item(i, 0).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.table.blockSignals(False)
        self._check()

    def _check(self):
        n = len(self.ticked())
        self.count.setText(COUNT.format(n=n, m=len(self.rows)))
        self.ok.setEnabled(n > 0)
        return n > 0

    def _done(self):
        if self._check():
            self.answer = self.ticked()
            self.accept()


def ask_use(parent, what, rows):
    """Show the window; the ticked ids once OK, else None."""
    box = UseWindow(what, rows, parent)
    box.exec()
    return box.answer
