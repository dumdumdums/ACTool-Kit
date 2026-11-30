"""Where a new file of a project goes: the folder for its kind under the project's root.

The author's layout: under a project's root, one
folder a kind of file -

    Weenies  events  landblocks  quests  recipes  treasurewield  ES  clothing mods

- and inside `Weenies` one a kind of weenie: `Creatures`, `Generators`, `Items`,
`NPCs`, `Building blocks`, `Levers`, `Graphics`, `Placeholders` and `Other` (portals,
doors, chests). (A project's `Controllers` folder, the name before Nov 24, is found as
the same folder and kept: below.) This module answers one question, `folder_for`: where a NEW file of
a kind goes. It changes nothing on disk unless asked to make the folder
(`make=True`, or `make_folder` at the moment of writing), so a panel can show the
folder before anything is written.

**Found before made, never assumed.** Each step looks for a folder that is already
there, in this order:

1. an assigned folder of the project whose own name is the one wanted (he may have
   assigned `...\\Example\\Weenies` itself, or `...\\Example\\Weenies\\Creatures`);
2. a folder of that name inside the folder above it (the root, or the weenie folder);
3. else the canonical name inside the folder above it, made when first needed.

A name is matched ignoring case and accepts the spellings in `ALIASES` (singular or
plural, the decision: "controllers/coordinators", "levers and switches"; "Building
blocks", his of Nov 24, and the older "Controllers" are one folder: an existing one of
either name is used, and with both, the first by name - "Building blocks" - takes new
files while the other stays as it is and is read as ever, a weenie's kind coming from
its own properties, never its folder). A folder
named `doublecheck` is his own: never the root, never chosen, never made.

**The root** is the project's first assigned folder that is not a kind folder or
`doublecheck` (assigned folders are kept in the order he assigned them); when every
assigned folder is a kind folder, the first of them. Nothing is ever made outside an
assigned folder, so a file written is one the project's scan reads. Whatever is
chosen is a path a panel shows before writing.

**Existing files are never moved.** This module is only asked about new files; a
file saved again is saved where it is.

**Two layouts, and one function says which a project has** (`layout_of`). A project
made in the server's content folder (the Project panel > Project > "New project..."
with a content folder set, `make_ace_tree`) is laid out as ACE lays out a content
folder:

    <root>/sql/weenies/Creatures ... Other       <root>/json/weenies
    <root>/sql/landblocks  recipes  quests       <root>/json/landblocks
    <root>/sql/events  encounters  spells        <root>/json/recipes  quests
    <root>/treasurewield  ES  clothing mods      (what ACE has no folder for)

`layout_of` says ACE when `ace_root` finds a root: an assigned folder that holds a
`sql` folder (any case), or one inside a `sql` or `json` folder (the folder above that
is the root). Every other project - yesterday's `Weenies/Creatures`, `events`, ... or
loose folders - keeps the layout above, exactly as before; nothing is ever moved.
In the ACE layout a kind ACE has a folder for goes into `sql/<kind>` (weenies by kind
inside `sql/weenies`), the rest beside `sql`; each step is found before made, as
above, and made in ACE's own lower-case spelling. The `json` folders are made empty:
the toolkit writes SQL only and reads no `.json` file as a weenie.

What ACE does with the layout (`Source/ACE.Server/Command/Handlers/
DeveloperContentCommands.cs`, commit 212e05e): the server's `content_folder` setting
is the folder (`:485-506`); `/import-sql` reads `<content_folder>/sql/weenies`,
`recipes`, `landblocks`, `encounters`, `events`, `quests` and `spells`, each without
sub-folders (`:283-480`), and `/import-sql-folders` reads `sql/weenies` with every
sub-folder (`:221-226, 299-301`); `/import-json` reads `json/weenies`, `recipes`,
`landblocks` and `quests` (`:109-219`). `/export-sql` writes `sql/weenies` and
`/export-sql-folders` `sql/weenies/<WeenieType>/<CreatureType or ItemType>`
(`:2218-2268`), the json exports likewise (`:1956-2029`). **So the server reads
`<content_folder>/sql/...`, not `<content_folder>/<project>/sql/...`**: a project's
files are imported by those commands only with `content_folder` pointed at the
project's own folder, and a weenie under `sql/weenies/Creatures` only by
`/import-sql-folders` - the plain `/import-sql <wcid>` does not look in sub-folders.
(Folders are written here with "/"; on Windows they are "\\".)

Nothing else here is an ACE mechanic: the server reads SQL from wherever it is run,
and the folders are the user's organisation alone.
"""
import os

from . import projects as P
from .weenie.index import facts_of

WEENIES, EVENTS, LANDBLOCKS, QUESTS, RECIPES, TREASUREWIELD, ES, CLOTHING = (
    "Weenies", "events", "landblocks", "quests", "recipes", "treasurewield", "ES", "clothing mods")
ENCOUNTERS, SPELLS = "encounters", "spells"
FILE_KINDS = (WEENIES, EVENTS, LANDBLOCKS, QUESTS, RECIPES, TREASUREWIELD, ES, CLOTHING, ENCOUNTERS, SPELLS)
OLD_LAYOUT, ACE_LAYOUT = "kinds", "ace"
SQL, JSON = "sql", "json"
# ACE's own folder for a kind, inside `sql` (DeveloperContentCommands.cs:283-480)
ACE_SQL = {WEENIES: "weenies", EVENTS: "events", LANDBLOCKS: "landblocks", QUESTS: "quests",
           RECIPES: "recipes", ENCOUNTERS: "encounters", SPELLS: "spells"}
ACE_JSON = ("weenies", "landblocks", "recipes", "quests")      # read by /import-json (:109-219)
BESIDE = (TREASUREWIELD, ES, CLOTHING)                          # no ACE folder: beside `sql`
IGNORED = "doublecheck"

# the canonical folder name of each weenie kind (`core.projects.KINDS`) inside Weenies
WEENIE_FOLDERS = {P.CREATURES: "Creatures", P.NPCS: "NPCs", P.ITEMS: "Items",
                  P.GENERATORS: "Generators", P.CONTROLS: "Building blocks", P.LEVERS: "Levers",
                  P.GRAPHICS: "Graphics", P.PLACEHOLDERS: "Placeholders", P.OTHER: "Other"}

# every spelling accepted for a folder that is already there, case ignored
ALIASES = {
    WEENIES: ("weenies", "weenie"),
    EVENTS: ("events", "event"),
    LANDBLOCKS: ("landblocks", "landblock"),
    QUESTS: ("quests", "quest"),
    RECIPES: ("recipes", "recipe"),
    TREASUREWIELD: ("treasurewield", "treasure wield", "treasurewielded", "treasure wielded"),
    ES: ("es", "emotescript", "emotescripts", "emote scripts"),
    CLOTHING: ("clothing mods", "clothing mod", "clothingmods", "clothingmod"),
    "Creatures": ("creatures", "creature"),
    "NPCs": ("npcs", "npc"),
    "Items": ("items", "item"),
    "Generators": ("generators", "generator"),
    # a new project's folder is "Building blocks"; one already named Controllers is kept and used
    "Building blocks": ("building blocks", "building block", "buildingblocks", "controllers", "controller",
                        "coordinators", "coordinator"),
    "Levers": ("levers", "lever", "switches", "switch"),
    "Graphics": ("graphics", "graphic"),
    "Placeholders": ("placeholders", "placeholder"),
    "Other": ("other", "others"),
    ENCOUNTERS: ("encounters", "encounter"),
    SPELLS: ("spells", "spell"),
    SQL: ("sql",),
    JSON: ("json",),
}
_KIND_NAMES = frozenset(a for names in ALIASES.values() for a in names)


def _is(name, folder_name):
    return os.path.basename(os.path.normpath(name)).casefold() in ALIASES[folder_name]


def _child(parent, folder_name):
    """An existing folder inside `parent` spelt as one of `folder_name`'s aliases
    (the first in the listing's sorted order), or None."""
    try:
        names = sorted(os.listdir(parent))
    except OSError:
        return None
    for n in names:
        if n.casefold() in ALIASES[folder_name] and os.path.isdir(os.path.join(parent, n)):
            return os.path.join(parent, n)
    return None


def root_of(project):
    """The project's root (module docstring), or None for a project with no folder."""
    folders = [f for f in project.folders
               if os.path.basename(os.path.normpath(f)).casefold() != IGNORED]
    if not folders:
        return None
    plain = [f for f in folders if os.path.basename(os.path.normpath(f)).casefold() not in _KIND_NAMES]
    return (plain or folders)[0]


def _step(project, parent, folder_name):
    """One level: an assigned folder of this name, else one inside `parent`, else
    the canonical name inside `parent` (not made here)."""
    assigned = [f for f in project.folders if _is(f, folder_name)]
    if assigned:
        return assigned[0]
    found = _child(parent, folder_name) if parent else None
    return found or os.path.join(parent, folder_name)


def ace_root(project):
    """The root of a project laid out as ACE lays out a content folder, or None: the
    first assigned folder (not `doublecheck`) that holds a `sql` folder, or the
    folder above the `sql` or `json` folder an assigned folder lies in."""
    for f in project.folders:
        path = os.path.normpath(os.path.abspath(f))
        if os.path.basename(path).casefold() == IGNORED:
            continue
        if _child(path, SQL):
            return path
        at = path
        while True:
            parent = os.path.dirname(at)
            if parent == at:
                break
            if os.path.basename(at).casefold() in (SQL, JSON):
                return parent
            at = parent
    return None


def layout_of(project):
    """ACE_LAYOUT when the project is laid out as ACE lays out a content folder
    (`ace_root` finds its root), else OLD_LAYOUT. The one place that decides."""
    return ACE_LAYOUT if ace_root(project) is not None else OLD_LAYOUT


def ace_tree(root):
    """Every folder a new project in the content folder is given, in the order made:
    sql's (the weenie kinds inside sql/weenies), json's, then those beside them."""
    weenies = os.path.join(root, SQL, ACE_SQL[WEENIES])
    out = [weenies] + [os.path.join(weenies, name) for name in WEENIE_FOLDERS.values()]
    out += [os.path.join(root, SQL, ACE_SQL[k]) for k in (LANDBLOCKS, RECIPES, QUESTS, EVENTS,
                                                         ENCOUNTERS, SPELLS)]
    out += [os.path.join(root, JSON, name) for name in ACE_JSON]
    out += [os.path.join(root, name) for name in BESIDE]
    return out


def make_ace_tree(root):
    """Make `ace_tree(root)`, the root too; returns every folder that was not there,
    the ones made on the way (such as `sql`) counted as well, so the count agrees
    with the one the New project question gives before anything is made."""
    made = []
    for path in [root] + ace_tree(root):
        missing, here = [], os.path.normpath(path)
        while not os.path.isdir(here) and here not in made and here not in missing:
            missing.append(here)
            up = os.path.dirname(here)
            if up == here:
                break
            here = up
        if missing:
            os.makedirs(path, exist_ok=True)
            made.extend(reversed(missing))
    return made


def _ace_folder_for(root, kind, weenie_kind):
    """Where a new file of `kind` goes in a project laid out as ACE lays it out."""
    if kind in ACE_SQL:
        base = _child(root, SQL) or os.path.join(root, SQL)
        where = _child(base, kind) or os.path.join(base, ACE_SQL[kind])
        if kind == WEENIES and weenie_kind:
            sub = WEENIE_FOLDERS.get(P.kind_name(weenie_kind), "Other")
            where = _child(where, sub) or os.path.join(where, sub)
        return where
    return _child(root, kind) or os.path.join(root, kind)


def folder_for(project, kind, weenie_kind=None, make=False):
    """The folder a new file of `kind` (one of FILE_KINDS) goes into for `project`
    (a `core.projects.Project`); for WEENIES with a `weenie_kind` (one of
    `core.projects.KINDS`) the kind's folder inside it. None when the project has
    no folder. `make=True` makes it (and any folder above it) now."""
    if kind not in FILE_KINDS:
        raise ValueError(f"not a kind of project file: {kind!r}")
    ace = ace_root(project)
    if ace is not None:
        where = _ace_folder_for(ace, kind, weenie_kind)
        if make:
            make_folder(where)
        return where
    root = root_of(project)
    if root is None:
        return None
    where = _step(project, root, kind)
    if kind == WEENIES and weenie_kind:
        sub = WEENIE_FOLDERS.get(P.kind_name(weenie_kind), "Other")
        beside = None if os.path.isdir(where) else _child(root, sub)
        # his: a project with no weenie folder but the kind's folder straight under
        # its root ("Generators") keeps using that folder
        where = beside or _step(project, where, sub)
    if make:
        make_folder(where)
    return where


# the Template word (PropertyString 5) each kind is read from (`core.projects.BY_LABEL`, his
# words); the kinds without one (Creatures, Items, Other) are told from properties alone
LABEL_OF = {P.GRAPHICS: "Graphic", P.CONTROLS: "Controller", P.LEVERS: "Lever", P.NPCS: "NPC",
            P.PLACEHOLDERS: "Placeholder", P.GENERATORS: "Generator"}


def label_ticked(kind, label_now):
    """Whether "write the Template label" starts ticked for a weenie saved as `kind`
    whose Template is `label_now` ("" for none): only for Graphics, which cannot be
    told from properties (his), and never over another Template already there."""
    if kind not in LABEL_OF:
        return False
    if label_now and label_now.strip().casefold() != LABEL_OF[kind].casefold():
        return False
    return kind == P.GRAPHICS


def kind_of_sql(sql, wtype):
    """The kind (`core.projects.KINDS`) of a weenie from its SQL as the toolkit
    writes it, told as the folder index tells a file (`core.weenie.index.facts_of`,
    `core.projects.weenie_kind`): his Template label first, then its properties."""
    return P.weenie_kind(wtype, facts_of(sql.encode("utf-8"), wtype))


def kind_of_sql_why(sql, wtype):
    """(kind, reason) - `kind_of_sql`'s kind with the plain reason for it
    (`core.projects.weenie_kind_why`), for the Kind question to say."""
    return P.weenie_kind_why(wtype, facts_of(sql.encode("utf-8"), wtype))


def make_folder(path):
    """Make a folder `folder_for` gave, at the moment a file is written into it."""
    os.makedirs(path, exist_ok=True)
    return path


def make_for_dialog(path):
    """Make a folder `folder_for` gave so a save dialog can open in it: the folders
    made, deepest last, for `unmake` when nothing is saved there after all."""
    made, at = [], os.path.normpath(path)
    while at and not os.path.isdir(at):
        made.append(at)
        parent = os.path.dirname(at)
        if parent == at:
            break
        at = parent
    made.reverse()
    os.makedirs(path, exist_ok=True)
    return made


def unmake(made):
    """Take away again, deepest first, the folders `make_for_dialog` made that are
    still empty: a save backed out of leaves no trace."""
    for at in reversed(made or ()):
        try:
            os.rmdir(at)              # only ever an empty folder
        except OSError:
            break


def for_current(projects, kind, weenie_kind=None, make=False):
    """`folder_for` of the projects service's current project: (project name,
    folder), or (None, None) with no current project or one with no folder."""
    if projects is None:
        return None, None
    project = projects.current_project()
    if project is None:
        return None, None
    return project.name, folder_for(project, kind, weenie_kind, make)
