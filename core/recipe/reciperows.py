"""Explorer ▸ Recipes: the current project's recipes, grouped by skill, each a row that opens a
"Recipe" tab (step 9 of the window's rebuild, piece 1, "B": grouped by skill, each group
with its count, folded until opened; every recipe listed, not a sample).

In `core` because the window builds the Explorer's parts as it starts: the shell imports no panel's
code. The Recipes panel offers it as its Content part (`panels/recipes/meta.py`) and the tab as its
middle part "Recipe" (`panels/recipes/recipetab.py`).

**What it lists**: the recipe `.sql` files of the folder `core.projectfolders.folder_for(project,
RECIPES)` names for the current project, and of the folders under it, each under the folder of its
skill (`core.recipe.library.skill_name`: "Cooking", "No skill (always works)"; a file that only
deletes a recipe under "Deletes a recipe"). A row reads "323 Arrow": the recipe's id, then the file's
name without the number ("00323 Arrow.sql"; a name with no number is the whole name). A file that does
not begin as a recipe file (`core.recipe.files.looks_like_recipe`) or does not read is left out. Found,
never made: with no recipes folder the top folder reads "(0)" and its line says + New makes it.

**Where the work happens**: the skill is in the file, so every file is read (2,766 recipes in 0.77s,
`docs/Recipes.md`): on a thread of this object's own, the rows handed back on the window's
thread and kept with each folder's modified time, read again when the current project changes, at More
▸ Reload from disk, when a save into the folder is told (`Projects.wrote`, through `watch_scans`), or
when a folder it read has a new modified time. While the first read is going the folder says so.

**A row's right click** is the Quest rows' (`core/questrows.py`, `RowFolder`): Open (bold), Rename…
(the recipe's tab, its Recipe ID box picked: a new id is saved as the new id's file beside the old) and
Delete (to the bin after one question, refused while a tab holds its changes), and Duplicate: a window "Duplicate recipe" with the recipe id the copy takes, the project's
next free one as New recipe offers it (`core.recipe.offer.next_id`) with its sentence, changeable, and
refused with the reason when the id is taken (by a recipe of the project's folder, of any project, or Base
ACE's); OK opens the copy as a Recipe tab, new and not saved, as New recipe's answer does (`start` "copy"),
and Save makes the one file, named by the tab's own rules, under the new id. The original is not touched.
"""
import os
import threading

from PySide6.QtCore import QCoreApplication, Signal

from core import dupnumber, gcwindow
from core import projectfolders as PF
from core import questrows as QR
from core.recipe import library
from core.recipe.files import looks_like_recipe
from core.recipe.sqlread import RecipeError, SqlParseError, parse_file

OWNER = "recipes"                     # the Recipes panel: a Recipe tab is "recipes:<n>"
TITLE, TAB = "Recipes", "Recipe"
NEW = "Recipe…"
DELETES = "Deletes a recipe"
READING = "Reading {name}'s recipes…"
NO_FOLDER = "No recipes folder in {name} yet: + New ▸ Recipe… makes it with the first one."
NONE_FOUND = "No recipes in {name}'s recipes folder yet. + New ▸ Recipe… starts one."
DUP_TIP = "A copy of this {noun} under a new recipe id: opened as a tab, not saved until Save"
DUP_NONE = "No copy made."
DUP_FAILED = "No copy made: {why}."
WHY_TAKEN = "Recipe {n} already exists {where}: pick another id."
MAX_BYTES = 8_000_000                 # the largest of ACE's is 0.4 MB (recipe 3844's cook book)


def words():
    return dict(noun="recipe", title=TITLE, tab=TAB, folder=PF.RECIPES, new=NEW, where=TITLE)


def folder_of(project):
    """The project's recipes folder, not made; None with no project or one with no folder."""
    if project is None:
        return None
    try:
        return PF.folder_for(project, PF.RECIPES)
    except Exception:   # noqa: BLE001 - a project it cannot place has none
        return None


def split_name(stem):
    """(the number the file's name starts with or None, the rest of the name)."""
    head, _sp, rest = stem.strip().partition(" ")
    if head.isdigit():
        return int(head), rest.strip()
    return None, stem.strip()


def ids_in(folder):
    """The recipe ids the file names of `folder` start with ("00323 Arrow.sql": 323): the folder's
    ids without reading a file, for the id a new recipe is offered (`core/recipe/recipenew.py`)."""
    out = []
    if not folder or not os.path.isdir(folder):
        return out
    for _at, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.lower().endswith(".sql"):
                n, _rest = split_name(f[:-4])
                if n is not None:
                    out.append(n)
    return out


def one_row(parts, stem, path):
    """(skill folder, id, name, path) of one file, or None when it is not a recipe."""
    try:
        if os.path.getsize(path) > MAX_BYTES or not looks_like_recipe(path):
            return None
        rf = parse_file(path)
    except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError):
        return None
    group = library.skill_name(rf.recipe.skill) if rf.recipe is not None else DELETES
    n, name = split_name(stem)
    return ((group,), rf.recipe_id, name if n is not None else stem, path)


def listing(folder, stop=lambda: False):
    """([(skill folder,), id, name, path)] of the recipes in `folder` and under it, {folder: modified
    time} of every folder read)."""
    files, stamps = QR.listing(folder)
    rows = []
    for parts, _none, stem, path in files:
        if stop():
            break
        got = one_row(parts, stem, path)
        if got is not None:
            rows.append(got)
    return rows, stamps


class RecipeFolder(QR.RowFolder):
    """Explorer ▸ Recipes: the Explorer part, read on a thread, and a row's right click (Quest rows')."""
    owner = OWNER
    duplicates = True
    dup_tip = DUP_TIP
    _read = Signal(object, object, object, int)     # (folder, rows, stamps, generation)

    def __init__(self, services):
        super().__init__(services)
        self.w = words()
        self.ask_number = lambda *a: dupnumber.ask_number(None, *a)       # a suite answers for him
        self.title, self.opens = TITLE, TAB
        self.generation = 0
        self._reading = None           # the folder being read
        self._stale = False            # told to read again (a save, Reload from disk, the project)
        self._threads = []
        self._stop = False
        self._read.connect(self._arrived)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

    def folder(self):
        return folder_of(self.project())

    def _held(self):
        """{id: where} of the ids a copy may not take: the recipes of this folder (as read, and by their
        files' names, the original's among them), every project's and Base ACE's."""
        held = {}
        for _parts, n, _name, _p in (self.rows() or ()):
            held.setdefault(n, "in this project's recipes folder")
        for n in ids_in(self.folder()):
            held.setdefault(n, "in this project's recipes folder")
        survey = getattr(self.projects, "survey", None)
        if survey is not None and hasattr(survey, "recipe_ids"):
            for n in survey.recipe_ids():
                held.setdefault(n, "in a project or in Base ACE")
        return held

    def duplicate(self, path, host):
        """Duplicate: the recipe id asked in `core/dupnumber.py`'s window, offered as New recipe offers it;
        the copy opened as a Recipe tab, new and not saved. The tab id, or None with the line saying why."""
        from core.recipe import recipestock
        from core.recipe.offer import next_id
        file = os.path.basename(path)
        try:
            rf = parse_file(path)
            if rf.recipe is None:
                raise RecipeError("it only deletes a recipe")
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError, ValueError) as exc:
            host.say(DUP_FAILED.format(why=f"{file} could not be read ({exc})"))
            return None
        stock = recipestock.shared(host.services.get("baseace"))
        lib = stock.read_now()
        p = self.project()
        text, said = next_id(self.projects, p.name if p is not None else None, ids_in(self.folder()), lib)
        held = self._held()
        base = {e.id for e in lib.entries} if lib is not None else set()

        def taken(n):
            where = held.get(n) or ("in Base ACE" if n in base else "")
            return WHY_TAKEN.format(n=n, where=where) if where else ""
        rid = self.ask_number("recipe", "Recipe id", f"recipe {rf.recipe_id} ({file})",
                              int(text) if text.isdigit() else None, said, taken)
        if rid is None:
            host.say(DUP_NONE)
            return None
        return host.open_item(self.owner, "", new={"start": "copy", "from": path, "id": rid,
                                                   "project": p.name if p is not None else ""}, part=self.opens)

    def touched(self):
        """Read again: the rows in hand are shown until the new read is in (none dropped meanwhile). The
        read starts now, not at the next `rows()`: while the window's first tree waits for the reads
        (`arriving`) no `rows()` is asked, and a part with no read going would be counted as in."""
        self.generation += 1
        self._reading = None
        self._stale = True
        folder = self.folder() if self.projects is not None else None
        if folder and os.path.isdir(folder):
            self._start(folder)
        self.changed.emit()

    def rows(self):
        """The folder's rows as last read ([] with no folder yet, so the top folder still counts 0);
        None with no project, no folders, or while the first read is going (`note` says which). A
        folder changed since is read again on the thread, the rows in hand shown meanwhile."""
        p = self.project()
        if p is None or not p.folders:
            return None
        folder = self.folder()
        if not folder:
            return None
        if not os.path.isdir(folder):
            self._kept = (folder, [], {})
            return []
        if (self._stale or not self._fresh(folder)) and self._reading != folder:
            self._start(folder)
        kept = self._kept
        if kept is None or kept[0] != folder:
            return None
        return list(kept[1])

    def _start(self, folder):
        self._reading = folder
        gen = self.generation

        def run():
            try:
                got, stamps = listing(folder, stop=lambda: self._stop)
            except Exception:   # noqa: BLE001 - a folder that cannot be read lists nothing
                got, stamps = [], {}
            if not self._stop:
                self._read.emit(folder, got, stamps, gen)

        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        t = threading.Thread(target=run, name="explorer-recipes", daemon=True)
        self._threads = [x for x in self._threads if x.is_alive()] + [t]
        t.start()

    def _arrived(self, folder, rows, stamps, gen):
        if gen != self.generation or self._stop:
            return                     # asked for another project, or told since: read again
        self._reading, self._stale = None, False
        self._kept = (folder, rows, stamps)
        self.listed += 1
        self.changed.emit()

    def reading(self):
        return self._reading is not None

    def arriving(self):
        """Whether the folder is being read on the thread (`core.explorer.Explorer._asked`): its `changed` on
        arrival then waits with the others' for the window's first tree, and does not make one of its own."""
        return self._reading is not None

    def settled(self):
        return self._reading is None

    def note(self):
        p = self.project()
        if self.projects is not None and p is not None and p.folders and self._reading is not None \
                and (self._kept is None or self._kept[0] != self._reading):
            return READING.format(name=p.name)
        if self.projects is None or p is None or not p.folders:
            return super().note()
        folder = self.folder()
        if not folder or not os.path.isdir(folder):
            return NO_FOLDER.format(name=p.name)
        return NONE_FOUND.format(name=p.name)

    def stop(self):
        """The window closing: every read let finish and dropped."""
        self._stop = True
        for t in self._threads:
            t.join(10)
        self._threads = []
