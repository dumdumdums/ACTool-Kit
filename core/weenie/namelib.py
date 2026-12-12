"""Which weenie is 12820155? The name library that answers it.

Three sources, in the order a name is looked for:

  the folder you have open   your own content, and the only one of the three that
                             is live - rename a weenie and the name follows. A weenie
                             tab's is the current project's weenies, as the Project
                             service has read them (`panels/weenie/header.py`,
                             `_project_names`)
  folders you have added     other content of yours that is not open right now
  ACE's own data             the 44,731 weenies that ship in core/data/index.json

The base library needs no setting up: it is in the program. Adding a folder reads
its weenies once and keeps the names, so typing a WCID into a generator or a create
list shows what it is even when that folder is not open - and so the picker can be
searched by name, which is the only way anyone remembers a weenie.

Only the names are kept, not the files, and they are kept beside the folder index
rather than in settings: a name list is rebuildable, and a preference is not.
"""
import json
import os
from collections import ChainMap

from core import safewrite

from .index import Cache, cache_path_for, index_folder

VERSION = 1


class LiveLookups:
    """ACE's lookups with live weenie names filling their gaps, for the writer: the
    comment a create, generator or emote row is written with names a WCID ACE does not
    know from the live names (a weenie tab's: the current project's, `_project_names`),
    so "Create  (31000001)" becomes "Create Test Blade (31000001)". ACE's own name still
    wins for a WCID it knows, even where the project holds a weenie under it: a file
    saved again writes the comments it was written with. Every other attribute is the lookups' own; `names` is called on each
    `weenie_names`, so a save, a new weenie or a rename since is followed."""

    def __init__(self, lookups, names):
        self._lookups = lookups
        self._names = names

    @property
    def weenie_names(self):
        base = getattr(self._lookups, "weenie_names", None) or {}
        live = self._names() or {}
        return ChainMap(base, live) if live else base

    def __getattr__(self, name):
        return getattr(self._lookups, name)


class NameLibrary:
    """{wcid: name} from ACE's data plus the folders you have added."""

    def __init__(self, lookups=None, path=None, folder_names=None,
                 cache_root=None, folder_label=None):
        self.base = dict(getattr(lookups, "weenie_names", None) or {})
        # Why ACE's own names are absent, if they are. Without this a broken
        # install looks exactly like a weenie nobody has heard of. The None case
        # is its own: the panel takes its lookups from a services dictionary and
        # gets None when the key is missing, which would otherwise be silent.
        if lookups is None:
            self.problem = "no ACE name data was given to this panel"
        else:
            self.problem = getattr(lookups, "problem", "") or ""
        # wcid -> (name, which folder it came from)
        self.added = {}
        self.folders = []
        self.path = path
        # where the folder-index caches live; sharing the panel's root means
        # a folder it has already read costs nothing to add here
        self.cache_root = cache_root
        self.folder_names = folder_names or (lambda: {})
        # what the live names are called where a picker says where a name came from
        self.folder_label = folder_label or (lambda: "open folder")
        self.load()

    # ---- the merged view -----------------------------------------------------
    def lookup(self, wcid):
        """The best name for a wcid, or "" - open folder first, ACE last."""
        if wcid is None:
            return ""
        got = (self.folder_names() or {}).get(wcid)
        if got:
            return got
        got = self.added.get(wcid)
        if got:
            return got[0]
        return self.base.get(wcid) or ""

    UNKNOWN = "not in the library"
    NO_BASE = "ACE names did not load - see the weenie library"

    def describe(self, wcid):
        """A name for a wcid, or a reason there is none.

        A blank cell cannot be read: it means the same thing whether the id is
        unknown, the id is zero, or the whole library failed to load. Saying
        which turns a shrug into something actionable - add the folder that holds
        it, or fix the number.
        """
        if wcid is None or wcid == 0:
            return ""
        got = self.lookup(wcid)
        if got:
            return got
        # Only the open folder can answer when ACE's data never loaded, which is
        # exactly the symptom of a bad install - so say that instead of blaming
        # the id.
        return self.NO_BASE if self.problem else self.UNKNOWN

    def source(self, wcid):
        """Where that name came from, for a picker that wants to say so."""
        if (self.folder_names() or {}).get(wcid):
            return self.folder_label()
        if wcid in self.added:
            return os.path.basename(self.added[wcid][1].rstrip(os.sep)) or "added"
        return "ACE" if wcid in self.base else ""

    def entries(self):
        """[(wcid, name, source)] over everything known, by wcid."""
        merged = {}
        for wcid, name in self.base.items():
            merged[wcid] = (name, "ACE")
        for wcid, (name, folder) in self.added.items():
            merged[wcid] = (name, os.path.basename(folder.rstrip(os.sep)) or "added")
        label = self.folder_label()
        for wcid, name in (self.folder_names() or {}).items():
            if name:
                merged[wcid] = (name, label)
        return [(w, n, s) for w, (n, s) in sorted(merged.items())]

    def count(self):
        return len(self.entries())

    # ---- folders the user adds -----------------------------------------------
    def add_folder(self, folder, recursive=True, should_stop=None):
        """Read a folder's weenies into the library. (added, seen)."""
        if not folder or not os.path.isdir(folder):
            return (0, 0)
        folder = os.path.abspath(folder)
        # Cache loads itself in __init__; there is no separate load step, and
        # calling one threw straight out of the button that gets here.
        cache = (Cache(cache_path_for(folder, self.cache_root))
                 if self.cache_root else None)
        # index_folder hands back (rows, seen) and saves the cache itself, with
        # the pruning a save here would have left out. The mutation suite found
        # the duplicate save by not being able to tell the difference.
        rows = index_folder(folder, recursive, cache, None, should_stop)[0]
        added = 0
        for _path, wcid, name in rows:
            if wcid is None or not name:
                continue
            if self.added.get(wcid, (None,))[0] != name:
                added += 1
            self.added[wcid] = (name, folder)
        if folder not in self.folders:
            self.folders.append(folder)
        self.save()
        return (added, len(rows))

    def forget(self, folder):
        """Drop a folder and every name that came from it."""
        folder = os.path.abspath(folder or "")
        if folder not in self.folders:
            return False
        self.folders = [f for f in self.folders if f != folder]
        self.added = {w: v for w, v in self.added.items() if v[1] != folder}
        self.save()
        return True

    # ---- on disk -------------------------------------------------------------
    def load(self):
        if not self.path or not os.path.exists(self.path):
            return False
        try:
            with open(self.path, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            return False
        if d.get("version") != VERSION:
            return False
        self.folders = [f for f in d.get("folders", []) if isinstance(f, str)]
        self.added = {}
        for wcid, pair in (d.get("names") or {}).items():
            try:
                self.added[int(wcid)] = (pair[0], pair[1])
            except (TypeError, ValueError, IndexError):
                continue
        return True

    def save(self):
        if not self.path:
            return False
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            safewrite.write_text(self.path, json.dumps(
                {"version": VERSION, "folders": self.folders,
                 "names": {str(w): [n, f] for w, (n, f) in self.added.items()}}))
        except OSError:
            return False
        return True
