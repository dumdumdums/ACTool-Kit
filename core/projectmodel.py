"""The projects' data model: what a project, a range and a band are, and the kinds.

No Qt. Moved whole out of `core/projects.py` (code review 3.2), which re-exports every
name here, so `from core.projects import Range` and `projects.WCIDS` answer as before;
the why of each piece - the ACE facts on WCIDs and on what kind a weenie is, bands,
reference marks - is in that module's docstring, where it always was.

What is here is what both `Survey` (`core/projectsurvey.py`) and the registry and
`Projects` (`core/projects.py`) use: the number spaces and their bounds, `ProjectError`,
the kinds (`weenie_kind`, `stands_for`, `shown`, `kind_name`), `Span`, `Band`, `Range`,
`Project`, a reference file's key (`ref_key`), and the shapes a scan's weenie comes back in
(`Found`, `Item`). The three modules import one way only: this one imports neither of
the others, `projectsurvey` imports this, and `projects` imports both.
"""
import os
from dataclasses import dataclass, field

from . import recipealiases, recipehardcoded
from .propmeta import ENUMS
from .weenie.index import CREATURE_TYPES, HAS_ROWS, STAMPS, STARTS, TARGETS, UNATTACKABLE, template_of


MAX_WCID = 4294967295


def recipe_alias(wcid):
    """The stock WCID ACE's recipe code reads this one as, or None: a WCID above 65,535
    whose low 16 bits are a number its recipe switch, `SourceToRecipe` or `foolproofTinkers`
    names (`core/recipealiases.py`, which cites the source). Every "next free" passes such
    a number over as it does a taken one; a number typed by hand
    is not refused."""
    wcid = int(wcid)
    low = wcid & 0xFFFF
    return low if wcid > 0xFFFF and low in recipealiases.STOCK else None


def recipe_hardcoded(rid):
    """Whether ACE's own code loads this recipe id by number (`core/recipehardcoded.py`, which cites the
    source): a stock dye, salvage, tinkering or shield cover recipe. The next free recipe id passes these
    over; one typed by hand is warned of, never refused."""
    try:
        return int(rid) in recipehardcoded.HARDCODED
    except (TypeError, ValueError):
        return False


# the number spaces a project's ranges are kept in; the words are what the choice shows
WCIDS, RECIPE_IDS, TREASURE_TYPES, CLOTHING_IDS = ("WCIDs", "Recipe ids", "Treasure types (wielded)",
                                                   "ClothingBase ids")
SPACES = (WCIDS, RECIPE_IDS, TREASURE_TYPES, CLOTHING_IDS)
SPACE_ATTR = {WCIDS: "ranges", RECIPE_IDS: "recipe_ranges", TREASURE_TYPES: "treasure_ranges",
              CLOTHING_IDS: "clothing_ranges"}
# the ClothingBase ids the CustomClothingBase mod adds (core/dat/modjson.py, FIRST and LAST:
# above FIRST, to LAST); a test holds the two the same
CLOTHING_FIRST, CLOTHING_LAST = 0x10000001, 0x10FFFFFF


class ProjectError(ValueError):
    """The text is a sentence for the user: what is wrong, and with what."""


def norm(path):
    """The key two spellings of one folder or file share."""
    return os.path.normcase(os.path.abspath(path))


def number_text(space, n):
    """A number as its kind is written: ClothingBase ids in hex ("0x10006001"), the rest with
    thousands commas."""
    return f"0x{n:08X}" if space == CLOTHING_IDS else f"{n:,}"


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

    def text(self, space=None):
        return f"{number_text(space, self.first)} to {number_text(space, self.last)}" + (
            f" ({self.note})" if self.note else "")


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


def ref_key(folder, path, is_dir=False):
    """A reference mark: `path` relative to the assigned `folder`, parts joined by
    `/`, a folder's ending with `/`. The assigned folder itself is "/"."""
    rel = os.path.relpath(os.path.abspath(path), os.path.abspath(folder))
    rel = "" if rel == "." else rel.replace(os.sep, "/")
    return rel + "/" if is_dir else rel


def _ref_match(key):
    return os.path.normcase(key.replace("/", os.sep)).replace(os.sep, "/")


def space_bounds(space):
    """(lowest, highest) number a range of this number space may hold."""
    return (CLOTHING_FIRST, CLOTHING_LAST) if space == CLOTHING_IDS else (0, MAX_WCID)


def meant_range(first, last, low=0, high=MAX_WCID):
    """For a range typed the wrong way round, the one most likely meant when the end
    has fewer digits than the start - a zero or more lost from it: the end with the
    fewest zeros added that put it past the start (1,500,000 to 150,000: 1,500,000
    to 15,000,000), or when that would pass `high`, the start with the fewest of its
    own trailing zeros taken off that put it below the end. Only one end is changed,
    and only by whole tens; (first, last) inside low..high, or None when the end is
    as long as the start (1,010 to 1,009 is a slip, not a lost zero) or no guess holds."""
    if first <= last or len(str(last)) >= len(str(first)):
        return None
    n = last
    while 0 < n <= high:
        n *= 10
        if first < n <= high:
            return first, n
    n = first
    while n % 10 == 0 and n > 0:
        n //= 10
        if low <= n < last:
            return n, last
    return None


def backwards_text(what, first, last, low=0, high=MAX_WCID, space=None):
    """"The range ends at 150,000, lower than its start, 1,500,000: the last number must be
    the first or higher. Did you mean 1,500,000 to 15,000,000?" - `what` names the range
    or band ("The range", "The band Items"). The end is said first, as lower than the
    start, guess or none:
    1,010 to 1,009 is told it ends lower, even with no likely range to offer."""
    said = (f"{what} ends at {number_text(space, last)}, lower than its start, {number_text(space, first)}: "
            "the last number must be the first or higher.")
    meant = None if space == CLOTHING_IDS else meant_range(first, last, low, high)
    return said + (f" Did you mean {meant[0]:,} to {meant[1]:,}?" if meant else "")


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


# ---- the questions ---------------------------------------------------------

@dataclass
class Item:
    found: Found
    project: str
    folder: str
    reference: bool = False        # marked as reference: raises nothing, takes no number


REFERENCE, REPLACES = "reference", "replaces stock"
