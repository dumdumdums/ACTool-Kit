"""The NPC Builder's "Actions" tab: what the NPC says and does - talks, gives a quest or
runs a shop - written by `core.npcaction` onto the weenie the builder saves, and the
quest's own row into the current project's quests folder by the same Save.

Words on screen are for someone who has never seen ACE's SQL: property names are
only in tooltips.

Top to bottom: "This NPC:" (Talks, Gives a quest, Runs a shop - one down;
"make the talks, gives a quest, runs a shop more noticeable", and of the mock-ups, "C": the
three larger and bold, the one picked filled in the theme's highlight colour, `ModeButton`),
the line saying what the one picked is, and a band in the same colour over the box it
opens (`MODE_BAND`: over the click lines for Talks, the quest for Gives a quest, the shop
for Runs a shop); a warning
when the NPC can be attacked; "Says to the player who clicks it" (not for a shop, whose
greeting is its "opens" line); the quest's box or the shop's; "Says aloud to everyone
nearby", a box with its own tick. Every change is worked out again at once (a few
dataclass rows) and shows on the SQL tab, with the quest file's SQL under the NPC's.

**An NPC that already exists**: "Copy what an NPC does…" fills the
tab from an NPC of the project or of Base ACE and writes nothing; "Open an NPC…" opens one
of the project's NPCs to edit what it does in its own file - a banner over the tabs, every
other place that writes an NPC or changes the one being built greyed (that NPC's
description held aside, `action_held`, and given back on "Stop editing"), and "Save what it
does", which writes `core.npcopen.plan`'s text after one question, a check that the file
has not changed on disk, a safe write and a take-back on failure. An NPC is read as the
Quest builder reads one (`core.encounter.quests.described`), so the two agree. One the
tab cannot show is said in one line with "Open in the advanced editor" under it, which
opens it on the Advanced tab (advanced.py), where every emote is shown as it is.

**Where the work happens.** The names to pick items from - every weenie of the base ACE
library and the current project's - come from the panel's worker with the stock NPCs
(`baselib.list`, no text read) and the projects' survey; finding is
`core.weenielist.Shelf`. Nothing here reads a file.
"""
import copy
import os

from PySide6.QtCore import QFile, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QSpinBox, QTableView,
                               QVBoxLayout, QWidget)

from core.fileact import FileRow
from core.pathsay import said as native
from core import emotefiles
from core import npcaction as D
from core import npcrows as R
from core import rightclick
from core import questevent as qe
from core import sqlcolour
from core import weenielist as wl
from core.roomy import Elided, Flow, loose, narrow

ACTIONS_TAB = "Actions"
ROW_H = 22
MODES = ((D.TALK, "Talks"), (D.QUEST, "Gives a quest"), (D.SHOP, "Runs a shop"))
MODE_HELP = {D.TALK: "It says something when clicked, and can talk aloud now and then.",
             D.QUEST: "It gives the player a task and rewards them for doing it.",
             D.SHOP: "Clicking it opens a shop window to buy and sell."}
ONE_ONLY = ("An NPC does one of these three: a quest NPC cannot also run a shop. For a shop as well, make a "
            "second NPC (File \u25b8 New NPC, or Save as a new NPC to keep this one's look).")
# the band over the box each one opens, in the highlight colour as the button picked
MODE_BAND = {D.TALK: "Talks - what it says when clicked, and aloud",
             D.QUEST: "Gives a quest - the task, its lines and its reward",
             D.SHOP: "Runs a shop - what it sells and buys, and its lines"}
MODE_SCALE = 1.25                  # the three buttons' words, against the words around them
MODE_STYLE = ("QPushButton { font-weight: bold; padding: 4px 12px; border: 1px solid palette(mid); "
              "border-radius: 4px; background: palette(button); color: palette(button-text); }"
              "QPushButton:hover { border: 1px solid palette(highlight); }"
              "QPushButton:checked { background: palette(highlight); color: palette(highlighted-text); "
              "border: 1px solid palette(highlight); }"
              "QPushButton:disabled { color: palette(mid); }")
BAND_STYLE = ("QLabel { background: palette(highlight); color: palette(highlighted-text); font-weight: bold; "
              "padding: 3px 8px; border-radius: 4px; }")
KINDS = ((D.BRING, "Bring me an item"), (D.TALK_TO, "Talk to me"), (D.KILL, "Kill creatures"),
         (D.BOSS, "Kill the boss"))
KIND_HELP = {D.BRING: "The player drags the item onto the NPC; it is taken only when there are enough.",
             D.TALK_TO: "Talking to the NPC once is the task: a first-time line, then an already-done line.",
             D.KILL: "Clicking starts the task; kills are counted; clicking again when enough are done rewards.",
             D.BOSS: "Clicking starts the task; the boss's death marks the player who killed it; clicking "
                     "again rewards."}
HINT = "In a line, %n is the NPC's name and %s the player's."
ATTACK_WARN = ("\"Can be attacked\" is ticked (Details, over the 3D view): whether players can talk to an NPC "
               "that can be attacked is not yet known. Untick it for an NPC that talks.")
SHOP_NO_CLICK = ("A shop has no click lines: clicking opens the shop, and its greeting is the line \"When a "
                 "player opens the shop\" below.")
IMPORT_LINE = ("The server reads a new quest only after {cmds} in game, or a restart.")
COPY_BUTTON = "Copy what an NPC does…"
OPEN_BUTTON = "Open an NPC…"
NEW_BUTTON = "New NPC"
SAVE_ACTION = "Save what it does"
STOP_EDITING = "Stop editing"
OPEN_ADVANCED = "Open in the advanced editor"   #an NPC the lists do not open


class LinesEdit(QWidget):
    """Lines to say: type one and press Enter (or Add); pick one to remove it or move it.
    A double click edits a line in place."""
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
        self.buttons = {}
        for word, tip, slot in (("Add", "Add the line typed above to the end.", self.add),
                                ("Remove", "Take the line picked off.", self.remove),
                                ("Up", "Move the line picked up one.", lambda: self.move(-1)),
                                ("Down", "Move the line picked down one.", lambda: self.move(1))):
            b = QPushButton(word, row)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            f.addWidget(b)
            self.buttons[word] = b
        v.addWidget(row)
        # a right click on a line: Remove, Up and Down, as their buttons (core/rightclick.py)
        rightclick.attach(self.list, lambda hit: [self.buttons["Remove"], None, self.buttons["Up"],
                                                  self.buttons["Down"]] if hit is not None else [])

    def lines(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def set_lines(self, lines):
        self.list.blockSignals(True)
        self.list.clear()
        for t in lines:
            self._put(t)
        self.list.blockSignals(False)
        self.changed.emit()

    def _put(self, text, at=None):
        it = QListWidgetItem(text)
        it.setFlags(it.flags() | Qt.ItemIsEditable)
        if at is None:
            self.list.addItem(it)
        else:
            self.list.insertItem(at, it)
        return it

    def add(self):
        text = self.entry.text().strip()
        if not text:
            return False
        self.list.blockSignals(True)
        self._put(text)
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
        r = self.list.currentRow()
        to = r + step
        if r < 0 or not 0 <= to < self.list.count():
            return False
        self.list.blockSignals(True)
        it = self.list.takeItem(r)
        self.list.insertItem(to, it)
        self.list.setCurrentRow(to)
        self.list.blockSignals(False)
        self.changed.emit()
        return True


class ItemPick(QWidget):
    """Find a weenie by name or WCID in Base ACE and the current project. A click picks it
    (`picked`); a double click or Enter takes it (`taken`)."""
    picked = Signal(int)
    taken = Signal(int)

    def __init__(self, rows=5, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.find = QLineEdit(self)
        self.find.setPlaceholderText("Find by name or WCID")
        self.find.textChanged.connect(self._find)
        v.addWidget(self.find)
        self.model = wl.RowsModel(["WCID", "Name", "Class name", "From"], ROW_H, self)
        self.view = QTableView(self)
        self.view.setModel(self.model)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setDefaultSectionSize(ROW_H)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setTextElideMode(Qt.ElideRight)
        h = self.view.horizontalHeader()
        h.setMinimumSectionSize(24)
        fm = self.view.fontMetrics()
        # the WCID, the class name (a project's weenies: two of one name differ here, his pass 3 F9) and where
        # it is from, each sized to fit; the name takes the rest
        for c, widest in ((0, "0000000"), (2, "PassApple00000"), (3, "Base ACE")):
            h.setSectionResizeMode(c, QHeaderView.Fixed)
            h.resizeSection(c, fm.horizontalAdvance(widest) + 14)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        self.view.setFixedHeight(rows * ROW_H + h.sizeHint().height() + 2 * self.view.frameWidth())
        self.view.setMinimumWidth(80)
        self.view.clicked.connect(lambda i: self.picked.emit(self.model.values[i.row()]))
        self.view.doubleClicked.connect(lambda i: self.taken.emit(self.model.values[i.row()]))
        v.addWidget(self.view)
        self.shelf = None

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.current() is not None:
            self.taken.emit(self.current())
            return
        super().keyPressEvent(event)

    def current(self):
        rows = self.view.selectionModel().selectedRows()
        return self.model.values[rows[0].row()] if rows else None

    def set_shelf(self, shelf):
        self.shelf = shelf
        self._find()

    def _find(self, *_a):
        if self.shelf is None:
            self.model.set_rows([], [])
            return
        got = self.shelf.find(self.find.text())
        where = getattr(self.shelf, "where", {})
        self.model.set_rows([(r[0], r[1], where.get(r[0], ""), "Project" if r[3] == wl.PROJECT else "Base ACE")
                             for r in got], [r[0] for r in got])

    def select(self, wcid):
        for i, v in enumerate(self.model.values):
            if v == wcid:
                self.view.selectRow(i)
                return True
        return False


class ModeButton(QPushButton):
    """One of Talks, Gives a quest, Runs a shop: its words MODE_SCALE times the application's,
    followed when those change (`fontChanged`, as the size checks change them), so the row
    grows with the words around it rather than staying one size."""

    def __init__(self, word, parent=None):
        super().__init__(word, parent)
        self.setStyleSheet(MODE_STYLE)
        self._size(QApplication.font())
        # a font of its own takes no part in the application's changes: follow them here
        QApplication.instance().fontChanged.connect(self._size)

    def _size(self, font):
        f = QFont(font)
        f.setPointSizeF(f.pointSizeF() * MODE_SCALE)     # bold from MODE_STYLE
        self.setFont(f)


def _band(key, parent):
    """The band over the box a mode opens, in the colour of the button picked."""
    lab = _label(MODE_BAND[key], parent)
    lab.setStyleSheet(BAND_STYLE)
    lab.hide()
    return lab


def _label(text, parent):
    lab = loose(QLabel(text, parent))
    lab.setWordWrap(True)
    return lab


class NpcActionTab:
    """The Actions tab, mixed into the panel: `self.does` is the description (core.npcaction)."""

    def _action_state(self):
        self.does = D.blank()
        self.action_extras = []         # every "+ line / + reward / + other" row, greyed while the quest has no name
        self.action_base = []           # [(wcid, name, "", BASE)] of Base ACE, from the worker
        self.action_quests_base = set() # Base ACE's quest names, folded
        self.action_names = {}          # WCID -> name, for the words
        self.action_filling = False
        self.editing = None           # core.npcopen.Opened of the NPC being edited ("Open an NPC…"), or None
        self.action_held = None         # the new NPC's description, kept while another NPC is edited
        self.edit_start = None        # the opened NPC's description as read: what "unsaved" is measured against
        self.edit_dirty = False
        self.edit_quests = None       # the quests folder of the project the NPC was opened from
        # the window to pick an NPC from: a test puts its own in its place (title, rows, note) -> WCID or None
        self.npc_chooser = self._choose_npc
        self.kill_creatures = []        # WCIDs picked as the creatures a kill quest counts: a list to work from
        self.kill_paths = {}            # WCID -> the project file of a weenie, for that list
        self.action_adv_offer = None    # (wcid, path or None) of an NPC the lists did not open: the advanced editor's

    # ---- the tab ---------------------------------------------------------------------
    def _action_tab(self):
        page = QWidget()
        self.action_page = page
        page.installEventFilter(self)     # its least width changes with what it shows: the tabs are fitted again
        v = QVBoxLayout(page)
        v.setSpacing(6)
        self._action_open_row(page, v)
        row = QWidget(page)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("<b>This NPC:</b>", row))
        self.mode_group = QButtonGroup(page)
        self.mode_btns = {}
        for key, word in MODES:
            b = ModeButton(word, row)
            b.setCheckable(True)
            b.setToolTip(MODE_HELP[key])
            b.clicked.connect(lambda _c=False, k=key: self.set_action_mode(k))
            self.mode_group.addButton(b)
            self.mode_btns[key] = b
            f.addWidget(b)
        self.mode_btns[D.TALK].setChecked(True)
        v.addWidget(row)
        self.mode_help = _label(MODE_HELP[D.TALK], page)
        v.addWidget(self.mode_help)
        self.attack_warn = _label(ATTACK_WARN, page)
        self.attack_warn.setStyleSheet("color: #b05000;")
        v.addWidget(self.attack_warn)
        self.attack_warn.hide()

        self.mode_bands = {key: _band(key, page) for key, _w in MODES}
        v.addWidget(self.mode_bands[D.TALK])
        # says to the player who clicks it
        box = QGroupBox(page)
        self.click_box = box
        b = QVBoxLayout(box)
        b.addWidget(_label("<b>Says to the player who clicks it</b>", box))
        b.addWidget(_label("Only that player sees it. " + HINT, box))
        self.click_lines = LinesEdit("Type a line, then press Enter", box)
        self.click_lines.changed.connect(self._action_changed)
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
            btn.clicked.connect(self._action_changed)
            self.order_group.addButton(btn)
            f.addWidget(btn)
        self.in_order.setChecked(True)
        b.addWidget(row)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.turns = QCheckBox("Turns to the player", row)
        self.turns.setChecked(True)
        self.turns.toggled.connect(self._action_changed)
        f.addWidget(self.turns)
        f.addWidget(QLabel("Gesture", row))
        self.gesture = narrow(QComboBox(row), 8)
        for word, motion in D.GESTURES:
            self.gesture.addItem(word, motion)
        self.gesture.setToolTip("A motion it makes before speaking.")
        self.gesture.currentIndexChanged.connect(self._action_changed)
        f.addWidget(self.gesture)
        b.addWidget(row)
        self.click_note = _label("", box)
        b.addWidget(self.click_note)
        v.addWidget(box)
        self.shop_no_click = _label(SHOP_NO_CLICK, page)
        v.addWidget(self.shop_no_click)
        self.shop_no_click.hide()

        v.addWidget(self.mode_bands[D.QUEST])
        v.addWidget(self._quest_box(page))
        self.action_parts = R.QuestParts(page, kill_words=self._kill_words, copy_counter=self._copy_counter)
        self.action_parts.ask_wcid = self._choose_item
        self.action_parts.spell_name = lambda sid: (getattr(self.lookups, "spell_names", None) or {}).get(sid, "")
        self.action_parts.changed.connect(self._parts_changed)
        self.action_parts.hide()
        v.addWidget(self.action_parts)
        v.addWidget(self.mode_bands[D.SHOP])
        v.addWidget(self._shop_box(page))

        # says aloud
        box = QGroupBox(page)
        self.aloud_box = box
        b = QVBoxLayout(box)
        b.addWidget(_label("<b>Says aloud to everyone nearby</b>", box))
        self.aloud_on = QCheckBox("Turn on", box)
        self.aloud_on.setToolTip("Tick to have it speak now and then to every player near it, without being "
                                 "clicked. A line is heard within about 20 m of it.")
        self.aloud_on.toggled.connect(self._action_changed)
        b.addWidget(self.aloud_on)
        b.addWidget(_label("Every player close by sees it, as speech. " + HINT, box))
        self.aloud_lines = LinesEdit("Type a line, then press Enter", box)
        self.aloud_lines.changed.connect(self._action_changed)
        b.addWidget(self.aloud_lines)
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("About every", row))
        self.aloud_every = QSpinBox(row)
        self.aloud_every.setRange(5, 86400)
        self.aloud_every.setValue(60)
        self.aloud_every.setSuffix(" seconds")
        self.aloud_every.setToolTip("On average: each line is picked at random, so it is never exact.")
        self.aloud_every.valueChanged.connect(self._action_changed)
        f.addWidget(self.aloud_every)
        b.addWidget(row)
        self.aloud_said = _label("", box)
        b.addWidget(self.aloud_said)
        v.addWidget(box)
        self.action_said = _label("", page)
        v.addWidget(self.action_said)
        self._action_edit_parts(page, v)
        v.addStretch(1)
        self.tabs.addTab(page, ACTIONS_TAB)
        self._fill_action()

    def _line(self, form, label, tip="", reply=None):
        """A labelled one-line text box, on the form's layout; for a quest's reply, its
        "+ line", "+ reward", "+ other" under it (`R.Extras`: the lists appear)."""
        lay = form.layout()
        lab = _label(label, form)
        lay.addWidget(lab)
        e = QLineEdit(form)
        if tip:
            e.setToolTip(tip)
        if reply is not None:               # a quest's reply: what the NPC says then
            e.setPlaceholderText(R.SAYS)
            e.setToolTip(tip or R.SAYS_TIP)
        e.textChanged.connect(self._action_changed)
        lay.addWidget(e)
        e.label, e.extras = lab, None
        if reply is not None:
            e.extras = R.Extras(form)
            self.action_extras.append(e.extras)
            e.extras.wanted.connect(lambda group, r=reply, x=e.extras: self.widen_with(r, group, x.buttons[group]))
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
        s.valueChanged.connect(self._action_changed)
        f.addWidget(s)
        parent.layout().addWidget(row)
        return s

    def _quest_box(self, page):
        box = QGroupBox(page)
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
            btn.clicked.connect(lambda _c=False, k=key: self.set_quest_kind(k))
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
        self.quest_name.textChanged.connect(self._action_changed)
        # the line that says why nothing is written yet stands beside the box it is about; cut to the room, the whole on hover
        name_row = QWidget(box)
        nr = QHBoxLayout(name_row)
        nr.setContentsMargins(0, 0, 0, 0)
        nr.addWidget(self.quest_name, 3)
        self.name_needed = Elided(name_row)
        self.name_needed.setStyleSheet("color: #b05000;")
        self.name_needed.hide()
        nr.addWidget(self.name_needed, 2)
        b.addWidget(name_row)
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
            btn.clicked.connect(self._action_changed)
            self.again_group.addButton(btn)
            f.addWidget(btn)
        self.again_never.setChecked(True)
        self.again_hours = QSpinBox(row)
        self.again_hours.setRange(1, 8760)
        self.again_hours.setValue(20)
        self.again_hours.setSuffix(" hours")
        self.again_hours.valueChanged.connect(self._action_changed)
        f.addWidget(self.again_hours)
        b.addWidget(row)
        again_line = _label(R.AGAIN_HOURS_LINE, box)
        again_line.setToolTip(R.AGAIN_HOURS_TIP)
        b.addWidget(again_line)
        b.addWidget(_label(R.REPLIES_HEAD, box))
        b.addWidget(_label(R.REPLIES_LINE, box))

        # bring me an item
        form = QWidget(box)
        QVBoxLayout(form).setContentsMargins(0, 0, 0, 0)
        self.bring_form = form
        form.layout().addWidget(QLabel("The item to bring", form))
        self.bring_pick = ItemPick(5, form)
        self.bring_pick.picked.connect(self._bring_picked)
        self.bring_pick.taken.connect(self._bring_picked)
        form.layout().addWidget(self.bring_pick)
        self.bring_said = _label("No item picked.", form)
        form.layout().addWidget(self.bring_said)
        self.bring_count = self._count(form, "How many", 1, 1000, 1, "How many the player must have; all are "
                                       "taken together.")
        form.layout().addWidget(_label(R.OTHER_ITEM, form))
        self.took_line = self._line(form, "When the player hands them over", reply="took")
        self.too_few_line = self._line(form, "When the player has too few", reply="too_few")
        self.too_few_label = self.too_few_line.label
        b.addWidget(form)

        # talk to me
        form = QWidget(box)
        QVBoxLayout(form).setContentsMargins(0, 0, 0, 0)
        self.talkto_form = form
        self.first_line = self._line(form, "The first time", reply="first")
        b.addWidget(form)

        # kill creatures
        form = QWidget(box)
        QVBoxLayout(form).setContentsMargins(0, 0, 0, 0)
        self.kill_form = form
        self.kill_count = self._count(form, "How many kills", 1, 100000, 10)
        self.start_line = self._line(form, "When the task starts", reply="start")
        self.not_yet_line = self._line(form, "When it is not done yet", reply="not_yet")
        self.done_line = self._line(form, "When it is done", reply="done")
        self.creature_line = _label("", form)
        form.layout().addWidget(self.creature_line)
        row = QWidget(form)
        f = Flow(row, gap=4)
        self.copy_kill = QPushButton("Copy", row)
        self.copy_kill.setToolTip("Copy the value to paste on each creature, in the Weenie panel. If a creature "
                                  "already has a KillQuest, KillQuest2 (49) or KillQuest3 (50) counts the same.")
        self.copy_kill.clicked.connect(self.copy_kill_quest)
        f.addWidget(self.copy_kill)
        form.layout().addWidget(row)
        # the creatures that count, kept here as a list to work from: the NPC Builder writes
        # nothing to them - each file named is the one that needs the text property
        form.layout().addWidget(_label("<b>The creatures that count</b> - a list to work from: nothing is written "
                                       "to them.", form))
        self.kill_list = QListWidget(form)
        self.kill_list.setMinimumWidth(80)
        self.kill_list.setFixedHeight(3 * ROW_H + 2 * self.kill_list.frameWidth())
        form.layout().addWidget(self.kill_list)
        self.kill_files = _label("", form)
        form.layout().addWidget(self.kill_files)
        row = QWidget(form)
        f = Flow(row, gap=4)
        rm = QPushButton("Remove", row)
        rm.setToolTip("Take the creature picked off this list.")
        rm.clicked.connect(self.remove_kill_creature)
        f.addWidget(rm)
        form.layout().addWidget(row)
        row = QWidget(form)
        f = Flow(row, gap=4)
        self.kill_add_btn = QPushButton("Add KillQuest to these creatures\u2026", row)
        self.kill_add_btn.setToolTip("Writes the quest's counter as the text property KillQuest (45) into each project "
                                     "creature file listed, after one question naming them. A file that already has "
                                     "another KillQuest gets KillQuest2 (49) or KillQuest3 (50) if free. Base ACE's "
                                     "creatures are never written: save a copy into the project first.")
        self.kill_add_btn.clicked.connect(lambda: self.offer_kill_quest())
        f.addWidget(self.kill_add_btn)
        form.layout().addWidget(row)
        self.kill_said = _label("", form)
        form.layout().addWidget(self.kill_said)
        form.layout().addWidget(_label("Add: find a creature, then double click it (or press Enter).", form))
        self.kill_pick = ItemPick(4, form)
        self.kill_pick.taken.connect(self.add_kill_creature)
        form.layout().addWidget(self.kill_pick)
        b.addWidget(form)

        # kill the boss
        form = QWidget(box)
        QVBoxLayout(form).setContentsMargins(0, 0, 0, 0)
        self.boss_form = form
        self.boss_start_line = self._line(form, "When the boss is not killed yet", reply="start")
        self.boss_done_line = self._line(form, "When the boss has been killed", reply="done")
        self.boss_line = _label("", form)
        form.layout().addWidget(self.boss_line)
        row = QWidget(form)
        f = Flow(row, gap=4)
        self.copy_boss = QPushButton("Copy", row)
        self.copy_boss.setToolTip("Copy the name of the mark. It is the quest name the boss's Death set stamps "
                                  "on its killer.")
        self.copy_boss.clicked.connect(self.copy_boss_flag)
        f.addWidget(self.copy_boss)
        form.layout().addWidget(row)
        b.addWidget(form)

        self.again_line = self._line(box, "When the player comes back too soon, or it is done", reply="again")
        b.addWidget(QLabel("<b>Reward</b>", box))
        self.reward_pick = ItemPick(4, box)
        self.reward_pick.picked.connect(self._reward_picked)
        self.reward_pick.taken.connect(self._reward_picked)
        b.addWidget(self.reward_pick)
        self.reward_said = _label("No reward item.", box)
        b.addWidget(self.reward_said)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.reward_clear = QPushButton("No item", row)
        self.reward_clear.setToolTip("Give no item.")
        self.reward_clear.clicked.connect(lambda: self._reward_picked(0))
        f.addWidget(self.reward_clear)
        b.addWidget(row)
        self.reward_count = self._count(box, "How many", 1, 1000, 1)
        b.addWidget(_label(R.XP_HEAD, box))
        self.reward_xp = R.XpReward(box)            # the only place XP is set
        self.reward_xp.changed.connect(self._action_changed)
        b.addWidget(self.reward_xp)
        self.quest_missing = _label("", box)
        self.quest_missing.setStyleSheet("color: #b05000;")
        b.addWidget(self.quest_missing)
        return box

    def _shop_box(self, page):
        box = QGroupBox(page)
        self.shop_box = box
        b = QVBoxLayout(box)
        b.addWidget(QLabel("<b>The shop</b>", box))
        b.addWidget(QLabel("<b>For sale</b>", box))
        self.sale_list = QListWidget(box)
        self.sale_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sale_list.setMinimumWidth(80)
        self.sale_list.setFixedHeight(4 * ROW_H + 2 * self.sale_list.frameWidth())
        b.addWidget(self.sale_list)
        row = QWidget(box)
        f = Flow(row, gap=4)
        rm = QPushButton("Remove", row)
        rm.setToolTip("Take the item picked off the list.")
        rm.clicked.connect(self.remove_for_sale)
        f.addWidget(rm)
        # a right click on an item for sale: Remove (core/rightclick.py)
        rightclick.attach(self.sale_list, lambda hit: [rm] if hit is not None else [])
        b.addWidget(row)
        b.addWidget(_label("Add: find an item, then double click it (or press Enter, or \"Add to sale\").", box))
        self.sale_pick = ItemPick(5, box)
        self.sale_pick.taken.connect(self.add_for_sale)
        b.addWidget(self.sale_pick)
        row = QWidget(box)
        f = Flow(row, gap=4)
        add = QPushButton("Add to sale", row)
        add.clicked.connect(lambda: self.add_for_sale(self.sale_pick.current()))
        f.addWidget(add)
        # a right click on an item found: Add to sale (core/rightclick.py)
        rightclick.attach(self.sale_pick.view, lambda hit: [add] if hit is not None else [])
        b.addWidget(row)
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Sells at", row))
        self.sell_price = QDoubleSpinBox(row)
        self.sell_price.setRange(0.01, 1000)
        self.sell_price.setDecimals(2)
        self.sell_price.setSingleStep(0.05)
        self.sell_price.setValue(D.SELL_PRICE)
        self.sell_price.setToolTip("What a player pays: this times the item's value (SellPrice).")
        self.sell_price.valueChanged.connect(self._action_changed)
        f.addWidget(self.sell_price)
        f.addWidget(QLabel("times an item's value", row))
        b.addWidget(row)
        row = QWidget(box)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Buys at", row))
        self.buy_price = QDoubleSpinBox(row)
        self.buy_price.setRange(0.0, 1000)
        self.buy_price.setDecimals(2)
        self.buy_price.setSingleStep(0.05)
        self.buy_price.setValue(D.BUY_PRICE)
        self.buy_price.setToolTip("What a player is paid: this times the item's value (BuyPrice).")
        self.buy_price.valueChanged.connect(self._action_changed)
        f.addWidget(self.buy_price)
        f.addWidget(QLabel("times its value", row))
        b.addWidget(row)
        b.addWidget(_label("<b>Buys:</b> the kinds of item players can sell to it.", box))
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.buys = {}
        for word, bits in D.BUYS:
            t = QCheckBox(word, row)
            t.setChecked(bool(bits & self.does["shop"]["buys"]))
            t.toggled.connect(self._action_changed)
            self.buys[bits] = t
            f.addWidget(t)
        b.addWidget(row)
        self.shop_lines = {}
        for key, words in (("open", "When a player opens the shop"), ("close", "When the player walks away"),
                           ("buy", "When the player buys something"), ("sell", "When the player sells something")):
            self.shop_lines[key] = self._line(box, words)
        return box

    def _action_save_parts(self, v, page):
        """Under the NPC's SQL on the SQL tab: the quest file's, and how the server reads it."""
        self.quest_sql_label = _label("The quest's own row, written into the project's quests folder:", page)
        v.addWidget(self.quest_sql_label)
        self.quest_sql = QPlainTextEdit(page)
        self.quest_sql.setReadOnly(True)
        self.quest_sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.quest_sql.setFixedHeight(110)
        sqlcolour.attach(self.quest_sql)
        v.addWidget(self.quest_sql)
        self.import_line = _label("", page)
        v.addWidget(self.import_line)
        for w in (self.quest_sql_label, self.quest_sql, self.import_line):
            w.hide()

    # ---- what the panel gives ------------------------------------------------------------
    def action_items(self, got):
        """The worker's Base ACE names (`items`, `quests`), with the stock NPCs."""
        self.action_base = [(int(w), str(n or ""), "", wl.BASE) for w, n in (got.get("items") or [])]
        self.action_quests_base = {str(q).casefold() for q in (got.get("quests") or [])}
        self.action_shelf()

    def action_shelf(self):
        """Put Base ACE's and the current project's weenies in every picker."""
        own, where, paths = [], {}, {}
        project = self.projects.current_project() if self.projects is not None else None
        if project is not None:
            try:
                found = [getattr(i, "found", i) for i in self.projects.survey.listed(project.name)]
                own = sorted((f.wcid, f.name or f.class_name or "", "", wl.PROJECT) for f in found)
                where = {f.wcid: f.class_name or "" for f in found}
                paths = {f.wcid: f.path for f in found}
            except Exception:              # noqa: BLE001 - a project not read yet lists nothing of its own
                own, where, paths = [], {}, {}
        self.kill_paths = paths
        shelf = wl.Shelf(own, self.action_base)
        shelf.paths = paths
        shelf.where = where                # the class name beside a project weenie's name, in the pickers
        self.action_names = {r[0]: r[1] for r in shelf.rows}
        for p in (self.bring_pick, self.reward_pick, self.sale_pick, self.kill_pick):
            p.set_shelf(shelf)
        self._fill_action()

    # ---- changes ----------------------------------------------------------------------
    def set_action_mode(self, mode):
        self.does["mode"] = mode
        self.mode_btns[mode].setChecked(True)
        self._action_changed()

    def set_quest_kind(self, kind):
        self.does["quest"]["kind"] = kind
        self.kind_btns[kind].setChecked(True)
        self._action_changed()

    def _bring_picked(self, wcid):
        self.does["quest"]["item"] = int(wcid or 0)
        self._action_changed()

    def _reward_picked(self, wcid):
        self.does["quest"]["reward"] = int(wcid or 0)
        if not wcid:
            self.reward_pick.view.clearSelection()
        self._action_changed()

    def add_for_sale(self, wcid):
        if not wcid:
            return False
        if wcid in self.does["shop"]["sells"]:
            return False
        self.does["shop"]["sells"].append(int(wcid))
        self._action_changed()
        return True

    def add_kill_creature(self, wcid):
        """A creature picked for the list of those a kill quest counts (nothing is written to it)."""
        if not wcid or int(wcid) in self.kill_creatures:
            return False
        self.kill_creatures.append(int(wcid))
        self._fill_kill_list()
        return True

    def _kill_counter(self):
        return (D.counter_of(self.does) if self.does else None) or D.counter_name(D.quest_name(self.does["quest"]["name"]))

    def offer_kill_quest(self):
        """Offer to write the counter into the project files of the creatures listed, after one question that
        names them. Only the project's own files (`kill_paths`); returns the paths written, or [] ."""
        from core import npckillquest as K
        counter = self._kill_counter()
        paths = [self.kill_paths[w] for w in self.kill_creatures if self.kill_paths.get(w)]
        skipped = [f"{self.action_names.get(w) or 'WCID'} ({w}) is not a project file: left as it is"
                   for w in self.kill_creatures if not self.kill_paths.get(w)]
        if not counter or not paths:
            self.kill_said.setText("Give the quest a name and list at least one creature from the project first."
                                   if not counter or not self.kill_creatures else "; ".join(skipped))
            return []
        items = K.plan(paths, counter, getattr(self, "lookups", None))
        todo = [i for i in items if i.state == K.ADD]
        said = skipped + [i.note for i in items if i.state in (K.HAS, K.SKIP, K.BAD)]
        if not todo:
            self.kill_said.setText("; ".join(said) or "Nothing to add.")
            return []
        names = "\n".join("  " + i.note for i in todo)
        if not self.confirm("Add KillQuest", f"Add KillQuest ({counter}) to these {len(todo)} creature"
                                             f"{'s' if len(todo) != 1 else ''}?\n\n{names}"):
            self.kill_said.setText("Nothing written.")
            return []
        done, failed = K.write(todo, self.projects)
        self.kill_said.setText("; ".join([f"KillQuest added to {len(done)} creature{'s' if len(done) != 1 else ''}"]
                                         + failed + said))
        return done

    def remove_kill_creature(self):
        r = self.kill_list.currentRow()
        if r < 0:
            return False
        del self.kill_creatures[r]
        self._fill_kill_list()
        return True

    def _fill_kill_list(self):
        """The creatures picked, each with its class name or project file, and which files need the property."""
        where = getattr(self.bring_pick.shelf, "where", {}) if self.bring_pick.shelf is not None else {}
        self.kill_list.clear()
        mine = []
        for w in self.kill_creatures:
            path = self.kill_paths.get(w)
            tail = f" - {where.get(w)}" if where.get(w) else ""
            tail += f" - {os.path.basename(path)}" if path else " - Base ACE: not in your project"
            self.kill_list.addItem(f"{self.action_names.get(w) or 'WCID'} ({w}){tail}")
            if path:
                mine.append(os.path.basename(path))
        counter = D.counter_of(self.does) if self.does else None
        counter = counter or D.counter_name(D.quest_name(self.does["quest"]["name"]))
        if not self.kill_creatures:
            self.kill_files.setText("")
        else:
            self.kill_files.setText(
                (f"Each of these needs the text property KillQuest (45) = {counter or 'the counter above'}: "
                 + (", ".join(mine) if mine else "none of them is a project file yet") + ". ")
                + "Base ACE's creatures are not written: save a copy into the project first. Nothing is written "
                  "until you press \"Add KillQuest to these creatures\u2026\" and say yes.")
        self.kill_files.setToolTip(self.kill_files.text())

    def remove_for_sale(self):
        r = self.sale_list.currentRow()
        if r < 0:
            return False
        del self.does["shop"]["sells"][r]
        self._action_changed()
        return True

    def copy_kill_quest(self):
        kills = D.counter_of(self.does)            # as written for a quest read wide, else <Quest>Kills
        if kills:
            QApplication.clipboard().setText(kills)
        return kills

    def copy_boss_flag(self):
        flag = D.boss_flag_name(D.quest_name(self.quest_name.text()))
        if self.does.get("wide"):
            flag = D.flag_of(self.does)            # as written
        if flag:
            QApplication.clipboard().setText(flag)
        return flag

    # ---- a quest as lists (core/npcrows.py) -----------------------------------------------------
    def _parts_changed(self):
        """An edit made in the lists: shown and saved again (the boxes behind them are not read)."""
        if self.action_filling:
            return
        self._fill_action()
        self._action_edited()
        self._changed()

    def widen_with(self, reply, group, button=None, kind=None):
        """"+ line", "+ reward" or "+ other" under one of a new quest's lines: the quest made
        lists (`npcaction.widen`, writing just what it wrote) and a row of the kind asked put
        in that reply (`reply` a field of the single form: "took", "first", "again"...).
        The row, or None (said why)."""
        if kind is None:
            kind = self.action_parts.ask_kind(group, button)
        if not kind:
            return None
        self._read_action_widgets(self.does)
        d = D.widen(self.does, self.action_names)
        if d is self.does:
            missing = D.build(self.does, self.action_names).missing
            self.quest_missing.setText("Finish the quest first: " + (missing[0] if missing else
                                                                     "it is not complete yet."))
            self.quest_missing.setVisible(True)
            return None
        self.set_action(d)
        part = self.does["wide"]["parts"][0]
        role = D.TEXT_ROLES[part["kind"]].get(reply)
        got = self.action_parts.add_to_role(role, kind) if role else None
        if got is None:
            self.action_parts.note.setText("This quest has no such reply: add the row to one of its lists.")
            self.action_parts.note.setVisible(True)
        return got

    def _choose_item(self, title):
        """The window to pick an item from (the Base ACE and project names the pickers list):
        a WCID, or None. A test puts its own in `action_parts.ask_wcid`."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        v = QVBoxLayout(dlg)
        pick = ItemPick(12, dlg)
        pick.set_shelf(self.bring_pick.shelf)
        got = []
        pick.taken.connect(lambda w: (got.append(w), dlg.accept()))
        v.addWidget(pick)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
        bb.accepted.connect(lambda: (got.append(pick.current()), dlg.accept()) if pick.current() else None)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(520, 440)
        if dlg.exec() != QDialog.Accepted or not got or got[0] is None:
            return None
        return int(got[0])

    def _kill_words(self, counter, kind):
        """The line under a kill or boss quest's settings, its counter or flag as written."""
        from core import npcparts as NP
        if kind == NP.BOSS:
            return (f"The boss itself must mark the player when it dies, with the mark {counter}. Encounters' Quest "
                    "builder puts it on the boss for you. The NPC Builder does not write to the boss.")
        return D.creature_line("", counter)

    def _copy_counter(self, counter):
        if counter:
            QApplication.clipboard().setText(counter)
        return counter

    def _action_changed(self, *_a):
        """Read every box into the description, then show and save it again."""
        if self.action_filling:
            return
        self._read_action_widgets(self.does)
        self._fill_action()
        self._action_edited()
        self._changed()

    def _read_action_widgets(self, d):
        """Every box on the tab read into description `d` (the items picked, the mode and
        the quest type are kept on it as they are picked)."""
        s = d["shop"]
        s.update(sell_price=self.sell_price.value(), buy_price=self.buy_price.value(),
                 buys=sum(bits for bits, t in self.buys.items() if t.isChecked()),
                 **{k: e.text() for k, e in self.shop_lines.items()})
        if d.get("wide") and d.get("mode") == D.QUEST:
            return d                               # its lists are edited in `action_parts`, not in these boxes
        d["click"].update(lines=self.click_lines.lines(), random=self.at_random.isChecked(),
                          turn=self.turns.isChecked(), gesture=int(self.gesture.currentData() or 0))
        d["aloud"].update(on=self.aloud_on.isChecked(), lines=self.aloud_lines.lines(),
                          every=self.aloud_every.value())
        q = d["quest"]
        boss = q.get("kind") == D.BOSS
        q.update(name=self.quest_name.text(), hours=self.again_hours.value() if self.again_after.isChecked() else 0,
                 count=self.bring_count.value(), took=self.took_line.text(), too_few=self.too_few_line.text(),
                 first=self.first_line.text(), kills=self.kill_count.value(),
                 start=(self.boss_start_line if boss else self.start_line).text(),
                 not_yet=self.not_yet_line.text(),
                 done=(self.boss_done_line if boss else self.done_line).text(), again=self.again_line.text(),
                 reward_count=self.reward_count.value(), **self.reward_xp.values())
        return d

    # ---- showing ------------------------------------------------------------------------
    def action_result(self):
        """What the NPC being built does: while another NPC is open for editing, the
        description held for the new NPC, not the one on the tab."""
        return D.build(self.npc_action(), self.action_names)

    def npc_action(self):
        """The description of the NPC being built (held aside while another is open for editing)."""
        return self.action_held if self.editing is not None else self.does

    def action_shown(self):
        """What the tab's own description writes (the NPC open for editing's, while one is)."""
        return D.build(self.does, self.action_names)

    def _fill_action(self):
        d, mode = self.does, self.does["mode"]
        q = d["quest"]
        kind = q["kind"]
        self.mode_help.setText(MODE_HELP[mode] + " " + ONE_ONLY)
        for key, band in self.mode_bands.items():
            band.setVisible(key == mode)
        wide = mode == D.QUEST and bool(d.get("wide"))
        self.click_box.setVisible(mode != D.SHOP and not wide)
        self.shop_no_click.setVisible(mode == D.SHOP)
        self.quest_box.setVisible(mode == D.QUEST and not wide)
        self.aloud_box.setVisible(not wide)
        self.action_parts.setVisible(wide)
        if wide:
            self.action_parts.fill(d, self.action_names, self.action_quests_base)
        self.shop_box.setVisible(mode == D.SHOP)
        self.kind_help.setText(KIND_HELP[kind])
        for k, form in ((D.BRING, self.bring_form), (D.TALK_TO, self.talkto_form), (D.KILL, self.kill_form),
                        (D.BOSS, self.boss_form)):
            form.setVisible(k == kind)
        many = q["count"] > 1
        self.too_few_line.setVisible(many)
        self.too_few_label.setVisible(many)
        self.too_few_line.extras.setVisible(many)
        self.again_hours.setEnabled(self.again_after.isChecked())
        self.click_note.setText("After these lines it checks the quest." if mode == D.QUEST and kind != D.BRING
                                else "")
        self.click_note.setVisible(bool(self.click_note.text()))
        name = D.quest_name(q["name"])
        said = []
        if name and name != q["name"].strip():
            said.append(f"Written as {name}.")
        clash = [n for n in ([name, D.counter_name(name)] if kind == D.KILL
                             else [name, D.boss_flag_name(name)] if kind == D.BOSS else [name])
                 if n and n.casefold() in self.action_quests_base]
        if clash:
            said.append(f"Base ACE already has a quest named {clash[0]}: importing this file would replace it. "
                        "Pick another name.")
        self.quest_name_said.setText(" ".join(said))
        self.quest_name_said.setVisible(bool(said))
        item = int(q.get("item") or 0)
        self.bring_said.setText(f"Item: {self.action_names.get(item) or 'WCID'} ({item})" if item else "No item picked.")
        rw = int(q.get("reward") or 0)
        self.reward_said.setText(f"Reward item: {self.action_names.get(rw) or 'WCID'} ({rw})" if rw else "No reward item.")
        self.reward_said.setToolTip(self.reward_said.text())
        line = D.creature_line(q["name"], D.counter_of(d))      # the counter as written, for a quest read wide
        self.creature_line.setText(line or "Give the quest a name: each creature that counts carries it.")
        self.creature_line.setToolTip(self.creature_line.text())
        self.copy_kill.setEnabled(bool(line))
        self._fill_kill_list()
        flag = D.flag_of(d) if d.get("wide") else D.boss_flag_name(name)
        self.boss_line.setText(
            f"The boss itself must mark the player when it dies, with the mark {flag}: only the player who lands "
            "the last blow is marked. Encounters' Quest builder puts it on the boss for you (add the boss as a box "
            "there). The NPC Builder does not write to the boss." if flag else
            "Give the quest a name: the boss marks the player who kills it with a mark made from it.")
        self.boss_line.setToolTip(self.boss_line.text())
        self.copy_boss.setEnabled(bool(flag))
        sale = [f"{self.action_names.get(w) or 'WCID'} ({w})" for w in d["shop"]["sells"]]
        if sale != [self.sale_list.item(i).text() for i in range(self.sale_list.count())]:
            self.sale_list.clear()
            self.sale_list.addItems(sale)
        r = self.action_shown()
        needs = mode == D.QUEST and D.NEEDS_NAME in r.missing
        self.name_needed.setText(D.NEEDS_NAME if needs else "")
        self.name_needed.setVisible(needs)
        for x in self.action_extras:
            x.hold("Give the quest a name first: until it has one nothing is written, and these add to what is." if needs else "")
        rest = [m for m in r.missing if m != D.NEEDS_NAME]
        self.quest_missing.setText(" ".join(rest[:1]) if mode == D.QUEST else "")
        self.quest_missing.setVisible(bool(self.quest_missing.text()))
        for w in (self.aloud_lines, self.aloud_every.parentWidget()):
            w.setEnabled(d["aloud"]["on"])
        aloud = [t for t in r.said if t.startswith("Aloud:")]
        self.aloud_said.setText((aloud[0] + ".") if aloud else "")
        self.aloud_said.setVisible(bool(aloud))
        # every line the result says, the aloud one beside the click one; the aloud line also stays beside its own controls
        words = " ".join(t if t.endswith(".") else t + "." for t in r.said)
        self.action_said.setText(("What it writes: " + words) if words else "It writes nothing more: an NPC that "
                               "only stands there.")
        self.action_said.setToolTip(self.action_said.text())
        attackable = getattr(self, "attackable", None)
        self.attack_warn.setVisible(bool(attackable is not None and attackable.isChecked() and not r.empty))
        self._template_update()

    # ---- the quest's own row ---------------------------------------------------------------
    def action_quest_files(self, result=None):
        """[(Quest, its path in the project's quests folder or None, already there)]."""
        from core import npc, projectfolders
        result = result or self.action_result()
        if not result.quests:
            return []
        project, _f, _why = npc.where_to(self.projects)
        folder = projectfolders.folder_for(project, projectfolders.QUESTS) if project is not None else None
        out = []
        for row in result.quests:
            path = os.path.join(folder, qe.file_name(row)) if folder else None
            out.append((row, path, bool(path and os.path.exists(path))))
        return out

    def _action_refresh_save(self, result):
        files = self.action_quest_files(result)
        for w in (self.quest_sql_label, self.quest_sql, self.import_line):
            w.setVisible(bool(files))
        if not files:
            self.quest_sql.setPlainText("")
            return
        parts = []
        for row, path, there in files:
            if there:
                parts.append(f"-- {qe.file_name(row)} is already in the project's quests folder: it is left as it "
                             "is, not written.\n")
            else:
                parts.append(qe.quest_sql(row))
        text = "\n".join(parts)
        if text != self.quest_sql.toPlainText():
            self.quest_sql.setPlainText(text)
        cmds = " and ".join(f"/import-sql quest {row.name}" for row, _p, _t in files)
        self.import_line.setText(IMPORT_LINE.format(cmds=cmds))
        self.import_line.setToolTip(self.import_line.text())

    def action_save_quests(self, result):
        """Write each quest row not yet in the project's quests folder, as ACE's writer writes
        it; leave one there alone. Words for the Save tab's line."""
        from core import projectfolders, safewrite
        said = []
        for row, path, there in self.action_quest_files(result):
            if path is None:
                said.append(f"quest {row.name} not written: the project has no folder")
                continue
            if there:
                said.append(f"quest file {os.path.basename(path)} already there, left as it is")
                continue
            folder = os.path.dirname(path)
            made = not os.path.isdir(folder)
            try:
                projectfolders.make_folder(folder)
                text = qe.quest_sql(_stamped(row))
                safewrite.write_text(path, text, newline="", exclusive=True)
            except OSError as err:
                if made:
                    projectfolders.unmake([folder])
                said.append(f"quest {row.name} not written ({err.strerror or err})")
                continue
            said.append(f"quest file: {native(path)}")
            if self.projects is not None:
                self.projects.wrote(path)          # the one door every save goes through
        return said


    # ---- an NPC that already exists: copied, or opened to edit (core/npcopen.py) ------------------
    def _action_open_row(self, page, v):
        # New NPC, Open an NPC… and Copy what an NPC does… are rows of File: New NPC on every tab,
        # the other two while this tab is shown
        self.copy_npc_btn = FileRow(COPY_BUTTON, page, lambda: self.copy_npc(), section="open",
                                    tip="Fill the Actions tab from an NPC of the project or of Base ACE, as stats or "
                                    "clothes are copied from a stock NPC. That NPC is not changed; Save makes the "
                                    "new NPC.")
        self.open_npc_btn = FileRow(OPEN_BUTTON, page, lambda: self.open_npc(),
                                    tip="Edit what one of the project's NPCs does, in its own file. Its look and "
                                    "everything else are left as they are.")
        self.new_npc_btn = FileRow(NEW_BUTTON, page, lambda: self.new_npc(),
                                   tip="Start a blank NPC: the name, what it does and the SQL tab's line are "
                                   "emptied. Asks first when this NPC has changes not saved.")
        # "Save what it does" is a row of File on this tab while an NPC is open for editing
        self.save_action_btn = FileRow(SAVE_ACTION, page, lambda: self.save_action(),
                                     tip="Write what this tab says into the NPC open for editing: only its lines, "
                                     "quest or shop change. Asks first.")
        self.save_action_btn.setVisible(False)
        self._action_template_rows(page)         # Quest from a template…, Save as template… (npcactiontemplates.py)
        self.action_open_line = _label("", page)
        v.addWidget(self.action_open_line)
        self.action_open_line.hide()
        row = QWidget(page)
        f = Flow(row, gap=4)
        self.action_adv_btn = QPushButton(OPEN_ADVANCED, row)
        self.action_adv_btn.setToolTip("Open this NPC's emotes on the Advanced tab, where every one of them is shown "
                                     "as it is and can be edited.")
        self.action_adv_btn.clicked.connect(lambda: self.action_to_advanced())
        f.addWidget(self.action_adv_btn)
        v.addWidget(row)
        self.action_adv_row = row
        row.hide()

    def _action_edit_parts(self, page, v):
        """Under the tab, while an NPC is open for editing: what "Save what it does" writes."""
        self.edit_files = _label("", page)
        v.addWidget(self.edit_files)
        self.edit_sql = QPlainTextEdit(page)
        self.edit_sql.setReadOnly(True)
        self.edit_sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.edit_sql.setFixedHeight(160)
        sqlcolour.attach(self.edit_sql)
        v.addWidget(self.edit_sql)
        for w in (self.edit_files, self.edit_sql):
            w.hide()

    def _edit_banner(self, parent, lay):
        """Over the tabs, while an NPC is open for editing: whose, and "Stop editing"."""
        box = QFrame(parent)
        box.setFrameShape(QFrame.StyledPanel)
        box.setStyleSheet("QFrame#editBanner { background: palette(alternate-base); }")
        box.setObjectName("editBanner")
        b = QVBoxLayout(box)
        b.setContentsMargins(6, 4, 6, 4)
        b.setSpacing(4)
        self.edit_words = _label("", box)
        b.addWidget(self.edit_words)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.stop_edit_btn = QPushButton(STOP_EDITING, row)
        self.stop_edit_btn.setToolTip("Go back to the NPC being built, as it was. Asks first if there are changes "
                                      "not saved.")
        self.stop_edit_btn.clicked.connect(lambda: self.stop_editing())
        f.addWidget(self.stop_edit_btn)
        b.addWidget(row)
        self.edit_banner = box
        box.hide()
        lay.addWidget(box)

    def _npc_rows(self, base=True):
        """[(wcid, name, "", source)]: the current project's NPCs (Creatures and Vendors),
        then Base ACE's stock NPCs."""
        from core.encounter.quests import CREATURE_TYPES
        own = []
        project = self.projects.current_project() if self.projects is not None else None
        if project is not None:
            try:
                for i in self.projects.survey.listed(project.name):
                    f = getattr(i, "found", i)
                    if f.type in CREATURE_TYPES:
                        own.append((f.wcid, f.name or f.class_name or "", "", wl.PROJECT, f.path))
            except Exception:              # noqa: BLE001 - a project not read yet lists nothing of its own
                own = []
        own.sort()
        have = {r[0] for r in own}
        stock = [(int(r[0]), str(r[1] or ""), "", wl.BASE, "") for r in (self.stock or []) if int(r[0]) not in have]
        return own + (sorted(stock) if base else [])

    def _choose_npc(self, title, rows, note):
        """The window to pick an NPC from: a WCID, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        v = QVBoxLayout(dlg)
        v.addWidget(_label(note, dlg))
        pick = ItemPick(12, dlg)
        pick.set_shelf(wl.Shelf([r[:4] for r in rows if r[3] == wl.PROJECT], [r[:4] for r in rows if r[3] != wl.PROJECT]))
        got = []
        pick.taken.connect(lambda w: (got.append(w), dlg.accept()))
        v.addWidget(pick)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
        bb.accepted.connect(lambda: (got.append(pick.current()), dlg.accept()) if pick.current() else None)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(520, 440)
        if dlg.exec() != QDialog.Accepted or not got or got[0] is None:
            return None
        return int(got[0])

    def _say_open(self, text, offer=None):
        """The line under the buttons; `offer`, the picker row of an NPC the lists did not
        open, shows "Open in the advanced editor" for it."""
        self.action_open_line.setText(text)
        self.action_open_line.setToolTip(text)
        self.action_open_line.setVisible(bool(text))
        self.action_adv_offer = (offer[0], offer[4] if offer[3] == wl.PROJECT else None) if offer else None
        self.action_adv_row.setVisible(offer is not None)

    def action_to_advanced(self):
        """"Open in the advanced editor": the NPC the lists did not open, on the Advanced tab."""
        if self.action_adv_offer is None:
            return None
        wcid, path = self.action_adv_offer
        return self.open_emotes(path=path) if path else self.open_emotes(wcid=wcid, base=True)

    def _quest_rows(self, folder=False):
        """{folded name: Quest} of the current project's quest files, and its quests folder
        (or of `folder`'s: the NPC open for editing keeps the one of the project it was
        opened from)."""
        from core import npc, projectfolders
        from core.encounter.quests import read_quest_rows
        if folder is False:
            project, _f, _why = npc.where_to(self.projects)
            folder = projectfolders.folder_for(project, projectfolders.QUESTS) if project is not None else None
        rows, _bad = read_quest_rows([folder] if folder else [])
        return {k: q for k, (q, _p) in rows.items()}, folder

    def _read_npc(self, row):
        """The NPC of a picker row read (core.npcopen), or a line why not."""
        from core import baseace
        from core import npcopen as O
        try:
            if row[3] == wl.PROJECT:
                rows, _f = self._quest_rows()
                return O.read_file(row[4], rows, self.action_names, self.lookups), ""
            return O.read_base(baseace.library(), row[0], self.action_names), ""
        except O.OpenError as err:
            return None, f"{row[1] or 'WCID'} ({row[0]}) cannot be read: {err}"

    def copy_npc(self, wcid=None):
        """"Copy what an NPC does…": the tab filled from another NPC, nothing
        written. The WCID copied from, or None."""
        rows = self._npc_rows()
        if wcid is None:
            wcid = self.npc_chooser(COPY_BUTTON, rows, "Pick an NPC to copy what it does onto the NPC being built: "
                                    "this project's first, then Base ACE's. The NPC picked is not changed.")
        row = next((r for r in rows if r[0] == wcid), None)
        if row is None:
            if wcid is not None:
                self._say_open(f"WCID {wcid} is not an NPC of this project or of Base ACE: nothing was copied.")
            return None
        opened, why = self._read_npc(row)
        if opened is None:
            self._say_open(why + " Nothing was copied.")
            return None
        if not opened.ok:
            self._say_open(opened.why_not() + " Nothing was copied.", offer=row)
            return None
        d = opened.does()
        lost = self.set_action(d)
        said = [f"Copied what {opened.label} does. Nothing is written until Save."]
        if opened.kept:
            n = len(opened.read.other)
            said.append(f"Only its quest is copied: its {n} other emote set{'s' if n != 1 else ''} are not.")
        name = d["quest"]["name"] if d["mode"] == D.QUEST else ""
        if name:
            said.append(f"Its quest name, {name}, is carried: while the copy keeps it, the two NPCs share one quest. "
                        f"Change the name for a quest of its own.")
        if lost:
            said.append("The tab cannot show all of it, so these are not carried: " + "; ".join(lost) + ".")
        self._say_open(" ".join(said))
        return wcid

    def open_npc(self, wcid=None):
        """"Open an NPC…": one of the project's NPCs, its Does part edited in
        its own file. True when it is open."""
        if self.editing is not None:
            self._say_open(f"Already editing what {self.editing.label} does: \"{STOP_EDITING}\" first.")
            return False
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            self._say_open("Pick a project first: only a project's own NPCs are opened to edit.")
            return False
        rows = self._npc_rows()
        if wcid is None:
            wcid = self.npc_chooser(OPEN_BUTTON, rows, f"Pick one of project {project.name}'s NPCs: what it does is "
                                    "edited in its own file. Base ACE's are read-only: they can be copied, not opened.")
        row = next((r for r in rows if r[0] == wcid), None)
        if row is None:
            if wcid is not None:
                self._say_open(f"WCID {wcid} is not an NPC of project {project.name}: nothing was opened.")
            return False
        if row[3] != wl.PROJECT:
            label = f"{row[1]} ({row[0]})" if row[1] else f"WCID {row[0]}"
            if self.confirm(OPEN_BUTTON, f"{label} is one of Base ACE's NPCs. Base ACE's are read-only and are not "
                            f"opened to edit.\n\nCopy what it does onto the NPC being built instead?"):
                self.copy_npc(wcid)
                return False
            self._say_open(f"{label} is one of Base ACE's NPCs, which are read-only: it was not opened. "
                           f"\"{COPY_BUTTON}\" copies what it does instead.")
            return False
        opened, why = self._read_npc(row)
        if opened is None:
            self._say_open(why + " Nothing was opened.")
            return False
        if not opened.ok:
            self._say_open(opened.why_not() + " So it cannot be opened here. Encounters' Quest builder can add a "
                           "quest beside its emotes, or replace them.", offer=row)
            return False
        held = copy.deepcopy(self.does)
        self.edit_quests = self._quest_rows()[1]
        d = opened.does()
        self.editing = opened
        self.action_held = held
        lost = self.set_action(d)
        if lost:
            self.editing, self.action_held = None, None
            self.set_action(held)
            self._say_open(f"{opened.label} cannot be opened here: the tab cannot show all of what it does ("
                           + "; ".join(lost) + "), so saving would change it. Encounters' Quest builder can edit "
                           "its quest.", offer=row)
            return False
        self.edit_start = copy.deepcopy(self.does)
        self.edit_dirty = False
        said = [f"Opened {opened.label}: {opened.path}."]
        if opened.kept:
            n = len(opened.read.other)
            said.append(f"Its other {n} emote set{'s' if n != 1 else ''} are kept as they are.")
        if opened.note:
            said.append("Its file is written whole in the toolkit's format when saved ("
                        f"{opened.note}).")
        self._say_open(" ".join(said))
        self._edit_lock(True)
        self._action_edited()
        return True

    def stop_editing(self, ask=True):
        """"Stop editing": the NPC being built comes back as it was. False when he says no."""
        if self.editing is None:
            return True
        if ask and self.edit_dirty and not self.confirm(
                STOP_EDITING, f"Forget the changes to what {self.editing.label} does? Nothing of them has been "
                              f"written."):
            return False
        label = self.editing.label
        held = self.action_held
        self.editing, self.action_held, self.edit_start, self.edit_dirty = None, None, None, False
        self.set_action(held)
        self._edit_lock(False)
        self._say_open(f"Stopped editing {label}.")
        return True

    def set_action(self, d):
        """Every box on the tab set from description `d` (`npcaction.blank`'s shape). [what
        the boxes cannot hold, in words]: [] when reading the boxes back gives `d`."""
        want = D.blank()
        for part, vals in copy.deepcopy(d).items():
            if isinstance(vals, dict) and isinstance(want.get(part), dict):
                want[part].update(vals)
            else:
                want[part] = vals
        self.does = want
        q, c, a, s = want["quest"], want["click"], want["aloud"], want["shop"]
        self.action_filling = True
        try:
            self.mode_btns[want["mode"]].setChecked(True)
            self.kind_btns[q["kind"]].setChecked(True)
            self.click_lines.set_lines(c.get("lines") or [])
            (self.at_random if c.get("random") else self.in_order).setChecked(True)
            self.turns.setChecked(bool(c.get("turn", True)))
            k = self.gesture.findData(int(c.get("gesture") or 0))
            self.gesture.setCurrentIndex(k if k >= 0 else 0)
            self.aloud_on.setChecked(bool(a.get("on")))
            self.aloud_lines.set_lines(a.get("lines") or [])
            self.aloud_every.setValue(int(a.get("every") or 60))
            self.quest_name.setText(str(q.get("name") or ""))
            hours = int(q.get("hours") or 0)
            (self.again_after if hours else self.again_never).setChecked(True)
            self.again_hours.setValue(hours or 20)
            self.bring_count.setValue(int(q.get("count") or 1))
            self.took_line.setText(q.get("took") or "")
            self.too_few_line.setText(q.get("too_few") or "")
            self.first_line.setText(q.get("first") or "")
            self.kill_count.setValue(int(q.get("kills") or 10))
            for e, key in ((self.start_line, "start"), (self.boss_start_line, "start"), (self.not_yet_line, "not_yet"),
                           (self.done_line, "done"), (self.boss_done_line, "done"), (self.again_line, "again")):
                e.setText(q.get(key) or "")
            self.reward_count.setValue(int(q.get("reward_count") or 1))
            self.reward_xp.set_values(q)
            self.sell_price.setValue(float(s.get("sell_price") or 0))
            self.buy_price.setValue(float(s.get("buy_price") or 0))
            for bits, t in self.buys.items():
                t.setChecked(bool(bits & int(s.get("buys") or 0)))
            for key, e in self.shop_lines.items():
                e.setText(s.get(key) or "")
        finally:
            self.action_filling = False
        back = self._read_action_widgets(copy.deepcopy(want))
        lost = _differs(want, back)
        self.bring_pick.select(int(q.get("item") or 0))
        self.reward_pick.select(int(q.get("reward") or 0))
        self._fill_action()
        self._changed()
        return lost

    def _edit_lock(self, on):
        """While an NPC is open for editing: the banner, and every other place that writes
        an NPC or changes the one being built greyed, each tab with one line why. The look
        tabs are only greyed, never changed, so they come back as they were."""
        label = self.editing.label if on else ""
        if not hasattr(self, "lock_lines"):
            self.lock_lines = {}
            for page in (self.look_page, self.clothes_page, self.save_page, self.many_page):
                lab = loose(QLabel("", page))
                lab.setWordWrap(True)
                lab.setStyleSheet("color: #b05000;")
                lab.hide()
                page.layout().insertWidget(0, lab)
                self.lock_lines[page] = lab
        for page, lab in self.lock_lines.items():
            if page is self.save_page:
                text = (f"File \u25b8 Save NPC and Save as a new NPC are greyed while editing what {label} does: "
                        f"File \u25b8 {SAVE_ACTION}, on the Actions tab, writes that NPC. What is shown here is the NPC "
                        f"being built.")
            elif page is self.many_page:
                text = (f"Greyed while editing what {label} does: the Many tab makes new NPCs from the one being "
                        f"built, which comes back with \"{STOP_EDITING}\".")
            else:
                text = (f"Not used while editing what {label} does: this tab shows the NPC being built, as it was. "
                        f"It comes back with \"{STOP_EDITING}\".")
            lab.setText(text if on else "")
            lab.setToolTip(text if on else "")
            lab.setVisible(on)
        self.many_page.setEnabled(not on)
        self.clothes_page.setEnabled(not on)
        self.who_page.setEnabled(not on)
        self.edit_words.setText(f"Editing what {label} does. Its look and everything else are left as they are."
                                if on else "")
        self.edit_banner.setVisible(on)
        self.save_action_btn.setVisible(on)
        self.copy_npc_btn.setEnabled(not on)
        self.open_npc_btn.setEnabled(not on)
        self.template_use_btn.setEnabled(not on)
        for w in (self.edit_files, self.edit_sql):
            w.setVisible(on)
        self._refresh_all()

    def _action_edited(self):
        """While an NPC is open for editing: whether there are changes, and what "Save what
        it does" would write, shown under the tab."""
        if self.editing is None:
            return None
        self.edit_dirty = not D.same(self.does, self.edit_start, self.action_names)
        p = self.action_plan()
        lines = []
        if p.refused:
            lines.append("Not saved as it is: " + " ".join(p.refused))
        else:
            for c in p.changes:
                lines.append({"change": "Changed", "new": "New", "skip": "Left as it is"}[c.what] + f": {c.path}")
            lines += p.warnings
            if p.same:
                lines.append("Nothing to write: the files already say this.")
        self.edit_files.setText("What \"" + SAVE_ACTION + "\" writes:\n" + "\n".join(lines))
        self.edit_files.setToolTip(self.edit_files.text())
        text = p.text if not p.refused else ""
        for c in p.changes:
            if c.what == "new":
                text += "\n" + c.text
        if text != self.edit_sql.toPlainText():
            self.edit_sql.setPlainText(text)
        self.save_action_btn.setEnabled(not p.refused and not p.same)
        self.edit_banner.setToolTip(self.edit_words.text() + (" Not saved yet." if self.edit_dirty else ""))
        return p

    def action_plan(self):
        """core.npcopen.plan of the tab's description into the NPC open for editing."""
        from core import npcopen as O
        return O.plan(self.editing, self.does, self.edit_quests, self.lookups, self.action_names)

    def save_action(self):
        """"Save what it does": the NPC's file and its new quest files, asked once, checked
        unchanged on disk, written safely, and taken back on a failed write. [paths
        written], or None when nothing was."""
        from core import npcopen as O
        from core import projectfolders, safewrite
        from core.encounter.quests import described
        from core.weenie import sqlread
        o = self.editing
        if o is None:
            return None
        try:
            p = self.action_plan()
            if p.refused:
                return self._say_open("Not saved: " + " ".join(p.refused))
            if p.same:
                return self._say_open("Nothing to write: the files already say this.")
            todo = [c for c in p.changes if c.what != O.SKIP]
            lines = [("changed" if c.what == O.CHANGE else "new") + f": {c.path}" for c in todo]
            lines += [f"left as it is: {c.path}" for c in p.changes if c.what == O.SKIP]
            question = (f"Save what {o.label} does: write these {len(todo)} file(s)?\n\n" + "\n".join(lines)
                        + ("\n\n" + "\n".join(p.warnings) if p.warnings else "")
                        + "\n\nOnly what it says and does changes; its look and everything else stay as they are.")
            if not self.confirm(SAVE_ACTION, question):
                return self._say_open("Not saved: nothing was written.")
            with open(o.path, "rb") as fh:
                now = fh.read().decode("utf-8-sig")
            if now != o.before:
                said = (f"Not saved: {o.path} has changed on disk since it was opened. Nothing was written.")
                if self.confirm(SAVE_ACTION, said + "\n\nOpen it again, as it is now? The changes made here are "
                                "forgotten."):
                    wcid = o.wcid
                    self.stop_editing(ask=False)
                    self.open_npc(wcid)
                    return self._say_open(said + " It is open again, as it is now.")
                return self._say_open(said)
            for c in todo:
                if c.what == O.NEW and os.path.exists(c.path):
                    return self._say_open(f"Not saved: {c.path} is there now. Nothing was written.")
        except (OSError, UnicodeDecodeError) as err:
            return self._say_open(f"Not saved: {o.path} cannot be read ({getattr(err, 'strerror', None) or err}). "
                                  "Nothing was written.")
        done, made = [], []
        try:
            for c in todo:
                folder = os.path.dirname(c.path)
                if folder and not os.path.isdir(folder):
                    made += projectfolders.make_for_dialog(folder)
                if c.what == O.NEW:
                    safewrite.write_text(c.path, c.text, "utf-8", newline="", exclusive=True)
                    done.append((c.path, None))
                else:
                    with open(c.path, "rb") as fh:
                        raw = fh.read()
                    safewrite.write_text(c.path, c.text, "utf-8-sig" if o.bom else "utf-8", newline="")
                    done.append((c.path, raw))
        except OSError as err:
            failed = _take_back(done, made)
            return self._say_open(f"Not saved: {getattr(err, 'filename', None) or c.path} could not be written "
                                  f"({err.strerror or err}). " + ("What this save had written is taken back." if not
                                                                  failed else "Not all of it could be taken back: "
                                                                  + "; ".join(failed)))
        if self.projects is not None:
            self.projects.wrote(*(path for path, _r in done))     # the one door every save goes through
        es_said = emotefiles.said(emotefiles.sync_files([x for x, _r in done],
                                                        bin=lambda q: QFile.moveToTrash(q)))
        o.before = p.text if any(c.what == O.CHANGE for c in todo) else o.before
        o.weenie = sqlread.parse(o.before.replace("\r\n", "\n"), o.path)
        o.weenie.newline = sqlread.detect_newline(o.before)
        o.note = ""
        o.read = described(o.weenie, self._quest_rows(self.edit_quests)[0], self.action_names)
        self.edit_start = copy.deepcopy(self.does)
        new = [c for c in todo if c.what == O.NEW]
        said = f"Saved what {o.label} does: {len(done)} file(s) written ({', '.join(os.path.basename(x) for x, _r in done)})."
        if new:
            said += " " + IMPORT_LINE.format(cmds=" and ".join(
                f"/import-sql quest {os.path.splitext(os.path.basename(c.path))[0]}" for c in new))
        if es_said:
            said += " " + es_said + "."
        self._say_open(said)
        self._action_edited()
        return [x for x, _r in done]

    # ---- unsaved work (core/unsaved.py) ------------------------------------------------------
    def unsaved_work(self):
        if self.editing is None or not self.edit_dirty:
            return []
        return [f"what {self.editing.label} does, open on the Actions tab, not saved"]

    def save_unsaved(self):
        if self.editing is None or not self.edit_dirty:
            return []
        got = self.save_action()
        return [] if got else [self.action_open_line.text() or f"what {self.editing.label} does was not saved"]

    def discard_unsaved(self):
        if self.editing is not None:
            self.stop_editing(ask=False)


def _differs(want, back):
    """The fields of description `want` that read back otherwise from the boxes, in words."""
    words = {"hours": "the hours before it can be done again", "kills": "how many kills", "count": "how many to bring",
             "reward_count": "how many rewards", "xp": "the fixed XP",
             "xp_shared": "whether the XP is shared", "level_xp": "the XP by level",
             "level_least": "the least XP by level", "level_most": "the most XP by level", "every": "how often it talks aloud",
             "gesture": "the gesture", "buys": "what the shop buys", "sell_price": "the selling price",
             "buy_price": "the buying price"}
    out = []
    for part in ("click", "aloud", "quest", "shop"):
        for k, v in want[part].items():
            got = back[part].get(k)
            same = abs(float(got) - float(v)) < 1e-9 if isinstance(v, float) or isinstance(got, float) else got == v
            if not same and (part != "aloud" or want["aloud"].get("on")):
                out.append(f"{words.get(k, k)} ({v})")
    return out


def _take_back(done, made):
    """Put back what a failed save wrote: a changed file's old bytes, a new file removed,
    the folders it made. [what could not be put back]."""
    from core import projectfolders, safewrite
    failed = []
    for path, raw in reversed(done):
        try:
            if raw is None:
                os.remove(path)
            else:
                safewrite.write_bytes(path, raw)
        except OSError as err:
            failed.append(f"{os.path.basename(path)} ({err.strerror or err})")
    projectfolders.unmake(made)
    return failed


def _stamped(row):
    """The row stamped with the time it is written."""
    import dataclasses
    return dataclasses.replace(row, last_modified=qe.now())
