"""The NPC Builder's saves: the look file's id, Save, Save as… and an NPC for the Quest
builder's quest. An NPC's look file is
written into the mod's folder, live on the server, once the NPC itself is saved.
A mixin of `NpcBuilder` (view.py), moved from it as it was.

**The WCID box** beside the name. Filled with the number Save takes (`wcid_now`). A number typed and
committed (Enter, or leaving the box) before the first save is the one Save writes under
(`typed_wcid`, `core.npc.save_new(wcid=…)`), warned of beside the box and never refused
(`core.npc.wcid_warnings`: outside the project's ranges, another weenie of the project, Base ACE's);
the box cleared goes back to the next free. Once saved, a new number opens the shell's Rename…
window through the hand-off (`send_rename_weenie(path, wcid)`), with that number in it and what will
change listed; renamed, the NPC follows its file (`core.weenie.rename.moved_to`), and cancelled or
refused, the old number is put back.
"""
import os
from core.filemenu import hint
from core.pathsay import said as native
from core import emotefiles, npc, npcplating, npcsaved, npcsplit, saveasks
from core import places as P
from core.dat import modjson, tailor
from core.weenie import rename as RN
from core.weenie.identity import wcid_in_filename
from .common import FROM_PICKS, SAVE_NPC, WCID_NOT_NUMBER, WCID_NOT_RENAMED


class Saving:
    """Saving the NPC."""
    typed_wcid = None          # a WCID typed in the box before the first save: the one Save takes
    _wcid_busy = False

    # ---- the WCID box ----------------------------------------------------------------
    def wcid_now(self):
        """The WCID shown and written: the file's own once saved, else the one typed in the box,
        else the project's next free for NPCs; None when there is none."""
        return self.saved_wcid() or self.typed_wcid or npc.next_wcid(self.projects)

    def _wcid_said(self, text):
        self.saved.setText(text)
        self.saved.setToolTip(text)

    def wcid_committed(self):
        """The WCID box committed (Enter, or the box left): before the first save the number is kept
        for Save; once saved, a new number is the Rename… window's (see the docstring). What it did,
        in words, or ""."""
        if self._wcid_busy:
            return ""                          # the Rename… window taking the focus commits the box again
        text = self.wcid_edit.text().strip()
        kept = self.saved_wcid()
        if not text and not kept:
            self.typed_wcid = None             # cleared: the next free again
            self.wcid_edit.setModified(False)
            self._refresh_who()
            return ""
        try:
            n = int(text, 0)
        except ValueError:
            n = 0
        if n <= 0:
            self._wcid_said(WCID_NOT_NUMBER)
            self.wcid_edit.setModified(False)
            self._refresh_who()
            return WCID_NOT_NUMBER
        if not kept:
            self.typed_wcid = None if n == npc.next_wcid(self.projects) and self.typed_wcid is None else n
            self.wcid_edit.setModified(False)
            self._refresh_who()
            return ""
        self.wcid_edit.setModified(False)
        if n == kept:
            self._refresh_who()
            return ""
        return self._rename_to(n)

    def _rename_to(self, n):
        """A saved NPC's new WCID: the shell's Rename… window over its file, that number in it."""
        old = self.saved_here[0]
        said = ""
        self._wcid_busy = True
        try:
            said = self.handoff.send_rename_weenie(old, n) if self.handoff is not None else ""
        finally:
            self._wcid_busy = False
        new = RN.moved_to(old)
        if new and os.path.isfile(new) and not os.path.isfile(old):
            wcid = wcid_in_filename(os.path.basename(new)) or n
            self.saved_here = (new, wcid, self.saved_here[2])
            self.saved_path = new
            self.saved_stamp = saveasks.stamp(new)
            self._wcid_said(said or f"Renamed to {os.path.basename(new)}")
        else:
            self._wcid_said(WCID_NOT_RENAMED.format(wcid=self.saved_here[1], why=said or "nothing was renamed."))
        self._refresh_who()
        return said

    def mod_folder(self):
        """The clothing mod's folder, or "" with none set: where an NPC's look file is saved."""
        return (self.places.get(P.MOD) or "") if self.places is not None else ""

    def look_file_id(self, fresh=False):
        """The ClothingBase id a split's look file takes: the look file read back from the
        NPC's SQL (K25, his "a", Dec 2: `read_look`), so Save writes that same file again -
        unless `fresh` (Save as…) - else the first the mod can add that neither the
        dat nor the mod's folder has (names only)."""
        lb = self.read_look
        if not fresh and lb is not None and lb.ok:
            return lb.cid
        used = set(self.clothes.cloths)
        mod = self.mod_folder()
        if mod:
            used |= npcsplit.file_ids(modjson.json_dir(mod))
        try:
            return tailor.next_id(used)
        except tailor.TailorError:
            return 0

    def look_file(self, cid):
        """(ClothingBase, note) the split and the plating are saved as under `cid`, or
        None with neither. Under the id read back, what that file holds beside what the picks
        make is put back around it as it was."""
        if not self.has_look_file() or not cid:
            return None
        shade = npcsplit.shade_of(self.split, self.split_shade, self.set_members)
        tex = self.plating_swaps()
        cloth = npcsplit.cloth(cid, self.face["body"], self.split, npcplating.models(self.sex, tex), tex)
        lb = self.read_look
        if lb is not None and lb.ok and lb.cid == cid:
            cloth = npcsaved.with_kept(cloth, lb.kept)
        return (cloth, npcsplit.note(self.name.text().strip(), cid, self.face["body"], self.fsex["base"], shade))

    # ---- saving --------------------------------------------------------------------
    def saved_wcid(self):
        """The WCID of the file the NPC on screen was saved to, or None (not saved, or saved
        into a project that is not the current one: that Save is a new NPC's)."""
        if self.saved_here is None:
            return None
        project, _folder, _why = npc.where_to(self.projects)
        return self.saved_here[1] if project is not None and self.saved_here[2] == project.name else None

    def save(self):
        """"Save as…": write the NPC as a new file in the current project (core.npc.save_new)."""
        return self._save(False)

    def save_again(self):
        """"Save": the file this NPC was saved to is written again under its own WCID
        (core.npc.save_again); an NPC not saved yet is saved as a new one."""
        return self._save(True)

    def _save(self, again):
        if self.face is None:
            return None
        if self.sql_edit.flush() is not None:
            # typing that does not read is on nothing: nothing is written
            why = ("Not saved: the SQL tab's text does not read as a weenie - fix it there, or press "
                   f"\"{FROM_PICKS}\" to write it again from the other tabs.")
            self.saved.setText(why)
            self.saved.setToolTip(why)
            return None
        asked_again = again
        again = again and self.saved_wcid() is not None
        # the number on screen: Save says so when it cannot take it. An NPC saved already shows its own
        # number, which a new NPC never takes: that one claims nothing
        shown = None if self.saved_wcid() is not None else getattr(self, "shown_wcid", None)
        before = self.saved_look
        self.saved_look = None
        look_path = None
        plans = []
        try:
            cid = self.look_file_id(fresh=not asked_again) if self.has_look_file() else 0
            if again and cid and before is not None and self.mod_folder() and os.path.isfile(
                    os.path.join(modjson.json_dir(self.mod_folder()), modjson.file_name(before[0]))):
                cid = before[0]                    # the look file this NPC was saved with: written again, not a second one
            look = None
            if cid:
                # the look file goes into the mod's folder, live on the server - but only once the NPC is
                # saved: the NPC is not written if there is no mod folder to put it in
                if not os.path.isdir(self.mod_folder()):
                    raise npc.NpcError("Not saved: set Folders ▸ Clothing mod folder: the split's look file "
                                       "is saved into it, live on the server." if not self.mod_folder() else
                                       f"Not saved: the clothing mod's folder is not there: {self.mod_folder()}")
                look = self.look_file(cid)
            stop = self._asks_first(again, cid, look)
            if stop:
                self.saved_look = before          # nothing was written: the look file it had is still its own
                self.saved.setText(stop)
                self.saved.setToolTip(stop)
                return None
            if again:
                path, wcid, name = npc.save_again(self.projects, self.saved_here[0], self.saved_here[1],
                                                  lambda w: self.make(w, cid or None), self.lookups, plans=plans)
            else:
                path, wcid, name = npc.save_new(self.projects, lambda w: self.make(w, cid or None), self.lookups,
                                                plans=plans, wcid=self.typed_wcid)
        except npc.NpcError as err:
            self.saved.setText(str(err))
            self.saved.setToolTip(str(err))
            return None
        except Exception as err:          # noqa: BLE001 - "not written", said
            self.saved.setText(f"Not saved: {err}")
            self.saved.setToolTip(f"Not saved: {err}")
            return None
        look_problem = ""
        if self.has_look_file() and not cid:
            look_problem = ("no ClothingBase id is free (the dat and the mod's folder use every one), so no look "
                            "file was made and the NPC has none")
        elif look is not None:
            try:
                look_path = tailor.save_live(self.mod_folder(), *look)
            except (tailor.TailorError, OSError) as err:
                look_problem = f"{modjson.file_name(cid)} could not be written: {getattr(err, 'strerror', None) or err}"
        self.look_failed = bool(look_problem)     # the NPC is not settled until its look file is on the server
        self.saved_stamp = saveasks.stamp(path)   # Save asks before going over it once something else changes it
        if look_path:
            self.look_written = (look_path, tailor.dump(*look))
        self.saved_path = path
        self.saved_here = (path, wcid, name)
        self.typed_wcid = None                    # the file's own now
        if look_path and self.read_look is not None and self.read_look.cid != cid:
            self.read_look = None                 # saved as a new NPC with a look file of its own
        if look_path:
            self.saved_look = (cid, self.name.text().strip(), self.race["id"] if self.race else None,
                               self.sex["id"] if self.sex else None)
        who = self.name.text().strip()
        said = f"Saved as WCID {wcid} (\"{who}\") in project {name}: {native(path)}"
        note = "" if again else npc.taken_note(self.projects, shown, wcid)
        if note:
            said = note + " " + said
        if look_path:
            said += f"; its look file, on the server: {native(look_path)}"
        elif self.read_look is not None and not self.read_look.ok:
            said += "; it " + self.read_look.said()       # K25: never kept or replaced without a word
        if look_problem:
            said = (f"Look file NOT saved to the server: {look_problem}. The NPC itself was saved, but it "
                    f"points at a look that is not on the server. Save again tries again. "
                    + said.replace("Saved as WCID", "Written as WCID", 1))
        said += self._es_line(plans)
        quests = self.action_save_quests(self.action_result())
        if quests:
            said += "; " + "; ".join(quests)
        self.saved.setText(said)
        self.saved.setToolTip(said)
        self.new_discard()                        # the NPC stays open as saved
        self._refresh_who()
        self._back_to_quest(wcid, path)
        return path

    def own_looks(self):
        """[(path, text)] of the look files that are this NPC's own as they are: the one it last
        wrote, and the one its SQL points at as read back (K25). Save goes over these unasked."""
        lb = self.read_look
        return [o for o in (self.look_written, (lb.path, lb.text) if lb is not None and lb.ok else None) if o]

    def _asks_first(self, again, cid, look):
        """Save's two questions, asked before
        anything is written: the NPC's own file changed on disk since this NPC last wrote it, and
        a look file there that is a different look. "" to go on, else the line saying what was
        left as it was."""
        if again and saveasks.changed(self.saved_here[0], self.saved_stamp):
            if self.ask_changed(self.saved_here[0]) != saveasks.OVER:
                return saveasks.NOT_SAVED_CHANGED.format(file=native(self.saved_here[0]))
        if look is not None:
            target = os.path.join(modjson.json_dir(self.mod_folder()), modjson.file_name(cid))
            if saveasks.other_look(target, tailor.dump(*look), self.own_looks()) \
                    and self.ask_other_look(target) != saveasks.OVER:
                return saveasks.NOT_SAVED_OTHER.format(file=native(target))
        return ""

    @staticmethod
    def _es_line(plans):
        """"; ..." for the NPC's EmoteScript copy when Save did not simply write nothing: said
        as the Weenie panel's save says it (core/emotefiles.py), else ""."""
        said = ""
        for p in plans:
            name = os.path.join(emotefiles.FOLDER, os.path.basename(p.path))
            if p.error:
                said += f"; {name} could not be written: {p.error}"
            elif p.said():
                said += "; " + p.said()
        return said

    # ---- an NPC for the Quest builder's quest ---------------------
    def new_npc_for(self, req):
        """A new NPC's tab made for the Quest builder's quest (`Frame.new_npc_sent`): said over the
        tabs, and sent back there once saved. What it did, in words."""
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
