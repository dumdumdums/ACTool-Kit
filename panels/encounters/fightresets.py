""""It also ends, and resets": the three rows of piece 6, one widget shown in two places - under section 4 of "From its parts" (`fightform.py`), where the rows
are answers collected for Next, and as the picked step "Resets" of "In order" (`fightorder.py`), where each change is
a step of the draft (`fightends.put`).

The rows: "if no player is left for [60] s", "if time runs out after [30] minutes, saying [ ]", "and [10] minutes
after the boss dies" ("after the last wave" with No boss, "after the count is reached" when it ends on a count, "after all of these are dead" with several bosses); none ticked to begin with. Under them, in plain words, what
ACE makes of them: the fight's event and its 15 s, the early end's 20 s (ACE's event generator must see its event stop
first), and when the fight can be fought again (`fightends.lines`).

On "In order" a number or the message counts once it is left (Enter or focus out), a tick at once (
one Undo per change, not one per arrow click).
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget

from core.encounter import fightends as FE


class SpinRow(QWidget):
    """A row whose number is its `spin`: a click anywhere on the row that is not another control (its labels let the click
    through) puts the cursor in the number with its value selected."""

    def __init__(self, spin, parent=None):
        super().__init__(parent)
        self.spin = spin
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)

    def add(self, w, stretch=0):
        if isinstance(w, QLabel):
            w.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lay.addWidget(w, stretch)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.spin.isEnabled():
            self.spin.setFocus(Qt.MouseFocusReason)
            self.spin.selectAll()
            event.accept()
            return
        super().mousePressEvent(event)


class ResetRows(QWidget):
    """The rows. `live`: every change is said at once (the form); else a number when it is left (In order)."""
    changed = Signal(object)

    def __init__(self, live=True, parent=None):
        super().__init__(parent)
        self.live = live
        self.boss, self.event_name = True, ""
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.heading = QLabel(FE.SECTION, self)
        f = QFont(self.heading.font())
        f.setBold(True)
        self.heading.setFont(f)
        col.addWidget(self.heading)

        def row(spin, *widgets):
            h = SpinRow(spin, self)
            for w in widgets:
                h.add(w)
            h.lay.addStretch(1)
            col.addWidget(h)
            return h
        self.gone = QCheckBox(FE.GONE_ROW[0], self)
        self.gone_seconds = self._spin(FE.LEAST_GONE, FE.MOST_GONE, 60, 5)
        self.gone_row = row(self.gone_seconds, self.gone, self.gone_seconds, QLabel(FE.GONE_ROW[1], self))
        self.time = QCheckBox(FE.TIME_ROW[0], self)
        self.time_minutes = self._spin(1, FE.MOST_MINUTES, 30, 1)
        self.time_says = QLineEdit(self)
        self.time_says.setPlaceholderText(FE.SAYS_HINT)
        self.time_says.setMinimumWidth(220)
        self.time_row = SpinRow(self.time_minutes, self)
        for w in (self.time, self.time_minutes, QLabel(FE.TIME_ROW[1], self)):
            self.time_row.add(w)
        self.time_row.add(self.time_says, 1)
        col.addWidget(self.time_row)
        self.after = QCheckBox(FE.AFTER_ROW[0], self)
        self.after_minutes = self._spin(1, FE.MOST_MINUTES, 10, 1)
        self.after_words = QLabel(self)
        self.after_row = row(self.after_minutes, self.after, self.after_minutes, self.after_words)
        self.note = QLabel(self)
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        for c in (self.gone, self.time, self.after):
            c.toggled.connect(lambda _on: self._changed())
        for s in (self.gone_seconds, self.time_minutes, self.after_minutes):
            (s.valueChanged if live else s.editingFinished).connect(lambda *_: self._changed())
        (self.time_says.textEdited if live else self.time_says.editingFinished).connect(lambda *_: self._changed())
        self.set_ends(FE.Ends())

    def _spin(self, lo, hi, value, step):
        s = QSpinBox(self)
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setValue(value)
        return s

    def ends(self):
        return FE.Ends(self.gone.isChecked(), int(self.gone_seconds.value()), self.time.isChecked(),
                       int(self.time_minutes.value()), self.time_says.text().strip(), self.after.isChecked(),
                       int(self.after_minutes.value()))

    def set_ends(self, e, boss=None, event=None):
        """Show these rows, saying nothing."""
        if boss is not None:
            self.boss = boss if isinstance(boss, str) else bool(boss)
        if event is not None:
            self.event_name = event
        ws = (self.gone, self.gone_seconds, self.time, self.time_minutes, self.time_says, self.after, self.after_minutes)
        for w in ws:
            w.blockSignals(True)
        try:
            self.gone.setChecked(e.gone)
            self.gone_seconds.setValue(int(e.gone_seconds))
            self.time.setChecked(e.time)
            self.time_minutes.setValue(int(e.time_minutes))
            if self.time_says.text() != e.time_says:
                self.time_says.setText(e.time_says)
            self.after.setChecked(e.after)
            self.after_minutes.setValue(int(e.after_minutes))
        finally:
            for w in ws:
                w.blockSignals(False)
        self._words()

    def _words(self):
        e = self.ends()
        self.gone_seconds.setEnabled(e.gone)
        self.time_minutes.setEnabled(e.time)
        self.time_says.setEnabled(e.time)
        self.after_minutes.setEnabled(e.after)
        self.after_words.setText(FE.AFTER_ROW[1].format(what=FE.what_is(self.boss)))
        lo, hi = FE.gone_range(e.gone_seconds)
        self.gone.setToolTip(FE.GONE_TIP.format(sight=FE.SIGHT, beat=FE.BEAT, lo=lo, hi=hi))
        self.time.setToolTip(FE.TIME_TIP)
        self.after.setToolTip(FE.AFTER_TIP)
        self.note.setText(" ".join(FE.lines(e, self.boss, self.event_name)))

    def set_boss(self, boss, event=None):
        self.boss = boss if isinstance(boss, str) else bool(boss)
        if event is not None:
            self.event_name = event
        self._words()

    def _changed(self):
        self._words()
        self.changed.emit(self.ends())
