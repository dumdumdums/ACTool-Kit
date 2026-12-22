"""What the Build page needs of a project before a node can be made, and the
record of placeholders still to make.

**The gate**. New weenies are written into a project's
folder and take the next free WCID of its ranges (`Projects.next_free`), so the
page needs the `projects` service and a project with at least one folder and at
least one range. `gate` says which projects qualify and, when none does, exactly
what is missing and where to put it right.

**Placeholders.** A placeholder is a real weenie file the draft wrote for a
weenie not made yet (`templates.placeholder`), expecting to be saved over. A box
is a placeholder *for as long as the file on disk is still the stub as written*:
when the draft is written, each stub's path is kept here with its size and a
SHA-256 of its bytes, per project, in one JSON file in the toolkit's data folder
(`core.settings.data_dir`: not the cache, which a disk cleaner may empty). Asking
(`current`) compares each file with what was written - the size first, the hash
only when the size still matches - and a file that differs is no longer a
placeholder (marked filled in, for good) and one gone is dropped from the
record: he saved the real weenie over it from the Weenie panel, and nothing
else has to be told. The Problems page lists what is left as notes
(`findings`), never as errors: a placeholder is a plan, not a fault.

**Filled in.** A placeholder carries the Template "Placeholder" (string 5), and
saving the real weenie over it from the Weenie panel keeps that row until he
removes it. The Project panel asks `filled_in` of each weenie so labelled
(read only: the record is not changed by asking) and notes the ones the
encounter builder wrote that are not the stub as written any more
(`core/projects.py`, `Survey.filled`). A stub seen changed is kept in the
record, marked filled in, so a later look still knows the tool made it. One he
labelled Placeholder by hand is not in the record: it is a placeholder and
stays one, never "filled in".

**Where a stub goes**: into the project's Weenies/Placeholders folder
(`core/projectfolders.py`, the draft's `by_kind`), an existing one found
ignoring case, made when the draft is written. Files already written are never
moved.
"""
import hashlib
import os
from dataclasses import dataclass, field

from .. import keptfile, settings
from ..projects import NO_PROJECT
from ..weenie.findings import NOTE
from .wiring import Finding

FILE = "encounter placeholders.json"
VERSION = 1
PLACEHOLDER = "placeholder still to make"


# ---- the gate ----------------------------------------------------------------

@dataclass
class Gate:
    ready: list = field(default_factory=list)       # the current project, when it can be built in
    message: str = ""                               # what is missing, when it cannot
    unready: dict = field(default_factory=dict)     # its name -> what it lacks ("a WCID range")

    @property
    def ok(self):
        return bool(self.ready)


def current_gate(projects):
    """Whether a tree can be built in the current project (the Project menu's,
    `core.projects.Projects.current`): `ready` is that project alone, or empty
    with what is missing - no project picked (`NO_PROJECT`, the one wording), or
    the folder or the WCID range it lacks."""
    if projects is None:
        return Gate([], "Building needs the Project tab, which is not available here: new "
                        "weenies take their folder and their WCIDs from a project.")
    return gate_of(projects, projects.current())


def gate_of(projects, name):
    """`current_gate` for a project named (a Quest tab stays on the project it opened on): the
    same answers, `name` None as "no project picked"."""
    if projects is None:
        return current_gate(None)
    if name is not None and projects.registry.find(name) is None:
        name = None
    if name is None:
        if not projects.registry.projects:
            return Gate([], "There is no project yet. On the Project tab, make a project, assign it its "
                            "folder and give it a WCID range; then pick it in the Project menu.")
        return Gate([], NO_PROJECT + ": new weenies go into its folders and take the next free numbers of "
                                     "its WCID ranges.")
    p = projects.registry.get(name)
    need = [w for w, have in (("a folder", p.folders), ("a WCID range", p.ranges)) if not have]
    if need:
        return Gate([], f"\"{name}\" has no " + " and no ".join(n.split(" ", 1)[1] for n in need)
                    + ". Give it " + " and ".join(need) + " on the Project tab, or pick another "
                      "project in the Project menu.", {name: " and ".join(need)})
    return Gate([name], "", {})


def folders_of(projects, name):
    """The folders of a project, as assigned."""
    p = projects.registry.find(name) if projects is not None else None
    return list(p.folders) if p is not None else []


# ---- the record of stubs --------------------------------------------------------

@dataclass
class Stub:
    path: str
    wcid: int
    name: str
    kind: str


def _file():
    return os.path.join(settings.data_dir(), FILE)


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def _read():
    return keptfile.read(_file(), VERSION)


def _write(projects):
    """The record written back; let be when it cannot be written, or when the file there does not
    read (`core/keptfile.py`): the record is a convenience, and never stops a write over it."""
    try:
        keptfile.read_to_save(_file(), VERSION)
        keptfile.write(_file(), VERSION, projects)
    except OSError:
        pass


def fingerprint(path):
    """(size, SHA-256) of a file's bytes."""
    with open(path, "rb") as fh:
        raw = fh.read()
    return len(raw), hashlib.sha256(raw).hexdigest()


def record(project, stubs):
    """Remember these stubs, just written, as the files stand now. `stubs` is
    [(path, wcid, name, kind)]. A file that cannot be read is not remembered."""
    every = _read()
    mine = every.setdefault(str(project), {})
    for path, wcid, name, kind in stubs:
        try:
            size, digest = fingerprint(path)
        except OSError:
            continue
        mine[_key(path)] = {"path": path, "wcid": int(wcid), "name": str(name), "kind": str(kind),
                            "size": size, "sha256": digest}
    _write(every)


def moved(old, new):
    """A recorded stub whose weenie now lives at `new` (a blank placeholder's file, `.placeholder`, saved
    as its `.sql`: `panels/weenie/saving.py`): its entry, in whichever project holds it, follows to `new`
    marked filled in, so the Project panel still knows the tool made it (`filled_in`). Nothing when
    `old` is not recorded."""
    every = _read()
    done = False
    for mine in every.values():
        if isinstance(mine, dict) and isinstance(mine.get(_key(old)), dict):
            e = mine.pop(_key(old))
            mine[_key(new)] = dict(e, path=new, filled=True)
            done = True
    if done:
        _write(every)


def kept(project):
    """[entry] the record holds for the project, as kept: path, wcid, name, kind,
    size, sha256 and filled. For a GitHub repo's project file (`core/githubsync.py`)."""
    mine = _read().get(str(project)) or {}
    return [dict(e) for e in mine.values() if isinstance(e, dict) and isinstance(e.get("path"), str)]


def keep_all(project, entries):
    """Put `entries` (as `kept` gives them, the paths those of this machine) in place of
    the project's record: a GitHub repo's project file taken."""
    every = _read()
    mine = {}
    for e in entries:
        try:
            mine[_key(e["path"])] = {"path": str(e["path"]), "wcid": int(e["wcid"]), "name": str(e.get("name", "")),
                                     "kind": str(e.get("kind", "")), "size": int(e["size"]),
                                     "sha256": str(e["sha256"]), **({"filled": True} if e.get("filled") else {})}
        except (KeyError, TypeError, ValueError):
            continue
    if mine:
        every[str(project)] = mine
    else:
        every.pop(str(project), None)
    _write(every)


def recorded():
    """{normalised path: (size, SHA-256, filled)} of every stub the record
    holds, in every project; `filled` once `current` has seen the file changed.
    Read only: unlike `current`, nothing is marked or forgotten here."""
    out = {}
    for mine in _read().values():
        if not isinstance(mine, dict):
            continue
        for e in mine.values():
            try:
                out[_key(e["path"])] = (int(e["size"]), str(e["sha256"]), bool(e.get("filled")))
            except (KeyError, TypeError, ValueError):
                continue
    return out


def _same(path, want):
    try:
        return os.path.getsize(path) == want[0] and fingerprint(path)[1] == want[1]
    except OSError:
        return False


def filled_in(path, record=None):
    """Whether the file at `path` is a stub the encounter builder wrote that
    is no longer the stub as written: recorded, and changed since (now, or
    seen so by `current` before), the test `current` makes, for one file,
    changing nothing. A file the record does not hold - a weenie he labelled
    Placeholder by hand - is never filled in: it is a placeholder for as long
    as it says so. `record` is `recorded()`, read once by a caller asking
    about many files."""
    record = recorded() if record is None else record
    want = record.get(_key(path))
    return want is not None and os.path.isfile(path) and (want[2] or not _same(path, want))


def current(project):
    """The project's stubs whose file is still exactly as written, by WCID. A
    file changed is no longer a placeholder, for good: it is marked filled in
    and kept, so the Project panel can tell it from one labelled by hand
    (`filled_in`). A file gone is forgotten."""
    every = _read()
    mine = every.get(str(project)) or {}
    keep, out, moved = {}, [], False
    for key, e in mine.items():
        try:
            path = e["path"]
            size = os.path.getsize(path)            # a file gone is forgotten, below
            if not e.get("filled"):
                if size != e["size"] or fingerprint(path)[1] != e["sha256"]:
                    e = dict(e, filled=True)
                    moved = True
                else:
                    out.append(Stub(path, int(e["wcid"]), str(e.get("name", "")), str(e.get("kind", ""))))
        except (OSError, KeyError, TypeError, ValueError):
            moved = True
            continue
        keep[key] = e
    if moved:
        every[str(project)] = keep
        _write(every)
    return sorted(out, key=lambda s: s.wcid)


def findings(stubs, drafted=()):
    """A note for each placeholder: `stubs` from `current`, `drafted` the
    draft's own [(wcid, name, kind, path)] not written yet."""
    out = []
    for s in stubs:
        out.append(Finding(NOTE, PLACEHOLDER,
                           f"{s.wcid} {s.name} is a placeholder {s.kind}: its file is still the stub the "
                           f"encounter builder wrote. Open it in a weenie tab and save the real "
                           f"{s.kind} over it.", [s.wcid], [s.path], "the toolkit's own record"))
    for wcid, name, kind, path in drafted:
        out.append(Finding(NOTE, PLACEHOLDER,
                           f"{wcid} {name} is a placeholder {kind} in the draft: its stub is written "
                           f"with the draft, to be saved over later.", [wcid], [path],
                           "the toolkit's own record"))
    return out
