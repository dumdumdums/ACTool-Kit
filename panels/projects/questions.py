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
    to take three lines - and no wider than nine tenths of the screen it opens on, the explanation taking more lines there."""

    def __init__(self, parent=None, start=None, lines=(), check=None, choose=None, explain=""):
        super().__init__(parent)
        self.setWindowTitle("WCID range")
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
        self.taken = QPlainTextEdit("\n".join(lines) or "No project has a range yet.")
        self.taken.setReadOnly(True)
        self.taken.setMinimumHeight(120)
        self.first.textChanged.connect(self._typed)
        self.last.textChanged.connect(self._typed)
        if start:
            self.first.setText(str(start[0]))
            self.last.setText(str(start[1]))
            self.note.setText(start[2])
        self.first.setPlaceholderText("for example 12000000")
        self.note.setPlaceholderText("what this range is for: \"Bosses\"")
        form.addRow("First WCID", self.first)
        form.addRow("Last WCID", self.last)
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
        form.addRow(QLabel("Ranges every project has, and the gaps between them"))
        form.addRow(self.taken)
        self._typed()
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)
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
        if self.check is None or not first or not last:
            self.verdict.setText("")
        else:
            self.verdict.setText(self.check(first, last))


def recipe_range_lines(survey):
    """Every project's recipe id ranges, one line each, for the recipe range dialog."""
    return [f"{r.first:,} to {r.last:,}   {p.name}" + (f" ({r.note})" if r.note else "")
            for p in survey.projects for r in sorted(p.recipe_ranges, key=lambda r: r.first)]


def treasure_range_lines(survey):
    """Every project's wielded treasure type ranges, one line each, bands under them."""
    out = []
    for p in survey.projects:
        for r in sorted(p.treasure_ranges, key=lambda r: r.first):
            out.append(f"{r.first:,} to {r.last:,}   {p.name}" + (f" ({r.note})" if r.note else ""))
            out += [f"    {b.text()}" for b in r.bands]
    return out


class RecipeRangeDialog(QDialog):
    """First and last recipe id and a name; under them every project's recipe id
    ranges. Recipe ids are a number space of their own, apart from WCIDs. With
    `word` "treasure type" the same dialog asks for wielded treasure types."""

    def __init__(self, parent=None, start=None, lines=(), word="recipe id", check=None):
        super().__init__(parent)
        self.setWindowTitle(f"{word[0].upper()}{word[1:]} range")
        self.check = check                       # (first, last) -> a sentence, "" for nothing to say
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setMinimumHeight(40)
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.first, self.last, self.note = QLineEdit(), QLineEdit(), QLineEdit()
        if start:
            self.first.setText(str(start[0]))
            self.last.setText(str(start[1]))
            self.note.setText(start[2])
        self.note.setPlaceholderText("what these recipes are for" if word == "recipe id"
                                     else "what these tables are for")
        form.addRow(f"First {word}", self.first)
        form.addRow(f"Last {word}", self.last)
        form.addRow("Name (optional)",
                    self.note)
        form.addRow(self.verdict)
        self.first.textChanged.connect(self._typed)
        self.last.textChanged.connect(self._typed)
        self._typed()
        taken = QPlainTextEdit("\n".join(lines) or f"No project has a {word} range yet.")
        taken.setReadOnly(True)
        taken.setMinimumHeight(90)
        form.addRow(QLabel(f"{word[0].upper()}{word[1:]} ranges every project has"))
        form.addRow(taken)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def values(self):
        return self.first.text(), self.last.text(), self.note.text()

    def _typed(self):
        first, last = self.first.text().strip(), self.last.text().strip()
        self.verdict.setText(self.check(first, last) if self.check and first and last else "")


def stock_use_text(stock, first, last, what, noun):
    """"ACE's own <what> use 25 of these <noun> (9,000 to 9,024)." for the ids of
    `stock` between the typed numbers, "" when none or when they are not numbers
    (what is wrong with them is said when he presses OK). Informs only."""
    try:
        a, b = pj.parse_wcid(first), pj.parse_wcid(last)
    except pj.ProjectError:
        return ""
    held = sorted(i for i in stock if a <= i <= b)
    if not held:
        return ""
    span = f"{held[0]:,}" if len(held) == 1 else f"{held[0]:,} to {held[-1]:,}"
    return f"ACE's own {what} use {len(held):,} of these {noun} ({span})."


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
