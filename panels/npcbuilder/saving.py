"""The NPC Builder's saves: the look file's id, Save NPC, Save as a new NPC, a new NPC,
an NPC for the Quest builder's quest, Put NPC on server and Open in the Weenie panel.
A mixin of `NpcBuilder` (view.py), moved from it as it was.
"""
import os
from core.filemenu import hint
from core.pathsay import said as native
from core import npc, npcaction, npcplating, npcsplit, safewrite
from core import places as P
from core.dat import modjson, tailor
from .common import FROM_PICKS, SAVE_NPC


class Saving:
    """Saving the NPC."""

    def staging(self):
        return (self.places.get(P.STAGING) or "") if self.places is not None else ""

    def look_file_id(self):
        """The ClothingBase id a split's look file takes: the first the mod can add that
        neither the dat, the staging folder nor the mod's folder has (names only)."""
        used = set(self.clothes.cloths)
        used |= npcsplit.file_ids(self.staging())
        mod = self.places.get(P.MOD) if self.places is not None else ""
        if mod:
            used |= npcsplit.file_ids(modjson.json_dir(mod))
        try:
            return tailor.next_id(used)
        except tailor.TailorError:
            return 0

    def look_file(self, cid):
        """(ClothingBase, note) the split and the plating are saved as under `cid`, or
        None with neither."""
        if not self.has_look_file() or not cid:
            return None
        shade = npcsplit.shade_of(self.split, self.split_shade, self.set_members)
        tex = self.plating_swaps()
        return (npcsplit.cloth(cid, self.face["body"], self.split, npcplating.models(self.sex, tex), tex),
                npcsplit.note(self.name.text().strip(), cid, self.face["body"], self.fsex["base"], shade))

    # ---- saving --------------------------------------------------------------------
    def saved_wcid(self):
        """The WCID of the file the NPC on screen was saved to, or None (not saved, or saved
        into a project that is not the current one: that Save is a new NPC's)."""
        if self.saved_here is None:
            return None
        project, _folder, _why = npc.where_to(self.projects)
        return self.saved_here[1] if project is not None and self.saved_here[2] == project.name else None

    def save(self):
        """"Save as a new NPC": write the NPC as a new file in the current project (core.npc.save_new)."""
        return self._save(False)

    def save_again(self):
        """"Save": the file this NPC was saved to is written again under its own WCID
        (core.npc.save_again); an NPC not saved yet is saved as a new one."""
        return self._save(True)

    def _save(self, again):
        if self.face is None:
            return None
        if self.editing is None and self.sql_edit.flush() is not None:
            # typing that does not read is on nothing: nothing is written
            why = ("Not saved: the SQL tab's text does not read as a weenie - fix it there, or press "
                   f"\"{FROM_PICKS}\" to write it again from the other tabs.")
            self.saved.setText(why)
            self.saved.setToolTip(why)
            return None
        again = again and self.saved_wcid() is not None
        # the number on screen: Save says so when it cannot take it. An NPC saved already shows its own
        # number, which a new NPC never takes: that one claims nothing
        shown = None if self.saved_wcid() is not None else getattr(self, "shown_wcid", None)
        before = self.saved_look
        self.saved_look = None
        look_path = None
        look_before = None                 # the bytes of a look file that was there before this save
        try:
            made = None
            cid = self.look_file_id() if self.has_look_file() else 0
            if again and cid and before is not None and os.path.isfile(
                    os.path.join(self.staging() or "", modjson.file_name(before[0]))):
                cid = before[0]                    # the look file this NPC was saved with: written again, not a second one
            if cid:
                # the look file first, into the staging folder alone (never the mod's): the
                # NPC is not written if it cannot be, and it is taken away if the NPC is not
                cloth, note = self.look_file(cid)
                where = self.staging()
                if not where:
                    raise npc.NpcError("Not saved: set Folders ▸ Template staging folder for the split's look file.")
                if tailor.same_folder(where, self.places.get(P.MOD)):
                    raise npc.NpcError("Not saved: the Template staging folder is the clothing mod's own, and "
                                       "the look file is never written where the server reads it.")
                target = os.path.join(where, modjson.file_name(cid))
                try:
                    with open(target, "rb") as fh:
                        look_before = fh.read()
                except OSError:
                    look_before = None
                look_path = tailor.save(where, cloth, note)
            if again:
                path, wcid, name = npc.save_again(self.projects, self.saved_here[0], self.saved_here[1],
                                                  lambda w: self.make(w, cid or None), self.lookups)
            else:
                path, wcid, name = npc.save_new(self.projects, lambda w: self.make(w, cid or None), self.lookups)
            made = path
        except npc.NpcError as err:
            self.saved.setText(str(err))
            self.saved.setToolTip(str(err))
            return None
        except Exception as err:          # noqa: BLE001 - "not written", said
            self.saved.setText(f"Not saved: {err}")
            self.saved.setToolTip(f"Not saved: {err}")
            return None
        finally:
            if look_path and made is None:
                # only a look file this save made is taken away; one that was there (an
                # earlier save's, its id reused) is put back as it was
                try:
                    if look_before is None:
                        os.remove(look_path)
                    else:
                        safewrite.write_bytes(look_path, look_before)
                except OSError:
                    pass
        self.saved_path = path
        self.saved_here = (path, wcid, name)
        if look_path:
            self.saved_look = (cid, self.name.text().strip(), self.race["id"] if self.race else None,
                               self.sex["id"] if self.sex else None)
        who = self.name.text().strip()
        said = f"Saved as WCID {wcid} (\"{who}\") in project {name}: {native(path)}"
        note = "" if again else npc.taken_note(self.projects, shown, wcid)
        if note:
            said = note + " " + said
        if look_path:
            said += f"; its look file: {native(look_path)}"
        quests = self.action_save_quests(self.action_result())
        if quests:
            said += "; " + "; ".join(quests)
        self.saved.setText(said)
        self.saved.setToolTip(said)
        self.open_btn.setEnabled(True)
        self.new_discard()                        # the NPC stays open as saved; "New NPC" is the blank one
        self._refresh_who()
        self._refresh_put()
        self._back_to_quest(wcid, path)
        return path

    def new_npc(self):
        """"New NPC": a blank NPC - the Name box, the class name, what it does and what was saved
        emptied, the race, head, outfit and colours back to the first race's - asking first when this
        one has changes not saved. False when he says no."""
        if self.editing is not None and not self.stop_editing():
            return False
        work = self.new_unsaved()
        if work and not self.confirm("New NPC", f"{work[0][0].upper() + work[0][1:]}. Forget it and start a "
                                                "blank NPC?"):
            return False
        self.sql_drop_typed()                     # what was typed in the SQL tab is this NPC's: gone with it
        self.saved_here = None
        self.saved_path = None
        self.saved.setText("")
        self.saved.setToolTip("")
        self.open_btn.setEnabled(False)
        self.set_action(npcaction.blank())
        self.kill_creatures = []
        self.name.setText("")
        self._blank_look()
        self.new_discard()
        self._refresh_who()
        self._refresh_put()
        return True

    def _blank_look(self):
        """"New NPC" is blank all through: the
        outfit and weapon taken off, the first race and its default face, no palette picked from
        any palette, the stats' stock NPC the first of its list. "Save as a new NPC" is what
        keeps a look."""
        if self.cat is None:
            return
        self.clothes.set_rows([])
        self.any_mode = False
        self.race = None                          # a different race, so no sex or head is kept
        self._set_race(next(iter(self.cat)))
        self._fill_races()
        self._fill_stats()
        self.race_said.setText("")
        self.race_said.hide()
        self._refresh_all()

    # ---- an NPC for the Quest builder's quest ---------------------
    def new_npc_for(self, req):
        """The hand-off's `send_new_npc`: a blank NPC (asking first, as "New NPC" does, when
        the one on screen has changes), made for the Quest builder's quest - said over the
        tabs - and sent back there once saved. What it did, in words."""
        if not self.new_npc():
            return "the NPC Builder kept the NPC it had (not saved yet): no NPC was started for the quest"
        self.for_quest = {"quest": str(req.get("quest") or ""), "project": str(req.get("project") or "")}
        q = self.for_quest["quest"]
        self.for_quest_line.setText(
            (f"Making an NPC for the quest {q}" if q else "Making an NPC for a new quest")
            + " in Encounters' Quest builder" + (f" (project {self.for_quest['project']})"
                                                 if self.for_quest["project"] else "")
            + f". Save it ({hint(SAVE_NPC)}) and it goes back there as the quest's NPC.")
        self.for_quest_line.setToolTip(self.for_quest_line.text())
        self.for_quest_row.show()
        self.tabs.setCurrentWidget(self.look_page)
        return "a blank NPC is started for " + (f"the quest {q}" if q else "a new quest")

    def _back_to_quest(self, wcid, path):
        """An NPC made for the Quest builder's quest, saved: sent back there (it shows itself)."""
        if self.for_quest is None or self.handoff is None:
            return None
        self.for_quest = None
        self.for_quest_row.hide()
        return self.handoff.send_npc_made({"wcid": wcid, "path": path, "name": self.name.text().strip()})

    def cancel_for_quest(self):
        """"Cancel: back to the Quest builder": no NPC sent; this one stays here as it is."""
        if self.for_quest is None:
            return None
        self.for_quest = None
        self.for_quest_row.hide()
        return self.handoff.send_npc_made({"cancelled": True}) if self.handoff is not None else None

    def _put_blocked(self):
        """Why "Put on server" cannot be used now, in plain words, or "" when it can."""
        mod = self.places.get(P.MOD) if self.places is not None else ""
        if self.saved_look is not None and (self.saved_look[2], self.saved_look[3]) != (
                self.race["id"] if self.race else None, self.sex["id"] if self.sex else None):
            self.saved_look = None           # another race or sex: that look file is not this NPC's
        if self.saved_look is None:
            return "Save an NPC with split colours or plating textures first"
        if not os.path.isfile(os.path.join(self.staging(), modjson.file_name(self.saved_look[0]))):
            return (f"The staged look file, {modjson.file_name(self.saved_look[0])}, is not there any more: "
                    "save the NPC again")
        if not mod or not os.path.isdir(mod):
            return f"The clothing mod's folder is not set: {P.hint(P.MOD)}"
        return ""

    def _refresh_put(self):
        why = self._put_blocked()
        self.put_btn.setEnabled(not why)
        self.put_btn.setToolTip(why or "Copy the look file into the clothing mod's folder, where the server "
                                       "reads it at once. Asks first.")

    def put_on_server(self):
        """Copy the saved look file into the mod's folder, after he has seen where it goes and agreed.
        The one place the NPC Builder writes there."""
        try:
            why = self._put_blocked()
            if why:
                said = f"Not put on the server: {why}"
            else:
                cid, name, _r, _s = self.saved_look
                mod, file = self.places.get(P.MOD), modjson.file_name(cid)
                was = tailor.state(self.staging(), mod, cid)
                text = (f"Copy {file} (\"{name}\", ClothingBase 0x{cid:08X}) into\n{modjson.json_dir(mod)}\n\n"
                        + ("That folder is not there yet: it is made, as the mod reads only its json folder.\n\n"
                           if not os.path.isdir(modjson.json_dir(mod)) else "")
                        + ("It replaces the file the server has now. " if was == "differs from the server's" else "")
                        + "The server reads it at once.\nTo take it back: delete " + file + " from that folder, then "
                        "type @clear-clothing-cache in game (the server does not notice a deleted file by itself).\n\n"
                        "Put it on the server?")
                if was == "on the server":
                    said = f"{file} is already on the server as staged"
                elif not self.confirm("Put on server", text):
                    said = "Not put on the server"
                else:
                    said = f"{file} put on the server: {tailor.publish(self.staging(), mod, cid)}"
        except (tailor.TailorError, OSError) as exc:
            said = f"Not put on the server: {exc}"
        self.saved.setText(said)
        self.saved.setToolTip(said)
        self._refresh_put()
        return said

    def open_saved(self):
        if not self.saved_path or self.handoff is None:
            return None
        got = self.handoff.send_open_file(self.saved_path)
        if isinstance(got, str) and got:
            self.saved.setText(got)
        return got
