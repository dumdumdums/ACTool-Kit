"""What an NPC does: a plain description in, emote sets, properties, create-list rows
and quest rows out. No Qt. The NPC Builder's "Actions" tab (panels/npcbuilder/npcaction.py)
edits the description; the builder writes what `build` gives onto the weenie
`core.npc.new_weenie` makes (`apply`), and the quest rows into the project's quests
folder through `core.questevent`'s writer.


Every mechanic below was read in ACEmulator/ACE @ aadedb3 (paths under
`Source/`); the stock pattern each form copies is named with it.

**Says to the player who clicks it** - category 7 Use sets, the player the target
(`WorldObject_Use.cs:74-126`; ActivationResponse unset reads as Use, `WorldObject_
Properties.cs:2890-2894`). Each line a Tell (10): the clicking player alone
(`EmoteManager.cs:1371-1378`). "One after another": one set, probability 1, every line
in order, each after a second's delay (the delay is waited before an action,
`EmoteManager.cs:1623-1632`). "At random": one set a line, probabilities i/n, so each
click rolls once and one line is said, each as often as the others (the ladder,
`EmoteManager.cs:1512-1553`; stock 0.5/1 and 0.333/0.666/1). "Turns to the player":
TurnToTarget (12) first (`:1417-1422`); a gesture is a Motion (5), extent 1 its speed,
played in NonCombat and back to Ready (`:879-975`; stock 9219 Ivory Crafter, 22936). A
Use set is written only when there is a line to say or a quest to check; with one,
ItemUseable Remote (int 16 = 32) is written whatever the Who box's tick (the server does
not read it, `Player_Use.cs:67`; whether the client sends a use without it is the
fact sheet's test 1, so the stock value is written).

**Says aloud to everyone nearby** - category 5 HeartBeat sets, Style NonCombat and
Substyle Ready (the stance a Creature starts in, `Creature.cs:140`; a set is kept only
for the current stance, `EmoteManager.cs:1531-1537`), each a Say (8), extent 20, as stock
80092 Gladys: every player within 96 m hears it (`:1117-1130`). A heartbeat comes every
HeartbeatInterval (float 1) seconds, 5 unset (`WorldObject_Tick.cs:40-67`); 5 is
written, as on 2,814 of base ACE's 3,093 weenies with HeartBeat sets. One roll each
beat: "about every N seconds" is a chance of 5/N a beat (at most 1), shared evenly
between the lines (a ladder of n sets, each 5/(N n) above the last).

**Gives a quest** - a quest row (`core.questevent.Quest`) and the sets that use it:

* Repeat: "Never" is min_Delta 0, max_Solves 1 (stock 48777's
  `GraverobberStarted_0213`): once stamped InqQuest succeeds for ever
  (`QuestManager.cs:266-278, 334-365`). "After N hours" is min_Delta N x 3600,
  max_Solves -1 (stock 22936's 20 hours).
* **Bring me an item** - a category 1 Refuse set for the item's WCID, so the item stays
  on the player until the set decides (`Player_Inventory.cs:3461-3467`; stock 52800's
  Refuse + TakeItems): InqQuest (21) Q; QuestSuccess Q says the "too soon" line;
  QuestFailure Q tests InqOwnsItems (76, the count wanted, `EmoteManager.cs:580-594`)
  before anything is taken; TestSuccess takes them (TakeItems 74, which does not
  branch, `:1297-1330`), says the thanks line, stamps Q (22) and rewards; TestFailure
  says the "too few" line. AllowGive is not needed for a Refuse set.
* **Talk to me** - stock 48777: the Use set(s) end in InqQuest Q; QuestSuccess Q the
  "already done" line; QuestFailure Q the first-time line, StampQuest Q, rewards.
* **Kill creatures** - stock 31655 Alessandro Mardor: the Use set(s) end in InqQuest Q
  (the repeat timer); QuestSuccess Q the "too soon" line; QuestFailure Q asks
  InqQuestSolves (30) `QKills@N` (min N, max 2147483647); its QuestFailure asks
  `QKills@1-(N-1)` (min 1, max N-1), whose QuestFailure starts the task (the start line,
  SetQuestCompletions (70) QKills 0: the entry exists, so kills count,
  `QuestManager.cs:583-630`) and whose QuestSuccess says "not done yet"; QuestSuccess
  `QKills@N` says the done line, stamps Q, erases QKills (31) and rewards. With N 1 the
  middle band is left out. A second row, QKills (min_Delta 0, max_Solves N), is the
  counter: a kill task needs a row (`:598-603`) and stops at max_Solves. The creatures
  that count carry KillQuest (string 45) = QKills (`Creature_Death.cs:44-49`); the
  builder never edits another weenie, it says so.
* **Kill the boss** (`BOSS`, added for the Encounters panel's quest builder, Nov 19;
  offered on the Actions tab too) - stock 72747 Marcus Manfried with 72755 Acid
  Zenith: the Use set(s) end in InqQuest Q (the repeat timer); QuestSuccess Q says the
  "too soon" line; QuestFailure Q asks InqQuest `QKilled`, the flag the boss's own
  Death set stamps on its killer (`EmoteManager.cs:1998-2007`: the last damager, or a
  pet's owner, alone); QuestFailure `QKilled` says the start line; QuestSuccess
  `QKilled` says the done line, stamps Q, erases `QKilled` (so the boss can be killed
  again for the next run) and rewards. `QKilled`'s row is (min_Delta 0, max_Solves 1),
  as stock `AcidZenithDead`'s: stamped once it can not be solved again, so InqQuest
  succeeds (`QuestManager.cs:266-278, 334-365`). The NPC side alone is written here;
  the boss's Death set is the quest builder's (`core/encounter/quests.py`).
* **Needs level** (the quest builder's switch, every kind, "how do we add this to every quest type?"): `quest["level"]` None (no gate, and
  every kind writes what it wrote before, byte for byte) or N, at least 1 (below 1 is
  refused, `LEVEL_LOW`), and `quest["below"]` the line said below it. Read in his fork
  ACEmulator/ACE @ 7aab12b: InqIntStat (36) asks the property `stat` of the target -
  the player who clicked, or who handed the item over (`OnUse`, `EmoteManager.cs:1917-1920`;
  a Refuse set runs with the giver as target and the item left with him, `Player_Inventory.cs:3464-3471`) - and runs
  the TestSuccess set named by its message when min <= value <= max, a blank bound none
  (int.MinValue, int.MaxValue), else TestFailure, or TestNoQuality when the property is
  absent and such a set exists (`EmoteManager.cs:554-569`); Level is PropertyInt 25
  (`PropertyInt.cs:45`), always set on a player, so no TestNoQuality set is written. The
  gate is the only test in its set: the Use sets (or the Bring's Refuse set) end in
  InqIntStat `<Quest>Level` (`gate_name`), stat 25, min N, no max, where they asked the
  quest's own first test; that test (InqQuest Q) moves alone into TestSuccess `<Quest>Level`,
  and the line alone into TestFailure `<Quest>Level` (left out with no line: nothing is
  said). So below the level nothing else runs, and on a Bring the item, never taken by a
  Refuse set (`Player_Inventory.cs:3461-3467`), stays with the player: TakeItems is only
  behind the gate's success and the count's. No quest row is written for the gate. The
  shape is stock 36533 Guard Taziq's gate in front of its kill task (`core/npcparts.py`,
  KILL_COUNT_GATED, which asks 100-999 and so is read wide, not as this); the wide reader
  opens the builder's own gated quests as their kind behind a gate (`npcparts.gated`).
* **Every time** (the quest builder's third answer to "Can be done again", Bring me an item only; his,
  Dec 17: "we need to include 1 2 and 4", 2 a hand-in that repeats, a trophy collector): `quest["every"]`
  False (every kind writes what it wrote before, byte for byte) or True. Read in ACEmulator/ACE @ aadedb3
  at `7aab12b` (`Source/ACE.Server/`): an item handed to an NPC is matched by its WCID, a Refuse set first,
  then a Give set (`WorldObjects/WorldObject.cs:266-284`); a Give set takes the item only when the NPC has
  AllowGive (bool 8, read from the NPC: `WorldObjects/Player_Inventory.cs:3441-3442`,
  `WorldObject_Properties.cs:3299-3303`), and then exactly one from a stack whatever was offered
  (`Player_Inventory.cs:3443-3446`), runs the set and destroys the item (`:3458-3460`); without AllowGive it
  is handed back, "is not accepting gifts right now" (`:3471-3476`); with no set it is handed back (`:3496-
  3497`); while the NPC's emote runs it is refused (`:3426-3431`); a set's probability is rolled
  (`Managers/EmoteManager.cs:1546-1551`), so probability 1. So it is written as stock 15809's Give-set
  shape (`core/npcparts.py`, GIVE_ALWAYS), which the wide reader already opens: one Give set (6) for the
  item, probability 1 - TurnToTarget when the NPC turns, the thanks line, StampQuest Q, the rewards - and
  AllowGive True on the NPC; no Refuse set, no count (the count and hours write nothing). Q is stamped so
  the builder can find and name the quest again, and Q's row is (0, -1): Stamp adds the player's entry, then
  counts every later stamp unless the row's max_Solves is reached (`Managers/QuestManager.cs:173-215,
  282-291`), so a (0, 1) row would stop counting after one and -1 never does; the row is written so the quest
  has its file like every other kind. **With "Needs level"**: the item is taken before a Give set runs (`Player_Inventory.cs:
  3443-3460`), so the gate is not on the hand-in but on the click: the Use set(s) end in the level gate as
  above, its TestSuccess stamps `<Quest>Accepted` (`accepted_name`), alone, and its TestFailure says the line;
  `<Quest>Accepted`'s row is (0, 1), stamped once and kept for ever (`QuestManager.cs:196-200`). The quest
  builder puts that name on the item as its QuestRestriction (string 37, `core/encounter/quests.py`): a pick-up
  from the world or a container not the player's is refused, WeenieError ItemRequiresQuestToBePickedUp, unless
  the player has the quest at all (`Player_Inventory.cs:1062, 1204-1213, 1616`; `QuestManager.cs:94-103,
  528-536`). The Give set itself is not gated, so no item is lost to the gate. The wide reader opens the click
  as ACCEPT behind its gate (`core/npcparts.py`).
* Rewards, last in their set and in this order: the fixed XP - AwardNoShareXP (62,
  amount_64: the player alone, `EmoteManager.cs:142-147`, `EarnXP` with ShareType.None)
  or, ticked "Shared with the fellowship", AwardXP (2, amount_64: `:170-184`,
  ShareType.All, split by a fellowship that shares XP, `Player_Xp.cs:53-68`); then the
  XP by level - AwardLevelProportionalXP (49: `percent` a fraction of the XP from the
  player's level to the next, 0.1 for 10%, as stock writes 0.2, 0.4 and 1; cut to
  `max_64` and raised to `min_64` where each is above 0, `EmoteManager.cs:126-133`,
  `Player_Xp.cs:441-455`; earned with ShareType.Allegiance, so never split by a
  fellowship), written as 449 of stock's 618 are: min_64 and max_64 always (0 for
  none), display False; the two are separate awards, so with both the player gets
  both, added; then the luminance - AwardLuminance (113, amount_64: the player alone,
  `EmoteManager.cs:135-140`, `EarnLuminance(Amount64 ?? HeroXP64, XpType.Quest, ShareType.None)`; the amount is
  scaled by the server's luminance_modifier and quest_lum_modifier and by the player's XP-and-luminance
  enchantments, `Player_Luminance.cs:15-30`; `AddLuminance` adds nothing, and says nothing, to a player whose
  available luminance equals his maximum, which is 0 until he can earn it, `:52-58`; else it adds up to the
  room left and tells him "You've earned N Luminance." with the whole amount, `:60-69`; fork `7aab12b`), the
  `luminance` field of the quest, 0 or none for none, put where `_set_xp` puts it, after the XP and before the item; then Give (3) - last, since a full pack gets nothing and the set goes on
  (`Player_Inventory.cs:3741-3830`), so nothing after it is lost. Defaults write what
  this tab wrote before (XP not shared, no XP by level), byte for byte.
* The "@" in `QKills@10` is a label only: the stamp and the count use the name before
  it, the branch the whole text (`QuestManager.cs:494-504`, `EmoteManager.cs:1524-1527`).

**Runs a shop** - weenie type 12 Vendor (`WorldObjectFactory.cs:57-58`), with every
property the vendor is disabled without (`Vendor.cs:77-121`): MerchandiseItemTypes
(int 74) from the "Buys" ticks, MerchandiseMinValue 0 and MaxValue 1,000,000 (int 75,
76; the server does not read them, `GameEventApproachVendor.cs:15-21`; base ACE's
commonest), BuyPrice and SellPrice (float 37, 38; `Vendor.cs:588-622`), and
DealMagicalItems True (bool 39, as 1,155 of 1,179 stock vendors). UseRadius 3 is
already written for every NPC (Close runs only with one, `Vendor.cs:323-363`). The
"For sale" list is create-list rows of destination 4 Shop, stack -1 (`Vendor.cs:126-
171`). The four lines are category 2 Vendor sets with vendor_Type Open 1, Close 2, Sell
3, Buy 4, each a Tell (stock 2047 Ringoshu), at probability 1 (stock writes 0.8, so one
time in five says nothing: a line written here is always said). A shop has no Use set:
one could keep it busy past its Open line (the fact sheet's test 6).

**Reading an NPC back** (`describe`, for the quest builder, which shows and edits an
NPC's quest in this same format). A
description is worked out from the weenie's own sets (the Use sets' lines and gesture,
the Refuse set's item, each branch's line, the rewards, the HeartBeat Says, the shop's
rows and properties), the quest's hours from its row when the caller gives the rows,
and then *checked*: `build` of that description must give back, set for set and
action for action, the sets the weenie has, and its properties and Shop rows. Nothing
is guessed: a weenie whose sets differ in anything (a delay, an extent, a probability,
one more action) is not in the format, and `Described.reasons` says which sets in
plain words. `Described.whole` is True when every emote set of the weenie is the
builder's; a weenie whose other sets are all of categories this module never writes
(Death, Generation, ...) still reads, its other sets listed in `other` and kept as
they are by `unapply` and `apply`; one with another set of a category written here
(a second Use set, a QuestSuccess for another name, a Give set) does not read, since
that set would change what the builder's sets do. The round trip: `build(describe(w)
.does)` is the weenie's own sets, so `unapply` then `apply` writes it again byte for
byte; and for a description the tab can make, `describe` of the weenie gives the same
description back, the fields that write nothing aside (`same`). The quest builder also
reads a quest it added beside an NPC's own sets of these categories
(`core.encounter.quests.described`): it calls `describe` on the builder's part alone,
with `props=False` (the NPC's own property values are kept beside an added quest), and
marks what it read `kept`.

**The wide format**. Where the narrow reading above does not hold an NPC, `describe_wide` reads
its quest parts as lists, every set whole, and the description carries them in
`does["wide"]`: `parts` (each `{"kind", "trigger", "item", "names", "asks", "sets"}`, a set
`{"role", "fields", "actions"}` with every column), `rows` (the quest rows of the names
it writes, as given), `props` and `sets` (properties and plain sets `widen` carries for
a new quest; none for an NPC read), and `was` (the single fields as read). `build` of a
wide description writes the parts' sets exactly, then makes on copies of them the
changes made through the single fields (`_apply_view`), or says in `Action.blocked` what
they cannot change. The single fields are filled from the first part, so a screen of
the narrow format still shows and edits one line per reply. `widen` turns a new quest's
description into the wide format, writing exactly what it wrote; `counter_of` and
`flag_of` give the counter and boss flag as written.
"""
import copy
from dataclasses import dataclass, field

from . import npcparts as P
from .questevent import Quest
from .weenie.model import EmoteSet

TALK, QUEST, SHOP = "talk", "quest", "shop"
BRING, TALK_TO, KILL = "bring", "talkto", "kill"
BOSS = "boss"                       # the quest builder's and the Actions tab's (module docstring)

# category (EmoteCategory)
C_REFUSE, C_VENDOR, C_HEARTBEAT, C_USE, C_QSUCCESS, C_QFAILURE, C_TSUCCESS, C_TFAILURE = 1, 2, 5, 7, 12, 13, 22, 23
# action (EmoteType)
A_GIVE, A_MOTION, A_SAY, A_TELL, A_TURN = 3, 5, 8, 10, 12
A_INQ_QUEST, A_STAMP, A_INQ_SOLVES, A_ERASE, A_NOSHARE_XP, A_SET_SOLVES, A_TAKE, A_INQ_OWNS = (
    21, 22, 30, 31, 62, 70, 74, 76)
A_SHARED_XP, A_LEVEL_XP = 2, 49     # AwardXP, AwardLevelProportionalXP
A_LUMINANCE = 113                   # AwardLuminance
A_INQ_INT, I_LEVEL = 36, 25         # InqIntStat, and the stat a level gate asks: PropertyInt.Level
V_OPEN, V_CLOSE, V_SELL, V_BUY = 1, 2, 3, 4
NONCOMBAT, READY = 0x8000003D, 0x41000003
SAY_EXTENT = 20                     # stock 80092's
HEARTBEAT = 5.0                     # seconds: unset reads as this, and it is written
EVER = 2147483647                   # InqQuestSolves' "no top", as stock 31655 writes it
VENDOR = 12                         # WeenieType.Vendor
SHOP_DEST = 4                       # DestinationType.Shop
I_USEABLE, USE_REMOTE = 16, 32
I_MERCH_TYPES, I_MERCH_MIN, I_MERCH_MAX = 74, 75, 76
F_HEARTBEAT, F_BUY, F_SELL = 1, 37, 38
B_MAGIC = 39
B_ALLOW_GIVE = 8                    # PropertyBool.AllowGive: a Give set takes the item only with it ("Every time")
C_GIVE = 6                          # EmoteCategory.Give
MERCH_MAX = 1000000
SELL_PRICE, BUY_PRICE = 1.5, 0.9    # base ACE's commonest

# the gestures offered: (words, MotionCommand); the four the fact sheet's stock sets use
GESTURES = (("None", 0), ("Bow", 0x1300007D), ("Wave", 0x13000087), ("Nod", 0x13000083),
            ("Shrug", 0x13000086))
# what a shop buys: (words, ItemType bits), the kinds base ACE's 1,179 vendors buy most first
BUYS = (("Trade notes", 262144), ("Gems", 2048), ("Scrolls and books", 8192), ("Odds and ends", 128),
        ("Melee weapons", 1), ("Missile weapons", 256), ("Food and drink", 32), ("Clothing", 4),
        ("Packs", 512), ("Salvage", 1073741824), ("Armour", 2), ("Keys", 16384),
        ("Trophies and junk", 1024), ("Fletching supplies", 134217728 | 33554432),
        ("Spell components", 4096), ("Wands, staffs and orbs", 32768), ("Mana stones", 524288),
        ("Jewellery", 8), ("Cooking supplies", 4194304), ("Alchemy supplies", 8388608 | 67108864),
        ("Tinkering tools", 536870912))

ACTION_COLUMNS = ("order", "type", "delay", "extent", "motion", "message", "test_String", "min", "max",
                  "min_64", "max_64", "min_Dbl", "max_Dbl", "stat", "display", "amount", "amount_64",
                  "hero_X_P_64", "percent", "spell_Id", "wealth_Rating", "treasure_Class", "treasure_Type",
                  "p_Script", "sound", "destination_Type", "weenie_Class_Id", "stack_Size", "palette", "shade",
                  "try_To_Bond", "obj_Cell_Id", "origin_X", "origin_Y", "origin_Z", "angles_W", "angles_X",
                  "angles_Y", "angles_Z")
SET_COLUMNS = ("category", "probability", "weenie_Class_Id", "style", "substyle", "quest", "vendor_Type",
               "min_Health", "max_Health")


def blank():
    """A description that writes nothing: the NPC as it was before this tab."""
    return {
        "mode": TALK,
        "click": {"lines": [], "random": False, "turn": True, "gesture": 0},
        "aloud": {"on": False, "lines": [], "every": 60},
        "quest": {"kind": BRING, "name": "", "hours": 0,
                  "item": 0, "count": 1, "took": "", "too_few": "",
                  "first": "", "kills": 10, "start": "", "not_yet": "", "done": "", "again": "",
                  "reward": 0, "reward_count": 1, "xp": 0,
                  "xp_shared": False, "level_xp": 0.0, "level_least": 0, "level_most": 0, "luminance": 0,
                  "level": None, "below": "", "every": False, "finisher": 0, "go_see": ""},
        "shop": {"sells": [], "sell_price": SELL_PRICE, "buy_price": BUY_PRICE, "buys": 262144,
                 "open": "", "close": "", "sell": "", "buy": ""},
    }


def quest_name(text):
    """A quest name as one CamelCase word: letters and digits kept, every word after a
    space or other mark given a capital ("find the crystal" -> "FindTheCrystal"). An
    underscore is kept, the next letter a capital too ("Harbour_News" and Dec 19:
    a quest's name may hold one, never a space). "@" goes: the server reads it as the end of the name."""
    out, up = [], True
    for ch in str(text or ""):
        if ch.isascii() and ch.isalnum():
            out.append(ch.upper() if up else ch)
            up = False
        elif ch == "_" and out and out[-1] != "_":
            out.append(ch)
            up = True
        else:
            up = True
    return "".join(out).rstrip("_")


def counter_name(name):
    """The kill counter's quest name, and what each creature that counts carries."""
    return name + "Kills" if name else ""


def gate_name(name):
    """The name a level gate's InqIntStat and its two replies are found by ("Needs level")."""
    return name + "Level" if name else ""


def started_name(name):
    """The "started" stamp of a quest finished at another NPC: the giver stamps it, the finisher asks how many
    times it was stamped and erases it when the quest is done ("A second NPC")."""
    return name + "Started" if name else ""


def accepted_name(name):
    """The mark a click gives a player of the level, on "Every time" with "Needs level": the item to bring
    carries it as its QuestRestriction, so only a marked player can pick the item up (module docstring)."""
    return name + "Accepted" if name else ""


def every_of(q):
    """Whether a quest is "Every time": a Bring me an item handed in again and again (module docstring)."""
    return q.get("kind", BRING) == BRING and bool(q.get("every"))


def boss_flag_name(name):
    """The flag a boss's Death set stamps on its killer, for a "Kill the boss" quest."""
    return name + "Killed" if name else ""


@dataclass
class Action:
    """What a description writes. `emotes` the sets; `ints`, `floats`, `bools` [(type,
    value)]; `wtype` the weenie type or None (unchanged); `create` create-list rows (put
    after the outfit's); `quests` [core.questevent.Quest]; `said` what is written, in
    words; `missing` why a part is not written yet, in words."""
    emotes: list = field(default_factory=list)
    ints: list = field(default_factory=list)
    floats: list = field(default_factory=list)
    bools: list = field(default_factory=list)
    wtype: int = None
    create: list = field(default_factory=list)
    quests: list = field(default_factory=list)
    said: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    blocked: list = field(default_factory=list)

    @property
    def empty(self):
        return not (self.emotes or self.ints or self.floats or self.bools or self.wtype is not None
                    or self.create or self.quests)


def action(order, type_, delay=0, extent=1, **cols):
    a = {c: None for c in ACTION_COLUMNS}
    a.update(order=order, type=type_, delay=delay, extent=extent)
    a.update(cols)
    return a


def emote_set(category, probability=1, **cols):
    f = {"object_Id": 0}
    f.update({c: None for c in SET_COLUMNS})
    f.update(category=category, probability=probability)
    f.update(cols)
    return EmoteSet(fields=f, actions=[])


def _item(wcid, count):
    """The columns of a Give, TakeItems or InqOwnsItems, as stock writes them."""
    return dict(destination_Type=0, weenie_Class_Id=int(wcid), stack_Size=int(count), palette=0, shade=0,
                try_To_Bond=False)


class _Acts:
    """A set's actions, each numbered as it is added; a Tell after the first action waits a
    second (the delay is waited before it)."""

    def __init__(self, es):
        self.es = es

    def add(self, type_, delay=0, **cols):
        self.es.actions.append(action(len(self.es.actions), type_, delay, **cols))

    def tell(self, text):
        self.add(A_TELL, 1 if self.es.actions else 0, message=text)


def _lines(lines):
    return [str(t).strip() for t in (lines or []) if str(t).strip()]


def _rewards(acts, q):
    xp, item = int(q.get("xp") or 0), int(q.get("reward") or 0)
    if xp > 0:
        acts.add(A_SHARED_XP if q.get("xp_shared") else A_NOSHARE_XP, amount_64=xp)
    level = round(float(q.get("level_xp") or 0), 8)
    if level > 0:
        acts.add(A_LEVEL_XP, min_64=max(0, int(q.get("level_least") or 0)),
                 max_64=max(0, int(q.get("level_most") or 0)), display=False, percent=level)
    if int(q.get("luminance") or 0) > 0:
        acts.add(A_LUMINANCE, amount_64=int(q["luminance"]))
    if item:
        acts.add(A_GIVE, **_item(item, max(1, int(q.get("reward_count") or 1))))


def _reward_words(q, names):
    out = []
    if int(q.get("xp") or 0) > 0:
        out.append(f"{int(q['xp']):,} XP " + ("shared with the fellowship" if q.get("xp_shared")
                                              else "to that player alone"))
    if float(q.get("level_xp") or 0) > 0:
        out.append(level_words(q.get("level_xp"), q.get("level_least"), q.get("level_most")))
    if int(q.get("luminance") or 0) > 0:
        out.append(f"{int(q['luminance']):,} luminance to that player alone")
    if int(q.get("reward") or 0):
        n = max(1, int(q.get("reward_count") or 1))
        nm = names.get(int(q["reward"])) or f"WCID {int(q['reward'])}"
        out.append(f"{n} x {nm}" if n > 1 else nm)
    return " and ".join(out)


def percent_text(fraction):
    """A fraction as the percent shown: 0.2 -> "20", 0.075 -> "7.5"."""
    return f"{round(float(fraction or 0) * 100, 6):g}"


def level_words(fraction, least=0, most=0):
    """XP by level in words: "20% of the XP to the player's next level (at least 1,000,
    at most 50,000)"."""
    bits = []
    if int(least or 0) > 0:
        bits.append(f"at least {int(least):,}")
    if int(most or 0) > 0:
        bits.append(f"at most {int(most):,}")
    return (f"{percent_text(fraction)}% of the XP to the player's next level"
            + (f" ({', '.join(bits)})" if bits else ""))


def both_words(q):
    """The line said when the fixed XP and the XP by level are both on, or ""."""
    if int(q.get("xp") or 0) > 0 and float(q.get("level_xp") or 0) > 0:
        return ("Both are given: the player gets the fixed XP and the XP by level, added together. "
                "XP by level is never shared with a fellowship.")
    return ""


def ladder(n, top=1.0):
    """n probabilities rising evenly to `top`, the last exactly `top`: each set of the
    ladder is then picked as often as the others."""
    out = [round(top * (i + 1) / n, 6) for i in range(n)]
    out[-1] = round(top, 6)
    return out


def chatter_chance(every):
    """The chance of a line on each 5-second heartbeat for one about every `every` seconds."""
    return min(1.0, HEARTBEAT / max(HEARTBEAT, float(every or HEARTBEAT)))


def _click_sets(click, then=None):
    """The Use sets: one with every line in order, or one a line on a ladder; each ends
    with `then(acts)` (a quest's check) when given. [] when there is nothing to say and
    nothing to check."""
    lines = _lines(click.get("lines"))
    if not lines and then is None:
        return []
    groups = [[t] for t in lines] if click.get("random") and len(lines) > 1 else [lines]
    out = []
    for p, group in zip(ladder(len(groups)), groups):
        es = emote_set(C_USE, p)
        acts = _Acts(es)
        if click.get("turn", True):
            acts.add(A_TURN)
        if click.get("gesture"):
            acts.add(A_MOTION, 1 if es.actions else 0, motion=int(click["gesture"]))
        for t in group:
            acts.tell(t)
        if then is not None:
            then(acts)
        out.append(es)
    return out


def _quest_row(name, hours, max_solves=None):
    if max_solves is not None:
        return Quest(name=name, min_delta=0, max_solves=max_solves)
    hours = int(hours or 0)
    return Quest(name=name, min_delta=hours * 3600, max_solves=-1) if hours > 0 else \
        Quest(name=name, min_delta=0, max_solves=1)


def _branch(category, quest, *build):
    es = emote_set(category, 1, quest=quest)
    acts = _Acts(es)
    for b in build:
        b(acts)
    return es if es.actions else None        # a branch with nothing to do is not written


def _say(text):
    text = str(text or "").strip()
    return (lambda acts: acts.tell(text)) if text else (lambda acts: None)


NEEDS_NAME = "The quest is not written until it has a name."
LEVEL_LOW = "The quest is not written until its level is 1 or more."


def level_of(q):
    """A quest's "Needs level": None (no gate), or the level as written (a whole number; below 1 is refused)."""
    v = q.get("level")
    if v is None or v is False:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _quest(d, out, names):
    q = d["quest"]
    name = quest_name(q.get("name"))
    kind = q.get("kind", BRING)
    if not name:
        out.missing.append(NEEDS_NAME)
        return None
    if kind == BRING and not int(q.get("item") or 0):
        out.missing.append("The quest is not written until the item to bring is picked.")
        return None
    if kind == KILL and int(q.get("kills") or 0) < 1:
        out.missing.append("The quest is not written until the number of kills is 1 or more.")
        return None
    level = level_of(q)
    if level is not None and level < 1:
        out.missing.append(LEVEL_LOW)
        return None
    if (d.get("finishes") or q.get("finisher")) and kind not in FINISHABLE:     # "A second NPC": not on a Bring
        out.missing.append(NOT_FINISHABLE)
        return None
    if every_of(q):
        return _every(d, out, names, name, level)
    hours = int(q.get("hours") or 0)
    if d.get("finishes"):
        return _finish(d, out, names, name, kind, hours)
    # the quest's own first test, and what asks first: the level gate alone in its set when there is one, the
    # quest's test then in the gate's TestSuccess and the line below it alone in its TestFailure (docstring)
    gate = gate_name(name) if level is not None else ""
    ask = lambda acts: acts.add(A_INQ_QUEST, message=name)                 # noqa: E731
    first = (lambda acts: acts.add(A_INQ_INT, message=gate, min=level, stat=I_LEVEL)) if gate else ask  # noqa: E731
    gates = [_branch(C_TSUCCESS, gate, ask), _branch(C_TFAILURE, gate, _say(q.get("below")))] if gate else []
    stamp = lambda acts: acts.add(A_STAMP, message=name)                  # noqa: E731
    reward = lambda acts: _rewards(acts, q)                                # noqa: E731
    again = _say(q.get("again"))
    sets = []
    if q.get("finisher"):
        rows = _start(d, out, names, name, kind, hours, first, gates)
    elif kind == BRING:
        item, count = int(q["item"]), max(1, int(q.get("count") or 1))
        test = name + "Brought"
        refuse = emote_set(C_REFUSE, 1, weenie_Class_Id=item)
        acts = _Acts(refuse)
        if d["click"].get("turn", True):
            acts.add(A_TURN)
        first(acts)
        sets += [refuse] + gates + [_branch(C_QSUCCESS, name, again),
                 _branch(C_QFAILURE, name, lambda a: a.add(A_INQ_OWNS, message=test, **_item(item, count))),
                 _branch(C_TSUCCESS, test, lambda a: a.add(A_TAKE, **_item(item, count)),
                         _say(q.get("took")), stamp, reward),
                 _branch(C_TFAILURE, test, _say(q.get("too_few")))]
        out.emotes += _click_sets(d["click"]) + sets
        nm = names.get(item) or f"WCID {item}"
        r = _reward_words(q, names)
        out.said.append(f"Quest {name}: a player who hands it " + (f"{count} x {nm}" if count > 1
                                                                    else nm)
                        + f" has {'them' if count > 1 else 'it'} taken" + (f" and gets {r}." if r else "."))
        rows = [_quest_row(name, hours)]
    elif kind == TALK_TO:
        out.emotes += _click_sets(d["click"], first) + gates
        out.emotes += [_branch(C_QSUCCESS, name, again),
                       _branch(C_QFAILURE, name, _say(q.get("first")), stamp, reward)]
        r = _reward_words(q, names)
        out.said.append(f"Quest {name}: the first click marks the player as done" + (f" and gives {r}." if r else "."))
        rows = [_quest_row(name, hours)]
    elif kind == BOSS:
        flag = boss_flag_name(name)
        out.emotes += _click_sets(d["click"], first) + gates
        out.emotes += [_branch(C_QSUCCESS, name, again),
                       _branch(C_QFAILURE, name, lambda a: a.add(A_INQ_QUEST, message=flag)),
                       _branch(C_QFAILURE, flag, _say(q.get("start"))),
                       _branch(C_QSUCCESS, flag, _say(q.get("done")), stamp,
                               lambda a: a.add(A_ERASE, message=flag), reward)]
        r = _reward_words(q, names)
        out.said.append(f"Quest {name}: kill the creature whose death marks its killer with {flag}, then come "
                        f"back" + (f" for {r}." if r else "."))
        rows = [_quest_row(name, hours), _quest_row(flag, 0, max_solves=1)]
    else:
        n = int(q["kills"])
        kills = counter_name(name)
        top, mid = f"{kills}@{n}", f"{kills}@1-{n - 1}"
        out.emotes += _click_sets(d["click"], first) + gates
        start = (lambda a: a.add(A_SET_SOLVES, message=kills, amount=0))   # noqa: E731
        out.emotes += [_branch(C_QSUCCESS, name, again),
                       _branch(C_QFAILURE, name, lambda a: a.add(A_INQ_SOLVES, message=top, min=n, max=EVER))]
        if n > 1:
            out.emotes += [_branch(C_QFAILURE, top, lambda a: a.add(A_INQ_SOLVES, message=mid, min=1, max=n - 1)),
                           _branch(C_QFAILURE, mid, _say(q.get("start")), start),
                           _branch(C_QSUCCESS, mid, _say(q.get("not_yet")))]
        else:
            out.emotes.append(_branch(C_QFAILURE, top, _say(q.get("start")), start))
        out.emotes.append(_branch(C_QSUCCESS, top, _say(q.get("done")), stamp,
                                  lambda a: a.add(A_ERASE, message=kills), reward))
        r = _reward_words(q, names)
        out.said.append(f"Quest {name}: kill {n} creatures carrying the kill quest {kills}, then come back"
                        + (f" for {r}." if r else "."))
        rows = [_quest_row(name, hours), _quest_row(kills, 0, max_solves=n)]
    if gate:
        below = str(q.get("below") or "").strip()
        out.said.append(f"Only a player of level {level} or more gets past its first check" +
                        (f"; below it the NPC says \"{below}\"" if below else "; below it the NPC says nothing") +
                        (", the item is not taken" if kind == BRING else "") + " and nothing else happens.")
    out.said.append(f"It can be done again {hours} hour{'s' if hours != 1 else ''} after it is done."
                    if hours > 0 else "It can be done once only.")
    out.emotes = [es for es in out.emotes if es is not None]
    out.quests += rows
    return name


FINISHABLE = (TALK_TO, KILL, BOSS)     # the kinds a second NPC can finish ("A second NPC")
NOT_FINISHABLE = ("A quest finished at another NPC is built for Talk to me, Kill creatures and Kill the boss; "
                  "Bring me an item is not built yet.")
PENDING = -1                          # a giver read alone: a second NPC finishes it, not known yet (`describe`)


def finisher_of(d, own=None):
    """The second NPC's description, from the quest's `d` ("A second NPC"): its own click lines and aloud
    from `own` (its description as read, else none), the quest's fields, `finishes` True so `build` writes the
    finisher's sets (`_finish`, which writes no level gate: the giver's alone is gated)."""
    b = copy.deepcopy(own) if own is not None else blank()
    b.pop("wide", None)
    b["mode"] = QUEST
    b["quest"] = copy.deepcopy(d["quest"])
    b["finishes"] = True
    return b


def _started_label(name):
    return started_name(name) + "@1"


def _start(d, out, names, name, kind, hours, first, gates):
    """The giver of a quest a second NPC finishes ("A second NPC"): its Use sets end in the gate or InqQuest Q;
    after it is done it says the "again" line; else it says the start line and stamps `<Quest>Started` - on a
    kill task once only (InqQuestSolves `<Quest>Started@1` at least 1: "not yet"), starting the count at 0.
    It never rewards. Its rows; `_quest` says the rest."""
    q = d["quest"]
    started, label = started_name(name), _started_label(name)
    stamp_started = lambda a: a.add(A_STAMP, message=started)                 # noqa: E731
    out.emotes += _click_sets(d["click"], first) + gates
    out.emotes.append(_branch(C_QSUCCESS, name, _say(q.get("again"))))
    rows = [_quest_row(name, hours), _quest_row(started, 0, max_solves=1)]
    who = names.get(int(q.get("finisher") or 0)) or (f"WCID {q['finisher']}" if int(q.get("finisher") or 0) > 0
                                                       else "the NPC that finishes it")
    r = _reward_words(q, names)
    if kind == KILL:
        kills = counter_name(name)
        out.emotes += [_branch(C_QFAILURE, name, lambda a: a.add(A_INQ_SOLVES, message=label, min=1, max=EVER)),
                       _branch(C_QFAILURE, label, _say(q.get("start")), stamp_started,
                               lambda a: a.add(A_SET_SOLVES, message=kills, amount=0)),
                       _branch(C_QSUCCESS, label, _say(q.get("not_yet")))]
        rows.append(_quest_row(kills, 0, max_solves=max(1, int(q.get("kills") or 1))))
        task = f"kill {int(q.get('kills') or 1)} creatures carrying the kill quest {kills}"
    else:
        out.emotes.append(_branch(C_QFAILURE, name, _say(q.get("start")), stamp_started))
        if kind == BOSS:
            rows.append(_quest_row(boss_flag_name(name), 0, max_solves=1))
            task = f"kill the creature whose death marks its killer with {boss_flag_name(name)}"
        else:
            task = "go"
    out.said.append(f"Quest {name}: a click on this NPC starts it (marks {started}); the player must {task} "
                    f"to {who}, who finishes it" + (f" and gives {r}." if r else "."))
    return rows


def _finish(d, out, names, name, kind, hours):
    """The second NPC of a quest ("A second NPC"): its Use sets end in InqQuest Q (done first: the "again"
    line); else InqQuestSolves `<Quest>Started@1` at least 1 - failing, the "go and see" line; passing, the
    kind's own test (the kill count, the boss mark) or for Talk to me straight to the done line, which stamps
    Q, erases what the quest made (the count, the mark) and `<Quest>Started`, and rewards. Writes no row:
    the giver's description writes them."""
    q = d["quest"]
    started, label = started_name(name), _started_label(name)
    out.emotes += _click_sets(d["click"], lambda a: a.add(A_INQ_QUEST, message=name))
    stamp = lambda a: a.add(A_STAMP, message=name)                            # noqa: E731
    erase_started = lambda a: a.add(A_ERASE, message=started)                 # noqa: E731
    reward = lambda a: _rewards(a, q)                                         # noqa: E731
    out.emotes += [_branch(C_QSUCCESS, name, _say(q.get("again"))),
                   _branch(C_QFAILURE, name, lambda a: a.add(A_INQ_SOLVES, message=label, min=1, max=EVER)),
                   _branch(C_QFAILURE, label, _say(q.get("go_see")))]
    if kind == KILL:
        n = max(1, int(q.get("kills") or 1))
        kills = counter_name(name)
        top = f"{kills}@{n}"
        out.emotes += [_branch(C_QSUCCESS, label, lambda a: a.add(A_INQ_SOLVES, message=top, min=n, max=EVER)),
                       _branch(C_QFAILURE, top, _say(q.get("not_yet"))),
                       _branch(C_QSUCCESS, top, _say(q.get("done")), stamp,
                               lambda a: a.add(A_ERASE, message=kills), erase_started, reward)]
    elif kind == BOSS:
        flag = boss_flag_name(name)
        out.emotes += [_branch(C_QSUCCESS, label, lambda a: a.add(A_INQ_QUEST, message=flag)),
                       _branch(C_QFAILURE, flag, _say(q.get("not_yet"))),
                       _branch(C_QSUCCESS, flag, _say(q.get("done")), stamp,
                               lambda a: a.add(A_ERASE, message=flag), erase_started, reward)]
    else:
        out.emotes.append(_branch(C_QSUCCESS, label, _say(q.get("done")), stamp, erase_started, reward))
    r = _reward_words(q, names)
    out.said.append(f"Quest {name}: this NPC finishes it for a player another NPC started (marked {started})"
                    + (f" and gives {r}." if r else "."))
    out.emotes = [es for es in out.emotes if es is not None]
    return name


def _every(d, out, names, name, level):
    """"Every time" (module docstring): a Give set for the item, the click lines, AllowGive, the quest's row
    (0, -1); with a level, the click's gate stamping `<Quest>Accepted` (the item's QuestRestriction, written
    by the quest builder on the item)."""
    q = d["quest"]
    item = int(q["item"])
    give = emote_set(C_GIVE, 1, weenie_Class_Id=item)
    acts = _Acts(give)
    if d["click"].get("turn", True):
        acts.add(A_TURN)
    _say(q.get("took"))(acts)
    acts.add(A_STAMP, message=name)
    _rewards(acts, q)
    rows = [Quest(name=name, min_delta=0, max_solves=-1)]
    if level is not None:
        gate, mark = gate_name(name), accepted_name(name)
        out.emotes += _click_sets(d["click"], lambda a: a.add(A_INQ_INT, message=gate, stat=I_LEVEL, min=level))
        out.emotes += [es for es in (_branch(C_TSUCCESS, gate, lambda a: a.add(A_STAMP, message=mark)),
                                     _branch(C_TFAILURE, gate, _say(q.get("below")))) if es is not None]
        rows.append(Quest(name=mark, min_delta=0, max_solves=1))
    else:
        out.emotes += _click_sets(d["click"])
    out.emotes.append(give)
    out.bools.append((B_ALLOW_GIVE, True))
    nm = names.get(item) or f"WCID {item}"
    r = _reward_words(q, names)
    out.said.append(f"Quest {name}: every time a player hands it {nm}, one is taken (one at a time, however many "
                    f"are handed over)" + (f" and the player gets {r}." if r else ".")
                    + f" The NPC is set to accept gifts (AllowGive); each hand-in counts for {name}, with no wait "
                    f"and no limit.")
    if level is not None:
        below = str(q.get("below") or "").strip()
        out.said.append(f"A click checks the player's level: of level {level} or more, the player is marked "
                        f"{accepted_name(name)}, and only a marked player can pick the item up (its "
                        f"QuestRestriction); below it the NPC says " + (f"\"{below}\"" if below else "nothing")
                        + " and nothing else happens.")
    out.quests += rows
    return name


def _shop(d, out, names):
    s = d["shop"]
    out.wtype = VENDOR
    out.ints += [(I_MERCH_TYPES, int(s.get("buys") or 0)), (I_MERCH_MIN, 0), (I_MERCH_MAX, MERCH_MAX)]
    out.floats += [(F_BUY, float(s.get("buy_price") or 0)), (F_SELL, float(s.get("sell_price") or 0))]
    out.bools.append((B_MAGIC, True))
    for wcid in s.get("sells") or []:
        out.create.append({"object_Id": 0, "destination_Type": SHOP_DEST, "weenie_Class_Id": int(wcid),
                           "stack_Size": -1, "palette": 0, "shade": 0, "try_To_Bond": False})
    for key, vt in (("open", V_OPEN), ("close", V_CLOSE), ("sell", V_SELL), ("buy", V_BUY)):
        text = str(s.get(key) or "").strip()
        if text:
            es = emote_set(C_VENDOR, 1, vendor_Type=vt)
            _Acts(es).tell(text)
            out.emotes.append(es)
    n = len(s.get("sells") or [])
    out.said.append(f"A shop: {n} thing{'s' if n != 1 else ''} for sale, sold at {float(s.get('sell_price') or 0):g} "
                    f"times their value and bought at {float(s.get('buy_price') or 0):g} times.")


def build(d, names=None):
    """What description `d` (as `blank` makes it) writes: a Does."""
    names = names or {}
    out = Action()
    mode = d.get("mode", TALK)
    if mode == QUEST and d.get("wide"):
        _wide(d, out, names)
        return out
    if mode == SHOP:
        _shop(d, out, names)
    elif mode == QUEST and _quest(d, out, names):
        pass
    else:
        out.emotes += _click_sets(d["click"])
    if any(es.fields["category"] == C_USE for es in out.emotes):
        out.ints.append((I_USEABLE, USE_REMOTE))
        lines = _lines(d["click"].get("lines"))
        if lines:
            out.said.append(f"Click: says {len(lines)} line{'s' if len(lines) != 1 else ''} to that player"
                            + (", one at random each time." if d["click"].get("random") and len(lines) > 1
                               else ", in order." if len(lines) > 1 else "."))
    a = d["aloud"]
    lines = _lines(a.get("lines")) if a.get("on") else []
    if lines:
        chance = chatter_chance(a.get("every"))
        for p, t in zip(ladder(len(lines), chance), lines):
            es = emote_set(C_HEARTBEAT, p, style=NONCOMBAT, substyle=READY)
            es.actions.append(action(0, A_SAY, 0, SAY_EXTENT, message=t))
            out.emotes.append(es)
        out.floats.append((F_HEARTBEAT, HEARTBEAT))
        one_in = 1 / chance if chance else 0
        out.said.append(f"Aloud: every 5 seconds a {chance:.0%} chance of a line, heard within about 20 m" if one_in < 1.5 else
                        f"Aloud: every 5 seconds a 1 in {one_in:.0f} chance of a line, so about one every "
                        f"{HEARTBEAT * one_in:.0f} seconds, heard within about 20 m")
    elif a.get("on"):
        out.missing.append("Nothing is said aloud until it has a line.")
    out.emotes.sort(key=lambda es: es.fields["category"])           # stable: each kind in the order made
    return out


def apply(w, does):
    """Write `does` onto weenie `w` (core.npc.new_weenie's): its type, properties, emote
    sets (their object_Id the weenie's) and create-list rows after its outfit's."""
    from .npc import T_BOOL, T_FLOAT, T_INT, _set
    if does.wtype is not None:
        w.type = does.wtype
    for table, pairs in ((T_INT, does.ints), (T_FLOAT, does.floats), (T_BOOL, does.bools)):
        for k, v in pairs:
            _set(w, table, k, v)
    for es in does.emotes:
        es = EmoteSet(fields=dict(es.fields, object_Id=w.class_id), actions=[dict(a) for a in es.actions])
        w.emotes.append(es)
    if does.create:
        rows = w.tables.setdefault("weenie_properties_create_list", [])
        rows += [dict(r, object_Id=w.class_id) for r in does.create]
    return w


def creature_line(name, counter=None):
    """What to put on each creature that counts for a kill quest, in words: the counter
    `counter` (as a quest read wide writes it, `counter_of`), else `<Quest>Kills`."""
    kills = counter if counter is not None else counter_name(quest_name(name))
    return (f"On each creature that should count, add the text property KillQuest (45) with the value "
            f"{kills}. List the creatures below to have the NPC tab add it to their project files, after one "
            f"question.") if kills else ""


# ---- reading an NPC back (module docstring, "Reading an NPC back") -------------------------

# the categories this module writes: another set of one of them is not left beside its own
WRITES = frozenset((C_REFUSE, C_VENDOR, C_HEARTBEAT, C_USE, C_QSUCCESS, C_QFAILURE, C_TSUCCESS, C_TFAILURE, 6))
CATEGORY_WORDS = {C_REFUSE: "Refuse", C_VENDOR: "Vendor", C_HEARTBEAT: "HeartBeat", C_USE: "Use",
                  C_QSUCCESS: "QuestSuccess", C_QFAILURE: "QuestFailure", C_TSUCCESS: "TestSuccess",
                  C_TFAILURE: "TestFailure", 6: "Give", 3: "Death"}


@dataclass
class Described:
    """What `describe` read. `does` the description (`blank`'s shape) or None when the
    weenie is not in the format; `whole` True when every emote set is the builder's;
    `other` the indexes in `w.emotes` of the sets that are not (kept as they are);
    `reasons` why it is not whole or not in the format, in plain words; `quest` the
    quest name its sets use ("" for none); `kept` True when the quest builder read the
    quest beside other sets of the categories written here, kept as they are
    (`core.encounter.quests.described`; never set by `describe`)."""
    does: dict = None
    whole: bool = False
    other: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    quest: str = ""
    kept: bool = False              # the quest builder's: a quest beside other sets of these categories
    why: str = ""                  # a quest in lists: why the steps readings refused it (`quests.lists_why`)

    @property
    def full(self):
        return self.does is not None and self.whole


def set_key(es):
    """An emote set as the builder compares it: every column it writes, every action."""
    f = es.fields
    return (tuple(f.get(c) for c in SET_COLUMNS),
            tuple(tuple(a.get(c) for c in ACTION_COLUMNS) for a in es.actions))


def set_words(es):
    """An emote set in a few words: its category and what it is for."""
    f = es.fields
    c = f.get("category")
    words = CATEGORY_WORDS.get(c, f"category {c}")
    if f.get("quest"):
        words += f" \"{f['quest']}\""
    if f.get("weenie_Class_Id"):
        words += f" for WCID {f['weenie_Class_Id']}"
    if f.get("vendor_Type"):
        words += f" (vendor type {f['vendor_Type']})"
    return f"{words}, probability {f.get('probability'):g}" if isinstance(f.get("probability"), (int, float)) \
        else words


def _first(es, type_):
    return next((a for a in es.actions if a.get("type") == type_), None)


def _tell(es):
    a = _first(es, A_TELL) if es is not None else None
    return (a.get("message") or "") if a else ""


def _branch_of(by, category, quest):
    return next((es for es in by.get(category, []) if es.fields.get("quest") == quest), None)


def _rewards_of(es, q):
    if es is None:
        return
    xp = next((a for a in es.actions if a.get("type") in (A_NOSHARE_XP, A_SHARED_XP)), None)
    level, give, lum = _first(es, A_LEVEL_XP), _first(es, A_GIVE), _first(es, A_LUMINANCE)
    if xp:
        q["xp"] = int(xp.get("amount_64") or 0)
        q["xp_shared"] = xp.get("type") == A_SHARED_XP
    if level:
        q["level_xp"] = float(level.get("percent") or 0)
        q["level_least"], q["level_most"] = int(level.get("min_64") or 0), int(level.get("max_64") or 0)
    if lum:
        q["luminance"] = int(_first_set(lum, "amount_64", "hero_X_P_64"))
    if give:
        q["reward"], q["reward_count"] = int(give.get("weenie_Class_Id") or 0), int(give.get("stack_Size") or 1)


def _hours(name, rows, reasons, every=False):
    """The quest's "can be done again" from its row: (0, 1) Never, (hours x 3600, -1); "Every time" (0, -1)."""
    row = (rows or {}).get(str(name).casefold())
    if row is None:
        return 0
    if every:
        if (int(row.min_delta), int(row.max_solves)) == (0, -1):
            return 0
        reasons.append(f"The quest row {row.name} (min_Delta {row.min_delta}, max_Solves {row.max_solves}) is not "
                       f"one the builder writes for \"Every time\": (0, -1).")
        return None
    if int(row.min_delta) == 0 and int(row.max_solves) == 1:
        return 0
    if int(row.max_solves) == -1 and int(row.min_delta) > 0 and int(row.min_delta) % 3600 == 0:
        return int(row.min_delta) // 3600
    reasons.append(f"The quest row {row.name} (min_Delta {row.min_delta}, max_Solves {row.max_solves}) is not "
                   f"one the builder writes: \"Never\" is (0, 1), \"After N hours\" (N x 3600, -1).")
    return None


def _gated(by, gate, q):
    """A level gate read: its level and the line below it into `q`; the quest its TestSuccess asks ("" for
    none). Whether it is the builder's gate (its name, no top, nothing else in its sets) is `build`'s check."""
    ts = _branch_of(by, C_TSUCCESS, gate.get("message"))
    q["level"] = gate.get("min")
    q["below"] = _tell(_branch_of(by, C_TFAILURE, gate.get("message")))
    return ((_first(ts, A_INQ_QUEST) or {}).get("message") or "") if ts is not None else ""


def _derive(w, rows, reasons):
    """The description the weenie's sets would be written from, before any check."""
    d = blank()
    by = {}
    for es in w.emotes:
        by.setdefault(es.fields.get("category"), []).append(es)
    # said aloud: HeartBeat sets of one Say each, in the order of their probabilities
    beat = sorted(by.get(C_HEARTBEAT, []), key=lambda es: es.fields.get("probability") or 0)
    beat = [es for es in beat if len(es.actions) == 1 and es.actions[0].get("type") == A_SAY]
    if beat:
        top = float(beat[-1].fields.get("probability") or 0)
        d["aloud"] = {"on": True, "lines": [es.actions[0].get("message") or "" for es in beat],
                      "every": max(int(HEARTBEAT), round(HEARTBEAT / top)) if top > 0 else 60}
    creates = w.rows("weenie_properties_create_list")
    vendor = by.get(C_VENDOR) or w.type == VENDOR or any(r.get("destination_Type") == SHOP_DEST for r in creates)
    if vendor:
        d["mode"] = SHOP
        s = d["shop"]
        s["sells"] = [int(r.get("weenie_Class_Id") or 0) for r in creates if r.get("destination_Type") == SHOP_DEST]
        for table, key, col in (("weenie_properties_float", F_SELL, "sell_price"),
                                ("weenie_properties_float", F_BUY, "buy_price"),
                                ("weenie_properties_int", I_MERCH_TYPES, "buys")):
            v = next((r.get("value") for r in w.rows(table) if r.get("type") == key), None)
            if v is not None:
                s[col] = v
        for key, vt in (("open", V_OPEN), ("close", V_CLOSE), ("sell", V_SELL), ("buy", V_BUY)):
            s[key] = _tell(next((es for es in by.get(C_VENDOR, []) if es.fields.get("vendor_Type") == vt), None))
        return d, ""
    # what a click says: one set of every line, or one set a line on a ladder
    use = sorted(by.get(C_USE, []), key=lambda es: es.fields.get("probability") or 0)
    check = ""
    if use:
        first = use[0].actions
        d["click"]["turn"] = bool(first) and first[0].get("type") == A_TURN
        motion = _first(use[0], A_MOTION)
        d["click"]["gesture"] = int(motion.get("motion") or 0) if motion else 0
        lines = []
        for es in use:
            lines += [a.get("message") or "" for a in es.actions if a.get("type") == A_TELL]
            last = es.actions[-1] if es.actions else {}
            if last.get("type") == A_INQ_QUEST:
                check = last.get("message") or ""
            elif last.get("type") == A_INQ_INT and last.get("stat") == I_LEVEL:
                check = _gated(by, last, d["quest"])
        d["click"]["lines"] = lines
        d["click"]["random"] = len(use) > 1
    q = d["quest"]
    refuse = by.get(C_REFUSE, [])
    if refuse:
        es = refuse[0]
        gate = _first(es, A_INQ_INT)
        name = _gated(by, gate, q) if gate is not None and gate.get("stat") == I_LEVEL else \
            (_first(es, A_INQ_QUEST) or {}).get("message") or ""
        if not use:
            d["click"]["turn"] = bool(es.actions) and es.actions[0].get("type") == A_TURN
        test = name + "Brought"
        owns = _first(_branch_of(by, C_QFAILURE, name) or emote_set(0), A_INQ_OWNS) or {}
        q.update(kind=BRING, name=name, item=int(es.fields.get("weenie_Class_Id") or 0),
                 count=int(owns.get("stack_Size") or 1), again=_tell(_branch_of(by, C_QSUCCESS, name)),
                 took=_tell(_branch_of(by, C_TSUCCESS, test)), too_few=_tell(_branch_of(by, C_TFAILURE, test)))
        _rewards_of(_branch_of(by, C_TSUCCESS, test), q)
    elif by.get(C_GIVE):                    # "Every time": the Give set stamps the quest (module docstring)
        es = by[C_GIVE][0]
        name = (_first(es, A_STAMP) or {}).get("message") or ""
        if not use:
            d["click"]["turn"] = bool(es.actions) and es.actions[0].get("type") == A_TURN
        q.update(kind=BRING, every=True, name=name, item=int(es.fields.get("weenie_Class_Id") or 0), count=1,
                 took=_tell(es))
        _rewards_of(es, q)
    elif check:
        name = check
        q.update(name=name, again=_tell(_branch_of(by, C_QSUCCESS, name)))
        fail = _branch_of(by, C_QFAILURE, name)
        solves = _first(fail, A_INQ_SOLVES) if fail is not None else None
        inq = _first(fail, A_INQ_QUEST) if fail is not None else None
        if _paired(by, name, fail, solves, q, d):
            pass
        elif solves is not None:
            n = int(solves.get("min") or 0)
            kills = counter_name(name)
            top, mid = f"{kills}@{n}", f"{kills}@1-{n - 1}"
            q.update(kind=KILL, kills=n, done=_tell(_branch_of(by, C_QSUCCESS, top)),
                     start=_tell(_branch_of(by, C_QFAILURE, mid if n > 1 else top)),
                     not_yet=_tell(_branch_of(by, C_QSUCCESS, mid)))
            _rewards_of(_branch_of(by, C_QSUCCESS, top), q)
        elif inq is not None:
            flag = boss_flag_name(name)
            q.update(kind=BOSS, done=_tell(_branch_of(by, C_QSUCCESS, flag)),
                     start=_tell(_branch_of(by, C_QFAILURE, flag)))
            _rewards_of(_branch_of(by, C_QSUCCESS, flag), q)
        else:
            q.update(kind=TALK_TO, first=_tell(fail))
            _rewards_of(fail, q)
    else:
        return d, ""
    d["mode"] = QUEST
    name = q["name"]
    if not name:
        reasons.append("Its sets ask no quest where the builder's ask one (an InqQuest at the end of each Use "
                       "set, or in the Refuse set).")
        return None, name
    if quest_name(name) != name:
        reasons.append(f"The quest name \"{name}\" is not one word of letters and digits, as the builder "
                       f"writes one.")
        return None, name
    hours = _hours(name, rows, reasons, q.get("every"))
    if hours is None:
        return None, name
    q["hours"] = hours
    return d, name


def _paired(by, name, fail, solves, q, d):
    """A quest's giver or finisher read ("A second NPC"): True, the fields into `q` (and `d["finishes"]` for
    the finisher); False for any other shape. The giver alone cannot tell Talk to me from Kill the boss (it
    reads as Talk to me) nor its kills: the reader joins it to its finisher, which tells them
    (`core.encounter.quests`). Whether the sets are exactly the builder's is `build`'s check."""
    started, label = started_name(name), _started_label(name)
    if fail is not None and any(a.get("type") == A_STAMP and a.get("message") == started for a in fail.actions):
        q.update(kind=TALK_TO, finisher=PENDING, start=_tell(fail))            # the giver of a talk or boss quest
        return True
    if solves is None or solves.get("message") != label:
        return False
    lf, ls = _branch_of(by, C_QFAILURE, label), _branch_of(by, C_QSUCCESS, label)
    if lf is not None and any(a.get("type") == A_STAMP and a.get("message") == started for a in lf.actions):
        q.update(kind=KILL, finisher=PENDING, start=_tell(lf), not_yet=_tell(ls))     # the giver of a kill task
        return True
    d["finishes"] = True
    q.update(finisher=PENDING, go_see=_tell(lf))
    top = _first(ls, A_INQ_SOLVES) if ls is not None else None
    flag = _first(ls, A_INQ_QUEST) if ls is not None else None
    if top is not None:
        n = int(top.get("min") or 0)
        t = top.get("message") or ""
        q.update(kind=KILL, kills=n, done=_tell(_branch_of(by, C_QSUCCESS, t)),
                 not_yet=_tell(_branch_of(by, C_QFAILURE, t)))
        _rewards_of(_branch_of(by, C_QSUCCESS, t), q)
    elif flag is not None:
        f = flag.get("message") or ""
        q.update(kind=BOSS, done=_tell(_branch_of(by, C_QSUCCESS, f)), not_yet=_tell(_branch_of(by, C_QFAILURE, f)))
        _rewards_of(_branch_of(by, C_QSUCCESS, f), q)
    else:
        q.update(kind=TALK_TO, done=_tell(ls))
        _rewards_of(ls, q)
    return True


def describe(w, rows=None, names=None, props=True, wide=False):
    """Read weenie `w`'s emote sets, properties and Shop rows back into a description
    (module docstring): a `Described`. `rows` {quest name folded: core.questevent.Quest}
    gives the quest's hours (a quest with no row reads as "Never", which is what the
    server does with a name it has no row for: InqQuest succeeds for ever once stamped,
    the fact sheet's 6). `props` False leaves the properties unchecked (the quest
    builder's reader, which keeps an NPC's own values beside an added quest). `wide`
    True reads an NPC not in the builder's own format as lists (`describe_wide`). Never
    raises on a weenie the parser read."""
    out = _describe(w, rows, names, props)
    if wide and out.does is None:
        got = describe_wide(w, rows)
        return got if got.does is not None or got.reasons else out
    return out


def _describe(w, rows, names, props):
    out = Described()
    try:
        d, out.quest = _derive(w, rows, out.reasons)
    except (TypeError, ValueError, AttributeError, KeyError, IndexError) as err:      # a column of an odd type
        out.reasons.append(f"Its sets could not be read as the builder's ({err}).")
        return out
    if d is None:
        return out
    built = build(d, names)
    if d["mode"] == QUEST and not built.quests and not (d.get("finishes") and built.emotes):
        out.reasons += built.missing
        return out
    have = {}
    for i, es in enumerate(w.emotes):
        have.setdefault(set_key(es), []).append(i)
    used = set()
    for es in built.emotes:
        free = [i for i in have.get(set_key(es), []) if i not in used]
        if not free:
            out.reasons.append(f"Its {set_words(es)} set is not as the builder writes it.")
            continue
        used.add(free[0])
    for table, pairs in (("weenie_properties_int", built.ints), ("weenie_properties_float", built.floats),
                         ("weenie_properties_bool", built.bools)) if props else ():
        for k, v in pairs:
            got = next((r.get("value") for r in w.rows(table) if r.get("type") == k), None)
            if got != v:
                out.reasons.append(f"Property {k} of {table[len('weenie_properties_'):]} is {got!r}, where the "
                                   f"builder writes {v!r}.")
    if built.wtype is not None and w.type != built.wtype:
        out.reasons.append(f"It is weenie type {w.type}, where the builder writes {built.wtype}.")
    creates = [r for r in w.rows("weenie_properties_create_list") if r.get("destination_Type") == SHOP_DEST]
    if [(r.get("weenie_Class_Id"), r.get("stack_Size")) for r in creates] != \
            [(r["weenie_Class_Id"], r["stack_Size"]) for r in built.create]:
        out.reasons.append("Its Shop rows are not as the builder writes them.")
    if out.reasons:
        return out
    out.other = [i for i in range(len(w.emotes)) if i not in used]
    clash = [w.emotes[i] for i in out.other if w.emotes[i].fields.get("category") in WRITES]
    if clash and d["mode"] == TALK and any(es.fields.get("category") in (C_REFUSE, C_QSUCCESS, C_QFAILURE,
                                                                       C_TSUCCESS, C_TFAILURE) for es in clash):
        out.reasons.append("Its quest is not asked as the builder asks one: no Use set ends in an InqQuest, and "
                           "no Refuse set asks one.")
        return out
    if clash:
        out.reasons += [f"It has another {set_words(es)} set, which the builder does not write and which would "
                        f"change what its own sets do." for es in clash]
        return out
    out.reasons += [f"Its {set_words(w.emotes[i])} set is not the builder's: kept as it is." for i in out.other]
    out.does = d
    out.whole = not out.other
    return out


def unapply(w, does, keep=(I_USEABLE,)):
    """`apply` undone: the emote sets and Shop rows `does` wrote are taken off weenie `w`
    (each once, matched whole), and its properties too, but those in `keep` (ItemUseable:
    the Who box's "talk" tick writes it as well). Returns `w`."""
    from .npc import T_BOOL, T_FLOAT, T_INT
    for es in does.emotes:
        k = set_key(EmoteSet(fields=dict(es.fields, object_Id=w.class_id), actions=es.actions))
        i = next((i for i, x in enumerate(w.emotes) if set_key(x) == k), None)
        if i is not None:
            del w.emotes[i]
    for table, pairs in ((T_INT, does.ints), (T_FLOAT, does.floats), (T_BOOL, does.bools)):
        for k, v in pairs:
            if k in keep:
                continue
            rows_ = w.tables.get(table, [])
            rows_[:] = [r for r in rows_ if not (r.get("type") == k and r.get("value") == v)]
    rows_ = w.tables.get("weenie_properties_create_list", [])
    for r in does.create:
        i = next((i for i, x in enumerate(rows_) if x.get("destination_Type") == r["destination_Type"]
                  and x.get("weenie_Class_Id") == r["weenie_Class_Id"]), None)
        if i is not None:
            del rows_[i]
    return w


def same(a, b, names=None):
    """Whether two descriptions write the same thing (`build` of each, set for set)."""
    x, y = build(a, names), build(b, names)
    return ([set_key(es) for es in x.emotes] == [set_key(es) for es in y.emotes]
            and (x.ints, x.floats, x.bools, x.wtype, x.create) == (y.ints, y.floats, y.bools, y.wtype, y.create)
            and [(q.name, q.min_delta, q.max_solves) for q in x.quests]
            == [(q.name, q.min_delta, q.max_solves) for q in y.quests])


# ---- the wide format: an NPC read exactly, as lists (module docstring, "The wide format") -----

# the single fields a screen of the narrow format shows, and the pattern's role each reads
VIEW_KIND = {P.TALK_TO: TALK_TO, P.FLAG: TALK_TO, P.BRING: BRING, P.GIVE: BRING, P.GIVE_ALWAYS: BRING,
             P.KILL: KILL, P.KILL_ONE: KILL, P.BOSS: BOSS, P.KILL_COUNT: KILL, P.KILL_COUNT_GATED: KILL,
             P.ACCEPT: BRING}
TEXT_ROLES = {P.TALK_TO: {"again": "again", "first": "first"},
              P.FLAG: {"again": "done", "first": "not_done"},
              P.BRING: {"again": "again", "took": "took", "too_few": "too_few"},
              P.GIVE: {"again": "again", "took": "first"},
              P.GIVE_ALWAYS: {"took": "handed"},
              P.KILL: {"again": "again", "start": "start", "not_yet": "not_yet", "done": "done"},
              P.KILL_ONE: {"again": "again", "start": "start", "done": "done"},
              P.BOSS: {"again": "again", "start": "start", "done": "done"},
              P.KILL_COUNT: {"again": "again", "start": "start", "not_yet": "not_yet", "done": "done"},
              P.KILL_COUNT_GATED: {"again": "again", "start": "start", "not_yet": "not_yet", "done": "done"},
              P.ACCEPT: {}}
_QUEST_VIEW = ("kind", "name", "hours", "item", "count", "took", "too_few", "first", "kills", "start", "not_yet",
               "done", "again", "reward", "reward_count", "xp", "xp_shared", "level_xp", "level_least", "level_most", "luminance")
REWARD_FIELDS = ("reward", "reward_count", "xp", "xp_shared", "level_xp", "level_least", "level_most",
                 "luminance")
_LINE_TYPES = frozenset(P.ROW_KINDS[k] for k in P.LINE_KINDS)
_XP_TYPES = (A_NOSHARE_XP, P.ROW_KINDS["xp"])
# the player quest writes that need a row of their own (an EraseQuest alone needs none)
_ROW_WRITES = frozenset(P._ET[n] for n in ("StampQuest", "SetQuestCompletions", "IncrementQuest", "DecrementQuest",
                                           "StampFellowQuest"))


def _row_dict(q):
    return {"name": q.name, "min_delta": int(q.min_delta), "max_solves": int(q.max_solves),
            "message": q.message or "", "last_modified": getattr(q, "last_modified", "") or ""}


def _role_set(part, role):
    return next((s for s in part["sets"] if s["role"] == role), None)


def _first_line(s):
    return next((a for a in s["actions"] if a.get("type") in _LINE_TYPES), None) if s else None


def _hours_of(row):
    if row is None:
        return 0
    if int(row["min_delta"]) == 0 and int(row["max_solves"]) == 1:
        return 0
    if int(row["max_solves"]) == -1 and int(row["min_delta"]) > 0 and int(row["min_delta"]) % 3600 == 0:
        return int(row["min_delta"]) // 3600
    return 0


def _row_of(wd, name):
    return next((r for r in wd["rows"] if r["name"].casefold() == str(name or "").casefold()), None)


def _view(wd):
    """The single fields of the narrow format, read from the first part: {"click": ...,
    "aloud": ..., "quest": ...} (`describe_wide`)."""
    part = wd["parts"][0]
    kind = part["kind"]
    q = dict(blank()["quest"])
    q.update(kind=VIEW_KIND[kind], name=part["names"].get("quest", ""), item=int(part.get("item") or 0))
    q["hours"] = _hours_of(_row_of(wd, q["name"]))
    for field_, role in TEXT_ROLES[kind].items():
        a = _first_line(_role_set(part, role))
        q[field_] = (a.get("message") or "") if a else ""
    rs = _role_set(part, P.REWARD_ROLE[kind]) if P.REWARD_ROLE[kind] else None
    give = next((a for a in rs["actions"] if a.get("type") == A_GIVE), None) if rs else None
    q["reward"] = int(give.get("weenie_Class_Id") or 0) if give else 0
    q["reward_count"] = int(give.get("stack_Size") or 1) if give else 1
    q.update(_xp_of(rs))
    owns = next((a for s in part["sets"] for a in s["actions"] if a.get("type") == A_INQ_OWNS), None)
    q["count"] = int(owns.get("stack_Size") or 1) if owns else 1
    if kind in (P.KILL, P.KILL_ONE):
        top = next((a for s in part["sets"] if s["role"] == "ask_top" for a in s["actions"]
                    if a.get("type") == A_INQ_SOLVES), None)
        q["kills"] = int(top.get("min") or 0) if top else 0
    elif kind in (P.KILL_COUNT, P.KILL_COUNT_GATED):
        row = _row_of(wd, part["names"].get("counter"))
        q["kills"] = int(row["max_solves"]) if row else 0
    click = dict(blank()["click"])
    uses = [s for s in part["sets"] if s["role"] == "click"] if part["trigger"] == C_USE else []
    if uses:
        first = uses[0]["actions"]
        motion = next((a for a in first if a.get("type") == A_MOTION), None)
        click.update(lines=[a.get("message") or "" for s in uses for a in s["actions"] if a.get("type") in _LINE_TYPES],
                     random=len(uses) > 1, turn=bool(first) and first[0].get("type") == A_TURN,
                     gesture=int(motion.get("motion") or 0) if motion else 0)
    else:
        click.update(turn=False)
    return {"click": click, "aloud": dict(blank()["aloud"]), "quest": {k: q[k] for k in _QUEST_VIEW}}


def _xp_rows(s):
    """The reward set `s`'s fixed XP row and XP by level row, the first of each: (xp, level),
    either None. These are what a screen's Reward section shows and edits."""
    if s is None:
        return None, None
    xp = next((a for a in s["actions"] if a.get("type") in _XP_TYPES), None)
    level = next((a for a in s["actions"] if a.get("type") == A_LEVEL_XP), None)
    return xp, level


def _xp_of(s):
    """The Reward section's XP fields read from reward set `s` (`_xp_rows`)."""
    xp, level = _xp_rows(s)
    lum = _lum_row(s["actions"]) if s else None
    return {"xp": int(_first_set(xp, "amount_64", "amount")) if xp else 0,
            "xp_shared": bool(xp) and xp.get("type") == A_SHARED_XP,
            "level_xp": float(level.get("percent") or 0) if level else 0.0,
            "level_least": int(_first_set(level, "min_64", "min")) if level else 0,
            "level_most": int(_first_set(level, "max_64", "max")) if level else 0,
            "luminance": int(_first_set(lum, "amount_64", "hero_X_P_64")) if lum else 0}


def _lum_row(acts):
    """The first luminance row (AwardLuminance) of a reward set's actions, or None."""
    return next((a for a in acts if a.get("type") == A_LUMINANCE), None)


def _first_set(a, *cols):
    """The first of `cols` that is not NULL, as ACE reads `Min64 ?? Min ?? 0`; else 0."""
    return next((a[c] for c in cols if a.get(c) is not None), 0)


def _set_xp(acts, was, now):
    """The Reward section's XP fields changed from `was` to `now` made on the actions of a
    reward set, in place: a row there is changed where it stands (only the columns of what
    changed), taken off when its amount is made 0, or put in before the first item given
    (the fixed XP before the XP by level) when there was none."""
    xp, level = _xp_rows({"actions": acts})
    give_at = lambda: next((i for i, a in enumerate(acts) if a.get("type") == A_GIVE), len(acts))  # noqa: E731
    if (now["xp"], now["xp_shared"]) != (was["xp"], was["xp_shared"]):
        amount = int(now["xp"] or 0)
        kind = A_SHARED_XP if now["xp_shared"] else A_NOSHARE_XP
        if xp is not None and amount > 0:
            if now["xp"] != was["xp"]:
                xp["amount_64"] = amount            # read before Amount (EmoteManager.cs:145, 173)
            xp["type"] = kind
        elif xp is not None:
            acts.remove(xp)
        elif amount > 0:
            at = acts.index(level) if level is not None else give_at()
            acts.insert(at, P.new_row("xp" if now["xp_shared"] else "xp_alone", amount=amount))
    keys = ("level_xp", "level_least", "level_most")
    if any(now[k] != was[k] for k in keys):
        pct = round(float(now["level_xp"] or 0), 8)
        if level is not None and pct > 0:
            if now["level_xp"] != was["level_xp"]:
                level["percent"] = pct
            for k, col in (("level_least", "min_64"), ("level_most", "max_64")):   # read before Min, Max
                if now[k] != was[k]:
                    level[col] = max(0, int(now[k] or 0))
        elif level is not None:
            acts.remove(level)
        elif pct > 0:
            row = P.new_row("level_xp", amount=pct)
            row.update(min_64=max(0, int(now["level_least"] or 0)), max_64=max(0, int(now["level_most"] or 0)),
                       display=False)
            xp, _l = _xp_rows({"actions": acts})
            acts.insert(acts.index(xp) + 1 if xp is not None else give_at(), row)
    if now.get("luminance", 0) != was.get("luminance", 0):
        lum, amount = _lum_row(acts), int(now.get("luminance") or 0)
        if lum is not None and amount > 0:
            lum["amount_64"] = amount               # read before HeroXP64 (EmoteManager.cs:138)
        elif lum is not None:
            acts.remove(lum)
        elif amount > 0:
            acts.insert(give_at(), P.new_row("luminance", amount=amount))    # after the XP, before the item


def _renumber_if_needed(acts):
    if any(a.get("order") is None for a in acts) or len({a.get("order") for a in acts}) != len(acts):
        for i, a in enumerate(acts):
            a["order"] = i


def _snapshot(d):
    return copy.deepcopy({"mode": d.get("mode"), "click": {k: d["click"].get(k) for k in blank()["click"]},
                          "aloud": {k: d["aloud"].get(k) for k in blank()["aloud"]},
                          "quest": {k: d["quest"].get(k) for k in _QUEST_VIEW}})


def _wide_doc(parts, rows, props=None, sets=None):
    """A description in the wide format: its `wide` part, its single fields filled from
    the first part, and what they were (`was`), so a change made through them is seen."""
    d = blank()
    d["mode"] = QUEST
    d["wide"] = {"parts": parts, "rows": rows, "props": props or {"ints": [], "floats": [], "bools": []},
                 "sets": sets or [], "was": None}
    v = _view(d["wide"])
    d["click"].update(v["click"])
    d["aloud"].update(v["aloud"])
    d["quest"].update(v["quest"])
    d["wide"]["was"] = _snapshot(d)
    return d


def describe_wide(w, rows=None):
    """Weenie `w`'s emotes read exactly as lists (`core.npcparts`): a Described whose
    `does` is in the wide format (`does["wide"]`: its parts, the quest rows of the
    names it writes as `rows` has them, and no properties), `other` the sets left as
    they are, `reasons` one plain line when it does not open here (none when it gives
    no quest at all: the narrow reading has more to say of one of those)."""
    out = Described()
    r = P.read(w)
    if r.reason == P.NO_QUEST:          # nothing to say here: the narrow reading's reasons are the ones
        return out
    if r.reason:
        out.reasons.append(f"Not opened here: {r.reason}.")
        return out
    names = []
    for part in r.parts:
        for s in part["sets"]:
            for a in s["actions"]:
                if a.get("type") in _ROW_WRITES and a.get("message"):
                    n = P.base(a["message"])
                    if n.casefold() not in {x.casefold() for x in names}:
                        names.append(n)
    found = [_row_dict((rows or {})[n.casefold()]) for n in names if n.casefold() in (rows or {})]
    out.does = _wide_doc(r.parts, found)
    out.quest = r.parts[0]["names"].get("quest", "")
    out.other = list(r.plain)
    out.whole = not out.other
    out.reasons += [f"Its {set_words(w.emotes[i])} set is not part of a quest: kept as it is." for i in out.other]
    return out


def widen(d, names=None):
    """A narrow description of a quest (`blank`'s shape, mode QUEST) in the wide format,
    writing exactly what `build(d)` writes - sets, properties and quest rows - so a screen
    can go on with lists. `d` itself when it is not a quest or is already wide, or when
    `build` writes no quest yet."""
    if d.get("mode") != QUEST or d.get("wide"):
        return d
    built = build(d, names)
    if not built.quests:
        return d
    from .weenie.model import Weenie
    w = Weenie(emotes=[EmoteSet(fields=dict(es.fields), actions=[dict(a) for a in es.actions])
                       for es in built.emotes])
    r = P.read(w)
    if r.reason:
        raise ValueError(f"The builder's own quest did not read back as lists: {r.reason}")
    sets = [{"fields": {k: v for k, v in w.emotes[i].fields.items() if k != "object_Id"},
             "actions": copy.deepcopy(w.emotes[i].actions)} for i in r.plain]
    return _wide_doc(r.parts, [_row_dict(q) for q in built.quests],
                     {"ints": list(built.ints), "floats": list(built.floats), "bools": list(built.bools)}, sets)


def counter_of(d):
    """The kill counter a quest description uses: as written for one read wide, else the
    builder's `<Quest>Kills`."""
    if d.get("wide") and d.get("mode") == QUEST:
        return d["wide"]["parts"][0]["names"].get("counter", "")
    return counter_name(quest_name(d["quest"].get("name")))


def flag_of(d):
    """The boss flag a quest description asks: as written for one read wide, else the
    builder's `<Quest>Killed`."""
    if d.get("wide") and d.get("mode") == QUEST:
        return d["wide"]["parts"][0]["names"].get("flag", "")
    return boss_flag_name(quest_name(d["quest"].get("name")))


def _new_set(part, role):
    """A set for a role the part does not have yet (one with no control action)."""
    spec = next(x for x in P.spec_of(part) if x[0] == role)
    cat, slot = spec[1]
    s = {"role": role, "fields": {c: None for c in SET_COLUMNS}, "actions": []}
    s["fields"].update(category=cat, probability=1, quest=part["asks"][slot])
    part["sets"].append(s)
    return s


def _set_text(part, role, text, blocked, label):
    s = _role_set(part, role)
    a = _first_line(s)
    if a is not None:
        if text:
            a["message"] = text
        else:
            s["actions"].remove(a)
            if not s["actions"]:
                part["sets"].remove(s)
        return
    if not text:
        return
    if s is None:
        s = _new_set(part, role)
    s["actions"].append(P.new_row("tell", text, 1 if s["actions"] else 0))
    for i, x in enumerate(s["actions"]):
        x["order"] = i


def _apply_view(d, names):
    """The changes made through the single fields, made on a copy of the parts and rows:
    (parts, rows, blocked)."""
    wd = d["wide"]
    parts, rows = copy.deepcopy(wd["parts"]), copy.deepcopy(wd["rows"])
    was, now = wd["was"], _snapshot(d)
    blocked = []
    part = parts[0]
    kind = part["kind"]
    wq, nq = was["quest"], now["quest"]
    word = P.PATTERN_WORDS[kind].split(":")[0].lower()
    for k in ("kind",):
        if nq[k] != wq[k]:
            blocked.append(f"Its kind of quest is not changed here: it was read as \"{word}\".")
    if now["aloud"] != was["aloud"]:
        blocked.append("What it says aloud is not changed here: its own HeartBeat sets are kept as they are.")
    if now["click"]["lines"] != was["click"]["lines"]:
        if len(now["click"]["lines"]) == len(was["click"]["lines"]) and part["trigger"] == C_USE:
            rows_ = [a for s in part["sets"] if s["role"] == "click" for a in s["actions"]
                     if a.get("type") in _LINE_TYPES]
            for a, text in zip(rows_, now["click"]["lines"]):
                a["message"] = text
        else:
            blocked.append("Lines are added to or taken from its click sets as rows of their own, not here.")
    for k in ("random", "turn", "gesture"):
        if now["click"][k] != was["click"][k]:
            blocked.append(f"Its click sets' {'turn' if k == 'turn' else k} is changed as rows of their own, not here.")
    if nq["name"] != wq["name"]:
        name = str(nq["name"] or "").strip()
        if not name:
            blocked.append("A quest needs a name.")
        else:
            old = P.fold(wq["name"])
            for p in parts:
                if P.fold(p["names"].get("quest")) == old:
                    P.rename(p, "quest", name)
            for r in rows:
                if r["name"].casefold() == old:
                    r["name"] = name
    name = part["names"].get("quest", "")
    if nq["hours"] != wq["hours"]:
        row = _quest_row(name, nq["hours"])
        rows = [r for r in rows if r["name"].casefold() != name.casefold()]
        rows.insert(0, _row_dict(row))
    for field_, role in TEXT_ROLES[kind].items():
        if nq[field_] != wq[field_]:
            _set_text(part, role, str(nq[field_] or "").strip(), blocked, field_)
    for field_ in ("first", "took", "too_few", "start", "not_yet", "done", "again"):
        if field_ not in TEXT_ROLES[kind] and nq[field_] != wq[field_]:
            blocked.append(f"This quest has no \"{field_}\" line to change.")
    rrole = P.REWARD_ROLE[kind]
    if any(nq[k] != wq[k] for k in REWARD_FIELDS):
        s = _role_set(part, rrole) if rrole else None
        if s is None:
            blocked.append("This quest has no set its reward could go in.")
        else:
            acts = s["actions"]
            give = next((a for a in acts if a.get("type") == A_GIVE), None)
            if (nq["reward"], nq["reward_count"]) != (wq["reward"], wq["reward_count"]):
                if give is not None and int(nq["reward"] or 0):
                    give.update(weenie_Class_Id=int(nq["reward"]), stack_Size=max(1, int(nq["reward_count"] or 1)))
                elif give is not None:
                    acts.remove(give)
                elif int(nq["reward"] or 0):
                    acts.append(P.new_row("give", wcid=int(nq["reward"]), count=max(1, int(nq["reward_count"] or 1))))
            _set_xp(acts, wq, nq)
            _renumber_if_needed(acts)
    if nq["item"] != wq["item"]:
        if part["trigger"] in (C_REFUSE, 6) and int(nq["item"] or 0):
            old, new = int(part["item"]), int(nq["item"])
            part["item"] = new
            for s in part["sets"]:
                if s["role"] in ("handed",):
                    s["fields"]["weenie_Class_Id"] = new
                for a in s["actions"]:
                    if a.get("type") in (A_TAKE, A_INQ_OWNS) and int(a.get("weenie_Class_Id") or 0) == old:
                        a["weenie_Class_Id"] = new
        else:
            blocked.append("The item handed in is not changed here.")
    if nq["count"] != wq["count"]:
        acts = [a for s in part["sets"] for a in s["actions"] if a.get("type") in (A_TAKE, A_INQ_OWNS)]
        if acts and int(nq["count"] or 0) >= 1:
            for a in acts:
                a["stack_Size"] = int(nq["count"])
        else:
            blocked.append("How many are handed in is not changed here: the item is taken as it is handed over.")
    if nq["kills"] != wq["kills"]:
        row = _row_of({"rows": rows}, part["names"].get("counter")) if kind in (P.KILL_COUNT, P.KILL_COUNT_GATED) \
            else None
        if row is not None and int(nq["kills"] or 0) >= 1:
            row["max_solves"] = int(nq["kills"])
        else:
            blocked.append("How many kills is not changed here: its asks are written with their own numbers.")
    return parts, rows, blocked


def _wide(d, out, names):
    """`build` of a description in the wide format: every part's sets exactly, the plain
    sets it carries, its properties and the quest rows of the names it writes."""
    wd = d["wide"]
    parts, rows, out.blocked = _apply_view(d, names)
    for part in parts:
        out.emotes += P.write(part)
    for s in wd.get("sets") or []:
        f = {"object_Id": 0}
        f.update(copy.deepcopy(s["fields"]))
        out.emotes.append(EmoteSet(fields=f, actions=copy.deepcopy(s["actions"])))
    out.emotes.sort(key=lambda es: es.fields["category"])
    props = wd.get("props") or {}
    out.ints, out.floats, out.bools = list(props.get("ints", [])), list(props.get("floats", [])), \
        list(props.get("bools", []))
    out.quests = [Quest(name=r["name"], min_delta=r["min_delta"], max_solves=r["max_solves"],
                        message=r.get("message") or "", last_modified=r.get("last_modified") or "") for r in rows]
    for i, part in enumerate(parts):
        n = part["names"].get("quest", "")
        out.said.append(f"Quest part {i + 1}: {P.PATTERN_WORDS[part['kind']]} - {n}, its "
                        f"{len(part['sets'])} set{'s' if len(part['sets']) != 1 else ''} as the NPC has them.")
    have = {r["name"].casefold() for r in rows}
    lost = []
    for part in parts:
        for s in part["sets"]:
            for a in s["actions"]:
                if a.get("type") in _ROW_WRITES and a.get("message") and P.base(a["message"]).casefold() not in have:
                    if P.base(a["message"]) not in lost:
                        lost.append(P.base(a["message"]))
    if lost:
        out.said.append("No quest row was found for " + ", ".join(lost) + ": none is written for "
                        + ("it" if len(lost) == 1 else "them") + ".")


# ---- the wide format on a screen: lists edited in place (core/npcrows.py) --------------------
#
# A screen edits a wide description's lists directly (`d["wide"]["parts"]`, each set's
# `actions`), and its per-part settings through the calls below. Before any of these,
# `settle` folds what the single fields changed into the parts (so a change made there,
# such as the Quest builder's reward box, is not lost), and after them `refresh` reads
# the single fields again from the first part, `was` with them: `build` then writes the
# lists exactly, nothing left to apply.

def settle(d, names=None):
    """The single fields' changes of wide description `d` made on its parts and rows
    (`_apply_view`), then the fields read again from them (`refresh`): [what they could
    not change, in words]. A change refused is dropped, so the fields show what is
    written. Nothing for a narrow description."""
    if not unsettled(d):
        return []
    parts, rows, blocked = _apply_view(d, names)
    d["wide"]["parts"], d["wide"]["rows"] = parts, rows
    refresh(d)
    return blocked


def refresh(d):
    """The single fields of wide description `d` read again from its first part, and
    `was` with them (after its lists were edited in place). `d` itself."""
    if d.get("wide"):
        v = _view(d["wide"])
        d["click"].update(v["click"])
        d["aloud"].update(v["aloud"])
        d["quest"].update(v["quest"])
        d["wide"]["was"] = _snapshot(d)
    return d


def part_hours(d, i):
    """Part i's "can be done again" from its quest's row: hours (0 for "Never"), or
    None when it has no row, or a row that is neither (0, 1) nor (hours x 3600, -1) -
    then `part_row` says what it is."""
    row = part_row(d, i)
    if row is None:
        return None
    if int(row["min_delta"]) == 0 and int(row["max_solves"]) == 1:
        return 0
    if int(row["max_solves"]) == -1 and int(row["min_delta"]) > 0 and int(row["min_delta"]) % 3600 == 0:
        return int(row["min_delta"]) // 3600
    return None


def part_row(d, i):
    """Part i's quest row as the description has it (a dict), or None."""
    wd = d["wide"]
    return _row_of(wd, wd["parts"][i]["names"].get("quest"))


def set_part_hours(d, i, hours):
    """Part i's quest row made "Never" (0) or "After `hours` hours", where it stood; its
    message kept. False when the part has no row of its own."""
    wd = d["wide"]
    name = wd["parts"][i]["names"].get("quest", "")
    at = next((k for k, r in enumerate(wd["rows"]) if r["name"].casefold() == name.casefold()), None)
    if at is None:
        return False
    row = _row_dict(_quest_row(wd["rows"][at]["name"], hours))
    row["message"] = wd["rows"][at].get("message") or ""
    wd["rows"][at] = row
    refresh(d)
    return True


def _names_of_part(part):
    return [n for n in part["names"].values() if n]


def rename_part(d, i, text, names=None):
    """Part i's quest named `text`: cleaned to one CamelCase word (`quest_name`) unless it
    is the name as it stands, so a name read from an NPC stays as written until it is
    edited. A name of the part that begins with its quest's name (the builder's derived
    counter, flag or test: `<Quest>Kills`, ...) follows it; a name of its own is kept.
    Every part using a renamed name, and its quest row, follows too. "" when done (or
    nothing to do), else why not in words, and nothing changed."""
    settle(d, names)
    wd = d["wide"]
    part = wd["parts"][i]
    old = part["names"].get("quest", "")
    text = str(text or "").strip()
    if text == old:
        return ""
    new = quest_name(text)
    if not new:
        return "A quest needs a name: letters or digits."
    mapping = {}
    for n in _names_of_part(part):
        if P.fold(n).startswith(P.fold(old)):
            mapping[P.fold(n)] = new + P.base(n)[len(P.base(old)):]
    taken = {P.fold(n) for p in wd["parts"] for n in _names_of_part(p) if P.fold(n) not in mapping}
    clash = next((m for m in mapping.values() if P.fold(m) in taken), None)
    if clash is not None or len({P.fold(m) for m in mapping.values()}) != len(mapping):
        return f"{clash or new} is already another name this NPC uses: pick another."
    _rename_all(wd, mapping)
    refresh(d)
    return ""


def _rename_all(wd, mapping):
    """Every slot of every part whose name folds to a key of `mapping` renamed to its value,
    and the quest rows with them: through a stand-in name first, so a new name that is
    another slot's old one ("Foo" made "FooKills" beside the counter "FooKills") is never
    met by that slot's own renaming."""
    stand = {k: f"ActkRenaming{n}x" for n, k in enumerate(mapping)}
    for step in (stand, {P.fold(v): mapping[k] for k, v in stand.items()}):
        for p in wd["parts"]:
            for slot, n in list(p["names"].items()):
                if n and P.fold(n) in step:
                    P.rename(p, slot, step[P.fold(n)])
        for r in wd["rows"]:
            if P.fold(r["name"]) in step:
                r["name"] = step[P.fold(r["name"])]


def rename_all(d, mapping):
    """Every name of wide description `d` that folds to a key of `mapping` made its value,
    in every part and quest row (`_rename_all`), and the single fields read again: `d`.
    The quest templates' renaming (`core/encounter/questtemplates.py`), which also
    renames what `renamed` leaves to the caller: a name the quest writes that is not
    made from its quest's name."""
    _rename_all(d["wide"], {P.fold(k): v for k, v in mapping.items()})
    return refresh(d)


def renamed(d, name, names=None):
    """A copy of description `d` whose quest is called `name` (the Many tab's copies):
    for a wide one, every name of every part that begins with its first quest's name
    follows it (prefix for prefix) with its quest row, so each copy writes names of its
    own. (copy, "") or (None, why) when the NPC writes a name not made from its first
    quest's name, which every copy would then share."""
    out = copy.deepcopy(d)
    if not out.get("wide"):
        out["quest"]["name"] = name
        return out, ""
    settle(out, names)
    wd = out["wide"]
    old = wd["parts"][0]["names"].get("quest", "")
    written = []
    for k, p in enumerate(wd["parts"]):
        for s in p["sets"]:
            for a in s["actions"]:
                if a.get("type") in _ROW_WRITES and a.get("message") and P.base(a["message"]) not in written:
                    written.append(P.base(a["message"]))
    alone = [n for n in written if not P.fold(n).startswith(P.fold(old))]
    if alone:
        return None, (f"Its quest writes {alone[0]}, a name not made from its quest name {old}: every copy would "
                      f"share it, so copies are not made of it here.")
    mapping = {}
    for p in wd["parts"]:
        for n in _names_of_part(p):
            if P.fold(n).startswith(P.fold(old)):
                mapping[P.fold(n)] = name + P.base(n)[len(P.base(old)):]
    _rename_all(wd, mapping)
    refresh(out)
    return out, ""


def set_part_item(d, i, wcid):
    """Part i's item handed in made `wcid` (its trigger's sets, InqOwnsItems and
    TakeItems): False for a part no item is handed to."""
    part = d["wide"]["parts"][i]
    if part["trigger"] not in (C_REFUSE, 6) or not int(wcid or 0):
        return False
    old, new = int(part["item"]), int(wcid)
    part["item"] = new
    for s in part["sets"]:
        if s["role"] == "handed":
            s["fields"]["weenie_Class_Id"] = new
        for a in s["actions"]:
            if a.get("type") in (A_TAKE, A_INQ_OWNS) and int(a.get("weenie_Class_Id") or 0) == old:
                a["weenie_Class_Id"] = new
    refresh(d)
    return True


def part_count(d, i):
    """How many of the item part i takes (its InqOwnsItems), or None for a part that
    does not count them."""
    owns = next((a for s in d["wide"]["parts"][i]["sets"] for a in s["actions"] if a.get("type") == A_INQ_OWNS),
                None)
    return int(owns.get("stack_Size") or 1) if owns else None


def set_part_count(d, i, n):
    acts = [a for s in d["wide"]["parts"][i]["sets"] for a in s["actions"] if a.get("type") in (A_TAKE, A_INQ_OWNS)]
    if not acts or int(n or 0) < 1:
        return False
    for a in acts:
        a["stack_Size"] = int(n)
    refresh(d)
    return True


def part_kills(d, i):
    """(how many kills, changeable here) of part i: a stock kill task's are its counter
    row's max_Solves and can be changed; the builder's "Kill creatures" writes the number
    into its asks and cannot. (None, False) for a part that counts no kills."""
    part = d["wide"]["parts"][i]
    if part["kind"] in (P.KILL_COUNT, P.KILL_COUNT_GATED):
        row = _row_of(d["wide"], part["names"].get("counter"))
        return (int(row["max_solves"]), True) if row else (None, False)
    if part["kind"] in (P.KILL, P.KILL_ONE):
        top = next((a for s in part["sets"] if s["role"] == "ask_top" for a in s["actions"]
                    if a.get("type") == A_INQ_SOLVES), None)
        return (int(top.get("min") or 0), False) if top else (None, False)
    return None, False


def set_part_kills(d, i, n):
    row = _row_of(d["wide"], d["wide"]["parts"][i]["names"].get("counter"))
    if row is None or d["wide"]["parts"][i]["kind"] not in (P.KILL_COUNT, P.KILL_COUNT_GATED) or int(n or 0) < 1:
        return False
    row["max_solves"] = int(n)
    refresh(d)
    return True


def reward_set(d, i):
    """Part i's reward set (the reply that marks the quest done, `npcparts.REWARD_ROLE`), or
    None when it has none yet; raises KeyError for a part whose pattern has no reward reply."""
    part = d["wide"]["parts"][i]
    role = P.REWARD_ROLE[part["kind"]]
    if role is None:
        raise KeyError(part["kind"])
    return _role_set(part, role)


def part_reward(d, i):
    """Part i's Reward section: {"xp", "xp_shared", "level_xp", "level_least", "level_most", "luminance"}
    read from its reward set's first fixed XP row and first XP by level row, or None when
    its pattern rewards in no reply (a quest done elsewhere)."""
    try:
        return _xp_of(reward_set(d, i))
    except KeyError:
        return None


def reward_rows(d, i):
    """The rows part i's Reward section shows and edits (`_xp_rows`): their ids, so a list
    can tell them from XP given in a reply."""
    try:
        return {id(a) for a in _xp_rows(reward_set(d, i)) if a is not None}
    except KeyError:
        return set()


def set_part_reward(d, i, **now):
    """Part i's Reward section changed to `now` (any of `part_reward`'s keys): the rows of
    its reward set changed where they stand, taken off at 0, or put in before the first
    item given (`_set_xp`), the reply's set made when it had none. False when its pattern
    rewards in no reply."""
    was = part_reward(d, i)
    if was is None:
        return False
    want = dict(was, **now)
    s = reward_set(d, i)
    if s is None:
        if int(want["xp"] or 0) <= 0 and float(want["level_xp"] or 0) <= 0:
            return True
        part = d["wide"]["parts"][i]
        s = new_role_set(part, P.REWARD_ROLE[part["kind"]])
    _set_xp(s["actions"], was, want)
    refresh(d)
    return True


def move_to_reward(d, i, a):
    """XP row `a` (fixed or by level), given in another reply of part i or after the first
    of its kind in the reward reply, moved into the Reward section: taken from where it
    stands and put where the section puts a new one, its columns kept. "" when done, else
    why not, in words, and nothing changed."""
    kind = P.row_kind(a)
    if kind not in ("xp", "xp_alone", "level_xp"):
        return "Only XP can be moved to Reward."
    was = part_reward(d, i)
    if was is None:
        return "This quest gives no reward of its own, so there is no Reward to move it to."
    if id(a) in reward_rows(d, i):
        return "It is under Reward already."
    if (was["level_xp"] if kind == "level_xp" else was["xp"]):
        return ("Reward already has " + ("XP by level" if kind == "level_xp" else "fixed XP")
                + ": change that, or Remove this one.")
    part = d["wide"]["parts"][i]
    home = next((s for s in part["sets"] if any(x is a for x in s["actions"])), None)
    if home is None:
        return "That row is not in this quest."
    home["actions"].remove(a)
    if not home["actions"] and home["role"] != P.REWARD_ROLE[part["kind"]]:
        part["sets"].remove(home)
    s = reward_set(d, i) or new_role_set(part, P.REWARD_ROLE[part["kind"]])
    acts = s["actions"]
    xp, level = _xp_rows(s)
    give = next((k for k, x in enumerate(acts) if x.get("type") == A_GIVE), len(acts))
    if kind == "level_xp":
        at = acts.index(xp) + 1 if xp is not None else give
    else:
        at = acts.index(level) if level is not None else give
    acts.insert(at, a)
    refresh(d)
    return ""


def missing_roles(part):
    """The roles of part `part`'s pattern that hold no control action and that it has no
    set for (a reply with nothing to say): a screen offers them empty, to be filled."""
    have = {s["role"] for s in part["sets"]}
    return [role for role, where, ctls in P.spec_of(part)
            if not ctls and where != P.ROOT and role not in have]


def new_role_set(part, role):
    """A set for a role the part has none for (one of `missing_roles`): appended."""
    return _new_set(part, role)


def unsettled(d):
    """Whether wide description `d`'s single fields hold a change its lists do not have
    yet (`settle` makes it)."""
    return bool(d.get("wide")) and _snapshot(d) != d["wide"]["was"]
