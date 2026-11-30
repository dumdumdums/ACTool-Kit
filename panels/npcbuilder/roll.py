"""The NPC Builder's "Roll" block, under the 3D view: a tick for each part of the look a
roll may change, "Randomise" and "Undo roll". It takes the place of the one Randomise button.

**What each tick changes**, and nothing else - an unticked part is left exactly as it is,
its pinned choice and its "Random feature on spawn" mark included:

* every race but the two below: *face* (eyes, nose, mouth), *hair* (the head and hair
  style), *colours* (skin, hair colour and its shade, eye colour), *size*, *clothes* (an
  outfit copied from a random stock NPC of the same race and sex, as the Clothes tab's
  "Copy this outfit" copies one); size and clothes off to start;
* a Gear Knight, as the Gear Knight Creator's Roll: *head* (with another race's head, that
  head's hair style, eyes, nose and mouth; shown only then: its own helm's eyes, nose and
  mouth are not offered, and its style is the body style; which head it wears, on the
  "Head:" row, is kept), *colours*,
  *body style*, *plating textures* (a random body style on each plating part; off to
  start, as on the board);
* an Anekshay: *colours* (a colour set and shade) and *size*.

What a roll picks comes from the pools Randomise always used (core.npc.randomise,
core.npcanekshay.randomise): a hair style that goes with the body, the race's own eyes,
noses, mouths and colours. A part ticked "Random feature on spawn" keeps its mark (its
example is drawn again, as Randomise did); a band given "Any palette" is left as it is;
a split band is not touched. Size has no pool of its own: the race's own size up to a
tenth either way (core.npc.roll_size, mine). Clothes are not rolled while a colour band
is split, nor plating textures while clothes are worn - the same rule a hand edit meets
- and the line under the block says so.

**Undo roll** puts back what was there before the last roll - the race and sex, the face,
the head and plating, the worn list, the split bands - one level, as the Creator's. A
saved look put back (looks.py) is a step for it too, kept the same way. It is greyed until
a roll, and greyed again by any change made after it.

A roll is one change: the 3D view is sent the look once, and the panel's unsaved work
sees one step. Nothing is written to a file. The ticks are kept in the settings, one set
for each of the three kinds.

This is a mixin of the panel (view.NpcBuilder), as colours.py and plating.py are.
"""
import copy

from PySide6.QtWidgets import QCheckBox, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from core import npc, npcanekshay, npcclothes, npcplating, settings
from core.fileact import FileRow
from core.roomy import Flow, loose

ROLL_KEY = "panel.npcs.roll"
NPC, GEAR, CREATURE = "npc", "gear", "creature"            # the three kinds of look
FACE, HAIR, HEAD, COLOURS, STYLE, PLATING, SIZE, CLOTHES = (
    "face", "hair", "head", "colours", "body style", "plating textures", "size", "clothes")
TICKS = {NPC: (FACE, HAIR, COLOURS, SIZE, CLOTHES),
         GEAR: (HEAD, COLOURS, STYLE, PLATING),
         CREATURE: (COLOURS, SIZE)}
DEFAULTS = {NPC: {FACE, HAIR, COLOURS}, GEAR: {HEAD, COLOURS, STYLE}, CREATURE: {COLOURS}}
TIPS = {FACE: "The eyes, nose and mouth.",
        HAIR: "The head and hair style.",
        HEAD: "The borrowed head's hair style, eyes, nose and mouth. Which head it wears is kept.",
        COLOURS: "The colours: skin, hair and its shade, eyes (an Anekshay's colour and shade). A band given "
                 "\"Any palette\" or split is left as it is.",
        STYLE: "The body style.",
        PLATING: "A random body style on each plating part. Not while clothes are worn.",
        SIZE: "The size: the race's own, up to a tenth bigger or smaller.",
        CLOTHES: "An outfit copied from a random stock NPC of this race and sex. Not while a colour band is split."}
UNDO_ROLL = "Undo roll"           # Edit ▸ Undo roll (Ctrl+Z) on the Look tab
UNDONE = "Put back as it was before the roll."
UNDONE_LOOK = "Put back as it was before \u201c{}\u201d was put back."
NOTHING = "Nothing is ticked: tick what a roll may change."


class RollBlock:
    def _roll_state(self):
        saved = settings.load_value(ROLL_KEY, None)
        self.roll_ticks = {k: set(v) for k, v in DEFAULTS.items()}
        if isinstance(saved, dict):            # kept from a run before; anything odd: the defaults
            for k, ticks in saved.items():
                if k in TICKS and isinstance(ticks, (list, tuple)):
                    self.roll_ticks[k] = {t for t in ticks if t in TICKS[k]}
        self._roll_undo = None                 # the look state before the last roll
        self._roll_after = None                # and after it: a change since greys Undo

    def _roll_block(self, parent, lay):
        """The block under the 3D view: "Roll", the ticks of this kind of look, the two
        buttons, and a line of what the last roll did."""
        box = QFrame(parent)
        box.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(box)
        v.setContentsMargins(4, 2, 4, 2)
        v.setSpacing(2)
        row = QWidget(box)
        f = Flow(row, gap=6)
        f.addWidget(QLabel("<b>Roll</b>", row))
        self.roll_boxes = {}
        for t in (FACE, HAIR, HEAD, COLOURS, STYLE, PLATING, SIZE, CLOTHES):
            b = QCheckBox(t, row)
            b.setToolTip(TIPS[t])
            b.toggled.connect(lambda on, t=t: self._roll_ticked(t, on))
            b.hide()
            f.addWidget(b)
            self.roll_boxes[t] = b
        self.randomise_btn = QPushButton("Randomise", row)
        self.randomise_btn.clicked.connect(self.randomise)
        f.addWidget(self.randomise_btn)
        # Edit ▸ Undo roll (Ctrl+Z) while the Look tab is shown
        self.undo_roll_btn = FileRow(UNDO_ROLL, self, lambda: self.undo_roll(),
                                     tip="Put back what was there before the last roll, or the last saved look put "
                                     "back. Greyed once anything is changed after it.")
        v.addWidget(row)
        self._looks_row(box, v)                # Saved looks, with Roll (looks.py)
        self.roll_said = loose(QLabel("", box))
        self.roll_said.setWordWrap(True)
        self.roll_said.hide()                  # shown once a roll has something to say
        v.addWidget(self.roll_said)
        self.roll_box = box
        lay.addWidget(box)

    # ---- the ticks ---------------------------------------------------------------------
    def roll_kind(self):
        if self._creature():
            return CREATURE
        return GEAR if npcplating.gear(self.race) else NPC

    def roll_applies(self, kind=None):
        """The ticks this look shows: a Gear Knight's "head" only with another race's head
        (its own helm has no face to roll - its style is "body style")."""
        kind = kind or self.roll_kind()
        return [t for t in TICKS[kind] if not (kind == GEAR and t == HEAD and not self.donor())]

    def _roll_ticked(self, tick, on):
        if self.filling or self.race is None:
            return
        ticks = self.roll_ticks[self.roll_kind()]
        (ticks.add if on else ticks.discard)(tick)
        settings.save_value(ROLL_KEY, {k: sorted(v) for k, v in self.roll_ticks.items()})
        self._roll_refresh()

    def _roll_refresh(self):
        """The ticks of this kind of look, as kept; Randomise greyed with nothing ticked,
        Undo greyed with nothing to put back - or once the look has changed since the roll."""
        ready = self.face is not None and self.cat is not None and self.editing is None
        if self._roll_undo is not None and (not ready or self.look_state() != self._roll_after):
            self._roll_undo = self._roll_after = None
            self._roll_say("")                 # what the last roll did is no longer what is shown
        kind = self.roll_kind() if self.race is not None and self.face is not None else NPC
        shown = self.roll_applies(kind) if self.race is not None and self.face is not None else TICKS[NPC]
        ticks = self.roll_ticks[kind] & set(shown)
        was, self.filling = self.filling, True
        try:
            for t, b in self.roll_boxes.items():
                b.setVisible(t in shown)
                b.setChecked(t in self.roll_ticks[kind])
        finally:
            self.filling = was
        self.roll_box.setEnabled(ready)
        self.randomise_btn.setEnabled(ready and bool(ticks))
        self.randomise_btn.setToolTip(
            NOTHING if not ticks else
            "Pick at random what is ticked, to keep or change; what is not ticked is left as it is. "
            f"A part ticked \"{self.RANDOM_WORDS}\" stays left to the server.")
        self.undo_roll_btn.setEnabled(ready and self._roll_undo is not None)
        self._looks_refresh()

    # ---- the state a roll changes and Undo puts back ------------------------------------
    def look_state(self):
        """A copy of everything a roll or a saved look may change: the race and sex, the face,
        the head and plating, the worn list, the split bands (which no roll changes, kept so
        Undo puts back the whole)."""
        return copy.deepcopy({"race": self.race["id"] if self.race else None,
                              "sex": self.sex["id"] if self.sex else None,
                              "face": self.face, "plate": self.plate, "worn": self.clothes.rows,
                              "split": self.split, "split_picked": self.split_picked,
                              "split_shade": self.split_shade})

    def _put_state(self, state):
        state = copy.deepcopy(state)
        rid, sid = state.get("race"), state.get("sex")
        if rid is not None and self.cat and rid in self.cat and (
                self.race is None or (rid, sid) != (self.race["id"], self.sex["id"])):
            self._set_race(rid, sid)           # as a click on the race would: its stats listed again
            self._fill_stats()
        self.face, self.plate = state["face"], state["plate"]
        self.split, self.split_picked, self.split_shade = (state["split"], state["split_picked"],
                                                           state["split_shade"])
        self.clothes.set_rows(state["worn"])

    # ---- rolling -------------------------------------------------------------------------
    def randomise(self):
        """A roll: what is ticked picked at random, the rest left exactly as it is; the state
        before kept for "Undo roll". One refresh, so one change for the view and unsaved work."""
        if self.face is None or self.cat is None or self.editing is not None:
            return False
        kind = self.roll_kind()
        ticks = self.roll_ticks[kind] & set(self.roll_applies(kind))
        if not ticks:
            self._roll_say(NOTHING)
            return False
        before = self.look_state()
        said = []
        if kind == CREATURE:
            if COLOURS in ticks:
                self.face = npcanekshay.randomise(self.race, self.face, self.rng)
            if SIZE in ticks:
                self.face = dict(self.face, scale=npc.roll_size(self.sex, self.rng))
        elif kind == GEAR:
            if STYLE in ticks:
                self.plate, self.face = npcplating.roll_style(self.sex, self.plate, self.face, self.rng)
            parts = [npc.ROLL_HAIR, npc.ROLL_FACE] if HEAD in ticks else []     # a donor's head: applies()
            parts += [npc.ROLL_COLOURS] if COLOURS in ticks else []
            self.face = npc.randomise(self.frace, self.fsex, self.face, self.rng, parts) if parts else \
                npc.fit(self.frace, self.fsex, self.face)
            if PLATING in ticks:
                if self.worn():
                    said.append("plating textures not rolled: clothes are worn")
                else:
                    self.plate = npcplating.roll_parts(self.sex, self.plate, self.rng)
        else:
            parts = [p for t, p in ((HAIR, npc.ROLL_HAIR), (FACE, npc.ROLL_FACE), (COLOURS, npc.ROLL_COLOURS))
                     if t in ticks]
            if parts:
                self.face = npc.randomise(self.frace, self.fsex, self.face, self.rng, parts)
            if SIZE in ticks:
                self.face = dict(self.face, scale=npc.roll_size(self.sex, self.rng))
            if CLOTHES in ticks:
                said.append(self._roll_clothes())
        self._roll_undo = self._roll_after = self._look_undo_name = None
        self._refresh_all()                    # one refresh: one look for the view, one step of unsaved work
        self._roll_undo, self._roll_after = before, self.look_state()
        changed = [t for t in TICKS[kind] if t in ticks]
        line = "Rolled " + ", ".join(changed) + "." + "".join(f" {s[0].upper()}{s[1:]}." for s in said if s)
        self._roll_say(line)
        self._roll_refresh()
        return True

    def _roll_say(self, line):
        self.roll_said.setText(line)
        self.roll_said.setToolTip(line)
        self.roll_said.setVisible(bool(line))

    def _roll_clothes(self):
        """The worn list from a random stock NPC of this race and sex; what was done, in words."""
        if self.split:
            return "clothes not rolled: a colour band is split, and clothes would hide it (add them on the Clothes tab to be asked)"
        if not self.stock:
            return "clothes not rolled: the stock NPCs are still being read"
        got = npcclothes.roll_outfit(self.stock, self.race["id"], self.sex["id"], self.stock_weenie, self.rng)
        if got is None:
            return "clothes not rolled: no stock NPC of this race and sex wears anything"
        wcid, name, rows = got
        self.clothes.set_rows(rows)
        return f"clothes from {name} ({wcid})"

    def undo_roll(self):
        if self._roll_undo is None:
            return False
        state, self._roll_undo, self._roll_after = self._roll_undo, None, None
        look, self._look_undo_name = self._look_undo_name, None
        self._put_state(state)
        self._refresh_all()
        if look is None:
            self._roll_say(UNDONE)
        else:
            self._looks_say(UNDONE_LOOK.format(look))
        return True
