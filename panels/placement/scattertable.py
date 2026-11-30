"""The table of a scatter generator's weenies, under "How a weenie is placed" >
"A scatter generator" on the Landblock page.

One block a weenie the generator scatters, its name and WCID over three boxes -
"Starts with" (the row's init_Create), "Keeps up to" (its max_Create) and "Chance" (a
percent; 100% always made) - a Remove button, and a line saying what the chance really
comes to as the server rolls it (`core.placealone.row_said`, where the reading of ACE
is). Under them the generator's own two counts, "At most alive" (MaxGeneratedObjects)
and "Makes as it starts" (InitGeneratedObjects), and a line about them
(`placealone.counts_said`).

It holds no rows of its own: the view shows a Building's rows (`show`) and hears what
is typed through the signals, each edit one step of the map's undo. Nothing here may
widen the Weenies tab (he found a sideways scroll bar there before): each label wraps
above its box, the boxes go onto the next line where the tab is narrow (`Flow`), and
the lines of words are `loose`. A block is rebuilt only when the rows it shows change;
otherwise its boxes are set again with their signals held, so a box being typed in is
not taken from under the cursor.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QDoubleSpinBox, QFrame, QLabel, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from core import placealone
from core.roomy import Flow, loose

STARTS, KEEPS, CHANCE, AT_MOST, AT_START = (
    "Starts with", "Keeps up to", "Chance", "At most alive", "Makes as it starts")
REMOVE = "Remove"
NO_LIMIT = "no limit"
AS_ROWS_WANT = "as its weenies want"
NONE_YET = ("No weenies yet: choose one in the list below and click the map to add it "
            "here.")
TIPS = {
    STARTS: ("How many of it the generator makes each time it picks this weenie: as it starts "
             "and whenever it makes again what has gone, while there is room "
             "(the row's init_Create)."),
    KEEPS: ("The most of this weenie alive at once; the generator stops making it at this "
            "many (the row's max_Create; \"no limit\" is -1: only the generator's At most "
            "alive holds it)."),
    CHANCE: ("100% is always made. Under 100% the weenies share one draw each time the "
             "generator makes something: the line under the boxes says what it comes to "
             "(written as the row's probability, a rising ladder)."),
    AT_MOST: ("The most of all its weenies alive at once, together "
              "(the generator's MaxGeneratedObjects)."),
    AT_START: ("How many it makes as it starts, before it waits to make again "
               "(the generator's InitGeneratedObjects)."),
}


def _boxed(label, box):
    """A label over its box, the label wrapping where the tab is narrow."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(1)
    words = loose(QLabel(label))
    words.setWordWrap(True)
    words.setToolTip(TIPS[label])
    v.addWidget(words)
    box.setToolTip(TIPS[label])
    box.setKeyboardTracking(False)
    v.addWidget(box)
    return w


def _count(least, special=""):
    box = QSpinBox()
    box.setRange(least, 1000)
    if special:
        box.setSpecialValueText(special)
    return box


class Block(QFrame):
    """One weenie's row: its name, its three boxes and Remove, and what it comes to."""

    def __init__(self, table, k):
        super().__init__()
        self.k = k
        self.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 3, 4, 3)
        v.setSpacing(2)
        self.name = loose(QLabel())
        self.name.setWordWrap(True)
        v.addWidget(self.name)
        boxes = QWidget()
        flow = Flow(boxes)
        self.starts = _count(0)
        self.keeps = _count(-1, NO_LIMIT)
        self.chance = QDoubleSpinBox()
        self.chance.setRange(0.0, placealone.ALWAYS)
        self.chance.setDecimals(2)
        self.chance.setSuffix(" %")
        for label, box in ((STARTS, self.starts), (KEEPS, self.keeps), (CHANCE, self.chance)):
            flow.addWidget(_boxed(label, box))
        self.remove = QToolButton()
        self.remove.setText(REMOVE)
        self.remove.setToolTip("Take this weenie off the generator (one step to undo)")
        flow.addWidget(self.remove)
        v.addWidget(boxes)
        self.said = loose(QLabel())
        self.said.setWordWrap(True)
        v.addWidget(self.said)
        self.starts.valueChanged.connect(lambda n: table.starts_set.emit(self.k, int(n)))
        self.keeps.valueChanged.connect(lambda n: table.keeps_set.emit(self.k, int(n)))
        self.chance.valueChanged.connect(lambda p: table.chance_set.emit(self.k, float(p)))
        self.remove.clicked.connect(lambda *_a: table.removed.emit(self.k))


class ScatterTable(QWidget):
    """The weenies a scatter generator makes, and its two counts (module docstring)."""
    starts_set = Signal(int, int)        # row index, its init_Create
    keeps_set = Signal(int, int)         # row index, its max_Create
    chance_set = Signal(int, float)      # row index, its chance in percent
    removed = Signal(int)                # row index
    count_set = Signal(str, int)         # "alive" or "first" (newgen.BASICS' keys), the count

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.head = loose(QLabel())
        self.head.setWordWrap(True)
        v.addWidget(self.head)
        self.rows_box = QWidget()
        self.rows_lay = QVBoxLayout(self.rows_box)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        self.rows_lay.setSpacing(3)
        v.addWidget(self.rows_box)
        counts = QWidget()
        flow = Flow(counts)
        self.at_most = _count(0)
        self.at_start = _count(0)
        flow.addWidget(_boxed(AT_MOST, self.at_most))
        flow.addWidget(_boxed(AT_START, self.at_start))
        v.addWidget(counts)
        self.counts_said = loose(QLabel())
        self.counts_said.setWordWrap(True)
        v.addWidget(self.counts_said)
        self.blocks, self.shown = [], None
        self.at_most.valueChanged.connect(lambda n: self.count_set.emit("alive", int(n)))
        self.at_start.valueChanged.connect(lambda n: self.count_set.emit("first", int(n)))

    def show_rows(self, rows, ks, names, alive, first, new, said, counts_on=True, cap=None):
        """Show rows[k] for each k in `ks` (the scattered ones), named by `names(wcid)`;
        the generator's two counts as set (`new`: 0 shows "as its weenies want"; greyed
        unless `counts_on`) and the line about them."""
        key = [(k, rows[k].value("weenie_Class_Id")) for k in ks]
        if key != self.shown:
            for blk in self.blocks:
                self.rows_lay.removeWidget(blk)
                blk.setParent(None)
                blk.deleteLater()
            self.blocks = [Block(self, k) for k in ks]
            for blk in self.blocks:
                self.rows_lay.addWidget(blk)
            self.shown = key
        pcts = placealone.percents(rows)
        odds = placealone.pick_odds(rows)
        for blk in self.blocks:
            r = rows[blk.k]
            wcid = r.value("weenie_Class_Id")
            blk.name.setText(f"{names(wcid) or 'WCID'} ({wcid})")
            init, mx = r.value("init_Create", 1), r.value("max_Create", 1)
            for box, value in ((blk.starts, 1 if init is None or init < 0 else init),
                               (blk.keeps, 1 if mx is None else mx),
                               (blk.chance, pcts[blk.k] or 0.0)):
                box.blockSignals(True)
                box.setValue(value)
                box.blockSignals(False)
            blk.said.setText(placealone.row_said(rows, blk.k, odds, cap))
            blk.said.setToolTip(blk.said.text())
        self.head.setText(f"Weenies it scatters: {len(ks)}" if ks else NONE_YET)
        for box, value in ((self.at_most, alive), (self.at_start, first)):
            box.blockSignals(True)
            box.setSpecialValueText(AS_ROWS_WANT if new else "")
            box.setEnabled(counts_on)
            box.setValue(int(value or 0))
            box.blockSignals(False)
        self.counts_said.setText(said)
        self.counts_said.setToolTip(said)
