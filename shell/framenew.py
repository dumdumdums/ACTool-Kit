"""+ New and its windows: the rows `new_rows` lists, Weenie… (`new_weenie`), NPC… (`new_npc`,
`new_npc_sent`), Scripted fight… (`new_fight`), Quest…, Quest row…, Event…, Treasure table…,
Recipe… and AoE hot spots…, the Rename… window's question (`_ask_rename_weenie`), and a weenie
opened as a weenie tab for a tab that asks (`_open_weenie_tab`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from PySide6.QtGui import QAction

from core import panes as P
from core.services import hand

from .framewords import (NEW_WEENIE, NEW_PROJECT, NEW_WEENIE_TIP, NEW_PROJECT_TIP, NEW_LATER, NEW_FOLDER,
                         NOT_MADE, NEW_FIGHT, FIGHT_OWNER, NEW_FIGHT_TIP, FIGHT_EMPTY, FIGHT_SAVED, FIGHT_ASK,
                         FIGHT_EMPTY_WORDS, FIGHT_SAVED_WORDS, FIGHT_NOT_MADE, NEW_QUEST, QUEST_OWNER,
                         QUEST_PART, NEW_QUEST_TIP, NO_QUEST_TIP, QUEST_NOT_MADE, QUEST_NPC_WINDOW,
                         QUEST_NPC_CANCELLED, QUEST_NONE_WAITING, QUEST_OPENED, NEW_ROW, ROW_OWNER, ROW_PART,
                         NEW_ROW_TIP, NO_ROW_TIP, ROW_NOT_MADE, NEW_EVENT, EVENT_PART, NEW_EVENT_TIP,
                         NO_EVENT_TIP, EVENT_NOT_MADE, NEW_TREASURE, TREASURE_OWNER, TREASURE_PART,
                         NEW_TREASURE_TIP, NO_TREASURE_TIP, TREASURE_NOT_MADE, NEW_RECIPE, RECIPE_OWNER,
                         RECIPE_PART, NEW_RECIPE_TIP, NO_RECIPE_TIP, RECIPE_NOT_MADE, WEENIE_OWNER, NEW_NPC,
                         NPC_OWNER, NEW_NPC_TIP, NPC_NOT_MADE, NO_NPC_TAB, NPC_STARTED, NEW_ES, NEW_ES_TIP,
                         NEW_AOE, AOE_OWNER, AOE_TITLE, NEW_AOE_AFTER, NEW_AOE_TIP, NO_AOE_TIP, NO_AOE_TAB,
                         NOT_OPENED, OUTLINE_OWNER)


class FrameNew:
    """+ New: the frame's part."""

    def _open_weenie_tab(self, path, base=None):
        """A weenie's file (or Base ACE's `base`) opened as a weenie tab, or shown: its tab id."""
        return self.open_item(WEENIE_OWNER, path or "", base=None if path else base)

    def _ask_new_fight(self):
        """Which start a new scripted fight takes: FIGHT_EMPTY, FIGHT_SAVED, or None for Cancel."""
        from PySide6.QtWidgets import QMessageBox
        m = QMessageBox(QMessageBox.Question, "Scripted fight", FIGHT_ASK, parent=self)
        empty = m.addButton(FIGHT_EMPTY_WORDS, QMessageBox.AcceptRole)
        saved = m.addButton(FIGHT_SAVED_WORDS, QMessageBox.AcceptRole)
        m.addButton(QMessageBox.Cancel)
        m.setDefaultButton(empty)
        m.exec()
        got = m.clickedButton()
        return FIGHT_EMPTY if got is empty else FIGHT_SAVED if got is saved else None

    def new_fight(self):
        """+ New ▸ Scripted fight… and File ▸ New's row: an empty box or a saved encounter (today's
        saved encounters' window, until the Library), in a new Scripted fight tab. Its id, or None."""
        ask = getattr(self, "ask_new_fight", None) or self._ask_new_fight      # a suite answers for him
        got = ask()
        if got not in (FIGHT_EMPTY, FIGHT_SAVED):
            self.say(FIGHT_NOT_MADE)
            return None
        return self.open_item(FIGHT_OWNER, "", new={"start": got})

    def outline_sent(self, req):
        """The hand-off's "Outline" (`core.handoff.send_outline`; piece 3): that weenie's tab
        opened (its file, or one of Base ACE's by its WCID), shown on its Emotes tab's
        Outline. What it did, in words."""
        import os
        path = req.get("path")
        before = self._line.text() if hasattr(self, "_line") else ""
        if path and req.get("text") is not None:          # a weenie not saved
            tid = self.open_draft_tab(OUTLINE_OWNER, path, req["text"])
        else:
            tid = self.open_item(OUTLINE_OWNER, path) if path else self.open_item(OUTLINE_OWNER, "", base=req.get("wcid"))
        if tid is None:
            now = self._line.text() if hasattr(self, "_line") else ""
            return now if now and now != before else NOT_OPENED.format(
                file=os.path.basename(path or "") or f"WCID {req.get('wcid')}", why="no weenie tab took it")
        w = self.part_tabs[tid][1]
        if req.get("on") == "actions" and hasattr(w, "show_actions"):
            said = w.show_actions()
        else:
            said = w.show_outline() if hasattr(w, "show_outline") else ""
        if said:
            self.say(said)
        return said

    # ---- + New, and the New weenie and Rename… windows (step 2, piece 4) ----------------
    def new_rows(self):
        """+ New's rows, made once and shared with File ▸ New ▸, in the design's order: Weenie…,
        the kinds that come later (greyed), a line, Folder… (greyed) and Project…."""
        got = getattr(self, "_new_rows", None)
        if got is None:
            got = self._new_rows = []
            def row(words, tip, slot=None, data=None):
                act = QAction(words, self)
                act.setToolTip(tip)
                act.setData(data)             # the New tab knows Weenie… by it
                if slot is None:
                    act.setEnabled(False)
                else:
                    act.triggered.connect(lambda _c=False, f=slot: f())
                got.append(act)
            row(NEW_WEENIE, NEW_WEENIE_TIP, lambda: self.new_weenie(), data="weenie")
            row(NEW_NPC, NEW_NPC_TIP, lambda: self.new_npc(), data="npc")
            for words, tip in (NEW_LATER[:1] + ((NEW_QUEST, NEW_QUEST_TIP),) + NEW_LATER[1:2]
                               + ((NEW_FIGHT, NEW_FIGHT_TIP),) + NEW_LATER[2:]):
                if words == NEW_RECIPE:         # Recipe… in its place (step 9, piece 1)
                    there = self._part_offered(RECIPE_OWNER, RECIPE_PART) and self._can_hand(RECIPE_OWNER)
                    row(NEW_RECIPE, NEW_RECIPE_TIP if there else NO_RECIPE_TIP,
                        (lambda: self.new_recipe()) if there else None, data="recipe")
                elif words == NEW_FIGHT:        # Scripted fight… after Event…, AoE hot spots… after it
                    row(NEW_FIGHT, NEW_FIGHT_TIP, lambda: self.new_fight(), data="fight")
                elif words == NEW_QUEST:        # Quest… in its place, after Recipe… (step 6, piece 3)
                    there = self._quest_offered()
                    row(NEW_QUEST, NEW_QUEST_TIP if there else NO_QUEST_TIP,
                        (lambda: self.new_quest()) if there else None, data="quest")
                    there = self._part_offered(ROW_OWNER, ROW_PART)    # Quest row… after it (step 7, piece 1)
                    row(NEW_ROW, NEW_ROW_TIP if there else NO_ROW_TIP,
                        (lambda: self.new_row(ROW_PART)) if there else None, data="quest row")
                elif words == NEW_EVENT:        # Event… in its place (step 7, piece 2)
                    there = self._part_offered(ROW_OWNER, EVENT_PART)
                    row(NEW_EVENT, NEW_EVENT_TIP if there else NO_EVENT_TIP,
                        (lambda: self.new_row(EVENT_PART)) if there else None, data="event")
                elif words == NEW_TREASURE:     # Treasure table… in its place (step 8, piece 2)
                    there = self._part_offered(TREASURE_OWNER, TREASURE_PART) and self._can_hand(TREASURE_OWNER)
                    row(NEW_TREASURE, NEW_TREASURE_TIP if there else NO_TREASURE_TIP,
                        (lambda: self.new_treasure()) if there else None, data="treasure")
                else:
                    row(words, tip)
                if words == NEW_AOE_AFTER:         # + New ▸ AoE hot spots… (step 6): its tab, on a new pattern
                    there = self._aoe_offered()
                    row(NEW_AOE, NEW_AOE_TIP if there else NO_AOE_TIP,
                        (lambda: self.new_aoe()) if there else None, data="aoe")
            row(NEW_ES, NEW_ES_TIP, lambda: self.new_es_file(), data="es")
            self._new_es_row = got[-1]
            self._light_new_es()
            projects = self.services.get("projects")
            if projects is not None:
                projects.listen(self._new_es_heard)
            line = QAction(self)
            line.setSeparator(True)
            got.append(line)
            row(*NEW_FOLDER)
            row(NEW_PROJECT, NEW_PROJECT_TIP, lambda: self.new_project())
        return got

    def _quest_offered(self):
        """Whether the Encounters panel offers its Quest tab."""
        spec = next((s for s in self.specs if s.id == QUEST_OWNER), None)
        try:
            return spec is not None and P.part_of(spec, P.MIDDLE, QUEST_PART) is not None
        except ValueError:
            return False

    def _can_hand(self, owner):
        """Whether that panel has every service it cannot work without (the Treasure tables need the names)."""
        spec = next((s for s in self.specs if s.id == owner), None)
        try:
            return spec is not None and hand(spec, self.services) is not None
        except Exception:   # noqa: BLE001 - a service missing: not offered
            return False

    def _part_offered(self, owner, title):
        """Whether that panel offers that middle part."""
        spec = next((s for s in self.specs if s.id == owner), None)
        try:
            return spec is not None and P.part_of(spec, P.MIDDLE, title) is not None
        except ValueError:
            return False

    def _ask_new_row(self, kind, folder):
        from core import questrows
        return questrows.ask_name(self, kind, folder)

    def new_row(self, part=ROW_PART):
        """+ New ▸ Quest row… (`part` "Quest row") or Event… ("Event"), File ▸ New ▸ and the New tab's rows:
        the name asked in a small window, then the row's tab, new and not saved (step 7). The tab id, or
        None with the line saying why."""
        from core import questevent as qe
        from core import questrows as QR
        kind = qe.EVENT if part == EVENT_PART else qe.QUEST
        w = QR.words(kind)
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None else None
        if p is None:
            self.say(QR.NO_PROJECT_NEW.format(new=w["new"]) + ".")
            return None
        folder = QR.folder_of(p, kind)
        if not folder:
            self.say(QR.NO_FOLDER_NEW.format(new=w["new"]) + ".")
            return None
        ask = getattr(self, "ask_new_row", None) or self._ask_new_row      # a suite answers for him
        name = ask(kind, folder)
        if not name:
            self.say(EVENT_NOT_MADE if kind == qe.EVENT else ROW_NOT_MADE)
            return None
        return self.open_item(ROW_OWNER, "", new={"name": name, "project": p.name}, part=part)

    def _ask_new_treasure(self):
        from core import treasurenew
        lookups = self.services.get("lookups")
        names = lookups.weenie_names if lookups is not None and getattr(lookups, "loaded", False) else {}
        return treasurenew.ask_new(self, self.services.get("projects"), names)

    def new_treasure(self):
        """+ New ▸ Treasure table…, File ▸ New ▸ and the New tab's row: the New treasure table window, its
        answer opened as a Treasure table tab, new and not saved (step 8, piece 2). The tab id, or None with
        the line saying why."""
        ask = getattr(self, "ask_new_treasure", None) or self._ask_new_treasure     # a suite answers for him
        got = ask()
        if not got:
            self.say(TREASURE_NOT_MADE)
            return None
        return self.open_item(TREASURE_OWNER, "", new=dict(got), part=TREASURE_PART)

    def _ask_new_recipe(self):
        from core.recipe import recipenew
        lookups = self.services.get("lookups")
        names = lookups.weenie_names if lookups is not None and getattr(lookups, "loaded", False) else {}
        return recipenew.ask_new(self, self.services.get("projects"), names, self.services.get("baseace"))

    def new_recipe(self):
        """+ New ▸ Recipe…, File ▸ New ▸ and the New tab's row: the New recipe window, its answer opened as a
        Recipe tab, new and not saved (step 9, piece 1). The tab id, or None with the line saying why."""
        ask = getattr(self, "ask_new_recipe", None) or self._ask_new_recipe       # a suite answers for him
        got = ask()
        if not got:
            self.say(RECIPE_NOT_MADE)
            return None
        return self.open_item(RECIPE_OWNER, "", new=dict(got), part=RECIPE_PART)

    def _ask_new_quest(self):
        from core import questnew
        return questnew.ask_new(self, self.services.get("projects"))

    def new_quest(self):
        """+ New ▸ Quest…, File ▸ New ▸ Quest…, the New tab's row and a Quest tab's File ▸ New quest…: the
        New quest window over whatever is open; its answer opened as a Quest tab, or + New ▸ NPC… for its
        New NPC…. The tab id, or None with the line saying why."""
        ask = getattr(self, "ask_new_quest", None) or self._ask_new_quest      # a suite answers for him
        got = ask()
        if not got:
            self.say(QUEST_NOT_MADE)
            return None
        if got.get("new_npc"):
            return self._new_npc_for_quest(got)
        return self.open_item(QUEST_OWNER, "", new=dict(got), part=QUEST_PART)

    def _new_npc_for_quest(self, typed):
        """The New quest window's New NPC…: the New NPC window and its tab, with
        the quest's kind and name typed kept; once that NPC is saved a new Quest tab opens with it, as if he had
        picked it in the New quest window (`quest_npc_made`). Held until that NPC is saved, the New NPC window
        or the tab's Cancel is used, or its tab is closed: no timer. The NPC tab's id, or None."""
        ask = getattr(self, "ask_new_npc", None) or self._ask_new_npc      # a suite answers for him
        got = ask()
        if not got:
            self.say(QUEST_NPC_WINDOW)
            return None
        kept = {"kind": typed.get("kind"), "name": typed.get("name") or "", "project": typed.get("project") or ""}
        tid = self.open_item(NPC_OWNER, "", new=dict(got, quest=kept["name"], project=kept["project"]))
        if tid is None:
            return None                              # the line says why
        self._quest_after = dict(kept, tid=tid)
        h = self.services.get("handoff")
        if h is not None:
            h.accept_npc_made(self.quest_npc_made, shows=tid)
        return tid

    def quest_npc_made(self, made):
        """The NPC made for the New quest window's quest (`core.handoff.send_npc_made`): a new Quest tab with
        that NPC, kind and name, shown; Cancel says no quest was started. What it did, in words."""
        pend, self._quest_after = self._quest_after, None
        if pend is None:
            return QUEST_NONE_WAITING
        if made.get("cancelled"):
            self.say(QUEST_NPC_CANCELLED)
            return QUEST_NPC_CANCELLED
        tid = self.open_item(QUEST_OWNER, "", new={"npc": int(made["wcid"]), "kind": pend["kind"],
                                                   "name": pend["name"], "project": pend["project"]},
                             part=QUEST_PART)
        return QUEST_OPENED if tid is not None else QUEST_NOT_MADE

    def _aoe_offered(self):
        """Whether the Encounters panel offers its tab of its own, AoE hot spots."""
        spec = next((s for s in self.specs if s.id == AOE_OWNER), None)
        try:
            return spec is not None and any(p.title == AOE_TITLE for p in P.tools_of(spec))
        except ValueError:
            return False

    def new_aoe(self):
        """+ New ▸ AoE hot spots…, File ▸ New ▸ and the New tab's row (step 6): the AoE hot spots tab opened, or shown, on a new pattern. A pattern there not written is
        never thrown away: the tab is shown as it is and the line says so (the tab's `new_pattern`).
        Its tab id, or None with the line saying why."""
        tid = self.open_tool(AOE_OWNER, AOE_TITLE)
        if tid is None:
            self.say(NO_AOE_TAB)
            return None
        start = getattr(self.part_tabs[tid][1], "new_pattern", None)
        said = start() if start is not None else ""
        if said:
            self.say(said)
        return tid

    def _ask_new_weenie(self, start):
        from core.weenie import newweenie
        return newweenie.ask_new(self, self.services.get("projects"), start)

    def _ask_rename_weenie(self, path, wcid=None):
        from core.weenie import newweenie
        return newweenie.ask_rename(self, self.services.get("projects"), path, wcid)

    def new_weenie(self, path=None):
        """+ New ▸ Weenie…, File ▸ New ▸ Weenie… and Duplicate (`path`, the weenie to
        start from): the New weenie window over whatever is open; what it answers is made and
        opened as a tab. The tab id, or None with the line saying why."""
        ask = getattr(self, "ask_new_weenie", None) or self._ask_new_weenie     # a suite answers for him
        got = ask(("file", os.path.normpath(path)) if path else None)
        if not got:
            self.say(NOT_MADE)
            return None
        return self.open_item("weenie", "", new=got)

    # ---- + New ▸ NPC…: the New NPC window, then a new NPC's tab (step 4, piece 1) ---------------
    def _ask_new_npc(self):
        from core import npcnew
        return npcnew.ask_new(self)

    def new_npc(self):
        """+ New ▸ NPC…, File ▸ New ▸ NPC… and the New tab's NPC…: the New NPC window over whatever
        is open; its answer opened as a tab "New NPC: <name>". The tab id, or None with the line
        saying why."""
        ask = getattr(self, "ask_new_npc", None) or self._ask_new_npc      # a suite answers for him
        got = ask()
        if not got:
            self.say(NPC_NOT_MADE)
            return None
        return self.open_item(NPC_OWNER, "", new=dict(got))

    def new_npc_sent(self, req):
        """The Quest builder's New NPC… (`core.handoff.send_new_npc`): a new NPC's tab with the
        quest's banner at its head, shown; once saved it goes back to the Quest builder. What it
        did, in words."""
        q = str(req.get("quest") or "")
        tid = self.open_item(NPC_OWNER, "", new={"name": "", "race": None, "sex": None, "quest": q,
                                                  "project": str(req.get("project") or "")})
        if tid is None:
            return NO_NPC_TAB
        return NPC_STARTED.format(what=f"the quest {q}" if q else "a new quest")
