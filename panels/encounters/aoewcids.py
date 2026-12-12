"""The AoE page's WCIDs: which WCID each file of the pattern is
given, the starting WCID, and a WCID set by hand (`Wcids`, a part of `PatternPage`).

the decision: the user can see which WCIDs the pattern has been given and choose the starting WCID; both in
the Inspector (the right pane), a heading of its own; each file the pattern writes (hot spot, each
generator, controller) gets a WCID automatically, counting up from the starting WCID; any can be reassigned
by hand; the heading warns when a WCID is already used by an existing weenie in the project or the library.

How: the pattern is built by `patterns.build_numbered` - with no starting WCID ("The project's next free",
the box at 0) the numbers are the project's next free by kind, as before this heading; with one, they count
up from it past every number taken (`Draft.take_wcid` with `first_wcid`). A number typed into a row's WCID
cell is that file's from then on (its role is the key, `patterns.roles_of`), kept out of the counting, and
every reference to the file follows it; an emptied cell gives the file back to the counting. Two rows are
never given one number by hand (refused as typed). A number another weenie has (`patterns.wcid_used`) is
said on its row and under "To know" (the page's warnings, the dock's Problems), and does not stop the write.
The starting WCID and the numbers set by hand are part of the form, so Undo takes them back.

A project switch keeps the starting WCID and the numbers set by hand as they
are. Any file numbered outside the ranges of the project now current is warned of (`OUTSIDE`): a line under the
heading's own, first under "To know" (the dock's Problems, the status line) and at the top of Save's question,
naming the project, its ranges and the numbers outside. It never stops the write, and goes once every number is
inside. the words and the three places, and that the warning is the same whether the numbers
came from a switch or were typed under the project.
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QFormLayout, QHeaderView, QLabel, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core.encounter import patterns as PT
from core.projects import alias_warning
from core.roomy import loose

WCIDS_TAB = "WCIDs"
START_WORDS = "Starting WCID"
START_AUTO = "The project's next free"
TIP_START = ("The first WCID the pattern's files are given; each next file takes the next free number after it. "
             "At 0: " + START_AUTO + " WCID of each kind, as the project's bands give them")
COLUMNS = ("File", "WCID", "Note")
TIP_CELL = ("Type a WCID to give this file that number; empty the cell to give it back to the counting from the "
            "starting WCID")
BY_HAND = "set by hand"
LINE_READY = "{n} file(s), {how}. Double-click a WCID to set it by hand."
HOW_AUTO = "numbered as the project's next free WCIDs"
HOW_START = "numbered up from {start}"
LINE_NONE = "No files yet: {why}"
USED = "WCID {wcid} ({role}) is {who}."
NOT_NUMBER = "Not a WCID: {text}. A WCID is a whole number from 1 to 2147483647."
TWICE = "WCID {wcid} is set by hand for {other} already: two files cannot share one."
OUTSIDE = ("Outside project {project}'s WCID ranges ({ranges}): {numbers}. Save still writes them there; for "
           "numbers inside, set the Starting WCID to one in the ranges (or 0, the project's next free) and change or "
           "empty the WCIDs set by hand.")
MOST = 2147483647


class Wcids:
    def _wcid_page(self):
        """The WCIDs heading: the starting WCID, a line, and a row a file (what it is, its WCID, a note)."""
        page = self.wcid_page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(2, 2, 2, 2)
        form = QFormLayout()
        self.wcid_start = QSpinBox()
        self.wcid_start.setRange(0, MOST)
        self.wcid_start.setSpecialValueText(START_AUTO)
        self.wcid_start.setToolTip(TIP_START)
        self.wcid_start.valueChanged.connect(lambda _v: self.changed())
        form.addRow(START_WORDS, self.wcid_start)
        lay.addLayout(form)
        self.wcid_line = loose(QLabel(""))
        self.wcid_line.setWordWrap(True)
        lay.addWidget(self.wcid_line)
        t = self.wcid_table = QTableWidget(0, len(COLUMNS))
        t.setHorizontalHeaderLabels(list(COLUMNS))
        t.verticalHeader().hide()
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        t.itemChanged.connect(self._wcid_typed)
        lay.addWidget(t, 1)
        return page

    def build_made(self, d, spec):
        """The pattern built in `d` with its WCIDs as this heading gives them (`patterns.build_numbered`)."""
        return PT.build_numbered(d, spec, self.wcid_start.value() or None, self.wcid_hand)

    def wcid_rows(self):
        """[(role, WCID, note)] as the heading shows them."""
        t = self.wcid_table
        return [(t.item(r, 0).data(Qt.UserRole), int(t.item(r, 1).text()) if t.item(r, 1).text().isdigit() else None,
                 t.item(r, 2).text()) for r in range(t.rowCount())]

    def start_wcid(self):
        """The starting WCID the pattern uses, for the tab bar: the typed one; at 0, the lowest WCID the pattern
        just built was given that was not set by hand (the project's next free, read from the pattern built in
        a draft, so nothing is written). None while no file is shown and none is typed."""
        typed = self.wcid_start.value()
        if typed:
            return typed
        free = [w for r, w, _n in self.wcid_rows() if w and r not in self.wcid_hand]
        return min(free) if free else None

    def show_wcids(self, d, why=""):
        """The heading filled from the pattern just built in `d` (`self.made`), or emptied with `why`. Returns
        the warnings of WCIDs already used, for "To know"; the one of numbers outside the project's ranges is kept
        in `wcid_outside`, which `refresh` puts first."""
        t = self.wcid_table
        warn, rows = [], []
        if self.made is not None and d is not None:
            P = getattr(self.panel, "projects", None)
            for role, w in PT.roles_of(self.made):
                who = PT.wcid_used(w, P)
                if who:
                    warn.append(USED.format(wcid=w, role=role, who=who))
                alias = alias_warning(w)          # read by ACE's recipes as a stock item (core.projects)
                if alias:
                    warn.append(alias)
                notes = ([BY_HAND] if role in self.wcid_hand else []) + ([who] if who else []) \
                    + ([alias] if alias else [])
                name = d.weenies[w].name if w in d.weenies else ""
                rows.append((role, f"{role}: {name}" if name else role, w, "; ".join(notes)))
        t.blockSignals(True)
        try:
            t.setRowCount(len(rows))
            for r, (role, words, w, note) in enumerate(rows):
                what = QTableWidgetItem(words)
                what.setData(Qt.UserRole, role)
                what.setFlags(what.flags() & ~Qt.ItemIsEditable)
                num = QTableWidgetItem(str(w))
                num.setToolTip(TIP_CELL)
                said = QTableWidgetItem(note)
                said.setFlags(said.flags() & ~Qt.ItemIsEditable)
                said.setToolTip(note)
                for c, it in enumerate((what, num, said)):
                    t.setItem(r, c, it)
        finally:
            t.blockSignals(False)
        self.wcid_outside = self._outside([w for _r, _words, w, _n in rows])
        start = self.wcid_start.value()
        self.wcid_line.setText((LINE_READY.format(n=len(rows), how=HOW_START.format(start=start) if start
                                                  else HOW_AUTO) if rows else LINE_NONE.format(why=why or "-"))
                               + ("\n" + self.wcid_outside if self.wcid_outside else ""))
        return warn

    def _outside(self, numbers):
        """The warning of the numbers given that are outside the current project's WCID ranges, or "". A project with no ranges is said by the write itself."""
        P = getattr(self.panel, "projects", None)
        name = self.project_name()
        reg = getattr(P, "registry", None)
        project = reg.find(name) if reg is not None and name else None
        if project is None or not project.ranges:
            return ""
        out = sorted({w for w in numbers if w is not None and not project.holds(w)})
        if not out:
            return ""
        runs = []
        for w in out:
            if runs and w == runs[-1][1] + 1:
                runs[-1][1] = w
            else:
                runs.append([w, w])
        shown = sorted(project.ranges, key=lambda r: (r.first, r.last))
        return OUTSIDE.format(project=name, ranges=", ".join(f"{r.first}-{r.last}" for r in shown),
                              numbers=", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs))

    def _wcid_typed(self, item):
        """A WCID typed into a row: that file's from now on; emptied, back to the counting. The table is filled
        again only once the cell's own signal is over (a timer of 0): its items are replaced by the filling."""
        role = self.wcid_table.item(item.row(), 0).data(Qt.UserRole) if item.column() == 1 else None
        if role is None:
            return
        typed = item.text()
        text = typed.strip().replace(",", "")
        if not text:
            self.wcid_hand.pop(role, None)
        else:
            if not text.isdigit() or not 0 < int(text) <= MOST:
                self._refused(NOT_NUMBER.format(text=typed))
                return
            n = int(text)
            shown = {r for r, _w, _n in self.wcid_rows()}
            other = next((r for r, w in self.wcid_hand.items() if w == n and r != role and r in shown), None)
            if other is not None:
                self._refused(TWICE.format(wcid=n, other=other))
                return
            self.wcid_hand[role] = n
        QTimer.singleShot(0, self.changed)

    def _refused(self, why):
        """A WCID refused as typed: said, and the cell put back as it was (the page shown again, then said)."""
        self.say(why)
        QTimer.singleShot(0, lambda: (self.refresh(), self.say(why)))
