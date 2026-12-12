"""The dialogs behind the panel's questions about numbers: a WCID range
(`RangeDialog`, with its explanation that can be turned off), a recipe id or
treasure type range (`RecipeRangeDialog`), a project adopting a content folder
(`AdoptDialog`), and a treasure type range divided into named bands
(`TreasureBandsDialog`), with the lines they show.

Split out of `view.py` with no change in behaviour (`view.py`'s docstring says how
the panel works and which module holds what).
"""
import os
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from core import prompts
from core import projects as pj
from core import windowfit
from core.roomy import Flow

from .common import DONT_SHOW, RANGE_NOTE


def range_lines(survey):
    """Every range of every project and the gaps between, one line each: what the
    range dialog shows while a range is typed."""
    out = []
    for row in survey.all_ranges():
        if row[0] == "free":
            out.append(f"free: {row[1]:,} to {row[2]:,}")
        else:
            _k, pname, r, used = row
            out.append(f"{r.first:,} to {r.last:,}   {pname}" + (f" ({r.note})" if r.note else "")
                       + f"   {used:,} of {r.size:,} taken")
    return out


def range_note(top):
    """What a WCID is and why a project has a range, at the head of the range window. `top` is the highest WCID ACE's own weenies
    use, read from the built-in library (`stock_top`); with none the sentence about
    it is left out, never guessed. It is a fact about the shipped library's data, not
    a rule of ACE's code, which sets no limit and reserves no numbers."""
    parts = ["A WCID is the number the server knows a weenie by.",
             "A project's new weenies take their numbers from a range of its own."]
    if top:
        parts.append(f"ACE's own weenies use numbers up to {top:,}: pick a block above that.")
    return " ".join(parts)


class RangeDialog(QDialog):
    """First, last and a note. Numbers are typed, since a WCID can be larger than
    a spin box holds; what is wrong with them is said by core.projects. Under
    them, every range of every project, and - as he types - which of them the
    numbers typed would overlap (`check(first, last)` gives the sentence).

    `explain` is the short explanation at the head (`range_note`), given only while
    it is still shown (`core/prompts.py`, `RANGE_NOTE`) and with a tick "Don't show
    this again" under it: ticked, it is turned off when the window is closed with OK;
    Cancel takes back the tick with everything else. The window is made wide enough, from the font's own measure, for it
    to take three lines - and no wider than nine tenths of the screen it opens on, the explanation taking more lines there.

    While the numbers cannot be kept (`core.projects.typed_range_fault`: the end below
    the start, a number that does not read) the reason is said and OK is not offered;
    for an end that seems to have lost a zero, "Use … to …" puts in the range most
    likely meant (`space`: which numbers a range may hold)."""

    def __init__(self, parent=None, start=None, lines=(), check=None, choose=None, explain="", space=pj.WCIDS,
                 limits=None, hold=None):
        super().__init__(parent)
        self.hold = hold             # (first, last) as typed -> why they may not be kept ("" if they may): the floor
        self.setWindowTitle("WCID range")
        self.space, self.box, self.meant = space, None, None
        self.choose = choose                     # asks for a colour: "#rrggbb" or None
        self.colour = start[3] if start and len(start) > 3 else ""
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.explain = self.dont = None
        if explain:
            self.explain = QLabel(explain)
            self.explain.setWordWrap(True)
            self.dont = QCheckBox(DONT_SHOW)
            self.dont.setToolTip("Turn it back on in Help \u25b8 Confirmation prompts")
            form.addRow(self.explain)
            form.addRow(self.dont)
        self.first, self.last, self.note = QLineEdit(), QLineEdit(), QLineEdit()
        self.check = check
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setMinimumHeight(40)
        self.use = meant_button(self)
        self.taken = QPlainTextEdit("\n".join(lines) or "No project has a range yet.")
        self.taken.setReadOnly(True)
        self.taken.setMinimumHeight(120)
        self.first.textChanged.connect(self._typed)
        self.last.textChanged.connect(self._typed)
        hexed = space == pj.CLOTHING_IDS          # typed in hex, with or without 0x
        if start:
            self.first.setText(_typed_text(space, start[0]))
            self.last.setText(_typed_text(space, start[1]))
            self.note.setText(start[2])
        self.first.setPlaceholderText("for example 10000100 (hex)" if hexed else "for example 12000000")
        self.limit_line = None
        if limits:                  # what ACE accepts less what Base ACE uses (`projectblocks.limits`), as New project ranges says it
            (lo, hi), line, tip = limits
            self.first.setPlaceholderText(lo)
            self.last.setPlaceholderText(hi)
            for box in (self.first, self.last):
                box.setToolTip(tip)
            self.limit_line = QLabel(line)
            self.limit_line.setWordWrap(True)
            self.limit_line.setStyleSheet("color: gray;")
            self.limit_line.setToolTip(tip)
        self.note.setPlaceholderText("what this range is for: \"Bosses\"")
        form.addRow("First (hex)" if hexed else "First WCID", self.first)
        form.addRow("Last (hex)" if hexed else "Last WCID", self.last)
        if self.limit_line is not None:
            form.addRow(self.limit_line)
        form.addRow("Name (optional)", self.note)
        self.swatch = QPushButton()
        self.swatch.setToolTip("A colour for this range on the Ranges map; none keeps its project's colour")
        self.swatch.clicked.connect(self.pick_colour)
        self.plain = QPushButton("Use the project's colour")
        self.plain.clicked.connect(self.clear_colour)
        # one row whatever the window's width: in a Flow, with the explanation hidden
        # (and the window narrower), "Use the project's colour" fell to a row of its own
        row = QWidget()
        rlay = QHBoxLayout(row)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.addWidget(self.swatch)
        rlay.addWidget(self.plain)
        rlay.addStretch(1)
        form.addRow("Colour (optional)", row)
        self._shown()
        form.addRow(self.verdict)
        form.addRow(self.use)
        form.addRow(QLabel("Ranges every project has, and the gaps between them"))
        form.addRow(self.taken)
        self.box = box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)
        self._typed()
        if self.explain is not None:
            self._room(form, explain)

    def _room(self, form, text):
        """Wide enough that `text` takes three lines (a third of its length in this font,
        and a tenth over for where the lines break), and tall enough for them: a wrapped
        label's least height would otherwise follow the width the window is given."""
        m = form.contentsMargins()
        across = int(self.fontMetrics().horizontalAdvance(text) * 0.37) + m.left() + m.right()
        across = min(across, int(windowfit.area_at(QPoint(-1, -1), self).width() * 0.9))   # never wider than the screen it opens on: more lines then
        self.setMinimumWidth(max(self.minimumSizeHint().width(), across))
        self.explain.setMinimumHeight(self.explain.heightForWidth(across - m.left() - m.right()))

    def done(self, result):
        if result == QDialog.Accepted and self.dont is not None and self.dont.isChecked():
            prompts.set_asked(RANGE_NOTE, False)
        super().done(result)

    def values(self):
        return self.first.text(), self.last.text(), self.note.text(), self.colour

    def _shown(self):
        self.swatch.setText(f"Colour… ({self.colour})" if self.colour else "Colour…")
        self.swatch.setStyleSheet(f"border-left: 14px solid {self.colour};" if self.colour else "")
        self.plain.setEnabled(bool(self.colour))

    def pick_colour(self):
        got = self.choose(self.colour) if self.choose else None
        if got:
            self.colour = got
            self._shown()

    def clear_colour(self):
        self.colour = ""
        self._shown()

    def _typed(self):
        first, last = self.first.text().strip(), self.last.text().strip()
        fault, self.meant = pj.typed_range_fault(first, last, self.space, ("first number", "last number")
                                                 if self.space == pj.CLOTHING_IDS else ("first WCID", "last WCID"))
        if not fault and self.hold is not None and first and last:
            fault = self.hold(first, last)           # below the floor: said, and OK not offered
        if fault or self.check is None or not first or not last:
            self.verdict.setText(fault)
        else:
            self.verdict.setText(self.check(first, last))
        offer(self, fault, first and last)

    def use_meant(self):
        if self.meant:
            self.first.setText(str(self.meant[0]))
            self.last.setText(str(self.meant[1]))


def _typed_text(space, n):
    """A range's number put back in the box to be changed: ClothingBase ids in hex (read in hex
    again), the rest as they were."""
    try:
        return pj.number_text(space, int(n)) if space == pj.CLOTHING_IDS else str(n)
    except (TypeError, ValueError):
        return str(n)


def meant_button(dlg):
    """"Use 1,500,000 to 15,000,000": under a range window's verdict, shown only while
    there is a range most likely meant (`dlg.meant`), and putting it in when pressed."""
    use = QPushButton()
    use.setToolTip("Put in the range most likely meant: an end that seems to have lost a zero")
    use.clicked.connect(dlg.use_meant)
    use.hide()
    return use


def offer(dlg, fault, filled):
    """OK only for numbers that can be kept (both boxes filled, nothing wrong); the
    "Use …" button only while a range is most likely meant."""
    if dlg.box is not None:
        dlg.box.button(QDialogButtonBox.Ok).setEnabled(bool(filled) and not fault)
    dlg.use.setVisible(dlg.meant is not None)
    if dlg.meant is not None:
        dlg.use.setText(f"Use {dlg.meant[0]:,} to {dlg.meant[1]:,}")


def stock_use_text(stock, first, last, what, noun, space=pj.WCIDS):
    """"ACE's own <what> use 25 of these <noun> (9,000 to 9,024)." for the ids of
    `stock` between the typed numbers, "" when none or when they are not numbers
    (what is wrong with them the window says itself, `typed_range_fault`). Informs only.
    `space` says how the numbers are typed and shown: ClothingBase ids in hex."""
    try:
        a, b = pj.parse_number(space, first), pj.parse_number(space, last)
    except pj.ProjectError:
        return ""
    held = sorted(i for i in stock if a <= i <= b)
    if not held:
        return ""
    span = (pj.number_text(space, held[0]) if len(held) == 1
            else f"{pj.number_text(space, held[0])} to {pj.number_text(space, held[-1])}")
    return f"ACE's own {what} use {len(held):,} of these {noun} ({span})."


def hardcoded_use_text(first, last):
    """"N of these ids are ones ACE's own code loads by number (3,844 to 9,133)." for the recipe ids typed,
    "" when none, when they are not numbers or when the warning is turned off.
    Informs only: the range is added all the same."""
    try:
        a, b = pj.parse_wcid(first), pj.parse_wcid(last)
    except pj.ProjectError:
        return ""
    held = sorted(i for i in pj.recipehardcoded.HARDCODED if a <= i <= b)
    if not held or not pj.recipe_warning_on():
        return ""
    span = " to ".join(f"{i:,}" for i in sorted({held[0], held[-1]}))
    return (f"{len(held):,} of these ids are ones ACE's own code loads by number for a stock dye, salvage or "
            f"tinkering item ({span}); a recipe with one changes what that item does, and the next free id "
            "avoids them.")


class AdoptDialog(QDialog):
    """"Adopt the content folder…": each folder found, a tick box each, all ticked
    to begin. A row shows the folder's own name (the whole path is its tooltip, so
    a long path cannot widen the panel); `ticked()` gives the paths ticked and
    `set_ticked(names)` ticks exactly the folders with those names."""

    def __init__(self, parent, found):
        super().__init__(parent)
        self.setWindowTitle("Adopt the content folder")
        lay = QVBoxLayout(self)
        head = QLabel("Make a project of each ticked folder, named for it. Nothing on disk changes.")
        head.setWordWrap(True)
        lay.addWidget(head)
        self.list = QListWidget()
        self.list.setMinimumHeight(120)
        for path in found:
            item = QListWidgetItem(os.path.basename(os.path.normpath(path)))
            item.setToolTip(path)
            item.setData(Qt.UserRole, path)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.list.addItem(item)
        lay.addWidget(self.list, 1)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def _items(self):
        return [self.list.item(i) for i in range(self.list.count())]

    def names(self):
        """The folders' names, in the order shown."""
        return [i.text() for i in self._items()]

    def ticked(self):
        return [i.data(Qt.UserRole) for i in self._items() if i.checkState() == Qt.Checked]

    def set_ticked(self, names):
        for i in self._items():
            i.setCheckState(Qt.Checked if i.text() in names else Qt.Unchecked)


class TreasureBandsDialog(QDialog):
    """A treasure range's bands as rows: a name of his own, first and last type.
    There are no kinds of treasure table, so a band is only named numbers ("Town
    criers", "Bosses"). OK is offered only while `core.projects.check_bands`
    (named) accepts the rows; `holding(first, last)` says how many of the
    project's wielded tables a band already holds."""

    def __init__(self, parent, rng, holding=None):
        super().__init__(parent)
        self.setWindowTitle("Treasure bands")
        self.range, self.holding = rng, holding
        lay = QVBoxLayout(self)
        head = QLabel(f"Bands of the treasure types {rng.text()}: {rng.size:,} numbers. Name each "
                      "band for what its tables are for; what no band covers stays unassigned.")
        head.setWordWrap(True)
        head.setFixedHeight(54)
        lay.addWidget(head)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "First type", "Last type"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(120)
        self.table.itemChanged.connect(lambda *_: self._changed())
        lay.addWidget(self.table, 1)
        bar = QWidget()
        flow = Flow(bar)
        self.add_button, self.remove_button = QPushButton("Add band"), QPushButton("Remove band")
        self.add_button.setToolTip("A new row, over the first numbers no band covers")
        self.remove_button.setToolTip("Take the picked row away; the numbers become unassigned")
        self.add_button.clicked.connect(lambda: self.add_row())
        self.remove_button.clicked.connect(self.remove_row)
        flow.addWidget(self.add_button)
        flow.addWidget(self.remove_button)
        lay.addWidget(bar)
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setFixedHeight(54)
        lay.addWidget(self.verdict)
        self.box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.box.accepted.connect(self.accept)
        self.box.rejected.connect(self.reject)
        lay.addWidget(self.box)
        for b in rng.bands:
            self._row(b.kind, b.first, b.last)
        self._changed()

    def _row(self, name, first, last):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, value in ((0, name), (1, first), (2, last)):
            self.table.setItem(r, c, QTableWidgetItem(str(value)))
        return r

    def add_row(self, name="New band"):
        """A new band over the first stretch no row covers (the whole range when
        nothing can be read from the rows)."""
        first, last = self.range.first, self.range.last
        try:
            have = sorted((b.first, b.last) for b in self.read())
            first = next((c for c in [self.range.first] + [b + 1 for _a, b in have]
                          if c <= self.range.last and not any(a <= c <= b for a, b in have)), first)
            last = min([a - 1 for a, _b in have if a > first] + [self.range.last])
        except pj.ProjectError:
            pass
        row = self._row(name, first, last)
        self.table.setCurrentCell(row, 0)
        self._changed()

    def remove_row(self):
        row = self.table.currentRow()
        if row < 0:
            row = self.table.rowCount() - 1
        if row >= 0:
            self.table.removeRow(row)
            self._changed()

    def read(self):
        out = []
        for r in range(self.table.rowCount()):
            cell = [self.table.item(r, c).text() if self.table.item(r, c) is not None else ""
                    for c in (0, 1, 2)]
            out.append(pj.Band(pj.parse_wcid(cell[1], "first type"), pj.parse_wcid(cell[2], "last type"),
                               cell[0]))
        return out

    def values(self):
        """The bands to keep, checked: raises ProjectError with the reason."""
        return pj.check_bands(self.range, self.read(), named=True)

    def _changed(self):
        try:
            bands = self.values()
        except pj.ProjectError as err:
            self.verdict.setText(str(err))
            self.box.button(QDialogButtonBox.Ok).setEnabled(False)
            return
        self.box.button(QDialogButtonBox.Ok).setEnabled(True)
        left = self.range.size - sum(b.size for b in bands)
        held = [f"{b.kind}: {self.holding(b.first, b.last):,} table(s)" for b in bands] if self.holding else []
        self.verdict.setText((f"{len(bands)} band(s); {left:,} of {self.range.size:,} numbers unassigned."
                              if bands else "No bands: the range is undivided.")
                             + (" " + "; ".join(held) + "." if held else ""))
