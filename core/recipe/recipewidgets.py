"""The small editors the recipe panel is made of.

None of them knows what a recipe is: a number box that never clamps, a drop-down
that can be typed into, a weenie id with its name beside it. Each reports a change
by a signal and holds no model.

**A number box that does not clamp.** ACE's columns are 32-bit unsigned (ids,
amounts, difficulty), and a QSpinBox stops at 2,147,483,647: a file holding a larger
value would be changed on opening it and again when saved. `NumEdit` is a line edit
that keeps what was in the file, reads what is typed, and says nothing until it holds
a number. In `core` (step 9 of the window's rebuild) because the New recipe window, which the shell
opens, searches for its three items with `WcidEdit`; the Recipes panel and its Recipe tab use them all.
"""
from PySide6.QtCore import QRegularExpression, Qt, QTimer, Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from core import search
from core.recipe.sqlwrite import dbl
from core.roomy import narrow

_INT = QRegularExpression(r"^-?[0-9]*$")
_UINT = QRegularExpression(r"^[0-9]*$")
_HEX = QRegularExpression(r"^(0[xX][0-9a-fA-F]*|-?[0-9]*)$")
_FLOAT = QRegularExpression(r"^-?[0-9]*\.?[0-9]*([eE][+-]?[0-9]*)?$")


def parse_number(text, kind="int"):
    """The number `text` holds, or None. kind: int, hex (also reads 0x...), float."""
    t = text.strip()
    try:
        if kind == "float":
            return float(t)
        if kind == "hex" and t.lower().startswith("0x"):
            return int(t, 16)
        return int(t)
    except ValueError:
        return None


class NumEdit(QLineEdit):
    """A number in a line edit. `kind`: uint, int, hex (an int shown as 0x... when above 0)
    or float. `changed(value)` is sent when the text is a number and the person typed it."""

    changed = Signal(object)

    def __init__(self, kind="uint", parent=None, width=9):
        super().__init__(parent)
        self.kind = kind
        pattern = {"uint": _UINT, "int": _INT, "hex": _HEX, "float": _FLOAT}[kind]
        self.setValidator(QRegularExpressionValidator(pattern, self))
        self.setMaximumWidth(self.fontMetrics().horizontalAdvance("0") * (width + 6) + 16)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance("0") * 6 + 16)
        self.textEdited.connect(self._typed)

    def show_value(self, value):
        """Show a value without announcing it."""
        if self.kind == "float":
            text = dbl(value)
        elif self.kind == "hex" and value > 0:
            text = f"0x{value:08X}"
        else:
            text = str(value)
        if self.text() != text:
            self.setText(text)

    def value(self):
        return parse_number(self.text(), "float" if self.kind == "float" else (
            "hex" if self.kind == "hex" else "int"))

    def _typed(self, text):
        v = self.value()
        if v is not None:
            self.changed.emit(v)


class PickCombo(QComboBox):
    """A drop-down of (value, label) that can be typed into to search it.

    `picked(value)` is sent when the person chooses, by list or by typing a label
    or a number. A value the list lacks is shown, not lost: it gets an item of its
    own, so a file with a property ACE's list does not have opens and saves as it was.
    """

    picked = Signal(object)

    def __init__(self, choices, parent=None, letters=14, placeholder="Type to search",
                 blank=None, others=None):
        super().__init__(parent)
        narrow(self, letters)
        self.choices = list(choices)
        self.others = dict(others or {})   # labels for values the list leaves out on purpose
        self.blank = blank            # label for value 0 when the list has none
        self._quiet = False
        self._current = None
        self._fill()
        search.attach_search(self, placeholder)
        self.currentIndexChanged.connect(self._index)
        self.lineEdit().editingFinished.connect(self._typed)

    def _fill(self):
        self._quiet = True
        self.clear()
        for value, label in self.choices:
            self.addItem(label, value)
        self._quiet = False

    def set_value(self, value):
        """Show `value` without announcing it."""
        self._quiet = True
        i = self.findData(value)
        if i < 0:
            label = (self.blank if value == 0 and self.blank
                     else self.others.get(value) or f"{value}  (not in ACE's list)")
            self.addItem(label, value)
            i = self.count() - 1
        self.setCurrentIndex(i)
        self.lineEdit().setCursorPosition(0)       # show the start of a long label
        self._current = value
        self._quiet = False

    def value(self):
        return self._current

    def _index(self, i):
        if self._quiet or i < 0:
            return
        v = self.itemData(i)
        if v != self._current:
            self._current = v
            self.picked.emit(v)

    def _typed(self):
        if self._quiet:
            return
        data, _note = search.resolve_combo(self, lambda w: parse_number(w))
        if data is None or data == self._current:
            self.set_value(self._current if self._current is not None else 0)
            return
        self.set_value(data)
        self.picked.emit(data)


FOUND_SHOWN = 100       # matches listed under a weenie id's search


class NameIndex:
    """The names loaded, searchable: built the first time something is searched for
    (about 0.2s for 44,731 names) and shared by every weenie id box of a panel."""

    def __init__(self, names):
        self.names = names
        self._pairs = self._hay = None

    def find(self, text, limit=FOUND_SHOWN):
        """([(wcid, name)] best first, how many matched in all)."""
        if self._hay is None:
            self._pairs = list(self.names.items())
            self._hay = search.Haystack([n for _w, n in self._pairs])
        hits = self._hay.search(text)
        return [self._pairs[i] for i, _l in hits[:limit]], len(hits)


class WcidEdit(QWidget):
    """A weenie id with the weenie's name beside it, and a search by name under it.

    "Find by name..." opens a line to type part of a name into and the matches below
    it; clicking one puts its id in the box, as if it had been typed. The search is
    closed again once one is picked. `names` is the {id: name} loaded, or a
    `NameIndex` over it when several boxes share one.
    """

    changed = Signal(int)

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self.index = names if isinstance(names, NameIndex) else NameIndex(names)
        self.names = self.index.names
        self.edit = NumEdit("uint", self, width=10)
        self.label = QLabel("")
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.find_button = QPushButton("Find by name...")
        self.find_button.setCheckable(True)
        self.find_button.setToolTip("Look a weenie up by its name instead of typing its id")
        self.find_button.toggled.connect(self._show_finder)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.edit)
        row.addWidget(self.label, 1)
        row.addWidget(self.find_button)
        self.finder = QWidget()
        fl = QVBoxLayout(self.finder)
        fl.setContentsMargins(0, 0, 0, 0)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Part of the weenie's name")
        self.results = QListWidget()
        self.results.setFixedHeight(110)
        self.found_note = QLabel("")
        fl.addWidget(self.find)
        fl.addWidget(self.results)
        fl.addWidget(self.found_note)
        self.finder.setVisible(False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(row)
        lay.addWidget(self.finder)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.search)
        self.find.textChanged.connect(lambda _t: self._timer.start(180))
        self.results.itemClicked.connect(self._picked)
        self.results.itemActivated.connect(self._picked)
        self.edit.changed.connect(self._typed)

    def setToolTip(self, tip):
        self.edit.setToolTip(tip)
        self.label.setToolTip(tip)

    def value(self):
        return self.edit.value()

    def show_value(self, value):
        self.edit.show_value(value)
        self._name(value)

    def _name(self, value):
        n = self.names.get(value)
        self.label.setText(n if n else ("" if not value else "(not in the names loaded)"))

    def _typed(self, value):
        self._name(value)
        self.changed.emit(value)

    def _show_finder(self, on):
        self.finder.setVisible(on)
        if on:
            self.find.setFocus()

    def search(self):
        """Fill the list with the weenies whose name matches what is typed."""
        self._timer.stop()
        text = self.find.text().strip()
        self.results.clear()
        if not text:
            self.found_note.setText("")
            return
        found, total = self.index.find(text)
        for w, n in found:
            item = QListWidgetItem(f"{n}  ({w})")
            item.setData(Qt.UserRole, w)
            self.results.addItem(item)
        self.found_note.setText(
            "No weenie has that in its name." if not total else
            f"{total} match{'es' if total != 1 else ''}"
            + (f", the first {len(found)} listed: type more to narrow it" if total > len(found) else "")
            + ". Click one to use it.")

    def _picked(self, item):
        value = item.data(Qt.UserRole)
        self.show_value(value)
        self.find_button.setChecked(False)
        self.changed.emit(value)
