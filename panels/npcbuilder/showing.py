"""The NPC Builder's NPC shown: the 3D view, the Who box and the SQL tab brought up
to date, and the weenie made from the picks.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
import time
from core.filemenu import hint
from core.pathsay import said as native
from core import npc, places, npcanekshay, npcaction, npcclothes, npcplating, npcsplit, npcsql
from core.look3d import LookView
from core.dat import dress, modjson
from core.enums._generated import ENUMS
from core.weenie.identity import clean_class_name, suggest_class_name
from .plating import PLATING_BLOCKS
from .common import (WCID_TIP_NEW, WCID_TIP_SAVED, NO_DAT, READING, SQL_HINT, REPLACED, SAVE_NPC, _words, _no_time,
                     _listed)


class Showing:
    """The NPC shown and made."""
    # a saved stock NPC's own outfit, {cid, template, shade}: a ClothingBase of the dat's (savedtab.py)
    own_outfit = None

    # ---- showing ---------------------------------------------------------------------
    def say(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def _refresh_all(self):
        ready = self.face is not None and self.cat is not None
        if not self._dat():
            self.say(NO_DAT)
        elif self.cat is None:
            self.say(self.read_said or READING)
        else:
            _p, _f, why = npc.where_to(self.projects)
            self.say(why or f"Pick a race and a face; {hint(SAVE_NPC)} saves the NPC.")
        for w in (self.body_page, self.look_page):
            w.setEnabled(ready)
        self._roll_refresh()                                 # the Roll block's ticks, greyed or not (roll.py)
        if not ready:
            self.warning_lines = []
            self.spawn.setText("")
            self.warn.setText("")
            self._refresh_who()
            return
        self._fill_races()
        self._fill_sexes()
        self._fill_steps()
        self._fill_face()
        self._fill_colours()
        self._fill_face_pics()
        creature = self._creature()
        self.spawn.setText(npcanekshay.spawn_words(self.face) if creature else npc.spawn_words(self.face))
        ws = [] if creature else npc.warnings(self.frace, self.fsex, self.face if not self.donor() else
                                              dict(self.face, body=self.fsex["setup"]))
        self.warning_lines = ws                   # real warnings: the tabs' Inspector shows these unasked
        self.warn.setText("\n".join(ws))
        self.warn.setToolTip("\n".join(ws))
        words = f"{self.race['name']} {self.sex['name'].lower()}"
        if len(self.body_choices) > 1:
            words += ", " + next((n for sid, n in self.body_choices if sid == self.face["body"]), "")
        if self.clothes.race != self.race["id"]:
            self.clothes.set_stock(self.stock or [], self.race["id"])      # this race's NPCs first
        self.clothes.set_body(self.face["body"], self._untried())
        held = [self.clothes.item_words(k) for k, (st, _w) in enumerate(self.clothes.status)
                if st == npcclothes.HELD and k < len(self.clothes.rows)]
        if held:                                     # his pass 3, F12: the empty hand needs a word over the view
            said = (f"Held, not drawn here: {', '.join(held)}. The 3D view never draws a weapon or shield, so the "
                    "hand shows empty; the server gives the NPC it.")
            self.warn.setText("\n".join(filter(None, [self.warn.text(), said])))
            self.warn.setToolTip(self.warn.text())
        on = self.clothes.preview_looks()            # the worn list, and a preview over it
        worn = on if self.dressed() else []          # "Dressed" off: none of it drawn (views.py)
        words += self.worn_words(on)
        if creature:
            # the server sends a creature's own ClothingBase only while it wears no clothing or armour
            # (Creature_Networking.cs:239-240): worn things take its place
            built = npcanekshay.look(self.many_view_face())
            if worn:
                built["worn"] = worn
        else:
            built = dict(npcplating.look(self.race, self.sex, self.frace, self.fsex, self.many_view_face(),
                                         self.plate_used(),
                                         self.plating_swaps()), worn=worn)
            own = self.own_outfit
            if own and not on and self.dressed():
                # its own outfit, as the server sends a creature wearing nothing over a part
                # (Creature_Networking.cs:239-240, WorldObject_Networking.cs:918-971 at 7aab12b; open item 18)
                built["worn"] = [(own["cid"], own["template"], float(own["shade"] or 0.0))]
                words += f", in its own outfit 0x{own['cid']:08X}"
            # the split's palettes go over the face's, as ACE sends them (core.npcsplit)
            built["layers"] = list(built["layers"]) + self.split_layers()
            self._fill_split()
        self.clothes.set_blocked(PLATING_BLOCKS if self.plating_swaps() else "")
        self._fill_plating()
        look = {"setup": self.face["body"], "built": built, "scale": self.face["scale"], "words": words}
        if isinstance(self.view, LookView):
            self.view.set_look(look)
        self.looked.emit(look)
        self.pic_timer.start()
        self._fit_tabs()
        self._fit_face()
        self._refresh_who()

    def _untried(self):
        """Why clothes on this body are not yet tried in game, or "": a Gear Knight's, or
        a body the server dresses as its base heritage's (dress.FALLBACK,
        Creature_Networking.cs:52-108)."""
        body = self.face["body"]
        if self._creature():
            return ("Clothes on an Anekshay are not yet tried in game. Clothing or armour worn takes the place of "
                    "its own look: the server draws an Anekshay's own colours only while it wears no clothing or armour, and a "
                    "part nothing covers as the bare body. A weapon or shield held leaves it as it is.")
        if self.race["id"] == npc.GEARKNIGHT:
            return "Clothes on a Gear Knight are not yet tried in game: what is drawn is what the dressing gives."
        if body in dress.FALLBACK:
            return ("Clothes on this body are not yet tried in game: the server dresses it as its race's "
                    "usual body, and what is drawn is what that gives.")
        return ""

    def _refresh_who(self):
        kept = self.saved_wcid()
        typed = self.typed_wcid
        wcid = self.wcid_now()
        self.shown_wcid = wcid             # the number on screen: Save says so when it cannot take it
        project, _folder, why = npc.where_to(self.projects)
        if kept:
            self.wcid.setText(f"{kept}: saved in project {project.name}'s NPCs; \"Save\" writes it again")
        elif typed:
            self.wcid.setText(f"{typed}: typed by hand" + (f"; Save writes it into project {project.name}'s NPCs"
                                                           if project is not None else f"; {why}"))
        elif wcid is None:
            self.wcid.setText(why or "No free WCID in the current project's ranges.")
        else:
            self.wcid.setText(f"{wcid}: the next free in project {project.name}'s NPCs")
        if not self.wcid_edit.hasFocus() or not self.wcid_edit.isModified():
            self.wcid_edit.setText(str(wcid) if wcid else "")
            self.wcid_edit.setModified(False)
        self.wcid_edit.setToolTip((WCID_TIP_SAVED if kept else WCID_TIP_NEW).format(now=self.wcid.text()))
        warn = " ".join(npc.wcid_warnings(self.projects, typed)) if typed else ""
        self.wcid_warn.setText(warn)
        self.wcid_warn.setToolTip(warn)
        self.wcid_warn.setVisible(bool(warn))
        self.wcid_short.setToolTip(self.wcid.text())
        if not self.class_typed:
            self.filling = True
            try:
                self.class_name.setText(suggest_class_name("", wcid or 0, self.name.text()) if self.name.text()
                                        else "")
            finally:
                self.filling = False
        _v, said = self.creature_type()
        self.ctype.setText(said)
        self.ctype.setToolTip("CreatureType (int 2): what slayer weapons and monsters' allies go by; "
                              "nothing about the look reads it. " + said)
        self._refresh_save()

    def stock_weenie(self, wcid):
        """The stock NPC's parsed weenie, read the first time it is wanted; None if it
        cannot be."""
        if not wcid:
            return None
        if wcid not in self.stock_weenies:
            from core import baselib
            from core.weenie.sqlread import SqlParseError, parse
            try:
                text = baselib.open().text("weenies", str(wcid))
                self.stock_weenies[wcid] = parse(text) if text else None
            except (baselib.Missing, SqlParseError):
                self.stock_weenies[wcid] = None
        return self.stock_weenies[wcid]

    def who(self):
        return {"name": self.name.text().strip(), "class_name": self.class_name.text().strip()
                if self.class_typed else "", "level": self.level.value(),
                "attackable": self.attackable.isChecked(), "talk": self.talk.isChecked(),
                "give": self.give.isChecked()}

    def make(self, wcid, look_id=None, name=None, face=None, does=None, typed=True):
        """The weenie under this WCID, as it would be saved; with a split, its look file's
        rows under `look_id` (the next free ClothingBase when not given). A copy of the
        Many tab's batch (many.py) gives its own `name` (its class name then built from
        it), `face` and `does` (a core.npcaction.Action). What typing in the SQL tab keeps is
        laid over it (core/npcsql.py; every Many copy too, his rule 10 (a)) unless `typed`
        is False: with nothing kept, the weenie the picks make, unchanged."""
        w = self._make(wcid, look_id, name, face, does)
        return npcsql.lay(self.typed, w) if typed and self.typed else w

    def _make(self, wcid, look_id=None, name=None, face=None, does=None):
        who = self.who()
        if name is not None:
            who["name"], who["class_name"] = name, ""
        if who["class_name"]:
            who["class_name"], _c = clean_class_name(who["class_name"])
        face = self.face if face is None else face
        extra = ()
        if self.has_look_file():
            cid = self.look_file_id() if look_id is None else look_id
            if cid:
                extra = npcsplit.rows(cid, npcsplit.shade_of(self.split, self.split_shade, self.set_members))
        w = npc.new_weenie(wcid, who, self.race, self.sex, face,
                              self.stock_weenie(self.stats.currentData()),
                              when=time.strftime("%Y-%m-%d %H:%M:%S"), outfit=self.clothes.rows,
                              creature_type=self.creature_type()[0], look_file=extra,
                              look_rows=npcplating.rows(self.race, self.sex, self.frace, self.fsex, face,
                                                        self.plate_used()) if npcplating.gear(self.race) else None)
        if does is not None:
            return npcaction.apply(w, does)       # a copy of the batch: its own quest names
        return npcaction.apply(w, self.action_result())        # what it does (npcaction.py): nothing when nothing is filled in

    def creature_type(self):
        """(the race's own CreatureType or None, words for the Who box)."""
        if self.race is None:
            return None, ""
        names = {v: k for k, v in ENUMS["CreatureType"].items()}
        counts = self.types.get(self.race["id"]) or {}
        value, n, total = npc.race_creature_type(counts, self.race["id"])
        if self.race["id"] in npc.CHOSEN_CREATURE_TYPES:
            said = f"{_words(names.get(value, str(value)))} ({value}), his pick for {self.race['name']}"
            return value, said + (f"; {n:,} of the {total:,} stock {self.race['name']} NPCs have it"
                                  if total else "")
        if not self.types:
            return None, "Read with the stock NPCs."
        if value is not None:
            return value, (f"{_words(names.get(value, str(value)))} ({value}), as {n:,} of the {total:,} "
                           f"stock {self.race['name']} NPCs have")
        if total == 0:
            return None, f"None written: Base ACE has no stock {self.race['name']} NPC to take it from"
        spread = ", ".join(f"{_words(names.get(k, str(k))) if k is not None else 'none'} {c:,}"
                           for k, c in sorted(counts.items(), key=lambda kv: -kv[1]))
        return None, (f"None written: the {total:,} stock {self.race['name']} NPCs do not agree ({spread})"
                      if total > 1 else f"None written: Base ACE has only one stock {self.race['name']} NPC")

    def _refresh_save(self):
        ok = self.face is not None and self.cat is not None
        ed = self.sql_edit
        project, _folder, why = npc.where_to(self.projects)
        may = ok and project is not None and bool(self.name.text().strip()) and ed.broken is None
        self.save_btn.setEnabled(may)
        self.again_btn.setEnabled(may)
        # typed into only while there is an NPC
        ed.set_editable(ok)
        ed.hint = SQL_HINT
        if not ok:
            if not self._sql_applying:
                ed.put("")
            self._show_typed()
            return
        if self._new_base is None:
            self._new_base = self._new_key()      # the NPC as it begins: what a typed name is measured from
        self.give_name.setVisible(not self.name.text().strip())    # a name is there: the reminder goes
        wcid = self.wcid_now() or 0
        cid = self.look_file_id() if self.has_look_file() else 0
        self.look_line.setVisible(bool(cid))
        if cid:
            mod = self.mod_folder()
            said = (f"The split colours and plating textures are written as a look file, {modjson.file_name(cid)}, "
                    + (f"into {native(modjson.json_dir(mod))}, where the server reads it, once the NPC is saved."
                       if mod else f"into the clothing mod's folder, which is not set: {places.hint(places.MOD)}. "
                       "The NPC is not saved without it."))
            self.look_line.setText(said)
            self.look_line.setToolTip(said)
        try:
            base = self.make(wcid, cid or None, typed=False)
            if self.typed and not self._sql_applying:
                gone = npcsql.replaced(self.typed, base)      # a pick changed since: the pick wins
                if gone:
                    self._typed_said = [REPLACED.format(
                        what=_listed(gone), was="were" if len(gone) > 1 or gone[0] in ("stats", "emotes") else "was",
                        source=self._changed_by(gone))]
            text = self._sql_write(npcsql.lay(self.typed, base) if self.typed else base)
        except Exception as err:          # noqa: BLE001 - said in the panel, never raised out of a slot
            text = f"-- could not be written: {err}"
        if not self._sql_applying:
            if ed.unread or ed.broken is not None:
                ed.blocked(False)          # typing not read yet stands; the line says the picks moved
            elif self._sql_key is not None and _no_time(text) == self._sql_key:
                pass                       # what he typed, read: left as he typed it
            else:
                self._sql_key = None
                if text != ed.text():
                    ed.put(text)
        self._show_typed()
        does = self.action_result()
        self._action_refresh_save(does)
        self.attack_warn.setVisible(self.attackable.isChecked() and not does.empty)
        self.many_refresh()              # the Many tab's copies follow the NPC (many.py), while shown
