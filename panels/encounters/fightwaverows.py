"""On "In order": "+ wave" and "Take out wave N" under the strip, and a wave's (and a group's) own seconds on its
picked step. What they write and
why: `core/encounter/fightwaves.py`. `fightorder.py` puts them on the page and runs each change as one step of the
draft.

* **The bar**: "+ wave" (the weenie list for the new wave's creature, then the new wave and its creature as one
  step, Undo taking both back) and "Take out wave N"; both greyed on a read-only tab, and greyed with why on a fight
  made before its ends and resets were built (`fightwaves.why_not`), at 20 waves, or with one wave left.
* **A wave's seconds**: "comes when wave 1 is dead, after [20] s" (the first wave's "comes when it starts, after
  [5] s"); a group's line "group B, [10] s after group A". A number counts once it is left (Enter or focus out), as
  piece 6's rows on "In order" do: one Undo a change.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QPushButton, QWidget

from core.encounter import fightwaves as FWV

ADD_WAVE = "+ wave"
ADD_WAVE_TIP = ("A wave after the last one: choose its creature; the boss and the end now come when the new last wave "
                "is dead")
TAKE_OUT_WAVE = "Take out wave {k}"
TAKE_OUT_TIP = "The last wave taken back: its generator and what it alone made; the wave before it is the last again"
FIRST_SECONDS = ("comes when it starts, after", "s")
NEXT_SECONDS = ("comes when wave {k} is dead, after", "s")
GROUP_SECONDS = ("group {letter},", "s after group {before}")
SECONDS_TIP = ("This wave's own seconds after its signal (at least 1 s: with none the coordinator never hears the "
               "wave appear). Counts when you leave it")
AFTER_TIP = "This group's seconds after the group before it, in the same wave. Counts when you leave it"


class WaveBar(QWidget):
    """"+ wave" and "Take out wave N"."""
    add = Signal()
    take_out = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        self.add_button = QPushButton(ADD_WAVE, self)
        self.add_button.clicked.connect(lambda _=False: self.add.emit())
        self.out_button = QPushButton(TAKE_OUT_WAVE.format(k=1), self)
        self.out_button.clicked.connect(lambda _=False: self.take_out.emit())
        h.addWidget(self.add_button)
        h.addWidget(self.out_button)
        h.addStretch(1)

    def show_for(self, made, root, waves, read_only):
        """Lit or greyed for this fight, each saying why when greyed."""
        why = FWV.why_not(made, root)
        self.add_button.setEnabled(not read_only and not why)
        self.add_button.setToolTip(why or ADD_WAVE_TIP)
        why_out = FWV.why_not(made, root, adding=False)
        self.out_button.setText(TAKE_OUT_WAVE.format(k=max(1, int(waves))))
        self.out_button.setEnabled(not read_only and not why_out)
        self.out_button.setToolTip(why_out or TAKE_OUT_TIP)


class SecondsRow(QWidget):
    """Words, a number of seconds, words: `changed(seconds)` once the number is left with another value."""
    changed = Signal(float)

    def __init__(self, before, value, after, lowest, tip, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(5)
        self.before = QLabel(before, self)
        self.spin = QDoubleSpinBox(self)
        self.spin.setRange(lowest, 600.0)
        self.spin.setDecimals(1)
        self.spin.setValue(float(value))
        self.spin.setToolTip(tip)
        self.value = float(value)
        self.after = QLabel(after, self)
        h.addWidget(self.before)
        h.addWidget(self.spin)
        h.addWidget(self.after)
        h.addStretch(1)
        self.spin.editingFinished.connect(self._left)

    def _left(self):
        v = float(self.spin.value())
        if v != self.value:
            self.value = v
            self.changed.emit(v)


def wave_seconds(k, seconds, parent=None):
    words = FIRST_SECONDS if k == 1 else NEXT_SECONDS
    return SecondsRow(words[0].format(k=k - 1), seconds, words[1], FWV.MIN_DELAY, SECONDS_TIP, parent)


def group_seconds(letter, before, seconds, parent=None):
    return SecondsRow(GROUP_SECONDS[0].format(letter=letter), seconds, GROUP_SECONDS[1].format(before=before), 0.0,
                      AFTER_TIP, parent)
