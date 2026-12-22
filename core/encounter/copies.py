"""A base ACE weenie put into an encounter as the project's own copy.

No Qt here; the Build page asks which
he means (`panels/encounters/build.py`, `_stock_choice`) and runs `add_copied`
as one step of the draft.

**What is ACE's own.** A WCID in ACE-World's names (the shipped index) that is
not a file in the project's folders and not a weenie of the draft (`is_stock`).
One of his files that keeps a stock number is his: it is used as it is.

**Where its SQL comes from** (`source`): a file of that WCID in a folder the
page has already read, else base ACE as `core.baseace.sources` decides - the base
ACE folder's weenie folders when one is set (most authoritative first), else the
built-in base ACE library, whose entry for the WCID is the very file ACE-World has
(a `baseace.LibPath`; one entry read, under a millisecond). The shipped index holds
a name, not a weenie, so when none of them has it there is nothing to copy and the
page says which lacks it (`missing_said`) and offers only ACE's own. A base folder is looked through by file name
(`<WCID> <Name>.sql`, as ACE-World names every file; the WCID read back from
the file must agree): one walk of the folders, kept in memory for as long as
the folders are the same (`StockFiles`). ACE-World-16PY-Patches' 32,922 files
are walked in about 0.02-0.03s once the disk has them (container), so it is
done on the window thread when he picks; the file found is then parsed (the
largest in the patches in 0.03-0.04s).

**What a copy is.** The whole weenie, every row, under the project's next free
WCID: `Weenie.retarget` moves every `object_Id` (never a text replace: a WCID
replaced as text changes other numbers that hold the same digits). The class
name is `<WCID>-<NameInCamelCase>` (`identity.suggest_class_name`, the rule the
Weenie panel's "New weenie…" and the batch maker use: ACE's `weenie` table has
a unique key on `class_Name`, `Database/Base/WorldBase.sql:743-749`), the name
kept (he renames it in the Weenie panel), the file `<WCID> <Name>.sql` in the
folder new files go into, written with the rest of the draft on a yes. Its
number comes from the band of its kind where the project has one
(`projects.weenie_kind`, from its WeenieType and the facts the folder index
reads from the file's bytes). What the copy itself names - its generator
rows, create list, wielded treasure - is left naming ACE's own: nothing is
copied but the one weenie. The draft keeps which stock weenie each copy came
from (`Draft.copies`, part of each undo step), so picking the same stock weenie
again offers the copy already made, and the box says "copy of <WCID>".
"""
import copy
import os

from .. import baseace
from ..projects import weenie_kind
from ..weenie import sqlread
from ..weenie.identity import suggest_class_name, wcid_in_filename
from ..weenie.index import facts_of
from . import draft as D
from . import links as lk
from . import templates as tm

COPY, OWN, MADE = "copy", "own", "made"
PROJECT = "project"     # the project's own weenie copied for a new fight, since another fight uses it (fightparts.used_by)
NEED_BASE = ("Copying needs the weenie's SQL, and no folder read holds it: the Base ACE library is "
             "missing and no Base ACE folder is set (Folders ▸ Other folders (optional) ▸ Base ACE folder).")


def missing_said(wcid, base_folders):
    """Why there is nothing to copy, in a sentence: the library lacks the weenie, a
    base folder set lacks it, or there is no base ACE at all."""
    if not base_folders:
        return NEED_BASE
    if list(base_folders) == [baseace.LIBRARY]:
        return (f"Weenie {wcid} is not in the Base ACE library, and no folder read holds it: "
                f"it can only be used as Base ACE's own.")
    return (f"Weenie {wcid} is not in the Base ACE folder set, and no folder read holds it: "
            f"it can only be used as Base ACE's own.")


class StockFiles:
    """Which file in the base ACE weenie folders holds each WCID, by file name.
    The first folder given that has a WCID wins (the most authoritative first)."""

    def __init__(self):
        self._key = None
        self._paths = {}

    def paths(self, folders):
        key = tuple(folders or ())
        if key != self._key:
            found = {}
            for root in key:
                for here, dirs, files in os.walk(root):
                    dirs.sort()
                    for f in sorted(files):
                        if f.lower().endswith(".sql"):
                            w = wcid_in_filename(f)
                            if w is not None and w not in found:
                                found[w] = os.path.join(here, f)
            self._key, self._paths = key, found
        return self._paths

    def path(self, folders, wcid):
        return self.paths(folders).get(int(wcid))


def is_stock(d, enc, wcid, stock, project_folders):
    """Whether this WCID is ACE's own here: a stock number that is neither one
    of the draft's weenies nor a file in the project's folders."""
    if wcid is None or int(wcid) not in stock:
        return False
    if d is not None and int(wcid) in d.weenies:
        return False
    part = enc.part(int(wcid)) if enc is not None else None
    return not (part is not None and lk.within(part.path, project_folders))


def source(enc, wcid, base_folders, files=None):
    """The path of a file that holds this weenie, or None: one the page has read
    first, else the base ACE weenie folders. The WCID must be the file's own."""
    part = enc.part(int(wcid)) if enc is not None else None
    if part is not None and part.path and os.path.isfile(part.path):
        return part.path
    if not base_folders:
        return None
    if list(base_folders) == [baseace.LIBRARY]:
        lib = baseace.library()
        return None if lib is None else baseace.lib_path(lib, baseace.WEENIES, int(wcid))
    path = (files or StockFiles()).path(base_folders, wcid)
    if path is None:
        return None
    try:
        w = sqlread.parse_file(path)
    except (OSError, ValueError, sqlread.SqlParseError):
        return None
    return path if w.class_id == int(wcid) else None


def read_source(path):
    """(Weenie, kind) of a source file, or of a base ACE library entry (a
    `baseace.LibPath`, its text read from the library): the kind is the project band
    it goes in."""
    if baseace.is_library(path):
        raw = path.data() or b""
        text, newline = path.read_text()
        w = sqlread.parse(text, None)
        w.newline = newline
    else:
        with open(path, "rb") as fh:
            raw = fh.read()
        w = sqlread.parse_file(path)
    return w, weenie_kind(w.type, facts_of(raw, w.type))


def copy_made(d, stock_wcid):
    """The WCID of the copy of this stock weenie the draft already made, or None."""
    return next((w for w, s in sorted(d.copies.items()) if s == int(stock_wcid) and w in d.weenies), None)


def next_wcid(d, kind):
    """The WCID a copy would take now (nothing is taken)."""
    return d.take_wcid(kind)


def make_copy(d, path, stock_wcid, own=False):
    """Copy the weenie in `path` into the draft under the project's next free
    WCID (module docstring). Returns (new WCID, sentences). `own`: the weenie is
    the project's own (`PROJECT`), copied because another fight uses it."""
    src, kind = read_source(path)
    w = copy.deepcopy(src)
    wcid = d.take_wcid(kind)
    w.retarget(wcid)
    w.class_name = suggest_class_name("", wcid, w.name)
    w.newline = "\n"
    w.warnings = []
    d.weenies[wcid] = w
    d.new.add(wcid)
    d.copies[wcid] = int(stock_wcid)
    d._applied = None
    refs = sum(1 for t in (D.GENERATOR, "weenie_properties_create_list") for r in w.rows(t)
               if r.get("weenie_Class_Id"))
    whose = f"the project's {stock_wcid}, which another fight uses (that one is left as it is)" if own else \
        f"Base ACE's {stock_wcid}"
    said = [f"{d.label(wcid)} is the project's own copy of {whose}: every row of it under the "
            f"new WCID, its class name {w.class_name}, its name kept (rename it on its weenie tab); "
            f"it is written to {d.path_of(wcid)} with the rest of the draft."]
    if refs or D.get_prop(w, D.DID, D._PD["WieldedTreasureType"]):
        said.append("What the copy itself makes, carries or wields still names Base ACE weenies: "
                    "only this one weenie was copied.")
    return wcid, said


def add_copied(d, template, at, values, how, stock_wcid, path=None, lenient=False):
    """One step: the stock weenie picked, made the project's (`how` COPY, from
    `path`), the copy already made (MADE), or ACE's own (OWN), then the
    template with that WCID. PROJECT: the project's own weenie in `path` copied
    as COPY copies a stock one (the Scripted fight form, for a creature another
    fight uses)."""
    said = []
    values = dict(values)
    if how in (COPY, PROJECT):
        wcid, said = make_copy(d, path, stock_wcid, own=how == PROJECT)
        values["wcid"] = wcid
    elif how == MADE:
        wcid = copy_made(d, stock_wcid)
        if wcid is None:
            raise ValueError(f"The draft has no copy of {stock_wcid} any more.")
        values["wcid"] = wcid
        said = [f"{d.label(wcid)}, the copy of {stock_wcid} already made, is used again."]
    else:
        values["wcid"] = int(stock_wcid)
    return said + tm.call(d, template, at, values, lenient=lenient)


def copy_in_place(d, parent, row, how, stock_wcid, path=None):
    """One step: the Base ACE weenie that row `row` of `parent`'s generator rows makes, made the project's (`how`
    COPY, from `path`) or the copy the draft already made (MADE), and that one row made to name it; every other
    column of the row kept. The canvas's "What it does, and when…" on a Base ACE box asks first, as "+ Add" does
    (`panels/encounters/build.py`, `whens`): a Base ACE weenie's emotes are never changed. Returns sentences."""
    w = d.weenie(parent)
    rows = D._row(w, row)
    r = rows[row]
    if r.get("weenie_Class_Id") != int(stock_wcid):
        raise ValueError(f"{d.label(parent)} row {row + 1} does not make {stock_wcid} any more. Nothing was changed.")
    if how == COPY:
        wcid, said = make_copy(d, path, stock_wcid)
    elif how == MADE:
        wcid = copy_made(d, stock_wcid)
        if wcid is None:
            raise ValueError(f"The draft has no copy of {stock_wcid} any more.")
        said = [f"{d.label(wcid)}, the copy of {stock_wcid} already made, is used again."]
    else:
        raise ValueError(f"Base ACE's {stock_wcid} cannot be changed here: make a copy for the project first.")
    r["weenie_Class_Id"] = wcid
    D._refresh_comment(d, r)
    return said + [f"{d.label(parent)} row {row + 1} now makes {d.label(wcid)} in place of Base ACE's {stock_wcid}."]
