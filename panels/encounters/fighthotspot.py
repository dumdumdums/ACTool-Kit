"""The Hot Spot row's widgets on a scripted fight's "In order" view: `Hot Spot [Fire Ring ▾] [starts ▾]`, in a when's
rows (`fightwhen.py`) and in an outcome of "one of these, by chance" (`fightoutcomes.py`). What the row writes, what
stops it when the fight ends and every line read in ACE: `core/encounter/fighthotspots.py`. This module is only the
two drop-downs and the menu entry that offers the row.

the words; a new row starts on the first offered pattern, "starts"; the menu
entry greyed, saying why, on a fight made before piece 6 or with no pattern to offer.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget

from core.encounter import fighthotspots as HS
from core.encounter import links as lk
from core.roomy import narrow

HOT = "hot spot"                # the menu's key for the row (it writes a signal row)


def spots_of(lst):
    """[Spot] the fight's rows may pick from, or None when the fight cannot take the row (`fighthotspots.fits`).
    `lst` is a `fightwhen.WhenList`."""
    tab = lst.tab
    b = tab.builder
    if not HS.fits(tab.made_records(), b.root):
        return None
    enc = b.draft.applied() if b.draft is not None else tab.enc
    return HS.offered(enc)


def menu_item(spots, in_fight=True):
    """The menu entry: greyed, with why, when the fight cannot take it or no pattern is offered. `in_fight` False: the
    canvas's window (`whenwindow.py`), where a tree that is no fight has nothing to stop a Hot Spot at its end."""
    if spots is None:
        return lk.Item(HS.MENU, HOT, enabled=False, note=HS.OLD_NOTE if in_fight else HS.NO_FIGHT_NOTE)
    if not spots:
        return lk.Item(HS.MENU, HOT, enabled=False, note=HS.NONE_NOTE)
    return lk.Item(HS.MENU, HOT, note=HS.MENU_NOTE)


def first_signal(spots):
    return HS.signal_for(spots[0], True)


class HotPick(QWidget):
    """The pattern and starts/stops of a Hot Spot row; `text()` is the signal it sends."""

    picked = Signal()

    def __init__(self, spots, value, who, parent=None):
        super().__init__(parent)
        self.spots = list(spots)
        got = HS.spot_of(value, self.spots) or (self.spots[0], True)
        row = QHBoxLayout(self)            # the two kept together: one row, `Hot Spot [Fire Ring ▾] [starts ▾]`
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.pattern = narrow(QComboBox(self), 14)
        self.pattern.addItems([s.name for s in self.spots])
        self.pattern.setCurrentText(got[0].name)
        self.how = QComboBox(self)
        self.how.addItems([HS.STARTS, HS.STOPS])
        self.how.setCurrentIndex(0 if got[1] else 1)
        row.addWidget(self.pattern)
        row.addWidget(self.how)
        self.who = who
        for c in (self.pattern, self.how):
            c.activated.connect(lambda _i: self._changed())
        self._tip()

    def _tip(self):
        t = HS.tip(self.text(), self.spots, self.who)
        for w in (self, self.pattern, self.how):
            w.setToolTip(t)

    def _changed(self):
        self._tip()
        self.picked.emit()

    def text(self):
        s = self.spots[self.pattern.currentIndex()] if 0 <= self.pattern.currentIndex() < len(self.spots) else None
        return HS.signal_for(s, self.how.currentIndex() == 0) if s is not None else ""
