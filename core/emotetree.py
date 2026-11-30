"""A weenie's emotes as a tree, exactly as they are: the core of the advanced emote
editor. No Qt.

The screen is a later piece; this is reading,
editing and writing.

**The state is the weenie's own emote sets.** A `Tree` holds the weenie (`Tree.weenie`,
its `emotes` the list ACE stores: flat sets joined by names) and a stable id for each
set (`sids`). Every edit returns a NEW Tree and never changes the one it was given: the
sets it did not touch are shared, the set it touched is copied first, so a screen keeps
old Trees for undo. The outline (`outline`) is worked out from the sets each time; it is
a view, never the thing written. So an unchanged weenie writes back exactly what the
toolkit's writer gives for the file as read (byte for byte where the file itself comes
back byte for byte), and a changed one differs only in what was edited: a set's order
numbers are made again only for a set whose actions were added, taken off or moved
(`renumber`: 0, 1, 2... once its own numbers stop rising, as `npcparts.renumber`), and
a value edited loses the label the file had beside it (` /* name */`), the writer
making it again.

**How ACE finds a set**, which the outline follows (ACEmulator/ACE @ aadedb3,
`Source/ACE.Server/WorldObjects/Managers/EmoteManager.cs`):

* `GetEmoteSet` (:1512-1553) takes the sets of one category; with a name asked, those
  whose quest equals it whole, case ignored (OrdinalIgnoreCase, :1527) - so a test's
  "@..." is part of the key it asks, though the quest it stamps or checks drops it
  (`QuestManager.GetQuestName`; CLAUDE.md, Traps); with NO name asked (a test whose
  message is empty), every set of the category; HearChat and ReceiveTalkDirect also take
  a set with no quest (:1523-1525); a shop line its vendor_Type (:1528-1529); a hand-over
  the item's WCID (:1530-1531); a heartbeat its stance and motion, a set with none
  matching any (:1532-1538); WoundedTaunt the health band (:1540-1544).
* Then it rolls once, `rng` in [0, 1) (`ThreadSafeRandom.Next`, `ACE.Common/
  ThreadSafeRandom.cs:17-21`), keeps the sets whose probability is above it, sorted by
  probability (a stable sort), and takes the first (:1546-1552). So the sets of one key
  are chance-picked alternatives: each wins with its probability less the next lower
  one's, a tie or a probability of 0 or less is never picked, and nothing runs when the
  roll is at or above the highest (`emoterules.chances`, which this reuses). Every
  lookup rolls - a branch's too (`ExecuteEmoteSet`, :1558-1568) and a Goto's (:397-403).
* A set's actions run in their `order` (`WeenieConverter.cs:191`), each after its own
  Delay (`Enqueue`, :1622-1636).
* What a test branches to is read from its own case (`BRANCHES`; the cases are listed
  in `emotewords.LINES`): the stat tests TestSuccess, TestFailure and TestNoQuality
  (the last only when the stat is missing and such a set exists, e.g. :440-443);
  InqOwnsItems, InqPackSpace, InqContractsFull and InqYesNo (whose answer comes back
  through `Confirmation.cs:222`) TestSuccess and TestFailure; the quest tests and
  UpdateQuest QuestSuccess and QuestFailure; the fellowship's quest tests QuestNoFellow
  too (:500-517, :1430-1459); InqFellowNum NumFellowsSuccess, NumFellowsFailure and
  TestNoFellow (:483-498); InqEvent EventSuccess and EventFailure (:477-481);
  InqNumCharacterTitles its two (:570-578); Goto the GotoSet of its name (:397-403). The
  33 are exactly the branching types of `EmoteIsBranchingType` (:1691-1738).
* Triggers (`ROOTS`, `emotewords.ROOT_LINES`): the 24 categories ACE runs on an event.
  A heartbeat runs for no one (:1913) and so does the moment of being made (:1935): an
  action that needs a player there does nothing (`emotewords.NEEDS`; said on the step,
  and refused when added). A weenie with its own quest (PropertyString 33) runs
  QuestSuccess or QuestFailure under that name when picked up, opened or passed through
  (`OnQuest`, :2019-2042): a trigger of its own here.
* An emote set with no actions throws when it is run: `Enqueue` takes
  `ElementAt(0)` of an empty list (:1603-1604). So a set made here, or emptied here, is
  not written until it has an action; one read empty from a file is written back as it
  was (Base ACE has none).

**The outline** (`outline`): `Outline.triggers`, each a `Trigger` (its `key`, the
filters ACE matches it by; its words; its `choices`, the sets that compete, each a
`Choice` with its chance in words; `branches` for the own-quest trigger); a `Choice`'s
`steps` are its actions in run order (`Step`: words, every column, the values it reads
in words, and `branches` for a test); a `Branch` lists the sets it reaches the same way
(`choices`, chance-picked), `empty` when it reaches none. A set reached from more than
one place is shown at each and marked (`Choice.places` > 1), each place a Choice of its
own (its chance is its place's) holding the same Step objects: built once, so the
outline has one Step per action however a weenie shares its sets (followed anew at every
place, eight of Base ACE's weenies passed 20,000 steps and kept growing). A set that leads
back round to one being followed (a Goto back up) is shown marked `loop` and not
followed again, so nothing recurses forever. Sets nothing reaches are listed apart
(`Outline.apart`, each with why), each followed through its own tests.

**Edits** (each returns a new Tree; `Refused` says in words why one is not made,
`Ask` asks what to do with the sets a removal leaves): `set_value`, `add_action` (any
type, with its default values; a test with its branch sets, empty), `add_test`,
`remove_action`, `move_action`, `add_trigger`, `remove_trigger`, `add_branch_set`,
`remove_set`, `rename_branch`, `add_alternative`, `set_probability`, `set_field`. Refused
only where ACE's source says it would not run: a type ACE does nothing for, an action
needing a player in a set only a heartbeat or the moment of being made reaches, a set
made never picked (a tie, a probability of 0 or less, one above another at 1 or more),
a hand-over with no WCID, a shop line of no kind ACE runs, a trigger of a category ACE
runs only as a branch.

**Saving** (`plan`): the file's path, its whole text and the words to show; nothing is
written here. A project's weenie goes back into its own file; a Base ACE weenie into the
current project's weenie folder for its kind (`projectfolders.folder_for`), named as the
toolkit names weenies (`identity.filename_for`), under its own WCID, the WCID check run
as `projects.check_wcid(..., base=True)` and the replacement said once.
"""
import copy
import dataclasses
import os
from dataclasses import dataclass, field

from . import emotewords as W
from .weenie import sqlread
from .weenie.emoterules import chances
from .weenie.model import EmoteSet

EC = W.CATEGORIES
ET = W.TYPES
CN = W.category_name
TN = W.type_name

_TEST3 = ("TestSuccess", "TestFailure", "TestNoQuality")
_Q2 = ("QuestSuccess", "QuestFailure")
_Q3 = ("QuestSuccess", "QuestFailure", "QuestNoFellow")
BRANCHES = {
    **{t: _TEST3 for t in ("InqAttributeStat", "InqBoolStat", "InqFloatStat", "InqInt64Stat", "InqIntStat",
                           "InqRawAttributeStat", "InqRawSecondaryAttributeStat", "InqRawSkillStat",
                           "InqSecondaryAttributeStat", "InqSkillSpecialized", "InqSkillStat", "InqSkillTrained",
                           "InqStringStat")},
    **{t: ("TestSuccess", "TestFailure") for t in ("InqContractsFull", "InqOwnsItems", "InqPackSpace", "InqYesNo")},
    **{t: _Q2 for t in ("InqQuest", "InqMyQuest", "InqQuestBitsOn", "InqQuestBitsOff", "InqMyQuestBitsOn",
                        "InqMyQuestBitsOff", "InqQuestSolves", "InqMyQuestSolves", "UpdateQuest", "UpdateMyQuest")},
    "InqFellowQuest": _Q3, "UpdateFellowQuest": _Q3,
    "InqFellowNum": ("NumFellowsSuccess", "NumFellowsFailure", "TestNoFellow"),
    "InqEvent": ("EventSuccess", "EventFailure"),
    "InqNumCharacterTitles": ("NumCharacterTitlesSuccess", "NumCharacterTitlesFailure"),
    "Goto": ("GotoSet",),
}
BRANCH_CATEGORIES = frozenset(c for v in BRANCHES.values() for c in v)
ROOTS = frozenset(W.ROOT_LINES)
_LOOSE = ("HearChat", "ReceiveTalkDirect")                 # a set with no quest answers everything (:1523-1525)
_NAMED_ROOTS = ("HearChat", "ReceiveTalkDirect", "ReceiveLocalSignal")
_VENDOR_KINDS = (1, 2, 3, 4, 5)                           # Open, Close, Sell, Buy, Heartbeat (Vendor.cs:300-318, 357)
# WeenieTypes WorldObjectFactory makes a Creature or one of its kind: Creature, Admin, Vendor, Cow, Sentinel,
# GamePiece, Pet, CombatPet (Factories/WorldObjectFactory.cs:36-140; Vendor.cs:27, Cow.cs:7, GamePiece.cs:11, Pet.cs:23)
_CREATURES = frozenset((10, 11, 12, 15, 41, 61, 69, 71))
SET_COLUMNS = ("category", "probability", "weenie_Class_Id", "style", "substyle", "quest", "vendor_Type",
               "min_Health", "max_Health")
ACTION_COLUMNS = ("type", "delay", "extent", "motion", "message", "test_String", "min", "max", "min_64", "max_64",
                  "min_Dbl", "max_Dbl", "stat", "display", "amount", "amount_64", "hero_X_P_64", "percent",
                  "spell_Id", "wealth_Rating", "treasure_Class", "treasure_Type", "p_Script", "sound",
                  "destination_Type", "weenie_Class_Id", "stack_Size", "palette", "shade", "try_To_Bond",
                  "obj_Cell_Id", "origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X", "angles_Y", "angles_Z")
KEEP, DROP = "keep", "drop"

# a new action's columns besides delay 0 and extent (1; Say and LocalBroadcast 0, as stock writes most): the
# columns its case reads, blank, and those stock fills on every row of the type, as stock fills most
_ITEM_ROW = {"destination_Type": 0, "weenie_Class_Id": 0, "stack_Size": 1, "palette": 0, "shade": 0,
             "try_To_Bond": False}
_STILL = {"origin_X": 0, "origin_Y": 0, "origin_Z": 0, "angles_W": 1, "angles_X": 0, "angles_Y": 0, "angles_Z": 0}
DEFAULTS = {
    "Give": dict(_ITEM_ROW), "TakeItems": dict(_ITEM_ROW), "InqOwnsItems": dict(_ITEM_ROW),
    "AwardXP": {"amount_64": 0, "hero_X_P_64": 0}, "AwardNoShareXP": {"amount_64": 0, "hero_X_P_64": 0},
    "AwardLuminance": {"amount_64": 0}, "SpendLuminance": {"amount_64": 0},
    "AwardLevelProportionalXP": {"percent": 0.0, "min_64": 0, "max_64": 0, "display": False},
    "AwardLevelProportionalSkillXP": {"stat": 0, "percent": 0.0, "min": 0, "max": 0, "display": False},
    "AwardSkillPoints": {"stat": 0, "amount": 1}, "AwardSkillXP": {"stat": 0, "amount": 0},
    "AwardTrainingCredits": {"amount": 1}, "AddCharacterTitle": {"amount": 0}, "AddContract": {"stat": 0},
    "RemoveContract": {"stat": 0}, "UntrainSkill": {"stat": 0}, "InflictVitaePenalty": {"amount": 5},
    "IncrementIntStat": {"stat": 0, "amount": 1}, "DecrementIntStat": {"stat": 0, "amount": 1},
    "IncrementQuest": {"amount": 1}, "DecrementQuest": {"amount": 1}, "IncrementMyQuest": {"amount": 1},
    "DecrementMyQuest": {"amount": 1}, "SetQuestCompletions": {"amount": 0}, "SetMyQuestCompletions": {"amount": 0},
    "SetQuestBitsOn": {"amount": 1}, "SetQuestBitsOff": {"amount": 1}, "SetMyQuestBitsOn": {"amount": 1},
    "SetMyQuestBitsOff": {"amount": 1}, "InqQuestBitsOn": {"amount": 1}, "InqQuestBitsOff": {"amount": 1},
    "InqMyQuestBitsOn": {"amount": 1}, "InqMyQuestBitsOff": {"amount": 1}, "InqPackSpace": {"amount": 1},
    "SetBoolStat": {"stat": 0, "amount": 0}, "SetIntStat": {"stat": 0, "amount": 0},
    "SetInt64Stat": {"stat": 0, "amount_64": 0}, "SetFloatStat": {"stat": 0, "percent": 0.0},
    "CastSpell": {"spell_Id": 0}, "CastSpellInstant": {"spell_Id": 0}, "TeachSpell": {"spell_Id": 0},
    "PetCastSpellOnOwner": {"spell_Id": 0}, "CreateTreasure": {"wealth_Rating": 1, "treasure_Class": 3,
                                                               "treasure_Type": 2},
    "Motion": {"motion": 0x1300007D}, "ForceMotion": {"motion": 0x1300007D},      # Bow, the simple editor's first
    "PhysScript": {"p_Script": 0}, "Sound": {"sound": 0},
    "Move": dict(_STILL), "MoveHome": dict(_STILL), "Turn": dict(_STILL),
    "MoveToPos": {"obj_Cell_Id": 0, **_STILL}, "TeleportTarget": {"obj_Cell_Id": 0, **_STILL},
    "SetSanctuaryPosition": {"obj_Cell_Id": 0, **_STILL},
    "InqStringStat": {"stat": 0, "test_String": ""}, "InqYesNo": {"test_String": ""},
    **{t: {"stat": 0} for t in ("InqBoolStat", "InqSkillTrained", "InqSkillSpecialized")},
    **{t: {"stat": 0, "min": None, "max": None} for t in ("InqIntStat", "InqAttributeStat", "InqRawAttributeStat",
                                                          "InqSecondaryAttributeStat",
                                                          "InqRawSecondaryAttributeStat", "InqSkillStat",
                                                          "InqRawSkillStat")},
    "InqInt64Stat": {"stat": 0, "min_64": None, "max_64": None},
    "InqFloatStat": {"stat": 0, "min_Dbl": None, "max_Dbl": None},
    "InqQuestSolves": {"min": 1, "max": None}, "InqMyQuestSolves": {"min": 1, "max": None},
}
_NO_EXTENT = ("Say", "LocalBroadcast")
# the name a new test asks, before a number is added to make it its own
_NEW_KEY = {"Goto": "NewGoto", "InqEvent": "NewEventTest"}


class Refused(Exception):
    """Why an edit is not made, in words."""


class Ask(Exception):
    """An edit that needs an answer first: `question` in words, `sids` the sets it is
    about, `choices` the answers (KEEP or DROP); call again with `branches=` one of them."""

    def __init__(self, question, sids=(), choices=(KEEP, DROP)):
        super().__init__(question)
        self.question = question
        self.sids = tuple(sids)
        self.choices = tuple(choices)


def ci(text):
    """A name as GetEmoteSet compares it (OrdinalIgnoreCase): each character's simple
    upper case."""
    if text is None:
        return None
    return "".join(ch.upper() if len(ch.upper()) == 1 else ch for ch in str(text))


# ---- the state ---------------------------------------------------------------------------

@dataclass
class Tree:
    """One weenie's emotes as the editor holds them (module docstring). `weenie` the
    state (its `emotes` the sets); `sids` a stable id per set, in the same order;
    `edited` the ids of sets changed here (renumbered when their actions moved; left
    out when written empty); `path` the file read ("" for Base ACE's); `base` one of
    Base ACE's (read-only: saved into the project); `pcap` Base ACE's PCAP supplement;
    `before` the file's text as read (BOM off); `bom`; `note` why the file does not come
    back byte for byte through the toolkit's writer ("" when it does); `names` the
    `emotewords.Names` its words use; `said` what the last edit did, in words; `last` the
    id of the set the last edit made, if any."""
    weenie: object
    sids: tuple
    next_sid: int
    edited: frozenset = frozenset()
    path: str = ""
    base: bool = False
    pcap: bool = False
    before: str = ""
    bom: bool = False
    note: str = ""
    names: object = None
    said: str = ""
    last: int = None

    @property
    def wcid(self):
        return self.weenie.class_id

    @property
    def name(self):
        return self.weenie.name or ""

    @property
    def label(self):
        return f"{self.name} ({self.wcid})" if self.name else f"WCID {self.wcid}"

    @property
    def changed(self):
        return bool(self.edited)

    def index(self, sid):
        try:
            return self.sids.index(sid)
        except ValueError:
            raise Refused(f"No set {sid} here: it was taken away.") from None

    def set(self, sid):
        return self.weenie.emotes[self.index(sid)]

    def actions(self, sid):
        """A set's actions in run order (`order`, a stable sort: WeenieConverter.cs:191)."""
        return _run_order(self.set(sid).actions)


def renumber(actions):
    """Order numbers 0, 1, 2... when the list's own are not rising (an action added or
    moved), as they are otherwise - `npcparts.renumber`'s rule, but an action whose number
    changes is a new dict: the old Tree's actions are never changed."""
    orders = [a.get("order") for a in actions]
    if not any(o is None for o in orders) and all(a < b for a, b in zip(orders, orders[1:])):
        return list(actions)
    out = []
    for i, a in enumerate(actions):
        if a.get("order") != i:
            a = dict(a)
            a["order"] = i
        out.append(a)
    return out


def _run_order(actions):
    orders = [a.get("order") for a in actions]
    if all(isinstance(o, int) for o in orders) and all(a <= b for a, b in zip(orders, orders[1:])):
        return list(actions)
    return sorted(actions, key=lambda a: (a.get("order") is None, a.get("order") or 0))


def read(weenie, path="", base=False, pcap=False, before="", bom=False, note="", names=None):
    """A Tree over a parsed weenie (taken as is: never changed by the editor)."""
    return Tree(weenie=weenie, sids=tuple(range(1, len(weenie.emotes) + 1)), next_sid=len(weenie.emotes) + 1,
                path=path, base=base, pcap=pcap, before=before, bom=bom, note=note, names=names)


_LOOKUPS = None


def lookups(given=None):
    """The shipped names the writer labels with (`comments.Lookups`), read once a run."""
    global _LOOKUPS
    if given is not None:
        return given
    if _LOOKUPS is None:
        from .weenie.comments import Lookups
        _LOOKUPS = Lookups()
    return _LOOKUPS


def _writer(lk=None):
    from .weenie.sqlwrite import WeenieWriter
    return WeenieWriter(lookups(lk))


def _parse(text, path=None):
    try:
        w = sqlread.parse(text.replace("\r\n", "\n"), path or None)
    except sqlread.SqlParseError as err:
        raise Refused(f"It cannot be read as a weenie: {getattr(err, 'said', None) or err}") from err
    w.newline = sqlread.detect_newline(text)
    return w


def _note(w, raw, lk):
    """'' when the toolkit's writer gives back `raw` exactly; else the first line that differs."""
    out = _writer(lk).write(w).replace("\n", w.newline or "\n").encode("utf-8")
    if raw.startswith(b"\xef\xbb\xbf"):
        out = b"\xef\xbb\xbf" + out
    if out == raw:
        return ""
    a = raw.decode("utf-8-sig", "replace").splitlines()
    b = out.decode("utf-8-sig", "replace").splitlines()
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return f"line {i} would read {y.strip()[:80]!r}"
    return f"{len(a)} lines become {len(b)}"


def open_file(path, lk=None, names=None):
    """One of the project's weenies, from its file. Raises Refused, in words."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("utf-8-sig")
    except OSError as err:
        raise Refused(f"{path} cannot be read ({err.strerror or err}).") from err
    except UnicodeDecodeError as err:
        raise Refused(f"{path} is not UTF-8 text ({err}).") from err
    w = _parse(text, path)
    return read(w, path=path, before=text, bom=raw.startswith(b"\xef\xbb\xbf"), note=_note(w, raw, lk), names=names)


def open_base(lib, wcid, lk=None, names=None):
    """One of Base ACE's weenies from the library (its PCAP supplement too), read-only:
    saved into the project under the same WCID. Raises Refused."""
    raw, pcap = (lib.data("weenies", int(wcid)) if lib is not None else None), False
    if raw is None and lib is not None and lib.has_kind("pcap weenies"):
        raw, pcap = lib.data("pcap weenies", int(wcid)), True
    if raw is None:
        raise Refused(f"WCID {wcid} is not in Base ACE.")
    text = raw.decode("utf-8-sig")
    w = _parse(text)
    return read(w, base=True, pcap=pcap, before=text, bom=raw.startswith(b"\xef\xbb\xbf"), note=_note(w, raw, lk),
                names=names)


def changed_on_disk(tree):
    """True when the file read has changed since (a project's file only)."""
    if not tree.path:
        return False
    try:
        with open(tree.path, "rb") as fh:
            return fh.read().decode("utf-8-sig", "replace") != tree.before
    except OSError:
        return True


# ---- how ACE matches sets -----------------------------------------------------------------

def trigger_key(f):
    """The filters a trigger's sets are found by (GetEmoteSet, :1512-1553): its identity."""
    c = f.get("category")
    n = CN(c)
    if n in ("Give", "Refuse"):
        return (c, f.get("weenie_Class_Id"))
    if n == "Vendor":
        return (c, f.get("vendor_Type"))
    if n == "HeartBeat":
        return (c, f.get("style"), f.get("substyle"))
    if n == "WoundedTaunt":
        return (c, f.get("min_Health"), f.get("max_Health"))
    if n in _NAMED_ROOTS:
        return (c, ci(f.get("quest")))
    return (c,)


def _never(f):
    """Why a set of a trigger's category is never run, from its own columns ("" when it can be)."""
    n = CN(f.get("category"))
    if n in ("Give", "Refuse") and f.get("weenie_Class_Id") is None:
        return "a hand-over set with no WCID: ACE looks one up by the item's WCID (EmoteManager.cs:1530-1531)"
    if n == "Vendor" and f.get("vendor_Type") not in _VENDOR_KINDS:
        return (f"a shop line of no kind ACE runs (vendor_Type {f.get('vendor_Type')}; Vendor.cs:300-318, 357, "
                f"EmoteManager.cs:1763-1770)")
    if n == "WoundedTaunt" and (f.get("min_Health") is None or f.get("max_Health") is None):
        return "a health band with no least or most never matches (EmoteManager.cs:1540-1544)"
    if n == "Invalid":
        return "category 0 (Invalid): nothing in ACE runs it"
    return ""


def _match(sets, category, message, index=None):
    """The indexes of the sets a branch of `category` asking `message` finds (:1520-1527).
    `index` (`_index(sets)`) answers without walking every set."""
    if index is not None:
        if message is None:
            return index[1].get(category, [])
        return index[0].get((category, ci(message)), [])
    want = ci(message)
    out = []
    for i, es in enumerate(sets):
        f = es.fields
        if f.get("category") != category:
            continue
        if message is None or (f.get("quest") is not None and ci(f.get("quest")) == want):
            out.append(i)
    return out


def _index(sets):
    """({(category, ci(quest)): [index]}, {category: [index]}) for `_match`."""
    by, cat = {}, {}
    for i, es in enumerate(sets):
        f = es.fields
        c = f.get("category")
        cat.setdefault(c, []).append(i)
        if f.get("quest") is not None:
            by.setdefault((c, ci(f.get("quest"))), []).append(i)
    return by, cat


def _branches_of(a):
    return BRANCHES.get(TN(a.get("type")), ())


def _own_quest(w):
    for r in w.rows("weenie_properties_string"):
        if r.get("type") == W.QUEST_STRING:
            return r.get("value")
    return None


@dataclass
class _Graph:
    """What reaches what: `roots` {trigger key: [index]} in file order; `never` {index:
    reason} for trigger sets ACE never runs; `own` (quest, {category: [index]}) for the
    weenie's own quest; `edges` [(parent index, action position, category, child index)];
    `places` {index: number of places that reach it}; `reached` the indexes reached;
    `targeted` the reached indexes some trigger with a target reaches."""
    roots: dict
    never: dict
    own: tuple
    edges: list
    places: dict
    reached: set
    targeted: set
    index: tuple = None


def _graph(w):
    sets = w.emotes
    roots, never = {}, {}
    for i, es in enumerate(sets):
        n = CN(es.fields.get("category"))
        why = _never(es.fields)
        if why:
            never[i] = why
        elif n in ROOTS:
            roots.setdefault(trigger_key(es.fields), []).append(i)
    q = _own_quest(w)
    own = (q, {c: _match(sets, EC[c], q) for c in _Q2}) if q is not None else (None, {})
    places = {}
    reached, targeted = set(), set()
    todo = []
    for key, idx in roots.items():
        tgt = CN(key[0]) not in W.TARGETLESS
        for i in idx:
            places[i] = places.get(i, 0) + 1
            todo.append((i, tgt))
    for c, idx in own[1].items():
        for i in idx:
            places[i] = places.get(i, 0) + 1
            todo.append((i, True))
    edges = []
    seen = set()
    ix = _index(sets)
    for i, es in enumerate(sets):
        for k, a in enumerate(_run_order(es.actions)):
            for c in _branches_of(a):
                for j in _match(sets, EC[c], a.get("message"), ix):
                    edges.append((i, k, c, j))
    out_of = {}
    for i, k, c, j in edges:
        out_of.setdefault(i, []).append(j)
    while todo:
        i, tgt = todo.pop()
        if (i, tgt) in seen or (tgt is False and (i, True) in seen):
            continue
        seen.add((i, tgt))
        if i not in reached:
            reached.add(i)
        if tgt:
            targeted.add(i)
        for j in out_of.get(i, ()):
            todo.append((j, tgt))
    for i, k, c, j in edges:
        if i in reached:
            places[j] = places.get(j, 0) + 1
    return _Graph(roots, never, own, edges, places, reached, targeted, ix)


def _joins(roots, key):
    """The sets of other keys that are in a trigger's roll too: for HearChat and
    ReceiveTalkDirect the ones with no quest (:1523-1525); for a heartbeat in a stance
    or motion, the ones with none there (:1532-1538)."""
    n = CN(key[0])
    out = []
    if n in _LOOSE and key[1] is not None:
        out += roots.get((key[0], None), [])
    if n == "HeartBeat" and (key[1] is not None or key[2] is not None):
        for k, idx in roots.items():
            if k != key and k[0] == key[0] and k[1] in (None, key[1]) and k[2] in (None, key[2]):
                out += idx
    return out


def _pool_chances(sets, idx, extra=()):
    """({index: Chance}, nothing) for sets `idx` rolled together (with `extra`, the
    catch-alls that join the roll)."""
    group = [(i, sets[i]) for i in sorted(set(idx) | set(extra))]
    return chances(group)


# ---- the outline -------------------------------------------------------------------------

@dataclass
class Branch:
    """One branch of a test: `category` (its number) and `name`; `key` the name it asks
    (the test's message, matched whole); `words`; `choices` the sets it finds; `nothing`
    the chance none runs; `empty` True when it finds no set."""
    category: int
    name: str
    key: object
    words: str
    choices: list = field(default_factory=list)
    nothing: float = 0.0
    nothing_words: str = ""

    @property
    def empty(self):
        return not self.choices


@dataclass
class Step:
    """One action: `sid` its set's id and `index` its place in run order; `type` and
    `name` (ACE's); `words`; `values` [(column, value, words)] - Delay and what its case
    reads; `row` every column (a copy); `branches` for a test; `idle` why it does nothing
    here ("" when it does something)."""
    sid: int
    index: int
    type: int
    name: str
    words: str
    values: list
    row: dict
    branches: list = field(default_factory=list)
    idle: str = ""


@dataclass
class Choice:
    """A set where it is reached: `sid`, `index` (its place in the weenie's sets);
    `fields` its own columns (a copy); `probability` as written, `chance` what it really
    gets, `dead` never picked (`reason`), `words`; `steps` (the same Step objects at
    every place the set is reached from); `places` how many places reach it (shared when
    more than one); `loop` it leads back round to a set being followed (a Goto back up):
    its steps are not followed again here."""
    sid: int
    index: int
    fields: dict
    probability: object
    chance: float
    dead: bool
    reason: str
    words: str
    steps: list = field(default_factory=list)
    places: int = 0
    loop: bool = False

    @property
    def shared(self):
        return self.places > 1


@dataclass
class Trigger:
    """What starts a chain: `key` (trigger_key, or ("quest", name) for the weenie's own
    quest); `category`, `name`, `words`, `where` (ACE's lines that run it); `choices` the
    sets that compete; `nothing`; `branches` (the own quest's two); `targetless` True when
    it runs for no one; `note`."""
    key: tuple
    category: int
    name: str
    words: str
    where: str
    choices: list = field(default_factory=list)
    nothing: float = 0.0
    nothing_words: str = ""
    branches: list = field(default_factory=list)
    targetless: bool = False
    note: str = ""


@dataclass
class Apart:
    """A set nothing reaches: its `choice` (followed through its own tests) and `reason`."""
    choice: Choice
    reason: str


@dataclass
class Outline:
    triggers: list = field(default_factory=list)
    apart: list = field(default_factory=list)
    sets: int = 0
    actions: int = 0
    steps: int = 0
    shared: dict = field(default_factory=dict)       # {sid: places} for every set reached from more than one


def _clean(d):
    return {k: v for k, v in d.items() if not str(k).startswith("_")}


class _Builder:
    def __init__(self, tree, names):
        self.t = tree
        self.w = tree.weenie
        self.sets = self.w.emotes
        self.n = names or W.NO_NAMES
        self.g = _graph(self.w)
        self.steps = 0
        self.memo, self.building = {}, set()
        self.creature = self.w.type in _CREATURES

    def choice(self, i, cs, alone):
        es = self.sets[i]
        c = cs.get(i)
        p = es.fields.get("probability")
        dead, reason = (c.dead, _reason_words(c.reason)) if c is not None else (False, "")
        chance = c.effective if c is not None else 0.0
        ch = Choice(sid=self.t.sids[i], index=i, fields=_clean(es.fields), probability=p, chance=chance, dead=dead,
                    reason=reason, words=W.chance_words(chance, p, dead, reason, alone),
                    places=self.g.places.get(i, 0))
        if i in self.building:
            ch.loop = True                       # leads back round to a set being followed: not followed again
            return ch
        steps = self.memo.get(i)
        if steps is None:
            self.building.add(i)
            steps = [self.step(i, k, a, es.fields) for k, a in enumerate(_run_order(es.actions))]
            self.building.discard(i)
            self.memo[i] = steps
        ch.steps = steps
        return ch

    def step(self, i, k, a, fields):
        self.steps += 1
        t = TN(a.get("type"))
        st = Step(sid=self.t.sids[i], index=k, type=a.get("type"), name=t,
                  words=W.action_words(a, self.n, fields), values=W.values(a, self.n), row=_clean(a),
                  idle=self.idle(i, t))
        for c in BRANCHES.get(t, ()):
            st.branches.append(self.branch(a, c))
        return st

    def idle(self, i, t):
        if t in W.NOOP:
            return f"ACE does nothing for {t} (EmoteManager.cs:{W.LINES.get(t, '?')})."
        need = W.NEEDS.get(t)
        if need and i in self.g.reached and i not in self.g.targeted:
            return (f"Does nothing here: it needs {W.NEED_WORDS[need]}, and only a heartbeat or the moment it is "
                    f"made reaches this set, which run for no one (EmoteManager.cs:1913, 1935).")
        if t in W.SELF_CREATURE and not self.creature:
            wt = W.enum_get_name("WeenieType", self.w.type) or self.w.type
            return (f"Only a creature does this, and this weenie is a {wt} "
                    f"(EmoteManager.cs:{W.LINES.get(t, '?')}).")
        return ""

    def branch(self, a, c):
        idx = _match(self.sets, EC[c], a.get("message"), self.g.index)
        b = Branch(category=EC[c], name=c, key=a.get("message"), words=W.branch_words(a, EC[c], self.n))
        if idx:
            cs, nothing = _pool_chances(self.sets, idx)
            b.choices = [self.choice(j, cs, len(idx) == 1) for j in idx]
            b.nothing, b.nothing_words = nothing, W.nothing_words(nothing)
        return b

    def trigger(self, key, idx):
        f = self.sets[idx[0]].fields
        n = CN(key[0])
        extra = _joins(self.g.roots, key)
        cs, nothing = _pool_chances(self.sets, idx, extra)
        tr = Trigger(key=key, category=key[0], name=n, words=W.trigger_words(f, self.n), where=W.ROOT_LINES.get(n, ""),
                     targetless=n in W.TARGETLESS, nothing=nothing, nothing_words=W.nothing_words(nothing))
        alone = len(idx) == 1 and not extra
        tr.choices = [self.choice(i, cs, alone) for i in idx]
        if extra and n in _LOOSE:
            tr.note = (f"A {n} set that answers anything is in this roll too ({len(extra)}), "
                       f"so it is picked between with these (EmoteManager.cs:1523-1525).")
        elif extra:
            tr.note = (f"A heartbeat set with no stance or motion runs in every one, so {len(extra)} more "
                       f"{'are' if len(extra) != 1 else 'is'} in this roll (EmoteManager.cs:1532-1538).")
        if tr.targetless:
            tr.note = (tr.note + " " if tr.note else "") + "It runs for no one: there is no player to speak to " \
                                                           "or reward."
        return tr

    def own(self):
        q, by = self.g.own
        if q is None or not any(by.values()):
            return None
        tr = Trigger(key=("quest", ci(q)), category=EC["QuestSuccess"], name="Quest",
                     words=f"When its own quest {W.quoted(q)} is met (picked up, opened or passed through)",
                     where="EmoteManager.cs:2019-2042, Player_Inventory.cs:1094-1095, Chest.cs:147-160, Portal.cs:260-264")
        for c in _Q2:
            idx = by[c]
            b = Branch(category=EC[c], name=c, key=q, words=("If it is marked done now" if c == "QuestSuccess"
                                                            else "If it is not ready to be done again"))
            if idx:
                cs, nothing = _pool_chances(self.sets, idx)
                b.choices = [self.choice(j, cs, len(idx) == 1) for j in idx]
                b.nothing, b.nothing_words = nothing, W.nothing_words(nothing)
            tr.branches.append(b)
        return tr

    def build(self):
        out = Outline(sets=len(self.sets), actions=sum(len(es.actions) for es in self.sets))
        for key, idx in self.g.roots.items():
            out.triggers.append(self.trigger(key, idx))
        own = self.own()
        if own is not None:
            out.triggers.append(own)
        # what nothing reaches, followed from the sets no other unreached set leads to
        apart = [i for i in range(len(self.sets)) if i not in self.g.reached]
        if apart:
            inner = {j for i, k, c, j in self.g.edges if i in apart and i != j}
            tops = [i for i in apart if i not in inner]
            covered = set()
            kids = {}
            for p, k, c, j in self.g.edges:
                kids.setdefault(p, []).append(j)

            def cover(i):
                stack = [i]
                while stack:
                    x = stack.pop()
                    if x not in covered:
                        covered.add(x)
                        stack += kids.get(x, [])
            for i in tops:
                cover(i)
            for i in apart:                               # a loop among them alone: its first set in the file
                if i not in covered:
                    tops.append(i)
                    cover(i)
            for i in tops:
                cs, _n = _pool_chances(self.sets, [i])
                out.apart.append(Apart(self.choice(i, cs, True), self.why_apart(i)))
        out.steps = self.steps
        out.shared = {self.t.sids[i]: n for i, n in self.g.places.items() if n > 1}
        return out

    def why_apart(self, i):
        f = self.sets[i].fields
        if i in self.g.never:
            return "Never run: " + self.g.never[i] + "."
        n = CN(f.get("category"))
        q = f.get("quest")
        if not hasattr(self, "_asked"):
            self._asked = [(a, c) for es in self.sets for a in es.actions for c in _branches_of(a)]
        asked = self._asked
        if n in BRANCH_CATEGORIES:
            near = [a for a, c in asked if c == n and a.get("message") is not None
                    and ci(str(a.get("message")).split("@", 1)[0]) == ci(str(q or "").split("@", 1)[0])]
            if near:
                return (f"Never reached: a test asks for {W.quoted(near[0].get('message'))}, and this {n} set is "
                        f"{W.quoted(q)} - ACE matches the whole name, \"@\" part included (EmoteManager.cs:1527).")
            other = [a for a, c in asked if a.get("message") is not None and ci(a.get("message")) == ci(q)]
            if other:
                t = TN(other[0].get("type"))
                return (f"Never reached: {t} asks for {W.quoted(q)}, but it runs "
                        f"{' or '.join(BRANCHES.get(t, ()))}, not {n}.")
            return f"Never reached: no test asks for {W.quoted(q)} as {n}."
        return "Never reached: nothing runs it."


def outline(tree, names=None):
    """The tree of `tree`'s emotes, in words (module docstring); `names` the Tree's own
    when not given."""
    return _Builder(tree, names if names is not None else tree.names).build()


def _reason_words(reason):
    if reason == "probability 0 never beats the roll":
        return "a probability of 0 or less never beats the roll (EmoteManager.cs:1546-1551)"
    if reason == "an earlier set has the same probability":
        return ("an earlier set in the same roll has the same probability (or both are 1 or more), and the first "
                "is always taken (EmoteManager.cs:1546-1551)")
    return reason


# ---- editing ------------------------------------------------------------------------------

def _new_tree(tree, sets, sids, edited=(), said="", last=None, next_sid=None):
    w = copy.copy(tree.weenie)
    w.emotes = list(sets)
    return dataclasses.replace(tree, weenie=w, sids=tuple(sids), edited=frozenset(tree.edited) | set(edited),
                               said=said, last=last, next_sid=next_sid or tree.next_sid)


def _with_set(tree, sid, es, said):
    i = tree.index(sid)
    sets = list(tree.weenie.emotes)
    sets[i] = es
    return _new_tree(tree, sets, tree.sids, (sid,), said)


def _copy_set(es):
    return EmoteSet(fields=dict(es.fields), actions=list(es.actions))


def _unlabel(row, column):
    labels = row.get("_labels")
    if labels and column in labels:
        row["_labels"] = {k: v for k, v in labels.items() if k != column}
        if not row["_labels"]:
            del row["_labels"]


def _check_room(tree, sid, t, moving_from=None):
    """Refused: a type ACE does nothing for, or one needing a player in a set no trigger
    with one reaches (module docstring)."""
    if t in W.NOOP:
        raise Refused(f"{t} does nothing in ACE: its code is empty (EmoteManager.cs:{W.LINES.get(t, '?')}).")
    need = W.NEEDS.get(t)
    if not need:
        return
    g = _graph(tree.weenie)
    i = tree.index(sid)
    if i in g.reached and i not in g.targeted:
        raise Refused(f"{t} needs {W.NEED_WORDS[need]} (EmoteManager.cs:{W.LINES.get(t, '?')}), and this set is "
                      f"reached only by a heartbeat or the moment it is made, which run for no one "
                      f"(EmoteManager.cs:1913, 1935): it would do nothing here.")


def _type_value(t):
    if isinstance(t, str):
        if t not in ET:
            raise Refused(f"There is no emote type {t!r} in ACE.")
        return ET[t]
    if int(t) not in W.TYPE_NAME:
        raise Refused(f"There is no emote type {t} in ACE.")
    return int(t)


def new_action(t, values=None):
    """A new action of type `t` (a name or a number) with its default values (`DEFAULTS`):
    every column, order None (numbered when written)."""
    tv = _type_value(t)
    name = TN(tv)
    a = {"order": None, **{c: None for c in ACTION_COLUMNS}}
    a.update(type=tv, delay=0, extent=0 if name in _NO_EXTENT else 1)
    for c in W.READS.get(name, ()):
        if c == "message":
            a["message"] = ""
    a.update(copy.deepcopy(DEFAULTS.get(name, {})))
    for c, v in (values or {}).items():
        if c not in ACTION_COLUMNS:
            raise Refused(f"An action has no column {c!r}.")
        a[c] = v
    return a


def _unique_key(tree, t, start=None):
    cats = BRANCHES.get(t, ())
    used = {ci(es.fields.get("quest")) for es in tree.weenie.emotes if CN(es.fields.get("category")) in cats}
    used |= {ci(a.get("message")) for es in tree.weenie.emotes for a in es.actions
             if set(_branches_of(a)) & set(cats)}
    base = start or _NEW_KEY.get(t) or ("NewQuest" if "Quest" in t else "NewTest")
    name, n = base, 1
    while ci(name) in used:
        n += 1
        name = f"{base}{n}"
    return name


def _empty_set(tree, category, **cols):
    f = {"object_Id": tree.weenie.class_id, "category": category, "probability": 1, "weenie_Class_Id": None,
         "style": None, "substyle": None, "quest": None, "vendor_Type": None, "min_Health": None, "max_Health": None}
    f.update(cols)
    return EmoteSet(fields=f, actions=[])


def set_value(tree, sid, index, column, value):
    """Change one column of the action at `index` (run order) of set `sid`."""
    if column not in ACTION_COLUMNS:
        raise Refused(f"An action has no column {column!r} that can be changed here.")
    es = _copy_set(tree.set(sid))
    acts = _run_order(es.actions)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = dict(acts[index])
    if column == "type":
        t = TN(_type_value(value))
        _check_room(tree, sid, t)
        value = ET[t]
    if a.get(column) == value and type(a.get(column)) is type(value):
        return dataclasses.replace(tree, said="Nothing changed.", last=None)
    old_words = W.action_words(a, tree.names)
    a[column] = value
    _unlabel(a, column)
    acts[index] = a
    es.actions = acts
    said = f"{W.column_words(column, TN(a.get('type')))}: now {W.value_words(column, value, a, tree.names)} ({old_words})."
    return _with_set(tree, sid, es, said)


def set_shown(tree, sid, index, column, value):
    """Change the value of shown `column` (`emotewords.shown`) of the action at `index`: a
    column ACE reads as a pair with another (`emotewords.FOLDS`) is written where ACE reads
    it (`emotewords.fold_write`), in one step; any other, as `set_value`."""
    acts = _run_order(tree.set(sid).actions)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = acts[index]
    writes = W.fold_write(a, column, value)
    if list(writes) == [column]:
        return set_value(tree, sid, index, column, value)
    if all(a.get(c) == v and type(a.get(c)) is type(v) for c, v in writes.items()):
        return dataclasses.replace(tree, said="Nothing changed.", last=None)
    es = _copy_set(tree.set(sid))
    acts = _run_order(es.actions)
    old_words = W.action_words(a, tree.names)
    a = dict(acts[index])
    for c, v in writes.items():
        a[c] = v
        _unlabel(a, c)
    acts[index] = a
    es.actions = acts
    shown_v = W.folded(a, column)
    said = (f"{W.column_words(column, TN(a.get('type')))}: now {W.value_words(column, shown_v, a, tree.names)} "
            f"({old_words}).")
    return _with_set(tree, sid, es, said)


def add_action(tree, sid, at=None, t="Tell", values=None, branches=True):
    """A new action of type `t` with its default values at `at` (run order; None: last).
    A test gets its branch sets too (`add_test`), unless `branches` is False."""
    tv = _type_value(t)
    name = TN(tv)
    _check_room(tree, sid, name)
    if name in BRANCHES and branches:
        return add_test(tree, sid, at, name, values)
    es = _copy_set(tree.set(sid))
    acts = _run_order(es.actions)
    at = len(acts) if at is None else max(0, min(int(at), len(acts)))
    a = new_action(tv, values)
    acts.insert(at, a)
    es.actions = renumber(acts)
    return _with_set(tree, sid, es, f"Added: {W.action_words(a, tree.names)}.")


def add_test(tree, sid, at=None, t="InqQuest", values=None):
    """A new test with its branch sets, empty (its first two: success and failure; a
    Goto its one GotoSet); its name a new one unless `values` gives a message."""
    name = TN(_type_value(t))
    if name not in BRANCHES:
        raise Refused(f"{name} is not a test: it has no branches.")
    _check_room(tree, sid, name)
    vals = dict(values or {})
    if not vals.get("message"):
        vals["message"] = _unique_key(tree, name)
    es = _copy_set(tree.set(sid))
    acts = _run_order(es.actions)
    at = len(acts) if at is None else max(0, min(int(at), len(acts)))
    a = new_action(ET[name], vals)
    acts.insert(at, a)
    es.actions = renumber(acts)
    i = tree.index(sid)
    sets = list(tree.weenie.emotes)
    sets[i] = es
    sids = list(tree.sids)
    nxt = tree.next_sid
    made = []
    for c in BRANCHES[name][:2]:
        if _match(sets, EC[c], vals["message"]):
            continue
        sets.append(_empty_set(tree, EC[c], quest=vals["message"]))
        sids.append(nxt)
        made.append(nxt)
        nxt += 1
    said = f"Added: {W.action_words(a, tree.names)}" + (f", with {len(made)} empty branch set{'s' if len(made) != 1 else ''}"
                                            f" (not written until each has an action)." if made else ".")
    return _new_tree(tree, sets, sids, [sid] + made, said, made[0] if made else None, nxt)


def add_branch_set(tree, sid, index, category):
    """An empty set for one branch of the test at `index` of set `sid` (a branch that
    finds none: its third, say, TestNoQuality)."""
    acts = tree.actions(sid)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = acts[index]
    c = CN(category) if not isinstance(category, str) else category
    if c not in _branches_of(a):
        raise Refused(f"{TN(a.get('type'))} never runs {c} (its branches: {', '.join(_branches_of(a)) or 'none'}).")
    if a.get("message") is None:
        raise Refused(f"This {TN(a.get('type'))} asks no name, so every {c} set is its branch: give it a name first.")
    sets = list(tree.weenie.emotes)
    if _match(sets, EC[c], a.get("message")):
        raise Refused(f"There is a {c} set for {W.quoted(a.get('message'))} already: add an alternative to it "
                      f"instead.")
    sets.append(_empty_set(tree, EC[c], quest=a.get("message")))
    nxt = tree.next_sid
    return _new_tree(tree, sets, list(tree.sids) + [nxt], [nxt],
                     f"A {c} set for {W.quoted(a.get('message'))}, empty (not written until it has an action).",
                     nxt, nxt + 1)


def _lost(tree, gone_sets=(), gone_edges=()):
    """The sets reached only through what is being taken away: the sets `gone_sets`
    (indexes) and the actions `gone_edges` ((set index, action position)) lead to, whose
    every way in is from among them."""
    g = _graph(tree.weenie)
    gone = set(gone_sets)
    start = {j for i, k, c, j in g.edges if i in gone or (i, k) in set(gone_edges)}
    lost = set(start) - gone
    # a set any trigger runs directly is never lost, nor one the own quest runs
    direct = {i for idx in g.roots.values() for i in idx} | {i for idx in g.own[1].values() for i in idx}
    lost -= direct
    grow = True
    while grow:
        grow = False
        for i, k, c, j in g.edges:
            if i in lost and j not in lost and j not in gone and j not in direct:
                lost.add(j)
                grow = True
    changed = True
    while changed:
        changed = False
        for i, k, c, j in g.edges:
            if j in lost and i not in lost and i not in gone and (i, k) not in set(gone_edges):
                lost.discard(j)
                changed = True
    return sorted(lost)


def _ask_or(tree, lost, branches, what):
    if not lost:
        return []
    if branches is None:
        n = len(lost)
        raise Ask(f"{what} leads to {n} set{'s' if n != 1 else ''} nothing else reaches. Keep "
                  f"{'them' if n != 1 else 'it'} (listed as never reached) or take "
                  f"{'them' if n != 1 else 'it'} away too?", [tree.sids[i] for i in lost])
    if branches not in (KEEP, DROP):
        raise Refused(f"Keep or drop, not {branches!r}.")
    return lost if branches == DROP else []


def _without(tree, sets_idx, base_sets=None, base_sids=None):
    sets = list(base_sets if base_sets is not None else tree.weenie.emotes)
    sids = list(base_sids if base_sids is not None else tree.sids)
    for i in sorted(set(sets_idx), reverse=True):
        del sets[i]
        del sids[i]
    return sets, sids


def remove_action(tree, sid, index, branches=None):
    """Take away the action at `index` of set `sid`. A test whose branch sets nothing
    else reaches asks (`Ask`) unless `branches` is KEEP or DROP."""
    acts = tree.actions(sid)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = acts[index]
    i = tree.index(sid)
    lost = _lost(tree, gone_edges=[(i, index)]) if _branches_of(a) else []
    drop = _ask_or(tree, lost, branches, f"{W.action_words(a, tree.names)}")
    es = _copy_set(tree.set(sid))
    es.actions = renumber([x for k, x in enumerate(acts) if k != index])
    sets = list(tree.weenie.emotes)
    sets[i] = es
    sets, sids = _without(tree, drop, sets, tree.sids)
    said = f"Taken away: {W.action_words(a, tree.names)}." + (f" {len(drop)} set(s) only it led to taken away too."
                                                   if drop else "")
    return _new_tree(tree, sets, sids, [sid], said)


def move_action(tree, sid, index, to_sid, to_index=None):
    """Move the action at `index` of set `sid` to `to_index` of set `to_sid` (the same
    set or another; None: last)."""
    acts = tree.actions(sid)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = acts[index]
    if to_sid != sid:
        _check_room(tree, to_sid, TN(a.get("type")))
    sets = list(tree.weenie.emotes)
    i = tree.index(sid)
    src = _copy_set(sets[i])
    rest = [x for k, x in enumerate(acts) if k != index]
    if to_sid == sid:
        to_index = len(rest) if to_index is None else max(0, min(int(to_index), len(rest)))
        moved = dict(a)
        moved["order"] = None
        rest.insert(to_index, moved)
        src.actions = renumber(rest)
        sets[i] = src
        return _new_tree(tree, sets, tree.sids, [sid], f"Moved to place {to_index + 1}: {W.action_words(a, tree.names)}.")
    j = tree.index(to_sid)
    dst = _copy_set(sets[j])
    dacts = _run_order(dst.actions)
    to_index = len(dacts) if to_index is None else max(0, min(int(to_index), len(dacts)))
    moved = dict(a)
    moved["order"] = None
    dacts.insert(to_index, moved)
    src.actions = renumber(rest)
    dst.actions = renumber(dacts)
    sets[i], sets[j] = src, dst
    return _new_tree(tree, sets, tree.sids, [sid, to_sid], f"Moved to another set: {W.action_words(a, tree.names)}.")


def _dead(w):
    """The indexes of sets never picked in any roll they are in (a tie, 0 or less)."""
    sets = w.emotes
    roots, branches = {}, {}
    for i, es in enumerate(sets):
        f = es.fields
        if CN(f.get("category")) in ROOTS:
            roots.setdefault(trigger_key(f), []).append(i)
        else:
            branches.setdefault((f.get("category"), ci(f.get("quest"))), []).append(i)
    dead, alive = set(), set()
    pools = [(idx, _joins(roots, key)) for key, idx in roots.items()] + [(idx, ()) for idx in branches.values()]
    for idx, extra in pools:
        cs, _n = _pool_chances(sets, idx, extra)
        for i in idx:
            (dead if cs[i].dead else alive).add(i)
        for i in extra:
            (dead if cs[i].dead else alive).add(i)
    return dead - alive                                   # dead in one roll, picked in another: not dead


def _no_new_dead(before, after_tree, said_of):
    """Refused when the edit leaves a set never picked that was picked before (or the
    set it made or changed), saying why from its roll."""
    was = {before.sids[i] for i in _dead(before.weenie)}
    for i in sorted(_dead(after_tree.weenie)):
        sid = after_tree.sids[i]
        if sid in was:
            continue
        es = after_tree.weenie.emotes[i]
        who = "this set" if sid == after_tree.last else f"a {CN(es.fields.get('category'))} set beside it"
        p = _p(es.fields.get("probability"))
        why = ("a probability of 0 or less never beats the roll" if p <= 0 else
               "another set of its roll is at the same probability, or both are 1 or more, and the roll always takes "
               "the first of those")
        raise Refused(f"{said_of}: {who} would never be picked - {why} (EmoteManager.cs:1546-1551).")
    return after_tree


def set_field(tree, sid, column, value):
    """Change one of a set's own columns (category, probability, WCID, stance, motion,
    quest, shop line, health band)."""
    if column not in SET_COLUMNS:
        raise Refused(f"A set has no column {column!r}.")
    es = _copy_set(tree.set(sid))
    if es.fields.get(column) == value and type(es.fields.get(column)) is type(value):
        return dataclasses.replace(tree, said="Nothing changed.", last=None)
    if column == "category":
        n = CN(value)
        if n == "Invalid" or value not in W.CATEGORY_NAME:
            raise Refused(f"There is no emote category {value!r} ACE runs.")
    if column == "probability":
        try:
            value = float(value) if not isinstance(value, int) or isinstance(value, bool) else value
        except (TypeError, ValueError):
            raise Refused(f"A probability is a number, not {value!r}.") from None
    es.fields[column] = value
    _unlabel(es.fields, column)
    why = _never(es.fields)
    if why and not _never(tree.set(sid).fields):
        raise Refused("Then it would never run: " + why + ".")
    new = _with_set(tree, sid, es, f"The set's {column}: now {W._num(value) if column != 'quest' else W.quoted(value)}.")
    new = dataclasses.replace(new, last=sid)
    return _no_new_dead(tree, new, f"Not changed")


def set_probability(tree, sid, probability):
    """Change how likely a set is picked among the sets of its roll."""
    return set_field(tree, sid, "probability", probability)


def add_trigger(tree, category, wcid=None, quest=None, vendor_type=None, style=None, substyle=None,
                min_health=None, max_health=None):
    """A new trigger: one set of a category ACE runs on an event (`ROOTS`), empty until
    an action is added."""
    c = EC[category] if isinstance(category, str) else int(category)
    n = CN(c)
    if n not in ROOTS:
        if n in BRANCH_CATEGORIES:
            raise Refused(f"ACE runs {n} only as a branch of a test: add the test, and its branch sets come with "
                          f"it.")
        raise Refused(f"ACE runs no {n} set on its own.")
    es = _empty_set(tree, c, weenie_Class_Id=wcid, quest=quest, vendor_Type=vendor_type, style=style,
                    substyle=substyle, min_Health=min_health, max_Health=max_health)
    why = _never(es.fields)
    if why:
        raise Refused("It would never run: " + why + ".")
    key = trigger_key(es.fields)
    if any(trigger_key(x.fields) == key for x in tree.weenie.emotes if CN(x.fields.get("category")) in ROOTS):
        raise Refused(f"{W.trigger_words(es.fields, tree.names)} is there already: add an alternative to it, or actions to it.")
    nxt = tree.next_sid
    return _new_tree(tree, list(tree.weenie.emotes) + [es], list(tree.sids) + [nxt], [nxt],
                     f"New trigger: {W.trigger_words(es.fields, tree.names)} (written once it has an action).", nxt, nxt + 1)


def remove_trigger(tree, key, branches=None):
    """Take away a trigger (every set of it). Sets only it leads to: `Ask`, unless
    `branches` is KEEP or DROP."""
    key = tuple(key)
    if key and key[0] == "quest":
        raise Refused("This trigger is the weenie's own quest, its Quest string (PropertyString 33): take that off in "
                      "the Weenie panel, or take its sets away one by one here.")
    g = _graph(tree.weenie)
    idx = g.roots.get(key)
    if not idx:
        raise Refused("There is no such trigger here.")
    lost = _lost(tree, gone_sets=idx)
    drop = _ask_or(tree, lost, branches, W.trigger_words(tree.weenie.emotes[idx[0]].fields, tree.names))
    sets, sids = _without(tree, list(idx) + drop)
    said = f"Taken away: {W.trigger_words(tree.weenie.emotes[idx[0]].fields, tree.names)}" + \
           (f", and {len(drop)} set(s) only it led to." if drop else ".")
    return _new_tree(tree, sets, sids, (), said)


def remove_set(tree, sid, branches=None):
    """Take away one set (an alternative, a branch's set, a set never reached). Sets
    only it leads to: `Ask`, unless `branches` is KEEP or DROP."""
    i = tree.index(sid)
    lost = _lost(tree, gone_sets=[i])
    es = tree.weenie.emotes[i]
    drop = _ask_or(tree, lost, branches, f"This {CN(es.fields.get('category'))} set")
    sets, sids = _without(tree, [i] + drop)
    return _new_tree(tree, sets, sids, (), f"Taken away: a {CN(es.fields.get('category'))} set" +
                     (f", and {len(drop)} set(s) only it led to." if drop else "."))


def add_alternative(tree, sid):
    """A new set beside `sid`, picked by chance between them: its probability halfway
    between `sid`'s and the next lower in the roll, so it takes half of `sid`'s chance
    and no other set's changes. Empty until an action is added."""
    i = tree.index(sid)
    es = tree.weenie.emotes[i]
    f = es.fields
    n = CN(f.get("category"))
    if n in ROOTS:
        pool = [j for j, x in enumerate(tree.weenie.emotes) if CN(x.fields.get("category")) in ROOTS
                and trigger_key(x.fields) == trigger_key(f)]
    else:
        pool = [j for j, x in enumerate(tree.weenie.emotes) if x.fields.get("category") == f.get("category")
                and ci(x.fields.get("quest")) == ci(f.get("quest"))]
    p = _p(f.get("probability"))
    if p <= 0:
        raise Refused("This set is never picked (its probability is 0 or less): change its probability first.")
    lower = max([min(1.0, _p(tree.weenie.emotes[j].fields.get("probability"))) for j in pool
                 if _p(tree.weenie.emotes[j].fields.get("probability")) < p] + [0.0])
    new_p = round((lower + min(p, 1.0)) / 2, 6)
    if not lower < new_p < min(p, 1.0):
        raise Refused("There is no room for another chance beside this one.")
    cols = {c: f.get(c) for c in SET_COLUMNS if c not in ("category", "probability")}
    new = _empty_set(tree, f.get("category"), **cols)
    new.fields["probability"] = new_p
    sets = list(tree.weenie.emotes)
    at = max(pool) + 1
    sets.insert(at, new)
    sids = list(tree.sids)
    nxt = tree.next_sid
    sids.insert(at, nxt)
    gain = new_p - lower
    out = _new_tree(tree, sets, sids, [nxt],
                    f"A new alternative, picked {gain * 100:g}% of the time (probability {new_p:g}); the one beside "
                    f"it keeps {(min(p, 1.0) - new_p) * 100:g}% (empty until it has an action).", nxt, nxt + 1)
    return _no_new_dead(tree, out, "Not added")


def _p(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def rename_branch(tree, sid, index, key):
    """The name test `index` of set `sid` asks, changed with the sets it finds - and every
    other test asking the same name of the same branches, so nothing is left behind."""
    acts = tree.actions(sid)
    if not 0 <= index < len(acts):
        raise Refused(f"The set has no action {index + 1}.")
    a = acts[index]
    cats = set(_branches_of(a))
    if not cats:
        raise Refused(f"{TN(a.get('type'))} is not a test: it asks no branch.")
    old = a.get("message")
    if not key:
        raise Refused("A branch needs a name: a test that asks none finds every set of its branches.")
    if old is None:
        raise Refused("This test asks no name: give it one with its Text or name column first.")
    if ci(key) == ci(old) and key == old:
        return dataclasses.replace(tree, said="Nothing changed.", last=None)
    q = _own_quest(tree.weenie)
    if q is not None and ci(q) == ci(old) and cats & set(_Q2):
        raise Refused(f"{W.quoted(old)} is this weenie's own quest (PropertyString 33) too, which runs these sets "
                      f"when it is picked up, opened or passed through: change that in the Weenie panel first.")
    if ci(key) != ci(old):
        clash = [es for es in tree.weenie.emotes if CN(es.fields.get("category")) in cats
                 and ci(es.fields.get("quest")) == ci(key)]
        if clash:
            raise Refused(f"There are {CN(clash[0].fields.get('category'))} sets for {W.quoted(key)} already: "
                          f"renamed, the two would be one roll. Pick another name.")
    sets = list(tree.weenie.emotes)
    edited, tests, renamed = set(), 0, 0
    for i, es in enumerate(sets):
        hit = es
        if CN(es.fields.get("category")) in cats and ci(es.fields.get("quest")) == ci(old):
            hit = _copy_set(es)
            hit.fields["quest"] = key
            _unlabel(hit.fields, "quest")
            renamed += 1
        acts_i = _run_order(hit.actions)
        new_acts, touched = [], False
        for x in acts_i:
            if set(_branches_of(x)) & cats and x.get("message") is not None and ci(x.get("message")) == ci(old):
                x = dict(x)
                x["message"] = key
                _unlabel(x, "message")
                touched = True
                tests += 1
            new_acts.append(x)
        if touched:
            if hit is es:
                hit = _copy_set(es)
            hit.actions = new_acts
        if hit is not es:
            sets[i] = hit
            edited.add(tree.sids[i])
    others = tests - 1
    said = (f"Now asks for {W.quoted(key)}: {renamed} set{'s' if renamed != 1 else ''} renamed to match" +
            (f", and {others} other test{'s' if others != 1 else ''} that asked for {W.quoted(old)}" if others else "")
            + ".")
    return _new_tree(tree, sets, tree.sids, edited, said)


# ---- writing -------------------------------------------------------------------------------

def _written(tree):
    """The weenie as written: a set made or emptied here with no action left out (an
    empty set throws when run, EmoteManager.cs:1603-1604). Returns (weenie, sids left out)."""
    keep, out = [], []
    for sid, es in zip(tree.sids, tree.weenie.emotes):
        if not es.actions and sid in tree.edited:
            out.append(sid)
        else:
            keep.append(es)
    if not out:
        return tree.weenie, out
    w = copy.copy(tree.weenie)
    w.emotes = keep
    return w, out


def text(tree, lk=None):
    """The whole file as the toolkit writes it, in the file's own line ends (no BOM)."""
    w, _out = _written(tree)
    return _writer(lk).write(w).replace("\n", tree.weenie.newline or "\n")


NEW, CHANGE, SAME = "new", "change", "same"


@dataclass
class Plan:
    """What saving writes: `path`; `text` the whole file (`data` its bytes, the BOM
    kept); `what` NEW, CHANGE or SAME; `folder` it goes into (made when written); `said`
    and `warnings` in words; `problems` the WCID check's questions, asked before writing;
    `replaces` the one line said for a Base ACE weenie; `refused` non-empty: nothing is
    to be written."""
    path: str = ""
    text: str = ""
    bom: bool = False
    what: str = SAME
    folder: str = ""
    said: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    replaces: str = ""
    refused: list = field(default_factory=list)

    @property
    def data(self):
        return (b"\xef\xbb\xbf" if self.bom else b"") + self.text.encode("utf-8")


CANONICAL = ("{label}'s file does not come back unchanged when read and written by the toolkit ({note}): it is "
             "rewritten in the toolkit's format.")


def plan(tree, project=None, projects=None, lk=None, listed=(), open_folders=()):
    """Where and what saving `tree` writes, pure: nothing is written (module docstring).
    `project` the current project (for one of Base ACE's); `projects` the registry, for
    the WCID check; `listed`, `open_folders` as `projects.check_wcid` takes them."""
    out = Plan(bom=tree.bom)
    out.text = text(tree, lk)
    _w, left = _written(tree)
    if left:
        n = len(left)
        out.said.append(f"{n} empty set{'s are' if n != 1 else ' is'} not written: a set with no action stops the "
                        f"server's emotes when it is run (EmoteManager.cs:1603-1604).")
    if not tree.base:
        out.path, out.folder = tree.path, os.path.dirname(tree.path)
        if out.text == tree.before:
            out.what = SAME
            out.said.append(f"{tree.label}: nothing to save.")
            return out
        out.what = CHANGE
        if tree.note:
            out.warnings.append(CANONICAL.format(label=tree.label, note=tree.note))
        out.said.append(f"{tree.label}: its emotes, in its own file {os.path.basename(tree.path)}.")
        return out
    from . import projectfolders as PF
    from .weenie.identity import filename_for
    if project is None:
        out.refused.append(f"{tree.label} is one of Base ACE's: it is saved into the current project under its own "
                           f"WCID. Pick a project in the Project menu first.")
        return out
    kind = PF.kind_of_sql(out.text, tree.weenie.type)
    folder = PF.folder_for(project, PF.WEENIES, kind)
    if folder is None:
        out.refused.append(f"Project {project.name} has no folder yet: assign one in the Project panel.")
        return out
    out.folder = folder
    out.path = os.path.join(folder, filename_for(tree.wcid, tree.name))
    out.what = CHANGE if os.path.exists(out.path) else NEW
    pcap = " (from its PCAP supplement)" if tree.pcap else ""
    out.replaces = (f"{tree.label} is one of Base ACE's{pcap}: it is saved into project {project.name} as "
                    f"{os.path.basename(out.path)}, under the same WCID. On your server, once imported, this file "
                    f"replaces Base ACE's {tree.name or 'weenie'}; Base ACE itself is not changed.")
    if out.what == CHANGE:
        out.warnings.append(f"{os.path.basename(out.path)} is in {folder} already: it is written over.")
    if not tree.changed:
        out.said.append("Nothing has been changed: the project's file is Base ACE's as it is.")
    if projects is not None:
        from .projects import check_wcid
        chk = check_wcid(projects, tree.wcid, tree.name, out.path, listed, open_folders, base=True)
        out.problems += chk.problems
        if chk.caveat:
            out.warnings.append(chk.caveat)
    out.said.append(f"{tree.label}: into {folder}.")
    return out
