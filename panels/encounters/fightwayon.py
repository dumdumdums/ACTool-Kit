""""The way on" and "credit": the two rows of piece 7, one widget shown in two places - under section 4 of "From its parts" (`fightform.py`), where the rows are
answers collected for Next, and on the step "Ends" of "In order" (`fightorder.py`), where each change is a step of the
draft (`fightcredit.put`), as piece 6's rows are (`fightresets.py`).

The rows: "[ ] the way on [a portal appears v] <what> Choose... New... stays [60] s" (the seconds only for a portal or a
chest; New... not for either door, which must be a real Door; "a door opens, by its link" names a door already
placed, which the fight's holder opens through its link; "a door that stands there, clicked through after the end" a
door he places, its look a Door's, with a second line "goes to [/loc line] when shut it says [The way is shut.]",
`core/encounter/fightclick.py`) and "[ ] credit is a quest stamp [PitArenaDone v] given [to
each player who goes through the way on v]" (the quest an editable pick: the project's quests, typing allowed); neither
ticked to begin with. Each row's red message under it, shown by the host when it may (`set_needs`). Under them, in
plain words, what ACE makes of them (`fightcredit.lines`), the kill task's absence said.

The host answers Choose... and New... (`choose_asked`, `new_asked`): the form with its own picker and question, "In
order" with the same picker. On "In order" the seconds and the quest count once left (Enter or focus out), a tick or a
pick at once.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from core.encounter import fightclick as FCL
from core.encounter import fightcredit as FCR
from core.roomy import Flow, keep_room

CHOOSE, NEW = "Choose\u2026", "New\u2026"
CHOOSE_TIP = "Find it by WCID or name: the project's own, Base ACE's, or a placeholder"
NEW_TIP = "A placeholder: a stand-in item under the name the real one will have, made with the fight"
NEW_DOOR_TIP = "A door must be a real Door weenie: choose one"
NOTHING = "none chosen"
NEEDS_STYLE = "color: #b00020;"


class WayOnRows(QWidget):
    """The rows. `live`: every change is said at once (the form); else a number or the quest when it is left."""
    changed = Signal(object)
    choose_asked = Signal()
    new_asked = Signal()

    def __init__(self, live=True, parent=None):
        super().__init__(parent)
        self.live = live
        self.boss, self.fight_name, self.what, self.door = True, "", None, None
        self.then = FCR.Then()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.way = QCheckBox(FCR.WAY_ROW, self)
        self.kind = QComboBox(self)
        for k in FCR.WAYS:
            self.kind.addItem(FCR.WAY_WORDS[k], k)
        self.pick_label = QLabel(NOTHING, self)
        self.choose = QPushButton(CHOOSE, self)
        self.choose.setToolTip(CHOOSE_TIP)
        self.new = QPushButton(NEW, self)
        self.stays = QLabel(FCR.STAYS, self)
        self.seconds = QSpinBox(self)
        self.seconds.setRange(FCR.LEAST_SECONDS, FCR.MOST_SECONDS)
        self.seconds.setValue(FCR.SECONDS)
        self.unit = QLabel(FCR.STAYS_UNIT, self)
        col.addWidget(self._line(self.way, self.kind, self.pick_label, self.choose, self.new, self.stays, self.seconds,
                                 self.unit))
        self.dest_label = QLabel(FCL.DEST_LABEL, self)          # the door clicked through: where it goes, what it says
        self.dest = QLineEdit(self)
        self.dest.setToolTip(FCL.DEST_TIP)
        self.dest.setPlaceholderText("0x01D90108 [55.0 -30.0 0.005] 1 0 0 0")
        self.dest.setMinimumWidth(220)
        self.shut_label = QLabel(FCL.SHUT_LABEL, self)
        self.shut = QLineEdit(self)
        self.shut.setPlaceholderText(FCL.SHUT_LINE)
        self.shut.setMinimumWidth(160)
        self.click_line = self._line(self.dest_label, self.dest, self.shut_label, self.shut, fill=(self.dest,))
        col.addWidget(self.click_line)
        self.way_needs = QLabel(self)
        self.way_needs.setStyleSheet(NEEDS_STYLE)
        self.way_needs.setWordWrap(True)
        keep_room(self.way_needs)
        self.way_needs.hide()
        col.addWidget(self.way_needs)
        self.wrong = QLabel(self)
        self.wrong.setStyleSheet(NEEDS_STYLE)
        self.wrong.setWordWrap(True)
        keep_room(self.wrong)
        self.wrong.hide()
        col.addWidget(self.wrong)
        self.credit = QCheckBox(FCR.CREDIT_ROW, self)
        self.quest = QComboBox(self)
        self.quest.setEditable(True)
        self.quest.setInsertPolicy(QComboBox.NoInsert)
        self.quest.setMinimumWidth(180)
        self.quest.setToolTip(FCR.QUEST_TIP)
        self.given = QLabel(FCR.GIVEN, self)
        self.to = QComboBox(self)
        for k in (FCR.AT_WAY, FCR.KILLER):
            self.to.addItem(FCR.TO_WORDS[k], k)
        col.addWidget(self._line(self.credit, self.quest, self.given, self.to))
        self.credit_needs = QLabel(self)
        self.credit_needs.setStyleSheet(NEEDS_STYLE)
        self.credit_needs.setWordWrap(True)
        keep_room(self.credit_needs)
        self.credit_needs.hide()
        col.addWidget(self.credit_needs)
        self.note = QLabel(self)
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        for c in (self.way, self.credit):
            c.toggled.connect(lambda _on: self._changed())
        for c in (self.kind, self.to):
            c.currentIndexChanged.connect(lambda _i: self._changed())
        (self.seconds.valueChanged if live else self.seconds.editingFinished).connect(lambda *_: self._changed())
        if live:
            self.quest.editTextChanged.connect(lambda _t: self._changed())
            for e in (self.dest, self.shut):
                e.textChanged.connect(lambda _t: self._changed())
        else:
            for e in (self.dest, self.shut):
                e.editingFinished.connect(self._changed)
            self.quest.lineEdit().editingFinished.connect(self._changed)
            self.quest.activated.connect(lambda _i: self._changed())
        self.choose.clicked.connect(self.choose_asked.emit)
        self.new.clicked.connect(self.new_asked.emit)
        self.set_then(FCR.Then())

    def _line(self, *widgets, fill=()):
        """A row that goes on to the next line where the card is narrow (`core.roomy.Flow`): "In order"'s card is."""
        line = QWidget(self)
        flow = Flow(line, gap=6)
        for w in widgets:
            w.setParent(line)
            (flow.add_filling if w in fill else flow.addWidget)(w)       # `fill`: takes the line's spare width
        return line

    # ---- reading and showing ------------------------------------------------------------------
    def default_quest(self):
        return FCR.names(self.fight_name or "Pit Arena")["quest"]

    def read(self):
        """The rows as they stand: a `Then`, its pick the one last set (`set_pick`)."""
        typed = self.quest.currentText().strip()
        return FCR.Then(self.way.isChecked(), self.kind.currentData(), self.then.pick, int(self.seconds.value()),
                        self.credit.isChecked(), "" if typed == self.default_quest() else typed,
                        self.to.currentData(), self.dest.text().strip(), self.shut.text().strip())

    def set_then(self, then, boss=None, name=None, pick_words=None):
        """Show these rows, saying nothing."""
        if boss is not None:
            self.boss = bool(boss)
        if name is not None:
            self.fight_name = name
        self.then = then
        ws = (self.way, self.kind, self.seconds, self.credit, self.quest, self.to, self.dest, self.shut)
        for w in ws:
            w.blockSignals(True)
        try:
            self.way.setChecked(then.way)
            self.kind.setCurrentIndex(max(0, self.kind.findData(then.kind)))
            self.seconds.setValue(int(then.seconds))
            self.credit.setChecked(then.credit)
            q = str(then.quest or "").strip() or self.default_quest()
            if self.quest.currentText() != q:
                self.quest.setEditText(q)
            self.to.setCurrentIndex(max(0, self.to.findData(then.to)))
            self.dest.setText(str(then.dest or ""))
            self.shut.setText(str(then.shut or ""))
        finally:
            for w in ws:
                w.blockSignals(False)
        if pick_words is not None:
            self.pick_label.setText(pick_words)
        self._words()

    def set_quests(self, names):
        """The project's quests offered in the quest's pick; what is typed stays."""
        text = self.quest.currentText()
        self.quest.blockSignals(True)
        try:
            self.quest.clear()
            for n in names:
                self.quest.addItem(n)
            self.quest.setEditText(text)
        finally:
            self.quest.blockSignals(False)

    def set_fight(self, name, boss, what=None, door=None):
        """The fight's name (the quest's default follows it while not typed over), whether it has a boss, and what its
        end waits for in the end's own words (`fightparts.after_words`; None: from the boss alone)."""
        was = self.default_quest()
        self.fight_name, self.boss = name, bool(boss)
        self.what, self.door = what, door      # door: (its name, its own ResetInterval or None) once one is picked
        if self.quest.currentText().strip() in ("", was):
            self.quest.blockSignals(True)
            self.quest.setEditText(self.default_quest())
            self.quest.blockSignals(False)
        self._words()

    def set_pick(self, pick, words):
        self.then = self.read()
        self.then.pick = pick
        self.pick_label.setText(words)
        self._changed()

    def set_wrong(self, text=""):
        """The red line of a pick that is another type than the way asks (it refuses nothing)."""
        self.wrong.setText(text)
        self.wrong.setVisible(bool(text))

    def set_needs(self, way="", credit=""):
        for lab, text in ((self.way_needs, way), (self.credit_needs, credit)):
            lab.setText(text)
            lab.setVisible(bool(text))

    def _words(self):
        t = self.read()
        for w in (self.kind, self.pick_label, self.choose, self.new):
            w.setEnabled(t.way)
        door = t.kind in (FCR.DOOR, FCR.LINK, FCR.CLICK)
        self.new.setEnabled(t.way and not door)
        self.new.setToolTip(NEW_DOOR_TIP if door else NEW_TIP)
        shows = FCR.appears(t)
        for w in (self.stays, self.seconds, self.unit):
            w.setVisible(shows)
            w.setEnabled(t.way)
        self.click_line.setVisible(t.kind == FCR.CLICK)
        for w in (self.dest, self.shut):
            w.setEnabled(t.way)
        for w in (self.quest, self.given, self.to):
            w.setEnabled(t.credit)
        self.note.setText(" ".join(FCR.lines(t, self.what if self.what is not None else self.boss,
                                           self.fight_name or "Pit Arena",
                                           self.door)))

    def _changed(self):
        self._words()
        self.then = self.read()
        self.changed.emit(self.then)
