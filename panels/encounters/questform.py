"""The quest builder's right-hand form: what the NPC says and the quest's own settings.

So the fields, and their labels, are the Actions tab's for a
quest (`panels/npcbuilder/npcaction.py`), word for word, with "Kill the boss" added in
the same style; property names are only in tooltips.

**Why the form is built here and not shared.** The Actions tab is a part of the NPC
Builder's panel, not a widget of its own: it reads and writes the panel's state
(its tabs, the Who box's "Can be attacked" tick, the Save tab's quest SQL, the
pickers' shelves from the panel's worker), and a panel may import only `core`. Lifting
it into `core/` would have changed how the Actions tab is built and every mutation
anchored in it; so this form is built here with the same labels, and the one thing
both share is the description (`npcaction.blank`'s shape) that `core.npcaction` builds.

What differs from the Actions tab, because the quest builder draws the rest as boxes:
there is no "This NPC:" row (a quest NPC gives a quest) and no shop; the item to bring
and the reward are boxes on the canvas, so here they are a line naming the weenie
with "Choose…" (the same search window as "+ Add"); the creatures that count are
boxes too, so the Actions tab's "Copy" for the kill quest string is a line saying how
they are added; and "Bring me an item" has "The item carries a pick-up timer" for
the fetch quest (D), whose timer the plan writes on the item.

**A quest as lists**: a quest read wide - a stock
NPC's, or one of these whose replies were given rows of their own - is shown as
`core.npcrows.QuestParts` in place of the click lines, the quest's box and the aloud
lines, the same lists in the same words as the Actions tab; a new quest starts on the
single fields as before, with "+ line", "+ reward", "+ other" under each reply
(`widen`, which the page answers by making the quest lists). Nothing the single fields
write changed: a new quest's output is byte for byte what it was.

Each reply box says it is what the NPC says then (`core.npcrows.SAYS`), and Reward's XP
is `core.npcrows.XpReward`.

`changed` is emitted after every edit made by hand; `fill` puts a description in
without emitting it.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QGroupBox, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)

from core import npcaction as D
from core import npcparts as NP
from core import npcrows as R
from core.roomy import Flow, loose, narrow

ROW_H = 22
# the Actions tab's words (panels/npcbuilder/npcaction.py), and "Kill the boss" in their style
KINDS = ((D.BRING, "Bring me an item"), (D.TALK_TO, "Talk to me"), (D.KILL, "Kill creatures"),
         (D.BOSS, "Kill the boss"))
KIND_HELP = {D.BRING: "The player drags the item onto the NPC; it is taken only when there are enough.",
             D.TALK_TO: "Talking to the NPC once is the task: a first-time line, then an already-done line.",
             D.KILL: "Clicking starts the task; kills are counted; clicking again when enough are done rewards.",
             D.BOSS: "Clicking starts the task; the boss's death marks the player who killed it; clicking "
                     "again rewards."}
HINT = "In a line, %n is the NPC's name and %s the player's."
CREATURES_LINE = "Each creature that counts is a box: \"+ Add\" on the NPC's box adds one."
BOSS_LINE = "Each boss is a box: \"+ Add\" on the NPC's box adds one."
TIMER_TIP = ("Quest (33) = <quest name>Pickup on the item, with its own row: a player who picks one up from a "
             "corpse or a generator is marked, and cannot pick up another until the quest can be done again.")

WHY_LISTS = ("The form changed because you added a line: a reply with more than one line is a list. "
             "What the quest wrote before is the same; only your new line is added.")
TIMER_LINE = "The player can pick the item up only as often as the quest allows."
# one more line, shown at once while the tick is on
COPY_LINE = "The quest will use a copy of the item that cannot stack (a new WCID in this project)."


def _label(text, parent):
    lab = loose(QLabel(text, parent))
    lab.setWordWrap(True)
    return lab


class LinesEdit(QWidget):
    """Lines to say, as on the Actions tab: type one and press Enter (or Add); pick one
    to remove it or move it; a double click edits a line in place."""
    changed = Signal()

    def __init__(self, placeholder, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.list = QListWidget(self)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setWordWrap(True)
        self.list.setMinimumWidth(80)
        self.list.setFixedHeight(4 * ROW_H + 2 * self.list.frameWidth())
        self.list.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.list.itemChanged.connect(lambda _i: self.changed.emit())
        v.addWidget(self.list)
        self.entry = QLineEdit(self)
        self.entry.setPlaceholderText(placeholder)
        self.entry.returnPressed.connect(self.add)
        v.addWidget(self.entry)
        row = QWidget(self)
        f = Flow(row, gap=4)
        for word, tip, slot in (("Add", "Add the line typed above to the end.", self.add),
                                ("Remove", "Take the line picked off.", self.remove),
                                ("Up", "Move the line picked up one.", lambda: self.move(-1)),
                                ("Down", "Move the line picked down one.", lambda: self.move(1))):
            b = QPushButton(word, row)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            f.addWidget(b)
        v.addWidget(row)

    def lines(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def set_lines(self, lines):
        self.list.blockSignals(True)
        self.list.clear()
        for t in lines:
            it = QListWidgetItem(t)
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            self.list.addItem(it)
        self.list.blockSignals(False)

    def add(self):
        text = self.entry.text().strip()
        if not text:
            return False
        self.list.blockSignals(True)
        it = QListWidgetItem(text)
        it.setFlags(it.flags() | Qt.ItemIsEditable)
        self.list.addItem(it)
        self.list.blockSignals(False)
        self.entry.clear()
        self.changed.emit()
        return True

    def remove(self):
        r = self.list.currentRow()
        if r < 0:
            return False
        self.list.takeItem(r)
        self.changed.emit()
        return True

    def move(self, step):
        r, to = self.list.currentRow(), self.list.currentRow() + step
        if r < 0 or not 0 <= to < self.list.count():
            return False
        self.list.blockSignals(True)
        it = self.list.takeItem(r)
        self.list.insertItem(to, it)
        self.list.setCurrentRow(to)
        self.list.blockSignals(False)
        self.changed.emit()
        return True


class QuestForm(QWidget):
    """What the NPC says and the quest's settings (module docstring)."""
    changed = Signal()
    choose = Signal(str)          # "item" or "reward": the page opens the search window
    timer = Signal(bool)          # "The item carries a pick-up timer" ticked or not
    widen = Signal(str, str, object)   # "+ line"... under a reply: (its field, the group, the button)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.filling = False
        self.kind = D.BRING
        v = QVBoxLayout(self)
        v.setSpacing(6)

        # says to the player who clicks it
        box = QGroupBox(self)
        self.click_box = box
        b = QVBoxLayout(box)
        b.addWidget(_label("<b>Says to the player who clicks it</b>", box))
        b.addWidget(_label("Only that player sees it. " + HINT, box))
        self.click_lines = LinesEdit("Type a line, then press Enter", box)
        self.click_lines.changed.connect(self._edited)
        b.addWidget(self.click_lines)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.order_group = QButtonGroup(box)
        self.in_order = QPushButton("One after another", row)
        self.in_order.setToolTip("Every line, in order, each click.")
        self.at_random = QPushButton("At random", row)
        self.at_random.setToolTip("One line each click, picked at random, each as often as the others.")
        for btn in (self.in_order, self.at_random):
            btn.setCheckable(True)
            btn.clicked.connect(self._edited)
            self.order_group.addButton(btn)
            f.addWidget(btn)
        self.in_order.setChecked(True)
        b.addWidget(row)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.turns = QCheckBox("Turns to the player", row)
        self.turns.setChecked(True)
        self.turns.toggled.connect(self._edited)
        f.addWidget(self.turns)
        f.addWidget(QLabel("Gesture", row))
        self.gesture = narrow(QComboBox(row), 8)
        for word, motion in D.GESTURES:
            self.gesture.addItem(word, motion)
        self.gesture.setToolTip("A motion it makes before speaking.")
        self.gesture.currentIndexChanged.connect(self._edited)
        f.addWidget(self.gesture)
        b.addWidget(row)
        self.click_note = _label("", box)
        b.addWidget(self.click_note)
        v.addWidget(box)

        v.addWidget(self._quest_box())
        self.parts = R.QuestParts(self, kill_words=lambda counter, kind: BOSS_LINE if kind == NP.BOSS
                                  else CREATURES_LINE)
        self.parts.changed.connect(self._edited)
        self.parts.hide()
        self.why_lists = _label("", self)          # said when "+ line" changed the layout (`widened`)
        self.why_lists.hide()
        v.addWidget(self.why_lists)
        v.addWidget(self.parts)

        # says aloud
        box = QGroupBox(self)
        self.aloud_box = box
        b = QVBoxLayout(box)
        b.addWidget(_label("<b>Says aloud to everyone nearby</b>", box))
        self.aloud_on = QCheckBox("Turn on", box)
        self.aloud_on.setToolTip("Tick to have it speak now and then to every player near it, without being "
                                 "clicked.")
        self.aloud_on.toggled.connect(self._edited)
        b.addWidget(self.aloud_on)
        b.addWidget(_label("Every player close by sees it, as speech. " + HINT, box))
        self.aloud_lines = LinesEdit("Type a line, then press Enter", box)
        self.aloud_lines.changed.connect(self._edited)
        b.addWidget(self.aloud_lines)
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("About every", row))
        self.aloud_every = QSpinBox(row)
        self.aloud_every.setRange(5, 86400)
        self.aloud_every.setValue(60)
        self.aloud_every.setSuffix(" seconds")
        self.aloud_every.setToolTip("On average: each line is picked at random, so it is never exact.")
        self.aloud_every.valueChanged.connect(self._edited)
        f.addWidget(self.aloud_every)
        b.addWidget(row)
        v.addWidget(box)
        self.said = _label("", self)
        v.addWidget(self.said)
        v.addStretch(1)

    def _line(self, form, label, tip="", reply=None):
        lay = form.layout()
        lab = _label(label, form)
        lay.addWidget(lab)
        e = QLineEdit(form)
        e.setToolTip(tip or R.SAYS_TIP)
        if reply is not None:
            e.setPlaceholderText(R.SAYS)
        e.textChanged.connect(self._edited)
        lay.addWidget(e)
        e.label, e.extras = lab, None
        if reply is not None:               # "+ line", "+ reward", "+ other": the page makes the quest lists
            e.extras = R.Extras(form)
            e.extras.wanted.connect(lambda group, r=reply, x=e.extras: self.widen.emit(r, group, x.buttons[group]))
            lay.addWidget(e.extras)
        return e

    def _count(self, parent, words, low, high, value, tip=""):
        row = QWidget(parent)
        f = Flow(row, gap=4)
        f.addWidget(QLabel(words, row))
        s = QSpinBox(row)
        s.setRange(low, high)
        s.setValue(value)
        if tip:
            s.setToolTip(tip)
        s.valueChanged.connect(self._edited)
        f.addWidget(s)
        parent.layout().addWidget(row)
        return s

    def _form(self, box):
        form = QWidget(box)
        QVBoxLayout(form).setContentsMargins(0, 0, 0, 0)
        box.layout().addWidget(form)
        return form

    def _quest_box(self):
        box = QGroupBox(self)
        self.quest_box = box
        b = QVBoxLayout(box)
        b.addWidget(QLabel("<b>The quest</b>", box))
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Quest type:", row))
        self.kind_group = QButtonGroup(box)
        self.kind_btns = {}
        for key, word in KINDS:
            btn = QPushButton(word, row)
            btn.setCheckable(True)
            btn.setToolTip(KIND_HELP[key])
            btn.clicked.connect(lambda _c=False, k=key: self.set_kind(k))
            self.kind_group.addButton(btn)
            self.kind_btns[key] = btn
            f.addWidget(btn)
        self.kind_btns[D.BRING].setChecked(True)
        b.addWidget(row)
        self.kind_help = _label(KIND_HELP[D.BRING], box)
        b.addWidget(self.kind_help)
        b.addWidget(QLabel("Quest name", box))
        self.quest_name = QLineEdit(box)
        self.quest_name.setPlaceholderText("One word, e.g. FindTheCrystal")
        self.quest_name.setToolTip("What the server remembers each player by. Spaces and marks are taken out "
                                   "and each word starts with a capital.")
        self.quest_name.textChanged.connect(self._edited)
        b.addWidget(self.quest_name)
        self.quest_name_said = _label("", box)
        b.addWidget(self.quest_name_said)
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Can be done again:", row))
        self.again_group = QButtonGroup(box)
        self.again_never = QPushButton("Never", row)
        self.again_after = QPushButton("After", row)
        for btn in (self.again_never, self.again_after):
            btn.setCheckable(True)
            btn.clicked.connect(self._edited)
            self.again_group.addButton(btn)
            f.addWidget(btn)
        self.again_never.setChecked(True)
        self.again_hours = QSpinBox(row)
        self.again_hours.setRange(1, 8760)
        self.again_hours.setValue(20)
        self.again_hours.setSuffix(" hours")
        self.again_hours.valueChanged.connect(self._edited)
        f.addWidget(self.again_hours)
        b.addWidget(row)
        again_line = _label(R.AGAIN_HOURS_LINE, box)
        again_line.setToolTip(R.AGAIN_HOURS_TIP)
        b.addWidget(again_line)
        b.addWidget(_label(R.REPLIES_HEAD, box))
        b.addWidget(_label(R.REPLIES_LINE + " " + HINT, box))

        # bring me an item
        form = self.bring_form = self._form(box)
        form.layout().addWidget(QLabel("The item to bring", form))
        self.bring_said = _label("No item picked.", form)
        form.layout().addWidget(self.bring_said)
        row = QWidget(form)
        f = Flow(row, gap=4)
        self.bring_choose = QPushButton("Choose…", row)
        self.bring_choose.setToolTip("Find the item by name or WCID, in the project and Base ACE.")
        self.bring_choose.clicked.connect(lambda: self.choose.emit("item"))
        f.addWidget(self.bring_choose)
        form.layout().addWidget(row)
        self.bring_count = self._count(form, "How many", 1, 1000, 1, "How many the player must have; all are "
                                       "taken together.")
        self.timer_tick = QCheckBox("The item carries a pick-up timer", form)
        self.timer_tick.setToolTip(TIMER_TIP)
        self.timer_tick.toggled.connect(self._timer)
        form.layout().addWidget(self.timer_tick)
        form.layout().addWidget(_label(TIMER_LINE, form))
        self.copy_line = _label(COPY_LINE, form)
        self.copy_line.setVisible(False)              # shown with the tick: it has its parent already
        self.timer_tick.toggled.connect(self.copy_line.setVisible)
        form.layout().addWidget(self.copy_line)
        form.layout().addWidget(_label(R.OTHER_ITEM, form))
        self.took_line = self._line(form, "When the player hands them over", reply="took")
        self.too_few_line = self._line(form, "When the player has too few", reply="too_few")

        # talk to me
        form = self.talkto_form = self._form(box)
        self.first_line = self._line(form, "The first time", reply="first")

        # kill creatures
        form = self.kill_form = self._form(box)
        self.kill_count = self._count(form, "How many kills", 1, 100000, 10)
        self.start_line = self._line(form, "When the task starts", reply="start")
        self.not_yet_line = self._line(form, "When it is not done yet", reply="not_yet")
        self.done_line = self._line(form, "When it is done", reply="done")
        self.creature_line = _label(CREATURES_LINE, form)
        form.layout().addWidget(self.creature_line)

        # kill the boss
        form = self.boss_form = self._form(box)
        self.boss_start_line = self._line(form, "When the boss is not killed yet", reply="start")
        self.boss_done_line = self._line(form, "When the boss has been killed", reply="done")
        form.layout().addWidget(_label(BOSS_LINE, form))

        self.again_line = self._line(box, "When the player comes back too soon, or it is done", reply="again")
        b.addWidget(QLabel("<b>Reward</b>", box))
        self.reward_said = _label("No reward item.", box)
        b.addWidget(self.reward_said)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.reward_choose = QPushButton("Choose…", row)
        self.reward_choose.setToolTip("Find the reward item by name or WCID, in the project and Base ACE.")
        self.reward_choose.clicked.connect(lambda: self.choose.emit("reward"))
        f.addWidget(self.reward_choose)
        self.reward_clear = QPushButton("No item", row)
        self.reward_clear.setToolTip("Give no item.")
        self.reward_clear.clicked.connect(lambda: self.choose.emit("no reward"))
        f.addWidget(self.reward_clear)
        b.addWidget(row)
        self.reward_count = self._count(box, "How many", 1, 1000, 1)
        b.addWidget(_label(R.XP_HEAD, box))
        self.reward_xp = R.XpReward(box)            # the only place XP is set
        self.reward_xp.changed.connect(self._edited)
        b.addWidget(self.reward_xp)
        self.quest_missing = _label("", box)
        self.quest_missing.setStyleSheet("color: #b05000;")
        b.addWidget(self.quest_missing)
        return box

    # ---- in and out ---------------------------------------------------------------
    def set_kind(self, kind):
        self.kind = kind
        self.kind_btns[kind].setChecked(True)
        self._show_kind()
        self._edited()

    def _timer(self, on):
        if not self.filling:
            self.timer.emit(bool(on))

    def _edited(self, *_a):
        if not self.filling:
            self.changed.emit()

    def fill(self, does, names=None, item_timer=False, base_quests=()):
        """Put a description in (no `changed`). `names` {WCID: name} for the item and
        reward lines; `base_quests` Base ACE's quest names, folded, for the clash line."""
        names = names or {}
        if self._lists(does, names, base_quests):
            return self.show_words(does, names, base_quests)
        self.filling = True
        try:
            d, q = does, does["quest"]
            self.click_lines.set_lines(d["click"]["lines"])
            (self.at_random if d["click"].get("random") else self.in_order).setChecked(True)
            self.turns.setChecked(bool(d["click"].get("turn", True)))
            at = self.gesture.findData(int(d["click"].get("gesture") or 0))
            self.gesture.setCurrentIndex(max(at, 0))
            self.aloud_on.setChecked(bool(d["aloud"].get("on")))
            self.aloud_lines.set_lines(d["aloud"].get("lines") or [])
            self.aloud_every.setValue(int(d["aloud"].get("every") or 60))
            self.kind = q.get("kind") or D.BRING
            self.kind_btns.get(self.kind, self.kind_btns[D.BRING]).setChecked(True)
            if self.quest_name.text() != q.get("name", ""):
                self.quest_name.setText(q.get("name", ""))
            hours = int(q.get("hours") or 0)
            (self.again_after if hours > 0 else self.again_never).setChecked(True)
            if hours > 0:
                self.again_hours.setValue(hours)
            self.bring_count.setValue(max(1, int(q.get("count") or 1)))
            self.timer_tick.setChecked(bool(item_timer))
            for e, k in ((self.took_line, "took"), (self.too_few_line, "too_few"), (self.first_line, "first"),
                         (self.not_yet_line, "not_yet"), (self.again_line, "again")):
                if e.text() != (q.get(k) or ""):
                    e.setText(q.get(k) or "")
            for e, k in ((self.start_line, "start"), (self.done_line, "done"),
                         (self.boss_start_line, "start"), (self.boss_done_line, "done")):
                if e.text() != (q.get(k) or ""):
                    e.setText(q.get(k) or "")
            self.kill_count.setValue(max(1, int(q.get("kills") or 1)))
            self.reward_count.setValue(max(1, int(q.get("reward_count") or 1)))
            self.reward_xp.set_values(q)
        finally:
            self.filling = False
        self.show_words(does, names, base_quests)

    def read_into(self, does):
        """Every box into the description `does`, in place (its quest's item, reward and
        mode are the page's). A quest as lists is edited in `parts`, not in these boxes."""
        if does.get("wide"):
            return does
        d, q = does, does["quest"]
        d["click"].update(lines=self.click_lines.lines(), random=self.at_random.isChecked(),
                          turn=self.turns.isChecked(), gesture=int(self.gesture.currentData() or 0))
        d["aloud"].update(on=self.aloud_on.isChecked(), lines=self.aloud_lines.lines(),
                          every=self.aloud_every.value())
        boss = self.kind == D.BOSS
        q.update(kind=self.kind, name=self.quest_name.text(),
                 hours=self.again_hours.value() if self.again_after.isChecked() else 0,
                 count=self.bring_count.value(), took=self.took_line.text(), too_few=self.too_few_line.text(),
                 first=self.first_line.text(), kills=self.kill_count.value(),
                 start=(self.boss_start_line if boss else self.start_line).text(),
                 not_yet=self.not_yet_line.text(),
                 done=(self.boss_done_line if boss else self.done_line).text(), again=self.again_line.text(),
                 reward_count=self.reward_count.value(), **self.reward_xp.values())
        return does

    def _show_kind(self):
        kind = self.kind
        self.kind_help.setText(KIND_HELP.get(kind, ""))
        for k, form in ((D.BRING, self.bring_form), (D.TALK_TO, self.talkto_form), (D.KILL, self.kill_form),
                        (D.BOSS, self.boss_form)):
            form.setVisible(k == kind)
        many = self.bring_count.value() > 1
        self.too_few_line.setVisible(many)
        self.too_few_line.label.setVisible(many)
        self.too_few_line.extras.setVisible(many)
        self.again_hours.setEnabled(self.again_after.isChecked())
        self.click_note.setText("After these lines it checks the quest." if kind != D.BRING else "")
        self.click_note.setVisible(bool(self.click_note.text()))
        for w in (self.aloud_lines, self.aloud_every.parentWidget()):
            w.setEnabled(self.aloud_on.isChecked())

    def show_words(self, does, names=None, base_quests=()):
        """The lines worked out from the description: written as, the clash with Base
        ACE, the item and reward named, what is missing, what it writes."""
        names = names or {}
        if self._lists(does, names, base_quests):
            r = D.build(does, names)
            words = " ".join(t if t.endswith(".") else t + "." for t in r.said)
            self.said.setText(("What it writes: " + words) if words else "")
            self.said.setToolTip(self.said.text())
            return
        q = does["quest"]
        self._show_kind()
        name = D.quest_name(q.get("name"))
        said = []
        typed = self.quest_name.text()            # the description keeps the cleaned name; say what it became
        if name and name != typed.strip():
            said.append(f"Written as {name}.")
        clash = [n for n in ([name, D.counter_name(name)] if self.kind == D.KILL else
                             [name, D.boss_flag_name(name)] if self.kind == D.BOSS else [name])
                 if n and n.casefold() in base_quests]
        if clash:
            said.append(f"Base ACE already has a quest named {clash[0]}: importing this file would replace it. "
                        "Pick another name.")
        self.quest_name_said.setText(" ".join(said))
        self.quest_name_said.setVisible(bool(said))
        item = int(q.get("item") or 0)
        self.bring_said.setText(f"Item: {names.get(item) or 'WCID'} ({item})" if item else "No item picked.")
        rw = int(q.get("reward") or 0)
        self.reward_said.setText(f"Reward item: {names.get(rw) or 'WCID'} ({rw})" if rw else "No reward item.")
        self.reward_said.setToolTip(self.reward_said.text())
        r = D.build(does, names)
        self.quest_missing.setText(" ".join(r.missing[:1]))
        self.quest_missing.setVisible(bool(self.quest_missing.text()))
        words = " ".join(t if t.endswith(".") else t + "." for t in r.said)
        self.said.setText(("What it writes: " + words) if words else "")
        self.said.setToolTip(self.said.text())

    def widened(self):
        """After "+ line", "+ reward" or "+ other" made the quest lists: one line, above
        the lists, saying why the form changed."""
        self.why_lists.setText(WHY_LISTS)
        self.why_lists.setVisible(True)

    def _lists(self, does, names, base_quests):
        """A quest as lists shown in `parts`, the single fields' boxes hidden: True; a quest
        on the single fields: the boxes shown again, False."""
        wide = bool(does.get("wide"))
        if not wide:
            self.why_lists.setVisible(False)
        for w in (self.click_box, self.quest_box, self.aloud_box):
            w.setVisible(not wide)
        self.parts.setVisible(wide)
        if wide:
            self.parts.fill(does, names, base_quests)
        return wide
