"""A base weenie made from the model shown in the Appearance editor (item 25 of
walkthrough: "Add a way to create a base weenie from the base model in use. It is a copy of the
first base weenie that uses the same base model ... It takes the project's next free wcid, in the
right band if the project is split into bands, otherwise the next free in the project's range, and
follows the item 8 class name format. It is written to the project's folder straight away, with the
clothing base, movement table and other model-linked values set, then opens as a Weenie tab").

**Which weenie.** A Base ACE weenie "uses" a model when its Setup (PropertyDataId 1) is that model's
Setup. "First" is the lowest WCID among them, read from the Appearance editor's own library rows
(`core.weenie.appearance.base_rows`: one row a Base ACE weenie in its own look, sorted by WCID), so no
second list is kept: `first_using`.

**What it carries.** The new weenie is the whole Base ACE weenie, copied: every row it has, so the
values tied to its model arrive with it. Which those are was read in ACE: the Setup, MotionTable, SoundTable, PhysicsEffectTable, CombatTable,
ClothingBase and PaletteBase (PropertyDataId 1, 2, 3, 22, 4, 7, 6), DefaultScale (PropertyFloat 39;
`WorldObject_Properties.cs:919-923`, sent as ObjScale, `WorldObject_Networking.cs:348-358`), and the
anim part, palette and texture map rows, indexed by the Setup's parts (`Creature_Networking.cs:128-140`).
`model_values` reads them; `make` checks the file written holds the same as the Base ACE weenie
(and refuses, writing nothing, when it would not), and says which it carries. Nothing of the look
built in the editor goes on it: applying that stays the editor's Save (`apptab.py`).

**Its number, name and file.** The WCID is the current project's next free one for the weenie's kind
(`Projects.next_free` / `next_free_said`: its band when the project has one of that kind, else the
ranges' next free), worked out again at the moment of making it from the files on disk, as the NPC
Builder's Save does (`core.npc.save_new`); a number some file in the folder is already named for is
passed by, never written over. Its Name stays the Base ACE weenie's; its class name is made by the one
function that makes class names today (`identity.suggest_class_name`, as the New weenie window and
Save as… call it). It is written into the project's folder for its kind with the weenie writer every
save uses (`WeenieWriter`, canonical), only when it reads back the same, through the safe write with
its EmoteScript copy (`emotefiles.write_pair`, `exclusive`), and every panel is told (`Projects.wrote`).

Where the work happens: on screen, when he presses the button. `offer` reads one Base ACE weenie from
the library (a few milliseconds) and is kept per WCID by the caller; `make` writes one file.
"""
import os

from core.weenie import appearance as looks

DID, FLOAT = "weenie_properties_d_i_d", "weenie_properties_float"
# PropertyDataId and PropertyFloat numbers (core.enums ENUMS), in the order they are said
MODEL_DIDS = (("Setup", 1), ("MotionTable", 2), ("SoundTable", 3), ("PhysicsEffectTable", 22),
              ("CombatTable", 4), ("ClothingBase", 7), ("PaletteBase", 6))
MODEL_FLOATS = (("DefaultScale", 39),)
MODEL_ROWS = (("anim parts", "weenie_properties_anim_part"), ("palettes", "weenie_properties_palette"),
              ("texture maps", "weenie_properties_texture_map"))

NO_MODEL = "Show a model first: a base weenie is copied from the Base ACE weenie that uses the model shown"
NO_LIBRARY = "Base ACE's library cannot be read, so there is no base weenie to copy"
READING = "Base ACE's weenies are still being read"
NO_BASE = "No Base ACE weenie uses Setup 0x{setup:08X}, so there is no base weenie to copy"
NOT_READ = "Base ACE's {wcid} {name} cannot be read: {why}"
NO_PROJECT = "No current project: pick one in the Project menu, and the base weenie goes into its folder"
NO_FOLDER = "Project {name} has no folder yet: assign one in the Project panel"
NO_RANGE = "Project {name} has no WCID ranges: give it one in the Project panel"
OFFER = ("Copy Base ACE's {wcid} {name} - the first Base ACE weenie with Setup 0x{setup:08X} - into "
         "project {project} as {new} ({cls}), written at once, then opened as a weenie tab. {said}")
MADE = ("Made {file} in project {project}: a copy of Base ACE's {wcid} {name} (the first with Setup "
        "0x{setup:08X}), as WCID {new} ({cls}), carrying {carried}")
NOTHING_TIED = "nothing tied to the model besides its Setup"


class BaseWeenieError(Exception):
    """Why no base weenie was made; nothing was written."""


def firsts(rows):
    """{Setup: the look row (`core.weenie.appearance.look_row`) of the lowest-WCID weenie among
    `rows` with that Setup}; rows with no Setup are left out."""
    out = {}
    for row in rows:
        setup = row[looks.SETUP]
        if setup and (setup not in out or row[looks.WCID] < out[setup][looks.WCID]):
            out[setup] = row
    return out


def first_using(rows, setup):
    """The look row of the lowest-WCID weenie among `rows` whose Setup is `setup`, or None."""
    return firsts(rows).get(setup) if setup else None


def model_values(w):
    """{name: value} of the values tied to the model that the weenie `w` has (`MODEL_DIDS`,
    `MODEL_FLOATS`, and the anim part, palette and texture map rows as sorted tuples)."""
    out = {}
    for table, wanted in ((DID, MODEL_DIDS), (FLOAT, MODEL_FLOATS)):
        have = {r.get("type"): r.get("value") for r in w.tables.get(table, ())}
        for name, ty in wanted:
            if ty in have:
                out[name] = have[ty]
    for name, table in MODEL_ROWS:
        rows = w.tables.get(table) or ()
        if rows:
            out[name] = tuple(sorted(tuple(sorted((k, v) for k, v in r.items()
                                                  if k not in ("object_Id", "_comment"))) for r in rows))
    return out


def carried_words(values):
    """What a weenie carries in words, "its A, B and C" (the Setup left out: it is the model)."""
    names = [n for n in values if n != "Setup"]
    if not names:
        return NOTHING_TIED
    return "its " + (names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1])


def read_base(wcid, lib=None):
    """(the Base ACE weenie `wcid` parsed, its text's line ending, its kind) or raises BaseWeenieError."""
    from core import baseace, projectfolders as PF
    from core.weenie.sqlread import parse
    from core.weenie.sqlwrite import WeenieWriter
    lib = lib if lib is not None else baseace.library()
    if lib is None:
        raise BaseWeenieError(NO_LIBRARY)
    text = lib.text("weenies", int(wcid))
    if text is None:
        raise BaseWeenieError(f"No weenie {wcid} in Base ACE")
    newline = "\r\n" if "\r\n" in text else "\n"
    try:
        w = parse(text.replace("\r\n", "\n"))
        kind = PF.kind_of_sql(WeenieWriter(None, strict=False).write(w), w.type)
    except Exception as exc:          # noqa: BLE001  said, never raised past here
        raise BaseWeenieError(f"{type(exc).__name__}: {exc}") from exc
    return w, newline, kind


def where_to(projects):
    """(the current project, '') or (None, why not)."""
    project = projects.current_project() if projects is not None else None
    if project is None:
        return None, NO_PROJECT
    if not project.folders:
        return None, NO_FOLDER.format(name=project.name)
    if not project.ranges:
        return None, NO_RANGE.format(name=project.name)
    return project, ""


def offer(projects, row, kind):
    """What pressing the button would make, for the Base ACE weenie `row` (a look row) of `kind`:
    ({"wcid", "class_name", "said", "project"}, "") or (None, why not). A number some file in the kind's
    folder is already named for is passed by, as `make` passes it by."""
    from core import projectfolders as PF
    from core.npc import files_named
    from core.weenie.identity import suggest_class_name
    project, why = where_to(projects)
    if project is None:
        return None, why
    folder = PF.folder_for(project, PF.WEENIES, kind)
    n, said = projects.next_free_said(project.name, files_named(folder) if folder else (), kind)
    if n is None:
        return None, said
    return {"wcid": n, "class_name": suggest_class_name("", n, row[looks.NAME]), "said": said,
            "project": project.name}, ""


def make(projects, row, lookups=None, confirm=None, lib=None):
    """Write a copy of the Base ACE weenie `row` (a look row) into the current project under its next
    free WCID for the weenie's kind. `confirm(title, text)` is asked when the WCID check finds anything
    (another file or project has the number or the class name; True goes on). Returns (path, WCID,
    words saying what was made); raises BaseWeenieError with the reason, nothing written."""
    from core import emotefiles, projectfolders as PF
    from core.npc import files_named
    from core.projects import check_wcid
    from core.weenie.identity import filename_for, suggest_class_name
    from core.weenie.sqlread import parse
    from core.weenie.sqlwrite import WeenieWriter
    project, why = where_to(projects)
    if project is None:
        raise BaseWeenieError(why)
    base_wcid, setup = row[looks.WCID], row[looks.SETUP]
    w, newline, kind = read_base(base_wcid, lib)
    before = model_values(w)
    folder = PF.folder_for(project, PF.WEENIES, kind)
    if folder is None:
        raise BaseWeenieError(NO_FOLDER.format(name=project.name))
    if hasattr(projects, "reread"):
        projects.reread(project.name)       # a number another panel wrote since is never written twice
    taken = set(files_named(folder))
    name = w.name or ""
    for _try in range(1000):
        n = projects.next_free(project.name, taken, kind)
        if n is None:
            raise BaseWeenieError(projects.next_free_said(project.name, taken, kind)[1])
        path = os.path.join(folder, filename_for(n, name))
        if not os.path.exists(path):
            break
        taken.add(n)                        # a file there under that name: never written over
    else:
        raise BaseWeenieError(f"No free file name in {folder}")
    w.retarget(n)
    w.class_name = suggest_class_name("", n, name)
    found = check_wcid(projects, n, name, path, class_name=w.class_name)
    if found.problems:
        text = ("\n\n".join(found.problems) + (f"\n\n{found.caveat}" if found.caveat else "")
                + "\n\nSave it anyway?")
        if confirm is None or not confirm("Check the WCID", text):
            raise BaseWeenieError("Not made: " + found.problems[0])
    writer = WeenieWriter(lookups, strict=False)
    text = writer.write(w)
    again = parse(text)
    if writer.write(again) != text:
        raise BaseWeenieError("Not made: the weenie would not read back the same (a fault in the toolkit)")
    after = model_values(again)
    if after != before:
        lost = [k for k in set(before) | set(after) if before.get(k) != after.get(k)]
        raise BaseWeenieError("Not made: the copy would not carry Base ACE's " + ", ".join(sorted(lost)))
    made = not os.path.isdir(folder)
    try:
        PF.make_folder(folder)
        emotefiles.write_pair(path, text, newline, w.emotes, exclusive=True)
    except OSError as err:
        if made:
            PF.unmake([folder])
        raise BaseWeenieError(f"Not made: {err.strerror or err}") from err
    projects.wrote(path)
    return path, n, MADE.format(file=os.path.basename(path), project=project.name, wcid=base_wcid,
                                name=row[looks.NAME], setup=setup, new=n, cls=w.class_name,
                                carried=carried_words(after))
