"""The hand-offs that go to the tabs (step 14, piece 1): a weenie, a look, a row or a table sent
from one tab or pane to another (`weenie_sent`, `wear_sent`, `look_to`, `look_reopen`,
`use_on_weenies`, `quest_row_sent` and the rest); with them the New tab's (`open_new_tab`,
`_new_tab_made`), a new NPC saved (`_npc_saved`) and Rename… (`rename_weenie`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from core.handoff import MODELS as WEAR_OWNER, NO_MODELS, USE_CANCELLED
from core import panes as P
from core import safewrite

from .framewords import (NOT_MADE, FIGHT_OWNER, ROW_OWNER, ROW_PART, EVENT_PART, TREASURE_OWNER,
                         TREASURE_PART, RECIPE_OWNER, RECIPE_PART, USE_OWNERS, USE_NONE, USE_READ_ONLY,
                         USE_ONE, USE_MANY, USE_HAD, USE_HAS, USE_SHOWN, WEAR_KEPT, WEAR_NOT_SAVED,
                         LOOK_TO_GONE, DID_TABLE, SETUP_DID, ROW_SENT, WEENIE_OWNER, WEENIE_SENT,
                         WEENIE_NOT_FOUND, NEW_LOOK_MADE, LANDBLOCK_OWNER, FIGHT_PART, NEW_TAB,
                         RENAME_REFUSED, NOT_RENAMED, REFS_CHANGED, REFS_LEFT, NOT_OPENED)


def first_has(w, rows):
    """Whether a weenie tab already holds every property of `rows` ((table, type, value), ...)."""
    return all(hasattr(w, "value_of") and w.value_of(t, ty) == v for t, ty, v in rows)


class FrameHandoff:
    """The hand-offs to the tabs: the frame's part."""

    # ---- step 14, piece 1: the hand-offs go to the tabs ----------------------------
    def _project_weenie(self, wcid):
        """The path of the current project's weenie file with this WCID (the folders' scans, as the Explorer
        lists them; the deeper folder first), or None."""
        from core.projects import norm
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None and hasattr(projects, "current_project") else None
        if p is None:
            return None
        for folder in sorted(p.folders, key=lambda f: len(norm(f)), reverse=True):
            scan = projects.scans.get(norm(folder))
            for e in (scan.weenies if scan is not None else ()):
                if e.wcid == wcid:
                    return e.path
        return None

    def _in_current(self, path):
        """Whether a file is in one of the current project's folders."""
        projects = self.services.get("projects")
        cur = projects.current() if projects is not None and hasattr(projects, "current") else None
        if not cur or not hasattr(projects, "project_of"):
            return False
        p = projects.project_of(path)[0]
        return p is not None and p.name == cur

    def weenie_sent(self, req):
        """A weenie handed over (`core.handoff.send_open_weenie` / `send_open_file`; step 14, piece 1: they
        opened the whole Weenie panel): its tab shown, opened first when not open. A file of the current
        project opens as a double click in the Explorer opens it; any other file read-only as the Library
        opens it (Make project copy on it). By WCID: the current project's file with it, else Base ACE's
        read-only as the Library opens it. What it did, in words."""
        from core import librarytree as LT
        path = req.get("path")
        if path:
            path = os.path.normpath(str(path))
            if self._in_current(path) or self.find_item_tab(WEENIE_OWNER, path) is not None:
                before = self._line.text() if hasattr(self, "_line") else ""
                if self.open_item(WEENIE_OWNER, path) is None:
                    now = self._line.text() if hasattr(self, "_line") else ""
                    return now if now and now != before else NOT_OPENED.format(
                        file=os.path.basename(path), why="no weenie tab took it")
                said = WEENIE_SENT.format(file=os.path.basename(path))
                self.say(said)
                return said
            return self._library_file(LT.FILE_WEENIES, path)
        wcid = int(req.get("wcid") or 0)
        found = self._project_weenie(wcid)
        if found is not None:
            return self.weenie_sent({"path": found})
        from core import baseace
        lib = baseace.library()
        if lib is not None and lib.has("weenies", wcid):
            return self.library_sent(f"{LT.KIND[LT.WEENIES]}:{wcid}")
        projects = self.services.get("projects")
        cur = projects.current() if projects is not None and hasattr(projects, "current") else None
        said = WEENIE_NOT_FOUND.format(wcid=wcid, where=f"project {cur}" if cur else "no project")
        self.say(said)
        return said

    def new_weenie_look(self, look):
        """A clothing template's "New weenie…" (`core.handoff.send_new_weenie`; step 14, piece 1: it opened the
        whole Weenie panel): the New weenie window, starting from the weenie the template came from (the current
        project's file with its WCID, else Base ACE's), else from the weenie tab shown last (the old rule: the
        weenie open), else nothing picked; the template's properties are set on the new weenie before it is
        written, as the panel set them. What it did, in words."""
        wcid = int(look.get("wcid") or 0)
        start = None
        path = self._project_weenie(wcid) if wcid else None
        from core import baseace
        lib = baseace.library()
        if path is not None:
            start = ("file", os.path.normpath(path))
        elif wcid and lib is not None and lib.has("weenies", wcid):
            start = ("base", wcid)
        else:
            tabs = self._use_tabs()
            w = tabs[0][1] if tabs else None
            state = w.weenie_state() if w is not None and hasattr(w, "weenie_state") else None
            if w is not None and getattr(w, "path", None):
                start = ("file", os.path.normpath(w.path))
            elif state is not None and lib is not None and lib.has("weenies", state["wcid"]):
                start = ("base", state["wcid"])
        ask = getattr(self, "ask_new_weenie", None) or self._ask_new_weenie     # a suite answers for him
        got = ask(start)
        if not got:
            self.say(NOT_MADE)
            return NOT_MADE
        before = self._line.text() if hasattr(self, "_line") else ""
        tid = self.open_item(WEENIE_OWNER, "", new=dict(got, look=list(look.get("rows") or ())))
        if tid is None:
            now = self._line.text() if hasattr(self, "_line") else ""
            return now if now and now != before else NOT_MADE
        said = NEW_LOOK_MADE.format(what=look.get("name") or "the template", who=self.part_tabs[tid][1].tab_title())
        self.say(said)
        return said

    def weenie_tab_call(self, tab, what, arg=None):
        """One open weenie tab asked a thing for the hand-off (`core.handoff.provide_weenie_tab_call`; step 14,
        piece 1): a look put on it ("look"), its state, WCID or file, or its own Save ("save": `_save_tab`)."""
        entry = self.part_tabs.get(tab)
        w = entry[1] if entry is not None else None
        if w is None:
            return LOOK_TO_GONE if what == "look" else None
        if what == "save":
            return self._save_tab(w)
        name = {"look": "apply_look", "state": "weenie_state", "wcid": "open_wcid", "file": "open_path"}[what]
        fn = getattr(w, name, None)
        if fn is None:
            return LOOK_TO_GONE if what == "look" else None
        return fn(dict(arg or {})) if what == "look" else fn()

    @staticmethod
    def _save_tab(w):
        """A weenie tab saved through its own Save, as its File ▸ Save does (`save_current`; the Appearance
        editor's Save, the look put on it): {"saved": the weenie in its file now, "said": its
        line once saved, or why not}."""
        save = getattr(w, "save_current", None)
        if save is None:
            return None
        before = w.status.text()
        ok = save()
        now = w.status.text()
        return {"saved": bool(ok) and not w.dirty, "said": now if now != before else ""}

    def _landblock_tabs(self):
        """The open landblock tabs that take To place, [(tab id, widget)], the one shown last first."""
        return [(t, self.part_tabs[t][1]) for t in self._by_recent()
                if self.part_tabs[t][0] == LANDBLOCK_OWNER and hasattr(self.part_tabs[t][1], "to_place_page")]

    def to_place_sent(self, req):
        """"Place in the Landblock editor…" of a Scripted fight tab or a Quest tab (`core.handoff.send_to_place`;
        step 14, piece 1: it opened the whole Landblock editor): the landblock tab shown last shown, with its
        To place heading, and what is to place put on that list (the project's own list, `core.toplace`). With
        no landblock tab open, which landblock to open is asked (`choose_landblock`, 5c) and the
        placing carries on in its tab; cancelled, nothing changes and the line says where a landblock is opened.
        A Scripted fight with a Where sends its landblock: that landblock's tab is opened or shown, nothing asked.
        What it did, in words."""
        from core.handoff import NO_LANDBLOCK_CHOSEN
        tabs = self._landblock_tabs()
        lb = req.get("landblock")
        if isinstance(lb, int):             # a Scripted fight's Where: that landblock's tab, not asked
            tid = self._landblock_tab(lb)
            tabs = [(t, w) for t, w in self._landblock_tabs() if t == tid] if tid is not None else []
        if not tabs:
            tid = self.choose_landblock()
            tabs = [(t, w) for t, w in self._landblock_tabs() if t == tid] if tid is not None else []
            if not tabs:
                said = NO_LANDBLOCK_CHOSEN if tid is None else self._line.text() if hasattr(self, "_line") else ""
                self.say(said or NO_LANDBLOCK_CHOSEN)
                return said or NO_LANDBLOCK_CHOSEN
        tid, w = tabs[0]
        self.show_tab(tid)
        said = w.to_place_page.take(dict(req))
        return said

    def open_encounter(self):
        """A landblock tab's "Load ▸ What Complex Encounter has open" (`core.handoff.fetch_open_encounter`;
        step 14, piece 1): the encounter of the Scripted fight tab shown last, as its page gives it, or a
        sentence saying why there is none."""
        from core.handoff import NO_ENCOUNTER
        for t in self._by_recent():
            o, w = self.part_tabs[t]
            if o == FIGHT_OWNER and self._tab_part.get(t) == FIGHT_PART and hasattr(w, "open_to_place"):
                return w.open_to_place()
        return NO_ENCOUNTER

    def treasure_sent(self, path, by=None):
        """The hand-off's treasure table file (`core.handoff.send_open_treasure`; step 8, piece 3): opened
        as a Treasure table tab, or its tab shown. What it did, in words. `by`, the weenie that opened it,
        is given to the tab (`set_creature`) for its Roll preview."""
        def creature(tid):
            tab = self.part_tabs[tid][1] if tid in self.part_tabs else None
            if tab is not None and hasattr(tab, "set_creature"):
                tab.set_creature(by)
        return self._row_sent(path, TREASURE_PART, TREASURE_OWNER, after=creature if by else None)

    def recipe_sent(self, path):
        """The hand-off's recipe file (`core.handoff.send_open_recipe`; step 9, piece 2): opened as a Recipe
        tab, or its tab shown. What it did, in words."""
        return self._row_sent(path, RECIPE_PART, RECIPE_OWNER)

    def landblock_sent(self, path):
        """The hand-off's landblock file (`core.handoff.send_open_landblock_tab`): opened as a landblock tab, or
        its tab shown, as a double click in the Explorer's Landblocks does. What it did, in words."""
        before = self._line.text() if hasattr(self, "_line") else ""
        tid = self.open_item(LANDBLOCK_OWNER, str(path))
        if tid is None:
            now = self._line.text() if hasattr(self, "_line") else ""
            return now if now and now != before else NOT_OPENED.format(
                file=os.path.basename(str(path)), why="no landblock tab took it")
        said = ROW_SENT.format(file=os.path.basename(str(path)), what="a landblock tab")
        self.say(said)
        return said

    def _by_recent(self):
        """The open tabs of one thing, the one shown last first (then the rest in the bar's order)."""
        recent = [t for t in reversed(self.tabs_open.recent) if t in self.part_tabs]
        return recent + [t for t in self.tabs_open.ids if t in self.part_tabs and t not in recent]

    def _use_tabs(self):
        """The open weenie tabs that take a property, [(tab id, widget)], the one shown last first."""
        order = self._by_recent()
        return [(t, self.part_tabs[t][1]) for t in order
                if self.part_tabs[t][0] in USE_OWNERS and hasattr(self.part_tabs[t][1], "apply_look")]

    def _ask_use_on_weenies(self, what, rows):
        from core import usewindow
        return usewindow.ask_use(self, what, rows)

    def use_on_weenies(self, req):
        """A Treasure table tab's "Use on the open weenie" (`core.handoff.send_use_on_weenies`; step 8,
        piece 3): the table's type set, as an edit and unsaved, on the open weenie tabs. One open, it is
        set there; several, `core.usewindow` asks which (the weenie tab shown last ticked and first); none,
        it says so. A tab holding one of ACE's own, read-only, is left out. {"said", "done"}."""
        what, rows_ = str(req.get("name") or ""), list(req.get("rows") or ())
        tabs = []
        for tid, w in self._use_tabs():
            state = w.weenie_state() if hasattr(w, "weenie_state") else None
            if state is not None and state.get("read_only"):
                tabs.append((tid, w, state))
            else:
                tabs.append((tid, w, None))
        usable = [(t, w) for t, w, st in tabs if st is None]
        if not tabs:
            return {"said": USE_NONE, "done": 0}
        if not usable:                            # every tab read-only: the first says why, as `apply_look` would
            return {"said": USE_READ_ONLY.format(who=tabs[0][1].tab_title()), "done": 0}
        chosen = usable
        if len(usable) > 1:
            first = rows_[0] if rows_ else None
            ask = getattr(self, "ask_use_on_weenies", None) or self._ask_use_on_weenies     # a suite answers for him
            lines = [{"id": t, "text": w.tab_title(),
                      "has": USE_HAS.format(type=w.value_of(first[0], first[1]))
                      if first is not None and hasattr(w, "value_of") and w.value_of(first[0], first[1]) else ""}
                     for t, w in usable]
            got = ask(what, lines)
            if not got:
                return {"said": USE_CANCELLED, "done": 0}
            chosen = [(t, w) for t, w in usable if t in got]
        look = {"name": what, "rows": rows_}
        had = [w for _t, w in chosen if first_has(w, rows_)]
        sets = [(t, w) for t, w in chosen if not first_has(w, rows_)]
        said = ""
        for _t, w in sets:
            said = w.apply_look(dict(look))
        if len(usable) == 1:
            return {"said": said or USE_ONE.format(what=what, who=chosen[0][1].tab_title()), "done": len(sets)}
        names = [w.tab_title() for _t, w in sets]
        shown = ", ".join(names[:USE_SHOWN]) + (f", +{len(names) - USE_SHOWN} more" if len(names) > USE_SHOWN else "")
        said = USE_MANY.format(what=what, n=len(sets), s="" if len(sets) == 1 else "s", names=shown) if sets else \
            f"All {len(chosen)} ticked weenies already have {what}"
        if sets and had:
            said += USE_HAD.format(n=len(had))
        return {"said": said, "done": len(sets)}

    def _wear_tool(self):
        """(owner, title) of the tab of its own that takes a weenie's look: the Appearance editor's."""
        spec = next((s for s in self.specs if s.id == WEAR_OWNER), None)
        try:
            tools = P.tools_of(spec) if spec is not None else ()
        except ValueError:
            tools = ()
        return (WEAR_OWNER, tools[0].title) if tools else None

    def wear_sent(self, req):
        """A weenie tab's "Edit appearance" (`core.handoff.accept_wear_tab`; step 10, piece 3):
        the Appearance editor's tab opened, or shown (a popped-out one to the front), on the weenie's
        look. Open with a look not saved, its own close question first: Cancel leaves both as they
        were. What it did, in words."""
        tool = self._wear_tool()
        if tool is None:
            return NO_MODELS
        tid = self._tool_tabs.get(tool)
        if tid in self.part_tabs and not self._settle_tab(tid, WEAR_KEPT, WEAR_NOT_SAVED):
            self.say(WEAR_KEPT)
            return WEAR_KEPT
        tid = self.open_tool(*tool)
        w = self.part_tabs[tid][1] if tid in self.part_tabs else None
        if w is None or not hasattr(w, "wear_item"):
            return NO_MODELS
        return w.wear_item(dict(req))

    def weenie_tabs(self):
        """The open weenie tabs (`core.handoff.provide_weenie_tabs`), the one shown last first:
        [{"tab", "name", "wcid", "read_only", "setup", "unsaved"}]."""
        out = []
        for tid, w in self._use_tabs():
            state = w.weenie_state() if hasattr(w, "weenie_state") else None
            out.append({"tab": tid, "name": w.tab_title(), "wcid": (state or {}).get("wcid"),
                        "read_only": bool(state and state.get("read_only")),
                        "unsaved": bool(getattr(w, "dirty", False)),
                        "setup": (w.value_of(DID_TABLE, SETUP_DID) if hasattr(w, "value_of") else 0) or 0})
        return out

    def look_to(self, tab, look):
        """A look put on one open weenie tab (`core.handoff.send_look_to`), as an edit not saved there."""
        entry = self.part_tabs.get(tab)
        if entry is None or not hasattr(entry[1], "apply_look"):
            return LOOK_TO_GONE
        return entry[1].apply_look(dict(look))

    def look_reopen(self, path, look):
        """The Appearance editor's Save, the weenie it came from closed since and he said Yes
        (`core.handoff.send_look_reopen`): that weenie's file opened as a weenie tab again, the
        tab shown before shown again, and the look put on it as an edit not saved there - once it is read
        when it is still being read (`when_read`; with "save_after" it then saves itself). {"tab",
        "said", "waiting", "unsaved": it held edits not saved before the look}."""
        shown = self.current_pid()
        tid = self._open_weenie_tab(path)
        if tid is None:
            return {"tab": None, "said": self._line.text() if hasattr(self, "_line") else ""}
        if shown is not None and shown != tid and shown in self.tabs_open.ids:
            self.show_tab(shown, visit=False)
        entry = self.part_tabs.get(tid)
        waiting = entry is not None and getattr(entry[1], "reading", lambda: None)() is not None
        unsaved = entry is not None and bool(getattr(entry[1], "dirty", False))   # edits before the look's
        return {"tab": tid, "said": self.look_to(tid, dict(look, when_read=True)), "waiting": waiting,
                "unsaved": unsaved}

    def quest_row_sent(self, path):
        """The hand-off's quest file (`core.handoff.send_open_quest`; step 7, piece 4): opened as a Quest
        row tab, or its tab shown. What it did, in words."""
        return self._row_sent(path, ROW_PART)

    def event_sent(self, path):
        """The hand-off's event file (`core.handoff.send_open_event`; step 7, piece 4): opened as an
        Event tab, or its tab shown. What it did, in words."""
        return self._row_sent(path, EVENT_PART)

    def _row_sent(self, path, part, owner=ROW_OWNER, after=None):
        import os
        before = self._line.text() if hasattr(self, "_line") else ""
        tid = self.open_item(owner, str(path), part=part)
        if tid is None:
            now = self._line.text() if hasattr(self, "_line") else ""
            return now if now and now != before else NOT_OPENED.format(
                file=os.path.basename(str(path)), why=f"no {part} tab took it")
        if after is not None:
            after(tid)
        said = ROW_SENT.format(file=os.path.basename(str(path)), what=("an " if part[0] in "AEIOU" else "a ") + f"{part} tab")
        self.say(said)                     # on the window's line, the new tab shown (the sender's line is not)
        return said

    def _npc_saved(self, tid, path):
        """A new NPC's tab saved for the first time: the tab becomes that weenie's tab, in its
        place in the bar (the saved NPC's own tab is piece 2: the plain weenie tab until then).
        The tab shown stays shown (the Quest builder, after a quest's NPC is saved)."""
        if tid not in self.part_tabs:
            return None
        shown = self.current_pid()
        at = self.tabs_open.ids.index(tid) if tid in self.tabs_open.ids else None
        new = self.open_item("weenie", path)
        if new is None:
            return None                       # the line says why; the NPC's tab stays
        if at is not None and new in self.tabs_open.ids:
            ids = [i for i in self.tabs_open.ids if i != new]
            ids.insert(at, new)
            self.tab_bar.blockSignals(True)
            self.tab_bar.moveTab(self._tab_index(new), at)
            self.tab_bar.blockSignals(False)
            self.tabs_open.reorder(ids)
        if shown != tid and shown in self.tabs_open.ids:
            self.show_tab(shown)
        self.close_tab(tid)
        return new

    def open_new_tab(self):
        """Ctrl+N, on every panel: the New tab shown, opened first when it is
        not open (`shell/newtab.py`). Its id."""
        if NEW_TAB in self.part_tabs:
            self.show_tab(NEW_TAB)
            return NEW_TAB
        from .newtab import NewTab           # the shell's own; no panel's code
        w = NewTab(self.new_rows(), self.services.get("projects"))
        w.made.connect(self._new_tab_made)
        w.cancelled.connect(lambda: self.close_tab(NEW_TAB))
        self.part_tabs[NEW_TAB] = (NEW_TAB, w)   # no unsaved marks: it holds no work
        self._pages[NEW_TAB] = self.stack.addWidget(w)
        self.show_tab(NEW_TAB)
        return NEW_TAB

    def _new_tab_made(self, got):
        """Create in the New tab: the weenie made and opened as a tab, shown, and the New tab
        closed; not made, the New tab stays as it was and the line says why."""
        tid = self.open_item("weenie", "", new=got)
        if tid is not None:
            self.close_tab(NEW_TAB)          # not the tab shown now: the weenie's stays shown
        return tid

    def _weenie_bin(self, path):
        source = next((src for o, _t, src in self.explorer.parts if o == "weenie"), None)
        binner = getattr(source, "bin", None)
        return binner(path) if binner is not None else safewrite.trash(path)

    def rename_weenie(self, path, wcid=None):
        """The Explorer's Rename… and Edit ▸ Rename…: refused while anything holds the weenie's
        changes unsaved (as Delete is); else the Rename… window, and what it answers done - the
        file renamed, the references he left ticked changed (in its weenies, landblocks, recipes,
        treasure tables and loose `.es` files: `core/weenie/rename.py`), the weenie's open tab
        reading its new file. `wcid`, a number typed elsewhere (a saved NPC's WCID box), is put in
        the window's WCID box. What it did, in words, also said on the line."""
        path = os.path.normpath(path)
        name = os.path.basename(path)
        unsaved = self.services.get("unsaved")
        where = unsaved.holds(path) if unsaved is not None else None
        if where:
            return self._said(RENAME_REFUSED.format(file=name, where=where))
        ask = getattr(self, "ask_rename_weenie", None) or self._ask_rename_weenie
        got = ask(path) if wcid is None else ask(path, wcid)
        if not got:
            return self._said("Nothing was renamed.")
        from core import emotefiles
        from core.weenie import rename as R
        from core.weenie.sqlwrite import WeenieWriter
        try:
            new_path, said = R.rename_file(path, got["name"], got["wcid"],
                                           WeenieWriter(self.services.get("lookups"), strict=False), self._weenie_bin)
        except (ValueError, OSError) as exc:
            return self._said(NOT_RENAMED.format(why=getattr(exc, "strerror", None) or exc))
        refs = got.get("refs") or []
        done, left = R.apply_refs(refs, got["wcid"], got["name"]) if refs else ([], [])
        if done:
            ticked = [r for r in refs if r.path in done]
            said += REFS_CHANGED.format(n=len(ticked), s="" if len(ticked) == 1 else "s", old=got["old"],
                                        new=got["wcid"], files=", ".join(os.path.basename(p) for p in done))
            es = [p for p in R.emote_files(ticked)]
            if es:
                emotefiles.sync_files(es, bin=self._weenie_bin)
        if left:
            said += REFS_LEFT.format(left="; ".join(f"{os.path.basename(p)} ({why})" for p, why in left))
        projects = self.services.get("projects")
        if projects is not None:
            projects.wrote(path, new_path, *done)
            if got["wcid"] != got["old"]:
                carried = projects.carry_plan(new_path, got["old"], got["wcid"])   # the plan's row follows the weenie
                said += f"; {carried}" if carried else ""
        tid = self.find_item_tab("weenie", path)
        if tid is not None:
            self.part_tabs[tid][1].moved_to(new_path)
            self.show_frame()
        return self._said(said + ".")

    def _said(self, text):
        self.say(text)
        return text
