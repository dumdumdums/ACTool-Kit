"""The left pane's other contents: the GitHub pane, the left pane lent to a tab and its tabs
(`_lent_left`, `find_in_left`), the Library (`_library_pane`, `library_sent`, `_library_open`, `library_copy`) and
the Search pane (`_search_pane`, `property_search`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from core import dock as D
from core.handoff import MODELS as WEAR_OWNER
from core import panes as P
from core import esfiles as ES
from core.server import serverfolders as SV

from .framewords import (LIBRARY_HEADING, SEARCH_HEADING, SEARCH_BY_PROPERTY, LIB_OPENED, LIB_NO_COPY,
                         LIB_UNKNOWN, LIB_FILE_OPENED, LIB_GONE, LIB_FIGHT_OPENED, LIB_TEMPLATE_OPENED,
                         FIGHT_OWNER, FIGHT_SAVED, QUEST_OWNER, QUEST_PART, ROW_OWNER, ROW_PART, EVENT_PART,
                         TREASURE_OWNER, TREASURE_PART, RECIPE_OWNER, RECIPE_PART, WEENIE_OWNER,
                         LANDBLOCK_OWNER, ICON_OWNER, NO_ICON_TAB)


class FrameLeft:
    """The left pane's GitHub, Library and Search: the frame's part."""

    def _build_github(self):
        """The GitHub pane (step 13), made from `core` as the window starts and kept in the left
        pane's stack; it registers the right click's History on GitHub… with the hand-off."""
        self.github_pane = None
        if self.services.get("github") is None or self.services.get("projects") is None:
            return
        from core.githubpane import GitHubPane
        self.github_pane = GitHubPane(self.services, say=self.say)
        self.left_stack.addWidget(self.github_pane)
        handoff = self.services.get("handoff")
        if handoff is not None:
            handoff.accept_file_history(self.github_pane.github_history_of, self.github_pane.github_history_offered)

    def _left_shown(self):
        """The left pane shows what the icon bar's lit button says: the GitHub pane, the Library, or the
        Explorer (or the part the tab shown lends it)."""
        if self.left_shows == "GitHub" and getattr(self, "github_pane", None) is not None:
            from core.githubpane import HEADING
            self.left_stack.setCurrentWidget(self.github_pane)
            self.panes[P.CONTENT].set_heading(HEADING)
            for b in (self.new_button, self.more_button):       # the Explorer's, not the pane's
                b.hide()
        elif self.left_shows in ("Library", "Search"):          # the Library or Search, whatever tab is shown
            self._left_back()
        else:
            w = self.part_tabs[self._lent][1] if self._lent in getattr(self, "part_tabs", {}) else None
            left = w.left() if w is not None and hasattr(w, "left") else None
            if left is not None and self.left_stack.indexOf(left) >= 0:     # the tab shown lends its own
                self._show_lent_left(w, left)
            else:
                self._left_back()
        self._sync_left_tabs()

    def _lent_left(self):
        """(the tab lending the left pane, its part), or (None, None)."""
        w = self.part_tabs[self._lent][1] if self._lent in getattr(self, "part_tabs", {}) else None
        left = w.left() if w is not None and hasattr(w, "left") else None
        return (w, left) if left is not None and self.left_stack.indexOf(left) >= 0 else (None, None)

    def _show_lent_left(self, w, left):
        """The left pane shows the part a tab lends it, or the Explorer where he picked its tab
        (`left_pick`); the Explorer's + New and More only with the Explorer."""
        explorer = self.left_pick == "explorer"
        self.left_stack.setCurrentWidget(self.content_split if explorer else left)
        self.panes[P.CONTENT].set_heading(
            P.BY_ID[P.CONTENT].heading if explorer
            else getattr(w, "left_heading", "") or P.BY_ID[P.CONTENT].heading)
        for b in (self.new_button, self.more_button):
            b.setVisible(explorer)

    def _sync_left_tabs(self):
        """The Explorer and part tabs over the left pane: shown while a tab lends it its part and
        no icon button's content (GitHub, Library, Search) is in it."""
        w, left = self._lent_left()
        show = left is not None and self.left_shows not in ("GitHub", "Library", "Search")
        if show:
            self.left_tabs.setTabText(1, getattr(w, "left_tab", "") or getattr(w, "left_heading", "").capitalize())
            self.left_tabs.blockSignals(True)
            self.left_tabs.setCurrentIndex(0 if self.left_pick == "explorer" else 1)
            self.left_tabs.blockSignals(False)
        self.left_tabs.setVisible(show)

    def _left_tab_clicked(self, i):
        """Either tab over the left pane, at any time."""
        w, left = self._lent_left()
        if left is None:
            return
        self.left_pick = "explorer" if i == 0 else "lent"
        self._show_lent_left(w, left)

    def find_in_left(self):
        """Ctrl+F: the filter box of the left pane's Explorer or Library, whichever is showing, takes the cursor;
        with the left pane closed or showing something else, nothing. Whether one did."""
        if not self._pane_open(P.CONTENT):
            return False
        if self.left_shows == "Library" and getattr(self, "library_pane", None) is not None:
            box = self.library_pane.explorer
        elif self.left_shows == "Content" and self.left_stack.currentWidget() is self.content_split:
            box = self.explorer
        else:
            return False
        box.focus_filter()
        return True

    def _left_back(self):
        """The left pane shows the Explorer again under its own heading, or the Library under LIBRARY
        with no + New or More (step 13); with GitHub lit, the GitHub pane (`_left_shown`)."""
        if self.left_shows == "GitHub" and getattr(self, "github_pane", None) is not None:
            return self._left_shown()
        pane = {"Library": self._library_pane, "Search": self._search_pane}.get(self.left_shows)
        self.left_stack.setCurrentWidget(pane() if pane is not None else self.content_split)
        self.panes[P.CONTENT].set_heading({"Library": LIBRARY_HEADING, "Search": SEARCH_HEADING}.get(
            self.left_shows, P.BY_ID[P.CONTENT].heading))
        for b in (self.new_button, self.more_button):
            b.setVisible(pane is None)
        self._sync_left_tabs()

    def _library_pane(self):
        """The Library pane (`core/librarypane.py`), made and its reading started the first time it is
        shown, then kept."""
        pane = getattr(self, "library_pane", None)
        if pane is None:
            from core.librarypane import LibraryPane
            pane = self.library_pane = LibraryPane(self.services.get("handoff"), services=self.services)
            self.left_stack.addWidget(pane)
            pane.start()
        return pane

    def _search_pane(self):
        """The Search pane (`core/searchpane.py`), made the first time it is shown, then kept; its property
        search's results go to the bottom dock's Search results, and a weenie found opens as a tab."""
        pane = getattr(self, "search_pane", None)
        if pane is None:
            from core.searchpane import SearchPane
            pane = self.search_pane = SearchPane(self.services)
            pane.set_opener(lambda path: self._found_opened(path))
            got = pane.by_property
            got.results_shown.connect(lambda: (self.dock.offer_search(got.results), self.open_dock(D.SEARCH)))
            got.results_closed.connect(lambda: self.dock.offer_search(None))
            self.left_stack.addWidget(pane)
        return pane

    def _found_opened(self, path):
        """A weenie of the project found by Search: its ordinary tab, opened or shown. What it did."""
        tid = self.open_item(WEENIE_OWNER, path)
        return "" if tid is not None else (self._line.text() if hasattr(self, "_line") else "")

    def property_search(self):
        """Tools ▸ Property search: the Search pane shown on By property, never folded by it."""
        pane = self._search_pane()
        pane.show_search(SEARCH_BY_PROPERTY)
        if not (self._pane_open(P.CONTENT) and self.left_shows == "Search"):
            self.icon_clicked("Search")
        return pane

    def library_sent(self, path):
        """A Library item handed over (`core.handoff.send_open_library`: the Library's double click, the Search
        pane's Base ACE rows): opened as `_library_open` opens it, in a tab that stays - the Library's preview
        tab, when that is what shows it, kept (`shell/framepreview.py`). What it did."""
        said = self._library_open(path)
        if self.preview_pid is not None and self.current_pid() == self.preview_pid and path == self._preview_item:
            self.keep_preview()
        return said

    def _library_open(self, path):
        """A Library item opened (the double click's and the preview's one way in; step 13, piece 1): one of Base
        ACE's weenies, recipes, quest rows, events and treasure tables (piece 2) as a read-only tab of its
        kind (Make project copy on it), or that tab shown; its outdoor spawns and spells as their read-only
        tabs (`core/server/servertabs.py`, piece 2); Icons the Icon Editor's tab of its own; a model the
        Appearance editor's tab with that Setup as the Base. What it did."""
        from core import librarytree as LT
        kind, key = LT.split(path)
        if kind == LT.ICON_KIND:
            spec = self._spec_of(ICON_OWNER)
            tool = self._own_tool(spec) if spec is not None else None
            tid = self.open_tool(ICON_OWNER, tool.title) if tool is not None else None
            if tid is None:
                self.say(NO_ICON_TAB)
                return NO_ICON_TAB
            return ""
        if kind == LT.MODEL and isinstance(key, int):
            said = self.wear_sent({"setup": key, "name": f"Setup 0x{key:08X}"})
            self.say(said)
            return said
        if kind in (LT.SEARCHED[LT.SPAWNS][0], LT.SEARCHED[LT.SPELLS][0]) and isinstance(key, int):
            from core.server import servertabs     # Base ACE's outdoor spawns or spell: their read-only tab (piece 2)
            spawns = kind == LT.SEARCHED[LT.SPAWNS][0]
            tid = (servertabs.open_base_spawns if spawns else servertabs.open_base_spell)(self, key)
            if tid is None:
                return self._line.text() if hasattr(self, "_line") else ""
            return ""
        if kind == LT.FILE:
            return self._library_file(*LT.split_file(key))
        if kind == LT.LANDBLOCK_KIND and isinstance(key, int):
            return self._library_landblock(key)
        if kind == LT.KIND[LT.WEENIES] and isinstance(key, int):
            what = f"weenie {key}"
            tid = self.library_tab(path)
            if tid is not None:
                self.show_tab(tid)
                return ""
            tid = self.open_item(WEENIE_OWNER, "", base=key)
            w = self.part_tabs[tid][1] if tid in self.part_tabs else None
            if w is None or not hasattr(w, "show_library") or not w.show_library():
                return self._line.text() if hasattr(self, "_line") else ""
        elif kind == LT.KIND[LT.RECIPES] and isinstance(key, int):
            what = f"recipe {key}"
            tid = self.library_tab(path)
            if tid is not None:
                self.show_tab(tid)
                return ""
            tid = self.open_item(RECIPE_OWNER, "", new={"start": "base", "from": key, "read_only": True},
                                 part=RECIPE_PART)
            if tid is None:
                return self._line.text() if hasattr(self, "_line") else ""
        elif kind in (LT.KIND[LT.QUESTS], LT.KIND[LT.EVENTS], LT.WIELDED, LT.DEATH) and key != "":
            # a quest row, an event, a wielded table or a death row: its tab read-only (piece 2)
            owner, part, what = {LT.KIND[LT.QUESTS]: (ROW_OWNER, ROW_PART, f"quest row {key}"),
                                 LT.KIND[LT.EVENTS]: (ROW_OWNER, EVENT_PART, f"event {key}"),
                                 LT.WIELDED: (TREASURE_OWNER, TREASURE_PART, f"wielded table {key}"),
                                 LT.DEATH: (TREASURE_OWNER, TREASURE_PART, f"death row {key}")}[kind]
            tid = next((t for t, (o, w) in self.part_tabs.items() if o == owner and hasattr(w, "holds_library")
                        and w.holds_library(path)), None)
            if tid is not None:
                self.show_tab(tid)
                return ""
            new = {"start": "base", "from": key, "read_only": True, "library": path}
            if owner == TREASURE_OWNER:
                new.update(kind="wielded" if kind == LT.WIELDED else "death", type=key)
            if self.open_item(owner, "", new=new, part=part) is None:
                return self._line.text() if hasattr(self, "_line") else ""
        else:
            said = LIB_UNKNOWN.format(path=path)
            self.say(said)
            return said
        said = LIB_OPENED.format(what=what)
        self.say(said)
        return said

    def library_tab(self, path):
        """The open tab already showing this Library item - one of Base ACE's weenies or recipes, the two kinds
        the preview may give its tab (`shell/framepreview.py`, `_preview_reuse`) - or None; None for any other
        kind (`_library_open` finds those itself)."""
        from core import librarytree as LT
        kind, key = LT.split(path)
        if not isinstance(key, int):
            return None
        if kind == LT.KIND[LT.WEENIES]:
            return self.find_base_tab(WEENIE_OWNER, key)
        if kind == LT.KIND[LT.RECIPES]:
            return next((t for t, (o, w) in self.part_tabs.items() if o == RECIPE_OWNER and getattr(w, "read_only", False)
                         and not getattr(w, "whose", "") and getattr(getattr(w, "rf", None), "recipe_id", None) == key),
                        None)
        return None

    def _library_landblock(self, lb):
        """A Library ▸ Base ACE ▸ Landblocks item (step 14): the current project's file for that landblock
        if it has one, else a landblock tab with no file, as the old list and an outdoor spawns tab's
        Open landblock open it (`core.server.servertabs`). What it did: "" with its tab open."""
        if self._landblock_tab(lb) is None:
            return self._line.text() if hasattr(self, "_line") else ""
        return ""

    def _landblock_tab(self, lb):
        """The tab `_library_landblock` opens or shows, its id (None when none opened)."""
        from core.landblock import landblockfiles
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None and hasattr(projects, "current_project") else None
        got = None
        if p is not None:
            try:
                got = landblockfiles.project_version(p, lb)
            except Exception:              # noqa: BLE001 - an unreadable file: a landblock tab with no file
                got = None
        if got is not None and got.path:
            return self.open_item(LANDBLOCK_OWNER, got.path)
        return self.open_item(LANDBLOCK_OWNER, "", new={"landblock": lb})

    def ask_landblock(self, own):
        """Which landblock to open (`core/landblock/landblockpick.py`), `own` the project's own landblock numbers
        listed first: a number, or None when cancelled. A suite replaces it."""
        from core.landblock import landblockpick
        return landblockpick.ask(self, own)

    def choose_landblock(self):
        """Ask which landblock to open and open it as `_library_landblock` does: the project's own file for it if
        it has one, else a landblock tab with no file. The tab's id, or None when
        cancelled or nothing opened."""
        from core.landblock import landblockfiles
        from core.landblock.landblockfolder import is_landblock_name
        projects = self.services.get("projects")
        p = projects.current_project() if projects is not None and hasattr(projects, "current_project") else None
        own = set()
        folder = landblockfiles.folder_of(p) if p is not None else None
        if folder and os.path.isdir(folder):
            own = {int(f[:4], 16) for f in os.listdir(folder) if is_landblock_name(f)}
        lb = self.ask_landblock(sorted(own))
        if lb is None:
            return None
        return self._landblock_tab(int(lb))

    def library_copy(self, path):
        """Make project copy on a Library item (`core.handoff.send_copy_library`; a right click on a
        Landblocks item, Dec 8): its landblock tab opened as a double click opens it, and that tab's own
        Make project copy run, so File \u25b8 Save landblock's writer is the only one. What it said."""
        from core import librarytree as LT
        kind, key = LT.split(path)
        if kind != LT.LANDBLOCK_KIND or not isinstance(key, int):
            said = LIB_NO_COPY.format(path=path)
            self.say(said)
            return said
        tid = self._landblock_tab(key)
        tab = self.part_tabs[tid][1] if tid in self.part_tabs else None
        if tab is None or not hasattr(tab, "make_project_copy"):
            return self._line.text() if hasattr(self, "_line") else ""
        tab.make_project_copy()
        return getattr(tab, "said", "") or ""

    def _library_file(self, kind, path):
        """A file from the Library's Other projects, Other folders or Templates (pieces 3 to 5): its tab,
        read-only with Make project copy (a template's with Edit this template too), or that tab shown; an
        outdoor spawns or spell file as its read-only tab; an EmoteScript file or a top generator read-only,
        and a clothing mod, saved encounter or quest template where its panel opens it. What it did."""
        from core import librarytree as LT
        path = os.path.normpath(path) if path else ""
        if not path or not os.path.isfile(path):
            said = LIB_GONE.format(file=os.path.basename(path) or "?")
            self.say(said)
            return said
        whose = LT.whose(self.services.get("projects"), path)
        if kind in (LT.FILE_SPAWNS, LT.FILE_SPELLS):
            tid = self.open_server(SV.SPAWNS if kind == LT.FILE_SPAWNS else SV.SPELLS, path)
            return "" if tid is not None else (self._line.text() if hasattr(self, "_line") else "")
        item = LT.file_path(kind, path)
        tid = next((t for t, (o, w) in self.part_tabs.items() if hasattr(w, "holds_library")
                    and w.holds_library(item)), None)
        if tid is not None:
            self.show_tab(tid)
            return ""
        template = whose == LT.WHOSE_TEMPLATES
        name = os.path.splitext(os.path.basename(path))[0]
        said = LIB_FILE_OPENED.format(name=name, whose=whose)
        if kind == LT.FILE_ES:
            if self.find_item_tab(ES.OWNER, path) is None:
                tid = self._open_es(path, {"whose": whose, "item": item})
            else:                                  # open already as his own tab: shown as it is
                tid = self.open_es(path)
            if tid is None:
                return self._line.text() if hasattr(self, "_line") else ""
        elif kind == LT.FILE_FIGHTS:
            tid = self.find_item_tab(FIGHT_OWNER, path)
            if tid is not None:                    # a tab of his own holds that tree: shown as it is
                self.show_tab(tid)
                return ""
            folders, whose = LT.fight_folders(self.services.get("projects"), path)
            new = {"read_only": True, "from": path, "folders": folders, "whose": whose, "library": item}
            if self.open_item(FIGHT_OWNER, "", new=new) is None:
                return self._line.text() if hasattr(self, "_line") else ""
            said = LIB_FIGHT_OPENED.format(name=name, whose=whose)
        elif kind in (LT.FILE_CLOTHING, LT.FILE_ENCOUNTER_T, LT.FILE_QUEST_T):
            tid = (self.open_item(WEAR_OWNER, path) if kind == LT.FILE_CLOTHING else
                   self.open_item(FIGHT_OWNER, "", new={"start": FIGHT_SAVED, "from": path})
                   if kind == LT.FILE_ENCOUNTER_T else
                   self.open_item(QUEST_OWNER, "", new={"template": path}, part=QUEST_PART))
            if tid is None:
                return self._line.text() if hasattr(self, "_line") else ""
            said = LIB_TEMPLATE_OPENED.format(name=name)
        elif kind == LT.FILE_WEENIES:
            tid = self.find_item_tab(WEENIE_OWNER, path)
            if tid is not None:                    # open already as his own tab: shown as it is
                self.show_tab(tid)
                return ""
            tid = self.open_item(WEENIE_OWNER, path)
            w = self.part_tabs[tid][1] if tid in self.part_tabs else None
            if w is None or not hasattr(w, "show_library") or not w.show_library(whose=whose, item=item):
                return self._line.text() if hasattr(self, "_line") else ""
        elif kind in (LT.FILE_RECIPES, LT.FILE_QUESTS, LT.FILE_EVENTS, LT.WIELDED, LT.DEATH):
            owner, part = {LT.FILE_RECIPES: (RECIPE_OWNER, RECIPE_PART), LT.FILE_QUESTS: (ROW_OWNER, ROW_PART),
                           LT.FILE_EVENTS: (ROW_OWNER, EVENT_PART), LT.WIELDED: (TREASURE_OWNER, TREASURE_PART),
                           LT.DEATH: (TREASURE_OWNER, TREASURE_PART)}[kind]
            new = {"start": "file", "from": path, "read_only": True, "library": item, "whose": whose,
                   "template": template}
            if owner == TREASURE_OWNER:
                new["kind"] = "wielded" if kind == LT.WIELDED else "death"
            if self.open_item(owner, "", new=new, part=part) is None:
                return self._line.text() if hasattr(self, "_line") else ""
        else:
            said = LIB_UNKNOWN.format(path=item)
            self.say(said)
            return said
        self.say(said)
        return said
