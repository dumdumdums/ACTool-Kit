"""On "In order": "+ a step that goes on to one of two" under the strip, the window asking its answers, and the lines
of its picked step. What it writes and why:
`core/encounter/fighteither.py`. `fightorder.py` puts the button beside "+ wave", runs the step as one step of the
draft and asks each way's creature after the window, as "+ wave" asks its own.

The window, top to bottom: "Its name" (Choice); "It goes on when it hears" - the
fight's own signals with who sends each, typing a new name allowed; "It goes" (by chance) (by the count) (by an
event), each with its own row - "way A [50] %, way B the rest", "way A when [count v] is at least [1], else way B",
"way A while the event [name] is on, else way B"; then a row a way, "Way A brings: [nothing more v]", with "its death
ends the fight" beside "a creature comes"; Cancel and "Add". "by the count" is greyed when the fight has no count.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from core.encounter import fighteither as FEI

TITLE = "A step that goes on to one of two"
NAME = "Its name:"
HEARS = "It goes on when it hears:"
HEARS_TIP = "One of the fight's signals, or a new name (a creature's when can send it)"
GOES = "It goes:"
CHANCE_ROW = ("way A", "%, way B the rest")
COUNT_ROW = ("way A when", "is at least", ", else way B")
EVENT_ROW = ("way A while the event", "is on, else way B")
WAY_ROW = "Way {k} brings:"
ENDS_TICK = "its death ends the fight"
ADD = "Add"
CREATURE_TITLE = "Way {k}: the creature that comes"
NO_STEP = "No step was added."


class EitherBar(QWidget):
    """The button under the strip."""
    add = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.add_button = QPushButton(FEI.ADD, self)
        self.add_button.clicked.connect(lambda _=False: self.add.emit())
        h.addWidget(self.add_button)
        h.addStretch(1)

    def show_for(self, made, root, read_only):
        why = FEI.why_not(made, root) if root is not None else FEI.NOT_PIECE_6.format(label="?")
        self.add_button.setEnabled(not read_only and not why)
        self.add_button.setToolTip(why or FEI.ADD_TIP)


class EitherWindow(QDialog):
    """The answers. `signals`: [(name, words[, the step's own words])] of the fight; `counts`: [(wcid, name)]."""

    def __init__(self, signals, counts, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        col = QVBoxLayout(self)
        col.addWidget(QLabel(NAME))
        self.name = QLineEdit(FEI.Either().name)
        col.addWidget(self.name)
        col.addWidget(QLabel(HEARS))
        self.hears = QComboBox()
        self.hears.setEditable(True)
        self.hears.setToolTip(HEARS_TIP)
        for n, words, *own in signals:          # `own`: the step's words where the fight has them (friction 11)
            shown = " \u00b7 ".join(x for x in ((own[0] if own else ""), n, words) if x)
            self.hears.addItem(shown, n)
        self.hears.setCurrentIndex(-1)
        col.addWidget(self.hears)
        col.addWidget(QLabel(GOES))
        self.by = QButtonGroup(self)
        self.by_buttons = {}
        rows = {}
        for key in (FEI.CHANCE, FEI.COUNT, FEI.EVENT):
            r = QHBoxLayout()
            b = QRadioButton(FEI.BY_WORDS[key])
            self.by.addButton(b)
            self.by_buttons[key] = b
            r.addWidget(b)
            rows[key] = r
            col.addLayout(r)
        self.chance = QSpinBox()
        self.chance.setRange(1, 99)
        self.chance.setValue(FEI.Either().chance)
        for w in (QLabel(CHANCE_ROW[0]), self.chance, QLabel(CHANCE_ROW[1])):
            rows[FEI.CHANCE].addWidget(w)
        self.count = QComboBox()
        for wcid, name in counts:
            self.count.addItem(name, wcid)
        self.at_least = QSpinBox()
        self.at_least.setRange(0, 100)
        self.at_least.setValue(FEI.Either().at_least)
        for w in (QLabel(COUNT_ROW[0]), self.count, QLabel(COUNT_ROW[1]), self.at_least, QLabel(COUNT_ROW[2])):
            rows[FEI.COUNT].addWidget(w)
        self.event = QLineEdit()
        for w in (QLabel(EVENT_ROW[0]), self.event, QLabel(EVENT_ROW[1])):
            rows[FEI.EVENT].addWidget(w)
        for r in rows.values():
            r.addStretch(1)
        self.by_buttons[FEI.COUNT].setEnabled(bool(counts))
        self.by_buttons[FEI.CHANCE].setChecked(True)
        self.ways = {}
        for k in FEI.WAYS:
            r = QHBoxLayout()
            r.addWidget(QLabel(WAY_ROW.format(k=k)))
            kind = QComboBox()
            for key in (FEI.SIGNAL, FEI.ENDS, FEI.CREATURE):
                kind.addItem(FEI.KIND_WORDS[key], key)
            ends = QCheckBox(ENDS_TICK)
            kind.currentIndexChanged.connect(lambda _i, kind=kind, ends=ends: self._kind(kind, ends))
            r.addWidget(kind)
            r.addWidget(ends)
            r.addStretch(1)
            col.addLayout(r)
            self.ways[k] = (kind, ends)
            self._kind(kind, ends)
        self.said = QLabel()
        self.said.setWordWrap(True)
        col.addWidget(self.said)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.add = self.buttons.addButton(ADD, QDialogButtonBox.AcceptRole)
        self.buttons.accepted.connect(self._accept)
        self.buttons.rejected.connect(self.reject)
        col.addWidget(self.buttons)

    def _kind(self, kind, ends):
        on = kind.currentData() == FEI.CREATURE
        ends.setEnabled(on)
        if not on:
            ends.setChecked(False)

    def answer(self):
        """The `Either` the window holds."""
        text = self.hears.currentText().strip()
        i = self.hears.currentIndex()
        hears = self.hears.itemData(i) if i >= 0 and self.hears.itemText(i) == text else text.split(" \u00b7 ")[0]
        by = next(k for k, b in self.by_buttons.items() if b.isChecked())
        ways = {k: FEI.Way(kind.currentData(), ends.isChecked()) for k, (kind, ends) in self.ways.items()}
        return FEI.Either(self.name.text().strip(), str(hears or "").strip(), by, self.chance.value(),
                          self.count.currentData(), self.at_least.value(), self.event.text().strip(),
                          ways["A"], ways["B"])

    def _accept(self):
        bad = FEI.problems(self.answer())
        if bad:
            self.said.setText(next(iter(bad.values())))
            return
        self.accept()


def ask(parent, signals, counts):
    """The `Either` answered, or None for Cancel."""
    w = EitherWindow(signals, counts, parent)
    if w.exec() != QDialog.Accepted:
        return None
    return w.answer()
