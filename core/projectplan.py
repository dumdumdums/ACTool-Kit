"""A project's Plan: the weenies it needs, laid out before they are built, in one file.

The Plan is a list of rows, kept in `Plan.json` at the top of the project's
own folder (`path_of`: `core.projectfolders.root_of`, the folder a GitHub project sends, so
the plan travels with it). It is the toolkit's own file: the server never reads it, and
nothing in it is an ACE mechanic.

* **A weenie row** (`WeenieRow`): its WCID, Name, Kind (one of the project's kinds,
  `core.projects.KINDS`), Starts from (a weenie's WCID, `BLANK` for a blank placeholder,
  or None, not picked yet), Note, the nine needs as ticks (`NEEDS`), Group, Where (typed
  text), Level (a typed whole number, for creatures), Tested in game and Completed; and
  what Make wrote (`made_as`, a fingerprint, written only when there is one), so the Plan
  can tell the file is still that placeholder ("Home and Plan", piece 5). Whether each need
  is there is never kept: it is worked out from the files (`core.planfacts`).
* **An other-things row** (`OtherRow`): its Kind (`OTHER_KINDS`), a name or number as
  typed, Group, Note and Completed.
* One notes text, any length, and the groups in their order. A row is in one group or
  none; a group named by a row is in the list.

**The rules** are pure and live on `Plan`, with nothing read from disk:

* A WCID is in the plan once (`add`, `set_wcid` refuse a second).
* A row's WCID may be changed until the row is made (`set_wcid`). Made is worked out,
  never saved: a weenie file with that WCID is in the project (`Projects.made_wcids`,
  its scans; a reference file is not one).
* Remove takes a row out of the plan and nothing else: no file is touched, ever.
* Adding N rows takes the project's next N free WCIDs (`add_new`), all or none.

**What a plan holds** (`Projects.planned_by`, `core.projectsurvey.Survey`): a planned WCID
that is not made is taken, for every project, by every "next free" and every count of a
range's used numbers. Read where the survey is built - on whichever thread asks for it,
the window's in practice - since Plan.json is small: each file is read once and kept
with its size and modification time, read again only when those change, and the survey
is built again when a plan is saved (`Projects.save_plan`) or a folder is read again. A
Plan.json changed outside the toolkit (Get the latest) is seen at the next read of the
project's folders.

**Kept, never lost.** A key this toolkit does not know - at the top, in a row, a need,
a kind - is kept as it was read and written back, so a newer toolkit's file survives an
older one. **A Plan.json that cannot be read is never written over**: `load` gives a
plan marked `broken` (the reason in words) that holds nothing, and `save` refuses it
until the file is mended by hand or removed. Not moved aside as `projects.json` is: the
file travels with a GitHub project, and a moved copy would be a stray file in his repo
(a merge left half done, say, is mended where it is). A file with
one WCID in two rows is unreadable in that sense too.

A project with no Plan.json has an empty plan, and nothing is written until something
is added (`save` of an empty plan with no file writes nothing). A plan emptied by
Remove is written empty, never deleted.
"""
import json
import os
from dataclasses import dataclass, field

from . import safewrite
from .projectmodel import KINDS, MAX_WCID, ProjectError, kind_name

FILE_NAME = "Plan.json"
VERSION = 1
NEEDS = ("Look", "Icon", "Emotes", "Generator", "Placed", "Loot", "Recipe", "Quest", "Event")
OTHER_KINDS = ("Quest row", "Event", "Recipe", "Landblock", "Treasure table")
BLANK = "blank"                    # Starts from: a blank placeholder

_TOP = ("version", "notes", "groups", "weenies", "others")
_WEENIE_KEYS = ("wcid", "name", "kind", "starts_from", "note", "needs", "group", "where", "level",
                "tested", "completed", "made_as")
_OTHER_KEYS = ("kind", "name", "group", "note", "completed")


class PlanError(ProjectError):
    """The text is a sentence for the user: what is wrong, and with what."""


@dataclass(eq=False)
class WeenieRow:
    wcid: int
    name: str = ""
    kind: str = ""
    starts_from: object = None     # a WCID, BLANK, or None (not picked yet)
    note: str = ""
    needs: list = field(default_factory=list)   # NEEDS ticked, in NEEDS order; words not known kept after
    group: object = None
    where: str = ""
    level: object = None           # a whole number, or None
    tested: bool = False
    completed: bool = False
    made_as: str = ""              # what Make wrote (`core.planfacts.fingerprint`), or "": "Placeholder" while the file is that
    extra: dict = field(default_factory=dict)   # keys this toolkit does not know, kept

    def needs_tick(self, need):
        return need in self.needs


@dataclass(eq=False)
class OtherRow:
    kind: str
    name: str = ""
    group: object = None
    note: str = ""
    completed: bool = False
    extra: dict = field(default_factory=dict)


def _wcid(value, what="WCID"):
    if isinstance(value, bool):
        raise PlanError(f"The {what} must be a whole number.")
    if isinstance(value, str):
        value = value.strip().replace(",", "")
        if not value.isdigit():
            raise PlanError(f"The {what} must be a whole number, not \"{value}\".")
        value = int(value)
    if not isinstance(value, int):
        raise PlanError(f"The {what} must be a whole number.")
    if not 1 <= value <= MAX_WCID:
        raise PlanError(f"The {what} must be between 1 and {MAX_WCID:,}.")
    return value


def _level(value):
    if value is None or value == "":
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text.lstrip("-").isdigit():
            raise PlanError(f"The Level must be a whole number, not \"{text}\".")
        return int(text)
    if isinstance(value, bool) or not isinstance(value, int):
        raise PlanError("The Level must be a whole number.")
    return value


def _starts(value):
    if value is None or value == "":
        return None
    if isinstance(value, str) and value.strip().casefold() == BLANK:
        return BLANK
    return _wcid(value, "Starts from WCID")


def _text(value, what):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PlanError(f"The {what} must be text.")
    return value


def _group(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise PlanError("A group's name must be text.")
    value = " ".join(value.split())
    return value or None


def _needs(value):
    if value is None:
        return []
    if not isinstance(value, (list, tuple, set)) or not all(isinstance(n, str) for n in value):
        raise PlanError("The needs must be a list of words.")
    got = list(dict.fromkeys(value))
    known = [n for n in NEEDS if n in got]
    return known + [n for n in got if n not in NEEDS]       # a newer toolkit's need kept


def _flag(value, what):
    if value is None:
        return False
    if not isinstance(value, bool):
        raise PlanError(f"{what} must be ticked or not.")
    return value


class Plan:
    """One project's plan, in hand. `broken` is a sentence when the file could not be read."""

    def __init__(self):
        self.weenies = []
        self.others = []
        self.groups = []
        self.notes = ""
        self.extra = {}
        self.broken = ""
        self.existed = False           # whether the file was there when read

    # ---- reading -------------------------------------------------------------
    def wcids(self):
        return {r.wcid for r in self.weenies}

    def row_of(self, wcid):
        return next((r for r in self.weenies if r.wcid == wcid), None)

    def empty(self):
        return not (self.weenies or self.others or self.groups or self.notes or self.extra)

    def held(self, made=()):
        """{WCID: row name} the plan holds: its rows' WCIDs that are not made (a broken plan
        was read as no rows, so holds nothing)."""
        made = set(made)
        return {r.wcid: r.name for r in self.weenies if r.wcid not in made}

    @staticmethod
    def is_made(row, made):
        """Whether the row is made: a weenie file with its WCID is in the project (`made`,
        the project's WCIDs, `Projects.made_wcids`)."""
        return row.wcid in made

    # ---- the rules -----------------------------------------------------------
    def _fit(self):
        if self.broken:
            raise PlanError(f"The plan cannot be changed: {self.broken}")

    def _take(self, wcid, row=None):
        wcid = _wcid(wcid)
        other = self.row_of(wcid)
        if other is not None and other is not row:
            raise PlanError(f"WCID {wcid} is already in the plan"
                            + (f" ({other.name})." if other.name else "."))
        return wcid

    def add(self, wcid, name="", kind="", **fields):
        """A new weenie row; a WCID already in the plan is refused."""
        self._fit()
        row = WeenieRow(self._take(wcid))
        self.weenies.append(row)
        try:
            self.set_fields(row, name=name, kind=kind, **fields)
        except PlanError:
            self.weenies.remove(row)
            raise
        return row

    def add_rows(self, count, next_free, **fields):
        """`count` new weenie rows, each on the next free WCID: `next_free(taken)` answers the
        lowest free number passing over `taken` (the plan's own and those just given), or None.
        All or none: when fewer are free nothing is added."""
        self._fit()
        taken, got = set(self.wcids()), []
        for _ in range(max(0, int(count))):
            n = next_free(set(taken))
            if n is None:
                raise PlanError(f"Only {len(got)} free WCID{'s' if len(got) != 1 else ''} left in the "
                                f"project's ranges: no row was added.")
            got.append(n)
            taken.add(n)
        return [self.add(n, **fields) for n in got]

    def set_fields(self, row, **fields):
        """Change a weenie row's fields (not its WCID: `set_wcid`)."""
        self._fit()
        for key, value in fields.items():
            if key == "name":
                row.name = _text(value, "Name")
            elif key == "kind":
                k = kind_name(value) if value else ""
                if k and k not in KINDS:
                    raise PlanError(f"\"{value}\" is not a kind of weenie: one of {', '.join(KINDS)}.")
                row.kind = k
            elif key == "starts_from":
                row.starts_from = _starts(value)
            elif key == "note":
                row.note = _text(value, "Note")
            elif key == "needs":
                row.needs = _needs(value)
            elif key == "group":
                row.group = self._group_in(value)
            elif key == "where":
                row.where = _text(value, "Where")
            elif key == "level":
                row.level = _level(value)
            elif key in ("tested", "completed"):
                setattr(row, key, _flag(value, "Tested in game" if key == "tested" else "Completed"))
            else:
                raise PlanError(f"A weenie row has no \"{key}\".")

    def tick(self, row, need, on=True):
        """Tick or untick one need of a weenie row."""
        self._fit()
        if need not in NEEDS:
            raise PlanError(f"\"{need}\" is not a need: one of {', '.join(NEEDS)}.")
        have = set(row.needs) - {need}
        if on:
            have.add(need)
        row.needs = _needs([n for n in NEEDS if n in have] + [n for n in row.needs if n not in NEEDS])

    def set_wcid(self, row, wcid, made=()):
        """Change a row's WCID: refused once the row is made, or to a WCID in another row."""
        self._fit()
        if self.is_made(row, made):
            raise PlanError(f"WCID {row.wcid} is made (its weenie file is in the project): "
                            "its WCID cannot be changed here.")
        row.wcid = self._take(wcid, row)

    def carry(self, old, new):
        """A weenie's file went from WCID `old` to `new` (Rename…, or Save on a changed WCID): the row
        with `old` takes `new`, every other field kept (Note, needs, Group, Where, Level, Tested in game,
        Completed, `made_as`), and each row that Starts from `old` now starts from `new`. A row already
        holding `new` is not touched and the `old` row stays on `old` (neither row is lost or merged: a
        sentence says so). Returns the sentence for the status line, "" when the plan had nothing of
        `old`. Not saved: the caller saves."""
        self._fit()
        old, new = _wcid(old), _wcid(new)
        if old == new:
            return ""
        row, clash = self.row_of(old), self.row_of(new)
        starts = [r for r in self.weenies if r.starts_from == old]
        if row is None and not starts:
            return ""
        for r in starts:
            r.starts_from = new
        said = []
        if row is not None:
            if clash is not None:
                said.append(f"Plan: WCID {new} is already a row ({clash.name or 'no name'}), so the row for "
                            f"{old} stays on {old}")
            else:
                row.wcid = new
                said.append(f"Plan row {old} is now {new}")
        if starts:
            said.append(f"{len(starts)} row{'' if len(starts) == 1 else 's'} that started from {old} now "
                        f"start{'s' if len(starts) == 1 else ''} from {new}")
        return "; ".join(said)

    def remove(self, row):
        """Take a row out of the plan. No file is touched."""
        self._fit()
        if row in self.weenies:
            self.weenies.remove(row)
        elif row in self.others:
            self.others.remove(row)

    def add_other(self, kind, name="", **fields):
        self._fit()
        row = OtherRow(self._other_kind(kind))
        self.others.append(row)
        try:
            self.set_other(row, name=name, **fields)
        except PlanError:
            self.others.remove(row)
            raise
        return row

    @staticmethod
    def _other_kind(kind):
        want = " ".join(str(kind).split()).casefold()
        k = next((o for o in OTHER_KINDS if o.casefold() == want), None)
        if k is None:
            raise PlanError(f"\"{kind}\" is not a kind of other thing: one of {', '.join(OTHER_KINDS)}.")
        return k

    def set_other(self, row, **fields):
        self._fit()
        for key, value in fields.items():
            if key == "kind":
                row.kind = self._other_kind(value)
            elif key == "name":
                if isinstance(value, int) and not isinstance(value, bool):
                    value = str(value)
                row.name = _text(value, "name")
            elif key == "group":
                row.group = self._group_in(value)
            elif key == "note":
                row.note = _text(value, "Note")
            elif key == "completed":
                row.completed = _flag(value, "Completed")
            else:
                raise PlanError(f"An other-things row has no \"{key}\".")

    def set_notes(self, text):
        """The plan's notes text (a scratch pad, any length)."""
        self._fit()
        self.notes = _text(text, "notes")

    # ---- groups --------------------------------------------------------------
    def _find_group(self, name):
        want = name.casefold()
        return next((g for g in self.groups if g.casefold() == want), None)

    def _group_in(self, name):
        """A row's group: none, or a group of the list (added at its end when new)."""
        name = _group(name)
        if name is None:
            return None
        have = self._find_group(name)
        if have is None:
            self.groups.append(name)
            return name
        return have

    def add_group(self, name):
        self._fit()
        name = _group(name)
        if name is None:
            raise PlanError("A group needs a name.")
        if self._find_group(name) is not None:
            raise PlanError(f"There is a group called \"{name}\" already.")
        self.groups.append(name)
        return name

    def rename_group(self, old, new):
        self._fit()
        old, new = self._find_group(_group(old) or ""), _group(new)
        if old is None:
            raise PlanError("There is no such group.")
        if new is None:
            raise PlanError("A group needs a name.")
        same = self._find_group(new)
        if same is not None and same != old:
            raise PlanError(f"There is a group called \"{new}\" already.")
        self.groups[self.groups.index(old)] = new
        for r in self.weenies + self.others:
            if r.group == old:
                r.group = new

    def move_group(self, name, index):
        """Put a group at `index` in the order."""
        self._fit()
        name = self._find_group(_group(name) or "")
        if name is None:
            raise PlanError("There is no such group.")
        self.groups.remove(name)
        self.groups.insert(max(0, min(int(index), len(self.groups))), name)

    def remove_group(self, name):
        """Take a group out; its rows stay in the plan, in no group."""
        self._fit()
        name = self._find_group(_group(name) or "")
        if name is None:
            return
        self.groups.remove(name)
        for r in self.weenies + self.others:
            if r.group == name:
                r.group = None

    # ---- the file ------------------------------------------------------------
    def to_json(self):
        out = {"version": max(VERSION, self.extra.get("version", VERSION))
               if isinstance(self.extra.get("version"), int) else VERSION,
               "notes": self.notes, "groups": list(self.groups),
               "weenies": [_weenie_out(r) for r in self.weenies],
               "others": [_other_out(r) for r in self.others]}
        out.update({k: v for k, v in self.extra.items() if k not in _TOP})
        return out

    def text(self):
        return json.dumps(self.to_json(), indent=2, ensure_ascii=False) + "\n"


def _weenie_out(r):
    out = {"wcid": r.wcid, "name": r.name, "kind": r.kind, "starts_from": r.starts_from, "note": r.note,
           "needs": list(r.needs), "group": r.group, "where": r.where, "level": r.level,
           "tested": r.tested, "completed": r.completed}
    if r.made_as:
        out["made_as"] = r.made_as
    out.update({k: v for k, v in r.extra.items() if k not in _WEENIE_KEYS})
    return out


def _other_out(r):
    out = {"kind": r.kind, "name": r.name, "group": r.group, "note": r.note, "completed": r.completed}
    out.update({k: v for k, v in r.extra.items() if k not in _OTHER_KEYS})
    return out


def from_json(data):
    """A Plan from the file's JSON; PlanError when it is not a plan this toolkit can keep."""
    if not isinstance(data, dict):
        raise PlanError("it is not a plan (no list of rows at its top).")
    plan = Plan()
    plan.extra = {k: v for k, v in data.items() if k not in _TOP or k == "version"}
    plan.notes = _text(data.get("notes"), "notes")
    groups = data.get("groups") or []
    if not isinstance(groups, list):
        raise PlanError("its groups are not a list.")
    for g in groups:
        g = _group(g)
        if g is not None and plan._find_group(g) is None:
            plan.groups.append(g)
    weenies, others = data.get("weenies") or [], data.get("others") or []
    if not isinstance(weenies, list) or not isinstance(others, list):
        raise PlanError("its rows are not a list.")
    for i, d in enumerate(weenies, 1):
        if not isinstance(d, dict):
            raise PlanError(f"weenie row {i} is not a row.")
        try:
            wcid = _wcid(d.get("wcid"))
        except PlanError as e:
            raise PlanError(f"weenie row {i}: {e}") from None
        if plan.row_of(wcid) is not None:
            raise PlanError(f"WCID {wcid} is in it twice.")
        r = WeenieRow(wcid, extra={k: v for k, v in d.items() if k not in _WEENIE_KEYS})
        try:
            r.name = _text(d.get("name"), "Name")
            r.kind = _text(d.get("kind"), "Kind")      # a kind this toolkit does not know is kept
            r.starts_from = _starts(d.get("starts_from"))
            r.note = _text(d.get("note"), "Note")
            r.needs = _needs(d.get("needs"))
            r.group = plan._group_in(d.get("group"))
            r.where = _text(d.get("where"), "Where")
            r.level = _level(d.get("level"))
            r.tested = _flag(d.get("tested"), "Tested in game")
            r.completed = _flag(d.get("completed"), "Completed")
            made_as = d.get("made_as")
            r.made_as = made_as if isinstance(made_as, str) else ""     # not a fingerprint: only never "Placeholder"
        except PlanError as e:
            raise PlanError(f"weenie row {i} (WCID {wcid}): {e}") from None
        plan.weenies.append(r)
    for i, d in enumerate(others, 1):
        if not isinstance(d, dict):
            raise PlanError(f"other row {i} is not a row.")
        try:
            name = d.get("name")
            r = OtherRow(_text(d.get("kind"), "Kind"),     # kept as read, known or not
                         str(name) if isinstance(name, int) and not isinstance(name, bool) else _text(name, "name"),
                         plan._group_in(d.get("group")), _text(d.get("note"), "Note"),
                         _flag(d.get("completed"), "Completed"),
                         {k: v for k, v in d.items() if k not in _OTHER_KEYS})
        except PlanError as e:
            raise PlanError(f"other row {i}: {e}") from None
        plan.others.append(r)
    return plan


def load(path):
    """The plan in `path`: empty when there is no file, `broken` when it cannot be read."""
    if path is None or not os.path.isfile(path):
        return Plan()
    try:
        with open(path, encoding="utf-8-sig") as fh:
            plan = from_json(json.load(fh))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        plan = Plan()
        why = str(e) if isinstance(e, PlanError) else (
            "it is not valid JSON." if isinstance(e, json.JSONDecodeError) else
            f"it cannot be read ({getattr(e, 'strerror', None) or e}).")
        plan.broken = f"{os.path.basename(path)} cannot be read: {why} It is left as it is."
    plan.existed = True
    return plan


def save(path, plan):
    """Write the plan to `path` safely (`core.safewrite`). Refused (PlanError) for a broken
    plan, or onto a file there that cannot be read. An empty plan with no file writes
    nothing. Returns whether a file was written."""
    if path is None:
        raise PlanError("The project has no folder to keep its plan in.")
    if plan.broken:
        raise PlanError(f"The plan is not saved: {plan.broken}")
    there = os.path.isfile(path)
    if not there and plan.empty():
        return False
    on_disk = load(path) if there else None
    if on_disk is not None and on_disk.broken:
        raise PlanError(f"The plan is not saved: {on_disk.broken}")
    safewrite.write_text(path, plan.text())
    plan.existed = True
    return True


def path_of(project):
    """Plan.json at the top of the project's own folder (`root_of`), or None with no folder."""
    from . import projectfolders
    root = projectfolders.root_of(project)
    return os.path.join(root, FILE_NAME) if root else None


class Cache:
    """Plans read once and kept with the file's size and modification time."""

    def __init__(self):
        self._kept = {}

    def get(self, path):
        if path is None:
            return Plan()
        try:
            st = os.stat(path)
            sig = (st.st_size, st.st_mtime_ns)
        except OSError:
            sig = None
        kept = self._kept.get(path)
        if kept is not None and kept[0] == sig:
            return kept[1]
        plan = load(path)
        self._kept[path] = (sig, plan)
        return plan


def add_new(plan, projects, name, count, kind=None, **fields):
    """`count` new rows on project `name`'s next free WCIDs (of `kind`'s band when it has
    one), passing over what every plan and the project's files hold: all or none."""
    return plan.add_rows(count, lambda taken: projects.next_free(name, taken=taken, kind=kind or None),
                         kind=kind or "", **fields)
