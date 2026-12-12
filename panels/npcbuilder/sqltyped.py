"""Typing in the NPC Builder's SQL tab (core/npcsql.py): what is typed read back into
the picks, kept as typed, or dropped.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
from PySide6.QtWidgets import QApplication
from core import npc, npcaction, npcplating, npcsaved, npcsplit, npcsql
from core.dat import tailor
from core.weenie.identity import clean_class_name
from core.weenie.sqlwrite import WeenieWriter
from .common import (KEPT, LOOK_FILE_READ, WCID_TYPED, WIELD_TYPED, FIXED_TYPED, LOOK_TYPED, RACE_TYPED, RANDOM_TYPED,
                     SQL_TAB, LOOK_TAB, _no_time, _listed)


class SqlTyped:
    """Typing in the SQL tab."""

    # ---- typing in the SQL tab (core/npcsql.py) ------------------------------------
    def _sql_ids(self):
        """(the WCID, the look file's ClothingBase or 0) the SQL tab shows the NPC under."""
        wcid = self.wcid_now() or 0
        cid = self.look_file_id() if self.has_look_file() else 0
        return wcid, cid

    def _sql_weenie(self):
        """The NPC the SQL tab shows (None while there is none: nothing to type into)."""
        if self.face is None or self.cat is None:
            return None
        wcid, cid = self._sql_ids()
        return self.make(wcid, cid or None)

    def _sql_write(self, w):
        return WeenieWriter(self.lookups, strict=False).write(w)

    def _sql_unread(self, _why):
        """The text typed does not read (or was refused): Save is greyed until it does."""
        self._refresh_save()

    def _changed_by(self, gone=()):
        """Where a pick that replaced something typed was changed, in words: the stats are the Look tab's pick, the emotes and the type the Actions tab's;
        anything else, the tab (or the Who box) that holds the focus, else the tab shown."""
        if gone and all(g == "stats" or g in npcsql.look_words() for g in gone):
            return f"the {LOOK_TAB} tab"
        if gone and all(g in ("emotes", npcsql.prop_words(npcsql.TYPE)) for g in gone):
            return "the Actions tab"
        focus = QApplication.focusWidget()
        if focus is not None and self.who_page.isAncestorOf(focus):
            return "the Who box"
        for i in range(self.tabs.count()):
            if focus is not None and self.tabs.widget(i).isAncestorOf(focus) and self.tabs.tabText(i) != SQL_TAB:
                return f"the {self.tabs.tabText(i)} tab"
        shown = self.tabs.tabText(self.tabs.currentIndex())
        return "the Who box" if shown == SQL_TAB else f"the {shown} tab"

    def sql_typed(self, w):
        """The SQL tab's text read as weenie `w`: what the picks hold read back into them (the
        name, class name, level, the three ticks, the clothes, what it does: only what was
        typed otherwise than they wrote), and the rest kept as typed (core/npcsql.py). None,
        or why it is not taken."""
        if self.face is None or self.cat is None:
            return "pick a race and a face first: there is no NPC to put it on"
        self._sql_applying = True
        try:
            wcid, cid = self._sql_ids()
            before = self.make(wcid, cid or None, typed=False)
            said, refused = self._look_back(w, before)     # the look first: a race typed sets what it lacks
            said += self._look_file_back(w, before)        # then the look file it points at (K25)
            wcid, cid = self._sql_ids()
            self._read_back(npcsql.changed_picks(w, self.make(wcid, cid or None, typed=False)), w)
            if self.split and self.wears():            # typed Wield rows are no question (GK1, Nov 28): said
                said.append(WIELD_TYPED)
            base = self.make(wcid, cid or None, typed=False)
            kept = npcsql.keep(w, base, look_file=bool(cid), before=before)
            self.typed = kept.typed
            self.typed.refused = {k: v for k, v in refused.items() if k in self.typed.props}
            # what is kept is said after these (_show_typed)
            if kept.wcid:
                said.append(WCID_TYPED)
            if kept.fixed:
                said.append(FIXED_TYPED.format(what=_listed(kept.fixed), is_="is" if len(kept.fixed) == 1 else "are"))
            if kept.look:
                said.append(LOOK_TYPED.format(what=_listed(kept.look), comes="comes" if len(kept.look) == 1
                                              else "come"))
            self._typed_said = said
            self._sql_key = _no_time(self._sql_write(self.make(wcid, cid or None)))
        finally:
            self._sql_applying = False
        self._refresh_all()
        return None

    def _look_back(self, w, before):
        """The look typed into weenie `w` read into the Look tab's picks (core.npcsql.typed_race
        and face_back): a race or sex typed is picked as a click on the Look tab picks it,
        which sets again what that race or sex lacks (said in one line), then the face's
        rows. ([sentences], {key: sentence of a row no pick could take})."""
        said = []
        rid, sid, refused = npcsql.typed_race(self.cat, w, before, self.race, self.sex, donor=bool(self.donor()))
        if (rid, sid) != (self.race["id"], self.sex["id"]):
            was = (self.race["name"], npcsplit.in_use(self.split), npcplating.custom(self.plate),
                   self.stats.currentData(), self.class_typed)
            same = rid == self.race["id"]
            self._set_race(rid, sid)
            self._fill_stats()
            reset = ["the face's other parts"]
            if was[1]:
                reset.append("the split colours")
            if was[2] and not npcplating.custom(self.plate):
                reset.append("the plating")
            if self.stats.currentData() != was[3]:
                reset.append(f"the stats copied (now from {self.stats.currentText()})" if self.stats.count()
                             else "the stats copied")
            if was[4]:
                reset.append("the class name typed")
            said.append(RACE_TYPED.format(
                what="Sex" if same else "Race", now=f"{self.race['name']} {self.sex['name']}",
                them="it" if same else "them", reset=_listed(reset)))
        face, more, randomised = npcsql.face_back(
            self.frace, self.fsex, self.face, w, before, gear=npcplating.gear(self.race), donor=bool(self.donor()),
            plate_custom=npcplating.custom(self.plate_used()) and not self.donor(),
            scale_range=(self.scale.minimum(), self.scale.maximum()))
        self.face = face
        if randomised:
            said.append(RANDOM_TYPED.format(what=_listed([npc.PART_WORDS[p] for p in randomised])))
        refused.update(more)
        return said, refused

    def _look_file_back(self, w, before):
        """The look file typed weenie `w` points at (its ClothingBase, DID 7, one of the clothing
        mod's ids), read back into the split and the plating (K25, his "a", Dec 2;
        `core.npcsaved.read_look`), so the next Save writes that same file again. Only when the
        ClothingBase was typed otherwise than the picks wrote it. One that cannot be read is said,
        never silently kept or replaced. [sentences]."""
        key = (npc.T_DID, npcsplit.CLOTHING_BASE)
        if not npcsql._touched(npcsql.props_of(w), npcsql.props_of(before), key):
            return []
        lb = npcsaved.read_look(w, self.mod_folder(), set(self.clothes.cloths))
        self.read_look = lb
        if lb is None:
            return []
        if lb.ok and lb.textures and not (npcplating.gear(self.race) and not self._creature()):
            lb.why = "it swaps plating textures, and only a Gear Knight has plating"
        own = {p for p, _m, _b in (self.sex.get("plating") or ())} if self.sex else set()
        if lb.ok and any(p not in own for p, _o in lb.textures):
            lb.why = "it swaps a texture on a part this body has no plating for"
        if not lb.ok:
            return [npcsaved.NOT_READ_TAB.format(name="It", file=lb.file, why=lb.why)]
        was = (self.split, self.split_picked, self.split_shade, self.plate)
        self.split = {k: list(v) for k, v in lb.split.items()}
        self.split_picked = {}
        shade = lb.shade if lb.shade is not None else w.props(npc.T_FLOAT).get(npcsplit.SHADE)
        self.split_shade = float(shade or 0.0)
        if lb.textures:
            self.plate = dict(self.plate or npcplating.empty(),
                              parts={p: (npcplating.TEXTURE, new) for (p, _old), new in lb.textures.items()})
        if not lb.noted:                  # no toolkit note: only if Save gives the same looks back,
            look = self.look_file(lb.cid)  # what the picks do not make kept as it is
            lost = npcsaved.lost_in(lb.text, lb.cid, tailor.dump(*look) if look else None)
            if lost:
                self.split, self.split_picked, self.split_shade, self.plate = was
                lb.why = npcsaved.NO_NOTE_LOST.format(lost=lost)
                return [npcsaved.NOT_READ_TAB.format(name="It", file=lb.file, why=lb.why)]
        return [LOOK_FILE_READ.format(file=lb.file)] + ([lb.line()] if lb.line() else [])

    def _read_back(self, got, w):
        """Set the picks `got` names (core.npcsql.changed_picks) from typed weenie `w`."""
        if "name" in got:
            self.name.setText(got["name"])
        if "class_name" in got:
            cleaned, _c = clean_class_name(got["class_name"])
            self.class_name.setText(cleaned)
            self.class_typed = bool(cleaned)
        if "level" in got and self.level.minimum() <= got["level"] <= self.level.maximum():
            self.level.setValue(got["level"])
        for key, box in (("attackable", self.attackable), ("talk", self.talk), ("give", self.give)):
            if key in got:
                box.setChecked(got[key])
        if "clothes" in got:
            self.clothes.set_rows(got["clothes"])
        if got.get("does"):
            rows, _folder = self._quest_rows()
            dsc = npcaction.describe(w, rows, self.action_names, wide=True)
            if dsc.does is not None and dsc.whole:
                d = npcaction.blank()
                for part, vals in dsc.does.items():
                    if isinstance(vals, dict) and isinstance(d.get(part), dict):
                        d[part].update(vals)
                    else:
                        d[part] = vals
                q, mine = d.get("quest") or {}, self.does.get("quest") or {}
                if str(q.get("name") or "").casefold() not in rows and q.get("name") == mine.get("name"):
                    q["hours"] = mine.get("hours", q.get("hours"))   # a quest not written yet: its hours as picked
                self.set_action(d)

    def sql_from_picks(self):
        """"From the picks": what was typed, and what is kept as typed, thrown away - asked first
        when there is any - and the SQL written again from the other tabs."""
        ed = self.sql_edit
        n = self.typed.count()
        if (n or ed.unread or ed.broken is not None) and not self.ask_from_picks(
                f"Throw away what was typed in the SQL tab{f' ({n} row' + ('s' if n != 1 else '') + ' kept as typed)' if n else ''}"
                " and write it again from the other tabs?"):
            return False
        self.sql_drop_typed()
        self._refresh_all()
        return True

    def sql_drop_typed(self):
        """Nothing kept as typed, nothing typed waiting: the box written from the picks."""
        self.typed = npcsql.Typed()
        self._typed_said = []
        self._sql_key = None
        self.sql_edit.put("")                     # typing put aside; _refresh_save writes the text
        self._show_typed()

    def _show_typed(self):
        """The line over the SQL: what typing said last, and what is kept as typed now."""
        said = list(self._typed_said)
        said += [v for k, v in self.typed.refused.items() if k in self.typed.props]   # his rule 4, each in its words
        words = self.typed.words()
        if words:
            said.append(KEPT.format(what=_listed(words), them="it" if len(words) == 1 else "them"))
        text = " ".join(said)
        self.typed_line.setText(text)
        self.typed_line.setToolTip(text)
        self.typed_line.setVisible(bool(text))
        self.stats_edited.setVisible(npcsql.STATS in self.typed.whole)
