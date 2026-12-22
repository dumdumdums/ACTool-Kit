"""The Scripted fight tab's form, "From its parts": a new fight made from its parts in one form in the middle of the new tab,
in place of an empty box and some 25 "+ Add" rows.

**It writes nothing of its own.** The form only collects answers (`core/encounter/fightparts.py`'s
`Answers`): the name, "Where" (the landblock, optional, asked in the "Open which landblock?" window with words of its
own, and "Place in the Landblock editor…": Next, then the tab's own Place; `core/encounter/fightstarts.py`),
"1 · It starts when" (a player arrives, within so many metres, saying a line; or, one step of their own after today's,
it hears a signal or an event is on - each a pick list, typing allowed - or a lever is used, `fightstarts.build`),
"2 · Waves" (a row a wave: its creature, how many, and when it comes), "3 · A boss" (Yes or No boss,
its creature, coming when the last wave is dead) and "4 · It ends when the boss dies, and then"
(something appears, an event starts; each a tick), piece 7's "the way on" and "credit" (`fightwayon.py`, neither
ticked), and under them "It also ends, and resets" (piece 6's three rows, `fightresets.py`, none ticked). "Next: look it over" then runs today's own steps
(`fightparts.plan`), in order, through the page's own `step_values` and `apply_step` - the small form,
the weenie list and the Base ACE question answered from the form, never shown - so the draft holds
exactly what those steps write, and the fight is shown in today's boxes canvas, unsaved, as if built
by hand: nothing is written until Save, and Undo takes the steps back one at a time, as today; last comes piece 6's
own step (`fightends.build`: the fight's event, its generator, the ender and the rows' parts), one Undo more, and
with the way on or credit ticked piece 7's (`fightcredit.build`), one more, and with the way in ticked its own
(`fightgate.build`, under section 1: a portal or door he places, `fightgate.py`), one more again. A step that refuses
takes back those before it, and the form stays with the step's own words on the line.

**Start from** (piece 10, the drawing's right column; `core/encounter/fightstarters.py`): under the heading, "Start
from:" and a button a starter shipped with the toolkit, its one line on hover; each opens "From a fight file…" with it
picked and the name typed here filled in (`start_from`, `fighttab.from_fight_file`); made, the form gives way to the
fight "In order", exactly as + New ▸ Scripted fight… ▸ "From a fight file…" makes it; cancelled, the form stays. A
wrapping row, not the drawing's column, so the form keeps its width.

**The way on's weenie** (piece 7): Choose… is the weenie list on its own for items, New… a placeholder (not for a
door). At Next, a Base ACE weenie given sets of its own (a door, or a portal that stamps the quest) is copied into the
project, as a creature is; any other is used as it is (`_way_got`).

**Names.** Every weenie and signal is named from the name (`fightparts.names`); he types no signal.
The event's name is offered as "<Name>Cleared", his to change.

**What may not be left empty** is said beside its field, but only once he has left that field (focus out)
or has pressed Next; Next is never greyed: with something missing it shows every message and goes
nowhere (`fightparts.problems`): a name; a creature for each wave, or the wave taken out; the boss's creature
with Yes; the item when "something appears" is ticked; the event's name when "this event starts" is. While a
field's chooser (Choose…, New…, and the question after it) is open its message waits; closed with nothing
chosen, it shows; something chosen, none.

**Nothing moves**: each red message keeps its room hidden or shown (`_needs_label`), and a wave's
or the boss's creature has a fixed width (`PICK_ROOM`), a longer name cut with "…", its WCID and what follows
kept, the whole on hover (`_show_pick`). The item's row keeps today's free width, since a fixed one would
widen the page.

**Picking a creature**: "Choose…" is the page's weenie list on its own (`popups.run_picker`, no "How
many": the row has its own), its placeholder row included; "New…" names a placeholder (today's way of
standing a creature in). A Base ACE creature picked for a wave or the boss is copied into the project
when Next runs, a copy for each (today's "Make a copy for this project": a wave's creature is given
the reports its coordinator counts, and the boss its death's signal); a Base ACE item that appears is
used as it is (it is given nothing). The project's own creature that another fight already spawns
(`fightparts.used_by`) is asked about as it is picked, with "+ Add"'s menu for a Base ACE weenie in words
true of it: "Make a copy for this project", ticked (its step runs on a copy,
`copies.PROJECT`, and the other fight's weenie is left as it is; the row says "(<fight>: copied)"), "Use it
as it is" (today's way), or Cancel (nothing chosen). One that no fight uses is used as it is, unasked.

**Groups in a wave** (piece 10, `core/encounter/fightgroups.py`): "+ group in a wave" beside "+ wave" adds group B
(then C...) under a wave's row - with one wave to it, with more asking which (`add_group`) - a row "1 · B", its
creature, how many and "[10] s after group A, in the same wave", × taking it out (`_group_row`). Next runs the groups'
own step after the waves' creatures, then today's "A creature" at each group's generator.

**When a wave comes**: today's waves template has one "Seconds before a wave appears" for every wave,
so the first row holds the number and the rows under it say it again. The boss's
generator hears the waves' end, which the coordinator sends at its next two heartbeats with none
alive: it has no seconds of its own.

Cancel closes the tab, asking the frame through the hand-off (`send_close_tab`), whose own close
path asks what the x button asks. Where no frame takes it (a tab made without one), or the tab stayed open
(its question answered Cancel), it shows today's empty box, nothing made.
"""
import copy
import os

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from core import settings
from core.landblock import landblockpick
from core.encounter import copies as cp
from core import baseace
from core.encounter import fightall as FA
from core.encounter import fightcount as FCT
from core.encounter import fightcredit as FCR
from core.encounter import fightgate as FGATE
from core.encounter import fightends as FE
from core.encounter import fightgroups as FG
from core.encounter import fightparts as FP
from core.encounter import fightsignals as FSG
from core.encounter import fightstarters as ST
from core.encounter import fightstarts as FS
from core.encounter import fightwaves as FWV
from core.encounter import links as lk
from core.encounter import model as EM
from core.encounter import stubs
from core.roomy import Flow, button_row, keep_room, narrow, scrolling

from . import popups
from .fightresets import ResetRows
from .fightgate import GateRows
from .fightwayon import WayOnRows
from .build import CANCEL as MENU_CANCEL, CANCEL_KEY, K as BUILD_KEY, _same

HEADING = "Scripted fight: new"
START_FROM = "Start from:"
START_NOTE = ("Or start from a starter shipped with the toolkit: it is made under the name above (asked if empty), "
              "new WCIDs from your project, and every part can be changed or taken out. Nothing is written until Save.")
NAME, NAME_NOTE = "Name", "Its weenies and signals are named from it ({examples}). You type no signal name."
START_HEAD, ARRIVES = "1 \u00b7 It starts when", FS.KIND_WORDS[FS.ARRIVES]
WHERE, WHERE_PICK, WHERE_NONE = "Where:", "Landblock {lb} \u25be", "Landblock: not set \u25be"
WHERE_TIP = "Choose the landblock the whole fight stands in (optional: empty, nothing is kept)"
WHERE_CLEAR_TIP = "No landblock: the window asks which when you place"
PLACE, PLACE_TIP = "Place in the Landblock editor\u2026", ("Next, then the fight onto the Landblock editor's To place: "
                                                         "it asks to write the files first, and opens the landblock "
                                                         "chosen here")
SIGNAL_HINT, EVENT_HINT = "the signal that starts it", "the event"
WITHIN, SAYS = "within", "m, and says"
WAVES_HEAD = "2 \u00b7 Waves"
WAVE_COLUMNS = ("Wave", "Creatures", "How many", "It comes")
FIRST_COMES, NEXT_COMES, COMES_UNIT = "s after the start", "when wave {k} is dead, after", "s"
SECONDS_TIP = ("This wave's own seconds after its signal: its generator waits them, then makes its creatures. At least "
               "1 s: with none they appear while the coordinator is still sending the signal, it never hears them, "
               "and the wave never ends")
ADD_WAVE, TAKE_OUT, TAKE_OUT_TIP = "+ wave", "\u00d7", "Take this wave out"
ADD_GROUP = "+ group in a wave"
ADD_GROUP_TIP = ("Another group of creatures in the same wave, some seconds after the group before it. The wave is "
                 "over only when every group's creatures are dead")
GROUP_ASK = "Which wave gets another group?"
GROUP_WAVE = "Wave {k}"
GROUP_NUM = "{k} \u00b7 {letter}"
GROUP_COMES = "s after group {before}, in the same wave"
GROUP_OUT_TIP = "Take this group out"
COPY_NOTE = ("A Base ACE creature picked here is copied into the project, because the copy is given the signals the "
             "fight counts its deaths by: each wave's creature, and the boss, gets a copy of its own. A creature of the "
             "project that another fight uses is asked about: a copy for this fight, or used as it is (and given this "
             "fight's signals beside that fight's). One that no fight uses is used as it is.")
BOSS_HEAD, YES, NO_BOSS = "3 \u00b7 A boss", "Yes", "No boss"
BOSS_COMES = "comes when wave {k} is dead"
END_HEAD = "4 \u00b7 It ends when {what}, and then"
END_BOSS, END_WAVES = "the boss dies", "the last wave is dead"
END_WHEN = "It ends when"
APPEARS, HOW_MANY, GONE = "something appears", "how many", "gone after"
GONE_UNIT = "s"
EVENT_STARTS = "this event starts"
EVENT_NEW, EVENT_THERE = "new: its file is written with the fight", "its file is in the project already"
CHOOSE, NEW = "Choose\u2026", "New\u2026"
CHOOSE_TIP = "Find it by WCID or name: the project's own, Base ACE's, or a placeholder"
NEW_TIP = "A placeholder: a stand-in creature under the name the real one will have, made with the fight"
NOTHING = "none chosen"
PLACEHOLDER = "{name} \u00b7 placeholder"
PICKED = "{name} \u00b7 {wcid}"
STOCK = " (Base ACE: copied)"
STOCK_USED = " (Base ACE)"
OWNED_COPIED = " ({fights}: copied)"
OWNED_ASK = "{label} is this project's own, and {fights} uses it. What should this fight use?"
OWNED_COPY = "Make a copy for this project"
OWNED_COPY_NOTE = "A new weenie is made for this fight when Next runs; {fights}'s creature is left alone"
OWNED_COPY_TIP = ("A copy of the whole weenie under the project's next free WCID, written with the draft, given this "
                  "fight's signals")
OWNED_USE = "Use it as it is ({wcid})"
OWNED_USE_NOTE = "This fight uses the same weenie: it is given this fight's signals too, so saving changes {fights}'s creature"
OWNED_USE_TIP = "Spawn the project's weenie by its number; this fight's signals are added to it"
OWNED_CANCEL_TIP = "Choose nothing"
PICK_ROOM = "Ruschk Draktehn \u00b7 29343 (Base ACE: copied)"   # a creature's name in a row: this wide, cut past it
SUMMARY = ("Next lays the fight out in this tab to look over and change: {weenies} new weenie{ws}, {events} event "
           "file{es} and {signals} signals, named and linked for you. Save then writes them.")
CANCEL, NEXT = "Cancel", "Next: look it over"
NEXT_TIP_NEEDS = "First: {needs}"
TO_FIX = "{n} {things} to fix above"
NEXT_TIP = ("Runs today's steps into this tab's draft and shows the fight in order (\"As boxes\" shows its boxes); "
            "nothing is written until Save")
PLACEHOLDER_ASK = "The name the real {what} will have (a placeholder stands in for it until then):"
CANCELLED = "Nothing was made: this is today's empty box. Click it to build box by box."
MADE = ("{name}: made by {steps} of today's steps and its ends and resets, shown in order to look over (\"As boxes\" shows its boxes). "
        "Nothing is written until Save; "
        "Undo takes the steps back one at a time.")
STOPPED = "{name}: not made. {why}"
NEEDS_COLOUR = "#b00020"
NEEDS_COLOUR_DARK = "#ff8a80"


def _needs_label():
    """A field's red message. Its room is kept whether it shows or not:
    hidden, it keeps its size (a line; each message is one line at the form's widths)."""
    lab = QLabel()
    lab.setWordWrap(True)
    keep_room(lab)
    pal = lab.palette()
    dark = pal.color(QPalette.Window).lightness() < 128
    pal.setColor(QPalette.WindowText, QColor(NEEDS_COLOUR_DARK if dark else NEEDS_COLOUR))
    lab.setPalette(pal)
    return lab


def _pick_label():
    """A creature's name beside Choose…: a fixed width, so choosing one moves nothing beside it;
    a longer name is cut with "…" and shown whole on hover (`_show_pick`)."""
    lab = QLabel(NOTHING)
    lab.setFixedWidth(lab.fontMetrics().horizontalAdvance(PICK_ROOM))
    return lab


def _show_pick(lab, words):
    """The pick's words in its fixed room: the name cut with "…" when they do not fit, what follows it (its WCID,
    "placeholder", whose copy it is) kept whole."""
    fm = lab.fontMetrics()
    name, sep, rest = words.partition(" \u00b7 ")
    rest = sep + rest
    shown = words if fm.horizontalAdvance(words) <= lab.width() else \
        fm.elidedText(name, Qt.ElideRight, max(0, lab.width() - fm.horizontalAdvance(rest))) + rest
    lab.setText(shown)
    lab.setToolTip(words if shown != words else "")


def _bold(text):
    lab = QLabel(text)
    f = lab.font()
    f.setBold(True)
    lab.setFont(f)
    return lab


class FightForm(QWidget):
    """The form, in the tab's middle in place of the boxes until Next or Cancel."""

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.answers = FP.Answers()
        self.seen = set()                 # the fields he has left (focus out): their messages may show
        self.tried = False                # he pressed Next with something missing: every message shows
        self.way_unread = (None, "")      # (the way on's pick, words) when a Base ACE door could not be read at Next
        self.event_named = False          # he changed the event's name: it no longer follows the fight's
        b = tab.builder
        # every question goes through these, so a test answers for him
        self.ask_weenie = lambda kind, title: popups.run_picker(b, tab.enc, kind, title, b.canvas.anchor(),
                                                                counted=False, **b._lists())
        self.ask_text = lambda question: tab.ask_text(question)
        self.ask_menu = lambda items, pos: b.ask_menu(items, pos)
        self.read_types = {}              # {wcid: WeenieType} read from Base ACE for `kind_of`
        self.read_facts = {}              # {wcid: (KeyCode, ResetInterval, ItemUseable)} read from files for `facts_of`
        self.asking = None                # the field whose chooser is open: its message waits until it closes
        inner = QWidget()
        self.col = QVBoxLayout(inner)
        self.col.setContentsMargins(16, 10, 16, 10)
        self.col.addWidget(_bold(HEADING))
        self._build_start_from()
        self.ask_landblock = lambda own: landblockpick.ask(self, own, says=FS.PICK_SAYS)
        self._build_name()
        self._build_where()
        self._build_start()
        self._build_waves()
        self._build_boss()
        self._build_end()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.col.addWidget(self.summary)
        self.cancel_button = QPushButton(CANCEL)
        self.cancel_button.clicked.connect(self.cancel)
        self.next_button = QPushButton(NEXT)
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self.next)
        self.col.addLayout(button_row(self.next_button, self.cancel_button))
        self.col.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.area = scrolling(inner)
        self.inner = inner
        outer.addWidget(self.area)
        self.refresh()

    # ---- building ------------------------------------------------------------------------
    def _section(self, words):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        self.col.addWidget(line)
        lab = _bold(words)
        self.col.addWidget(lab)
        return lab

    def _build_start_from(self):
        """"Start from:" a button a shipped starter (`fightstarters.py`), its line on hover, each opening "From a
        fight file…" with it picked and the name typed (`start_from`). A row of its own under the heading, wrapping:
        the form keeps its width (the drawing's column would widen the page)."""
        self.starter_buttons = {}
        shipped = ST.listing()
        if not shipped:
            return
        box = QWidget()
        flow = Flow(box, gap=6)
        flow.addWidget(_bold(START_FROM))
        for path, _s, line in shipped:
            name = os.path.basename(path)[:-len(".json")]
            b = QPushButton(name)
            b.setToolTip(line)
            b.clicked.connect(lambda _c=False, p=path: self.start_from(p))
            flow.addWidget(b)
            self.starter_buttons[name] = b
        self.col.addWidget(box)
        note = QLabel(START_NOTE)
        note.setWordWrap(True)
        self.col.addWidget(note)

    def start_from(self, path):
        """"From a fight file…" with this starter picked and the form's name filled in (`fighttab.from_fight_file`)."""
        if not self._ready():
            return None
        return self.tab.from_fight_file(path, self.answers.name.strip())

    def _build_name(self):
        row = QHBoxLayout()
        row.addWidget(_bold(NAME))
        self.name = QLineEdit()
        self._watch(self.name, "name")
        self.name.textEdited.connect(self._name_edited)
        row.addWidget(self.name, 1)
        self.col.addLayout(row)
        self.name_note = QLabel()
        self.name_note.setWordWrap(True)
        self.col.addWidget(self.name_note)
        self.name_needs = _needs_label()
        self.col.addWidget(self.name_needs)

    def _build_where(self):
        """Under the name: the landblock the fight stands in, and "Place in the Landblock editor…" (`fightstarts.py`)."""
        row = QHBoxLayout()
        row.addWidget(_bold(WHERE))
        self.where_button = QPushButton(WHERE_NONE)
        self.where_button.setToolTip(WHERE_TIP)
        self.where_button.clicked.connect(self.choose_where)
        row.addWidget(self.where_button)
        self.where_clear = QPushButton(TAKE_OUT)
        self.where_clear.setToolTip(WHERE_CLEAR_TIP)
        self.where_clear.setFixedWidth(self.where_clear.fontMetrics().horizontalAdvance(TAKE_OUT) * 4)
        self.where_clear.clicked.connect(lambda _c=False: self._set(where=None))
        row.addWidget(self.where_clear)
        self.place_button = QPushButton(PLACE)
        self.place_button.setToolTip(PLACE_TIP)
        self.place_button.clicked.connect(self.place)
        row.addWidget(self.place_button)
        row.addStretch(1)
        self.col.addLayout(row)
        self.where_note = QLabel(FS.WHERE_NOTE)
        self.where_note.setWordWrap(True)
        self.col.addWidget(self.where_note)

    def choose_where(self):
        p = self.tab.projects.current_project() if self.tab.projects is not None else None
        lb = self.ask_landblock(FS.own_landblocks(p))
        if lb is not None:
            self._set(where=int(lb))
        return lb

    def place(self):
        """The form's "Place in the Landblock editor…": Next, then the tab's own Place (it asks to write first)."""
        if not self.next():
            return False
        self.tab.builder.place.send()
        return True

    def _build_start(self):
        self._section(START_HEAD)
        kinds = QHBoxLayout()
        self.kind_group = QButtonGroup(self)
        self.kind_buttons = {}
        for k in FS.KINDS:
            rb = QRadioButton(FS.KIND_WORDS[k])
            self.kind_group.addButton(rb)
            self.kind_buttons[k] = rb
            kinds.addWidget(rb)
        kinds.addStretch(1)
        self.kind_buttons[FS.ARRIVES].setChecked(True)
        for k, rb in self.kind_buttons.items():
            rb.toggled.connect(lambda on, k=k: on and self._kind(k))
        self.col.addLayout(kinds)
        row = QHBoxLayout()
        self.arrives = QLabel(ARRIVES)
        self.arrives.hide()             # the radio button says it now
        row.addWidget(self.arrives)
        self.within = QLabel(WITHIN)
        row.addWidget(self.within)
        self.sight = QDoubleSpinBox()
        self.sight.setRange(0.5, 500.0)
        self.sight.setDecimals(1)
        self.sight.setValue(FP.SIGHT)
        self.sight.valueChanged.connect(lambda v: self._set(sight=float(v)))
        row.addWidget(self.sight)
        self.metres = QLabel(SAYS)
        row.addWidget(self.metres)
        self.pick_row = QHBoxLayout()
        self.pick_row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(self.pick_row)
        self.start_pick = None          # the signal's or the event's pick list (`popups.PickLine`), made as it is chosen
        self.and_says = QLabel(SAYS.split(", ")[-1])
        self.and_says.hide()            # "A player arrives" is picked first: "m, and says" already says it (`_kind`)
        row.addWidget(self.and_says)
        self.says = QLineEdit()
        self.says.textEdited.connect(lambda t: self._set(says=t))
        row.addWidget(self.says, 1)
        self.col.addLayout(row)
        self.start_note = QLabel()
        self.start_note.setWordWrap(True)
        self.col.addWidget(self.start_note)
        self.start_needs = _needs_label()
        self.col.addWidget(self.start_needs)
        # the way in (`fightgate.py`, `core/encounter/fightgate.py`): a portal or door he places, unticked
        self.gate_rows = GateRows(live=True)
        self.gate_rows.changed.connect(lambda g: self._set(gate=g))
        self.gate_rows.choose_asked.connect(self.choose_gate)
        for w in (self.gate_rows.kind, self.gate_rows.quest, self.gate_rows.choose, self.gate_rows.choose_door,
                  self.gate_rows.choose_key):
            self._watch(w, "gate")
        self.gate_rows.set_quests(self.project_quests())
        self.col.addWidget(self.gate_rows)

    def _kind(self, kind):
        """A start chosen: its own field (the distance, a signal's or an event's pick list, the lever's words)."""
        a = self.answers
        start = FS.Start(kind, a.start.signal, a.start.event)
        if self.start_pick is not None:
            self.start_pick.setParent(None)
            self.start_pick.deleteLater()
            self.start_pick = None
        for w in (self.within, self.sight, self.metres):
            w.setVisible(kind == FS.ARRIVES)
        self.and_says.setVisible(kind != FS.ARRIVES)
        if kind in (FS.SIGNAL, FS.EVENT):
            own = self.start_choices(kind)
            self.start_pick = popups.PickLine(start.signal if kind == FS.SIGNAL else start.event, own)
            self.start_pick.lineEdit().setPlaceholderText(SIGNAL_HINT if kind == FS.SIGNAL else EVENT_HINT)
            self.start_pick.textChanged.connect(lambda t, k=kind: self._start_named(k, t))
            self._watch(self.start_pick, "start")
            self.pick_row.addWidget(self.start_pick, 1)
        self._set(start=start)

    def start_choices(self, kind):
        """[(name, words)] of the project's signals something sends (each with who), or its events (who starts them)."""
        enc = self.tab.enc
        if enc is None:
            return []
        if kind == FS.SIGNAL:
            return [(s.name, FSG.sent_words(enc, s)) for _k, s in sorted(enc.signals.items()) if s.senders]
        return [(e.name, FSG.started_words(enc, e)) for _k, e in sorted(enc.events.items())]

    def _start_named(self, kind, text):
        st = self.answers.start
        self._set(start=FS.Start(st.kind, text.strip() if kind == FS.SIGNAL else st.signal,
                                 text.strip() if kind == FS.EVENT else st.event))

    def _build_waves(self):
        self._section(WAVES_HEAD)
        self.wave_box = QWidget()
        self.grid = QGridLayout(self.wave_box)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.col.addWidget(self.wave_box)
        self.wave_rows = []
        self.add_wave_button = QPushButton(ADD_WAVE)
        self.add_wave_button.clicked.connect(self.add_wave)
        self.add_group_button = QPushButton(ADD_GROUP)
        self.add_group_button.setToolTip(ADD_GROUP_TIP)
        self.add_group_button.clicked.connect(self.add_group)
        row = QHBoxLayout()
        row.addWidget(self.add_wave_button)
        row.addWidget(self.add_group_button)
        row.addStretch(1)
        self.col.addLayout(row)
        self.waves_needs = _needs_label()
        self.col.addWidget(self.waves_needs)
        note = QLabel(COPY_NOTE)
        note.setWordWrap(True)
        self.col.addWidget(note)
        self._fill_waves()

    def _picker(self, chosen, new, fixed=True):
        """A row's creature: its label, Choose… and New…, and the words of what it lacks."""
        lab = _pick_label() if fixed else QLabel(NOTHING)
        pick = QPushButton(CHOOSE)
        pick.setToolTip(CHOOSE_TIP)
        pick.clicked.connect(chosen)
        make = QPushButton(NEW)
        make.setToolTip(NEW_TIP)
        make.clicked.connect(new)
        return lab, pick, make, _needs_label()

    def _watch(self, widget, key):
        """Leaving this widget (focus out) lets the field's message show."""
        widget.setProperty("needs key", key)
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.FocusOut:
            key = obj.property("needs key")
            if key is not None and key not in self.seen and self.asking is None:
                self.seen.add(key)
                self.refresh()
        return super().eventFilter(obj, event)

    def _fill_waves(self):
        """The wave table made again from the answers (a row added or taken out)."""
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for c, words in enumerate(WAVE_COLUMNS):
            self.grid.addWidget(_bold(words), 0, c if c < 2 else c + 2)
        self.wave_rows, self.group_rows = [], {}
        r = -1
        for i, wave in enumerate(self.answers.waves):
            r += 2
            num = QLabel(str(i + 1))
            lab, pick, make, needs = self._picker(lambda _c=False, i=i: self.choose_wave(i),
                                                  lambda _c=False, i=i: self.new_wave(i))
            count = QSpinBox()
            count.setRange(1, 100)
            count.setValue(int(wave.count))
            count.valueChanged.connect(lambda v, i=i: self._wave_count(i, v))
            comes = QWidget()
            ch = QHBoxLayout(comes)
            ch.setContentsMargins(0, 0, 0, 0)
            delay = QDoubleSpinBox()                # each wave's own seconds (`core/encounter/fightwaves.py`)
            delay.setRange(FWV.MIN_DELAY, 600.0)
            delay.setDecimals(1)
            delay.setValue(max(FWV.MIN_DELAY, FP.delays_of(self.answers)[i]))
            delay.setToolTip(SECONDS_TIP)
            delay.valueChanged.connect(lambda v, i=i: self._wave_delay(i, v))
            if i:
                ch.addWidget(QLabel(NEXT_COMES.format(k=i)))
            ch.addWidget(delay)
            ch.addWidget(QLabel(FIRST_COMES if i == 0 else COMES_UNIT))
            ch.addStretch(1)
            out = QPushButton(TAKE_OUT)
            out.setToolTip(TAKE_OUT_TIP)
            out.setFixedWidth(out.fontMetrics().horizontalAdvance(TAKE_OUT) * 4)
            out.setEnabled(len(self.answers.waves) > 1)
            out.clicked.connect(lambda _c=False, i=i: self.take_out(i))
            self._watch(pick, ("wave", i))
            self._watch(make, ("wave", i))
            for c, w in enumerate((num, lab, pick, make, count, comes, out)):
                self.grid.addWidget(w, r, c)
            self.grid.addWidget(needs, r + 1, 1, 1, 5)
            self.wave_rows.append({"label": lab, "choose": pick, "new": make, "count": count, "comes": comes,
                                   "delay": delay, "out": out, "needs": needs})
            for j, g in enumerate(wave.groups, 1):
                r += 2
                self.group_rows[(i, j)] = self._group_row(i, j, g, r)
        self.grid.setColumnStretch(5, 1)
        self.add_group_button.setEnabled(any(len(w.groups) < FG.MOST_GROUPS - 1 for w in self.answers.waves))

    def _group_row(self, i, j, g, r):
        """A wave's further group (piece 10): "1 · B", its creature, how many, and its seconds after the group
        before it, in the same wave."""
        num = QLabel(GROUP_NUM.format(k=i + 1, letter=FG.letter(j)))
        lab, pick, make, needs = self._picker(lambda _c=False: self.choose_group(i, j),
                                              lambda _c=False: self.new_group(i, j))
        count = QSpinBox()
        count.setRange(1, 100)
        count.setValue(int(g.count))
        count.valueChanged.connect(lambda v: self._group_set(i, j, count=int(v)))
        comes = QWidget()
        ch = QHBoxLayout(comes)
        ch.setContentsMargins(0, 0, 0, 0)
        after = QDoubleSpinBox()
        after.setRange(0.0, 600.0)
        after.setDecimals(1)
        after.setValue(float(g.after))
        after.valueChanged.connect(lambda v: self._group_set(i, j, after=float(v)))
        ch.addWidget(after)
        ch.addWidget(QLabel(GROUP_COMES.format(before=FG.letter(j - 1))))
        ch.addStretch(1)
        out = QPushButton(TAKE_OUT)
        out.setToolTip(GROUP_OUT_TIP)
        out.setFixedWidth(out.fontMetrics().horizontalAdvance(TAKE_OUT) * 4)
        out.clicked.connect(lambda _c=False: self.take_out_group(i, j))
        self._watch(pick, ("group", i, j))
        self._watch(make, ("group", i, j))
        for c, w in enumerate((num, lab, pick, make, count, comes, out)):
            self.grid.addWidget(w, r, c)
        self.grid.addWidget(needs, r + 1, 1, 1, 5)
        return {"label": lab, "choose": pick, "new": make, "count": count, "comes": comes, "after": after, "out": out,
                "needs": needs}

    def _build_boss(self):
        self._section(BOSS_HEAD)
        row = QHBoxLayout()
        self.boss_yes, self.boss_no = QRadioButton(YES), QRadioButton(NO_BOSS)
        self.boss_group = QButtonGroup(self)
        for b in (self.boss_yes, self.boss_no):
            self.boss_group.addButton(b)
            row.addWidget(b)
        self.boss_row = row
        self.boss_yes.setChecked(True)
        self.boss_yes.toggled.connect(lambda on: self._set(boss=bool(on)))
        self.boss_label, self.boss_choose, self.boss_new, self.boss_needs = self._picker(
            self.choose_boss, self.new_boss)
        self._watch(self.boss_choose, "boss")
        self._watch(self.boss_new, "boss")
        for w in (self.boss_label, self.boss_choose, self.boss_new):
            row.addWidget(w)
        self.boss_comes = QLabel()
        row.addWidget(self.boss_comes)
        row.addStretch(1)
        self.col.addLayout(row)
        self.col.addWidget(self.boss_needs)
        # all of these are dead (`core/encounter/fightall.py`): a row a boss after the first
        self.more_box = QWidget()
        self.more_grid = QGridLayout(self.more_box)
        self.more_grid.setContentsMargins(0, 0, 0, 0)
        self.col.addWidget(self.more_box)
        self.more_rows = []
        row = QHBoxLayout()
        self.add_boss_button = QPushButton(FA.ADD_BOSS)
        self.add_boss_button.clicked.connect(self.add_boss)
        row.addWidget(self.add_boss_button)
        self.all_note = QLabel(FA.ALL_NOTE)
        self.all_note.setWordWrap(True)
        row.addWidget(self.all_note, 1)
        row.addStretch(0)                 # the button keeps its width while the note is hidden
        self.col.addLayout(row)
        self._fill_bosses()

    def _boss_lead(self):
        """The width of the first boss's "Yes" and "No boss" with the space between them, so that "Boss 2" to "Boss 4",
        in a grid of their own, start their creature where the first boss's does."""
        return (self.boss_yes.sizeHint().width() + self.boss_no.sizeHint().width()
                + self.boss_row.spacing())

    def _fill_bosses(self):
        """The rows of the bosses after the first, made again from the answers (one added or taken out)."""
        while self.more_grid.count():
            w = self.more_grid.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self.more_rows = []
        for i, _b in enumerate(self.answers.more):
            k = i + 2
            lab, pick, make, needs = self._picker(lambda _c=False, k=k: self.choose_more(k),
                                                  lambda _c=False, k=k: self.new_more(k))
            out = QPushButton(TAKE_OUT)
            out.setToolTip(FA.TAKE_OUT_TIP)
            out.setFixedWidth(out.fontMetrics().horizontalAdvance(TAKE_OUT) * 4)
            out.clicked.connect(lambda _c=False, k=k: self.take_out_boss(k))
            self._watch(pick, ("boss", k))
            self._watch(make, ("boss", k))
            lead = QLabel(FA.BOSS_ROW.format(k=k))
            lead.setFixedWidth(self._boss_lead())          # as wide as the first boss's two buttons: the rows line up (K217)
            for c, w in enumerate((lead, lab, pick, make, out)):
                self.more_grid.addWidget(w, 2 * i, c)
            self.more_grid.addWidget(needs, 2 * i + 1, 1, 1, 4)
            self.more_rows.append({"label": lab, "choose": pick, "new": make, "out": out, "needs": needs})
        self.more_grid.setColumnStretch(5, 1)
        self.more_box.setVisible(bool(self.more_rows))

    def _build_end(self):
        self.end_head = self._section("")
        # what ends it: the boss (all of these, the last wave), or a count reaching a number (`fightcount.py`)
        row = QHBoxLayout()
        row.addWidget(QLabel(END_WHEN))
        self.end_pick = narrow(QComboBox(), 24)
        self.end_pick.activated.connect(lambda i: self._set(end=self.end_pick.itemData(i) or ""))
        row.addWidget(self.end_pick)
        row.addStretch(1)
        self.col.addLayout(row)
        self.count_box = QWidget()
        cl = QVBoxLayout(self.count_box)
        cl.setContentsMargins(16, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel(FCT.COUNT_ROW[0]))
        self.count_name = QLineEdit(self.answers.count.name)
        self._watch(self.count_name, "count")
        self.count_name.textEdited.connect(self._count_named)
        row.addWidget(self.count_name, 1)
        row.addWidget(QLabel(FCT.COUNT_ROW[1]))
        self.count_reach = QSpinBox()
        self.count_reach.setRange(FCT.LEAST, FCT.MOST)
        self.count_reach.setValue(int(self.answers.count.reach))
        self.count_reach.valueChanged.connect(self._count_reach)
        row.addWidget(self.count_reach)
        row.addStretch(1)
        cl.addLayout(row)
        self.count_ticks = {}             # ("up" | "down", source key) -> its tick
        self.count_rows = {}
        for way, words in (("up", FCT.UP_ROW), ("down", FCT.DOWN_ROW)):
            row = QHBoxLayout()
            row.addWidget(QLabel(words))
            holder = QHBoxLayout()
            row.addLayout(holder)
            row.addStretch(1)
            cl.addLayout(row)
            self.count_rows[way] = holder
        self.count_note = QLabel()
        self.count_note.setWordWrap(True)
        cl.addWidget(self.count_note)
        self.count_needs = _needs_label()
        cl.addWidget(self.count_needs)
        self.col.addWidget(self.count_box)
        self._count_sources = None
        row = QHBoxLayout()
        self.appears = QCheckBox(APPEARS)
        self.appears.toggled.connect(lambda on: self._set(reward=bool(on)))
        row.addWidget(self.appears)
        self.item_label, self.item_choose, self.item_new, self.item_needs = self._picker(
            self.choose_item, self.new_item, fixed=False)
        self._watch(self.item_choose, "reward")
        self._watch(self.item_new, "reward")
        for w in (self.item_label, self.item_choose, self.item_new):
            row.addWidget(w)
        row.addWidget(QLabel(HOW_MANY))
        self.item_count = QSpinBox()
        self.item_count.setRange(1, 100)
        self.item_count.valueChanged.connect(lambda v: self._set(reward_count=int(v)))
        row.addWidget(self.item_count)
        row.addWidget(QLabel(GONE))
        self.item_seconds = QDoubleSpinBox()
        self.item_seconds.setRange(1.0, 86400.0)
        self.item_seconds.setDecimals(0)
        self.item_seconds.setValue(FP.REWARD_SECONDS)
        self.item_seconds.valueChanged.connect(lambda v: self._set(reward_seconds=float(v)))
        row.addWidget(self.item_seconds)
        row.addWidget(QLabel(GONE_UNIT))
        row.addStretch(1)
        self.col.addLayout(row)
        self.col.addWidget(self.item_needs)
        row = QHBoxLayout()
        self.event_tick = QCheckBox(EVENT_STARTS)
        self.event_tick.toggled.connect(lambda on: self._set(event=bool(on)))
        row.addWidget(self.event_tick)
        self.event_name = QLineEdit()
        self._watch(self.event_name, "event")
        self.event_name.textEdited.connect(self._event_edited)
        row.addWidget(self.event_name, 1)
        self.event_note = QLabel()
        row.addWidget(self.event_note)
        self.col.addLayout(row)
        self.event_needs = _needs_label()
        self.col.addWidget(self.event_needs)
        # piece 7: the way on and credit (`fightwayon.py`, `core/encounter/fightcredit.py`)
        self.wayon = WayOnRows(live=True)
        self.wayon.changed.connect(lambda t: self._set(then=t))
        self.wayon.choose_asked.connect(self.choose_way)
        self.wayon.new_asked.connect(self.new_way)
        for w, key in ((self.wayon.choose, "way"), (self.wayon.new, "way"), (self.wayon.kind, "way"),
                       (self.wayon.dest, "way"), (self.wayon.quest, "credit"), (self.wayon.to, "credit")):
            self._watch(w, key)
        self.wayon.set_quests(self.project_quests())
        self.col.addWidget(self.wayon)
        # piece 6: "It also ends, and resets" (`fightresets.py`, `core/encounter/fightends.py`)
        self.resets = ResetRows(live=True)
        self.resets.changed.connect(lambda e: self._set(ends=e))
        self.col.addWidget(self.resets)

    # ---- answers -------------------------------------------------------------------------
    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self.answers, k, v)
        self.refresh()

    def _count_named(self, text):
        self.answers.count.name = text.strip()
        self.refresh()

    def _count_reach(self, v):
        self.answers.count.reach = int(v)
        self.refresh()

    def _count_ticked(self, way, key, on):
        keys = getattr(self.answers.count, way)
        if on and key not in keys:
            keys.append(key)
        elif not on and key in keys:
            keys.remove(key)
        self.refresh()

    def _fill_count(self, offered):
        """The creatures a count can be ticked to, made again when the waves or the bosses change."""
        if offered == self._count_sources:
            return
        self._count_sources = offered
        self.count_ticks = {}
        for way, holder in self.count_rows.items():
            while holder.count():
                w = holder.takeAt(0).widget()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
            keep = [k for k in getattr(self.answers.count, way) if k in dict(offered)]
            setattr(self.answers.count, way, keep)
            for key, words in offered:
                t = QCheckBox(words)
                t.setChecked(key in keep)
                t.toggled.connect(lambda on, way=way, key=key: self._count_ticked(way, key, on))
                holder.addWidget(t)
                self.count_ticks[(way, key)] = t

    def _name_edited(self, text):
        self.answers.name = text
        if not self.event_named:
            self.answers.event_name = ""
        self.refresh()

    def _event_edited(self, text):
        self.event_named = bool(text.strip())
        self.answers.event_name = text.strip()
        self.refresh()

    def _wave_count(self, i, v):
        if 0 <= i < len(self.answers.waves):
            self.answers.waves[i].count = int(v)
        self.refresh()

    def _wave_delay(self, i, v):
        """A wave's own seconds (`fightwaves.py`): that wave's alone."""
        if 0 <= i < len(self.answers.waves):
            self.answers.waves[i].delay = float(v)
        self.refresh()

    def add_wave(self):
        if len(self.answers.waves) >= FP.MOST_WAVES:
            return
        last = FP.delays_of(self.answers)[-1] if self.answers.waves else None
        self.answers.waves.append(FP.Wave(delay=None if last == float(self.answers.delay) else last))
        self._fill_waves()
        self.refresh()

    def add_group(self):
        """"+ group in a wave": with one wave, a group added to it; with more, which wave is asked."""
        free = [k for k, w in enumerate(self.answers.waves) if len(w.groups) < FG.MOST_GROUPS - 1]
        if not free:
            return None
        i = free[0]
        if len(self.answers.waves) > 1:
            b = self.add_group_button
            items = [lk.Item(GROUP_ASK, heading=True), lk.Item("-")]
            items += [lk.Item(GROUP_WAVE.format(k=k + 1), str(k)) for k in free]
            items += [lk.Item("-"), lk.Item(MENU_CANCEL, CANCEL_KEY)]
            key = self.ask_menu(items, b.mapToGlobal(b.rect().bottomLeft()))
            if key is None or key == CANCEL_KEY:
                return None
            i = int(key)
        self.answers.waves[i].groups.append(FP.Group())
        self._fill_waves()
        self.refresh()
        return i

    def take_out_group(self, i, j):
        if 0 <= i < len(self.answers.waves) and 1 <= j <= len(self.answers.waves[i].groups):
            del self.answers.waves[i].groups[j - 1]
            self.seen = {k for k in self.seen if not (isinstance(k, tuple) and k[0] == "group" and k[1] == i
                                                      and k[2] >= j)}
            self._fill_waves()
            self.refresh()

    def _group_set(self, i, j, **kw):
        if 0 <= i < len(self.answers.waves) and 1 <= j <= len(self.answers.waves[i].groups):
            for k, v in kw.items():
                setattr(self.answers.waves[i].groups[j - 1], k, v)
        self.refresh()

    def _group(self, i, j):
        w = self.answers.waves[i] if 0 <= i < len(self.answers.waves) else None
        return w.groups[j - 1] if w is not None and 1 <= j <= len(w.groups) else None

    def choose_group(self, i, j):
        button = self.group_rows[(i, j)]["choose"] if (i, j) in self.group_rows else self
        got = self._asked(("group", i, j), lambda: self._owned(
            self._choose("creature", f"Wave {i + 1}, group {FG.letter(j)}: its creature"), button))
        g = self._group(i, j)
        if got is not None and g is not None:
            g.pick, g.copy = got
            self.refresh()

    def new_group(self, i, j):
        got = self._asked(("group", i, j), lambda: self._new("creature"))
        g = self._group(i, j)
        if got is not None and g is not None:
            g.pick, g.copy = got, False
            self.refresh()

    def take_out(self, i):
        if len(self.answers.waves) > 1 and 0 <= i < len(self.answers.waves):
            del self.answers.waves[i]
            self.seen = {k for k in self.seen if not (isinstance(k, tuple) and k[1] >= i)}
            self._fill_waves()
            self.refresh()

    def _asked(self, key, ask):
        """Run a chooser for field `key`: its message is held while the chooser is open, shown
        once it closes with nothing chosen, and not at all when something was chosen. The answer, or None."""
        self.asking = key
        try:
            got = ask()
        finally:
            self.asking = None
        if got is None and key not in self.seen:
            self.seen.add(key)
            self.refresh()
        return got

    def _choose(self, kind, title):
        got = self.ask_weenie(kind, title)
        if got is None:
            return None
        what, value = got[0], got[1]
        return (FP.STUB, str(value)) if what == FP.STUB else (FP.WCID, int(value))

    def _new(self, what):
        name = self.ask_text(PLACEHOLDER_ASK.format(what=what))
        name = str(name or "").strip()
        return (FP.STUB, name) if name else None

    def fights_using(self, wcid):
        """The fights of the project that already spawn this weenie, by name (`fightparts.used_by`); none for a
        Base ACE weenie (it is copied anyway) or a placeholder."""
        if wcid is None or self.stock(wcid):
            return []
        return [name for _w, name in FP.used_by(self.tab.enc, wcid, self.tab.builder.project_folders())]

    def _owned(self, pick, button):
        """A creature picked for a wave or the boss: (pick, copy?), or None when he cancels. The project's own
        creature that another fight uses is asked about with "+ Add"'s menu for a Base ACE weenie, in words true
        of it; any other is used as picked, unasked."""
        if pick is None or pick[0] != FP.WCID:
            return (pick, False) if pick is not None else None
        fights = self.fights_using(pick[1])
        if not fights:
            return pick, False
        names = " and ".join(fights)
        p = self.tab
        path = cp.source(p.enc, pick[1], [])
        items = [lk.Item(OWNED_ASK.format(label=p.enc.label(pick[1]), fights=names), heading=True), lk.Item("-")]
        if path is not None:
            items.append(lk.Item(OWNED_COPY, cp.PROJECT, note=OWNED_COPY_NOTE.format(fights=names), checked=True,
                                 tip=OWNED_COPY_TIP))
        items.append(lk.Item(OWNED_USE.format(wcid=pick[1]), cp.OWN, note=OWNED_USE_NOTE.format(fights=names),
                             checked=None if path is not None else True, tip=OWNED_USE_TIP))
        items += [lk.Item("-"), lk.Item(MENU_CANCEL, CANCEL_KEY, tip=OWNED_CANCEL_TIP)]
        key = self.ask_menu(items, button.mapToGlobal(button.rect().bottomLeft()))
        if key == cp.PROJECT:
            return pick, True
        if key == cp.OWN:
            return pick, False
        return None

    def choose_wave(self, i):
        button = self.wave_rows[i]["choose"] if i < len(self.wave_rows) else self
        got = self._asked(("wave", i), lambda: self._owned(
            self._choose("creature", f"Wave {i + 1}: its creature"), button))
        if got is not None and 0 <= i < len(self.answers.waves):
            self.answers.waves[i].pick, self.answers.waves[i].copy = got
            self.refresh()

    def new_wave(self, i):
        got = self._asked(("wave", i), lambda: self._new("creature"))
        if got is not None and 0 <= i < len(self.answers.waves):
            self.answers.waves[i].pick, self.answers.waves[i].copy = got, False
            self.refresh()

    def choose_boss(self):
        got = self._asked("boss", lambda: self._owned(self._choose("creature", "The boss"), self.boss_choose))
        if got is not None:
            self._set(boss_pick=got[0], boss_copy=got[1])

    def new_boss(self):
        got = self._asked("boss", lambda: self._new("boss"))
        if got is not None:
            self._set(boss_pick=got, boss_copy=False)

    def add_boss(self):
        if self.answers.boss and len(self.answers.more) + 1 < FA.MOST_BOSSES:
            self.answers.more.append(FA.Boss())
            self._fill_bosses()
            self.refresh()

    def take_out_boss(self, k):
        if 0 <= k - 2 < len(self.answers.more):
            del self.answers.more[k - 2]
            self.seen = {x for x in self.seen if not (isinstance(x, tuple) and x[0] == "boss" and x[1] >= k)}
            self._fill_bosses()
            self.refresh()

    def choose_more(self, k):
        r = self.more_rows[k - 2] if k - 2 < len(self.more_rows) else None
        got = self._asked(("boss", k), lambda: self._owned(self._choose("creature", f"Boss {k}"),
                                                           r["choose"] if r else self))
        if got is not None and 0 <= k - 2 < len(self.answers.more):
            self.answers.more[k - 2].pick, self.answers.more[k - 2].copy = got
            self.refresh()

    def new_more(self, k):
        got = self._asked(("boss", k), lambda: self._new("boss"))
        if got is not None and 0 <= k - 2 < len(self.answers.more):
            self.answers.more[k - 2].pick, self.answers.more[k - 2].copy = got, False
            self.refresh()

    def choose_item(self):
        got = self._asked("reward", lambda: self._choose("item", "What appears"))
        if got is not None:
            self._set(reward_pick=got)

    def new_item(self):
        got = self._asked("reward", lambda: self._new("item"))
        if got is not None:
            self._set(reward_pick=got)

    def choose_way(self):
        got = self._asked("way", lambda: self._choose("item", "The way on"))
        if got is not None:
            self.wayon.set_pick(got, self.pick_words(got, copied=True))

    def new_way(self):
        got = self._asked("way", lambda: self._new("way on"))
        if got is not None:
            self.wayon.set_pick(got, self.pick_words(got, copied=True))

    def choose_gate(self, what):
        """The way in's portal or door (`what` "gate") or its key: the weenie list for items; a placeholder refused."""
        got = self._asked("gate", lambda: self._choose("item", "The way in" if what == FGATE.GATE else "The key"))
        if got is None:
            return
        if got[0] == FP.STUB:
            self.tab.say("The way in needs a real portal, door or key: a placeholder cannot be one.")
            return
        self.gate_rows.set_pick(what, (FGATE.OWN, int(got[1])), self.pick_words(got, copied=True))

    def gate_got(self):
        """How the way in's portal or door and key are had at Next (`fightgate.how_had`): (got, got_key, why)."""
        base = getattr(self.tab, "baseace", None)
        folders = base.sources(baseace.WEENIES) if base is not None else []
        g = self.answers.gate
        out = []
        for pick in (g.pick, g.key if g.kind == FGATE.ITEM else None):
            got, why = FGATE.how_had(pick, self.stock, self.way_source, lambda w: cp.missing_said(w, folders))
            if why:
                return None, None, why
            out.append(got)
        return out[0], out[1], ""

    def project_quests(self):
        """The current project's quests by name, for the quest's pick (`fightcredit.project_quests`)."""
        p = self.tab
        reg = getattr(p.projects, "registry", None) if p.projects is not None else None
        return FCR.project_quests(reg.find(p.project) if reg is not None and p.project else None)

    def type_of(self, wcid):
        """A weenie's WeenieType as the draft or the folders read have it; None when not known (Base ACE's)."""
        d = self.tab.builder.draft
        if d is not None and wcid in d.weenies:
            return d.weenies[wcid].type
        part = self.tab.enc.part(wcid) if self.tab.enc is not None else None
        return part.type if part is not None else None

    def kind_of(self, wcid):
        """A weenie's WeenieType for the red "is not a portal" lines: as `type_of` has it, else read from its Base ACE
        file (kept); None when it cannot be read."""
        got = self.type_of(wcid)
        if got is not None:
            return got
        if wcid not in self.read_types:
            try:
                path = self.way_source(wcid)
                self.read_types[wcid] = cp.read_source(path)[0].type if path is not None else None
            except Exception:                        # a file that cannot be read says nothing here
                self.read_types[wcid] = None
        return self.read_types[wcid]

    def facts_of(self, wcid):
        """(KeyCode, ResetInterval, ItemUseable) of a weenie as the draft holds it, else as its file (kept) does; None when
        it cannot be read."""
        d = self.tab.builder.draft
        if d is not None and d.editable(wcid):
            return FGATE.facts_of(d.peek(wcid))
        if wcid not in self.read_facts:
            try:
                path = self.way_source(wcid)
                self.read_facts[wcid] = FGATE.facts_of(cp.read_source(path)[0]) if path is not None else None
            except Exception:                        # a file that cannot be read says nothing here
                self.read_facts[wcid] = None
        return self.read_facts[wcid]

    def _gate_facts(self, g):
        """The way in's door and key as their files hold them: the key's own KeyCode and the door's own ResetInterval in
        the words under the row, and "(Base ACE)", not "copied", for a key that keeps its code (`fightgate.put`)."""
        code, reset = "", None
        if g.on and g.kind == FGATE.ITEM:
            door = self.facts_of(int(g.pick[1])) if g.pick and g.pick[0] == FGATE.OWN else None
            reset = door[1] if door is not None else None
            if g.key and g.key[0] == FGATE.OWN:
                key = self.facts_of(int(g.key[1]))
                if key is not None:
                    code = key[0] or FGATE.names(self.answers.name.strip() or "Pit Arena")["code"]
                    self.gate_rows.key_label.setText(self.pick_words(g.key, copied=not key[0]))
        self.gate_rows.set_facts(code, reset or FGATE.DOOR_RESET)

    def way_source(self, wcid):
        base = getattr(self.tab, "baseace", None)
        return cp.source(self.tab.enc, wcid, base.sources(baseace.WEENIES) if base is not None else [])

    def _way_got(self):
        """How the way on's weenie is had at Next (`fightcredit.how_had`): picked, copied or a placeholder."""
        base = getattr(self.tab, "baseace", None)
        return FCR.how_had(self.answers.then, self.stock, self.way_source,
                           lambda w: cp.missing_said(w, base.sources(baseace.WEENIES) if base is not None else []))

    # ---- what it shows ---------------------------------------------------------------------
    def stock(self, wcid):
        """Whether a WCID picked is a Base ACE weenie, not the project's (today's `copies.is_stock`)."""
        p, b = self.tab, self.tab.builder
        return cp.is_stock(b.draft, p.enc, wcid, p.stock, b.project_folders())

    def event_there(self):
        name = FP.event_of(self.answers)
        d = self.tab.builder.draft
        if d is not None:
            return bool(d.event_defined(name))
        enc = self.tab.enc
        return enc is not None and any(EM.event_key(e.name) == EM.event_key(name) for e in enc.events_read)

    def start_event_new(self):
        """Whether "An event is on" names an event neither the project nor Base ACE has: its file is written."""
        a = self.answers
        if a.start.kind != FS.EVENT or not a.start.event.strip():
            return False
        return FSG.event_where(self.tab.builder.draft, a.start.event, self.tab.enc) is None

    def running_there(self):
        """Whether the fight's <Stem>Running already has a file (piece 6: no new one is written then)."""
        d = self.tab.builder.draft
        name = FE.names(self.answers.name)["event"]
        return bool(self.answers.name.strip()) and d is not None and bool(d.event_defined(name))

    def pick_words(self, pick, copied=True, own_copy=False):
        if pick is None:
            return NOTHING
        if pick[0] == FP.STUB:
            return PLACEHOLDER.format(name=pick[1])
        wcid = int(pick[1])
        words = PICKED.format(name=self.tab.name_of(wcid) or "?", wcid=wcid)
        if own_copy:
            return words + OWNED_COPIED.format(fights=" and ".join(self.fights_using(wcid)) or "another fight")
        return words + ((STOCK if copied else STOCK_USED) if self.stock(wcid) else "")

    def refresh(self):
        """Everything the answers decide: the examples of names, each pick's words, what is missing,
        the end's heading and the line of what Next makes."""
        a = self.answers
        n = FP.names(a.name or "Pit Arena")
        self.name_note.setText(NAME_NOTE.format(examples=f"{n['start']}, {FP.stem_of(a.name or 'Pit Arena')}Wave1\u2026"))
        needs = FP.problems(a, self.type_of)
        if "way" not in needs and self.way_unread[0] == a.then.pick and self.way_unread[1]:
            needs["way"] = self.way_unread[1]       # a Base ACE door that could not be read at Next (`fightcredit.unread_words`)

        def shown(key):
            return key in needs and (self.tried or key in self.seen)
        self.name_needs.setText(needs.get("name", ""))
        self.name_needs.setVisible(shown("name"))
        self.where_button.setText(WHERE_PICK.format(lb=FS.landblock_label(a.where)) if a.where is not None else WHERE_NONE)
        self.where_clear.setEnabled(a.where is not None)
        fight = a.name.strip() or "Pit Arena"
        self.start_note.setText({FS.SIGNAL: FS.SIGNAL_NOTE, FS.EVENT: FS.EVENT_NOTE, FS.LEVER: FS.LEVER_NOTE}.get(
            a.start.kind, "").format(lever=FS.names(fight)["lever"], hears=FS.HEARS, holder=fight))
        self.start_note.setVisible(a.start.kind != FS.ARRIVES)
        self.start_needs.setText(needs.get("start", ""))
        self.start_needs.setVisible(shown("start"))
        self.waves_needs.setText(needs.get("waves", ""))
        self.waves_needs.setVisible(shown("waves"))
        for i, r in enumerate(self.wave_rows):
            if i < len(a.waves):
                _show_pick(r["label"], self.pick_words(a.waves[i].pick, own_copy=a.waves[i].copy))
            r["needs"].setText(needs.get(("wave", i), ""))
            r["needs"].setVisible(shown(("wave", i)))
        for (i, j), r in self.group_rows.items():
            g = self._group(i, j)
            if g is not None:
                _show_pick(r["label"], self.pick_words(g.pick, own_copy=g.copy))
            r["needs"].setText(needs.get(("group", i, j), ""))
            r["needs"].setVisible(shown(("group", i, j)))
        for w in (self.boss_label, self.boss_choose, self.boss_new, self.boss_comes):
            w.setEnabled(a.boss)
        _show_pick(self.boss_label, self.pick_words(a.boss_pick, own_copy=a.boss_copy))
        self.boss_comes.setText(BOSS_COMES.format(k=len(a.waves)))
        self.boss_needs.setText(needs.get("boss", ""))
        self.boss_needs.setVisible(shown("boss"))
        for i, r in enumerate(self.more_rows):
            k = i + 2
            if i < len(a.more):
                _show_pick(r["label"], self.pick_words(a.more[i].pick, own_copy=a.more[i].copy))
            for w in (r["label"], r["choose"], r["new"]):
                w.setEnabled(a.boss)
            r["needs"].setText(needs.get(("boss", k), ""))
            r["needs"].setVisible(a.boss and shown(("boss", k)))
        self.add_boss_button.setEnabled(a.boss and len(a.more) + 1 < FA.MOST_BOSSES)
        self.all_note.setVisible(FA.ends_all(a))
        what = (FA.ENDS_ALL if FA.ends_all(a) or (a.boss and a.more and FP.ends_on_count(a)) else END_BOSS) \
            if a.boss else END_WAVES
        self.end_pick.clear()
        for words, key in ((what, ""), (FCT.ENDS_WORDS, FCT.END)):
            self.end_pick.addItem(words, key)
        self.end_pick.setCurrentIndex(1 if FP.ends_on_count(a) else 0)
        counting = FP.ends_on_count(a)
        self.count_box.setVisible(counting)
        self._fill_count(FCT.sources(len(a.waves), a.boss, len(a.more)))
        cn = FCT.names(a.name or "Pit Arena", a.count.name)
        self.count_note.setText(FCT.COUNT_NOTE.format(up=cn["up"], down=cn["down"]))
        self.count_needs.setText(needs.get("count", ""))
        self.count_needs.setVisible(counting and shown("count"))
        self.end_head.setText(END_HEAD.format(what=FCT.ENDS_STEP.format(name=a.count.name or "?", n=a.count.reach)
                                              if counting else what))
        for w in (self.item_label, self.item_choose, self.item_new, self.item_count, self.item_seconds):
            w.setEnabled(a.reward)
        self.item_label.setText(self.pick_words(a.reward_pick, copied=False))
        self.item_needs.setText(needs.get("reward", ""))
        self.item_needs.setVisible(shown("reward"))
        if not self.event_named and self.event_name.text() != FP.event_of(a):
            self.event_name.setText(FP.event_of(a) if a.name.strip() else "")
        self.event_name.setEnabled(a.event)
        there = self.event_there()
        self.event_note.setText(EVENT_THERE if there else EVENT_NEW)
        self.event_note.setEnabled(a.event)
        self.event_needs.setText(needs.get("event", ""))
        self.event_needs.setVisible(shown("event"))
        picked = self.facts_of(int(a.then.pick[1])) if a.then.pick and a.then.pick[0] == FCR.OWN else None
        self.wayon.set_fight(a.name.strip() or "Pit Arena", a.boss, FP.after_words(a),
                             (self.tab.name_of(int(a.then.pick[1])) or f"Weenie {a.then.pick[1]}", picked[1])
                             if picked is not None else None)
        self.wayon.pick_label.setText(self.pick_words(a.then.pick, copied=FCR.changes_weenie(a.then)))
        self.wayon.set_needs(needs.get("way", "") if shown("way") else "", needs.get("credit", "") if shown("credit") else "")
        self.resets.set_boss(FP.after_words(a), FE.names(a.name or "Pit Arena")["event"])
        self.gate_rows.set_fight(a.name.strip() or "Pit Arena")
        self.gate_rows.set_needs(needs.get("gate", "") if shown("gate") else "")
        usable = lambda w: (self.facts_of(w) or (None, None, None))[2]
        self.wayon.set_wrong(" ".join(x for x in (FCR.wrong_pick(a.then, self.kind_of, self.tab.name_of),
                                                  FCR.usable_pick(a.then, usable, self.tab.name_of)) if x))
        self._gate_facts(a.gate)
        self.gate_rows.set_wrong(FGATE.wrong_picks(a.gate, self.kind_of, self.tab.name_of))
        w, e, s = FP.summary(a, self.stock, there, self.running_there(), self.start_event_new())
        self.summary.setText(SUMMARY.format(weenies=w, ws="" if w == 1 else "s", events=e, es="" if e == 1 else "s",
                                            signals=s))
        self.next_button.setToolTip(NEXT_TIP_NEEDS.format(needs=" ".join(dict.fromkeys(needs.values())))
                                    if needs else NEXT_TIP)

    def red_lines(self):
        """The red lines showing, top to bottom (`core.roomy.keep_room` marks them)."""
        labs = [lab for lab in self.findChildren(QLabel) if lab.property("redline") and lab.text() and lab.isVisibleTo(self)]
        return sorted(labs, key=lambda lab: lab.mapTo(self.inner, QPoint(0, 0)).y())

    def show_first_red(self):
        """Next stopped by a red line: scroll to the first and say how many there are."""
        self.col.activate()
        labs = self.red_lines()
        if not labs:
            return
        self.area.ensureWidgetVisible(labs[0], 0, 40)
        n = len(labs)
        self.tab.say(TO_FIX.format(n=n, things="thing" if n == 1 else "things"))

    # ---- Next and Cancel -------------------------------------------------------------------
    def cancel(self):
        """Closes the tab through the frame; else today's empty box in the tab, nothing made."""
        h = self.tab.services.get("handoff")
        if h is not None and h.send_close_tab(self.tab.tab_id):
            return
        self.tab.form_done()
        self.tab.say(CANCELLED)

    def _ready(self):
        """Whether the page can take steps now, said on the line when not (as "+ Add" says it)."""
        p, b = self.tab, self.tab.builder
        g = b.refresh_gate()
        if not g.ok:
            p.say(g.message)
            return False
        if p.reading:
            p.say("Still reading; wait for it to finish.")
            return False
        folders = stubs.folders_of(p.projects, b.project_name())
        if p.base is None or any(not any(_same(f, have) for have in p.folders) for f in folders):
            p.say("The project's folders are not read yet: Reload from disk, then Next again.")
            return False
        return True

    def _values(self, b, s, at):
        """The step's answers through the page's own `step_values`, its questions answered from the form."""
        step = lk.STEPS[s.key]
        asked = (b.ask_form, b.ask_menu)
        last = settings.load_value(BUILD_KEY + "stock choice", None)
        b.ask_form = lambda title, blurb, params, defaults, pos, **more: dict(s.values)
        b.ask_menu = lambda items, pos: s.stock if any(it.key == s.stock for it in items) else None
        try:
            values = b.step_values(step, None, at, b.canvas.anchor(), s.picked)
            if values is not None and s.own_copy:     # another fight's creature: its step runs on a copy
                wcid = int(s.picked[1])
                path = cp.source(self.tab.enc, wcid, [])
                if path is None:
                    b._status = f"{self.tab.enc.label(wcid)}: no file of it is read, so no copy can be made."
                    return None
                values["stock_pick"] = (cp.PROJECT, wcid, path)
            return values
        finally:
            b.ask_form, b.ask_menu = asked
            if last is not None:
                settings.save_value(BUILD_KEY + "stock choice", last)

    def next(self):
        """Run today's steps into the tab's draft, in order; then the boxes. A step that stops takes back
        those before it, and the form stays."""
        a = self.answers
        if FP.problems(a, self.type_of):
            self.tried = True             # every message shows, and nothing else happens
            self.refresh()
            self.show_first_red()
            return False
        if not self._ready():
            return False
        got, _why = self._way_got()
        said = FCR.unread_words(a.then, got)
        self.way_unread = (a.then.pick, said)
        if said:
            self.tried = True
            self.refresh()
            self.show_first_red()
            return False
        p, b = self.tab, self.tab.builder
        if b.draft is None:
            b._new_draft()
        if b.tree is not None:
            b.new_tree()
        steps = FP.plan(a, self.event_there())
        refs, done, why = {}, 0, ""
        for s in steps:
            at = refs.get(s.at) if s.at is not None else None
            if s.at is not None and at is None:
                why = f"{lk.STEPS[s.key].title}: the box it hangs from was not made."
                break
            b._status = ""
            if s.key == FE.KEY:             # piece 6: how it ends and resets, one step of its own (`fightends.build`)
                said = b._edit(FE.build, at, refs.get(FP.BOSS_GEN), FE.Ends(**s.values),
                               FP.done_signal(a) if FP.ends_on_count(a) else "")
                if said is None:
                    why = b._status or "It ends and resets: stopped."
                    break
                done += 1
                continue
            if s.key == FA.KEY:             # all of these are dead: today's "Counts deaths" (`fightall.build`)
                bosses = [refs.get(FP.BOSS)] + [refs.get((FP.BOSS, k)) for k in range(2, s.values["bosses"] + 1)]
                if None in bosses:
                    why = "All of these are dead: a boss was not made."
                    break
                said = b._edit(FA.build, refs.get(FP.HOLDER), at, bosses, s.values["done"])
                if said is None:
                    why = b._status or "All of these are dead: stopped."
                    break
                done += 1
                continue
            if s.key == FS.KEY:             # where it stands and what starts it, one step of its own (`fightstarts.build`)
                said = b._edit(FS.build, at, FS.Start(**s.values["start"]), s.values["says"], s.values["where"])
                if said is None:
                    why = b._status or "What starts it: stopped."
                    break
                done += 1
                continue
            if s.key == FG.KEY:             # piece 10: a wave's further groups, one step of its own (`fightgroups.build`)
                before = set(b.draft.new)
                said = b._edit(FG.build, at, s.values["groups"])
                if said is None:
                    why = b._status or "Groups in a wave: stopped."
                    break
                done += 1
                refs.update(FP.refs_of(s, b.draft, sorted(set(b.draft.new) - before)))
                continue
            if s.key == FCT.KEY:            # a count reaches a number: its controller (`fightcount.build`)
                said = b._edit(FCT.build, at, FCT.Count(**copy.deepcopy(s.values)), refs, True)
                if said is None:
                    why = b._status or "The count: stopped."
                    break
                done += 1
                continue
            if s.key == FGATE.KEY:          # the way in, one step of its own and last (`fightgate.build`)
                got, got_key, why = self.gate_got()
                if why:
                    break
                said = b._edit(FGATE.build, at, FGATE.Gate(**s.values), got, got_key)
                if said is None:
                    why = b._status or "The way in: stopped."
                    break
                done += 1
                continue
            if s.key == FCR.KEY:            # piece 7: the way on and credit, one step of its own (`fightcredit.build`)
                got, why = self._way_got()
                if why:
                    break
                said = b._edit(FCR.build, at, refs.get(FP.BOSS), FCR.Then(**s.values), got)
                if said is None:
                    why = b._status or "Credit and the way on: stopped."
                    break
                done += 1
                continue
            values = self._values(b, s, at)
            if values is None:
                why = b._status or f"{lk.STEPS[s.key].title}: stopped."
                break
            before = set(b.draft.new)
            said = b.apply_step(lk.STEPS[s.key], at, values)
            if said is None:                # the step's own refusal, as the page said it
                why = b._status or f"{lk.STEPS[s.key].title}: stopped."
                break
            done += 1
            refs.update(FP.refs_of(s, b.draft, sorted(set(b.draft.new) - before)))
        else:
            self.tab.form_done(made=True)
            own = sum(1 for s in steps if s.key in (FE.KEY, FCR.KEY, FG.KEY, FA.KEY, FCT.KEY, FS.KEY))   # not today's steps
            own += sum(1 for s in steps if s.key == FGATE.KEY)   # nor the way in's
            p.say(MADE.format(name=a.name.strip(), steps=done - own))
            return True
        for _ in range(done):
            b.undo()
        b.new_tree()
        p.say(STOPPED.format(name=a.name.strip(), why=why))
        return False
