"""What a creature of a scripted fight does, and when: the "when" list of the Scripted fight tab's
"In order" view (piece 4 of the scripted fight rebuild; started on the user's word "go").
No Qt here; the list's widgets are `panels/encounters/fightwhen.py`.

**The list is the creature's own emote sets, read every time** (`read`), never a record kept
beside them: a when is one emote set of one of five categories whose every action is one of
the kinds of row (`KINDS`); anything else is left exactly as it is and said in one line ("Also has
emotes this list does not show", `Reading.others`). Writing a when (`add_row`, `edit_row`,
`remove_row`, `remove_when`, `set_often`, `set_band`, each run as one step of the draft with
`Draft.apply`, so Undo takes it back) changes that one set and no other: the others keep their
dicts, so they write back byte for byte. Where today's builder already writes the same thing - a
row added to "When it dies", always, after 0 s, as a room message, a signal or an event stopped,
on a creature with no other death set - the row goes through that very step (`templates.call`
with "death_say", "death_send" or "death_stop_event", as "+ Add" runs it), so the bytes are its
bytes. Every other row is made with the builder's own `draft.action` and `draft.emote_set`, as
every template makes its actions: no second emote writer.

**Machinery is never shown.** A creature under a wave carries the two reports its coordinator
counts ("Generation: LocalSignal <Name>Spawned", "Death: LocalSignal <Name>Killed", `waves.sync`).
Those actions are held back (`machinery`): never a row, never removed, never moved; a set that
holds nothing else is no when, and an "always" when added for its occasion joins it (as
`draft.add_actions` would), so the creature still has one set for that occasion. "A chance" is
refused on a when that holds them: ACE runs one set an occasion (below), so a chance would
sometimes run instead of the report, or take the report with it.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under
`Source/ACE.Server/`, `EmoteManager.cs` under `WorldObjects/Managers/`):

* **Which set runs.** `GetEmoteSet` (`EmoteManager.cs:1513-1555`) takes the sets of the category,
  rolls once in [0, 1) (`:1549`; `ACE.Common/ThreadSafeRandom.cs:17-21`), keeps those whose
  probability is above the roll, lowest first, and takes the first (`:1550, 1554`). So **one set
  runs an occasion**, never two: sets for one occasion are alternatives, each running with its own
  probability less the next lower one's, and with an "always" (1) beside a 30% one, "always" runs
  70% of the time (`emoterules.chances`, reused). That is what "a chance" means here, and the form
  and Problems say it (`truth`, `problems`).
* **"It appears"** (Generation, 9): run as the creature enters the world, only when a generator
  made it (`WorldObject.cs:712-717, 730-731`; `EmoteManager.cs:1934-1937`), for no one: no target,
  so no Tell.
* **"Its health is between A and B"** (WoundedTaunt, 15): `OnDamage(attacker)`
  (`EmoteManager.cs:1984-1987`) is called for a player's melee or missile hit (`Player_Combat.cs:184`),
  a player's war spell (`SpellProjectile.cs:851`; another creature's bolt calls it with no one),
  a player's damage over time while the creature lives (`EnchantmentManager.cs:1415-1428`) and any
  caster's harm or drain spell (`WorldObject_Magic.cs:578, 596, 870, 885`). Only the sets whose
  min_Health <= its health <= max_Health are rolled (`EmoteManager.cs:1541-1545`), health as a
  fraction, Current / Max (`Entity/CreatureVital.cs:178`): A and B are written as A/100 and B/100.
  It runs on each such hit in the band, or **once** (below). The target is the attacker.
* **"Once"**. Written as two sets: the WoundedTaunt set in the band holds one action, InqMyQuestSolves
  "<Stem>Mark<N>" at least 1 (no top), and a QuestFailure set of that very name holds StampMyQuest "<Stem>Mark<N>"
  and then the rows. InqMyQuestSolves and StampMyQuest are "My" quests, always the creature's own
  (`GetQuestTarget`, `EmoteManager.cs:1864-1880`); InqMyQuestSolves passes when the count is at least min, a blank
  max none (`:667-677`, `Managers/QuestManager.cs:508-524`), and runs the QuestSuccess or QuestFailure set named for
  the whole message, nested (`:676`, `ExecuteEmoteSet(..., true)`; the name match, case ignored, `:1527`), which a busy
  creature does not skip (`:1585`, `IsBusy && !nested`). With no mark yet the count is 0, so the QuestFailure set runs;
  its StampMyQuest makes the mark (`:1266-1279`; `QuestManager.cs:485-489, 173-200`, a creature's quests kept in
  memory, `runtimeQuests` `:34, 136-170`, so they go when it is made again). The Inq row has no wait and is first,
  and a set's rows with no wait run at once, one after the other in the same call (`Enqueue` `:1594-1645`, `DoEnqueue`
  `:1647-1670`; the Inq returns no wait), so the mark is made before any later hit is taken. From then on the Inq passes and runs the
  QuestSuccess set of that name, of which there is none, so nothing (`:1560-1566`). A hit that comes while the
  creature is busy with another set is skipped whole (`:1585`), so the mark is not made and the next hit in the band
  asks again. A chance on the WoundedTaunt set is rolled on each hit as before, until it wins once.
  **What cannot be promised**, said under the pick: a creature busy on every hit below the mark never runs it; /smite
  kills with no hit (`Creature_Death.cs:146-159`: `Die` or `TakeDamage`, neither calls `OnDamage`;
  `Command/Handlers/AdminCommands.cs:701-720`); a band with a floor can be jumped by one blow, so "once" offers "when its
  health falls below A%" (a band from 0 to A). Two such marks overlap below the lower: the set first in the file
  wins every tie (`:1550, 1554`, `OrderBy` keeps their order; `emoterules.chances`), so the lower mark's set is put
  before every "once" set with a higher mark (`_place`), and one blow past both runs only the lower.
* **"It attacks"** (Taunt, 14; piece 5): a monster's attack ends with `EmoteManager.OnAttack(AttackTarget)`
  (`Monster_Combat.cs:268`, after the melee, missile or magic attack of `:255-266`; `EmoteManager.cs:1979-1982`),
  the target the one attacked, so a Tell reaches it only when that is a player. "One of these, by chance" on it is
  `fightchance.py`.
* **"It kills a player"** (KillTaunt, 16): a player's death calls `OnKill` on the last damager
  (`Player_Death.cs:44-47`; `EmoteManager.cs:2014-2017`); the target is the player killed.
* **"It dies"** (Death, 3): run as it dies (`Creature_Death.cs:125`; `EmoteManager.cs:1999-2009`),
  even while busy (`:2004`), the target the last damager, or a pet's owner (`:2006`). **ACE rolls
  twice for a death**: `OnDeath` asks `GetEmoteSet` once only to see whether any set beats a roll
  (`:2001`) and `ExecuteEmoteSet` rolls again to pick (`:2008`, `:1562`), so a death set at 50%
  alone runs 25% of the time (with an "always" set present the first roll always passes).
* **One at a time.** A creature running a set starts no other (`EmoteManager.cs:1585`): it stays
  busy until its last row (and that row's wait) is done (`:1665-1690`); a when that comes meanwhile
  is skipped, a death excepted (above).
* **"after N s"**: an action's Delay is waited before it runs, counted from the row before it
  (`EmoteManager.cs:1624-1636`, "pre-delay for current emote"); rows run in their `order`
  (`ACE.Database/Adapter/WeenieConverter.cs:191`). A set with no action throws when run
  (`EmoteManager.cs:1606`, `ElementAt`): a when with no row is never written (it stays in the view
  and Problems says so).
* **The rows**: a room message is LocalBroadcast (17), sent to every player the creature is known
  to (`EmoteManager.cs:849-853`, `WorldObject_Networking.cs:1420-1445`); a line said aloud is Say (8),
  extent 0, heard within 96 m (`EmoteManager.cs:1118-1131`, `WorldObject.cs:1019`); a Tell (10) goes
  to the target only when it is a player (`EmoteManager.cs:33, 1372-1379`), so it is offered only
  where ACE gives one, and the row says who; an effect on itself is PhysScript (7), played on the
  creature, extent its speed, 1 (`EmoteManager.cs:1088-1091`, `WorldObject.cs:696-699`), from the
  list today's "plays an effect" step offers; an event started or stopped is StartEvent (23) or
  StopEvent (24) (`EmoteManager.cs:1288-1296`; an event the server lacks does nothing,
  `Managers/EventManager.cs:42-69, 71-83`); a signal is LocalSignal (88), heard on the landblock by
  every listener in its own radius but the sender (`EmoteManager.cs:855-861`,
  `Entity/Landblock.cs:986-1000`).

**More occasions and rows**. Read in ACE at 7aab12b:

* **"It is hit"** (HIT): WoundedTaunt with the band 0 to 1, every hit `OnDamage` is called for (above). A WoundedTaunt
  set with no band never runs: `GetEmoteSet` keeps those with `Health.Percent >= MinHealth && <= MaxHealth`
  (`EmoteManager.cs:1541-1545`), MinHealth and MaxHealth `float?` (`ACE.Entity/Models/PropertiesEmote.cs:22-23`), and a
  comparison with a null is false, so a set with either left empty is never picked. So "it is hit" is written as the
  whole band, 0 to 1, and a band of exactly 0 to 1 (not "once") reads back as it. It is rolled with every band the hit
  falls in, one set running (`:1549-1554`).
* **"It is hit critically"** (CRIT, ReceiveCritical 20): `OnReceiveCritical(attacker)` (`EmoteManager.cs:1989-1992`),
  called by a player's critical melee or missile hit (`Player_Combat.cs:184-187`) and a player's critical war spell
  (`SpellProjectile.cs:851-854`), each **straight after** `OnDamage`; the drain and harm calls are commented out
  (`WorldObject_Magic.cs:598, 887`). The target is the player. So the band's set is asked first on the same hit, and
  when it runs with a wait the creature is busy and the critical is skipped (`:1585`).
* **"On its heartbeat"** (BEAT, HeartBeat 5): `EmoteManager.HeartBeat` from the creature's tick (`Creature_Tick.cs:35`),
  every HeartbeatInterval, 5 s when unset (`WorldObject_Tick.cs:49-50, 58, 109`), and **not while it is awake**
  (`EmoteManager.cs:1905-1914`): awake from `WakeUp` (`Monster_Awareness.cs:29-39`, a player in sight) until `Sleep`
  (`:45-60`, it gives up and rests). A set with no Style or Substyle matches every stance (`:1533-1539`). No target.
* **"It hears a signal"** (HEARS, ReceiveLocalSignal 37): `OnLocalSignal(emitter, message)` (`EmoteManager.cs:2056-2059`),
  the set whose quest is the signal's name, case ignored (`:1525-1526`), sent on the landblock to every object with
  HearLocalSignals within its own HearLocalSignalsRadius but the sender (`Entity/Landblock.cs:986-1000`); the target is
  the sender, not a player, so no Tell; skipped while busy (`:1585`). Writing one sets HearLocalSignals and the
  radius as "On hearing a signal, ..." does (`templates.hear`), and a row it already writes goes through its step.
* **A motion** (Motion 5, `EmoteManager.cs:880-975`): skipped when its landblock is dormant (`:888-889`), when no
  player is within 96 m (`:892-893`, `ClientMaxAnimRange` `:1752`) and while it is moving to something (`:895-896`);
  a set with no Style plays it in the peaceful stance and then stands it at ease (`:956-971`). Its length is waited.
* **A sound** (Sound 9, `:1242-1245`): sent to the players who know it, as a room message is.
* **A spell** (CastSpellInstant 19 at once, `:224-237`; CastSpell 14 with its casting motion, its time waited,
  `:194-222`): cast on the set's target, on itself for a spell cast on oneself, on no one for an untargeted one
  (`GetSpellTarget` `:1890-1901`). The spell by id, named from the index's `spell_names`.
* **"Makes its own rows"** (Generate 72, `:370-374`): one pass of its own generator rows, only when it has some
  (`WorldObject_Generators.cs:29, 657-688`).
* **"Kills itself"** (KillSelf 78, `:843-847`): `Smite(itself)` (`Creature_Death.cs:146-159`): its death as any, kill
  tasks and XP (`:34-56`), its Death set at once with itself as the killer (`:125`), removed when it has fallen
  (`:127-139`), so rows after it with a wait may not run.
* **"Deletes itself"** (DeleteSelf 77, `:314-325`; K218, his "your picks", Dec 19): `WorldObject.DeleteObject`
  (`WorldObject_Decay.cs:152-169`; with a player its target, `FindObject` finds the creature on the landblock and gives
  no owner, `Player_Inventory.cs:515-558`), so straight to `Destroy` (`WorldObject.cs:838-892`): **no death** - no
  `Die`, so no Death set, no corpse, no kill task or XP (all of `Creature_Death.cs`, never called). What it wears or
  carries is destroyed with it (`:856-866`). Its generator is told Destruction (`:880-881`,
  `WorldObject_Generators.cs:564-569`), which frees its place and starts the generator's delay as a death does
  (`Entity/GeneratorProfile.cs:527-563`: a row whose WhenCreate is Destruction, PickUp or unset all take it). **A wave's
  coordinator never hears it**: the wave counts a death by the creature's own Death set's report (`waves.sync`), and no
  Death set runs, so the wave never counts it dead; likewise a boss whose death signal ends the fight, or a counter
  counting its death (`fightall.py`): Problems warns (`deletes_problems`). It leaves the landblock at once
  (`Entity/Landblock.cs:941-970`, `CurrentLandblock = null`), so **rows after it**: one with a wait is thrown away
  (its action is queued on an object destroyed and off its landblock, `WorldObject_Tick.cs:146-152`); one with no wait
  runs with no landblock, so a room message or a line aloud reaches no one (`WorldObject_Networking.cs:1378-1380`) and
  a signal is not sent (`EmoteManager.cs:854-860`); only a message to the whole server still goes.
* **A message to the whole server** (WorldBroadcast 16, `:1492-1497`): every player on the server.

Left out, for want of ACE: **"it teleports"**. TeleportSelf does nothing in ACE (its case is empty, `:1339-1343`);
Move and MoveHome walk (`:978-1042`, relative to its home, or home), MoveToPos walks to a point (`:1044-1068`): none
moves it at once. Nothing here offers them.

the words; a when with no row is the view's alone until a row
is added; the first row of a new "always" when for an occasion whose only set is machinery joins
that set; two whens on one occasion are allowed and warned of, never merged. Of "once": picking it makes the band
"falls below" its second number (a band from 0), and "each hit" picked again keeps that band; the mark's name
"<Stem>Mark<N>", N the first a creature's sets do not use; a once read from its files with a floor shows both numbers
and Problems says a blow can jump it.
"""
from dataclasses import dataclass, field

from ..propmeta import ENUMS
from ..weenie import emoterules as ER
from . import draft as D
from . import fightall as FA
from . import fightsignals as FS
from . import model as M
from . import templates as tm

_EC, _ET = ENUMS["EmoteCategory"], ENUMS["EmoteType"]
APPEARS, BAND, ATTACKS, KILLS, DIES = "appears", "band", "attacks", "kills", "dies"
HIT, CRIT, BEAT, HEARS = "hit", "crit", "beat", "hears"          # more occasions (module docstring)
OCCASIONS = (APPEARS, HIT, BAND, CRIT, ATTACKS, KILLS, HEARS, BEAT, DIES)
BANDED = (BAND, HIT)            # written as a WoundedTaunt band: "it is hit" is the band 0 to 1
CATEGORY = {APPEARS: _EC["Generation"], BAND: _EC["WoundedTaunt"], ATTACKS: _EC["Taunt"], KILLS: _EC["KillTaunt"],
            DIES: _EC["Death"], HIT: _EC["WoundedTaunt"], CRIT: _EC["ReceiveCritical"], BEAT: _EC["HeartBeat"],
            HEARS: _EC["ReceiveLocalSignal"]}
OCCASION_OF = {v: k for k, v in CATEGORY.items() if k != HIT}     # a WoundedTaunt set is a band, 0 to 1 "it is hit"
MENU = {APPEARS: "it appears", BAND: "its health is between A and B", ATTACKS: "it attacks", KILLS: "it kills a player",
        DIES: "it dies", HIT: "it is hit (every hit)", CRIT: "it is hit critically",
        BEAT: "on its heartbeat, only while it is not fighting", HEARS: "it hears a signal"}
HEAD = {APPEARS: "When it appears", BAND: "When its health is between {low:g} and {high:g}%",
        ATTACKS: "When it attacks", KILLS: "When it kills a player", DIES: "When it dies", HIT: "When it is hit",
        CRIT: "When it is hit critically", BEAT: "On its heartbeat, while not fighting",
        HEARS: "When it hears {signal}"}

ROOM, ALOUD, TELL, EFFECT, START, STOP, SIGNAL = "room", "aloud", "tell", "effect", "start", "stop", "signal"
MOTION, SOUND, SPELL, CAST, GENERATE, KILL, WORLD = "motion", "sound", "spell", "cast", "generate", "kill", "world"
DELETE = "delete"               # "it deletes itself" (DeleteSelf): gone with no death (module docstring)
KINDS = (ROOM, ALOUD, TELL, EFFECT, START, STOP, SIGNAL, MOTION, SOUND, SPELL, CAST, GENERATE, KILL, DELETE, WORLD)
NO_VALUE = (GENERATE, KILL, DELETE)     # a row with nothing to type
SPELLS = (SPELL, CAST)
TYPE = {ROOM: _ET["LocalBroadcast"], ALOUD: _ET["Say"], TELL: _ET["Tell"], EFFECT: _ET["PhysScript"],
        START: _ET["StartEvent"], STOP: _ET["StopEvent"], SIGNAL: _ET["LocalSignal"], MOTION: _ET["Motion"],
        SOUND: _ET["Sound"], SPELL: _ET["CastSpellInstant"], CAST: _ET["CastSpell"], GENERATE: _ET["Generate"],
        KILL: _ET["KillSelf"], DELETE: _ET["DeleteSelf"], WORLD: _ET["WorldBroadcast"]}
KIND_OF = {v: k for k, v in TYPE.items()}
ROW_MENU = {ROOM: "a room message (all who can see it)", ALOUD: "a line said aloud", TELL: "a Tell to the player",
            EFFECT: "an effect on itself", START: "an event started", STOP: "an event stopped",
            SIGNAL: "a signal sent", MOTION: "a motion it plays", SOUND: "a sound", SPELL: "a spell cast at once",
            CAST: "a spell cast with its casting motion", GENERATE: "makes its own rows again (one pass)",
            KILL: "it kills itself", DELETE: "it deletes itself (gone, with no death)",
            WORLD: "a message to the whole server"}
ROW_SHORT = {ROOM: "a room message", ALOUD: "a line aloud", TELL: "a Tell", EFFECT: "an effect on itself",
             START: "starts", STOP: "stops", SIGNAL: "sends", MOTION: "plays", SOUND: "the sound", SPELL: "casts",
             CAST: "casts", GENERATE: "makes its rows again", KILL: "kills itself", DELETE: "deletes itself",
             WORLD: "tells the server"}
# who a Tell reaches: the emote's target, only where ACE gives one (module docstring)
TELL_WHO = {BAND: "the player whose hit it was", ATTACKS: "the player it attacked (no one when it attacks a pet)",
            KILLS: "the player it killed",
            DIES: "the player who struck the last blow (a pet's owner, for a pet)",
            HIT: "the player whose hit it was", CRIT: "the player whose critical hit it was"}
# whom a spell is cast at: the set's target (`GetSpellTarget`, module docstring); None: no target
SPELL_ON = {APPEARS: None, BEAT: None, HEARS: "whatever sent the signal", BAND: "the one whose hit it was",
            HIT: "the one whose hit it was", CRIT: "the player whose critical hit it was",
            ATTACKS: "the one it attacks", KILLS: "the player it killed", DIES: "the last to strike it"}
EFFECTS = next(p.choices for p in tm.BY_KEY["hear_effect"].params if p.key == "script")
_PLAY = {v: k for k, v in ENUMS["PlayScript"].items()}
MOTIONS = tuple(n for n, v in ENUMS["MotionCommand"].items() if v)
SOUNDS = tuple(n for n, v in ENUMS["Sound"].items() if v)
_MOTION = {v: k for k, v in ENUMS["MotionCommand"].items() if v}
_SOUND = {v: k for k, v in ENUMS["Sound"].items() if v}
# a row the builder's own step writes the same: (occasion, kind) -> (template, its value's key)
SAME_STEP = {(DIES, ROOM): ("death_say", "text"), (DIES, SIGNAL): ("death_send", "signal"),
             (DIES, STOP): ("death_stop_event", "event"), (DIES, GENERATE): ("death_generate", None),
             (HEARS, ROOM): ("hear_say", "text"), (HEARS, EFFECT): ("hear_effect", "script"),
             (HEARS, START): ("hear_start_event", "event"), (HEARS, STOP): ("hear_stop_event", "event"),
             (HEARS, SIGNAL): ("hear_pass", "send")}
ALWAYS = 1
CHANCE_HELD = ("Its {occasion} tells the wave's coordinator, which counts on it every time: ACE runs one set "
               "an occasion, so this when runs every time.")
EMPTY = "{name}: \"{head}\" has no rows yet: nothing is written for it until it has one."
BAND_BAD = "{name}: \"{head}\" never runs: its first number must be below its second."
ONE_RUNS = ("{name}: {n} sets for \"{head}\" - ACE runs only one of them each time, the lowest chance that beats "
            "one roll: {shares}.")
DEATH_TWICE = ("{name}: \"When it dies\" at {p:g}% runs about {eff:g}% of deaths: ACE rolls once to see whether "
               "any death set runs and again to pick it.")
BANDS_MEET = ("{name}: the health bands {a} and {b} overlap: between {lo:g} and {hi:g}% only one of them runs on "
              "each hit.")
# a row sending a signal the fight's own machinery counts or ends on
COUNTS_KILLED = ("the signal the wave's coordinator counts its creatures' deaths by: each time it is sent the wave "
                 "counts one more dead, with none dead")
COUNTS_SPAWNED = ("the signal the wave's coordinator counts its creatures' appearances by: each time it is sent the "
                  "wave counts one more alive that is not there")
WAVES_END = ("the waves' end, sent when the last wave is dead: sending it does what the last wave's death does "
             "(the boss comes, or the fight ends)")
BOSS_DEAD = "the boss's death signal, which ends the fight: sending it ends the fight with the boss alive"
SENDS_KEY = "{name}: \"{head}\", row {n} sends \"{signal}\", {what}."
BELOW = "When its health falls below {high:g}%"
ONCE, EACH = "once", "each hit in the band"
ONCE_WORDS = ("Once: on the first hit that leaves it below the mark while it is free. Not promised: a creature busy on "
              "every such hit never runs it; /smite kills with no hit, so it is skipped; one blow past two marks "
              "runs only the lower.")
ONCE_FLOOR = ("{name}: \"{head}\" runs once, on a hit that leaves its health in the band: one blow from above it to "
              "below it skips it, and it may never run. \"Falls below\" has no floor.")
ONCE_HIDDEN = ("{name}: \"{a}\" is before \"{b}\" in its file: once it has run it still takes every hit below "
               "{hi:g}%, so \"{b}\" never runs. Change either's number to put them in order.")
QUEST_SUCCESS = _EC["QuestSuccess"]
HIT_WORDS = ("Every hit that hurts it: a player's blow, arrow or war spell, a player's damage over time, any caster's "
             "harm or drain. Rolled with every health band the hit falls in: one of them runs.")
CRIT_WORDS = ("A player's critical blow, arrow or war spell. Its health band is asked first on the same hit: when one "
              "runs with a wait, it is busy and this is skipped.")
BEAT_WORDS = ("Every {n:g} s (its HeartbeatInterval), and only while it is not fighting: from the moment it sees "
              "someone to fight until it gives up and rests again, ACE runs nothing here. A chance is rolled each "
              "heartbeat.")
HEARS_WORDS = ("Heard on its landblock within {r} m of it, from anything but itself; skipped while another when is "
               "running.")
MOTION_WORDS = ("Played only with a player within 96 m and not while it is running to something; as at peace, then "
                "it stands at ease. Its length is waited.")
SPELL_WORDS = "Cast at {who}; a spell cast on oneself lands on itself, one with no target is cast at no one."
SPELL_NONE = "ACE gives this occasion no target: a spell cast on oneself lands on itself; any other is cast at no one."
GENERATE_WORDS = "One more pass over its own rows: {what}. Never more than its MaxGeneratedObjects alive."
GENERATE_NONE = "It has no rows of its own yet, so this makes nothing."
KILL_WORDS = ("It dies as if killed (kill tasks, XP, its Death set at once with itself the killer); it is gone once it "
              "has fallen, so rows after this with a wait may not run.")
DELETE_WORDS = ("Gone at once, with no death: no \"When it dies\", no corpse, no kill task or XP. Its generator's place "
                "for it is freed, as after a death. A wave never counts it dead. Rows after this: one with a "
                "wait never runs; one with none reaches no one (a message to the whole server excepted).")
DELETES_COUNTED = ("{name}: \"{head}\" deletes it, with no death: {what} never hears it die, so {end}.")
COUNTED_WHAT = ("what counts it (a wave or a count)", "it is never counted dead and what waits on the count never comes")
ENDS_WHAT = ("the fight, which ends on its death,", "the fight never ends by it")
WORLD_WORDS = "Every player on the server sees it, wherever they are."
NOT_HEARING = "{name}: \"{head}\" never runs: it does not hear signals (HearLocalSignals is off)."
NO_ROWS_GEN = "{name}: \"{head}\" makes its own rows, but it has none: nothing is made."
BUSY = ("One when runs at a time: one that comes while another's rows are still running (their waits too) is "
        "skipped; a death still runs.")


@dataclass
class Row:
    kind: str
    value: str                  # the message, the effect's name, the event or the signal
    after: float = 0.0          # seconds before it, after the row before
    action: dict = None         # the action read (None for a row not written yet)


@dataclass
class When:
    occasion: str
    probability: float = ALWAYS
    low: float = None           # BAND: percents
    high: float = None
    rows: list = field(default_factory=list)
    index: int = None           # its set in the weenie's emotes (None: not written yet)
    held: int = 0               # machinery actions in its set, never shown
    once: bool = False          # BAND: once, its rows in the QuestFailure set `twin` behind the mark (module docstring)
    mark: str = None
    twin: int = None
    signal: str = None          # HEARS: the signal it hears (its set's quest)

    @property
    def rows_at(self):
        """The index of the set holding its rows."""
        return self.twin if self.once else self.index

    @property
    def always(self):
        return self.probability >= 1

    def head(self):
        if self.once and not self.low:
            return BELOW.format(high=self.high or 0)
        return HEAD[self.occasion].format(low=self.low or 0, high=self.high or 0, signal=self.signal or "")


@dataclass
class Reading:
    whens: list = field(default_factory=list)
    others: list = field(default_factory=list)     # indexes of the sets the list does not show
    adopt: dict = field(default_factory=dict)      # occasion -> index of a set holding machinery alone


def machinery(made):
    """{(category, signal key)} of the actions no list shows: every waves coordinator's two reports
    (`waves.sync`), from the template records (`Draft.made_by`, `links.load_made`)."""
    out = set()
    for rec in (made or {}).values():
        if isinstance(rec, dict) and rec.get("template") == "waves" and rec.get("role") == "coordinator":
            if rec.get("spawned"):
                out.add((CATEGORY[APPEARS], M.signal_key(rec["spawned"])))
            if rec.get("killed"):
                out.add((CATEGORY[DIES], M.signal_key(rec["killed"])))
    return frozenset(out | FA.machinery(made))         # the bosses' deaths a counter counts (`fightall.py`)


def _held(category, a, mach):
    return a.get("type") == TYPE[SIGNAL] and (category, M.signal_key(a.get("message") or "")) in mach


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _run_order(actions):
    return sorted(actions, key=lambda a: (a.get("order") is None, a.get("order") or 0))


def _value(kind, a):
    """The row's value as the list shows it, or None when the action is not in the shape this list writes."""
    if kind == EFFECT:
        return _PLAY.get(a.get("p_Script"))
    if kind == MOTION:
        return _MOTION.get(a.get("motion"))
    if kind == SOUND:
        return _SOUND.get(a.get("sound"))
    if kind in SPELLS:
        sid = a.get("spell_Id")
        return str(sid) if _num(sid) and sid > 0 else None
    if kind in NO_VALUE:
        return "" if a.get("message") in (None, "") else None
    m = a.get("message")
    return m if isinstance(m, str) and m.strip() else None


def _when_of(i, es, mach):
    """The when a set is, or None when the list cannot show it; (None, True) for machinery alone."""
    f = es.fields
    occ = OCCASION_OF.get(f.get("category"))
    if occ is None or not es.actions:
        return None
    if any(f.get(k) not in (None, "") for k in ("style", "substyle", "vendor_Type", "weenie_Class_Id")):
        return None
    quest = f.get("quest")
    if occ == HEARS:                                # the signal heard is its quest
        if not isinstance(quest, str) or not quest.strip():
            return None
    elif quest not in (None, ""):
        return None
    lo, hi = f.get("min_Health"), f.get("max_Health")
    if occ == BAND:
        if not (_num(lo) and _num(hi)):
            return None
        if lo == 0 and hi == 1:                     # the whole band: "it is hit" (module docstring)
            occ = HIT
    elif lo is not None or hi is not None:
        return None
    p = f.get("probability")
    if not _num(p) or p <= 0:
        return None
    rows, held = [], 0
    for a in _run_order(es.actions):
        if _held(f["category"], a, mach):
            held += 1
            continue
        kind = KIND_OF.get(a.get("type"))
        if kind is None or (kind == TELL and occ not in TELL_WHO):
            return None
        v = _value(kind, a)
        d = a.get("delay") or 0
        if v is None or not _num(d) or d < 0:
            return None
        rows.append(Row(kind, v, float(d), a))
    band = occ in BANDED
    return When(occ, p, round(lo * 100, 4) if band else None, round(hi * 100, 4) if band else None,
                rows, i, held, signal=quest if occ == HEARS else None)


def read(w, mach=frozenset()):
    """The creature's whens (`Reading`), in the order of its sets."""
    out = Reading()
    onces = _onces(w)
    twins = {x.twin for x in onces.values()}
    for i, es in enumerate(w.emotes if w is not None else ()):
        if i in twins:
            continue
        got = onces.get(i) or _when_of(i, es, mach)
        if got is None:
            out.others.append(i)
        elif not got.rows:
            if got.always:
                out.adopt.setdefault(got.occasion, i)
        else:
            out.whens.append(got)
    return out


# ---- "once": a band's set asking its mark, its rows behind it (module docstring) -----------------

def _blank(f, *keys):
    return all(f.get(k) in (None, "") for k in keys)


def _onces(w):
    """{index of the WoundedTaunt set: When} of every "once" the creature has, read exactly as `_once_sets` writes it:
    anything else about either set (another row in the ask, a QuestSuccess set of the mark, a second set of its name)
    and it is not one, and both stay sets the list cannot show."""
    out = {}
    emotes = w.emotes if w is not None else ()
    for i, es in enumerate(emotes):
        f = es.fields
        if f.get("category") != CATEGORY[BAND] or len(es.actions) != 1:
            continue
        if not _blank(f, "quest", "style", "substyle", "vendor_Type", "weenie_Class_Id"):
            continue
        lo, hi, p = f.get("min_Health"), f.get("max_Health"), f.get("probability")
        a = es.actions[0]
        mark = a.get("message")
        if (not (_num(lo) and _num(hi) and _num(p)) or p <= 0 or a.get("type") != M.INQ_MY_SOLVES
                or not isinstance(mark, str) or not mark.strip() or a.get("min") != 1 or a.get("max") is not None
                or (a.get("delay") or 0) != 0):
            continue
        named = [j for j, x in enumerate(emotes) if M.signal_key(x.fields.get("quest") or "") == M.signal_key(mark)
                 and x.fields.get("category") in (M.QUEST_FAIL, QUEST_SUCCESS)]
        if len(named) != 1 or emotes[named[0]].fields.get("category") != M.QUEST_FAIL:
            continue
        j = named[0]
        t = emotes[j]
        g = t.fields
        if (g.get("quest") != mark or not _num(g.get("probability")) or g["probability"] < 1
                or not _blank(g, "style", "substyle", "vendor_Type", "weenie_Class_Id", "min_Health", "max_Health")):
            continue
        acts = _run_order(t.actions)
        if (len(acts) < 2 or acts[0].get("type") != M.STAMP_MY_QUEST or acts[0].get("message") != mark
                or (acts[0].get("delay") or 0) != 0):
            continue
        rows = []
        for x in acts[1:]:
            kind = KIND_OF.get(x.get("type"))
            v = _value(kind, x) if kind else None
            d = x.get("delay") or 0
            if v is None or not _num(d) or d < 0:
                break
            rows.append(Row(kind, v, float(d), x))
        else:
            out[i] = When(BAND, p, round(lo * 100, 4), round(hi * 100, 4), rows, i, 0, True, mark, j)
    return out


def fresh_mark(w, stem=""):
    """"<Stem>Mark<N>", N the first no set's name or action of the creature uses (case ignored, as ACE matches)."""
    stem = stem or (w.class_name or "").split("-", 1)[-1]
    used = {M.signal_key(es.fields.get("quest") or "") for es in w.emotes}
    used |= {M.signal_key(a.get("message")) for es in w.emotes for a in es.actions if isinstance(a.get("message"), str)}
    n = 1
    while M.signal_key(f"{stem}Mark{n}") in used:
        n += 1
    return f"{stem}Mark{n}"


def _once_sets(w, es, mark, rows):
    """`es` (a band's set) made to ask `mark`, and the QuestFailure set holding the stamp and then `rows` (actions)."""
    es.actions = [D.action(0, M.INQ_MY_SOLVES, message=mark, min=1)]
    twin = D.emote_set(w, M.QUEST_FAIL, mark, ALWAYS)
    twin.actions = [D.action(0, M.STAMP_MY_QUEST, message=mark)] + [dict(a, order=k) for k, a in enumerate(rows, 1)]
    return twin


def _place(w, es):
    """Put the "once" set `es` before every other "once" set with a higher mark and after every one with a lower (the
    first of a tie wins: module docstring); where it is when that holds already. Only its own place changes."""
    onces = _onces(w)
    mine = w.emotes.index(es)
    hi = es.fields["max_Health"]
    higher = [i for i in onces if i != mine and w.emotes[i].fields["max_Health"] > hi]
    lower = [i for i in onces if i != mine and w.emotes[i].fields["max_Health"] <= hi]
    if all(i > mine for i in higher) and all(i < mine for i in lower):
        return
    rest = [x for x in w.emotes if x is not es]
    at = rest.index(w.emotes[min(higher)]) if higher else rest.index(w.emotes[max(lower)]) + 1
    w.emotes = rest[:at] + [es] + rest[at:]


def once_problems(w, name):
    """[words] of what "once" whens get wrong: a floor a blow can jump, and one hiding another (module docstring)."""
    out = []
    onces = sorted(_onces(w).values(), key=lambda x: x.index)
    for wh in onces:
        if wh.low:
            out.append(ONCE_FLOOR.format(name=name, head=wh.head()))
    for k, a in enumerate(onces):
        for b in onces[k + 1:]:
            if a.high > b.high and a.low <= b.high and b.low <= a.high:
                out.append(ONCE_HIDDEN.format(name=name, a=a.head(), b=b.head(), hi=b.high))
    return out


def set_once(d, wcid, index, once, stem="", mach=frozenset()):
    """The band at `index` made "once" (its band from 0 to its second number, its rows behind a new mark) or "each
    hit in the band" (its rows back in its own set, the mark's set gone, the band kept)."""
    w, got = _the(d, wcid, index, mach)
    if got.occasion != BAND:
        raise ValueError(f"{d.label(wcid)}: that when has no health band.")
    if bool(once) == got.once:
        return []
    es = w.emotes[index]
    if once:
        mark = fresh_mark(w, stem)
        twin = _once_sets(w, es, mark, [r.action for r in got.rows])
        es.fields["min_Health"] = 0.0
        w.emotes.append(twin)
        _place(w, es)
        return [f"{d.label(wcid)}: now once, when its health falls below {got.high:g}% (its mark \"{mark}\")."]
    twin = w.emotes[got.twin]
    es.actions = [dict(r.action, order=k) for k, r in enumerate(got.rows)]
    w.emotes = [x for x in w.emotes if x is not twin]
    return [f"{d.label(wcid)}: \"{got.head()}\" now each hit in the band."]


def summary(when, hot=None, spell=None):
    """Its line when folded: "always · a room message, a line aloud 2 s later; stops X". `hot`: the words of a signal
    row that is a Hot Spot row, else None (`fighthotspots.words`); `spell`: a spell's name by its id, else None."""
    each = (ONCE if when.once else EACH) if when.occasion == BAND else None
    often = each or "always"
    if not when.always:
        often = f"{_pct(when.probability):g}% chance" + (f", {each}" if each else "")
    parts = []
    for r in when.rows:
        words = ROW_SHORT[r.kind]
        if r.kind in (START, STOP, SIGNAL):
            words = (hot(r.value) if hot and r.kind == SIGNAL else None) or f"{words} {r.value}"
        elif r.kind == ALOUD:
            words = f"says aloud \"{r.value}\""
        elif r.kind == WORLD:
            words = f"tells the server \"{r.value}\""
        elif r.kind in (MOTION, SOUND):
            words = f"{words} {r.value}"
        elif r.kind in SPELLS:
            words = f"{words} {(spell(int(r.value)) if spell else None) or 'spell ' + r.value}"
        if r.after:
            words += f" {r.after:g} s later"
        parts.append(words)
    return f"{often} \u00b7 {', '.join(parts) if parts else 'no rows yet'}"


def _pct(p):
    return round(float(p) * 100, 2)


# ---- what ACE will do with them -------------------------------------------------------------

def _rivals(w, es):
    """The sets rolled with this one on its occasion (it too): same category, no quest; for a band
    those whose band meets it."""
    f = es.fields
    out = []
    for i, x in enumerate(w.emotes):
        g = x.fields
        if (g.get("category") != f.get("category") or not x.actions
                or M.signal_key(g.get("quest") or "") != M.signal_key(f.get("quest") or "")):
            continue                                # a signal's sets: those of its name (module docstring)
        if OCCASION_OF.get(f.get("category")) == BAND:
            if not (_num(g.get("min_Health")) and _num(g.get("max_Health"))):
                continue
            if g["min_Health"] > f["max_Health"] or g["max_Health"] < f["min_Health"]:
                continue
        out.append((i, x))
    return out


def share(w, index):
    """How often the set at `index` really runs on its occasion, 0 to 1 (module docstring)."""
    es = w.emotes[index]
    group = _rivals(w, es)
    got, _none = ER.chances(group)
    c = got.get(index)
    eff = c.effective if c is not None else 0.0
    if es.fields.get("category") == CATEGORY[DIES]:
        top = max((min(1.0, float(x.fields.get("probability") or 0)) for _i, x in group), default=0.0)
        eff *= top
    return eff


def truth(w, when):
    """One line when what runs differs from what is written, else ""."""
    if when.index is None or when.index >= len(w.emotes):
        return ""
    eff = share(w, when.index)
    want = min(1.0, float(when.probability))
    if abs(eff - want) < 0.0005:
        return ""
    return f"As written, ACE runs it about {_pct(eff):g}% of the time: see Problems."


def problems(w, name, mach=frozenset()):
    """[words] of what this creature's whens get wrong that ACE will not say (warnings)."""
    out = []
    r = read(w, mach)
    onces = {x.index for x in r.whens if x.once}
    for wh in r.whens:
        if wh.occasion == BAND and not wh.low < wh.high:
            out.append(BAND_BAD.format(name=name, head=wh.head()))
        if wh.occasion == HEARS and not D.get_prop(w, D.INT, M.HEAR):
            out.append(NOT_HEARING.format(name=name, head=wh.head()))
        if any(r_.kind == GENERATE for r_ in wh.rows) and not w.rows(D.GENERATOR):
            out.append(NO_ROWS_GEN.format(name=name, head=wh.head()))
    seen = set()
    for wh in r.whens:
        es = w.emotes[wh.index]
        group = _rivals(w, es)
        key = tuple(i for i, _x in group)
        if key in seen:
            continue
        seen.add(key)
        if wh.occasion in BANDED:
            for i, x in group:
                if (i <= wh.index or x.fields.get("category") != es.fields.get("category")
                        or (i in onces and wh.index in onces)):       # two "once": `once_problems`
                    continue
                f, g = es.fields, x.fields
                lo, hi = max(f["min_Health"], g["min_Health"]), min(f["max_Health"], g["max_Health"])
                out.append(BANDS_MEET.format(name=name, a=_band(f), b=_band(g), lo=lo * 100, hi=hi * 100))
            continue
        if len(group) > 1:
            shares = "; ".join(f"{_said(w, i)} runs {_pct(share(w, i)):g}% of the time" for i, _x in group)
            out.append(ONE_RUNS.format(name=name, n=len(group), head=wh.head(), shares=shares))
        elif wh.occasion == DIES and not wh.always:
            out.append(DEATH_TWICE.format(name=name, p=_pct(wh.probability), eff=_pct(share(w, wh.index))))
    return out + once_problems(w, name)


def key_signals(made, boss=None):
    """{signal key: (name, words)} of the signals the fight's machinery counts or ends on: every waves
    coordinator's two reports, the waves' end, and what the boss's own death sets send (`boss`, its weenie).
    A when's or an outcome's row that sends one is warned of (`sends_problems`, `fightchance.sends_problems`)."""
    out = {}
    # a fight that ends on a count: the count's own "+1"/"-1" rows are not the boss's death signal (the boss sends
    # nothing that ends it then; `fightcount`), so they are left out of the boss's death sends
    ends_up = set()
    for rec in (made or {}).values():
        v = rec.get("values") if isinstance(rec, dict) and rec.get("template") == "count" else None
        if isinstance(v, dict) and v.get("end"):
            ends_up |= {M.signal_key(v[k]) for k in ("up", "down") if isinstance(v.get(k), str) and v[k]}
    if boss is not None:
        for es in boss.emotes:
            if es.fields.get("category") == CATEGORY[DIES]:
                for a in es.actions:
                    m = a.get("message")
                    if (a.get("type") == TYPE[SIGNAL] and isinstance(m, str) and m.strip()
                            and M.signal_key(m) not in ends_up):
                        out[M.signal_key(m)] = (m, BOSS_DEAD)
    for rec in (made or {}).values():
        if not isinstance(rec, dict) or rec.get("template") != "waves":
            continue
        if rec.get("role") == "holder" and (rec.get("values") or {}).get("finished_signal"):
            m = rec["values"]["finished_signal"]
            out[M.signal_key(m)] = (m, WAVES_END)
        if rec.get("role") == "coordinator":
            for k, words in (("spawned", COUNTS_SPAWNED), ("killed", COUNTS_KILLED)):
                if rec.get(k):
                    out[M.signal_key(rec[k])] = (rec[k], words)
    return out


def sends_problems(w, name, keys, mach=frozenset(), boss=False):
    """[words] for each row of this creature's whens that sends a signal of `keys` (`key_signals`); the boss's own
    "When it dies" sending its death signal is how the fight ends, and is not one. A wave creature's own reports
    are machinery, never a row (`machinery`)."""
    out = []
    for wh in read(w, mach).whens:
        for n, r in enumerate(wh.rows, 1):
            got = keys.get(M.signal_key(r.value)) if r.kind == SIGNAL else None
            if got is None or (boss and wh.occasion == DIES and got[1] == BOSS_DEAD):
                continue
            out.append(SENDS_KEY.format(name=name, head=wh.head(), n=n, signal=r.value, what=got[1]))
    return out


def deletes_problems(w, name, mach=frozenset(), counted=False, ends=False):
    """[words] for each when of this creature holding "it deletes itself" when its death is counted or ends the fight:
    `counted` (a wave's step counts it; or its Death set holds machinery, a wave's or a counter's report), `ends` (the
    fight's boss). DeleteSelf runs no Death set, so nothing hears it die (module docstring). A warning, never a refusal:
    a boss replaced by another may mean to go without its end."""
    held = any(es.fields.get("category") == CATEGORY[DIES] and any(_held(CATEGORY[DIES], a, mach) for a in es.actions)
               for es in (w.emotes if w is not None else ()))
    what = ENDS_WHAT if ends else COUNTED_WHAT if (counted or held) else None
    if what is None:
        return []
    return [DELETES_COUNTED.format(name=name, head=wh.head(), what=what[0], end=what[1])
            for wh in read(w, mach).whens if any(r.kind == DELETE for r in wh.rows)]


def _band(f):
    return f"{f['min_Health'] * 100:g} to {f['max_Health'] * 100:g}%"


def _said(w, i):
    p = w.emotes[i].fields.get("probability") or 0
    return "the \"always\" one" if p >= 1 else f"the {_pct(p):g}% one"


# ---- writing: each a step of the draft (`Draft.apply`) -------------------------------------

def _creature(d, wcid):
    if not d.editable(wcid):
        raise ValueError(f"{d.label(wcid)} is not the project's own, so its emotes cannot be changed here.")
    w = d.weenie(wcid)
    if w.type not in M.CREATURE_TYPES:
        raise ValueError(f"{d.label(wcid)} is not a creature.")
    return w


def _the(d, wcid, index, mach):
    """The when at `index`, checked to still be one (the list re-reads after every step)."""
    w = _creature(d, wcid)
    got = None
    if 0 <= index < len(w.emotes):
        got = _onces(w).get(index) or _when_of(index, w.emotes[index], mach)
    if got is None or not got.rows:
        raise ValueError(f"{d.label(wcid)}: that when is not there any more. Nothing was changed.")
    return w, got


def spell_id(text, names=None):
    """A spell's id from what was typed: "2036", "2036 Fuming Acid", or with `names` ({id: name}) the name alone,
    case ignored; raises ValueError in words."""
    t = str(text or "").strip()
    digits = ""
    for c in t:
        if not c.isdigit():
            break
        digits += c
    if digits and int(digits) > 0:
        return int(digits)
    if t and names:
        low = t.lower()
        got = [k for k, v in names.items() if isinstance(v, str) and v.lower() == low]
        if got:
            return min(got)
    raise ValueError("Pick the spell: its number, or its name from the list.")


def check_row(occasion, row):
    """The row checked, its value in the form written; raises ValueError in words."""
    if row.kind not in KINDS:
        raise ValueError(f"There is no row \"{row.kind}\".")
    if row.kind == TELL and occasion not in TELL_WHO:
        raise ValueError(f"ACE gives \"when {MENU.get(occasion, occasion)}\" no player, so a Tell would reach no one.")
    after = float(row.after or 0)
    if after < 0:
        raise ValueError("A row waits 0 seconds or more.")
    v = str(row.value or "").strip()
    if row.kind == EFFECT:
        tm.script_id(v)
    elif row.kind in (START, STOP):
        v = tm.check_name("event", v)
    elif row.kind == SIGNAL:
        v = tm.check_name("signal", v)
    elif row.kind == MOTION:
        if v not in MOTIONS:
            raise ValueError(f"\"{v}\" is not one of ACE's motions.")
    elif row.kind == SOUND:
        if v not in SOUNDS:
            raise ValueError(f"\"{v}\" is not one of ACE's sounds.")
    elif row.kind in SPELLS:
        v = str(spell_id(v))
    elif row.kind in NO_VALUE:
        v = ""
    elif not v:
        raise ValueError("Type what it says.")
    return Row(row.kind, v, after)


def _cols(row):
    """The columns holding a row's value."""
    if row.kind == EFFECT:
        return {"p_Script": tm.script_id(row.value)}
    if row.kind == MOTION:
        return {"motion": ENUMS["MotionCommand"][row.value]}
    if row.kind == SOUND:
        return {"sound": ENUMS["Sound"][row.value]}
    if row.kind in SPELLS:
        return {"spell_Id": int(row.value)}
    if row.kind in NO_VALUE:
        return {}
    return {"message": row.value}


def _action(row):
    cols = _cols(row)
    if row.kind == ALOUD:
        cols["extent"] = 0                   # a Say heard within the broadcast range (module docstring)
    a = D.action(0, TYPE[row.kind], **cols)
    if row.after:
        a["delay"] = row.after
    return a


def _append(es, a):
    top = max((x.get("order") or 0 for x in es.actions), default=-1)
    es.actions.append(dict(a, order=top + 1))


def _words(d, wcid, head, row):
    what = {EFFECT: f"plays the effect {row.value} on itself", START: f"starts the event \"{row.value}\"",
            STOP: f"stops the event \"{row.value}\"", SIGNAL: f"sends \"{row.value}\"",
            MOTION: f"plays the motion {row.value}", SOUND: f"plays the sound {row.value}",
            SPELL: f"casts spell {row.value} at once", CAST: f"casts spell {row.value}",
            GENERATE: "makes its own rows again", KILL: "kills itself", DELETE: "deletes itself",
            WORLD: f"tells the whole server \"{row.value}\""}.get(row.kind, f"{ROW_SHORT[row.kind]} \"{row.value}\"")
    later = f", {row.after:g} s after the row before" if row.after else ""
    return f"{d.label(wcid)}: {head.lower()}, {what}{later}."


def check_signal(signal):
    """The signal a "When it hears" when hears, checked; raises ValueError in words."""
    if not str(signal or "").strip():
        raise ValueError("Pick the signal it hears.")
    return tm.check_name("signal", signal)


def add_row(d, wcid, index, row, new=None, mach=frozenset()):
    """Add a row to the when at `index`, or with `index` None to a when not written yet, `new` its
    (occasion, probability, low, high[, once, stem[, signal]]): its set is made, or joins a set of machinery alone."""
    w = _creature(d, wcid)
    once, stem, signal = False, "", None
    if index is None:
        occ, prob, low, high = new[:4]
        once, stem = (bool(new[4]), (new[5] if len(new) > 5 else "")) if len(new) > 4 else (False, "")
        if occ == HIT:
            low, high = 0.0, 100.0                  # the whole band (module docstring)
        if occ in BANDED:
            check_band(low, high)
        if occ == HEARS:
            signal = check_signal(new[6] if len(new) > 6 else None)
        if not 0 < float(prob) <= 1:
            raise ValueError("A chance is above 0 and at most 100%.")
        target = None
        if prob >= 1 and occ not in BANDED:
            target = read(w, mach).adopt.get(occ)
        head = HEAD[occ].format(low=low or 0, high=high or 0, signal=signal or "")
    else:
        w, got = _the(d, wcid, index, mach)
        occ, prob, target, head, signal = got.occasion, got.probability, got.rows_at, got.head(), got.signal
    row = check_row(occ, row)
    if row.kind == GENERATE and not w.rows(D.GENERATOR):
        raise ValueError(f"{d.label(wcid)} has no rows of its own (its Generator tab), so it would make nothing.")
    cat = CATEGORY[occ]
    same = SAME_STEP.get((occ, row.kind))
    others = [es for es in w.emotes if es.fields.get("category") == cat
              and M.signal_key(es.fields.get("quest") or "") == M.signal_key(signal or "")]
    if (same and not row.after and prob >= 1
            and (not others if target is None else others == [w.emotes[target]])):
        key, field_ = same
        values = ({field_: row.value} if field_ else {})
        if occ == HEARS:
            values["signal"] = signal
        said = tm.call(d, key, wcid, values)        # the builder's own step: its bytes
        return said + (FS.write_events(d, [row.value]) if row.kind in (START, STOP) else [])
    a = _action(row)
    said = []
    if occ == HEARS:                                # it hears, as "On hearing a signal, ..." makes it (`templates.hear`)
        kept = tm.hear(d, w, tm.RADIUS)
        said = [kept] if kept else []
    if target is None:
        es = D.emote_set(w, cat, signal, ALWAYS if prob >= 1 else float(prob))
        if occ in BANDED:
            es.fields["min_Health"], es.fields["max_Health"] = low / 100.0, high / 100.0
        _append(es, a)
        w.emotes.append(es)
        if once:
            mark = fresh_mark(w, stem)
            w.emotes.append(_once_sets(w, es, mark, es.actions))
            _place(w, es)
            head = BELOW.format(high=high) if not low else head
    else:
        _append(w.emotes[target], a)
    return ([_words(d, wcid, head, row)] + said
            + (FS.write_events(d, [row.value]) if row.kind in (START, STOP) else []))


def edit_row(d, wcid, index, i, row, mach=frozenset()):
    """Change row `i` of the when at `index`: its value and its wait; every other column kept."""
    w, got = _the(d, wcid, index, mach)
    if not 0 <= i < len(got.rows) or row.kind != got.rows[i].kind:
        raise ValueError(f"{d.label(wcid)}: that row is not there any more. Nothing was changed.")
    row = check_row(got.occasion, row)
    old = got.rows[i].action
    es = w.emotes[got.rows_at]
    pos = next(k for k, a in enumerate(es.actions) if a is old)
    new = dict(old)
    new.update(_cols(row))
    new["delay"] = row.after if row.after else 0
    es.actions = es.actions[:pos] + [new] + es.actions[pos + 1:]
    said = [_words(d, wcid, got.head(), row).replace(": ", ": now ", 1)]
    if row.kind in (START, STOP):
        said += FS.write_events(d, [row.value]) + FS.drop_events(d)
    return said


def set_signal(d, wcid, index, signal, mach=frozenset()):
    """The signal the "When it hears" when at `index` hears: its set's name; it hears signals, as on writing."""
    w, got = _the(d, wcid, index, mach)
    if got.occasion != HEARS:
        raise ValueError(f"{d.label(wcid)}: that when hears no signal.")
    signal = check_signal(signal)
    if signal == got.signal:
        return []
    w.emotes[index].fields["quest"] = signal
    kept = tm.hear(d, w, tm.RADIUS)
    return [f"{d.label(wcid)}: now when it hears \"{signal}\"."] + ([kept] if kept else [])


def heartbeat(w):
    """Its HeartbeatInterval in seconds, 5 when unset (`WorldObject_Tick.cs:49-50`)."""
    v = D.get_prop(w, D.FLOAT, ENUMS["PropertyFloat"]["HeartbeatInterval"]) if w is not None else None
    return float(v) if _num(v) and v > 0 else 5.0


def hearing(w):
    """How far it hears a signal (its HearLocalSignalsRadius, else what writing a row would give it)."""
    v = D.get_prop(w, D.INT, M.HEAR_RADIUS) if w is not None else None
    return int(v) if _num(v) and v > 0 else tm.RADIUS


def remove_row(d, wcid, index, i, mach=frozenset()):
    """Take row `i` out of the when at `index`; the set goes with its last action."""
    w, got = _the(d, wcid, index, mach)
    if not 0 <= i < len(got.rows):
        raise ValueError(f"{d.label(wcid)}: that row is not there any more. Nothing was changed.")
    es = w.emotes[got.rows_at]
    old = got.rows[i].action
    es.actions = [a for a in es.actions if a is not old]
    if got.once and len(got.rows) == 1:              # its last row: the ask and the mark's set go with it
        w.emotes = [x for x in w.emotes if x is not es and x is not w.emotes[index]]
    elif not es.actions:
        w.emotes = [x for x in w.emotes if x is not es]
    return [f"{d.label(wcid)}: {got.head().lower()}, a row taken out."] + FS.drop_events(d)


def remove_when(d, wcid, index, mach=frozenset()):
    """Take the when out: its rows; its set too unless it holds machinery, which stays as it was."""
    w, got = _the(d, wcid, index, mach)
    es = w.emotes[index]
    if got.once:
        twin = w.emotes[got.twin]
        w.emotes = [x for x in w.emotes if x is not es and x is not twin]
        return [f"{d.label(wcid)}: \"{got.head()}\" taken out."] + FS.drop_events(d)
    gone = {id(r.action) for r in got.rows}
    keep = [a for a in es.actions if id(a) not in gone]
    if keep:
        es.actions = keep
    else:
        w.emotes = [x for x in w.emotes if x is not es]
    return ([f"{d.label(wcid)}: \"{got.head()}\" taken out" + (" (the wave's report it holds stays)." if keep else ".")]
            + FS.drop_events(d))


def set_often(d, wcid, index, probability, mach=frozenset()):
    """Always (1) or a chance, 0 to 1, for the when at `index`."""
    w, got = _the(d, wcid, index, mach)
    p = float(probability)
    if not 0 < p <= 1:
        raise ValueError("A chance is above 0 and at most 100%.")
    if got.held and p < 1:
        raise ValueError(CHANCE_HELD.format(occasion="appearing" if got.occasion == APPEARS else "death"))
    w.emotes[index].fields["probability"] = ALWAYS if p >= 1 else p
    return [f"{d.label(wcid)}: \"{got.head()}\" " + ("always." if p >= 1 else f"by a {_pct(p):g}% chance.")]


def check_band(low, high):
    if low is None or high is None:
        raise ValueError("Give both numbers of the band.")
    if not 0 <= float(low) < float(high) <= 100:
        raise ValueError("The band's first number must be below its second, both 0 to 100%.")


def set_band(d, wcid, index, low, high, mach=frozenset()):
    """The health band of the when at `index`, in percents."""
    w, got = _the(d, wcid, index, mach)
    if got.occasion != BAND:
        raise ValueError(f"{d.label(wcid)}: that when has no health band.")
    check_band(low, high)
    f = w.emotes[index].fields
    f["min_Health"], f["max_Health"] = float(low) / 100.0, float(high) / 100.0
    if got.once:
        _place(w, w.emotes[index])
        if not float(low):
            return [f"{d.label(wcid)}: now once, when its health falls below {float(high):g}%."]
    return [f"{d.label(wcid)}: now when its health is between {float(low):g} and {float(high):g}%."]

