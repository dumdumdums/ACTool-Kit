"""Credit and the way on: piece 7 of the scripted fight rebuild. No Qt here; the widgets are `panels/encounters/fightwayon.py`, under section 4 of "From its parts"
(`fightform.py`) and on the step "Ends" of "In order" (`fightorder.py`), as piece 6's rows are on both.

S: the credit row starts unticked, and ticked its default is "to each player who goes through the
way on" (a Portal weenie with a door's look whose Portal set stamps the quest); at the boss's death, the
killer alone (a quest stamp in the boss's Death set); the ways on built are a portal appears, a chest appears, a door
opens on the signal, and the boss drops a key - and, the door the builder
opens is locked by it until the end, and a door already placed opens by its link; a portal or a chest stays the seconds
he types, as
today's Reward does; the way on is removed at a reset if still there, a door shuts by its own timer; the quest's name is
a field filled with `<Fight>Done` that also offers the project's quests, typing allowed; none of it ticked on a new form;
a fight saved before this piece is never mended (`read` writes nothing; with no record it reads as nothing ticked).

**Left out, his 4b's kill task for the fellowship** (the brief's stop): ACE credits a kill task only to a player who
already holds the quest (`QuestManager.HasQuest`, below), so the fight's start would have to give it to each player who
arrives. The start as built cannot: its checker wakes for one player, picked at random weighted by nearness, and
deletes itself, and its generator hears the checker, not the player (below). What ACE does allow is said in the
Encounters notes' open item; nothing of it is offered.

**The shape written** (`build`, one step of the draft after piece 6's; "Pit Arena", stem `PitArena`; the end signal
`PitArenaBossDead`, with No boss `PitArenaWavesDone`; the reset the arrival's `PitArenaReset`):

* **"a portal appears" / "a chest appears"**: "Pit Arena Way On", today's "A signal generator" (`templates.
  signal_generator`, the same bytes) under the holder - not under "Pit Arena Running", whose rows are destroyed when the
  event stops, and the event stops at the boss's death (`fightends.py`). It hears the end and makes its rows (Generate),
  and with its stop signal `PitArenaWayOnGone` deletes itself and what it made (DeleteSelf, GeneratorDestructionType
  Destroy); it is given a second set, on hearing `PitArenaReset` the same DeleteSelf. Its rows: the weenie picked, and
  "Pit Arena Way On Timer", the stopgap's creature (`fightends.timer`'s values) whose Generation set sends
  `PitArenaWayOnGone` the seconds after it is made. The holder makes a fresh generator within 10 s (piece 6's
  RegenerationInterval), which waits for the end again. So it is gone after its seconds, or at a reset if that is sooner.
  Not today's "A reward that appears on a signal": that one waits its seconds inside the set it ran, and a weenie running
  a set hears no signal, so a reset could not reach it (below).
* **"a door opens"**: the door picked, which must be a Door the project owns (a Base ACE door is copied), spawned by the
  holder, and today's "On hearing a signal, open" on it (`templates.hear_open`, the same bytes) for the end, followed in
  that set by CloseMe after its ResetInterval (30 s when it has none). ACE's own timer does not run for a door opened by
  an emote (below), so the set closes it: that is "shuts by its own timer". A reset does nothing to it. **Locked until
  the end** (`SHUT`, `_shut`): the door is set Locked and DefaultLocked (no use from in front of it, no creature bumps
  it open), Active 0 (no player's use reaches it at all, from either side - a locked door opens to a use from behind),
  and its ResistLockpick and LockCode rows are taken out (it cannot be picked, no key fits); what it had is kept in the
  record (`door_was`) and given back when the way on changes. OpenMe and CloseMe ignore all of it (below), so no new
  emote: it opens on the end, shuts after its seconds still locked, and is locked again when the holder makes it anew.
* **"a door opens, by its link"** (`LINK`): a Door already placed in the landblock, Base ACE's or the project's, picked
  and not copied or changed (it is the door placed). The holder - the one thing placed - hears the end and does
  Activate (one action, `templates._hears`, as "On hearing a signal, ..." writes; its HearLocalSignals and radius, if
  it had none, kept in the record, `heard`, and given back). He links the holder under the door in the Landblock
  editor (`LINK_PLACE`, said on the form, on "In order" and after the step): the door is the link's parent, so the
  holder's ActivationTarget is the door. The door must not be locked (refused when the project's own is; a Base ACE
  one cannot be read here, so the words say it): ACE opens a locked door to no Activate. So players can open it too
  unless it cannot be used (ItemUseable No, as every one of Base ACE's 1,830 door-parent links is; the client is what
  refuses that, ACE does not check it). It shuts by its own ResetInterval; a reset does nothing to it. The words say
  how to link it in the Landblock editor (a placed Door is a link's parent there: `core.linkable.PARENTS`); "To place"
  holds no links, so the link itself is his to make there.
* **"a door that stands there, clicked through after the end"** (`CLICK`; `fightclick.py` has the shape
  and the ACE lines): a Creature with a door's look that he places, which hears the end and marks itself open, asks
  that mark when clicked, and teleports the player who clicked to a /loc he gave, or says his line; shut again at the
  reset. No Portal weenie and no generator.
* **"the boss drops a key"**: today's drop (`templates.add_child`, a create-list row of ContainTreasure, chance 1, the
  roll closed before it), on the boss; with No boss it is not offered. It lies on the corpse; a reset does nothing to it.
* **credit "to each player who goes through the way on"**: offered when the way on is a portal (it must be a Portal
  weenie; a Base ACE one is copied): its Portal set gains StampQuest `<quest>`; or the door clicked through, whose
  QuestSuccess set gains it before the teleport (`fightclick.stamp_in`).
* **credit "at the boss's death, to the killer alone"**: the boss's Death set (today's "When it dies, send a signal")
  gains StampQuest `<quest>`, after its signal.

No quest row is written: a stamp needs none (below), and without one it can be stamped again every time. The record:
the ender's (`fightends`, its values' "then"), holding the answers (`Then`), the weenie used, the boss and whether a
"nothing" row was added before the key; the generator, the timer and a weenie made here (a copy, a placeholder) are
`Draft.made_by` parts of template "credit", the holder as their group. `put` changes them on "In order", one step.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`, `QuestManager.cs` under `Managers/`):

* **A stamp**: StampQuest stamps the set's target, else the weenie itself (`EmoteManager.cs:1266-1280`, the target
  `:1864-1886`); `QuestManager.Stamp` is `Update` (`QuestManager.cs:485-489`), which makes the player's entry when there
  is none (`:173-195`, `:145-171`) and refuses only at a quest row's MaxSolves (`:197-201`); with no quest row,
  `IsMaxSolves` is false (`:282-292`). So no row is needed.
* **The Portal set** runs after the teleport, for each player who uses the portal, the player its target
  (`WorldObjects/Portal.cs:270-288`, `EmoteManager.cs:1922-1926`, which clears the busy flag first). Such a way on is a
  Portal weenie (type 7) with a door's Setup whose Portal set is StampQuest: a Door weenie has no Portal set.
* **The Death set** runs on the last damager, or a pet's owner (`EmoteManager.cs:1999-2009`); its delayed actions are
  dropped with the corpse (`fightends.py`), so the stamp has no delay.
* **A kill task** (left out): KillQuest/2/3 on the creature (`WorldObjects/Creature_Death.cs:46-51`) credits each
  player who damaged it and the fellows in range, each only if `HasQuest` (`:208-300`), that is a player entry of any
  count (`QuestManager.cs:94-103`); `HandleKillTask` also needs the quest's row, or it logs and gives nothing
  (`:584-631`). SetQuestCompletions with 0 gives an entry without counting a kill (`:221-262`; the emote
  `EmoteManager.cs:1225-1233`). The arrival's checker's NewEnemy set has the player as target
  (`EmoteManager.cs:1971-1973`), but it runs once, for one player picked at random weighted by distance
  (`WorldObjects/Monster_Awareness.cs:29-38, 165-178, 224-225`), and the checker deletes itself
  (`templates.arrival_start`); its generator's sets, which hear the checker, have the checker as target
  (`EmoteManager.cs:2055-2059`).
* **Generate** makes every row of probability -1 at once (`EmoteManager.cs:370-374`,
  `WorldObjects/WorldObject_Generators.cs:110-180`); DeleteSelf destroys the generator (`EmoteManager.cs:314-325`) and
  with GeneratorDestructionType Destroy what it made (`WorldObjects/WorldObject.cs:875-889`,
  `WorldObject_Generators.cs:520-559`). A weenie running a set hears no signal (`EmoteManager.cs:1578-1585, 2055-2059`):
  why the way on's generator waits in no set, and the timer is a weenie of its own.
* **Generation** runs when a generator makes the weenie (`WorldObjects/WorldObject.cs:712-716`,
  `EmoteManager.cs:1934-1937`).
* **A door**: OpenMe opens it with no opener (`EmoteManager.cs:1070-1077`); its auto-close timer is set only when it is
  used (`WorldObjects/Door.cs:85-106`), its ResetInterval 30 s when it has none (`Door.cs:54`); CloseMe closes it
  (`EmoteManager.cs:239-247`). A door that is not locked opens to anyone's use before that.
* **What keeps a door shut** (`WorldObjects/Door.cs`, `Lock.cs`, `WorldObject_Use.cs`): a player's use is `OnActivate`
  (`Player_Use.cs:226-231`), which does nothing when Active is 0 (`WorldObject_Use.cs:84-85`,
  `WorldObject_Properties.cs:2883-2887`); a used door opens if not locked, or locked and used from behind
  (`Door.cs:86-117`); a creature that opens doors (AiOptions) bumps it through `ActOnUse`, not `OnActivate`, so only
  the lock stops it (`Door.cs:252-261`). The lock is DefaultLocked, read when the door is made (`Door.cs:37-67`), and
  put back by its own timer's reset (`Door.cs:210-228`); OpenMe and CloseMe call `Open`/`Close` straight, past the
  lock and Active (`Door.cs:119-178`), and change neither. A lockpick needs a ResistLockpick under 9999, none is
  unpickable (`Lock.cs:204-217, 283-288`); a key needs a LockCode, and a door with "" refuses every key, the skeleton
  key too (`Lock.cs:142-152`; "" when it has none, `Door.cs:55`). ItemUseable is not checked by ACE.
* **A link** (`WorldObjects/WorldObject_Links.cs:20-68`, `Factories/WorldObjectFactory.cs:275-325`,
  `Entity/Landblock.cs:204-246`): the landblock makes each instance that is not a link child and then its link
  children, calling the parent's `SetLinkProperties` on each; a Door's sets the child's ActivationTarget to itself
  (`Door.cs:247-250`; a generator parent makes them its rows instead, `:24-28`). Activate goes to the ActivationTarget
  on the landblock, with the set's player, else the weenie, as activator (`EmoteManager.cs:82-95`; with none, the
  generator that made it - why not the boss, whose generator is made, not placed); the door's `OnActivate` then
  `ActOnUse`: shut and not locked it opens and starts its own timer, open it shuts (`WorldObject_Use.cs:74-128`,
  `Door.cs:86-107`). A set heard has the sender as target, never a player (`EmoteManager.cs:2055-2059`), so the
  holder is the activator and nothing is "behind".
* **A chest** made by a generator is removed with it as a portal is; its own ResetInterval (120 s when none,
  `WorldObjects/Chest.cs:46-59`) only resets what it holds.
* **A drop**: a create-list row of ContainTreasure is made as the creature dies and put on its corpse
  (`WorldObjects/Creature_Death.cs:686-705`).

the names; the timer as its own weenie; the way on at the holder's spot (its row
at the holder, origin 0); a door spawned by the holder; CloseMe after the door's ResetInterval; the key's roll closed
before it; credit at the way on only with a portal; a portal given the stamp copied when it is Base ACE's, used as it
is when the project's own; no quest row; "credit is a quest stamp" a label (the kill task left out, so one kind); a
placeholder ("New...") for a portal, a chest or a key, never a door; on "In order" the weenie changed with Choose... and
New... as on the form. The door's lock: Active 0 as well as the lock (for the use from behind), the pick and key taken
out though Active 0 alone keeps players out (so a monster cannot be let through by them), and the lock given back when
the way on changes. The linked door: the holder as the link's child (no new weenie), the door not copied or changed
(ItemUseable left to him, said in words), a locked door of the project's refused, a Base ACE one taken unread, the
holder's hearing given back.
"""
from dataclasses import asdict, dataclass

from ..enums._generated import ENUMS
from ..weenie.identity import camel
from . import copies as cp
from . import draft as D
from . import fightclick as FCL
from . import fightends as FE
from . import model as M
from . import templates as tm

KEY = "credit"
PORTAL, CHEST, DOOR, LINK, DROP, CLICK = "portal", "chest", "door", "door link", "key", "door clicked"
WAYS = (PORTAL, CHEST, DOOR, LINK, DROP, CLICK)
WAY_GEN, WAY_TIMER, WAY, WAY_DOOR = "way on gen", "way on timer", "way on", "way on door"
AT_WAY, KILLER = "way on", "killer"
OWN, COPY, STUB = "wcid", cp.COPY, "placeholder"      # how the way on's weenie is had (`build`'s `got`)
SECONDS = 60                     # today's Reward's "Gone after (seconds)" (`fightparts.REWARD_SECONDS`)
LEAST_SECONDS, MOST_SECONDS = 10, 86400
DOOR_RESET = 30.0                # a door's ResetInterval when it has none (Door.cs:54)
PORTAL_SET = tm._CAT["Portal"]   # 4
CLOSE_ME = tm._ET["CloseMe"]     # 117
PORTAL_TYPE = M.ENUMS["WeenieType"]["Portal"]
RESET_INTERVAL = tm._PF["ResetInterval"]
LOCKED, DEFAULT_LOCKED = tm._PB["Locked"], tm._PB["DefaultLocked"]                # 3, 35
ACTIVE, RESIST_LOCKPICK, LOCK_CODE = tm._PI["Active"], tm._PI["ResistLockpick"], tm._PS["LockCode"]   # 119, 38, 12
# what "a door opens" sets on its door so no one opens it before the end (None: the row taken out)
SHUT = ((D.BOOL, LOCKED, True), (D.BOOL, DEFAULT_LOCKED, True), (D.INT, ACTIVE, 0), (D.INT, RESIST_LOCKPICK, None),
        (D.STRING, LOCK_CODE, None))

# what the screen says
WAY_ROW = "the way on"
WAY_WORDS = {PORTAL: "a portal appears", CHEST: "a chest appears", DOOR: "a door opens",
             LINK: "a door opens, by its link", DROP: "the boss drops a key", CLICK: FCL.WORDS}
STAYS, STAYS_UNIT = "stays", "s"
CREDIT_ROW, GIVEN = "credit is a quest stamp", "given"
TO_WORDS = {AT_WAY: "to each player who goes through the way on", KILLER: "at the boss's death, to the killer alone"}
QUEST_TIP = "The quest stamped: its name, or one of the project's quests. No quest row is needed."
WAY_LINES = {
    PORTAL: "The portal appears when {what}, at the fight's spot, and is removed {n:g} s later, or at a reset if sooner.",
    CHEST: "The chest appears when {what}, at the fight's spot, and is removed {n:g} s later, or at a reset if sooner.",
    DOOR: ("The door opens when {what} and shuts itself {shut}: ACE starts no "
           "timer of its own for a door opened this way. Before that no one can open it: the door is set Locked and "
           "DefaultLocked, Active 0 (no player can use it, from either side), with no ResistLockpick (it cannot be "
           "picked) and no LockCode (no key fits); it is still locked after it shuts."),
    LINK: ("The door already placed in the landblock opens when {what}, as Base ACE's lever doors do: the holder hears "
           "it and activates what it is linked under (Activate), and the door shuts {shut}. "
           "A locked door does not open this way, so pick one players cannot use (ItemUseable No, as "
           "Base ACE's lever doors are) or anyone can open it before; if it stands open when {what}, it shuts."),
    DROP: "The key is on the boss's corpse, always."}
SHUT_NONE = {DOOR: "after its ResetInterval (30 s if it has none)", LINK: "by its own ResetInterval (30 s if it has none)"}
SHUT_OWN = "after {n:g} s, {door}'s own ResetInterval"        # a door picked that has its own


def shut_words(kind, door=None):
    """How the door's shutting is said: its own ResetInterval's seconds once a door is picked and has one, `door` being
    (its name, its ResetInterval or None); else the 30 s of a door with none, said as it may."""
    if door and door[1]:
        return SHUT_OWN.format(n=float(door[1]), door=door[0])
    return SHUT_NONE[kind]


LINK_PLACE = ("To place: link {holder} under the door in the Landblock editor. Place {holder}, right-click the "
              "door on the map and choose \"Link what is placed to this one\" (or, under \"How a weenie is placed\", "
              "\"A linkable generator\" and the door in its list), then right-click {holder} and choose \"Link to the "
              "door chosen\". The door then makes {holder} as the landblock loads.")
CREDIT_LINES = {AT_WAY: "Each player who goes through the portal is stamped {quest}, after the teleport.",
                KILLER: "The player who killed the boss (or the owner of the pet that did) is stamped {quest}."}
STAMP_LINE = "A stamp needs no quest row: without one it is stamped again every time."
KILL_TASK_LINE = ("A kill task is not offered: ACE credits one only to players who already hold it, and the fight's "
                  "start reaches one player at a time, not each player who arrives.")
NEED_WAY = "Choose what the way on is, or untick it."
NEED_DOOR_READ = "The door {wcid} could not be read for its look: choose another door."
NEED_DOOR = "A door that opens must be a Door weenie: choose one (a placeholder cannot open)."
NEED_LINK_DOOR = "A door opened by its link must be a Door weenie placed in the landblock: choose one."
NEED_UNLOCKED = ("A door opened by its link must not be locked: ACE opens a locked door to no Activate. Choose an "
                 "unlocked one, or \"a door opens\", which the builder locks itself.")
NEED_PORTAL = "Credit at the way on is a portal's: choose a Portal weenie (a placeholder cannot stamp)."
NEED_KEY_BOSS = "Only a boss drops a key: choose another way on, or a boss."
NEED_CREDIT_WAY = ("Credit at the way on needs the way on to be a portal or a door clicked through: tick it and pick "
                   "one, or credit the killer.")
NEED_CREDIT_BOSS = "Credit at the boss's death needs a boss."
NEED_QUEST = "Give the quest a name, with no spaces."
NEED_SECONDS = f"A portal or a chest stays {LEAST_SECONDS} to {MOST_SECONDS} s."
TOP = "{quest}, {to}"
TOP_TO = {AT_WAY: "each player through the way on", KILLER: "the killer"}
HEAD = {PORTAL: "{name} appears for {n:g} s", CHEST: "{name} appears for {n:g} s", DOOR: "{name} opens",
        LINK: "{name} opens by its link", DROP: "the boss drops {name}", CLICK: FCL.HEAD}
STAMPS = {AT_WAY: "stamps {quest} on each player who goes through it", KILLER: "stamps {quest} on the killer"}


@dataclass
class Then:
    """The two rows."""
    way: bool = False
    kind: str = PORTAL
    pick: tuple = None           # (OWN, wcid) or (STUB, name), as the form holds it; None: not chosen
    seconds: int = SECONDS
    credit: bool = False
    quest: str = ""              # empty: <Stem>Done
    to: str = AT_WAY
    dest: str = ""               # the door clicked through: where it sends a player, a /loc line
    shut: str = ""               # and what it says before the end; empty: `fightclick.SHUT_LINE`


NEW_KEYS = ("dest", "shut")      # kept in the record only for the door clicked through, and not empty: the other
#                                  ways' records are as before


def names(name):
    name = str(name or "").strip()
    s = camel(name)
    return {"gen": f"{name} Way On", "timer": f"{name} Way On Timer", "gone": f"{s}WayOnGone", "quest": f"{s}Done"}


def quest_of(then, name):
    return str(then.quest or "").strip() or names(name)["quest"]


def changes_weenie(then):
    """Whether the way on's weenie is given sets of its own here (so a Base ACE one is copied)."""
    return then.way and (then.kind == DOOR or (then.kind == PORTAL and then.credit and then.to == AT_WAY))


def appears(then):
    return then.way and then.kind in (PORTAL, CHEST)


# what each way on asks its weenie to be
ASKS = {PORTAL: ("portal", PORTAL_TYPE), DOOR: ("door", tm.DOOR), LINK: ("door", tm.DOOR), CLICK: ("door", tm.DOOR),
        DROP: ("key", M.ENUMS["WeenieType"]["Key"])}
NOT_A = "{name} is not a {what}."


def wrong_pick(then, type_of, name_of):
    """The red line for a way on's weenie of another type than the way asks ("Stone Portal Frame is not a portal."),
    "" when it is right, not known (`type_of` None) or nothing is picked. A pick kept after the kind changed is told too."""
    if not then.way or then.kind not in ASKS or not then.pick or then.pick[0] != OWN:
        return ""
    what, want = ASKS[then.kind]
    got = type_of(int(then.pick[1]))
    if got is None or got == want:
        return ""
    return NOT_A.format(name=name_of(int(then.pick[1])) or f"Weenie {then.pick[1]}", what=what)


ITEM_USEABLE = tm._PI["ItemUseable"]                # 16
USABLE_NO = ENUMS["Usable"]["No"]                    # 1: a door no player can use
CAN_USE = "{name} can be opened by anyone before the end: pick one with ItemUseable No."


def usable_pick(then, usable_of, name_of):
    """The red line under a door picked for "A door opens, by its link" that players can
    use: its ItemUseable is not No (a file with none is Undef, 0). "" when it is No, not known (`usable_of` None) or
    nothing is picked."""
    if not then.way or then.kind != LINK or not then.pick or then.pick[0] != OWN:
        return ""
    got = usable_of(int(then.pick[1]))
    if got is None or got == USABLE_NO:
        return ""
    return CAN_USE.format(name=name_of(int(then.pick[1])) or f"Weenie {then.pick[1]}")


def problems(then, boss=True, type_of=None, name=""):
    """{"way" | "credit": words} for what cannot stand. `type_of(wcid)`: its WeenieType, None when not known (then
    only `build` checks it)."""
    out = {}
    if then.way:
        pick = then.pick
        wtype = type_of(int(pick[1])) if type_of is not None and pick and pick[0] == OWN else None
        if then.kind == DROP and not boss:
            out["way"] = NEED_KEY_BOSS
        elif pick is None:
            out["way"] = NEED_WAY
        elif then.kind == DOOR and (pick[0] != OWN or wtype not in (None, tm.DOOR)):
            out["way"] = NEED_DOOR
        elif then.kind == LINK and (pick[0] != OWN or wtype not in (None, tm.DOOR)):
            out["way"] = NEED_LINK_DOOR
        elif then.kind == CLICK and (pick[0] != OWN or wtype not in (None, tm.DOOR)):
            out["way"] = FCL.NEED_DOOR
        elif then.kind == CLICK and FCL.dest_of(then.dest) is None:
            out["way"] = FCL.NEED_DEST
        elif changes_weenie(then) and then.kind == PORTAL and (pick[0] != OWN or wtype not in (None, PORTAL_TYPE)):
            out["way"] = NEED_PORTAL
        elif appears(then) and not LEAST_SECONDS <= int(then.seconds) <= MOST_SECONDS:
            out["way"] = NEED_SECONDS
    if then.credit:
        q = quest_of(then, name or "Fight")
        if not q or " " in q:
            out["credit"] = NEED_QUEST
        elif then.to == AT_WAY and not (then.way and then.kind in (PORTAL, CLICK)):
            out["credit"] = NEED_CREDIT_WAY
        elif then.to == KILLER and not boss:
            out["credit"] = NEED_CREDIT_BOSS
    return out


def end_words(boss):
    """What the fight's end waits for, as "when ..." reads it: `boss` is a bool (the boss's death, or the last wave) or
    already the end's words (`fightparts.after_words`: the count reached, all of the bosses dead)."""
    if isinstance(boss, str):
        return "the last wave is dead" if boss == FE.AFTER_WAVES else boss
    return "the boss dies" if boss else "the last wave is dead"


def lines(then, boss=True, name="", door=None):
    """The truthful words under the rows. `boss`: a bool, or the end's own words (`end_words`)."""
    what = end_words(boss)
    out = []
    if then.way and then.kind == CLICK:
        n = FCL.names(name or "the fight")
        look = "the door you choose" if then.pick is None else "the door chosen"
        out += [FCL.LINE.format(look=look, what=what, shut=str(then.shut or "").strip() or FCL.SHUT_LINE,
                                dest=FCL.dest_words(then.dest), mark=n["mark"]), FCL.PLACE.format(door=n["door"])]
    elif then.way:
        out.append(WAY_LINES[then.kind].format(what=what, n=float(then.seconds),
                                               shut=shut_words(then.kind, door) if then.kind in SHUT_NONE else ""))
        if then.kind == LINK:
            out.append(LINK_PLACE.format(holder=name or "the fight"))
    if then.credit and then.to == AT_WAY and not (then.way and then.kind in (PORTAL, CLICK)):
        pass        # the red line (`problems`, NEED_CREDIT_WAY) already refuses it: nothing is said of going through
    elif then.credit:
        line = FCL.CREDIT_LINE if then.to == AT_WAY and then.kind == CLICK else CREDIT_LINES[then.to]
        out += [line.format(quest=quest_of(then, name or "Fight")), STAMP_LINE]
    out.append(KILL_TASK_LINE)
    return out


def project_quests(project):
    """The names of the project's quest rows (its quests folder, as Explorer ▸ Quests ▸ Quest rows lists them,
    `core/questrows.py`), sorted; empty with no project or no folder."""
    from .. import folderwalk
    from .. import projectfolders as PF
    if project is None:
        return []
    try:
        folder = PF.folder_for(project, PF.QUESTS)
    except Exception:   # noqa: BLE001 - a project it cannot place has none
        return []
    if not folder:
        return []

    def keep(f, _path):
        return f[:-4] if f.lower().endswith(".sql") and not f.startswith(".") else None
    try:
        rows = folderwalk.listing(folder, keep, sort_names=False)[0]
    except OSError:
        return []
    return sorted({r[2] for r in rows}, key=str.lower)


# ---- reading ------------------------------------------------------------------------------------

def parts(made, root):
    """{role: wcid} of this fight's piece 7 parts (records of template "credit")."""
    out = {}
    for w, r in (made or {}).items():
        if isinstance(r, dict) and r.get("template") == KEY and r.get("group") == root and r.get("role"):
            out.setdefault(r["role"], w)
    return out


def kept(made, root):
    """The record kept in the ender's values: answers, "wcid" (the way on's weenie), "boss", "closed"; {} for none."""
    p = FE.parts(made, root)
    v = ((made or {}).get(p.get(FE.ENDER)) or {}).get("values") or {}
    return dict(v.get("then") or {})


def read(made, root):
    """The `Then` of a fight made with piece 6 or later (nothing ticked when piece 7 never ran on it); None for a fight
    made before piece 6, which has no ender (never mended)."""
    p = FE.parts(made, root)
    if FE.ENDER not in p:
        return None
    v = kept(made, root)
    t = Then(**{k: x for k, x in v.items() if k in Then.__dataclass_fields__})
    if t.pick is not None:
        t.pick = tuple(t.pick)
    return t


def wcids(made, root):
    """The weenies piece 7 accounts for in the step "Ends": its parts and the way on's weenie."""
    out = set(parts(made, root).values())
    rec = kept(made, root)
    if rec.get("way") and rec.get("wcid") is not None:
        out.add(int(rec["wcid"]))
    return out


def top_words(then, name):
    """The top line's "Credit", or "" with none."""
    if then is None or not then.credit:
        return ""
    return TOP.format(quest=quest_of(then, name), to=TOP_TO[then.to])


def step_words(then, name, way_name):
    """(head, stamp) of the step "Ends" for the way on and the credit; "" for what is not ticked."""
    if then is None:
        return "", ""
    head = HEAD[then.kind].format(name=way_name, n=float(then.seconds)) if then.way else ""
    stamp = STAMPS[then.to].format(quest=quest_of(then, name)) if then.credit else ""
    return head, stamp


# ---- writing ------------------------------------------------------------------------------------

def way_timer(d, name, seconds, send):
    """The stopgap's creature (`fightends.timer`'s values) whose Generation set sends `send` `seconds` after it is made."""
    w = tm._creature(d, name, tm._BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15),
                                               ("ShowableOnRadar", 0), ("PlayerKillerStatus", 16)],
                     tm.CHECK_GEN_BOOLS, tm._BOTH_FLOATS + [("HeartbeatInterval", 5)], tm.CHECK_GEN_SKILLS,
                     [b[0] for b in tm._BODY], True, kind=tm.GENERATORS)
    for n, v in tm.CHECK_STRINGS:
        D.set_prop(w, D.STRING, tm._PS[n], v)
    tm._set(w, FE.GENERATION, None, [D.action(0, tm.LOCAL_SIGNAL, delay=float(seconds), message=send)])
    return w


def _record(d, wcid, role, root):
    d.made_by[wcid] = {"template": KEY, "role": role, "group": root, "values": {}}


def _ender(d, root):
    p = FE.parts(d.made_by, root)
    if FE.ENDER not in p:
        raise ValueError(f"{d.label(root)} was made before fights ended and reset: make it again to give it credit and "
                         f"a way on.")
    return p[FE.ENDER]


def _type(d, wcid):
    return d.peek(int(wcid)).type if d.editable(int(wcid)) else None


def _strip(d, wcid, category, quest, keep):
    """Take out of `wcid`'s sets of this category the actions `keep` says no to; a set left empty goes."""
    if wcid is None or not d.editable(int(wcid)):
        return 0
    w = d.weenie(int(wcid))
    n = 0
    for es in list(D.sets_for(w, category, quest)):
        left = [a for a in es.actions if keep(a)]
        n += len(es.actions) - len(left)
        es.actions = [dict(a, order=i) for i, a in enumerate(sorted(left, key=lambda a: a.get("order") or 0))]
        if not es.actions:
            w.emotes.remove(es)
    d._applied = None
    return n


def _stamp(quest):
    return lambda a: not (a.get("type") == tm.STAMP_QUEST and str(a.get("message") or "") == quest)


def _credit_out(d, have, rec, name):
    if not have.credit:
        return []
    q = quest_of(have, name)
    if have.to == AT_WAY:       # a portal's Portal set; the door clicked through has none: its sets are written afresh
        #                         (`_click_in_place`), or forgotten or taken out (`_way_out`), so its stamp goes with them
        _strip(d, rec.get("wcid"), PORTAL_SET, None, _stamp(q))
    else:
        _strip(d, rec.get("boss"), tm.DEATH, None, _stamp(q))
    return [f"The stamp {q} is taken out."]


def _credit_in(d, then, rec, name):
    if not then.credit:
        return []
    q = quest_of(then, name)
    tm.check_name("event", q)                     # a quest's name may hold an underscore, never a space
    act = [D.action(0, tm.STAMP_QUEST, message=q)]
    if then.to == AT_WAY and then.kind == CLICK:
        w = tm._own(d, rec["wcid"])
        FCL.stamp_in(w, FCL.names(name)["mark"], act[0])
        d._applied = None
        return [f"{d.label(rec['wcid'])}: each player who goes through it is stamped \"{q}\" just before the teleport "
                f"(QuestSuccess set, StampQuest)."]
    if then.to == AT_WAY:
        w = tm._own(d, rec["wcid"])
        if w.type != PORTAL_TYPE:
            raise ValueError(NEED_PORTAL)
        where = D.add_actions(w, PORTAL_SET, None, act)
        d._applied = None
        return [f"{d.label(rec['wcid'])}: each player who goes through it is stamped \"{q}\" after the teleport "
                f"(Portal set, StampQuest) - {where}."]
    if rec.get("boss") is None:
        raise ValueError(NEED_CREDIT_BOSS)
    w = tm._own(d, rec["boss"])
    where = D.add_actions(w, tm.DEATH, None, act)
    d._applied = None
    return [f"{d.label(rec['boss'])}: when it dies, the killer (or the owner of the pet that killed it) is stamped "
            f"\"{q}\" (Death set, StampQuest) - {where}."]


def _put_prop(w, table, type_id, value):
    """Set one property, or take its row out with None."""
    if value is None:
        w.tables[table] = [r for r in w.rows(table) if r.get("type") != type_id]
    else:
        D.set_prop(w, table, type_id, value)


def _shut(d, wcid):
    """Lock the door so no one opens it before the end (`SHUT`); [[table, type, value it had or None]] for `_unshut`."""
    w = d.weenie(int(wcid))
    was = [[t, k, D.get_prop(w, t, k)] for t, k, _v in SHUT]
    for t, k, v in SHUT:
        _put_prop(w, t, k, v)
    d._applied = None
    return was


def _unshut(d, wcid, was):
    if not was or not d.editable(int(wcid)):
        return
    w = d.weenie(int(wcid))
    for t, k, v in was:
        _put_prop(w, t, k, v)
    d._applied = None


def _row_of(d, parent, wcid):
    return next((i for i, r in enumerate(d.peek(parent).rows(D.GENERATOR)) if r.get("weenie_Class_Id") == wcid), None)


def _way_out(d, root, have, rec):
    if not have.way:
        return []
    said = []
    p = parts(d.made_by, root)
    wcid = rec.get("wcid")
    if have.kind in (PORTAL, CHEST) and WAY_GEN in p:
        i = _row_of(d, root, p[WAY_GEN])
        if i is not None:
            said += D.remove_node(d, root, "spawn", i, p[WAY_GEN])
    elif have.kind == DOOR and wcid is not None:
        _strip(d, wcid, tm.RECEIVE, rec.get("done"), lambda a: a.get("type") not in (tm.OPEN_ME, CLOSE_ME))
        _unshut(d, wcid, rec.pop("door_was", None))
        i = _row_of(d, root, wcid)
        if i is not None:
            said += D.remove_node(d, root, "spawn", i, wcid)
    elif have.kind == LINK:
        _strip(d, root, tm.RECEIVE, rec.get("done"), lambda a: a.get("type") != tm.ACTIVATE)
        heard = rec.pop("heard", None)
        if heard is not None and d.editable(root):
            h = d.weenie(root)
            _put_prop(h, D.INT, M.HEAR, heard[0])
            _put_prop(h, D.INT, M.HEAR_RADIUS, heard[1])
    elif have.kind == CLICK and wcid is not None and d.editable(int(wcid)):
        if int(wcid) in d.new:
            d.made_by.pop(int(wcid), None)
            D.forget_unused(d, int(wcid))
        else:
            FCL.silence(d, wcid, rec.get("name") or "", rec.get("done") or "", rec.get("reset") or "")
            said.append(f"{d.label(wcid)}: it is no longer the way on, so its sets are taken out and it lets no one "
                        f"through; its file stays (delete it in the Landblock editor and the project if it should go).")
        for k in ("look", "reset", "name"):
            rec.pop(k, None)
    elif have.kind == DROP and wcid is not None and rec.get("boss") is not None:
        rows = d.peek(rec["boss"]).rows(D.CREATE_LIST)
        i = max((k for k, r in enumerate(rows) if r.get("weenie_Class_Id") == wcid
                 and r.get("destination_Type") == D.CONTAIN_TREASURE), default=None)
        if i is not None:
            said += D.remove_node(d, rec["boss"], "drop", i, wcid)
            if rec.get("closed") and i > 0 and d.peek(rec["boss"]).rows(D.CREATE_LIST)[i - 1].get("weenie_Class_Id") == 0:
                said += D.remove_drop(d, rec["boss"], i - 1)
    for role in (WAY_GEN, WAY_TIMER, WAY, WAY_DOOR):
        if role in p and p[role] in d.made_by and (role not in (WAY, WAY_DOOR) or p[role] == wcid):
            d.made_by.pop(p[role], None)
    if wcid is not None and int(wcid) in d.new:
        D.forget_unused(d, int(wcid))
    return said


def _weenie(d, root, got, then):
    """(WCID, sentences) of the way on's weenie: the one picked, a copy of it, or a placeholder made now."""
    how = got[0]
    if how == COPY:
        wcid, said = cp.make_copy(d, got[2], int(got[1]))
        _record(d, wcid, WAY, root)
        return wcid, said
    if how == STUB:
        before = set(d.new)
        said = tm.placeholder(d, None, got[1], "item")
        wcid = next(iter(set(d.new) - before))
        _record(d, wcid, WAY, root)
        return wcid, said
    return int(got[1]), []


def _way_in(d, root, then, got, v, rec):
    if not then.way:
        return []
    n = names(v["name"])
    done, reset = v["done"], v["reset"]
    if then.kind == CLICK:
        return _click_in(d, root, then, got, v, rec)
    wcid, said = _weenie(d, root, got, then)
    rec.update(wcid=wcid, done=done, closed=False)
    if then.kind in (PORTAL, CHEST):
        before = set(d.new)
        said += tm.signal_generator(d, root, n["gen"], done, n["gone"])
        gen = min(set(d.new) - before)
        D.add_actions(d.weenie(gen), tm.RECEIVE, reset, [D.action(0, tm.DELETE_SELF)])
        said += D.add_spawn(d, gen, wcid, 1)
        t = way_timer(d, n["timer"], then.seconds, n["gone"])
        said += D.add_spawn(d, gen, t.class_id, 1)
        _record(d, gen, WAY_GEN, root)
        _record(d, t.class_id, WAY_TIMER, root)
        said.append(f"{d.label(gen)}: on hearing \"{reset}\" it deletes itself too (DeleteSelf), and what it made with "
                    f"it. {d.label(t.class_id)}: {float(then.seconds):g} s after it is made it sends \"{n['gone']}\", "
                    f"so {d.label(wcid)} is removed then, or at a reset if sooner.")
    elif then.kind == DOOR:
        if _type(d, wcid) != tm.DOOR:
            raise ValueError(NEED_DOOR)
        said += D.add_spawn(d, root, wcid, 1)
        said += tm.hear_open(d, wcid, done)
        w = d.weenie(wcid)
        shut = D.get_prop(w, D.FLOAT, RESET_INTERVAL) or DOOR_RESET
        for es in D.sets_for(w, tm.RECEIVE, done):
            es.actions.append(D.action(len(es.actions), CLOSE_ME, delay=float(shut)))
        said.append(f"{d.label(wcid)}: {float(shut):g} s after it opens it shuts (CloseMe): ACE starts no timer of its "
                    f"own for a door opened by an emote.")
        rec["door_was"] = _shut(d, wcid)
        said.append(f"{d.label(wcid)}: locked so no one opens it before: Locked and DefaultLocked, Active 0 (no "
                    f"player can use it, from either side), no ResistLockpick (it cannot be picked) and no LockCode "
                    f"(no key fits). OpenMe opens it all the same, and it is still locked after it shuts.")
    elif then.kind == LINK:
        if _type(d, wcid) not in (None, tm.DOOR):
            raise ValueError(NEED_LINK_DOOR)
        if d.editable(int(wcid)) and (D.get_prop(d.peek(int(wcid)), D.BOOL, LOCKED)
                                      or D.get_prop(d.peek(int(wcid)), D.BOOL, DEFAULT_LOCKED)):
            raise ValueError(NEED_UNLOCKED)
        h = tm._own(d, root)
        rec["heard"] = [D.get_prop(h, D.INT, M.HEAR), D.get_prop(h, D.INT, M.HEAR_RADIUS)]
        said += tm._hears(d, root, done, tm.RADIUS, D.action(0, tm.ACTIVATE),
                          f"it activates what it is linked under, so the door {d.label(wcid)} opens", "Activate")
        said.append(LINK_PLACE.format(holder=d.label(root)))
    elif then.kind == DROP:
        boss = rec.get("boss")
        if boss is None:
            raise ValueError(NEED_KEY_BOSS)
        before = len(d.peek(boss).rows(D.CREATE_LIST))
        said += tm.add_child(d, boss, tm.DROP, wcid, "", "item", 1, 1.0, True)
        rec["closed"] = len(d.peek(boss).rows(D.CREATE_LIST)) - before == 2
    d._applied = None
    return said


def door_read(got):
    """The Weenie of a Base ACE door a look is taken from (`got` = (COPY, wcid, file)): a file of a folder, or an entry of
    the shipped library (a `baseace.LibPath`, its text read from the library, as every other reader does). ValueError in
    plain words (`NEED_DOOR_READ`) when it cannot be read, never the system's own."""
    from .. import baseace
    from ..weenie import sqlread
    try:
        if baseace.is_library(got[2]):
            text, newline = got[2].read_text()
            w = sqlread.parse(text, None)
            w.newline = newline
            return w
        return sqlread.parse_file(got[2])
    except (OSError, ValueError, sqlread.SqlParseError):
        raise ValueError(NEED_DOOR_READ.format(wcid=int(got[1]))) from None


def unread_words(then, got):
    """The words for the way on row when a clicked door's look is to be read from a Base ACE file and cannot be, else ""."""
    if not (then.way and then.kind == CLICK and got is not None and got[0] == COPY):
        return ""
    try:
        door_read(got)
    except ValueError as e:
        return str(e)
    return ""


def _look(d, got):
    """(name, dids) of the door a look is taken from: the project's own read from the draft, a Base ACE one from its
    file (`how_had`'s COPY: read, never copied)."""
    if got[0] == COPY:
        return FCL.look_of(door_read(got))
    if got[0] != OWN or not d.editable(int(got[1])):
        raise ValueError(FCL.NEED_DOOR)
    return FCL.look_of(d.peek(int(got[1])))


def _click_in(d, root, then, got, v, rec):
    dest = FCL.dest_of(then.dest)
    if dest is None:
        raise ValueError(FCL.NEED_DEST)
    look = _look(d, got)
    w = FCL.make(d, v["name"], look, dest, then.shut, v["done"], v["reset"])
    d.made_by[w.class_id] = {"template": KEY, "role": WAY_DOOR, "group": root, "values": {}}
    rec.update(wcid=w.class_id, look=int(got[1]), done=v["done"], reset=v["reset"], name=v["name"], closed=False)
    mark = FCL.names(v["name"])["mark"]
    shut = str(then.shut or "").strip() or FCL.SHUT_LINE
    return [f"{d.label(w.class_id)}: a door with the look of {look[0]} ({got[1]}) for you to place in the Landblock "
            f"editor: on hearing \"{v['done']}\" it marks itself open (StampMyQuest {mark}), on \"{v['reset']}\" "
            f"shut again (EraseMyQuest); clicked, it asks its mark (InqMyQuest) and sends the player to "
            f"{FCL.dest_words(then.dest)} (TeleportTarget), or says \"{shut}\" (DirectBroadcast)."]


def _click_in_place(d, root, then, got, v, rec):
    """The door clicked through changed on "In order": its look (a new pick), destination and line, in place."""
    dest = FCL.dest_of(then.dest)
    if dest is None:
        raise ValueError(FCL.NEED_DEST)
    door = int(rec["wcid"])
    look = None
    if got is not None and got != (OWN, door):
        look = _look(d, got)
        rec["look"] = int(got[1])
    FCL.change(d, door, v["name"], look, dest, then.shut, rec.get("done") or v["done"], rec.get("reset") or v["reset"])
    return [f"{d.label(door)}: " + (f"the look of {look[0]} ({got[1]}), " if look else "")
            + f"it sends players to {FCL.dest_words(then.dest)}, and says \"{str(then.shut or '').strip() or FCL.SHUT_LINE}\" "
              f"before the end."]


def _seconds_in_place(d, root, then):
    t = parts(d.made_by, root).get(WAY_TIMER)
    if t is None:
        return []
    for es in D.sets_for(d.weenie(t), FE.GENERATION, None):
        for a in es.actions:
            a["delay"] = float(then.seconds)
    d._applied = None
    return [f"{d.label(t)}: it sends its signal {float(then.seconds):g} s after it is made now."]


def how_had(then, stock, source, missing=lambda w: ""):
    """(got, why) for `build`/`put` from the pick the rows hold: (STUB, name) for a placeholder, (COPY, wcid, file) for a
    Base ACE weenie given sets of its own (`stock(wcid)`, `source(wcid)` its file or None), else (OWN, wcid); got None
    with no pick, `why` the words when a copy is needed and no file of it is read (`missing(wcid)`)."""
    pick = then.pick
    if not then.way or pick is None:
        return None, ""
    if pick[0] == STUB:
        return (STUB, str(pick[1])), ""
    wcid = int(pick[1])
    if (changes_weenie(then) or (then.way and then.kind == CLICK)) and stock(wcid):
        path = source(wcid)
        if path is None:
            return None, missing(wcid) or f"{wcid}: no file of it is read, so no copy can be made."
        return (COPY, wcid, path), ""
    return (OWN, wcid), ""


def _check(d, then, boss, name):
    bad = problems(then, boss is not None, lambda w: _type(d, w), name)
    if bad:
        raise ValueError(" ".join(dict.fromkeys(bad.values())))


def build(d, root, boss, then, got=None):
    """The shape (module docstring), over a fight piece 6 made: one step of the draft. `boss`: the boss's WCID, None with
    No boss. `got`: how the way on's weenie is had - (OWN, wcid), (COPY, stock wcid, its file) or (STUB, name)."""
    return put(d, root, then, boss, got)


def put(d, root, then, boss, got=None):
    """The rows changed (on "In order", or first by `build`): what changed taken out and made again, the seconds changed
    in place. `got` None: the way on's weenie as before. One step of the draft."""
    ender = _ender(d, root)
    v = dict(d.made_by[ender]["values"])
    name = v["name"]
    have = read(d.made_by, root)
    rec = kept(d.made_by, root)
    rec.setdefault("boss", boss)
    if boss is not None:
        rec["boss"] = boss
    if got is None and then.way:
        if have.way and rec.get("wcid") is not None and have.kind == then.kind:
            got = (OWN, int(rec["wcid"]))
        elif then.pick is not None and then.pick[0] == OWN:
            got = (OWN, int(then.pick[1]))
        elif then.pick is not None:
            got = (STUB, str(then.pick[1]))
    _check(d, then, rec.get("boss"), name)
    said = _credit_out(d, have, rec, name)
    same_way = have.way and then.way and have.kind == then.kind and got == (OWN, rec.get("wcid"))
    if have.way and then.way and have.kind == then.kind == CLICK and rec.get("wcid") is not None \
            and d.editable(int(rec["wcid"])):
        said += _click_in_place(d, root, then, got, v, rec)
    elif same_way:
        if appears(then) and int(have.seconds) != int(then.seconds):
            said += _seconds_in_place(d, root, then)
    else:
        said += _way_out(d, root, have, rec)
        if not then.way:
            rec.pop("wcid", None)
        said += _way_in(d, root, then, got, v, rec)
    said += _credit_in(d, then, rec, name)
    keep = dict(asdict(then), **{k: rec[k] for k in ("wcid", "boss", "done", "closed", "door_was", "heard", "look",
                                                     "reset", "name") if k in rec})
    for k in NEW_KEYS:
        if not keep.get(k) or not (then.way and then.kind == CLICK):
            keep.pop(k, None)
    if then.way and then.kind == CLICK and keep.get("look") is not None:
        keep["pick"] = (OWN, int(keep["look"]))          # the door its look is taken from; "wcid" is the door made
    elif then.way and keep.get("wcid") is not None:
        keep["pick"] = (OWN, int(keep["wcid"]))
    d.made_by[ender]["values"] = dict(v, then=keep)
    d._applied = None
    return said or ["Credit and the way on: nothing to change."]
