"""How one panel hands something to another without importing it.

A panel may import core and nothing else, so the icon viewer cannot reach into
the Weenie panel to put an icon on the open weenie. Instead both talk to this,
which the application creates once and passes to every panel as the
"handoff" service:

    the Weenie panel    handoff.accept_icon_layers(self.apply_icon_layers)
                        handoff.provide_icon_layers(self.icon_layers)
    the icon viewer     said = handoff.send_icon_layers({"icon": 0x06001234})
                        got = handoff.fetch_icon_layers()

    the icon viewer     handoff.accept_compose(self.compose_from_weenie)
    the Weenie panel    said = handoff.send_compose()

    the Appearance editor    handoff.accept_wear(self.wear_item)
    the Weenie panel    said = handoff.send_wear({"cloth": 0x10000044, ...})
    the shell           handoff.set_opener(self.show_panel)

    the Weenie panel    handoff.accept_look(self.apply_look)
                        handoff.provide_weenie(self.open_wcid)
                        handoff.provide_weenie_state(self.weenie_state)
    the Appearance editor    said = handoff.send_look({"name": ..., "rows": [...]})
                        wcid = handoff.fetch_weenie()
                        state = handoff.fetch_weenie_state()
                        handoff.open_panel(handoff_module.WEENIE)

    the Weenie panel    handoff.accept_new_weenie(self.new_from_look)
    the Appearance editor    said = handoff.send_new_weenie({"name": ..., "rows": [...], "wcid": ...})

    the Weenie panel    handoff.accept_open_weenie(self.open_by_wcid)
    the Recipes panel   said = handoff.send_open_weenie(2469)

    the Weenie panel    handoff.provide_weenie_file(self.open_path)
    the Batch panel     path = handoff.fetch_weenie_file()

    the Weenie panel    handoff.accept_open_file(self.open_by_path)
    the Batch panel     said = handoff.send_open_file(first_written_path)

    the Weenie panel    handoff.accept_open_folders(self.open_project_folders)
    the Projects panel  said = handoff.send_open_folders({"name": "MyProject", "folders": [...]})

    the NPC Builder     handoff.accept_emotes(self.emotes_sent)
    the Weenie panel, Encounters' Quest builder
                        said = handoff.send_emotes({"wcid": 29051, "path": "...29051 Seneschal Dalmour.sql"})
                        said = handoff.send_emotes({"wcid": 29051, "base": True})

    the Project panel   handoff.accept_new_project(self.new_project)
    the shell           handoff.send_new_project()

    the NPC Builder     handoff.accept_new_npc(self.new_npc_for)
    Encounters' Quest builder
                        handoff.accept_npc_made(self.npc_made)
                        said = handoff.send_new_npc({"quest": "FindTheCrystal", "project": "MyProject"})
    the NPC Builder     said = handoff.send_npc_made({"wcid": 900101, "path": "...", "name": "Ama"})
                        said = handoff.send_npc_made({"cancelled": True})
    the Landblock editor    handoff.accept_to_place(self.take_to_place)
    Encounters' Complex Encounter and Quest builder pages
                        said = handoff.send_to_place({"project": "MyProject", "group": core.toplace.Group.blob()})
    the Complex Encounter page    handoff.provide_open_encounter(self.open_to_place)
    the Landblock editor    got = handoff.fetch_open_encounter()    # a Group's blob, or a sentence
    the shell           handoff.set_installed(["weenie", "npcs", ...])
                        handoff.installed("npcs")      # True, False, or None when not told

"New NPC" is the Quest builder's: the NPC Builder is shown with a blank
NPC made "for" the quest named, and when that NPC is saved it is sent back to the Quest
builder, which shows itself and takes it as the quest's NPC; Cancel there sends back
that none was made. Whether the NPC Builder is installed at all is the shell's to say
(`set_installed`), so the button can be greyed with a reason before it is pressed.

"Place in the Landblock editor…"
is the Complex Encounter and Quest builder pages': what the encounter or quest shown needs
standing in the world (`core.toplace`, worked out by the page) goes to the Landblock
editor's "To place" tab, which shows itself. The editor's "Load ▸ What Complex Encounter
has open" asks the other way. Both carry plain data, never a panel's objects.

"New project" is the Project menu's entry of that name: it shows the Project panel
(building it the first time) and does what the panel's own "New project…" does.

"Emotes" opens a weenie in the NPC Builder's advanced emote editor (its "Advanced"
tab): a file by its path, or one of Base ACE's by its WCID, read-only there and saved
into the current project under the same WCID.

"Edit appearance" in the Weenie panel is the wear exchange: the weenie's look
goes to the Appearance editor, which remembers whose it is; "Apply to weenie" there
sends the changed look back, after asking which weenie is open, and shows the
Weenie panel again.

An item sent to be worn opens the Appearance editor first when it is not built yet:
the shell lends the handoff a way to open a panel by its id.

The receiver is held weakly, so a closed Weenie panel is not kept alive by
this and simply stops receiving. With no receiver, sending says so rather than
failing: the Weenie panel is only built the first time it is opened.
"""
import weakref

NO_RECEIVER = "Open the Weenie panel and a weenie first"
NO_MODELS = "The Appearance editor could not be opened"
NO_ICONS = "The icon viewer could not be opened"
NO_WEENIE_PANEL = "The Weenie panel could not be opened to show that weenie"
NO_FOLDERS = "The Weenie panel could not be opened to take these folders"
NO_NPCS = "The NPC Builder could not be opened to show these emotes"
NO_PROJECTS = "The Project panel could not be opened to make a project"
NO_NEW_NPC = "The NPC Builder could not be opened to make an NPC"
NO_QUEST_BUILDER = "The Quest builder could not be opened to take the NPC"
NO_PLACEMENT = "The Landblock editor could not be opened to take what is to place"
NO_ENCOUNTER = "Encounters is not open: open its Complex Encounter page with an encounter shown"
MODELS = "models"
PROJECTS = "projects"
WEENIE = "weenie"
ICONS = "icons"
NPCS = "npcs"
ENCOUNTERS = "encounters"
PLACEMENT = "placement"


class Handoff:
    def __init__(self):
        self._icon_layers = None
        self._provider = None
        self._wear = None
        self._compose = None
        self._look = None
        self._new = None
        self._weenie = None
        self._weenie_state = None
        self._folders = None
        self._open_weenie = None
        self._open_file = None
        self._weenie_file = None
        self._emotes = None
        self._new_project = None
        self._new_npc = None
        self._npc_made = None
        self._installed = None
        self._opener = None
        self._to_place = None
        self._open_encounter = None

    def accept_icon_layers(self, method):
        """Register a bound method taking {layer key: value} and returning a
        sentence saying what it did."""
        self._icon_layers = weakref.WeakMethod(method)

    def send_icon_layers(self, chosen):
        fn = self._icon_layers() if self._icon_layers else None
        if fn is None:
            return NO_RECEIVER
        return fn(dict(chosen))

    def provide_icon_layers(self, method):
        """Register a bound method returning the open weenie's layers as
        {layer key: value}, or a sentence saying why there are none."""
        self._provider = weakref.WeakMethod(method)

    def fetch_icon_layers(self):
        fn = self._provider() if self._provider else None
        if fn is None:
            return NO_RECEIVER
        return fn()

    def set_opener(self, method):
        """The shell's bound method that shows a panel by its id, building it
        the first time, and returns whether it could."""
        self._opener = weakref.WeakMethod(method)

    def accept_compose(self, method):
        """Register a bound method that shows the icon composer with the open
        weenie's layers in it, and returns what it did."""
        self._compose = weakref.WeakMethod(method)

    def send_compose(self):
        """Open the icon viewer's composer on the open weenie's layers,
        opening the viewer first."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(ICONS)
        fn = self._compose() if self._compose else None
        if fn is None:
            return NO_ICONS
        return fn()

    def accept_wear(self, method):
        """Register a bound method taking a look to show - {"cloth": 0x10 id,
        "template": PaletteTemplate or None, "shade": Shade or None, "name":
        the weenie's name}, and from a weenie also "setup", "base" (its
        PaletteBase), "worn" (ACE dresses a body with it) and "wcid" - and
        returning what it did."""
        self._wear = weakref.WeakMethod(method)

    def send_wear(self, req):
        """Show a look in the Appearance editor - an item on a body, or an object's
        own Setup dressed - opening the panel first."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(MODELS)
        fn = self._wear() if self._wear else None
        if fn is None:
            return NO_MODELS
        return fn(dict(req))

    def accept_look(self, method):
        """Register a bound method taking a template's look - {"name": its
        name, "rows": [(table, type, value)], the weenie properties it sets
        (core.dat.tailor.Note.properties)}, and optionally "on_server": where the
        look's ClothingBase stands on the server once the Appearance editor has
        asked about it - True (there as staged), "differs" (an older copy
        there), False (not there), or None / absent (not known: a look with no
        ClothingBase of the mod's, or no mod folder set) - putting it on the open
        weenie, and returning what it did. The Weenie panel says the fact in its
        status line."""
        self._look = weakref.WeakMethod(method)

    def send_look(self, look):
        """Put a template's look on the weenie open in the Weenie panel. The
        panel is not opened for it: there must be a weenie open to take it."""
        fn = self._look() if self._look else None
        if fn is None:
            return NO_RECEIVER
        return fn(dict(look))

    def provide_weenie(self, method):
        """Register a bound method returning the WCID of the weenie open in
        the Weenie panel, or None."""
        self._weenie = weakref.WeakMethod(method)

    def fetch_weenie(self):
        fn = self._weenie() if self._weenie else None
        return fn() if fn is not None else None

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
        fn = self._weenie_state() if self._weenie_state else None
        return fn() if fn is not None else None

    def provide_weenie_file(self, method):
        """Register a bound method returning the path of the file the weenie open
        in the Weenie panel was read from, or None (nothing open, or a weenie
        not yet saved)."""
        self._weenie_file = weakref.WeakMethod(method)

    def fetch_weenie_file(self):
        """The open weenie's file path, or None when there is none to give."""
        fn = self._weenie_file() if self._weenie_file else None
        return fn() if fn is not None else None

    def open_panel(self, pid):
        """Show a panel by its id; whether it could be."""
        opener = self._opener() if self._opener else None
        return bool(opener(pid)) if opener is not None else False

    def accept_new_weenie(self, method):
        """Register a bound method taking a template's look - as accept_look's,
        with "wcid": the weenie the template came from, or 0 - making a new
        weenie with it, and returning what it did."""
        self._new = weakref.WeakMethod(method)

    def send_new_weenie(self, look):
        """Make a new weenie with a template's look in the Weenie panel,
        opening the panel first: the new weenie is opened there."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(WEENIE)
        make = self._new() if self._new else None
        if make is None:
            return NO_RECEIVER
        return make(dict(look))

    def accept_open_weenie(self, method):
        """Register a bound method taking a WCID, opening that weenie from the
        folder open in the Weenie panel, and returning what it did."""
        self._open_weenie = weakref.WeakMethod(method)

    def send_open_weenie(self, wcid):
        """Open the weenie with this WCID in the Weenie panel, showing the
        panel first. Says so when nothing there takes it."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(WEENIE)
        fn = self._open_weenie() if self._open_weenie else None
        if fn is None:
            return NO_WEENIE_PANEL
        return fn(int(wcid))

    def accept_open_file(self, method):
        """Register a bound method taking a weenie file's path, opening that file
        in the Weenie panel whatever folder is listed there, and returning what
        it did."""
        self._open_file = weakref.WeakMethod(method)

    def send_open_file(self, path):
        """Open this weenie file in the Weenie panel, showing the panel first.
        Says so when nothing there takes it."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(WEENIE)
        fn = self._open_file() if self._open_file else None
        if fn is None:
            return NO_WEENIE_PANEL
        return fn(str(path))

    def accept_open_folders(self, method):
        """Register a bound method taking {"name": a project's name, "folders":
        [folder paths]} and showing only those folders in the Weenie panel,
        returning what it did."""
        self._folders = weakref.WeakMethod(method)

    def send_open_folders(self, req):
        """Open a project's folders, and only those, in the Weenie panel,
        opening the panel first. Says so when nothing there takes them."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(WEENIE)
        fn = self._folders() if self._folders else None
        if fn is None:
            return NO_FOLDERS
        return fn({"name": req.get("name", ""), "folders": list(req.get("folders", ()))})

    def accept_emotes(self, method):
        """Register a bound method taking {"wcid": a WCID, "path": its file} or
        {"wcid": a WCID, "base": True} (one of Base ACE's), opening that weenie's
        emotes in the advanced emote editor, and returning what it did."""
        self._emotes = weakref.WeakMethod(method)

    def send_emotes(self, req):
        """Open a weenie's emotes in the NPC Builder's advanced editor, showing the
        panel first. Says so when nothing there takes them."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(NPCS)
        fn = self._emotes() if self._emotes else None
        if fn is None:
            return NO_NPCS
        path = req.get("path") or None
        return fn({"wcid": int(req["wcid"]), "path": str(path) if path else None,
                   "base": bool(req.get("base")) and not path})

    def accept_new_project(self, method):
        """Register a bound method that makes a project as the Project panel's own
        "New project…" does, and returns nothing or a sentence."""
        self._new_project = weakref.WeakMethod(method)

    def send_new_project(self):
        """The Project menu's "New project…": show the Project panel, building it the
        first time, and do what its own "New project…" does. Says so when it cannot."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(PROJECTS)
        fn = self._new_project() if self._new_project else None
        if fn is None:
            return NO_PROJECTS
        return fn() or ""

    def set_installed(self, ids):
        """The shell's list of the panels installed (their ids), whether built yet or not."""
        self._installed = frozenset(ids)

    def installed(self, pid):
        """Whether a panel is installed: True or False, or None when the shell has not said."""
        return None if self._installed is None else pid in self._installed

    def accept_new_npc(self, method):
        """Register a bound method taking {"quest": the quest's name, or "", "project": the
        project's name}, starting a blank NPC made for that quest, and returning what it did."""
        self._new_npc = weakref.WeakMethod(method)

    def send_new_npc(self, req):
        """Start a new NPC in the NPC Builder for a quest, showing that panel first (building
        it the first time). Says so when nothing there takes it."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(NPCS)
        fn = self._new_npc() if self._new_npc else None
        if fn is None:
            return NO_NEW_NPC
        return fn({"quest": str(req.get("quest") or ""), "project": str(req.get("project") or "")})

    def accept_npc_made(self, method):
        """Register a bound method taking what `send_npc_made` sends and returning what it did."""
        self._npc_made = weakref.WeakMethod(method)

    def send_npc_made(self, made):
        """The NPC made for a quest, saved - {"wcid", "path", "name"} - or {"cancelled":
        True}: sent back to the Quest builder, showing the Encounters panel first."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(ENCOUNTERS)
        fn = self._npc_made() if self._npc_made else None
        if fn is None:
            return NO_QUEST_BUILDER
        if made.get("cancelled"):
            return fn({"cancelled": True})
        return fn({"wcid": int(made["wcid"]), "path": str(made.get("path") or ""), "name": str(made.get("name") or "")})

    def accept_to_place(self, method):
        """Register a bound method taking {"project": its name, "group": a
        `core.toplace.Group`'s blob}, putting it on the "To place" list, and returning
        what it did."""
        self._to_place = weakref.WeakMethod(method)

    def send_to_place(self, req):
        """Hand what an encounter or a quest needs standing to the Landblock editor's "To
        place" tab, showing that panel first (building it the first time). Says so when
        nothing there takes it."""
        opener = self._opener() if self._opener else None
        if opener is not None:
            opener(PLACEMENT)
        fn = self._to_place() if self._to_place else None
        if fn is None:
            return NO_PLACEMENT
        return fn({"project": str(req.get("project") or ""), "group": dict(req.get("group") or {})})

    def provide_open_encounter(self, method):
        """Register a bound method returning the encounter shown on the Complex Encounter
        page as a `core.toplace.Group`'s blob, or a sentence saying why there is none."""
        self._open_encounter = weakref.WeakMethod(method)

    def fetch_open_encounter(self):
        """The Complex Encounter page's encounter, as `provide_open_encounter` gives it;
        NO_ENCOUNTER when that page has not been built."""
        fn = self._open_encounter() if self._open_encounter else None
        return NO_ENCOUNTER if fn is None else fn()
