"""Where a new file of a project goes: the folder for its kind under the project's root.

The author's layout: under a project's root, one
folder a kind of file -

    Weenies  events  landblocks  quests  recipes  treasurewield  treasuredeath  ES  clothing mods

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
    <root>/treasurewield  treasuredeath  ES  clothing mods      (what ACE has no folder for)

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
import shutil

from . import projects as P
from .weenie.index import facts_of

WEENIES, EVENTS, LANDBLOCKS, QUESTS, RECIPES, TREASUREWIELD, ES, CLOTHING = (
    "Weenies", "events", "landblocks", "quests", "recipes", "treasurewield", "ES", "clothing mods")
TREASUREDEATH = "treasuredeath"                                 # death rows, beside treasurewield
ENCOUNTERS, SPELLS = "encounters", "spells"
FILE_KINDS = (WEENIES, EVENTS, LANDBLOCKS, QUESTS, RECIPES, TREASUREWIELD, TREASUREDEATH, ES, CLOTHING,
              ENCOUNTERS, SPELLS)
OLD_LAYOUT, ACE_LAYOUT = "kinds", "ace"
SQL, JSON = "sql", "json"
# ACE's own folder for a kind, inside `sql` (DeveloperContentCommands.cs:283-480)
ACE_SQL = {WEENIES: "weenies", EVENTS: "events", LANDBLOCKS: "landblocks", QUESTS: "quests",
           RECIPES: "recipes", ENCOUNTERS: "encounters", SPELLS: "spells"}
ACE_JSON = ("weenies", "landblocks", "recipes", "quests")      # read by /import-json (:109-219)
BESIDE = (TREASUREWIELD, TREASUREDEATH, ES, CLOTHING)                        # no ACE folder: beside `sql`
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
    TREASUREDEATH: ("treasuredeath", "treasure death"),
    ES: ("es", "emotescripts", "emote scripts"),   # not "emotescript": that is the weenies' copies' folder (`core/emotefiles.py` FOLDER; his "a", Dec 2)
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


# ---- moving a project into the content folder, laid out as ACE lays it out ------------------

class MovePlan:
    """What "Move into the content folder…" would do for one project, worked out
    before anything moves (`move_plan`). `refused` is a sentence when it cannot be
    done, `done` True when there is nothing to do; else `target` is the project's new
    folder, `moves` [(from, to)] every file that moves (a file already in its place is
    in `stays`), `olds` the assigned folders that give way to `target`, and `dirs`
    every folder under them, deepest first: those left empty go to the bin after."""

    def __init__(self):
        self.refused, self.done = "", False
        self.target, self.moves, self.stays, self.olds, self.dirs = "", [], [], [], []


def _kind_of_folder(name):
    """The FILE_KINDS entry, or a weenie kind's canonical folder name (`Creatures`...),
    or SQL / JSON / IGNORED, that a folder name is (any case, `ALIASES`); else None."""
    low = name.casefold()
    if low == IGNORED:
        return IGNORED
    for key in (SQL, JSON) + FILE_KINDS + tuple(WEENIE_FOLDERS.values()):
        if low in ALIASES.get(key, ()):
            return key
    return None


def ace_place(parts, sql_file):
    """Where a file at `parts` (its path's names under the project's folder; its
    last name the file's) goes in ACE's layout, as names under the new
    folder. `sql` and `json` stay as they are; `Weenies\\X` goes to `sql\\weenies\\X`;
    `events`, `landblocks`, `quests`, `recipes`, `encounters`, `spells` to `sql\\<kind>`;
    `treasurewield`, `treasuredeath`, `ES`, `clothing mods` beside `sql`; a weenie kind's folder straight
    under the root (`Creatures`) to `sql\\weenies\\Creatures`; `doublecheck` stays.
    Anything else that is a `.sql` file - loose, or in a folder of no kind - goes into
    `sql\\weenies` keeping its sub-folders; any other
    file stays where it was. Names are kept as they are; only the folders above change."""
    parts = list(parts)
    if not parts:
        return []
    kind = _kind_of_folder(parts[0]) if len(parts) > 1 else None      # a file is never a kind's folder
    rest = parts[1:]
    if kind in (SQL, JSON):
        return [kind] + rest
    if kind == IGNORED:
        return parts
    if kind == WEENIES:
        return [SQL, ACE_SQL[WEENIES]] + rest
    if kind in ACE_SQL:
        return [SQL, ACE_SQL[kind]] + rest
    if kind in BESIDE:
        return [kind] + rest
    if kind in WEENIE_FOLDERS.values():
        return [SQL, ACE_SQL[WEENIES], parts[0]] + rest
    return [SQL, ACE_SQL[WEENIES]] + parts if sql_file else parts


def _parts_of(folder, root, path):
    """`path`'s names under the project: under `root` when the assigned `folder` is
    the root, else under the folder's own name (an assigned `...\\Creatures` gives
    `Creatures\\file.sql`)."""
    rel = os.path.relpath(path, folder)
    parts = [] if rel == os.curdir else rel.split(os.sep)
    same = os.path.normcase(os.path.normpath(folder)) == os.path.normcase(os.path.normpath(root))
    return parts if same else [os.path.basename(os.path.normpath(folder))] + parts


def _key(path):
    return os.path.normcase(os.path.normpath(os.path.abspath(path)))


def move_plan(project, content, registry=None):
    """The `MovePlan` for moving `project` into `content` (the server content folder),
    laid out as ACE lays out a content folder: its folder becomes
    `<content>\\<its root folder's name>` (the folder it is in already, when it is
    there). Reads the folders; changes nothing. Refused: no content folder, no folder
    assigned, a root that is the content folder or its own `sql`/`json`, a target
    folder that is there already and is not the project's own, or two files bound
    for one place or for a file that is there already. With `registry`, a target
    another project holds is refused too."""
    plan = MovePlan()
    if not content or not os.path.isdir(content):
        plan.refused = f"Set the server content folder first (Folders ▸ Server content folder)."
        return plan
    content = os.path.normpath(os.path.abspath(content))
    folders = [os.path.normpath(os.path.abspath(f)) for f in project.folders     # his doublecheck stays
               if _kind_of_folder(os.path.basename(os.path.normpath(f))) != IGNORED]
    if not folders:
        plan.refused = f"\"{project.name}\" has no folder to move."
        return plan
    root = os.path.normpath(os.path.abspath(root_of(project)))
    if _key(root) == _key(content) or os.path.basename(root).casefold() in (SQL, JSON):
        plan.refused = (f"{root} is the content folder, or its own sql or json folder: there is "
                        "no project folder to move. Assign the project's own folder first.")
        return plan
    target = os.path.join(content, os.path.basename(root))
    plan.target, plan.olds = target, list(folders)
    there = [f for f in folders if os.path.isdir(f)]
    if (ace_root(project) is not None and _key(ace_root(project)) == _key(target)
            and all(_key(f) == _key(target) or _key(f).startswith(_key(target) + os.sep) for f in folders)):
        plan.done = True
        return plan
    own = {_key(f) for f in folders}
    if os.path.lexists(target) and _key(target) not in own:
        try:
            empty = os.path.isdir(target) and not os.listdir(target)
        except OSError:
            empty = False
        if not empty:
            plan.refused = (f"{target} is there already and is not this project's folder. Rename or "
                            "move it, then try again.")
            return plan
    if registry is not None:
        holder, _f = registry.project_of(target)
        if holder is not None and holder is not project and holder.name != project.name:
            plan.refused = f"{target} is part of the project \"{holder.name}\" already."
            return plan
    seen, clash = set(), []
    for folder in there:
        for at, dirs, files in os.walk(folder):
            dirs.sort()
            plan.dirs.append(at)
            for name in sorted(files):
                src = os.path.join(at, name)
                dst = os.path.join(target, *ace_place(_parts_of(folder, root, src),
                                                      name.casefold().endswith(".sql")))
                if _key(dst) == _key(src):
                    plan.stays.append(src)
                    continue
                if _key(dst) in seen or os.path.lexists(dst):
                    clash.append(dst)
                seen.add(_key(dst))
                plan.moves.append((src, dst))
    if clash:
        plan.refused = ("Two files would end up in one place, or on a file that is there already: "
                        + ", ".join(clash[:5]) + (f" and {len(clash) - 5} more" if len(clash) > 5 else "")
                        + ". Nothing was moved.")
        plan.moves = []
        return plan
    plan.dirs.sort(key=lambda d: d.count(os.sep), reverse=True)
    return plan


def mapped(plan, project, root=None):
    """{key of an old path: its new path} for every file `plan` moves and every folder
    under the old folders (a folder goes where its `.sql` files go): what reference
    marks follow (`core.projects.Registry.moved_into`)."""
    out = {_key(s): d for s, d in plan.moves}
    root = os.path.normpath(os.path.abspath(root or root_of(project)))
    for folder in plan.olds:
        for at in [folder] + [d for d in plan.dirs if _key(d).startswith(_key(folder) + os.sep)]:
            parts = _parts_of(folder, root, at)
            # a folder goes where a .sql file in it goes, less the file's name
            out.setdefault(_key(at), os.path.join(plan.target, *ace_place(parts + ["x.sql"], True)[:-1]))
    return out


def carry_out(plan):
    """Make the ACE tree at `plan.target` and move every file of the plan, one at a
    time. Returns (the moves done, a sentence for the first that failed, or "").
    Stops at the first failure: what moved stays moved and is said."""
    done = []
    try:
        make_ace_tree(plan.target)
    except OSError as err:
        return done, f"{plan.target} could not be made: {err.strerror or err}."
    for src, dst in plan.moves:
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.lexists(dst):
                raise OSError(f"{dst} is there already")
            shutil.move(src, dst)
        except OSError as err:
            return done, f"{src} could not be moved to {dst}: {getattr(err, 'strerror', None) or err}."
        done.append((src, dst))
    return done, ""


def left_empty(plan):
    """The folders under the old folders that hold nothing now but folders also listed
    here, and are not the new folder or part of its ACE tree, deepest first:
    for the bin, a folder after those inside it."""
    keep = {_key(plan.target)} | {_key(f) for f in ace_tree(plan.target)}
    keep |= {_key(os.path.join(plan.target, SQL)), _key(os.path.join(plan.target, JSON))}
    out, empty = [], set()
    for d in plan.dirs:
        k = _key(d)
        if k in keep:
            continue
        try:
            if os.path.isdir(d) and all(_key(os.path.join(d, n)) in empty for n in os.listdir(d)):
                empty.add(k)
                out.append(d)
        except OSError:
            continue
    return out


def emptied(plan):
    """The folders `left_empty` will find once every file of `plan` has moved, worked
    out before anything moves: what the question says goes to the bin."""
    keep = {_key(plan.target)} | {_key(f) for f in ace_tree(plan.target)}
    keep |= {_key(os.path.join(plan.target, SQL)), _key(os.path.join(plan.target, JSON))}
    leaving = {_key(s) for s, _d in plan.moves}
    out, empty = [], set()
    for d in plan.dirs:
        k = _key(d)
        if k in keep:
            continue
        try:
            names = os.listdir(d)
        except OSError:
            continue
        if all(_key(os.path.join(d, n)) in leaving | empty for n in names):
            empty.add(k)
            out.append(d)
    return out


def listing(plan, root):
    """What "Move into the content folder…" shows before anything moves: every file that moves and where
    to, every file that stays, every folder that goes to the bin once empty, and the
    project's folder after. A file is named under the project's folder (`root`) when it
    is in it, else in full, and its new place under the new folder."""
    def under(path, base):
        rel = os.path.relpath(path, base)
        return path if rel == os.pardir or rel.startswith(os.pardir + os.sep) else rel
    lines = [f"From {root}", f"To {plan.target}", "", f"Moves ({len(plan.moves)}):"]
    lines += [f"  {under(s, root)}  \u2192  {under(d, plan.target)}" for s, d in plan.moves] or ["  (none)"]
    if plan.stays:
        lines += ["", f"Stays where it is ({len(plan.stays)}):"] + [f"  {under(s, root)}" for s in plan.stays]
    gone = emptied(plan)
    if gone:
        lines += ["", f"Goes to the bin once empty ({len(gone)}):"] + [f"  {under(d, root)}" for d in gone]
    lines += ["", f"The project's folder becomes {plan.target}."]
    return "\n".join(lines)
