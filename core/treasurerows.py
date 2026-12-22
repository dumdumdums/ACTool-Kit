"""Explorer ▸ Treasure tables: the current project's wielded tables and death rows, each a row that
opens a "Treasure table" tab; and the treasure type a new table is offered, with the sentence saying
why (step 8 of the window's rebuild, piece 2, the drawing, "looks good", and Dec 3, "go").

In `core` because the window builds the Explorer's parts as it starts and opens the New treasure table
window itself (+ New ▸ Treasure table…, `core/treasurenew.py`): the shell imports no panel's code. The
Treasure tables panel offers the two groups as Content parts (`panels/treasure/meta.py`) and the tab as
its middle part "Treasure table" (`panels/treasure/tabletab.py`).

**What it lists**: two groups on one shelf, "Treasure tables" (`core/explorer.py`'s shelf): "Wielded
tables", the `.sql` files of the project's treasurewield folder, and "Death rows", those of its
treasuredeath folder, each under its folder. A row reads "5921 Pass Apple": the type, then the file's
name without the number ("05921 Pass Apple.sql", `treasuretables.file_name`; ACE's own "00093.sql"
reads "93"). The type is the number the file's name starts with; a file whose name has none is read
for it (a few kilobytes; 0 when it is not a treasure table). The groups are found, never made: with no
folder a group reads "(0)" and its line says + New makes it. Listed on screen, kept and listed again as
the Quest rows are (`core/questrows.py`, `RowFolder`, whose right click it shares: Open, Rename…,
Delete, and Duplicate, below).

**Duplicate**: a window "Duplicate wielded table" or "Duplicate
death row" (`core/dupnumber.py`) with the treasure type the copy takes, the next free one as New wielded
table and New death row offer it (`offer_type`) with its sentence, changeable, and refused with the reason
when the type is taken: by a table or row of the project's folder, of any project, or one of ACE's own
(a wielded type is also refused where it is a death type of ACE's, as `treasure_ids` counts it). OK opens
the copy as a Treasure table tab, new and not saved, as New treasure table's answer does (`start` "copy");
Save makes the file, "NNNNN Name.sql" under the new type. The original is not touched.

**The type offered** (`offer_type`, moved here from the panel so the New window and the panel give
the same sentences): as the whole Weenies panel offered a WCID before step 14, the current project's
next free type - wielded: in its treasure type range when it has one, else the Project panel's next
unused type (`Projects.next_id`), the one source, and that is the death types' only source - and with
no project, or no room, no type and why.
"""
import os
import re

from core import dupnumber
from core import projectfolders as PF
from core import questrows as QR
from core.weenie import treasuretables as tt

OWNER = "treasure"                    # the Treasure tables panel: a Treasure table tab is "treasure:<n>"
SHELF = "Treasure tables"
TAB = "Treasure table"
WIELDED, DEATH = "wielded", "death"
NEW = "Treasure table…"
MAX_BYTES = 1_000_000
DUP_TIP = "A copy of this {noun} under a new treasure type: opened as a tab, not saved until Save"
DUP_NONE = "No copy made."
DUP_FAILED = "No copy made: {why}."
WHY_TAKEN = "Treasure type {n} is already a {noun} {where}: pick another type."
_NUMBER = re.compile(r"\s*(\d+)\s*(.*)\Z", re.S)


def words(kind):
    """What the Explorer, the window and the tab call a kind of table."""
    if kind == DEATH:
        return dict(noun="death row", title="Death rows", tab=TAB, folder=PF.TREASUREDEATH, new=NEW,
                    where=f"{SHELF} ▸ Death rows")
    return dict(noun="wielded table", title="Wielded tables", tab=TAB, folder=PF.TREASUREWIELD, new=NEW,
                where=f"{SHELF} ▸ Wielded tables")


def folder_of(project, kind):
    """The project's folder for this kind of table (`projectfolders.TREASUREWIELD` or
    `TREASUREDEATH`), not made; None with no project or one with no folder."""
    if project is None:
        return None
    try:
        return PF.folder_for(project, PF.TREASUREDEATH if kind == DEATH else PF.TREASUREWIELD)
    except Exception:   # noqa: BLE001 - a project it cannot place has none
        return None


def type_of_file(path):
    """The first table's type in a file whose name gives none; 0 when it holds no treasure."""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return 0
        return tt.read_file(path)[0][0].treasure_type
    except Exception:   # noqa: BLE001 - not a treasure table: listed at 0
        return 0


def split_name(stem):
    """(type or None, the rest of the name) of a file's name without ".sql"."""
    m = _NUMBER.match(stem)
    if m is None:
        return None, stem.strip()
    return int(m.group(1)), m.group(2).strip()


def listing(folder):
    """([(folders, type, name, path)] of the `.sql` files in `folder` and under it, {folder: modified
    time} of every folder read)."""
    rows, stamps = QR.listing(folder)
    out = []
    for parts, _none, stem, path in rows:
        t, name = split_name(stem)
        if t is None:
            t, name = type_of_file(path), stem
        out.append((parts, t, name, path))
    return out, stamps


class TableFolder(QR.RowFolder):
    """One group of Explorer ▸ Treasure tables: the Explorer part, and a row's right click (Quest rows')."""
    kind = WIELDED
    owner = OWNER
    shelf = SHELF
    listing = staticmethod(listing)
    duplicates = True
    dup_tip = DUP_TIP

    def __init__(self, services):
        super().__init__(services)
        self.w = words(self.kind)
        self.title, self.opens = self.w["title"], self.w["tab"]
        self.ask_number = lambda *a: dupnumber.ask_number(None, *a)       # a suite answers for him

    def folder(self):
        return folder_of(self.project(), self.kind)

    def _held(self):
        """{type: where} of the types a copy may not take, for this kind: the folder's rows as read (the
        original's among them), every project's files, and ACE's own tables."""
        held = {}
        for _parts, t, _name, _p in (self.rows() or ()):
            held.setdefault(t, f"in this project's {self.w['title'].lower()} folder")
        survey = getattr(self.projects, "survey", None)
        if survey is not None:
            if self.kind == DEATH:
                got = set(survey.death_ids()) | tt.ace_death_types()
            else:
                got = set(survey.treasure_ids())
            for t in got:
                held.setdefault(t, "in a project or in ACE's own tables")
        return held

    def duplicate(self, path, host):
        """Duplicate: the treasure type asked in `core/dupnumber.py`'s window, offered as the New window
        offers it; the copy opened as a Treasure table tab, new and not saved. The tab id, or None with the
        line saying why."""
        file = os.path.basename(path)
        try:
            tables, _nl = tt.read_file(path)
            table = tables[0]
            if table.kind != self.kind:
                raise tt.TreasureError(f"it holds a {table.kind} table, not a {self.w['noun']}")
        except Exception as exc:   # noqa: BLE001 - said, nothing made
            host.say(DUP_FAILED.format(why=f"{file} could not be read ({exc})"))
            return None
        own = table.treasure_type
        offer, said = offer_type(self.projects, self.kind)
        held = self._held()

        def taken(n):
            return WHY_TAKEN.format(n=n, where=held[n], noun=self.w["noun"]) if n in held else ""
        t = self.ask_number(self.w["noun"], "Treasure type", f"{self.w['noun']} {own} ({file})", offer, said, taken)
        if t is None:
            host.say(DUP_NONE)
            return None
        p = self.project()
        return host.open_item(self.owner, "", new={"kind": self.kind, "start": "copy", "from": path, "type": t,
                                                   "said": said if t == offer else "",
                                                   "project": p.name if p is not None else ""}, part=self.opens)


class WieldedFolder(TableFolder):
    """Explorer ▸ Treasure tables ▸ Wielded tables."""
    kind, shelf_at = WIELDED, 0


class DeathFolder(TableFolder):
    """Explorer ▸ Treasure tables ▸ Death rows."""
    kind, shelf_at = DEATH, 1


# ---- the type a new table is offered (moved from the panel: the New window says it too) -----------
def range_said(projects, project, got):
    held = [r for n, r in projects.treasure_range_of(got) if n == project.name]
    return (f"{got} is the next free type in {project.name}'s treasure range"
            + (f" {held[0].text()}." if held else "."))


def offer_type(projects, kind):
    """(type or None, a sentence) for a new table or row of `kind` ("wielded" or
    "death"), as the whole Weenies panel offered a WCID before step 14: the current
    project's next free type (wielded: in its treasure type range when it has one, else
    the Project panel's next unused type, `Projects.next_id`, the one source - and that
    is the death types' only source, past ACE's own 275 and every project's file);
    with no project, or no room, no type, and why."""
    name = projects.current() if projects is not None else None
    project = projects.registry.find(name) if name else None
    if project is None:
        return None, (f"No type is offered because no project is current: pick one in the "
                      f"Project menu to be offered its next unused {kind} type.")
    if kind == "wielded" and project.treasure_ranges:
        got = projects.next_treasure_id(project.name)
        if got is None:
            return None, f"No type is offered: project {project.name}'s treasure type ranges are full."
        return got, range_said(projects, project, got)
    got = projects.next_id(kind) if hasattr(projects, "next_id") else None
    if got is None:
        return None, f"No type is offered: there is no next unused {kind} type to give."
    if kind == "death":
        return got, (f"Type {got} is the next unused death type, past every one ACE's own death "
                     "tables and a project's files hold (death types have no ranges).")
    return got, (f"Type {got} is the next unused wielded type ({project.name} has no treasure type range: on the "
                 f"Project tab, under Ranges, choose Treasure types and press Add a range… to give it "
                 "one).")


NO_TYPE_BOX = " The Treasure type box shows 0: type one before saving."


def range_words(projects, project_name, kind, t):
    """(the projects other than `project_name` whose treasure type range holds `t`, whether `t` is
    outside `project_name`'s own ranges while it has some). Death types have no ranges: ([], False)."""
    if projects is None or kind != WIELDED:
        return [], False
    others = sorted({n for n, _r in projects.treasure_range_of(t) if n != project_name})
    project = projects.registry.find(project_name) if project_name else None
    outside = bool(project is not None and project.treasure_ranges
                   and not any(t in r for r in project.treasure_ranges))
    return others, outside


def type_line(projects, project_name, kind, t):
    """The line under a tab's Treasure type box: the type and its range, in words."""
    if t <= 0:
        return "A treasure type has to be a positive whole number: type one in the box."
    if kind == DEATH:
        if t in tt.ace_death_types():
            return (f"{t} is one of ACE's own death types: saving this row replaces it on the server for "
                    "every creature that uses it. Death types have no ranges.")
        return f"Death type {t}. Death types have no ranges."
    others, outside = range_words(projects, project_name, kind, t)
    if others:
        return f"⚠ Type {t} is inside the treasure type range of {', '.join(others)}: see Problems."
    project = projects.registry.find(project_name) if projects is not None and project_name else None
    if project is None:
        return f"Wielded type {t}. No project: nothing to check it against."
    if outside:
        return f"Type {t} is outside {project.name}'s treasure type ranges."
    held = [r for n, r in projects.treasure_range_of(t) if n == project.name]
    if held:
        return f"Type {t} is in {project.name}'s treasure type range {held[0].text()}."
    return (f"Type {t}. {project.name} has no treasure type range: on the Project tab, under Ranges, choose Treasure "
            f"types and press Add a range… to give it one.")
