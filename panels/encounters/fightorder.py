"""The Scripted fight tab's "In order" view: the fight in the order it happens (piece 3 of the scripted fight
rebuild).

**It writes nothing** but through the when list (item 3). It is a second way of looking at the tab's own draft and tree: the steps are worked out
by `core/encounter/fightsteps.py` from the records the builder keeps (`Draft.made_by`, `links.load_made`), the
tree and the model's signals, every time the tab's page changes (`refresh`, from `fighttab.builder_changed`).
Today's boxes are the other page of the same stack, one click away ("As boxes", `fighttab.py`); nothing here
holds a state of the fight of its own. A change it offers is today's own, by the same code path as on the boxes:
"Open weenie" is the box's Edit, "How many…" the box's double click (a spawn row's counts) and "Fill in…" the
flag under a box ("Still to fill in"), each with that box picked on the canvas first. Where today's builder has
no way to change a fact (when a wave comes, the boss's when), the fact is shown and nothing to edit is drawn.

Laid out as widgets, not drawn on the canvas, so the words read at 1400x900 without zooming. Top to bottom:

1. **The top line**: the fight's name; "Where", the landblock it stands in or "not set", with "Change…" (one step of
   the draft, `fightstarts.set_where`) and "Place in the Landblock editor…" (the boxes' bar's own); "Starts" and what
   starts it; "Ends" and what ends it; "Signals" and how
   many; "Events" and their names; "Credit", the quest stamped and on whom (piece 7). A part with nothing to say is
   left out.
2. **"What happens, in order"**: a card a step, left to right, wrapping when narrow, "›" between; a placeholder
   says so on its card; one card is picked (the first, on opening). Under the strip, "Added by hand:" and a
   button a part no step accounts for, each opening "As boxes" with that box picked.
3. **The picked step**: its creatures or item by name and WCID, "Open weenie", and when it comes in plain words;
   on a wave's or the boss's placeholder "Choose…", the form's own creature chooser: the creature picked takes its
   place and keeps what the fight wrote on it, one step of the draft;
   for a wave's or the boss's creature the project owns, "What it does, and when" (piece 4, `fightwhen.py`:
   the one part of this view that changes the draft, each change a step of it, as a box's buttons are);
   beside it three small cards: "What runs this step" (its generators and controllers, folded to one line, with
   "Show them": "As boxes" with the first of them picked), "Its signals" (heard from which step, sent to which)
   and "Still to do here" (its placeholders and "Needs" flags in their own words; left out when there is none).
   Piece 5 (`fightoutcomes.py`, `core/encounter/fightchance.py`): a creature's "one of these, by chance" controller and
   generators are counted in its step's "What runs this step" (`_account`), and what they and the boss's own rows
   bring is accounted for, so none is "added by hand" while it reads; the boss's list ends with "Creatures that keep
   coming while it lives".
   Piece 6 (`fightresets.py`, `core/encounter/fightends.py`): the step "Resets" of a fight made with it shows its three
   rows, each change one step of the draft (`change_resets`); the creatures' controllers of such a fight hang under its
   event generator (`fightends.holder_of`), which `chance_ctx` and `chance_of` give piece 5.
   Piece 7 (`fightwayon.py`, `core/encounter/fightcredit.py`): the step "Ends" of a fight made with piece 6 or later
   shows "the way on" and "credit", each change one step of the draft (`change_then`), Choose… and New… the same
   weenie list and question as the form's.
   The way in (`fightgate.py`, `core/encounter/fightgate.py`): the step "Starts" of a fight made with piece 6 or later
   shows its line and its row, each change one step of the draft (`change_gate`); the top line's "Way in" names it.
   The Hot Spot row (`core/encounter/fighthotspots.py`): a change of "Resets" runs through `fighthotspots.then`, so a
   pattern's stopper hears the ends the rows now have; the stoppers are counted in "Resets" (`_account`).
4. **One line at the foot**: what Save will write, in the page's own words ("Files the draft would write (N)").

the words; "Show them" picks the first of the step's generators (the canvas
picks one box at a time); the holder and the coordinator are the waves' steps' (said "shared by every wave");
"Place in the Landblock editor…" here only beside Where on the top line (its own stays on the boxes' bar); the other
"+ …" buttons of the drawing are not drawn. "+ wave" and "Take out wave N" are, under the strip, and a wave's and a
group's seconds on its picked step (`fightwaverows.py`, `core/encounter/fightwaves.py`), each change one step of the
draft. "+ a step that goes on to one of two" is under the strip too (`fighteitherform.py`,
`core/encounter/fighteither.py`): the window, each way's creature asked after it, one step of the draft; its step's card
lists both ways, with "Take this step out".
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from core import baseace
from core.encounter import copies as cp
from core.encounter import fightchance as FC
from core.encounter import fightchoose as FCH
from core.encounter import fightcount as FCT
from core.encounter import fightcredit as FCR
from core.encounter import fighteither as FEI
from core.encounter import fightends as FE
from core.encounter import fightgate as FGATE
from core.encounter import fightgroups as FG
from core.encounter import fightparts as FP
from core.encounter import fighthotspots as HS
from core.encounter import fightstarts as FSTART
from core.encounter import fightsteps as FST
from core.encounter import fightwaves as FWV
from core.encounter import fightwhens as FW
from core.encounter import model as EM
from core.encounter import links as lk
from core.encounter import needs as NE
from core.encounter import waves as W
from core.roomy import Flow, scrolling

from . import fighteitherform as FEF
from . import popups
from .fightresets import ResetRows
from .fightwaverows import WaveBar, group_seconds, wave_seconds
from .fightgate import GateRows
from .fightwayon import WayOnRows
from .fightwhen import WhenList, WhenState, read_weenie
from .questform import Card, Dim, _small

HEADING = "What happens, in order"
STARTS, ENDS, SIGNALS, EVENTS, CREDIT = "Starts", "Ends", "Signals", "Events", "Credit"
WAY_IN = "Way in"
WHERE, WHERE_CHANGE, WHERE_TIP = "Where", "Change\u2026", "The landblock the whole fight stands in (a step of the draft)"
PLACE, PLACE_TIP = "Place in the Landblock editor\u2026", "As on the boxes' bar: it asks to write the files first"
BY_HAND = "Added by hand:"
BY_HAND_TIP = "Not part of any step here: shows the boxes with it picked"
PLACEHOLDER_TAG = "placeholder"
OPEN_WEENIE, OPEN_TIP = "Open weenie", "Open it as a weenie tab (the box's own Edit)"
CHOOSE, CHOOSE_TIP = "Choose\u2026", ("Pick the creature that takes this placeholder's place: it keeps what the fight wrote "
                                     "on the placeholder (a Base ACE creature is copied into the project)")
HOW_MANY, HOW_MANY_TIP = "How many\u2026", "How many its spawn row makes at a time, at most, and how often (as on the box)"
FILL_IN, FILL_TIP = "Fill in\u2026", "What its block still needs (the flag under its box)"
RUNS_HEAD = "What runs this step"
SIGNALS_HEAD = "Its signals"
TODO_HEAD = "Still to do here"
SHOW_THEM, SHOW_TIP = "Show them", "Shows the boxes with the first of them picked"
NOTHING_RUNS = "Nothing of its own: the steps around it do the work."
ADD_WAVE_TITLE = "+ wave: its creature"
NO_WAVE = "No wave was added."
HEARS, SENDS = "Hears", "Sends"
NO_SIGNALS = "It hears and sends no signal of its own."
SHARED = " (shared by every wave)"
COMES = "comes {when}"
PLACEHOLDER_SAYS = "{name} is a placeholder still to make: {row}"
FOOT_NONE = "Save writes nothing yet: the draft holds no change."
FOOT = "{files}: listed in Files to write; nothing is written until Save."
KIND_GEN, KIND_CTRL = "generator", "controller"
TAG_STYLE = "QLabel { background: #ffe9a8; color: #5a4300; border-radius: 6px; padding: 0px 5px; }"


class StepCard(Card):
    """A step of the strip: a card that is picked by a click."""
    clicked = Signal()

    def __init__(self, step, parent=None):
        super().__init__("stepCard", 6, parent)
        self.step = step
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setMinimumWidth(140)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.title = QLabel(step.title, self)
        f = QFont(self.title.font())
        f.setBold(True)
        self.title.setFont(f)
        top.addWidget(self.title)
        self.tag = _small(QLabel(PLACEHOLDER_TAG, self)) if step.placeholders else None
        if self.tag is not None:
            self.tag.setStyleSheet(TAG_STYLE)
            top.addWidget(self.tag)
        top.addStretch(1)
        lay.addLayout(top)
        self.head = QLabel(step.head, self)         # one line each: a card is as wide as its words
        lay.addWidget(self.head)
        self.when = _small(Dim(step.when, self, self.raised)) if step.when else None
        if self.when is not None:
            lay.addWidget(self.when)
        self.setToolTip(f"{step.title}: {step.head}" + (f", {step.when}" if step.when else ""))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)

    def set_picked(self, on):
        if self.is_picked != on:
            self.is_picked = on
            self.restyle()


def _bold(text, parent=None):
    lab = QLabel(text, parent)
    f = QFont(lab.font())
    f.setBold(True)
    lab.setFont(f)
    return lab


def _clear(lay):
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w is not None:
            w.hide()
            w.deleteLater()
        elif it.layout() is not None:
            _clear(it.layout())


class FightOrder(QWidget):
    """The view. `tab` is the Scripted fight tab: its builder, its encounter and its records are read, never
    written."""

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.fight = None
        self.picked = 0
        self.cards = []
        self.by_hand_buttons = []
        self.actions = {}               # words -> the button of the picked step's row (tests and the PNGs)
        self.when_state = WhenState()   # the when lists' open when, whens with no row yet, row being added
        self.when_lists = []            # [WhenList] of the picked step (piece 4, `fightwhen.py`)
        page = QWidget()
        self.body = QVBoxLayout(page)
        self.body.setContentsMargins(12, 10, 12, 10)
        self.body.setSpacing(10)
        top = QWidget(page)
        self.top = Flow(top, gap=14)
        self.body.addWidget(top)
        self.heading = _bold(HEADING, page)
        self.body.addWidget(self.heading)
        strip = QWidget(page)
        self.strip = Flow(strip, gap=6)
        self.body.addWidget(strip)
        self.wave_bar = WaveBar(page)               # "+ wave" under the strip (`fightwaverows.py`)
        self.wave_bar.add.connect(self.add_wave)
        self.wave_bar.take_out.connect(self.take_out_wave)
        self.body.addWidget(self.wave_bar)
        self.either_bar = FEF.EitherBar(page)       # "+ a step that goes on to one of two" (`fighteitherform.py`)
        self.either_bar.add.connect(self.add_either)
        self.body.addWidget(self.either_bar)
        hand = QWidget(page)
        self.hand = Flow(hand, gap=6)
        self.hand_row = hand
        self.body.addWidget(hand)
        below = QWidget(page)
        self.below = QHBoxLayout(below)
        self.below.setContentsMargins(0, 0, 0, 0)
        self.below.setSpacing(12)
        self.body.addWidget(below)
        self.detail = Card("stepDetail", 6, below)
        self.detail.setMinimumWidth(320)
        self.detail.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.detail_lay = QVBoxLayout(self.detail)
        self.detail_lay.setContentsMargins(10, 8, 10, 10)
        self.detail_lay.setSpacing(6)
        self.below.addWidget(self.detail, 1, Qt.AlignTop)
        side = QWidget(below)
        side.setMinimumWidth(260)
        side.setMaximumWidth(420)
        self.side_lay = QVBoxLayout(side)
        self.side_lay.setContentsMargins(0, 0, 0, 0)
        self.side_lay.setSpacing(10)
        self.below.addWidget(side, 0, Qt.AlignTop)
        self.runs_card = self._small_card(RUNS_HEAD, side)
        self.signals_card = self._small_card(SIGNALS_HEAD, side)
        self.todo_card = self._small_card(TODO_HEAD, side)
        for c in (self.runs_card, self.signals_card, self.todo_card):
            self.side_lay.addWidget(c)
        self.side_lay.addStretch(1)
        self.foot = Dim("", page, lambda: page.palette().window().color())
        self.foot.setWordWrap(True)
        self.body.addWidget(self.foot)
        self.body.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolling(page))

    def _small_card(self, title, parent):
        card = Card("stepSmall", 6, parent)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)
        lay.addWidget(_bold(title, card))
        card.inner = QVBoxLayout()
        card.inner.setSpacing(3)
        lay.addLayout(card.inner)
        return card

    # ---- what the tab gives ------------------------------------------------------------
    def _names(self):
        return lambda w: self.tab.name_of(w)

    def work_out(self):
        """The fight's steps as the tab stands now, or None (`fightsteps.work_out`)."""
        b = self.tab.builder
        enc = self.tab.enc
        if enc is None or b.root is None or b.tree is None:
            return None
        fight = FST.work_out(enc, b.root, self.tab.made_records(), self._names(), b.placeholder_wcids(enc))
        if fight is not None:
            self._account(fight)
        return fight

    # ---- piece 5: one of these by chance, and what keeps coming (`fightchance.py`) ----------------
    def _account(self, fight):
        """A creature's controller and generators counted in its step's "What runs this step", and what they and the
        boss's own rows bring accounted for: none of them is "added by hand" while it reads (`fightsteps.account`)."""
        for s in fight.steps:
            for w in self.own_creatures(s):
                ch = self.chance_of(w)
                if ch is not None:
                    brought = [r.wcid for o in ch.outcomes for r in o.rows if r.kind == FC.MORE and r.wcid is not None]
                    FST.account(fight, s, (), [ch.controller] + list(ch.gens), brought)
                if s.kind == FST.BOSS:
                    FST.account(fight, s, (), (), [k.wcid for k in FC.keeps(self.weenie_of(w))])
            if s.kind == FST.RESETS:                 # a Hot Spot's stopper runs at the end (`fighthotspots.py`)
                FST.account(fight, s, (), sorted(HS.stoppers(self.tab.made_records(), self.tab.builder.root).values()))
        return fight

    def chance_of(self, wcid):
        """The creature's "one of these, by chance" as its controller reads, or None (`fightchance.read`)."""
        b = self.tab.builder
        if b.root is None:
            return None
        made = self.tab.made_records()
        return FC.read(self.weenie_of, made, wcid, FE.holder_of(made, b.root))[0]

    def chance_ctx(self, wcid, boss=True):
        """What the fight gives the writing: its name, holder, reset signal and the creature's name (`fightchance.Ctx`)."""
        root = self.tab.builder.root
        made = self.tab.made_records()
        rec = made.get(root) or {}
        name = (rec.get("values") or {}).get("name") or self.tab.name_of(root) or str(root)
        # this fight's own arrival (a generator under its holder), never another fight's in the same project
        p = self.tab.enc.part(root) if self.tab.enc is not None else None
        under = {x.wcid for x in (p.spawns if p is not None else ()) if x.wcid is not None}
        reset = next(((r.get("values") or {}).get("off_signal") for w, r in made.items() if isinstance(r, dict)
                      and w in under and r.get("template") == "arrival" and (r.get("values") or {}).get("off_signal")), "")
        # piece 6: a fight made with it hangs its controllers and generators under its event generator
        return FC.Ctx(name, FE.holder_of(made, root), reset or f"{FC.camel(name)}Reset", self.tab.name_of(wcid) or str(wcid),
                      boss)

    def counted(self):
        """The creatures a wave counts: every wave step's creatures."""
        fight = self.fight if self.fight is not None else self.work_out()
        return {w for s in (fight.steps if fight else ()) if s.kind == FST.WAVE for w, _n in s.subjects}

    def refresh(self):
        """Work the steps out again and show them, the same step picked where it still is."""
        was = self.fight.steps[self.picked].title if self.fight is not None and self.fight.steps else None
        self.fight = self.work_out()
        if self.fight is None:
            return False
        titles = [s.title for s in self.fight.steps]
        self.picked = titles.index(was) if was in titles else min(self.picked, len(titles) - 1)
        self._fill_top()
        self._fill_strip()
        self._fill_waves_bar()
        self.either_bar.show_for(self.tab.made_records(), self.tab.builder.root, self.tab.builder.read_only())
        self._fill_hand()
        self._fill_picked()
        self._fill_foot()
        return True

    def pick(self, i):
        """Pick a step of the strip (0-based)."""
        if self.fight is None or not 0 <= i < len(self.fight.steps):
            return False
        self.picked = i
        for k, c in enumerate(self.cards):
            c.set_picked(k == i)
        self._fill_picked()
        return True

    # ---- the parts ---------------------------------------------------------------------
    def _fill_top(self):
        f = self.fight
        _clear(self.top)
        self.top_words = []

        def part(label, value):
            if not value:
                return
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(5)
            h.addWidget(Dim(label, w, lambda: w.palette().window().color()))
            v = QLabel(value, w)
            h.addWidget(v)
            self.top.addWidget(w)
            self.top_words.append((label, value))
        name = _bold(f.name)
        f2 = QFont(name.font())
        if f2.pointSizeF() > 0:
            f2.setPointSizeF(f2.pointSizeF() * 1.15)
        name.setFont(f2)
        self.top.addWidget(name)
        self.top_words.append(("", f.name))
        self._fill_where(f)
        part(WAY_IN, f.way_in)
        part(STARTS, f.starts)
        part(ENDS, f.ends)
        part(SIGNALS, str(len(f.signals)) if f.signals else "")
        part(EVENTS, ", ".join(f.events))
        part(CREDIT, f.credit)

    def _fill_where(self, f):
        """Where: the landblock (`fightstarts.where_of`), "Change…" (a step of the draft) and Place."""
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(5)
        h.addWidget(Dim(WHERE, w, lambda: w.palette().window().color()))
        words = FSTART.landblock_label(f.where)
        h.addWidget(QLabel(words, w))
        change = QPushButton(WHERE_CHANGE, w)
        change.setToolTip(WHERE_TIP)
        change.clicked.connect(lambda _c=False: self.change_where())
        change.setEnabled(not self.tab.read_only)
        h.addWidget(change)
        place = QPushButton(PLACE, w)
        place.setToolTip(PLACE_TIP)
        place.clicked.connect(lambda _c=False: self.tab.builder.place.send())
        place.setEnabled(self.tab.builder.place.button.isEnabled())
        h.addWidget(place)
        self.where_buttons = (change, place)
        self.top.addWidget(w)
        self.top_words.append((WHERE, words))

    def change_where(self):
        """"Change…" beside Where: the landblock asked (the form's window), kept as one step of the draft."""
        form_ask = getattr(self.tab, "ask_landblock", None)
        lb = form_ask() if form_ask is not None else None
        if lb is None:
            return None
        b = self.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        return b._edit(FSTART.set_where, b.root, int(lb))

    def _fill_strip(self):
        _clear(self.strip)
        self.cards = []
        for i, s in enumerate(self.fight.steps):
            c = StepCard(s)
            c.clicked.connect(lambda i=i: self.pick(i))
            c.set_picked(i == self.picked)
            self.cards.append(c)
            if not i:
                self.strip.addWidget(c)
                continue
            pair = QWidget()                        # the chevron goes to the next line with its step
            h = QHBoxLayout(pair)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            h.addWidget(QLabel("\u203a"), 0, Qt.AlignVCenter)
            h.addWidget(c)
            self.strip.addWidget(pair)

    def _fill_hand(self):
        _clear(self.hand)
        self.by_hand_buttons = []
        rows = self.fight.by_hand
        self.hand_row.setVisible(bool(rows))
        if not rows:
            return
        self.hand.addWidget(QLabel(BY_HAND))
        for w in rows:
            b = QPushButton(f"{self.tab.name_of(w) or w} \u00b7 {w}")
            b.setToolTip(BY_HAND_TIP)
            b.clicked.connect(lambda _=False, w=w: self.tab.show_boxes(w))
            self.by_hand_buttons.append(b)
            self.hand.addWidget(b)

    def _button(self, row, words, tip, slot, parent):
        b = QPushButton(words, parent)
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: slot())
        row.addWidget(b)
        self.actions.setdefault(words, []).append(b)
        return b

    def _fill_picked(self):
        s = self.fight.steps[self.picked]
        _clear(self.detail_lay)
        self.actions = {}
        self.group_seconds = []
        self.detail_title = _bold(s.title, self.detail)
        self.detail_lay.addWidget(self.detail_title)
        d = self.tab.builder.draft
        flags = NE.by_wcid(d) if d is not None else {}
        for w, n in s.subjects:
            line = QWidget(self.detail)
            row = Flow(line, gap=6)
            row.addWidget(QLabel(f"{self.tab.name_of(w) or w} \u00b7 {w} \u00d7{n}", line))
            grp = self._group_of(s, w)
            if grp is not None:                       # a wave's further group, its seconds changeable (`fightwaves.py`)
                j, after = grp
                sec = group_seconds(FG.letter(j), FG.letter(j - 1), after, line)
                sec.setEnabled(not self.tab.builder.read_only())
                sec.changed.connect(lambda v, k=s.wave, j=j: self.change_after(k, j, v))
                row.addWidget(sec)
                self.group_seconds.append(sec)
            elif w in s.group_of:                     # a wave's further group (piece 10, `fightgroups.py`)
                row.addWidget(_small(QLabel(s.group_of[w], line)))
            if w in s.placeholders:
                tag = _small(QLabel(PLACEHOLDER_TAG, line))
                tag.setStyleSheet(TAG_STYLE)
                row.addWidget(tag)
            parent, srow = s.row_of.get(w, (None, None))
            self._button(row, OPEN_WEENIE, OPEN_TIP, lambda w=w, p=parent, r=srow: self.tab.order_act("edit", w, p, r),
                         line)
            if parent is not None:
                self._button(row, HOW_MANY, HOW_MANY_TIP,
                             lambda w=w, p=parent, r=srow: self.tab.order_act("counts", w, p, r), line)
            if parent is not None and w in s.placeholders and s.kind in (FST.WAVE, FST.BOSS):
                ch = self._button(row, CHOOSE, CHOOSE_TIP,
                                  lambda s=s, w=w, p=parent, r=srow: self.choose_creature(s, w, p, r), line)
                ch.setEnabled(not self.tab.builder.read_only())
            self.detail_lay.addWidget(line)
        for w in s.runs:
            if w in flags and w not in s.shared:
                line = QWidget(self.detail)
                row = Flow(line, gap=6)
                row.addWidget(QLabel(f"{self.tab.name_of(w) or w} \u00b7 {w}", line))
                self._button(row, FILL_IN, FILL_TIP, lambda w=w: self.tab.order_act("flag", w, None, None), line)
                self.detail_lay.addWidget(line)
        if not s.subjects and s.kind == FST.START:
            self.detail_lay.addWidget(QLabel(s.head, self.detail))
        if s.gate:                                    # the way in's line (`fightgate.head_words`)
            gl = QLabel(s.gate, self.detail)
            gl.setWordWrap(True)
            self.detail_lay.addWidget(gl)
        self.wave_seconds = None
        if s.kind == FST.WAVE and s.delay is not None:   # its own seconds, changeable (`fightwaves.py`)
            sec = wave_seconds(s.wave, s.delay, self.detail)
            sec.setEnabled(not self.tab.builder.read_only())
            sec.changed.connect(lambda v, k=s.wave: self.change_delay(k, v))
            self.wave_seconds = sec
            self.when_label = sec.before
            self.detail_lay.addWidget(sec)
        elif s.when:
            when = QLabel(COMES.format(when=s.when) if s.kind in (FST.WAVE, FST.BOSS) else s.when, self.detail)
            when.setWordWrap(True)
            self.detail_lay.addWidget(when)
            self.when_label = when
        self._fill_either(s)
        self._fill_whens(s)
        self._fill_resets(s)
        self._fill_way(s)
        self._fill_gate(s)
        self._fill_runs(s)
        self._fill_signals(s)
        self._fill_todo(s, flags)

    # ---- each wave's seconds, "+ wave" and "Take out wave N" (`fightwaverows.py`, `core/encounter/fightwaves.py`) --
    def _group_of(self, s, w):
        """(j, seconds after the group before) of a creature that a further group of this wave makes, or None."""
        parent = s.row_of.get(w, (None, None))[0]
        return next(((j, after) for j, g, after in s.groups if g == parent), None)

    def _fill_waves_bar(self):
        made = self.tab.made_records()
        root = self.tab.builder.root
        n = int(((made.get(root) or {}).get("values") or {}).get("waves") or 0)
        self.wave_bar.show_for(made, root, n, self.tab.builder.read_only())

    def _ready(self):
        b = self.tab.builder
        if b.read_only():
            b.refuse()
            return None
        if b.draft is None and not b._open_draft():
            return None
        return b

    def change_delay(self, k, seconds):
        """Wave `k`'s own seconds: one step of the draft (`fightwaves.set_delay`)."""
        b = self._ready()
        return b._edit(FWV.set_delay, b.root, k, seconds) if b is not None else None

    def change_after(self, k, j, seconds):
        """Wave `k`'s group `j`: its seconds after the group before, one step of the draft (`fightwaves.set_after`)."""
        b = self._ready()
        return b._edit(FWV.set_after, b.root, k, j, seconds) if b is not None else None

    def ask_creature(self):
        """The weenie list for the new wave's creature, with How many: ("wcid", wcid, n) / ("placeholder", name, n),
        or None. A test answers."""
        b = self.tab.builder
        return b.ask_weenie("creature", ADD_WAVE_TITLE, b.canvas.anchor())

    def add_wave(self):
        """"+ wave": the creature asked first, then the new last wave and its creature as one step of the draft (a
        Base ACE creature copied, as the form copies a wave's)."""
        b = self.tab.builder
        why = FWV.why_not(self.tab.made_records(), b.root)
        if why:
            return self.tab.say(why)
        picked = self.ask_creature()
        if picked is None:
            return self.tab.say(NO_WAVE)
        b = self._ready()
        if b is None:
            return None
        root, d = b.root, b.draft
        token = ("+ wave", len(d._undo))
        if b._edit(FWV.add_wave, root, group=token) is None:
            return None
        rec = d.made_by.get(root) or {}
        k = int((rec.get("values") or {}).get("waves") or 0)
        gen = W.wave_of(d.made_by, rec.get("group", root), k)
        step = lk.STEPS["creature"]
        asked = b.ask_menu
        b.ask_menu = lambda items, pos: cp.COPY if any(it.key == cp.COPY for it in items) else None
        try:
            values = b.step_values(step, None, gen, b.canvas.anchor(), picked)
        finally:
            b.ask_menu = asked
        said = b.apply_step(step, gen, values, group=token) if values is not None else None
        if said is None:
            b.undo()                                  # the wave goes with its creature
            return self.tab.say(NO_WAVE)
        return said

    # ---- Choose… on a wave's or the boss's placeholder ----
    def ask_choose(self, title):
        """The form's own creature chooser (`fightform`, `popups.run_picker` with no "How many"): ("wcid", wcid, 1) /
        ("placeholder", name, 1), or None. A test answers."""
        b = self.tab.builder
        return popups.run_picker(b, self.tab.enc, "creature", title, b.canvas.anchor(), counted=False, **b._lists())

    def choose_creature(self, s, old, parent, row):
        """Choose… on placeholder `old`, made by row `row` of `parent`: the creature picked takes its place, keeping
        the fight's emotes, as one step of the draft (`fightchoose.choose`)."""
        title = "The boss" if s.kind == FST.BOSS else f"Wave {s.wave}: its creature"
        got = self.ask_choose(title)
        if got is None:
            return self.tab.say("Nothing was chosen.")
        b = self._ready()
        if b is None:
            return None
        p = self.tab
        what, value = got[0], got[1]
        wcid, path, name = None, None, ""
        if what == FCH.STUB:
            how, name = FCH.STUB, str(value)
        else:
            wcid = int(value)
            base = getattr(p, "baseace", None)
            folders = base.sources(baseace.WEENIES) if base is not None else []
            if cp.is_stock(b.draft, p.enc, wcid, p.stock, b.project_folders()):
                how, path = FCH.COPY, cp.source(p.enc, wcid, folders)
                if path is None:
                    return p.say(cp.missing_said(wcid, folders))
            elif FP.used_by(p.enc, wcid, b.project_folders()):
                how, path = FCH.PROJECT, cp.source(p.enc, wcid, [])
                if path is None:
                    return p.say(f"{p.enc.label(wcid)}: no file of it is read, so no copy can be made.")
            else:
                how = FCH.OWN
        return b._edit(FCH.choose, parent, row, old, how, wcid, path, name)

    def take_out_wave(self):
        """"Take out wave N": the last wave taken back, one step of the draft (`fightwaves.take_out_wave`)."""
        b = self._ready()
        return b._edit(FWV.take_out_wave, b.root) if b is not None else None

    # ---- a step that goes on to one of two (`fighteitherform.py`, `core/encounter/fighteither.py`) ---------------
    def _fill_either(self, s):
        self.either_lines = []
        if s.kind != FST.EITHER:
            return
        for words in s.ways:
            line = QLabel(words, self.detail)
            line.setWordWrap(True)
            self.either_lines.append(line)
            self.detail_lay.addWidget(line)
        row = QWidget(self.detail)
        flow = Flow(row, gap=6)
        b = self._button(flow, FEI.TAKE_OUT, FEI.TAKE_OUT, lambda c=s.controller: self.take_out_either(c), row)
        b.setEnabled(not self.tab.builder.read_only())
        self.detail_lay.addWidget(row)

    def ask_either(self):
        """The window's answers (`fighteitherform.ask`), or None. A test answers."""
        enc, root = self.tab.enc, self.tab.builder.root
        made = self.tab.made_records()
        signals = self._signals_worded(FEI.FSG.picks(enc, root, "signal")[0])
        counts = [(w, v.get("name", str(w))) for w, v in FCT.counts(made, root)]
        return FEF.ask(self, signals, counts)

    def _signals_worded(self, signals):
        """`signals` [(name, words)] with the step's own words added where the fight knows them: a signal that
        one wave's (or the boss's) own creatures hear, and nothing else does, is that step's "when wave 2 is dead"
        (its second line without the seconds; friction 11); any other stays as it is."""
        out, steps = [], (self.fight.steps if self.fight is not None else [])
        for name, words in signals:
            sig = next((v for v in self.tab.enc.signals.values() if v.name == name), None)
            own = ""
            if sig is not None and sig.hearers:
                for st in steps:
                    mine = st.wcids - set(st.shared)
                    if st.kind in (FST.WAVE, FST.BOSS) and st.when.startswith("when ") \
                            and all(u.wcid in mine for u in sig.hearers):
                        own = st.when.split(", after")[0]
                        break
            out.append((name, words, own) if own else (name, words))
        return out

    def ask_way_creature(self, k):
        """The weenie list for way `k`'s creature, with How many, or None. A test answers."""
        b = self.tab.builder
        return b.ask_weenie_plain("creature", FEF.CREATURE_TITLE.format(k=k), b.canvas.anchor())

    def add_either(self):
        """"+ a step that goes on to one of two": the window, each "a creature comes" way's creature, then the step
        and the creatures as one step of the draft (a Base ACE creature copied, as "+ wave" copies its own)."""
        b = self.tab.builder
        why = FEI.why_not(self.tab.made_records(), b.root)
        if why:
            return self.tab.say(why)
        e = self.ask_either()
        if e is None:
            return self.tab.say(FEF.NO_STEP)
        bad = FEI.problems(e, taken=FEI.taken_of(self.tab.made_records(), b.root))
        if bad:
            return self.tab.say(next(iter(bad.values())))
        picks = {}
        for k, way in (("A", e.a), ("B", e.b)):
            if way.kind == FEI.CREATURE:
                picks[k] = self.ask_way_creature(k)
                if picks[k] is None:
                    return self.tab.say(FEF.NO_STEP)
        b = self._ready()
        if b is None:
            return None
        root, d = b.root, b.draft
        token = ("+ either", len(d._undo))
        said = b._edit(FEI.build, root, e, group=token)
        if said is None:
            return None
        ctl = max(w for w, _v in FEI.steps_of(d.made_by, root))
        gens = FEI.gens_of(d.made_by, ctl)
        step = lk.STEPS["creature"]
        for k, picked in picks.items():
            asked = b.ask_menu
            b.ask_menu = lambda items, pos: cp.COPY if any(it.key == cp.COPY for it in items) else None
            try:
                values = b.step_values(step, None, gens[k], b.canvas.anchor(), picked)
            finally:
                b.ask_menu = asked
            got = b.apply_step(step, gens[k], values, group=token) if values is not None else None
            if got is None:
                b.undo()                              # the step goes with its creatures
                return self.tab.say(FEF.NO_STEP)
            said += got
            if (e.a if k == "A" else e.b).ends:
                got = b._edit(FEI.ends_on, root, ctl, k, group=token)
                if got is None:
                    b.undo()
                    return self.tab.say(FEF.NO_STEP)
                said += got
        return said

    def take_out_either(self, controller):
        """"Take this step out": one step of the draft (`fighteither.take_out`)."""
        b = self._ready()
        return b._edit(FEI.take_out, b.root, controller) if b is not None else None

    # ---- piece 4: what a creature does, and when (`fightwhen.py`) ------------------------
    def weenie_of(self, wcid):
        """The creature as the draft has it, else its file (`fightwhen.read_weenie`)."""
        return read_weenie(self.tab.builder.draft, self.tab.enc, wcid)

    def machinery(self):
        """The wave reports no list shows (`fightwhens.machinery`), and each creature's send to its controller."""
        out = set(FW.machinery(self.tab.made_records()))
        root = self.tab.builder.root
        made = self.tab.made_records()
        for w, r in made.items():
            if isinstance(r, dict) and r.get("template") == FC.KEY and r.get("role") == FC.CONTROLLER:
                c = (r.get("values") or {}).get("creature")
                ch = FC.read(self.weenie_of, made, c, FE.holder_of(made, root))[0] if root is not None else None
                if ch is not None:
                    out.add((FC.TAUNT, EM.signal_key(ch.signal)))
        return frozenset(out)

    def own_creatures(self, s):
        """The step's creatures that are the project's own and readable: a wave's or the boss's."""
        if s.kind not in (FST.WAVE, FST.BOSS, FST.EITHER):
            return []
        out = []
        for w, _n in s.subjects:
            wee = self.weenie_of(w)
            if wee is not None and wee.type in EM.CREATURE_TYPES and w not in out:
                out.append(w)
        return out

    def _fill_whens(self, s):
        self.when_lists = []
        mine = self.own_creatures(s)
        for w in mine:
            lst = WhenList(self, w, named=len(mine) > 1, parent=self.detail, boss=s.kind == FST.BOSS)
            self.when_lists.append(lst)
            self.detail_lay.addWidget(lst)

    # ---- piece 6: how it ends and resets (`fightresets.py`, `core/encounter/fightends.py`) -----------
    def _fill_resets(self, s):
        self.reset_rows = None
        if s.kind != FST.RESETS:
            return
        root = self.tab.builder.root
        made = self.tab.made_records()
        e = FE.read(made, root)
        if e is None:
            return
        rows = ResetRows(live=False, parent=self.detail)
        rows.set_ends(e, FE.what_of(made, root), FE.names(self.fight.name)["event"])
        rows.setEnabled(not self.tab.builder.read_only())
        rows.changed.connect(lambda ends, root=root: self.change_resets(root, ends))
        self.reset_rows = rows
        self.detail_lay.addWidget(rows)

    def change_resets(self, root, ends):
        """A row of "Resets" changed: one step of the draft (`fightends.put`), the box's own way of editing."""
        b = self.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        return b._edit(HS.then, root, FE.put, root, ends)     # a Hot Spot's stopper follows the rows

    # ---- piece 7: the way on and credit (`fightwayon.py`, `core/encounter/fightcredit.py`) ----------------
    def boss_wcid(self):
        s = next((x for x in (self.fight.steps if self.fight else ()) if x.kind == FST.BOSS), None)
        return s.subjects[0][0] if s is not None and s.subjects else None

    def _fill_way(self, s):
        self.way_rows = None
        if s.kind != FST.END:
            return
        root = self.tab.builder.root
        made = self.tab.made_records()
        t = FCR.read(made, root)
        if t is None:
            return
        rows = WayOnRows(live=False, parent=self.detail)
        w = FCR.kept(made, root).get("wcid") if t.way else None
        words = f"{self.tab.name_of(w) or w} \u00b7 {w}" if w is not None else None
        ender = FE.parts(made, root).get(FE.ENDER)
        name = ((made.get(ender) or {}).get("values") or {}).get("name") or self.fight.name
        rows.set_then(t, FE.boss_of(made, root), name, words)
        rows.set_quests(self.project_quests())
        rows.setEnabled(not self.tab.builder.read_only())
        rows.changed.connect(lambda then, root=root: self.change_then(root, then))
        rows.choose_asked.connect(lambda root=root: self.pick_way(root, False))
        rows.new_asked.connect(lambda root=root: self.pick_way(root, True))
        self.way_rows = rows
        self.detail_lay.addWidget(rows)

    def project_quests(self):
        p = self.tab
        reg = getattr(p.projects, "registry", None) if getattr(p, "projects", None) is not None else None
        return FCR.project_quests(reg.find(p.project) if reg is not None and p.project else None)

    def ask_way(self, new):
        """The weenie list for an item, or the placeholder's name: (OWN, wcid) / (STUB, name), or None. A test answers."""
        b = self.tab.builder
        if new:
            name = str(self.tab.ask_text("The name the real way on will have (a placeholder stands in for it until "
                                         "then):") or "").strip()
            return (FCR.STUB, name) if name else None
        got = popups.run_picker(b, self.tab.enc, "item", "The way on", b.canvas.anchor(), counted=False, **b._lists())
        if got is None:
            return None
        return (FCR.STUB, str(got[1])) if got[0] == FCR.STUB else (FCR.OWN, int(got[1]))

    def pick_way(self, root, new):
        pick = self.ask_way(new)
        if pick is None or self.way_rows is None:
            return None
        t = self.way_rows.read()
        t.pick = pick
        return self.change_then(root, t, picked=True)

    def change_then(self, root, then, picked=False):
        """A row of the way on or credit changed: one step of the draft (`fightcredit.put`). `picked`: a new weenie."""
        b, p = self.tab.builder, self.tab
        if not picked and then == FCR.read(p.made_records(), root):
            return None                       # a field left with nothing changed is no step
        if b.draft is None and not b._open_draft():
            return None
        got = None
        if picked or (then.way and not FCR.kept(p.made_records(), root).get("wcid")):
            base = getattr(p, "baseace", None)
            folders = base.sources(baseace.WEENIES) if base is not None else []
            got, why = FCR.how_had(then, lambda w: cp.is_stock(b.draft, p.enc, w, p.stock, b.project_folders()),
                                   lambda w: cp.source(p.enc, w, folders), lambda w: cp.missing_said(w, folders))
            if why:
                p.say(why)
                return None
            if got is None and then.way:
                p.say(FCR.NEED_WAY)
                return None
        return b._edit(FCR.put, root, then, self.boss_wcid(), got)

    # ---- the way in (`fightgate.py`, `core/encounter/fightgate.py`): on "Starts" -----------------------------
    def _fill_gate(self, s):
        self.gate_rows = None
        if s.kind != FST.START:
            return
        root = self.tab.builder.root
        made = self.tab.made_records()
        g = FGATE.read(made, root)
        if g is None:                         # a fight made before piece 6: not offered
            return
        rec = FGATE.kept(made, root)
        rows = GateRows(live=False, parent=self.detail)
        w, k = rec.get("wcid") if g.on else None, rec.get("key_wcid") if g.on else None
        words = f"{self.tab.name_of(w) or w} \u00b7 {w}" if w is not None else None
        kwords = f"{self.tab.name_of(k) or k} \u00b7 {k}" if k is not None else None
        reset = None
        d = self.tab.builder.draft
        if w is not None and d is not None and d.editable(int(w)):
            from core.encounter import draft as D
            reset = D.get_prop(d.peek(int(w)), D.FLOAT, FGATE.RESET_INTERVAL) or FGATE.DOOR_RESET
        ender = FE.parts(made, root).get(FE.ENDER)
        name = ((made.get(ender) or {}).get("values") or {}).get("name") or self.fight.name
        rows.set_quests(self.project_quests())
        rows.set_gate(g, name, words, kwords, rec.get("code", ""), reset)
        rows.setEnabled(not self.tab.builder.read_only())
        rows.changed.connect(lambda gate, root=root: self.change_gate(root, gate))
        rows.choose_asked.connect(lambda what, root=root: self.pick_gate(root, what))
        self.gate_rows = rows
        self.detail_lay.addWidget(rows)

    def ask_gate(self, what):
        """The weenie list for an item: (OWN, wcid), or None (a placeholder refused). A test answers."""
        b = self.tab.builder
        got = popups.run_picker(b, self.tab.enc, "item", "The way in" if what == FGATE.GATE else "The key",
                                b.canvas.anchor(), counted=False, **b._lists())
        if got is None:
            return None
        if got[0] == FCR.STUB:
            self.tab.say("The way in needs a real portal, door or key: a placeholder cannot be one.")
            return None
        return (FGATE.OWN, int(got[1]))

    def pick_gate(self, root, what):
        pick = self.ask_gate(what)
        if pick is None or self.gate_rows is None:
            return None
        w = self.tab.name_of(pick[1]) or pick[1]
        self.gate_rows.set_pick(what, pick, f"{w} \u00b7 {pick[1]}")   # says changed: `change_gate`
        return True

    def change_gate(self, root, gate):
        """The way in changed: one step of the draft (`fightgate.put`). Unfinished (a pick missing), the line says
        what is missing and the row keeps what was typed; nothing changes until it is whole."""
        b, p = self.tab.builder, self.tab
        if gate == FGATE.read(p.made_records(), root):
            return None                       # a field left with nothing changed is no step
        bad = FGATE.problems(gate)            # refused here, before a draft is opened or a step tried
        if bad:
            p.say(bad["gate"])
            return None
        if b.draft is None and not b._open_draft():
            return None
        base = getattr(p, "baseace", None)
        folders = base.sources(baseace.WEENIES) if base is not None else []
        rec = FGATE.kept(p.made_records(), root)

        def had(pick, was):
            if pick is None or (was is not None and int(pick[1]) == int(was)):
                return None, ""               # the weenie as before: `put` keeps it
            return FGATE.how_had(pick, lambda w: cp.is_stock(b.draft, p.enc, w, p.stock, b.project_folders()),
                                 lambda w: cp.source(p.enc, w, folders), lambda w: cp.missing_said(w, folders))
        got = got_key = None
        if gate.on:
            got, why = had(gate.pick, rec.get("wcid") if rec.get("on") else None)
            if not why and gate.kind == FGATE.ITEM:
                got_key, why = had(gate.key, rec.get("key_wcid") if rec.get("on") else None)
            if why:
                p.say(why)
                return None
        return b._edit(FGATE.put, root, gate, got, got_key)

    def refresh_picked(self):
        """The picked step drawn again (a when opened or folded, a when or row begun): writes nothing."""
        if self.fight is not None:
            self._fill_picked()
        return True

    def when_problems(self):
        """[(words, wcid)] of the fight's whens that ACE will not warn of: each creature's
        (`fightwhens.problems`) and every when with no row yet."""
        fight = self.fight if self.fight is not None else self.work_out()
        if fight is None:
            return []
        out, seen, mach = [], set(), self.machinery()
        counted = {w for s in fight.steps if s.kind == FST.WAVE for w, _n in s.subjects}
        bosses = {w for s in fight.steps if s.kind == FST.BOSS for w, _n in s.subjects}
        boss = next(iter(sorted(bosses)), None)
        # the signals the fight's machinery counts or ends on: a row sending one is warned of
        keys = FW.key_signals(self.tab.made_records(), self.weenie_of(boss) if boss is not None else None)
        for s in fight.steps:
            for w in self.own_creatures(s):
                if w in seen:
                    continue
                seen.add(w)
                name = self.tab.name_of(w) or str(w)
                out += [(words, w) for words in FW.problems(self.weenie_of(w), name, mach)]
                out += [(words, w) for words in FW.sends_problems(self.weenie_of(w), name, keys, mach, w in bosses)]
                out += [(words, w) for words in FW.deletes_problems(self.weenie_of(w), name, mach, w in counted,
                                                                    w in bosses)]
                out += [(FW.EMPTY.format(name=name, head=p.head()), w) for p in self.when_state.pending.get(w, ())]
                ch = self.chance_of(w)
                nm = self._names()
                if ch is not None:
                    out += [(words, w) for words in FC.problems(ch, name, self.weenie_of(w), counted, nm)]
                    out += [(words, w) for words in FC.sends_problems(ch, name, keys)]
                if s.kind == FST.BOSS:
                    out += [(words, w) for words in FC.keep_problems(self.weenie_of(w), name, counted, nm)]
        return out

    def _kind(self, w):
        p = self.tab.enc.part(w) if self.tab.enc is not None else None
        return KIND_GEN if p is not None and p.spawns else KIND_CTRL

    def _fill_runs(self, s):
        lay = self.runs_card.inner
        _clear(lay)
        if not s.runs:
            lay.addWidget(QLabel(NOTHING_RUNS))
            self.runs_line = NOTHING_RUNS
            return
        gens = [w for w in s.runs if self._kind(w) == KIND_GEN]
        ctrls = [w for w in s.runs if w not in gens]
        parts = []
        if gens:
            parts.append(f"{len(gens)} generator{'s' if len(gens) != 1 else ''}")
        if ctrls:
            parts.append(f"{len(ctrls)} controller{'s' if len(ctrls) != 1 else ''}")
        names = ", ".join(f"{self.tab.name_of(w) or w} \u00b7 {w}" + (SHARED if w in s.shared else "") for w in s.runs)
        self.runs_line = f"\u25b8 {' and '.join(parts)}: {names}"
        lab = QLabel(self.runs_line)
        lab.setWordWrap(True)
        lab.setToolTip("\n".join(f"{self.tab.name_of(w) or w} \u00b7 {w}" for w in s.runs))
        lay.addWidget(lab)
        row = QHBoxLayout()
        b = QPushButton(SHOW_THEM)
        b.setToolTip(SHOW_TIP)
        first = (gens or s.runs)[0]
        b.clicked.connect(lambda _=False, w=first: self.tab.show_boxes(w))
        self.show_them = b
        row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

    def _fill_signals(self, s):
        lay = self.signals_card.inner
        _clear(lay)
        hears, sends = FST.signals_of(self.fight, self.tab.enc, s, self._names())
        self.signal_lines = [f"{HEARS} {n} {w}" for n, w in hears] + [f"{SENDS} {n} {w}" for n, w in sends]
        if not self.signal_lines:
            lay.addWidget(QLabel(NO_SIGNALS))
        for verb, rows in ((HEARS, hears), (SENDS, sends)):
            for n, w in rows:
                lab = QLabel(f"{verb} <b>{n}</b> {w}")
                lab.setTextFormat(Qt.RichText)
                lab.setWordWrap(True)
                lay.addWidget(lab)

    def _fill_todo(self, s, flags):
        lay = self.todo_card.inner
        _clear(lay)
        rows = []
        lst = self.tab.builder.stubs_list
        texts = {lst.item(i).data(Qt.UserRole): lst.item(i).text() for i in range(lst.count())}
        for w in s.placeholders:
            rows.append(PLACEHOLDER_SAYS.format(name=self.tab.name_of(w) or w, row=texts.get(w, w)))
        for w in sorted(s.wcids - set(s.shared)):
            if w in flags:
                rows.append(flags[w].words)
        self.todo_lines = rows
        self.todo_card.setVisible(bool(rows))
        for r in rows:
            lab = QLabel(r)
            lab.setWordWrap(True)
            lay.addWidget(lab)

    def _fill_foot(self):
        b = self.tab.builder
        n = len(b.shown) if b.draft_open() else 0
        self.foot.setText(FOOT.format(files=b.files_title.text()) if n else FOOT_NONE)
