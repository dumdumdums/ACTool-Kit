"""The Library pane: what the left pane shows while the icon bar's Library button is lit (step 13 of the
window's rebuild, piece 1; his "go", Dec 4).

The shell makes it the first time the Library is shown and keeps it (`shell/frameleft.py`, `_left_back`),
under the heading LIBRARY with the pane's own pushpin, » and ×, and no + New. At its top a banner says
it is read-only; under it the Explorer's own widget (`core/explorer.py`): one filter box narrowing the
tree, a count on every folder, every folder folded until opened. What it lists, and where the work
happens, is `core/librarytree.py`: nothing is read until the pane is first made, and then on a thread
of its own (`start`), each folder saying "Reading Base ACE…" until its rows are in hand; the tree is
made on screen from them, all folders at once (`Explorer.hold`).

Base ACE ▸ Outdoor spawns and ▸ Spells (piece 2) list nothing in the tree (`SearchedPart`): their rows,
read with the rest (keys and names), are given to the filter's list alone (`all_rows`), which the Explorer
looks through on a thread of its own by the one rule every folder is found by. The
Recipes folder finds a recipe by an item it uses too (`also`), and the Landblocks folder a landblock by any
of its dungeon's names (`words_of`).

A double click on an item, or on Icons, hands its path to the shell through the hand-off
(`core.handoff.send_open_library`), which opens it: one of Base ACE's as a read-only tab of its kind's,
the Icon Editor's tab of its own, a model in the Appearance editor's tab as the Base. The pane opens
nothing itself and imports no panel. What the shell said comes back and is kept (`said`).

**One click previews**: a plain click on an item (`Explorer.click_asked`: no key held; in the tree or the filter's
list) hands its path to the shell through `core.handoff.send_preview_library` (`preview`), which shows it in
the window's one preview tab, its title in italics, the next click's item taking its place
(`shell/framepreview.py` says which kinds and when the tab stays). A click on a folder, Icons or a line, a
click with a key held and moving with the keys hand nothing over.

**Other projects, Other folders and Templates** (pieces 3 to 5, and his "your pick"
of Dec 5): three shelves of groups that are read only when opened (`LazyPart`): each project but the current
one (a group a project, hidden while it is the current one, `core/librarytree.py`'s `project_rows`), the
Folders menu's Weenie folder and Extra weenie folders (`weenie_file_rows`), the folders a Scripted fight
tab's Open folder… read (`opened_rows`), and the templates folder's kinds (`template_rows`). Opening a
group by hand starts its read on a thread of the pane's (`_read_lazy`), the group saying "Reading…" until the
rows are back; the read is dropped if the group was asked again meanwhile. A group folded by hand is read
again the next time it is opened; the projects' groups follow the Project picker and the registry (`_projects`),
the folder groups the Folders menu (`_places`). Nothing of them is read while the window starts, nor when
the Library is first shown.

A right click on a Landblocks item offers Make project copy, greyed with a tip while there
is no current project: it hands the path to the shell through `core.handoff.send_copy_library`, which opens the
landblock's tab and runs that tab's own Make project copy. No other item has a right click.

the banner's words; Base ACE starts folded like the rest; the folders opened are not
remembered between runs; a group not opened yet is not searched by the filter.
"""
import os
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QVBoxLayout, QWidget

from core import dungeonnames, gcwindow, rightclick, settings
from core.landblock import landblocklist as LB
from core import librarytree as LT
from core.roomy import narrow
from core.explorer import Explorer

OWNER = "library"
BANNER = "Read-only: look and copy. Make project copy on an item's tab makes it the project's own."
EVERYTHING = "the Library"                # the filter box's scope with no folder picked
# the Recipes page's own words (panels/recipes/library.py)
SKILL_TIP = "Only the recipes rolled against this skill (recipe.skill, by ACE's name)"
EVERY_SKILL = "Every skill ({n:,})"
MAKE_COPY = "Make project copy"       # the words every other kind's row and button use
LANDBLOCK_COPY_TIP = ("Write Base ACE's landblock {lb} into project {name}'s landblocks folder as {file}, the landblock's "
                      "own number, and open it there; a file the project already has for it is asked about first")
LANDBLOCK_COPY_NO_PROJECT = "Pick a project in the Project menu first: a project copy is written into its landblocks folder"
BUILDINGS = "Buildings too"
BUILDINGS_TIP = ("Also list landblocks whose cells are the insides of buildings, or that have no LandblockInfo. "
                 "A dungeon is a landblock with cells and no buildings, as ACE decides it. (Landblocks the client's "
                 "cell dat knows are told apart once Folders \u25b8 Client cell dat is set; Base ACE's own are always listed.)")
BUILDINGS_KEY = "library.buildings"      # settings: the "Buildings too" tick
CELL_ROWS = "{n:,} cells"
BASE_ROWS = "{n:,} spawns"
ICONS_TIP = "The Icon Editor's tab of its own: the icon browser, with no weenie"
NO_HANDOFF = "Nothing here opens Library items"
PROJECT_KEY, FOLDER_KEY, TEMPLATE_KEY = "project\0", "folder\0", "template\0"   # a group's key: never a title shown


class LibraryPart(QObject):
    """One top folder of the Library for the Explorer: its rows once read, or a note why not."""
    changed = Signal()

    def __init__(self, title, shelf="", shelf_at=0, later="", note=LT.READING, shown=""):
        super().__init__()
        self.title, self.shelf, self.shelf_at, self.later, self.shown = title, shelf, shelf_at, later, shown
        self._rows, self._note = None, note

    def rows(self):
        return self._rows

    def note(self):
        return self._note

    def reload(self):
        pass

    def take(self, got):
        """Its rows, or a sentence saying why there are none."""
        if isinstance(got, list):
            self._rows = got
        else:
            self._rows, self._note = None, str(got)
        self.changed.emit()


class SearchedPart(LibraryPart):
    """Base ACE's Outdoor spawns or Spells: nothing listed in the tree (`librarytree.SEARCHED`), its line
    "0 of 35,634 · type a landblock to list"; every row given to the filter's list (`all_rows`)."""

    def __init__(self, title, shelf_at):
        super().__init__(title, LT.SHELF, shelf_at)
        self.kind, self.hint = LT.SEARCHED[title]
        self.total = None                 # how many Base ACE holds, once read
        self.every = []                   # every row, for the filter's list

    def rows(self):
        return None if self.total is None else []

    def all_rows(self):
        return None if self.total is None else self.every

    def note(self):
        if self.total is None:
            return self._note
        return self.hint[:1].upper() + self.hint[1:]

    def line(self, shown):
        """The folder's line: how many are listed of how many, and what to type."""
        if self.total is None:
            return self.title
        return LT.SEARCHED_LINE.format(title=self.title, n=shown, total=self.total, hint=self.hint)

    def take(self, got):
        if isinstance(got, list):         # every row, read with the rest
            self.every, self.total = got, len(got)
            self.changed.emit()
        else:
            super().take(got)



class RecipesPart(LibraryPart):
    """Base ACE's Recipes: the filter finds a recipe by an item it uses or makes, by name, or by a weenie id
    (`LT.RecipeFinder`, which is the Recipes page's own search), and a skill drop-down narrows it too while
    this is the folder being filtered. The Explorer asks `narrow` on every keystroke: nothing is read there."""

    def __init__(self, title, shelf_at):
        super().__init__(title, LT.SHELF, shelf_at)
        self.finder = None                # the LT.RecipeFinder, once read (None: the Explorer's own words)
        self.skill = None                 # the skill picked, while its drop-down shows

    def narrow(self, rows, text):
        if self.finder is None:
            return None
        ids = self.finder.ids(text, self.skill)
        return None if ids is None else [r for r in rows if r[1] in ids]

    def also(self, text):
        """{recipe id} the Recipes page's own search finds for `text` too (an item it uses or makes, by name or
        weenie id), of the skill picked: the filter's list holds them beside what its own rule finds. The
        matching thread asks it."""
        finder = self.finder
        return finder.ids(text, self.skill) if finder is not None else None


class LandblocksPart(LibraryPart):
    """Base ACE's Landblocks: every landblock ACE has a file for, dungeons included, found by its id or by any name
    (`core/dungeonnames.py`) as the Landblock editor's list found them (`core/landblock/landblocklist.py`); with the client's
    cell dat set (Folders ▸ Client cell dat) its landblocks with cells too, each of its kind. "Buildings too"
    lists the buildings' insides while this is the folder being filtered."""

    def __init__(self, title, shelf_at):
        super().__init__(title, LT.SHELF, shelf_at)
        self.names = dungeonnames.Names()
        self.given = []                   # [(landblock, kind, n)] Base ACE's, then the cell dat's
        self.base, self.dat_rows = None, []
        self.buildings = False            # the tick, while its box shows
        self.all = []                     # [(landblock, kind, n, text)]
        self._text = {}                   # "0x01D9" -> every name of it, for the filter's list
        self._list = None

    def take(self, got):
        if isinstance(got, list):
            self.base = got
            self._made()
        else:
            self.base, self._list = None, None
            super().take(got)

    def dat(self, rows):
        """The cell dat's landblocks, [(landblock, kind, cells)] ([] with none set)."""
        self.dat_rows = list(rows)
        if self.base is not None:
            self._made()

    def _made(self):
        seen = {r[0] for r in self.dat_rows}
        self.given = list(self.dat_rows) + [r for r in self.base if r[0] not in seen]
        self.all = LB.full_rows(self.given, self.names)
        self._text = {f"0x{lb:04X}": text for lb, _kind, _n, text in self.all}
        self._list = [((), f"0x{lb:04X}", self.names.best(lb), LT.item_path(LT.LANDBLOCK_KIND, lb), (), self._tail(kind, n))
                      for lb, kind, n, _t in self.all]
        self._rows = self._list
        self.changed.emit()

    @staticmethod
    def _tail(kind, n):
        return BASE_ROWS.format(n=n) if kind == LB.BASE_ONLY else CELL_ROWS.format(n=n)

    def also(self, text):
        """{"0x01D9"} the Landblock editor's list finds for `text` (`core/landblock/landblocklist.py`): a full id typed is
        offered though Buildings too hides it, as the list offered it. The matching thread asks it."""
        listed, _exact = LB.filter_rows(self.all, LB.clean(text), self.buildings)
        return {f"0x{r[0]:04X}" for r in listed}

    def words_of(self, row):
        """Every name of the landblock's dungeon, for the filter's list (the matching thread asks it)."""
        return self._text.get(row[1], "")

    def narrow(self, rows, text):
        if self.base is None:
            return None
        listed, _exact = LB.filter_rows(self.all, LB.clean(text), self.buildings)
        wanted = {r[0] for r in listed}
        return [r for r in rows if int(r[1], 16) in wanted]


class LazyPart(LibraryPart):
    """A group read only when opened (Other projects, Other folders, Templates): `reader(stop)` gives its
    rows, or a sentence why there are none, on a thread of the pane's; `hidden()` while it has no place."""

    def __init__(self, title, shown, shelf, shelf_at, reader, hidden=None):
        super().__init__(title, shelf, shelf_at, note=LT.UNREAD, shown=shown)
        self.reader = reader
        self.hidden = hidden or (lambda: False)
        self.asked = 0                    # reads asked; an answer to an older one is dropped
        self.reading = False
        self.stale = False                # folded by hand: read again when next opened

    def due(self):
        """Whether opening it now should read it: never read, or folded by hand since."""
        return not self.reading and (self._rows is None or self.stale)

    def reset(self):
        """What it lists may have changed (a project's folders, a place): read again when next opened."""
        self.asked += 1
        self.reading, self.stale = False, False
        self._rows, self._note = None, LT.UNREAD
        self.changed.emit()

    def take(self, got):
        if isinstance(got, list) and not got:
            self._rows, self._note = None, LT.NO_FILES
            self.changed.emit()
            return
        super().take(got)


class LibraryPane(QWidget):
    read = Signal(object)                 # {title: rows or why}, from the reading thread to the window's
    lazy_read = Signal(str, int, object)  # (a group's title, which read, rows or why), from its reading thread
    dat_read = Signal(str, object)        # (the cell dat's path, its landblocks), from the dat's reading thread

    def __init__(self, handoff=None, reader=None, parent=None, services=None):
        super().__init__(parent)
        self.handoff = handoff
        self.services = services or {}
        self.projects = self.services.get("projects")
        self.places = self.services.get("places")
        self.lazy_ready = threading.Event()        # set each time a group's read has ended (a suite holds on it)
        self.reader = reader or LT.read_all       # a suite gives its own
        self.said = ""
        self.started = self.done = False
        self.read_ready = threading.Event()        # set once the thread has read (a suite holds on it)
        self.dat_ready = threading.Event()         # set each time the cell dat's landblocks have been read
        self.dat_reader = LB.dat_rows              # (path, cache root, stop) -> rows; a suite gives its own
        self._dat_asked = ""                       # the cell dat the newest read is for
        self.focus = ""                            # the top folder being filtered: the one opened or picked last
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.banner = QLabel(BANNER)
        self.banner.setWordWrap(True)
        self.banner.setToolTip("Nothing in the Library is written by the toolkit: copy an item into the "
                               "current project to change it")
        lay.addWidget(self.banner)
        self.explorer = Explorer()
        self.explorer.set_everything(EVERYTHING)  # the box's words with no folder picked
        self.parts = {}
        self.explorer.hold()
        try:
            for i, title in enumerate(LT.BASE_PARTS):
                self._add({LT.RECIPES: RecipesPart, LT.LANDBLOCKS: LandblocksPart}.get(title, LibraryPart)(
                    title, *((i,) if title in (LT.RECIPES, LT.LANDBLOCKS) else (LT.SHELF, i))))
            for i, title in enumerate(LT.SEARCHED, len(LT.BASE_PARTS)):
                self._add(SearchedPart(title, i))
            self._add_others()
            self._add_folders()
            self._add_templates()
            self.explorer.add_row(OWNER, LT.ICONS, ICONS_TIP)
            self._add(LibraryPart(LT.MODELS))      # the shelves start folded: the Explorer folds each it first meets
        finally:
            self.explorer.release()
        self._controls()
        self.explorer.tree.expanded.connect(self._opened)
        self.explorer.tree.collapsed.connect(self._folded)
        self.explorer.tree.selectionModel().currentChanged.connect(self._picked)
        self.lazy_read.connect(self._lazy_in, Qt.QueuedConnection)
        self.dat_read.connect(self._dat_in, Qt.QueuedConnection)
        if self.projects is not None and hasattr(self.projects, "listen"):
            self.projects.listen(self._projects)
        if self.places is not None and hasattr(self.places, "listen"):
            self.places.listen(self._places)
        self.explorer.open_asked.connect(lambda _owner, path: self.open(path))
        self.explorer.click_asked.connect(lambda _owner, path: self.preview(path))
        self.explorer.menu_rows = self._menu_rows       # a right click on a landblock: Make project copy
        self.explorer.row_asked.connect(lambda _owner, title: self.open(LT.item_path(LT.ICON_KIND, "")))
        lay.addWidget(self.explorer, 1)
        self.read.connect(self._take, Qt.QueuedConnection)

    # ---- what a folder adds beside the filter: Recipes' skill, Landblocks' "Buildings too" (step 14) ----
    def _controls(self):
        """The skill drop-down and the Buildings box, beside the filter, each shown while its folder is the one
        being filtered (`focus`: the top folder opened or picked last, until it is folded)."""
        self.skill_box = narrow(QComboBox(), 12)
        self.skill_box.setToolTip(SKILL_TIP)
        self.skill_box.addItem(EVERY_SKILL.format(n=0), None)
        self.buildings_box = QCheckBox(BUILDINGS)
        self.buildings_box.setToolTip(BUILDINGS_TIP)
        self.buildings_box.setChecked(settings.load_value(BUILDINGS_KEY, False, bool))
        for w in (self.skill_box, self.buildings_box):
            w.hide()
            self.explorer.filter_bar.addWidget(w)
        self.skill_box.currentIndexChanged.connect(lambda _i: self._controls_changed())
        self.buildings_box.toggled.connect(self._buildings_toggled)

    def _buildings_toggled(self, on):
        settings.save_value(BUILDINGS_KEY, bool(on))
        self._controls_changed()

    def _top_of(self, node):
        while node is not None and node.kind != "top":
            node = node.parent
        return node.key[0] if node is not None and node.key else ""

    def _focus_on(self, title):
        if title != self.focus:
            self.focus = title
            QTimer.singleShot(0, self._controls_changed)

    def _picked(self, index, _previous=None):
        node = self.explorer.model.node_at(index) if index.isValid() else None
        if node is not None and node.kind in ("top", "folder", "item", "note"):
            self._focus_on(self._top_of(node))

    def _controls_changed(self):
        """Show each control with its folder, give the folder what it holds, and make the tree again when that
        changes what a folder lists."""
        recipes, lands = self.parts.get(LT.RECIPES), self.parts.get(LT.LANDBLOCKS)
        show_skill, show_lb = self.focus == LT.RECIPES, self.focus == LT.LANDBLOCKS
        self.skill_box.setVisible(show_skill)
        self.buildings_box.setVisible(show_lb)
        skill = self.skill_box.currentData() if show_skill else None
        buildings = self.buildings_box.isChecked() if show_lb else False
        if skill != recipes.skill or buildings != lands.buildings:
            recipes.skill, lands.buildings = skill, buildings
            self.explorer.rebuild()

    def _skills_in(self, finder):
        """The skill drop-down's list from the finder's recipes: "Every skill (N)", then each skill with its count."""
        from core.recipe import library
        self.skill_box.blockSignals(True)
        keep = self.skill_box.currentData()
        self.skill_box.clear()
        self.skill_box.addItem(EVERY_SKILL.format(n=len(finder.rows)), None)
        for number, count in finder.skills():
            self.skill_box.addItem(f"{library.skill_name(number)} ({count:,})", number)
        i = self.skill_box.findData(keep)
        self.skill_box.setCurrentIndex(i if i >= 0 else 0)
        self.skill_box.blockSignals(False)

    def _add(self, part):
        self.parts[part.title] = part
        self.explorer.add_part(OWNER, part.title, part)

    # ---- Other projects, Other folders, Templates: groups read when opened (pieces 3 to 5) -----------
    def _current(self):
        return self.projects.current() if self.projects is not None else None

    def _project_names(self):
        reg = getattr(self.projects, "registry", None)
        return [p.name for p in getattr(reg, "projects", ())] if reg is not None else []

    def _add_others(self):
        """Other projects: every project a group, hidden while it is the current one (or gone); one
        line saying there is none while every project is hidden."""
        none = LibraryPart(PROJECT_KEY + "\0none", LT.OTHER_PROJECTS, 0, note=LT.NO_OTHERS_NOTE, shown=LT.NO_OTHERS)
        none.hidden = lambda: any(not self.parts[PROJECT_KEY + n].hidden() for n in self._project_names()
                                  if PROJECT_KEY + n in self.parts)
        self._add(none)
        for name in self._project_names():
            self._add_project(name)

    def _add_project(self, name):
        key = PROJECT_KEY + name
        if key in self.parts:
            return self.parts[key]
        part = LazyPart(key, name, LT.OTHER_PROJECTS, len(self.parts) + 1,
                        lambda stop, n=name: self._project_rows(n, stop),
                        hidden=lambda n=name: n == self._current() or n not in self._project_names())
        self._add(part)
        return part

    def _project_rows(self, name, stop):
        reg = getattr(self.projects, "registry", None)
        p = reg.find(name) if reg is not None else None
        if p is None:
            return LT.NO_FILES
        if not p.folders:
            return f"Project {name} has no folders yet"
        return LT.project_rows(p, self.projects, stop)

    def _add_folders(self):
        """Other folders: the Folders menu's Weenie folder and Extra weenie folders, and Folders opened (the
        folders a Scripted fight tab's Open folder… read, `LT.opened_rows`)."""
        self._add(LazyPart(FOLDER_KEY + LT.WEENIE_FOLDER, LT.WEENIE_FOLDER, LT.OTHER_FOLDERS, 0,
                           lambda stop: self._place_rows(False, stop)))
        self._add(LazyPart(FOLDER_KEY + LT.EXTRA_FOLDERS, LT.EXTRA_FOLDERS, LT.OTHER_FOLDERS, 1,
                           lambda stop: self._place_rows(True, stop)))
        self._add(LazyPart(FOLDER_KEY + LT.OPENED_FOLDERS, LT.OPENED_FOLDERS, LT.OTHER_FOLDERS, 2,
                           lambda stop: LT.opened_rows(stop)))

    def _place_rows(self, extra, stop):
        from core import places as PL
        if self.places is None:
            return LT.NOT_SET.format(title=LT.EXTRA_FOLDERS if extra else LT.WEENIE_FOLDER)
        folders = list(self.places.all(PL.EXTRAWEENIES)) if extra else [self.places.get(PL.WEENIES)]
        folders = [f for f in folders if f]
        if not folders:
            return LT.NOT_SET.format(title=LT.EXTRA_FOLDERS if extra else LT.WEENIE_FOLDER)
        return LT.weenie_file_rows(folders, self.projects, lead=(), stop=stop, own_names=extra)

    def _add_templates(self):
        """Templates: the templates folder's kinds, a group each."""
        for i, (group, kinds) in enumerate(LT.TEMPLATE_GROUPS):
            self._add(LazyPart(TEMPLATE_KEY + group, group, LT.TEMPLATES, i,
                               lambda stop, k=kinds: LT.template_rows(k, self.projects, stop)))

    def _lazy(self, node):
        if node is None or node.kind != "top":
            return None
        part = self.explorer.source_of(node)
        return part if isinstance(part, LazyPart) else None

    def _opened(self, index):
        """A group opened by hand: read if it never was, or was folded by hand since (`_read_lazy`), once
        the view is done opening it (the tree is made again as the read starts). An opening of the tree's
        own, as it is made again or the filter opens every folder, reads nothing."""
        if getattr(self.explorer, "_filling", False):
            return
        node = self.explorer.model.node_at(index)
        self._focus_on(self._top_of(node))
        part = self._lazy(node)
        if part is not None and part.due():
            QTimer.singleShot(0, lambda p=part: p.due() and self._read_lazy(p))

    def _folded(self, index):
        if getattr(self.explorer, "_filling", False):
            return
        node = self.explorer.model.node_at(index)
        if node is not None and node.kind == "top" and node.key[:1] == (self.focus,):
            self._focus_on("")             # the folder being filtered was folded: its controls go
        part = self._lazy(node)
        if part is not None and part._rows is not None:
            part.stale = True

    def _read_lazy(self, part):
        """A group's rows read on a thread of the pane's, handed back to the window's (`_lazy_in`)."""
        part.asked += 1
        part.reading, part.stale = True, False
        part._rows, part._note = None, LT.READING_FILES
        part.changed.emit()
        asked, title, reader = part.asked, part.title, part.reader
        self.lazy_ready.clear()

        def run():
            try:
                got = reader(lambda: False)
            except Exception as exc:   # noqa: BLE001 - said in the group
                got = f"Could not be read: {type(exc).__name__}: {exc}"
            self.lazy_ready.set()
            try:
                self.lazy_read.emit(title, asked, got)
            except RuntimeError:       # the window closed meanwhile
                pass

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        threading.Thread(target=run, name="library group", daemon=True).start()

    def _lazy_in(self, title, asked, got):
        part = self.parts.get(title)
        if not isinstance(part, LazyPart) or asked != part.asked:
            return                    # asked again, or reset, meanwhile: dropped
        part.reading = False
        part.take(got)

    def _reset_open(self, parts):
        """Each group read again if it is open now, else when next opened."""
        self.explorer.hold()
        try:
            for part in parts:
                part.reset()
        finally:
            self.explorer.release()
        for part in parts:
            if (part.title,) not in self.explorer.closed_tops and not part.hidden():
                self._read_lazy(part)

    def _projects(self, what):
        """The Project picker or the registry changed: a group for a new project, each project's read again."""
        self.explorer.hold()
        try:
            for name in self._project_names():
                self._add_project(name)
        finally:
            self.explorer.release()
        if what == "current":
            self.explorer.rebuild()           # the group of the project now current hidden, the last shown
            return
        self._reset_open([p for k, p in self.parts.items() if k.startswith(PROJECT_KEY) and isinstance(p, LazyPart)])

    def _places(self, key):
        from core import places as PL
        if key == PL.CELLDAT:
            self._ask_dat()
        if key in (PL.WEENIES, PL.EXTRAWEENIES):
            self._reset_open([self.parts[FOLDER_KEY + (LT.WEENIE_FOLDER if key == PL.WEENIES else LT.EXTRA_FOLDERS)]])

    def start(self):
        """Read what the Library lists, once, on a thread of its own (`core/librarytree.py`)."""
        if self.started:
            return
        self.started = True
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        threading.Thread(target=self._read, name="library", daemon=True).start()
        self._ask_dat()

    def _ask_dat(self):
        """Landblocks the client's cell dat knows, read on a thread of the pane's (its landblock list kept on disk,
        `core/landblock/landblocklist.py`) once Folders ▸ Client cell dat is set; none when it is not. An answer for a dat
        set since is dropped."""
        from core import places as PL
        path = self.places.get(PL.CELLDAT) if self.places is not None else ""
        path = path if path and os.path.isfile(path) else ""
        self._dat_asked = path
        if not path:
            self.parts[LT.LANDBLOCKS].dat([])
            return
        cache, reader = settings.cache_dir("placement-list"), self.dat_reader

        def run():
            try:
                rows = reader(path, cache, lambda: self._dat_asked != path)
            except Exception:      # noqa: BLE001 - the landblocks of Base ACE's files alone
                rows = []
            self.dat_ready.set()
            try:
                self.dat_read.emit(path, rows)
            except RuntimeError:   # the window closed meanwhile
                pass

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        threading.Thread(target=run, name="library landblocks", daemon=True).start()

    def _dat_in(self, path, rows):
        if path == self._dat_asked:
            self.parts[LT.LANDBLOCKS].dat(rows)

    def _read(self):
        try:
            got = self.reader()
        except Exception as exc:   # noqa: BLE001 - every folder says why
            got = {t: f"The Library could not be read: {type(exc).__name__}: {exc}"
                   for t in LT.BASE_PARTS + tuple(LT.SEARCHED) + (LT.MODELS,)}
        self.read_ready.set()
        try:
            self.read.emit(got)
        except RuntimeError:       # the window closed meanwhile: nobody to tell
            pass

    def _take(self, got):
        """The rows read, given to every folder; the tree made once for all of them."""
        self.explorer.hold()
        try:
            for title, rows in got.items():
                if title == LT.RECIPE_FINDER:
                    self.parts[LT.RECIPES].finder = rows
                    if rows is not None:
                        self._skills_in(rows)
                elif title in self.parts:
                    self.parts[title].take(rows)
        finally:
            self.explorer.release()
        self.done = True

    def _menu_rows(self, _owner, path, _wcid=None):
        """A right click on a Landblocks item: Make project copy (the landblock tab's own, run by the shell
        through the hand-off), greyed with its tip while there is no current project. Nothing on any other
        item, and nothing on a line that is no landblock."""
        kind, key = LT.split(path)
        if kind != LT.LANDBLOCK_KIND or not isinstance(key, int):
            return []
        from core.landblock import landblockfiles
        project = self.projects.current_project() if self.projects is not None and hasattr(
            self.projects, "current_project") else None
        act = QAction(MAKE_COPY, self)
        act.setEnabled(project is not None)
        act.setToolTip(LANDBLOCK_COPY_NO_PROJECT if project is None else LANDBLOCK_COPY_TIP.format(
            lb=f"0x{key:04X}", name=project.name, file=landblockfiles.file_name(key)))
        act.triggered.connect(lambda _c=False, p=path: self.copy(p))
        self._actions = [act]
        return [rightclick.Row(act)]

    def copy(self, path):
        """Hand an item to the shell to make a project copy of (`core.handoff.send_copy_library`). What it said."""
        self.said = NO_HANDOFF if self.handoff is None else self.handoff.send_copy_library(path)
        return self.said

    def open(self, path):
        """Hand an item to the shell to open (`core.handoff.send_open_library`). What it said."""
        self.said = self.handoff.send_open_library(path) if self.handoff is not None else NO_HANDOFF
        return self.said

    def preview(self, path):
        """One plain click on an item: hand it to the shell to show in its one preview tab
        (`core.handoff.send_preview_library`). What it said: "" when the shell will show it, or why not."""
        if self.handoff is None or not hasattr(self.handoff, "send_preview_library"):
            return NO_HANDOFF
        self.said = self.handoff.send_preview_library(path)
        return self.said
