"""The way in: one widget shown in
two places - under section 1 of "From its parts" (`fightform.py`), where it is answers collected for Next, and on the
step "Starts" of "In order" (`fightorder.py`), where each change is a step of the draft (`fightgate.put`), as the way
on's rows are (`fightwayon.py`).

The row: "[ ] The way in: only lets through a player who [has the quest stamp v]" and, by the kind, "[PitArenaDone v]
through the portal <what> Choose..." or "the door, opened by the key: <door> Choose door... <key> Choose key...".
"is in a fellowship" is in the list, greyed, its tip saying why (ACE has no such check on a portal or a door). Unticked
to begin with. Its red message under it, shown by the host when it may (`set_needs`); under that, in plain words, what
ACE makes of it (`fightgate.lines`).

The host answers Choose... (`choose_asked`, with "gate" or "key"). On "In order" the quest counts once left (Enter or
focus out), a tick or a pick at once.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QPushButton, QVBoxLayout, QWidget

from core.encounter import fightgate as FG
from core.roomy import Flow, enable_row, keep_room

CHOOSE_GATE, CHOOSE_DOOR, CHOOSE_KEY = "Choose\u2026", "Choose door\u2026", "Choose key\u2026"
CHOOSE_TIP = "Find it by WCID or name: the project's own, or Base ACE's (copied into the project)"
NOTHING = "none chosen"
NEEDS_STYLE = "color: #b00020;"


class GateRows(QWidget):
    """The row. `live`: every change is said at once (the form); else the quest when it is left."""
    changed = Signal(object)
    choose_asked = Signal(str)

    def __init__(self, live=True, parent=None):
        super().__init__(parent)
        self.live = live
        self.fight_name = ""
        self.quests = []
        self.gate = FG.Gate()
        self.code, self.reset = "", FG.DOOR_RESET
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.tick = QCheckBox(FG.ROW, self)
        self.kind = QComboBox(self)
        for k in FG.KINDS:
            self.kind.addItem(FG.KIND_WORDS[k], k)
        enable_row(self.kind, FG.KINDS.index(FG.FELLOW), False)   # ACE has no fellowship check on a portal or a door
        self.kind.setItemData(FG.KINDS.index(FG.FELLOW), FG.FELLOW_WHY, Qt.ToolTipRole)
        col.addWidget(self._line(self.tick, self.kind))
        self.quest = QComboBox(self)
        self.quest.setEditable(True)
        self.quest.setInsertPolicy(QComboBox.NoInsert)
        self.quest.setMinimumWidth(180)
        self.quest.setToolTip(FG.QUEST_TIP)
        self.quest.lineEdit().setPlaceholderText(FG.STAMP_PLACEHOLDER)
        self.quest.setCurrentIndex(-1)
        self.through = QLabel(FG.THROUGH, self)
        self.gate_label = QLabel(NOTHING, self)
        self.choose = QPushButton(CHOOSE_GATE, self)
        self.choose.setToolTip(CHOOSE_TIP)
        self.stamp_line = self._line(self.quest, self.through, self.gate_label, self.choose)
        col.addWidget(self.stamp_line)
        self.opened = QLabel(FG.OPENED_BY, self)
        self.door_label = QLabel(NOTHING, self)
        self.choose_door = QPushButton(CHOOSE_DOOR, self)
        self.choose_door.setToolTip(CHOOSE_TIP)
        self.key_label = QLabel(NOTHING, self)
        self.choose_key = QPushButton(CHOOSE_KEY, self)
        self.choose_key.setToolTip(CHOOSE_TIP)
        self.item_line = self._line(self.opened, self.door_label, self.choose_door, self.key_label, self.choose_key)
        col.addWidget(self.item_line)
        self.needs = QLabel(self)
        self.needs.setStyleSheet(NEEDS_STYLE)
        self.needs.setWordWrap(True)
        keep_room(self.needs)
        self.needs.hide()
        col.addWidget(self.needs)
        self.wrong = QLabel(self)                  # a portal, door or key of another type: said, not refused
        self.wrong.setStyleSheet(NEEDS_STYLE)
        self.wrong.setWordWrap(True)
        keep_room(self.wrong)
        self.wrong.hide()
        col.addWidget(self.wrong)
        self.note = QLabel(self)
        self.note.setWordWrap(True)
        col.addWidget(self.note)
        self.tick.toggled.connect(lambda _on: self._changed())
        self.kind.currentIndexChanged.connect(lambda _i: self._kind_changed())
        if live:
            self.quest.editTextChanged.connect(lambda _t: self._changed())
        else:
            self.quest.lineEdit().editingFinished.connect(self._changed)
            self.quest.activated.connect(lambda _i: self._changed())
        self.choose.clicked.connect(lambda: self.choose_asked.emit(FG.GATE))
        self.choose_door.clicked.connect(lambda: self.choose_asked.emit(FG.GATE))
        self.choose_key.clicked.connect(lambda: self.choose_asked.emit(FG.KEY_ROLE))
        self.set_gate(FG.Gate())

    def _line(self, *widgets):
        """A row that goes on to the next line where the card is narrow (`core.roomy.Flow`)."""
        line = QWidget(self)
        flow = Flow(line, gap=6)
        for w in widgets:
            w.setParent(line)
            flow.addWidget(w)
        return line

    # ---- reading and showing ------------------------------------------------------------------
    def read(self):
        """The row as it stands: a `Gate`, its picks the ones last set (`set_pick`)."""
        typed = self.quest.currentText().strip()
        return FG.Gate(self.tick.isChecked(), self.kind.currentData(), self.gate.pick,
                       typed, self.gate.key)

    def set_gate(self, gate, name=None, gate_words=None, key_words=None, code="", reset=None):
        """Show this row, saying nothing."""
        if name is not None:
            self.fight_name = name
        self.gate = gate
        self.code = code
        if reset is not None:
            self.reset = reset
        ws = (self.tick, self.kind, self.quest)
        for w in ws:
            w.blockSignals(True)
        try:
            self.tick.setChecked(gate.on)
            self.kind.setCurrentIndex(max(0, self.kind.findData(gate.kind)))
            q = str(gate.quest or "").strip()
            if self.quest.currentText() != q:
                self.quest.setEditText(q)
        finally:
            for w in ws:
                w.blockSignals(False)
        if gate_words is not None:
            self.gate_label.setText(gate_words)
            self.door_label.setText(gate_words)
        if key_words is not None:
            self.key_label.setText(key_words)
        self._words()

    def set_quests(self, names):
        """The project's quests offered in the quest's pick; what is typed stays."""
        self.quests = list(names)
        text = self.quest.currentText()
        self.quest.blockSignals(True)
        try:
            self.quest.clear()
            for n in self.quests:
                self.quest.addItem(n)
            self.quest.setEditText(text)
        finally:
            self.quest.blockSignals(False)
        self._words()

    def set_fight(self, name):
        """The fight's name (no stamp follows it: none is offered until one is picked)."""
        self.fight_name = name
        self._words()

    def set_pick(self, what, pick, words):
        """A portal or door (`what` "gate") or the key picked."""
        self.gate = self.read()
        if what == FG.KEY_ROLE:
            self.gate.key = pick
            self.key_label.setText(words)
        else:
            self.gate.pick = pick
            self.gate_label.setText(words)
            self.door_label.setText(words)
        self._changed()

    def set_facts(self, code, reset):
        """The key's own KeyCode (or the one the fight gives it) and the door's own ResetInterval, as the words say them."""
        if (code, reset) != (self.code, self.reset):
            self.code, self.reset = code, reset
            self._words()

    def set_wrong(self, text=""):
        self.wrong.setText(text)
        self.wrong.setVisible(bool(text))

    def set_needs(self, text=""):
        self.needs.setText(text)
        self.needs.setVisible(bool(text))

    def _words(self):
        g = self.read()
        self.kind.setEnabled(g.on)
        self.stamp_line.setVisible(g.kind == FG.STAMP)
        self.item_line.setVisible(g.kind == FG.ITEM)
        for w in (self.quest, self.through, self.gate_label, self.choose, self.opened, self.door_label,
                  self.choose_door, self.key_label, self.choose_key):
            w.setEnabled(g.on)
        gn = self.gate_label.text() if g.pick is not None else ""
        kn = self.key_label.text() if g.key is not None else ""
        self.note.setText(" ".join(FG.lines(g, self.fight_name or "Pit Arena", gn, kn, self.code, self.reset,
                                            self.quests)))
        self.note.setVisible(g.on)

    def _kind_changed(self):
        """Another kind: a portal is no door, so the picks go and are chosen again."""
        self.gate = FG.Gate(self.gate.on, self.kind.currentData(), None, self.gate.quest, None)
        for lab in (self.gate_label, self.door_label, self.key_label):
            lab.setText(NOTHING)
        self._changed()

    def _changed(self):
        self._words()
        self.gate = self.read()
        self.changed.emit(self.gate)
