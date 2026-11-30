"""Places: every file and folder the program is pointed at once and then leaves alone.

No Qt here (bar the one call that asks the system where documents go). The shell's
Folders menu (`shell/window.py`) shows and sets them; panels read them from the
`places` service (`app.py`) and listen for changes, instead of keeping a folder
setting and a button of their own.

**Why one place.** The Appearance editor's top row carried "Open dat…", "Weenie
folder…" and "Mod folder…" with a label beside each; on Windows, where
words are half as wide again, the row was squeezed until its labels were cut off
and lay over each other. These are things set once, so they live in a menu, and a
starting prompt that asks for each of them (wanted later) needs one list of what
the program looks at: `PLACES`.

**What is here.** Each `Place` has a key, the label the menu shows, what kind of
pick it is (a file, or a folder) and a sentence on what reads it:

  * `dat` - the client's portal dat (the Appearance editor, the icon browser, the batch
    maker's gender and heritage; the weenie icons fall back on it,
    `core/iconpics.py`);
  * `celldat` - the client's cell dat, client_cell_1.dat (the Landblock editor's
    dungeon floor plans);
  * `highdat` - the client's client_highres.dat, the larger pictures the Models
    panel draws first and the icon browser's "Highres" choice;
  * `weenies` - the weenie folder: the one the Weenie panel lists, and the one the
    Appearance editor's names come from;
  * `mod` - the CustomClothingBase mod's folder (read by the Appearance editor; written
    only by its own "Put on server", after a question - that rule is the panel's
    and is not touched here);
  * `staging` - where templates are saved before they are put on the server;
  * `baseace` - the base ACE folder, which is `core.baseace`'s setting: this
    reads it and sets it through that service and keeps no copy;
  * `serverlandblocks` - the server's landblock folders: every GUID their landblock
    files use is taken, and landblock SQL is saved beside them (the Landblock editor);
  * `extraweenies` - weenie folders beyond the Weenie folder, read for names,
    footprints and generator rows (the Landblock editor);
  * `content` - the server's content folder (ACE's `content_folder` setting, his
    `C:\\ACE\\Server\\Content`): projects are made inside it, each laid out as ACE lays
    out a content folder (`core/projectfolders.py`). Set, never found by itself; the
    first-run prompt offers one it finds (`suggest_content`).

**The menu, reduced**: the Folders menu shows the three dats,
the content folder, the mod's folder and the staging folder (`MAIN`); the Weenie
folder, the extra weenie folders, the server landblock folders and the base ACE
folder (`OTHER`) sit under one sub-menu, "Other folders (optional)": projects in the
content folder and the built-in library replace them. Each still works as before and
every panel's use of it is unchanged; nothing set is forgotten.

**A dat is told by what it holds** (`refusal`, `core.dat.locate.kind_of`), never by
its name: the portal dat place refuses the highres dat (a portal-set dat with no
RegionDesc), a cell dat or a file that is no dat; the cell and highres places
refuse each other's and the portal dat. The refusal is a plain sentence the menu
shows.

**The first-run prompt** (`needs_setup`, `suggestions`, `apply_setup`): while no
content folder is set (whatever dat was found), the shell offers one small window once
a run (and from Folders \u25b8 "Set up folders\u2026" at any time). It asks for the
client's dat folder (the portal, cell and highres dats are found in it by their
contents), the content folder and the mod's folder, each with what was found by
itself, and offers `Documents\\ACToolkit\\staging` for templates (`FIRST_STAGING`,
which is `tailor.STAGING_PARTS`, also the staging place's default while nothing is
set). Nothing is made on disk but that staging folder, on his OK. Templates saved in
the old default, `Documents\\AC Toolkit\\Clothing staging`, are copied once into the
new one when the default is first in use (`Places.carry_staging`); the old folder is
left as it is.

**Places that hold a list** (`SEVERAL`: base ACE, server landblock folders, extra
weenie folders): `all(key)` is the list, `get(key)` its first, `add` appends (never
twice), `remove` drops one, `forget` all, `set` replaces them with one. The two new
lists are kept here (`places/serverlandblocks`, `places/extraweenies`, a list each);
base ACE is `core.baseace`'s. The menu shows each by its last folder name, the path
in the tip. The Landblock editor kept these lists itself, under
`panel.placement.serverfolders`, `.folders` and `.basefolders`, in menus of its own;
`migrate_lists` moves them once (`places/moved lists`): the server and extra weenie
lists into their places when those are empty, and each explicit base landblock folder
ADDED to the base ACE list unless the base ACE folder already holds it (it is one of the
folders set, or inside one: what is found under a folder is found under it). The old keys are left, never read again.

**What a place's value is.** `get(key)` is the one in use: what was set, else
what is found without asking, as the Appearance editor did before -
the dat: the one set while it is there, else the first portal dat
`core.dat.locate` finds in a client install (`ACTK_INSTALLS` replaces where it
looks); the cell dat: the one set while it is there, else a cell dat beside the
portal dat in use or in a client install, and the highres dat the same way, by
its name (its header says portal dat, `core.dat.locate`); the weenie folder: the one set and nothing else - a folder he has forgotten
stays "not set", never found by itself, and is not moved over again from an old
key (each move is made once); the mod: the one
set, else where a server keeps it if it is there (`ACTK_MOD` moves that); the
staging folder: the one set, else "ACToolkit\\staging" in documents
(`ACTK_DOCUMENTS` moves that). `how(key)` says which ("set", "found" or "").
The sandbox sets all three environment overrides, so no suite reads a real dat,
his mod or his templates.

**The settings it owns** are `places/dat`, `places/celldat`, `places/highdat`, `places/weenies`,
`places/mod` and `places/staging`, through `core.settings` alone. They were kept
by the panels, each its own copy, and are moved in two steps (`MOVES`), each made
once and marked done (`places/moved`, then `places/moved panels`): first the
Appearance editor's `models/...` keys; then, for a place still empty, the other panels'
own - the icon browser's dat, the batch maker's, the Landblock editor's portal and
cell dats, the Weenie panel's last folder - the first that holds something
winning, so where two panels held different dats the Appearance editor's (else the icon
browser's) is kept. A dat whose name says it is client_highres.dat (the icon
browser could open one) is not taken for the portal dat. The old keys are left,
not deleted, so an older copy of the program still finds them, and are never read
again. Forgetting a place stores "" under its key.

**The one question kept here.** A staging folder that is where the mod reads its
files makes every Save live on a server. `question(key, value)` gives the
question to ask before such a value is taken, or None; the menu and the panel
ask it with their own dialogs.

**Listening.** `listen(method)` calls a bound method with the key that changed;
held weakly, so a closed panel just stops hearing. A change made through
`core.baseace` is passed on as `baseace`.

**Panels keep no button for a place**: any button the Folders
menu does is gone from the panels; each panel reads the place from this service,
does on a change what its own button did, and says in its status line what it is
using, or which Folders entry sets what is missing (`hint`).
"""
import os
import weakref

from core.dat import tailor

DAT, CELLDAT, HIGHDAT, WEENIES, MOD, STAGING, BASEACE, CONTENT = (
    "dat", "celldat", "highdat", "weenies", "mod", "staging", "baseace", "content")
SERVERLB, EXTRAWEENIES = "serverlandblocks", "extraweenies"
SEVERAL = (BASEACE, SERVERLB, EXTRAWEENIES)       # the places that hold a list of folders
LIST_MOVED = "places/moved lists"
OLD_LISTS = {SERVERLB: "panel.placement.serverfolders", EXTRAWEENIES: "panel.placement.folders"}
OLD_BASE_LIST = "panel.placement.basefolders"
FILE, FOLDER = "file", "folder"
PREFIX = "places/"
MOVED = "places/moved"
FORGOTTEN = "places/forgotten/"
OLD_KEYS = {DAT: "models/dat", WEENIES: "models/weenies", MOD: "models/mod",
            STAGING: "models/staging"}
# The other panels' own copies, moved after the Appearance editor's: for each place,
# the old keys in the order they win.
PANEL_KEYS = {DAT: ("panel.icons.dat", "panel.batch.dat", "panel.placement.portal"),
              CELLDAT: ("panel.placement.cell",),
              WEENIES: ("panel.weenie.folder",)}
MOVES = ((MOVED, {k: (v,) for k, v in OLD_KEYS.items()}),
         ("places/moved panels", PANEL_KEYS))
CELL_SET = 2                                  # a cell dat's data_set (core.dat.locate.KINDS)
HIGHRES_NAME = "client_highres.dat"           # the highres dat says data_set 1: told by its name


class Place:
    def __init__(self, key, label, kind, about, title, filter=""):
        self.key, self.label, self.kind, self.about = key, label, kind, about
        self.title = title            # the file or folder dialog's title
        self.filter = filter          # a file dialog's filter


PLACES = (
    Place(DAT, "Client portal dat", FILE,
          "The client's client_portal.dat: the Appearance editor's Setups, models and textures, "
          "the icon browser, the batch maker's gender and heritage, and the weenie "
          "icons' pictures. Read only.",
          "The client's portal dat", "Client dats (*.dat);;All files (*)"),
    Place(CELLDAT, "Client cell dat", FILE,
          "The client's client_cell_1.dat: the dungeons' cells the Landblock editor draws. "
          "Read only.",
          "The client's cell dat (client_cell_1.dat)", "Client dats (*.dat);;All files (*)"),
    Place(HIGHDAT, "Client highres dat", FILE,
          "The client's client_highres.dat: the larger pictures many textures list first. The "
          "Appearance editor draws them, and the icon browser can browse it. Optional; read only.",
          "The client's highres dat (client_highres.dat)", "Client dats (*.dat);;All files (*)"),
    Place(CONTENT, "Server content folder", FOLDER,
          "The server's content folder, as ACE's content_folder setting names it (for example "
          "C:\\ACE\\Server\\Content): each project is a folder inside it, laid out as ACE lays out "
          "a content folder - sql\\weenies, sql\\landblocks, json\\weenies and the rest.",
          "The server's content folder"),
    Place(MOD, "Clothing mod folder", FOLDER,
          "The CustomClothingBase mod's folder (or its json folder): its files are merged over "
          "the dat's ClothingBases. Read; written only by \"Put on server\", after a question.",
          "The CustomClothingBase mod's folder"),
    Place(STAGING, "Template staging folder", FOLDER,
          "Where the Appearance editor's Templates tab saves templates. The server does not read it.",
          "The folder templates are saved into"),
    Place(WEENIES, "Weenie folder", FOLDER,
          "The weenies the Weenie panel lists, and whose names name the Appearance editor's "
          "Setups, models and textures.",
          "The weenie folder"),
    Place(EXTRAWEENIES, "Extra weenie folders", FOLDER,
          "Weenie folders beyond the Weenie folder: the Landblock editor reads each placed "
          "weenie's name, footprint, scale and generator rows from them, after the Weenie "
          "folder and before the Base ACE folder's. Read only.",
          "An extra folder of weenies"),
    Place(SERVERLB, "Server landblock folders", FOLDER,
          "The folders of the server's own landblock SQL: every GUID their landblock_instance "
          "and landblock_instance_link rows use is taken, so a new instance never gets one, "
          "and the Landblock editor saves landblock SQL beside them. Read only here.",
          "A folder of the server's landblock SQL"),
    Place(BASEACE, "Base ACE folder", FOLDER,
          "Optional until the built-in library lands. The folder of an ACE-World checkout (the "
          "one that holds \"Database\"): base spawns, the recipe library and Property search "
          "read ACE's own content from it. Read only.",
          "The Base ACE folder (an ACE-World checkout)"),
)
BY_KEY = {p.key: p for p in PLACES}
DAT_KEYS = (DAT, CELLDAT, HIGHDAT)
MAIN = (DAT, CELLDAT, HIGHDAT, CONTENT, MOD, STAGING)        # the Folders menu itself
OTHER = (WEENIES, EXTRAWEENIES, SERVERLB, BASEACE)          # under "Other folders (optional)"
OTHER_TITLE = "Other folders (optional)"
OTHER_TIP = ("Folders the toolkit read before projects lived in the server's content folder. "
             "Each still works as it did; projects in the content folder and the built-in "
             "library replace them.")
# what each dat place must hold (`core.dat.locate.kind_of`), and the words for each kind
DAT_WANTS = {DAT: "portal", CELLDAT: "cell", HIGHDAT: "highres"}
DAT_WORDS = {"portal": "the client's portal dat (client_portal.dat)",
             "cell": "the client's cell dat (client_cell_1.dat)",
             "highres": "the client's highres dat (client_highres.dat)",
             "language": "the client's language dat (client_local_English.dat)"}
# where a server's content folder usually is; ACTK_CONTENTS (folders joined by the path
# separator) replaces the list - the sandbox points it nowhere, so no test finds his
CONTENT_FOLDERS = (r"C:\ACEmulator\Server\Content",
                   "~/ACE/Server/Content")
STAGING_CARRIED = "places/moved staging"      # the old default staging folder was copied (or was not there)
FIRST_STAGING = tailor.STAGING_PARTS          # the first-run prompt's staging folder, and the default: one constant


def refusal(key, path, kind_of=None):
    """Why `path` cannot be the place `key`, as a sentence, or None. Only the dat
    places refuse anything: a dat is told by what it holds (`locate.kind_of`)."""
    want = DAT_WANTS.get(key)
    if want is None or not path:
        return None
    if kind_of is None:
        from core.dat.locate import kind_of
    got = kind_of(path)
    name = os.path.basename(path)
    if got == want:
        return None
    if got is None:
        return f"{name} is not a client dat file, so it cannot be {DAT_WORDS[want]}."
    what = DAT_WORDS.get(got, f"a dat of another kind ({got})")
    return f"{name} is {what}, not {DAT_WORDS[want]}. Choose {DAT_WORDS[want]} here."


def suggest_content():
    """A server content folder found without asking: the first of the usual places
    (CONTENT_FOLDERS, or ACTK_CONTENTS) that holds a `sql` or `json` folder, else ""."""
    forced = os.environ.get("ACTK_CONTENTS")
    where = forced.split(os.pathsep) if forced is not None else CONTENT_FOLDERS
    for raw in where:
        if not raw:
            continue
        path = os.path.expanduser(raw)
        if any(os.path.isdir(os.path.join(path, sub)) for sub in ("sql", "json", "SQL", "Json")):
            return path
    return ""


def dats_in(folder):
    """{place key: path} of the portal, cell and highres dats in a folder, each told
    by what it holds (`locate.kind_of`), never by its name."""
    from core.dat import locate
    out = {}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    by_kind = {v: k for k, v in DAT_WANTS.items()}
    for name in names:
        if not name.lower().endswith(".dat"):
            continue
        path = os.path.join(folder, name)
        if locate.inspect(path) is None:
            continue
        key = by_kind.get(locate.kind_of(path))
        if key is not None and key not in out:
            out[key] = path
    return out


def default_mod_folder(own, where=None):
    """The clothing mod's folder: the one set, else where a server keeps the
    mod, if it is there."""
    if own:
        return own
    if where is None:
        from core.dat import modjson
        where = modjson.FOLDER
    return where if where and os.path.isdir(where) else ""


def documents_folder():
    """The user's documents folder, as the system names it."""
    try:
        from PySide6.QtCore import QStandardPaths
        return QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    except Exception:
        return os.path.expanduser("~")


def default_staging_folder(own, documents=None):
    """Where templates are saved: the folder set, else one of its own in the
    user's documents (core.dat.tailor.staging_default), made only when something
    is first saved into it."""
    if own:
        return own
    return tailor.staging_default(documents_folder() if documents is None else documents)


def same_text(mod_folder):
    """The question asked before templates would be saved where the mod reads."""
    from core.dat import modjson
    return (f"Templates would be saved straight into {modjson.json_dir(mod_folder)}, which the "
            "server reads: every Save would be live at once, with no \"Put on server\" step "
            "in between.\n\nAre you sure?")


def short(path, room=32):
    """A path cut short in the middle, its end kept: "…\\9 WeenieDefaults\\SQL"."""
    if not path or len(path) <= room:
        return path or ""
    sep = "\\" if "\\" in path else "/"
    parts = [p for p in path.replace("/", sep).split(sep) if p]
    tail = ""
    for part in reversed(parts):
        nxt = part + (sep + tail if tail else "")
        if len(nxt) + 2 > room and tail:
            break
        tail = nxt
    if len(tail) + 2 > room:          # one name too long alone: its middle goes
        half = (room - 3) // 2
        return tail[:half] + "…" + tail[-(room - 3 - half):]
    return "…" + sep + tail


def hint(key):
    """Which Folders entry sets a place, in words a status line can carry."""
    return f"set it in Folders \u25b8 {BY_KEY[key].label}"


def said(key, what, path=""):
    """The one line the main window shows after a Folders entry changed a place
    (`shell/window.py`, `say`): what ("set", "added", "forgotten", "removed") happened to
    which place, the path written with one kind of slash."""
    label = BY_KEY[key].label
    path = os.path.normpath(path) if path else ""
    return {"set": f"{label} set to {path}.", "added": f"{label}: {path} added.",
            "removed": f"{label}: {path} removed.", "forgotten": f"{label} forgotten."}[what]


def _takes(key, value):
    """Whether an old key's value may become this place: the icon browser could
    open client_highres.dat, which is no portal dat."""
    return not (key == DAT and "highres" in os.path.basename(value).lower())


def migrate():
    """Copy the panels' old keys to this service's, each step once (MOVES)."""
    from core import settings
    for flag, moves in MOVES:
        if settings.load_value(flag, False, cast=bool):
            continue
        for key, olds in moves.items():
            if settings.load_value(PREFIX + key) or "":
                continue                      # set already: an earlier step won
            for old in olds:
                was = settings.load_value(old) or ""
                if was and isinstance(was, str) and _takes(key, was):
                    settings.save_value(PREFIX + key, was)
                    break
        settings.save_value(flag, True)


def _under(path, roots):
    """Whether a folder is one of the roots or inside one."""
    p = os.path.normcase(os.path.abspath(str(path)))
    for r in roots:
        r = os.path.normcase(os.path.abspath(str(r)))
        if p == r or p.startswith(r.rstrip("\\/") + os.sep):
            return True
    return False


def _old_list(key):
    from core import settings
    was = settings.load_value(key, []) or []
    if isinstance(was, str):
        was = [was]
    return [f for f in was if f and isinstance(f, str)]


def migrate_lists(baseace):
    """Move the Landblock editor's own folder lists here, once (see the docstring)."""
    from core import settings
    if settings.load_value(LIST_MOVED, False, cast=bool):
        return
    for key, old in OLD_LISTS.items():
        was = _old_list(old)
        if was and not settings.load_value(PREFIX + key):
            settings.save_value(PREFIX + key, was)
    explicit = _old_list(OLD_BASE_LIST)
    if explicit:
        have = list(baseace.folders)
        add = [f for f in dict.fromkeys(explicit) if not _under(f, have)]
        if add:
            baseace.set_folders(have + add)
    settings.save_value(LIST_MOVED, True)


class Places:
    """The places, their values and who hears of a change. `baseace` is the
    `core.baseace.BaseAce` service, shared with the panels that read it."""

    def __init__(self, baseace=None, documents=None):
        if baseace is None:
            from core.baseace import BaseAce
            baseace = BaseAce()
        self.baseace = baseace
        self.documents = documents
        self._found_dat = None        # the portal dat found by looking, once a run
        self._found_cell = None       # the cell dat likewise
        self._found_high = None       # the highres dat likewise: (portal dat, path)
        self._listeners = []
        self._carried_checked = False
        self.staging_said = ""        # what the carry of the old staging folder did, as a sentence
        migrate()
        migrate_lists(baseace)
        baseace.listen(self._baseace_changed)
        from core import decallink
        decallink.attach_places(self)
        decallink.refresh()

    # ---- reading -----------------------------------------------------------------
    def stored(self, key):
        """What was set for a place, or ""."""
        if key in SEVERAL:
            every = self.all(key)
            return every[0] if every else ""
        from core import settings
        return settings.load_value(PREFIX + key) or ""

    def get(self, key):
        """The place in use: what was set, else what is found without asking."""
        own = self.stored(key)
        if not own and self.forgotten(key):
            return ""                 # his "Forget": not set until he sets it again
        if key == DAT:
            if own and os.path.exists(own):
                return own
            if self._found_dat is None:
                from core.dat import locate
                found = locate.find_portal()
                self._found_dat = found.path if found else ""
            return self._found_dat
        if key == CELLDAT:
            if own and os.path.exists(own):
                return own
            if self._found_cell is None:
                from core.dat import locate
                portal = self.get(DAT)
                near = [os.path.dirname(portal)] if portal else []
                self._found_cell = next((f.path for f in locate.find(near)
                                         if f.data_set == CELL_SET), "")
            return self._found_cell
        if key == HIGHDAT:
            if own and os.path.exists(own):
                return own
            portal = self.get(DAT)
            if self._found_high is None or self._found_high[0] != portal:
                from core.dat import locate
                near = [os.path.dirname(portal)] if portal else []
                self._found_high = (portal, next(
                    (f.path for f in locate.find(near) if f.name.lower() == HIGHRES_NAME), ""))
            return self._found_high[1]
        if key == MOD:
            return default_mod_folder(own)
        if key == STAGING:
            if not own:
                self._carry_staging()
            return default_staging_folder(own, self.documents)
        return own

    def _carry_staging(self):
        """With the default in use, copy the old default's files in, once (flag
        `places/moved staging`; a set place is never touched, and the flag waits).
        Runs on the thread that first asks: 500 small files took 0.07-0.12s (0.3s cold)
        in the container; once only."""
        if self._carried_checked:
            return
        self._carried_checked = True
        from core import settings
        if settings.load_value(STAGING_CARRIED, False, cast=bool):
            return
        docs = os.environ.get("ACTK_DOCUMENTS") or self.documents or documents_folder()
        old, new = tailor.old_staging_default(docs), tailor.staging_default(docs)
        if not os.path.isdir(old) or tailor.same_folder(new, self.get(MOD)) \
                or os.path.normcase(os.path.realpath(old)) == os.path.normcase(os.path.realpath(new)):
            settings.save_value(STAGING_CARRIED, True)
            return
        try:
            copied, skipped = tailor.carry_staging(old, new)
        except OSError as e:
            self.staging_said = f"Templates in {old} could not be copied to {new}: {e}. {old} was left as it is."
            return                    # not marked: tried again next run
        settings.save_value(STAGING_CARRIED, True)
        if not copied:
            return                    # said only when something was copied
        said = f"Copied {len(copied)} template file{'s' if len(copied) != 1 else ''} from {old} to {new}"
        if skipped:
            said += (f"; {len(skipped)} already there and not replaced: "
                     + ", ".join(skipped[:3]) + (f" and {len(skipped) - 3} more" if len(skipped) > 3 else ""))
        self.staging_said = said + f". {old} was left as it is."

    def forgotten(self, key):
        """True for a dat place he chose Forget on: it stays empty - no install found
        by itself - until he sets it again. A place never set may still be found."""
        if key not in DAT_KEYS:
            return False
        from core import settings
        return bool(settings.load_value(FORGOTTEN + key, False, bool))

    def how(self, key):
        """"set" when the value in use was set, "found" when it was found, else ""."""
        value = self.get(key)
        if not value:
            return ""
        return "set" if value == self.stored(key) else "found"

    def all(self, key):
        """Every folder of a place that takes several (base ACE); one otherwise."""
        if key == BASEACE:
            return list(self.baseace.folders)
        if key in SEVERAL:
            from core import settings
            was = settings.load_value(PREFIX + key, []) or []
            if isinstance(was, str):
                was = [was]
            return [f for f in was if f and isinstance(f, str)]
        value = self.get(key)
        return [value] if value else []

    def question(self, key, value):
        """What to ask before this value is taken, or None."""
        from core.dat import tailor
        if key == MOD and tailor.same_folder(self.get(STAGING), value):
            return same_text(value)
        if key == STAGING and tailor.same_folder(value, self.get(MOD)):
            return same_text(self.get(MOD))
        return None

    # ---- setting -----------------------------------------------------------------
    def set(self, key, value, forgetting=False):
        """Set a place and tell every listener. Base ACE is set as its one folder."""
        if key == BASEACE:
            self.baseace.set_folders([value] if value else [])     # it tells us
            return
        from core import settings
        if key in SEVERAL:
            settings.save_value(PREFIX + key, [value] if value else [])
            self._tell(key)
            return
        settings.save_value(PREFIX + key, value or "")
        if key in DAT_KEYS:
            settings.save_value(FORGOTTEN + key, forgetting)
        if key == DAT:
            self._found_cell = None   # look for a cell dat beside the new one
        self._tell(key)

    def add(self, key, value):
        """Another folder after those set, for the places that hold a list; a folder
        already listed is not listed twice."""
        if key not in SEVERAL:
            return self.set(key, value)
        every = self.all(key)
        if value in every:
            return
        self._keep(key, every + [value])

    def remove(self, key, value):
        """One folder out of a list place."""
        every = self.all(key)
        if value in every:
            self._keep(key, [f for f in every if f != value])

    def _keep(self, key, folders):
        if key == BASEACE:
            self.baseace.set_folders(folders)                    # it tells us
            return
        from core import settings
        settings.save_value(PREFIX + key, list(folders))
        self._tell(key)

    def forget(self, key):
        self.set(key, "", forgetting=True)

    # ---- the first-run prompt ------------------------------------------------------
    def needs_setup(self):
        """True while no server content folder is set, whatever else was found. A content folder that is
        set but no longer on disk counts as set, as it always did."""
        return not self.stored(CONTENT)

    def suggestions(self):
        """What the first-run prompt shows before he types anything: {"dats": the
        folder of the portal dat in use or found, "content", "mod", "staging": the
        Documents\\ACToolkit\\staging folder}, each "" when nothing was found."""
        dat = self.get(DAT)
        return {"dats": os.path.dirname(dat) if dat else "",
                "content": self.stored(CONTENT) or suggest_content(),
                "mod": self.get(MOD),
                "staging": os.path.join(os.environ.get("ACTK_DOCUMENTS") or self.documents
                                        or documents_folder(), *FIRST_STAGING)}

    def apply_setup(self, dats="", content="", mod="", staging=""):
        """Set what the first-run prompt was given; returns (what was set, what
        could not be), each a list of sentences. A dat folder sets each of the three
        dats it holds (`dats_in`); `staging`, when given, is made on disk - the one
        thing the prompt makes - and set."""
        said, problems = [], []
        if dats:
            found = dats_in(dats)
            for key in DAT_KEYS:
                if key in found:
                    self.set(key, found[key])
                    said.append(f"{BY_KEY[key].label}: {found[key]}")
            if DAT not in found:
                problems.append(f"No client portal dat was found in {dats}: set it in Folders "
                            f"▸ {BY_KEY[DAT].label}.")
        for key, value in ((CONTENT, content), (MOD, mod)):
            if not value:
                continue
            if os.path.isdir(value):
                self.set(key, value)
                said.append(f"{BY_KEY[key].label}: {value}")
            else:
                problems.append(f"{value} is not a folder, so the {BY_KEY[key].label.lower()} was not set.")
        if staging:
            try:
                os.makedirs(staging, exist_ok=True)
                self.set(STAGING, staging)
                said.append(f"{BY_KEY[STAGING].label}: {staging}")
            except OSError as err:
                problems.append(f"{staging} could not be made ({err.strerror or err}).")
        return said, problems

    def folder_name(self, folder):
        """A folder by its last name, for the menu: the path is in the tip."""
        return os.path.basename(str(folder).rstrip("\\/")) or str(folder)

    def look_again(self):
        """Base ACE: look through its folders again (they changed on disk)."""
        self.baseace.set_folders(list(self.baseace.folders))

    # ---- listening ---------------------------------------------------------------
    def listen(self, method):
        """Call a bound method with the key whenever a place changes. Held weakly."""
        self._listeners.append(weakref.WeakMethod(method))

    def _baseace_changed(self):
        self._tell(BASEACE)

    def _tell(self, key):
        if key == CONTENT:
            from core import decallink
            decallink.refresh()
        for ref in list(self._listeners):
            method = ref()
            if method is None:
                self._listeners.remove(ref)
            else:
                method(key)
