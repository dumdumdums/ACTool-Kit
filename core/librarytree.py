"""What the Library pane lists (step 13 of the window's rebuild, piece 1; his "go", Dec 4). No Qt.

The Library is the left pane's second content, shown by the icon bar's Library button: read-only
things to look at and copy from. Its tree (`core/librarypane.py` draws it with the Explorer's own
widget, `core/explorer.py`) is, in this order:

- **Base ACE**, a shelf holding nine folders: Weenies (by the folder ACE-World files each weenie
  under, which is its weenie type: Creature, Generic, House…; the class name after each name), PCAP only (the
  weenies in PCAP data alone), Recipes (found by an item they use or make, by a weenie id, and by skill),
  Landblocks (by id or dungeon name, `core/landblock/landblocklist.py`), Quests, Events, Treasure
  tables (Wielded tables and Death rows: the base library holds both, 300 and 275), and Outdoor spawns
  and Spells (piece 2), which list nothing until something is typed in the filter (`SEARCHED`).
- **Other projects** (piece 3): a shelf holding every project but the current one, each a group whose
  folders are the kinds of file the Explorer lists (`FILE_KINDS`), read only when the group is opened;
  Scripted fights (`fight_rows`) and EmoteScript files among them. The kinds
  whose tab has no read-only view (`LATER_KINDS`: Landblocks, Clothing mods, Quests) are a greyed line
  each, saying so (a row with no path: `core/explorer.py` draws it greyed, its folder too).
- **Other folders** (piece 4): a shelf holding the Folders menu's Weenie folder and Extra weenie folders,
  which belong to no project, each read when opened; and Folders opened: the
  folders a Scripted fight tab's File ▸ Open folder… read, kept in one setting (`OPENED_KEY`,
  `remember_opened`), each folder's top generators listed under its name (`opened_rows`).
- **Templates** (piece 5): a shelf holding the templates folder's kinds (`TEMPLATE_GROUPS`), each read when
  opened; Treasure tables in two folders, Wielded tables and Death rows, as Base ACE's; Clothing mods,
  Encounter templates and Quest templates, which open where their panels open
  them today: the Appearance editor, a new Scripted fight tab from that saved encounter, a new Quest tab
  from that quest template.
- **Icons**: a row, the Icon Editor's tab of its own.
- **Models**: the Setups the shipped model names know (`core/dat/modellib.py`), by id.

**Outdoor spawns and Spells are filtered, not scrolled** (piece 2): 35,634 landblocks' spawns and 6,266
spells are too many to list in the tree, so each folder's line reads "0 of 35,634 · type a landblock to
list"; their rows are read with the rest (`searched_rows`, keys and names only) and found by the filter's
list (`core/explorer.py`), by the same rule as every other folder's.

Each item's path is "<kind>:<key>" (`item_path`, `split`): the base library's kind
("weenies", "recipes", "quests", "events", "wielded treasure", "death treasure") or MODEL, and the
entry's key. That one string is what the pane hands over (`core.handoff.send_open_library`) and what
the shell opens (`shell/frameleft.py`, `library_sent`), so there is one way in for every kind.

**A file's item** (pieces 3 to 5): "file:<kind>|<path>" (`file_path`, `split_file`), the kind one of
`FILE_KINDS`' and the path the file's own; whose it is, said on its tab's banner, is worked out from the
path (`whose`): the templates folder, a project, or a folder of the Folders menu.

**Where the work happens** (decided before writing it, `CLAUDE.md`, Traps): nothing is read while
the window starts, nor until the Library is first shown. Then `read_all` reads every row - one
query a kind and one for the weenies' paths, the treasure tables' words and the model names - on a
thread of the pane's (about half a second in all, container), and the tree is made on screen from
the rows in hand, as the Explorer makes its own.
"""
from core import baselib

SHELF = "Base ACE"
WEENIES, RECIPES, QUESTS, EVENTS, TREASURE = "Weenies", "Recipes", "Quests", "Events", "Treasure tables"
PCAP_ONLY, LANDBLOCKS = "PCAP only", "Landblocks"
BASE_PARTS = (WEENIES, PCAP_ONLY, RECIPES, LANDBLOCKS, QUESTS, EVENTS, TREASURE)
RECIPE_FINDER = "\0recipe finder"        # read_all's key for what finds a recipe by an item it uses (not a folder)
OTHER_PROJECTS, OTHER_FOLDERS, TEMPLATES = "Other projects", "Other folders", "Templates"
ICONS, MODELS = "Icons", "Models"
SPAWNS, SPELLS = "Outdoor spawns", "Spells"
# a folder listed only from the filter: title -> (the base library's kind, the line's words while nothing is typed)
SEARCHED = {SPAWNS: ("encounters", "type a landblock to list"),
            SPELLS: ("spells", "type a name or an id to list")}
SEARCHED_LINE = "{title} ({n:,} of {total:,} · {hint})"
WIELDED_FOLDER, DEATH_FOLDER = "Wielded tables", "Death rows"
OTHER_TYPE = "Other"                     # a weenie filed under no weenie type's folder
MODEL = "model"                          # the kind of a Models item
ICON_KIND = "icons"                      # the Icons row, handed over as "icons:"
# the base library's kind of each Base ACE folder's items
KIND = {WEENIES: "weenies", RECIPES: "recipes", QUESTS: "quests", EVENTS: "events"}
PCAP_KIND = "pcap weenies"               # the base library's kind of the weenies in PCAP data alone
LANDBLOCK_KIND = "landblocks"            # a Landblocks item: "landblocks:<id>", the id a number
WIELDED, DEATH = "wielded treasure", "death treasure"

FILE = "file"                            # a file's item: "file:<kind>|<path>"
FILE_WEENIES = "weenies"                 # the kinds a file's item names (the base library's words where it has them)
FILE_RECIPES, FILE_QUESTS, FILE_EVENTS = "recipes", "quests", "events"
FILE_SPAWNS, FILE_SPELLS = "encounters", "spells"
FILE_ES, FILE_FIGHTS = "es", "fights"    # an EmoteScript file; a top generator (its tree read with its folders)
FILE_CLOTHING = "clothing"               # a clothing mod's look (the templates folder's)
FILE_ENCOUNTER_T, FILE_QUEST_T = "encounter template", "quest template"
FIGHTS, ES_FILES = "Scripted fights", "EmoteScript files"
# every kind of file a project's group lists, in order: (folder title, kind, `core.projectfolders` kind)
FILE_KINDS = ((WEENIES, FILE_WEENIES, "Weenies"), (RECIPES, FILE_RECIPES, "recipes"),
              ("Quest rows", FILE_QUESTS, "quests"), (EVENTS, FILE_EVENTS, "events"),
              (TREASURE, WIELDED, "treasurewield"), (TREASURE, DEATH, "treasuredeath"),
              (SPAWNS, FILE_SPAWNS, "encounters"), (SPELLS, FILE_SPELLS, "spells"),
              (ES_FILES, FILE_ES, "ES"), (FIGHTS, FILE_FIGHTS, ""))
# a project's kinds not listed: their tab has no read-only view to open another project's file in
LATER_KINDS = (("Landblocks", "Another project's landblocks are not listed: the Landblock editor has no "
                "read-only view to open one in yet"),
               ("Clothing mods", "Another project's clothing mods are not listed: the Appearance editor has no "
                "read-only view to open one in yet"),
               ("Quests", "Another project's quests are not listed: a Quest tab has no read-only view to open "
                "one in yet"))
CLOTHING_T, ENCOUNTER_T, QUEST_T = "Clothing mods", "Encounter templates", "Quest templates"
# the templates folder's groups: (group title, its kinds)
TEMPLATE_GROUPS = ((WEENIES, (FILE_WEENIES,)), (RECIPES, (FILE_RECIPES,)), ("Quest rows", (FILE_QUESTS,)),
                   (EVENTS, (FILE_EVENTS,)), (TREASURE, (WIELDED, DEATH)), (CLOTHING_T, (FILE_CLOTHING,)),
                   (ENCOUNTER_T, (FILE_ENCOUNTER_T,)), (QUEST_T, (FILE_QUEST_T,)))
WEENIE_FOLDER, EXTRA_FOLDERS = "Weenie folder", "Extra weenie folders"
OPENED_FOLDERS = "Folders opened"
OPENED_KEY = "library.folders opened"   # settings: the folders a Scripted fight tab's Open folder… read, newest first
OPENED_MAX = 20                          # the most kept
NO_OPENED = "No folder opened yet: a Scripted fight tab's File ▸ Open folder… adds the folders it reads here"
UNREAD = "Opens and is read when unfolded"
READING_FILES = "Reading…"
NO_FILES = "Nothing here"
NO_OTHERS = "No other projects"
NO_OTHERS_NOTE = "Every project but the current one is listed here, and there is no other"
NOT_SET = "Not set: Folders ▸ Other folders (optional) ▸ {title} sets it"
WHOSE_TEMPLATES = "Templates"
WHOSE_PROJECT = "project {name}"
WHOSE_FOLDER = "the folder {name}"
READING = "Reading Base ACE…"
NO_NAMES = "No model names: the shipped model names could not be read ({why})"


def item_path(kind, key):
    """The one string an item is handed over as: "<kind>:<key>"."""
    return f"{kind}:{key}"


def file_path(kind, path):
    """A file's item: "file:<kind>|<path>"."""
    return f"{FILE}:{kind}|{path}"


def split_file(key):
    """(kind, path) of a file item's key (what `split` gives after "file:"); ("", "") when it is not one."""
    kind, sep, path = str(key or "").partition("|")
    return (kind, path) if sep and path else ("", "")


def whose(projects, path):
    """Who a file belongs to, in a banner's words ("Read-only: from …"): Templates, a project, or the
    folder it is in (`core.templateproject.inside`, `Projects.project_of`)."""
    from core import templateproject
    if templateproject.inside(path):
        return WHOSE_TEMPLATES
    p = projects.project_of(path)[0] if projects is not None and hasattr(projects, "project_of") else None
    if p is not None:
        return WHOSE_PROJECT.format(name=p.name)
    import os
    return WHOSE_FOLDER.format(name=os.path.basename(os.path.dirname(os.path.normpath(path))) or path)


def opened_folders():
    """The folders a Scripted fight tab's Open folder… read, newest first (`OPENED_KEY`)."""
    from core import settings
    got = settings.load_value(OPENED_KEY, [])
    return [str(f) for f in got if f] if isinstance(got, (list, tuple)) else []


def remember_opened(folder):
    """A Scripted fight tab's Open folder… read `folder`: kept first in the list the Library reads, once,
    at most OPENED_MAX (`core.projects.norm` to compare)."""
    import os
    from core import settings
    from core.projects import norm
    folder = os.path.normpath(folder)
    kept = [folder] + [f for f in opened_folders() if norm(f) != norm(folder)]
    settings.save_value(OPENED_KEY, kept[:OPENED_MAX])
    return kept[:OPENED_MAX]


def fight_folders(projects, path):
    """(the folders a top generator's tree is read from, whose it is): its project's folders, else the
    folder opened that holds it (the deepest), else its own folder."""
    import os
    from core.projects import norm
    p = projects.project_of(path)[0] if projects is not None and hasattr(projects, "project_of") else None
    if p is not None:
        return list(p.folders), WHOSE_PROJECT.format(name=p.name)
    key = norm(path)
    held = [f for f in opened_folders() if key.startswith(norm(f).rstrip(os.sep) + os.sep)]
    if held:
        f = max(held, key=len)
        return [f], WHOSE_FOLDER.format(name=os.path.basename(os.path.normpath(f)) or f)
    return [os.path.dirname(path)], whose(projects, path)


def split(path):
    """(kind, key) of an item's path; a key of digits is a number, "0x…" a number too."""
    kind, _sep, key = str(path or "").partition(":")
    if key.isdigit():
        return kind, int(key)
    if key[:2].lower() == "0x":
        try:
            return kind, int(key, 16)
        except ValueError:
            pass
    return kind, key


def weenie_type(repo_path):
    """The folder ACE-World files a weenie under, which is its weenie type ("Creature"): the one after
    "9 WeenieDefaults" (and its "SQL"), else OTHER_TYPE."""
    parts = str(repo_path or "").split("/")
    if "9 WeenieDefaults" not in parts:
        return OTHER_TYPE
    rest = parts[parts.index("9 WeenieDefaults") + 1:-1]
    if rest[:1] == ["SQL"]:
        rest = rest[1:]
    return rest[0] if rest else OTHER_TYPE


def class_tail(class_name):
    """A Base ACE weenie's class name as shown after its name: "(town crier)"-style, in parentheses."""
    return f"({class_name})" if class_name else ""


def weenie_rows(lib):
    """[((type,), wcid, name, path, (), class name in words)] of every Base ACE weenie."""
    where = lib.paths("weenies")
    return [((weenie_type(where.get(wcid)),), wcid, name or "", item_path("weenies", wcid), (), class_tail(cls))
            for wcid, name, cls, _n in lib.rows("weenies")]


def pcap_rows(lib):
    """[((), wcid, name, path, (), class name in words)] of the weenies in PCAP data alone, opened as any Base ACE weenie is (their path is "weenies:<wcid>", which the weenie tab
    finds in the library's PCAP kind when it is not among ACE's own); [] where the library has none."""
    if not lib.has_kind(PCAP_KIND):
        return []
    return [((), wcid, name or "", item_path(KIND[WEENIES], wcid), (), class_tail(cls))
            for wcid, name, cls, _n in lib.rows(PCAP_KIND)]


PCAP_MARK = "[PCAP]"                     # after a PCAP-only weenie's name in the Search pane (the Weenies panel's own word)


def name_rows(lib):
    """[(wcid, name, tail)] of every Base ACE weenie, ACE's own then the PCAP-only ones, for the Search pane's By name
    or WCID: the tail is the class name in parentheses, and "[PCAP]" after it
    for a PCAP-only one. The pane's thread calls it."""
    out = [(int(w), name or "", class_tail(cls)) for w, name, cls, _n in lib.rows("weenies")]
    if lib.has_kind(PCAP_KIND):
        out += [(int(w), name or "", f"{class_tail(cls)}  {PCAP_MARK}".strip()) for w, name, cls, _n in lib.rows(PCAP_KIND)]
    return out


class RecipeFinder:
    """Finds a stock recipe by what the Recipes panel's Library page found it by: the recipe's id, a weenie id, or the name of a weenie it uses (its crafting item, an
    item it is used on) or makes (a success, a failure), through `core.recipe.library.search` itself, and
    narrowed to one skill. The pane's thread makes it; the window's thread asks it (`ids`): a few
    milliseconds, nothing read."""

    def __init__(self, entries, names):
        from core.recipe import library
        self.library = library
        self.rows = [(None, None, e) for e in entries]
        self.names = library.Names(names)

    def skills(self):
        """[(skill number, how many recipes)] for the skills the recipes use, by number."""
        got = {}
        for r in self.rows:
            got[r[2].skill] = got.get(r[2].skill, 0) + 1
        return sorted(got.items())

    def ids(self, text, skill=None):
        """{recipe id} of the recipes holding `text` and of `skill` (None: any); None when neither narrows."""
        if not str(text or "").strip() and skill is None:
            return None
        return {r[2].id for r in self.library.search(self.rows, str(text or ""), skill, self.names)}


def recipe_finder(lib):
    """The finder over the base library's recipes (parsed once, kept on disk by the library's identity as the
    Recipes panel's page kept them, `core.recipe.library.read_library`) and its weenies' names, PCAP's too;
    None when the recipes cannot be read."""
    from core import settings
    from core.recipe import library
    try:
        got = library.read_library(lib, settings.cache_dir("recipe-library"))
        names = {int(w): n or "" for w, n in lib.list("weenies")}
        if lib.has_kind(PCAP_KIND):
            names.update({int(w): n or "" for w, n in lib.list(PCAP_KIND)})
        return RecipeFinder(got.entries, names)
    except Exception:      # noqa: BLE001 - the filter then narrows by number and name alone
        return None


def landblock_given(lib):
    """[(landblock, BASE_ONLY, how many rows Base ACE's file has)] of every landblock Base ACE has a file for."""
    from core.landblock.landblocklist import BASE_ONLY
    return [(int(key), BASE_ONLY, n or 0) for key, _name, _detail, n in lib.rows(LANDBLOCK_KIND)]


def plain_rows(lib, kind, numbered):
    """[((), key or "", name, path)] of one kind: recipes are numbered, quests and events are named."""
    return [((), key if numbered else "", name or str(key), item_path(kind, key)) for key, name in lib.list(kind)]


def treasure_rows(lib, words=None):
    """[((folder,), type, words, path)]: the wielded tables, then the death rows. `words` (kind, type) ->
    what the table gives, else ""."""
    words = words or {}
    out = []
    for kind, folder in ((WIELDED, WIELDED_FOLDER), (DEATH, DEATH_FOLDER)):
        out += [((folder,), t, words.get((kind, t), ""), item_path(kind, t)) for t, _n in lib.list(kind)]
    return out


def treasure_words():
    """{(kind, type): what it gives} for Base ACE's tables, as the New treasure table window words them."""
    from core.weenie import deathwords
    from core.weenie import treasuretables as tt
    out = {}
    death = deathwords.table()
    out.update(((DEATH, t), deathwords.words_of_row(death[t])) for t in death)
    lib = tt.library()
    out.update(((WIELDED, t), tt.summary(lib[t], {})) for t in lib)
    return out


def model_rows(names):
    """[((), "0x…", label, path)] of the Setups the model names know, by id."""
    out = []
    for oid in sorted(names.by):
        if oid >> 24 != 0x02:
            continue
        out.append(((), f"0x{oid:08X}", names.label(oid) or "", item_path(MODEL, f"0x{oid:08X}")))
    return out


def searched_row(kind, key, name):
    """One row of a searched folder: a landblock's spawns by its id ("0x002F"), a spell by id and name."""
    if kind == "encounters":
        return ((), f"0x{key:04X}", name or "", item_path(kind, key))
    return ((), key, name or "", item_path(kind, key))


def searched_rows(lib):
    """{title: [row]} of the searched folders, every entry (keys and names: no text is read). The pane's
    thread calls it; the filter's list looks through them."""
    return {t: [searched_row(kind, k, n) for k, n in lib.list(kind)] for t, (kind, _hint) in SEARCHED.items()}


def read_all(lib=None):
    """{part title: rows or a sentence why not}: every Base ACE folder's rows and the Models' (the
    pane's thread calls it). `lib` the base library, opened here when None."""
    out = {}
    try:
        lib = lib if lib is not None else baselib.open()
    except baselib.Missing as exc:
        out.update((t, str(exc)) for t in BASE_PARTS + tuple(SEARCHED))
        lib = None
    if lib is not None:
        out[WEENIES] = weenie_rows(lib)
        out[PCAP_ONLY] = pcap_rows(lib)
        out[RECIPES] = plain_rows(lib, KIND[RECIPES], True)
        out[RECIPE_FINDER] = recipe_finder(lib)
        out[LANDBLOCKS] = landblock_given(lib)
        out[QUESTS] = plain_rows(lib, KIND[QUESTS], False)
        out[EVENTS] = plain_rows(lib, KIND[EVENTS], False)
        try:
            words = treasure_words()
        except Exception:      # noqa: BLE001 - the types alone, without what each gives
            words = {}
        out[TREASURE] = treasure_rows(lib, words)
        out.update(searched_rows(lib))             # a searched folder: listed by the filter alone
    try:
        from core.dat import modellib
        out[MODELS] = model_rows(modellib.load())
    except Exception as exc:   # noqa: BLE001 - said in the folder's note
        out[MODELS] = NO_NAMES.format(why=f"{type(exc).__name__}: {exc}")
    return out


# ---- the files of a project, the templates folder or a weenie folder (pieces 3 to 5) ----------------------
def _lead_off(parts):
    """The folders under a group's own Weenies: a leading Weenies, or sql/weenies, left out."""
    low = [p.casefold() for p in parts]
    if len(low) >= 2 and low[0] == "sql" and low[1] == "weenies":
        return tuple(parts[2:])
    if low and low[0] == "weenies":
        return tuple(parts[1:])
    return tuple(parts)


def _scan(folder, projects, stop):
    """A folder's weenie scan: the project scans' own when they hold it, else read now through their
    on-disk cache (`Projects.read_folder`, `scan_folder`). The pane's thread calls it."""
    from core import projects as pj
    if projects is not None:
        got = getattr(projects, "scans", {}).get(pj.norm(folder))
        if got is not None:
            return got
        reader = getattr(projects, "read_folder", None)
        if reader is not None:
            return reader(folder, should_stop=stop, join=True)
    return pj.scan_folder(folder, getattr(projects, "cache_root", None), should_stop=stop)


def weenie_file_rows(folders, projects=None, lead=(WEENIES,), stop=lambda: False, own_names=False):
    """[(lead + folders, wcid, name, file item)] of every weenie under `folders`, each file once (the
    deeper folder first); `own_names` puts each folder's own name before its rows (Extra weenie folders)."""
    import os
    from core import projects as pj
    seen, out = set(), []
    for folder in sorted(folders, key=lambda f: len(pj.norm(f)), reverse=True):
        if stop() or not os.path.isdir(folder):
            continue
        scan = _scan(folder, projects, stop)
        base = os.path.normpath(folder)
        own = (os.path.basename(base),) if own_names else ()
        for f in scan.weenies:
            k = pj.norm(f.path)
            if k in seen:
                continue
            seen.add(k)
            rel = os.path.relpath(os.path.dirname(os.path.normpath(f.path)), base)
            parts = [x for x in rel.replace("\\", "/").split("/") if x and x != "."]
            out.append((tuple(lead) + own + _lead_off(parts), f.wcid, f.name or f.class_name or "",
                        file_path(FILE_WEENIES, os.path.normpath(f.path))))
    return out


def fight_rows(folders, stop=lambda: False, lead=()):
    """[(lead, wcid, name, file item)] of the top generators of the spawn trees read from `folders`, as
    Explorer ▸ Scripted fights lists them (`core.scriptedfights.fights_of`, the Encounters panel's on-disk
    cache), without the lines under each. The pane's thread calls it."""
    from core import settings
    from core.encounter import model as em
    from core.scriptedfights import fights_of
    folders = [f for f in folders if f]
    if not folders:
        return []
    enc = em.read_folder(folders, should_stop=stop, cache_root=settings.cache_dir("encounters"))
    return [(tuple(lead) + tuple(r[0]), r[1], r[2], file_path(FILE_FIGHTS, r[3])) for r in fights_of(enc)]


def opened_rows(stop=lambda: False):
    """[row] of Folders opened: each folder kept (`opened_folders`) under its own name, its top generators
    in it; a sentence when no folder is kept. The pane's thread calls it."""
    import os
    out = []
    folders = [f for f in opened_folders() if os.path.isdir(f)]
    if not folders:
        return NO_OPENED
    for f in folders:
        if stop():
            break
        out += fight_rows([f], stop, lead=(os.path.basename(os.path.normpath(f)) or f,))
    return out


def _listing(kind, folder):
    """[(folders, key, name, path)] of one kind's files in `folder`, by that kind's own Explorer listing."""
    if kind == FILE_ES:
        from core import esfiles
        return esfiles.listing(folder)[0]
    if kind == FILE_CLOTHING:
        from core import clothingfolder
        return clothingfolder.listing(folder)[0]
    if kind == FILE_RECIPES:
        from core.recipe import reciperows
        return reciperows.listing(folder)[0]
    if kind in (WIELDED, DEATH):
        from core import treasurerows
        return treasurerows.listing(folder)[0]
    if kind in (FILE_SPAWNS, FILE_SPELLS):
        from core.server import serverfolders
        return serverfolders.listing(folder)[0]
    from core import questrows
    return questrows.listing(folder)[0]


def kind_rows(project, kind, projects=None, stop=lambda: False, kind_folder_only=False):
    """[row] of one kind of a project's files (`FILE_KINDS`), under that kind's folders. A project's
    weenies are every weenie in its folders, as the Explorer lists them; `kind_folder_only` (the templates
    folder) only those in its Weenies folder."""
    import os
    from core import projectfolders as PF
    if kind == FILE_CLOTHING:            # the templates folder's alone: no project's group lists them
        title, pf = CLOTHING_T, PF.CLOTHING
    else:
        title, pf = next((t, f) for t, k, f in FILE_KINDS if k == kind)
    if kind == FILE_FIGHTS:
        return fight_rows(list(project.folders), stop, lead=(title,))
    if kind == FILE_WEENIES:
        if kind_folder_only:
            where = PF.folder_for(project, PF.WEENIES)
            return weenie_file_rows([where] if where else [], projects, stop=stop)
        return weenie_file_rows(list(project.folders), projects, stop=stop)
    try:
        folder = PF.folder_for(project, pf)
    except Exception:   # noqa: BLE001 - a project it cannot place has none
        folder = None
    if not folder or not os.path.isdir(folder):
        return []
    lead = (title, WIELDED_FOLDER if kind == WIELDED else DEATH_FOLDER) if title == TREASURE else (title,)
    return [(lead + tuple(parts), key, name, file_path(kind, path)) for parts, key, name, path in _listing(kind, folder)]


def _templates():
    from core import templateproject
    return templateproject.library()


def project_rows(project, projects=None, stop=lambda: False):
    """[row] of every kind of a project's files, each under its kind's folder (`FILE_KINDS`). The pane's
    thread calls it, when the project's group is opened."""
    out = []
    for _title, kind, _pf in FILE_KINDS:
        if stop():
            break
        out += kind_rows(project, kind, projects, stop)
    return out + [((title,), "", why, "") for title, why in LATER_KINDS]


def template_rows(kinds, projects=None, stop=lambda: False):
    """[row] of the templates folder's files of `kinds`, each group's folders under it (the group's own
    title left off)."""
    lib = _templates()
    out = []
    for kind in kinds:
        if kind in (FILE_ENCOUNTER_T, FILE_QUEST_T):
            out += _beside_rows(kind)
            continue
        out += [(r[0][1:],) + tuple(r[1:]) for r in kind_rows(lib, kind, projects, stop, kind_folder_only=True)]
    return out


def _beside_rows(kind):
    """[row] of the templates folder's saved encounters or quest templates (`.json`, the folders the
    Scripted fight tab and the Quest builder keep them in), each by its file's name."""
    import os
    from core import templateproject
    folder = templateproject.ENCOUNTER_FOLDER if kind == FILE_ENCOUNTER_T else templateproject.QUEST_FOLDER
    return [((), "", title, file_path(kind, os.path.normpath(path)))
            for title, path in templateproject.files(None, folder, ".json")]
