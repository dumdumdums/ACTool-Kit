"""The "What it does, and when" list on the Scripted fight tab's "In order" view (piece 4 of the scripted fight
rebuild): under the picked step, for each creature of a wave or the boss that is the project's own.

What a when is, what ACE does with it and every line read in ACE: `core/encounter/fightwhens.py`. This module
is only the widgets, laid out as the drawing (board 2, "What it does, and when"):

* a when a row: "▸ When it dies" and its line in words when folded ("always · a room message, …"), "×" to take
  it out; a click opens it, **one open at a time**. Open: "how often" (always, or a chance in percent; a health
  band its two numbers and "[each hit in the band ▾]", whose other choice "once" makes it "Falls below [A] %" with
  what cannot be promised under it), a line when ACE would run it less often than written, and
  its rows, each "after N s", what it is and its value, "×"; "+ row" offers the kinds ACE backs on that
  occasion (a Tell only where ACE gives the emote a player, the row saying who).
* "+ when…" offers the nine occasions ("it attacks" since piece 5, with "one of these, by chance",
  `fightoutcomes.py`; "it is hit", "it is hit critically", "it hears a signal", with its signal pick, and "on its
  heartbeat" since "more occasions and rows", each saying under "how often" exactly when ACE runs it,
  `occasion_words`). "+ row" offers the eight more rows too ("it deletes itself" since K218), each with its small words beside it (`row_hint`: where
  a motion is skipped, whom a spell is cast at, what its own rows make), a spell typed by number or name. A when added has no set until its first row: it is held here
  (`WhenState.pending`), said so on its card and in Problems, and nothing is written for it.
* Piece 5: a new "When it attacks" offers a third "how often", "one of these, by chance" (`to_chance`), and a
  creature that has one shows its card (`fightoutcomes.ChanceCard`) after its whens; the boss's list ends with
  "Creatures that keep coming while it lives" (`fightoutcomes.KeepList`).
* The Hot Spot row: "+ row" offers "a Hot Spot starts or stops", a signal row of an AoE pattern's start or
  stop drawn `Hot Spot [Fire Ring ▾] [starts ▾]` (`fighthotspot.py`); every write here runs through
  `fighthotspots.then`, so the fight's stopper for a pattern follows the rows (`core/encounter/fighthotspots.py`).
* "Also has emotes this list does not show" with "Open weenie" (the box's own Edit) when the creature has sets
  the list cannot show; they are never changed.

**Every change is a step of the draft** (`Draft.apply`, through the builder's own `_edit`, so Undo and Redo take
it back and Files to write lists it), opening the draft first as any box's button does. A line typed is
applied when it is left (Enter or a click elsewhere), not at every key. The state the list keeps between
refreshes (which when is open, the whens with no row yet, the row being added) is `WhenState`, on the view.

the words; a row is added from a line under the rows ("Add"), its value
first, so no empty row is ever written; a creature's list is headed with its name when a step has several.
"""
from dataclasses import dataclass, field

from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QCompleter, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from core.encounter import fightchance as FC
from core.encounter import fighthotspots as HS
from core.encounter import fightsignals as FS
from core.encounter import fightwhens as FW
from core.encounter import links as lk
from core.encounter import templates as tm
from core.roomy import Flow, loose, narrow
from core.weenie import sqlread

from .fighthotspot import HOT, HotPick, first_signal, menu_item, spots_of
from .fightoutcomes import CHANCE_KEY, ONE_OF, ChanceCard, KeepList, first_chance
from .popups import PickLine
from .questform import Card, Dim, _small

HEAD = "What it does, and when"
HEAD_TIP = "\u00b7 a click opens one"
ADD_WHEN, ADD_WHEN_TIP = "+ when\u2026", "What it does on another occasion"
ADD_ROW, ADD_ROW_TIP = "+ row", "Another thing it does on this occasion"
REMOVE_TIP = "Take this out"
OTHERS = "Also has emotes this list does not show"
OPEN_WEENIE, OPEN_TIP = "Open weenie", "Open it as a weenie tab (the box's own Edit)"
ALWAYS, CHANCE = "always", "a chance"
FALLS = "Falls below"
ONCE_TIP = "Each hit in the band runs it every time; once runs it on the first hit only, until it is made again"
AFTER, SECONDS = "after", "s"
ADD, CANCEL = "Add", "Cancel"
NO_ROWS = "No rows yet: nothing is written for it until it has one."
TELL_TO = "Tell to {who}"
LABEL = {FW.ROOM: "Room message", FW.ALOUD: "Said aloud", FW.EFFECT: "Effect on itself", FW.START: "Starts the event",
         FW.STOP: "Stops the event", FW.SIGNAL: "Sends the signal", FW.MOTION: "Plays the motion",
         FW.SOUND: "Plays the sound", FW.SPELL: "Casts at once", FW.CAST: "Casts, with its motion",
         FW.GENERATE: "Makes its own rows again", FW.KILL: "Kills itself",
         FW.DELETE: "Deletes itself", FW.WORLD: "To the whole server"}
HEARS_LABEL, HEARS_TIP = "Hears", "The signal it hears: this fight's own first, then the project's; typing allowed"
SPELL_HINT = "The spell's number or name"
MOTION_DEFAULT, SOUND_DEFAULT = "Twitch1", "Wound1"
_SPELL_MODEL = {}               # one list of "<id> <name>" for every spell box, made once (`spell_model`)


def spell_model(names):
    """The completer's list of every spell, "<id> <name>", from the index's `spell_names`; made once."""
    key = id(names)
    if key not in _SPELL_MODEL:
        _SPELL_MODEL.clear()
        _SPELL_MODEL[key] = QStringListModel([f"{k} {v}" for k, v in sorted((names or {}).items())])
    return _SPELL_MODEL[key]
EFFECT_DEFAULT = next(p.default for p in tm.BY_KEY["hear_effect"].params if p.key == "script")


def fresh_name(lst, kind):
    """A new name of the fight's own for a new row of `lst` (a WhenList), "signal" or "event": "<Fight>Signal1",
    the first number nothing in the project, the draft or (an event) Base ACE uses (`fightsignals.fresh_name`)."""
    names = lst._names()
    stem = lst.order.chance_ctx(lst.wcid, lst.boss).stem
    return FS.fresh_name(stem, kind, names.get(kind) or [], lst.tab.builder.draft)


@dataclass
class WhenState:
    """What the list keeps between refreshes: the open when ((wcid, key)), the whens with no row yet
    ({wcid: [When]}) and the row being added ((wcid, key, kind))."""
    open: tuple = None
    pending: dict = field(default_factory=dict)
    adding: tuple = None


def _sig(when):
    return (when.occasion, when.once, when.low, when.high, when.probability, when.signal,
            tuple((r.kind, r.value) for r in when.rows))


def key_of(when, n=None):
    return ("set", when.index) if when.index is not None else ("new", n)


class WhenList(QWidget):
    """One creature's whens. `order` is the In order view (`fightorder.FightOrder`): its tab, its state; or the
    canvas's window (`whenwindow.WhenOrder`, `in_fight` False): no "one of these, by chance", and a Hot Spot row
    only where the tree is a fight that can take it."""

    def __init__(self, order, wcid, named=False, parent=None, boss=False):
        super().__init__(parent)
        self.order, self.tab, self.wcid, self.boss = order, order.tab, wcid, boss
        self.in_fight = getattr(order, "in_fight", True)
        self.state = order.when_state
        self.cards = []                 # [(key, Card)] in order
        self.buttons = {}               # words -> [button]: tests and the PNGs
        self.fields = {}                # (key, row index or "new") -> {name: widget}
        self.w = order.weenie_of(wcid)
        self.mach = order.machinery()
        self.reading = FW.read(self.w, self.mach)
        self.chance = order.chance_of(wcid)          # piece 5: "When it attacks", one of these by chance
        self.spots = spots_of(self)                  # the Hot Spot row's patterns; None: the fight cannot take it
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(4)
        top = QWidget(self)
        row = Flow(top, gap=6)
        name = self.tab.name_of(wcid) or str(wcid)
        title = QLabel(f"<b>{HEAD}</b>" + (f" \u00b7 {name}" if named else ""), top)
        title.setTextFormat(Qt.RichText)
        row.addWidget(title)
        row.addWidget(_small(Dim(HEAD_TIP, top, lambda: top.palette().window().color())))
        lay.addWidget(top)
        self.whens = list(self.reading.whens)
        self.pending = self.state.pending.setdefault(wcid, [])
        for when in self.whens:
            lay.addWidget(self._card(key_of(when), when))
        for n, when in enumerate(self.pending):
            lay.addWidget(self._card(("new", n), when))
        self.chance_card = None
        if self.chance is not None:
            self.chance_card = ChanceCard(self, self.chance)
            lay.addWidget(self.chance_card)
        foot = QWidget(self)
        row = Flow(foot, gap=6)
        self._button(row, ADD_WHEN, ADD_WHEN_TIP, self.ask_when, foot)
        lay.addWidget(foot)
        self.others_line = None
        if self.reading.others:
            line = QWidget(self)
            row = Flow(line, gap=6)
            self.others_line = Dim(OTHERS, line, lambda: line.palette().window().color())
            row.addWidget(self.others_line)
            self._button(row, OPEN_WEENIE, OPEN_TIP, self.open_weenie, line)
            lay.addWidget(line)
        busy = _small(Dim(FW.BUSY, self, lambda: self.palette().window().color()))
        busy.setWordWrap(True)
        lay.addWidget(busy)
        self.keeps = None
        if boss:                                     # piece 5: creatures that keep coming while it lives
            self.keeps = KeepList(self)
            lay.addWidget(self.keeps)
        if self.tab.read_only:
            self.setEnabled(False)

    # ---- pieces -----------------------------------------------------------------------
    def _button(self, row, words, tip, slot, parent):
        b = QPushButton(words, parent)
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: slot())
        row.addWidget(b)
        self.buttons.setdefault(words, []).append(b)
        return b

    def _dim(self, text, parent):
        lab = Dim(text, parent, lambda: parent.palette().window().color())
        lab.setWordWrap(True)
        return lab

    def is_open(self, key):
        return self.state.open == (self.wcid, key)

    def _card(self, key, when):
        card = Card("whenCard", 6, self)
        self.cards.append((key, card))
        col = QVBoxLayout(card)
        col.setContentsMargins(8, 4, 8, 6)
        col.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(6)
        opened = self.is_open(key)
        fold = QPushButton(("\u25be " if opened else "\u25b8 ") + when.head(), card)
        fold.setFlat(True)
        fold.setToolTip("Opens it; one is open at a time")
        fold.clicked.connect(lambda _=False, k=key: self.toggle(k))
        head.addWidget(fold)
        card.fold = fold
        card.words = _small(Dim(FW.summary(when, self.hot_words, self.spell_name) if when.rows else NO_ROWS, card,
                                card.raised))
        card.words.setWordWrap(True)        # a long line wraps instead of running under the \u00d7 (friction 28)
        loose(card.words)
        card.words.setToolTip(card.words.text())
        card.words.setVisible(not opened or not when.rows)     # open, its rows say it
        head.addWidget(card.words, 1)
        if opened and when.rows:
            head.addStretch(1)
        x = QPushButton("\u00d7", card)
        x.setToolTip(REMOVE_TIP)
        x.setFixedWidth(28)
        x.clicked.connect(lambda _=False, k=key: self.remove_when(k))
        head.addWidget(x)
        card.remove = x
        col.addLayout(head)
        if opened:
            self._open_part(card, col, key, when)
        return card

    def _open_part(self, card, col, key, when):
        line = QWidget(card)
        row = Flow(line, gap=6)
        f = self.fields.setdefault((key, "often"), {})
        if when.occasion == FW.HEARS:                    # the signal it hears, picked as every signal field is
            row.addWidget(QLabel(HEARS_LABEL, line))
            names = self._names()
            own = names.get("signal own") or []
            mine = {n for n, *_x in own}
            sig = PickLine(when.signal or "", own, [n for n in names.get("signal") or [] if n not in mine], line)
            sig.setToolTip(HEARS_TIP)
            sig.lineEdit().editingFinished.connect(lambda k=key: self.signal_changed(k))
            sig.activated.connect(lambda _i, k=key: self.signal_changed(k))
            row.addWidget(sig)
            f["signal"] = sig
        if when.occasion == FW.BAND:
            below = when.once and not when.low           # "once": "Falls below A %", a band from 0 (`fightwhens`)
            row.addWidget(QLabel(FALLS if below else "Between", line))
            for name, v in (("low", when.low), ("high", when.high)):
                if below and name == "low":
                    continue
                s = QSpinBox(line)
                s.setRange(0, 100)
                s.setSuffix(" %")
                s.setValue(int(round(v if v is not None else (45 if name == "low" else 50))))
                s.editingFinished.connect(lambda k=key: self.band_changed(k))
                row.addWidget(s)
                f[name] = s
                if name == "low":
                    row.addWidget(QLabel("and", line))
            row.addWidget(self._each(line, key, when, f))
        group = QButtonGroup(line)
        always = QRadioButton(ALWAYS, line)
        chance = QRadioButton(CHANCE, line)
        pct = QSpinBox(line)
        pct.setRange(1, 99)
        pct.setSuffix(" %")
        pct.setValue(int(round(when.probability * 100)) if not when.always else 50)
        pct.setEnabled(not when.always)
        group.addButton(always)
        group.addButton(chance)
        row.addWidget(always)
        pair = QWidget(line)                       # "a chance" and its percent wrap together, never apart (friction 28)
        pair_lay = QHBoxLayout(pair)
        pair_lay.setContentsMargins(0, 0, 0, 0)
        pair_lay.setSpacing(4)
        pair_lay.addWidget(chance)
        pair_lay.addWidget(pct)
        row.addWidget(pair)
        f["pair"] = pair
        (always if when.always else chance).setChecked(True)
        if when.occasion == FW.ATTACKS and key[0] == "new" and self.chance is None and self.in_fight:
            one = QRadioButton(ONE_OF, line)          # piece 5: the pick made by an unseen controller
            one.setToolTip("An unseen controller picks one outcome each time it attacks, at most so often")
            group.addButton(one)
            row.addWidget(one)
            one.toggled.connect(lambda on, k=key: on and self.to_chance(k))
            f["one"] = one
        if self.held(key, when):
            why = FW.CHANCE_HELD.format(occasion="appearing" if when.occasion == FW.APPEARS else "death")
            for b in (chance, pct):
                b.setEnabled(False)
                b.setToolTip(why)
        always.toggled.connect(lambda on, k=key: on and self.often_changed(k))
        chance.toggled.connect(lambda on, k=key: on and self.often_changed(k))
        pct.editingFinished.connect(lambda k=key: self.often_changed(k))
        f.update(always=always, chance=chance, pct=pct)
        col.addWidget(line)
        words = self.occasion_words(when.occasion)
        card.occasion_words = None
        if words:
            card.occasion_words = self._dim(words, card)
            col.addWidget(card.occasion_words)
        if when.occasion == FW.BAND and when.once:
            card.once_words = self._dim(FW.ONCE_WORDS, card)
            col.addWidget(card.once_words)
        said = FW.truth(self.w, when) if when.index is not None else ""
        card.truth = None
        if said:
            card.truth = self._dim(said, card)
            col.addWidget(card.truth)
        for i, r in enumerate(when.rows):
            col.addWidget(self._row(card, key, when, i, r))
        adding = self.state.adding
        if adding is not None and adding[:2] == (self.wcid, key):
            kind = FW.SIGNAL if adding[2] == HOT else adding[2]
            col.addWidget(self._row(card, key, when, "new", FW.Row(kind, self._first(adding[2]))))
        foot = QWidget(card)
        row = Flow(foot, gap=6)
        self._button(row, ADD_ROW, ADD_ROW_TIP, lambda k=key: self.ask_row(k), foot)
        col.addWidget(foot)

    def _each(self, parent, key, when, f):
        """The band's "[each hit in the band ▾]", "once" its other choice."""
        pick = narrow(QComboBox(parent), 20)
        pick.addItems([FW.EACH, FW.ONCE])
        pick.setCurrentIndex(1 if when.once else 0)
        pick.setToolTip(ONCE_TIP)
        pick.activated.connect(lambda _i, k=key: self.once_changed(k))
        f["each"] = pick
        return pick

    def once_changed(self, key):
        when = self.when_of(key)
        f = self.fields.get((key, "often"), {})
        if when is None or "each" not in f:
            return None
        once = f["each"].currentIndex() == 1
        if once == when.once:
            return None
        if key[0] == "new":
            when.once = once
            if once:
                when.low = 0.0
            self.order.refresh_picked()
            return True
        return self._do(FW.set_once, key[1], once, self._stem())

    def _stem(self):
        return self.order.chance_ctx(self.wcid, self.boss).stem

    def occasion_words(self, occasion):
        """What is said under an occasion's "how often": exactly when ACE runs it (`fightwhens`), or ""."""
        if occasion == FW.BEAT:
            return FW.BEAT_WORDS.format(n=FW.heartbeat(self.w))
        if occasion == FW.HEARS:
            return FW.HEARS_WORDS.format(r=FW.hearing(self.w))
        return {FW.HIT: FW.HIT_WORDS, FW.CRIT: FW.CRIT_WORDS}.get(occasion, "")

    def spell_names(self):
        """{id: name} of every spell, the index's `spell_names` as the panel loaded it; {} without it."""
        lookups = getattr(getattr(self.tab.builder, "panel", None), "lookups", None)
        return getattr(lookups, "spell_names", None) or {}

    def spell_name(self, sid):
        """A spell's name by its id, from the index (`spell_names`), else None."""
        return self.spell_names().get(int(sid))

    def own_rows(self):
        """"Scratch Mite x 2, ..." of its own generator rows, or "" when it has none (`GENERATE_WORDS`)."""
        rows = self.w.rows("weenie_properties_generator") if self.w is not None else []
        out = []
        for r in rows:
            wc = r.get("weenie_Class_Id")
            n = (self.tab.name_of(wc) if wc else None) or str(wc)
            out.append(f"{n} \u00d7 {r.get('init_Create') or 1}")
        return ", ".join(out)

    def row_hint(self, kind, when):
        """The small words beside a row of a new kind: where ACE skips it, whom a spell is cast at, what it makes."""
        if kind == FW.MOTION:
            return FW.MOTION_WORDS
        if kind in FW.SPELLS:
            who = FW.SPELL_ON.get(when.occasion)
            return FW.SPELL_WORDS.format(who=who) if who else FW.SPELL_NONE
        if kind == FW.GENERATE:
            what = self.own_rows()
            return FW.GENERATE_WORDS.format(what=what) if what else FW.GENERATE_NONE
        return {FW.KILL: FW.KILL_WORDS, FW.DELETE: FW.DELETE_WORDS, FW.WORLD: FW.WORLD_WORDS}.get(kind, "")

    def _value_of(self, kind, text):
        """What a row's box holds, as the core takes it: a spell's id for a spell typed by number or name."""
        if kind in FW.SPELLS:
            try:
                return str(FW.spell_id(text, self.spell_names()))
            except ValueError:
                return str(text or "")
        return "" if kind in FW.NO_VALUE else str(text or "")

    def signal_changed(self, key):
        when = self.when_of(key)
        f = self.fields.get((key, "often"), {})
        if when is None or "signal" not in f:
            return None
        sig = f["signal"].text().strip()
        if sig == (when.signal or ""):
            return None
        if key[0] == "new":
            when.signal = sig
            self.order.refresh_picked()
            return True
        try:
            FW.check_signal(sig)
        except ValueError as err:
            self.tab.builder.say(str(err))
            return None
        return self._do(FW.set_signal, key[1], sig)

    def _first(self, kind):
        """A new row's starting value. A signal or an event: a new name of the fight's own nothing uses, never one already in use."""
        if kind == FW.EFFECT:
            return EFFECT_DEFAULT
        if kind == FW.MOTION:
            return MOTION_DEFAULT
        if kind == FW.SOUND:
            return SOUND_DEFAULT
        if kind == HOT:
            return first_signal(self.spots)
        if kind in (FW.START, FW.STOP, FW.SIGNAL):
            return fresh_name(self, "signal" if kind == FW.SIGNAL else "event")
        return ""

    def hot_words(self, value):
        """"Hot Spot Fire Ring starts" for a signal row that is one, else None (`fighthotspots.words`)."""
        return HS.words(value, self.spots) if self.spots else None

    def event_words(self, value, new=False):
        """What is said beside a row that starts or stops an event: a new file written with
        the fight, the project's, Base ACE's, or none anywhere. `new`: a row not added yet (its file comes with it)."""
        where = FS.event_where(self.tab.builder.draft, value, self.tab.enc)
        return FS.WHERE_WORDS["draft" if where is None and new else where]

    def _names(self):
        try:
            return self.tab.builder._names()
        except (AttributeError, ValueError, OSError):
            return {}

    def _row(self, card, key, when, i, r):
        line = QWidget(card)
        row = Flow(line, gap=6)
        f = self.fields.setdefault((key, i), {})
        row.addWidget(QLabel(AFTER, line))
        after = QDoubleSpinBox(line)
        after.setRange(0, 3600)
        after.setDecimals(1)
        after.setSuffix(f" {SECONDS}")
        after.setValue(r.after)
        row.addWidget(after)
        hot = r.kind == FW.SIGNAL and self.spots and HS.spot_of(r.value, self.spots) is not None
        words = TELL_TO.format(who=FW.TELL_WHO.get(when.occasion, "")) if r.kind == FW.TELL else LABEL[r.kind]
        row.addWidget(QLabel(HS.WORD if hot else words, line))
        if hot:                                      # the Hot Spot row (`fighthotspot.py`): a signal row underneath
            ed = HotPick(self.spots, r.value, "it", line)
            value = ed.text
        elif r.kind in (FW.EFFECT, FW.MOTION, FW.SOUND):
            ed = narrow(QComboBox(line), 14)
            ed.addItems(list({FW.EFFECT: FW.EFFECTS, FW.MOTION: FW.MOTIONS, FW.SOUND: FW.SOUNDS}[r.kind]))
            ed.setCurrentText(r.value)
            value = ed.currentText
        elif r.kind in FW.SPELLS:
            names = self.spell_names()
            ed = QLineEdit(f"{r.value} {names.get(int(r.value), '')}".strip() if r.value else "", line)
            ed.setPlaceholderText(SPELL_HINT)
            ed.setMinimumWidth(220)
            done = QCompleter(spell_model(names), ed)
            done.setCaseSensitivity(Qt.CaseInsensitive)
            done.setFilterMode(Qt.MatchContains)
            ed.setCompleter(done)
            value = ed.text
        elif r.kind in FW.NO_VALUE:
            ed, value = None, (lambda: "")
        elif r.kind in (FW.START, FW.STOP, FW.SIGNAL):
            names = self._names()
            what = "signal" if r.kind == FW.SIGNAL else "event"
            own = names.get(what + " own") or []
            mine = {n for n, *_x in own}
            ed = PickLine(r.value, own, [n for n in names.get(what) or [] if n not in mine], line)
            value = ed.text
            if r.kind != FW.SIGNAL:
                note = _small(Dim(self.event_words(r.value, i == "new"), line, lambda: line.palette().window().color()))
                ed.lineEdit().textChanged.connect(lambda t, lab=note, n=i == "new": lab.setText(self.event_words(t, n)))
                f["note"] = note
        else:
            ed = QLineEdit(r.value, line)
            ed.setMinimumWidth(260)
            ed.setPlaceholderText("What it says")
            value = ed.text
        if ed is not None:
            row.add_shrinking(ed) if hasattr(row, "add_shrinking") and r.kind in (FW.ROOM, FW.ALOUD, FW.TELL,
                                                                                    FW.WORLD) \
                else row.addWidget(ed)
        if "note" in f:
            row.addWidget(f["note"])
        hint = self.row_hint(r.kind, when)
        if hint:
            f["hint"] = _small(Dim(hint, line, lambda: line.palette().window().color()))
            f["hint"].setWordWrap(True)
            row.addWidget(f["hint"])
        f.update(after=after, value=ed)
        if i == "new":
            self._button(row, ADD, "Add this row", lambda k=key, kd=r.kind: self.add_row(k, kd), line)
            self._button(row, CANCEL, "Add no row", self.cancel_row, line)
            return line
        commit = (lambda k=key, i=i, kd=r.kind, v=value, a=after: self.row_changed(k, i, kd, v(), a.value()))
        after.editingFinished.connect(commit)
        if ed is None:
            pass
        elif isinstance(ed, QLineEdit):
            ed.editingFinished.connect(commit)
        elif isinstance(ed, PickLine):
            ed.lineEdit().editingFinished.connect(commit)
            ed.activated.connect(lambda _i: commit())
        elif isinstance(ed, HotPick):
            ed.picked.connect(commit)
        else:
            ed.activated.connect(lambda _i: commit())
        x = QPushButton("\u00d7", line)
        x.setToolTip(REMOVE_TIP)
        x.setFixedWidth(28)
        x.clicked.connect(lambda _=False, k=key, i=i: self.remove_row(k, i))
        row.addWidget(x)
        f["remove"] = x
        return line

    # ---- what the controls do -------------------------------------------------------------
    def when_of(self, key):
        if key[0] == "set":
            return next((w for w in self.whens if w.index == key[1]), None)
        return self.pending[key[1]] if 0 <= key[1] < len(self.pending) else None

    def toggle(self, key):
        self.state.open = None if self.is_open(key) else (self.wcid, key)
        self.state.adding = None
        self.order.refresh_picked()

    def _do(self, fn, *args):
        """One step of the draft (`build._edit`), the draft opened first as a box's button does."""
        b = self.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        return b._edit(HS.then, b.root, fn, self.wcid, *args, mach=self.mach)   # a Hot Spot's stopper kept with it

    def ask_when(self):
        items = [lk.Item(FW.MENU[o], o) for o in FW.OCCASIONS]
        b = self.buttons[ADD_WHEN][0]
        occ = self.tab.builder.ask_menu(items, b.mapToGlobal(b.rect().bottomLeft()))
        if occ not in FW.OCCASIONS:
            return None
        when = FW.When(occ, FW.ALWAYS, 45.0 if occ == FW.BAND else None, 50.0 if occ == FW.BAND else None)
        if occ == FW.HEARS:                          # the fight's first own signal, else nothing picked yet
            own = self._names().get("signal own") or []
            when.signal = own[0][0] if own else ""
        self.pending.append(when)
        self.state.open = (self.wcid, ("new", len(self.pending) - 1))
        self.state.adding = None
        self.order.refresh_picked()
        return when

    def ask_row(self, key):
        when = self.when_of(key)
        if when is None:
            return None
        gen = bool(self.own_rows())
        items = [lk.Item(FW.ROW_MENU[k] + (f" ({FW.TELL_WHO[when.occasion]})" if k == FW.TELL else ""), k,
                         enabled=k != FW.GENERATE or gen, note="" if k != FW.GENERATE or gen else FW.GENERATE_NONE)
                 for k in FW.KINDS if k != FW.TELL or when.occasion in FW.TELL_WHO]
        items.append(menu_item(self.spots, self.in_fight))
        b = self.buttons[ADD_ROW][0]
        kind = self.tab.builder.ask_menu(items, b.mapToGlobal(b.rect().bottomLeft()))
        if kind not in FW.KINDS and not (kind == HOT and self.spots):
            return None
        self.state.adding = (self.wcid, key, kind)
        self.order.refresh_picked()
        return kind

    def cancel_row(self):
        self.state.adding = None
        self.order.refresh_picked()

    def add_row(self, key, kind):
        f = self.fields.get((key, "new"), {})
        ed = f.get("value")
        value = "" if ed is None else ed.currentText() if isinstance(ed, QComboBox) else ed.text()
        row = FW.Row(kind, self._value_of(kind, value), f["after"].value())
        when = self.when_of(key)
        if when is None:
            return None
        try:
            FW.check_row(when.occasion, row)
            if key[0] == "new" and when.occasion == FW.HEARS:
                FW.check_signal(when.signal)
        except ValueError as err:
            self.tab.builder.say(str(err))
            return None
        self.state.adding = None
        if key[0] == "new":
            had = [_sig(x) for x in self.whens]
            new = (when.occasion, when.probability, when.low, when.high) + ((True, self._stem()) if when.once else ())
            if when.occasion == FW.HEARS:
                new = new[:4] + (False, "", when.signal)
            said = self._do(FW.add_row, None, row, new)
            if said is not None:
                self.pending.remove(when)
                self.state.open = self._newest(when.occasion, had)
                self.order.refresh_picked()
            return said
        return self._do(FW.add_row, key[1], row)

    def _newest(self, occasion, had=()):
        """The open key after a when's first row: the when that was not there before (`had`, the whens' `_sig` then),
        else the last of that occasion; a "once" is put before others (`fightwhens._place`), so not always last."""
        got = FW.read(self.order.weenie_of(self.wcid), self.mach)
        left = list(had)
        for w in got.whens:
            if _sig(w) in left:
                left.remove(_sig(w))
            elif w.occasion == occasion:
                return (self.wcid, ("set", w.index))
        last = [w for w in got.whens if w.occasion == occasion]
        return (self.wcid, ("set", last[-1].index)) if last else None

    def row_changed(self, key, i, kind, value, after):
        when = self.when_of(key)
        if when is None or not 0 <= i < len(when.rows):
            return None
        r = when.rows[i]
        value = self._value_of(kind, value)
        if str(value).strip() == r.value and float(after) == r.after:
            return None
        return self._do(FW.edit_row, key[1], i, FW.Row(kind, value, after))

    def remove_row(self, key, i):
        when = self.when_of(key)
        if when is not None and len(when.rows) == 1:     # its last row: the when stays, with no row yet
            self.pending.append(FW.When(when.occasion, when.probability, when.low, when.high, once=when.once,
                                        signal=when.signal))
            self.state.open = (self.wcid, ("new", len(self.pending) - 1))
        return self._do(FW.remove_row, key[1], i)

    def remove_when(self, key):
        if key[0] == "new":
            when = self.when_of(key)
            if when in self.pending:
                self.pending.remove(when)
            if self.is_open(key):
                self.state.open = None
            self.order.refresh_picked()
            return True
        if self.is_open(key):
            self.state.open = None
        return self._do(FW.remove_when, key[1])

    def held(self, key, when):
        """Whether a when's "a chance" is greyed: its set carries a wave's report (`when.held`), or, not written
        yet, its first row will go into the set that carries one alone (`Reading.adopt`): greyed from the start,
        not only once that row is added."""
        return bool(when.held) or (key[0] == "new" and when.occasion in self.reading.adopt)

    def often_changed(self, key):
        when = self.when_of(key)
        f = self.fields.get((key, "often"), {})
        if when is None or not f:
            return None
        p = FW.ALWAYS if f["always"].isChecked() else f["pct"].value() / 100.0
        f["pct"].setEnabled(not f["always"].isChecked() and not self.held(key, when))
        if key[0] == "new":
            when.probability = p
            self.order.refresh_picked()
            return True
        if abs(float(p) - float(min(1, when.probability))) < 1e-9:
            return None
        return self._do(FW.set_often, key[1], p)

    def band_changed(self, key):
        when = self.when_of(key)
        f = self.fields.get((key, "often"), {})
        if when is None or "high" not in f:
            return None
        low, high = (f["low"].value() if "low" in f else 0), f["high"].value()
        if (low, high) == (when.low, when.high):
            return None
        if key[0] == "new":
            when.low, when.high = float(low), float(high)
            self.order.refresh_picked()
            return True
        return self._do(FW.set_band, key[1], low, high)

    def to_chance(self, key):
        """"One of these, by chance" picked on a new "When it attacks": written at once, one outcome of 100% with
        nothing in it yet (`fightchance.put`), the card shown open in its place."""
        when = self.when_of(key)
        b = self.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        said = b._edit(FC.put, self.order.chance_ctx(self.wcid, self.boss), first_chance(self.wcid))
        if said is not None:
            if when in self.pending:
                self.pending.remove(when)
            self.state.open = (self.wcid, CHANCE_KEY)
            self.order.refresh_picked()
        return said

    def open_weenie(self):
        return self.tab.order_act("edit", self.wcid, None, None)


def read_weenie(draft, enc, wcid):
    """The creature as the draft has it, else its file read now; None when neither has it."""
    if draft is not None and draft.editable(wcid):
        try:
            return draft.peek(wcid)
        except (ValueError, OSError):
            return None
    p = enc.part(wcid) if enc is not None else None
    if p is None or not p.path:
        return None
    try:
        return sqlread.parse_file(p.path)
    except (ValueError, OSError):
        return None
