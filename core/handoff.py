"""How one panel hands something to another without importing it.

A panel may import core and nothing else, so the Appearance editor cannot reach into
a weenie tab to put a look on the open weenie. Instead both talk to this,
which the application creates once and passes to every panel as the
"handoff" service:

    a weenie tab        said = handoff.send_wear({"cloth": 0x10000044, ..., "tab": its tab id})
    the shell           handoff.set_opener(self.show_panel)
    the shell           handoff.accept_wear_tab(self.wear_sent)    # the Appearance editor's tab (step 10)
                        handoff.provide_weenie_tabs(self.weenie_tabs)
                        handoff.accept_look_to(self.look_to)
                        handoff.accept_look_reopen(self.look_reopen)
    the Appearance editor's tab    tabs = handoff.fetch_weenie_tabs()
                        said = handoff.send_look_to(tab, {"name": ..., "rows": [...]})
                        got = handoff.send_look_reopen(path, {"name": ..., "rows": [...]})
                        got = handoff.send_save_weenie(tab)     # {"saved", "said"}: the tab's own Save

    a weenie tab        handoff.accept_look(self.apply_look)       # its Edit appearance pressed (claim_round_trip)
                        handoff.provide_weenie(self.open_wcid)
                        handoff.provide_weenie_state(self.weenie_state)
    the Appearance editor    said = handoff.send_look({"name": ..., "rows": [...]})
                        wcid = handoff.fetch_weenie()
                        state = handoff.fetch_weenie_state()

    the Appearance editor    said = handoff.send_new_weenie({"name": ..., "rows": [...], "wcid": ...})
    a Recipe tab        said = handoff.send_open_weenie(2469)
    a weenie tab        handoff.provide_weenie_file(self.open_path)
    the Batch maker     path = handoff.fetch_weenie_file()
    the Batch maker     said = handoff.send_open_file(first_written_path)

    the shell           handoff.accept_weenie_sent(self.weenie_sent)          # step 14: a weenie tab, not the panel
                        handoff.accept_new_weenie_look(self.new_weenie_look)  # the New weenie window, a look carried
                        handoff.provide_weenie_tab_call(self.weenie_tab_call) # the weenie tab shown last asked
                        handoff.accept_to_place_tab(self.to_place_sent)       # a landblock tab's To place
                        handoff.provide_open_encounter_tab(self.open_encounter)   # the Scripted fight tab's

    the shell           handoff.accept_outline(self.outline_sent)
    Encounters' Quest builder, the Quests/Events SQL Editor
                        said = handoff.send_outline({"wcid": 29051, "path": "...29051 Seneschal Dalmour.sql"})
                        said = handoff.send_outline({"wcid": 29051, "base": True})
                        said = handoff.send_outline({"wcid": 29051, "path": "...", "text": sql})  # unsaved

    the Project panel   handoff.accept_new_project(self.new_project)
    the shell           handoff.send_new_project()

    the shell           handoff.accept_weenie_windows(self.new_weenie, self.rename_weenie)
    a weenie tab        said = handoff.send_new_weenie_window()             # File ▸ New ▸ Weenie…
                        said = handoff.send_new_weenie_window(path)         # Edit ▸ Duplicate
                        said = handoff.send_rename_weenie(path)             # Edit ▸ Rename…
    an NPC's WCID box   said = handoff.send_rename_weenie(path, wcid)       # the window, that number in it

    the shell           handoff.accept_file_history(pane.github_history_of, pane.github_history_offered)
                        (the GitHub pane, core/githubpane.py)
    the shell, the Project panel   said = handoff.send_file_history(path)    # a weenie's right click

    the Project panel   handoff.accept_folder_action(self.folder_from_menu)
    the shell           said = handoff.send_folder_action("unassign")    # a key of FOLDER_ROWS

    the shell           handoff.accept_new_npc(self.new_npc_sent)   # a new NPC's tab (step 4)
    Encounters' Quest builder
                        handoff.accept_npc_made(self.npc_made, shows="encounters:3")   # its tab
                        said = handoff.send_new_npc({"quest": "FindTheCrystal", "project": "MyProject"})
    the NPC Builder     said = handoff.send_npc_made({"wcid": 900101, "path": "...", "name": "Ama"})
                        said = handoff.send_npc_made({"cancelled": True})
    the shell           handoff.accept_new_weenie_for(self.new_weenie_for)   # a role card's New…
    a Quest tab         said = handoff.send_new_weenie_for({"role": "item", "kinds": ("Items",), "quest": "Q",
                                                            "project": "MyProject"}, self.npc_made, shows="encounters:3")
    Encounters' Complex Encounter and Quest builder pages
                        said = handoff.send_to_place({"project": "MyProject", "group": core.toplace.Group.blob()})
    the Landblock editor    got = handoff.fetch_open_encounter()    # a Group's blob, or a sentence
    the shell           handoff.accept_open_quest(self.quest_row_sent)     # a Quest row tab (step 7)
    a Quest tab, a Scripted fight tab    said = handoff.send_open_quest(".../quests/FindTheCrystal.sql")
    the shell           handoff.accept_close_tab(self.close_tab)           # a tab closing itself
    a Scripted fight tab's form    closed = handoff.send_close_tab(its tab id)   # Cancel; False when it stayed open
    the shell           handoff.accept_open_event(self.event_sent)         # an Event tab (step 7)
    the Events and signals tab    said = handoff.send_open_event(".../events/HoshWaveOne.sql")
    the shell           handoff.accept_open_recipe(self.recipe_sent)   # a Recipe tab (step 9)
    a weenie tab's References    said = handoff.send_open_recipe(".../recipes/7001 Pie.sql")
    the shell           handoff.accept_open_landblock_tab(self.landblock_sent)   # a landblock tab (the Plan's Other things)
    the Plan tab        said = handoff.send_open_landblock_tab(".../landblocks/A9B4.sql")
    the Plan tab        handoff.accept_make_all(self.make_all)      # its Make all not made (N)
    the Home tab        made = handoff.send_make_all()              # the Plan shown, its Make all done
                        said = handoff.open_panel("plan")           # a panel opened whole, shown by its id
    the shell           handoff.accept_open_treasure(self.treasure_sent)   # a Treasure table tab (step 8)
    a weenie tab's References    said = handoff.send_open_treasure(".../treasurewield/Wielded 9001.sql", by={"wcid": 5772, "name": "...", "path": "..."})
    the shell           handoff.accept_open_library(self.library_sent)   # the Library's items (step 13)
    the Library pane    said = handoff.send_open_library("weenies:1")    # `core/librarytree.py`'s paths
    the shell           handoff.accept_preview_library(self.library_preview)   # one click: the preview tab
    the Library pane    said = handoff.send_preview_library("weenies:1")  # "" while it will be shown, or why not
    the shell           handoff.accept_copy_library(self.library_copy)   # Make project copy on a Library item
    the Library pane    said = handoff.send_copy_library("landblocks:88")   # a landblock's right click
                        said = handoff.send_open_library("icons:")       # the Icon Editor's tab of its own
                        said = handoff.send_open_library("model:0x02000001")   # the Appearance editor, that Base
    the shell           handoff.accept_use_on_weenies(self.use_on_weenies)   # Use on the open weenie (step 8)
    a Treasure table tab    got = handoff.send_use_on_weenies({"name": "wielded treasure table 5921", "kind": "wielded",
                                    "type": 5921, "rows": [("weenie_properties_d_i_d", 32, 5921)]})
    the shell           handoff.set_installed(["weenie", "npcs", ...])
                        handoff.installed("npcs")      # True, False, or None when not told

"New NPC" is the Quest builder's: a new NPC's tab is opened (the shell's) with a
blank NPC made "for" the quest named, and when that NPC is saved it is sent back to the Quest
builder, which is shown (the Quest tab that asked, or the Encounters panel) and takes it as the
quest's NPC; Cancel there sends back that none was made, and closing its tab unsaved sends that it was closed (the
shell's, `made_waiting`). A role card's New… is the same answer for a weenie: the
shell's New weenie window, the weenie it makes opened as a tab and, written, sent back the same way to the
Quest tab that asked (`send_new_weenie_for`), at once, so an NPC waiting for another Quest tab still goes
there. Since step 7 of the window's rebuild
nothing here opens the whole NPC Builder panel: it is no longer in the panel list. Whether the NPC Builder is installed at all is the shell's to say
(`set_installed`), so the button can be greyed with a reason before it is pressed.

"Place in the Landblock editor…"
is the Complex Encounter and Quest builder pages': what the encounter or quest shown needs
standing in the world (`core.toplace`, worked out by the page) goes to a landblock tab's
To place (the one shown last, shown with To place's heading). With none open the shell asks which
landblock to open (`core/landblock/landblockpick.py`, 5c), opens it and puts the
encounter there; Cancel opens nothing and the line says where a landblock is opened
(NO_LANDBLOCK_CHOSEN). Its "Load ▸ What Complex Encounter has open" asks the other way: the Scripted
fight tab shown last. Both carry plain data, never a panel's objects.

**Step 14 of the window's rebuild, piece 1: no hand-off opens, or needs, a whole
panel** (the Project panel, which is the Projects tab, apart). Where the shell takes one it alone
takes it: a weenie by WCID or file as a weenie tab (`accept_weenie_sent`), a template's new weenie
through the New weenie window (`accept_new_weenie_look`), what is to place on a landblock tab's To
place (`accept_to_place_tab`) and the encounter a landblock tab loads from a Scripted fight tab
(`provide_open_encounter_tab`), every look shown in the Appearance editor's tab (`accept_wear_tab`).
With no shell to take them they say so (a suite's alone); since step 14's pruning (piece 7) the
whole Weenie panel is gone and with it its receivers (`accept_open_weenie`, `accept_open_file`,
`accept_new_weenie`). A look and the open weenie's WCID, state and file go to the weenie
tab that claimed them (whose Edit appearance or Edit Icon was pressed last, while it is open), and
with none the weenie tab shown last (`provide_weenie_tab_call`). Icon layers have no hand-off: the
Icon Editor on a weenie's tab reads and puts them on the tab itself (`panels/icons/ontab.py`). "Open a landblock" (`send_open_landblock`, which nothing sent)
and the Projects tab's "open folders in the weenie list" (`send_open_folders`; his "drop", Dec 5) are
gone.

"New project" is the Project menu's entry of that name: it shows the Project panel
(building it the first time) and does what the panel's own "New project…" does.

"Outline" (step 2 of the window's rebuild, piece 3; his "go", Dec 2) opens a weenie's tab,
its Emotes tab shown on Outline (the advanced emote editor's outline, `core.emoteoutline`):
a file by its path, or one of Base ACE's by its WCID, whose tab Save writes into the
current project under the same WCID. The shell takes it, since it is the shell that opens
tabs. With `text` (the Quest builder's No to saving first; his walkthrough of Dec 7, item 33)
it carries a weenie not saved: the SQL a save would write to `path`, which need not exist yet.
The tab opens on that text as unsaved changes, marked Modified, nothing written until its own
Save writes `path`; a tab already holding `path` takes the text only if it has no changes of
its own (one holding exactly that text is just shown).

"Weenie windows" (step 2 of the window's rebuild, piece 4): the New weenie window and the
Rename… window are the shell's to open (`core/weenie/newweenie.py`), since it is the shell
that opens tabs; a weenie tab asks for them from File ▸ New, Edit ▸ Duplicate and
Edit ▸ Rename….

"Edit appearance" on a weenie tab is the wear exchange: the weenie's look
goes to the Appearance editor, which remembers whose it is; its Save sends the changed
look back.

An item sent to be worn opens the Appearance editor first when it is not built yet:
the shell lends the handoff a way to open a panel by its id. With the new window (step 10
of its rebuild, piece 3) the shell takes it itself (`accept_wear_tab`): the Appearance
editor's tab is opened, or shown, on that look, and its Save puts the look on the weenie tab it
came from (`fetch_weenie_tabs`, `send_look_to`), or, that tab closed since and he says so, on the
weenie opened again as a tab (`send_look_reopen`). Then the weenie is saved too, through that tab's own
Save (`send_save_weenie`, the shell's `provide_weenie_tab_call` asked "save"), asked first when the tab had other edits not saved (`fetch_weenie_tabs`'
"unsaved"); "Put this model on <weenie>" puts only the Setup and its tables on that tab, saving nothing.

The receiver is held weakly, so a closed Weenie panel is not kept alive by
this and simply stops receiving. With no receiver, sending says so rather than
failing: the Weenie panel is only built the first time it is opened.
"""
import weakref

NO_RECEIVER = "Open a weenie in a tab first"
NO_MODELS = "The Appearance editor could not be opened"
NO_ICONS = "The icon viewer could not be opened"
NO_WEENIE_PANEL = "That weenie's tab could not be opened"
NO_WEENIE_TAB = "The window could not open a weenie's tab to show these emotes"
NO_WEENIE_WINDOWS = "The window could not open the New weenie or Rename… window"
NO_PROJECTS = "The Project tab could not be opened to make a project"
NO_PROJECT_FOLDERS = "The Project tab could not be opened to change a project's folders"
NO_HISTORY = "GitHub for projects is not available here, so a file's history cannot be shown"
# the menu bar's Project ▸ Project folders rows: (key, words, tooltip). The shell shows them and the
# Project panel does them (`send_folder_action`); the panel's own Folders drop-down is gone.
FOLDER_ROWS = (
    ("assign", "Assign to current project…", "Add an existing folder to the current project"),
    ("newfolder", "New Folder for current project…", "Make a folder on disk and assign it to the current project"),
    ("unassign", "Unassign folder for current project…", "Choose a project's folder and take it out of the project; "
     "it stays on disk unless you tick to send it to the system's bin"),
    ("move", "Move a folder or merge projects…", "Move one folder to another project, or merge a whole project "
     "into another; nothing on disk moves"),
    ("location", "Change project location…", "Choose a project and move it, with its folders, to another "
     "folder, as they are or sorted into the sub folders AC Toolkit makes; shown before anything moves"),
)
NO_NEW_NPC = "The window could not open a new NPC's tab"
NO_QUEST_BUILDER = "The Quest tab could not be opened to take the NPC"
NO_QUEST_EDITOR = "The window could not open that quest file as a Quest row tab"
NO_EVENT_EDITOR = "The window could not open that event file as an Event tab"
NO_RECIPE_EDITOR = "The window could not open that recipe file as a Recipe tab"
NO_LANDBLOCK_TAB_EDITOR = "The window could not open that landblock file as a landblock tab"
NO_TREASURE_EDITOR = "The window could not open that treasure table's file as a Treasure table tab"
NO_LIBRARY = "The window could not open that from the Library"
NO_PANEL = "The window could not show the {pid} tab"
NO_PLAN = "The Plan tab could not be opened to make its rows"
NO_COPY_RECEIVER = "The window could not make a project copy of that"
NOT_SAVED_GONE = "its tab is closed"     # `send_save_weenie` with no tab to save
USE_CANCELLED = "Not put on any weenie"       # `send_use_on_weenies`: the window asked which and was cancelled
NO_ENCOUNTER = "No Scripted fight tab is open: open one (Explorer \u25b8 Scripted fights) with its encounter written"
NO_LANDBLOCK_TAB = ("No landblock tab is open to take it: open a landblock (Library \u25b8 Base ACE, type the "
                    "landblock's number; or Explorer \u25b8 Landblocks), then press Place in the Landblock editor\u2026 again")
NO_LANDBLOCK_CHOSEN = ("Not placed: no landblock was chosen. A landblock also opens from Library \u25b8 Base ACE (type the "
                       "landblock's number) or Explorer \u25b8 Landblocks; then press Place in the Landblock editor\u2026 again")
MODELS = "models"
PROJECTS = "projects"
NPCS = "npcs"
PLACEMENT = "placement"
PLAN = "plan"


class Handoff:
    def __init__(self):
        self._wear_tab = None
        self._weenie_tabs = None
        self._look_to = None
        self._look_reopen = None
        self._look = None
        self._weenie = None
        self._weenie_state = None
        self._weenie_file = None
        self._outline = None
        self._new_project = None
        self._new_window = None
        self._rename = None
        self._folder_action = None
        self._new_npc = None
        self._npc_made = None
        self._npc_made_shows = ""
        self._made_open = False         # an ask of `accept_npc_made` not yet answered
        self._new_for = None            # the shell's, the New weenie window for a Quest tab's role
        self._installed = None
        self._opener = None
        self._open_quest = None
        self._close_tab = None
        self._open_event = None
        self._open_recipe = None
        self._open_landblock_tab = None
        self._open_treasure = None
        self._open_library = None
        self._copy_library = None
        self._preview_library = None
        self._use_on_weenies = None
        self._history = None
        self._history_offered = None
        self._weenie_sent = None        # step 14: the shell's, a weenie opened as a weenie tab
        self._new_look = None           # the shell's, the New weenie window with a look to carry
        self._tab_call = None           # the shell's, the weenie tab shown last asked a thing
        self._to_place_tab = None       # the shell's, a landblock tab's To place
        self._encounter_tab = None      # the shell's, the Scripted fight tab shown last
        self._make_all = None           # the Plan tab's Make all not made (N) (the Home tab's button)

    # ---- the weenie a look, layers or a question goes to (step 14 of the window's rebuild) ----
    def provide_weenie_tab_call(self, method):
        """Register the shell's bound method `method(tab, what, arg)` asking one open weenie tab
        (`fetch_weenie_tabs`' "tab") a thing: "look" (apply_look(arg)), "state", "wcid", "file",
        "save" (its own Save, answering {"saved", "said"}); it returns the tab's answer."""
        self._tab_call = weakref.WeakMethod(method)

    def _claimed(self, ref):
        """The receiver that claimed a slot (the weenie tab whose Edit appearance or Edit Icon was
        pressed last: `claim_round_trip`), or None when it is gone - a tab no longer open counting as
        gone (the shell's `fetch_weenie_tabs`)."""
        fn = ref() if ref else None
        if fn is None:
            return None
        tab = getattr(getattr(fn, "__self__", None), "tab_id", None)
        if tab:
            tabs = self.fetch_weenie_tabs()
            if tabs is not None and tab not in {t.get("tab") for t in tabs}:
                return None
        return fn

    def _shown_tab(self):
        """The weenie tab shown last (the shell's `fetch_weenie_tabs`, first), or None."""
        tabs = self.fetch_weenie_tabs() or ()
        return tabs[0]["tab"] if tabs else None

    def _tab_asked(self, what, arg, none):
        """With no receiver claiming it: the weenie tab shown last asked (step 14); `none` when no weenie tab is open or no shell is there to ask."""
        call = self._tab_call() if self._tab_call else None
        tab = self._shown_tab() if call is not None else None
        if tab is None:
            return none
        return call(tab, what, arg)

    def set_opener(self, method):
        """The shell's bound method that shows a panel by its id, building it
        the first time, and returns whether it could."""
        self._opener = weakref.WeakMethod(method)

    def accept_wear_tab(self, method):
        """Register the shell's bound method taking a look to show - {"cloth": 0x10 id, "template":
        PaletteTemplate or None, "shade": Shade or None, "name": the weenie's name}, and from a weenie
        also "setup", "base" (its PaletteBase), "worn" (ACE dresses a body with it), "wcid" and "tab":
        the tab id of the weenie tab that sent it - opening (or showing) the Appearance editor's tab on
        it and returning what it did (step 10 of the window's rebuild, piece 3; since step 14 the only
        taker: the whole Appearance editor is gone)."""
        self._wear_tab = weakref.WeakMethod(method)

    def send_wear(self, req):
        """Show a look in the Appearance editor - an item on a body, or an object's
        own Setup dressed: in the Appearance editor's tab, when the shell takes it (`accept_wear_tab`;
        a weenie tab's with "tab" given), else NO_MODELS;
        no panel is opened for it."""
        tab = self._wear_tab() if self._wear_tab else None
        if tab is None:
            return NO_MODELS
        return tab(dict(req))

    def accept_look(self, method):
        """Register a bound method taking a template's look - {"name": its
        name, "rows": [(table, type, value)], the weenie properties it sets
        (core.dat.tailor.Note.properties)}, and optionally "on_server": where the
        look's ClothingBase stands on the server once the Appearance editor has
        asked about it - True (saved into the mod's folder, so there), "differs" (an older copy
        there), False (not there), or None / absent (not known: a look with no
        ClothingBase of the mod's, or no mod folder set) - putting it on the open
        weenie, and returning what it did. The Weenie panel says the fact in its
        status line."""
        self._look = weakref.WeakMethod(method)

    def send_look(self, look):
        """Put a template's look on the weenie that takes it: the one that claimed it (`_claimed`), else
        the weenie tab shown last (step 14). Nothing is opened for it: there must be a weenie open."""
        fn = self._claimed(self._look)
        if fn is None:
            return self._tab_asked("look", dict(look), NO_RECEIVER)
        return fn(dict(look))

    def provide_weenie(self, method):
        """Register a bound method returning the WCID of the weenie open in
        the Weenie panel, or None."""
        self._weenie = weakref.WeakMethod(method)

    def fetch_weenie(self):
        fn = self._claimed(self._weenie)
        return fn() if fn is not None else self._tab_asked("wcid", None, None)

    def provide_weenie_state(self, method):
        """Register a bound method returning what is open in the Weenie panel:
        None with nothing open, else {"wcid", "name", "read_only", "whose"} -
        "read_only" true for one of ACE's own from the library, a PCAP weenie, or
        a template opened read-only, which take no look; "whose" says which in
        words ("ACE's own 31339")."""
        self._weenie_state = weakref.WeakMethod(method)

    def fetch_weenie_state(self):
        """What is open in the Weenie panel (provide_weenie_state), or None: with
        no Weenie panel, nothing is open."""
        fn = self._claimed(self._weenie_state)
        return fn() if fn is not None else self._tab_asked("state", None, None)

    def provide_weenie_file(self, method):
        """Register a bound method returning the path of the file the weenie open
        in the Weenie panel was read from, or None (nothing open, or a weenie
        not yet saved)."""
        self._weenie_file = weakref.WeakMethod(method)

    def fetch_weenie_file(self):
        """The open weenie's file path, or None when there is none to give."""
        fn = self._claimed(self._weenie_file)
        return fn() if fn is not None else self._tab_asked("file", None, None)

    def provide_weenie_tabs(self, method):
        """Register the shell's bound method returning the open weenie tabs, [{"tab", "name", "wcid",
        "read_only", "setup", "unsaved"}], the one shown last first (step 10, piece 3); "unsaved" true
        while the tab holds edits not saved."""
        self._weenie_tabs = weakref.WeakMethod(method)

    def fetch_weenie_tabs(self):
        """The open weenie tabs (`provide_weenie_tabs`), or None with no shell to say: the sender then
        goes by the Weenie panel's one weenie (`fetch_weenie`)."""
        fn = self._weenie_tabs() if self._weenie_tabs else None
        return fn() if fn is not None else None

    def accept_look_to(self, method):
        """Register the shell's bound method taking a tab id and a look, as `accept_look`'s, putting
        the look on that weenie tab and returning what it did; the tab shown stays shown."""
        self._look_to = weakref.WeakMethod(method)

    def send_look_to(self, tab, look):
        """Put a look on one open weenie tab (one of `fetch_weenie_tabs`)."""
        fn = self._look_to() if self._look_to else None
        if fn is None:
            return NO_RECEIVER
        return fn(tab, dict(look))

    def accept_look_reopen(self, method):
        """Register the shell's bound method taking a weenie's file and a look, as `accept_look`'s:
        the file opened as a weenie tab again, the tab shown before kept shown, and the look put on it
        once it is read; returning {"tab": its tab id or None, "said", "waiting": still being read}
        (the Appearance editor's Save, the weenie's tab closed since)."""
        self._look_reopen = weakref.WeakMethod(method)

    def send_look_reopen(self, path, look):
        fn = self._look_reopen() if self._look_reopen else None
        if fn is None:
            return {"tab": None, "said": NO_RECEIVER}
        return fn(path, dict(look))

    def send_save_weenie(self, tab):
        """Save one open weenie tab (one of `fetch_weenie_tabs`) through its own Save, as its File ▸ Save
        does (the Appearance editor's Save, the look put on it): {"saved": whether the
        weenie is in its file now, "said": its line, why not when not}."""
        call = self._tab_call() if self._tab_call else None
        got = call(tab, "save", None) if call is not None else None
        if not isinstance(got, dict):
            return {"saved": False, "said": NOT_SAVED_GONE}
        return {"saved": bool(got.get("saved")), "said": got.get("said") or ""}

    def accept_new_weenie_look(self, method):
        """Register the shell's bound method taking a look as `accept_new_weenie`'s: the New weenie
        window, starting from the weenie the look came from, and the look carried onto the new weenie's
        tab (step 14). Returns what it did."""
        self._new_look = weakref.WeakMethod(method)

    def send_new_weenie(self, look):
        """Make a new weenie with a template's look: the shell's New weenie window and a new weenie
        tab (step 14); NO_RECEIVER with no shell. No panel is opened."""
        shell = self._new_look() if self._new_look else None
        if shell is None:
            return NO_RECEIVER
        return shell(dict(look))

    def accept_weenie_sent(self, method):
        """Register the shell's bound method taking {"wcid"} or {"path"}, opening that weenie as a
        weenie tab or showing its tab (step 14), and returning what it did."""
        self._weenie_sent = weakref.WeakMethod(method)

    def send_open_weenie(self, wcid):
        """Open the weenie with this WCID: the shell's weenie tab (step 14: the current project's file,
        else Base ACE's read-only). Nothing opens a panel. Says so when nothing takes it."""
        shell = self._weenie_sent() if self._weenie_sent else None
        if shell is None:
            return NO_WEENIE_PANEL
        return shell({"wcid": int(wcid)})

    def send_open_file(self, path):
        """Open this weenie file: the shell's weenie tab (step 14: one of the current project's as a
        double click in the Explorer opens it, any other read-only as the Library does). Says so when
        nothing takes it."""
        shell = self._weenie_sent() if self._weenie_sent else None
        if shell is None:
            return NO_WEENIE_PANEL
        return shell({"path": str(path)})

    def accept_outline(self, method):
        """Register a bound method taking {"wcid", "path"} or {"wcid", "base": True} (with "text": a weenie
        not saved, as `send_outline` says),
        opening that weenie's tab on its Emotes tab's Outline, and returning what it did
        (the shell's)."""
        self._outline = weakref.WeakMethod(method)

    def send_outline(self, req):
        """Open a weenie's tab on Outline: its file, or one of Base ACE's by its WCID; with "text" and
        "path", a weenie not saved (that SQL, unsaved, Save writing `path`). Says so when nothing takes it."""
        fn = self._outline() if self._outline else None
        if fn is None:
            return NO_WEENIE_TAB
        path = req.get("path") or None
        out = dict(wcid=int(req["wcid"]), path=str(path) if path else None, base=bool(req.get("base")) and not path)
        if req.get("text") is not None and path:
            out["text"] = str(req["text"])
        return fn(out)

    def send_npc_actions(self, req):
        """Open an NPC's weenie tab on its Actions heading (step 4, piece 2): its file, or one of
        Base ACE's by its WCID; one that is not an NPC opens on Outline. Says so when nothing takes
        it. The shell's receiver is `accept_outline`'s, told which heading."""
        fn = self._outline() if self._outline else None
        if fn is None:
            return NO_WEENIE_TAB
        path = req.get("path") or None
        return fn(dict(wcid=int(req["wcid"]), path=str(path) if path else None,
                       base=bool(req.get("base")) and not path, on="actions"))

    def accept_new_project(self, method):
        """Register a bound method that makes a project as the Project panel's own
        "New project…" does, and returns nothing or a sentence."""
        self._new_project = weakref.WeakMethod(method)

    def send_new_project(self, tail=""):
        """The Project menu's "New project…": show the Project panel, building it the
        first time, and do what its own "New project…" does. Says so when it cannot. With
        `tail` (Home's pointer on) the panel adds it to its line and returns the line."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(PROJECTS)
        fn = self._new_project() if self._new_project else None
        if fn is None:
            return NO_PROJECTS
        return (fn(tail) if tail else fn()) or ""

    def accept_weenie_windows(self, new, rename):
        """The shell's: `new(path or None)` opens the New weenie window (with that weenie to
        start from, for Duplicate), `rename(path)` the Rename… window; each returns what it did
        in words. Held weakly."""
        self._new_window = weakref.WeakMethod(new)
        self._rename = weakref.WeakMethod(rename)

    def send_new_weenie_window(self, path=None):
        """Open the New weenie window, starting from `path` when given. Says so when nothing
        takes it."""
        fn = self._new_window() if self._new_window else None
        if fn is None:
            return NO_WEENIE_WINDOWS
        return fn(str(path) if path else None) or ""

    def send_rename_weenie(self, path, wcid=None):
        """Open the Rename… window on that weenie's file, its WCID box holding `wcid` when given
        (where the file went: `core.weenie.rename.moved_to`). Says so when nothing takes it."""
        fn = self._rename() if self._rename else None
        if fn is None:
            return NO_WEENIE_WINDOWS
        return (fn(str(path)) if wcid is None else fn(str(path), int(wcid))) or ""

    def accept_file_history(self, method, offered):
        """The GitHub pane's "History on GitHub…" for one weenie file (`core/githubpane.py`, given
        by the shell): `method(path)` shows its history; `offered()` says whether it can now
        (GitHub on, signed in, the current project has a repo). The Explorer's and the Project
        panel's right clicks on a weenie offer it. Both held weakly."""
        self._history = weakref.WeakMethod(method)
        self._history_offered = weakref.WeakMethod(offered)

    def file_history_offered(self):
        """Whether "History on GitHub…" can be offered now: False with no GitHub pane."""
        fn = self._history_offered() if self._history_offered else None
        return bool(fn()) if fn is not None else False

    def send_file_history(self, path):
        """Show one weenie file's history on GitHub, in the GitHub pane's window for it."""
        fn = self._history() if self._history else None
        if fn is None:
            return NO_HISTORY
        return fn(path) or ""

    def accept_folder_action(self, method):
        """Register a bound method taking a key of `FOLDER_ROWS` and doing that row as the
        Project panel does it, returning nothing or a sentence."""
        self._folder_action = weakref.WeakMethod(method)

    def send_folder_action(self, key):
        """A row of the menu bar's Project ▸ Project folders: show the Project panel, building it
        the first time, and do it there for the current project. Says so when it cannot."""
        if key not in {k for k, _w, _t in FOLDER_ROWS}:
            raise KeyError(f"not a Folders row: {key!r}")
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(PROJECTS)
        fn = self._folder_action() if self._folder_action else None
        if fn is None:
            return NO_PROJECT_FOLDERS
        return fn(key) or ""

    def set_installed(self, ids):
        """The shell's list of the panels installed (their ids), whether built yet or not."""
        self._installed = frozenset(ids)

    def installed(self, pid):
        """Whether a panel is installed: True or False, or None when the shell has not said."""
        return None if self._installed is None else pid in self._installed

    def accept_new_npc(self, method):
        """Register a bound method taking {"quest": the quest's name, or "", "project": the
        project's name}, starting a blank NPC made for that quest and showing it (the window's
        new NPC's tab, step 4), and returning what it did."""
        self._new_npc = weakref.WeakMethod(method)

    def send_new_npc(self, req):
        """Start a new NPC for a quest: the shell's new NPC's tab, which shows itself. Nothing is
        opened first (step 7: the whole NPC Builder is out of the panel list). Says so when nothing
        takes it."""
        fn = self._new_npc() if self._new_npc else None
        if fn is None:
            return NO_NEW_NPC
        return fn({"quest": str(req.get("quest") or ""), "project": str(req.get("project") or "")})

    def accept_npc_made(self, method, shows=""):
        """Register a bound method taking what `send_npc_made` sends and returning what it did: the
        one answer of "made for a quest", an NPC's or a weenie's (`send_new_weenie_for`). `shows`: what
        the window shows before it is sent - the Quest tab that asked (its tab id); "" shows nothing
        first (step 14 took out the whole Encounters panel). From now until it is answered it waits
        (`made_waiting`)."""
        self._npc_made = weakref.WeakMethod(method)
        self._npc_made_shows = str(shows or "")
        self._made_open = True

    accept_made = accept_npc_made

    def made_waiting(self):
        """Whether an ask is waiting for its answer (`accept_npc_made` given, `send_npc_made` not yet sent):
        the shell's, so closing the tab that was to answer it sends that it was closed."""
        return self._made_open and self._npc_made is not None and self._npc_made() is not None

    def send_npc_made(self, made):
        """What was made for a quest, saved - {"wcid", "path", "name"} - or {"cancelled": True}, with
        "closed": True when its tab was closed unsaved: sent back to the Quest builder, showing it first (the
        Quest tab that asked)."""
        self._made_open = False
        opener = self._opener() if self._opener else None
        if opener is not None and self._npc_made_shows:
            opener(self._npc_made_shows)
        fn = self._npc_made() if self._npc_made else None
        if fn is None:
            return NO_QUEST_BUILDER
        if made.get("cancelled"):
            return fn({"cancelled": True, "closed": True} if made.get("closed") else {"cancelled": True})
        return fn({"wcid": int(made["wcid"]), "path": str(made.get("path") or ""), "name": str(made.get("name") or "")})

    send_made = send_npc_made

    def accept_new_weenie_for(self, method):
        """The shell's: `method(req)` opens the New weenie window for a Quest tab's role ({"role", "kinds", "quest",
        "project"}), opens the weenie made as its tab, and answers through `send_made` before it returns. What it
        did, in words."""
        self._new_for = weakref.WeakMethod(method)

    def send_new_weenie_for(self, req, back, shows=""):
        """A Quest tab's New… on a role card: the shell's New weenie window, its weenie handed back to `back` (the
        page that asked; `shows` its tab) as `send_made` hands an NPC. The answer comes before this returns, so an
        NPC still waiting for another tab keeps waiting for it. Says so when nothing takes it."""
        fn = self._new_for() if self._new_for else None
        if fn is None:
            return NO_WEENIE_WINDOWS
        kept = (self._npc_made, self._npc_made_shows, self._made_open)
        self.accept_made(back, shows)
        try:
            return fn({"role": str(req.get("role") or ""), "kinds": tuple(req.get("kinds") or ()),
                       "quest": str(req.get("quest") or ""), "project": str(req.get("project") or "")}) or ""
        finally:
            self._npc_made, self._npc_made_shows, self._made_open = kept

    def accept_to_place_tab(self, method):
        """Register the shell's bound method taking {"project": its name, "group": a
        `core.toplace.Group`'s blob}, putting it on a landblock tab's To place (step 14) and
        returning what it did."""
        self._to_place_tab = weakref.WeakMethod(method)

    def send_to_place(self, req):
        """Hand what an encounter or a quest needs standing to To place: the shell's landblock tab
        (step 14; the whole Landblock editor that took it before went in step 14's pruning). No
        panel is opened for it. With no shell to take it, NO_LANDBLOCK_TAB (the shell itself asks which landblock
        to open when no landblock tab is open)."""
        got = {"project": str(req.get("project") or ""), "group": dict(req.get("group") or {})}
        lb = req.get("landblock")
        if isinstance(lb, int) and not isinstance(lb, bool):
            got["landblock"] = lb       # a Scripted fight's Where: that landblock's tab, opened or shown, not asked
        shell = self._to_place_tab() if self._to_place_tab else None
        if shell is None:
            return NO_LANDBLOCK_TAB
        return shell(got)

    def provide_open_encounter_tab(self, method):
        """Register the shell's bound method returning the Scripted fight tab shown last's encounter, as
        a `core.toplace.Group`'s blob or a sentence saying why there is none, or NO_ENCOUNTER with none
        open (step 14)."""
        self._encounter_tab = weakref.WeakMethod(method)

    def fetch_open_encounter(self):
        """The encounter a landblock tab's Load takes: the shell's Scripted fight tab shown last (step
        14); NO_ENCOUNTER with no shell."""
        shell = self._encounter_tab() if self._encounter_tab else None
        return NO_ENCOUNTER if shell is None else shell()

    def accept_open_quest(self, method):
        """Register a bound method taking a quest file's path, opening it as a Quest row tab (the
        shell's, step 7) and returning what it did, in words."""
        self._open_quest = weakref.WeakMethod(method)

    def send_open_quest(self, path):
        """Open a quest file as a Quest row tab (a Quest tab's or a Scripted fight tab's Files to
        write; step 7 of the window's rebuild, piece 4: it opened the whole Quests/Events SQL Editor).
        Says so when nothing takes it."""
        fn = self._open_quest() if self._open_quest else None
        if fn is None:
            return NO_QUEST_EDITOR
        return fn(str(path))

    def accept_close_tab(self, method):
        """Register the frame's own close path (its tab's x button), a bound method taking a tab id and
        returning whether the tab closed. It asks what that path asks (the unsaved-changes question)."""
        self._close_tab = weakref.WeakMethod(method)

    def send_close_tab(self, tab_id):
        """A tab asks the frame to close it, through the frame's own close path. Whether the tab closed; False when nothing
        takes it, so the caller does what it did before."""
        fn = self._close_tab() if self._close_tab else None
        if fn is None or not tab_id:
            return False
        return bool(fn(tab_id))

    def accept_open_event(self, method):
        """Register a bound method taking an event file's path, opening it as an Event tab (the
        shell's, step 7) and returning what it did, in words."""
        self._open_event = weakref.WeakMethod(method)

    def send_open_event(self, path):
        """Open an event file as an Event tab (a double click on an event of the Events and signals
        tab; step 7 of the window's rebuild, piece 4: it opened the whole Quests/Events SQL Editor).
        Says so when nothing takes it."""
        fn = self._open_event() if self._open_event else None
        if fn is None:
            return NO_EVENT_EDITOR
        return fn(str(path))

    def accept_open_recipe(self, method):
        """Register a bound method taking a recipe file's path, opening it as a Recipe tab (the shell's,
        step 9) and returning what it did, in words."""
        self._open_recipe = weakref.WeakMethod(method)

    def send_open_recipe(self, path):
        """Open a recipe file as a Recipe tab (a weenie tab's References; step 9 of the window's rebuild,
        piece 2: it opened the Recipes panel). Says so when nothing takes it."""
        fn = self._open_recipe() if self._open_recipe else None
        if fn is None:
            return NO_RECIPE_EDITOR
        return fn(str(path))

    def open_panel(self, pid):
        """Show a panel opened whole by its id ("plan", "projects"), building it the first time (the shell's
        opener): "" when it is shown, else why not (the Home tab's Open the plan and Manage projects…)."""
        opener = self._opener() if self._opener else None
        if opener is None or not opener(pid):
            return NO_PANEL.format(pid=pid)
        return ""

    def accept_make_all(self, method):
        """Register the Plan tab's bound method doing its own Make all not made (N), with its warning for the
        rows whose Starts from is not picked yet; it returns how many it made. Held weakly."""
        self._make_all = weakref.WeakMethod(method)

    def send_make_all(self):
        """The Plan's Make all not made (N), from elsewhere (the Home tab's card "The plan"): the Plan tab shown,
        built first if it is not, and its own Make all done. How many it made, or a sentence when it could not."""
        said = self.open_panel(PLAN)
        fn = self._make_all() if self._make_all else None
        if said or fn is None:
            return NO_PLAN
        return fn()

    def accept_open_landblock_tab(self, method):
        """Register a bound method taking a landblock file's path, opening it as a landblock tab (the
        shell's) and returning what it did, in words."""
        self._open_landblock_tab = weakref.WeakMethod(method)

    def send_open_landblock_tab(self, path):
        """Open a landblock file as a landblock tab (the Plan's Other things tab; the Explorer's Landblocks
        part opens the same). Says so when nothing takes it."""
        fn = self._open_landblock_tab() if self._open_landblock_tab else None
        if fn is None:
            return NO_LANDBLOCK_TAB_EDITOR
        return fn(str(path))

    def accept_open_treasure(self, method):
        """Register a bound method taking a treasure table's file, opening it as a Treasure table tab
        (the shell's, step 8) and returning what it did, in words."""
        self._open_treasure = weakref.WeakMethod(method)

    def send_open_treasure(self, path, by=None):
        """Open a treasure table's file as a Treasure table tab (a weenie tab's References; step 8 of the
        window's rebuild, piece 3: it opened the Treasure tables panel). Says so when nothing takes it.
        `by`, a weenie opening it ({"wcid", "name", "path"}: the weenie's tab), is the creature the tab's
        Roll preview shows; no `by`, the Town Crier."""
        fn = self._open_treasure() if self._open_treasure else None
        if fn is None:
            return NO_TREASURE_EDITOR
        return fn(str(path)) if by is None else fn(str(path), by)

    def accept_open_library(self, method):
        """Register a bound method taking a Library item's path ("<kind>:<key>", `core/librarytree.py`),
        opening it - one of Base ACE's read-only in its kind's tab, the Icon Editor's tab, a model in the
        Appearance editor's tab - and returning what it did, in words (the shell's, step 13)."""
        self._open_library = weakref.WeakMethod(method)

    def send_open_library(self, path):
        """Open a Library item (the Library pane's double click; step 13 of the window's rebuild, piece 1).
        Says so when nothing takes it."""
        fn = self._open_library() if self._open_library else None
        if fn is None:
            return NO_LIBRARY
        return fn(str(path))

    def accept_preview_library(self, method):
        """Register a bound method taking a Library item's path and showing it in the window's one preview tab,
        in place of the item it showed (the shell's), returning "" when it will, or why not."""
        self._preview_library = weakref.WeakMethod(method)

    def send_preview_library(self, path):
        """Preview a Library item (the Library pane's one plain click). Says so when nothing takes it."""
        fn = self._preview_library() if self._preview_library else None
        return NO_LIBRARY if fn is None else fn(str(path))

    def accept_copy_library(self, method):
        """Register a bound method taking a Library item's path and writing a project copy of it, returning
        what it did in words (the shell's; the Library's right click on a landblock)."""
        self._copy_library = weakref.WeakMethod(method)

    def send_copy_library(self, path):
        """Make project copy on a Library item. Says so when nothing takes it."""
        fn = self._copy_library() if self._copy_library else None
        if fn is None:
            return NO_COPY_RECEIVER
        return fn(str(path))

    def accept_use_on_weenies(self, method):
        """Register a bound method taking {"name", "kind", "type", "rows"} (a table's look, as
        `accept_look`'s, with the table's kind - "wielded" or "death" - and type) and putting it on the
        open weenie tabs the shell offers, asking which when there are several (step 8, piece 3). It
        returns {"said": what it did in words, "done": how many tabs it was put on, 0 when none or when
        he cancelled}."""
        self._use_on_weenies = weakref.WeakMethod(method)

    def send_use_on_weenies(self, req):
        """A Treasure table tab's "Use on the open weenie": the table's type set, unsaved, on the weenie
        tabs he picks. None when nothing takes it (no window to ask): the sender then falls back to
        `send_look`, the one weenie that takes a look."""
        fn = self._use_on_weenies() if self._use_on_weenies else None
        if fn is None:
            return None
        return fn(dict(req))
