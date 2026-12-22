"""Quests as small graphs: the rules under the Encounters panel's quest builder. No Qt.

His earlier words for
the tab: "NPC, quest creature, quest item, reward item as nodes; dialogue and quest
stamps edited on the right; an SQL viewer".

Every mechanic used is from `core/npcaction.py`'s docstring (read at `aadedb3`), the
Encounters notes, or read here in ACEmulator/ACE @ aadedb3 (paths under
`Source/ACE.Server/`): a Creature reads three kill quest strings, KillQuest (45),
KillQuest2 (49) and KillQuest3 (50), each the same way (`WorldObjects/Creature_Death.cs:
44-49`); a Death set runs on the last damager, or a pet's owner, alone
(`WorldObjects/Managers/EmoteManager.cs:1998-2007`); the classes that are Creatures are
Creature, Vendor, Cow, GamePiece, Pet and CombatPet (`Factories/WorldObjectFactory.cs:
49-58, 69-70, 127-130`; `Vendor.cs:27`, `Cow.cs:7`, `GamePiece.cs:11`, `Pet.cs:23`,
`CombatPet.cs:13`); an item's `Quest` string (33) is checked and stamped when it is
picked up only when it has a GeneratorId or lies on a corpse not the player's own
(`WorldObjects/Player_Inventory.cs:1249-1263`, then `EmoteManager.cs:2021-2040`: not
stamped yet or solvable again, it is stamped; else the pick-up is refused "solved too
recently" or "too many times", `Managers/QuestManager.cs:558-575`); a creature's
create-list row of destination ContainTreasure with shade 1 is made as it dies and put
on its corpse (`Creature_Death.cs:688-705`, `Creature_Equipment.cs:636-679`, the
Encounters notes' drop).

**The graph** (`QuestGraph`). One quest is one quest name - the NPC's - with its rows
and the boxes it joins. Boxes are weenies by WCID, of four kinds: NPC, CREATURE (to
kill), ITEM (to bring) and REWARD (given). Links, as the survey of base ACE's 3,840
quests named them (`Link`): HANDIN item -> NPC (the NPC's Refuse set for that WCID),
REWARD NPC -> item (its Give action), KILLS creature -> NPC (the creature's kill quest
string, the NPC's counter), MARK creature -> NPC (a boss's Death set stamping the flag
the NPC tests) or between two weenies sharing a name in a quest that is not in the
format, DROP creature -> item (a create-list row on its corpse) and TIMER item -> NPC
(the item's own `Quest` string, its pick-up timer). The shapes built, by the survey's
letters: I talk flag (`TALK_FLAG`, `npcaction.TALK_TO`), G hand-in with a flag
(`HAND_IN`, `npcaction.BRING`), D fetch a drop and hand it in (`FETCH`, BRING with
droppers or the item's timer), A kill N and return (`KILL_TASK`, `npcaction.KILL`), H boss
kill flag (`BOSS_FLAG`, `npcaction.BOSS`). What the tab edits is the graph's own state:
`npc`, `does` (the NPC's description, `npcaction.blank`'s shape, mode QUEST), `creatures`
(each carries the kill counter, or each boss's Death set stamps the flag), `droppers`
(each drops the item) and `item_timer` (the item carries `<Quest>Pickup`); `links_of`,
`rows_of`, `shape_of` and `boxes_of` work the rest out from them.

**What each side gets** (`plan`): the NPC exactly what `npcaction.build` writes
(`npcaction.apply`, after `npcaction.unapply` of what it had); a creature of a kill task
its first free kill quest string (KillQuest, then 2, then 3; one already naming the
counter is left; a creature with three others is refused: ACE reads no fourth); a
boss StampQuest of the flag at the end of each of its Death sets, or a new Death set
of probability 1 holding it (`draft.add_actions`, Encounters' rule); a dropper a
ContainTreasure row of shade 1 for the item, after a "nothing" row closing a rolled set
left open above it (Encounters' `add_drop`, with `close`), so it always drops; an item
with a timer `Quest` (33) = `<Quest>Pickup`, its row (hours x 3600, -1) or (0, 1) as the
quest's own. An item with a timer that stacks is made unable to stack (MaxStackSize 1,
`unstack`), since one joining a stack is never checked against the timer
("An item that stacks" below), and a plain line under "What will be written" says so. A
vendor (weenie type Vendor) is given no quest: `plan` refuses one, replacing or adding
(`is_vendor`). Over an NPC whose quest reads in the wide format a new
quest keeps its kind; `kinds_kept` says which kinds could never be saved. Hand-in and reward items are named by the NPC and never edited, so never
copied. Removing a link or a box is planning the graph without it: the rows the old
graph added are taken off (a counter string, the flag's actions and a Death set they
leave empty, every ContainTreasure row of that creature for that item, the item's
timer string when it is this quest's) and nothing else is touched; quest files are
never deleted.

**ACE's own.** A box whose weenie must change and is not a project file is copied
first, as Encounters copies (`copies.read_source` of its base ACE library entry,
`Weenie.retarget`, the class name `<WCID>-<Name>`, the file `<WCID> <Name>.sql` in the
folder `folder_of(kind)` gives), under `next_free(kind, taken)`; every WCID in the graph
then names the copy (`Plan.graph`, `Plan.copies`). The project's own weenies are edited
in place; one whose file would not come back byte for byte when read and written
unchanged says so in its change, as the Encounters draft asks.

**Reading** (`read_project`, `read_weenies`). Each project weenie is parsed with the
toolkit's own parser and kept only as a few facts (`Facts`); the weenies are let go
(a reader that kept every parsed weenie took about 1GB, CLAUDE.md's Traps). Each
Creature-class weenie is read back through `npcaction.describe`; one in the format
(whole, or with its other sets of categories the format never writes) and in QUEST
mode is a quest: its graph's creatures are the project's that carry the counter or
stamp the flag on death, its droppers the project's creatures that drop the item, its
timer whether the item (a project weenie) carries `<Quest>Pickup`. An NPC with player
quest actions that is not in the format is not guessed at: it is one graph,
`fmt == NONE`, its reasons in plain words, every quest name it touches (`names`) and its
links (hand-ins, rewards, the project's weenies sharing a name, kill creatures, drops)
listed so it can be drawn, and `plan` refuses it unless the caller replaces its quest
part (`replace=True`: every set of the categories Use, Refuse, Give, QuestSuccess,
QuestFailure, TestSuccess and TestFailure goes, then the new description) or adds the
quest beside them (`add=True`, "Adding" below). A kill
quest string, boss flag or item timer no project NPC uses is a graph with no NPC, except a stock creature's own
stamp: one a Base ACE creature's own file carries too is no quest of the project, so no graph
(`_base_stamps`).
`read_project` never raises on a file: what does not parse is in `Reading.unread`.

**Adding**.
`plan(..., add=True)` writes the quest beside an NPC's own sets: every set, row and
property it has stays where it is, and it gains exactly the sets `npcaction.build` gives,
after its own (`Plan.kept`); a property the quest sets that the NPC has with another
value stays as the NPC has it, said in a warning (`kept_props`). Nothing that would
clash is added: `clashes` says, in words, which of its sets would meet the quest's and
why (the docstring there cites ACE: one set runs per trigger, so a second click set, a
second set for the same item, a second set of aloud lines in the same stance or a
shared quest name would change what one or the other does), and the plan is refused
with them (`Plan.clashes`); `addable` says which kinds can be added at all. Read back
(`described`), such an NPC is that quest, editable (`fmt` KEPT, "its other emotes are
kept"): the builder's part is found by its quest name and must read whole as `build`
writes it, the rest kept untouched; an edit changes only that part, and removing the
quest takes off exactly what it wrote (but ItemUseable and HeartbeatInterval, which stay,
as ItemUseable already does on the Actions tab).

**Every time** (`npcaction`, "Every time"). The NPC side is `npcaction.build`'s Give set and
AllowGive. A Refuse or Give set of the NPC's own for the same WCID clashes (a Refuse set is looked for first,
`WorldObjects/WorldObject.cs:266-284`; one Give set runs), as does AllowGive false on it or AiAcceptEverything
(the whole stack offered would be taken, `Player_Inventory.cs:3439-3446`); `plan` warns in a plain line that
the NPC is set to accept gifts. The pick-up timer is refused with it (`EVERY_TIMER`): the timer's row copies
the quest's wait, and with none it would be (0, 1), one pick-up ever. With "Needs level" too the item carries
the click's mark as its QuestRestriction (string 37, `restriction_of`): read in ACEmulator/ACE @ 7aab12b,
`Player_Inventory.cs:1204-1213` (`VerifyQuest`, called on a pick-up from the world or another's container,
`:1062`, and on a pick-up to wield, `:1616`) refuses the pick-up, WeenieError ItemRequiresQuestToBePickedUp,
unless the player has that quest (`Managers/QuestManager.cs:94-103, 528-536`). The item is loaded, copied
when it is Base ACE's, and one that stacks made unable to stack as for the timer (a stack merge never calls
`VerifyQuest`: it is called from those two places alone); another QuestRestriction already on the item is
refused; taken off again, when it is this quest's, once the level or "Every time" goes.

**Checks** (`problems`) and warnings in `plan`: in words, each with the quest's name.

**The calls, for the tab** (all pure but `read_project`'s file reads; none needs Qt):

* `read_project(weenie_folders, quest_folders=(), lib=None, on_progress=None,
  should_stop=None, cache_root=None)` -> `Reading` (with a `cache_root`, what each file gave is
  kept there and a file not changed since is not opened: its docstring): `.quests` [QuestGraph] (editable first, then those
  with an NPC, by name), `.boxes` {WCID: Box(wcid, kind, name, where OWN/ACE/MISSING,
  path, fmt, reasons)}, `.facts` {WCID: Facts} of every project weenie, `.rows` {folded
  name: (questevent.Quest, path)} of the project's quest files, `.base_quests` {folded:
  name} of Base ACE's, `.unread` [(path, why)], `.seconds`; `.graph_of(npc)` the NPC's
  graph or None, `.label(wcid)` "Name (WCID)", `.base_name(wcid)`. Run it on a worker:
  every project weenie is parsed (about 0.4ms each, container). `read_weenies(items,
  rows, lib)` is the same over [(path, Weenie)] already parsed.
* `new_quest(npc, kind, name, does=None)` -> QuestGraph; then set `g.does["quest"][...]`
  (the Actions tab's fields: hours, item, count, took, too_few, first, kills, start,
  not_yet, done, again, reward, reward_count, xp), `g.creatures`, `g.droppers`,
  `g.item_timer`. `g.name` is the cleaned name; keep it equal to `g.does["quest"]["name"]`.
* `shape_of(g)` -> TALK_FLAG, HAND_IN, FETCH, KILL_TASK, BOSS_FLAG or OTHER
  (`SHAPE_WORDS` in words); `boxes_of(g)` -> [(WCID, NPC/ITEM/CREATURE/REWARD)], the NPC
  first; `links_of(g)` -> [Link(kind, src, dst, quest, words)]; `rows_of(g)` ->
  [questevent.Quest] it needs; `item_of(g)`, `reward_of(g)`; `other_parts(g, reading)`
  what each quest after the first of an NPC read wide ties in (the graph is the first's).
* `without(g, link)` -> a copy without that link (ValueError for a HANDIN, or a graph
  not in the format); `emptied(g)` -> a copy with the quest gone (the NPC "Talks").
* `plan(g, reading, next_free, folder_of, quests_folder, lookups, replace=False,
  when=None, lib=None, old=None, add=False)` -> Plan: `.refused` [str] (non-empty: write nothing,
  show these), else `.changes` [Change(path, wcid or None, what NEW/CHANGE/SKIP, text,
  before, copy_of, said)], `.copies` {ACE WCID: copy WCID}, `.graph` (as written: show
  this one after saving), `.warnings` [str], `.kept` (the NPC's own sets stay),
  `.clashes` [str] (why adding was refused). Saving is writing each change's `text`
  to its `path` (SKIP: nothing), all of them or none, then `read_project` again; the
  tab writes, never this module. A CHANGE whose file changed on disk since the read
  should be asked about, as the Encounters draft asks (`before` is the text read).
* `clashes(w, does, timer=False, label_of=None, name="")` -> [str] and `addable(w,
  label_of=None, name="")` -> {kind: [str]}: what stops a quest being added beside
  weenie `w`'s own sets; `described(w, rows=None, names=None)` -> npcaction.Described,
  `describe`'s or the added quest's (`.kept`); `set_line(es, label_of=None)` an emote
  set in one short line, its trigger and first words.
* `put_action(npc_w, was, kept, does, built=None, item_timer=False, label_of=None, name="")` -> Put:
  the NPC part of `plan` alone (the old part off, the new on where it stood, `clashes` and
  `kept_props` for a part kept beside the NPC's own sets), on a weenie already parsed; the
  NPC Builder's Actions tab saves an NPC it opened through it (`core/npcopen.py`).
* `problems(reading, graphs=None)` -> [Problem(kind, words, quest, wcids)], kind one of
  NO_START, NO_SOURCE, NO_KILLERS, NO_REWARD, NEVER_STAMPED, ROWS_DIFFER.
* The NPC's own side, for the right-hand pane: `npcaction.describe(weenie, rows)` ->
  Described(does, whole, other, reasons, quest); `npcaction.build(does)` -> Action (its
  `.said` the quest in words, `.missing` why a part is not written yet).

**Not built here**: portals and chests (a later step, his); new weenies made from
nothing (a box takes a weenie of the project or Base ACE); quest bits, fellowship
marks, several items handed in at once, level or skill gates, and the other shapes of
the survey (an NPC using them is drawn, not in the format); the item a fetch quest asks
for placed under a generator (only a creature's drop is written).
"""
import copy
import dataclasses
import hashlib
import marshal
import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from ..counting import counted
from .. import filecache
from .. import npcaction as D
from .. import readfile
from .. import questevent as qe
from ..enums._generated import ENUMS
from ..projects import weenie_kind
from ..weenie import backslash, sqlread
from ..weenie.index import cache_path_for, facts_of as facts_of_raw
from ..weenie.identity import filename_for, suggest_class_name
from ..weenie.emotescript import ace_order, parse, render, same_action
from ..weenie.identity import safe_filename
from ..weenie.sqlwrite import WeenieWriter
from . import draft as DR
from . import model as M

# boxes
NPC, CREATURE, ITEM, REWARD = "npc", "creature", "item", "reward"
# links
HANDIN, GIVES, KILLS, MARK, DROP, TIMER = "handin", "reward", "kill", "mark", "drop", "timer"
FINISH = "finish"                   # the giver -> the NPC that finishes the quest ("A second NPC")
# shapes (the survey's letters)
TALK_FLAG, HAND_IN, FETCH, KILL_TASK, BOSS_FLAG, OTHER = "I", "G", "D", "A", "H", "other"
SHAPE_WORDS = {TALK_FLAG: "Talk to the NPC", HAND_IN: "Hand in an item", FETCH: "Fetch a drop and hand it in",
               KILL_TASK: "Kill some creatures and return", BOSS_FLAG: "Kill the boss and return",
               OTHER: "Not in the builder's format"}
# a quest's kind in the Quest builder's words: the Explorer's Quests rows and the builder's list (`shape_of`)
KIND_WORDS = {TALK_FLAG: "Talk to me", HAND_IN: "Bring me an item", FETCH: "Bring me an item",
              KILL_TASK: "Kill creatures", BOSS_FLAG: "Kill the boss", OTHER: "not in the builder's format"}
# the kinds a new quest may take, in the Actions tab's words (the quest form's and the New quest window's)
QUEST_KINDS = ((D.BRING, "Bring me an item"), (D.TALK_TO, "Talk to me"), (D.KILL, "Kill creatures"),
               (D.BOSS, "Kill the boss"))
# how a graph read (npcaction.describe; KEPT: `described`, the quest beside the NPC's own sets)
FULL, PART, KEPT, NONE = "full", "part", "kept", "none"
# where a box's weenie is
OWN, ACE, MISSING = "project", "ace", "missing"
# a change
NEW, CHANGE, SKIP = "new", "change", "skip"

_ET = ENUMS["EmoteType"]
_PS = ENUMS["PropertyString"]
_WT = ENUMS["WeenieType"]
CREATURE_TYPES = M.CREATURE_TYPES          # the one definition of a creature by weenie type (`model.py`)
KILL_SLOTS = (_PS["KillQuest"], _PS["KillQuest2"], _PS["KillQuest3"])         # 45, 49, 50
QUEST_STRING, RESTRICTION = _PS["Quest"], _PS["QuestRestriction"]           # 33, 37
DEATH = ENUMS["EmoteCategory"]["Death"]                                      # 3
GIVE_SET = ENUMS["EmoteCategory"]["Give"]                                    # 6
CONTAIN_TREASURE = ENUMS["DestinationType"]["ContainTreasure"]               # 9
# what replacing a quest part takes off an NPC that is not in the format
QUEST_PART = frozenset((D.C_USE, D.C_REFUSE, GIVE_SET, D.C_QSUCCESS, D.C_QFAILURE, D.C_TSUCCESS, D.C_TFAILURE))
# a branch: a set run by the name an action asks (EmoteManager.cs:1524-1527)
BRANCHES = frozenset((D.C_QSUCCESS, D.C_QFAILURE, D.C_TSUCCESS, D.C_TFAILURE))
AI_ACCEPT_EVERYTHING = ENUMS["PropertyBool"]["AiAcceptEverything"]          # 79
# every action that asks, writes or erases a name: the player's quests, the NPC's own marks, InqOwnsItems' test
NAMED = frozenset(v for k, v in _ET.items() if "Quest" in k) | {_ET["InqOwnsItems"]}
SAID_LENGTH = 40            # a set's first words in `set_line`, cut with "…" past this
KEPT_LINE = "Its other emotes are kept."
# player quest actions (never the NPC's own My* marks): what tests a name and what writes one
TESTS = frozenset(_ET[n] for n in ("InqQuest", "InqQuestSolves", "InqQuestBitsOn", "InqQuestBitsOff",
                                   "InqFellowQuest", "UpdateQuest", "UpdateFellowQuest"))
WRITES = frozenset(_ET[n] for n in ("StampQuest", "UpdateQuest", "SetQuestCompletions", "IncrementQuest",
                                    "DecrementQuest", "SetQuestBitsOn", "SetQuestBitsOff", "StampFellowQuest",
                                    "UpdateFellowQuest"))
ERASES = frozenset((_ET["EraseQuest"],))


def quest_of(text):
    """The quest a message names: everything from the first "@" is a label
    (`QuestManager.cs:494-504`)."""
    return str(text or "").split("@", 1)[0]


def fold(name):
    """How ACE tells two quest names apart: ignoring case (`CharacterExtensions.cs:360-371`)."""
    return quest_of(name).casefold()


def pickup_name(name):
    """The quest an item to fetch carries as its own pick-up timer (base ACE's names
    for these end in "Pickup": 261 rows)."""
    return name + "Pickup" if name else ""


# ---- an item that stacks, and its pick-up timer -----------------------------------------
#
# Read in ACEmulator/ACE @ aadedb3, paths under
# `Source/ACE.Server/`:
# * the timer is checked only where an item is put into a container or wielded - `VerifyQuest`
#   (`WorldObjects/Player_Inventory.cs:1202-1265`), called from the put-in-container handler
#   (`:1060`) and the get-and-wield handler (`:1613`);
# * joining a stack goes through `HandleActionStackableMerge` (`:2858-3079`), which never calls
#   it; it refuses unless both objects are of class Stackable (`:2917-2933`; the classes of
#   weenie types Stackable, Ammunition, Coin, CraftTool, Food, Gem, Missile and SpellComponent,
#   `Factories/WorldObjectFactory.cs:59-90, 137-138`, `ACE.Entity/Models/WeenieExtensions.cs:
#   151-167`), refuses a target already at its MaxStackSize (`:2951`) and a merge past it
#   (`:2967`, `Container.cs:483-493`; `:3097`, `:3147`); a Stackable with no MaxStackSize gets 1
#   (`WorldObjects/Stackable.cs:31-32`). So a copy with MaxStackSize 1 never joins a stack and
#   every pick-up goes through the checked handlers;
# * nothing else joins stacks on a player: `Container.TryAddToInventory` adds the object as it
#   is (`Container.cs:499-583`), `MergeAllStackables` runs only on a house's slumlord
#   (`Player_House.cs:293`), and splitting needs a stack of more than one (`:2312`, `:2514`);
# * the hand-in counts every one the player holds, whatever the stacks (`InqOwnsItems`,
#   `Managers/EmoteManager.cs:580-594`), and `TakeItems` takes the number asked across them
#   (`EmoteManager.cs:1297-1317`, `Player_Inventory.cs:149-166`), so "bring N" still works;
# * with MaxStackSize 1 a Stackable keeps its own Value and EncumbranceVal (`Stackable.cs:58-62`
#   recomputes them only above 1), so a weenie written with a StackSize above 1 is written as
#   one, at its unit value and burden.
# A player can still be handed one by another player (giving and trading never ask the timer):
# that is so for any quest item, stacking or not.
STACKING_TYPES = frozenset(_WT[n] for n in ("Stackable", "Ammunition", "Coin", "CraftTool", "Food", "Gem",
                                            "Missile", "SpellComponent"))
_PI = ENUMS["PropertyInt"]
MAX_STACK, STACK_SIZE, UNIT_BURDEN, UNIT_VALUE, BURDEN, VALUE = (
    _PI["MaxStackSize"], _PI["StackSize"], _PI["StackUnitEncumbrance"], _PI["StackUnitValue"],
    _PI["EncumbranceVal"], _PI["Value"])                                     # 11, 12, 13, 15, 5, 19
UNSTACK_RESTRICTION_SAID = ("Made unable to stack (MaxStackSize 1), so its QuestRestriction is checked on every one "
                            "picked up: one joining a stack is never checked.")
EVERY_TIMER = ("The pick-up timer is not written with \"Every time\": the timer copies the quest's wait, and an "
               "\"Every time\" quest has none, so its row would let a player pick the item up once only. Untick "
               "the timer, or pick Never or After.")
UNSTACK_SAID = ("Made unable to stack (MaxStackSize 1), so its pick-up timer is checked on every one picked up: "
                "one joining a stack is never checked.")


def stacks(w):
    """Whether weenie `w` joins stacks in ACE: a class Stackable with a MaxStackSize above 1."""
    return int(w.type or 0) in STACKING_TYPES and int(DR.get_prop(w, DR.INT, MAX_STACK) or 1) > 1


def unstack(w):
    """`w` made unable to stack: MaxStackSize 1, and a StackSize above 1 made one, at its unit
    value and burden where it has them."""
    DR.set_prop(w, DR.INT, MAX_STACK, 1)
    if int(DR.get_prop(w, DR.INT, STACK_SIZE) or 1) > 1:
        DR.set_prop(w, DR.INT, STACK_SIZE, 1)
        for unit, whole in ((UNIT_VALUE, VALUE), (UNIT_BURDEN, BURDEN)):
            v = DR.get_prop(w, DR.INT, unit)
            if v is not None:
                DR.set_prop(w, DR.INT, whole, v)


def is_vendor(w):
    """Whether weenie `w` is a vendor: ACE makes weenie type Vendor (12) a Vendor
    (`Factories/WorldObjectFactory.cs:57-58, 174-175`), and only a Vendor opens a shop.
    Every vendor is refused a quest at the first step, and never offered Replace."""
    return w is not None and int(w.type or 0) == D.VENDOR


def shop_words(label):
    return f"{label} runs a shop: a shop gives no quest (the NPC tab's Actions says so too)."


def kinds_kept(does):
    """{kind: [why it cannot be saved]} for a new quest over an NPC whose quest reads as
    `does`: a quest read in the wide format keeps its kind (`npcaction._apply_view` refuses
    "Its kind of quest is not changed here"), so every other kind could never be saved. {} when nothing is read or any kind can be written."""
    if does is None or does.get("mode") != D.QUEST:
        return {}
    out = {}
    for kind in (D.BRING, D.TALK_TO, D.KILL, D.BOSS):
        name = D.quest_name(does["quest"].get("name")) or "KindProbe"      # a name that cannot be refused
        why = D.build(new_quest(0, kind, name, does).does).blocked
        if why:
            out[kind] = list(why)
    return out


# ---- the graph ------------------------------------------------------------------------

@dataclass
class Link:
    """One tie between two boxes: `kind` one of HANDIN, GIVES, KILLS, MARK, DROP, TIMER;
    `src` and `dst` WCIDs (as the module docstring draws them); `quest` the name it is
    tied by ("" for a WCID tie); `words` the tie in plain words."""
    kind: str
    src: int
    dst: int
    quest: str = ""
    words: str = ""


@dataclass
class QuestGraph:
    """One quest (module docstring). Editable: `npc`, `does`, `creatures`, `droppers`,
    `item_timer`. Read only: `fmt` (FULL, PART or NONE), `reasons` (why it is not FULL,
    in words), `names` (every quest name it touches; for one in the format its own
    rows' names), `found` ({name: core.questevent.Quest} rows the project or Base ACE
    has for them), and for one not in the format its `stored` links."""
    name: str = ""
    npc: int = None
    does: dict = None
    creatures: list = field(default_factory=list)
    droppers: list = field(default_factory=list)
    item_timer: bool = False
    fmt: str = FULL
    reasons: list = field(default_factory=list)
    why: str = ""                  # a quest in lists: why not as steps (`lists_why`)
    names: list = field(default_factory=list)
    found: dict = field(default_factory=dict)
    stored: list = field(default_factory=list)
    finisher_does: dict = None      # the second NPC's own description (its click lines, aloud) as read; None: none
    finisher_kept: bool = False     # the second NPC's part was read beside its own sets (KEPT)

    @property
    def finisher(self):
        """The NPC that finishes the quest ("A second NPC"), or None: the giver finishes it."""
        v = int((self.does or {}).get("quest", {}).get("finisher") or 0)
        return v if v > 0 else None

    @property
    def editable(self):
        return self.does is not None

    @property
    def kind(self):
        return (self.does or {}).get("quest", {}).get("kind")


def new_quest(npc, kind, name, does=None):
    """A new quest given by NPC `npc`: `kind` one of npcaction BRING, TALK_TO, KILL, BOSS,
    `name` cleaned to one CamelCase word (`npcaction.quest_name`); `does` the NPC's
    description so far (its click lines and aloud kept), else a blank one."""
    d = copy.deepcopy(does) if does is not None else D.blank()
    d["mode"] = D.QUEST
    d["quest"]["kind"] = kind
    d["quest"]["name"] = D.quest_name(name)
    return QuestGraph(name=d["quest"]["name"], npc=npc, does=d)


def shape_of(g):
    if g.does is None:
        return OTHER
    k = g.kind
    if k == D.TALK_TO:
        return TALK_FLAG
    if k == D.BRING:
        return FETCH if (g.droppers or g.item_timer) else HAND_IN
    return {D.KILL: KILL_TASK, D.BOSS: BOSS_FLAG}.get(k, OTHER)


def _q(g):
    return (g.does or {}).get("quest", {})


def item_of(g):
    """The item to bring (0 for none)."""
    return int(_q(g).get("item") or 0) if g.kind == D.BRING else 0


def reward_of(g):
    return int(_q(g).get("reward") or 0)


def restriction_of(g):
    """The mark the item to bring carries as its QuestRestriction (string 37), or "": a quest "Every time" with
    "Needs level" (`npcaction.accepted_name`; module docstring, "Every time")."""
    q = _q(g)
    if g.does is None or g.does.get("wide") or not D.every_of(q) or D.level_of(q) is None:
        return ""
    return D.accepted_name(D.quest_name(q.get("name")))


def links_of(g):
    """Every link the graph draws (module docstring)."""
    if g.does is None:
        return list(g.stored)
    name, npc, out = g.name, g.npc, []
    item, reward = item_of(g), reward_of(g)
    if item:
        out.append(Link(HANDIN, item, npc, "", "handed in"))
        if g.item_timer:
            out.append(Link(TIMER, item, npc, pickup_name(name), "its pick-up timer"))
        out += [Link(DROP, c, item, "", "drops it on death") for c in g.droppers]
    if g.finisher:
        out.append(Link(FINISH, npc, g.finisher, D.started_name(name), "finishes the quest"))
        npc = g.finisher                     # the NPC that checks the task and gives the reward ("A second NPC")
    if g.kind == D.KILL:
        out += [Link(KILLS, c, npc, D.counter_of(g.does), "counts as a kill") for c in g.creatures]
    elif g.kind == D.BOSS:
        out += [Link(MARK, c, npc, D.flag_of(g.does), "its death marks the killer") for c in g.creatures]
    if reward:
        out.append(Link(GIVES, npc, reward, "", "given as the reward"))
    return out


def other_parts(g, reading=None):
    """For an NPC read wide with several quests (`npcaction`, "The wide format"), what each
    quest after the first ties in - the graph itself is the first's: [(k, its quest name,
    [Link])], k counted from 0, each Link as `links_of` makes them: the item handed in
    (HANDIN), each item its replies give (GIVES), and from `reading` the project's
    creatures carrying its counter (KILLS) or whose death stamps its flag (MARK), by the
    names as written. [] for any other graph."""
    if g.does is None or not g.does.get("wide"):
        return []
    out = []
    facts = reading.facts.values() if reading is not None else ()
    for k, part in enumerate(g.does["wide"]["parts"][1:], 1):
        name = part["names"].get("quest", "")
        links = []
        if part["trigger"] in (D.C_REFUSE, GIVE_SET) and int(part.get("item") or 0):
            links.append(Link(HANDIN, int(part["item"]), g.npc, "", "handed in"))
        given = []
        for s in part["sets"]:
            for a in s["actions"]:
                w = int(a.get("weenie_Class_Id") or 0)
                if a.get("type") == D.A_GIVE and w and w not in given:
                    given.append(w)
        links += [Link(GIVES, g.npc, w, "", "given") for w in given]
        counter, flag = part["names"].get("counter"), part["names"].get("flag")
        for f in sorted(facts, key=lambda f: f.wcid):
            if counter and any(fold(x) == fold(counter) for x in f.kill_quests):
                links.append(Link(KILLS, f.wcid, g.npc, counter, "counts as a kill"))
            if flag and any(fold(x) == fold(flag) for x in f.death_stamps):
                links.append(Link(MARK, f.wcid, g.npc, flag, "its death marks the killer"))
        out.append((k, name, links))
    return out


def boxes_of(g):
    """[(WCID, box kind)] of every box the graph joins, the NPC first."""
    out = [(g.npc, NPC)] if g.npc else []
    if g.does is None:
        seen = {g.npc}
        for ln in g.stored:
            for w, k in ((ln.src, _src_kind(ln)), (ln.dst, _dst_kind(ln))):
                if w and w not in seen:
                    seen.add(w)
                    out.append((w, k))
        return out
    if g.finisher:
        out.append((g.finisher, NPC))
    if item_of(g):
        out.append((item_of(g), ITEM))
    out += [(c, CREATURE) for c in dict.fromkeys(list(g.creatures) + list(g.droppers))]
    if reward_of(g):
        out.append((reward_of(g), REWARD))
    return out


def _src_kind(ln):
    return {HANDIN: ITEM, TIMER: ITEM, GIVES: NPC, KILLS: CREATURE, DROP: CREATURE}.get(ln.kind, NPC)


def _dst_kind(ln):
    return {GIVES: REWARD, DROP: ITEM}.get(ln.kind, NPC)


def rows_of(g):
    """The quest rows the graph needs ([core.questevent.Quest]): the NPC's, as
    `npcaction.build` makes them, and the item's timer row when it has one."""
    if g.does is None:
        return []
    rows = list(D.build(g.does).quests)
    if g.item_timer and item_of(g):
        h = int(_q(g).get("hours") or 0)
        rows.append(qe.Quest(name=pickup_name(g.name), min_delta=h * 3600, max_solves=-1) if h > 0
                    else qe.Quest(name=pickup_name(g.name), min_delta=0, max_solves=1))
    return rows


def without(g, link):
    """The graph with one link taken out (for `plan`, which then takes its rows off).
    A HANDIN is the quest itself and cannot go alone: ValueError."""
    g2 = copy.deepcopy(g)
    if g.does is None:
        raise ValueError("This quest is not in the builder's format: nothing of it is changed here.")
    if link.kind == HANDIN:
        raise ValueError("The item handed in is the quest itself: remove the quest, or pick another item.")
    if link.kind == GIVES:
        g2.does["quest"]["reward"] = 0
    elif link.kind in (KILLS, MARK):
        g2.creatures = [c for c in g2.creatures if c != link.src]
    elif link.kind == DROP:
        g2.droppers = [c for c in g2.droppers if c != link.src]
    elif link.kind == TIMER:
        g2.item_timer = False
    elif link.kind == FINISH:                     # the giver finishes it again ("A second NPC")
        g2.does["quest"]["finisher"] = 0
    return g2


def emptied(g):
    """The graph with its quest removed: the NPC keeps its click lines and what it says
    aloud (a "Talks" NPC), every other side loses this quest's rows."""
    g2 = copy.deepcopy(g)
    if g2.does is not None:
        g2.does["mode"] = D.TALK
    g2.creatures, g2.droppers, g2.item_timer = [], [], False
    return g2


# ---- reading -----------------------------------------------------------------------------

@dataclass
class Facts:
    """What the reader keeps of one weenie: no parsed file. Names are as written; a
    dict keyed by `fold`."""
    wcid: int
    name: str = ""
    wtype: int = 0
    path: str = ""
    tests: dict = field(default_factory=dict)
    writes: dict = field(default_factory=dict)
    kill_quests: list = field(default_factory=list)
    death_stamps: list = field(default_factory=list)
    item_quest: str = ""
    restriction: str = ""
    handins: list = field(default_factory=list)       # Give and Refuse sets' WCIDs
    gives: list = field(default_factory=list)         # Give actions' WCIDs
    drops: list = field(default_factory=list)         # create-list rows made on its corpse
    generates: list = field(default_factory=list)     # generator rows
    talks: bool = False                               # a player quest action in a set that is not Death
    icon: int = None                                  # its Icon (DID 8), for the canvas's boxes
    described: object = None                          # npcaction.Described, for a Creature with emote sets

    @property
    def creature(self):
        return self.wtype in CREATURE_TYPES

    @property
    def quest_npc(self):
        """A Creature with a player quest action in an emote set that is not its Death set
        (a boss's stamp on death makes it a quest creature, not a quest NPC)."""
        return self.creature and self.talks


def _string(w, type_id):
    return next((r.get("value") for r in w.rows("weenie_properties_string") if r.get("type") == type_id), None)


def facts_of(w, path="", rows=None):
    """A parsed weenie's Facts. `rows` {folded name: Quest} for `npcaction.describe`."""
    f = Facts(wcid=int(w.class_id or 0), name=w.name or "", wtype=int(w.type or 0), path=path or "")
    f.icon = next((r.get("value") for r in w.rows("weenie_properties_d_i_d") if r.get("type") == M.ICON), None)
    for es in w.emotes:
        cat = es.fields.get("category")
        if cat in (D.C_REFUSE, GIVE_SET) and es.fields.get("weenie_Class_Id"):
            f.handins.append(int(es.fields["weenie_Class_Id"]))
        for a in es.actions:
            t, msg = a.get("type"), a.get("message")
            if t in TESTS and msg:
                f.tests.setdefault(fold(msg), quest_of(msg))
            if msg and cat != DEATH and (t in TESTS or t in WRITES or t in ERASES):
                f.talks = True
            if t in WRITES and msg:
                f.writes.setdefault(fold(msg), quest_of(msg))
                if cat == DEATH and t == _ET["StampQuest"]:
                    f.death_stamps.append(quest_of(msg))
            if t == D.A_GIVE and a.get("weenie_Class_Id"):
                f.gives.append(int(a["weenie_Class_Id"]))
    for slot in KILL_SLOTS:
        v = _string(w, slot)
        if v:
            f.kill_quests.append(v)
            f.writes.setdefault(fold(v), quest_of(v))
    f.item_quest = _string(w, QUEST_STRING) or ""
    if f.item_quest:
        f.writes.setdefault(fold(f.item_quest), quest_of(f.item_quest))
    f.restriction = _string(w, RESTRICTION) or ""
    if f.restriction:
        f.tests.setdefault(fold(f.restriction), quest_of(f.restriction))
    f.drops = [int(r.get("weenie_Class_Id") or 0) for r in w.rows(M.CREATE_LIST)
               if M.on_corpse(r.get("destination_Type")) and r.get("weenie_Class_Id")]
    f.generates = [int(r.get("weenie_Class_Id") or 0) for r in w.rows(DR.GENERATOR) if r.get("weenie_Class_Id")]
    if f.creature and w.emotes:
        f.described = described(w, rows)
    return f


@dataclass
class Box:
    """A box's weenie: `where` OWN (a project file at `path`), ACE (Base ACE has it) or
    MISSING; `fmt` how its quest read (an NPC's), `reasons` why not FULL."""
    wcid: int
    kind: str
    name: str = ""
    where: str = MISSING
    path: str = ""
    fmt: str = ""
    reasons: list = field(default_factory=list)


@dataclass
class Reading:
    """A project's quests. `quests` [QuestGraph], editable ones first, then by name;
    `boxes` {WCID: Box} of every box any graph joins; `facts` {WCID: Facts} of every
    project weenie; `rows` {folded name: (Quest, path)} of the project's quest files;
    `base_quests` {folded name: name} of Base ACE's quest rows ({} without the library);
    `unread` [(path, why)]; `landblocks` [path] of the landblock files set aside (the Landblock
    editor's, as the Complex Encounter page sets them aside, not unread); `events` [path] of the
    event files set aside (Quests and events', told by the Complex Encounter reader's test);
    `others` [(path, what)] of the files of other tables (a recipe, a treasure table; the Complex
    Encounter reader's `other_file_kind`), passed over and named as what they are, not unread;
    `seconds` the read's time."""
    quests: list = field(default_factory=list)
    boxes: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    rows: dict = field(default_factory=dict)
    base_quests: dict = field(default_factory=dict)
    unread: list = field(default_factory=list)
    landblocks: list = field(default_factory=list)
    events: list = field(default_factory=list)
    others: list = field(default_factory=list)
    seconds: float = 0.0
    _lib: object = None
    _lib_names: dict = None
    stubs: dict = field(default_factory=dict)       # {WCID: name} of the project's blank placeholders (the page fills it)

    def graph_of(self, npc):
        """The quest graph of this NPC (one in the format has one), or None."""
        return next((g for g in self.quests if g.npc == npc), None)

    def path_of(self, wcid):
        f = self.facts.get(wcid)
        return f.path if f else ""

    def base_name(self, wcid):
        """A Base ACE weenie's name, or "" (the library's list, read once, no text)."""
        if self._lib is None:
            return ""
        if self._lib_names is None:
            self._lib_names = dict(self._lib.list("weenies"))
        return self._lib_names.get(int(wcid), "")

    def name_of(self, wcid):
        """The name of a project weenie, else of a blank placeholder of the project (its file is no
        weenie yet, so a project's `facts` lack it; it hides Base ACE's of the number), else Base ACE's."""
        f = self.facts.get(wcid)
        if f:
            return f.name
        return self.stubs.get(wcid) or self.base_name(wcid)

    def is_stub(self, wcid):
        """Whether `wcid` is a blank placeholder of the project and no weenie file yet."""
        return wcid not in self.facts and wcid in self.stubs

    def stub_words(self, wcid):
        """What to do about a blank placeholder a quest uses."""
        who = " ".join(str(t) for t in (wcid, self.stubs.get(wcid, "")) if t)
        return (f"{who} is still a blank placeholder: open it, change something and Save to make its weenie "
                f"file, then save the quest.")

    def label(self, wcid):
        name = self.name_of(wcid)
        return f"{name} ({wcid})" if name else f"WCID {wcid}"


def read_quest_rows(folders, cache=None, raws=None):
    """{folded name: (Quest, path)} of every quest file under the folders, and [(path,
    why)] of the files that are not one quest row. `cache` a `_Kept` (`read_project`'s): a
    file not changed since is not opened; `raws` {path: text as read} to fill with the files
    opened here that the weenie read will want too, so that it opens none of them again."""
    rows, bad = {}, []
    for folder, path in M._files_by_folder([f for f in folders if f and os.path.isdir(f)]):
        got = cache.get(folder, path) if cache is not None else None
        if got is None:
            try:
                raw = readfile.read_text(path)
            except (OSError, UnicodeDecodeError) as err:
                got = (_BAD, str(err), isinstance(err, UnicodeDecodeError))
            else:
                if raws is not None and path in raws:
                    raws[path] = raw
                try:                    # read as text mode reads it: every line end made \n
                    got = (_ROW, astuple_quest(qe.read_quest(raw.replace("\r\n", "\n").replace("\r", "\n"))), True)
                except qe.RowError as err:
                    got = (_BAD, str(err), True)
            if cache is not None and got[2]:          # one that would not open is tried again
                cache.put(folder, path, got[:2])
        if got[0] == _BAD:
            bad.append((path, got[1]))
            continue
        q = qe.Quest(*got[1])
        rows.setdefault(q.name.casefold(), (q, path))
    return rows, bad


def astuple_quest(q):
    """A Quest as a tuple of its fields (what the cache keeps, and what a weenie's facts are
    checked against), or None."""
    return None if q is None else tuple(getattr(q, f.name) for f in dataclasses.fields(qe.Quest))


def base_quest_rows(lib):
    """{folded name: Quest} of every quest row in the Base ACE library."""
    out = {}
    for key, data in lib.each("quests"):
        try:
            q = qe.read_quest(data.decode("utf-8-sig"))
        except (UnicodeDecodeError, qe.RowError):
            continue
        out[q.name.casefold()] = q
    return out


# ---- what a file gave, kept on disk (`read_project`'s `cache_root`) -------------------------

# Raise it when what `facts_of` or a quest row keeps changes shape or meaning. It starts at 11: these
# files were read and written through the encounter model's own number until this one was, and that
# number was 11, so the files kept then are still read; from here the two numbers move apart.
CACHE_VERSION = 13
_ROW, _BAD, _LAND, _EVENT, _OTHER, _FACTS, _NONE = "row", "bad", "landblock", "event", "other", "facts", "none"


class _Kept:
    """One kind of entry (" quests.bin" for the weenie folders, " quest rows.bin" for the quest
    folders) kept a folder a file beside the other panels' caches, each file's entry under its
    path by its size and mtime (nanoseconds), the whole by `CACHE_VERSION` and the Python version,
    written with `marshal` as the encounter cache is (`model.py`). Never trusted past its key: an
    entry of another shape is read from the file again. Read and written on the read's thread."""

    def __init__(self, folders, cache_root, suffix):
        self.root, self.suffix = cache_root, suffix
        self.old, self.new, self.fresh = {}, {}, set()
        for folder in folders:
            self.old[folder] = filecache.load_bin(self._file(folder), CACHE_VERSION)

    def _file(self, folder):
        return cache_path_for(folder, self.root)[:-5] + self.suffix

    def get(self, folder, path):
        """What the file gave when it had the size and time it has now, or None."""
        try:
            st = os.stat(path)
            kept = self.old[folder].get(path)
            if kept is not None and kept[:2] == [st.st_size, st.st_mtime_ns]:
                got = marshal.loads(kept[2])
                if isinstance(got, tuple) and len(got) >= 2:
                    self.new.setdefault(folder, {})[path] = kept
                    return got
        except (OSError, ValueError, TypeError, EOFError, KeyError):
            pass
        return None

    def put(self, folder, path, got):
        try:
            st = os.stat(path)
            self.new.setdefault(folder, {})[path] = [st.st_size, st.st_mtime_ns, marshal.dumps(got)]
            self.fresh.add(folder)
        except (OSError, ValueError, KeyError):    # a value marshal will not take: not kept
            pass

    def save(self):
        """Each folder's entries, written only when they would say something new."""
        for folder, old in self.old.items():
            entries = self.new.get(folder, {})
            if folder in self.fresh or entries.keys() != old.keys():
                filecache.save_bin(self._file(folder), CACHE_VERSION, entries)


class _Asked(Mapping):
    """The quest rows as `facts_of` sees them, noting what it asked of them: each name looked up
    (and the row it found, or None), whether it asked if there are any, and whether it went
    through them all. A weenie's facts kept on disk are used again only while every answer it
    was given is still the same (`_still`): a quest row changed, added or deleted that it asked
    of reads the weenie again; one it never asked of does not."""

    def __init__(self, rows):
        self._rows, self.names, self.any, self.whole = rows, {}, None, False

    def __getitem__(self, k):
        self.names[k] = astuple_quest(self._rows.get(k))
        return self._rows[k]

    def get(self, k, default=None):
        self.names[k] = astuple_quest(self._rows.get(k))
        return self._rows.get(k, default)

    def __contains__(self, k):
        self.names[k] = astuple_quest(self._rows.get(k))
        return k in self._rows

    def __bool__(self):
        self.any = bool(self._rows)
        return self.any

    def __iter__(self):
        self.whole = True
        return iter(self._rows)

    def __len__(self):
        self.whole = True
        return len(self._rows)

    def deps(self, every):
        """What the answers depended on, as the cache keeps it: [every row's digest or None,
        whether there were any or None, [(name, row tuple or None)]]."""
        return [every if self.whole else None, self.any, sorted(self.names.items())]


def _every_row(rows):
    """Every quest row at once, as a digest: what a weenie that went through them all depends on."""
    return hashlib.sha1(marshal.dumps(sorted((k, astuple_quest(q)) for k, q in rows.items()))).hexdigest()


def _still(deps, rows, every):
    """Whether a kept weenie's answers from the quest rows are what `rows` would give now."""
    whole, any_, names = deps
    if whole is not None and whole != every:
        return False
    if any_ is not None and any_ != bool(rows):
        return False
    return all(astuple_quest(rows.get(k)) == (tuple(q) if q is not None else None) for k, q in names)


_FACT_FIELDS = None


def _pack_facts(f):
    global _FACT_FIELDS
    if _FACT_FIELDS is None:
        _FACT_FIELDS = [x.name for x in dataclasses.fields(Facts)]
    out = [getattr(f, n) for n in _FACT_FIELDS]
    d = f.described
    out[_FACT_FIELDS.index("described")] = None if d is None else \
        tuple(getattr(d, x.name) for x in dataclasses.fields(D.Described))
    return tuple(out)


def _unpack_facts(t):
    f = Facts(*t)
    if f.described is not None:
        f.described = D.Described(*f.described)
    return f


def read_project(weenie_folders, quest_folders=(), lib=None, on_progress=None, should_stop=None,
                 cache_root=None):
    """Read a project's weenie folders and quest folders into a Reading (no widget:
    safe on a worker thread). `lib` the Base ACE library (`core.baselib.open()`), read
    for the names of weenies a project weenie points at and Base ACE's quest names;
    None reads without it. Never raises on a file.

    **Where the work happens:** on the caller's thread, which should be a worker's. With a
    `cache_root` (Explorer ▸ Quests, `core/questfolder.py`, gives the Encounters panel's
    cache folder), what each file gave is kept on disk by its size and time (`_Kept`): a
    quest row, a weenie's Facts with what it asked of the quest rows (`_Asked`), or what the
    file is when it is no weenie (a landblock, event or other table's file, or why it was
    not read), so a read with nothing changed opens no file, and one after a change opens
    only the files changed and the weenies whose facts asked of a quest row that changed. A
    file in a quest folder and a weenie folder both is opened once. How the quests join up
    (`_join`) is worked out each time from the facts, never kept. Without a `cache_root`
    nothing is kept and every file is read, as the Quest tab and the Landblock editor read."""
    import time
    t0 = time.perf_counter()
    files = M._files_by_folder([f for f in weenie_folders if f and os.path.isdir(f)])
    raws = dict.fromkeys(p for _f, p in files) if quest_folders else None
    qcache = _Kept([f for f in quest_folders if f and os.path.isdir(f)], cache_root, " quest rows.bin") \
        if cache_root else None
    rows, bad = read_quest_rows(quest_folders, qcache, raws)
    have = {k: q for k, (q, _p) in rows.items()}
    every = _every_row(have)
    wcache = _Kept([f for f in weenie_folders if f and os.path.isdir(f)], cache_root, " quests.bin") \
        if cache_root else None
    r = _reading(lib)
    skipped, event_files, others = [], [], []
    stopped = False
    for i, (folder, path) in enumerate(files):
        if should_stop is not None and should_stop():
            stopped = True
            break
        if on_progress is not None:
            on_progress(i, len(files))
        got = wcache.get(folder, path) if wcache is not None else None
        if got is not None and got[0] in (_FACTS, _NONE) and not _still(got[2], have, every):
            got = None                              # a quest row it asked of has changed: read again
        if got is None:
            got = _read_one(path, raws.pop(path, None) if raws else None, have, every)
            if wcache is not None and got[-1]:
                wcache.put(folder, path, got[:-1])
        kind, what = got[0], got[1]
        if kind == _LAND:
            skipped.append(path)
        elif kind == _EVENT:
            event_files.append(path)
        elif kind == _OTHER:
            others.append((path, what))
        elif kind == _BAD:
            bad.append((path, what))
        elif kind == _FACTS:
            f = _unpack_facts(what)
            r.facts.setdefault(f.wcid, f)
    if not stopped:
        for c in (qcache, wcache):
            if c is not None:
                c.save()
    _join(r, have)
    r.rows = rows
    r.unread = bad
    r.landblocks = skipped
    r.events = event_files
    r.others = others
    r.seconds = time.perf_counter() - t0
    return r


def _read_one(path, raw, rows, every):
    """What one weenie folder's file gave: (kind, what[, deps], lasting), `lasting` whether it may
    be kept (a file that would not open is tried again). `raw` its text when the quest rows' read
    opened it already."""
    try:
        if raw is not None:                         # as `sqlread.read_text` reads it
            size = os.path.getsize(path)
            if size > sqlread.MAX_FILE_BYTES:
                raise sqlread.SqlParseError(f"file is {size / 1e6:.1f} MB ({size:,} bytes); the limit "
                                            f"is {sqlread.MAX_FILE_BYTES / 1e6:g} MB", path)
            text, newline = raw.replace("\r\n", "\n"), sqlread.detect_newline(raw)
        else:
            text, newline = sqlread.read_text(path)
        if M.is_landblock_file(text):       # the one test the Complex Encounter reader uses
            return _LAND, "", True
        if M.is_event_file(text):           # likewise: an event file is not a weenie that failed
            return _EVENT, "", True
        what = M.other_file_kind(text) if "INSERT INTO `weenie`" not in text else None
        if what:
            return _OTHER, what, True       # a recipe, a treasure table: not a weenie that failed
        w = sqlread.parse(text, path)
        w.newline = newline
    except OSError as err:
        return _BAD, str(getattr(err, "said", None) or err), False
    except (UnicodeDecodeError, sqlread.SqlParseError, ValueError) as err:
        return _BAD, str(getattr(err, "said", None) or err), True
    asked = _Asked(rows)
    try:
        f = facts_of(w, path, asked)
    except Exception:                       # noqa: BLE001 - one odd weenie never ends the read (and is
        return _NONE, None, asked.deps(every), True     # not listed: what `read_weenies` said of it was not kept)
    return _FACTS, _pack_facts(f), asked.deps(every), True


def _reading(lib):
    """An empty Reading with Base ACE's quest names."""
    r = Reading(_lib=lib)
    if lib is not None:
        try:
            r.base_quests = {k.casefold(): k for k, _n in lib.list("quests")}
        except Exception:                          # noqa: BLE001 - a library of another shape reads as none
            r.base_quests = {}
    return r


def read_weenies(items, rows=None, lib=None):
    """A Reading of weenies already parsed: `items` [(path, Weenie)] (each let go as it
    is read), `rows` {folded name: Quest} the NPCs' hours are read from. The
    measurement over all of Base ACE runs this with the library's every weenie."""
    rows = dict(rows or {})
    r = _reading(lib)
    for path, w in items:
        try:
            f = facts_of(w, path, rows)
        except Exception as err:                   # noqa: BLE001 - one odd weenie never ends the read
            r.unread.append((path, f"its quests could not be read ({err})"))
            continue
        r.facts.setdefault(f.wcid, f)
    _join(r, rows)
    return r


def _base_stamps(lib, kills, marks):
    """{(KILLS or MARK, folded stamp)} of the given stamps that some Base ACE creature's own file carries in the
    same place (its kill quest string, its Death set's stamp; compared as `fold` compares, ignoring case). Empty
    without a library, so nothing is left out. Only files whose bytes hold the stamp are parsed, and the answer is
    kept on the library object, so a refresh with no new stamp reads nothing. Runs on the read's thread."""
    if lib is None or not (kills or marks):
        return set()
    try:
        st = os.stat(lib.file)                     # a library file replaced (a Base ACE update) forgets
        mark = (st.st_mtime_ns, st.st_size)
        if lib.__dict__.get("_stamps_mark") != mark:
            lib.__dict__["_stamps_mark"], lib.__dict__["_stamps_seen"] = mark, {}
        kept = lib.__dict__["_stamps_seen"]
        want = {(KILLS, k) for k in kills} | {(MARK, k) for k in marks}
        todo = {x for x in want if x not in kept}
        if todo:
            words = {k: k.encode("utf-8", "replace") for _kind, k in todo}
            found = set()
            for _key, data in lib.each("weenies"):
                low = data.lower()
                if not any(wb in low for wb in words.values()):
                    continue
                try:
                    f = facts_of(sqlread.parse(data.decode("utf-8-sig"), ""), "")
                except Exception:                  # noqa: BLE001 - a file that will not read carries nothing
                    continue
                if not f.creature:
                    continue
                for k in f.kill_quests:
                    found.add((KILLS, fold(k)))
                for k in f.death_stamps:
                    found.add((MARK, fold(k)))
            for x in todo:
                kept[x] = x in found
        return {x for x in want if kept.get(x)}
    except Exception:                              # noqa: BLE001 - a library of another shape lists everything
        return set()


def _join(r, rows):
    facts = r.facts
    by_kill, by_flag, by_timer, by_drop, by_name = {}, {}, {}, {}, {}
    for f in facts.values():
        for k in f.kill_quests:
            by_kill.setdefault(fold(k), []).append(f.wcid)
        for k in f.death_stamps:
            by_flag.setdefault(fold(k), []).append(f.wcid)
        if f.item_quest:
            by_timer.setdefault(fold(f.item_quest), []).append(f.wcid)
        if f.creature:
            for d in set(f.drops):
                by_drop.setdefault(d, []).append(f.wcid)
        for k in set(f.tests) | set(f.writes):
            by_name.setdefault(k, []).append(f.wcid)
    claimed = set()                                # names a graph has drawn
    graphs = []
    pairs = _pairs(facts)                          # "A second NPC": {giver: finisher}, and those left alone
    for f in sorted(facts.values(), key=lambda f: f.wcid):
        if not f.creature:
            continue
        dsc = f.described
        if f.wcid in pairs.get("taken", ()):       # a finisher: shown in its giver's quest
            continue
        if f.wcid in pairs and pairs[f.wcid] is not None:
            graphs.append(_graph_of(r, f, pairs[f.wcid][0], by_kill, by_flag, by_timer, by_drop, rows, claimed))
            graphs[-1].finisher_does, graphs[-1].finisher_kept = pairs[f.wcid][1], pairs[f.wcid][2]
        elif f.wcid in pairs:                      # a giver or finisher with no partner: drawn, not edited
            graphs.append(_odd_graph(r, f, by_name, by_kill, by_drop, claimed, pairs["why"][f.wcid]))
        elif dsc is not None and dsc.does is not None and dsc.does["mode"] == D.QUEST:
            graphs.append(_graph_of(r, f, dsc, by_kill, by_flag, by_timer, by_drop, rows, claimed))
        elif f.quest_npc:
            graphs.append(_odd_graph(r, f, by_name, by_kill, by_drop, claimed))
    # A stock creature's own stamp is no quest of the project: a kill quest string or a Death
    # set's stamp no NPC gives or finishes, which some Base ACE creature's own file carries as the same kind of
    # stamp (`_base_stamps`), is left out of the rows and of "and N more that the builder cannot edit". One the
    # project's own left behind (no Base ACE creature carries it), and an item's timer, is drawn as before.
    loose = {}
    for table, kind in ((by_kill, KILLS), (by_flag, MARK)):
        loose[kind] = {k for k in table if k not in claimed}
    seen = _base_stamps(r._lib, loose[KILLS], loose[MARK])
    for table, words, kind in ((by_kill, "a kill quest string", KILLS), (by_flag, "a Death set's stamp", MARK),
                               (by_timer, "an item's pick-up timer", TIMER)):
        for k, wcids in sorted(table.items()):
            if k in claimed or (kind, k) in seen:
                continue
            claimed.add(k)
            name = quest_of(next(n for w in wcids for n in (facts[w].kill_quests + facts[w].death_stamps
                                                             + [facts[w].item_quest]) if fold(n) == k))
            g = QuestGraph(name=name, fmt=NONE, names=[name],
                           reasons=[f"No NPC in the project uses {name}, which is {words} here."],
                           stored=[Link(kind, w, 0, name, words) for w in wcids])
            graphs.append(g)
    for g in graphs:
        g.found = {n: rows[n.casefold()] for n in g.names if n.casefold() in rows}
        for wcid, kind in boxes_of(g):
            if wcid not in r.boxes:
                r.boxes[wcid] = _box(r, wcid, kind)
        if g.npc and g.npc in r.boxes:
            r.boxes[g.npc].fmt, r.boxes[g.npc].reasons = g.fmt, list(g.reasons)
    graphs.sort(key=lambda g: (not g.editable, g.npc is None, g.name.casefold()))
    r.quests = graphs


def _box(r, wcid, kind):
    f = r.facts.get(wcid)
    if f is not None:
        return Box(wcid, kind, f.name, OWN, f.path)
    name = r.base_name(wcid)
    return Box(wcid, kind, name, ACE if name else MISSING)


def _graph_of(r, f, dsc, by_kill, by_flag, by_timer, by_drop, rows, claimed):
    d = dsc.does
    name = d["quest"]["name"]
    g = QuestGraph(name=name, npc=f.wcid, does=d, fmt=FULL if dsc.whole else KEPT if dsc.kept else PART,
                   reasons=list(dsc.reasons), why=dsc.why)
    if dsc.kept:                                   # the names its own sets use are its, not a graph of their own
        claimed.update(set(f.tests) | set(f.writes))
    kind = d["quest"]["kind"]
    if kind == D.KILL:
        g.creatures = sorted(by_kill.get(fold(D.counter_of(d)), []))
        claimed.add(fold(D.counter_of(d)))
    elif kind == D.BOSS:
        g.creatures = sorted(by_flag.get(fold(D.flag_of(d)), []))
        claimed.add(fold(D.flag_of(d)))
    elif kind == D.BRING:
        item = int(d["quest"]["item"])
        g.droppers = sorted(by_drop.get(item, []))
        it = r.facts.get(item)
        g.item_timer = bool(it and fold(it.item_quest) == fold(pickup_name(name)))
        if g.item_timer:
            claimed.add(fold(pickup_name(name)))
    claimed.add(fold(name))
    g.names = [q.name for q in rows_of(g)]
    return g


def _pairs(facts):
    """The quests a second NPC finishes ("A second NPC"): {giver WCID: (the Described of the whole quest, the
    finisher's own description, whether its part was kept beside its own sets)} for each giver joined to exactly
    one finisher whose sets agree with it, {WCID: None} for a giver or finisher left alone, its reason under
    "why", and the finishers joined under "taken". A giver alone cannot tell Talk to me from Kill the boss, nor
    its kills; its finisher can, and the joined quest must write both NPCs' sets back exactly."""
    givers, finishers = {}, {}
    for f in facts.values():
        dsc = f.described
        if not f.creature or dsc is None or dsc.does is None or dsc.does.get("mode") != D.QUEST:
            continue
        if dsc.does.get("finishes"):
            finishers.setdefault(fold(dsc.does["quest"]["name"]), []).append(f)
        elif int(dsc.does["quest"].get("finisher") or 0) == D.PENDING:
            givers.setdefault(fold(dsc.does["quest"]["name"]), []).append(f)
    out = {"taken": set(), "why": {}}
    for k, gs in givers.items():
        fs = finishers.get(k, [])
        for g in gs:
            if len(gs) == 1 and len(fs) == 1:
                joined = _joined(g, fs[0])
                if joined is not None:
                    out[g.wcid] = joined
                    out["taken"].add(fs[0].wcid)
                    continue
                why = (f"It starts {g.described.quest}, which {fs[0].name} ({fs[0].wcid}) finishes, but the two "
                       f"NPCs' lines or numbers do not agree as the builder writes them.")
            elif not fs:
                why = (f"It starts {g.described.quest} (it marks {D.started_name(g.described.quest)}), and no NPC "
                       f"of the project finishes it.")
            else:
                why = f"{g.described.quest} is started or finished by more than one NPC of the project."
            out[g.wcid] = None
            out["why"][g.wcid] = why
    for k, fs in finishers.items():
        for f in fs:
            if f.wcid not in out["taken"]:
                out[f.wcid] = None
                out["why"][f.wcid] = (f"It finishes {f.described.quest} for a player another NPC started, and "
                                      f"no one NPC of the project starts it.")
    return out


def _joined(g, f):
    """A giver's and its finisher's Facts as one quest, or None when their sets do not agree."""
    a, b = g.described.does, f.described.does
    d = copy.deepcopy(a)
    q, qb = d["quest"], b["quest"]
    for k in ("kind", "kills", "go_see", "done", "again", "item", "count") + D.REWARD_FIELDS:
        q[k] = copy.deepcopy(qb[k])
    if q["kind"] == D.BOSS:                        # the giver's not-yet line is its own on a kill task alone
        q["not_yet"] = qb["not_yet"]
    q["finisher"] = f.wcid
    own = copy.deepcopy(b)
    own.pop("finishes", None)
    own["mode"] = D.TALK
    own["quest"] = D.blank()["quest"]
    keys = lambda act: sorted(D.set_key(es) for es in act.emotes)          # noqa: E731
    if keys(D.build(d)) != keys(D.build(a)) or keys(D.build(D.finisher_of(d, own))) != keys(D.build(b)):
        return None
    dsc = D.Described(does=d, whole=g.described.whole, other=list(g.described.other),
                      reasons=list(g.described.reasons), quest=g.described.quest, kept=g.described.kept)
    return dsc, own, bool(f.described.kept)


def _odd_graph(r, f, by_name, by_kill, by_drop, claimed, why=""):
    """An NPC with player quest actions, not in the builder's format: drawn, never guessed."""
    names = sorted({**f.tests, **f.writes}.values(), key=str.casefold)
    dsc = f.described
    reasons = [why] if why else list(dsc.reasons) if dsc is not None and dsc.reasons else []
    if not reasons:
        reasons = ["Its quest is not one of the shapes the builder writes."]
    links = [Link(HANDIN, w, f.wcid, "", "handed in") for w in dict.fromkeys(f.handins)]
    links += [Link(GIVES, f.wcid, w, "", "given") for w in dict.fromkeys(f.gives)]
    for k in sorted({fold(n) for n in names}):
        for w in by_kill.get(k, []):
            links.append(Link(KILLS, w, f.wcid, quest_of(r.facts[w].kill_quests[0]), "counts as a kill"))
        for w in by_name.get(k, []):
            if w != f.wcid and not r.facts[w].kill_quests:
                links.append(Link(MARK, w, f.wcid, ({**r.facts[w].tests, **r.facts[w].writes}).get(k, k),
                                  "shares the quest name"))
    for item in dict.fromkeys(f.handins):
        links += [Link(DROP, c, item, "", "drops it on death") for c in by_drop.get(item, [])]
    claimed.update(fold(n) for n in names)
    return QuestGraph(name=names[0] if names else f.name, npc=f.wcid, fmt=NONE, reasons=reasons, names=names,
                      stored=links)


# ---- writing -----------------------------------------------------------------------------

@dataclass
class Change:
    """One file the plan writes: `path`; `wcid` the weenie's (None for a quest row);
    `what` NEW, CHANGE or SKIP (a quest file already there, left as it is); `text` the
    whole new file (as ACE's writers write it; "" for SKIP); `before` the file's text
    now ("" for a new one); `copy_of` the Base ACE WCID a NEW weenie copies; `said`
    what changes, in words."""
    path: str
    wcid: int = None
    what: str = CHANGE
    text: str = ""
    before: str = ""
    copy_of: int = None
    said: list = field(default_factory=list)
    script: bool = False            # the EmoteScript file keeping the sets a replace removed (`kept_script`)


@dataclass
class Plan:
    """What saving a graph writes. `graph` the graph as written (copies' WCIDs in place
    of ACE's own); `changes` every file, weenies first then quest rows; `copies` {ACE's
    WCID: the copy's}; `warnings` in words; `refused` in words - non-empty, nothing is
    to be written and `changes` is empty."""
    graph: QuestGraph = None
    changes: list = field(default_factory=list)
    copies: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    refused: list = field(default_factory=list)
    kept: bool = False              # the NPC's own sets of the builder's categories stay beside the quest
    clashes: list = field(default_factory=list)   # why the quest cannot go beside them (`clashes`): refused


def _first_free(start=900000):
    def take(kind, taken):
        n = start
        while n in taken:
            n += 1
        return n
    return take


def plan(g, reading, next_free=None, folder_of=None, quests_folder=None, lookups=None, replace=False,
         when=None, lib=None, old=None, add=False, script_folder=None, script_names=None, script_spells=None):
    """The changes saving graph `g` makes (module docstring), pure: nothing is written
    and nothing given is changed. `reading` the project's Reading; `next_free(kind,
    taken)` -> the WCID a copy of `kind` (one of core.projects.KINDS) takes, `taken` the
    numbers already handed out (the tab passes `projects.next_free(project, taken=...,
    kind=kind)`); `folder_of(kind)` -> the folder a new weenie of that kind goes into
    (`projectfolders.folder_for(project, WEENIES, kind)`); `quests_folder` where new
    quest files go; `lookups` the writer's (core.weenie.comments.Lookups); `replace`
    True to write the builder's quest over an NPC not in the format; `when` a datetime
    for new quest rows' last_Modified; `lib` the Base ACE library, for copies; `old` the
    graph as the project has it (default: `reading.graph_of(g.npc)`); `add` True to
    write the builder's quest beside the NPC's own sets (the module docstring, "Adding";
    not with `replace`). `Plan.kept` says the NPC's own sets stay; `Plan.clashes` why
    they and the quest cannot both stay, when that is why it is refused. `script_folder` the
    project's emote script folder (None: none, and the sets a replace removes are not
    kept, said in a warning); `script_names` (a mapping, or a function giving one, called
    only when sets are removed) and `script_spells` the names `emotescript.render` writes
    with (`kept_script`)."""
    out = Plan()
    if add and replace:
        out.refused.append("A quest is either added beside the NPC's emotes or written in place of its quest, "
                           "not both.")
        return out
    lib = lib if lib is not None else reading._lib
    old = old if old is not None else (reading.graph_of(g.npc) if g.npc else None)
    if g.does is None:
        out.refused.append("This quest is not in the builder's format: nothing of it is written.")
        return out
    if not g.npc:
        out.refused.append("The quest has no NPC.")
        return out
    built = D.build(g.does)
    if built.blocked:
        out.refused += built.blocked
        return out
    if g.does["mode"] == D.QUEST and not built.quests and not g.does.get("wide"):
        out.refused += built.missing
        return out
    if g.item_timer and g.kind == D.BRING and D.every_of(_q(g)) and not g.does.get("wide"):
        out.refused.append(EVERY_TIMER)
        return out
    next_free = next_free or _first_free()
    writer = WeenieWriter(lookups)
    taken = set(reading.facts)
    loaded = {}                                     # WCID -> [Weenie, path, before text, copy_of, kind]

    def load(wcid, kind):
        """The weenie to edit: the project's own, or a copy of ACE's own."""
        wcid = int(wcid)
        if wcid in loaded:
            return loaded[wcid][0]
        f = reading.facts.get(wcid)
        if f is not None:
            with open(f.path, "rb") as fh:
                raw = fh.read()
            text = raw.decode("utf-8-sig")
            w = sqlread.parse(text.replace("\r\n", "\n"), f.path)
            w.newline = sqlread.detect_newline(text)
            loaded[wcid] = [w, f.path, text, None, DR.roundtrip_problem(f.path, raw, lookups)]
            return w
        if reading.is_stub(wcid):
            raise LookupError(reading.stub_words(wcid))
        raw = lib.data("weenies", wcid) if lib is not None else None
        if raw is None:
            raise LookupError(f"WCID {wcid} is neither in the project nor in Base ACE: there is nothing to edit.")
        return fork(wcid, raw)

    def fork(wcid, raw):
        """A new weenie in the project copied from `raw` (Base ACE's, or the project's own file)."""
        text = raw.decode("utf-8-sig")
        w = sqlread.parse(text.replace("\r\n", "\n"))             # as copies.read_source reads a library entry
        wkind = weenie_kind(w.type, facts_of_raw(raw, w.type))
        new = int(next_free(wkind, set(taken) | {v[0].class_id for v in loaded.values()}))
        taken.add(new)
        w.retarget(new)
        w.class_name = suggest_class_name("", new, w.name)
        w.newline, w.warnings = "\n", []
        folder = folder_of(wkind) if folder_of is not None else ""
        path = os.path.join(folder or "", filename_for(new, w.name))
        loaded[wcid] = [w, path, "", wcid, ""]
        out.copies[wcid] = new
        return w

    # what must change, and so be loaded (a copy made of ACE's own)
    new_g = copy.deepcopy(g)
    fin = g.finisher
    old_fin = old.finisher if old is not None and old.does is not None else None
    if fin and int(fin) == int(g.npc):
        out.refused.append(SAME_NPC)
        return out
    try:
        npc_w = load(g.npc, NPC)
        fin_w = load(fin, NPC) if fin else None
        old_fin_w = load(old_fin, NPC) if old_fin and old_fin != fin else None
        if g.kind in (D.KILL, D.BOSS):
            for c in g.creatures:
                load(c, CREATURE)
        if g.kind == D.BRING:
            for c in g.droppers:
                load(c, CREATURE)
            if g.item_timer or restriction_of(g):
                it = load(item_of(g), ITEM)
                if item_of(g) in reading.facts and stacks(it):
                    # the project's own stacking item is left as it is (other weenies, treasure tables
                    # and recipes use it): the quest gets a copy that cannot stack
                    with open(reading.facts[item_of(g)].path, "rb") as fh:
                        raw = fh.read()
                    loaded.pop(item_of(g))
                    fork(item_of(g), raw)
    except (OSError, LookupError, sqlread.SqlParseError, UnicodeDecodeError) as err:
        out.refused.append(str(getattr(err, "said", None) or err))
        return out
    if is_vendor(npc_w) and g.does is not None and g.does.get("mode") == D.QUEST:
        out.refused.append(shop_words(reading.label(g.npc)))      # replacing or adding alike
        return out
    m = out.copies
    remap = lambda w: m.get(int(w), int(w))                                        # noqa: E731
    new_g.npc = remap(g.npc)
    if fin:
        new_g.does["quest"]["finisher"] = remap(fin)
    new_g.creatures = [remap(c) for c in g.creatures]
    new_g.droppers = [remap(c) for c in g.droppers]
    if item_of(g):
        new_g.does["quest"]["item"] = remap(item_of(g))
    built = D.build(new_g.does)
    out.graph = new_g

    # the NPC: its old quest part off, the new one on
    kept = False                                    # its own sets of the builder's categories stay beside the quest
    gone = []
    beside = add and old is not None and old.does is not None and bool(old.does.get("wide"))
    if beside:                                      # added beside an NPC read wide: its own quest stays whole
        was, kept = None, True
    elif old is not None and old.does is not None:
        was = D.build(old.does)
        kept = old.fmt == KEPT
    elif replace:
        was = None
        gone = removed_sets(npc_w)
        npc_w.emotes = [es for es in npc_w.emotes if not any(es is x for x in gone)]
    elif add:
        was, kept = None, True
    else:
        dsc = described(npc_w)
        if dsc.does is None:
            out.refused.append(f"{reading.label(g.npc)} is not in the builder's format: " + " ".join(dsc.reasons)
                               + " It is left as it is.")
            return out
        was, kept = D.build(dsc.does), dsc.kept
    out.kept = kept
    put = put_action(npc_w, was, kept, new_g.does, built, new_g.item_timer, reading.label, reading.label(g.npc))
    if put.refused:
        out.clashes = put.clashes
        out.refused += put.refused
        return out
    out.warnings += put.warnings
    built, n0 = put.built, put.n0
    said = {new_g.npc: [f"{reading.label(g.npc)}: its quest written as the Actions tab writes it. " + " ".join(built.said)]}
    if kept:
        n = n0
        said[new_g.npc].append(KEPT_LINE + f" ({n} set{'s' if n != 1 else ''}"
                               + (", the quest's written after them)." if was is None else
                                  ", the quest's written where its sets stood)."))

    # the second NPC ("A second NPC"): its part on, or a second NPC taken off or changed left as it was before
    why = _put_finisher(new_g, g, old, fin, fin_w, old_fin, old_fin_w, reading, said)
    if why:
        out.refused += why
        return out

    # the other sides: the old graph's rows off (the project's own weenies only), the new ones on
    if old is not None and old.does is not None and not beside:
        _take_off(old, new_g, reading, load, said)
    try:
        _put_on(new_g, g, load, said, out, reading)
    except ValueError as err:
        out.refused.append(str(err))
        out.changes = []
        return out
    _warn(new_g, reading, out)

    for wcid, (w, *_rest) in loaded.items():
        out.refused += [f"{reading.label(wcid)}: {said}." for said in backslash.of_weenie(w)]
    if out.refused:                     # a text no file can hold (core/weenie/backslash.py)
        out.changes = []
        return out
    for wcid, (w, path, before, copy_of, note) in loaded.items():
        text = writer.write(w).replace("\n", w.newline or "\n")
        if not copy_of and text == before:
            continue
        if not copy_of and note:
            out.warnings.append(f"{reading.label(wcid)}'s file does not come back unchanged when read and written "
                                f"by the toolkit ({note}): it is rewritten in the toolkit's format.")
        # worked out here, not inside the f-string: a backslash there will not parse before Python 3.12
        whose = "the project's own" if copy_of in reading.facts else "Base ACE's"
        out.changes.append(Change(path=path, wcid=w.class_id, what=NEW if copy_of else CHANGE, text=text,
                                  before=before, copy_of=copy_of,
                                  said=([f"A copy of {whose} {reading.label(copy_of)} for the project, under "
                                         f"WCID {w.class_id}: every row of it, its class name {w.class_name}."]
                                        if copy_of else []) + said.get(w.class_id, said.get(wcid, []))))
    for row in rows_of(new_g):
        have = reading.rows.get(row.name.casefold())
        if have is not None:
            q, path = have
            out.changes.append(Change(path=path, what=SKIP, said=[f"Quest file {os.path.basename(path)} is already "
                                                                  f"there: left as it is."]))
            if (int(q.min_delta), int(q.max_solves)) != (int(row.min_delta), int(row.max_solves)):
                out.warnings.append(f"The project's quest {q.name} is (min_Delta {q.min_delta}, max_Solves "
                                    f"{q.max_solves}), where this quest wants ({row.min_delta}, {row.max_solves}): "
                                    f"the file is left as it is, so the server keeps its numbers.")
            continue
        if not quests_folder:
            out.warnings.append(f"The project has no quests folder: quest {row.name} is not written.")
            continue
        text = qe.quest_sql(qe.Quest(row.name, row.min_delta, row.max_solves, row.message,
                                     DR.stamp(when)))
        out.changes.append(Change(path=os.path.join(quests_folder, qe.file_name(row)), what=NEW, text=text,
                                  said=[qe.said(row)]))
    if gone:
        _keep_removed(out, g.npc, npc_w, gone, script_folder, script_names, script_spells, reading.label)
    out.changes.sort(key=lambda c: (c.wcid is None, c.what != NEW, c.wcid or 0, c.path))
    return out


SAME_NPC = "The NPC that finishes the quest must be another NPC than the one that gives it."
GO_SEE_EMPTY = ("{name}: {npc} says nothing to a player who has not started the quest (\"Not started\"): a line "
                "there sends the player to the NPC that gives it.")


def _put_finisher(new_g, g, old, fin, fin_w, old_fin, old_fin_w, reading, said):
    """`plan`'s second NPC ("A second NPC"): the finisher's part put on `fin_w` (its own sets kept: one read in
    the format keeps its click lines and aloud under the quest's check; one not in the format gets the part
    beside its own sets where nothing clashes), and a finisher taken off (`old_fin_w`) left as its own
    description writes it. Sets `new_g.finisher_does`. [str] why it is refused, else []."""
    if old_fin_w is not None:                     # the old finisher: its part off, its own sets as they were
        put = put_action(old_fin_w, D.build(D.finisher_of(old.does, old.finisher_does)), old.finisher_kept,
                         old.finisher_does or D.blank(), label_of=reading.label, name=reading.label(old_fin))
        if put.refused:
            return put.refused
        said.setdefault(old_fin_w.class_id, []).append(f"{reading.label(old_fin)}: no longer finishes {g.name}.")
    if not fin:
        new_g.finisher_does, new_g.finisher_kept = None, False
        return []
    if is_vendor(fin_w):
        return [shop_words(reading.label(fin))]
    if old_fin == fin and old.finisher_does is not None:
        own, kept = old.finisher_does, old.finisher_kept
        was = D.build(D.finisher_of(old.does, own))
    else:
        dsc = described(fin_w)
        if dsc.does is not None and dsc.does.get("mode") == D.QUEST:
            return [f"{reading.label(fin)} already gives or finishes the quest {dsc.quest or dsc.does['quest']['name']}: "
                    f"the NPC that finishes this one must have no quest of its own."]
        if dsc.does is not None and dsc.does.get("mode") == D.TALK:
            own, kept, was = dsc.does, False, D.build(dsc.does)
        else:                                     # not in the format: the part beside its own sets, if nothing clashes
            own, kept, was = D.blank(), True, None
    does = D.finisher_of(new_g.does, own)
    put = put_action(fin_w, was, kept, does, label_of=reading.label, name=reading.label(fin))
    if put.refused:
        return put.refused
    new_g.finisher_does, new_g.finisher_kept = copy.deepcopy(own), kept
    said.setdefault(fin_w.class_id, []).append(f"{reading.label(fin)}: finishes the quest. " + " ".join(put.built.said))
    return []


@dataclass
class Put:
    """What `put_action` did to an NPC: `built` the npcaction.Action written (its properties
    less those the NPC keeps beside its own emotes); `n0` how many sets the NPC had
    with the old part off; `warnings` in words; `refused` in words and `clashes` (why
    the part cannot go beside its own sets) - non-empty refused: the NPC is not to be
    written (it may be half changed: the caller's copy is let go)."""
    built: object = None
    n0: int = 0
    warnings: list = field(default_factory=list)
    refused: list = field(default_factory=list)
    clashes: list = field(default_factory=list)


def put_action(npc_w, was, kept, does, built=None, item_timer=False, label_of=None, name=""):
    """The builder's part of NPC weenie `npc_w` written over, as `plan` writes an NPC
    and the NPC Builder's Actions tab writes an NPC it opened (`core/npcopen.py`), so the
    two agree: `was` (a npcaction.Action, or None: nothing to take off) is taken off - but
    the NPC's own property values when `kept`, the part read beside its own sets
    (`described`, KEPT) - and `does` (a description) is put on, its sets where the old
    part's first set stood (after every set when there was none); with `kept`, nothing
    that `clashes` with its own sets is put on (refused), and a property it has with
    another value stays as it has it (`kept_props`, a warning). `built` is
    `npcaction.build(does)` when the caller has it; `item_timer`, `label_of` and `name`
    are `clashes`'. Changes `npc_w` in place; a Put."""
    out = Put()
    built = built if built is not None else D.build(does)
    keys = [D.set_key(es) for es in npc_w.emotes]
    where = None                                    # each old set's place, when every one is found
    if was is not None:
        mine = {D.set_key(es.__class__(fields=dict(es.fields, object_Id=npc_w.class_id), actions=es.actions))
                for es in was.emotes}
        at = next((i for i, k in enumerate(keys) if k in mine), len(keys))
        where, free = [], set(range(len(keys)))
        for es in was.emotes:
            k = D.set_key(es.__class__(fields=dict(es.fields, object_Id=npc_w.class_id), actions=es.actions))
            i = next((i for i in sorted(free) if keys[i] == k), None)
            if i is None:
                where = None
                break
            free.discard(i)
            where.append(i)
        if kept:                                    # the NPC's own property values stay (`kept_props`)
            D.unapply(npc_w, was, keep={k for k, _v in was.ints + was.floats + was.bools})
        else:
            D.unapply(npc_w, was)
    else:
        at = len(npc_w.emotes)                      # added: after every set it has
    if kept:
        why = clashes(npc_w, does, item_timer, label_of, name)
        if why:
            out.clashes = why
            out.refused += ["Not added beside its own emotes: " + why[0]] + why[1:]
            return out
        left = kept_props(npc_w, built)
        for table, k, got, v in left:
            out.warnings.append(f"{name}: {_prop_words(table, k, got, v)}, as the NPC has it.")
        skip = {(t, k) for t, k, _g, _v in left}
        built = dataclasses.replace(
            built, ints=[p for p in built.ints if ("weenie_properties_int", p[0]) not in skip],
            floats=[p for p in built.floats if ("weenie_properties_float", p[0]) not in skip],
            bools=[p for p in built.bools if ("weenie_properties_bool", p[0]) not in skip])
    n0 = len(npc_w.emotes)
    out.n0 = n0
    D.apply(npc_w, built)
    new_sets = npc_w.emotes[n0:]
    if where is not None and len(where) == len(new_sets) and len(where) > 1:
        rest = npc_w.emotes[:n0]                    # one for one: each new set where its old one stood
        for i, es in sorted(zip(where, new_sets), key=lambda x: x[0]):
            rest.insert(i, es)
        npc_w.emotes[:] = rest
    else:
        npc_w.emotes[:] = npc_w.emotes[:at] + new_sets + npc_w.emotes[at:n0]       # where its old sets stood
    out.built = built
    return out


KEPT_SCRIPT = "before the quest builder"


def kept_script_name(wcid, name, folder):
    """The file name for the sets a replace takes off NPC `wcid` (`name`): `<WCID> <Name>
    before the quest builder.es`, a name already in `folder` not used again but the
    next free ` 2`, ` 3`... ([name, whether it had to be made free])."""
    base = f"{int(wcid)} {safe_filename(name) or 'NPC'} {KEPT_SCRIPT}"
    n, got = 1, f"{base}.es"
    while folder and os.path.exists(os.path.join(folder, got)):
        n += 1
        got = f"{base} {n}.es"
    return got, n > 1


def _script_difference(a, b):
    """The first set of `a` (in ACE's order) that script `b` does not give back as ACE
    would run it, [index, why] - `tools/check script.py`'s `compare` - or None."""
    if len(a) != len(b):
        return None, f"{len(a)} sets went in, {len(b)} came back"
    a, b = ace_order(a), ace_order(b)
    for x, y in zip(a, b):
        for k, v in x.fields.items():
            if not k.startswith("_") and k != "object_Id" and y.fields.get(k) != v:
                return x, f"{k} is {v!r} where the script gives {y.fields.get(k)!r}"
        if len(x.actions) != len(y.actions):
            return x, f"{len(x.actions)} actions went in, {len(y.actions)} came back"
        for p, q in zip(x.actions, y.actions):
            if not same_action(p, q):
                return x, "an action does not come back as it was"
    return None, ""


def kept_script(wcid, sets, names=None, spells=None):
    """([the sets as an EmoteScript the Weenie panel reads back, what could not be kept
    exactly: (set or None, why)]). The script has no comment syntax (`emotescript.parse`
    takes a `#` line for an error), so it carries no header."""
    text = render(sets, names=names, spells=spells)
    back = parse(text, wcid)
    what, why = _script_difference(sets, back.sets)
    odd = []
    if why or back.errors:
        odd.append((what, why or f"the script reads with {counted(len(back.errors), 'error')}, the first: "
                    f"{back.errors[0].detail}"))
    return text, odd


def _keep_removed(out, wcid, npc_w, gone, folder, names, spells, label):
    """The plan's one more file: the removed sets as a script, or a warning why not."""
    if not folder:
        out.warnings.append(f"The project has no emote scripts folder: the {counted(len(gone), 'emote set')} the "
                            f"replace removes are not kept anywhere.")
        return
    names = names() if callable(names) else names
    text, odd = kept_script(wcid, gone, names, spells)
    name, moved = kept_script_name(wcid, npc_w.name, folder)
    said = [f"The {counted(len(gone), 'emote set')} the Quest tab removed from {label(wcid)}, as a script a weenie tab "
            f"reads back."]
    if moved:
        said.append(f"A file of the first name is already there, so this one is {name}: nothing is overwritten.")
        out.warnings.append(f"{name}: the first name was taken, so this is the next free one.")
    for es, why in odd:
        said.append("Only approximately kept: " + (f"{set_line(es, label)}: " if es is not None else "") + why + ".")
        out.warnings.append(f"{name}: " + (f"the set \"{set_line(es, label)}\" is" if es is not None else "a set is")
                            + f" only approximately kept ({why}).")
    out.changes.append(Change(path=os.path.join(folder, name), what=NEW, text=text, said=said, script=True))


def removed_sets(w):
    """The emote sets of weenie `w` that replacing its quest takes away (`plan(...,
    replace=True)`): every set of the QUEST_PART categories, in their order."""
    return [es for es in w.emotes if es.fields.get("category") in QUEST_PART]


# ---- a quest added beside an NPC's own emotes (`plan(..., add=True)`, `clashes`, `described`) ----------

def set_line(es, label_of=None):
    """One short plain line for an emote set: what triggers it and its first words said
    (`SAID_LENGTH` characters, then "…")."""
    f = es.fields
    cat, quest, item = f.get("category"), f.get("quest") or "", f.get("weenie_Class_Id")
    given = (label_of(item) if label_of is not None else f"WCID {item}") if item else "an item"
    when = {D.C_USE: "When clicked", GIVE_SET: f"When given {given}", D.C_REFUSE: f"When given {given} and refusing it",
            D.C_QSUCCESS: f'When the quest check "{quest}" passes', D.C_QFAILURE: f'When the quest check "{quest}" fails',
            D.C_TSUCCESS: f'When the test "{quest}" passes', D.C_TFAILURE: f'When the test "{quest}" fails'
            }.get(cat, D.CATEGORY_WORDS.get(cat, f"category {cat}"))
    said = next((a.get("message") for a in es.actions if a.get("type") in (D.A_TELL, D.A_SAY) and a.get("message")), "")
    if said:
        said = " ".join(str(said).split())
        said = said if len(said) <= SAID_LENGTH else said[:SAID_LENGTH].rstrip() + "…"
        return f'{when}: "{said}"'
    return when


def _names_of(es):
    """The names an emote set answers to or asks, folded: its branch name (a QuestSuccess,
    QuestFailure, TestSuccess or TestFailure set's), and every name its actions ask,
    write or erase (the player's quests, the NPC's own marks, InqOwnsItems' test)."""
    out = set()
    if es.fields.get("category") in BRANCHES and es.fields.get("quest"):
        out.add(fold(es.fields["quest"]))
    for a in es.actions:
        if a.get("type") in NAMED and a.get("message"):
            out.add(fold(a["message"]))
    return out


def _meets_beat(es):
    """Whether a HeartBeat set can be picked in the stance the builder's own are written
    for (NonCombat, Ready): the server keeps a set with no style, or the current one
    (`EmoteManager.cs:1532-1537`)."""
    f = es.fields
    return f.get("style") in (None, D.NONCOMBAT) and f.get("substyle") in (None, D.READY)


def _is_shop(w):
    return w.type == D.VENDOR or any(es.fields.get("category") == D.C_VENDOR for es in w.emotes) \
        or any(r.get("destination_Type") == D.SHOP_DEST for r in w.rows("weenie_properties_create_list"))


def clashes(w, does, timer=False, label_of=None, name=""):
    """Why the quest `does` (a description, `npcaction.blank`'s shape, mode QUEST) cannot be
    added beside weenie `w`'s own emote sets, in plain words: [] when nothing clashes.
    `timer` True when the item carries the quest's pick-up timer (its name counts);
    `label_of(wcid)` names an item; `name` the NPC's name for the words.

    How two sets meet, read in ACEmulator/ACE @ aadedb3, `EmoteManager.GetEmoteSet`
    (`Source/ACE.Server/WorldObjects/Managers/EmoteManager.cs:1511-1553`): for one trigger
    the server takes the sets of that category - narrowed by the name asked, ignoring
    case, for a branch (`:1524-1527`), by the item's WCID for a hand-in (`:1530-1531`), by
    the stance for a HeartBeat (`:1532-1537`) - keeps those above one roll, orders them by
    probability and runs the first alone. So:

    * a Use set the quest writes (Talk to me, Kill creatures, Kill the boss; a hand-in
      with click lines) against any Use set the NPC has: one click runs one of them;
    * the hand-in's Refuse set against a Refuse or Give set for the same WCID: the server
      looks for a Refuse set for the item first, then a Give set (`WorldObject.cs:264-283`),
      so the two Refuse sets never both run and the NPC's Give set would never run again.
      A set with no WCID catches no item: `e.WeenieClassId == wcid` is false for an unset
      one (`:1530-1531`), so it does not clash;
    * HeartBeat sets the quest writes (its aloud lines) against the NPC's HeartBeat sets
      that can run in the same stance: each beat runs one set picked by one roll over all
      of them (`:1905-1913`, `:1546-1553`), so both sets of lines would be said less often
      than set. (Chosen: a clash, not merged into one ladder - merging would change the
      NPC's own lines' chances.);
    * a name the quest uses - its own, its "Brought" test, its counter, its boss flag,
      the item's pick-up timer - that any of the NPC's sets answers to or asks: the
      quest's branches would meet the NPC's, or one would stamp or erase what the other
      tests;
    * an NPC that takes every item given (AiAcceptEverything, bool 79): a hand-in would be
      taken and destroyed before its Refuse set looks at it (`Player_Inventory.cs:3435-
      3456`) - the quest cannot work unless that changes, so it is a clash, not a warning;
    * a shop: the Actions tab gives a shop no quest.
    """
    name = name or "This NPC"
    out = []
    if does is None or does.get("mode") != D.QUEST:
        return out
    if _is_shop(w):
        return [shop_words(name)]
    built = D.build(does)
    cats = {es.fields.get("category") for es in built.emotes}
    items = {int(es.fields.get("weenie_Class_Id") or 0) for es in built.emotes
             if es.fields.get("category") in (D.C_REFUSE, GIVE_SET)}
    gives = any(es.fields.get("category") == GIVE_SET for es in built.emotes)     # "Every time"
    mine = set()
    for es in built.emotes:
        mine |= _names_of(es)
    q = does.get("quest", {})
    if timer and q.get("kind") == D.BRING:
        mine.add(fold(pickup_name(D.quest_name(q.get("name")))))
    if items and any(r.get("type") == AI_ACCEPT_EVERYTHING and r.get("value")
                     for r in w.rows("weenie_properties_bool")):
        out.append(f"{name} takes every item handed to it (AiAcceptEverything), so the item would be taken "
                   + ("as a whole stack, not one at a time." if gives else "before the quest looks at it."))
    if gives and any(r.get("type") == D.B_ALLOW_GIVE and not r.get("value") for r in w.rows("weenie_properties_bool")):
        out.append(f"{name} is set not to accept gifts (AllowGive false), so the item would be handed back.")
    for es in w.emotes:
        f = es.fields
        cat = f.get("category")
        line = set_line(es, label_of)
        wcid = int(f.get("weenie_Class_Id") or 0)
        shared = sorted(_names_of(es) & mine)
        if cat == D.C_USE and D.C_USE in cats:
            out.append(f"{line} - it already answers a click, and one click runs one of its click sets, so "
                       f"the quest's would not always run.")
        elif cat == D.C_REFUSE and wcid and wcid in items and gives:
            out.append(f"{line} - a Refuse set for an item is looked for before a Give set, so the quest's would "
                       f"never run.")
        elif cat == D.C_REFUSE and wcid and wcid in items:
            out.append(f"{line} - one set runs for an item handed in, so this one and the quest's would not "
                       f"both run.")
        elif cat == GIVE_SET and wcid and wcid in items and gives:
            out.append(f"{line} - one Give set runs for an item handed in, so this one and the quest's would "
                       f"not both run.")
        elif cat == GIVE_SET and wcid and wcid in items:
            out.append(f"{line} - the quest's set for this item is looked for first, so this one would never "
                       f"run again.")
        elif cat == D.C_HEARTBEAT and D.C_HEARTBEAT in cats and _meets_beat(es):
            out.append(f"{line} - one aloud line is picked each beat from all of them, so its lines and the "
                       f"quest's would each be said less often than set.")
        elif shared:
            names = ", ".join(sorted({quest_of(n) for n in _names_said(es, shared)}, key=str.casefold))
            out.append(f"{line} - it already uses the quest name {names}.")
    return out


PROBE = "AddedQuestProbe"          # `addable`'s stand-in name: what clashes whatever the quest is named


def addable(w, label_of=None, name=""):
    """{kind: [clashes]} for each kind of quest (npcaction BRING, TALK_TO, KILL, BOSS) added
    beside weenie `w`'s own sets, before its name and item are known: what clashes
    whatever they are (a click set, a shop, AiAcceptEverything). A name or an item can
    still clash once chosen: `clashes` then says so."""
    out = {}
    for kind in (D.BRING, D.TALK_TO, D.KILL, D.BOSS):
        g = new_quest(0, kind, PROBE)
        g.does["quest"]["item"] = -1               # no set of any NPC is for WCID -1
        out[kind] = clashes(w, g.does, False, label_of, name)
    return out


def _names_said(es, folded):
    """The names of `es` whose folded form is in `folded`, as written."""
    out = []
    if es.fields.get("quest") and fold(es.fields["quest"]) in folded:
        out.append(quest_of(es.fields["quest"]))
    out += [quest_of(a["message"]) for a in es.actions
            if a.get("type") in NAMED and a.get("message") and fold(a["message"]) in folded]
    return out


def kept_props(w, built):
    """[(table, type, the NPC's value, the quest's)] of the properties `built` (a
    npcaction.Action) sets that weenie `w` already has with another value: beside its own
    emotes these are left as the NPC has them."""
    out = []
    for table, pairs in (("weenie_properties_int", built.ints), ("weenie_properties_float", built.floats),
                         ("weenie_properties_bool", built.bools)):
        for k, v in pairs:
            got = next((r.get("value") for r in w.rows(table) if r.get("type") == k), None)
            if got is not None and got != v:
                out.append((table, k, got, v))
    return out


def _prop_words(table, k, got, v):
    kind = table[len("weenie_properties_"):]
    owner = {"int": "PropertyInt", "float": "PropertyFloat", "bool": "PropertyBool"}[kind]
    pname = next((n for n, i in ENUMS[owner].items() if i == k), str(k))
    return f"{pname} ({kind} {k}) is left at {got!r}, where the builder writes {v!r}"


def _only(w, idx):
    """Weenie `w` with only the emote sets at the indexes `idx`, in their order (a shallow
    copy: its tables are `w`'s own, and nothing is changed)."""
    return dataclasses.replace(w, emotes=[w.emotes[i] for i in sorted(idx)], warnings=[])


def described(w, rows=None, names=None, why=True):
    """`npcaction.describe`, and where that reads no quest, the quest the builder added
    beside the NPC's own sets (`plan(..., add=True)`): an npcaction.Described with `kept`
    True, `does` the quest's description, `other` the indexes of the NPC's own sets.

    How the builder's part is found: each quest name a Refuse set asks (InqQuest) or
    every Use set ends by asking is tried; its sets are the Refuse sets asking it, the
    Use sets when every one ends by asking it, and the branches answering to it, its
    "Brought" test, its counter, its boss flag or its level gate (`<Quest>Level`, whose
    InqIntStat then stands where the quest is asked); the HeartBeat sets are tried with it
    first, then left out. That part must read whole as the builder's (`build` of what
    it reads as gives it back, set for set and action for action; its properties are
    not checked: the NPC's own values are kept beside an added quest, `kept_props`), and
    the sets left must not clash with it (`clashes`) - else it is not what the builder
    adds. Last, the NPC read exactly as lists (`npcaction.describe_wide`, the wide format:
    Base ACE's own quest NPCs); when that does not hold it either, the NPC is not in the
    format, with one line why (or `describe`'s reasons, for an NPC with no quest)."""
    dsc = D.describe(w, rows, names)
    if dsc.does is not None or not w.emotes:
        return dsc
    kept_why = []
    try:
        got = _described_kept(w, rows, names, kept_why)
    except (TypeError, ValueError, AttributeError, KeyError, IndexError):      # a column of an odd type
        got = None
    if got is not None:
        return got
    got = D.describe_wide(w, rows)
    if got.does is None and not got.reasons:
        return dsc
    if got.does is not None and why:
        got.why = lists_why(w, rows, names, dsc, kept_why)
    return got


def lists_why(w, rows, names, dsc, clash):
    """One plain sentence on why the quest of weenie `w` is shown as lists, made from what the
    two steps readings refused (nothing here is read from the server): `dsc` is `npcaction.describe`'s
    answer (its reasons; `other` the sets it would not write) and `clash` the words `clashes` gave
    for the "kept beside" reading (`_described_kept`). Two refusals are put in plain words, as
    "<NPC> takes every item handed to it (AiAcceptEverything) and keeps 4 HeartBeat sets the builder
    does not write": the reading 1 refusal that is only sets it does not write, and the reading 2
    refusal that is only AiAcceptEverything. Any other reason is said as the reading has it, three
    at most. The advice ("... brings the steps back") is added only when the toolkit has read the
    weenie again each way and found the steps: with those sets taken off, and with
    AiAcceptEverything false. Returns "" when there is nothing to say."""
    name = w.name or "This NPC"
    sets = [i for i in dsc.other if w.emotes[i].fields.get("category") in D.WRITES]
    plain_sets = dsc.does is None and bool(sets) and len(dsc.reasons) == len(sets) \
        and all(r.startswith("It has another ") for r in dsc.reasons)
    accept = f"{name} takes every item handed to it (AiAcceptEverything)"
    plain_accept = len(clash) == 1 and clash[0].startswith(accept)
    verbs, raws = [], []
    if plain_accept:
        verbs.append("takes every item handed to it (AiAcceptEverything)")
    if plain_sets:
        counts = {}
        for i in sets:
            c = D.CATEGORY_WORDS.get(w.emotes[i].fields.get("category"), "other")
            counts[c] = counts.get(c, 0) + 1
        verbs.append("keeps " + " and ".join(f"{n} {c} set{'s' if n != 1 else ''}" for c, n in counts.items())
                     + " the builder does not write")
    else:
        raws += list(dsc.reasons)
    if not plain_accept:
        raws += clash
    out = [f"{name} {' and '.join(verbs)}."] if verbs else []
    raws = list(dict.fromkeys(t if t.endswith(".") else t + "." for t in raws))
    out += raws[:3] + ([f"and {len(raws) - 3} more."] if len(raws) > 3 else [])
    if not out:
        return ""
    text = "Shown as lists: " + " ".join(out)
    if plain_sets and plain_accept:
        gone = _only(w, [i for i in range(len(w.emotes)) if i not in set(sets)])
        off = copy.deepcopy(w)
        for r in off.rows("weenie_properties_bool"):
            if r.get("type") == AI_ACCEPT_EVERYTHING:
                r["value"] = False
        back = lambda x: (lambda g: g.does is not None and not g.does.get("wide"))(    # noqa: E731
            described(x, rows, names, why=False))
        if back(gone) and back(off):
            text += " Turning AiAcceptEverything off, or taking those sets off, brings the steps back."
    return text


def _described_kept(w, rows, names, why=None):
    cat = [es.fields.get("category") for es in w.emotes]
    uses = [i for i, c in enumerate(cat) if c == D.C_USE]
    asked = []
    for i, es in enumerate(w.emotes):
        a = None
        if cat[i] == D.C_REFUSE:
            a = next((x for x in es.actions if x.get("type") in (D.A_INQ_QUEST, D.A_INQ_INT)), None)
        elif cat[i] == D.C_USE and es.actions and es.actions[-1].get("type") in (D.A_INQ_QUEST, D.A_INQ_INT):
            a = es.actions[-1]
        elif cat[i] == GIVE_SET:                                # "Every time": the quest its Give set stamps
            a = next((x for x in es.actions if x.get("type") == D.A_STAMP), None)
        if a is not None and a.get("type") == D.A_INQ_INT:      # a level gate: the quest it lets through
            a = a if str(a.get("message") or "").endswith("Level") else None
        if a is not None and a.get("message") and a["message"] not in asked:
            asked.append(a["message"])
    beats = [i for i, c in enumerate(cat) if c == D.C_HEARTBEAT]
    for asks in asked:
        # the builder's gate is <Quest>Level (`npcaction.gate_name`): the quest is the name before it
        q = asks[:-len("Level")] if any(x.get("type") == D.A_INQ_INT and x.get("message") == asks
                                         for es in w.emotes for x in es.actions) else asks
        keys = {fold(q), fold(q + "Brought"), fold(D.counter_name(q)), fold(D.boss_flag_name(q)),
                fold(D.gate_name(q))}
        keys.add(fold(D.started_name(q)))           # a second NPC's part ("A second NPC")
        every_use = bool(uses) and all(w.emotes[i].actions and w.emotes[i].actions[-1].get("type") in
                                       (D.A_INQ_QUEST, D.A_INQ_INT)
                                       and w.emotes[i].actions[-1].get("message") == asks for i in uses)
        part = []
        for i, es in enumerate(w.emotes):
            if cat[i] in BRANCHES and es.fields.get("quest") and fold(es.fields["quest"]) in keys:
                part.append(i)
            elif cat[i] == D.C_REFUSE and any(x.get("type") in (D.A_INQ_QUEST, D.A_INQ_INT)
                                              and x.get("message") == asks for x in es.actions):
                part.append(i)
            elif cat[i] == D.C_USE and every_use:
                part.append(i)
            elif cat[i] == GIVE_SET and any(x.get("type") == D.A_STAMP and fold(x.get("message") or "") == fold(q)
                                            for x in es.actions):
                part.append(i)
        for with_beats in ((True, False) if beats else (False,)):
            idx = part + (beats if with_beats else [])
            d = D.describe(_only(w, idx), rows, names, props=False)
            if d.does is None or not d.whole or d.does.get("mode") != D.QUEST or d.quest != q:
                continue
            other = [i for i in range(len(w.emotes)) if i not in set(idx)]
            said = clashes(_only(w, other), d.does, name=w.name)
            if said:
                if why is not None:
                    why += [t for t in said if t not in why]
                continue
            kept = [_prop_words(*p) for p in kept_props(w, D.build(d.does, names))]
            return D.Described(does=d.does, whole=False, other=other, quest=q, kept=True,
                               reasons=[f"Its other emotes are kept: {len(other)} set{'s' if len(other) != 1 else ''} "
                                        f"the builder does not write, left as they are."]
                               + [f"{t}." for t in kept])
    return None


def _take_off(old, new, reading, load, said):
    """The rows the old graph put on the other sides, taken off its project weenies,
    but those the new graph keeps (so an unchanged side is not rewritten)."""
    name = old.name
    same = new.does is not None and new.does.get("mode") == D.QUEST and new.kind == old.kind \
        and fold(new.name) == fold(name)
    for c in old.creatures if old.kind in (D.KILL, D.BOSS) else []:
        if c not in reading.facts or (same and c in new.creatures):
            continue
        w = load(c, CREATURE)
        if old.kind == D.KILL:
            gone = _drop_kill(w, D.counter_of(old.does))
            if gone:
                said.setdefault(w.class_id, []).append(f"Kill quest {D.counter_of(old.does)} taken off.")
        else:
            if _drop_stamp(w, D.flag_of(old.does)):
                said.setdefault(w.class_id, []).append(f"Its death no longer marks {D.flag_of(old.does)}.")
    item = item_of(old)
    same_item = same and item_of(new) == item
    for c in old.droppers if old.kind == D.BRING else []:
        if c not in reading.facts or (same_item and c in new.droppers):
            continue
        w = load(c, CREATURE)
        rows = w.tables.get(M.CREATE_LIST, [])
        keep = [r for r in rows if not (r.get("destination_Type") == CONTAIN_TREASURE
                                        and int(r.get("weenie_Class_Id") or 0) == item)]
        if len(keep) != len(rows):
            rows[:] = keep
            said.setdefault(w.class_id, []).append(f"No longer drops {reading.label(item)}.")
    mark = restriction_of(old)
    if mark and item in reading.facts and not (same_item and fold(restriction_of(new)) == fold(mark)):
        w = load(item, ITEM)
        if fold(_string(w, RESTRICTION) or "") == fold(mark):
            w.tables["weenie_properties_string"] = [r for r in w.rows("weenie_properties_string")
                                                    if r.get("type") != RESTRICTION]
            said.setdefault(w.class_id, []).append(f"Its QuestRestriction {mark} taken off.")
    if old.item_timer and item in reading.facts and not (same_item and new.item_timer):
        w = load(item, ITEM)
        if fold(_string(w, QUEST_STRING) or "") == fold(pickup_name(name)):
            w.tables["weenie_properties_string"] = [r for r in w.rows("weenie_properties_string")
                                                    if r.get("type") != QUEST_STRING]
            said.setdefault(w.class_id, []).append(f"Its pick-up timer {pickup_name(name)} taken off.")


def _drop_kill(w, counter):
    rows = w.tables.get("weenie_properties_string", [])
    keep = [r for r in rows if not (r.get("type") in KILL_SLOTS and fold(r.get("value") or "") == fold(counter))]
    gone = len(rows) - len(keep)
    rows[:] = keep
    return gone


def _drop_stamp(w, flag):
    gone = 0
    for es in list(w.emotes):
        if es.fields.get("category") != DEATH:
            continue
        acts = [a for a in es.actions if not (a.get("type") == _ET["StampQuest"]
                                               and fold(a.get("message") or "") == fold(flag))]
        if len(acts) != len(es.actions):
            gone += len(es.actions) - len(acts)
            for i, a in enumerate(acts):
                a["order"] = i
            es.actions[:] = acts
            if not acts:
                w.emotes.remove(es)
    return gone


def _put_on(g, given, load, said, out, reading):
    name = g.name
    if g.kind == D.KILL:
        counter = D.counter_of(g.does)
        for orig, c in zip(given.creatures, g.creatures):
            w = load(orig, CREATURE)
            _need_creature(w, reading.label(orig), "count as a kill")
            have = [(slot, _string(w, slot)) for slot in KILL_SLOTS]
            if any(fold(v or "") == fold(counter) for _s, v in have):
                continue
            free = [slot for slot, v in have if not v]
            if not free:
                raise ValueError(f"{reading.label(orig)} already carries three kill quests "
                                 f"({', '.join(v for _s, v in have)}): ACE reads KillQuest, KillQuest2 and "
                                 f"KillQuest3 alone (Creature_Death.cs:44-49), so it cannot count for {counter} too.")
            DR.set_prop(w, DR.STRING, free[0], counter)
            others = [v for _s, v in have if v]
            said.setdefault(w.class_id, []).append(
                f"Kill quest string {_slot_name(free[0])} = {counter}: each kill counts for a player who has the task."
                + (f" It already counts for {', '.join(others)}." if others else ""))
            if others:
                out.warnings.append(f"{reading.label(orig)} already counts for {', '.join(others)}; it now counts "
                                    f"for {counter} too ({len(others) + 1} of the 3 kill quests ACE reads).")
    elif g.kind == D.BOSS:
        flag = D.flag_of(g.does)
        for orig in given.creatures:
            w = load(orig, CREATURE)
            _need_creature(w, reading.label(orig), "mark its killer")
            if DR.has_action(w, DEATH, None, _ET["StampQuest"], flag):
                continue
            sets = DR.sets_for(w, DEATH)
            how = DR.add_actions(w, DEATH, None, [DR.action(0, _ET["StampQuest"], message=flag)])
            said.setdefault(w.class_id, []).append(f"On death it marks its killer with {flag} ({how}).")
            if sets and max(float(es.fields.get("probability") or 0) for es in sets) < 1:
                out.warnings.append(f"{reading.label(orig)}'s Death sets are rolled and the highest is under 1: "
                                    f"on some deaths none runs, and the killer is not marked.")
    elif g.kind == D.BRING:
        item = item_of(g)
        item_name = (load(item_of(given), ITEM).name if g.item_timer or restriction_of(g) else "") or \
            (reading.facts[item].name if item in reading.facts else reading.base_name(item))
        for orig in given.droppers:
            w = load(orig, CREATURE)
            _need_creature(w, reading.label(orig), "drop the item")
            rows = w.tables.setdefault(M.CREATE_LIST, [])
            if any(r.get("destination_Type") == CONTAIN_TREASURE and int(r.get("weenie_Class_Id") or 0) == item
                   for r in rows):
                continue
            left_open = M.drop_chances(rows)[1]
            if 0 < left_open < 1:
                rows.append({"object_Id": w.class_id, "destination_Type": CONTAIN_TREASURE, "weenie_Class_Id": 0,
                             "stack_Size": 0, "palette": 0, "shade": round(1 - left_open, 6), "try_To_Bond": False,
                             "_comment": "Create nothing for ContainTreasure"})          # ACE's own comment
                said.setdefault(w.class_id, []).append(
                    "A \"nothing\" row first ends the rolled drops above it, so the item is rolled on its own.")
            rows.append({"object_Id": w.class_id, "destination_Type": CONTAIN_TREASURE, "weenie_Class_Id": item,
                         "stack_Size": 0, "palette": 0, "shade": 1.0, "try_To_Bond": False,
                         "_comment": f"Create {item_name} ({item}) for ContainTreasure"})
            said.setdefault(w.class_id, []).append(f"Drops {reading.label(item) if item in reading.facts else item} "
                                                   f"on death, always (ContainTreasure, shade 1).")
        if g.item_timer:
            w = load(item_of(given), ITEM)
            now = _string(w, QUEST_STRING)
            timer = pickup_name(name)
            if now and fold(now) != fold(timer):
                raise ValueError(f"{reading.label(item_of(given))} already carries the pick-up timer {now}: an item "
                                 f"has one Quest string, and another quest's would be lost.")
            if not now:
                DR.set_prop(w, DR.STRING, QUEST_STRING, timer)
                said.setdefault(w.class_id, []).append(
                    f"Its pick-up timer {timer}: taken from a corpse or a generator, it marks the player, and a "
                    f"player marked too recently cannot pick another up.")
            if stacks(w):
                unstack(w)
                said.setdefault(w.class_id, []).append(UNSTACK_SAID)
                out.warnings.append(
                    f"{reading.label(item_of(given))} stacks, and one joining a stack already in the pack is never "
                    f"checked against the pick-up timer, so it is made unable to stack (MaxStackSize 1): the timer "
                    f"is checked on every one picked up, each takes a pack slot of its own, and the hand-in still "
                    f"counts and takes them all."
                    + (f" The project's own {reading.label(item_of(given))} keeps stacking: the quest uses the copy, "
                       f"WCID {w.class_id}." if item_of(given) in reading.facts else ""))
        mark = restriction_of(g)
        if mark:
            _put_restriction(load(item_of(given), ITEM), mark, reading.label(item_of(given)), said, out)


def _put_restriction(w, mark, label, said, out):
    """The item to bring made to need the mark `mark` to be picked up ("Every time" with "Needs level"): its
    QuestRestriction (string 37), asked before any pick-up from the world or a container not the player's
    (module docstring, "Every time"); a stacking item made unable to stack, as for the pick-up timer."""
    now = _string(w, RESTRICTION)
    if now and fold(now) != fold(mark):
        raise ValueError(f"{label} already needs the quest {now} to be picked up (its QuestRestriction): an item "
                         f"has one, and another quest's would be lost.")
    if not now:
        DR.set_prop(w, DR.STRING, RESTRICTION, mark)
        said.setdefault(w.class_id, []).append(
            f"QuestRestriction {mark}: only a player marked {mark} (a click on the NPC at the level) can pick it up.")
    if stacks(w):
        unstack(w)
        said.setdefault(w.class_id, []).append(UNSTACK_RESTRICTION_SAID)
        out.warnings.append(f"{label} stacks, and one joining a stack already in the pack is never checked "
                            f"against its QuestRestriction, so it is made unable to stack (MaxStackSize 1): each "
                            f"takes a pack slot of its own.")


def _slot_name(slot):
    return {KILL_SLOTS[0]: "KillQuest", KILL_SLOTS[1]: "KillQuest2", KILL_SLOTS[2]: "KillQuest3"}[slot]


def _need_creature(w, label, what):
    if w.type not in CREATURE_TYPES:
        raise ValueError(f"{label} is not a creature, so it cannot {what}.")


def _warn(g, reading, out):
    name = g.name
    if g.kind == D.BRING and D.every_of(_q(g)) and not g.does.get("wide"):
        out.warnings.append(f"{name}: the NPC is set to accept gifts (AllowGive): each one handed over is taken, "
                            f"one at a time, and any other item it has no set for is handed back.")
    if g.kind == D.BOSS:
        out.warnings.append(f"{name}: the boss's death marks only the player who dealt the last blow (or the "
                            f"owner of the pet that did), not the fellowship. For everyone who helped, make it "
                            f"\"Kill creatures\" with 1 kill.")
    if g.kind == D.BRING and g.item_timer and not g.droppers:
        out.warnings.append(f"{name}: the item's pick-up timer is checked only when it is picked up from a corpse "
                            f"or from a generator. One placed loose on a landblock is picked up with no check and "
                            f"no mark: put it under a generator, or have a creature drop it.")
    for row in rows_of(g):
        k = row.name.casefold()
        if k in reading.base_quests:
            out.warnings.append(f"Base ACE already has a quest named {reading.base_quests[k]}: importing this "
                                f"file would replace it.")
    if g.finisher and not str(g.does["quest"].get("go_see") or "").strip():
        out.warnings.append(GO_SEE_EMPTY.format(name=name, npc=reading.label(g.finisher)))
    if g.kind == D.KILL and not g.creatures:
        out.warnings.append(f"{name}: no creature counts for {D.counter_of(g.does)} yet.")
    if g.kind == D.BOSS and not g.creatures:
        out.warnings.append(f"{name}: no creature's death marks {D.flag_of(g.does)} yet.")


# ---- checks -----------------------------------------------------------------------------

@dataclass
class Problem:
    """One thing wrong, in words: `kind` one of the PROBLEM names, `quest` its name,
    `wcids` the boxes it is about."""
    kind: str
    words: str
    quest: str = ""
    wcids: list = field(default_factory=list)


NO_START, NO_SOURCE, NO_KILLERS, NO_REWARD, NEVER_STAMPED, ROWS_DIFFER = (
    "no start", "hand-in from nowhere", "kill task with no creatures", "reward that does not exist",
    "tested, never stamped", "rows differ")


def problems(reading, graphs=None):
    """What is wrong with the project's quests and `graphs` (more, not yet saved:
    [QuestGraph]): a quest with no way to start, a hand-in item nothing in the project
    gives, drops or makes, a kill task or boss whose creatures are neither in the
    project nor to be copied, a reward item that does not exist, a quest name tested
    but stamped by nothing in the project and not one of Base ACE's, and two quests
    sharing a name with different rows. [Problem]."""
    out = []
    # a draft stands in for the saved quest it was copied from (same NPC, same name): the
    # saved one is what the draft replaces, so its findings are not said beside the draft's
    drafts = list(graphs or [])
    every = [q for q in reading.quests
             if not any(d is not q and d.npc == q.npc and d.name.casefold() == q.name.casefold() for d in drafts)
             ] + [g for g in drafts if not any(g is q for q in reading.quests)]
    facts = reading.facts
    made = set()
    for f in facts.values():
        made.update(f.gives)
        made.update(f.drops)
        made.update(f.generates)
    for g in every:
        if g.does is None:
            if g.npc is None:
                out.append(Problem(NO_START, f"{g.name}: no NPC in the project starts it. " + " ".join(g.reasons),
                                   g.name, [ln.src for ln in g.stored]))
            continue
        if not g.npc or (g.npc not in facts and not reading.base_name(g.npc)):
            out.append(Problem(NO_START, f"{g.name}: no NPC gives it, so it can never start.", g.name,
                               [g.npc] if g.npc else []))
        elif g.does.get("mode") != D.QUEST:
            out.append(Problem(NO_START, f"{g.name}: its NPC does not give a quest.", g.name, [g.npc]))
        item = item_of(g)
        if item and not g.droppers and item not in made:
            out.append(Problem(NO_SOURCE, f"{g.name}: nothing in the project gives, drops or makes "
                                          f"{reading.label(item)}, the item handed in. It may still come from "
                                          f"Base ACE's loot or another quest.", g.name, [item]))
        if g.kind in (D.KILL, D.BOSS):
            lost = [c for c in g.creatures if c not in facts and not reading.base_name(c)]
            blank = [c for c in lost if reading.is_stub(c)]
            lost = [c for c in lost if c not in blank]
            if blank:
                out.append(Problem(NO_KILLERS, f"{g.name}: " + " ".join(reading.stub_words(c) for c in blank),
                                   g.name, blank))
            if (not g.creatures or lost):
                out.append(Problem(NO_KILLERS, f"{g.name}: " + (
                    f"{', '.join(map(str, lost))} is neither in the project nor in Base ACE to be copied."
                    if lost else "no creature in the project counts for it, and none is to be copied."),
                    g.name, lost))
        reward = reward_of(g)
        if reward and reward not in facts and reading.is_stub(reward):
            out.append(Problem(NO_REWARD, f"{g.name}: the reward " + reading.stub_words(reward), g.name, [reward]))
        elif reward and reward not in facts and not reading.base_name(reward):
            out.append(Problem(NO_REWARD, f"{g.name}: the reward WCID {reward} is neither in the project nor in "
                                          f"Base ACE.", g.name, [reward]))
    tested, written = {}, set()
    for f in facts.values():
        for k, n in f.tests.items():
            tested.setdefault(k, (n, []))[1].append(f.wcid)
        written.update(f.writes)
    for g in graphs or []:
        if g.does is not None and g.npc:
            for q in rows_of(g):
                written.add(q.name.casefold())
    for k, (n, wcids) in sorted(tested.items()):
        if k not in written and k not in reading.base_quests:
            out.append(Problem(NEVER_STAMPED, f"{n} is tested by {', '.join(reading.label(w) for w in wcids)} "
                                              f"but nothing in the project stamps it, and Base ACE has no quest "
                                              f"of that name.", n, wcids))
    want = {}
    for g in every:
        for q in rows_of(g):
            want.setdefault(q.name.casefold(), []).append((q, g))
    for k, (q, path) in reading.rows.items():
        want.setdefault(k, []).append((q, None))
    for k, got in sorted(want.items()):
        kinds = {(int(q.min_delta), int(q.max_solves)) for q, _g in got}
        if len(kinds) > 1:
            out.append(Problem(ROWS_DIFFER, f"{got[0][0].name} is wanted as " + " and as ".join(
                f"(min_Delta {a}, max_Solves {b})" for a, b in sorted(kinds)) + " by different quests: the "
                "server has one row of a name.", got[0][0].name,
                sorted({g.npc for _q, g in got if g is not None and g.npc})))
    return out
