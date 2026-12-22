"""The window of choices for a long list, and the cell editor that opens it (note 41).

His: on a weenie's property row for a property
`core.choices` names, the value cell holds a typed number and gains a "…" button; the
button opens this window. What it lists, and where his own values are kept, is
`core/choices.py`. In `core` because any panel with such a value could use it; the
Weenie panel's wiring (the "…" drawn in the cell, the cell's editor) is
`panels/weenie/common.py`.

The window (screen B of the mock-up): the title says what is chosen ("Choose a death
treasure type"); a search box; the filter pills (`choices.pills`); the table
(`choices.columns`); "Add your own…" and "Remove yours" at its foot, "Use
<number>" (the default button) and Cancel at the right. A double click on a row is "Use" on
that row. For a list of flags (ItemType's four) each row has a tick, "Use" gives the
ticked bits combined, a double click ticks or unticks, and bits of the value that no
row names are kept. Everything listed is built on the window's thread: at most 575
rows, from tables already in memory and the project scan's rows (nothing is read from
a project's folders here); its time to open is in the Weenie panel's notes.

"Remove yours" (also on a right click) takes one of his own values
out of the list, and is greyed on any other row; the Add window's Number, Name and Note,
a name needed, a number as decimal or 0x hex; for InventoryTreasureType the Add window
asks which table the value is in.

A suite replaces `run` (the one place a window is shown) and never sees a modal loop.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QDialog,
                               QFormLayout, QHBoxLayout, QHeaderView, QLineEdit,
                               QPushButton, QTableWidget, QTableWidgetItem, QToolButton,
                               QVBoxLayout, QWidget)

from . import choices as C
from . import flags as F
from . import prompts, rightclick, theme
from .roomy import Flow, button_row

USE = "Use {}"
USE_NONE = "Use"
ADD = "Add your own\u2026"
REMOVE = "Remove yours"
SEARCH = "Search"
DOTS = "\u2026"
ADD_TITLE = "Add your own"
TABLES = ("Death table", "Wielded table")


def run(window):
    """Show a window and wait for it; a suite replaces this."""
    return window.exec()


def number_of(text):
    """A whole number typed in decimal or 0x hex, else None."""
    t = str(text or "").strip()
    try:
        return int(t, 16) if t.lower().startswith("0x") else int(t)
    except ValueError:
        return None


class ChoiceWindow(QDialog):
    """The window. `chosen` is the number to use once it is accepted, else None."""

    def __init__(self, spec, make_rows, value=None, parent=None, bits=32):
        super().__init__(parent)
        self.spec, self.make_rows, self.bits = spec, make_rows, bits
        self.chosen = None
        self.value = value
        self.rows = []
        self.setWindowTitle(spec.title)
        v = QVBoxLayout(self)

        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        v.addWidget(self.search)

        pills = QWidget()
        flow = Flow(pills, gap=4)
        self.pill_group = QButtonGroup(self)
        self.pill_group.setExclusive(True)
        self.pills = {}
        for word in C.pills(spec):
            b = QPushButton(word)
            b.setCheckable(True)
            b.setFlat(False)
            self.pill_group.addButton(b)
            flow.addWidget(b)
            self.pills[word] = b
        self.pills[C.ALL].setChecked(True)
        for b in self.pills.values():
            b.toggled.connect(lambda on, *_a: on and self._filter())
        v.addWidget(pills)
        self._pills_box = pills
        self._lit()

        heads = C.columns(spec)
        self.table = QTableWidget(0, len(heads))
        self.table.setHorizontalHeaderLabels(list(heads))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setStretchLastSection(False)
        self.words_col = len(heads) - 2           # the widest: the name or what it rolls
        hh.setSectionResizeMode(self.words_col, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._picked)
        self.table.itemDoubleClicked.connect(self._double)
        self.table.itemChanged.connect(self._ticked)
        v.addWidget(self.table, 1)

        self.add_b = QPushButton(ADD)
        self.add_b.setAutoDefault(False)
        self.add_b.clicked.connect(self.add_own)
        self.remove_b = QPushButton(REMOVE)
        self.remove_b.setAutoDefault(False)
        self.remove_b.setToolTip("Take the value you added out of this list, for every project")
        self.remove_b.clicked.connect(self.remove_own)
        self.cancel_b = QPushButton("Cancel")
        self.cancel_b.setAutoDefault(False)
        self.cancel_b.clicked.connect(self.reject)
        self.use_b = QPushButton(USE_NONE)
        self.use_b.setDefault(True)
        self.use_b.clicked.connect(self.use)
        v.addLayout(button_row(self.use_b, self.cancel_b, left=(self.add_b, self.remove_b)))
        rightclick.attach(self.table, lambda hit: [self.remove_b] if hit is not None else [])
        # Return in the search box is "Use" on what is picked, as the default button
        self.search.returnPressed.connect(self.use)

        self._loading = False
        self.fill()
        self.resize(760, 520)

    # ---- the rows ----------------------------------------------------------------------
    def _lit(self):
        """The pill picked is filled in the frame's accent with its white words, as Save is. Only these buttons: the rule is on the box that holds them. The accent is the same
        in Night and Light (`theme.frame_colours`), so a change of theme needs no new rule; if the
        two ever differ, this must listen (`theme.listen`)."""
        c = theme.frame_colours()
        self._pills_box.setStyleSheet(
            f"QPushButton:checked {{ background-color: {c['accent']}; color: {c['accent_text']};"
            f" border: 1px solid {c['accent']}; border-radius: 3px; padding: 3px 10px; }}")

    def fill(self, keep=None):
        """List the rows again (after his own value is added or removed); `keep` is the
        number to pick, else the value the window was opened on."""
        self.rows = self.make_rows()
        self._loading = True
        t = self.table
        t.setSortingEnabled(False)
        t.setRowCount(len(self.rows))
        on = self._bits_on()
        pick = None
        want = self.value if keep is None else keep
        for i, r in enumerate(self.rows):
            num = QTableWidgetItem(str(r.number))
            num.setData(Qt.UserRole, i)
            if self.spec.flags:
                num.setFlags(num.flags() | Qt.ItemIsUserCheckable)
                num.setCheckState(Qt.Checked if r.number in on else Qt.Unchecked)
            t.setItem(i, 0, num)
            for c, text in enumerate(r.cells, 1):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                t.setItem(i, c, item)
            t.setItem(i, len(r.cells) + 1, QTableWidgetItem(r.where))
            if pick is None and want is not None and r.number == want:
                pick = i
        self._loading = False
        t.resizeColumnToContents(0)
        for c in range(1, t.columnCount()):
            if c != self.words_col:
                t.resizeColumnToContents(c)
        self._filter()
        if pick is not None:
            t.selectRow(pick)
            t.scrollToItem(t.item(pick, 0), QAbstractItemView.PositionAtCenter)
        self._picked()

    def _bits_on(self):
        if not self.spec.flags or self.value is None:
            return set()
        return {b for b, _n in F.set_bits(self.spec.enum, self.value)}

    def shown_rows(self):
        """The numbers of the rows not filtered out, top to bottom."""
        return [self.rows[i].number for i in range(len(self.rows)) if not self.table.isRowHidden(i)]

    def pill(self):
        b = self.pill_group.checkedButton()
        return b.text() if b is not None else C.ALL

    def _filter(self, *_a):
        words = self.search.text().strip().casefold().split()
        pill = self.pill()
        for i, r in enumerate(self.rows):
            text = r.text()
            hide = (pill != C.ALL and pill not in r.tags) or any(w not in text for w in words)
            self.table.setRowHidden(i, hide)
        self._picked()                       # a picked row filtered out is no longer what Use uses

    # ---- picking -----------------------------------------------------------------------
    def current(self):
        """The Row picked, or None."""
        sel = self.table.selectionModel().selectedRows()
        if not sel:
            return None
        i = sel[0].row()
        return self.rows[i] if 0 <= i < len(self.rows) and not self.table.isRowHidden(i) else None

    def combined(self):
        """For a list of flags: the ticked bits, with the value's bits no row names."""
        total = F.leftover(self.spec.enum, self.value) if self.value is not None else 0
        for i, r in enumerate(self.rows):
            item = self.table.item(i, 0)
            if item is not None and item.checkState() == Qt.Checked:
                total |= r.number
        return F.to_column(total, self.bits, True)

    def _picked(self):
        r = self.current()
        self.remove_b.setEnabled(r is not None and r.custom is not None)
        if self.spec.flags:
            self.use_b.setText(USE.format(self.combined()))
            self.use_b.setEnabled(True)
            return
        self.use_b.setText(USE.format(r.number) if r is not None else USE_NONE)
        self.use_b.setEnabled(r is not None)

    def _ticked(self, item):
        if self._loading or not self.spec.flags or item.column() != 0:
            return
        self._picked()

    def _double(self, item):
        if self.spec.flags:
            first = self.table.item(item.row(), 0)
            first.setCheckState(Qt.Unchecked if first.checkState() == Qt.Checked else Qt.Checked)
            return
        self.table.selectRow(item.row())
        self.use()

    def use(self):
        if self.spec.flags:
            self.chosen = self.combined()
            self.accept()
            return
        r = self.current()
        if r is None:
            return
        self.chosen = r.number
        self.accept()

    # ---- his own -----------------------------------------------------------------------
    def add_own(self):
        box = AddWindow(self.spec, self)
        if not run(box) or box.answer is None:
            return None
        list_name, number, name, note = box.answer
        try:
            C.add(list_name, number, name, note)
        except OSError as err:
            prompts.warn(self, ADD_TITLE, f"Not added: {C.path()} "
                                          f"could not be written ({err.strerror or err}).")
            return None
        self.pills[C.ALL].setChecked(True)
        self.search.clear()
        self.fill(keep=number)
        for i, r in enumerate(self.rows):
            if r.number == number and r.custom == list_name:
                self.table.selectRow(i)
                break
        return number

    def remove_own(self):
        r = self.current()
        if r is None or r.custom is None:
            return
        try:
            C.remove(r.custom, r.number)
        except OSError as err:
            prompts.warn(self, REMOVE, f"Not removed: the file could not be written ({err.strerror or err}).")
            return
        self.fill(keep=-1)


class AddWindow(QDialog):
    """Number, Name and Note (and, for InventoryTreasureType, which table); OK and Cancel.
    `answer` is (list name, number, name, note) once OK."""

    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.answer = None
        self.setWindowTitle(ADD_TITLE)
        v = QVBoxLayout(self)
        form = QFormLayout()
        self.number = QLineEdit()
        self.number.setPlaceholderText("e.g. 3001 or 0xBB9")
        self.name = QLineEdit()
        self.note = QLineEdit()
        self.note.setPlaceholderText("optional")
        form.addRow("Number", self.number)
        form.addRow("Name", self.name)
        form.addRow("Note", self.note)
        self.table = None
        if spec.kind == "inventory":
            self.table = QComboBox()
            self.table.addItems(list(TABLES))
            form.addRow("Table", self.table)
        v.addLayout(form)
        cancel = QPushButton("Cancel")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Add")
        ok.setDefault(True)
        ok.clicked.connect(self.take)
        self.ok = ok
        v.addLayout(button_row(ok, cancel))
        self.setToolTip("Kept for every project, in the toolkit's own data folder")
        self.setMinimumWidth(360)

    def take(self):
        n = number_of(self.number.text())
        if n is None:
            prompts.warn(self, ADD_TITLE, f'"{self.number.text().strip()}" is not a number.')
            return None
        name = self.name.text().strip()
        if not name:
            prompts.warn(self, ADD_TITLE, "Give it a name.")
            return None
        lists = self.spec.lists
        list_name = lists[self.table.currentIndex()] if self.table is not None else lists[0]
        self.answer = (list_name, n, name, self.note.text().strip())
        self.accept()
        return self.answer


class ChoiceEdit(QWidget):
    """What sits in the cell while it is edited: the number typed, and the "…" button
    that opens the window. For a list of flags the field also reads the enum's names, as
    the tick list in the cell did (`core.flags.read`); `value()` and `problem` are then
    `core.flagpicker.FlagEdit`'s, so `flagpicker.put` takes it."""

    picked = Signal(object)

    def __init__(self, spec, opener, parent=None, bits=32):
        super().__init__(parent)
        self.spec, self.opener, self.width = spec, opener, bits
        self.enum_name = spec.enum
        self.field = QLineEdit()
        self.button = QToolButton()
        self.button.setText(DOTS)
        self.button.setToolTip(spec.title)
        self.button.clicked.connect(self.open)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.field, 1)
        lay.addWidget(self.button)
        self.setFocusProxy(self.field)
        self.problem = ""

    def text(self):
        return self.field.text().strip()

    def value(self):
        """For flags: the number typed or the names typed, None when blank (and when it
        reads as neither, with `problem` saying why). Otherwise the number typed, or None."""
        if self.spec.flags:
            got, self.problem = F.read(self.enum_name, self.field.text())
            return None if got is None else F.to_column(got, self.width, True)
        self.problem = ""
        return number_of(self.field.text())

    def set_value(self, value):
        self.field.setText("" if value is None else str(value))

    def open(self):
        """The window, opened on what the field holds; its choice into the field."""
        got = self.opener(self.value() if self.text() else None)
        if got is not None:
            self.set_value(got)
            self.picked.emit(got)
        return got


def choose(spec, make_rows, value=None, parent=None, bits=32):
    """Open the window on `value`; the number chosen, or None."""
    box = ChoiceWindow(spec, make_rows, value, parent, bits=bits)
    run(box)
    return box.chosen
