"""The NPC Builder's choices filled from what was read: the race buttons, male and
female, the race's bodies, the face's grids and the stats list.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtWidgets import QFrame, QPushButton
from core import npc, npcanekshay, npcplating, settings
from .grid import RaceButton
from .common import K, RACE_PIC, _clear


class Filling:
    """The choices filled from what was read."""

    # ---- the face --------------------------------------------------------------------
    def _set_race(self, rid, sid=None):
        same = self.race is not None and self.race["id"] == rid
        self.race = self.cat[rid]
        sexes = self.race["sexes"]
        if sid not in sexes:
            want = int(settings.load_value(K + "sex", 1) or 1)
            sid = want if want in sexes else next(iter(sexes))
        self.sex = sexes[sid]
        if self.race.get("creature"):
            self.face = npcanekshay.default_face(self.race, self.sex)
        else:
            self.face = npc.default_face(self.race, self.sex, self.names)
        settings.save_value(K + "race", rid)
        settings.save_value(K + "sex", sid)
        self.class_typed = False
        self.split, self.split_picked = {}, {}      # a new face: its bands whole
        self._plate_for_race(same)                   # a Gear Knight's sex changed keeps its head and plating

    def _check(self, group, wanted):
        """Check the button of `wanted`, or none (an exclusive group cannot be emptied
        while it is exclusive)."""
        self.filling = True
        try:
            group.setExclusive(False)
            for b in group.buttons():
                b.setChecked(group.id(b) == wanted)
            group.setExclusive(True)
        finally:
            self.filling = False

    def _fill_races(self):
        key = id(self.cat)
        if self._shown_for.get("races") == key:
            self._check(self.race_group, self.race["id"] if self.race else None)
            return
        self._shown_for["races"] = key
        self.filling = True
        try:
            _clear(self.race_flow)
            for b in self.race_group.buttons():
                self.race_group.removeButton(b)
            if self.cat:
                for hid, name in npc.races(self.cat):
                    if self.cat[hid].get("creature"):    # not character creation's: set a little apart
                        gap = QFrame(self.race_box)
                        gap.setFrameShape(QFrame.VLine)
                        gap.setFrameShadow(QFrame.Sunken)
                        self.race_flow.addWidget(gap)
                    b = RaceButton(name, self.race_box)
                    b.setToolTip("Not from character creation: built as Base ACE's own Anekshay are"
                                 if self.cat[hid].get("creature") else f"HeritageGroup {hid}")
                    b.set_picture(self.race_pics.get((self.dat_read, hid)))
                    self.race_group.addButton(b, hid)
                    self.race_flow.addWidget(b)
                    b.setChecked(self.race is not None and hid == self.race["id"])
        finally:
            self.filling = False
        self._fit_race_buttons()

    def _fit_race_buttons(self):
        """Every race button the same square, its side from the longest name (and the
        picture) in the font as it is now."""
        buttons = self.race_group.buttons()
        if not buttons:
            return
        side = buttons[0].least_side([b.text() for b in buttons], RACE_PIC)
        for b in buttons:
            b.set_side(side)
        for i in range(self.race_flow.count()):
            w = self.race_flow.itemAt(i).widget()
            if isinstance(w, QFrame):                   # the line before the Anekshay
                w.setFixedHeight(side)
        self.race_flow.invalidate()
        self.race_scroll.updateGeometry()

    def _fill_sexes(self):
        key = (self.race["id"], self.sex["id"]) if self.race is not None else None
        if self._shown_for.get("sexes") == key:
            self._check(self.sex_group, self.sex["id"] if self.sex else None)
            self._check(self.body_group, next((k for k, (sid, _n) in enumerate(self.body_choices)
                                               if self.face and sid == self.face["body"]), None))
            return
        self._shown_for["sexes"] = key
        self.filling = True
        try:
            for b in self.sex_group.buttons():
                self.sex_flow.removeWidget(b)
                b.hide()
                b.deleteLater()
            for b in self.sex_group.buttons():
                self.sex_group.removeButton(b)
            _clear(self.body_flow)
            for b in self.body_group.buttons():
                self.body_group.removeButton(b)
            self.body_choices = []
            if self.race is None:
                return
            for sid, s in self.race["sexes"].items():
                b = QPushButton(s["name"], self.sex_box)
                b.setCheckable(True)
                self.sex_group.addButton(b, sid)
                b.setChecked(sid == self.sex["id"])
            for b in self.sex_group.buttons():
                self.sex_flow.addWidget(b)
            self.body_choices = npc.bodies(self.race, self.sex, self.names)
            for k, (setup, name) in enumerate(self.body_choices):
                b = QPushButton(name, self.body_box)
                b.setCheckable(True)
                b.setToolTip(f"Setup 0x{setup:08X}")
                self.body_group.addButton(b, k)
                self.body_flow.addWidget(b)
                b.setChecked(setup == self.face["body"])
            many = len(self.body_choices) > 1
            self.body_label.setVisible(many)
            self.body_box.setVisible(many)
        finally:
            self.filling = False

    def _creature(self):
        """Whether the race is a creature of its own (Anekshay), not character creation's."""
        return bool(self.race and self.race.get("creature"))

    def _fill_face(self):
        creature = self._creature()
        self.no_face.setVisible(creature)
        self.face_parts.setVisible(not creature)
        if creature:
            self.filling = True
            try:
                self.scale.setValue(self.face["scale"])
            finally:
                self.filling = False
            return
        # a Gear Knight's own helm takes no eyes, nose or mouth: the three frames go; another race's
        # head on it keeps them, its face being that race's
        strips = not (npcplating.gear(self.race) and not self.donor())
        for w in (self.eyes_nose, self.face_frames[npc.MOUTH]):
            if w.isHidden() == strips:
                w.setVisible(strips)
        self.filling = True
        try:
            s, f = self.fsex, self.face
            styles = npc.styles_for(s, f["body"]) if s["styles"] else []
            cells = {npc.HEAD: (styles, "Head and hair style"),
                     npc.EYES: (list(range(len(s["eyes"]))), "Eyes"),
                     npc.NOSE: (list(range(len(s["noses"]))), "Nose"),
                     npc.MOUTH: (list(range(len(s["mouths"]))), "Mouth")}
            key = (self.frace["id"], s["id"], f["body"])
            for part, grid in self.grids.items():
                values, word = cells[part]
                if self._shown_for.get(("cells", part)) != key:
                    self._shown_for[("cells", part)] = key
                    self._pictures_for.pop(part, None)      # the pictures asked for were the old cells'
                    grid.set_cells(values, word)
                grid.mark(f["style"] if part == npc.HEAD else f[part])
                grid.setEnabled(part not in f["random"])
            for part, box in self.randoms.items():
                box.setChecked(part in f["random"])
                ok = npc.can_be_random(self.frace, part)
                box.setEnabled(ok)
                if part == npc.HEAD:
                    box.setToolTip("Write nothing for the head: the server picks it again every time the NPC "
                                   "spawns." if ok else "A Gear Knight's body style cannot be left to the "
                                   "server: with none chosen the server sends no body style at all.")
            self.scale.setValue(f["scale"])
        finally:
            self.filling = False

    def _fill_stats(self):
        self.filling = True
        try:
            # the pick is kept while the race and sex are; a new race or sex starts at the
            # first of its order (that sex, nearest in level)
            whose = (self.race["id"], self.sex["id"]) if self.race is not None else None
            keep = self.stats.currentData() if self._stats_for == whose else None
            self._stats_for = whose
            self.stats.clear()
            if self.stock and self.race is not None:
                for wcid, name, _h, g, lvl in npc.stock_choices(self.stock, self.race["id"], self.sex["id"],
                                                                self.level.value()):
                    word = {1: "male", 2: "female"}.get(g, "")
                    self.stats.addItem(f"{name} ({wcid}), level {lvl} {word}".strip(), wcid)
                k = self.stats.findData(keep)
                self.stats.setCurrentIndex(k if k >= 0 else 0)
        finally:
            self.filling = False
