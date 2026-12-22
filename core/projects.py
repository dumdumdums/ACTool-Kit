"""Projects: which folders and which WCID ranges belong to which piece of content.

A weenie is one `.sql` file and a number, its WCID (`class_Id`). His custom content
lives in several folders, one per project or event, each using its own band of WCIDs,
and two files with the same WCID collide on the server. This module is the registry
every panel can ask: what is taken, by which file, in which project, and what is next.

What ACE says, and where it was read (ACEmulator/ACE @ 212e05e):

* A WCID is the primary key of the `weenie` table and an unsigned 32-bit number:
  `Database/Base/WorldBase.sql:743-748` (`class_Id int unsigned ... PRIMARY KEY`),
  so 0 to 4,294,967,295 are the only numbers a range may hold (`MAX_WCID`).
* `class_Name` is a unique key of the same table (`WorldBase.sql:749`,
  `UNIQUE KEY className_UNIQUE`): two weenies with different WCIDs and one class name
  cannot both be loaded. `Survey.name_clashes` reports them.
* Every weenie file ACE writes begins with `DELETE FROM weenie WHERE class_Id = N;`
  and then inserts the row (`Source/ACE.Database/SQLFormatters/World/WeenieSQLWriter.cs`
  lines 86 and 91): a second file with the same WCID, run after the first, replaces
  it. That is why a duplicate is a problem and not a curiosity.
* Weenie type names are the generated `WeenieType` enum's, never typed here:
  type 8 is Book and 21 is Container.
* What kind of thing a weenie is (`weenie_kind`), for the bands below, from what the
  folder index records of each file (`core/weenie/index.py`, where each fact is
  cited): ACE makes a Creature of the types Creature, Cow, Vendor, Pet and CombatPet
  (`Source/ACE.Server/Factories/WorldObjectFactory.cs:49-58, 127-130`); a creature
  is an NPC when it is not attackable and its TargetingTactic is None
  (`Source/ACE.Server/WorldObjects/Creature.cs:146`, `IsNPC`); a weenie with
  generator rows is a generator (`WorldObject_Generators.cs:27, 41-51`), though an
  attackable creature with rows is still listed as a creature (a mob with adds); the author's definition of a controller, "usually coordinates events, sets timers so
  certain effects don't trigger all the time, triggers signals if the mob can't send a
  signal for some reason": a Switch (`Switch.cs`), or a creature that is not
  attackable and acts on its own quest, starts or stops an event, or sends a
  LocalSignal from a set that is neither Death nor Generation (the encounter builder's
  controllers, `core/encounter/canvas.py`; a creature that reports its own spawning
  from Generation, as the waves' creatures do, is not one for that); such a creature
  that only has generator rows is a generator, and the NPC is what is left of the not
  attackable. A lever is a Switch.
* **His own label decides first.** A weenie whose PropertyString Template (5) is one
  of the author's words (`core.weenie.index.TEMPLATES`: Controller, Generator,
  Placeholder, Graphic, Lever, NPC, Stopgap, case ignored, singular or plural) is that
  kind, whatever its properties say: he already writes `Template = 'Controller'`
  and `'Stopgap'` on his own, and the toolkit writes it on what it makes. A Stopgap
  is a Generator (an event's timer, made by an event generator), shown as "stopgap"
  where a row has room; a Graphic (decoration and effect weenies, which cannot be told
  from their properties) is only ever a Graphic by its label; a Placeholder is
  labelled one but, for bands and "next free", counts as what it stands in for: a
  creature when its WeenieType is one ACE makes a Creature of, else an item (`fits`).
  A project may also give placeholders a band of their own: a new
  placeholder then takes its number there (`next_free` with the kinds
  Placeholders, then what it stands in for), and one in it is in the right band.
  A weenie still labelled Placeholder whose file is no longer the stub the
  encounter builder wrote (`core.encounter.stubs.filled_in`) is noted on the
  Problems page (`Survey.filled_notes`): he saved the real weenie over it and the
  Template row is left over. A note, not a problem - the label changes nothing
  the server does - and nothing renumbers it or changes the row. One he labelled
  Placeholder by hand (the builder has no stub of it) is a placeholder and stays
  one, never noted as filled in.
  In ACE the property is sent to a player who appraises the object and read by
  nothing but emote text's `%mt` / `%tt` (`core/weenie/index.py`, where it is cited):
  a label changes nothing the server does.
* Bands of the kind "Controllers and levers", from before levers had a kind of their
  own, load as Controllers (`kind_name`). While a project has no Levers band, a lever
  fits a Controllers band (they shared one) and takes its number from one
  (`Survey.next_free`); once it has one, a lever in a Controllers band is of another
  kind (a note), and a Levers band takes levers alone. `Registry.split_levers` cuts a
  Controllers band in two where he says, the upper part becoming Levers; nothing is
  renumbered.

Everything else - which numbers a project "should" use - is the user's: ranges are
data he enters, nothing is built in. Nothing here changes a file of his. The only
things that write outside the toolkit's own data folder are `Registry.new_folder` and
`Registry.new_subfolder`: a folder the user named, made where he chose, and only
when asked. Sending files to the bin is the panel's, after `deletable` has said
which may go.

Where the work happens:

* The registry (`Registry`) is a small JSON file in the data folder, written whole and
  atomically on every change: it is his work and cannot be rebuilt. A file that cannot
  be read is moved aside to `projects.json.bad` (the next to `.bad2`, `.bad3`...), never overwritten.
* A folder's weenies come from `core.weenie.index.index_folder` with its on-disk cache
  (size and mtime per file) - no second scanner. `scan_folder` is pure and touches no
  widget, so a panel runs it on a worker thread and hands the result to
  `Projects.set_scan` on the GUI thread.
* `Survey` is the answer to every question, built once from the registry and the
  scans in hand (one pass over the weenies, a sorted list of the numbers taken), so
  each question afterwards is a dictionary lookup or a binary search.
  `Projects` keeps one and rebuilds it only when the registry, a scan or a plan changed.
* Each project's Plan.json (`core/projectplan.py`) is read where the survey is built,
  kept with its size and time; a planned WCID no file has yet is taken (`Survey.planned`).

**Three modules, one way down** (code review 3.2). `Survey` and what only it uses are in
`core/projectsurvey.py`; what it shares with the registry and `Projects` - the number
spaces, the kinds, `Span`, `Band`, `Range`, `Project`, `Found`, `Item` - is in
`core/projectmodel.py`, which imports neither; this module keeps `Registry`, `Projects`
and `check_wcid` and re-exports every name that moved, so `projects.X` answers as before.

A WCID is only known to be taken by a file in a folder that is assigned to some
project: the stock ACE-World folder counts only if he assigns it (to a project with no
ranges, say), and a folder that has not been scanned yet knows nothing.

A file inside two assigned folders (one folder in another) belongs to the deepest one.

**A stock weenie edited for a project.** A weenie that carries a stock WCID and the
stock weenie's own name is a replacement made on purpose: it is not "outside the
project's ranges", it is marked "replaces stock", and `check_wcid` (the Weenie
panel's save question) says the same.

**Reference files.** A project can mark files, or a whole subfolder, as reference:
copies kept beside the work to look at. A reference file is not content: it raises
no problem of any kind and takes no number (not in `taken`, not a duplicate,
`who_has` does not name it, `next_free` may offer its WCID); the same goes for a
reference event, quest, recipe or treasure file. The marks are kept in the registry
with the project, each the file's path relative to the assigned folder that holds
it, with `/` between its parts (a folder's mark ends with `/` and covers what is in
it now and what lands in it later). Relative, so a project whose folder is assigned
again from another drive keeps its marks; a project with two assigned folders that
hold the same relative path marks both.

**The current project** (`Projects.current`, `set_current`, `listen`): one project
for the whole program, chosen in the shell's Project menu. Every panel reads it here and none keeps a choice of its own. It is
remembered (`CURRENT_KEY`); one never set is seeded once from the first old
per-panel choice that names an existing project (`OLD_PICKS`), whose keys are left
as they are. A project removed is "No project"; one renamed stays current under its
new name. Listeners are bound methods held weakly, told "current" when the current
project changes and "registry" on any other change to the registry - the registry
itself calls `Projects` on every change (`Registry.on_change`), so a drop-down or
menu never has to read the projects again to find out. Where a new file of the
project goes is `core/projectfolders.py`. Where a panel needs a project and there
is none, it says `NO_PROJECT`.

**The other `.sql` files** (`core/projectsql.py`, where the ACE facts are cited).
A file the weenie index finds no weenie in is classified by its statements on the
scan's thread and cached by size and mtime: an event, a quest, a recipe, a treasure
table, or another kind that is only counted. Only a file with nothing readable in
it is a problem. Event and quest names, recipe ids and treasure types are tracked
as WCIDs are - each file ACE writes begins by deleting its own name or id, so two
files with the same one replace each other. Recipe ids and wielded treasure types
have ranges; event and quest names and death treasure types do not.

**Recipe ids** (`Registry.add_range(space=RECIPE_IDS)`, `Survey.next_recipe_id`). A recipe's id
is the `recipe` table's primary key, an unsigned 32-bit number
(`Database/Base/WorldBase.sql:200-201`), and not a WCID: a project's recipe id ranges
are kept beside its WCID ranges as a number space of their own, with no bands. The
next id skips every id a project's file holds and base ACE's (`stock_recipes`, read
by a panel and handed over with `Projects.set_base`), and every other project's
recipe range. A recipe inside another project's recipe range is a problem.

**Wielded treasure types** (`Registry.add_range(space=TREASURE_TYPES)`, `Survey.next_treasure_id`).
A wielded table's `treasure_Type` is an unsigned 32-bit number
(`Database/Base/WorldBase.sql:696`) that a weenie's WieldedTreasureType names
(`Source/ACE.Server/WorldObjects/Creature_Equipment.cs:729-743`); it is not a WCID
and not a recipe id, so a project's treasure ranges are a number space of their own,
kept beside the other two, as recipe id ranges are. A treasure range may be divided
into bands, each with a name of his own ("Town criers", "Bosses"): there is no kind
to tell a table by, so a band only marks out numbers, and "next id" can be asked of
one band (`next_treasure_id(..., band=)`). The next id skips every wielded type a
project's file holds and every type of the shipped table (`stock_treasure`), and
every other project's treasure range. A wielded table inside another project's
treasure range is a problem; one outside its own project's ranges is a note, as
for recipes. Death treasure has no ranges: he makes no death rows of his own.
They are not drawn on the Ranges map, which is the WCID number line: three number
spaces on one line would put unrelated numbers side by side, so each keeps its table
on its own page.

**A stock treasure table edited on purpose** (`Registry.mark_meant`): a project may
mark a stock table in one of its files as meant; the mark is kept by kind, type and
the file's `ref_key`, and the table then leaves the problems (`meant_tables`).
Both are written only when a project has some, so a project file without them is as
an older version wrote it.

**Bands.** A range can be divided into named bands by kind ("creatures here, items
there"): `Band`, kept on its `Range` in the registry. Bands lie inside their range,
never overlap, and need not cover it (the rest is "unassigned"). They are his own
marking-out, not a rule of ACE's: a weenie of one kind in another kind's band is
shown and noted (`Survey.kind_notes`), never a problem. `next_free(..., kind=)`
takes the lowest free number of that kind's bands, then of the project's unassigned
numbers; a project with no band of the kind answers as if no kind were named.
Changing, stretching or claiming keeps a range's bands where they are; a change
that would leave a band outside its range is refused.

**Joining ranges** (`join_ranges`): a project's ranges that touch or overlap are one
range, when their names are the same or one has none (it takes the other's) and their
colours are the same; their bands go together. A band of one overlapping a band of the
other keeps them apart, as do two names, two colours, or any number between them
(free, or another project's). Joining never adds a number. It is done after Add,
Change, Stretch and Claim, and once to every project when the list is read
(`Registry.join_note` says what joined, and the list is saved).

**Taking numbers out** (`Registry.cut_range`): the
numbers go out of one range; what is left on either side stays, with the range's name
and colour, so a range cut in the middle becomes two; its bands are cut the same way,
and a band left with nothing goes. Nothing is left: the range goes.

**Claiming numbers** (`Registry.claim_wcids`): runs of consecutive WCIDs become one
range each; a run that begins just past one of the project's ranges, or ends just
before one, extends that range; a number inside another project's range is refused
and named, and the rest still added.
"""
import bisect  # noqa: F401  (kept for `projects.bisect`, as before the split)
import copy
import csv
import errno
import io
import json
import os
import re
import threading
import time
import weakref
from dataclasses import dataclass, field

from .counting import counted
from . import projectsql as psql
from . import recipealiases, recipealiasnames, recipehardcoded  # noqa: F401  (`projects.recipehardcoded`)
from . import keptfile
from . import safewrite
from . import settings
from .folderwalk import is_weenie_file
from .propmeta import ENUMS
from .weenie.index import (CREATURE_TYPES, HAS_ROWS, STAMPS, STARTS, TARGETS, UNATTACKABLE, Cache,  # noqa: F401
                           cache_path_for, index_folder, scan_file, template_of)

# moved out, kept here by name: every `projects.X` and `from core.projects import X` still answers
from .projectmodel import (MAX_WCID, recipe_alias, recipe_hardcoded, CLOTHING_IDS, RECIPE_IDS,  # noqa: F401
                           TREASURE_TYPES, WCIDS, SPACES, SPACE_ATTR, CLOTHING_FIRST, CLOTHING_LAST,
                           ProjectError, norm, number_text, CONTROLS, CREATURES, GENERATORS, GRAPHICS, ITEMS,
                           LEVERS, NPCS, OTHER, PLACEHOLDERS, KINDS, ONE, SHOWN, _OLD_KINDS, BY_LABEL,
                           STOPGAP, _FIXTURES, _KIND_TYPES, weenie_kind, weenie_kind_why, shown, kind_name,
                           stands_for, has_levers_band, Span, Band, Range, Project, ref_key, _ref_match,
                           space_bounds, meant_range, backwards_text, Found, Item, REFERENCE, REPLACES)
from .projectsurvey import (other_kind, Refs, backwards_in, OtherItem, Fill, BandFill, OUTSIDE_RANGES,  # noqa: F401
                            UNASSIGNED, RangeRow, Problem, DUPLICATE, CLASS_NAME, OUTSIDE, OVERLAP,
                            NO_FOLDER, BACKWARDS, EMPTY_FILE, STOCK, BAD_FILE, EVENT_DUP, QUEST_DUP,
                            RECIPE_DUP, TREASURE_DUP, STOCK_TABLE, NAME_NOTE, ACCOUNT_NOTE, RECIPE_OTHER,
                            RECIPE_OVERLAP, RECIPE_NOTE, TREASURE_OTHER, TREASURE_OVERLAP, TREASURE_NOTE,
                            KIND_NOTE, FILLED_NOTE, FILLED_WORD, Survey)


# the lowest WCID a project's range may start at; held by Overall project ranges (`core/projectblocks.py`) and by the Projects
# tab's own range actions (`floor_fault`, the registry's `floor=` argument)
WCID_FLOOR = 100000
# the highest WCID ACE can send the client unchanged (`WritePackedDword` sends a value over 32,767 with
# bit 31 as its own flag, so W and W + 2^31 go out as the same bytes: ACE.Server/WorldObjects/
# WorldObject_Networking.cs:80, ACE.Server/Network/Extensions.cs:23-35, fork 7aab12b); held with the floor
WCID_TOP = 2147483647


ALIAS_KEY = "prompts/wcid.alias"        # `core.prompts` NAMES/NOTES "wcid.alias": True = turned off


def alias_warning_on():
    """Whether the recipe-alias warning is shown: Help > Confirmation prompts; on unless turned off. It never touches the skip in
    "next free", which is not a setting."""
    return not settings.load_value(ALIAS_KEY, False, cast=bool)


def alias_warning(wcid):
    """One line saying that ACE's recipes read this WCID as a stock item, or "" when it is not one
    (`recipe_alias`) or the warning is turned off. A number typed by hand is warned of, never
    refused."""
    try:
        low = recipe_alias(wcid)
    except (TypeError, ValueError):
        return ""
    if low is None or not alias_warning_on():
        return ""
    enum, foolproof = recipealiases.STOCK[low]
    plain = recipealiasnames.NAMES.get(low, enum)    # the stock weenie's own name
    extra = " It forces tinkering to succeed." if foolproof else ""
    return (f"{int(wcid):,} is read by ACE's recipes as {low:,} ({plain}) when a player uses it on an item "
            f"with no recipe for the pair.{extra} It only matters for an item a player can use on another "
            "item; the next free number avoids these.")


RECIPE_KEY = "prompts/recipe.hardcoded"     # `core.prompts` NAMES/NOTES "recipe.hardcoded": True = turned off


def recipe_warning_on():
    """Whether the hard-coded recipe id warning is shown: Help > Confirmation prompts; on unless turned
    off. It never touches the skip in "next free", which is not a setting."""
    return not settings.load_value(RECIPE_KEY, False, cast=bool)


def recipe_id_warning(rid, own=()):
    """One line saying that ACE's own code loads this recipe id by number, or "" when it does not or the
    warning is turned off. `own` is the ids of the stock recipe the recipe being edited is a copy of, kept
    under its own id: editing or copying a stock recipe that keeps its id says nothing."""
    if not recipe_hardcoded(rid) or int(rid) in {int(o) for o in own if o is not None} or not recipe_warning_on():
        return ""
    return (f"Recipe id {int(rid):,} is one ACE's code loads by number for a stock dye, salvage or tinkering "
            "item: a recipe with it changes what that item does. The next free id avoids these.")
CURRENT_KEY = "project.current"          # the Project menu's choice, for every panel
# each panel's own project choice from before the Project menu: read once, in this
# order, to seed the current project when none was ever set (`Projects._first_current`)
OLD_PICKS = ("panel.encounters.build.project", "panel.recipes.project",
             "panel.placement.alone.project", "panel.placement.newgen.project")
NO_PROJECT = "Pick a project in the Project menu"     # one wording, every panel
VERSION = 3          # 2 added each project's reference marks, 3 a range's bands; older files load as they are
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def type_name(number):
    """ACE's WeenieType name for a number, or "Type N" for one it does not have."""
    names = _type_names()
    return names.get(number) or f"Type {number}"


_TYPES = None


def _type_names():
    global _TYPES
    if _TYPES is None:
        _TYPES = {}
        for name, value in (ENUMS.get("WeenieType") or {}).items():
            _TYPES.setdefault(value, name)
    return _TYPES


def parse_wcid(text, what="number"):
    """A WCID typed by the user: 12000000, 12,000,000 or 0xB71B00."""
    raw = str(text).strip().replace(",", "").replace(" ", "")
    try:
        value = int(raw, 16) if raw.lower().startswith("0x") else int(raw)
    except ValueError:
        raise ProjectError(f"The {what} \"{str(text).strip()}\" is not a whole number.") from None
    if value < 0 or value > MAX_WCID:
        raise ProjectError(f"The {what} {value:,} is outside 0 to {MAX_WCID:,}, "
                           "the numbers a WCID can be.")
    return value


def parse_number(space, text, what="number"):
    """A number typed for a kind: decimal (or 0x hex) as `parse_wcid` reads it, but a
    ClothingBase id is hexadecimal with or without a leading 0x.
    Anything else is a ProjectError saying so."""
    if space != CLOTHING_IDS:
        return parse_wcid(text, what)
    raw = str(text).strip().replace(",", "").replace(" ", "")
    digits = raw[2:] if raw[:2].lower() == "0x" else raw
    if not digits or any(c not in "0123456789abcdefABCDEF" for c in digits):
        raise ProjectError(f"The {what} \"{str(text).strip()}\" is not hexadecimal: ClothingBase ids "
                           "are written with the digits 0 to 9 and A to F, with or without 0x.")
    return parse_wcid("0x" + digits, what)
# how each kind is told, in a sentence: the legend's and the band dialog's tooltips
KIND_TIPS = {
    CREATURES: "A creature that can be attacked or that targets",
    NPCS: "A creature that cannot be attacked and targets nothing (ACE's IsNPC), or one labelled NPC",
    ITEMS: "Anything else that is carried or used",
    GENERATORS: "Anything with generator rows (an attackable creature with rows stays a creature), "
                "or labelled Generator or Stopgap",
    CONTROLS: "A creature that cannot be attacked and keeps its own quest marks, starts or stops an "
              "event, or sends a signal outside Death and Generation; or labelled Controller",
    LEVERS: "A Switch, or labelled Lever",
    GRAPHICS: "Decoration and effects: only ever by the label Graphic",
    PLACEHOLDERS: "Labelled Placeholder: a stand-in. A new one takes its number from a Placeholders band "
                  "where there is one; otherwise it is counted in a creature's or an item's band",
    OTHER: "Portals, doors, chests and the like",
}
LABEL_TIP = ("The label is the weenie's Template (string 5): Controller, Generator, Stopgap, Lever, NPC, "
             "Graphic or Placeholder decides the kind before anything is guessed. A player who "
             "examines the object may be shown the word.")


def clean_colour(text):
    """"#rrggbb" in lower case from what was given, "" for none; anything else is
    refused with the reason."""
    text = str(text or "").strip().lower()
    if text and not re.fullmatch(r"#[0-9a-f]{6}", text):
        raise ProjectError(f"\"{text}\" is not a colour: it should look like #3d85c6.")
    return text


def _loaded_colour(text):
    """A colour read from the project file: one that is not "#rrggbb" is left out, not fatal."""
    try:
        return clean_colour(text)
    except ProjectError:
        return ""


def _without_twins(ranges):
    """A project's ranges with one of each pair that is the very same numbers: the
    one with bands is kept, else the first."""
    kept = {}
    for r in ranges:
        key = (r.first, r.last)
        if key not in kept or (r.bands and not kept[key].bands):
            kept[key] = r
    return [r for r in ranges if kept.get((r.first, r.last)) is r]


def _kept_apart(a, b):
    """Why two touching or overlapping ranges of one project stay two, or ""."""
    if a.note and b.note and a.note != b.note:
        return f"their names differ ({a.note}, {b.note})"
    if a.colour != b.colour:
        return "their colours differ"
    clash = next(((x, y) for x in a.bands for y in b.bands if x.first <= y.last and y.first <= x.last), None)
    if clash is not None:
        return f"their bands {clash[0].text()} and {clash[1].text()} overlap"
    return ""


def _touch(a, b):
    return a.first <= b.last + 1 and b.first <= a.last + 1


def join_ranges(ranges, about=None):
    """(ranges, joined, apart): a project's ranges with every two that touch or
    overlap made one, unless `_kept_apart` says why not - each joined range where
    the first of its parts was; `joined`, a sentence for each range made of more
    than one; `apart`, a sentence for each touching pair kept apart (only those
    reaching `about`, a (first, last), when it is given)."""
    rs = [r.copy() for r in ranges]
    parts = [[r.text()] for r in rs]
    again = True
    while again:
        again = False
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                a, b = rs[i], rs[j]
                if not _touch(a, b) or _kept_apart(a, b):
                    continue
                rs[i] = Range(min(a.first, b.first), max(a.last, b.last), a.note or b.note,
                              sorted(a.bands + b.bands, key=lambda x: (x.first, x.last)), a.colour)
                parts[i] += parts[j]
                del rs[j], parts[j]
                again = True
                break
            if again:
                break
    joined = [f"{', '.join(t[:-1])} and {t[-1]} are one range now: {r.text()}."
              for r, t in zip(rs, parts) if len(t) > 1]
    apart = []
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            if _touch(a, b) and (about is None or any(_touch(x, Span(*about)) for x in (a, b))):
                apart.append(f"{a.text()} and {b.text()} are kept apart: {_kept_apart(a, b)}.")
    return rs, joined, apart


def without(first, last, spans):
    """[(first, last)]: what is left of first..last with every (a, b, ...) span taken
    out, in order; [] when nothing is."""
    out, at = [], first
    for a, b, *_ in sorted(spans):
        if a > last:
            break
        if a > at:
            out.append((at, min(a - 1, last)))
        at = max(at, b + 1)
    if at <= last:
        out.append((at, last))
    return out


def ranges_text(project, limit=6):
    """A project's ranges in a line: "100 to 110 (main); 200 to 210", or "no WCID
    ranges set". Past `limit` the rest are counted."""
    if not project.ranges:
        return "no WCID ranges set"
    shown = sorted(project.ranges, key=lambda r: (r.first, r.last))
    more = f"; and {len(shown) - limit} more" if len(shown) > limit else ""
    return "; ".join(r.text() for r in shown[:limit]) + more


def typed_range_fault(first, last, space=WCIDS, words=("first WCID", "last WCID")):
    """What a range window says while the two numbers are typed: (why it cannot be
    kept, the range most likely meant or None), or ("", None) when it can - or while
    either box is still empty, nothing being wrong yet. The window offers OK only
    when the first is ""."""
    if not str(first).strip() or not str(last).strip():
        return "", None
    try:
        a, b = parse_number(space, first, words[0]), parse_number(space, last, words[1])
    except ProjectError as err:              # a number that does not read: no guess
        return str(err), None
    try:
        check_range(a, b, space)
    except ProjectError as err:
        return str(err), (None if space == CLOTHING_IDS else meant_range(a, b, *space_bounds(space)))
    return "", None


def check_range(first, last, space=WCIDS):
    if first > last:
        raise ProjectError(backwards_text("The range", first, last, *space_bounds(space), space))
    if space == CLOTHING_IDS and (first < CLOTHING_FIRST or last > CLOTHING_LAST):
        raise ProjectError(f"A ClothingBase id range must lie within 0x{CLOTHING_FIRST:08X} to 0x{CLOTHING_LAST:08X}: "
                           "the mod adds no other ids.")
    if first < 0 or last > MAX_WCID:
        raise ProjectError(f"A range must lie within 0 to {MAX_WCID:,}.")


def floor_fault(space, first, last, was=None):
    """Why a range of WCIDs may not be made or grown to first..last, or "": it starts below
    `WCID_FLOOR` or ends above `WCID_TOP`. `was` is the (first, last)
    of the range being changed: a range a project already has below the floor is kept as it is and
    may shrink or grow upward; only growing further beyond a limit is refused.
    Other number spaces have no floor here."""
    if space != WCIDS:
        return ""
    if last > WCID_TOP and (was is None or last > was[1]):
        return (f"A WCID range must end at {WCID_TOP:,} or below: the last number, {last:,}, is higher. ACE "
                f"sends a WCID so that it and the same number plus {WCID_TOP + 1:,} look alike to the game.")
    if first < WCID_FLOOR and (was is None or first < was[0]):
        return f"A WCID range must start at {WCID_FLOOR:,} or above: the first number, {first:,}, is lower."
    return ""


def check_bands(rng, bands, named=False):
    """The bands as a range may keep them - each a Band with its kind in the
    list's spelling, sorted by first number - or a ProjectError saying which band
    is wrong: no kind, first above last, outside the range, or overlapping another.
    `named`: a treasure range's bands, whose "kind" is a name of his own, kept as
    typed (spaces tidied) and never read as one of KINDS."""
    out = []
    for b in bands:
        kind = " ".join(str(b.kind).split()) if named else kind_name(b.kind)
        first, last = int(b.first), int(b.last)
        if not kind:
            raise ProjectError(f"The band {first:,} to {last:,} has no "
                               + ("name: give it one." if named else "kind: pick one, or type a name."))
        band = Band(first, last, kind, str(b.note).strip())
        if first > last:
            raise ProjectError(backwards_text(f"The band {shown(kind)}", first, last, rng.first, rng.last))
        if first < rng.first or last > rng.last:
            raise ProjectError(f"The band {band.text()} is outside its range {rng.first:,} to {rng.last:,}.")
        out.append(band)
    out.sort(key=lambda b: (b.first, b.last))
    for a, b in zip(out, out[1:]):
        if b.first <= a.last:
            raise ProjectError(f"The bands {a.text()} and {b.text()} overlap.")
    return out


def _round_down(n):
    """The largest round number (1, 2, 2.5 or 5 times a power of ten) not above n."""
    if n < 10:
        return n
    p = 10 ** (len(str(n)) - 1)
    return next(int(m * p) for m in (5, 2.5, 2, 1) if int(m * p) <= n)


def split_evenly(rng, kinds):
    """Bands of one size for these kinds, in order from the range's first number.
    The size is the range's share for each, rounded down to a round number, so
    the bands end on round numbers and what is left over stays unassigned."""
    kinds = [kind_name(k) for k in kinds if str(k).strip()]
    if not kinds:
        raise ProjectError("Tick the kinds to split the range into.")
    step = rng.size // len(kinds)
    if step < 1:
        raise ProjectError(f"{rng.first:,} to {rng.last:,} holds {counted(rng.size, 'number')}: too few "
                           f"for {len(kinds)} bands.")
    step = _round_down(step)
    return [Band(rng.first + i * step, rng.first + (i + 1) * step - 1, k) for i, k in enumerate(kinds)]


def check_folder_name(name):
    """The name a new folder may have, stripped; a ProjectError says why not.
    Spaces are fine, underscores are not (the toolkit's file-name rule)."""
    text = str(name).strip()
    if not text:
        raise ProjectError("Give the new folder a name.")
    if "_" in text:
        raise ProjectError(f"\"{text}\" has an underscore: folder names may contain "
                           "spaces but never underscores.")
    if _BAD_NAME.search(text):
        raise ProjectError(f"\"{text}\" has a character a folder name cannot have "
                           '(one of < > : " / \\ | ? *).')
    if text in (".", "..") or text.endswith("."):
        raise ProjectError(f"\"{text}\" cannot end with a full stop.")
    return text


def _rebased_refs(keys, inner, outer):
    """Reference marks kept relative to the `inner` folders, made relative to the
    `outer` folder that takes them in. A mark is relative to whichever assigned
    folder holds it (`ref_key`), so each is kept and also given its longer form."""
    out = list(keys)
    for f in inner:
        rel = os.path.relpath(os.path.abspath(f), os.path.abspath(outer)).replace(os.sep, "/")
        out += [f"{rel}/{k}" for k in keys]
    return list(dict.fromkeys(out))


def adoptable(registry, content):
    """The folders inside the server's content folder that look like projects (each
    holds a `sql` or `json` folder) and are not part of a project yet, sorted by
    name. The content folder's own `sql` and `json` hold neither, so they are never
    offered. Reads one level of folders and changes nothing."""
    try:
        names = sorted(os.listdir(content), key=str.casefold)
    except OSError:
        return []
    out = []
    for n in names:
        path = os.path.join(content, n)
        if n.startswith(".") or not os.path.isdir(path):
            continue
        try:
            inside = {x.casefold() for x in os.listdir(path)}
        except OSError:
            continue
        if not inside & {"sql", "json"}:
            continue
        if registry.project_of(path)[0] is not None or any(
                norm(f).startswith(norm(path).rstrip(os.sep) + os.sep) for _p, f in registry.all_folders()):
            continue
        out.append(path)
    return out


def content_parent_hint(content):
    """The folder one level up when `content` looks like a content folder's own `sql`
    or `json` folder and not a content folder: its last name is `sql` or `json` in
    any case, or it directly holds a `weenies` folder (any case). Otherwise None.
    Reads at most one directory listing, changes nothing, never raises."""
    try:
        path = os.path.normpath(content)
        parent = os.path.dirname(path)
        if not content or not parent or parent == path:
            return None
        if os.path.basename(path).casefold() in ("sql", "json"):
            return parent
        if any(n.casefold() == "weenies" for n in os.listdir(path)):
            return parent
    except (OSError, ValueError, TypeError):
        pass
    return None


def content_own_folder(content, path):
    """(the content folder's own `sql` or `json` folder, the name under it) when `path`
    lies inside that folder under a name ACE does not read there, else None.

    ACE reads `<content_folder>\\sql\\weenies` and its sisters (`landblocks`, `recipes`,
    `quests`, `events`, `encounters`, `spells`) and `json\\weenies`, `landblocks`, `recipes`
    and `quests`, and nothing else under them (`DeveloperContentCommands.cs` at
    `212e05e`, `:109-219, 221-226, 283-480`; `core.projectfolders` cites it). A project's
    folder at `Content\\sql\\My project` is therefore never imported, and
    `projectfolders.ace_root` would take the content folder itself as its root, so its
    new files would go into the server's own `sql\\weenies`. The `sql` and `json`
    folders themselves, and folders inside ACE's own (`sql\\weenies\\NPCs`), are not
    refused: their files are where ACE reads them. Names only; never raises."""
    from .projectfolders import ACE_SQL, ACE_JSON
    try:
        if not content or not path:
            return None
        base = os.path.normpath(os.path.abspath(content))
        rel = os.path.relpath(os.path.normpath(os.path.abspath(path)), base)
    except (ValueError, TypeError):           # another drive, on Windows
        return None
    parts = rel.split(os.sep)
    if len(parts) < 2:                         # "." or a name: the folder itself, or beside it
        return None
    kind = parts[0].casefold()
    read = {"sql": set(ACE_SQL.values()), "json": set(ACE_JSON)}.get(kind)
    if read is None or parts[1].casefold() in read:
        return None
    return os.path.join(base, parts[0]), parts[1]


def misplaced_in_content(content):
    """The folders inside the content folder's own `sql` or `json` folder that look like
    a project put there by mistake (`content_own_folder` says why ACE never reads one):
    each holds a `sql`, `json` or `weenies` folder, or a `.sql` file, in any case. The
    server's own folders hold none of those (ACE's `weenies`, ... are not looked in; a
    folder of `.es` or `.json` files is not counted). Sorted by name; reads two levels;
    changes nothing; never raises."""
    out = []
    try:
        tops = sorted(os.listdir(content), key=str.casefold) if content else []
    except (OSError, TypeError, ValueError):
        return out
    for top in tops:
        own = os.path.join(content, top)
        if top.casefold() not in ("sql", "json") or not os.path.isdir(own):
            continue
        try:
            names = sorted(os.listdir(own), key=str.casefold)
        except OSError:
            continue
        for n in names:
            path = os.path.join(own, n)
            if not os.path.isdir(path) or content_own_folder(content, path) is None:
                continue
            try:
                inside = os.listdir(path)
            except OSError:
                continue
            if any(x.casefold() in ("sql", "json", "weenies") and os.path.isdir(os.path.join(path, x))
                   or x.casefold().endswith(".sql") for x in inside):
                out.append(path)
    return out


def _refuse_content_own(content, path):
    """A ProjectError when `path` lies in the content folder's own sql or json folder
    (`content_own_folder`)."""
    got = content_own_folder(content, path)
    if got is not None:
        own, _n = got
        base = os.path.dirname(own)
        raise ProjectError(f"{path} is inside {own}, the server content folder's own "
                           f"{os.path.basename(own)} folder. ACE never reads a project there, and its "
                           f"new files would go into the server's own folders. Put the project's "
                           f"folder in {base} instead, beside {os.path.basename(own)}.")


def parts_blob(p):
    """A project's ranges (WCID, recipe id and treasure type, with their bands, notes and
    colours), its reference marks and its stock tables marked meant, as the project list
    keeps them: everything of a project but its name and folders. The project file of a
    GitHub repo (`core/githubsync.py`) carries the same."""
    return {"ranges": [{"first": r.first, "last": r.last, "note": r.note,
                        "bands": [{"first": b.first, "last": b.last, "kind": b.kind, "note": b.note}
                                  for b in r.bands], **({"colour": r.colour} if r.colour else {})}
                       for r in p.ranges],
            "references": list(p.references),
            # written only when there are some, so a file with none is as before
            **({"recipe_ranges": [{"first": r.first, "last": r.last, "note": r.note,
                                   **({"colour": r.colour} if r.colour else {})}
                                  for r in p.recipe_ranges]} if p.recipe_ranges else {}),
            **({"meant": [list(m) for m in p.meant]} if p.meant else {}),
            **({"treasure_ranges": [{"first": r.first, "last": r.last, "note": r.note,
                                     "bands": [{"first": b.first, "last": b.last, "name": b.kind}
                                               for b in r.bands], **({"colour": r.colour} if r.colour else {})}
                                    for r in p.treasure_ranges]} if p.treasure_ranges else {}),
            **({"clothing_ranges": [{"first": r.first, "last": r.last, "note": r.note,
                                     **({"colour": r.colour} if r.colour else {})}
                                    for r in p.clothing_ranges]} if p.clothing_ranges else {})}


def _parts_from(p):
    """`parts_blob` read back: (ranges, references, recipe ranges, meant, treasure ranges,
    ClothingBase ranges).
    Raises KeyError, TypeError or ValueError for what does not read."""
    return ([Range(int(r["first"]), int(r["last"]), str(r.get("note", "")),
                   [Band(int(b["first"]), int(b["last"]), kind_name(b["kind"]),
                         str(b.get("note", ""))) for b in r.get("bands", [])],
                   _loaded_colour(r.get("colour", "")))
             for r in p.get("ranges", [])],
            [str(k) for k in p.get("references", [])],
            [Range(int(r["first"]), int(r["last"]), str(r.get("note", "")), [], _loaded_colour(r.get("colour", "")))
             for r in p.get("recipe_ranges", [])],
            [[str(m[0]), int(m[1]), str(m[2])] for m in p.get("meant", [])],
            [Range(int(r["first"]), int(r["last"]), str(r.get("note", "")),
                   [Band(int(b["first"]), int(b["last"]), str(b["name"]))
                    for b in r.get("bands", [])], _loaded_colour(r.get("colour", "")))
             for r in p.get("treasure_ranges", [])],
            [Range(int(r["first"]), int(r["last"]), str(r.get("note", "")), [], _loaded_colour(r.get("colour", "")))
             for r in p.get("clothing_ranges", [])])


def parts_from(blob):
    """A Project with no name or folder holding what a `parts_blob` holds; ProjectError
    when it does not read. Twin ranges are read as one, as the project list reads them."""
    if not isinstance(blob, dict):
        raise ProjectError("The project's ranges could not be read.")
    try:
        project = Project("", [], *_parts_from(blob))
    except (KeyError, TypeError, ValueError, IndexError) as err:
        raise ProjectError(f"The project's ranges could not be read ({err}).") from None
    project.ranges = _without_twins(project.ranges)
    return project


UNREAD = ("The project list could not be read ({why}), so it shows none of your projects. The file is left as it is: "
          "close AC Toolkit and start it again. {path}")
NOT_OVER = "it could not be read when AC Toolkit started, so it is not written over: close AC Toolkit and start it again"


class NotKept(ProjectError, OSError):
    """A change the disk refused, in words: caught by what catches either."""


class Registry:
    """The projects, their folders and their ranges, kept in a JSON file.

    Every change is saved at once. A refusal raises `ProjectError` and changes
    nothing, one the disk refused included (`NotKept`: the list is put back as it was
    last saved); a change that is allowed but worth a word (a range that overlaps
    another) returns the sentences.
    """

    def __init__(self, path=None):
        self.path = path or os.path.join(settings.data_dir(), "projects.json")
        self.projects = []
        self.revision = 0              # bumped by every change: what a Survey was built from
        self.on_change = None          # Projects hears every change here (current project, listeners)
        self.load_note = ""
        self.unread = False            # the file is there and could not be read: never written over
        self._saved = []               # the projects as last read or saved, for a change the disk refuses
        self.join_note = ""            # what was joined as the list was read, for the panel to say once
        self.join_said = []            # what the last range change joined, or kept apart, in sentences
        self._load()

    # ---- keeping it -------------------------------------------------------
    def _load(self):
        try:
            data = keptfile.read_bytes(self.path)          # tried again while another program holds it
        except FileNotFoundError:
            return
        except OSError as err:
            # not a damaged file: it is left where it is, and nothing is saved over it (`save`)
            self.unread = True
            self.load_note = UNREAD.format(path=self.path, why=err.strerror or err)
            return
        try:
            blob = json.loads(data.decode("utf-8"))
            if not isinstance(blob, dict) or blob.get("version") not in (1, 2, VERSION):
                raise ValueError("not a project file of this version")
            projects = [Project(str(p["name"]), [str(f) for f in p.get("folders", [])], *_parts_from(p))
                        for p in blob["projects"]]
            for p in projects:
                p.ranges = _without_twins(p.ranges)
            joined = []
            for p in projects:
                p.ranges, said, _apart = join_ranges(p.ranges)
                for space in SPACES[1:]:              # every number space joins alike
                    there, more, _apart = join_ranges(p.ranges_of(space))
                    setattr(p, SPACE_ATTR[space], there)
                    said += [f"{space}: {line}" for line in more]
                joined += [f"{p.name}: {line}" for line in said]
        except (ValueError, KeyError, TypeError) as err:
            aside = self.path + ".bad"
            n = 1
            while os.path.exists(aside):           # an earlier bad file is never overwritten
                n += 1
                aside = f"{self.path}.bad{n}"
            try:
                os.replace(self.path, aside)
                self.load_note = (f"The project list could not be read ({err}); it was kept "
                                  f"as {os.path.basename(aside)} and the list starts empty.")
            except OSError:
                self.unread = True             # it could not be moved aside: it is not written over either
                self.load_note = UNREAD.format(path=self.path, why=err)
            return
        self.projects = projects
        self._saved = self._blobs()
        if joined:
            # his: the ranges he already has are joined once, as
            # they are read, said once (`join_note`) and saved as every change is
            self.join_note = "Ranges joined: " + " ".join(joined)
            try:
                self.save()
            except OSError:
                pass                           # joined again at the next start; the next change saves it

    def _blobs(self):
        return copy.deepcopy([{"name": p.name, "folders": list(p.folders), **parts_blob(p)} for p in self.projects])

    def save(self):
        if self.unread:
            raise OSError(errno.EIO, NOT_OVER)
        blobs = self._blobs()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        safewrite.write_text(self.path, json.dumps({"version": VERSION, "projects": blobs}, indent=1))
        self._saved = blobs

    def _changed(self, renamed=None):
        self.revision += 1
        try:
            self.save()
        except OSError as err:
            # the screen never shows a change the disk does not have: the list as last saved
            self.projects = [Project(p["name"], list(p["folders"]), *_parts_from(p)) for p in copy.deepcopy(self._saved)]
            raise NotKept(safewrite.why(err, self.path)) from err
        if self.on_change is not None:
            self.on_change(renamed)

    # ---- looking ----------------------------------------------------------
    def find(self, name):
        want = str(name).strip().lower()
        return next((p for p in self.projects if p.name.lower() == want), None)

    def get(self, name):
        project = self.find(name)
        if project is None:
            raise ProjectError(f"There is no project called \"{name}\".")
        return project

    def folder_owner(self, folder):
        """The project a folder is assigned to, or None."""
        key = norm(folder)
        return next((p for p in self.projects if any(norm(f) == key for f in p.folders)), None)

    def all_folders(self):
        return [(p.name, f) for p in self.projects for f in p.folders]

    def project_of(self, path):
        """(project, folder): the project whose assigned folder holds `path`
        (the file itself, or a folder), the deepest folder when one is inside
        another; (None, None) when none does. Compares names, reads nothing."""
        key = norm(path)
        best = None
        for p in self.projects:
            for f in p.folders:
                fk = norm(f).rstrip(os.sep)
                if (key == fk or key.startswith(fk + os.sep)) and (best is None or len(fk) > best[0]):
                    best = (len(fk), p, f)
        return (best[1], best[2]) if best else (None, None)

    # ---- projects ---------------------------------------------------------
    def _check_name(self, name, keep=None):
        text = str(name).strip()
        if not text:
            raise ProjectError("Give the project a name.")
        other = self.find(text)
        if other is not None and other is not keep:
            raise ProjectError(f"There is already a project called \"{other.name}\".")
        return text

    def add_project(self, name):
        project = Project(self._check_name(name))
        self.projects.append(project)
        self._changed()
        return project

    def rename_project(self, old, new):
        project = self.get(old)
        was = project.name
        project.name = self._check_name(new, keep=project)
        self._changed(renamed=(was, project.name))
        return project

    def remove_project(self, name):
        """Forget a project. Its folders and files are not touched."""
        self.projects.remove(self.get(name))
        self._changed()

    # ---- folders ----------------------------------------------------------
    def inside_own(self, name, folder):
        """The folder of project `name` that already holds `folder` (it, or one above
        it), or None. Folders are compared as `norm` spells them: case (on Windows),
        "/" or "\\" and a trailing separator do not matter."""
        key = norm(folder).rstrip(os.sep)
        for f in self.get(name).folders:
            fk = norm(f).rstrip(os.sep)
            if key == fk or key.startswith(fk + os.sep):
                return f
        return None

    def absorbed_by(self, name, folder):
        """The folders of project `name` that lie inside `folder`, which assigning
        `folder` would take in."""
        key = norm(folder).rstrip(os.sep)
        return [f for f in self.get(name).folders
                if norm(f).rstrip(os.sep) != key and norm(f).startswith(key + os.sep)]

    def assign_folder(self, name, folder, absorb=False, content=""):
        """Assign a folder to a project. A folder the project already holds (it, or
        one above it, in any spelling) is refused: its files are read once already.
        So is one inside the server content folder's (`content`) own sql or json
        folder under a name ACE does not read there (`content_own_folder`).
        A folder above some of the project's folders takes them in - only with
        `absorb` (the panel asks first, naming them; `absorbed_by`): without it the
        refusal names them. Their reference marks are kept, made relative to the new
        folder."""
        project = self.get(name)
        text = str(folder).strip()
        if not text:
            raise ProjectError("Choose a folder.")
        path = os.path.normpath(os.path.abspath(text))
        owner = self.folder_owner(path)
        if owner is not None:
            raise ProjectError(f"{path} is already assigned to the project \"{owner.name}\".")
        _refuse_content_own(content, path)
        holder = self.inside_own(name, path)
        if holder is not None:
            raise ProjectError(f"{path} is inside {holder}, which is already part of \"{project.name}\": "
                               "its files are read once already.")
        inner = self.absorbed_by(name, path)
        if inner and not absorb:
            raise ProjectError(f"{path} holds folders already part of \"{project.name}\" ("
                               + ", ".join(inner) + "): assigning it takes them in.")
        if inner:
            project.references = _rebased_refs(project.references, inner, path)
            keep = {norm(f) for f in inner}
            project.folders = [f for f in project.folders if norm(f) not in keep]
        project.folders.append(path)
        self._changed()
        return path

    def moved_into(self, name, target, olds, mapping, keep_olds=False):
        """The project's folders after Project ▸ Project folders ▸ "Change project location…"
        (`core.projectfolders.location_plan`): the `olds` give way to `target`, and each
        reference mark follows its file or folder (`mapping`: an old path's key, as
        `projectfolders.mapped` gives it, to its new path). With `keep_olds` (a move
        that stopped part-way) the old folders stay assigned beside `target`, and the
        marks are kept in both forms, so every file is read wherever it is."""
        from .projectfolders import _key
        project = self.get(name)
        target = os.path.normpath(os.path.abspath(target))
        refs = []
        for k in project.references:
            new = None
            for f in olds:
                got = mapping.get(_key(os.path.join(f, *[x for x in k.split("/") if x])))
                if got is not None:
                    new = ref_key(target, got, k.endswith("/"))
                    break
            refs += ([k] if keep_olds or new is None else []) + ([new] if new is not None else [])
        project.references = list(dict.fromkeys(refs))
        gone = set() if keep_olds else {norm(f) for f in olds}
        project.folders = [f for f in project.folders if norm(f) not in gone]
        if norm(target) not in {norm(f) for f in project.folders}:
            project.folders.append(target)
        self._changed()
        return target

    def move_folder(self, folder, to_name):
        """Move an assigned folder to another project, in the registry alone: the
        folder and its files stay where they are. Its reference marks go with it."""
        key = norm(folder)
        owner = self.folder_owner(folder)
        if owner is None:
            raise ProjectError(f"{folder} is not assigned to any project.")
        target = self.get(to_name)
        if target is owner:
            raise ProjectError(f"{folder} is already part of \"{owner.name}\".")
        holder = self.inside_own(target.name, folder)
        if holder is not None:
            raise ProjectError(f"{folder} is inside {holder}, which is already part of \"{target.name}\".")
        if self.absorbed_by(target.name, folder):
            raise ProjectError(f"{folder} holds folders already part of \"{target.name}\": assign it "
                               f"to \"{target.name}\" instead, which takes them in.")
        here = next(f for f in owner.folders if norm(f) == key)
        owner.folders = [f for f in owner.folders if norm(f) != key]
        target.folders.append(here)
        self._changed()
        return here

    def merge_projects(self, source, into):
        """Merge a whole project into another, in the registry alone: every folder of `source` becomes
        `into`'s, and so do its ranges of every number space (with their bands, names and
        colours, joined with `into`'s as a range added is, `join_ranges`), its reference marks
        and its stock tables marked meant; `source` then leaves the list. Nothing on disk
        changes. Returns the sentences about what was joined, or kept apart, and why.

        Refused with the reason, and nothing changed, when the two are one
        project, when a folder of `source` lies inside one of `into`'s or holds one (as
        `move_folder` refuses it), or when the combined ranges of a number space would hold the
        very same numbers twice, kept apart by their names or colours: a project never holds
        a twin (`add_range`). A project kept on GitHub is the caller's to refuse
        (`core/githubsync.py` reads this module, not the other way round)."""
        src, dst = self.get(source), self.get(into)
        if src is dst:
            raise ProjectError(f"\"{src.name}\" cannot be merged into itself. Nothing was changed.")
        for folder in src.folders:
            holder = self.inside_own(dst.name, folder)
            if holder is not None:
                raise ProjectError(f"{folder} of \"{src.name}\" is inside {holder}, which is already part of "
                                   f"\"{dst.name}\". Nothing was changed.")
            if self.absorbed_by(dst.name, folder):
                raise ProjectError(f"{folder} of \"{src.name}\" holds folders already part of \"{dst.name}\". "
                                   "Nothing was changed.")
        merged, said = {}, []
        for space in SPACES:
            got, joined, apart = join_ranges([r.copy() for r in dst.ranges_of(space) + src.ranges_of(space)])
            seen = {}
            for r in got:
                twin = seen.get((r.first, r.last))
                if twin is not None:
                    raise ProjectError(f"\"{dst.name}\" would hold {r.text(space)} twice ({space}): "
                                       f"{_kept_apart(twin, r)}, so the two cannot be joined. Change one of "
                                       "them first. Nothing was changed.")
                seen[(r.first, r.last)] = r
            merged[space] = got
            prefix = "" if space == WCIDS else f"{space}: "
            said += [prefix + line for line in joined + apart]
        for space, got in merged.items():
            setattr(dst, SPACE_ATTR[space], got)
        dst.folders += list(src.folders)
        dst.references = list(dict.fromkeys(dst.references + src.references))
        dst.meant += [m for m in src.meant if m not in dst.meant]
        self.projects.remove(src)
        self._changed()
        return said

    def adopt(self, folders):
        """A project of each folder (`adoptable`), named for it; nothing on disk
        changes. Returns (projects made, sentences for those that were not)."""
        made, notes = [], []
        for path in folders:
            name = os.path.basename(os.path.normpath(path))
            if self.find(name) is not None:
                notes.append(f"{path}: there is already a project called \"{name}\".")
                continue
            if self.project_of(path)[0] is not None:
                notes.append(f"{path} is already part of a project.")
                continue
            self.projects.append(Project(name, [os.path.normpath(os.path.abspath(path))]))
            made.append(name)
        if made:
            self._changed()
        return made, notes

    def content_project(self, name, content, folder_name=None):
        """A new project inside the server's content folder: its folder (named for the
        project unless `folder_name` says otherwise) with the sub folders the toolkit makes
        (`core.projectfolders.make_ace_tree`), and assigned. Everything is
        checked before anything is made; a folder already there is used as it is,
        and a folder already assigned anywhere is refused. Returns (project, root,
        the folders made)."""
        from . import projectfolders
        text = self._check_name(name)
        if not content or not os.path.isdir(content):
            raise ProjectError(f"The content folder {content or '(none set)'} does not exist.")
        root = os.path.normpath(os.path.join(os.path.abspath(content), check_folder_name(folder_name or text)))
        owner, _f = self.project_of(root)
        if owner is not None:
            raise ProjectError(f"{root} is already part of the project \"{owner.name}\".")
        if any(norm(f).startswith(norm(root).rstrip(os.sep) + os.sep) for _p, f in self.all_folders()):
            raise ProjectError(f"{root} holds folders already assigned to projects.")
        try:
            made = projectfolders.make_ace_tree(root)
        except OSError as err:
            raise ProjectError(f"The folders could not be made: {err.strerror or err}.") from None
        project = Project(text, [root])
        self.projects.append(project)
        self._changed()
        return project, root, made

    def default_place(self, name, content):
        """Where the New project window puts a new, empty project by itself:
        `<content>\\<name>`, or "" with no content folder or a name that is no folder name."""
        try:
            return os.path.normpath(os.path.join(os.path.abspath(content), check_folder_name(name))) if content else ""
        except ProjectError:
            return ""

    def check_place(self, name, folder, content="", existing=False):
        """The New project window's checks (Project ▸ New project…), with nothing made or
        changed: returns (name, folder, at the default place), or a ProjectError says why
        not. `existing`: a project made from a folder already on disk, which must be there
        and is used as it is; else a new, empty project whose folder is made. Refused: a
        name the registry or `check_folder_name` refuses (a new folder's own name too); no
        folder; a folder already part of a project, inside one or holding one; one in the
        server content folder's own sql or json folder where ACE never reads it
        (`content_own_folder`, also against the folder above `content` when `content`
        looks like such a folder itself, `content_parent_hint`); for a new project, a
        folder that is there and not empty, unless it is the default place
        `<content>\\<name>`, which `content_project` uses as it is (as New project always
        did), and a place whose parent folder is not there."""
        text = self._check_name(name)
        typed = str(folder or "").strip()
        if not typed:
            raise ProjectError("Choose the folder to make a project of." if existing
                               else "Choose where the project's folder goes.")
        path = os.path.normpath(os.path.abspath(typed))
        default = not existing and bool(content) and norm(path) == norm(self.default_place(text, content))
        if not existing:
            check_folder_name(text if default else os.path.basename(path))
        if existing and not os.path.isdir(path):
            raise ProjectError(f"{path} is not a folder that is there.")
        exact = self.folder_owner(path)
        if exact is not None:
            raise ProjectError(f"{path} is already a folder of the project \"{exact.name}\".")
        owner, holder = self.project_of(path)
        if owner is not None:
            raise ProjectError(f"{path} is inside {holder}, a folder of the project \"{owner.name}\".")
        inner = [(p, f) for p, f in self.all_folders() if norm(f).startswith(norm(path).rstrip(os.sep) + os.sep)]
        if inner:
            raise ProjectError(f"{path} holds folders of other projects: "
                               + ", ".join(f"{f} (\"{p}\")" for p, f in inner) + ".")
        hint = content_parent_hint(content) if content else None
        try:
            _refuse_content_own(content, path)
            if hint is not None:
                _refuse_content_own(hint, path)
        except ProjectError as err:
            if hint is not None:
                raise ProjectError(f"{err} The server content folder is set to {content}, which looks like a "
                                   f"content folder's own {os.path.basename(os.path.normpath(content))} folder: "
                                   f"the content folder is probably {hint} (Folders ▸ Server content folder).") from None
            raise
        if not existing and not default:
            if os.path.lexists(path) and not os.path.isdir(path):
                raise ProjectError(f"{path} is a file, not a folder.")
            if os.path.isdir(path) and os.listdir(path):
                raise ProjectError(f"{path} is there already and is not empty. Choose an empty folder or a new "
                                   "name, or make a project from it as a folder you already have.")
            parent = os.path.dirname(path)
            if not os.path.isdir(parent):
                raise ProjectError(f"The folder {parent} to put it in is not there.")
        if default and not os.path.isdir(content):
            raise ProjectError(f"The content folder {content} does not exist.")
        return text, path, default

    def project_at(self, name, folder, content=""):
        """A new, empty project whose folder is `folder` (anywhere: `check_place` first),
        with the sub folders the toolkit makes, and assigned. At the default place it is
        `content_project`, exactly. Returns (project, root, the folders made)."""
        from . import projectfolders
        text, path, default = self.check_place(name, folder, content)
        if default:
            return self.content_project(text, content)
        try:
            made = projectfolders.make_ace_tree(path)
        except OSError as err:
            raise ProjectError(f"The folders could not be made: {err.strerror or err}.") from None
        project = Project(text, [path])
        self.projects.append(project)
        self._changed()
        return project, path, made

    def adopt_folder(self, name, folder, content=""):
        """A project named `name` of one folder already on disk (`check_place`), as `adopt`
        makes one: nothing on disk is made or moved. Returns (project, folder)."""
        text, path, _d = self.check_place(name, folder, content, existing=True)
        project = Project(text, [path])
        self.projects.append(project)
        self._changed()
        return project, path

    def unassign_folder(self, name, folder):
        """Take a folder out of a project. The folder itself is left alone."""
        project = self.get(name)
        key = norm(folder)
        keep = [f for f in project.folders if norm(f) != key]
        if len(keep) == len(project.folders):
            raise ProjectError(f"{folder} is not assigned to \"{project.name}\".")
        project.folders = keep
        self._changed()

    def new_folder(self, parent, folder_name, project_name, content=""):
        """Make a folder named `folder_name` inside `parent` and assign it. One that
        would lie in the server content folder's (`content`) own sql or json folder
        under a name ACE does not read there is refused (`content_own_folder`).

        The only thing here that writes outside the data folder. Everything is
        checked before anything is made, and a folder that exists is refused,
        never reused. Returns the new folder's path."""
        project = self.get(project_name)
        text = check_folder_name(folder_name)
        if not parent or not os.path.isdir(parent):
            raise ProjectError(f"The folder {parent or '(none chosen)'} to put it in does not exist.")
        path = os.path.abspath(os.path.join(parent, text))
        if os.path.lexists(path):
            raise ProjectError(f"{path} already exists. Choose another name, or assign "
                               "that folder as it is.")
        _refuse_content_own(content, path)
        owner = self.folder_owner(path)
        if owner is not None:
            raise ProjectError(f"{path} is already assigned to the project \"{owner.name}\".")
        try:
            os.mkdir(path)
        except OSError as err:
            raise ProjectError(f"The folder could not be made: {err.strerror or err}.") from None
        project.folders.append(path)
        self._changed()
        return path

    def new_subfolder(self, parent, folder_name):
        """Make a folder named `folder_name` inside `parent`, which must be an
        assigned folder or a folder inside one. Nothing is assigned: it is part of
        the project its parent belongs to. Returns the new folder's path."""
        text = check_folder_name(folder_name)
        if not parent or not os.path.isdir(parent):
            raise ProjectError(f"The folder {parent or '(none chosen)'} to put it in does not exist.")
        if self.project_of(parent)[0] is None:
            raise ProjectError(f"{parent} is not inside a folder assigned to a project.")
        path = os.path.abspath(os.path.join(parent, text))
        if os.path.lexists(path):
            raise ProjectError(f"{path} already exists. Choose another name.")
        try:
            os.mkdir(path)
        except OSError as err:
            raise ProjectError(f"The folder could not be made: {err.strerror or err}.") from None
        return path

    # ---- reference files ----------------------------------------------------
    def mark_reference(self, name, keys, on=True):
        """Mark (or, with `on` False, unmark) reference files of a project by their
        keys (`ref_key`). Returns how many marks changed."""
        project = self.get(name)
        have = {_ref_match(k): k for k in project.references}
        changed = 0
        for key in keys:
            m = _ref_match(str(key))
            if on and m not in have:
                have[m] = str(key)
                changed += 1
            elif not on and m in have:
                del have[m]
                changed += 1
        if changed:
            project.references = sorted(have.values())
            self._changed()
        return changed

    # ---- ranges -----------------------------------------------------------
    def _overlap_notes(self, project, rng, skip=None, space=WCIDS):
        notes = []
        for other in self.projects:
            for i, r in enumerate(other.ranges_of(space)):
                if other is project and i == skip:
                    continue
                if rng.overlaps(r):
                    where = ("this project" if other is project
                             else f"the project \"{other.name}\"")
                    notes.append(f"{rng.text(space)} overlaps {r.text(space)} of {where}.")
        return notes

    def _join(self, project, about, space=WCIDS):
        """Join the project's ranges of one number space (`join_ranges`), keeping in
        `join_said` what was joined, and what touching `about` was kept apart and why."""
        attr = SPACE_ATTR[space]
        joined_ranges, joined, apart = join_ranges(getattr(project, attr), about)
        setattr(project, attr, joined_ranges)
        self.join_said = joined + apart

    def _notes_after_join(self, project, first, last, space=WCIDS):
        """The overlap sentences for the range now holding first..last: those of
        another project, and of this project's ranges that stayed apart."""
        ranges = project.ranges_of(space)
        at = next((i for i, r in enumerate(ranges) if r.first <= first and last <= r.last), None)
        if at is None:
            return []
        return self._overlap_notes(project, ranges[at], skip=at, space=space)

    def add_range(self, name, first, last, note="", colour="", space=WCIDS, floor=False):
        """Give a project a range of WCIDs (or of another number space, SPACES).
        Returns sentences about overlaps: they are allowed, and reported. `floor`: refuse a
        WCID range below 100,000 or above 2,147,483,647 (`floor_fault`; the Projects tab asks it)."""
        project = self.get(name)
        check_range(first, last, space)
        if floor and floor_fault(space, int(first), int(last)):
            raise ProjectError(floor_fault(space, int(first), int(last)) + " Nothing was added.")
        rng = Range(int(first), int(last), str(note).strip(), [], clean_colour(colour))
        # a project never holds
        # the very same range twice (a file with such twins loses one when it is read)
        twin = next((r for r in project.ranges_of(space) if (r.first, r.last) == (rng.first, rng.last)), None)
        if twin is not None:
            raise ProjectError(f"{twin.text()} is already a range of {project.name}. Nothing was added.")
        project.ranges_of(space).append(rng)
        self._join(project, (rng.first, rng.last), space)
        notes = self._notes_after_join(project, rng.first, rng.last, space)
        self._changed()
        return notes

    def set_range(self, name, index, first, last, note="", colour=None, space=WCIDS, floor=False):
        """Change a range; `colour` None keeps the one it has, "" clears it. `floor`: as in
        `add_range`, but a range already beyond a limit may keep it (`floor_fault`'s `was`)."""
        project = self.get(name)
        ranges = project.ranges_of(space)
        if not 0 <= index < len(ranges):
            raise ProjectError("That range is no longer there.")
        check_range(first, last, space)
        keep = ranges[index]
        if floor and floor_fault(space, int(first), int(last), (keep.first, keep.last)):
            raise ProjectError(floor_fault(space, int(first), int(last), (keep.first, keep.last))
                               + " Nothing was changed.")
        rng = Range(int(first), int(last), str(note).strip(), keep.copy().bands,
                    keep.colour if colour is None else clean_colour(colour))
        left = [b for b in rng.bands if b.first < rng.first or b.last > rng.last]
        if left:
            raise ProjectError(f"The range cannot become {rng.first:,} to {rng.last:,}: its band "
                               f"{left[0].text()} would be left outside it. Move or remove the band "
                               "first (Split into bands…). Nothing was changed.")
        ranges[index] = rng
        self._join(project, (rng.first, rng.last), space)
        notes = self._notes_after_join(project, rng.first, rng.last, space)
        self._changed()
        return notes

    def set_colour(self, name, index, colour, space=WCIDS):
        """Give one range a colour of its own ("#rrggbb"), or "" for its project's."""
        project = self.get(name)
        ranges = project.ranges_of(space)
        if not 0 <= index < len(ranges):
            raise ProjectError("That range is no longer there.")
        ranges[index].colour = clean_colour(colour)
        self._changed()

    def set_bands(self, name, index, bands):
        """Divide a range of a project into these bands (none: undivided again).
        Refused with the reason, and nothing changed, when one has no kind, starts
        after it ends, lies outside the range or overlaps another."""
        project = self.get(name)
        if not 0 <= index < len(project.ranges):
            raise ProjectError("That range is no longer there.")
        project.ranges[index].bands = check_bands(project.ranges[index], bands)
        self._changed()
        return project.ranges[index].bands

    def remove_range(self, name, index, space=WCIDS):
        project = self.get(name)
        ranges = project.ranges_of(space)
        if not 0 <= index < len(ranges):
            raise ProjectError("That range is no longer there.")
        del ranges[index]
        self._changed()

    def overlap_text(self, name, first, last, skip=None, space=WCIDS):
        """What the dialog says while a range is typed: which range of which
        project the numbers would overlap, what is wrong with them, or that
        nothing overlaps. Changes nothing."""
        try:
            words = ("first number", "last number") if space == CLOTHING_IDS else ("first WCID", "last WCID")
            a, b = parse_number(space, first, words[0]), parse_number(space, last, words[1])
            check_range(a, b, space)
            notes = self._overlap_notes(self.get(name), Range(a, b), skip, space)
        except ProjectError as err:
            return str(err)
        return " ".join(notes) if notes else (
            f"{number_text(space, a)} to {number_text(space, b)} overlaps no range of any project.")

    def overlap_faults(self, first, last, space=WCIDS):
        """The sentences `_overlap_notes` gives for a range of a project not yet made (the very
        words Ranges ▸ Add a range… shows), joined; "" when none. Changes nothing."""
        return " ".join(self._overlap_notes(None, Range(int(first), int(last)), None, space))

    def stretch_range(self, name, index, wcids, apply=True, floor=False):
        """Grow the range he picked until it covers the WCIDs, as a `Stretch` saying
        what was (with `apply` False: would be) done. A range is one unbroken run, so
        it takes every number between as well, and the Stretch says how many. A WCID
        already inside one of the project's ranges is left; one inside another
        project's range is refused and named, and the range does not grow for it.
        A stretch that would run into any other range - this project's or
        another's - is not made at all, and says which. `floor`: a WCID below 100,000 or
        above 2,147,483,647 is refused and named (`outside`), as in `add_range`."""
        project = self.get(name)
        if not 0 <= index < len(project.ranges):
            raise ProjectError("That range is no longer there.")
        rng = project.ranges[index]
        out = Stretch(project.name, rng.copy(), rng.first, rng.last)
        for w in sorted({int(w) for w in wcids}):
            if project.holds(w):
                out.already.append(w)
                continue
            if floor and floor_fault(WCIDS, w, w):
                out.outside.append(w)
                continue
            other = next(((p.name, r) for p in self.projects if p is not project
                          for r in p.ranges if w in r), None)
            if other is not None:
                out.refused.append((w, other[0], other[1]))
            else:
                out.covered.append(w)
        if not out.covered:
            return out
        out.first, out.last = min(rng.first, out.covered[0]), max(rng.last, out.covered[-1])
        hits = self._overlap_notes(project, Range(out.first, out.last), skip=index)
        if hits:
            out.blocked = (f"The range {rng.text()} cannot grow to {out.first:,} to {out.last:,}: "
                           + " ".join(hits) + " Nothing was changed.")
            return out
        if apply:
            project.ranges[index] = Range(out.first, out.last, rng.note, rng.bands, rng.colour)
            self._join(project, (out.first, out.last))
            self._changed()
        return out

    def claim_wcids(self, name, wcids, apply=True, floor=False):
        """Add WCIDs to a project's ranges, as a `Claim` saying what was (with
        `apply` False: would be) done. A number already inside one of the project's
        ranges is left; one inside another project's range is refused and named;
        the rest are added - a run of consecutive numbers as one range, a run that
        touches one of the project's ranges by extending that range. `floor`: as in
        `stretch_range`."""
        project = self.get(name)
        claim = Claim(project.name)
        want = []
        for w in sorted({int(w) for w in wcids}):
            if project.holds(w):
                claim.already.append(w)
                continue
            if floor and floor_fault(WCIDS, w, w):
                claim.outside.append(w)
                continue
            other = next(((p.name, r) for p in self.projects if p is not project
                          for r in p.ranges if w in r), None)
            if other is not None:
                claim.refused.append((w, other[0], other[1]))
            else:
                want.append(w)
        runs = []
        for w in want:
            if runs and runs[-1][1] == w - 1:
                runs[-1][1] = w
            else:
                runs.append([w, w])
        ranges = [r.copy() for r in project.ranges]
        for a, b in runs:
            below = next((r for r in ranges if r.last == a - 1), None)
            above = next((r for r in ranges if r.first == b + 1), None)
            if below is not None:
                claim.extended.append((below.text(), a, b))
                below.last = b
            elif above is not None:
                claim.extended.append((above.text(), a, b))
                above.first = a
            else:
                ranges.append(Range(a, b))
                claim.new.append((a, b))
        if apply and runs:
            project.ranges = ranges
            self._join(project, (runs[0][0], runs[-1][1]))
            self._changed()
        return claim

    def cut_range(self, name, index, first, last, apply=True, space=WCIDS):
        """Take first..last out of one range of a project, as a `Cut` saying what it
        becomes (with `apply` False: would become). What is left either side keeps
        the range's name and colour; each band is cut the same way, and one left
        with nothing goes. Nothing left: the range goes."""
        project = self.get(name)
        ranges = project.ranges_of(space)
        if not 0 <= index < len(ranges):
            raise ProjectError("That range is no longer there.")
        r = ranges[index]
        first, last = max(first, r.first), min(last, r.last)
        if first > last:
            raise ProjectError(f"{r.text()} of {project.name} does not hold those numbers. Nothing was changed.")
        cut = Cut(project.name, r.copy(), first, last)
        for a, b in without(r.first, r.last, [(first, last)]):
            cut.pieces.append(Range(a, b, r.note, [Band(max(a, x.first), min(b, x.last), x.kind, x.note)
                                                   for x in r.bands if x.first <= b and a <= x.last], r.colour))
        for x in r.bands:
            parts = [y for p in cut.pieces for y in p.bands if y.kind == x.kind and y.note == x.note
                     and x.first <= y.first and y.last <= x.last]
            if not parts:
                cut.emptied.append(x)
            elif len(parts) > 1 or (parts[0].first, parts[0].last) != (x.first, x.last):
                cut.bands.append((x, parts))
        if apply:
            ranges[index:index + 1] = cut.pieces
            self.join_said = []
            self._changed()
        return cut

    # ---- wielded treasure types --------------------------------------------
    def _treasure_range(self, project, index):
        if not 0 <= index < len(project.treasure_ranges):
            raise ProjectError("That treasure type range is no longer there.")
        return project.treasure_ranges[index]

    def set_treasure_bands(self, name, index, bands):
        """Divide a treasure range into named bands (none: undivided again).
        Refused with the reason, and nothing changed, when one has no name, starts
        after it ends, lies outside the range or overlaps another."""
        project = self.get(name)
        rng = self._treasure_range(project, index)
        rng.bands = check_bands(rng, bands, named=True)
        self._changed()
        return rng.bands

    # ---- a Levers band cut from a Controllers band -----------------------------
    def split_levers(self, name, index, band, cut):
        """Cut band `band` of range `index`, a Controllers band, in two: its
        numbers below `cut` stay Controllers and `cut` to its last become a
        Levers band. Only for a project with no Levers band yet (a band from
        before levers had a kind of their own loads as Controllers). Nothing is
        renumbered: a lever already below the cut stays where it is (and is then
        noted as another kind). Returns the two bands."""
        project = self.get(name)
        if not 0 <= index < len(project.ranges):
            raise ProjectError("That range is no longer there.")
        rng = project.ranges[index]
        if not 0 <= band < len(rng.bands) or rng.bands[band].kind != CONTROLS:
            raise ProjectError("Pick a Building blocks band to split a Levers band off.")
        if has_levers_band(project):
            raise ProjectError(f"\"{project.name}\" already has a Levers band.")
        b = rng.bands[band]
        cut = int(cut)
        if not b.first < cut <= b.last:
            raise ProjectError(f"The Levers band must start inside the band, after its first number: "
                               f"{b.first + 1:,} to {b.last:,}.")
        bands = [x for i, x in enumerate(rng.bands) if i != band]
        bands += [Band(b.first, cut - 1, CONTROLS, b.note), Band(cut, b.last, LEVERS)]
        rng.bands = check_bands(rng, bands)
        self._changed()
        return [x for x in rng.bands if x.first in (b.first, cut)]

    # ---- stock treasure tables edited on purpose -----------------------------
    def set_parts(self, name, parts):
        """Put a project's ranges, reference marks and meant tables in place of its own,
        from `parts` (a Project from `parts_from`): the GitHub project file taken
        (`core/githubsync.py`). Its name and folders stay."""
        project = self.get(name)
        project.ranges = [r.copy() for r in parts.ranges]
        project.references = list(parts.references)
        project.recipe_ranges = [r.copy() for r in parts.recipe_ranges]
        project.meant = [list(m) for m in parts.meant]
        project.treasure_ranges = [r.copy() for r in parts.treasure_ranges]
        project.clothing_ranges = [r.copy() for r in parts.clothing_ranges]
        self._changed()

    def mark_meant(self, name, marks, on=True):
        """Mark (or unmark) stock treasure tables of a project as edited on
        purpose: each mark is (kind, treasure_Type, the file's `ref_key`). Returns
        how many marks changed."""
        project = self.get(name)
        have = {(m[0], m[1], _ref_match(m[2])): list(m) for m in project.meant}
        changed = 0
        for kind, ttype, key in marks:
            k = (str(kind), int(ttype), _ref_match(str(key)))
            if on and k not in have:
                have[k] = [str(kind), int(ttype), str(key)]
                changed += 1
            elif not on and k in have:
                del have[k]
                changed += 1
        if changed:
            project.meant = sorted(have.values())
            self._changed()
        return changed


def outside_text(wcids):
    """The line for WCIDs a claim or a stretch refused for the floor or the top (`floor_fault`)."""
    return (f"Refused: {counted(len(wcids), 'WCID lies', 'WCIDs lie')} below {WCID_FLOOR:,} or above {WCID_TOP:,} "
            f"({wcids[0]:,}"
            + (f" to {wcids[-1]:,}" if len(wcids) > 1 else "") + "): a range lies from "
            f"{WCID_FLOOR:,} to {WCID_TOP:,}.")


@dataclass
class Stretch:
    """What stretching one range of a project over a set of WCIDs does."""
    project: str
    was: object = None                              # the Range as it is
    first: int = 0                                  # what it becomes
    last: int = 0
    covered: list = field(default_factory=list)     # the WCIDs it grows to hold
    already: list = field(default_factory=list)     # inside one of the project's ranges already
    refused: list = field(default_factory=list)     # (WCID, project, Range) held by another
    outside: list = field(default_factory=list)     # WCIDs below the floor or above the top (`floor_fault`)
    blocked: str = ""                               # why it cannot grow that far, or ""

    @property
    def grows(self):
        return bool(self.covered) and not self.blocked

    def lines(self, limit=8):
        out = []
        if self.blocked:
            out.append(self.blocked)
        elif self.covered:
            more = (self.last - self.first + 1) - self.was.size
            out.append(f"The range {self.was.text()} becomes {self.first:,} to {self.last:,}: "
                       f"{counted(more, 'more number')}, {len(self.covered):,} of them picked.")
        if self.already:
            out.append(f"{len(self.already):,} already inside the ranges of {self.project}.")
        out += [f"Refused: {w:,} is inside {r.text()} of the project \"{p}\"."
                for w, p, r in self.refused[:limit]]
        if len(self.refused) > limit:
            out.append(f"… and {len(self.refused) - limit} more refused.")
        if self.outside:
            out.append(outside_text(self.outside))
        return out


@dataclass
class Cut:
    """What taking numbers out of one range of a project does."""
    project: str
    was: object = None                              # the Range as it is
    first: int = 0                                  # the numbers taken out
    last: int = 0
    pieces: list = field(default_factory=list)      # the Ranges left, in order
    bands: list = field(default_factory=list)       # (Band as it is, [what is left of it])
    emptied: list = field(default_factory=list)     # Bands left with nothing: they go

    def span(self):
        return f"{self.first:,}" if self.first == self.last else f"{self.first:,} to {self.last:,}"

    def lines(self):
        """What it becomes, in sentences, for the question."""
        named = (f", both named {self.was.note}" if self.was.note else "") + \
            (f", both in {self.was.colour}" if self.was.colour else "")
        spans = [f"{p.first:,} to {p.last:,}" if p.first != p.last else f"{p.first:,}" for p in self.pieces]
        if len(spans) == 2:
            out = [f"It becomes two ranges, {spans[0]} and {spans[1]}{named}."]
        elif spans:
            out = [f"It becomes {spans[0]}" + (f", still named {self.was.note}" if self.was.note else "") + "."]
        else:
            out = [f"Nothing of it is left: the range {self.was.text()} goes."]
        for x, parts in self.bands:
            left = " and ".join(f"{y.first:,} to {y.last:,}" for y in parts)
            out.append(f"Its band {x.text()} is cut " + (f"in two: {left}." if len(parts) > 1 else f"to {left}."))
        out += [f"Its band {x.text()} lies wholly in {self.span()} and goes." for x in self.emptied]
        if self.was.bands and not self.bands and not self.emptied:
            out.append("No band of it is cut.")
        return out


@dataclass
class Claim:
    """What claiming a set of WCIDs for a project does."""
    project: str
    new: list = field(default_factory=list)         # (first, last) of each new range
    extended: list = field(default_factory=list)    # (the range as it was, first, last added)
    already: list = field(default_factory=list)     # WCIDs inside the project's ranges already
    refused: list = field(default_factory=list)     # (WCID, project, Range) held by another
    outside: list = field(default_factory=list)     # WCIDs below the floor or above the top (`floor_fault`)

    @property
    def count(self):
        return sum(b - a + 1 for a, b in self.new) + sum(b - a + 1 for _t, a, b in self.extended)

    def lines(self, limit=8):
        """Sentences for the question and the notice."""
        def span(a, b):
            return f"{a:,}" if a == b else f"{a:,} to {b:,}"
        out = [f"New range {span(a, b)}." for a, b in self.new[:limit]]
        if len(self.new) > limit:
            out.append(f"… and {len(self.new) - limit} more new ranges.")
        out += [f"{span(a, b)} added to the range {t}." for t, a, b in self.extended[:limit]]
        if len(self.extended) > limit:
            out.append(f"… and {len(self.extended) - limit} more ranges extended.")
        if self.already:
            out.append(f"{len(self.already):,} already inside the ranges of {self.project}.")
        out += [f"Refused: {w:,} is inside {r.text()} of the project \"{p}\"."
                for w, p, r in self.refused[:limit]]
        if len(self.refused) > limit:
            out.append(f"… and {len(self.refused) - limit} more refused.")
        if self.outside:
            out.append(outside_text(self.outside))
        return out


# ---- what is on disk -------------------------------------------------------

@dataclass
class FolderScan:
    folder: str
    exists: bool = True
    total: int = 0                      # .sql files seen
    weenies: list = field(default_factory=list)
    unread: list = field(default_factory=list)   # .sql files with nothing readable in them
    complete: bool = True               # False when stopped part-way
    others: list = field(default_factory=list)   # projectsql.Other: each .sql with no weenie in it
    dirs: list = field(default_factory=list)     # every subfolder, relative, "/" between parts


def scan_folder(folder, cache_root=None, on_progress=None, should_stop=None):
    """Every weenie under a folder, as a FolderScan. No widget, safe on a thread.

    Runs `index_folder` with its on-disk cache (keyed on each file's size and
    mtime) and takes each file's whole entry from that one walk: class name and
    type, which the file list does not carry, and the files with no weenie in them.
    Those are classified here, on the caller's thread, as the walk reaches each
    (`projectsql.classify_one`, with a cache of its own beside the index's, same key;
    a file the walk has just read is classified from the bytes it read, never opened a
    second time, and one the index's cache knows holds no weenie is not opened by the
    index at all): `others` holds every one,
    `unread` the paths of those with nothing readable in them. `dirs` is every
    subfolder, empty ones too, so a folder just made shows in the tree. A folder
    that is gone comes back with `exists` False; it is a finding, not an error.
    `on_progress(done, total)` is called as files are read."""
    if not os.path.isdir(folder):
        return FolderScan(folder, exists=False)
    where = cache_path_for(folder, cache_root or settings.cache_dir("projects"))
    cache = Cache(where)
    other_cache = psql.OtherCache(where[:-5] + " other.json")
    entries, others = [], []
    _rows, total = index_folder(
        folder, True, cache, should_stop=should_stop, batch=250,
        on_batch=(lambda r, done, tot: on_progress(done, tot)) if on_progress else None,
        entries=entries, placeholders=True,       # a blank placeholder's file is a project's weenie too
        on_unread=lambda path, st, raw: others.append(psql.classify_one(path, other_cache, st, raw)))
    stopped = bool(should_stop and should_stop())
    if stopped:
        others = []                        # a scan stopped part-way is never kept: nothing to say of them
    else:
        other_cache.save({o.path for o in others})
    entries.sort(key=lambda e: e.as_row()[1:])
    found = [Found(e.class_id, e.name, e.class_name, e.type, e.path, e.facts) for e in entries]
    return FolderScan(folder, True, total, found, [o.path for o in others if o.kind in psql.BROKEN],
                      not stopped, others, [] if stopped else subfolders(folder))


JOIN_FOR = 10.0     # seconds a finished read may still be joined (`Projects.read_folder`)


class _Read:
    """A `Projects.read_folder` under way: what `told` was as it began, its scan once done."""

    def __init__(self, told):
        self.told = told
        self.ended = 0.0                   # time.monotonic() as it finished
        self.scan = None
        self.done = threading.Event()


def _with_files(scan, paths):
    """A copy of `scan` with these files as they are on disk now: each read again on its
    own as `scan_folder` reads it (a weenie by `index.scan_file`, any other `.sql` by
    `projectsql.classify_one` from the bytes that read), one no longer there dropped, a new subfolder added. What
    `Projects.wrote` keeps: a few files read, never the whole folder walked."""
    keys = {norm(p) for p in paths}
    weenies = [f for f in scan.weenies if norm(f.path) not in keys]
    others = [o for o in scan.others if norm(o.path) not in keys]
    dirs = set(scan.dirs)
    root = scan.folder.rstrip("/" + os.sep)
    loose = []
    for path in dict.fromkeys(paths):
        if not is_weenie_file(path) or not os.path.isfile(path):
            continue
        rel = os.path.relpath(os.path.dirname(path), root).replace(os.sep, "/")
        if rel.startswith("..") or any(part.startswith(".") for part in rel.split("/") if part != "."):
            continue                       # outside the folder, or in a dot-folder the walk skips
        if rel != ".":
            parts = rel.split("/")
            dirs.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
        kept = []
        e = scan_file(path, kept)
        if e is None:
            loose.append(psql.classify_one(path, raw=kept[0] if kept else None))
        else:
            weenies.append(Found(e.class_id, e.name, e.class_name, e.type, e.path, e.facts))
    others += loose
    weenies.sort(key=lambda f: (f.wcid, f.name))
    return FolderScan(scan.folder, True, len(weenies) + len(others), weenies,
                      [o.path for o in others if o.kind in psql.BROKEN], True, others, sorted(dirs))


def subfolders(folder):
    """Every folder under `folder`, relative to it with "/" between parts, sorted;
    dot-folders are skipped as the index skips them."""
    out, root = [], folder.rstrip("/" + os.sep)
    for dirpath, dirs, _files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        base = dirpath[len(root) + 1:].replace(os.sep, "/")
        out.extend(f"{base}/{d}" if base else d for d in dirs)
    return sorted(out)


class Projects:
    """The service panels are handed: the registry, the scans, and the answers.

        projects.who_has(500500)        every file that defines it
        projects.next_free("MyProject")      the lowest unused number in its ranges

    Scans are made elsewhere (`scan_folder`, on a thread) and handed to `set_scan`.
    Until a folder has been scanned it knows nothing of what is in it.
    Every save in every panel tells it the files written (`wrote`, the one door), so
    its answers and every watcher of its scans follow without a Rescan.
    """

    def __init__(self, path=None, cache_root=None, stock=None, stock_treasure=None):
        self.stock = stock or {}           # WCID -> name: ACE-World's own weenies, the built-in reference
        self.stock_treasure = stock_treasure or {}   # {"wielded": types, "death": types} ACE-World ships
        self.stock_recipes = frozenset()   # base ACE's recipe ids, once a panel has read them
        self.stock_clothing = frozenset()  # the portal dat's ClothingBase ids, read with them (`core.clothingstock`)
        self.base_key, self.base_lists = None, None   # set_base
        self.registry = Registry(path)
        self.cache_root = cache_root
        self.scans = {}                    # norm(folder) -> FolderScan
        self._scan_revision = 0
        self._survey = None
        self._built_at = None
        self._listeners = []               # bound methods, held weakly: told "current" or "registry"
        self._holders = {}                 # key -> weak method giving the WCIDs an unsaved plan holds (`hold`)
        self._plans = None                 # core.projectplan.Cache: each project's Plan.json, kept by size and mtime
        self._plan_revision = 0            # changed by `save_plan`: the survey is built again
        self._scan_watchers = []           # bound methods, held weakly: given each folder read (`watch_scans`)
        self._plan_watchers = []           # bound methods, held weakly: given a project's name on each plan saved
        self._scan_holders = []            # objects with hold() and release(), held weakly (`hold_during_scans`)
        self._told = {}                    # norm(folder) -> times `wrote` or `reread` changed its scan
        self._reads = {}                   # norm(folder) -> _Read: a `read_folder` under way, on some thread
        self._reads_lock = threading.Lock()
        self.registry.on_change = self._registry_changed
        self._current = self._first_current()
        from core import decallink
        decallink.attach_projects(self)
        decallink.refresh()

    # ---- the current project (the Project menu) ------------------------------
    def _first_current(self):
        """The project remembered, if it still exists; else, once, the first
        project an old per-panel choice names (`OLD_PICKS`), which is then
        remembered here and the old keys left as they are."""
        name = settings.load_value(CURRENT_KEY, None)
        if name is not None:              # set before, even to "no project": never seeded again
            p = self.registry.find(name) if name else None
            return p.name if p is not None else None
        for key in OLD_PICKS:
            p = self.registry.find(settings.load_value(key, "") or "")
            if p is not None:
                settings.save_value(CURRENT_KEY, p.name)
                return p.name
        return None

    def current(self):
        """The current project's name, or None for "No project" (a project removed
        is let go of as the registry says so, `_registry_changed`)."""
        return self._current

    def current_project(self):
        """The current `Project`, or None."""
        name = self.current()
        return self.registry.find(name) if name else None

    def set_current(self, name):
        """Make a project the current one (None or "" for none), remember it and
        tell every listener. A name no project has raises ProjectError."""
        name = self.registry.get(name).name if name else None
        if name == self._current:
            return
        self._current = name
        settings.save_value(CURRENT_KEY, name or "")
        self._tell("current")
        from core import decallink
        decallink.refresh()

    # ---- the templates (core/templateproject.py) ----------------------------------
    def template(self):
        """The library's name, as panels say it (`templateproject.LIBRARY_NAME`). The
        templates are no project of his: they are a folder in his documents."""
        from core import templateproject
        return templateproject.LIBRARY_NAME

    def is_template_file(self, path):
        """Whether `path` is one of the templates: inside the library's folder. Then a
        panel shows it read-only and copies it."""
        from core import templateproject
        return templateproject.inside(path)

    def template_items(self):
        """The library's weenies (`Item`s), read now (the folder index's cache makes it
        quick); []."""
        from core import projectfolders, templateproject
        where = templateproject.folder(self, projectfolders.WEENIES)
        if not where or not os.path.isdir(where):
            return []
        name = templateproject.LIBRARY_NAME
        return [Item(f, name, where) for f in scan_folder(where, self.cache_root).weenies]

    def listen(self, method):
        """Call a bound method with "current" when the current project changes and
        "registry" when any project, folder or range does. Held weakly, so a
        closed panel just stops hearing."""
        self._listeners.append(weakref.WeakMethod(method))

    def _registry_changed(self, renamed=None):
        what = "registry"
        if renamed and self._current == renamed[0]:
            self._current = renamed[1]
            settings.save_value(CURRENT_KEY, renamed[1])
            what = "current"
        elif self._current is not None and self.registry.find(self._current) is None:
            self._current = None
            settings.save_value(CURRENT_KEY, "")
            what = "current"
        self._tell(what)
        from core import decallink
        decallink.refresh()

    def _tell(self, what):
        for ref in list(self._listeners):
            method = ref()
            if method is None:
                self._listeners.remove(ref)
            else:
                method(what)

    # ---- scans --------------------------------------------------------------
    def set_scan(self, scan, since=None):
        """Keep a folder's scan and tell every watcher (`watch_scans`). `since` is
        what `told(folder)` was when the read began: a read begun before a save told
        the folder (`wrote`) is older than what is kept, and is dropped - False, so a
        reader on a thread reads the folder again rather than undo the save."""
        if since is not None and self.told(scan.folder) != since:
            return False
        with self._reads_lock:             # a finished read is joined no more once a scan is kept
            under = self._reads.get(norm(scan.folder))
            if under is not None and under.done.is_set():
                del self._reads[norm(scan.folder)]
        self.scans[norm(scan.folder)] = scan
        self._scan_revision += 1
        holders = [h for h in (ref() for ref in self._scan_holders) if h is not None]
        for h in holders:
            h.hold()
        try:
            for ref in list(self._scan_watchers):
                method = ref()
                if method is None:
                    self._scan_watchers.remove(ref)
                else:
                    method(scan)
        finally:
            for h in reversed(holders):
                h.release()
        return True

    # ---- the one door every save goes through -------------------------------------
    def told(self, folder):
        """How many times `wrote` has changed this folder's scan: a reader on a thread
        notes it before reading and hands it to `set_scan` after (`since`)."""
        return self._told.get(norm(folder), 0)

    def wrote(self, *paths):
        """Every panel calls this once it has written (or removed) files: it is how the
        Project panel's counts, every list of a project's weenies and every "next free"
        number learn of a save without Rescan. Each path is put into the scan of the
        deepest assigned folder holding it, as that folder's own read would have it - the
        file read again on its own (`index.scan_file`; a file that is no weenie
        classified as the scan does), or dropped when it is gone - and every watcher is
        told once a folder. A folder no complete scan holds yet is read whole now (the
        folder index's cache makes that quick). Nothing is read from a thread and no
        file is held after: a save is never refused because of it. A path in no
        project's folder tells nothing. Returns the folders told."""
        groups = {}
        from core import templateproject
        library = None
        for path in paths:
            if not path:
                continue
            if templateproject.inside(path):          # a template: the library's folder is read again
                library = templateproject.root()
                continue
            _p, folder = self.registry.project_of(path)
            if folder is not None:
                groups.setdefault(folder, []).append(path)
        if library is not None and os.path.isdir(library):
            self._told[norm(library)] = self._told.get(norm(library), 0) + 1
            self.scan(library)
        for folder, these in groups.items():
            key = norm(folder)
            self._told[key] = self._told.get(key, 0) + 1
            old = self.scans.get(key)
            if old is None or not old.exists or not old.complete or not os.path.isdir(folder):
                self.scan(folder)
                continue
            self.set_scan(_with_files(old, these))
        return list(groups)

    def reread(self, name):
        """Read every folder of a project again now, on the calling thread, from the files
        on disk: for a panel about to write under a number it worked out earlier (the NPC
        Builder's Save). The folder index's cache keeps it quick: only files changed
        since are opened. Returns the project's folders read."""
        project = self.registry.find(name) if name else None
        if project is None:
            return []
        out = []
        for folder in project.folders:
            if os.path.isdir(folder):
                self._told[norm(folder)] = self._told.get(norm(folder), 0) + 1
                self.scan(folder)
                out.append(folder)
        return out

    def watch_scans(self, method):
        """Call a bound method with each FolderScan as it is kept: a folder read
        again after files were deleted, added or changed in it. Held weakly. The
        Weenie panel's list follows the Project panel this way, so a weenie
        deleted there is not still listed here."""
        self._scan_watchers.append(weakref.WeakMethod(method))

    def hold_during_scans(self, holder):
        """`holder.hold()` before a kept scan's watchers are told and `holder.release()` after, so
        what several of them change is made once (the Explorer: `core.explorer.Explorer.hold`).
        Held weakly."""
        self._scan_holders = [r for r in self._scan_holders if r() is not None]
        self._scan_holders.append(weakref.ref(holder))

    def set_base(self, key, lists):
        """Base ACE's lists (`core.projectbase.BaseLists`) read for `key`, what
        base ACE was set to: kept here, so a panel opened again reads nothing, and
        its recipe ids taken from then on."""
        self.base_key, self.base_lists = key, lists
        self.set_stock_recipes(lists.recipe_ids)
        self.set_stock_clothing(getattr(lists, "clothing_ids", ()))

    def set_stock_clothing(self, ids):
        """The portal dat's ClothingBase ids (`core.clothingstock`), read on a panel's worker: from then on
        they are taken in the ClothingBase number space."""
        ids = frozenset(ids)
        if ids != self.stock_clothing:
            self.stock_clothing = ids
            self._scan_revision += 1

    def set_stock_recipes(self, ids):
        """Base ACE's recipe ids (`core.projectbase`), read on a panel's worker:
        from then on they are taken."""
        ids = frozenset(ids)
        if ids != self.stock_recipes:
            self.stock_recipes = ids
            self._scan_revision += 1

    def drop_scan(self, folder):
        if self.scans.pop(norm(folder), None) is not None:
            self._scan_revision += 1

    def read_folder(self, folder, on_progress=None, should_stop=None, join=False):
        """`scan_folder` for a reader on a thread of its own (the Project panel's worker, the
        Explorer's): read the folder on the calling thread and return its FolderScan. Thread-safe;
        keeps nothing (the caller hands the scan to `set_scan` on the window's thread).

        `join`: a read of the same folder already under way on another thread, begun since the
        folder was last told (`told`: no save since it began), is waited for and its scan returned,
        not read a second time. The window's start asks for every folder with no scan yet twice -
        the Explorer's Weenies for the current project's, the Project panel for all of them - and
        the current project's folder was read by both. Only a read "for a folder not read yet" joins:
        Rescan, Reload from disk and the read after a change ask for a read of their own. A read
        finished whole stays to be joined until a scan of the folder is kept (`set_scan`), for at
        most `JOIN_FOR` seconds: the other reader may ask only once the first has its answer and
        before the window's thread has kept it. A joined read that comes back stopped part-way is
        read here after all; a reader that stops while waiting gets an incomplete scan, as a read
        stopped part-way would give."""
        key = norm(folder)
        while True:
            with self._reads_lock:
                under = self._reads.get(key)
                if under is not None and under.done.is_set() and time.monotonic() - under.ended > JOIN_FOR:
                    under = None
                if not (join and under is not None and under.told == self.told(folder)):
                    mine = _Read(self.told(folder))
                    self._reads[key] = mine
                    break
            while not under.done.wait(0.02):
                if should_stop is not None and should_stop():
                    return FolderScan(folder, complete=False)
            if under.scan is not None and under.scan.complete:
                return under.scan
            join = False                   # it stopped or failed: read it here
        try:
            mine.scan = scan_folder(folder, self.cache_root, on_progress, should_stop)
            return mine.scan
        finally:
            mine.ended = time.monotonic()
            with self._reads_lock:
                if self._reads.get(key) is mine and not (mine.scan is not None and mine.scan.complete):
                    del self._reads[key]           # kept whole: joinable until a scan is kept
            mine.done.set()

    def scan(self, folder, on_progress=None, should_stop=None):
        """Read one folder now, on the calling thread, and keep the result."""
        got = scan_folder(folder, self.cache_root, on_progress, should_stop)
        if got.complete:
            self.set_scan(got)
        return got

    def rescan(self, on_progress=None, should_stop=None):
        """Read every assigned folder now, on the calling thread."""
        for _name, folder in self.registry.all_folders():
            if should_stop and should_stop():
                break
            self.scan(folder, on_progress, should_stop)

    # ---- numbers held by unsaved plans -----------------------------------------------
    def hold(self, key, method):
        """A panel with an unsaved plan lends the WCIDs it holds: `method()` returns them
        (an iterable, empty when it holds none). A bound method, held weakly and asked each
        time `next_free` answers, so it is never older than the plan. One door for every
        panel. `release(key)` ends it."""
        self._holders[key] = weakref.WeakMethod(method)

    def release(self, key):
        self._holders.pop(key, None)

    def held_taken(self, by=None):
        """The WCIDs every holder but `by` holds now."""
        out = set()
        for key, ref in list(self._holders.items()):
            method = ref()
            if method is None:
                self._holders.pop(key, None)
            elif key != by:
                out |= {int(w) for w in (method() or ())}
        return out

    def who_holds(self, wcid, by=None):
        """The key of a panel holding the WCID in an unsaved plan, or None."""
        for key, ref in list(self._holders.items()):
            method = ref()
            if method is not None and key != by and wcid in {int(w) for w in (method() or ())}:
                return key
        return None

    # ---- the answers ---------------------------------------------------------
    @property
    def survey(self):
        at = (self.registry.revision, self._scan_revision, self._plan_revision)
        if self._survey is None or self._built_at != at:
            self._survey = Survey(self.registry.projects, dict(self.scans), self.stock,
                                  self.stock_treasure, self.stock_recipes, self.stock_clothing,
                                  self._planned_rows())
            self._built_at = at
        return self._survey

    # ---- the projects' plans (`core/projectplan.py`) ------------------------------
    def _plan_cache(self):
        if self._plans is None:
            from . import projectplan
            self._plans = projectplan.Cache()
        return self._plans

    def _planned_rows(self):
        """{project name: {WCID: row name}} every project's Plan.json holds, read where the
        survey is built (small files, each read again only when its size or time changed)."""
        from . import projectplan
        cache, out = self._plan_cache(), {}
        for p in self.registry.projects:
            held = cache.get(projectplan.path_of(p)).held()
            if held:
                out[p.name] = held
        return out

    def plan_path(self, name):
        """Where project `name`'s Plan.json is, or None when it has no folder."""
        from . import projectplan
        return projectplan.path_of(self.registry.get(name))

    def plan(self, name):
        """Project `name`'s plan, read now (a new Plan of its own to change and `save_plan`):
        empty with no file, `broken` when the file cannot be read."""
        from . import projectplan
        return projectplan.load(self.plan_path(name))

    def save_plan(self, name, plan):
        """Write project `name`'s plan (`core.projectplan.save`, which refuses a broken one and
        writes nothing for an empty plan with no file); every next free follows at once."""
        from . import projectplan
        path = self.plan_path(name)
        wrote = projectplan.save(path, plan)
        self._plan_revision += 1           # the cache sees the file's new size and time
        for ref in list(self._plan_watchers):
            method = ref()
            if method is None:
                self._plan_watchers.remove(ref)
            else:
                method(name)
        return wrote

    def carry_plan(self, path, old, new):
        """A weenie's file at `path` (where it is now) went from WCID `old` to `new`: the plan of the
        project whose folders hold it takes the row with it (`Plan.carry`) and is saved at once, so the
        Plan and Home tabs read it with no restart. Returns the sentence for the status line: "" when the
        project has no plan or nothing in it names `old`, the reason when the plan cannot be changed
        (never raised: the rename is done by then)."""
        from . import projectplan
        if not path or old == new:
            return ""
        project, _folder = self.registry.project_of(path)
        if project is None:
            return ""
        plan = self.plan(project.name)
        if plan.broken:
            return "Plan not changed: " + plan.broken
        try:
            said = plan.carry(old, new)
            if said:
                self.save_plan(project.name, plan)
        except projectplan.PlanError as exc:
            return f"Plan not changed: {exc}"
        if said:
            self.wrote(path)       # the scans' watchers are told again: the Plan tab reads the saved plan
        return said

    def watch_plans(self, method):
        """Call a bound method with a project's name each time its plan is saved (`save_plan`): the Home tab
        follows the Plan this way. Held weakly."""
        self._plan_watchers.append(weakref.WeakMethod(method))

    def planned_by(self, wcid):
        """(project, row name) of the plan holding this WCID that no file has yet, or None."""
        return self.survey.planned.get(int(wcid))

    def made_wcids(self, name):
        """The WCIDs of project `name`'s weenie files (reference files aside): a plan row with
        one of them is made."""
        return set(self.survey._of_project.get(self.survey.project(name).name, ()))

    def items_of(self, name):
        """Project `name`'s weenie files as `Item`s, from the scans in hand (reference files aside):
        the Plan's "Start from…" window searches them."""
        return list(self.survey.by_project.get(self.survey.project(name).name, ()))

    def who_has(self, wcid):
        return self.survey.who_has(wcid)

    def in_ranges(self, name, wcid):
        return self.survey.in_ranges(name, wcid)

    def range_of(self, wcid):
        return self.survey.range_of(wcid)

    def duplicates(self):
        return self.survey.duplicates()

    def outside_ranges(self, name):
        return self.survey.outside_ranges(name)

    def overlapping_ranges(self):
        return self.survey.overlapping_ranges()

    def _skipping(self, taken, by):
        """`taken`, and the numbers other panels' unsaved plans hold (`hold`); `by`
        is the asking panel's own key, whose own are not skipped."""
        held = self.held_taken(by)
        return (set(taken) | held) if held else taken

    def next_free_said(self, name, taken=(), kind=None, by=None):
        """`Survey.next_free_said`, skipping what `next_free` skips."""
        return self.survey.next_free_said(name, self._skipping(taken, by), kind)

    def next_free(self, name, taken=(), kind=None, by=None):
        """`Survey.next_free`, skipping what `_skipping` names."""
        return self.survey.next_free(name, self._skipping(taken, by), kind)

    def project_of(self, path):
        """(project, folder) of the deepest assigned folder holding this file or
        folder, or (None, None). Uses names only: nothing is read from disk."""
        return self.registry.project_of(path)

    def reference_of(self, path):
        """`Survey.reference_of`: (project, is reference) or None."""
        return self.survey.reference_of(path)

    def mark_reference_files(self, paths, on):
        """Mark the files as reference in the project each belongs to, or unmark them
        (`on` False); how many marks changed. The Explorer's right click on a file, and the
        Treasure table tab's, do it through here."""
        keys = {}
        for p in paths:
            project, folder = self.project_of(p)
            if project is not None:
                keys.setdefault(project.name, []).append(ref_key(folder, p))
        return sum(self.registry.mark_reference(name, ks, on) for name, ks in keys.items())

    def table_meant(self, path):
        """For a treasure table file with a stock table in it: False while its project lists
        it as a problem, True once marked as edited on purpose; None for any other file."""
        want = norm(path)
        survey = self.survey
        if any(norm(o.other.path) == want for o, _k, _t in survey.stock_tables()):
            return False
        if any(norm(o.other.path) == want for o, _k, _t in survey.meant_tables()):
            return True
        return None

    def mark_tables_meant(self, paths, on):
        """Mark the stock treasure tables in these files as edited on purpose (or not), each
        under the project whose folder holds it. How many marks changed."""
        survey = self.survey
        want = {norm(p) for p in paths}
        by_project = {}
        for o, kind, ttype in (survey.stock_tables() if on else survey.meant_tables()):
            if norm(o.other.path) in want:
                by_project.setdefault(o.project, []).append((kind, ttype, ref_key(o.folder, o.other.path)))
        return sum(self.registry.mark_meant(name, marks, on) for name, marks in by_project.items())

    def next_recipe_id(self, name, taken=()):
        return self.survey.next_recipe_id(name, taken)

    def recipe_range_of(self, rid):
        return self.survey.recipe_range_of(rid)

    def next_treasure_id(self, name, taken=(), band=None):
        return self.survey.next_treasure_id(name, taken, band)

    def treasure_range_of(self, ttype):
        return self.survey.treasure_range_of(ttype)

    # ---- the other number spaces on the Ranges page ----------
    def clothing_held(self):
        """[(ClothingBase id, path, project, folder)]: the ClothingBase files in each
        project's own clothing folder, by their names ("0x10000044.json"); names only,
        nothing is opened (as the Appearance editor reads the mod's folder)."""
        from . import projectfolders                    # it imports this module
        out = []
        for p in self.registry.projects:
            where = projectfolders.folder_for(p, projectfolders.CLOTHING)
            try:
                names = sorted(os.listdir(where)) if where else []
            except OSError:
                names = []
            for n in names:
                if n.lower().endswith(".json"):
                    try:
                        out.append((int(n[:-5], 16), os.path.join(where, n), p.name, where))
                    except ValueError:
                        pass
        return out

    def number_survey(self, space):
        """The survey as one number space sees it (`Survey.in_space`)."""
        return self.survey.in_space(space, self.clothing_held() if space == CLOTHING_IDS else ())

    def next_clothing_id(self, name, used=()):
        """(the lowest ClothingBase id in the project's ClothingBase ranges that no
        id in `used` has and no other project's range holds, the Range it is in), or
        (None, None) when the project has no such range or every one is full. The client dat's own
        ClothingBase ids (`stock_clothing`, when a dat is set) are taken as well."""
        project = self.registry.get(name)
        others = [r for p in self.registry.projects if p is not project for r in p.clothing_ranges]
        used = set(used) | self.stock_clothing
        for r in sorted(project.clothing_ranges, key=lambda r: (r.first, r.last)):
            c = r.first
            while c <= r.last:
                held = next((o for o in others if c in o), None)
                if held is not None:
                    c = held.last + 1
                elif c in used:
                    c += 1
                else:
                    return c, r
        return None, None

    def next_id(self, what):
        return self.survey.next_id(what)

    def death_ids(self):
        return self.survey.death_ids()

    def stock_name(self, wcid):
        return self.survey.stock_name(wcid)

    def fill(self, name):
        return self.survey.fill(name)

    def problems(self):
        return self.survey.problems()


# ---- is this WCID safe to write? -------------------------------------------

@dataclass
class WcidCheck:
    problems: list = field(default_factory=list)   # sentences: each a real reason to ask first
    notes: list = field(default_factory=list)      # said, never asked (a deliberate stock replacement)
    caveat: str = ""                               # assigned folders no scan or open list covers


def _inside(path, folder):
    a, b = norm(path), norm(folder).rstrip(os.sep)
    return a == b or a.startswith(b + os.sep)


def check_wcid(projects, wcid, name, target, listed=(), open_folders=(), base=False, class_name="", leaving=""):
    """What is wrong with writing weenie `wcid`, called `name`, to the file `target`.

    `base=True` is one of Base ACE's own weenies edited and saved into a project under
    its own WCID (the advanced emote editor, `core.emotetree.plan`): the stock number is
    then a replacement on purpose whatever the name, so neither the stock problem nor its
    note is given (the caller says once that the project's file replaces Base ACE's), and
    the number may lie outside the project's ranges.

    Answers from what is in hand and reads nothing: `listed` is the caller's open
    list, (path, wcid, name) rows, `open_folders` the folders it was read from, and
    `projects` the registry with whatever scans it holds, whichever panel asks. It never
    refuses; it returns sentences for the user to answer.

    * another file already defines it (ACE's `weenie` table has one row a WCID, and
      each file begins `DELETE FROM weenie WHERE class_Id = N`: the later file
      replaces the earlier, `WeenieSQLWriter.cs:86,91`): named with its project;
    * `class_name`, when given, is one another file in the project registry
      already has (ACE's `weenie.class_Name` is `UNIQUE KEY className_UNIQUE`,
      `Database/Base/WorldBase.sql:749`, so the second import fails), compared
      without regard to case as ACE's name cache does: named the same way. Only files the registry has read are known, not the Weenie panel's
      unlisted ones;
    * it is a stock ACE-World number: another name is a problem, the same name a
      deliberate replacement (a note, not a question);
    * `target` lies in a folder of a project that has ranges, and the number is
      outside them - unless it is that deliberate replacement of a stock weenie,
      which has to carry the stock number (as `Survey.outside_ranges` reads it);
      or the number lies inside another project's range, whether
      `target` is in a different project's folder or in a folder of none;
    * another project's plan holds it and no file has it yet (the plan of the project `target` is in, or of
      the current project, is the normal case and not asked about): named with the project and the row;
    * a caveat when an assigned folder was not read (not scanned this session and
      not in the open list), so a clean answer is not taken for a complete one.

    `leaving` is the file the weenie is being moved out of (Save renames its file): it is
    not another file holding the class name, since it goes to the bin.
    """
    out = WcidCheck()
    here = norm(target)
    gone = norm(leaving) if leaving else None
    owner, _folder = projects.project_of(target)
    seen, others = set(), []
    for path, w, _n in listed:
        if w == wcid and norm(path) != here and norm(path) not in seen:
            seen.add(norm(path))
            others.append(path)
    for item in projects.who_has(wcid):
        k = norm(item.found.path)
        if k != here and k not in seen:
            seen.add(k)
            others.append(item.found.path)
    if others:
        def one(path):
            p, _f = projects.project_of(path)
            return f'"{os.path.basename(path)}" ({"project " + p.name if p else "in no project"})'
        shown = ", ".join(one(p) for p in others[:3])
        more = f" and {len(others) - 3} more" if len(others) > 3 else ""
        out.problems.append(f"WCID {wcid} is already used by {shown}{more}: the server keeps "
                            "only one of two files with the same number.")
    held = projects.planned_by(wcid) if hasattr(projects, "planned_by") else None
    if held is not None:
        # a plan row no file has yet: the plan of the project the file is in, or of the current
        # project, is the normal case (Make, filling a planned row); another project's is asked about
        current = projects.current() if hasattr(projects, "current") else None
        if held[0] not in (owner.name if owner is not None else None, current):
            row = f'for its row "{held[1]}"' if held[1] else "for a row with no name yet"
            out.problems.append(f"WCID {wcid} is held by the plan of project {held[0]} {row}, not made yet: "
                                "saving this weenie there makes the row read as made by a file it did not make.")
    if class_name:
        same, seen_c = [], set()
        for item in getattr(projects, "survey", projects).items:
            f = item.found
            k = norm(f.path)
            # ACE looks class names up lower-cased (WorldDatabaseWithEntityCache.cs:39, 59, 111-120)
            if (f.class_name or "").casefold() == class_name.casefold() and k != here and k != gone and k not in seen_c:
                seen_c.add(k)
                same.append(f.path)
        if same:
            shown = ", ".join(f'"{os.path.basename(p)}"' for p in same[:3])
            more = f" and {len(same) - 3} more" if len(same) > 3 else ""
            out.problems.append(f'The class name "{class_name}" is already used by {shown}{more}: '
                                "the server's weenie table allows each class name once, so the "
                                "second import fails.")
    stock = projects.stock_name(wcid)
    replaces = False
    note = alias_warning(wcid)
    if note:
        out.notes.append(note)                # said, never asked; a warning only
    if base:
        replaces = True
    elif stock is not None:
        if (name or "").strip().lower() == stock.strip().lower():
            replaces = True
            out.notes.append(f'WCID {wcid} is the stock weenie "{stock}": this replaces it on purpose')
        else:
            out.problems.append(f'WCID {wcid} is the stock ACE-World weenie "{stock}", and this one is '
                                f'called "{name}": it would replace the stock weenie.')
    if owner is not None and owner.ranges and not owner.holds(wcid) and not replaces:
        out.problems.append(f"{wcid} is outside the ranges of project {owner.name} "
                            f"({'; '.join(r.text() for r in owner.ranges)}), "
                            "whose folder this file is in.")
    for pname, rng in projects.range_of(wcid):
        if owner is None or pname != owner.name:
            where = ("" if owner is not None else
                     ", and this file is in a folder that belongs to no project")
            out.problems.append(f"{wcid} is inside project {pname}'s range {rng.text()}{where}.")
    unread = unread_folders(projects, open_folders)
    if unread:
        out.caveat = ("These project folders have not been read this session, so files in them "
                      "may use this number too: "
                      + ", ".join(f"{os.path.basename(f.rstrip('/' + os.sep)) or f} ({pn})"
                                  for pn, f in unread[:4])
                      + (f" and {len(unread) - 4} more" if len(unread) > 4 else "")
                      + ". Read them on the Project tab.")
    return out


def unread_folders(projects, open_folders=()):
    """[(project name, folder)] assigned to a project that no scan has read this
    session and that no folder in `open_folders` (read whole by the caller)
    contains: what an answer from the registry cannot know about."""
    return [(pn, f) for pn, f in projects.survey.unscanned
            if not any(_inside(f, o) for o in open_folders)]


# ---- the list as a file ----------------------------------------------------

CSV_HEAD = ["WCID", "Name", "Class name", "Type number", "Type", "Project", "File", "Status"]


def csv_name(project_name):
    """A file name for a project's list: spaces, never underscores."""
    base = " ".join(re.sub(r'[<>:"/\\|?*_\x00-\x1f]+', " ", project_name).split()) or "Projects"
    return f"Weenies in {base}.csv"


def export_csv(path, items, status=None):
    """Write items (as `Item`s) to one .csv file at `path`, sorted by WCID. UTF-8
    with a byte-order mark so a spreadsheet reads the names right. `status` gives
    an item's Status word (`Survey.status`); without it only "reference" is known.
    Returns the number of rows written."""
    rows = sorted(items, key=lambda i: (i.found.wcid, i.found.path))
    buf = io.StringIO(newline="")
    out = csv.writer(buf)
    out.writerow(CSV_HEAD)
    for i in rows:
        f = i.found
        out.writerow([f.wcid, f.name, f.class_name, f.type, type_name(f.type),
                      i.project, f.path,
                      status(i) if status else (REFERENCE if i.reference else "")])
    safewrite.write_text(path, buf.getvalue(), "utf-8-sig")
    return len(rows)


# ---- taking files away -------------------------------------------------------

def deletable(registry, paths):
    """(files that may be binned, [(path, why not)]): only a `.sql` file, or a blank
    placeholder's file (`core.folderwalk.PLACEHOLDER`), that is there and lies inside a
    folder assigned to a project. Each path once."""
    ok, no, seen = [], [], set()
    for path in paths:
        key = norm(path)
        if key in seen:
            continue
        seen.add(key)
        if not is_weenie_file(path):
            no.append((path, "not a .sql file"))
        elif registry.project_of(path)[0] is None:
            no.append((path, "not inside a project's folder"))
        elif not os.path.isfile(path):
            no.append((path, "no longer there"))
        else:
            ok.append(path)
    return ok, no
