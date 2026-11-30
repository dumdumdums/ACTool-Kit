"""The small file the AC Toolkit Decal plugin reads to find the projects.

The plugin (a separate repo) runs inside the game
client and points the server's content_folder at the project he picks. Rather than
read the toolkit's private files (projects.json, the settings store) it reads this
one, `Documents\\ACToolkit\\Decal link.json` (`ACTK_DOCUMENTS` moves the Documents
folder, so the suites never write his). The layout is an agreement between the two
repos and changes only with a bump of "format":

    {"format": 1, "written": "2026-11-27T21:05:00Z",
     "contentFolder": "<Server content folder, or "">",
     "currentProject": "<Project menu's current project, or "">",
     "projects": [{"name": ..., "layout": "ace" | "old",
                   "root": "<projectfolders.ace_root, "" for old>",
                   "folders": [every folder assigned, as stored]}],
     "dungeons": [{"landblock": "01AB", "name": "Mite Maze"}, ...]}

"dungeons" is the list for the plugin's @teledungeon drop-down (ACE has no command
that lists them): each landblock's FIRST name from `dungeonnames.Names`, the same
names the Landblock editor shows (the name he typed first, then the shipped table,
which holds GoArrow's and his by-hand names, then those found in his weenie folders).
A landblock with no name, a blank one, one named by hand as having none, one whose
name is only generic ("Surface", "Exit") and one whose name is only its own id is left
out, so the drop-down never shows an unnamed dungeon. "landblock" is four upper-case
hex digits, the form `@teledungeon` reads; sorted by name (case ignored), then
landblock. Where the work happens: the shipped table is read once, on first use, and
the typed names are read from the settings at each build (0.12 s the first time with the imports, 4 ms after, measured in the container); reading
the weenie folders is the Landblock editor's worker's job, which hands its result to
`set_found` when it ends, so the file is first written with what is known at start-up
and written again then. The folders' names are kept in memory only.

UTF-8, indent 1. The one place that owns it: `Projects` and `Places` call `refresh`
(neither panel nor shell does). It is written at start-up, once both are made, and
after every change of the project list, a project's folders, the current project or
the Server content folder; whole, by `core.safewrite` (a unique temporary file beside
it, then `os.replace`). The toolkit never reads it back. A failure is kept as
`problem` and handed over once by `take_problem()` for the status line (the window
listens through `listen` and says it, once); it never
raises, so it never stops a save. An unchanged file (all but "written") is not
written again.
"""
import json
import os
import re
import weakref
from datetime import datetime, timezone

FORMAT = 1
FOLDER = "ACToolkit"
NAME = "Decal link.json"

_projects = None          # weakref to the Projects in use
_places = None            # weakref to the Places in use
_last = None              # the content last written, "written" left out
_found = {}               # {landblock: [names]} the Landblock editor's worker read from the user's folders
_shipped = None           # {landblock: [names]}, read once
OWN_KEY = "panel.placement.names"   # where the Landblock editor keeps the names he typed
problem = ""              # the sentence for the status line, until taken
_listeners = []           # bound methods, held weakly: told after every write that was tried


def path():
    """Where the file is: Documents\\ACToolkit\\Decal link.json."""
    docs = os.environ.get("ACTK_DOCUMENTS")
    if not docs:
        from core import places
        docs = places.documents_folder()
    return os.path.join(docs, FOLDER, NAME)


def listen(method):
    """Call a bound method (no arguments) after each write that was tried, whether it
    worked or not, so the window can say `take_problem()`. Held weakly."""
    _listeners.append(weakref.WeakMethod(method))


def _tell():
    for ref in list(_listeners):
        method = ref()
        if method is None:
            _listeners.remove(ref)
        else:
            method()


def attach_projects(projects):
    global _projects
    _projects = weakref.ref(projects)


def attach_places(places):
    global _places
    _places = weakref.ref(places)


def set_found(found):
    """The names the Landblock editor read from his weenie folders; writes again."""
    global _found
    _found = {int(k): list(v) for k, v in (found or {}).items()}
    refresh()


def _own():
    """{landblock: name} he typed in the Landblock editor (its settings value)."""
    try:
        from core import settings
        got = json.loads(settings.load_value(OWN_KEY, "{}") or "{}")
        return {int(k, 16): str(v) for k, v in got.items() if v}
    except (TypeError, ValueError, AttributeError):
        return {}


_ID_ONLY = re.compile(r"(0x)?[0-9a-f]{4}", re.I)


def dungeons(shipped=None, own=None, found=None):
    """The "dungeons" list: [{"landblock": "01AB", "name": ...}], sorted."""
    global _shipped
    from core import dungeonnames
    if shipped is None:
        if _shipped is None:
            _shipped = dungeonnames.load()
        shipped = _shipped
    names = dungeonnames.Names(shipped)
    names.own = own if own is not None else _own()
    names.found = found if found is not None else _found
    out = []
    lbs = set(names.shipped) | set(names.own) | set(names.found)
    for lb in lbs:
        got = names.all(lb)
        name = got[0].strip() if got else ""
        if not name or _ID_ONLY.fullmatch(name):
            continue
        if dungeonnames.generic(name) and name != names.own.get(lb):
            continue
        out.append({"landblock": f"{lb & 0xFFFF:04X}", "name": name})
    out.sort(key=lambda d: (d["name"].lower(), d["landblock"]))
    return out


def build(projects, content, now=None):
    """The file's content as a dict."""
    from core import projectfolders as pf
    out = []
    for p in projects.registry.projects:
        root = pf.ace_root(p)
        layout = "ace" if pf.layout_of(p) == pf.ACE_LAYOUT else "old"   # the file's words, not the code's
        out.append({"name": p.name, "layout": layout,
                    "root": root or "", "folders": list(p.folders)})
    when = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"format": FORMAT, "written": when, "contentFolder": content or "",
            "currentProject": projects.current() or "", "projects": out,
            "dungeons": dungeons()}


def refresh():
    """Write the file if both services are there and anything but its time changed.
    Never raises."""
    global _last, problem
    projects = _projects() if _projects else None
    places = _places() if _places else None
    if projects is None or places is None:
        return
    try:
        from core import places as places_mod, safewrite
        blob = build(projects, places.stored(places_mod.CONTENT))
        body = {k: v for k, v in blob.items() if k != "written"}
        if body == _last:
            return
        target = path()
        os.makedirs(os.path.dirname(target), exist_ok=True)
        safewrite.write_text(target, json.dumps(blob, indent=1, ensure_ascii=False) + "\n")
        _last = body
        problem = ""
    except Exception as err:                                    # never stops a save
        _last = None
        if not problem:
            problem = (f"The file the Decal plugin reads ({NAME}) could not be "
                       f"written: {err}")
    _tell()


def take_problem():
    """The sentence to say in the status line, once; then ""."""
    global problem
    said, problem = problem, ""
    return said
