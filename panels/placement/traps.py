"""The Landblock editor's "Traps" tab: shots down a hall, shots in four directions, a switch,
a pressure plate and a hotspot, chosen by what they do, stood on the map and tuned, and written
only after the plan is shown. `trapmeta.py` holds what needs no Qt; `core/traps.py` is the model
and cites ACE for every rule; this module is only the window on them.


**What is where.** Step 1 chooses the kind, step 2 starts from a base ACE example, a template or
the project's own (it fills the tuning from that weenie; it never copies the weenie), step 3 is a
click on the map to stand it and a drag to turn it, with a last line saying what the next click
does (as "How a weenie is placed" has). A trap stood is a `trapmeta.Pin`: kept here, drawn by the
map (`MapView.trap_pins`, `pin_item`), not yet a weenie or an instance. Tuning edits the trap
picked (its `Spec`), or the one the next click will stand. Pins are kept for each landblock
opened, in this session only: the tab writes nothing until "Write the traps…".

**What is saved**: "Write the traps…" builds every
trap of the landblock in one throwaway draft over the current project (`core.traps.build`, the
encounter builders' own gate and folders) and shows `core.traps.plan_of` as "Before writing" - the
new weenies, the landblock instances, the generator rows, the links - and does nothing more until
"Write these". Then every question is asked before anything is written: the instances are added
to the landblock being built (`Building.add`, so Undo and the placement check see them) and the
links bound to the GUIDs they were given (`core.traps.bind_guids`); each trap weenie whose file
is already there is asked about ("No writes nothing"); then the landblock's own Save asks all of
its questions (`save_asked`: the project, a file there not opened here, Base ACE's rows left out).
A No anywhere writes nothing and puts the landblock back as it was, its Undo too
(`Building.hold`, `back_to`); the traps stay on the map. Only then is everything written: the
weenies into the current project's folders, then the landblock's file (`save_write`: its
canonical format, origins to six decimals). A write the disk refuses stops there and the line
says which files were written and which were not; the landblock goes back as it was and the
traps stay on the map, so Write the traps… can be pressed again (each file now there is asked
about). Nothing is written anywhere else. "Show SQL" shows what would be written and writes
nothing. On a landblock tab (`lbtab.py`) the plan is also the bottom dock's "Files to write"
(`plan_now`) and the checks are its Problems (`found`, the box here hidden: `checks_elsewhere`).

the words of the tab and of the tuning lines; a trap is
stood by a button ("Stand it on the map") and one click, not by the Place tool; a pressure plate
and a switch that turn a trap on, and the player check, stand at the trap's own spot and are
moved by hand afterwards (`core.traps` gives them no offset); the Legend rows "Line of fire" and
"How often it fires", each ticked at first and remembered; a line of fire ends at the floor
plan's outline of its level, a ledge counting as a wall (`trapmeta`); the placement check of
each piece before writing is the panel's room test (`spot`: a floor with room under it), and the
server's full check (walls, other things) runs on what is written, as for any instance, on the
Checks tab; two traps with one name are warned of, as their signals would be one; the player check's
"looks every" seconds (its heartbeat, `Spec.beat`, shown with a line of what "No players near" comes to).
"""
import copy
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QRadioButton, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core.counting import counted
from core import baselib, emotefiles, projectfolders, safewrite, settings, traps as TR
from core.encounter import draft as D
from core.encounter import model as M
from core.encounter import patterns as PT
from core.encounter import stubs, templates as TPL
from core.roomy import Flow, button_row, loose, narrow
from core.weenie import sqlread

from . import trapmeta as TM
from .common import FIRE_COLOUR, K, INSTANCES, REACH_EDGE, SELECT

TITLE = "Traps"
STAND, STANDING = "Stand it on the map", "Click the map…"
NOTHING = "Nothing: my own settings"
NO_DAT = ("No spells to offer: your client's portal dat is not open (Folders ▸ Client portal dat), so the spell "
          "table cannot be read.")
WRITE = "Write the traps…"
WRITE_TIP = ("Shows what would be written, then asks every question - the weenie files, the landblock's "
             "Save - and writes everything or nothing")
NOT_REPLACED = ("{path} is already there. Replace it? What it holds now is lost.\n\nNo writes nothing: not the trap "
                "weenies and not the landblock's file.")
REFUSED = "Nothing was written: {why}"
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
NAMES = {TR.HALL: "Hall Trap", TR.FOUR: "Four Way Trap", TR.SWITCH: "Switch Trap", TR.PLATE: "Plate Trap",
         TR.HOTSPOT: "Hot Spot Trap"}
PLATE_RESPONSES = ((TR.R_SPELL, "Casts a spell"), (TR.R_EMOTE, "Says a line"), (TR.R_GENERATE, "Turns something on"))
ON_CHOICES = ((TR.ON_PLAYER, "Players near"), (TR.ON_PLATE, "A pressure plate"), (TR.ON_SWITCH, "A switch"))
COLOURS = {TR.HALL: FIRE_COLOUR, TR.FOUR: FIRE_COLOUR, TR.SWITCH: QColor(220, 220, 220), TR.PLATE: QColor(220, 220, 220),
           TR.HOTSPOT: REACH_EDGE}


def compass(heading):
    return COMPASS[int(((heading % 360.0) + 22.5) // 45) % 8]


def pin_item(pin, outline, picked, spells, cross=False):
    """What the map draws for one trap (`MapView.paint_traps`)."""
    spec = pin.spec
    spots = TR.casters_at(spec)
    return {"x": pin.x, "y": pin.y, "name": spec.name, "picked": picked, "cross": cross,
            "colour": COLOURS.get(spec.kind, QColor(255, 220, 90)),
            "arrows": TM.arrows(pin, outline) if TR.is_projectile(spec) else [],
            "casters": [(pin.x + x, pin.y + y) for x, y, _h in spots],
            "hear": TM.hearing_circles(pin), "often": TM.often_text(spec)}


# ---- small pieces ---------------------------------------------------------------------

def said(text, bold=False):
    label = loose(QLabel(text))
    label.setWordWrap(True)
    if bold:
        f = QFont(label.font())
        f.setBold(True)
        label.setFont(f)
    return label


def row(*parts):
    """A row that wraps (`core.roomy.Flow`): text becomes a label, a widget is put in as it is."""
    w = QWidget()
    flow = Flow(w)
    for p in parts:
        flow.addWidget(QLabel(p) if isinstance(p, str) else p)
    return w


def spin(value, lo, hi, step=0.5, decimals=1, suffix=""):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(decimals)
    s.setSingleStep(step)
    s.setSuffix(suffix)
    s.setValue(value)
    s.setKeyboardTracking(False)
    return s


def ispin(value, lo, hi, suffix=""):
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setSuffix(suffix)
    s.setValue(value)
    s.setKeyboardTracking(False)
    return s


def box(title, *parts):
    """A framed group: a bold head and what is in it."""
    frame = QFrame()
    frame.setFrameShape(QFrame.StyledPanel)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(6, 4, 6, 6)
    lay.setSpacing(3)
    lay.addWidget(said(title, bold=True))
    for p in parts:
        lay.addWidget(p)
    return frame


class PlanDialog(QDialog):
    """"Before writing": what would be saved, as the mock-up's tree, and the three buttons. Nothing
    is written by opening it."""

    def __init__(self, parent, lines, sql):
        super().__init__(parent)
        self.setWindowTitle("Before writing")
        self.sql = sql
        lay = QVBoxLayout(self)
        lay.addWidget(said("Writing the traps makes and changes these:", bold=True))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["What", "Where"])
        for head, where, items in lines:
            top = QTreeWidgetItem(self.tree, [head, where])
            for text, note in items:
                QTreeWidgetItem(top, [text, note])
        self.tree.expandAll()
        self.tree.setColumnWidth(0, 420)
        self.tree.resizeColumnToContents(1)          # "Where" whole: it was cut at 520 pixels
        self.tree.setMinimumSize(min(420 + self.tree.columnWidth(1) + 30, 1000), 260)
        lay.addWidget(self.tree, 1)
        self.write_button = QPushButton("Write these")
        self.sql_button = QPushButton("Show SQL")
        self.cancel_button = QPushButton("Cancel")
        lay.addLayout(button_row(self.write_button, self.sql_button, self.cancel_button))
        self.write_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        self.sql_button.clicked.connect(self.show_sql)
        self.shown_sql = None

    def show_sql(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("SQL: nothing is written by looking")
        v = QVBoxLayout(dlg)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(self.sql)
        text.setMinimumSize(560, 360)
        v.addWidget(text)
        self.shown_sql = dlg
        dlg.exec()


class TrapsPage(QWidget):
    changed = Signal()                  # the traps stood, their checks or their plan may have changed

    def __init__(self, view):
        super().__init__()
        self.view = view
        self.pins = []                  # [trapmeta.Pin] of the landblock shown
        self.kept = {}                  # landblock -> its pins, while another is shown
        self.lb = None                  # the landblock `pins` belong to
        self.picked = None              # the index of the trap picked, None: the next one's settings
        self.spec = TR.Spec(kind=TR.HALL)
        self.draft_spec = self.spec     # the settings the next click stands
        self.spells, self.spells_why = {}, NO_DAT
        self.example = None             # (label, how it was found) of what the settings began from
        self.armed = False
        self._loading = False
        self._between_touched = False
        self.problems = []              # the lines of the box: [(Problem or text, pin index)]
        self.found = []                 # the same, as (sign, the trap's name, what, pin index or None)
        self.ask_plan = self._ask_plan  # the tests replace it: (lines, sql) -> whether to write
        self.last_plan = None
        self.written = []               # the paths the last write made
        self._legend_key = (False, False)

        lay = QVBoxLayout(self)
        lay.addWidget(said(TITLE, bold=True))
        # 1. the kind
        lay.addWidget(said("1. Choose a kind"))
        self.kind_box = narrow(QComboBox(), 12)
        for k in TM.KIND_ORDER:
            self.kind_box.addItem(TR.KINDS[k], k)
        lay.addWidget(row("Kind", self.kind_box))
        self.kind_line = said("")
        lay.addWidget(self.kind_line)
        # 2. start from one
        lay.addWidget(said("2. Start from one"))
        self.source_group = QButtonGroup(self)
        src = QWidget()
        sflow = Flow(src)
        self.sources = []
        for i, text in enumerate(TM.SOURCES):
            r = QRadioButton(text)
            r.setChecked(i == 0)
            self.source_group.addButton(r, i)
            self.sources.append(r)
            sflow.addWidget(r)
        lay.addWidget(src)
        self.start_list = QListWidget()
        self.start_list.setWordWrap(True)
        self.start_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.start_list.setMinimumWidth(40)
        self.start_list.setMaximumHeight(130)
        lay.addWidget(self.start_list)
        self.start_line = said("")
        lay.addWidget(self.start_line)
        # 3. stand it
        lay.addWidget(said("3. Click the map where it stands, then drag to turn it: it fires along its facing."))
        self.stand_button = QPushButton(STAND)
        self.stand_button.setCheckable(True)
        self.facing = spin(0.0, 0.0, 359.9, 15.0, 1, "°")
        self.facing_row = row("Facing", self.facing, "drag on the map to turn it")
        lay.addWidget(self.stand_button)
        lay.addWidget(self.facing_row)
        self.next_line = said("", bold=True)
        lay.addWidget(self.next_line)
        # the traps stood
        lay.addWidget(said("Traps on this landblock", bold=True))
        self.pin_list = QListWidget()
        self.pin_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pin_list.setMinimumWidth(40)
        self.pin_list.setMaximumHeight(100)
        lay.addWidget(self.pin_list)
        self.remove_button = QPushButton("Remove it")
        self.remove_button.setToolTip("Take the trap picked off the map. Nothing is written or deleted.")
        lay.addWidget(row(self.remove_button))
        # the tuning
        self.name = QLineEdit()
        self.name.setPlaceholderText("a name: its signals and weenies are made from it")
        self.name.setMinimumWidth(40)
        self.tune_head = said("The trap", bold=True)
        lay.addWidget(self.tune_head)
        lay.addWidget(row("Name", self.name))
        self.spell_group = self._build_spell()
        self.shots = self._build_shots()
        self.hot = self._build_hot()
        self.plate = self._build_plate()
        self.switch = self._build_switch()
        for w in (self.spell_group, self.shots, self.hot, self.plate, self.switch):
            lay.addWidget(w)
        self.comes_to = said("", bold=True)
        lay.addWidget(self.comes_to)
        # on and off
        lay.addWidget(self._build_onoff())
        # warnings
        self.checks_head = said("Checks: traps", bold=True)
        self.checks_line = said("Each trap is checked whenever it changes; a click on a line picks it on the map.")
        lay.addWidget(self.checks_head)
        lay.addWidget(self.checks_line)
        self.warn_list = QListWidget()
        self.warn_list.setWordWrap(True)
        self.warn_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.warn_list.setMinimumWidth(40)
        self.warn_list.setMinimumHeight(70)
        self.warn_list.setMaximumHeight(160)
        lay.addWidget(self.warn_list)
        self.signs_line = said(f"{TR.NEVER} can never fire    {TR.ASDRAWN} fires, but not as drawn")
        lay.addWidget(self.signs_line)
        self.write_button = QPushButton(WRITE)
        self.write_button.setToolTip(WRITE_TIP)
        lay.addWidget(self.write_button)
        self.write_line = said("")
        lay.addWidget(self.write_line)
        lay.addStretch(1)

        self.kind_box.currentIndexChanged.connect(self._kind_chosen)
        for r in self.sources:
            r.toggled.connect(lambda on, *_a: on and self._fill_start())
        self.start_list.currentRowChanged.connect(self._start_chosen)
        self.stand_button.toggled.connect(self._stand_toggled)
        self.facing.valueChanged.connect(self._edited)
        self.name.textEdited.connect(self._edited)
        self.pin_list.currentRowChanged.connect(self._list_picked)
        self.remove_button.clicked.connect(lambda *_a: self.remove())
        self.warn_list.itemClicked.connect(self._warning_clicked)
        self.write_button.clicked.connect(lambda *_a: self.write())
        self.view.map.trap_stood.connect(self._stood)
        self.view.map.trap_picked.connect(self.pick)
        self._load_form(self.spec)
        self._fill_start()
        self._refresh()

    def checks_elsewhere(self):
        """A landblock tab's Traps heading: the checks are the bottom dock's Problems, so the
        box of them here is not shown (`found` still holds them)."""
        for w in (self.checks_head, self.checks_line, self.warn_list, self.signs_line):
            w.hide()

    # ---- the tuning, one group a kind ---------------------------------------------------
    def _build_shots(self):
        self.count = ispin(3, 2, 30)
        self.spacing = spin(3.0, 0.5, 60.0, 0.5, 1, " m")
        self.delay = spin(1.0, 0.0, 600.0, 0.5, 2, " s")
        self.between = spin(1.0, 0.0, 3600.0, 0.5, 2, " s")
        self.start = spin(1.0, 0.0, 600.0, 0.5, 2, " s")
        self.count_row = row("How many in the chain", self.count)
        self.spacing_row = row("Apart", self.spacing)
        self.shots_facing = said("It fires along its facing: set it above, or drag on the map.")
        w = box("Shots",
                self.count_row, self.spacing_row,
                row("Delay between shots", self.delay),
                row("Between rounds", self.between),
                row("Starts after", self.start),
                self.shots_facing)
        for s in (self.count, self.spacing, self.delay, self.start):
            s.valueChanged.connect(self._edited)
        self.between.valueChanged.connect(self._between_edited)
        return w

    def _build_spell(self):
        self.spell_box = narrow(QComboBox(), 14)
        self.spell_line = said("")
        self.spell_box.currentIndexChanged.connect(self._edited)
        return box("Spell", row("Spell", self.spell_box), self.spell_line)

    def _build_hot(self):
        self.damage = ispin(10, 0, 100000)
        self.variance = spin(0.5, 0.0, 1.0, 0.1, 2)
        self.harm = narrow(QComboBox(), 12)
        for label, name in PT.DAMAGE_TYPES:
            self.harm.addItem(label, name)
        self.cycle = spin(2.0, 0.1, 600.0, 0.5, 1, " s")
        self.cycle_less = spin(0.0, 0.0, 600.0, 0.1, 1, " s")
        self.is_hot = QCheckBox("Is hot")
        self.is_hot.setChecked(True)
        self.monsters = QCheckBox("Hurts monsters too")
        self.hot_says = QLineEdit()
        self.hot_says.setMinimumWidth(40)
        w = box("Hotspot",
                row("Hurts by", self.damage, "give or take", self.variance),
                row("Kind of harm", self.harm),
                row("Every", self.cycle, "less up to", self.cycle_less),
                said("At least 1 s: the server lifts a shorter cycle to 1 s."),
                row(self.is_hot, self.monsters),
                row("Says", self.hot_says))
        for s in (self.damage, self.variance, self.cycle, self.cycle_less):
            s.valueChanged.connect(self._edited)
        self.harm.currentIndexChanged.connect(self._edited)
        self.is_hot.toggled.connect(self._edited)
        self.monsters.toggled.connect(self._edited)
        self.hot_says.textEdited.connect(self._edited)
        return w

    def _build_plate(self):
        self.response = narrow(QComboBox(), 12)
        for r, label in PLATE_RESPONSES:
            self.response.addItem(label, r)
        self.plate_say = QLineEdit()
        self.plate_say.setMinimumWidth(40)
        self.plate_lock = spin(10.0, 0.0, 3600.0, 1.0, 1, " s")
        self.plate_locked = QLineEdit()
        self.plate_locked.setMinimumWidth(40)
        self.plate_link = said("A plate that turns something on is made with no link: set its ActivationTarget on its "
                               "weenie tab afterwards.")
        w = box("Pressure plate",
                row("Does", self.response),
                row("Says", self.plate_say),
                row("Locked for", self.plate_lock, "after it fires"),
                row("Says when locked", self.plate_locked),
                self.plate_link)
        self.response.currentIndexChanged.connect(self._edited)
        self.plate_lock.valueChanged.connect(self._edited)
        self.plate_say.textEdited.connect(self._edited)
        self.plate_locked.textEdited.connect(self._edited)
        return w

    def _build_switch(self):
        self.switch_reset = spin(30.0, 0.0, 3600.0, 1.0, 1, " s")
        w = box("Switch", row("Resets after", self.switch_reset))
        self.switch_reset.valueChanged.connect(self._edited)
        return w

    def _build_onoff(self):
        self.on_buttons = QButtonGroup(self)
        self.on_radios = {}
        rows = []
        self.sight = ispin(25, 1, 500, " m")
        self.beat = spin(TR.BEAT, 0.1, 60.0, 0.5, 1, " s")
        for kind, text in ON_CHOICES:
            r = QRadioButton(text)
            self.on_buttons.addButton(r)
            self.on_radios[kind] = r
            if kind == TR.ON_PLAYER:
                rows.append(row(r, "within", self.sight, "looks every", self.beat))
            else:
                rows.append(row(r))
        self.on_radios[TR.ON_PLAYER].setChecked(True)
        self.on_line = said("The player check: an invisible watcher that sees a player within that distance and "
                            "starts the trap; a trap that is already running ignores it, so it never starts twice.")
        self.off_check = QCheckBox("No players near")
        self.beats = ispin(2, 1, TPL.TIMER_MAX - 1)
        self.off_line = said("")
        self.beat_line = said("")
        self.signals_on, self.signals_off = QLineEdit(), QLineEdit()
        for e in (self.signals_on, self.signals_off):
            e.setReadOnly(True)
            e.setMinimumWidth(40)
        w = box("Turned on by", *rows, self.on_line,
                said("Turned off by", bold=True),
                row(self.off_check, "for", self.beats, "heartbeats"),
                self.beat_line,
                self.off_line,
                row("Signals", self.signals_on, self.signals_off))
        for r in self.on_radios.values():
            r.toggled.connect(self._edited)
        self.sight.valueChanged.connect(self._edited)
        self.off_check.toggled.connect(self._edited)
        self.beats.valueChanged.connect(self._edited)
        self.beat.valueChanged.connect(self._edited)
        return w

    # ---- what the view gives -----------------------------------------------------------
    def outline(self, level=None):
        plan = self.view.plan
        if plan is None:
            return []
        return [o[:4] for o in plan.outline if level is None or o[4] == level]

    def set_spells(self, table, why=""):
        """The portal dat's spell table, or why there is none (the worker's answer)."""
        self.spells, self.spells_why = dict(table or {}), why
        self._fill_spells()
        self._refresh()

    def _fill_spells(self):
        want = TR.is_projectile(self.spec)
        have = TR.offered(self.spells) if want else sorted(self.spells.values(), key=lambda s: (s.name.lower(), s.spell_id))
        self._loading = True
        self.spell_box.clear()
        for s in have:
            self.spell_box.addItem(f"{s.name} ({s.spell_id})", s.spell_id)
        self.spell_box.setEnabled(bool(have))
        if self.spec.spell and self.spell_box.findData(self.spec.spell) < 0 and self.spec.spell:
            self.spell_box.addItem(f"Spell {self.spec.spell}", self.spec.spell)
        i = self.spell_box.findData(self.spec.spell)
        self.spell_box.setCurrentIndex(i if i >= 0 else -1)
        self._loading = False
        if not self.spells:
            self.spell_line.setText(self.spells_why or NO_DAT)
        elif want:
            self.spell_line.setText(f"{len(have)} spells a hidden caster can cast: projectiles that need no target.")
        else:
            self.spell_line.setText(f"{len(have)} spells: it casts on whoever uses it.")

    # ---- reading and writing the form --------------------------------------------------
    def _kind_chosen(self, _i):
        if self._loading:
            return
        kind = self.kind_box.currentData()
        self.spec.kind = kind
        self.example = None                      # what it was started from was for the other kind
        if kind == TR.HOTSPOT and self.spec.hotspot is None:
            self.spec.hotspot = PT.NewHotSpot()
        if self.picked is not None and not self.spec.name:
            self.spec.name = self._fresh_name(kind)
        self._load_form(self.spec)
        self._fill_start()
        self._refresh()

    def _load_form(self, spec):
        """The controls take the spec's values, without the edits coming back."""
        self._loading = True
        s = spec
        self.kind_box.setCurrentIndex(self.kind_box.findData(s.kind))
        self.name.setText(s.name)
        self.facing.setValue(s.heading % 360.0)
        self.count.setValue(int(s.count))
        self.spacing.setValue(s.spacing)
        self.delay.setValue(s.delay)
        self._between_touched = s.between is not None
        self.between.setValue(s.delay if s.between is None else s.between)
        self.start.setValue(s.start)
        hot = s.hotspot or PT.NewHotSpot()
        self.damage.setValue(int(hot.damage))
        self.variance.setValue(float(hot.variance))
        self.harm.setCurrentIndex(max(self.harm.findData(hot.damage_type), 0))
        self.cycle.setValue(float(hot.seconds))
        self.cycle_less.setValue(round(float(s.cycle_variance or 0.0) * float(hot.seconds), 1))
        self.is_hot.setChecked(bool(s.is_hot))
        self.monsters.setChecked(bool(hot.monsters))
        self.hot_says.setText(hot.message)
        self.response.setCurrentIndex(max(self.response.findData(s.response), 0))
        self.plate_say.setText(s.say)
        self.plate_lock.setValue(float(s.reset))
        self.plate_locked.setText(s.failure)
        self.switch_reset.setValue(float(s.reset))
        self.sight.setValue(int(s.sight))
        on = s.on[0] if s.on else TR.ON_PLAYER
        self.on_radios[on].setChecked(True)
        self.beats.setValue(int(s.beats))
        self.beat.setValue(float(s.beat))
        self._loading = False
        self._fill_spells()
        self._loading = True
        self._show_off(s)
        self._loading = False

    def _show_off(self, s):
        """The "No players near" box: ticked and fixed for a projectile trap (his), a choice
        for the others."""
        if TR.is_projectile(s):
            self.off_check.setChecked(True)
            self.off_check.setEnabled(False)
        else:
            self.off_check.setEnabled(True)
            self.off_check.setChecked(bool(TR.has_check(s)))

    def _read_form(self):
        s = self.spec
        s.name = self.name.text().strip()
        s.heading = round(self.facing.value() % 360.0, 1)
        s.count, s.spacing = int(self.count.value()), float(self.spacing.value())
        s.delay, s.start = float(self.delay.value()), float(self.start.value())
        s.between = float(self.between.value()) if self._between_touched else None
        sid = self.spell_box.currentData()
        s.spell = int(sid) if sid else (s.spell if self.spell_box.count() and not self.spell_box.isEnabled() else 0)
        if s.kind == TR.HOTSPOT or s.hotspot is not None:
            hot = s.hotspot or PT.NewHotSpot()
            hot.damage, hot.variance = int(self.damage.value()), float(self.variance.value())
            hot.damage_type = self.harm.currentData() or hot.damage_type
            hot.seconds = float(self.cycle.value())
            hot.monsters, hot.message = self.monsters.isChecked(), self.hot_says.text()
            s.hotspot = hot
            s.is_hot = self.is_hot.isChecked()
            s.cycle_variance = min(1.0, round(self.cycle_less.value() / max(hot.seconds, 0.1), 4))
        s.response = self.response.currentData() or TR.R_SPELL
        s.say, s.failure = self.plate_say.text(), self.plate_locked.text()
        s.reset = float(self.plate_lock.value() if s.kind == TR.PLATE else self.switch_reset.value())
        for kind, r in self.on_radios.items():
            if r.isChecked():
                s.on = (kind,)
        s.sight, s.beats = float(self.sight.value()), int(self.beats.value())
        s.beat = float(self.beat.value())
        if TR.is_projectile(s):
            s.check = None
        else:
            s.check = True if self.off_check.isChecked() else None
        return s

    def _between_edited(self, _v):
        if not self._loading:
            self._between_touched = True
        self._edited()

    def _edited(self, *_a):
        if self._loading:
            return
        if not self._between_touched:
            self._loading = True
            self.between.setValue(self.delay.value())
            self._loading = False
        self._read_form()
        self._refresh()

    # ---- starting from one -------------------------------------------------------------
    def _kind(self):
        return self.spec.kind

    def _fill_start(self):
        """Step 2's list: what to start from, for the kind and the source chosen."""
        kind, which = self._kind(), self.source_group.checkedId()
        self.start_list.blockSignals(True)
        self.start_list.clear()
        none = QListWidgetItem(NOTHING)
        none.setData(Qt.UserRole, None)
        self.start_list.addItem(none)
        note = ""
        if which == TM.BASE_OWN:
            for k, wcid, label in TM.EXAMPLES:
                if k == kind:
                    it = QListWidgetItem(label)
                    it.setData(Qt.UserRole, ("base", wcid))
                    it.setToolTip(f"Base ACE's {self._base_name(wcid)} ({wcid}): its settings fill in the tuning below.")
                    self.start_list.addItem(it)
        else:
            wtype = TM.WEENIE_TYPES.get(kind)
            if wtype is None:
                note = "A hall's or four directions' hidden casters are made by the trap itself: nothing here fits."
            else:
                for found, where in self._library(which):
                    if found.type == wtype:
                        it = QListWidgetItem(f"{found.name or found.class_name} ({found.wcid})")
                        it.setData(Qt.UserRole, ("file", found.path))
                        it.setToolTip(f"{where}: {found.path}")
                        self.start_list.addItem(it)
                if self.start_list.count() == 1:
                    note = "None of this kind there yet." if which == TM.PROJECT else \
                        "No template of this kind yet: \"Save as template\" on a weenie's tab adds one."
        self.start_list.setCurrentRow(0)
        self.start_list.blockSignals(False)
        self.start_line.setText(note or (f"Started from: {self.example}." if self.example else ""))

    def _library(self, which):
        P = self.view.projects
        if P is None:
            return []
        try:
            if which == TM.TEMPLATE:
                return [(i.found, "A template") for i in P.template_items()]
            project = P.current_project()
            if project is None:
                return []
            return [(i.found, project.name) for i in P.survey.listed(project.name)]
        except (OSError, AttributeError):
            return []

    def _base_name(self, wcid):
        try:
            w = sqlread.parse(baselib.open().text("weenies", wcid) or "")
            return w.name or str(wcid)
        except Exception:                        # a library missing or an entry that does not read
            return str(wcid)

    def _start_chosen(self, row_):
        item = self.start_list.item(row_) if row_ >= 0 else None
        got = item.data(Qt.UserRole) if item is not None else None
        if got is None:
            self.example = None
            self.start_line.setText("")
            return
        try:
            if got[0] == "base":
                text = baselib.open().text("weenies", got[1])
                w = sqlread.parse(text or "")
            else:
                w = sqlread.parse_file(got[1])
        except Exception as err:                 # a library or a file that does not read: said, never guessed
            self.start_line.setText(f"It could not be read: {err}")
            return
        self.spec, took = TM.seed(self.spec, w)
        if self.picked is not None:
            self.pins[self.picked].spec = self.spec
        self.example = item.text()
        self.start_line.setText(f"Started from: {item.text()}. " + (
            "Took " + ", ".join(took) + "." if took else "It had nothing to take for this kind."))
        self._load_form(self.spec)
        self._refresh()

    # ---- standing a trap ---------------------------------------------------------------
    def let_go(self):
        """The Place tool, Move or Rotate went down: the next click is not ours."""
        if self.armed:
            self.armed = False
            self.view.map.trap_stand = False
            self.stand_button.blockSignals(True)
            self.stand_button.setChecked(False)
            self.stand_button.setText(STAND)
            self.stand_button.blockSignals(False)
            self._refresh_next()

    def _stand_toggled(self, on):
        if not on:
            self.let_go()
            return
        why = self.view.why_not_placed()
        if why:
            self.view.say(why)
            self.stand_button.blockSignals(True)
            self.stand_button.setChecked(False)
            self.stand_button.blockSignals(False)
            return
        self.view.set_tool(SELECT)     # only one thing waits for a click
        self.armed = True
        self.view.map.trap_stand = True
        self.stand_button.setText(STANDING)
        self._refresh_next()

    def _fresh_name(self, kind):
        taken = set(TM.names_taken(self.pins))
        n = 1
        while True:
            name = f"{NAMES[kind]} {n}"
            if TR.stem(TR.Spec(name=name)) not in taken:
                return name
            n += 1

    def _stood(self, x, y, heading):
        """A click on the map while a trap waits: stand it there, facing where it was dragged."""
        if not self.armed:
            return
        v = self.view
        b = v.building
        if b is None or b.mode != INSTANCES:
            v.say("Traps are stood on the landblock itself: turn Lock off, or press \"Back to the landblock\", over "
                  "the map")
            return
        level = v.current_level()
        z, cell = v.spot(x, y, level)
        if z is None or cell is None:
            v.say("There is no floor there to stand a trap on" + ("" if level is None else " on this level"))
            return
        spec = copy.deepcopy(self.spec)
        if heading is not None:
            spec.heading = heading
        spec.name = self._fresh_name(spec.kind) if not spec.name or spec.name in TM.names_taken(self.pins) \
            or TR.stem(spec) in TM.names_taken(self.pins) else spec.name
        pin = TM.Pin(spec, x, y, z, cell, level)
        self.pins.append(pin)
        self.armed = False
        v.map.trap_stand = False
        self.stand_button.blockSignals(True)
        self.stand_button.setChecked(False)
        self.stand_button.setText(STAND)
        self.stand_button.blockSignals(False)
        self.pick(len(self.pins) - 1)
        v.say(f"Stood \"{spec.name}\" at {x:.1f}, {y:.1f}, facing {compass(spec.heading)} ({spec.heading:g}°). "
              "Nothing is written until Write the traps…")

    # ---- the traps stood ---------------------------------------------------------------
    def pick(self, i):
        if i is None or not 0 <= i < len(self.pins):
            self.picked = None
            self.spec = self.draft_spec
        else:
            self.picked = i
            self.spec = self.pins[i].spec
        self._load_form(self.spec)
        self._fill_start()
        self._refresh()
        view = self.view
        if view.pages.currentWidget() is not self:
            view.pages.setCurrentWidget(self)

    def _list_picked(self, row_):
        if self._loading or row_ == (self.picked if self.picked is not None else -1):
            return
        self.pick(row_ if row_ >= 0 else None)

    def remove(self):
        if self.picked is None:
            self.view.say("Pick a trap first: click it on the map or in the list")
            return
        gone = self.pins.pop(self.picked)
        self.view.say(f"Took \"{gone.spec.name}\" off the map. Nothing was written.")
        self.pick(None)

    def _warning_clicked(self, item):
        i = item.data(Qt.UserRole)
        if i is not None and i >= 0:
            self.pick(i)

    # ---- the landblock, the lines, the map ---------------------------------------------
    def landblock_changed(self):
        lb = self.view.landblock
        if lb == self.lb:
            return
        self.kept[self.lb] = self.pins
        self.lb, self.pins = lb, self.kept.pop(lb, [])
        self.picked = None
        self.spec = self.draft_spec
        self._load_form(self.spec)

    def refresh(self, legend=True):
        """The view's call after a landblock, a plan or a level changes."""
        self.landblock_changed()
        self._refresh(legend)

    def _geometry_fix(self):
        for pin in self.pins:
            if TR.is_projectile(pin.spec):
                pin.spec.reach = TM.reach_of(pin, self.outline(pin.level))

    def _refresh(self, legend=True):
        self._geometry_fix()
        spec = self.spec
        self.kind_line.setText(TM.KIND_LINES[spec.kind])
        proj, plain = TR.is_projectile(spec), not TR.is_projectile(spec)
        self.count_row.setVisible(spec.kind == TR.HALL)
        self.spacing_row.setVisible(spec.kind == TR.HALL)
        self.hot.setVisible(spec.kind == TR.HOTSPOT)
        self.plate.setVisible(spec.kind == TR.PLATE)
        self.switch.setVisible(spec.kind == TR.SWITCH)
        self.facing_row.setVisible(proj)
        self.plate_say.parentWidget().setVisible(spec.kind == TR.PLATE and spec.response == TR.R_EMOTE)
        self.plate_link.setVisible(spec.kind == TR.PLATE and spec.response == TR.R_GENERATE)
        # one spell box for every kind that casts: a plate's only while it casts
        self.spell_group.setVisible(proj or spec.kind == TR.SWITCH or (spec.kind == TR.PLATE and spec.response == TR.R_SPELL))
        self.shots.setVisible(proj)
        self.tune_head.setText(f"The trap: {TR.KINDS[spec.kind].lower()}")
        self.comes_to.setText(TM.sentence(spec, self.spells))
        on, stop = TM.signals_of(spec)
        self.signals_on.setText(on if spec.name else "")
        self.signals_off.setText(stop if spec.name else "")
        runs = TR.runs(spec)
        self.off_line.setText(
            "Always on: a projectile trap's player check turns it off, whatever turned it on, because shots "
            "load the server most." if proj else
            ("Off by default: it acts only on whoever uses it. Tick to have the player check turn it off." if not runs
             else "The player check sends the stop signal three times, a second apart."))
        for w in (self.sight,):
            w.setEnabled(TR.ON_PLAYER in spec.on)
        self.beats.setEnabled(TR.has_check(spec))
        self.beat.setEnabled(TR.has_check(spec))
        self.beat_line.setText(TM.off_words(spec))
        self._fill_pin_list()
        self._push_map()
        self._fill_warnings()
        self._refresh_next()
        self.write_button.setEnabled(bool(self.pins))
        key = (any(TR.is_projectile(p.spec) for p in self.pins), bool(self.pins))
        if legend and key != self._legend_key:       # the Legend's rows follow what is stood
            self._legend_key = key
            self.view._fill_legend()
        self.updateGeometry()
        self.changed.emit()

    def _fill_pin_list(self):
        self.pin_list.blockSignals(True)
        self.pin_list.clear()
        for pin in self.pins:
            it = QListWidgetItem(f"{pin.spec.name or '(no name)'}: {TR.KINDS[pin.spec.kind].lower()}")
            it.setToolTip(f"at {pin.x:.1f}, {pin.y:.1f}")
            self.pin_list.addItem(it)
        if self.picked is not None and self.picked < self.pin_list.count():
            self.pin_list.setCurrentRow(self.picked)
        self.pin_list.blockSignals(False)
        self.remove_button.setEnabled(self.picked is not None)

    def _push_map(self):
        crossed = self._room_crosses()
        self.view.map.trap_pins = [pin_item(p, self.outline(p.level), i == self.picked, self.spells,
                                             cross=i in crossed) for i, p in enumerate(self.pins)]
        self.view.map.update()

    def _room_crosses(self):
        return {i for i, _t, _p in self._room_problems()}

    def _room_problems(self):
        """[(pin index, text, position)] (`trapmeta.room_problems`) with this view's `spot`."""
        v = self.view
        return TM.room_problems(self.pins, v.spot, v.plan is not None)

    def _fill_warnings(self):
        found = []
        spells = self.spells or None
        taken = {}
        for i, pin in enumerate(self.pins):
            for p in TR.problems(pin.spec, spells, TM.geometry_of(pin)):
                found.append((p.sign, pin.spec.name or "(no name)", p.text, i))
            taken.setdefault(TR.stem(pin.spec), []).append(i)
        for stem, idx in taken.items():
            if stem and len(idx) > 1:
                found.append((TR.ASDRAWN, "", f"{len(idx)} traps are named \"{stem}\": their signals are the same, "
                              f"so they would start and stop together.", idx[0]))
        for i, text, _pos in self._room_problems():
            found.append((TR.ASDRAWN, "", text, i))
        found.sort(key=lambda t: t[0] != TR.NEVER)
        if self.picked is None and not self.pins:
            found = [(p.sign, "", p.text, None) for p in TR.problems(self.spec, spells)]
        self.found = found
        lines = [(f"{sign} {name + ': ' if name else ''}{text}", sign, i) for sign, name, text, i in found]
        self.problems = lines
        self.warn_list.clear()
        for text, sign, i in lines:
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, i)
            it.setForeground(QBrush(QColor(*TM.NEVER_COLOUR) if sign == TR.NEVER else QColor(*TM.ASDRAWN_COLOUR)))
            self.warn_list.addItem(it)
        if not lines:
            self.warn_list.addItem(QListWidgetItem("Nothing to warn of."))
            self.warn_list.item(0).setData(Qt.UserRole, None)

    def _refresh_next(self):
        spec = self.spec
        what = TR.KINDS[spec.kind].lower()
        src = f", started from {self.example}" if self.example else ""
        face = f", facing {compass(spec.heading)}" if TR.is_projectile(spec) else ""
        if self.armed:
            self.next_line.setText(f"Next click: stands the trap ({what}){src} here{face}; drag to turn it.")
        else:
            self.next_line.setText(f"Next click: picks things as usual. Press \"{STAND}\" to stand one ({what}){src}.")

    # ---- what is saved -----------------------------------------------------------------
    def _draft(self):
        """A throwaway draft over the current project, or (None, what is missing)."""
        v = self.view
        gate = stubs.current_gate(v.projects)
        if not gate.ok:
            return None, gate.message
        name = gate.ready[0]
        project = v.projects.registry.get(name)
        d = D.Draft(M.Encounter(folders=[]), projectfolders.root_of(project), v._lookups_for_writer(), v.projects, None, name,
                    by_kind=project)
        return d, ""

    def _plan(self):
        """(the draft, [Made], [Plan], why not): every trap built in one draft, nothing written."""
        d, why = self._draft()
        if d is None:
            return None, [], [], why
        spells = self.spells or None
        mades = []
        for pin in self.pins:
            try:
                mades.append(TR.build(d, pin.spec, spells, TM.geometry_of(pin)))
            except ValueError as err:
                return None, [], [], f"\"{pin.spec.name or 'A trap'}\" cannot be written: {err}"
        return d, mades, [TR.plan_of(d, m) for m in mades], ""

    def plan_lines(self, d, mades):
        """The "Before writing" tree: [(head, where, [(text, note)])]."""
        v = self.view
        project = v.projects.current_project() if v.projects is not None else None
        pname = project.name if project else "the project"
        weenies, insts, rows, links = [], [], [], []
        for pin, m in zip(self.pins, mades):
            for ch in d.changes():
                if ch.wcid in TR.made_wcids(m):
                    weenies.append((f"{ch.wcid} {os.path.basename(ch.path)}", "new file" if not ch.exists else
                                    "a file of that name is already there: you are asked"))
            for it in m.instances:
                insts.append((f"{it.wcid} {it.name}  ({pin.x + it.offset[0]:.1f}, {pin.y + it.offset[1]:.1f})",
                              it.note or "added"))
            for r in m.rows:
                rows.append((f"{r.owner}: makes {r.wcid} ({r.role}) at +{r.x:g}, +{r.y:g}, facing {r.heading:g}", "added"))
            for ln in m.links:
                links.append((f"{ln.holder} -> {ln.target}", ln.note))
        lb = f"{self.view.landblock:04X}" if self.view.landblock is not None else "the landblock"
        seen, uniq = set(), []
        for t in weenies:
            if t not in seen:
                seen.add(t)
                uniq.append(t)
        return [("New weenies", f"{pname} ▸ Weenies", uniq),
                ("Landblock instances", f"{pname} ▸ Landblocks ▸ {lb}.sql", insts),
                ("Generator rows", "in the new weenies", rows),
                ("Links", f"in {lb}.sql", links or [("none: the pieces talk by signal", "")])]

    def _sql_text(self, d):
        return "\n\n".join(f"-- {os.path.basename(c.path)}\n{c.sql}" for c in d.changes())

    def _ask_plan(self, lines, sql):
        dlg = PlanDialog(self, lines, sql)
        return dlg.exec() == QDialog.Accepted

    def plan_now(self):
        """The plan as "Before writing" would show it, nothing written and nothing asked: (lines,
        why not) - the bottom dock's Files to write on a landblock tab."""
        if not self.pins:
            return [], ""
        d, mades, _plans, why = self._plan()
        if d is None:
            return None, why
        return self.plan_lines(d, mades), ""

    def write(self):
        """"Write the traps…": the plan is shown first, then every question is
        asked before anything is written - each trap weenie whose file is already there, then
        the landblock's own Save and the questions it raises - and then everything is written,
        or nothing. A No anywhere writes nothing and puts the landblock back as it was; a write
        the disk refuses part-way is said file by file, what was written and what was not."""
        v = self.view
        if not self.pins:
            v.say("No trap is stood on the map: stand one first")
            return False
        b = v.building
        if b is None or b.mode != INSTANCES:
            v.say("Traps are written with the landblock itself: turn Lock off, or press \"Back to the landblock\", "
                  "over the map")
            return False
        d, mades, plans, why = self._plan()
        if d is None:
            self.write_line.setText(why)
            v.say(why)
            return False
        lines = self.plan_lines(d, mades)
        self.last_plan = (lines, plans)
        if not self.ask_plan(lines, self._sql_text(d)):
            v.say("Nothing was written")
            return False
        if not v._base_in_hand() or not v._guids_known():
            return False
        held = b.hold()             # every step below is taken back if a question is refused
        # the instances go into the landblock being built, which names their GUIDs; the links
        # are bound to them, so the weenies' SQL is final before any question about it
        for pin, m in zip(self.pins, mades):
            guids = {}
            for it in m.instances:
                x, y = round(pin.x + it.offset[0], 6), round(pin.y + it.offset[1], 6)
                z, cell = v.spot(x, y, pin.level)
                if z is None or cell is None:
                    z, cell = pin.z, pin.cell
                k = b.add(it.wcid, cell, (x, y, round(z, 6)), TR._rotation(it.heading))
                guids[it.role] = b.items[k].value("guid")
            TR.bind_guids(d, m, guids)
        b.name_step(f"placed {counted(len(self.pins), 'trap')}", None, None)
        changes = d.changes()
        # 1. the trap weenies' files: one already there is replaced only after a yes
        for c in changes:
            if os.path.exists(c.path) and not v.ask_yes(NOT_REPLACED.format(path=c.path)):
                return self._refused(b, held, f"{os.path.basename(c.path)} is already there and was not replaced")
        # 2. the landblock's own Save, every question of it, nothing written yet
        asked = v.save_asked()
        if asked is None:
            return self._refused(b, held, f"the landblock's Save stopped ({v.said})")
        # 3. everything written: the weenies, then the landblock's file
        written, failed = [], None
        for c in changes:
            try:
                os.makedirs(os.path.dirname(c.path), exist_ok=True)
                safewrite.write_text(c.path, c.sql, "utf-8", "\n")
            except OSError as err:
                failed = (c.path, err.strerror or str(err))
                break
            written.append(c.path)
        if written:
            emotefiles.sync_files(written)       # each weenie's EmoteScript copy (core/emotefiles.py)
            if v.projects is not None and hasattr(v.projects, "wrote"):
                for path in written:
                    v.projects.wrote(path)
        self.written = written
        lb_name = os.path.basename(asked[2])
        if failed is not None:
            path, why = failed
            rest = [os.path.basename(c.path) for c in changes if c.path not in written and c.path != path]
            b.back_to(held)
            v._edited()
            said = (f"Write the traps… stopped part-way: {os.path.basename(path)} could not be written ({why}). "
                    + self._written_words(written) + " Not written: " + ", ".join([os.path.basename(path)] + rest)
                    + f" and the landblock's file {lb_name}. The traps are still on the map.")
            return self._said(said)
        if not v.save_write(asked):
            b2 = v.building
            if b2 is not None and b2 is b:
                b.back_to(held)
                v._edited()
            said = (self._written_words(written) + f" Not written: the landblock's file {lb_name} ({v.said}). "
                    "The traps are still on the map.")
            return self._said(said)
        v._ask_names()
        said = (f"Wrote {counted(len(written), 'trap weenie file')} into the project and the landblock's file "
                f"{lb_name}" + (asked[4] or ""))
        self.pins, self.picked = [], None
        self.spec = self.draft_spec
        v.tell_saved(said)
        self.write_line.setText(said + ".")
        self._load_form(self.spec)
        self._refresh()
        return True

    @staticmethod
    def _written_words(written):
        if not written:
            return "Nothing was written."
        return f"Written: {', '.join(os.path.basename(p) for p in written)}."

    def _refused(self, b, held, why):
        """A question refused: the landblock as it was before Write the traps…, nothing written."""
        b.back_to(held)
        self.view._edited()
        return self._said(REFUSED.format(why=why))

    def _said(self, text):
        self.write_line.setText(text)
        self.view.tell_saved(text)
        self._refresh()
        return False
