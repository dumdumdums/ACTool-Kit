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
  `Projects` keeps one and rebuilds it only when the registry or a scan changed.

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

**Recipe ids** (`Registry.add_recipe_range`, `Survey.next_recipe_id`). A recipe's id
is the `recipe` table's primary key, an unsigned 32-bit number
(`Database/Base/WorldBase.sql:200-201`), and not a WCID: a project's recipe id ranges
are kept beside its WCID ranges as a number space of their own, with no bands. The
next id skips every id a project's file holds and base ACE's (`stock_recipes`, read
by a panel and handed over with `Projects.set_base`), and every other project's
recipe range. A recipe inside another project's recipe range is a problem.

**Wielded treasure types** (`Registry.add_treasure_range`, `Survey.next_treasure_id`).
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

**What the Weenie panel has read** (`Projects.lend_index`): the Weenie panel lends
a method that returns the folders its file list holds whole and that list's rows
(path, WCID, name), or nothing while it is still reading. It is asked when an answer
needs it, so it is always as fresh as the panel's list - after a re-index or a save
alike - and nothing is copied or scanned. A project folder inside one of those folders
is not "unread" in `check_wcid` (or `unread_folders`); the rows count as files that
use their WCIDs in `check_wcid`, and those lying in an assigned folder are taken in
`Projects.next_free`. The Projects pages still show only what they scanned.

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
import bisect
import csv
import io
import json
import os
import re
import weakref
from dataclasses import dataclass, field

from . import projectsql as psql
from . import safewrite
from . import settings
from .propmeta import ENUMS
from .weenie.index import (CREATURE_TYPES, HAS_ROWS, STAMPS, STARTS, TARGETS, UNATTACKABLE, Cache,
                           cache_path_for, index_folder, scan_file, template_of)

MAX_WCID = 4294967295
# the number spaces a project's ranges are kept in; the words are what the choice shows
WCIDS, RECIPE_IDS, TREASURE_TYPES, CLOTHING_IDS = ("WCIDs", "Recipe ids", "Treasure types (wielded)",
                                                   "ClothingBase ids")
SPACES = (WCIDS, RECIPE_IDS, TREASURE_TYPES, CLOTHING_IDS)
SPACE_ATTR = {WCIDS: "ranges", RECIPE_IDS: "recipe_ranges", TREASURE_TYPES: "treasure_ranges",
              CLOTHING_IDS: "clothing_ranges"}
# the ClothingBase ids the CustomClothingBase mod adds (core/dat/modjson.py, FIRST and LAST:
# above FIRST, to LAST); a test holds the two the same
CLOTHING_FIRST, CLOTHING_LAST = 0x10000001, 0x10FFFFFF
CURRENT_KEY = "project.current"          # the Project menu's choice, for every panel
# each panel's own project choice from before the Project menu: read once, in this
# order, to seed the current project when none was ever set (`Projects._first_current`)
OLD_PICKS = ("panel.encounters.build.project", "panel.recipes.project",
             "panel.placement.alone.project", "panel.placement.newgen.project")
NO_PROJECT = "Pick a project in the Project menu"     # one wording, every panel
VERSION = 3          # 2 added each project's reference marks, 3 a range's bands; older files load as they are
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class ProjectError(ValueError):
    """The text is a sentence for the user: what is wrong, and with what."""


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


def norm(path):
    """The key two spellings of one folder or file share."""
    return os.path.normcase(os.path.abspath(path))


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


# ---- what kind of thing a weenie is ------------------------------------------

CREATURES, NPCS, ITEMS, GENERATORS, CONTROLS, LEVERS, GRAPHICS, PLACEHOLDERS, OTHER = (
    "Creatures", "NPCs", "Items", "Generators", "Controllers", "Levers", "Graphics", "Placeholders", "Other")
KINDS = (CREATURES, NPCS, ITEMS, GENERATORS, CONTROLS, LEVERS, GRAPHICS, PLACEHOLDERS, OTHER)
# "Items (it is a Creature)": what one weenie of a kind is called
ONE = {CREATURES: "a Creature", NPCS: "an NPC", ITEMS: "an Item", GENERATORS: "a Generator",
       CONTROLS: "a Building block", LEVERS: "a Lever", GRAPHICS: "a Graphic", PLACEHOLDERS: "a Placeholder",
       OTHER: "of no listed kind"}
# the words a kind is shown in on screen where they differ from the kind itself, which is what a project's
# file stores and what the folders' names go by; `shown` goes from the kind to the words, `kind_name` back
SHOWN = {CONTROLS: "Building blocks"}
# a kind written before the split, in today's spelling; and the words it is shown in, typed back
_OLD_KINDS = {"controllers and levers": CONTROLS, "building blocks": CONTROLS, "building block": CONTROLS}
# his Template words (`core.weenie.index.TEMPLATES`) to the kind each one makes
BY_LABEL = {"Controller": CONTROLS, "Generator": GENERATORS, "Placeholder": PLACEHOLDERS,
            "Graphic": GRAPHICS, "Lever": LEVERS, "NPC": NPCS, "Stopgap": GENERATORS}
STOPGAP = "Stopgap"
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
# WeenieType names that are fixtures of the world, not things carried: "Other"
_FIXTURES = ("Undef", "Portal", "Door", "LifeStone", "HotSpot", "PressurePlate", "House", "SlumLord",
             "Hook", "Storage", "HousePortal", "BootSpot", "AllegianceBindstone", "Corpse", "Admin",
             "Sentinel", "AI", "Machine", "Channel", "Allegiance", "Entity", "HUD", "Game",
             "SocialManager", "EventCoordinator")
_KIND_TYPES = None


def weenie_kind(wtype, facts=0):
    """Which of KINDS a weenie is, from its WeenieType and the index's facts
    (module docstring): his Template label first, then its properties. A type
    the enum does not have is Other."""
    return weenie_kind_why(wtype, facts)[0]


def weenie_kind_why(wtype, facts=0):
    """(kind, reason): `weenie_kind`'s answer and, in plain words, the rule that gave
    it - each rule of the function with a reason of its own, written from what it
    tests. The reason fits "Guessed <kind>: <reason> in this weenie's file." It is
    a labelling of the guess; it claims nothing about how the server treats the kind."""
    global _KIND_TYPES
    facts = int(facts or 0)
    label = template_of(facts)
    if label:
        return BY_LABEL[label], f'its Template label is "{label}"'
    if _KIND_TYPES is None:
        wt = ENUMS.get("WeenieType") or {}
        _KIND_TYPES = (wt.get("Switch"), frozenset(wt[n] for n in _FIXTURES if n in wt),
                       frozenset(wt.values()))
    switch, fixtures, known = _KIND_TYPES
    if wtype in CREATURE_TYPES:
        if facts & UNATTACKABLE and facts & (STAMPS | STARTS):
            return CONTROLS, ("a creature that is not attackable (Attackable False) and whose "
                              "emotes stamp quests or start or stop events")
        if facts & HAS_ROWS and facts & UNATTACKABLE:
            return GENERATORS, ("a creature that is not attackable (Attackable False) and makes "
                                "other things (it has generator rows)")
        if facts & UNATTACKABLE and not facts & TARGETS:
            return NPCS, "a creature that is not attackable (Attackable False)"
        if facts & UNATTACKABLE:
            return CREATURES, ("a creature that is not attackable (Attackable False) but picks "
                               "targets (it has a Targeting Tactic)")
        return CREATURES, "a creature that can be attacked"
    if wtype == switch:
        return LEVERS, "its type is Switch"
    if facts & HAS_ROWS:
        return GENERATORS, "it makes other things (it has generator rows)"
    if wtype in fixtures:
        return OTHER, "its type is a fixture of the world, not something carried"
    if wtype not in known:
        return OTHER, "its type is not one the toolkit knows"
    return ITEMS, "it is not a creature, a switch, a generator or a fixture"


def shown(kind):
    """A kind as the screen says it: "Building blocks" for Controllers, every other as it is
    (a name he gave a band himself too)."""
    return SHOWN.get(kind, kind)


def kind_name(text):
    """A kind as typed, in the list's own spelling when it is one of the list;
    "Controllers and levers", from before levers had a kind, is Controllers, and the words
    it is shown in, "Building blocks", are Controllers too."""
    text = " ".join(str(text).split())
    old = _OLD_KINDS.get(text.casefold())
    if old:
        return old
    return next((k for k in KINDS if k.casefold() == text.casefold()), text)


def stands_for(kind, wtype):
    """The kinds a weenie fits a band of: its own, and for a placeholder what it
    stands in for (a creature for a type ACE makes a Creature of, else an item)."""
    if kind == PLACEHOLDERS:
        return (PLACEHOLDERS, CREATURES if wtype in CREATURE_TYPES else ITEMS)
    return (kind,)


def other_kind(band_kind, kind, has_levers=False):
    """Whether a weenie of `kind` (a kind, or the tuple a weenie `fits`) is of
    another kind than its band's. Only a band of one of the listed kinds says
    what belongs in it: "Other" and a kind he named himself take anything. A
    lever fits a Controllers band, as levers and controllers shared a band
    before they were two kinds - unless the project `has_levers`, a Levers
    band of its own (`has_levers_band`)."""
    kinds = (kind,) if isinstance(kind, str) else tuple(kind)
    if band_kind not in KINDS or band_kind == OTHER or band_kind in kinds:
        return False
    return has_levers or not (band_kind == CONTROLS and LEVERS in kinds)


def has_levers_band(project):
    """Whether a project has a band of the kind Levers."""
    return any(b.kind == LEVERS for r in project.ranges for b in r.bands)


@dataclass
class Span:
    """A run of WCIDs, first to last: what a range and a band both are."""
    first: int
    last: int

    def __contains__(self, wcid):
        return self.first <= wcid <= self.last

    @property
    def size(self):
        return self.last - self.first + 1


@dataclass
class Band(Span):
    """A named part of a range, for one kind of weenie."""
    kind: str = ""
    note: str = ""

    def text(self):
        return f"{shown(self.kind)} {self.first:,} to {self.last:,}" + (f" ({self.note})" if self.note else "")


def clean_colour(text):
    """"#rrggbb" in lower case from what was given, "" for none; anything else is
    refused with the reason."""
    text = str(text or "").strip().lower()
    if text and not re.fullmatch(r"#[0-9a-f]{6}", text):
        raise ProjectError(f"\"{text}\" is not a colour: it should look like #3d85c6.")
    return text


@dataclass
class Range(Span):
    note: str = ""                 # the range's name, when he gave it one
    bands: list = field(default_factory=list)    # Band, sorted, inside the range, never overlapping
    colour: str = ""               # "#rrggbb" he gave this range; "" keeps its project's colour

    def copy(self):
        return Range(self.first, self.last, self.note,
                     [Band(b.first, b.last, b.kind, b.note) for b in self.bands], self.colour)

    def band_of(self, wcid):
        """The band holding the WCID, or None (unassigned)."""
        return next((b for b in self.bands if wcid in b), None)

    def overlaps(self, other):
        return self.first <= other.last and other.first <= self.last

    def text(self):
        return f"{self.first:,} to {self.last:,}" + (f" ({self.note})" if self.note else "")


@dataclass
class Project:
    name: str
    folders: list = field(default_factory=list)
    ranges: list = field(default_factory=list)
    references: list = field(default_factory=list)   # reference marks, see ref_key
    recipe_ranges: list = field(default_factory=list)   # Range of recipe ids, never bands: see "Recipe ids"
    meant: list = field(default_factory=list)   # [kind, treasure_Type, ref_key]: stock tables edited on purpose
    treasure_ranges: list = field(default_factory=list)  # Range of wielded treasure types; a band's kind is his name for it
    clothing_ranges: list = field(default_factory=list)  # Range of ClothingBase ids, never bands

    def ranges_of(self, space=WCIDS):
        """The list of the project's ranges in one number space (SPACES)."""
        return getattr(self, SPACE_ATTR[space])

    def holds(self, wcid):
        return any(wcid in r for r in self.ranges)

    def range_of(self, wcid):
        """The project's own range holding the WCID, or None."""
        return next((r for r in self.ranges if wcid in r), None)


def _loaded_colour(text):
    """A colour read from the project file: one that is not "#rrggbb" is left out, not fatal."""
    try:
        return clean_colour(text)
    except ProjectError:
        return ""


def ref_key(folder, path, is_dir=False):
    """A reference mark: `path` relative to the assigned `folder`, parts joined by
    `/`, a folder's ending with `/`. The assigned folder itself is "/"."""
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(folder))
    rel = "" if rel == "." else rel.replace(os.sep, "/")
    return rel + "/" if is_dir else rel


def _ref_match(key):
    return os.path.normcase(key.replace("/", os.sep)).replace(os.sep, "/")


class Refs:
    """A project's marks, ready to ask: is this file a reference?"""

    def __init__(self, keys):
        keys = [_ref_match(k) for k in keys]
        self.files = {k for k in keys if not k.endswith("/")}
        self.dirs = tuple(k for k in keys if k.endswith("/") and k != "/")
        self.all = "/" in keys
        self.any = bool(keys)

    def holds(self, folder, path):
        if not self.any:
            return False
        if self.all:
            return True
        rel = _ref_match(path[len(folder.rstrip("/" + os.sep)) + 1:].replace(os.sep, "/"))
        return rel in self.files or (bool(self.dirs) and rel.startswith(self.dirs))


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


def space_bounds(space):
    """(lowest, highest) number a range of this number space may hold."""
    return (CLOTHING_FIRST, CLOTHING_LAST) if space == CLOTHING_IDS else (0, MAX_WCID)


def check_range(first, last, space=WCIDS):
    if first > last:
        raise ProjectError(f"The range starts at {first:,}, after it ends at {last:,}.")
    if space == CLOTHING_IDS and (first < CLOTHING_FIRST or last > CLOTHING_LAST):
        raise ProjectError(f"A ClothingBase id range must lie within 0x{CLOTHING_FIRST:08X} to 0x{CLOTHING_LAST:08X}: "
                           "the mod adds no other ids.")
    if first < 0 or last > MAX_WCID:
        raise ProjectError(f"A range must lie within 0 to {MAX_WCID:,}.")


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
            raise ProjectError(f"The band {shown(kind)} starts at {first:,}, after it ends at {last:,}.")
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
        raise ProjectError(f"{rng.first:,} to {rng.last:,} holds {rng.size:,} number(s): too few "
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


class Registry:
    """The projects, their folders and their ranges, kept in a JSON file.

    Every change is saved at once. A refusal raises `ProjectError` and changes
    nothing; a change that is allowed but worth a word (a range that overlaps
    another) returns the sentences.
    """

    def __init__(self, path=None):
        self.path = path or os.path.join(settings.data_dir(), "projects.json")
        self.projects = []
        self.revision = 0              # bumped by every change: what a Survey was built from
        self.on_change = None          # Projects hears every change here (current project, listeners)
        self.load_note = ""
        self.join_note = ""            # what was joined as the list was read, for the panel to say once
        self.join_said = []            # what the last range change joined, or kept apart, in sentences
        self._load()

    # ---- keeping it -------------------------------------------------------
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                blob = json.load(fh)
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
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError) as err:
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
                self.load_note = f"The project list could not be read ({err})."
            return
        self.projects = projects
        if joined:
            # his: the ranges he already has are joined once, as
            # they are read, said once (`join_note`) and saved as every change is
            self.join_note = "Ranges joined: " + " ".join(joined)
            self.save()

    def save(self):
        blob = {"version": VERSION, "projects": [
            {"name": p.name, "folders": list(p.folders), **parts_blob(p)}
            for p in self.projects]}
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        safewrite.write_text(self.path, json.dumps(blob, indent=1))

    def _changed(self, renamed=None):
        self.revision += 1
        self.save()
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

    def assign_folder(self, name, folder, absorb=False):
        """Assign a folder to a project. A folder the project already holds (it, or
        one above it, in any spelling) is refused: its files are read once already.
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
        project unless `folder_name` says otherwise) laid out as ACE lays out a content
        folder (`core.projectfolders.make_ace_tree`), and assigned. Everything is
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

    def unassign_folder(self, name, folder):
        """Take a folder out of a project. The folder itself is left alone."""
        project = self.get(name)
        key = norm(folder)
        keep = [f for f in project.folders if norm(f) != key]
        if len(keep) == len(project.folders):
            raise ProjectError(f"{folder} is not assigned to \"{project.name}\".")
        project.folders = keep
        self._changed()

    def new_folder(self, parent, folder_name, project_name):
        """Make a folder named `folder_name` inside `parent` and assign it.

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
                    notes.append(f"{rng.text()} overlaps {r.text()} of {where}.")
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

    def add_range(self, name, first, last, note="", colour="", space=WCIDS):
        """Give a project a range of WCIDs (or of another number space, SPACES).
        Returns sentences about overlaps: they are allowed, and reported."""
        project = self.get(name)
        check_range(first, last, space)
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

    def set_range(self, name, index, first, last, note="", colour=None, space=WCIDS):
        """Change a range; `colour` None keeps the one it has, "" clears it."""
        project = self.get(name)
        ranges = project.ranges_of(space)
        if not 0 <= index < len(ranges):
            raise ProjectError("That range is no longer there.")
        check_range(first, last, space)
        keep = ranges[index]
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
            a, b = parse_wcid(first, "first WCID"), parse_wcid(last, "last WCID")
            check_range(a, b, space)
            notes = self._overlap_notes(self.get(name), Range(a, b), skip, space)
        except ProjectError as err:
            return str(err)
        return " ".join(notes) if notes else f"{a:,} to {b:,} overlaps no range of any project."

    def stretch_range(self, name, index, wcids, apply=True):
        """Grow the range he picked until it covers the WCIDs, as a `Stretch` saying
        what was (with `apply` False: would be) done. A range is one unbroken run, so
        it takes every number between as well, and the Stretch says how many. A WCID
        already inside one of the project's ranges is left; one inside another
        project's range is refused and named, and the range does not grow for it.
        A stretch that would run into any other range - this project's or
        another's - is not made at all, and says which."""
        project = self.get(name)
        if not 0 <= index < len(project.ranges):
            raise ProjectError("That range is no longer there.")
        rng = project.ranges[index]
        out = Stretch(project.name, rng.copy(), rng.first, rng.last)
        for w in sorted({int(w) for w in wcids}):
            if project.holds(w):
                out.already.append(w)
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

    def claim_wcids(self, name, wcids, apply=True):
        """Add WCIDs to a project's ranges, as a `Claim` saying what was (with
        `apply` False: would be) done. A number already inside one of the project's
        ranges is left; one inside another project's range is refused and named;
        the rest are added - a run of consecutive numbers as one range, a run that
        touches one of the project's ranges by extending that range."""
        project = self.get(name)
        claim = Claim(project.name)
        want = []
        for w in sorted({int(w) for w in wcids}):
            if project.holds(w):
                claim.already.append(w)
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

    # ---- recipe ids -------------------------------------------------------
    def _recipe_overlaps(self, project, rng, skip=None):
        notes = []
        for other in self.projects:
            for i, r in enumerate(other.recipe_ranges):
                if other is project and i == skip:
                    continue
                if rng.overlaps(r):
                    where = "this project" if other is project else f"the project \"{other.name}\""
                    notes.append(f"Recipe ids {rng.first:,} to {rng.last:,} overlap "
                                 f"{r.first:,} to {r.last:,} of {where}.")
        return notes

    def add_recipe_range(self, name, first, last, note=""):
        """Give a project a range of recipe ids: a number space of its own, apart
        from WCIDs. Returns sentences about overlaps: allowed, and reported."""
        project = self.get(name)
        check_range(first, last)
        rng = Range(int(first), int(last), str(note).strip())
        notes = self._recipe_overlaps(project, rng)
        project.recipe_ranges.append(rng)
        self._join(project, (rng.first, rng.last), RECIPE_IDS)
        self._changed()
        return notes

    def set_recipe_range(self, name, index, first, last, note=""):
        project = self.get(name)
        if not 0 <= index < len(project.recipe_ranges):
            raise ProjectError("That recipe id range is no longer there.")
        check_range(first, last)
        rng = Range(int(first), int(last), str(note).strip())
        notes = self._recipe_overlaps(project, rng, skip=index)
        project.recipe_ranges[index] = rng
        self._join(project, (rng.first, rng.last), RECIPE_IDS)
        self._changed()
        return notes

    def remove_recipe_range(self, name, index):
        project = self.get(name)
        if not 0 <= index < len(project.recipe_ranges):
            raise ProjectError("That recipe id range is no longer there.")
        del project.recipe_ranges[index]
        self._changed()

    # ---- wielded treasure types --------------------------------------------
    def _treasure_overlaps(self, project, rng, skip=None):
        notes = []
        for other in self.projects:
            for i, r in enumerate(other.treasure_ranges):
                if other is project and i == skip:
                    continue
                if rng.overlaps(r):
                    where = "this project" if other is project else f"the project \"{other.name}\""
                    notes.append(f"Treasure types {rng.first:,} to {rng.last:,} overlap "
                                 f"{r.first:,} to {r.last:,} of {where}.")
        return notes

    def _treasure_range(self, project, index):
        if not 0 <= index < len(project.treasure_ranges):
            raise ProjectError("That treasure type range is no longer there.")
        return project.treasure_ranges[index]

    def add_treasure_range(self, name, first, last, note=""):
        """Give a project a range of wielded treasure types: a number space of its
        own, apart from WCIDs and recipe ids. Returns sentences about overlaps:
        allowed, and reported."""
        project = self.get(name)
        check_range(first, last)
        rng = Range(int(first), int(last), str(note).strip())
        notes = self._treasure_overlaps(project, rng)
        project.treasure_ranges.append(rng)
        self._join(project, (rng.first, rng.last), TREASURE_TYPES)
        self._changed()
        return notes

    def set_treasure_range(self, name, index, first, last, note=""):
        """Change a treasure range, keeping its bands; refused, and nothing
        changed, when a band would be left outside it."""
        project = self.get(name)
        keep = self._treasure_range(project, index)
        check_range(first, last)
        rng = Range(int(first), int(last), str(note).strip(), keep.copy().bands)
        left = [b for b in rng.bands if b.first < rng.first or b.last > rng.last]
        if left:
            raise ProjectError(f"The range cannot become {rng.first:,} to {rng.last:,}: its band "
                               f"{left[0].text()} would be left outside it. Move or remove the band "
                               "first. Nothing was changed.")
        notes = self._treasure_overlaps(project, rng, skip=index)
        project.treasure_ranges[index] = rng
        self._join(project, (rng.first, rng.last), TREASURE_TYPES)
        self._changed()
        return notes

    def remove_treasure_range(self, name, index):
        project = self.get(name)
        self._treasure_range(project, index)
        del project.treasure_ranges[index]
        self._changed()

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
                       f"{more:,} more number(s), {len(self.covered):,} of them the WCID(s) picked.")
        if self.already:
            out.append(f"{len(self.already):,} already inside the ranges of {self.project}.")
        out += [f"Refused: {w:,} is inside {r.text()} of the project \"{p}\"."
                for w, p, r in self.refused[:limit]]
        if len(self.refused) > limit:
            out.append(f"… and {len(self.refused) - limit} more refused.")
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
        return out


# ---- what is on disk -------------------------------------------------------

@dataclass
class Found:
    wcid: int
    name: str
    class_name: str
    type: int
    path: str
    facts: int = 0            # the index's facts bits (`core.weenie.index`): what `weenie_kind` reads

    @property
    def kind(self):
        return weenie_kind(self.type, self.facts)

    @property
    def fits(self):
        """The kinds of band it belongs in (`stands_for`)."""
        return stands_for(self.kind, self.type)

    @property
    def label(self):
        """His Template word when the toolkit knows it ("Stopgap"...), else ""."""
        return template_of(self.facts)

    @property
    def finer(self):
        """A finer word than its band's kind where a row has room for one:
        "stopgap" or "placeholder"; else ""."""
        if self.label == STOPGAP:
            return "stopgap"
        return "placeholder" if self.kind == PLACEHOLDERS else ""

    @property
    def one(self):
        """What one such weenie is called: "a Generator (stopgap)", "a
        Placeholder for a creature"."""
        if self.kind == PLACEHOLDERS:
            return ONE[PLACEHOLDERS] + (" for a creature" if self.fits[1] == CREATURES else " for an item")
        return ONE[self.kind] + (f" ({self.finer})" if self.finer else "")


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
    Those are classified here, on the caller's thread (`projectsql.classify_all`,
    with a cache of its own beside the index's, same key): `others` holds every one,
    `unread` the paths of those with nothing readable in them. `dirs` is every
    subfolder, empty ones too, so a folder just made shows in the tree. A folder
    that is gone comes back with `exists` False; it is a finding, not an error.
    `on_progress(done, total)` is called as files are read."""
    if not os.path.isdir(folder):
        return FolderScan(folder, exists=False)
    where = cache_path_for(folder, cache_root or settings.cache_dir("projects"))
    cache = Cache(where)
    entries, unread = [], []
    _rows, total = index_folder(
        folder, True, cache, should_stop=should_stop, batch=250,
        on_batch=(lambda r, done, tot: on_progress(done, tot)) if on_progress else None,
        entries=entries, unread=unread)
    stopped = bool(should_stop and should_stop())
    entries.sort(key=lambda e: e.as_row()[1:])
    found = [Found(e.class_id, e.name, e.class_name, e.type, e.path, e.facts) for e in entries]
    others = psql.classify_all(unread, psql.OtherCache(where[:-5] + " other.json"), should_stop)
    return FolderScan(folder, True, total, found, [o.path for o in others if o.kind in psql.BROKEN],
                      not stopped, others, [] if stopped else subfolders(folder))


def _with_files(scan, paths):
    """A copy of `scan` with these files as they are on disk now: each read again on its
    own as `scan_folder` reads it (a weenie by `index.scan_file`, any other `.sql` by
    `projectsql.classify_all`), one no longer there dropped, a new subfolder added. What
    `Projects.wrote` keeps: a few files read, never the whole folder walked."""
    keys = {norm(p) for p in paths}
    weenies = [f for f in scan.weenies if norm(f.path) not in keys]
    others = [o for o in scan.others if norm(o.path) not in keys]
    dirs = set(scan.dirs)
    root = scan.folder.rstrip("/" + os.sep)
    loose = []
    for path in dict.fromkeys(paths):
        if not path.lower().endswith(".sql") or not os.path.isfile(path):
            continue
        rel = os.path.relpath(os.path.dirname(path), root).replace(os.sep, "/")
        if rel.startswith("..") or any(part.startswith(".") for part in rel.split("/") if part != "."):
            continue                       # outside the folder, or in a dot-folder the walk skips
        if rel != ".":
            parts = rel.split("/")
            dirs.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
        e = scan_file(path)
        if e is None:
            loose.append(path)
        else:
            weenies.append(Found(e.class_id, e.name, e.class_name, e.type, e.path, e.facts))
    others += psql.classify_all(loose)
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


# ---- the questions ---------------------------------------------------------

@dataclass
class Item:
    found: Found
    project: str
    folder: str
    reference: bool = False        # marked as reference: raises nothing, takes no number


@dataclass
class OtherItem:
    """A `.sql` with no weenie in it (a `projectsql.Other`), and whose it is."""
    other: object
    project: str
    folder: str
    reference: bool = False


REFERENCE, REPLACES = "reference", "replaces stock"


@dataclass
class Fill:
    range: Range
    size: int
    used: int                 # numbers in the range taken by some file, anywhere
    elsewhere: int            # of those, taken only by files outside this project
    next_free: object         # the lowest number in this range nobody has, or None


@dataclass
class BandFill:
    """How full one band of a range is; `band` None is the range's unassigned numbers."""
    range: Range
    band: object
    size: int
    used: int                 # numbers in it taken by some file, anywhere
    other_kind: int           # of the project's own weenies in it, those of another kind than the band's
    next_free: object

    @property
    def kind(self):
        return self.band.kind if self.band is not None else UNASSIGNED


UNASSIGNED, OUTSIDE_RANGES = "unassigned", "outside ranges"


@dataclass
class RangeRow:
    """One row of the Ranges page's table: a range, a band of one, a range's
    unassigned numbers, or the free numbers between two ranges."""
    what: str                 # "range", "band", "unassigned" or "free"
    project: str = ""
    index: object = None      # which of the project's ranges
    band: object = None       # which of the range's bands
    name: str = ""            # the range's or the band's own name (its note)
    kind: str = ""
    first: object = None
    last: object = None
    used: object = None
    size: int = 0
    next_free: object = None  # a number, "full", or None for a free row
    other_kind: object = None
    colour: str = ""          # a range's own colour, "#rrggbb"

    @property
    def key(self):
        """What the map and the table both pick by."""
        if self.what == "free":
            return (None, self.first, self.last)       # no project: a project may be called anything
        return (self.project, self.index, self.band)


@dataclass
class Problem:
    kind: str
    project: str
    text: str
    paths: list


DUPLICATE = "Same WCID in two files"
CLASS_NAME = "Same class name in two files"
OUTSIDE = "Outside the project's ranges"
OVERLAP = "Overlapping ranges"
NO_FOLDER = "Folder not found"
EMPTY_FILE = "Nothing readable in file"
STOCK = "A stock weenie's number"
BAD_FILE = "File could not be read"
EVENT_DUP = "Same event in two files"
QUEST_DUP = "Same quest in two files"
RECIPE_DUP = "Same recipe id in two files"
TREASURE_DUP = "Same treasure table in two files"
STOCK_TABLE = "A stock treasure table's id"
NAME_NOTE = "Note: name is not CamelCase"
ACCOUNT_NOTE = "Note: account-wide prefix in another case"
RECIPE_OTHER = "Recipe id in another project's range"
RECIPE_OVERLAP = "Overlapping recipe id ranges"
RECIPE_NOTE = "Note: recipe outside the project's recipe ids"
TREASURE_OTHER = "Treasure type in another project's range"
TREASURE_OVERLAP = "Overlapping treasure type ranges"
TREASURE_NOTE = "Note: wielded table outside the project's treasure types"
KIND_NOTE = "Note: another kind in a band"
FILLED_NOTE = "Note: placeholder filled in"
FILLED_WORD = "filled in: it keeps its number"


class Survey:
    """The answers, from the registry's projects and the scans in hand.

    Built once; the projects are copied, so a later change to the registry
    does not alter an answer already given (`Projects` builds a new one)."""

    def __init__(self, projects, scans, stock=None, stock_treasure=None, stock_recipes=None):
        self.stock = stock or {}       # WCID -> name of the weenies ACE-World ships: the built-in reference
        # the recipe ids base ACE has (its folder's, or the shipped library's), once read: taken
        self.stock_recipes = frozenset(stock_recipes or ())
        # {"wielded": ids, "death": ids} of the treasure tables ACE-World ships
        self.stock_treasure = stock_treasure or {}
        self.projects = [Project(p.name, list(p.folders), [r.copy() for r in p.ranges],
                                 list(p.references), [r.copy() for r in p.recipe_ranges],
                                 [list(m) for m in p.meant], [r.copy() for r in p.treasure_ranges],
                                 [r.copy() for r in p.clothing_ranges])
                         for p in projects]
        self.scans = scans
        self.items = []                # every weenie that counts: reference files are not among them
        self.by_wcid = {}
        self.by_project = {p.name: [] for p in self.projects}
        self.refs = {p.name: [] for p in self.projects}     # the reference weenies, shown and not counted
        self._ref_wcids = None         # their WCIDs, worked out when asked (`ref_wcids`)
        self.others = []               # OtherItem for every .sql with no weenie, reference or not
        self.missing = []              # (project, folder) no longer on disk
        self.unscanned = []            # (project, folder) with no scan yet
        assigned = [(norm(f), p.name, f) for p in self.projects for f in p.folders]
        marks = {p.name: Refs(p.references) for p in self.projects}
        self._deeper = {}              # norm(folder) -> the assigned folders inside it that were read
        seen = set()
        for key, pname, folder in assigned:
            scan = scans.get(key)
            if scan is None:
                self.unscanned.append((pname, folder))
                continue
            if not scan.exists:
                self.missing.append((pname, folder))
                continue
            deeper = [k for k, _p, _f in assigned
                      if k != key and k.startswith(key.rstrip(os.sep) + os.sep) and k in scans]
            self._deeper[key] = deeper
            deeper = tuple(d.rstrip(os.sep) + os.sep for d in deeper)
            mine = marks[pname]
            for found in scan.weenies:
                pkey = norm(found.path)
                if pkey in seen or (deeper and pkey.startswith(deeper)):
                    continue
                seen.add(pkey)
                if mine.holds(folder, found.path):
                    self.refs[pname].append(Item(found, pname, folder, True))
                    continue
                item = Item(found, pname, folder)
                self.items.append(item)
                self.by_wcid.setdefault(found.wcid, []).append(item)
                self.by_project[pname].append(item)
            for other in scan.others:
                pkey = norm(other.path)
                if pkey in seen or (deeper and pkey.startswith(deeper)):
                    continue
                seen.add(pkey)
                self.others.append(OtherItem(other, pname, folder, mine.holds(folder, other.path)))
        self.taken = sorted(self.by_wcid)
        self._filled = None            # the placeholders filled in, worked out when first asked (`filled`)
        self._of_project = {name: {i.found.wcid for i in items}
                            for name, items in self.by_project.items()}

    def project(self, name):
        want = str(name).strip().lower()
        for p in self.projects:
            if p.name.lower() == want:
                return p
        raise ProjectError(f"There is no project called \"{name}\".")

    def who_has(self, wcid):
        """Every file that defines this WCID, across all projects, as Items."""
        return list(self.by_wcid.get(wcid, ()))

    def in_ranges(self, name, wcid):
        """Whether the WCID is inside one of the project's ranges."""
        return self.project(name).holds(wcid)

    def range_of(self, wcid):
        """[(project name, Range)] for every range, in any project, holding the WCID."""
        return [(p.name, r) for p in self.projects for r in p.ranges if wcid in r]

    def duplicates(self):
        """[(wcid, [Item])] for each WCID that more than one file defines."""
        return [(w, list(items)) for w, items in sorted(self.by_wcid.items())
                if len(items) > 1]

    def name_clashes(self):
        """[(class name, [Item])] for a class name used by files with different WCIDs
        (the same WCID twice is a duplicate, reported by `duplicates`)."""
        names = {}
        for item in self.items:
            if item.found.class_name:
                names.setdefault(item.found.class_name, []).append(item)
        return [(n, items) for n, items in sorted(names.items())
                if len({i.found.wcid for i in items}) > 1]

    def outside_ranges(self, name):
        """The project's weenies lying outside all its ranges. A project with no
        ranges has claimed nothing, so nothing of it is outside; and a stock
        weenie replaced under its own name (`replaces_stock`) is where it has to
        be, so it is not outside either."""
        project = self.project(name)
        if not project.ranges:
            return []
        return [i for i in self.by_project[project.name]
                if not project.holds(i.found.wcid) and not self.replaces_stock(i)]

    def replaces_stock(self, item):
        """Whether the weenie carries a stock WCID and the stock weenie's own name:
        a replacement made on purpose."""
        was = self.stock.get(item.found.wcid)
        return was is not None and (item.found.name or "").strip().lower() == was.strip().lower()

    def status(self, item):
        """The word in the table's Status column: "reference", "replaces stock" or ""."""
        if item.reference:
            return REFERENCE
        return REPLACES if isinstance(item, Item) and self.replaces_stock(item) else ""

    def listed(self, name):
        """Every weenie file of the project: those that count, then its reference files."""
        pname = self.project(name).name
        return self.by_project[pname] + self.refs[pname]

    def conflicts(self, name, first, last, own=True):
        """[(first, last, why)] in number order: the parts of first..last that are
        spoken for - inside a range of another project or of this one, or the WCID
        of another project's weenie. What a new range of `name` would walk into; the
        panel warns with these and offers to leave them out (`without`). `own` False
        leaves out the
        ranges of `name` itself; Add range asks that way."""
        pname = self.project(name).name
        out = []
        for p in self.projects:
            for r in p.ranges:
                if r.first <= last and first <= r.last and (own or p.name != pname):
                    whose = "this project's own range" if p.name == pname else f"{p.name}'s range"
                    out.append((max(first, r.first), min(last, r.last), f"inside {whose} {r.text()}"))
        covered = [(a, b) for a, b, _w in out]
        for item, _own in self.intruders(name, first, last):
            w = item.found.wcid
            if not any(a <= w <= b for a, b in covered):
                out.append((w, w, f"the WCID of {item.found.name or item.found.class_name}, a weenie of "
                                  f"project {item.project} ({os.path.basename(item.found.path)})"))
        return sorted(out)

    def in_space(self, space, held=()):
        """This survey as one number space (SPACES) sees it, for the Ranges page's
        "Numbers:" choice: a Survey whose projects hold
        that space's ranges and whose "weenies" are the ids of that space their
        files take - recipe ids, wielded treasure types (reference files aside), or
        for ClothingBase ids `held`, [(id, path, project, folder)] the caller read -
        and whose stock is base ACE's ids of that kind. Every range question asked
        of it (conflicts, next free, the map, a dragged end) is then answered as for
        WCIDs, and one space's ranges never meet another's. WCIDS: this survey."""
        if space == WCIDS:
            return self
        cache = self.__dict__.setdefault("_spaces", {})
        key = (space, tuple(held))
        if key in cache:
            return cache[key]
        out = Survey([], {})
        out.space = space
        out.projects = [Project(p.name, list(p.folders), [r.copy() for r in p.ranges_of(space)],
                                list(p.references)) for p in self.projects]
        out.by_project = {p.name: [] for p in out.projects}
        out.refs = {p.name: [] for p in out.projects}
        if space == RECIPE_IDS:
            ids = [(r[0], o.other.path, o.project, o.folder) for r, o in self.rows(psql.RECIPE)
                   if not o.reference and r[0] is not None]
            out.stock = {i: f"recipe {i}" for i in self.stock_recipes}
            word = "recipe"
        elif space == TREASURE_TYPES:
            ids = [(r[1], o.other.path, o.project, o.folder) for r, o in self.rows(psql.TREASURE)
                   if not o.reference and r[0] == "wielded"]
            out.stock = {t: f"wielded table {t}" for t in self.stock_treasure.get("wielded", ())}
            word = "wielded table"
        else:
            ids, word = list(held), "ClothingBase"
        for n, path, pname, folder in ids:
            if pname not in out.by_project:
                continue
            label = f"0x{n:08X}" if space == CLOTHING_IDS else f"{n}"
            item = Item(Found(n, f"{word} {label}", "", 0, path), pname, folder)
            out.items.append(item)
            out.by_wcid.setdefault(n, []).append(item)
            out.by_project[pname].append(item)
        out.taken = sorted(out.by_wcid)
        out._of_project = {name: {i.found.wcid for i in items} for name, items in out.by_project.items()}
        cache[key] = out
        return out

    def edge_room(self, name, index, end, want):
        """(the number one end of a range may be dragged to, why it stops there or
        ""): `end` is "first" or "last", `want` the number the pointer is at. Growing,
        it stops before anything taken - a range of another project or one of its
        own (one it touches is joined after, `join_ranges`), another project's
        weenie, ACE-World's own WCIDs; shrinking, it stops at the last of the
        project's weenies or bands the range would leave outside."""
        project = self.project(name)
        r = project.ranges[index]
        pname, up = project.name, end == "last"
        edge = r.last if up else r.first
        least, most = space_bounds(getattr(self, "space", WCIDS))
        want, said = int(want), ""
        if not least <= want <= most:          # ClothingBase ids: only what the mod adds
            want = max(least, min(most, want))
            said = (f"the numbers end at {want:,}" if getattr(self, "space", WCIDS) != CLOTHING_IDS
                    else f"the mod adds ClothingBase ids from 0x{least:08X} to 0x{most:08X} only")
        if up and want < r.first or not up and want > r.last:
            want = r.first if up else r.last              # never past the other end
        grows = want > edge if up else want < edge
        if grows:
            near, why = want, said
            for p in self.projects:
                for i, q in enumerate(p.ranges):
                    if p is project and i == index:
                        continue
                    if up and q.last > r.last and q.first <= near:
                        at = max(q.first, r.last + 1)
                        if at <= near:
                            near, why = at - 1, f"{p.name}'s range {q.text()} " + (
                                "begins" if at == q.first else "holds") + f" {at:,}"
                    elif not up and q.first < r.first and q.last >= near:
                        at = min(q.last, r.first - 1)
                        if at >= near:
                            near, why = at + 1, f"{p.name}'s range {q.text()} " + (
                                "ends" if at == q.last else "holds") + f" {at:,}"
            if up:
                walk = self.taken[bisect.bisect_right(self.taken, r.last):bisect.bisect_right(self.taken, near)]
            else:
                walk = reversed(self.taken[bisect.bisect_left(self.taken, near):bisect.bisect_left(self.taken, r.first)])
            for w in walk:
                other = next((i for i in self.by_wcid[w] if i.project != pname), None)
                if other is not None:
                    near, why = (w - 1 if up else w + 1), (f"{w:,} {other.found.name or other.found.class_name}, "
                                                            f"a weenie of {other.project}")
                    break
            stock = self._stock_sorted()
            at = (bisect.bisect_right(stock, r.last) if up else bisect.bisect_left(stock, r.first) - 1)
            if 0 <= at < len(stock) and (stock[at] <= near if up else stock[at] >= near):
                w = stock[at]
                near, why = (w - 1 if up else w + 1), f"{w:,} is ACE's own WCID ({self.stock[w]})"
            return near, why
        # shrinking: never past the last weenie or band the range would leave outside
        rest = [q for i, q in enumerate(project.ranges) if i != index]
        near, why = want, ""
        lo, hi = (want + 1, r.last) if up else (r.first, want - 1)
        mine = [i.found.wcid for i in self.by_project.get(pname, ())
                if lo <= i.found.wcid <= hi and not any(i.found.wcid in q for q in rest)]
        if mine:
            w = max(mine) if up else min(mine)
            item = next(i for i in self.by_project[pname] if i.found.wcid == w)
            near, why = w, f"{w:,} {item.found.name or item.found.class_name} would be left outside {pname}'s ranges"
        for b in r.bands:
            if up and b.last > near:
                near, why = b.last, f"its band {b.text()} ends at {b.last:,}"
            elif not up and b.first < near:
                near, why = b.first, f"its band {b.text()} begins at {b.first:,}"
        return near, why

    def _stock_sorted(self):
        if getattr(self, "_stock_list", None) is None:
            self._stock_list = sorted(self.stock)
        return self._stock_list

    def intruders(self, name, first, last):
        """[(Item, Range or None)]: the weenies of *other* projects whose WCID lies
        in first..last, each with the range of its own project it falls in (None:
        outside its own project's ranges). What a range given to `name` walks into."""
        pname = self.project(name).name
        own = {p.name: p for p in self.projects}
        out = []
        for w in self.taken[bisect.bisect_left(self.taken, first):bisect.bisect_right(self.taken, last)]:
            for i in self.by_wcid[w]:
                if i.project != pname:
                    out.append((i, own[i.project].range_of(w)))
        return out

    def all_ranges(self):
        """Every range of every project in number order, with the gaps between
        them: [("range", project, Range, taken)] and [("free", first, last)].
        `taken` counts the numbers in the range some file has, in any project."""
        every = sorted(((r.first, r.last, p.name, r) for p in self.projects for r in p.ranges),
                       key=lambda t: t[:3])
        out, top = [], None
        for first, last, pname, r in every:
            if top is not None and first > top + 1:
                out.append(("free", top + 1, first - 1))
            used = bisect.bisect_right(self.taken, last) - bisect.bisect_left(self.taken, first)
            out.append(("range", pname, r, used))
            top = last if top is None else max(top, last)
        return out

    def tree(self, name):
        """The project's folders as a tree, from the scans in hand (no disk):
        [(assigned folder, files in and below it, [(subfolder, files in and below
        it)])], a subfolder being relative with "/" between its parts. A file is any
        `.sql` the scan read - a weenie, or a quest, event, landblock, recipe or
        treasure file. Every subfolder the scan saw is there,
        empty or not, but for those of an assigned folder nested inside (they are
        that folder's)."""
        project = self.project(name)
        counts = {}
        files = [(i.folder, i.found.path) for i in self.listed(project.name)]
        files += [(o.folder, o.other.path) for o in self.others if o.project == project.name]
        for folder, path in files:
            root = folder.rstrip("/" + os.sep)
            rel = os.path.dirname(path)[len(root) + 1:].replace(os.sep, "/")
            counts[(folder, rel)] = counts.get((folder, rel), 0) + 1
        out = []
        for folder in project.folders:
            scan = self.scans.get(norm(folder))
            if scan is None or not scan.exists:
                out.append((folder, 0, []))
                continue
            inner = [d[len(norm(folder).rstrip(os.sep)) + 1:].replace(os.sep, "/")
                     for d in self._deeper.get(norm(folder), ())]
            below, total = {d: 0 for d in scan.dirs}, 0
            for (f, rel), n in counts.items():
                if f != folder:
                    continue
                total += n
                while rel:
                    below[rel] = below.get(rel, 0) + n
                    rel = rel.rpartition("/")[0]
            subs = [(d, n) for d, n in sorted(below.items())
                    if not any(_ref_match(d) == x or _ref_match(d).startswith(x + "/") for x in inner)]
            out.append((folder, total, subs))
        return out

    def overlapping_ranges(self):
        """[(project, Range, project, Range)] for each pair of ranges that share a
        number - within one project or between two."""
        every = [(p.name, r) for p in self.projects for r in p.ranges]
        return [(a[0], a[1], b[0], b[1])
                for i, a in enumerate(every) for b in every[i + 1:] if a[1].overlaps(b[1])]

    def stock_name(self, wcid):
        """The name of the stock weenie with this WCID, or None: ACE-World's own
        numbers, shipped with the toolkit, are taken whatever folders are assigned."""
        return self.stock.get(wcid)

    def _first_free(self, project, r, taken=(), skip=()):
        """The lowest WCID in `r` (a range of `project`, or a band of one) that is
        free to use: no file in any assigned folder has it, no stock weenie has
        it, no number in `taken` (what the caller has in hand that no scan has
        read), and it is not inside a range of another project (reserved, used
        yet or not) nor inside one of the bands in `skip`."""
        others = [o for p in self.projects if p.name != project.name for o in p.ranges]
        others += list(skip)
        c = r.first
        while c <= r.last:
            held = next((o for o in others if c in o), None)
            if held is not None:
                c = held.last + 1          # past the whole of the other project's range
            elif c in self.by_wcid or c in self.stock or c in taken or c in self.ref_wcids():
                c += 1
            else:
                return c
        return None

    def ref_wcids(self):
        """The WCIDs of the reference weenies of every project: they raise no problem and
        count nowhere, but "next free" passes them by. """
        if self._ref_wcids is None:
            self._ref_wcids = frozenset(i.found.wcid for v in self.refs.values() for i in v)
        return self._ref_wcids

    def next_free(self, name, taken=(), kind=None):
        """The lowest WCID inside the project's ranges that is free to use (see
        `_first_free`): a gap left by a deleted weenie is found before the end
        is. None if full. `taken` is a set of numbers the caller knows are used
        that no scan has read (a panel's open list).

        With a `kind` (one of KINDS, or a band's own name) and a band of that
        kind in the project: the lowest free number of those bands, then of the
        ranges' unassigned numbers, never another kind's band. A project with no
        band of the kind answers as if none were named, but a lever with no
        Levers band takes a Controllers band's number (module docstring).

        `kind` may also be a list of kinds, the first that has a band winning:
        a new placeholder asks for (Placeholders, Creatures) - the Placeholders
        band where the project has one, else the band of what it stands in for."""
        project = self.project(name)
        ranges = sorted(project.ranges, key=lambda r: (r.first, r.last))
        if kind:
            have = {b.kind.casefold() for r in ranges for b in r.bands}
            want = None
            for k in ((kind,) if isinstance(kind, str) else tuple(kind)):
                k = kind_name(k).casefold()
                if k == LEVERS.casefold() and k not in have:
                    k = CONTROLS.casefold()
                if k in have:
                    want = k
                    break
            if want is not None:
                for r in ranges:
                    for b in r.bands:
                        if b.kind.casefold() == want:
                            c = self._first_free(project, b, taken)
                            if c is not None:
                                return c
                for r in ranges:
                    c = self._first_free(project, r, taken, skip=r.bands)
                    if c is not None:
                        return c
                return None
        for r in ranges:
            c = self._first_free(project, r, taken)
            if c is not None:
                return c
        return None

    # ---- bands ------------------------------------------------------------------
    def place(self, name, wcid):
        """(index of the project's range holding the WCID, the Range, its Band or
        None), or None when the WCID is outside every range of the project."""
        for i, r in enumerate(self.project(name).ranges):
            if wcid in r:
                return i, r, r.band_of(wcid)
        return None

    def band_word(self, item):
        """The Weenies table's Band column for one weenie: the band's kind, with
        "(it is a Creature)" when the weenie is of another kind; "unassigned" in
        a range that has bands but in none of them; "outside ranges"; nothing in
        a range with no bands, for a reference file, for a project without
        ranges, or for a stock weenie replaced on purpose."""
        if item.reference:
            return ""
        project = self.project(item.project)
        if not project.ranges:
            return ""
        at = self.place(project.name, item.found.wcid)
        if at is None:
            return "" if self.replaces_stock(item) else OUTSIDE_RANGES
        band = at[2]
        if band is None:
            return UNASSIGNED if at[1].bands else ""
        f = item.found
        if other_kind(band.kind, f.fits, has_levers_band(project)):
            return f"{shown(band.kind)} (it is {f.one})"
        if band.kind == PLACEHOLDERS and self.filled(item):
            return f"{shown(band.kind)} ({FILLED_WORD})"
        if band.kind == PLACEHOLDERS and f.finer == "placeholder":
            return shown(band.kind)
        return f"{shown(band.kind)} ({f.finer})" if f.finer else shown(band.kind)

    def band_fill(self, name):
        """[(Fill, [BandFill])] for each of the project's ranges, in the order
        they were given: the range, then its bands in number order and, when
        the bands leave some of it over, its unassigned numbers last. A range
        with no bands has an empty list."""
        project = self.project(name)
        mine = self.by_project[project.name]
        levers = has_levers_band(project)
        out = []
        for fill in self.fill(project.name):
            r, rows, in_bands, size_bands = fill.range, [], 0, 0
            for b in r.bands:
                used = bisect.bisect_right(self.taken, b.last) - bisect.bisect_left(self.taken, b.first)
                odd = sum(1 for i in mine if i.found.wcid in b and other_kind(b.kind, i.found.fits, levers))
                rows.append(BandFill(r, b, b.size, used, odd, self._first_free(project, b)))
                in_bands += used
                size_bands += b.size
            if r.bands and size_bands < r.size:
                rows.append(BandFill(r, None, r.size - size_bands, fill.used - in_bands, 0,
                                     self._first_free(project, r, skip=r.bands)))
            out.append((fill, rows))
        return out

    def holding(self, name, first, last, kind):
        """(the project's own weenies with a WCID in first..last, how many of them
        are of another kind than `kind`): what a band drawn there would hold."""
        project = self.project(name)
        mine = [i for i in self.by_project[project.name] if first <= i.found.wcid <= last]
        levers = has_levers_band(project)
        return len(mine), sum(1 for i in mine if other_kind(kind_name(kind), i.found.fits, levers))

    def range_table(self):
        """[RangeRow]: every project in the registry's order, each range (in number
        order) followed by its bands and its unassigned numbers; then the free
        stretches between all the ranges, in number order."""
        out = []
        for p in self.projects:
            rows = sorted(enumerate(self.band_fill(p.name)), key=lambda t: (t[1][0].range.first,
                                                                            t[1][0].range.last))
            for index, (fill, bands) in rows:
                r = fill.range
                out.append(RangeRow("range", p.name, index, None, r.note, "", r.first, r.last, fill.used,
                                    fill.size, "full" if fill.next_free is None else fill.next_free,
                                    None, r.colour))
                for bf in bands:
                    b = bf.band
                    out.append(RangeRow(
                        "band" if b is not None else UNASSIGNED, p.name, index,
                        r.bands.index(b) if b is not None else None, b.note if b is not None else "",
                        bf.kind if b is not None else "", b.first if b is not None else None,
                        b.last if b is not None else None, bf.used, bf.size,
                        "full" if bf.next_free is None else bf.next_free,
                        bf.other_kind if b is not None else None))
        out += [RangeRow("free", first=row[1], last=row[2], size=row[2] - row[1] + 1)
                for row in self.all_ranges() if row[0] == "free"]
        return out

    def ranges_line(self, name):
        """The project's ranges in one short line, each "900000-900999 Bosses:
        Creatures 37/200 · Items 12/300 · free 451" (taken/size a band, then the
        numbers of the range no file takes)."""
        project = self.project(name)
        if not project.ranges:
            return (f"{project.name} has no WCID ranges yet: new weenies take their numbers from a range. "
                    "Ranges, Add… gives it one, and a project can have several.")
        out = []
        for fill, bands in self.band_fill(project.name):
            r = fill.range
            parts = ([f"{shown(bf.band.kind)} {bf.used:,}/{bf.size:,}" for bf in bands if bf.band is not None]
                     or [f"{fill.used:,}/{fill.size:,}"])
            out.append(f"{r.first}-{r.last}" + (f" {r.note}" if r.note else "") + ": "
                       + " · ".join(parts + [f"free {fill.size - fill.used:,}"]))
        return f"{project.name}: " + ";  ".join(out)

    def ranges_short(self, name):
        """The project's ranges in a line that fits: "Work · 500–509 · 5 used · 5 free"
        ("Work · Mobs · 500–509 · …" when its one range has a name),
        or with several "Work · 3 ranges, 500–899 · 41 used · 259 free". His:
        the line with every band "runs off the window"; `ranges_line` is still what
        "All ranges…" shows."""
        project = self.project(name)
        fills = self.fill(project.name)
        if not fills:
            return self.ranges_line(name)
        lo, hi = min(f.range.first for f in fills), max(f.range.last for f in fills)
        used, size = sum(f.used for f in fills), sum(f.size for f in fills)
        span = f"{lo}\u2013{hi}" if len(fills) == 1 else f"{len(fills)} ranges, {lo}\u2013{hi}"
        # one range's name is said before its numbers: "ScratchThree · Three · 31000300–31000399 · …"
        named = f"{fills[0].range.note} \u00b7 " if len(fills) == 1 and fills[0].range.note else ""
        return f"{project.name} \u00b7 {named}{span} \u00b7 {used:,} used \u00b7 {size - used:,} free"

    def next_free_lines(self, name, taken=()):
        """What "Next free" says for a project: its next free number, then each
        band kind's ("Creatures: 900037")."""
        project = self.project(name)
        if not project.ranges:
            return [f"{project.name} has no WCID ranges yet."]
        def said(n):
            return "none left" if n is None else str(n)
        out = [f"Next free in {project.name}: {said(self.next_free(project.name, taken))}"]
        kinds = []
        for r in sorted(project.ranges, key=lambda r: (r.first, r.last)):
            kinds += [b.kind for b in r.bands if b.kind not in kinds]
        out += [f"{k}: {said(self.next_free(project.name, taken, k))}" for k in kinds]
        return out

    def kind_notes(self):
        """Worth a word and not a fault, as [Problem]: a weenie of one kind in
        another kind's band."""
        out = []
        for p in self.projects:
            if not any(r.bands for r in p.ranges):
                continue
            levers = has_levers_band(p)
            for i in sorted(self.by_project[p.name], key=lambda i: (i.found.wcid, i.found.path)):
                at = self.place(p.name, i.found.wcid)
                if at is not None and at[2] is not None and other_kind(at[2].kind, i.found.fits, levers):
                    out.append(Problem(KIND_NOTE, p.name,
                                       f"WCID {i.found.wcid} {i.found.name or i.found.class_name} is "
                                       f"{i.found.one} in the band {at[2].text()} of \"{p.name}\".",
                                       [i.found.path]))
        return out

    def filled(self, item):
        """Whether a weenie labelled Placeholder is no longer the stub the
        encounter builder wrote (`core.encounter.stubs.filled_in`, read only):
        saved over or edited. One the record never held - labelled by hand -
        is not filled in. The record and the files are read once a survey, and
        only for weenies so labelled."""
        if self._filled is None:
            from .encounter.stubs import filled_in, recorded
            rec = recorded()
            self._filled = {norm(i.found.path) for i in self.items
                            if i.found.kind == PLACEHOLDERS and filled_in(i.found.path, rec)}
        return norm(item.found.path) in self._filled

    def filled_notes(self):
        """Worth a word and not a fault, as [Problem]: a weenie that still says
        Template "Placeholder" though its file is no longer the stub (`filled`).
        The label changes nothing the server does (module docstring), and the
        row is his to change or remove: the toolkit never does."""
        out = []
        for p in self.projects:
            for i in sorted(self.by_project[p.name], key=lambda i: (i.found.wcid, i.found.path)):
                if not self.filled(i):
                    continue
                f = i.found
                text = (f"{f.wcid} {f.name or f.class_name} still says Template \"Placeholder\" but has been "
                        f"filled in: change or remove the Template row.")
                at = self.place(p.name, f.wcid) if p.ranges else None
                if at is not None and at[2] is not None and at[2].kind == PLACEHOLDERS:
                    text += f" It is in the band {at[2].text()} of \"{p.name}\": {FILLED_WORD}."
                out.append(Problem(FILLED_NOTE, p.name, text, [f.path]))
        return out

    def stock_clashes(self, name):
        """The project's weenies that carry a stock weenie's number under
        another name: [(Item, the stock name)]. One with the stock weenie's own
        name is a deliberate replacement of it, and is not listed."""
        out = []
        for i in self.by_project[self.project(name).name]:
            was = self.stock.get(i.found.wcid)
            if was is not None and not self.replaces_stock(i):
                out.append((i, was))
        return sorted(out, key=lambda t: (t[0].found.wcid, t[0].found.path))

    def fill(self, name):
        """[Fill] for each of the project's ranges, in the order they were given."""
        project = self.project(name)
        mine = self._of_project[project.name]
        out = []
        for r in project.ranges:
            lo = bisect.bisect_left(self.taken, r.first)
            hi = bisect.bisect_right(self.taken, r.last)
            inside = self.taken[lo:hi]
            out.append(Fill(r, r.size, len(inside),
                            sum(1 for w in inside if w not in mine), self._first_free(project, r)))
        return out

    def unread_files(self, name=None):
        """.sql files in the project's folders (all projects when no name) with
        nothing readable in them: empty, unreadable or too large. An event, a
        quest or any other SQL is not one of them; nor is a reference file."""
        want = None if name is None else self.project(name).name
        return [o.other.path for o in self.others
                if o.other.kind in psql.BROKEN and not o.reference
                and (want is None or o.project == want)]

    # ---- events, quests, recipes and treasure tables ---------------------------
    def rows(self, kind):
        """[(row, OtherItem)] of one kind (`projectsql.EVENT`, `QUEST`, `RECIPE`,
        `TREASURE`) over every project, reference files included (their OtherItem
        says so). The row is as `projectsql.Other` documents it."""
        return [(r, o) for o in self.others for r in o.other.of(kind)]

    @staticmethod
    def _key(kind, row):
        if kind in (psql.EVENT, psql.QUEST):
            return row[0].casefold()               # see projectsql: names differing in case are one
        if kind == psql.RECIPE:
            return None if row[3] else row[0]      # a file that only deletes defines nothing
        if len(row) > 3 and row[3]:
            return None                            # a treasure file that only deletes: likewise
        return (row[0], row[1])                    # wielded 5 and death 5 are different tables

    def id_clashes(self, kind):
        """[(what it is called, [OtherItem])] for each event name, quest name,
        recipe id or treasure table that more than one file defines. Reference
        files are not counted."""
        seen = {}
        for row, o in self.rows(kind):
            key = self._key(kind, row)
            if key is not None and not o.reference:
                seen.setdefault(key, (row, []))[1].append(o)
        said = {psql.EVENT: lambda r: f"The event {r[0]}", psql.QUEST: lambda r: f"The quest {r[0]}",
                psql.RECIPE: lambda r: f"Recipe {r[0]}",
                psql.TREASURE: lambda r: f"The {r[0]} treasure table {r[1]}"}[kind]
        return [(said(row), items) for _k, (row, items) in sorted(seen.items(), key=lambda t: str(t[0]))
                if len({norm(o.other.path) for o in items}) > 1]

    def _stock_table_rows(self):
        return [(o, row[0], row[1]) for row, o in self.rows(psql.TREASURE)
                if not o.reference and not row[3:4] == [True]
                and row[1] in self.stock_treasure.get(row[0], ())]

    def is_meant(self, o, kind, ttype):
        """Whether the project marked this stock treasure table in this file as
        edited on purpose (`Registry.mark_meant`)."""
        p = self.project(o.project)
        if not p.meant:
            return False
        key = (kind, ttype, _ref_match(ref_key(o.folder, o.other.path)))
        return any((m[0], m[1], _ref_match(m[2])) == key for m in p.meant)

    def stock_tables(self):
        """[(OtherItem, kind, treasure_Type)] for each treasure table in the
        projects whose type is one ACE-World ships, and which its project has not
        marked as edited on purpose (`meant_tables` has those). Only the types are
        shipped with the toolkit (300 wielded, 275 death), so only they can be told."""
        return [t for t in self._stock_table_rows() if not self.is_meant(*t)]

    def meant_tables(self):
        """[(OtherItem, kind, treasure_Type)]: the stock treasure tables marked as
        edited on purpose. Not a problem; the Treasure page notes them."""
        return [t for t in self._stock_table_rows() if self.is_meant(*t)]

    # ---- recipe ids ---------------------------------------------------------
    def recipe_ids(self):
        """Every recipe id taken: by a project's file (reference files aside; a
        file that only deletes a recipe takes its id too) or by base ACE."""
        used = {r[0] for r, o in self.rows(psql.RECIPE) if not o.reference and r[0] is not None}
        return used | self.stock_recipes

    def recipe_range_of(self, rid):
        """[(project name, Range)] for every recipe id range holding the id."""
        return [(p.name, r) for p in self.projects for r in p.recipe_ranges if rid in r]

    def recipe_intruders(self):
        """[(recipe id, OtherItem, project name, Range)]: a project's recipe whose
        id lies in another project's recipe id range."""
        out = []
        for row, o in self.rows(psql.RECIPE):
            if o.reference or row[0] is None:
                continue
            for pname, r in self.recipe_range_of(row[0]):
                if pname != o.project:
                    out.append((row[0], o, pname, r))
        return out

    def recipe_outside(self):
        """[(recipe id, OtherItem)]: a recipe of a project that has recipe id
        ranges, outside all of them. A note, not a problem: the ranges are his
        own marking-out."""
        have = {p.name: p.recipe_ranges for p in self.projects}
        return [(row[0], o) for row, o in self.rows(psql.RECIPE)
                if not o.reference and row[0] is not None and not row[3] and have.get(o.project)
                and not any(row[0] in r for r in have[o.project])]

    def overlapping_recipe_ranges(self):
        every = [(p.name, r) for p in self.projects for r in p.recipe_ranges]
        return [(a[0], a[1], b[0], b[1])
                for j, a in enumerate(every) for b in every[j + 1:] if a[1].overlaps(b[1])]

    def next_recipe_id(self, name, taken=()):
        """The lowest recipe id in the project's recipe id ranges that no project's
        file and no base ACE recipe has, and that is not inside another project's
        recipe id range. None when the project has no recipe id ranges, or they
        are full. `taken` is ids the caller knows are used that no scan has read
        (a panel's open folder, the stock library)."""
        project = self.project(name)
        used = self.recipe_ids() | set(taken)
        others = [r for p in self.projects if p.name != project.name for r in p.recipe_ranges]
        for r in sorted(project.recipe_ranges, key=lambda r: (r.first, r.last)):
            c = r.first
            while c <= r.last:
                held = next((r2 for r2 in others if c in r2), None)
                if held is not None:
                    c = held.last + 1
                elif c in used:
                    c += 1
                else:
                    return c
        return None

    # ---- wielded treasure types ---------------------------------------------------
    def treasure_ids(self):
        """Every wielded treasure type taken: by a project's file (reference files
        aside; a file that only deletes the table takes its type too, his) or by
        the shipped table of ACE-World's."""
        used = {r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == "wielded"}
        return used | set(self.stock_treasure.get("wielded", ()))

    def death_ids(self):
        """Every death treasure type a project's file holds (reference files aside).
        Death types have no ranges: ACE's own are the caller's to add."""
        return {r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == "death"}

    def treasure_range_of(self, ttype):
        """[(project name, Range)] for every treasure type range holding the type."""
        return [(p.name, r) for p in self.projects for r in p.treasure_ranges if ttype in r]

    def treasure_intruders(self):
        """[(treasure type, OtherItem, project name, Range)]: a project's wielded
        table whose type lies in another project's treasure range."""
        out = []
        for row, o in self.rows(psql.TREASURE):
            if o.reference or row[0] != "wielded" or row[3:4] == [True]:
                continue                           # a file that only deletes defines no table
            for pname, r in self.treasure_range_of(row[1]):
                if pname != o.project:
                    out.append((row[1], o, pname, r))
        return out

    def treasure_outside(self):
        """[(treasure type, OtherItem)]: a wielded table of a project that has
        treasure ranges, outside all of them. A note: the ranges are his own."""
        have = {p.name: p.treasure_ranges for p in self.projects}
        return [(row[1], o) for row, o in self.rows(psql.TREASURE)
                if not o.reference and row[0] == "wielded" and row[3:4] != [True]
                and have.get(o.project) and not any(row[1] in r for r in have[o.project])]

    def overlapping_treasure_ranges(self):
        every = [(p.name, r) for p in self.projects for r in p.treasure_ranges]
        return [(a[0], a[1], b[0], b[1])
                for j, a in enumerate(every) for b in every[j + 1:] if a[1].overlaps(b[1])]

    def _first_treasure(self, span, used, others):
        c = span.first
        while c <= span.last:
            held = next((r for r in others if c in r), None)
            if held is not None:
                c = held.last + 1
            elif c in used:
                c += 1
            else:
                return c
        return None

    def next_treasure_id(self, name, taken=(), band=None):
        """The lowest wielded treasure type in the project's treasure ranges that
        no project's file and no shipped table has, and that is not inside another
        project's treasure range; with `band` (a band's name, case ignored), the
        lowest in the bands of that name alone. None when there is no such range
        or band, or it is full. `taken` is types the caller has in hand that no
        scan has read."""
        project = self.project(name)
        used = self.treasure_ids() | set(taken)
        others = [r for p in self.projects if p.name != project.name for r in p.treasure_ranges]
        spans = sorted(project.treasure_ranges, key=lambda r: (r.first, r.last))
        if band is not None:
            want = " ".join(str(band).split()).casefold()
            spans = [b for r in spans for b in r.bands if b.kind.casefold() == want]
        for span in spans:
            c = self._first_treasure(span, used, others)
            if c is not None:
                return c
        return None

    def next_treasure_lines(self, name, taken=()):
        """The Treasure page's answer, a line each: the project's next free
        wielded treasure type, then each band's."""
        project = self.project(name)

        def said(n):
            return "none free" if n is None else f"{n}"
        out = [f"Next free wielded treasure type: {said(self.next_treasure_id(project.name, taken))}"]
        names = []
        for r in sorted(project.treasure_ranges, key=lambda r: (r.first, r.last)):
            names += [b.kind for b in r.bands if b.kind not in names]
        out += [f"{n}: {said(self.next_treasure_id(project.name, taken, n))}" for n in names]
        return out

    def next_id(self, what):
        """One past the highest id in use, for `what` in "recipe", "wielded" and
        "death": over the projects' files (reference files aside) and the stock
        ones - the treasure types shipped, and base ACE's recipe ids once read
        (`stock_recipes`)."""
        if what == "recipe":
            used = list(self.recipe_ids())
        else:
            used = [r[1] for r, o in self.rows(psql.TREASURE) if not o.reference and r[0] == what]
            used += list(self.stock_treasure.get(what, ()))
        return max(used) + 1 if used else 1

    def other_counts(self):
        """{kind: files} of the SQL that is neither a weenie nor listed on a page of
        its own (landblock instances, spells, ...): counted, never a problem."""
        out = {}
        for o in self.others:
            k = o.other.kind
            if k not in psql.LISTED and k not in psql.BROKEN:
                out[k] = out.get(k, 0) + 1
        return out

    def notes(self):
        """Worth a word and not a fault, as [Problem]: an event or quest whose name
        has a space or an underscore (CamelCase server strings are the toolkit's
        own convention (CLAUDE.md), not a rule of ACE's) - a quest's `ACCOUNT_`
        prefix, a server's mod's mark of an account-wide quest, is not counted,
        and the prefix written in another case is noted (`projectsql.account_note`) -
        then each placeholder filled in that still says so (`filled_notes`),
        then each weenie of one kind in another kind's band (`kind_notes`)."""
        out = []
        for kind, word in ((psql.EVENT, "event"), (psql.QUEST, "quest")):
            for row, o in self.rows(kind):
                if o.reference:
                    continue
                why = psql.camel_note(row[0], kind == psql.QUEST)
                if why:
                    out.append(Problem(NAME_NOTE, o.project, f"The {word} name \"{row[0]}\" has {why}.",
                                       [o.other.path]))
                case = psql.account_note(row[0]) if kind == psql.QUEST else ""
                if case:
                    out.append(Problem(ACCOUNT_NOTE, o.project, f"The quest name \"{row[0]}\" {case}.",
                                       [o.other.path]))
        for rid, o in self.recipe_outside():
            out.append(Problem(RECIPE_NOTE, o.project, f"Recipe {rid} in {o.other.path} is outside "
                               f"every recipe id range of \"{o.project}\".", [o.other.path]))
        for ttype, o in self.treasure_outside():
            out.append(Problem(TREASURE_NOTE, o.project, f"The wielded treasure table {ttype} in "
                               f"{o.other.path} is outside every treasure range of \"{o.project}\".",
                               [o.other.path]))
        return out + self.filled_notes() + self.kind_notes()

    def problems(self):
        """Everything worth a look, as [Problem], in a fixed order. Nothing is fixed."""
        out = []
        for pname, folder in self.missing:
            out.append(Problem(NO_FOLDER, pname, f"{folder} is assigned but is not on disk.",
                               [folder]))
        for w, items in self.duplicates():
            names = "; ".join(f"{i.found.path} ({i.project})" for i in items)
            out.append(Problem(DUPLICATE, items[0].project,
                               f"WCID {w} is defined by {len(items)} files: {names}. "
                               "The one the server loads last replaces the others.",
                               [i.found.path for i in items]))
        for n, items in self.name_clashes():
            names = "; ".join(f"{i.found.path} (WCID {i.found.wcid})" for i in items)
            out.append(Problem(CLASS_NAME, items[0].project,
                               f"The class name {n} is used by files with different WCIDs: "
                               f"{names}. ACE keeps class names unique.",
                               [i.found.path for i in items]))
        for p in self.projects:
            for i in self.outside_ranges(p.name):
                held = [f"{r.text()} of \"{pn}\"" for pn, r in self.range_of(i.found.wcid)]
                out.append(Problem(OUTSIDE, p.name,
                                   f"WCID {i.found.wcid} {i.found.name or i.found.class_name} "
                                   f"is in {i.found.path}, outside every range of \"{p.name}\""
                                   + (f" and inside {'; '.join(held)}." if held else "."),
                                   [i.found.path]))
        for p in self.projects:
            for i, was in self.stock_clashes(p.name):
                out.append(Problem(STOCK, p.name,
                                   f"WCID {i.found.wcid} {i.found.name or i.found.class_name} in "
                                   f"{i.found.path} has the number of the stock weenie \"{was}\": "
                                   "on the server it replaces that weenie.", [i.found.path]))
        for pa, ra, pb, rb in self.overlapping_ranges():
            out.append(Problem(OVERLAP, pa, f"{ra.text()} of \"{pa}\" overlaps {rb.text()} "
                               f"of \"{pb}\".", []))
        for kind, label, why in (
                (psql.EVENT, EVENT_DUP, "ACE keeps one event a name, whatever its case"),
                (psql.QUEST, QUEST_DUP, "ACE's quest table keeps one row a name"),
                (psql.RECIPE, RECIPE_DUP, "each file begins by deleting that recipe"),
                (psql.TREASURE, TREASURE_DUP, "each file begins by deleting that table")):
            for what, items in self.id_clashes(kind):
                names = "; ".join(f"{o.other.path} ({o.project})" for o in items)
                out.append(Problem(label, items[0].project,
                                   f"{what} is defined by {len(items)} files: {names}. {why[0].upper()}"
                                   f"{why[1:]}: the one the server loads last replaces the others.",
                                   [o.other.path for o in items]))
        for rid, o, pname, r in self.recipe_intruders():
            out.append(Problem(RECIPE_OTHER, o.project,
                               f"Recipe {rid} in {o.other.path} lies in the recipe id range "
                               f"{r.first:,} to {r.last:,} of \"{pname}\".", [o.other.path]))
        for pa, ra, pb, rb in self.overlapping_recipe_ranges():
            out.append(Problem(RECIPE_OVERLAP, pa, f"Recipe ids {ra.first:,} to {ra.last:,} of \"{pa}\" "
                               f"overlap {rb.first:,} to {rb.last:,} of \"{pb}\".", []))
        for ttype, o, pname, r in self.treasure_intruders():
            out.append(Problem(TREASURE_OTHER, o.project,
                               f"The wielded treasure table {ttype} in {o.other.path} lies in the "
                               f"treasure range {r.first:,} to {r.last:,} of \"{pname}\".", [o.other.path]))
        for pa, ra, pb, rb in self.overlapping_treasure_ranges():
            out.append(Problem(TREASURE_OVERLAP, pa, f"Treasure types {ra.first:,} to {ra.last:,} of "
                               f"\"{pa}\" overlap {rb.first:,} to {rb.last:,} of \"{pb}\".", []))
        for o, kind, ttype in self.stock_tables():
            out.append(Problem(STOCK_TABLE, o.project,
                               f"The {kind} treasure table {ttype} in {o.other.path} has the id of "
                               "one of ACE-World's own: on the server it replaces that table.",
                               [o.other.path]))
        for o in self.others:
            if o.reference:
                continue
            if o.other.kind in psql.BROKEN:
                out.append(Problem(EMPTY_FILE, o.project,
                                   f"{o.other.path}: {o.other.why or o.other.kind}.", [o.other.path]))
            elif o.other.why:
                out.append(Problem(BAD_FILE, o.project,
                                   f"{o.other.path} holds `{o.other.table}` rows and could not be "
                                   f"read: {o.other.why}", [o.other.path]))
        return out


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
        self.base_key, self.base_lists = None, None   # set_base
        self.registry = Registry(path)
        self.cache_root = cache_root
        self.scans = {}                    # norm(folder) -> FolderScan
        self._scan_revision = 0
        self._survey = None
        self._built_at = None
        self._listeners = []               # bound methods, held weakly: told "current" or "registry"
        self._lender = None                # the Weenie panel's list, held weakly (`lend_index`)
        self._holders = {}                 # key -> weak method giving the WCIDs an unsaved plan holds (`hold`)
        self._scan_watchers = []           # bound methods, held weakly: given each folder read (`watch_scans`)
        self._told = {}                    # norm(folder) -> times `wrote` or `reread` changed its scan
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

    def template_project(self):
        """The library as a `Project` (never in the registry, no ranges)."""
        from core import templateproject
        return templateproject.library()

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
        self.scans[norm(scan.folder)] = scan
        self._scan_revision += 1
        for ref in list(self._scan_watchers):
            method = ref()
            if method is None:
                self._scan_watchers.remove(ref)
            else:
                method(scan)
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

    def set_base(self, key, lists):
        """Base ACE's lists (`core.projectbase.BaseLists`) read for `key`, what
        base ACE was set to: kept here, so a panel opened again reads nothing, and
        its recipe ids taken from then on."""
        self.base_key, self.base_lists = key, lists
        self.set_stock_recipes(lists.recipe_ids)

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

    # ---- what the Weenie panel has read ----------------------------------------
    def lend_index(self, method):
        """The Weenie panel lends its file list: `method()` returns (folders, rows) -
        the folders the list holds whole and its rows, (path, WCID, name) - or
        ((), ()) while it is still reading. A bound method, held weakly; asked
        each time an answer needs it, so it is never older than the list."""
        self._lender = weakref.WeakMethod(method) if method is not None else None

    def lent(self):
        """(folders, rows) the Weenie panel's list holds now; ((), ()) with none."""
        method = self._lender() if self._lender is not None else None
        if method is None:
            return (), ()
        folders, rows = method()
        return tuple(folders or ()), rows or ()

    def lent_taken(self):
        """The WCIDs of the Weenie panel's rows that lie in a folder assigned to a
        project: taken, as a scan of that folder would say. Worked out each time
        (the list changes in place as he edits): every row's WCID when each folder
        the list holds lies in an assigned one, the usual case and one pass over
        the rows; else row by row by path."""
        folders, rows = self.lent()
        assigned = [f for _p, f in self.registry.all_folders()]
        if not rows or not assigned:
            return frozenset()
        if folders and all(any(_inside(f, a) for a in assigned) for f in folders):
            return frozenset(r[1] for r in rows)
        heads = tuple(norm(a).rstrip(os.sep) + os.sep for a in assigned)
        return frozenset(w for path, w, _n in rows if norm(path).startswith(heads))

    # ---- the answers ---------------------------------------------------------
    @property
    def survey(self):
        at = (self.registry.revision, self._scan_revision)
        if self._survey is None or self._built_at != at:
            self._survey = Survey(self.registry.projects, dict(self.scans), self.stock,
                                  self.stock_treasure, self.stock_recipes)
            self._built_at = at
        return self._survey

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

    def next_free(self, name, taken=(), kind=None, by=None):
        """`Survey.next_free`, also skipping what the Weenie panel's list holds in
        an assigned folder (`lent_taken`) and the numbers other panels' unsaved plans
        hold (`hold`); `by` is the asking panel's own key, whose own are not skipped."""
        lent = self.lent_taken() | self.held_taken(by)
        return self.survey.next_free(name, (set(taken) | lent) if lent else taken, kind)

    def project_of(self, path):
        """(project, folder) of the deepest assigned folder holding this file or
        folder, or (None, None). Uses names only: nothing is read from disk."""
        return self.registry.project_of(path)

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
        (None, None) when the project has no such range or every one is full."""
        project = self.registry.get(name)
        others = [r for p in self.registry.projects if p is not project for r in p.clothing_ranges]
        used = set(used)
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


def check_wcid(projects, wcid, name, target, listed=(), open_folders=(), base=False, class_name=""):
    """What is wrong with writing weenie `wcid`, called `name`, to the file `target`.

    `base=True` is one of Base ACE's own weenies edited and saved into a project under
    its own WCID (the advanced emote editor, `core.emotetree.plan`): the stock number is
    then a replacement on purpose whatever the name, so neither the stock problem nor its
    note is given (the caller says once that the project's file replaces Base ACE's), and
    the number may lie outside the project's ranges.

    Answers from what is in hand and reads nothing: `listed` is the caller's open
    list, (path, wcid, name) rows, `open_folders` the folders it was read from, and
    `projects` the registry with whatever scans it holds and the Weenie panel's
    list it was lent (`Projects.lend_index`), whichever panel asks. It never
    refuses; it returns sentences for the user to answer.

    * another file already defines it (ACE's `weenie` table has one row a WCID, and
      each file begins `DELETE FROM weenie WHERE class_Id = N`: the later file
      replaces the earlier, `WeenieSQLWriter.cs:86,91`): named with its project;
    * `class_name`, when given, is one another file in the project registry
      already has (ACE's `weenie.class_Name` is `UNIQUE KEY className_UNIQUE`,
      `Database/Base/WorldBase.sql:749`, so the second import fails): named the same
      way. Only files the registry has read are known, not the Weenie panel's
      unlisted ones;
    * it is a stock ACE-World number: another name is a problem, the same name a
      deliberate replacement (a note, not a question);
    * `target` lies in a folder of a project that has ranges, and the number is
      outside them - unless it is that deliberate replacement of a stock weenie,
      which has to carry the stock number (as `Survey.outside_ranges` reads it);
      or the number lies inside another project's range, whether
      `target` is in a different project's folder or in a folder of none;
    * a caveat when an assigned folder was not read (not scanned this session and
      not in the open list), so a clean answer is not taken for a complete one.
    """
    out = WcidCheck()
    here = norm(target)
    owner, _folder = projects.project_of(target)
    seen, others = set(), []
    _lent_folders, lent_rows = projects.lent() if hasattr(projects, "lent") else ((), ())
    if lent_rows is not listed:
        listed = list(listed) + list(lent_rows)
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
    if class_name:
        same, seen_c = [], set()
        for item in getattr(projects, "survey", projects).items:
            f = item.found
            k = norm(f.path)
            if f.class_name == class_name and k != here and k not in seen_c:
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
                      + ". Read them in the Project panel.")
    return out


def unread_folders(projects, open_folders=()):
    """[(project name, folder)] assigned to a project that no scan has read this
    session and that no folder in `open_folders` (read whole by the caller), nor
    one the Weenie panel's list holds whole (`Projects.lend_index`), contains:
    what an answer from the registry cannot know about."""
    held = tuple(open_folders) + (projects.lent()[0] if hasattr(projects, "lent") else ())
    return [(pn, f) for pn, f in projects.survey.unscanned
            if not any(_inside(f, o) for o in held)]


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
    """(files that may be binned, [(path, why not)]): only a `.sql` file that is
    there and lies inside a folder assigned to a project. Each path once."""
    ok, no, seen = [], [], set()
    for path in paths:
        key = norm(path)
        if key in seen:
            continue
        seen.add(key)
        if not path.lower().endswith(".sql"):
            no.append((path, "not a .sql file"))
        elif registry.project_of(path)[0] is None:
            no.append((path, "not inside a project's folder"))
        elif not os.path.isfile(path):
            no.append((path, "no longer there"))
        else:
            ok.append(path)
    return ok, no
