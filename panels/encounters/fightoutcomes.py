"""Piece 5 of the scripted fight rebuild on the "In order" view:
"When it attacks", one of these by chance, and "Creatures that keep coming while it lives", in the "What it does,
and when" list of `fightwhen.py`, laid out as board 2 of his drawing.

What is written, and every line read in ACE: `core/encounter/fightchance.py`. This module is only the widgets:

* `ChanceCard`: "▸ When it attacks" folded to "one of 4 by chance, at least 40 s apart (usually to 47)", ×; open,
  "one of these, by chance", "at most every [N] s (never sooner than N s after the last; usually N to N+7 s)", and a table of outcomes - "Chance" (a percent), "It shouts (a room message)" and
  "And then" (its rows, each "after [N] s" and what it does: more of a creature "× N more, M at most", a signal sent
  or an event started or stopped, ×; "+ row"), × on an outcome; "+ outcome"; under them whether the chances add up
  to 100, said plainly, and the line on the unseen controller.
* `KeepList`, on the boss's list only: "Creatures that keep coming while it lives", a line each - the creature,
  "keep [M] alive, [N] more every [R] s", ×, and what ACE does with those numbers in a line under it; "+ creatures
  that keep coming".

An outcome's "+ row" also offers the Hot Spot row (`fighthotspot.py`, `core/encounter/fighthotspots.py`): a signal row
of a pattern's start or stop, read back by its signal; the chance's writes run through `fighthotspots.then`.

**Every change is one step of the draft** (`build._edit`, so Undo takes it back): the whole chance is written again
from what the card shows (`fightchance.put`), the generators made or taken away as its rows want them. A line typed
is applied when it is left.

the words; a new "more" row starts at its window's How many and at most three
times that; a new outcome takes what is left of 100 (0 when nothing is); the creature of a
"keeps coming" line is not changed in place (× it and add another); "at most every" is shown as written, whole
heartbeats of 5 s, and the range it gives beside it (`fightchance.gap_words`; the one heartbeat more is).
"""
import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                               QVBoxLayout, QWidget)

from core.encounter import copies as cp
from core.encounter import fightchance as FC
from core.encounter import fighthotspots as HS
from core.encounter import fightsignals as FS
from core.encounter import links as lk
from core.roomy import Flow

from .fighthotspot import HOT, HotPick, first_signal, menu_item
from .popups import PickLine
from .questform import Card, Dim, _small

CHANCE_KEY = ("chance",)
ONE_OF = "one of these, by chance"
HEAD = "When it attacks"
AT_MOST, SECONDS = "at most every", "s"
EVERY_TIP = ("Counted in the controller's heartbeats of 5 s: a number between is rounded up, and it waits one "
             "heartbeat more, so two outcomes are never closer than this; the wait for its next attack comes on top")
COLS = ("Chance", "It shouts (a room message)", "And then")
SHOUT_HOLDER = "Nothing said"
ADD_OUTCOME, ADD_OUTCOME_TIP = "+ outcome", "Another thing it may do"
ADD_ROW, ADD_ROW_TIP = "+ row", "Another thing this outcome does"
REMOVE_TIP = "Take this out"
AFTER = "after"
MORE_WORDS, MOST_WORDS = "more,", "at most"
CHOOSE = "Choose\u2026"
USE_COPY, USE_COPY_TIP = "Use a copy", "A wave counts this creature: bring a copy of it that reports to no wave"
ADDS_UP = "The chances add up to 100."
NOT_UP = "The chances add up to {total:g}, not 100: see Problems for how often each runs as written."
CONTROLLER_LINE = ("An unseen controller makes the pick, so the creature is never too busy to hear it; each attack "
                   "sends it a signal.")
NOTHING_ROWS = "nothing more"
KEEP_HEAD = "Creatures that keep coming while it lives"
KEEP_ADD, KEEP_ADD_TIP = "+ creatures that keep coming", "A creature it makes, and keeps making, while it lives"
KEEP_WORDS = ("keep", "alive,", "more every", "s")
EVERY_SHARED = "One interval for every line: it is the creature's own RegenerationInterval"
NOT_UP_COLOUR = "#b00020"           # as the form's fields that may not be left empty (`fightform.NEEDS_COLOUR`)
LABEL = {FC.SIGNAL: "sends", FC.START: "starts the event", FC.STOP: "stops the event"}


def first_chance(wcid):
    """What "one of these, by chance" starts as: one outcome of 100% with nothing in it, at most every 40 s."""
    return FC.Chance(wcid, FC.EVERY, [FC.Outcome(100.0, "", [])])


def pick_creature(lst, title, pos):
    """The creature asked as "+ Add" asks one: (wcid or None, pick or None, count), or None when stopped. A Base ACE
    creature asks copy or as it is (`build._stock_choice`)."""
    b = lst.tab.builder
    if b.draft is None and not b._open_draft():
        return None
    got = b.ask_weenie("creature", title, pos)
    if got is None:
        b.say("Nothing was added.")
        return None
    what, value, count = got
    if what == "placeholder":
        return None, ("placeholder", value), int(count or 1)
    if cp.is_stock(b.draft, b.panel.enc, value, b.panel.stock, b.project_folders()):
        choice = b._stock_choice(value, pos)
        if choice is None:
            b.say("Nothing was added.")
            return None
        return None, tuple(choice), int(count or 1)
    return int(value), None, int(count or 1)


class ChanceCard(Card):
    """The creature's "When it attacks", one of these by chance. `lst` is its `fightwhen.WhenList`."""

    def __init__(self, lst, chance):
        super().__init__("whenCard", 6, lst)
        self.lst, self.chance, self.wcid = lst, chance, lst.wcid
        self.fields = {}                # (outcome, row or "chance"/"shout") -> widget; ("every",) too
        self.buttons = {}               # words -> [buttons]
        col = QVBoxLayout(self)
        col.setContentsMargins(8, 4, 8, 6)
        col.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(6)
        opened = lst.is_open(CHANCE_KEY)
        self.fold = QPushButton(("\u25be " if opened else "\u25b8 ") + HEAD, self)
        self.fold.setFlat(True)
        self.fold.setToolTip("Opens it; one is open at a time")
        self.fold.clicked.connect(lambda _=False: lst.toggle(CHANCE_KEY))
        head.addWidget(self.fold)
        self.words = _small(Dim(FC.summary(chance), self, self.raised))
        self.words.setVisible(not opened)
        head.addWidget(self.words, 1)
        if opened:
            head.addStretch(1)
        x = QPushButton("\u00d7", self)
        x.setToolTip(REMOVE_TIP)
        x.setFixedWidth(28)
        x.clicked.connect(lambda _=False: self.remove_all())
        head.addWidget(x)
        self.remove = x
        col.addLayout(head)
        self.total_line = self.gap_line = None
        if opened:
            self._open_part(col)

    # ---- pieces -----------------------------------------------------------------------
    def _button(self, row, words, tip, slot, parent, width=None):
        b = QPushButton(words, parent)
        b.setToolTip(tip)
        if width:
            b.setFixedWidth(width)
        b.clicked.connect(lambda _=False: slot())
        row.addWidget(b)
        self.buttons.setdefault(words, []).append(b)
        return b

    def _open_part(self, col):
        line = QWidget(self)
        row = Flow(line, gap=6)
        lab = QLabel(f"<b>{ONE_OF}</b>", line)
        lab.setTextFormat(Qt.RichText)
        row.addWidget(lab)
        row.addWidget(QLabel(AT_MOST, line))
        every = QSpinBox(line)
        every.setRange(0, 3600)
        every.setSingleStep(5)
        every.setValue(int(round(self.chance.every)))
        every.setToolTip(EVERY_TIP)
        every.editingFinished.connect(self.every_changed)
        row.addWidget(every)
        row.addWidget(QLabel(SECONDS, line))
        self.gap_line = _small(Dim(f"({FC.gap_words(self.chance)})", line, self.raised))
        self.gap_line.setToolTip(EVERY_TIP)
        row.addWidget(self.gap_line)
        self.fields[("every",)] = every
        col.addWidget(line)
        t = FC.total(self.chance)
        self.total_line = QLabel(ADDS_UP if abs(t - 100) < 1e-6 else NOT_UP.format(total=t), self)
        self.total_line.setWordWrap(True)
        if abs(t - 100) >= 1e-6:
            self.total_line.setStyleSheet(f"color: {NOT_UP_COLOUR};")
        col.addWidget(self.total_line)
        for i, o in enumerate(self.chance.outcomes):
            col.addWidget(self._outcome(i, o))
        foot = QWidget(self)
        row = Flow(foot, gap=6)
        self._button(row, ADD_OUTCOME, ADD_OUTCOME_TIP, self.add_outcome, foot)
        col.addWidget(foot)
        note = _small(Dim(CONTROLLER_LINE, self, self.raised))
        note.setWordWrap(True)
        col.addWidget(note)

    def _outcome(self, i, o):
        """One outcome: "Chance [30 %]", "It shouts (a room message) [...]", × on its first line; "And then" and its
        rows under it, "+ row"."""
        box = QWidget(self)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 4, 0, 2)
        v.setSpacing(3)
        top = QWidget(box)
        h = QHBoxLayout(top)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        h.addWidget(_small(QLabel(f"<b>{COLS[0]}</b>", top), True))
        pct = QSpinBox(top)
        pct.setRange(0, 100)
        pct.setSuffix(" %")
        pct.setValue(int(round(o.chance)))
        pct.editingFinished.connect(lambda i=i: self.chance_changed(i))
        h.addWidget(pct)
        h.addWidget(_small(QLabel(f"<b>{COLS[1]}</b>", top), True))
        shout = QLineEdit(o.shout, top)
        shout.setPlaceholderText(SHOUT_HOLDER)
        shout.setMinimumWidth(120)
        shout.editingFinished.connect(lambda i=i: self.shout_changed(i))
        h.addWidget(shout, 1)
        x = QPushButton("\u00d7", top)
        x.setToolTip("Take this outcome out")
        x.setFixedWidth(28)
        x.clicked.connect(lambda _=False, i=i: self.remove_outcome(i))
        h.addWidget(x)
        v.addWidget(top)
        self.fields[(i, "chance")], self.fields[(i, "shout")], self.fields[(i, "remove")] = pct, shout, x
        cell = QWidget(box)
        c = QVBoxLayout(cell)
        c.setContentsMargins(16, 0, 0, 0)
        c.setSpacing(2)
        head = QWidget(cell)
        row = Flow(head, gap=6)
        row.addWidget(_small(QLabel(f"<b>{COLS[2]}</b>", head), True))
        if not o.rows:
            row.addWidget(_small(Dim(NOTHING_ROWS, head, self.raised)))
        self._button(row, ADD_ROW, ADD_ROW_TIP, lambda i=i: self.ask_row(i), head)
        c.addWidget(head)
        for k, t in enumerate(o.rows):
            c.addWidget(self._then(cell, i, k, t))
        v.addWidget(cell)
        return box

    def _then(self, parent, i, k, t):
        line = QWidget(parent)
        row = Flow(line, gap=6)
        f = self.fields.setdefault((i, k), {})
        row.addWidget(QLabel(AFTER, line))
        after = QDoubleSpinBox(line)
        after.setRange(0, 3600)
        after.setDecimals(1)
        after.setSuffix(" s")
        after.setValue(float(t.after))
        after.editingFinished.connect(lambda i=i, k=k: self.row_changed(i, k))
        row.addWidget(after)
        f["after"] = after
        if t.kind == FC.MORE:
            name = self.lst.tab.name_of(t.wcid) or str(t.wcid)
            row.addWidget(QLabel(f"{name} \u00b7 {t.wcid}", line))
            self._button(row, CHOOSE, "Another creature", lambda i=i, k=k: self.choose(i, k), line)
            row.addWidget(QLabel("\u00d7", line))
            n = QSpinBox(line)
            n.setRange(1, 999)
            n.setValue(int(t.count))
            m = QSpinBox(line)
            m.setRange(1, 999)
            m.setValue(int(t.most))
            for s in (n, m):
                s.editingFinished.connect(lambda i=i, k=k: self.row_changed(i, k))
            row.addWidget(n)
            row.addWidget(QLabel(MORE_WORDS, line))
            row.addWidget(m)
            row.addWidget(QLabel(MOST_WORDS, line))
            f.update(count=n, most=m)
            if t.wcid in self.lst.order.counted():
                self._button(row, USE_COPY, USE_COPY_TIP, lambda w=t.wcid: self.use_copy(w), line)
        elif t.kind == FC.SIGNAL and self.lst.spots and HS.spot_of(t.value, self.lst.spots) is not None:
            row.addWidget(QLabel(HS.WORD, line))        # the Hot Spot row (`fighthotspot.py`): a signal row underneath
            ed = HotPick(self.lst.spots, t.value, "the fight's holder (its unseen controller stands there)", line)
            ed.picked.connect(lambda i=i, k=k: self.row_changed(i, k))
            row.addWidget(ed)
            f["value"] = ed
        else:
            row.addWidget(QLabel(LABEL[t.kind], line))
            names = self.lst._names()
            what = "signal" if t.kind == FC.SIGNAL else "event"
            own = names.get(what + " own") or []
            mine = {nm for nm, *_x in own}
            ed = PickLine(t.value, own, [nm for nm in names.get(what) or [] if nm not in mine], line)
            ed.lineEdit().editingFinished.connect(lambda i=i, k=k: self.row_changed(i, k))
            ed.activated.connect(lambda _x, i=i, k=k: self.row_changed(i, k))
            row.addWidget(ed)
            f["value"] = ed
            if t.kind != FC.SIGNAL:                   # an event: its file new, the project's or Base ACE's
                note = _small(Dim(self.lst.event_words(t.value), line, lambda: line.palette().window().color()))
                row.addWidget(note)
                f["note"] = note
        x = QPushButton("\u00d7", line)
        x.setToolTip(REMOVE_TIP)
        x.setFixedWidth(28)
        x.clicked.connect(lambda _=False, i=i, k=k: self.remove_row(i, k))
        row.addWidget(x)
        f["remove"] = x
        return line

    # ---- what the controls do -------------------------------------------------------------
    def _put(self, chance):
        """One step of the draft: the chance written again as `chance` (`fightchance.put`)."""
        b = self.lst.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        return b._edit(HS.then, b.root, FC.put, self.lst.order.chance_ctx(self.wcid, self.lst.boss), chance)

    def spec(self):
        """A copy of the chance to change."""
        return copy.deepcopy(self.chance)

    def every_changed(self):
        v = self.fields[("every",)].value()
        if float(v) == float(self.chance.every):
            return None
        c = self.spec()
        c.every = float(v)
        return self._put(c)

    def chance_changed(self, i):
        v = self.fields[(i, "chance")].value()
        if float(v) == float(round(self.chance.outcomes[i].chance)):
            return None
        c = self.spec()
        c.outcomes[i].chance = float(v)
        return self._put(c)

    def shout_changed(self, i):
        v = self.fields[(i, "shout")].text().strip()
        if v == self.chance.outcomes[i].shout:
            return None
        c = self.spec()
        c.outcomes[i].shout = v
        return self._put(c)

    def row_changed(self, i, k):
        f = self.fields.get((i, k), {})
        t = self.chance.outcomes[i].rows[k]
        c = self.spec()
        n = c.outcomes[i].rows[k]
        n.after = float(f["after"].value())
        if t.kind == FC.MORE:
            n.count, n.most = f["count"].value(), f["most"].value()
        else:
            n.value = f["value"].text().strip()
        if (n.after, n.count, n.most, n.value) == (t.after, t.count, t.most, t.value):
            return None
        try:
            FC.check(c)
        except ValueError as err:
            self.lst.tab.builder.say(str(err))
            return None
        return self._put(c)

    def add_outcome(self):
        c = self.spec()
        c.outcomes.append(FC.Outcome(max(0.0, 100.0 - FC.total(c)), "", []))
        return self._put(c)

    def remove_outcome(self, i):
        if len(self.chance.outcomes) == 1:
            return self.remove_all()
        c = self.spec()
        del c.outcomes[i]
        return self._put(c)

    def remove_row(self, i, k):
        c = self.spec()
        del c.outcomes[i].rows[k]
        return self._put(c)

    def ask_row(self, i):
        items = [lk.Item(FC.THEN_MENU[k], k) for k in FC.THEN_KINDS] + [menu_item(self.lst.spots)]
        b = self.buttons[ADD_ROW][i] if i < len(self.buttons.get(ADD_ROW, [])) else self
        pos = b.mapToGlobal(b.rect().bottomLeft())
        kind = self.lst.tab.builder.ask_menu(items, pos)
        if kind not in FC.THEN_KINDS and not (kind == HOT and self.lst.spots):
            return None
        c = self.spec()
        if kind == HOT:                                  # a Hot Spot starts: a signal row of the pattern's start
            t = FC.Then(FC.SIGNAL, 1.0, first_signal(self.lst.spots))
        elif kind == FC.MORE:
            got = pick_creature(self.lst, "More of a creature", pos)
            if got is None:
                return None
            wcid, pick, n = got
            t = FC.Then(FC.MORE, 1.0, "", wcid, n, n * 3, pick)
        else:
            t = FC.Then(kind, 1.0, self._first(kind))
        c.outcomes[i].rows.append(t)
        return self._put(c)

    def _first(self, kind):
        """A new name of the fight's own nothing uses: never the fight's first own name, which
        on "Test Chance" came as the signal the wave's coordinator counts deaths by."""
        names = self.lst._names()
        stem = self.lst.order.chance_ctx(self.wcid, self.lst.boss).stem
        word = "signal" if kind == FC.SIGNAL else "event"
        return FS.fresh_name(stem, word, names.get(word) or [], self.lst.tab.builder.draft)

    def choose(self, i, k):
        b = self.buttons[CHOOSE][0]
        got = pick_creature(self.lst, "More of a creature", b.mapToGlobal(b.rect().bottomLeft()))
        if got is None:
            return None
        wcid, pick, _n = got
        c = self.spec()
        t = c.outcomes[i].rows[k]
        t.wcid, t.pick, t.gen = wcid, pick, None
        return self._put(c)

    def use_copy(self, wcid):
        b = self.lst.tab.builder
        return b._edit(FC.use_copy, self.lst.order.chance_ctx(self.wcid, self.lst.boss), self.wcid, wcid)

    def remove_all(self):
        b = self.lst.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        if self.lst.is_open(CHANCE_KEY):
            self.lst.state.open = None
        return b._edit(HS.then, b.root, FC.remove, self.lst.order.chance_ctx(self.wcid, self.lst.boss), self.wcid)


class KeepList(QWidget):
    """The boss's "Creatures that keep coming while it lives". `lst` is its `fightwhen.WhenList`."""

    def __init__(self, lst):
        super().__init__(lst)
        self.lst, self.wcid = lst, lst.wcid
        self.fields, self.buttons, self.words = {}, {}, []
        w = lst.w
        self.lines = FC.keeps(w)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 6, 0, 0)
        col.setSpacing(4)
        head = QLabel(f"<b>{KEEP_HEAD}</b>", self)
        head.setTextFormat(Qt.RichText)
        col.addWidget(head)
        for k in self.lines:
            line = QWidget(self)
            row = Flow(line, gap=6)
            row.addWidget(QLabel(f"{lst.tab.name_of(k.wcid) or k.wcid} \u00b7 {k.wcid}", line))
            f = self.fields.setdefault(k.row, {})
            for words, name, v, top in ((KEEP_WORDS[0], "alive", k.alive, 999), (KEEP_WORDS[1], "more", k.more, 999)):
                row.addWidget(QLabel(words, line))
                s = QSpinBox(line)
                s.setRange(1, top)
                s.setValue(v)
                s.editingFinished.connect(lambda r=k.row: self.changed(r))
                row.addWidget(s)
                f[name] = s
            row.addWidget(QLabel(KEEP_WORDS[2], line))
            e = QDoubleSpinBox(line)
            e.setRange(0.1, 86400)
            e.setDecimals(1)
            e.setValue(k.every or 60.0)
            e.setToolTip(EVERY_SHARED)
            e.editingFinished.connect(lambda r=k.row: self.changed(r))
            row.addWidget(e)
            f["every"] = e
            row.addWidget(QLabel(KEEP_WORDS[3], line))
            if k.wcid in lst.order.counted():
                self._button(row, USE_COPY, USE_COPY_TIP, lambda r=k.row: self.use_copy(r), line)
            x = self._button(row, "\u00d7", REMOVE_TIP, lambda r=k.row: self.remove(r), line, 28)
            f["remove"] = x
            col.addWidget(line)
            said = _small(Dim(FC.keep_words(w, k), self, lambda: self.palette().window().color()))
            said.setWordWrap(True)
            self.words.append(said.text())
            col.addWidget(said)
        foot = QWidget(self)
        row = Flow(foot, gap=6)
        self._button(row, KEEP_ADD, KEEP_ADD_TIP, self.add, foot)
        col.addWidget(foot)

    def _button(self, row, words, tip, slot, parent, width=None):
        b = QPushButton(words, parent)
        b.setToolTip(tip)
        if width:
            b.setFixedWidth(width)
        b.clicked.connect(lambda _=False: slot())
        row.addWidget(b)
        self.buttons.setdefault(words, []).append(b)
        return b

    def _edit(self, fn, *args):
        b = self.lst.tab.builder
        if b.draft is None and not b._open_draft():
            return None
        return b._edit(fn, self.wcid, *args)

    def changed(self, row):
        f = self.fields[row]
        k = next(x for x in self.lines if x.row == row)
        alive, more, every = f["alive"].value(), f["more"].value(), f["every"].value()
        if (alive, more, float(every)) == (k.alive, k.more, float(k.every)):
            return None
        return self._edit(FC.set_keep, row, alive, more, every)

    def remove(self, row):
        return self._edit(FC.remove_keep, row)

    def use_copy(self, row):
        return self._edit(FC.keep_copy, row)

    def add(self):
        b = self.buttons[KEEP_ADD][0]
        got = pick_creature(self.lst, "Creatures that keep coming", b.mapToGlobal(b.rect().bottomLeft()))
        if got is None:
            return None
        wcid, pick, n = got
        every = self.lines[0].every if self.lines and self.lines[0].every else 20.0
        return self._edit(FC.add_keep, wcid, max(10, n), n, every, pick)
