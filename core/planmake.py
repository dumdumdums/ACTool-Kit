"""Make: a Plan row written as a weenie file, to edit later ("Home and Plan", piece 3). No Qt here: the Plan tab
(`panels/plan/view.py`) asks, and says what came of it.

**What a row is made from** is its Starts from (`core.projectplan.WeenieRow.starts_from`):

* **A weenie's WCID** is copied the way the New weenie window's Create copies one: read by that window's
  own reader (`core.weenie.newweenie.read_start`), given the row's Name (`trim_name`; a row with no Name
  keeps its source's), moved to the row's WCID by `Weenie.retarget`, its class name made as that window
  makes it (`identity.suggest_class_name("", wcid, name)`: `<WCID>-<NameInCamelCase>`, no underscores or
  spaces), the Template label written only where that window ticks it (`projectfolders.label_ticked`:
  Graphics), written by `WeenieWriter` with its EmoteScript copy (`emotefiles.write_pair`, as every
  weenie save). Plan.json keeps only the WCID, so where it is read from is looked for in the order of
  the "Start from…" window's ticks (`source_of`): this project's own file of that WCID, else one of his
  templates, else Base ACE's.
* **A blank placeholder** (`projectplan.BLANK`) is the encounter builder's stub, made by its own code
  (`core.encounter.templates.placeholder`, through a `Draft` over no folder that hands it the row's WCID):
  a creature stub for a row of Creatures or NPCs, an item stub for every other Kind and for a row with
  none (the builder has those two). It carries the Template "Placeholder", goes where
  the project keeps placeholders (the draft's own `path_of`, `projectfolders`), and is recorded as the
  builder records the stubs it writes (`core.encounter.stubs.record`), so it is "a placeholder still to
  make" until he saves the real weenie over it. **Its file is not a `.sql`**:
  the same folder and name ending `.placeholder` (`core.folderwalk.PLACEHOLDER`), so
  the toolkit reads and opens it as any weenie and ACE's import commands, which take only `*.sql`,
  do not; the weenie tab's first save of it writes the `.sql` and bins it (`panels/weenie/saving.py`).
  A row started from a real weenie is a `.sql` as before, and so are the encounter builder's own stubs.
* **Not picked yet** (None): not made; the tab names the row and asks him to choose first.

**Never over a file.** A row whose WCID a weenie file took meanwhile (`Projects.who_has`), or whose file
name is there already, is skipped and said; the file is written exclusively (`safewrite`, `exclusive`),
so a file that appears between the look and the write is not written over either. Each file written is
told to the project scans (`Projects.wrote`), so the row reads as made at once. The WCID question the
New weenie window asks (`check_wcid`) is not asked: the plan's WCIDs were the project's next free and
are held for it.

**What Make wrote is kept in the row** (`WeenieRow.made_as`, `core.planfacts.fingerprint` of the file just
written), so the Plan reads the row "Placeholder" for as long as the file is still exactly that (piece 5;
). The tab saves the plan after Make.

Where the work happens: on the window's thread, a row at a time, when he presses Make - one file read
(or one Base ACE entry) and one written per row.
"""
import os
from dataclasses import dataclass, field

from . import projectfolders as PF
from . import safewrite
from .folderwalk import PLACEHOLDER
from .projectmodel import CREATURES, NPCS, ProjectError
from .projectplan import BLANK

FILE, TEMPLATE, BASE = "file", "template", "base"
CREATURE_STUB_KINDS = (CREATURES, NPCS)      # every other Kind is made an item stub

NOT_PICKED = "what it starts from is not picked yet"
MADE_ALREADY = "it is made already"
NO_PROJECT = "no project is open"
NO_FOLDER = "project {name} has no folder to write it into"
TAKEN = "WCID {wcid} is taken: {file} has it"
THERE = "{file} is already there"
NO_SOURCE = "weenie {wcid} is not in this project, your templates or Base ACE"
NOT_READ = "weenie {wcid} cannot be read: {why}"
NO_NAME = "a blank placeholder needs a Name: type one in the row first"
NOT_WRITTEN = "{file} could not be written: {why}"


@dataclass
class Result:
    made: list = field(default_factory=list)        # [(row, path written)]
    unpicked: list = field(default_factory=list)    # [row] whose Starts from is not picked yet
    skipped: list = field(default_factory=list)     # [(row, why)] not made for another reason


def source_of(projects, name, wcid, templates=None):
    """(kind, key) to read Starts from weenie `wcid` from: (FILE, path) for this project's own file,
    (TEMPLATE, path) for one of his templates, (BASE, wcid) for Base ACE's; None when none has it.
    `templates`: `newweenie.template_rows`, when the caller has read them already."""
    from .weenie import newweenie
    wcid = int(wcid)
    own = next((i for i in projects.who_has(wcid) if i.project == name and not getattr(i, "reference", False)),
               None)
    if own is not None:
        return FILE, own.found.path
    rows = newweenie.template_rows(projects) if templates is None else templates
    tpl = next((path for w, _n, path, _k in rows if w == wcid), None)
    if tpl is not None:
        return TEMPLATE, tpl
    from . import baseace
    lib = baseace.library()
    if lib is not None and lib.has("weenies", wcid):
        return BASE, wcid
    return None


def _taken(projects, wcid):
    """The file that has `wcid` now (reference files aside), or None."""
    return next((i for i in projects.who_has(wcid) if not getattr(i, "reference", False)), None)


def _copy(projects, project, row, start, lookups):
    """Write the copy of `start` for `row`: (path, "") or (None, why)."""
    from .emotefiles import write_pair
    from .encounter.draft import STRING, TEMPLATE, set_prop
    from .weenie.identity import filename_for, suggest_class_name, trim_name
    from .weenie.newweenie import read_start
    from .weenie.sqlwrite import WeenieWriter
    kind, key = start
    text, w = read_start(projects, "base" if kind == BASE else "file", key)
    if text is None:
        return None, NOT_READ.format(wcid=row.starts_from, why=w)
    name = trim_name(row.name) or (w.name or "")
    w.set_name(name)
    if w.class_id != row.wcid:
        w.retarget(row.wcid)
    w.class_name = suggest_class_name("", row.wcid, name)
    writer = WeenieWriter(lookups)
    folder_kind = row.kind or PF.kind_of_sql(writer.write(w), w.type)
    now = next((str(r.get("value") or "") for r in w.tables.get(STRING, ()) if r.get("type") == TEMPLATE), "")
    if PF.label_ticked(folder_kind, now):      # as the New weenie window's answer ticks it: Graphics
        set_prop(w, STRING, TEMPLATE, PF.LABEL_OF[folder_kind])
    folder = PF.folder_for(project, PF.WEENIES, folder_kind)
    if folder is None:
        return None, NO_FOLDER.format(name=project.name)
    path = os.path.join(folder, filename_for(row.wcid, name))
    if os.path.exists(path):
        return None, THERE.format(file=os.path.basename(path))
    try:
        PF.make_folder(folder)
        write_pair(path, writer.write(w), getattr(w, "newline", "\n") or "\n", w.emotes, exclusive=True)
    except OSError as exc:
        return None, NOT_WRITTEN.format(file=os.path.basename(path), why=getattr(exc, "strerror", None) or exc)
    return path, ""


def stub_kind(row):
    """"creature" or "item": the encounter builder's stub a blank placeholder of this row is."""
    return "creature" if row.kind in CREATURE_STUB_KINDS else "item"


def placeholder_path(sql_path):
    """The blank placeholder's file for a weenie whose `.sql` would be `sql_path`: the same folder and
    name, its ending `PLACEHOLDER` ("900003 Harbour Master.placeholder")."""
    return os.path.splitext(sql_path)[0] + PLACEHOLDER


def _blank(projects, project, row, lookups):
    """Write the encounter builder's stub for `row`: (path, "") or (None, why)."""
    from .encounter import stubs, templates
    from .encounter.draft import Draft
    name = " ".join(str(row.name or "").split())
    if not name:
        return None, NO_NAME
    d = Draft(None, None, lookups, projects, own_project=project.name, by_kind=project)
    d.wcid_queue = [row.wcid]               # the row's own WCID, not the next free
    kind = stub_kind(row)
    templates.placeholder(d, None, name, kind)
    sql = d.path_of(row.wcid)
    path = placeholder_path(sql)
    for there in (path, sql):           # never beside the weenie's own .sql either
        if os.path.exists(there):
            return None, THERE.format(file=os.path.basename(there))
    try:
        PF.make_folder(os.path.dirname(path))
        safewrite.write_text(path, d.sql_of(row.wcid), "utf-8", "\n", exclusive=True)
    except OSError as exc:
        return None, NOT_WRITTEN.format(file=os.path.basename(path), why=getattr(exc, "strerror", None) or exc)
    stubs.record(project.name, [(path, row.wcid, name, kind)])
    return path, ""


def make(projects, name, rows, made=(), lookups=None):
    """Make each of `rows` (plan rows of project `name`) from its Starts from (module docstring).
    `made`: the WCIDs already made (`Projects.made_wcids`), passed over. A Result."""
    out = Result()
    try:
        project = projects.registry.get(name) if name else None
    except ProjectError:
        project = None
    made = set(made)
    templates = None
    for row in rows:
        if row.wcid in made:
            out.skipped.append((row, MADE_ALREADY))
            continue
        if row.starts_from is None:
            out.unpicked.append(row)
            continue
        if project is None:
            out.skipped.append((row, NO_PROJECT))
            continue
        if PF.root_of(project) is None and PF.ace_root(project) is None:
            out.skipped.append((row, NO_FOLDER.format(name=project.name)))
            continue
        other = _taken(projects, row.wcid)
        if other is not None:
            out.skipped.append((row, TAKEN.format(wcid=row.wcid, file=os.path.basename(other.found.path))))
            continue
        if row.starts_from == BLANK:
            path, why = _blank(projects, project, row, lookups)
        else:
            if templates is None:
                from .weenie.newweenie import template_rows
                templates = template_rows(projects)
            start = source_of(projects, project.name, row.starts_from, templates)
            if start is None:
                path, why = None, NO_SOURCE.format(wcid=row.starts_from)
            else:
                path, why = _copy(projects, project, row, start, lookups)
        if path is None:
            out.skipped.append((row, why))
            continue
        from .planfacts import fingerprint
        row.made_as = fingerprint(path)      # the tab saves it: the row reads "Placeholder" while the file is this
        projects.wrote(path)
        made.add(row.wcid)
        out.made.append((row, path))
    return out
