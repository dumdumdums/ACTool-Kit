"""Tabs of one thing (a weenie a tab): the Explorer's parts (`_build_explorer_parts`), finding and
opening a file's tab (`find_item_tab`, `open_item`, `open_spawn`), File ▸ Open a file…
(`open_a_file`), a panel that failed to load (`panel_failed`, `window_problems`), and a draft's
tab and letting a tab's part go (`open_draft_tab`, the headings of the right pane, `_let_go_part`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction

from core import filemenu as F
from core import panes as P
from core import esfiles as ES
from core import recentweenies
from core.server import serverfolders as SV
from core.services import ServiceError, hand

from .framewords import (ROW_OWNER, ROW_PART, EVENT_PART, TREASURE_OWNER, TREASURE_PART, RECIPE_OWNER,
                         RECIPE_PART, WEENIE_OWNER, LANDBLOCK_OWNER, NPC_OWNER, NOT_OPENED, OPEN_A_FILE,
                         OPEN_A_FILE_TIP, OPENED_AS, OPEN_NO_PANEL, PANEL_FAILED, PANEL_FAILED_PLACE,
                         GEN_OWNER, GEN_TOOL, ICON_OWNER, BATCH_OWNER, TOOL_TIP)


class FrameItems:
    """Tabs of one thing: the frame's part."""

    # ---- tabs of one thing: a weenie a tab (step 2 of the window's rebuild) ------------
    @staticmethod
    def _owner(pid):
        """The panel a tab belongs to: a tab of one thing is "<panel id>:<n>"."""
        return str(pid).split(":", 1)[0]

    def _build_explorer_parts(self):
        """Each panel's Explorer part (`core.panes.Part` for the Content pane, from `core`),
        made now with only the services that panel declares. A part that cannot be made is
        left out; its panel still opens from the list."""
        for spec in self.specs:
            try:
                contents = P.all_of(spec, P.CONTENT)       # Encounters has two: Scripted fights and Quests
            except ValueError:
                contents = ()
            for part in contents:
                try:
                    source = P.load_part(part)(hand(spec, self.services))
                except ServiceError:              # a window without that service (a suite's): not offered
                    source = None
                except Exception as exc:          # a broken part: a warning in Problems (step 14, item 27)
                    source = None
                    self.panel_failed(f"{spec.title} ({part.title})", f"{type(exc).__name__}: {exc}")
                if source is not None:
                    self.explorer.add_part(spec.id, part.title, source)
            # each tab of its own a row, straight after its panel's part (piece 4), or after the part before
            # where its panel has none (AoE hot spots, step 6)
            try:
                tools = P.tools_of(spec)
            except ValueError:
                continue
            for tool in tools:
                if spec.id == ICON_OWNER:     # the Icon Editor's tab is Tools' alone (step 11, piece 2; mine)
                    continue
                self.explorer.add_row(spec.id, tool.title, TOOL_TIP.format(title=tool.title))
        # Explorer ▸ Outdoor spawns and ▸ Spells: the shell's own, from core (step 13)
        self.spawns_folder, self.spells_folder = SV.SpawnsFolder(self.services), SV.SpellsFolder(self.services)
        for folder in (self.spawns_folder, self.spells_folder):
            self.explorer.add_part(folder.owner, folder.title, folder)
        # Explorer ▸ EmoteScript files: the shell's own, from core (piece 6)
        self.es_folder = ES.EsFolder(self.services)
        self.explorer.add_part(ES.OWNER, ES.TITLE, self.es_folder)

    def _middle_title(self, owner, part=None):
        """The title of the panel's middle part asked for (`part`), or of its first."""
        spec = next((s for s in self.specs if s.id == owner), None)
        try:
            got = P.part_of(spec, P.MIDDLE, part) if spec is not None else None
        except ValueError:
            got = None
        return got.title if got is not None else part

    def find_item_tab(self, owner, path, part=None):
        """The open tab of that panel holding that file, or None; with `part`, a tab of that middle part
        (a Quest tab and a Scripted fight tab are both Encounters')."""
        want = self._middle_title(owner, part)
        for tid, (o, w) in self.part_tabs.items():
            try:
                if o == owner and self._tab_part.get(tid, want) == want and w.holds(path):
                    return tid
            except Exception:
                continue
        return None

    def find_landblock_tab(self, owner, lb):
        """The open tab of that panel on that landblock, or None (a landblock with no file in the
        project opens as a tab of its own: one already open is shown)."""
        for tid, (o, w) in self.part_tabs.items():
            try:
                if o == owner and w.holds_landblock(lb):
                    return tid
            except Exception:
                continue
        return None

    def find_base_tab(self, owner, wcid):
        """The open tab of that panel holding Base ACE's `wcid` with no file yet, or None."""
        for tid, (o, w) in self.part_tabs.items():
            try:
                if o == owner and w.holds_base(wcid):
                    return tid
            except Exception:
                continue
        return None

    def open_item(self, owner, path, base=None, new=None, fresh=None, part=None, draft=None):
        """A double click in the Explorer, or a tab's File ▸ Open a file…: the file's tab
        shown, opened first when it is not open (one thing a tab). `base`: one of Base
        ACE's by its WCID, `path` "" (piece 3: sent to Outline, `outline_sent`). `new`: the
        New weenie window's answer, made by the tab as it opens (piece 4). `fresh`: a new
        generator in no file yet (Tools ▸ Relative placement generator, step 5 piece 3). `part`: the
        title of the panel's middle part to open it in, its first when None (Encounters' "Quest", step 6
        piece 3). `draft`: the SQL text of a weenie not saved, to be held unsaved over `path`, which need
        not exist yet (the hand-off's Outline with text, `outline_sent`; his walkthrough of Dec 7, item 33).
        Returns its tab id, or None with the line saying why."""
        if owner == ES.OWNER:
            return self.open_es(path)
        if owner in (SV.SPAWNS, SV.SPELLS):
            return self.open_server(owner, path, base)
        # a folder of the Explorer that opens its panel's tab of its own with the file shown in it
        # (Clothing mods: the Appearance editor), not a tab a file
        tool = self._explorer_tool(owner)
        if tool and path and new is None and fresh is None:
            return self.open_tool(owner, tool, then=lambda w: w.show_file(path))
        if new is not None and new.get("landblock") is not None:
            tid = self.find_landblock_tab(owner, new["landblock"])      # a landblock with no file: its tab, shown
        elif new is not None or fresh is not None:
            tid = None
        else:
            tid = self.find_item_tab(owner, path, part) if path else self.find_base_tab(owner, base)
        if tid is not None:
            self.show_tab(tid)
            self._note_recent(owner, self.part_tabs.get(tid, (None, None))[1])
            return tid
        spec = next((s for s in self.specs if s.id == owner), None)
        part = P.part_of(spec, P.MIDDLE, part) if spec is not None else None
        if part is None:
            return None
        import os
        self._part_count += 1
        tid = f"{owner}:{self._part_count}"
        unsaved = self.services.get("unsaved")
        start = unsaved.mark() if unsaved is not None else 0
        try:
            extra = ({"new": new} if new is not None else {"fresh": fresh} if fresh is not None else
                     {"draft": draft} if draft is not None else ({} if path else {"base": base}))
            w = P.load_part(part)(hand(spec, self.services), path, tid,
                                  lambda p, o=owner, t=part.title: self.open_item(o, p, part=t), **extra)
        except Exception as exc:                   # a broken part, not a broken window
            self.say(NOT_OPENED.format(file=os.path.basename(path) or (GEN_TOOL if fresh is not None else
                                                                         f"WCID {base or (new or {}).get('wcid')}"),
                                       why=f"{type(exc).__name__}: {exc}"))
            return None
        refused = getattr(w, "refused", "")
        if refused:                                # open elsewhere with changes not saved
            self._drop_part_widget(w)
            self.say(refused)
            return None
        if unsaved is not None:
            self._unsaved_marks[tid] = range(start, unsaved.mark())
        self.part_tabs[tid] = (owner, w)
        self._tab_part[tid] = part.title
        self._pages[tid] = self.stack.addWidget(w)
        if hasattr(w, "npc_maker"):            # a saved NPC's weenie tab: the NPC Builder's headings (piece 2)
            w.npc_maker = self._npc_headings
            w.npc_check()
        if hasattr(w, "weenie_opener"):        # a Scripted fight tab's "Open weenie": a weenie tab (step 6)
            w.weenie_opener = self._open_weenie_tab
        if hasattr(w, "quest_maker"):          # a Quest tab's File ▸ New quest…: + New ▸ Quest… (piece 3)
            w.quest_maker = self.new_quest
        if hasattr(w, "es_opener"):            # a Quest row tab's Used by: an .es as its tab (step 7)
            w.es_opener = self.open_es
        if hasattr(w, "item_opener"):          # a weenie tab's References: a landblock tab (step 7)
            w.item_opener = self.open_item
        if hasattr(w, "gen_maker"):            # a generator's weenie tab: the Relative placement generator (step 5)
            w.gen_maker = self._gen_headings
            w.gen_check()
        if hasattr(w, "icon_maker") and self._spec_of(ICON_OWNER) is not None:   # Edit Icon: the Icon Editor (step 11)
            w.icon_maker = self._icon_headings
        if hasattr(w, "batch_maker") and self._spec_of(BATCH_OWNER) is not None:   # the Batch maker heading (step 12)
            w.batch_maker = self._batch_headings
        if hasattr(w, "side_heading_changed"):     # the right pane's title follows the tab's heading (step 11)
            w.side_heading_changed.connect(lambda t=tid: self._retitle_side(t))
        saved_as = getattr(w, "saved_as", None)       # a new NPC's tab, saved: the weenie's tab in its place
        if saved_as is not None:
            saved_as.connect(lambda p, t=tid: QTimer.singleShot(0, lambda: self._npc_saved(t, p)))
        self.show_tab(tid)
        self._note_recent(owner, w)
        return tid

    def _note_recent(self, owner, w):
        """A weenie tab opened or shown: its weenie put first in the Home tab's "Opened recently"
        (`core.recentweenies`), now if it is read, else once its read is shown (it reads on a thread)."""
        if owner != WEENIE_OWNER or w is None:
            return

        def now():
            wee = getattr(w, "weenie", None)
            if wee is None or getattr(w, "_noted", False):
                return getattr(w, "_noted", False)
            w._noted = True
            recentweenies.note(wee.class_id, wee.name, getattr(w, "path", "") or "")
            return True
        w._noted = False
        if not now() and hasattr(w, "dock_changed"):
            w.dock_changed.connect(now)

    def _explorer_tool(self, owner):
        """The title of the tab of its own a folder of that panel's opens its files in (`tool`: Clothing mods,
        the Appearance editor's), or "" for a tab a file (`open_item`; the preview leaves those alone)."""
        return next((getattr(src, "tool", "") for o, _t, src in self.explorer.parts
                     if o == owner and getattr(src, "tool", "")), "")

    def open_spawn(self, owner, part, path, trail):
        """A double click on a spawn line under a generator (Explorer ▸ Scripted fights): that
        generator's tab opened or shown, with the box the line stands for picked, in the Inspector and
        scrolled into view (the tab's `show_spawn`; one still reading it does it when the read is done).
        The tab id, or None with the line saying why."""
        tid = self.open_item(owner, path, part=part or None)
        w = self.part_tabs[tid][1] if tid in self.part_tabs else None
        show = getattr(w, "show_spawn", None)
        if show is not None:
            show(list(trail))
        return tid

    # ---- File ▸ Open a file… (step 14, his item 4) ---------------------------------------------
    def _open_start(self):
        """Where the file chooser starts: the folder of the shown tab's file, else the current
        project's root, else nothing (Qt's own)."""
        entry = self.part_tabs.get(self.current_pid() or "")
        path = getattr(entry[1], "path", "") if entry is not None else ""
        if isinstance(path, str) and path:
            return os.path.dirname(path)
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None and hasattr(projects, "current_project") else None
        if p is not None:
            try:
                from core import projectfolders
                return projectfolders.root_of(p) or ""
            except Exception:   # noqa: BLE001 - a project it cannot place: Qt's own start
                return ""
        return ""

    def ask_open_any(self, start):
        """The file chooser of File ▸ Open a file…: a path, or "" (a suite replaces it)."""
        from PySide6.QtWidgets import QFileDialog
        from core import openfile
        path, _ = QFileDialog.getOpenFileName(self, OPEN_A_FILE.rstrip("…"), start, openfile.FILTER)
        return path

    def open_a_file(self, path=None):
        """File ▸ Open a file… (Ctrl+O), on every tab: the file asked for is read to tell its kind
        (`core/openfile.py`) and opens as that kind of tab, or its tab is shown; a file no kind takes
        is said on the line. The tab id, or None with the line saying why."""
        from core import openfile as OF
        if path is None:
            path = self.ask_open_any(self._open_start())
        if not path:
            return None
        path = os.path.normpath(path)
        name = os.path.basename(path)
        kind, why = OF.kind_of(path)
        if kind is None:
            self.say(OF.not_opened(path, why))
            return None
        if kind == OF.ES:
            tid = self.open_es(path)
        elif kind in (OF.SPAWNS, OF.SPELL):
            tid = self.open_server(SV.SPAWNS if kind == OF.SPAWNS else SV.SPELLS, path)
        else:
            owner, part = {OF.WEENIE: (WEENIE_OWNER, None), OF.LANDBLOCK: (LANDBLOCK_OWNER, None),
                           OF.RECIPE: (RECIPE_OWNER, RECIPE_PART), OF.TREASURE: (TREASURE_OWNER, TREASURE_PART),
                           OF.QUEST: (ROW_OWNER, ROW_PART), OF.EVENT: (ROW_OWNER, EVENT_PART)}[kind]
            if not self._part_offered(owner, part):
                self.say(OPEN_NO_PANEL.format(file=name, kind=OF.WORDS[kind]))
                return None
            tid = self.open_item(owner, path, part=part)
        if tid is not None:
            self.say(OPENED_AS.format(file=name, kind=OF.WORDS[kind]))
        return tid

    def open_file_row(self):
        """The window's own File ▸ Open a file… row (`core.filemenu.Row`), made once: every window's
        File puts it in place of a tab's own Open a file…, or as the first row of its Open section."""
        row = getattr(self, "_open_file_row", None)
        if row is None:
            act = self._open_file_action = QAction(OPEN_A_FILE, self)
            act.setToolTip(OPEN_A_FILE_TIP)
            act.triggered.connect(lambda _c=False: self.open_a_file())
            row = self._open_file_row = F.Row(OPEN_A_FILE, True, OPEN_A_FILE_TIP, F.OPEN, act)
            row.section = "open"
        return row

    # ---- a panel that failed to load (step 14, his item 27) --------------------------------------
    def panel_failed(self, name, why):
        """A panel, or a part of one, that did not load: a warning in the dock's Problems on every
        tab, for the session (`window_problems`)."""
        got = (str(name), str(why))
        if got not in self.load_failures:
            self.load_failures.append(got)
            if hasattr(self, "dock"):
                self._fill_dock()

    def window_problems(self):
        """[Problem] the window itself has, whatever tab is shown: each panel that failed to load."""
        from core.problems import WARNING, Problem
        return [Problem(WARNING, PANEL_FAILED.format(name=n, why=w), PANEL_FAILED_PLACE)
                for n, w in self.load_failures]

    def open_draft_tab(self, owner, path, text):
        """A weenie not saved, `text`, held unsaved in the tab of `path` (which need not exist yet): a tab
        already holding `path` takes it (`take_draft`, which refuses over changes of its own), else a new tab
        is made on it. The tab id, or None with the line saying why."""
        tid = self.find_item_tab(owner, path)
        if tid is None:
            return self.open_item(owner, path, draft=text)
        w = self.part_tabs[tid][1]
        refused = w.take_draft(text) if hasattr(w, "take_draft") else NOT_OPENED.format(
            file=os.path.basename(path), why="its tab cannot take a weenie not saved")
        if refused:
            self.say(refused)
            return None
        self.show_tab(tid)
        return tid

    def _npc_headings(self, host):
        """A saved NPC's weenie tab asks for the NPC Builder's headings (step 4, piece 2): its
        `HEADINGS` part, made with only the services it declares, over that tab. None when the NPC
        Builder is not there (the plain weenie tab stays)."""
        spec = next((s for s in self.specs if s.id == NPC_OWNER), None)
        part = P.part_of(spec, P.HEADINGS) if spec is not None else None
        if part is None:
            return None
        return P.load_part(part)(hand(spec, self.services), host)

    def _gen_headings(self, host):
        """A generator's weenie tab asks for the Relative placement generator heading (step 5, piece
        3): the Landblock editor's `HEADINGS` part, made with only the services it declares, over that
        tab. None when the Landblock editor is not there (the plain weenie tab stays)."""
        spec = next((s for s in self.specs if s.id == GEN_OWNER), None)
        part = P.part_of(spec, P.HEADINGS) if spec is not None else None
        if part is None:
            return None
        return P.load_part(part)(hand(spec, self.services), host)

    def _spec_of(self, owner):
        return next((s for s in self.specs if s.id == owner), None)

    def _icon_headings(self, host):
        """A weenie tab's Edit Icon asks for the Icon Editor's heading (step 11, piece 1): its `HEADINGS`
        part, made with only the services it declares, over that tab. None when the Icon Editor is not
        there."""
        spec = self._spec_of(ICON_OWNER)
        part = P.part_of(spec, P.HEADINGS) if spec is not None else None
        if part is None:
            return None
        return P.load_part(part)(hand(spec, self.services), host)

    def _batch_headings(self, host):
        """A weenie tab asks for the Batch maker's heading (step 12, piece 1): its `HEADINGS` part, made
        with only the services it declares, over that tab. None when the Batch maker is not there."""
        spec = self._spec_of(BATCH_OWNER)
        part = P.part_of(spec, P.HEADINGS) if spec is not None else None
        if part is None:
            return None
        unsaved = self.services.get("unsaved")
        start = unsaved.mark() if unsaved is not None else 0
        made = P.load_part(part)(hand(spec, self.services), host)
        tid = getattr(host, "tab_id", None)
        if unsaved is not None and tid in self._unsaved_marks:     # its copies not written: this tab's work too
            self._unsaved_marks[tid] = [*self._unsaved_marks[tid], *range(start, unsaved.mark())]
        return made

    def _retitle_side(self, pid):
        """The right pane's title for the tab shown: what its heading shown says (the Icon Editor's,
        step 11), else the pane's own."""
        if pid != self.tabs_open.current() or pid in self.popped:
            return
        entry = self.part_tabs.get(pid)
        words = ""
        if entry is not None and hasattr(entry[1], "side_heading"):
            try:
                words = entry[1].side_heading() or ""
            except Exception:
                words = ""
        pane = self.panes[P.INSPECTOR]
        want = words or P.BY_ID[P.INSPECTOR].heading
        if pane.words.text() != want:
            pane.set_heading(want)

    @staticmethod
    def _drop_part_widget(w):
        let_go = getattr(w, "let_go", None)
        if let_go is not None:
            let_go()
        w.deleteLater()

    def _let_go_part(self, tid):
        """A tab of one thing closed: its widget let go and gone, its right pane part with it."""
        _owner, w = self.part_tabs.pop(tid)
        self._tab_part.pop(tid, None)
        for k in [k for k, v in self._tool_tabs.items() if v == tid]:
            del self._tool_tabs[k]
        side = getattr(w, "_side", None)
        if side is not None and self.side_stack.indexOf(side) >= 0:
            self.side_stack.removeWidget(side)
            side.deleteLater()
        left = getattr(w, "_left", None)       # what it lent the left pane (`_lend_panes`)
        if left is not None and self.left_stack.indexOf(left) >= 0:
            if self.left_stack.currentWidget() is left:
                self._left_back()
            self.left_stack.removeWidget(left)
            left.deleteLater()
        self._unsaved_marks.pop(tid, None)
        at = self._pages.pop(tid)
        self.stack.remove_page(w)
        for k, i in list(self._pages.items()):
            if i > at:
                self._pages[k] = i - 1
        self._drop_part_widget(w)
