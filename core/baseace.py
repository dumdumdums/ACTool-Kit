"""Base ACE: where ACE-World's own SQL comes from, decided here once for every panel.

No Qt here. The Folders menu (`core/places.py`) is where a folder is set.

**The library first, a folder when one is set**. The toolkit ships ACE-World and its
patches as one read-only file, the base ACE library (`core/baselib.py`), so a panel
needs no folder at all. A base ACE folder set under the Folders menu still wins for
the kinds it holds - a server admin with a newer ACE-World than the library's - and
the library answers for every kind it does not. `sources(kind)` is that decision:
the kind's folders, else `[LIBRARY]` (a marker a panel hands its worker like a
folder), else nothing when the library is missing too; `said(kind)` is the same
decision in words for a panel's status line or tooltip ("base ACE: the built-in
library (ACE-World-16PY-Patches f5edf9b, ACE-World-16PY 8bcf8f5)" or "base ACE:
<folder>"). A file read from the library is a `LibPath`: a `str` that names it (its
path in the repo, so `os.path.basename` gives the file name) and reads its text from
the library, so readers that take paths take it as well; `is_library` tells one
apart, for whatever would write to it (nothing may: copy it into a project first).

**What it is for.** Four panels want stock content beside the user's own: the
Landblock editor (what base ACE spawns on a landblock, and what each generator makes),
the recipe library, Property search over stock weenies, and the encounter builder's
copies of ACE's own weenies (each reading the library above when no folder holds the
kind). Each used to ask for its
own folders, in its own menu, and the user did not find them. So there is one
setting - the folder of an ACE-World checkout, or several, **the most authoritative
first** (the patches before ACE-World, as `tools/build_index.py`'s roots are) - kept
under a key no panel owns (`base ace/folders`), handed to panels as the `baseace`
service (`app.py`), and looked into here.

**Found by looking, not by a folder's name.** `find` walks down from each folder
given and asks each folder's first `.sql` file what it is, by the table its first
statement names: `weenie` (a weenie file, WeenieSQLWriter.cs), `landblock_instance`
(a landblock file, LandblockInstanceWriter.cs:23-26), `recipe` or `cook_book` (a
recipe file, RecipeSQLWriter.cs, CookBookSQLWriter.cs). A folder whose own files are
of a kind is that kind's, with everything under it; a folder with no SQL of its own
is the kind all its subfolders agree on, and where they differ each stands alone
(as they do when one of them is named "Patches": it is kept apart to be put first).
So the same answer comes from the repository's root, from `Database`, from
`3-Core` or `Patches`, or from one kind's folder itself (`9 WeenieDefaults`, with
or without its `SQL`), whatever the folders are called. Within one folder given,
anything found under a folder named "Patches" comes before the rest, since
ACE-World-16PY-Patches keeps ACE-World itself beside its patches.

**Where the work happens.** Looking costs one directory listing per folder walked
and one short read per folder that has SQL of its own: about a hundred of each for
ACE-World and its patches, 0.08-0.11s once the disk has them and 1.5s the first time
(container). So it is done when the setting is changed (the user has just pressed
something) or "Look again" is asked for, on the caller's thread, and **what was found
is kept with the setting** (`base ace/found`): starting the program looks at no
folder. Reading the folders found is each panel's worker's.

**The setting.** `BaseAce` keeps the folders through `core.settings` and tells
whoever listens when they change, so the button in one panel shows what was set in
another at once. Listeners are held weakly: a closed panel just stops hearing.
`ACTK_BASEACE` (folders, separated as the system separates a PATH) replaces the
stored setting, which is then neither read nor written: `tests/sandbox.py` points it
at a folder that is not there, so no suite ever finds a real ACE-World.
"""
import json
import os
import re
import weakref

WEENIES, LANDBLOCKS, RECIPES = "weenies", "landblocks", "recipes"
KINDS = (WEENIES, LANDBLOCKS, RECIPES)
WORDS = {WEENIES: "weenie", LANDBLOCKS: "landblock", RECIPES: "recipe"}
KEY = "base ace/folders"
FOUND_KEY = "base ace/found"
ENV = "ACTK_BASEACE"
DEPTH = 6                     # how far below a folder given is looked into
SAMPLES = 3                   # how many of a folder's own files are asked what they are
_MIXED = "mixed"
_FIRST = re.compile(r"(?:DELETE\s+FROM|INSERT\s+INTO)\s+`(\w+)`", re.I)
_TABLE = {"weenie": WEENIES, "landblock_instance": LANDBLOCKS, "recipe": RECIPES,
          "cook_book": RECIPES}
LIBRARY = "<the built-in base ACE library>"     # in a folder list: read the library
LIB_LABEL = "Base ACE library: "


class LibPath(str):
    """One file of the base ACE library, standing where a path would: the text is
    "base ACE library: <its path in the repo>", and `data()` / `text()` read it."""

    def __new__(cls, kind, key, rel):
        out = super().__new__(cls, LIB_LABEL + rel)
        out.kind, out.key, out.rel = kind, key, rel
        return out

    def __reduce__(self):
        return LibPath, (self.kind, self.key, self.rel)

    def data(self):
        from core import baselib
        return baselib.open().data(self.kind, self.key)

    def read_text(self):
        """(text, newline) as `core.weenie.sqlread.read_text` gives a file's: a
        byte-order mark dropped, CRLF made LF, and the line ending it was written with."""
        data = self.data()
        if data is None:
            raise OSError(f"{self.rel} is not in the Base ACE library")
        raw = data.decode("utf-8-sig")
        return raw.replace("\r\n", "\n"), ("\r\n" if "\r\n" in raw else "\n")

    def text(self):
        return self.read_text()[0]


def lib_path(lib, kind, key):
    """The LibPath of one entry, or None when the library has no such entry."""
    src = lib.source(kind, key)
    return None if src is None else LibPath(kind, key, src["path"])


def is_library(path):
    """Whether a path or folder given is the library's (never to be written)."""
    return isinstance(path, LibPath) or path == LIBRARY


def library():
    """The shared base ACE library, or None when it is missing or unreadable."""
    from core import baselib
    try:
        return baselib.open()
    except baselib.Missing:
        return None


def library_said():
    """"the built-in library (…)", or why there is none, in a sentence."""
    from core import baselib
    lib = library()
    return f"the built-in library ({lib.said()})" if lib is not None else baselib.status()[1]


def kind_of_file(path, table=None):
    """Which kind of SQL a file is, by the table its first statement names, or None.
    `table` maps table names to kinds (`_TABLE` when not given)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(400).decode("utf-8", "replace")
    except OSError:
        return None
    m = _FIRST.search(head)
    return (_TABLE if table is None else table).get(m.group(1).lower()) if m else None


def _listing(folder):
    """(the folder's own .sql files, its subfolders), each in name order."""
    files, dirs = [], []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.name.startswith("."):
                    continue
                try:
                    if e.is_dir():
                        dirs.append(e.path)
                    elif e.name.lower().endswith(".sql"):
                        files.append(e.path)
                except OSError:
                    continue
    except OSError:
        pass
    return sorted(files), sorted(dirs)


def _look(folder, depth, out, table=None):
    """The kind a folder is as a whole, `_MIXED`, or None; folders that stand alone
    under a mixed one are added to `out` as (kind, folder)."""
    files, dirs = _listing(folder)
    for path in files[:SAMPLES]:
        kind = kind_of_file(path, table)
        if kind is not None:
            return kind               # its own files say: everything under it is this
    if depth <= 0:
        return None
    got = [(d, _look(d, depth - 1, out, table)) for d in dirs]
    kinds = {k for _d, k in got if k is not None}
    apart = [d for d, k in got if k not in (None, _MIXED)]
    patched = any(os.path.basename(d).lower() == "patches" for d in apart)
    if len(kinds) == 1 and not patched:
        return kinds.pop()
    if not kinds:
        return None
    for d, k in got:
        if k not in (None, _MIXED):
            out.append((k, d))
    return _MIXED


def _patches_first(root, folder):
    parts = os.path.relpath(folder, root).replace("\\", "/").lower().split("/")
    return 0 if "patches" in parts else 1


class Found:
    """What the folders given hold: `weenies`, `landblocks`, `recipes`, each a list
    of folders, the most authoritative first; `missing`, the folders given that are
    not there."""

    def __init__(self, roots=()):
        self.roots = list(roots)
        self.weenies, self.landblocks, self.recipes = [], [], []
        self.missing = []

    def of(self, kind):
        return getattr(self, kind)

    def any(self):
        return bool(self.weenies or self.landblocks or self.recipes)

    def said(self):
        """What was found and what was not, in a sentence or two."""
        if not self.roots:
            return "No Base ACE folder is set."
        parts = []
        for kind in KINDS:
            n = len(self.of(kind))
            parts.append(f"{n} {WORDS[kind]} folder{'s' if n != 1 else ''}" if n
                         else f"no {WORDS[kind]} files")
        text = "Base ACE: " + ", ".join(parts) + "."
        if not self.any():
            text = ("Base ACE: no weenie, landblock or recipe SQL was found there. Choose "
                    "the folder of an ACE-World checkout (the one that holds \"Database\").")
        if self.missing:
            text += " Not there: " + ", ".join(self.missing) + "."
        return text


    def packed(self):
        """What is kept with the setting: plain lists, as JSON text."""
        return json.dumps({"roots": self.roots, "missing": self.missing,
                           **{k: self.of(k) for k in KINDS}})

    @classmethod
    def unpacked(cls, text, roots):
        """The Found kept for these folders, or None when what is kept is of other
        folders or is not a Found at all."""
        try:
            blob = json.loads(text)
            if blob["roots"] != list(roots):
                return None
            found = cls(roots)
            found.missing = [str(f) for f in blob["missing"]]
            for k in KINDS:
                found.of(k).extend(str(f) for f in blob[k])
            return found
        except (ValueError, TypeError, KeyError):
            return None


def find(roots):
    """A Found of the folders given, in the order given."""
    found = Found(roots)
    got, found.missing = find_kinds(roots)
    for k in KINDS:
        found.of(k).extend(got.get(k, ()))
    return found


def find_kinds(roots, table=None):
    """({kind: [folder]}, [missing root]) of the folders given, looked into as
    `find` does, the kinds being `table`'s values (`_TABLE`'s when not given):
    `core.projectbase` asks this for the event, quest and treasure folders."""
    got, missing = {}, []
    for root in roots:
        if not os.path.isdir(root):
            missing.append(root)
            continue
        out = []
        kind = _look(root, DEPTH, out, table)
        if kind not in (None, _MIXED):
            out = [(kind, root)]
        out.sort(key=lambda kf: _patches_first(root, kf[1]))      # stable: name order kept
        for k, folder in out:
            if folder not in got.setdefault(k, []):
                got[k].append(folder)
    return got, missing


def _clean(folders):
    if isinstance(folders, str):
        folders = [folders]
    out = []
    for f in folders or []:
        if f and f not in out:
            out.append(f)
    return out


class BaseAce:
    """The setting and what it holds. `folders` as set; `found()` a Found of them,
    looked for once and kept until they change; `listen(method)` to hear changes."""

    def __init__(self):
        self._forced = os.environ.get(ENV)
        if self._forced is not None:
            self.folders = _clean(self._forced.split(os.pathsep))
        else:
            from core import settings
            self.folders = _clean(settings.load_value(KEY, []))
        self._found = None
        self._listeners = []

    def found(self):
        if self._found is None and self._forced is None:
            from core import settings
            self._found = Found.unpacked(settings.load_value(FOUND_KEY, "") or "", self.folders)
        if self._found is None:
            self._look()
        return self._found

    def _look(self):
        self._found = find(self.folders)
        if self._forced is None:
            from core import settings
            settings.save_value(FOUND_KEY, self._found.packed())

    def weenies(self):
        return list(self.found().weenies)

    def landblocks(self):
        return list(self.found().landblocks)

    def recipes(self):
        return list(self.found().recipes)

    def sources(self, kind):
        """Where base ACE's files of a kind are read from: the base ACE folder's own
        for that kind when it has any (they win), else `[LIBRARY]`, else [] when the
        library is missing too. The one place this is decided."""
        folders = list(self.found().of(kind))
        if folders:
            return folders
        return [LIBRARY] if library() is not None else []

    def said(self, kind):
        """`sources(kind)` in words: "base ACE: the built-in library (…)", "base ACE:
        <folder>", or "base ACE: none - <why>"."""
        folders = self.found().of(kind)
        if folders:
            return "Base ACE: " + ", ".join(folders)
        lib = library()
        if lib is not None:
            return "Base ACE: " + library_said()
        return "Base ACE: none - " + library_said()

    def set_folders(self, folders):
        """Set the folders (most authoritative first), look into them again, keep
        both, tell the listeners. Returns the Found. Setting the same folders again
        is "Look again"."""
        self.folders = _clean(folders)
        if self._forced is None:
            from core import settings
            settings.save_value(KEY, list(self.folders))
        self._look()
        self._tell()
        return self.found()

    def library_changed(self):
        """The built-in library in use changed (a Base ACE update, or the shipped one put
        back: `core/baseupdate.py`): tell the listeners, as a change of folders does."""
        self._tell()

    def _tell(self):
        for ref in list(self._listeners):
            method = ref()
            if method is None:
                self._listeners.remove(ref)
            else:
                method()

    def listen(self, method):
        """Call a bound method, with nothing, whenever the folders or the library in use
        change. Held weakly, so whatever it belongs to can be closed and forgotten."""
        self._listeners.append(weakref.WeakMethod(method))
