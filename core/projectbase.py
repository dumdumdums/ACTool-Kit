"""Base ACE's own events, quests, recipes and treasure tables, for the Projects pages.

No Qt. The Projects panel's Events, Quests, Recipes and Treasure pages each show
"This project", "Every project" or "Base ACE"; this is what the third one lists:
what ACE-World and its patches hold, read-only, as rows of the same shape as
`core.projectsql.Other` gives for a project's files, so one page shows either.

**Where each kind comes from.** The base ACE folder is `core.baseace`'s one setting.

* Events, quests and treasure tables: the folders under it whose files are of that
  kind, found as `baseace.find` finds weenie and recipe folders - by the table each
  folder's first `.sql` file names (`event`, `quest`, `treasure_wielded`,
  `treasure_death`), never by a folder's name, the patches first
  (`baseace.find_kinds`). Their files are read by `projectsql.classify_all`, the
  reader the project scans use, so a row here means what it means there.
* Recipes: the recipe library's reading of base ACE's recipe folders
  (`core.recipe.library.read_folders`), or the table shipped with the program
  (`core/data/stock recipes.json.gz`) when the folder has none or none is set.
* Treasure: when the folder has no wielded (or no death) tables, the shipped
  tables (`core/data/treasure wielded.json`, `core/data/treasure death.json`)
  stand in for them. Events and quests are read from the built-in library
  (`core/baselib.py`) when no folder holds them (`_from_library`).

**Which file wins.** Folders are taken the most authoritative first and the first
that has a name or id keeps it - the patches before ACE-World, as the recipe
library and the index do. The keys are the Projects pages' own
(`Survey._key`): an event or quest name ignoring case, a recipe id, a treasure
kind and type.

**Where the work happens.** All of it on the panel's worker (`read`): looking for
the folders is one listing a folder (about a hundred for ACE-World and its
patches), and every file read is kept on disk by size and mtime - the other SQL in
`base ace other <tag>.json`, one a set of folders (the scans' `projectsql.OtherCache`), recipes in the recipe
library's own cache - so a second reading costs a `stat` a file. The panel keeps
the `BaseLists` in hand until the base ACE folder changes. Its recipe ids are
handed to `Projects.set_stock_recipes`: taken for "Next id".
"""
import hashlib
import json
import os
from dataclasses import dataclass, field

from . import baseace, clothingstock
from .folderwalk import sql_files
from . import projectsql as psql

# every table a file of ACE-World's begins with that the toolkit knows, so that a folder
# of weenies or recipes is a kind of its own and never swept into its neighbour's: a
# parent whose subfolders were all one kind but for unknown ones would be that kind
# whole (`baseace._look`). Only events, quests and treasure are read from here.
TABLES = {**psql.KIND_OF, "weenie": "weenie"}
WANTED = (psql.EVENT, psql.QUEST, psql.TREASURE)
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
WORD = {psql.EVENT: "event", psql.QUEST: "quest", psql.RECIPE: "recipe",
        psql.TREASURE: "treasure table"}


@dataclass
class BaseLists:
    """`rows` {kind: [(row, path or None)]}, a row as `projectsql.Other.of(kind)`
    gives one, the path None for a shipped row; `said` {kind: one line, where they
    came from}; `recipe_ids`, every recipe id base ACE has or deleted."""
    rows: dict = field(default_factory=dict)
    said: dict = field(default_factory=dict)
    recipe_ids: set = field(default_factory=set)
    clothing_ids: frozenset = frozenset()    # the client portal dat's ClothingBase ids (`core.clothingstock`)


def _key(kind, row):
    if kind in (psql.EVENT, psql.QUEST):
        return row[0].casefold()
    if kind == psql.RECIPE:
        return row[0]
    return (row[0], row[1])


def shipped_treasure(kind):
    """[(row, None)] for the shipped tables of one kind, "wielded" or "death"."""
    name = "treasure wielded.json" if kind == "wielded" else "treasure death.json"
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as fh:
            types = json.load(fh)["types"]
    except (OSError, ValueError, KeyError):
        return []
    # a wielded table is a list of rows; a death table is one row of values
    return sorted(([kind, int(t), len(v) if kind == "wielded" else 1], None) for t, v in types.items())


LIBRARY_KIND = {psql.EVENT: "events", psql.QUEST: "quests"}


def _from_library(out, kind, roots, stop):
    """Events or quests from the built-in library, for a kind no Base ACE folder holds
    (a folder that holds the kind wins, so this is not asked then). Each entry is one
    file of ACE-World's, read as a folder's file is (`projectsql.classify_text`), the
    row's path a `baseace.LibPath`. About 0.2s for the 700 events and 4,237 quests."""
    word = WORD[kind]
    lib = baseace.library()
    if lib is None:
        out.said[kind] = (f"Base ACE has no {word}s to show: " + (
            "no Base ACE folder is set and the built-in library is missing" if not roots else
            f"the Base ACE folder holds no {word} files and the built-in library is missing")
            + ". Set a folder in Folders \u25b8 Other folders (optional) \u25b8 Base ACE folder.")
        return
    seen, rows = set(), []
    paths = lib.paths(LIBRARY_KIND[kind])
    for key, data in lib.each(LIBRARY_KIND[kind]):
        if stop():
            return
        other = psql.classify_text(data.decode("utf-8-sig", "replace").replace("\r\n", "\n"), None)
        for r in other.of(kind):
            k = _key(kind, r)
            if k not in seen:
                seen.add(k)
                rows.append((r, baseace.LibPath(LIBRARY_KIND[kind], key, paths[key])))
    out.rows[kind] = rows
    out.said[kind] = (f"Base ACE: {len(rows):,} {word}s from {baseace.library_said()}, read-only" if rows else
                      f"Base ACE: the built-in library holds no {word}s.")


def read(roots, recipe_folders, cache_root, should_stop=None, dat=None):
    """The BaseLists of base ACE's folders `roots` (the most authoritative first)
    and its recipe folders, caching under `cache_root`, and the ClothingBase ids of the portal dat `dat`. Touches no widget."""
    from .recipe import library
    out = BaseLists()
    stop = should_stop or (lambda: False)
    if dat:
        out.clothing_ids = clothingstock.read_ids(dat)
    found, _missing = baseace.find_kinds(roots, TABLES)
    paths, where = [], {}
    for kind in WANTED:
        for folder in found.get(kind, ()):
            for p in sql_files(folder):
                if p not in where:
                    where[p] = kind
                    paths.append(p)
    # one cache a set of folders: a cache is cut to the files of the last reading
    tag = hashlib.sha1("\n".join(roots).encode("utf-8")).hexdigest()[:10]
    others = psql.classify_all(paths, psql.OtherCache(os.path.join(cache_root, f"base ace other {tag}.json")),
                               should_stop)
    for kind in WANTED:
        seen, rows = set(), []
        for o in others:
            for r in o.of(kind):
                k = _key(kind, r)
                if k not in seen:
                    seen.add(k)
                    rows.append((r, o.path))
        out.rows[kind] = rows
        n = len(found.get(kind, ()))
        out.said[kind] = (f"Base ACE: {len(rows):,} {WORD[kind]}s from {n} folder{'s' if n != 1 else ''}, "
                          "read-only" if n else "")
    for kind in ("wielded", "death"):
        if not any(r[0] == kind for r, _p in out.rows[psql.TREASURE]):
            got = shipped_treasure(kind)
            out.rows[psql.TREASURE] += got
            if got:
                out.said[psql.TREASURE] = ((out.said[psql.TREASURE] + "; ") if out.said[psql.TREASURE]
                                           else "Base ACE, read-only: ") + \
                    f"{len(got):,} {kind} tables from the table shipped with the toolkit"
    for kind in (psql.EVENT, psql.QUEST):
        if not out.said[kind]:
            _from_library(out, kind, roots, stop)
    if stop():
        return out
    if recipe_folders:
        lib = library.read_folders(recipe_folders, os.path.join(cache_root, "base recipes"), should_stop)
    else:
        lib = library.read_shipped()
    out.rows[psql.RECIPE] = [([e.id, e.made, e.count, False], e.path) for e in lib.entries]
    out.said[psql.RECIPE] = lib.said + ", read-only"
    out.recipe_ids = set(lib.by_id) | set(lib.removed)
    return out
