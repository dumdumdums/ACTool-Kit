"""A scripted fight's fight file: one text file per fight in the project's "Fights" folder, kept with the project (and
on GitHub with it), from which the fight opens "In order" on any machine and from which another fight is made under
a new name. No Qt here; the Scripted
fight tab (`panels/encounters/fighttab.py`) and + New ▸ Scripted fight… ▸ "From a fight file…" use it.

**Not a second format**: it is a saved encounter (`saved.py`) of format 3, read by `saved.load` like the others, made
by `saved.collect` and made again by `saved.prepare`, `plan` and `insert`. What format 3 adds: `"kind": "fight"`; each
weenie's SQL as a list of its lines (so a diff of the file in git shows the lines changed, not one changed line of
thousands of characters); `"test_only": true` on a test lever's weenie (piece 9's records marked `test_only`, written
into the file beside the tree though no generator row makes them); no time of saving, so saving a fight twice with
nothing changed writes the same bytes. Every key sorted, indented one space, one list item a line. A saved encounter
written by "Save this encounter…" is still format 2, byte for byte as before (`saved.WRITES`).

**What it holds** (`collect`): what a saved encounter holds - the tree, each of the project's weenies' SQL, Base ACE's
by number, the events - and, for each weenie a template made, its record (`Draft.made_by`), which until now lived only
in the toolkit's data folder on the user's machine (`links.load_made`): the waves' roles, piece 4's whens, piece 5's chances,
piece 6's resets, piece 7's credit and way on, the Hot Spot rows' stoppers. That is all "In order" reads
(`fightsteps.work_out`), so the fight opens "In order" from the file alone.

**Written on every Save of a fight that "In order" shows** (`change`, `fightsteps.qualifies`): one more file in "Write
the files…"'s list, in the same question, after the weenies' files (`Draft.also`, worked out from the draft as it
stands, so Undo, Redo and Discard need nothing of their own). Listed only when its bytes would differ from the file
on disk. A fight that does not qualify writes none. The file's own replacement is not asked about.

**Its name**: the holder's name, spaces kept, never an underscore (`identity.safe_filename`), with
`.json`. Once a fight has a file it keeps that file's name (found by the root WCID inside it, `find`): renaming the
holder changes the name inside, not the file's, so git sees a change, not a delete and a new file. A fight whose holder
is deleted leaves its file as it was: nothing deletes a fight file but him; a file whose root is no weenie of the
project is passed by on opening and still serves "From a fight file…".

**Opening a fight** (`kept`): the records of this machine (`links.load_made`) with each fight file's laid over them -
**the file wins** where both have a record for a weenie (the file is what git carries, the
machine's record is then a cache). A file is trusted only while every one of its weenies' SQL is what that weenie's
file in the project now holds (CRLF read as LF, a BOM passed by): a file changed by hand since, or gone, means its
records are not used, the tab says which file and why on a line of its own (`HAND_CHANGED`), and the fight opens as
before, from this machine's records alone.

**From a fight file…** (`make`, `insert`): the file read (`load`; from the project's Fights folder or any folder: a
shipped starter is read the same way, read-only, `load` and `listing` taking any folder), its names changed from the
fight's name to the new one - as typed, and as the stem of its signals (`identity.camel`: "Pit Arena" -> "PitArena") -
through `saved.plan`'s find-and-replace pairs, every weenie under a new WCID from the project's ranges
(`saved.prepare`), and each node held as saved (no question per node: Base ACE's by number, the project's made again). **A placeholder is made again from its
SQL** (`saved.AS_SAVED`, then marked a placeholder of the draft, `Draft.stubs`), every emote it had kept - a wave's
reports, the boss's death and its whens - where a saved encounter makes a fresh one by its name and carries only its
signal actions (found making the starters, `fightstarters.py`, whose creatures are all
placeholders: made fresh, the boss's whens were lost).
`saved.insert` puts it in the draft, one Undo step, nothing written until Save, and moves every record's WCIDs - its
group, the boss, the way on, the Hot Spot's fight - to the new numbers (`saved.moved`, so "New from a saved encounter…"
on a fight does the same); this then keeps the reports, which `saved.insert` empties, so the new fight opens "In order" as the old one did. The test levers come only with
the tick "with its test levers" (`levers`); left out, their weenies and records are not made at all. What starts it
(`fightstarts.py`) comes with it: the gate's record, its event generator and helper in the tree, and the lever that
starts it written beside the tree as the test levers are (never left out: it is the fight's own), renamed as the rest
(the way on's door clicked through, `fightclick.py`, is carried the same way);
Where, on the holder's record, comes as it was (a copy stands in the same landblock until "Change…").

No ACE mechanic is used here: this writes no emote and no property of its own; the weenies are those of the fight.
"""
import copy
import json
import os

from .. import projectfolders as PF
from ..weenie import sqlread
from ..weenie.identity import camel, safe_filename
from . import fightgate as FGATE
from . import fightstarts as FSTART
from . import fightsteps as FST
from . import draft as D
from . import links as lk
from . import saved as sv
from . import templates as tm

FORMAT = 3
KIND = "fight"
EXT = ".json"
HAND_CHANGED = ("The fight file {file} was written before {what} changed (by hand, in the weenie editor, or by another "
                "program): its records are not used, and the fight shows as this machine's records give it. Save the fight to write it again.")
UNREADABLE = "The fight file {file} could not be read ({why}): this machine's records are used."
NOT_A_FIGHT = "{file} is not a fight file (a saved encounter, or another file): pick a file from a Fights folder."


def folder(project):
    """The project's Fights folder (`projectfolders.FIGHTS`, beside the kinds' folders), or None with no folder.
    Not made here: the first fight file written makes it."""
    return PF.folder_for(project, PF.FIGHTS) if project is not None else None


OUTSIDE = ("The fight file {file} is outside the folder GitHub's Upload sends ({root}), so it would not go up with the "
           "project. To mend it, assign the folder that holds \"sql\" ({ace}) to the project.")


def outside_root(project, path):
    """Whether `path` lies outside the project's root (`projectfolders.root_of`), the folder GitHub's Upload sends: a
    project whose assigned folders are all inside `sql` has its Fights folder, beside `sql`, outside it (K214)."""
    root = PF.root_of(project) if project is not None else None
    if root is None or not path:
        return False
    top = os.path.normcase(os.path.abspath(root)).rstrip(os.sep)
    there = os.path.normcase(os.path.abspath(path))
    return there != top and not there.startswith(top + os.sep)


def outside_words(project, path):
    """The sentence Problems shows for a fight file written outside the root, or "" when it is inside."""
    if not outside_root(project, path):
        return ""
    ace = PF.ace_root(project)
    return OUTSIDE.format(file=os.path.join(PF.FIGHTS, os.path.basename(path)), root=PF.root_of(project),
                          ace=ace or os.path.dirname(os.path.dirname(os.path.abspath(path))))


def path_for(name, where):
    base = safe_filename(name)
    if not base:
        raise ValueError("The fight has no name to name its file by.")
    return os.path.join(where, base + EXT)


def listing(where):
    """[(path, Saved or the reason it could not be read)] of the fight files in a folder, by file name. Any folder: the
    project's Fights folder, or one shipped with the toolkit (read only)."""
    try:
        names = sorted((n for n in os.listdir(where) if n.lower().endswith(EXT)), key=str.casefold) if where else []
    except OSError:
        return []
    out = []
    for n in names:
        path = os.path.join(where, n)
        try:
            s = sv.load(path)
            out.append((path, s if s.fight else NOT_A_FIGHT.format(file=n)))
        except ValueError as err:                    # saved.NewerError among them: said, nothing made
            out.append((path, str(err)))
    return out


def load(path):
    """The fight file's `saved.Saved`. ValueError (`saved.NewerError` for a newer format) when it is not one."""
    s = sv.load(path)
    if not s.fight:
        raise ValueError(NOT_A_FIGHT.format(file=os.path.basename(path)))
    return s


def find(where, root):
    """The path of the fight file in `where` whose root is this WCID, or None."""
    for path, s in listing(where):
        if not isinstance(s, str) and s.root == root:
            return path
    return None


# ---- writing ------------------------------------------------------------------------------------

def collect(d, enc, root, project_folders, project="", made=None, stubs=()):
    """The fight file's `Saved` for the tree under `root` (module docstring): `saved.collect`'s, no time of saving, and
    the fight's test levers (records `test_only` whose group is the root), the lever that starts it, if any (a
    `fightstarts` record of the root), its way in's portal or door and key (`fightgate` records of the root, placed or
    handed out by him), and the way on's door clicked through, if any (`fightcredit.WAY_DOOR`, `fightclick.py`): no
    generator row makes them; after the tree, by WCID."""
    made = d.made_by if made is None and d is not None else (made or {})
    part = enc.part(root)
    name = (d.name_of(root) if d is not None else "") or (part.name if part is not None else "") or str(root)
    s = sv.collect(d, enc, root, project_folders, name, project, made=made, stubs=stubs)
    s.saved, s.fight, s.version = "", True, FORMAT
    have = {w["wcid"] for w in s.weenies}
    for wcid in sorted(made):
        rec = made[wcid]
        if wcid in have or not isinstance(rec, dict) or rec.get("group") != root:
            continue
        placed = (rec.get("template") in (FSTART.KEY, FGATE.KEY)
                  or (rec.get("template"), rec.get("role")) == ("credit", "way on door"))
        if not rec.get("test_only") and not placed:     # the start's lever, the way in, the door clicked through
            continue
        if d is not None and wcid in d.weenies:
            sql, wtype = d.sql_of(wcid), d.weenies[wcid].type
        else:
            p = enc.part(wcid)
            if p is None or not lk.within(p.path, project_folders):
                continue
            sql, wtype = sqlread.read_text(p.path)[0], p.type
        s.weenies.append({"wcid": wcid, "kind": sv.kind_of_sql(sql, wtype), "sql": sql,
                          "made_by": copy.deepcopy(rec), "stub": False, "test_only": bool(rec.get("test_only"))})
    return s


def blob(s):
    weenies = []
    for w in s.weenies:
        item = {"wcid": w["wcid"], "kind": w["kind"], "sql": w["sql"].split("\n"), "made_by": w.get("made_by"),
                "stub": bool(w.get("stub"))}
        if w.get("test_only"):
            item["test_only"] = True
        weenies.append(item)
    return {"version": FORMAT, "kind": KIND, "name": s.name, "project": s.project, "root": s.root,
            "weenies": weenies, "events": s.events, "refs": s.refs,
            "ref_kinds": {str(k): v for k, v in s.ref_kinds.items()}}


def text(s):
    """The file's text: canonical, so the same fight always gives the same bytes."""
    return json.dumps(blob(s), indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def change(d, enc, root, project, project_folders, stubs=()):
    """The fight file as one more file of the draft's write (`Draft.also`): [Change], or [] when the fight does not
    qualify for "In order", the project has no folder, or the file on disk already holds these bytes."""
    if enc is None or root is None or enc.part(root) is None or not FST.qualifies(enc, root, d.made_by):
        return []
    where = folder(project)
    if not where:
        return []
    s = collect(d, enc, root, project_folders, getattr(project, "name", "") or "", stubs=stubs)
    path = find(where, root) or path_for(s.name, where)
    body = text(s)
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            if fh.read() == body:
                return []
    except (OSError, UnicodeDecodeError):
        pass
    return [D.Change(D.FIGHT, path, body, None, s.name)]


# ---- opening ------------------------------------------------------------------------------------

def _disk_sql(path):
    try:
        return sqlread.read_text(path)[0]
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def stale(s, enc):
    """The weenies of a fight file whose file in the project no longer holds its SQL: [words], none when it stands."""
    out = []
    for w in s.weenies:
        part = enc.part(w["wcid"]) if enc is not None else None
        if part is None or not part.path:
            out.append(f"{w['wcid']} (no longer in the project)")
        elif _disk_sql(part.path) != w["sql"]:
            out.append(os.path.basename(part.path))
    return out


def kept(project, enc, made):
    """This machine's records `made` with the project's fight files' laid over them, the file winning (module
    docstring): ({WCID: record}, [(the file's root WCID, line)]). A fight's tab shows only the line whose root is
    its own; Problems lists them all. A file whose root is not in the project is passed by."""
    out = dict(made or {})
    lines = []
    where = folder(project)
    if not where or enc is None:
        return out, lines
    for path, s in listing(where):
        name = os.path.basename(path)
        if isinstance(s, str):
            lines.append((None, UNREADABLE.format(file=name, why=s)))
            continue
        if enc.part(s.root) is None:
            continue
        gone = stale(s, enc)
        if gone:
            lines.append((s.root, HAND_CHANGED.format(file=name, what=", ".join(gone[:3]) + (" and more" if len(gone) > 3 else ""))))
            continue
        for w in s.weenies:
            if w.get("made_by"):
                out[w["wcid"]] = copy.deepcopy(w["made_by"])
    return out, lines


# ---- From a fight file… ---------------------------------------------------------------------------

def rules(old, new):
    """The find-and-replace pairs that rename a fight: its name as typed, and as its signals' stem."""
    out = []
    for f, r in ((str(old).strip(), str(new).strip()), (camel(old), camel(new))):
        if f and f != r and (f, r) not in out:
            out.append((f, r))
    return out


def levers(s):
    """How many test levers the file holds."""
    return sum(1 for w in s.weenies if w.get("test_only"))


def without_levers(s):
    """The file's fight with its test levers left out: their weenies and records not made."""
    out = copy.copy(s)
    out.weenies = [w for w in s.weenies if not w.get("test_only")]
    return out


def make(s, name, d, enc, project_folders, with_levers=False, stock=None):
    """The `saved.Plan` of the fight in the file made again as `name` (nothing changed yet). ValueError when there is
    no name or no WCID left; the plan's `collisions` say a signal or event already taken."""
    name = str(name or "").strip()
    if not name:
        raise ValueError("Give the new fight a name.")
    src = s if with_levers else without_levers(s)
    prep = sv.prepare(src, d, enc, project_folders, stock)
    held = {a.old: sv.Choice(sv.AS_SAVED) for a in prep.asked if a.saved_how == sv.STUB}   # a placeholder as saved
    return sv.plan(prep, rules(s.name, name), held)


def insert(d, plan):
    """Put the plan into the draft (run by `Draft.apply`: one Undo step), the tree's start the new holder; then every
    record of the new weenies made again from the file's, its names changed and each WCID in it moved to the new
    number (module docstring). Returns sentences."""
    said = sv.insert(d, plan)
    for item in plan.saved.weenies:                 # a placeholder made again from its SQL is still a placeholder
        new = plan.wcids.get(item["wcid"])
        if item.get("stub") and new in d.weenies and new in d.new:
            d.stubs[new] = "creature" if d.weenies[new].type in tm.CREATURE_TYPES else "item"
    for new, rec in plan.prepared.made_by.items():
        d.made_by[new] = sv.moved(sv._replace_values(copy.deepcopy(rec), plan.rules), plan.wcids)
    said[0] = said[0].replace("From the saved encounter", "From the fight file", 1)
    return said
