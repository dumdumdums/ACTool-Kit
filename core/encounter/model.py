"""A folder of weenies read as one encounter: who spawns whom, who sends and
hears which signal, and which events start, stop and drive which generator.

An encounter on a server is weenies driving each other. Every fact below was
read in ACE's source (ACEmulator/ACE @ 212e05e, paths under
`Source/`), not taken from a name or from the old pages:

**Spawning.** A weenie's `weenie_properties_generator` rows are its profiles
(`ACE.Server/WorldObjects/WorldObject_Generators.cs:41-51`). A row names the WCID
it makes in `weenie_Class_Id`; with the Treasure bit (0x40) in `where_Create`
that column is a treasure type, not a weenie (`ACE.Server/Entity/GeneratorProfile.cs:240-249`),
and WCID 3666 is a placeholder slot that is skipped (`WorldObject_Generators.cs:126-128`).
A row makes `init_Create` objects each time it is picked (1 when either count is
-1), never past its own `max_Create` (-1: no limit) nor past the generator's
MaxGeneratedObjects, int 81 (`WorldObject_Generators.cs:281-314`,
`GeneratorProfile.cs:130`). A WCID the server has no weenie for makes nothing
(`GeneratorProfile.cs:252-256`).

**Events.** A generator is bound to an event by the string GeneratorEvent (34)
*and* the int GeneratorTimeType (142) set to Event (3): `CheckGeneratorStatus`
only looks at the event for that time type (`WorldObject_Generators.cs:343-359`).
It is checked every 5 seconds (`WorldObjects/WorldObject_Tick.cs:113-120`): while
the event is on and not Disabled the generator runs; when it goes off it is
disabled and GeneratorEndDestructionType (145: Nothing, Destroy, Kill) says what
happens to what it made (`WorldObject_Generators.cs:398-469, 509-513, 536-556`).
An event the server's `event` table lacks leaves the generator alone, so it runs
as if unbound (`:405-406`, enabled by default, `WorldObject_Properties.cs:2790-2793`).
Event names are matched ignoring case (`Managers/EventManager.cs:22`) and
everything from an `@` on is a comment (`EventManager.cs:169-177`). The emotes
StartEvent (23), StopEvent (24) and InqEvent (51) carry the name in the action's
`message` (`Managers/EmoteManager.cs:1287-1295, 477-481`). An event file holds one
`event` row (`ACE.Database/SQLFormatters/World/EventSQLWriter.cs:24-44`); its state
is a GameEventState (`ACE.Entity/Enum/GameEventState.cs`), and one that is On when
the server starts is started then (`EventManager.cs:25-38`), as is one whose
start time has passed (`EventManager.cs:112-125`).

**Signals.** The emote LocalSignal (88) sends its `message` to every object on
the sender's landblock, but the sender, whose HearLocalSignals (int 290) is not 0
and which is within its own HearLocalSignalsRadius (int 291, read as 0 when
absent) of the sender (`Entity/Landblock.cs:985-999`,
`WorldObject_Properties.cs:3062-3072`, `WorldObject_Use.cs:47-55`). The hearer
runs its ReceiveLocalSignal (37) emote set whose `quest` is the signal's name,
compared ignoring case (`EmoteManager.cs:2055-2058, 1512-1526`); a set with no
quest never matches a named signal. A blank signal is never sent
(`Landblock.cs:987`). A Gem (WeenieType 38) with UseSendsSignal (string 51) sends
that signal from the player who used it (`WorldObjects/Gem.cs:69-73`).

**What a creature drops.** As a creature dies, its create-list rows whose
destination has Contain, or has Treasure and not Wield, are made and put on the
corpse (`WorldObjects/Creature_Death.cs:688-705`). A row with the Treasure bit
and a shade that is not 0 is rolled, the shade being its chance; any other is
always made (`WorldObjects/Creature_Equipment.cs:636-679`,
`Factories/WorldObjectFactory.cs:412-414`: "if treasure, this is probability
instead of shade"). A row whose weenie is 0 is "nothing", a blank rung of a
rolled set, and is not a drop. **Rolled rows that follow one another are one
set**: ACE adds their chances up as it goes and makes at most one of them for
one roll, starting a new set (and a new roll) only once the sum has reached 1
(`Creature_Equipment.cs:646-674`). So a rolled row's real chance is its shade
only while the set it is in has room: a row of shade 1 after a row of shade
0.25 is made 75% of the time, never together with the first (`drop_chances`).
The sums are singles, as ACE's are.

**On what occasion.** An emote set runs for its category (`EmoteManager.cs:1913-2073`):
Use when used, Death on death, HeartBeat on its heartbeat, ReceiveLocalSignal on
hearing a signal, and so on; the name shown is ACE's own (`EmoteCategory`).

Reading is pure and touches no widget, so the panel runs `read_folder` on a worker
thread. Each file is read once with the toolkit's own weenie reader (never by
pattern on the SQL's comments, which the old validator did and so missed anything
uncommented). The model is plain data that stage 2 (building a tree from small
templates) and stage 3 (one tree for several party sizes) can sit on.

**Where the work happens.** Parsing is nearly all of a read (about 0.45ms a file
of ACE-World's patches, 9-10s for its 20,773 weenies; container), so what each
file gave - its Part, or its event rows - is kept on disk when `read_folder` is
given a `cache_root`: one file a folder beside the other panels' caches, each
entry keyed by the file's size and mtime (in nanoseconds), the whole by
`CACHE_VERSION` and the Python version (it is written with `marshal`, each file's
entry packed on its own so that reading it back is many short calls, as property
search's is). A folder read again parses only the files that changed. A file that
was refused is kept with why, by the same key, so a project's notes and broken files are
not opened again at every start (Explorer ▸ Scripted fights, `core/scriptedfights.py`); one
that would not open at all is not kept, and is tried again each time. The cache is read and
written on the worker's thread, like the read itself, and is never trusted past
its key: an entry of another shape is read from the file again.
`tools/check encounter.py --cache` reads a folder with no cache, with an empty one
and with a full one, and compares all three.
"""
import marshal
import os
import re
import struct
from dataclasses import astuple, dataclass, field

from ..propmeta import ENUMS
from .. import filecache
from ..landblock import landblockfiles
from ..weenie import genrules, sqlread
from ..weenie.findings import Finding
from ..weenie.index import cache_path_for, facts_of_weenie, label_of

_PI, _PS, _PF = ENUMS["PropertyInt"], ENUMS["PropertyString"], ENUMS["PropertyFloat"]
_CAT = ENUMS["EmoteCategory"]
_ET = ENUMS["EmoteType"]

MAX_GENERATED = _PI["MaxGeneratedObjects"]          # 81
INIT_GENERATED = _PI["InitGeneratedObjects"]        # 82
TIME_TYPE = _PI["GeneratorTimeType"]                # 142
END_DESTRUCT = _PI["GeneratorEndDestructionType"]   # 145
HEAR = _PI["HearLocalSignals"]                      # 290
HEAR_RADIUS = _PI["HearLocalSignalsRadius"]         # 291
GENERATOR_EVENT = _PS["GeneratorEvent"]             # 34
TEMPLATE = _PS["Template"]                          # 5: hand label
USE_SENDS_SIGNAL = _PS["UseSendsSignal"]            # 51
ICON = ENUMS["PropertyDataId"]["Icon"]              # 8
REGEN_INTERVAL = _PF["RegenerationInterval"]        # 41
INITIAL_DELAY = _PF["GeneratorInitialDelay"]        # 121
ACTIVATION = _PI["ActivationResponse"]              # 83
ACTIVATION_GENERATE = ENUMS["ActivationResponse"]["Generate"]   # 0x10000
TIME_EVENT = ENUMS["GeneratorTimeType"]["Event"]    # 3
GEM = ENUMS["WeenieType"]["Gem"]                    # 38
# A creature, by weenie type: every type ACE builds a Creature or a class derived from one
# for, read in `Factories/WorldObjectFactory.cs:49-52, 57-58, 69-70, 127-130` and the
# classes' own lines (`Creature.cs:21`; `Cow.cs:7`, `Vendor.cs:27`, `GamePiece.cs:11`,
# `Pet.cs:23` and `CombatPet.cs:13`, the last a Pet; fork `aadedb3`). Admin (11) and
# Sentinel (41) are Player classes the factory never makes from a weenie (its default, a
# GenericObject) and a player is not a creature here. Every "is it a creature" in
# core/encounter asks this; a type written for a new creature stays Creature (10).
CREATURE_TYPES = frozenset(ENUMS["WeenieType"][n] for n in ("Creature", "Vendor", "Cow", "GamePiece",
                                                             "Pet", "CombatPet"))

RECEIVE = _CAT["ReceiveLocalSignal"]                # 37
LOCAL_SIGNAL = _ET["LocalSignal"]                   # 88
START_EVENT = _ET["StartEvent"]                     # 23
STOP_EVENT = _ET["StopEvent"]                       # 24
INQ_EVENT = _ET["InqEvent"]                         # 51
GENERATE = _ET["Generate"]                          # 72
STAMP_MY_QUEST = _ET["StampMyQuest"]                # 81
INQ_MY_SOLVES = _ET["InqMyQuestSolves"]             # 82
DELETE_SELF = _ET["DeleteSelf"]                     # 77
DEATH = _CAT["Death"]                               # 3
# what a building block that keeps a place clear does (`templates.summon_remover`, `booter`,
# `rare_clearer`): read from its emotes, so a block read from its file says the same
CAST_INSTANT = _ET["CastSpellInstant"]              # 19
INQ_INT_STAT = _ET["InqIntStat"]                    # 36
DEC_INT_STAT = _ET["DecrementIntStat"]              # 55
SET_INT_STAT = _ET["SetIntStat"]                    # 53
TEST_SUCCESS = _CAT["TestSuccess"]                  # 22
TEST_NO_QUALITY = _CAT["TestNoQuality"]             # 29
QUEST_FAIL = _CAT["QuestFailure"]                   # 13
LIFESPAN_STAT = ENUMS["PropertyInt"]["Lifespan"]    # 267
HEARTBEAT = _CAT["HeartBeat"]                       # 5

CREATE_LIST = "weenie_properties_create_list"
_DEST = ENUMS["DestinationType"]
CONTAIN, WIELD, TREASURE_DEST = _DEST["Contain"], _DEST["Wield"], _DEST["Treasure"]   # 1, 2, 8

PLACEHOLDER = 3666
TREASURE = ENUMS["RegenLocationType"]["Treasure"]   # 0x40
EVENT_STATES = ENUMS["GameEventState"]

# A shared weenie is shown in every place it is spawned, so a wide tree can grow
# large; past this many nodes the rest is marked, not built.
MAX_NODES = 20000

_CAT_NAMES = {v: k for k, v in _CAT.items()}
# What each category means, in plain words (`EmoteManager.cs:1913-2073`)
_WHEN = {
    "Use": "when used", "Activation": "when activated", "Death": "on death",
    "HeartBeat": "on its heartbeat", "Generation": "when it is made",
    "Portal": "when portalled", "PickUp": "when picked up", "Drop": "when dropped",
    "Wield": "when wielded", "UnWield": "when unwielded", "NewEnemy": "on a new enemy",
    "Scream": "when woken", "Taunt": "when attacking", "WoundedTaunt": "when wounded",
    "KillTaunt": "on a kill", "Homesick": "when going home", "Give": "when given something",
    "Refuse": "when refusing something", "ReceiveCritical": "on a critical hit",
    "ResistSpell": "on resisting a spell",
}
_EVENT_DEL = re.compile(r"DELETE\s+FROM\s+`event`\s+WHERE\s+`name`\s*=\s*'(?:[^'\\]|''|\\.)*'\s*;",
                        re.I)


def signal_key(name):
    """How ACE tells two signal names apart: whole, ignoring case."""
    return str(name).casefold()


def event_name(name):
    """The event a name refers to: everything from an `@` on is a comment."""
    text = str(name)
    at = text.find("@")
    return text if at < 0 else text[:at]


def event_key(name):
    """How ACE tells two event names apart: before any `@`, ignoring case."""
    return event_name(name).casefold()


def occasion(category, quest=None):
    """When an emote set runs, in plain words with ACE's own category name."""
    name = _CAT_NAMES.get(category, f"category {category}")
    if category == RECEIVE:
        return f"on hearing \"{quest}\" ({name})"
    if name in ("EventSuccess", "EventFailure"):
        state = "on" if name == "EventSuccess" else "off"
        return f"when asked and event \"{quest}\" is {state} ({name})"
    if name == "GotoSet":
        return f"in the set \"{quest}\" it goes to ({name})"
    words = _WHEN.get(name)
    if words:
        return f"{words} ({name})"
    return f"{name}" + (f" \"{quest}\"" if quest else "")


@dataclass
class Spawn:
    """One generator row."""
    wcid: int
    init: int
    max: int
    probability: float
    where: int
    row: int                       # its index among the weenie's generator rows
    treasure: bool = False
    placeholder: bool = False
    when: int = None               # when_Create: what frees its place (`ever_made`)
    delay: float = None            # its `delay`: how long its place waits after a death (`wiring._row_delay`)

    @property
    def count_text(self):
        """How many: what the row makes at a time, up to its own limit."""
        if self.treasure:
            return "treasure"
        many = "1" if self.init == -1 else str(self.init)
        top = "no limit" if self.max == -1 else str(self.max)
        return f"x{many} (max {top})"


@dataclass
class Drop:
    """One create-list row that puts something on the creature's corpse."""
    wcid: int
    destination: int
    chance: float                  # the row's shade: a chance when the row is Treasure and it is not 0
    stack: int
    row: int                       # its index among the weenie's create-list rows
    real: float = 1.0              # how often ACE makes it, its set counted (`drop_chances`)

    @property
    def always(self):
        return self.real >= 1

    @property
    def nothing(self):
        """A rolled row that makes no weenie (WCID 0): it only takes up part of
        a roll - the row that ends a set so the next is rolled on its own."""
        return not self.wcid

    @property
    def count_text(self):
        many = f"x{self.stack} " if (self.stack or 0) > 1 else ""
        return many + ("always" if self.always else f"{self.real * 100:.6g}% of the time")


def on_corpse(destination):
    """Whether a create-list row of this destination is made as the creature
    dies and put on its corpse (module docstring, "What a creature drops")."""
    d = destination or 0
    return bool(d & CONTAIN) or (bool(d & TREASURE_DEST) and not d & WIELD)


def _single(v):
    return struct.unpack("f", struct.pack("f", float(v)))[0]


def drop_chances(rows):
    """({row index: how often ACE makes it}, the sum the last rolled set is left
    at) for a weenie's create-list rows, read as `CreateListSelect` rolls the
    ones that land on the corpse (module docstring). A sum above 0 and under 1
    is a set left open: a rolled row added after it joins that set."""
    out, total = {}, 0.0
    for i, r in enumerate(rows):
        dest = r.get("destination_Type") or 0
        if not on_corpse(dest):
            continue
        shade = _single(r.get("shade") or 0)
        if not (dest & TREASURE_DEST and shade != 0):
            out[i] = 1.0
            continue
        if total >= 1.0:
            total = 0.0
        before = total
        total = _single(total + shade)
        out[i] = round(max(0.0, min(total, 1.0) - before), 6)
    return out, (0.0 if total >= 1.0 else total)


@dataclass
class Use:
    """A signal or event named by one emote action or property."""
    name: str                      # as written
    wcid: int
    category: int = None           # the emote set's category; None for a property
    quest: str = None              # the emote set's quest
    occasion: str = ""
    set_index: int = None          # which emote set of the weenie


@dataclass
class Part:
    """One weenie's place in the wiring."""
    wcid: int
    name: str
    class_name: str
    type: int
    path: str
    spawns: list = field(default_factory=list)       # [Spawn]
    drops: list = field(default_factory=list)        # [Drop] create-list rows put on its corpse
    event: str = None                                # GeneratorEvent, as written
    time_type: int = 0
    sends: list = field(default_factory=list)        # [Use] LocalSignal / UseSendsSignal
    hears: list = field(default_factory=list)        # [Use] ReceiveLocalSignal sets
    starts: list = field(default_factory=list)       # [Use] StartEvent
    stops: list = field(default_factory=list)        # [Use] StopEvent
    asks: list = field(default_factory=list)         # [Use] InqEvent
    hear_on: bool = False
    hear_radius: int = None
    max_generated: int = None
    init_generated: int = None
    regen_interval: float = None
    initial_delay: float = None
    end_destruct: int = None
    icon: int = None                                 # Icon (DID 8), for the canvas's boxes
    generates_on: list = field(default_factory=list)  # signals whose set tells it to Generate
    stamps: list = field(default_factory=list)       # categories of the sets that StampMyQuest
    # the Generator tab's own rules (core.weenie.genrules), run as the file is
    # read so the parsed weenie need not be kept: 20,773 kept cost 1GB
    gen_findings: list = field(default_factory=list, repr=False)
    # its Death sets, in the order written: [(which emote set of the weenie, probability)]
    death_sets: list = field(default_factory=list)
    template: str = ""                               # hand label (Template, string 5) when one of his words
    # a HeartBeat set's timer: its first StopEvent's own delay (a stopgap's run time), and
    # the events its StopEvents name, in order (`canvas.kind_words`)
    timer: float = 0.0
    timer_stops: list = field(default_factory=list)
    facts: int = 0                                   # core.weenie.index's facts: what kind it is (projects.weenie_kind)
    foreign: list = field(default_factory=list)      # [(another weenie's id, table, rows)] written in this file
    # a deaths counter's marks (`templates.wait_for_deaths`): [(signal heard, mark)] for each
    # StampMyQuest in a ReceiveLocalSignal set, and [(mark, min)] for each InqMyQuestSolves
    marks: list = field(default_factory=list)
    solves: list = field(default_factory=list)
    # which of its emote sets hold a DeleteSelf (their places in its emotes): a deaths
    # counter written "Once…" and the generators it removes (`counter_once`)
    deletes: list = field(default_factory=list)
    # the categories of its emote sets that hold a Generate action (each once), whatever the
    # set: a Generate emote makes a generator pick (`EmoteManager.cs:369-373`), and
    # ActivationResponse (int 83) as written, None unset (ACE reads unset as Use): its
    # Generate bit makes an activation pick (`WorldObject_Use.cs:111-113, 182-186`) -
    # what tells a generator with RegenerationInterval 0 to make its rows (`wiring._on_demand`)
    generate_sets: list = field(default_factory=list)
    activation: int = None
    # the spells it casts with CastSpellInstant: [(spell id, set category, set quest)]
    casts: list = field(default_factory=list)
    # each emote set that changes a target's Lifespan (int 267): [(set index, guarded)]. Guarded
    # is a DecrementIntStat inside the TestSuccess set of an InqIntStat on Lifespan from 1 or
    # more, with no TestNoQuality set of that test's name: an unset Lifespan reads 0 and fails,
    # and only such a set would take it elsewhere (`EmoteManager.cs:553-567, 1743`, fork
    # aadedb3). A player has no Lifespan, and one written on him deletes him at his heartbeat
    # (`WorldObject_Tick.cs:103-104, 209-219`); SetIntStat writes on a player alone
    # (`EmoteManager.cs:1180-1187`), so it is never guarded.
    lifespan_cuts: list = field(default_factory=list)

    @property
    def is_generator(self):
        return bool(self.spawns)

    @property
    def death_signals(self):
        """The signals it sends as it dies (LocalSignal in a Death set), each once."""
        out = []
        for u in self.sends:
            if u.category == DEATH and signal_key(u.name) not in [signal_key(n) for n in out]:
                out.append(u.name)
        return out

    @property
    def bound(self):
        """The event this generator really follows, or None: both properties set."""
        if self.event and self.time_type == TIME_EVENT:
            return self.event
        return None


@dataclass
class EventDef:
    """One row of an event file."""
    name: str
    state: int
    start: int
    end: int
    path: str

    @property
    def state_name(self):
        return {v: k for k, v in EVENT_STATES.items()}.get(self.state, str(self.state))

    @property
    def starts_itself(self):
        """On when the server starts, or on a start time (`EventManager.cs:25-38, 112-125`)."""
        return self.state == EVENT_STATES["On"] or self.start != -1


@dataclass
class Signal:
    key: str
    spellings: list = field(default_factory=list)
    senders: list = field(default_factory=list)      # [Use]
    hearers: list = field(default_factory=list)      # [Use]

    @property
    def name(self):
        return self.spellings[0]


@dataclass
class Event:
    key: str
    spellings: list = field(default_factory=list)
    starts: list = field(default_factory=list)
    stops: list = field(default_factory=list)
    asks: list = field(default_factory=list)
    bound: list = field(default_factory=list)        # [wcid] of generators following it
    named: list = field(default_factory=list)        # [wcid] GeneratorEvent set, followed or not
    defined: list = field(default_factory=list)      # [EventDef]

    @property
    def name(self):
        return self.spellings[0]


@dataclass
class Node:
    """One place a weenie appears in a spawn tree."""
    wcid: int
    spawn: Spawn = None            # the row of the parent that makes it; None for a root
    children: list = field(default_factory=list)
    depth: int = 0
    cycle: bool = False            # it spawns one of its own ancestors: not followed
    missing: bool = False          # not in the folder
    cut: bool = False              # the tree grew past MAX_NODES here


@dataclass
class Encounter:
    folders: list
    parts: dict = field(default_factory=dict)        # wcid -> Part (the first file read)
    duplicates: dict = field(default_factory=dict)   # wcid -> [path, ...] when more than one
    events_read: list = field(default_factory=list)  # [EventDef]
    unread: list = field(default_factory=list)       # [(path, why)]
    landblocks: list = field(default_factory=list)   # [path] landblock files: the Landblock editor's, not unread
    others: list = field(default_factory=list)       # [(path, kind word)] files of other tables (quests, treasure, recipes): not weenies, not unread
    files: int = 0
    signals: dict = field(default_factory=dict)      # key -> Signal
    events: dict = field(default_factory=dict)       # key -> Event
    spawned_by: dict = field(default_factory=dict)   # child wcid -> [(parent wcid, Spawn)]
    roots: list = field(default_factory=list)        # [Node]
    loose: list = field(default_factory=list)        # [wcid] not a generator, spawned by nothing here
    depth: int = 0                                   # the deepest tree: generations below a root
    nodes: int = 0
    complete: bool = True

    def part(self, wcid):
        return self.parts.get(wcid)

    def label(self, wcid):
        p = self.parts.get(wcid)
        return f"{wcid} {p.name}" if p is not None else str(wcid)


# ---- reading ---------------------------------------------------------------

def _files_by_folder(folders):
    """[(folder, path)] of every .sql file under the folders, in a stable order,
    each once: a file under two of the folders is the first one's."""
    seen, out = set(), []
    for folder in folders:
        for root, dirs, files in os.walk(folder):
            dirs.sort()
            for f in sorted(files):
                if f.lower().endswith(".sql"):
                    path = os.path.join(root, f)
                    key = os.path.normcase(os.path.abspath(path))
                    if key not in seen:
                        seen.add(key)
                        out.append((folder, path))
    return out


def sql_files(folders):
    """Every .sql file under the folders, in a stable order, each once."""
    return [path for _folder, path in _files_by_folder(folders)]


def read_events(text, path):
    """The rows of an event file, as ACE's EventSQLWriter writes it. Its DELETE
    names the event (a string), which the weenie reader's grammar does not take,
    so that statement is blanked first and the INSERT read as any other."""
    body = _EVENT_DEL.sub(lambda m: " " * len(m.group(0)), text)
    out = []
    for st in sqlread.iter_statements(body, path):
        if st[0] == "insert" and st[1] == "event":
            for r in st[3]:
                out.append(EventDef(str(r.get("name")), int(r.get("state") or 0),
                                    int(-1 if r.get("start_Time") is None else r["start_Time"]),
                                    int(-1 if r.get("end_Time") is None else r["end_Time"]), path))
    return out


def _props(w, table):
    return {r.get("type"): r.get("value") for r in w.rows(table)}


def part_of(w, path):
    """A parsed weenie's part in the wiring."""
    ints = _props(w, "weenie_properties_int")
    strings = _props(w, "weenie_properties_string")
    floats = _props(w, "weenie_properties_float")
    p = Part(w.class_id, w.name, w.class_name, w.type, path, gen_findings=genrules.check(w))
    for i, r in enumerate(w.rows("weenie_properties_generator")):
        where = r.get("where_Create") or 0
        wcid = r.get("weenie_Class_Id")
        p.spawns.append(Spawn(wcid, r.get("init_Create"), r.get("max_Create"),
                              r.get("probability"), where, i,
                              treasure=bool(where & TREASURE), placeholder=wcid == PLACEHOLDER,
                              when=r.get("when_Create"), delay=r.get("delay")))
    real, _open = drop_chances(w.rows(CREATE_LIST))
    for i, r in enumerate(w.rows(CREATE_LIST)):
        dest = r.get("destination_Type") or 0
        rolled = bool(dest & TREASURE_DEST) and (r.get("shade") or 0) != 0
        if on_corpse(dest) and (r.get("weenie_Class_Id") or rolled):
            p.drops.append(Drop(r.get("weenie_Class_Id"), r.get("destination_Type"), r.get("shade") or 0,
                                r.get("stack_Size") or 0, i, real[i]))
    p.event = strings.get(GENERATOR_EVENT) or None
    p.template = label_of(strings.get(TEMPLATE))
    p.time_type = ints.get(TIME_TYPE) or 0
    p.hear_on = (ints.get(HEAR) or 0) != 0
    p.hear_radius = ints.get(HEAR_RADIUS)
    p.max_generated = ints.get(MAX_GENERATED)
    p.init_generated = ints.get(INIT_GENERATED)
    p.regen_interval = floats.get(REGEN_INTERVAL)
    p.initial_delay = floats.get(INITIAL_DELAY)
    p.end_destruct = ints.get(END_DESTRUCT)
    p.activation = ints.get(ACTIVATION)
    p.icon = _props(w, "weenie_properties_d_i_d").get(ICON)
    p.facts = facts_of_weenie(w)
    p.foreign = w.foreign_rows()
    p.lifespan_cuts = lifespan_cuts(w)
    if w.type == GEM and strings.get(USE_SENDS_SIGNAL, "").strip():
        p.sends.append(Use(strings[USE_SENDS_SIGNAL], w.class_id,
                           occasion="when used, from the player (Gem UseSendsSignal)"))
    for si, es in enumerate(w.emotes):
        cat, quest = es.fields.get("category"), es.fields.get("quest")
        when = occasion(cat, quest)
        if cat == DEATH:
            p.death_sets.append((si, es.fields.get("probability")))
        if cat == RECEIVE:
            p.hears.append(Use(quest, w.class_id, cat, quest, when, si))
        if cat == HEARTBEAT and not p.timer_stops:
            for a in sorted(es.actions, key=lambda a: a.get("order", 0)):
                if a.get("type") == STOP_EVENT and a.get("message"):
                    if not p.timer_stops:
                        p.timer = float(a.get("delay") or 0)
                    p.timer_stops.append(a["message"])
        for a in sorted(es.actions, key=lambda a: a.get("order", 0)):
            t, msg = a.get("type"), a.get("message")
            if t == GENERATE and cat == RECEIVE and quest and quest not in p.generates_on:
                p.generates_on.append(quest)
            if t == GENERATE and cat not in p.generate_sets:
                p.generate_sets.append(cat)
            if t == STAMP_MY_QUEST and cat not in p.stamps:
                p.stamps.append(cat)
            if t == STAMP_MY_QUEST and cat == RECEIVE and quest and msg:
                p.marks.append((quest, msg))
            if t == INQ_MY_SOLVES and msg:
                p.solves.append((msg, a.get("min")))
            if t == DELETE_SELF and si not in p.deletes:
                p.deletes.append(si)
            if t == CAST_INSTANT and a.get("spell_Id"):
                p.casts.append((a.get("spell_Id"), cat, quest))
            if msg is None:
                continue
            use = Use(msg, w.class_id, cat, quest, when, si)
            if t == LOCAL_SIGNAL and str(msg).strip():
                p.sends.append(use)
            elif t == START_EVENT:
                p.starts.append(use)
            elif t == STOP_EVENT:
                p.stops.append(use)
            elif t == INQ_EVENT:
                p.asks.append(use)
    return p


def lifespan_cuts(w):
    """[(emote set index, guarded)] for each set of `w` that changes a target's Lifespan
    (`Part.lifespan_cuts`)."""
    gates, no_quality = {}, set()
    for es in w.emotes:
        if es.fields.get("category") == TEST_NO_QUALITY:
            no_quality.add(signal_key(es.fields.get("quest") or ""))
        for a in es.actions:
            if a.get("type") == INQ_INT_STAT and a.get("stat") == LIFESPAN_STAT:
                key = signal_key(a.get("message") or "")
                gates[key] = min(gates.get(key, a.get("min") or 0), a.get("min") or 0)
    out = []
    for si, es in enumerate(w.emotes):
        acts = [a for a in es.actions if a.get("stat") == LIFESPAN_STAT
                and a.get("type") in (DEC_INT_STAT, SET_INT_STAT)]
        if not acts:
            continue
        key = signal_key(es.fields.get("quest") or "")
        guarded = (es.fields.get("category") == TEST_SUCCESS and key in gates and gates[key] >= 1
                   and key not in no_quality and all(a.get("type") == DEC_INT_STAT for a in acts))
        out.append((si, guarded))
    return out


PART, EVENTS, UNREAD, LANDBLOCK, OTHER = "part", "events", "unread", "landblock", "other"

# What a file is called that writes one of these tables and no weenie's: the words the top
# line lists. Quests, treasure tables and recipes are the toolkit's own writers' files; a
# table not listed is "other tables".
OTHER_TABLES = {"quest": "quests", "treasure_wielded": "treasure tables", "treasure_death": "treasure tables",
                "recipe": "recipes", "cook_book": "recipes"}
OTHER_UNKNOWN = "other tables"
_STATEMENT_TABLE = re.compile(r"^[ \t]*(?:INSERT[ \t]+INTO|DELETE[ \t]+FROM|REPLACE[ \t]+INTO)[ \t]+`?(\w+)`?",
                              re.I | re.M)


def other_file_kind(text):
    """What a file is that is not a weenie's, told by the tables its statements write (never
    by its folder): "quests", "treasure tables", "recipes", or "other tables"; None when it
    writes a `weenie` table (a weenie file) or no table at all (a file of no statements:
    that one is unread). A weenie's own statements always include its `weenie` row, so one
    table of that name makes it a weenie file. The Quest builder's reader asks the same."""
    tables = {t.lower() for t in _STATEMENT_TABLE.findall(text)}
    if not tables or any(t == "weenie" or t.startswith("weenie_") for t in tables):
        return None
    words = sorted({OTHER_TABLES.get(t, OTHER_UNKNOWN) for t in tables})
    return words[0] if len(words) == 1 else ", ".join(words)


def one_line(why, limit=200):
    """A reader's message as one clean line: the excerpt of SQL some messages carry has its
    line ends written as the two characters backslash and n, and a real one may be there too."""
    said = " ".join(str(why).replace("\\r", " ").replace("\\n", " ").split())
    return said if len(said) <= limit else said[:limit - 1].rstrip() + "…"


def is_landblock_file(text):
    """Whether a file's text is a landblock file, the Landblock editor's: set aside, not
    read and not a file that failed. The Quest builder's reader asks the same."""
    return "INSERT INTO `weenie`" not in text and landblockfiles.is_landblock_text(text)


def is_event_file(text):
    """Whether a file's text is an event file (an `event` row and no weenie): read as events
    by this reader, and set aside by the Quest builder's, which asks the same."""
    return "`event`" in text and "INSERT INTO `weenie`" not in text


def read_one(path):
    """What one file is: (PART, its Part), (EVENTS, [EventDef]), (LANDBLOCK, "") for a
    landblock file, or (UNREAD, why)."""
    try:
        text, _nl = sqlread.read_text(path)
        if is_event_file(text):
            defs = read_events(text, path)
            if defs:
                return EVENTS, defs
            return UNREAD, "no event row and no weenie in it"
        if is_landblock_file(text):
            return LANDBLOCK, ""            # the Landblock editor's, not a file that failed
        other = other_file_kind(text)
        if other is not None and "INSERT INTO `weenie`" not in text:
            return OTHER, other             # a quest, a treasure table, a recipe: not a weenie, not a failure
        return PART, part_of(sqlread.parse(text, path), path)
    except (sqlread.SqlParseError, OSError, UnicodeDecodeError, ValueError, TypeError) as err:
        return UNREAD, one_line(getattr(err, "said", None) or err)


# ---- what a file gave, kept on disk ------------------------------------------

CACHE_VERSION = 11      # 11 the spells cast and the Lifespan cuts, 10 the sets that Generate, ActivationResponse and a row's delay, 9 the sets that DeleteSelf, 8 a generator row's when_Create, 3 added the label and a HeartBeat set's timer, 4 the kind's facts, 5 the rows written for another weenie, 6 a counter's marks, 7 files of other tables
_USES = ("sends", "hears", "starts", "stops", "asks")


def _pack(kind, got):
    """What `read_one` gave, as plain tuples and lists for `marshal`; the path is
    the entry's key and is not kept twice."""
    if kind == EVENTS:
        return [(d.name, d.state, d.start, d.end) for d in got]
    if kind == LANDBLOCK:
        return []
    if kind in (OTHER, UNREAD):
        return got
    p = got
    return (p.wcid, p.name, p.class_name, p.type,
            [astuple(x) for x in p.spawns], [astuple(x) for x in p.drops],
            p.event, p.time_type, [[astuple(u) for u in getattr(p, name)] for name in _USES],
            p.hear_on, p.hear_radius, p.max_generated, p.init_generated, p.regen_interval,
            p.initial_delay, p.end_destruct, p.icon, list(p.generates_on), list(p.stamps),
            [(f.level, f.text, f.row, f.source) for f in p.gen_findings], [tuple(x) for x in p.death_sets],
            p.template, p.timer, list(p.timer_stops), p.facts, [tuple(x) for x in p.foreign],
            [tuple(x) for x in p.marks], [tuple(x) for x in p.solves], list(p.deletes),
            list(p.generate_sets), p.activation, [tuple(x) for x in p.casts],
            [tuple(x) for x in p.lifespan_cuts])


def _unpack(kind, blob, path):
    """`_pack` undone. Anything of another shape raises, and the file is read."""
    if kind == EVENTS:
        return [EventDef(name, state, start, end, path) for name, state, start, end in blob]
    if kind == LANDBLOCK:
        return ""
    if kind in (OTHER, UNREAD):
        if not isinstance(blob, str):
            raise ValueError("an entry of no kind known")
        return blob
    if kind != PART:
        raise ValueError("an entry of no kind known")
    (wcid, name, class_name, wtype, spawns, drops, event, time_type, uses, hear_on, hear_radius,
     max_generated, init_generated, regen_interval, initial_delay, end_destruct, icon,
     generates_on, stamps, findings, death_sets, template, timer, timer_stops, facts, foreign,
     marks, solves, deletes, generate_sets, activation, casts, cuts) = blob
    sends, hears, starts, stops, asks = ([Use(*u) for u in us] for us in uses)
    return Part(wcid, name, class_name, wtype, path, [Spawn(*x) for x in spawns],
                [Drop(*x) for x in drops], event, time_type, sends, hears, starts, stops, asks,
                hear_on, hear_radius, max_generated, init_generated, regen_interval,
                initial_delay, end_destruct, icon, list(generates_on), list(stamps),
                [Finding(*f) for f in findings], [tuple(x) for x in death_sets], template, timer,
                list(timer_stops), facts, [tuple(x) for x in foreign], [tuple(x) for x in marks],
                [tuple(x) for x in solves], list(deletes), list(generate_sets), activation,
                [tuple(x) for x in casts], [tuple(x) for x in cuts])


def _cache_file(folder, cache_root):
    return cache_path_for(folder, cache_root)[:-5] + " encounter.bin"


def _load_cache(path):
    """{file: [size, mtime, kind, packed]} kept for one folder, or {}."""
    return filecache.load_bin(path, CACHE_VERSION)


def _save_cache(path, entries):
    filecache.save_bin(path, CACHE_VERSION, entries)


def _lasting(path):
    """A refused file is kept with what refused it only when it opens: a file that would not open
    (taken by another program, no right to read it) is tried again."""
    try:
        with open(path, "rb"):
            return True
    except OSError:
        return False


def read_folder(folders, on_progress=None, should_stop=None, cache_root=None):
    """Read every .sql file under the folders into an Encounter. No widget: safe
    on a worker thread. `on_progress(done, total)` as files are read. With a
    `cache_root`, what each file gave is kept there by its size and mtime and a
    file not changed since is not parsed again (module docstring)."""
    if isinstance(folders, str):
        folders = [folders]
    enc = Encounter(list(folders))
    files = _files_by_folder(folders)
    enc.files = len(files)
    old, new, fresh = {}, {}, set()
    if cache_root:
        for folder in folders:
            old[folder] = _load_cache(_cache_file(folder, cache_root))
    for n, (folder, path) in enumerate(files, 1):
        if should_stop and should_stop():
            enc.complete = False
            break
        kind = got = key = None
        if cache_root:
            try:
                st = os.stat(path)
                key = [st.st_size, st.st_mtime_ns]
                kept = old[folder].get(path)
                if kept is not None and kept[:2] == key:
                    kind, got = kept[2], _unpack(kept[2], marshal.loads(kept[3]), path)
                    new.setdefault(folder, {})[path] = kept
            except (OSError, ValueError, TypeError, EOFError, IndexError, KeyError):
                kind = got = None
        if kind is None:
            kind, got = read_one(path)
            if key is not None and (kind != UNREAD or _lasting(path)):
                try:
                    new.setdefault(folder, {})[path] = key + [kind, marshal.dumps(_pack(kind, got))]
                    fresh.add(folder)
                except ValueError:              # a value marshal will not take: not kept
                    pass
        if kind == EVENTS:
            enc.events_read += got
        elif kind == UNREAD:
            enc.unread.append((path, got))
        elif kind == LANDBLOCK:
            enc.landblocks.append(path)
        elif kind == OTHER:
            enc.others.append((path, got))
        elif got.wcid in enc.parts:
            enc.duplicates.setdefault(got.wcid, [enc.parts[got.wcid].path]).append(path)
        else:
            enc.parts[got.wcid] = got
        if on_progress and (n % 50 == 0 or n == len(files)):
            on_progress(n, len(files))
    if cache_root and enc.complete:
        for folder in folders:
            entries = new.get(folder, {})
            # written only when it would say something new, as the index's cache is
            if folder in fresh or entries.keys() != old[folder].keys():
                _save_cache(_cache_file(folder, cache_root), entries)
    link(enc)
    return enc


# ---- joining it up ---------------------------------------------------------

def _signal(enc, name):
    key = signal_key(name)
    s = enc.signals.get(key)
    if s is None:
        s = enc.signals[key] = Signal(key)
    if name not in s.spellings:
        s.spellings.append(name)
    return s


def _event(enc, name):
    plain = event_name(name)
    key = plain.casefold()
    e = enc.events.get(key)
    if e is None:
        e = enc.events[key] = Event(key)
    if plain not in e.spellings:
        e.spellings.append(plain)
    return e


def generator_cap(part):
    """How many of everything this generator may have alive at once: its
    MaxGeneratedObjects, raised to InitGeneratedObjects when Init is above 0 and
    Max is 0 or below it (`WorldObject_Generators.cs:56-65`, fork at aadedb3);
    0 or below makes nothing, as picking stops at `CurrentCreate >= MaxCreate`
    (`:319-329`)."""
    top, first = part.max_generated or 0, part.init_generated or 0
    if (top <= 0 or top < first) and first > 0:
        top = first
    return max(top, 0)


def tree_of(enc, wcid):
    """The WCIDs of every spawn tree `wcid` is in (`build_trees`), or None
    when it is in none."""
    out = set()
    for root in enc.roots:
        ws = {n.wcid for n in walk([root])}
        if wcid in ws:
            out |= ws
    return out or None


def made_alive(enc, wcid, near=None):
    """(how many of `wcid` the generator rows have alive at once when full, [(generator WCID, [(Spawn, how many that row), ...], that generator's
    sum)]) - the number a deaths counter waits for (`templates.wait_for_deaths`).
    `near` (a set of WCIDs, `tree_of`) keeps only the generators in it; None
    takes every generator in the folder. Each generator is counted once, even
    where a tree shows it twice.

    Read in ACE (fork aadedb3, `Source/ACE.Server/`): a row is never picked while
    `CurrentCreate >= max_Create` unless max_Create is -1
    (`Entity/GeneratorProfile.cs:130`, `WorldObjects/WorldObject_Generators.cs:130-132`),
    so a max_Create of 0 (or below -1) makes none, -1 is held only by the
    generator's own limit, and anything else is that many at most; each pick is
    cut to the generator's free slots (`WorldObject_Generators.cs:299-306`), so a
    generator's rows of one weenie together never pass `generator_cap` less
    what its rows of everything else hold when full (a -1 row of another
    weenie taken as 1). The rows
    reach their max_Create as the generator regenerates; init_Create is only how
    many one pick makes (`:281-296`). Rolled rows (probability not -1) are
    counted as if the roll comes."""
    out, total = [], 0
    for parent in dict.fromkeys(g for g, _s in enc.spawned_by.get(wcid, ())):
        part = enc.part(parent)
        if part is None or (near is not None and parent not in near):
            continue
        cap = generator_cap(part)
        rows, others = [], 0
        for s in part.spawns:
            if s.treasure or s.placeholder:
                continue
            top = s.max if s.max is not None else 0
            if s.wcid != wcid:
                others += 1 if top == -1 else min(max(top, 0), cap)
                continue
            rows.append((s, cap if top == -1 else min(max(top, 0), cap)))
        if rows:
            n = max(min(sum(k for _s, k in rows), cap - others), 0)
            out.append((parent, rows, n))
            total += n
    return total, out

FREED_BY_DEATH = (None, 0, 1, 2)        # when_Create Undef, Destruction, PickUp (`ever_made`)
# the `delay` "Once only" writes on its row (`templates.one_shot`): a row freed by a death cannot
# be picked again for this many seconds (about 31.7 years; exact as a float32 too), so what it
# made is not made again while the generator lives (`GeneratorProfile.cs:120-125, 563`)
ONCE_DELAY = 1000000000.0


def row_delay(p, s):
    """A row's `delay`: how long its place waits, after what it made is gone, before the
    row can be picked again; a row with none takes the first row's
    (`GeneratorProfile.cs:106-125`, set at `:563`)."""
    if s.delay is not None:
        return float(s.delay or 0)
    return float(p.spawns[0].delay or 0) if p.spawns else 0.0


def freed_again(p, s):
    """Whether the row `s` of the generator `p` can make again what a death took: its
    when_Create lets a death free it (`FREED_BY_DEATH`) and its delay is not the
    "Once only" one (`ONCE_DELAY`)."""
    return s.when in FREED_BY_DEATH and row_delay(p, s) < ONCE_DELAY


def _plural(name, n):
    """A name counted: "2 Scratch Mite Chiefs", "1 Scratch Mite Chief"."""
    if n == 1 or not name:
        return name
    return name + ("es" if name.endswith(("s", "x", "z", "ch", "sh")) else "s")


def _and(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _makes_again(enc, gen, near, seen):
    """Whether the generator `gen` (a Part) makes its rows again after it first
    fills them: it regenerates by itself (RegenerationInterval above 0,
    `WorldObjects/WorldObject_Tick.cs:77-78, 133-134`, fork aadedb3), a signal
    tells it to Generate (`EmoteManager.cs:369-373`), or a generator above it
    can make it again (a fresh generator makes its rows afresh)."""
    if (gen.regen_interval or 0) > 0 or gen.generates_on:
        return True
    if gen.wcid in seen:
        return False
    seen = seen | {gen.wcid}
    return bool(ever_made(enc, gen.wcid, near, seen)[1])


def ever_made(enc, wcid, near=None, _seen=frozenset()):
    """(how many of `wcid` the generator rows make when full - `made_alive`'s
    number -, [the generators that make it again after a death], `made_alive`'s
    generators) - how many a deaths counter can ever count of it: the number
    when the list is empty, again and again when it is not.

    Read in ACE (fork aadedb3, `Source/ACE.Server/`): a creature's death is
    reported to its generator as Destruction (`WorldObjects/WorldObject.cs:879-880`),
    and the row is freed only when its when_Create is Destruction or PickUp
    (taken for each other) or Undef (taken for either) (`Entity/GeneratorProfile.cs:524-563`):
    a row whose when_Create is Death (4) is never freed, so what it made is
    never made again ("Once only" as it was written before Nov 29). A freed row
    cannot be picked for its `delay` seconds (`GeneratorProfile.cs:120-125, 563`;
    `WorldObject_Generators.cs:135`), so a row at `ONCE_DELAY` ("Once only" now)
    is not made again either. A freed row is made again only when the
    generator picks again: at each RegenerationInterval when that is above 0
    (`WorldObject_Tick.cs:77-78, 133-134`), or when a Generate emote tells it to
    (`EmoteManager.cs:369-373`; here a signal set of its own, `Part.generates_on`),
    or when the generator itself is made again by one above it. Not seen here:
    a generator whose ActivationResponse makes it Generate when a lever or a
    player uses it, which counts as finite."""
    total, gens = made_alive(enc, wcid, near)
    again = []
    for g, rows, n in gens:
        gen = enc.part(g)
        if n <= 0 or gen is None:
            continue
        if any(k and freed_again(gen, s) for s, k in rows) and _makes_again(enc, gen, near, _seen | {wcid}):
            again.append(g)
    return total, again, gens


def never_reached(enc, kids, n, near=None):
    """The sentence that refuses a deaths counter waiting for `n` deaths of the
    creatures `kids` (one mark's senders) when their generators make fewer and
    never make them again (`ever_made`), or "" when `n` can be reached - or
    when no generator row makes one of them, whose deaths cannot be told."""
    total, gens, name = 0, [], ""
    for kid in kids:
        made, again, by = ever_made(enc, kid, near)
        if again or not by:
            return ""
        total += made
        gens += [g for g, _rows, _n in by if g not in gens]
        part = enc.part(kid)
        name = name or (part.name if part is not None else str(kid))
    if n <= total:
        return ""
    who = _and([(enc.part(g).name or str(g)) for g in gens])
    many = "makes" if len(gens) == 1 else "make"
    if total == 0:
        return (f"{who} {many} no {_plural(name, 2)}, so {n} {'death' if n == 1 else 'deaths'} "
                f"can never be counted.")
    return (f"{who} {many} only {total} {_plural(name, total)} and never {many} them again"
            f", so {n} deaths can never be counted.")


QUEST_SUCCESS = _CAT["QuestSuccess"]                # 12


def counter_counts(enc, wcid):
    """A deaths counter as its emotes say (`templates.wait_for_deaths`):
    (the signal it sends when all have died, or None, [(signal heard, [the
    creatures that send it on death], deaths waited for)]) in the order
    written; None for a weenie that is no deaths counter. The deaths waited
    for are its InqMyQuestSolves' `min` for that mark (None where none asks)."""
    p = enc.part(wcid)
    if p is None or not p.marks or RECEIVE not in p.stamps:
        return None
    mins = {}
    for mark, low in p.solves:
        mins.setdefault(signal_key(mark), low)
    done = next((u.name for u in p.sends if u.category == QUEST_SUCCESS), None)
    out = []
    for heard, mark in p.marks:
        s = enc.signals.get(signal_key(heard))
        kids = list(dict.fromkeys(u.wcid for u in (s.senders if s else ()) if u.category == DEATH))
        out.append((heard, kids, mins.get(signal_key(mark))))
    return done, out


def counter_once(enc, wcid):
    """A deaths counter written "Once, then remove the generator"
    (`templates.set_deaths`): (the signal it sends to remove its generators,
    [the weenies that delete themselves on hearing it: a ReceiveLocalSignal set
    of it holding DeleteSelf, and HearLocalSignals on]); None for a counter
    that counts again, or for anything that is no deaths counter. Told from
    its emotes as read, so the same for the draft and for its written file:
    the QuestSuccess set that sends the done signal sends a second signal and
    holds a DeleteSelf."""
    if counter_counts(enc, wcid) is None:
        return None
    p = enc.part(wcid)
    sent = [u for u in p.sends if u.category == QUEST_SUCCESS]
    if len(sent) < 2 or sent[0].set_index not in p.deletes:
        return None
    more = [u for u in sent[1:] if u.set_index == sent[0].set_index]
    if not more:
        return None
    remove = more[-1].name
    s = enc.signals.get(signal_key(remove))
    who = []
    for u in (s.hearers if s else ()):
        h = enc.part(u.wcid)
        if (h is not None and h.hear_on and u.category == RECEIVE and u.set_index in h.deletes
                and u.wcid not in who):
            who.append(u.wcid)
    return remove, who


def link(enc):
    """The signals, the events, who spawns whom, and the spawn trees."""
    enc.signals, enc.events, enc.spawned_by = {}, {}, {}
    for d in enc.events_read:
        _event(enc, d.name).defined.append(d)
    for wcid in sorted(enc.parts):
        p = enc.parts[wcid]
        for u in p.sends:
            _signal(enc, u.name).senders.append(u)
        for u in p.hears:
            if u.name:                 # a set with no quest hears nothing named (wiring says so)
                _signal(enc, u.name).hearers.append(u)
        for u in p.starts:
            _event(enc, u.name).starts.append(u)
        for u in p.stops:
            _event(enc, u.name).stops.append(u)
        for u in p.asks:
            _event(enc, u.name).asks.append(u)
        if p.event:
            e = _event(enc, p.event)
            e.named.append(wcid)
            if p.bound:
                e.bound.append(wcid)
        for s in p.spawns:
            if not s.treasure and not s.placeholder:
                enc.spawned_by.setdefault(s.wcid, []).append((wcid, s))
    build_trees(enc)
    return enc


def build_trees(enc):
    """From each root - a generator nothing in the folder spawns - what it
    spawns, recursively. A weenie spawned in several places is shown in each;
    one that spawns its own ancestor is marked and not followed."""
    enc.roots, enc.depth, enc.nodes = [], 0, 0
    roots = [w for w in sorted(enc.parts)
             if enc.parts[w].is_generator and w not in enc.spawned_by]
    # What the roots reach, read from the rows themselves (not from the nodes
    # built, which stop at MAX_NODES): a ring of generators that spawn each
    # other has no root, so its lowest member not reached is shown as one.
    reached = set()

    def reach(w):
        stack = [w]
        while stack:
            at = stack.pop()
            if at in reached:
                continue
            reached.add(at)
            p = enc.parts.get(at)
            if p is not None:
                stack.extend(s.wcid for s in p.spawns if not s.treasure and not s.placeholder)

    def grow(top):
        # depth first, iteratively: a chain longer than Python's recursion limit
        # is still only a chain
        stack = [(top, frozenset([top.wcid]))]
        while stack:
            node, path = stack.pop()
            enc.nodes += 1
            enc.depth = max(enc.depth, node.depth)
            p = enc.parts.get(node.wcid)
            if p is None:
                node.missing = True
                continue
            later = []
            for s in p.spawns:
                if s.treasure or s.placeholder:
                    continue
                child = Node(s.wcid, s, depth=node.depth + 1)
                node.children.append(child)
                if enc.nodes + len(stack) + len(later) >= MAX_NODES:
                    child.cut = True
                elif s.wcid in path:
                    child.cycle = True
                else:
                    later.append((child, path | {s.wcid}))
            stack.extend(reversed(later))

    for w in roots:
        reach(w)
    for w in sorted(enc.parts):
        if enc.parts[w].is_generator and w not in reached:
            roots.append(w)
            reach(w)
    for w in roots:
        n = Node(w)
        enc.roots.append(n)
        grow(n)
    enc.loose = [w for w in sorted(enc.parts)
                 if not enc.parts[w].is_generator and w not in enc.spawned_by]
    return enc.roots


def walk(nodes):
    """Every node under these, depth first."""
    stack = list(reversed(nodes))
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n.children))


def counts(enc, findings=None):
    """The figures `tools/check encounter.py` prints."""
    gens = [p for p in enc.parts.values() if p.is_generator]
    out = {
        "files": enc.files,
        "weenies": len(enc.parts),
        "generators": len(gens),
        "roots": len(enc.roots),
        "deepest tree": enc.depth,
        "events": len(enc.events),
        "event files": len({d.path for d in enc.events_read}),
        "generators bound to an event": sum(1 for p in gens if p.bound),
        "signals": len(enc.signals),
        "signals sent": sum(1 for s in enc.signals.values() if s.senders),
        "signals heard": sum(1 for s in enc.signals.values() if s.hearers),
        "unread files": len(enc.unread),
    }
    if findings is not None:
        by = {}
        for f in findings:
            by[f.kind] = by.get(f.kind, 0) + 1
        out["findings"] = by
    return out
