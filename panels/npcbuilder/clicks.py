"""What a click or a typed value does in the NPC Builder: a race, sex, body, face
part, random tick, colour, size, name, class name or level picked.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtWidgets import QPushButton
from core import npc, npcanekshay, npcplating, settings
from core.dat import dress
from core.weenie.identity import clean_class_name
from .common import K, _words, _template_words, _clear, _swatch


class Clicks:
    """What a click does."""

    # ---- what a click does ---------------------------------------------------------
    def _race_clicked(self, rid):
        if self.filling or self.cat is None or rid not in self.cat:
            return
        if self.race is not None and self.race["id"] == rid:
            self._check(self.race_group, rid)       # the race already picked: nothing changes
            return
        if not self._ok_to_start_over():
            self._check(self.race_group, self.race["id"] if self.race else None)
            return
        before = self._carried_words()
        self._set_race(rid, self.sex["id"] if self.sex else None)
        self._fill_stats()
        self._say_race(before)
        self._refresh_all()

    def _sex_clicked(self, sid):
        if self.filling or self.race is None:
            return
        if self.sex is not None and self.sex["id"] == sid:
            self._check(self.sex_group, sid)        # the sex already picked: nothing changes
            return
        if not self._ok_to_start_over():
            self._check(self.sex_group, self.sex["id"] if self.sex else None)
            return
        before = self._carried_words()
        self._set_race(self.race["id"], sid)
        self._fill_stats()
        self._say_race(before)
        self._refresh_all()

    def look_picked(self):
        """What is picked on the face that a new race or sex, or a New NPC, would throw away, in
        words: [] when the face is the race's own, no band is split and nothing is plated."""
        gone = []
        if self.face is not None and self.race is not None and self.sex is not None:
            own = (npcanekshay.default_face(self.race, self.sex) if self.race.get("creature")
                   else npc.default_face(self.race, self.sex, self.names))
            if self.face != own:
                gone.append("a face")
        if self.split_picked or any(len(v) > 1 for v in self.split.values()):
            gone.append("a split")
        if self.plate != npcplating.empty():
            gone.append("plating")
        return gone

    def _ok_to_start_over(self):
        """A different race or sex starts the face again: asked first, only once something is picked
        that would be lost - a face, split or plating. An NPC not saved with nothing picked asks nothing; one asked about says so in
        the words. "No" changes nothing."""
        lost = self.look_picked()
        if not lost:
            return True
        what = ", ".join(lost[:-1]) + (" and " if len(lost) > 1 else "") + lost[-1]
        work = self.new_unsaved()
        said = f"{work[0][0].upper() + work[0][1:]}, and the {what} picked" if work else f"The {what} picked"
        return bool(self.confirm("Change race or sex", f"{said} would be lost: a different race or sex starts "
                                 "the face again. Go on?"))

    def _carried_words(self):
        """What a race or sex change would drop, in words, before it is made."""
        gone = []
        if self.face and (self.face.get("any") or {}):
            gone.append("the palettes picked from any palette")
        if self.split_picked or any(len(v) > 1 for v in self.split.values()):
            gone.append("the colours picked piece by piece")
        return gone

    def _say_race(self, gone):
        """Say what a race or sex change did: the face and colours start again, what was dropped,
        and which stock NPC the stats are copied from now and why."""
        if self.race is None:
            return
        words = [f"Now {self.race['name']}"
                 + (f", {self.sex['name'].lower()}" if self.sex else "")
                 + ": the face and colours start again as the race's own."
                 + (f" Not kept: {', '.join(gone)}." if gone else "")
                 + (" The colour grid still shows every palette (it stays open until you pick More \u25b8 "
                    "Pick from the race's colours)." if self.any_mode else "")]
        if self.stats.count() and self.stats.currentData():
            words.append(f"Stats are copied from {self.stats.currentText()}, the stock NPC of this race "
                         "nearest in level (the Stats copied from box).")
        self.race_said.setText(" ".join(words))
        self.race_said.setToolTip(self.race_said.text())
        self.race_said.show()

    def _body_clicked(self, k):
        if self.filling or not 0 <= k < len(self.body_choices):
            return
        self.face = npc.fit(self.frace, self.fsex, dict(self.face, body=self.body_choices[k][0]))
        self._refresh_all()

    def _grid_picked(self, part, value):
        if self.filling or self.face is None:
            return
        key = "style" if part == npc.HEAD else part
        self.face = npc.fit(self.frace, self.fsex, dict(self.face, **{key: value}))
        self._refresh_all()

    def _random_toggled(self, part, on):
        if self.filling or self.face is None:
            return
        rnd = set(self.face["random"])
        (rnd.add if on else rnd.discard)(part)
        self.face = npc.fit(self.frace, self.fsex, dict(self.face, random=rnd))
        self._refresh_all()

    def _fill_creature_colours(self):
        r, f = self.race, self.face
        key = (r["id"], f["template"])
        self.template_said.setText(_template_words(r, f["template"]))
        if self._shown_for.get("creature colours") == key:
            for group, k in ((self.look_group, f["cloth"]), (self.template_group, f["template"]),
                             (self.cshade_group, npcanekshay.shade_of(r, f))):
                self._check(group, k)
            self._grey_cshade(r, f)
            return
        self._shown_for["creature colours"] = key
        self.filling = True
        try:
            for flow, group in ((self.look_flow, self.look_group), (self.template_flow, self.template_group),
                                (self.cshade_flow, self.cshade_group)):
                _clear(flow)
                for b in group.buttons():
                    group.removeButton(b)
            for cid, word in r["looks"]:
                b = QPushButton(word, self.look_box)
                b.setCheckable(True)
                b.setToolTip(f"ClothingBase 0x{cid:08X}" + (": its body see-through, as Base ACE's Anekshay "
                                                            "ghosts are" if cid == npcanekshay.SEE_THROUGH else ""))
                self.look_group.addButton(b, cid)
                self.look_flow.addWidget(b)
                b.setChecked(cid == f["cloth"])
            for t, name, rgb in r["templates"]:
                b = _swatch(self.template_box, rgb, f"{_words(name)} (PaletteTemplate {t})")
                self.template_group.addButton(b, t)
                self.template_flow.addWidget(b)
                b.setChecked(t == f["template"])
            chosen = npcanekshay.shade_of(r, f)
            shades = r["shades"].get(f["template"]) or []
            for k, rgb in enumerate(shades):
                b = _swatch(self.cshade_box, rgb, f"Shade {npcanekshay.shade_at(r, f['template'], k):g} "
                                                  f"({k + 1} of {len(shades)})")
                self.cshade_group.addButton(b, k)
                self.cshade_flow.addWidget(b)
                b.setChecked(k == chosen)
        finally:
            self.filling = False
        self._grey_cshade(r, f)

    def _grey_cshade(self, r, f):
        """The Shade swatches greyed, with the Appearance editor's tip, while a Shade can change
        nothing on the look and colour picked; the Shade kept as it is. Live when not known."""
        moves, ranged = (r.get("shade_moves") or {}).get(f["cloth"], {}).get(f["template"], (True, True))
        self.cshade_box.setEnabled(moves)
        for b in self.cshade_group.buttons():
            if b.property("was") is None:
                b.setProperty("was", b.toolTip())
            b.setToolTip(b.property("was") if moves else dress.shade_tip(False, ranged))

    def _look_clicked(self, cid):
        if self.filling or not self._creature():
            return
        self.face = dict(self.face, cloth=cid)
        self._refresh_all()

    def _template_clicked(self, t):
        if self.filling or not self._creature():
            return
        self.face = dict(self.face, template=t)
        self._refresh_all()

    def _cshade_clicked(self, k):
        if self.filling or not self._creature():
            return
        self.face = dict(self.face, shade=npcanekshay.shade_at(self.race, self.face["template"], k))
        self._refresh_all()

    def _scale_changed(self, value):
        if self.filling or self.face is None:
            return
        self.face = dict(self.face, scale=round(float(value), 4))
        self._refresh_all()

    def _own_size(self):
        if self.face is None:
            return
        self.face = dict(self.face, scale=self.sex["scale"] / 100.0 if self.sex["scale"] else 1.0)
        self._refresh_all()

    def _name_changed(self, text):
        self._refresh_who()

    def _class_edited(self, text):
        cleaned, changed = clean_class_name(text)
        self.class_typed = bool(cleaned)
        if changed:
            self.class_name.setText(cleaned)
        self._changed()

    def _level_changed(self, value):
        settings.save_value(K + "level", int(value))
        self._fill_stats()
        self._changed()

    def _changed(self, *_a):
        if not self.filling:
            self._refresh_save()
