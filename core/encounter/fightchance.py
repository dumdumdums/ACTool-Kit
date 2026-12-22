""""When it attacks, one of these by chance", and "Creatures that keep coming while it lives": piece 5 of the
scripted fight rebuild. No Qt here; the widgets are
`panels/encounters/fightoutcomes.py`, under the "What it does, and when" list of `fightwhen.py`.

**The design**: the creature only
sends a signal each time it attacks; **one unseen controller** keeps the timer and makes the pick. A creature busy
running one emote set starts no other (below), and a boss in a fight is busy, so the pick is kept off it.

What is written for one creature (`put`, one step of the draft, so one Undo):

* **the creature**: every Taunt set it has sends `<Stem>Taunt` (a LocalSignal), written as "When it dies, send a
  signal" writes its signal into every Death set (`templates.death_send`, `draft.add_actions`), on Taunt; a creature
  with no Taunt set is given one, probability 1. Every Taunt set, because ACE runs one set an occasion: a set
  without the signal is an attack the controller never hears (Problems says so).
* **the controller** "<Fight> Taunt Controller", a Creature hung under the fight's holder (as today's blocks are,
  `draft.add_spawn`): the player check's generator's values (`templates.controller`'s), but Visibility left off
  (below) and DefaultScale 0.01 and UiHidden, as his own Room 1 controller (12100191) is; it can never be attacked
  (Attackable False). Its sets: a HeartBeat set stamping the timer (StampMyQuest `<Stem>TauntTimer`); on hearing
  `<Stem>Taunt`, InqMyQuestSolves `<Stem>TauntTimer` at least K (no top); a QuestSuccess set of that name per
  outcome, each starting EraseMyQuest `<Stem>TauntTimer`, then the shout (LocalBroadcast), then its rows; and on
  hearing the fight's reset signal, today's step "On hearing a signal, delete itself" (`templates.stop_on_signal`,
  the same bytes). Its record (`Draft.made_by`): template "chance", role "controller", the creature and the names.
* **a generator for each "more of a creature"** (one per creature and counts): today's "A signal generator" step
  (`templates.signal_generator`: starts at none, InitGeneratedObjects 0, makes its rows on hearing its signal, its
  stop signal the fight's reset), today's "A creature" under it, and today's "How many…" (`draft.set_counts`): its
  row N at a time and at most M. Each makes the bytes those steps make.

What ACE does, read in the author's fork (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`,
`EmoteManager.cs` under `WorldObjects/Managers/`):

* **"It attacks"** is the Taunt set: a monster's attack ends with `EmoteManager.OnAttack(AttackTarget)`
  (`WorldObjects/Monster_Combat.cs:268`), which runs a Taunt set with the target (`EmoteManager.cs:1979-1982`),
  after every melee, missile or magic attack (`Monster_Combat.cs:255-266`). A creature still running a set starts
  no other (`EmoteManager.cs:1585`): busy, its attack sends nothing.
* **The heartbeat**: a creature's heartbeat runs its HeartBeat set unless it is awake (`EmoteManager.cs:1905-1915`,
  from `WorldObjects/Creature_Tick.cs:35`); the controller is never attacked, so never woken. A heartbeat comes every
  HeartbeatInterval seconds (`WorldObject_Tick.cs:100-109`; 5 when unset, `:49-50`), the first within 5 s of
  appearing (`:57-66`). The set is matched to the stance the controller stands in (`EmoteManager.cs:1533-1539`):
  NonCombat and Ready, as the player check's own heartbeat is written. A heartbeat while the controller is busy
  is skipped (`:1585`), so the seconds an outcome's rows wait are not counted.
* **The timer, kept on the controller alone**: StampMyQuest adds one to the controller's own count (`:1266-1279`,
  `GetQuestTarget` self `:1864-1880`; `Managers/QuestManager.cs:173-215, 485-489`); InqMyQuestSolves passes when
  min <= the count (an unset max no limit, `QuestManager.cs:508-522`; `EmoteManager.cs:667-677`); EraseMyQuest
  takes it away (`:345-353`; `QuestManager.cs:408-430`). A creature's counts are kept in memory on that one
  creature (`QuestManager.cs:34, 84-88, 138-160`), so a controller made again starts at nothing. A quest of that
  name in the server's quest table would cap it (`QuestManager.cs:283-291`): the names must not be quests there.
  So the K-th stamp after an outcome comes (K-1) to K heartbeats after it, whatever the phase: **"at most every
  N s" waits one heartbeat more than N**: K = N / HeartbeatInterval rounded up, plus one
  (`beats`; N = 0 stays 0, every attack). Why: the outcome's EraseMyQuest falls anywhere inside a heartbeat; the
  heartbeats keep their own phase, each the next set for the time it ran plus the interval (`WorldObject_Tick.cs:109`,
  run once due, `Entity/Landblock.cs:603`), never moved by the erase; so the first stamp after it comes at the next
  heartbeat, 0 to 5 s later, and K stamps take more than (K-1)*5 s. With K = N/5 rounded up the gap ran from N-5 s
  (in game, Dec 18: 8.4 to 12.2 s at 10, 14 of 32 under 10); with one more it is never under N (rounded up to 5 s),
  and at most that plus 5 s, plus the wait for the creature's next attack (`gap`). A heartbeat that falls while the
  controller is busy in an outcome's rows is dropped (`EmoteManager.cs:1585`, the HeartBeat set run not nested,
  `:1905-1915`), which only makes the gap longer. The first outcome can come K heartbeats after the controller
  appears. A controller written before (K without the one more, `put`'s record lacking "extra") reads back as
  the seconds it was given, Problems says it can come up to 5 s sooner, and any change on its card writes it again
  with the one more.
* **The pick**: InqMyQuestSolves runs the QuestSuccess sets of its own name, nested (busy or not, `:1585`), through
  `GetEmoteSet` (`:1513-1555`): the sets of that category and quest (case ignored, `:1525-1526`), **one roll** in
  [0, 1) (`:1549`, `ACE.Common/ThreadSafeRandom.cs:17-21`), the sets whose probability is above it, lowest first,
  the first taken (`:1550, 1554`). So set i runs when p(i-1) <= roll < p(i): its share is p(i) - p(i-1). **Chances
  c1..cn in percent are written as the running total over 100** (`ladder`): 30, 30, 25, 15 are written 0.3, 0.6,
  0.85, 1, and run 30, 30, 25 and 15% of the time; a total under 100 leaves the rest to nothing (and the timer is not
  cleared), one over 100 gives the outcome that passes 100 the rest and those after it nothing (`shares`).
* **Its rows**: each waits its Delay after the row before (`:1624-1636`), in order; a room message is LocalBroadcast
  to every player the controller is known to (`:849-853`, `WorldObject_Networking.cs:1415-1444`) - and **never to
  a player while Visibility is true** (`WorldObject_Networking.cs:1439`; `Player_Tracking.cs:59-60`), which is why
  the controller is not made invisible that way; a signal is LocalSignal, heard on the controller's landblock by
  each listener within its own radius (`:855-861`, `Entity/Landblock.cs:986-1000`): the controller must be within
  70 m of the creature to hear it, as must each generator of the controller; an event is StartEvent or StopEvent
  (`:1288-1296`).
* **"× N more, M at most"**: Generate (`:370-373`) on a generator with InitGeneratedObjects 0 (never powering up,
  `WorldObject_Generators.cs:476-497`) makes one roll (`:657-685`): each always-row (probability -1) makes its
  init_Create, cut to the generator's free places and the row's own (`:283-306`); a row at its max_Create is
  skipped (`Entity/GeneratorProfile.cs:131`). So N more each time, never more than M of them alive at once - with the
  generator's own MaxGeneratedObjects at M, as today's "How many…" leaves it (`draft.fit_counts` adds the rows'
  "at most" past one pick, `draft.surplus`; at N it would cap the row at N alive, `WorldObject_Generators.cs:300-306,
  325-331`). The
  same holds of a "keeps coming" row on the creature.
* **"Creatures that keep coming"** are the creature's own generator rows (`keeps`): a creature is a generator once
  it has rows. Its first regeneration comes as it appears (`WorldObject_Tick.cs:40, 72-80`,
  `Entity/Landblock.cs:502`: a regenerating generator's next regeneration starts at 0); with InitGeneratedObjects
  above 0 that one picks until so many are made (`WorldObject_Generators.cs:476-497, 663-679`), with 0 (what the
  toolkit's steps leave on a creature) it is a plain roll. Then every RegenerationInterval
  (`WorldObject_Tick.cs:126-138`) one roll, each always-row its init_Create more,
  never past its max_Create alive (above). A death frees the row's place (when_Create Destruction,
  `GeneratorProfile.cs:526-564`). It stops when the creature is gone. **ACE keeps no count of how many it has made
  in all**: the drawing's "90 in all" is left out.
* **What keeps coming goes with the creature**: a line written or changed here gives
  the creature GeneratorDestructionType Destroy (`destroy_with`). Every way a creature goes runs its
  `WorldObject.Destroy` (`WorldObject.cs:838`): its death, once the death animation ends (`Creature_Death.cs:133-137`,
  the corpse made first); its generator's Destroy at the fight's end, the event generator destroying its own children
  and the boss's generator, given Destroy (`fightends`), destroying the boss (`WorldObject_Generators.cs:511-515,
  538-559`, `Entity/GeneratorProfile.cs:604-615`); a DeleteSelf (`EmoteManager.cs:314-325`,
  `WorldObject_Decay.cs:152-169`). A Destroy of a generator, not at a landblock's unload, runs OnGeneratorDestroy
  (`WorldObject.cs:883-889`), which runs its GeneratorDestructionType (`WorldObject_Generators.cs:529-533`); unset it
  is Undef, which does nothing (`:538-559`, `WorldObject_Properties.cs:2828-2832`). OnGeneratorDeath, the only other
  reader, is called nowhere in the fork. Destroy destroys every creature each row made that is not dead
  (`GeneratorProfile.cs:604-615`): no corpse, no loot, no Death set. Kill would smite them
  (`GeneratorProfile.cs:591-602`): corpses, Death sets, and a wave counting them; so Destroy, and
  at the boss's death too, its adds going about as its corpse appears, which leaves the room empty. A creature whose Death set holds a Generate (today's "When it dies, it makes one
  more pass", `templates.death_generate`) is not given it: that last pass is made from the same rows, and Destroy
  would take it away as the corpse appears; Problems says what keeps coming then stays, as it says for a line
  written before (`keep_problems`), which is mended only when its line is changed. A landblock unloading destroys
  everything anyway (`WorldObject.cs:885-886`). The Taunt Controller's "more of a creature" generators already have
  GeneratorDestructionType Destroy (`templates.signal_generator`): their DeleteSelf on the reset, or their
  destruction under the fight's event generator at any end, destroys what they made the same way.

The controller's Setup is 0x02000D79, the one his own Room 1 controller uses; what it looks
like is not checked in the dat. the names; the controller's look (Visibility off, DefaultScale 0.01,
UiHidden); its HeartbeatInterval 5, "at most every" rounded up to whole heartbeats (and one more: his); the words of the
range, "usually N to N+7 s" (one heartbeat and about 2 s to the next attack);
one generator per creature and counts; the controller and generators hear the fight's reset signal, as the arrival
pair's checker does; a creature's every Taunt set carries the signal; what keeps coming destroyed, not killed, at the
creature's death as at the fight's end; a creature that already has Kill keeps it; GeneratorDestructionType left on
the creature when its last "keeps coming" line is removed (with no rows it is no generator, `WorldObject_Generators.cs:29`,
so it does nothing).
"""
import math
from dataclasses import dataclass, field

from ..counting import counted
from ..propmeta import ENUMS
from ..weenie.identity import camel
from . import draft as D
from . import fightsignals as FS
from . import model as M
from . import templates as tm

KEY, CONTROLLER = "chance", "controller"
_EC, _ET = ENUMS["EmoteCategory"], ENUMS["EmoteType"]
TAUNT = _EC["Taunt"]
HEARTBEAT, RECEIVE = tm.HEARTBEAT, tm.RECEIVE
SUCCESS, FAILURE = tm.QUEST_SUCCESS, tm.QUEST_FAILURE
SIGNAL_T, BROADCAST, START_T, STOP_T = tm.LOCAL_SIGNAL, tm.LOCAL_BROADCAST, tm.START_EVENT, tm.STOP_EVENT
STAMP, INQ, ERASE, DELETE, GENERATE = tm.STAMP_MY, tm.INQ_MY_SOLVES, tm.ERASE_MY, tm.DELETE_SELF, tm.GENERATE
BEAT = 5.0                       # the controller's HeartbeatInterval
EXTRA = 1                        # the heartbeats "at most every" waits past N's own, so the gap is never under N
ATTACK = 2.0                     # about the wait for the creature's next attack, in the range the screen says
CONTROLLER_SETUP = 0x02000D79         # the Setup his own Room 1 controller uses (12100191); not looked at in the dat here
EVERY = 40.0                     # "at most every" a new one starts with (the drawing's)
RADIUS = tm.RADIUS
_PF, _PB = tm._PF, tm._PB

MORE, SIGNAL, START, STOP = "more", "signal", "start", "stop"
THEN_KINDS = (MORE, SIGNAL, START, STOP)
THEN_MENU = {MORE: "more of a creature\u2026", SIGNAL: "a signal sent", START: "an event started",
             STOP: "an event stopped"}

# words for Problems
NOT_100 = ("{name}: \"When it attacks\", one of these by chance: the chances add up to {total:g}, not 100. As "
           "written: {shares}.")
EMPTY_OUTCOME = "{name}: \"When it attacks\": outcome {n} has nothing in it: no shout and no row."
NO_WAIT = ("{name}: \"When it attacks\" at most every 0 s: an outcome can come on every attack it makes.")
OLD_WAIT = ("{name}: \"When it attacks\" was written before Dec 19, waiting one heartbeat too few: an outcome can come "
            "up to 5 s sooner than {every:g} s after the last. Change anything on its card to write it again.")
ZERO = "{name}: \"When it attacks\": outcome {n} is at 0% and never runs."
COUNTED = ("{name}: \"When it attacks\" brings more {creature}, a creature a wave counts: each one's death would "
           "count toward that wave, which would not end until they are dead too. Use a copy (the row's \"Use a "
           "copy\").")
KEEP_STAYS = ("{name}: what keeps coming stays in the room when it dies or the fight ends: it has no "
              "GeneratorDestructionType Destroy. Change any line of \"Creatures that keep coming\" to write it.")
KEEP_STAYS_DEATH = ("{name}: what keeps coming stays in the room when it dies or the fight ends: its \"When it dies\" "
                    "makes one more pass over the same rows (Generate), and GeneratorDestructionType Destroy would take "
                    "that pass away too, so it is not given it.")
KEEP_COUNTED = ("{name}: {creature} keeps coming while it lives, but a wave counts {creature}: their deaths would "
                "count toward that wave. Use a copy (\"Use a copy\").")
NOT_SENT = ("{name}: a set of \"When it attacks\" does not send {signal}: on those attacks its controller hears "
            "nothing and picks nothing.")
NOT_SAYS = "{name}: \"When it attacks\": outcome {n}'s \"more of a creature\" has no creature chosen."
OUTCOME_SENDS = "{name}: \"When it attacks\", outcome {n}, row {k} sends \"{signal}\", {what}."


@dataclass
class Then:
    """A row of an outcome's "And then"."""
    kind: str
    after: float = 0.0
    value: str = ""             # SIGNAL: the signal; START, STOP: the event
    wcid: int = None            # MORE: the creature
    count: int = 1              # MORE: how many more each time
    most: int = 3               # MORE: at most so many alive at once
    pick: tuple = None          # MORE, chosen but not made yet: (how, stock WCID, path) or ("placeholder", name)
    gen: int = None             # MORE, read back: its generator


@dataclass
class Outcome:
    chance: float = 100.0
    shout: str = ""
    rows: list = field(default_factory=list)


@dataclass
class Chance:
    creature: int
    every: float = EVERY
    outcomes: list = field(default_factory=list)
    controller: int = None
    signal: str = ""
    timer: str = ""
    reset: str = ""
    gens: list = field(default_factory=list)
    extra: int = EXTRA               # the heartbeats written past N's own: 0 for a controller written before Dec 19


@dataclass
class Ctx:
    """What the fight gives: its name, its holder (what the controller and generators hang under), its reset
    signal, the creature's name and whether it is the boss (the names are shorter then)."""
    name: str
    holder: int
    reset: str
    creature_name: str = ""
    boss: bool = True

    @property
    def stem(self):
        return camel(self.name)

    def part(self):
        return "" if self.boss else camel(self.creature_name)

    def signal(self):
        return f"{self.stem}{self.part()}Taunt"

    def timer(self):
        return f"{self.stem}{self.part()}TauntTimer"

    def controller_name(self):
        return f"{self.name} {'' if self.boss else self.creature_name + ' '}Taunt Controller"


@dataclass
class Keep:
    """A "keeps coming" line: one always-row of the creature's own."""
    row: int
    wcid: int
    alive: int                  # its max_Create
    more: int                   # its init_Create
    every: float                # the creature's RegenerationInterval (one for every line)


# ---- the arithmetic --------------------------------------------------------------------

def ladder(chances):
    """The probabilities written for chances in percent: the running total over 100 (module docstring). A total
    of exactly 100 ends on 1."""
    out, cum = [], 0.0
    for c in chances:
        cum += float(c)
        p = round(cum / 100.0, 6)
        out.append(1 if abs(cum - 100.0) < 1e-9 else p)
    return out


def shares(probabilities):
    """How often each set runs, 0 to 1, by GetEmoteSet's rule (lowest probability above one roll), and how often
    none runs: (list, nothing)."""
    out, last, seen = [], 0.0, set()
    for p in probabilities:
        q = min(1.0, max(0.0, float(p)))
        if q <= last or q in seen:
            out.append(0.0)
            continue
        seen.add(q)
        out.append(q - last)
        last = q
    return out, max(0.0, 1.0 - last)


def beats(every, beat=BEAT, extra=EXTRA):
    """The heartbeats "at most every N s" waits: N over the heartbeat, rounded up, and one more (`EXTRA`; the
    docstring says why), so the gap is never under N. 0 stays 0: every attack."""
    every = float(every or 0)
    return 0 if every <= 0 else int(math.ceil(every / beat - 1e-9)) + extra


def gap(chance, beat=BEAT):
    """(least, usual most) seconds between two outcomes as written: more than K-1 heartbeats, at most K, and about
    the wait for the next attack (`ATTACK`). (0, 0) when it waits for nothing."""
    k = beats(chance.every, beat, chance.extra)
    if k == 0:
        return 0.0, 0.0
    return (k - 1) * beat, k * beat + ATTACK


def gap_words(chance):
    """The range in words: "never sooner than 10 s after the last; usually 10 to 17 s"."""
    least, most = gap(chance)
    if most == 0:
        return "on any attack"
    return f"never sooner than {least:g} s after the last; usually {least:g} to {most:g} s"


def total(chance):
    return round(sum(float(o.chance) for o in chance.outcomes), 4)


def _pct(x):
    return round(x * 100, 2)


# ---- reading -------------------------------------------------------------------------------

def records(made, creature):
    """[controller WCID] whose record says it picks for this creature."""
    return sorted(w for w, r in (made or {}).items() if isinstance(r, dict) and r.get("template") == KEY
                  and r.get("role") == CONTROLLER and (r.get("values") or {}).get("creature") == creature)


def _rows(w):
    return w.rows(D.GENERATOR) if w is not None else []


def _sets(w, cat, quest=None):
    return [es for es in w.emotes if es.fields.get("category") == cat
            and (quest is None or M.signal_key(es.fields.get("quest") or "") == M.signal_key(quest))]


def _plain(es):
    f = es.fields
    return not any(f.get(k) not in (None, "") for k in ("vendor_Type", "weenie_Class_Id", "min_Health", "max_Health"))


def _order(es):
    return sorted(es.actions, key=lambda a: (a.get("order") is None, a.get("order") or 0))


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def more_gen(get, made, wcid, signal):
    """The generator a "more" row's signal tells, as `put` writes it (a signal generator, one always-row, Generate on
    hearing it), or None."""
    w = get(wcid)
    rec = (made or {}).get(wcid) or {}
    if w is None or rec.get("template") != "signal":
        return None
    hear = _sets(w, RECEIVE, signal)
    rows = _rows(w)
    if len(hear) != 1 or [a.get("type") for a in hear[0].actions] != [GENERATE] or len(rows) != 1:
        return None
    r = rows[0]
    if r.get("probability") != -1 or not _num(r.get("init_Create")) or not _num(r.get("max_Create")):
        return None
    return r


def read_controller(w, get, made, holder, creature):
    """The `Chance` a controller is, or None when it is not in the shape `put` writes (changed by hand)."""
    if w is None:
        return None
    beat = [es for es in w.emotes if es.fields.get("category") == HEARTBEAT]
    if len(beat) != 1 or len(beat[0].actions) != 1 or beat[0].actions[0].get("type") != STAMP:
        return None
    timer = beat[0].actions[0].get("message") or ""
    hears = [es for es in w.emotes if es.fields.get("category") == RECEIVE]
    asks = [es for es in hears if [a.get("type") for a in es.actions] == [INQ]]
    if len(asks) != 1 or M.signal_key(asks[0].actions[0].get("message") or "") != M.signal_key(timer):
        return None
    ask = asks[0].actions[0]
    if (asks[0].fields.get("probability") or 0) < 1 or ask.get("max") is not None or not _num(ask.get("min")):
        return None
    signal = asks[0].fields.get("quest") or ""
    resets = [es for es in hears if es is not asks[0]]
    if len(resets) > 1 or any([a.get("type") for a in es.actions] != [DELETE] for es in resets):
        return None
    reset = resets[0].fields.get("quest") if resets else ""
    picks = [es for es in w.emotes if es.fields.get("category") == SUCCESS]
    known = set(map(id, beat + hears + picks))
    if any(id(es) not in known for es in w.emotes) or not picks:
        return None
    if any(M.signal_key(es.fields.get("quest") or "") != M.signal_key(timer) or not _plain(es) for es in picks):
        return None
    if beat[0].fields.get("quest") not in (None, "") or not _plain(beat[0]):
        return None
    hold = get(holder)
    gens = [r.get("weenie_Class_Id") for r in _rows(hold)]
    probs = []
    outcomes = []
    for es in sorted(picks, key=lambda x: float(x.fields.get("probability") or 0)):
        p = es.fields.get("probability")
        if not _num(p) or p < 0 or (probs and p < probs[-1]):
            return None
        probs.append(p)
        acts = _order(es)
        if not acts or acts[0].get("type") != ERASE or M.signal_key(acts[0].get("message") or "") != M.signal_key(timer):
            return None
        acts = acts[1:]
        shout = ""
        if acts and acts[0].get("type") == BROADCAST and not acts[0].get("delay"):
            shout = acts[0].get("message") or ""
            acts = acts[1:]
        rows = []
        for a in acts:
            d = a.get("delay") or 0
            if not _num(d) or d < 0:
                return None
            t, m = a.get("type"), a.get("message") or ""
            if t == SIGNAL_T:
                g = next((x for x in gens if more_gen(get, made, x, m) is not None), None)
                if g is not None:
                    r = more_gen(get, made, g, m)
                    rows.append(Then(MORE, float(d), m, r["weenie_Class_Id"], r["init_Create"], r["max_Create"], gen=g))
                else:
                    rows.append(Then(SIGNAL, float(d), m))
            elif t in (START_T, STOP_T):
                rows.append(Then(START if t == START_T else STOP, float(d), m))
            else:
                return None
        outcomes.append(Outcome(0.0, shout, rows))
    for o, s in zip(outcomes, _deltas(probs)):
        o.chance = s
    interval = float(D.get_prop(w, D.FLOAT, _PF["HeartbeatInterval"]) or BEAT)
    used = sorted({t.gen for o in outcomes for t in o.rows if t.kind == MORE})
    # written since Dec 19, its record says so and K holds one heartbeat more; before, K was N's own
    extra = EXTRA if ((made or {}).get(w.class_id) or {}).get("values", {}).get("extra") == EXTRA else 0
    k = int(ask["min"])
    return Chance(creature, max(0, k - extra) * interval if k > 0 else 0.0, outcomes, w.class_id, signal, timer,
                  reset or "", used, extra)


def _deltas(probs):
    """The chances in percent written probabilities stand for: the gaps of the ladder."""
    out, last = [], 0.0
    for p in probs:
        out.append(round((float(p) - last) * 100, 4))
        last = float(p)
    return out


def read(get, made, creature, holder):
    """(Chance or None, [WCIDs of a controller of this creature that no longer reads])."""
    broken = []
    for c in records(made, creature):
        if c not in [r.get("weenie_Class_Id") for r in _rows(get(holder))]:
            continue
        got = read_controller(get(c), get, made, holder, creature)
        if got is None:
            broken.append(c)
        else:
            return got, broken
    return None, broken


def summary(chance):
    """Its line folded: "one of 4 by chance, at least 40 s apart (usually to 47)" (`gap`)."""
    n, (least, most) = len(chance.outcomes), gap(chance)
    when = f"at least {least:g} s apart (usually to {most:g})" if most else "on any attack"
    return f"one of {n} by chance, {when}" if n != 1 else f"one outcome, {when}"


def keeps(w):
    """The creature's "keeps coming" lines: its always-rows (`Keep`), each read; rows of another shape left out."""
    every = float(D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"]) or 0) if w is not None else 0.0
    out = []
    for i, r in enumerate(_rows(w)):
        if r.get("probability") != -1 or r.get("weenie_Class_Id") == M.PLACEHOLDER:
            continue
        n, m = r.get("init_Create"), r.get("max_Create")
        if not (_num(n) and _num(m)) or n < 1 or m < 1:
            continue
        out.append(Keep(i, r["weenie_Class_Id"], int(m), int(n), every))
    return out


def keep_words(w, k):
    """What a "keeps coming" line does, in ACE's terms (module docstring)."""
    init = D.get_prop(w, D.INT, M.INIT_GENERATED) or 0
    first = (f"As it appears it makes {min(k.more, k.alive)} at once (its first top-up comes straight away)" if not init
             else f"As it appears it makes at least {init} at once, {k.more} at a time (InitGeneratedObjects {init})")
    return (f"{first}; then every {k.every:g} s {k.more} more, never more than {k.alive} alive. ACE keeps no count "
            f"of how many it has made in all.")


# ---- what it gets wrong ------------------------------------------------------------------

def problems(chance, name, creature_w, counted=frozenset(), name_of=lambda w: str(w)):
    """[words] of what this chance gets wrong that ACE will not say."""
    out = []
    t = total(chance)
    if abs(t - 100) > 1e-6:
        got, nothing = shares(ladder([o.chance for o in chance.outcomes]))
        parts = [f"outcome {i} runs {_pct(s):g}% of the time" for i, s in enumerate(got, 1)]
        if nothing > 1e-9:
            parts.append(f"nothing {_pct(nothing):g}% (and the timer stays, so the next attack tries again)")
        out.append(NOT_100.format(name=name, total=t, shares="; ".join(parts)))
    for i, o in enumerate(chance.outcomes, 1):
        if not str(o.shout).strip() and not o.rows:
            out.append(EMPTY_OUTCOME.format(name=name, n=i))
        if float(o.chance) <= 0:
            out.append(ZERO.format(name=name, n=i))
        for r in o.rows:
            if r.kind == MORE and r.wcid in counted:
                out.append(COUNTED.format(name=name, creature=name_of(r.wcid)))
    if beats(chance.every) == 0:
        out.append(NO_WAIT.format(name=name))
    elif not chance.extra:
        out.append(OLD_WAIT.format(name=name, every=chance.every))
    if creature_w is not None and chance.signal:
        for es in _sets(creature_w, TAUNT):
            if not any(a.get("type") == SIGNAL_T and M.signal_key(a.get("message") or "") == M.signal_key(chance.signal)
                       for a in es.actions):
                out.append(NOT_SENT.format(name=name, signal=chance.signal))
                break
    return out


def sends_problems(chance, name, keys):
    """[words] for each outcome row that sends a signal the fight's machinery counts or ends on (`keys`,
    `fightwhens.key_signals`, "3a": a warning). The controller sends it, never the boss's death. A row
    sending the waves' end reads back as "more" of the boss (the boss's generator hears it), so a "more" row's signal
    is looked at too."""
    out = []
    for i, o in enumerate(chance.outcomes, 1):
        for k, r in enumerate(o.rows, 1):
            got = keys.get(M.signal_key(r.value)) if r.kind in (SIGNAL, MORE) and r.value else None
            if got is not None:
                out.append(OUTCOME_SENDS.format(name=name, n=i, k=k, signal=r.value, what=got[1]))
    return out


def keep_problems(w, name, counted=frozenset(), name_of=lambda w: str(w)):
    lines = keeps(w)
    out = [KEEP_COUNTED.format(name=name, creature=name_of(k.wcid)) for k in lines if k.wcid in counted]
    if lines and not goes_with(w):
        out.append((KEEP_STAYS_DEATH if makes_on_death(w) else KEEP_STAYS).format(name=name))
    return out


def goes_with(w):
    """Whether what the creature made goes when it does: GeneratorDestructionType Destroy or Kill (module docstring)."""
    return D.get_prop(w, D.INT, tm.DESTROY_TYPE) in (tm.DESTRUCT["Destroy"], tm.DESTRUCT["Kill"])


def makes_on_death(w):
    """Whether a Death set of the creature holds a Generate (today's `templates.death_generate`)."""
    return any(a.get("type") == GENERATE for es in _sets(w, tm.DEATH) for a in es.actions)


# ---- writing: each a step of the draft (`Draft.apply`) -------------------------------------

def check(chance):
    """Raises ValueError, in words, for what cannot be written at all."""
    if not chance.outcomes:
        raise ValueError("One of these, by chance, needs an outcome.")
    if float(chance.every) < 0:
        raise ValueError("\"At most every\" is 0 seconds or more.")
    for o in chance.outcomes:
        if not 0 <= float(o.chance) <= 100:
            raise ValueError("A chance is 0 to 100%.")
        for r in o.rows:
            if r.kind not in THEN_KINDS:
                raise ValueError(f"There is no row \"{r.kind}\".")
            if float(r.after or 0) < 0:
                raise ValueError("A row waits 0 seconds or more.")
            if r.kind == MORE:
                if r.wcid is None and r.pick is None:
                    raise ValueError("Choose the creature it brings more of.")
                if int(r.count) < 1 or int(r.most) < 1 or int(r.count) > int(r.most):
                    raise ValueError("\"More\" is 1 or more, and no more than \"at most\".")
            elif r.kind == SIGNAL:
                tm.check_name("signal", r.value)
            else:
                tm.check_name("event", r.value)


def send_on_attack(d, at, signal):
    """The creature sends `signal` whenever it attacks: into every Taunt set it has (a new one, probability 1, when
    it has none), as "When it dies, send a signal" writes on death (`templates.death_send`)."""
    w = d.weenie(at)
    lacking = [es for es in _sets(w, TAUNT) if not any(
        a.get("type") == SIGNAL_T and M.signal_key(a.get("message") or "") == M.signal_key(signal) for a in es.actions)]
    if _sets(w, TAUNT) and not lacking:
        return []
    if not _sets(w, TAUNT):
        where = D.add_actions(w, TAUNT, None, [D.action(0, SIGNAL_T, message=signal)])
    else:
        for es in lacking:
            top = max((a.get("order") or 0 for a in es.actions), default=-1)
            es.actions.append(dict(D.action(0, SIGNAL_T, message=signal), order=top + 1))
        where = f"added to {counted(len(lacking), 'set')}"
    return [f"{d.label(at)}: when it attacks it sends \"{signal}\" (LocalSignal) - {where}."]


def make_controller(d, ctx):
    """The unseen controller (module docstring), hung under the holder; its record kept."""
    bools = [b for b in tm.CHECK_GEN_BOOLS if b[0] != "Visibility"] + [("UiHidden", True)]
    w = tm._creature(d, ctx.controller_name(),
                     tm._BOTH_INTS + [("CreatureType", 31), ("Mass", 120), ("Level", 15), ("ShowableOnRadar", 0),
                                      ("PlayerKillerStatus", 16)],
                     bools, tm._BOTH_FLOATS + [("HeartbeatInterval", BEAT), ("DefaultScale", 0.01)],
                     tm.CHECK_GEN_SKILLS, [b[0] for b in tm._BODY], True)
    D.set_prop(w, D.DID, tm._PD["Setup"], CONTROLLER_SETUP)
    tm.hear(d, w, RADIUS, new=True)
    said = [f"A new controller {d.label(w.class_id)}: a Creature nobody can attack (Attackable False), drawn at "
            f"a hundredth of its size (DefaultScale 0.01), that never moves. It is not hidden with Visibility, as "
            f"ACE sends nothing an invisible weenie says to a player, and it shouts the outcomes."]
    said += D.add_spawn(d, ctx.holder, w.class_id, 1)
    return w, said


def _then_actions(row, gens):
    if row.kind == MORE:
        a = D.action(0, SIGNAL_T, message=gens[(row.wcid, int(row.count), int(row.most))][1])
    elif row.kind == SIGNAL:
        a = D.action(0, SIGNAL_T, message=row.value)
    else:
        a = D.action(0, START_T if row.kind == START else STOP_T, message=row.value)
    if row.after:
        a["delay"] = float(row.after)
    return a


def _make_more(d, ctx, row, taken):
    """A signal generator, its creature and its counts, through today's three steps: (gen WCID, signal, wcid)."""
    stem = ctx.stem
    who = d.name_of(row.wcid) if row.wcid is not None else (row.pick[1] if row.pick and row.pick[0] == "placeholder"
                                                             else d.name_of(row.pick[1]) if row.pick else "")
    base = f"{stem}More{camel(who or 'Creature')}"
    sig, k = base, 2
    while M.signal_key(sig) in taken:
        sig, k = f"{base}{k}", k + 1
    taken.add(M.signal_key(sig))
    gname = f"{ctx.name} More {who or 'Creature'}" + (f" {k - 1}" if k > 2 else "")
    before = set(d.new)
    said = tm.call(d, "signal", ctx.holder, {"name": gname, "signal": sig, "stop_signal": ctx.reset})
    gen = next(w for w in sorted(set(d.new) - before) if (d.made_by.get(w) or {}).get("template") == "signal")
    values = {"how": tm.SPAWN, "name": "", "kind": "creature", "count": int(row.count)}
    if row.wcid is not None:
        said += tm.call(d, "child", gen, dict(values, wcid=int(row.wcid)))
    elif row.pick[0] == "placeholder":
        said += tm.call(d, "child", gen, dict(values, wcid=None, name=row.pick[1]))
    else:
        from . import copies as cp
        said += cp.add_copied(d, "child", gen, dict(values, wcid=None), row.pick[0], row.pick[1],
                              row.pick[2] if len(row.pick) > 2 else None)
    wcid = _rows(d.peek(gen))[0]["weenie_Class_Id"]
    said += D.set_counts(d, gen, 0, int(row.count), int(row.most))
    return gen, sig, wcid, said


def _holder_row(d, holder, wcid):
    return next((i for i, r in enumerate(_rows(d.peek(holder))) if r.get("weenie_Class_Id") == wcid), None)


def _remove_from_holder(d, holder, wcid):
    i = _holder_row(d, holder, wcid)
    return D.remove_node(d, holder, "spawn", i, wcid) if i is not None else []


def put(d, ctx, chance, made=None):
    """Write the chance of `chance.creature` (module docstring): the controller made or rewritten, the creature's
    sends, the generators made or taken away. One step of the draft."""
    check(chance)
    creature = chance.creature
    if not d.editable(creature):
        raise ValueError(f"{d.label(creature)} is not the project's own, so it cannot be changed here.")
    made = d.made_by if made is None else made
    old, _broken = read(d_get(d), made, creature, ctx.holder)
    said = []
    if old is None:
        ctrl, said = make_controller(d, ctx)
        signal, timer, reset = ctx.signal(), ctx.timer(), ctx.reset
        said += tm.call(d, "stop", ctrl.class_id, {"signal": reset}) if reset else []
        ctrl = d.weenie(ctrl.class_id)
        old_gens = []
    else:
        ctrl = d.weenie(old.controller)
        signal, timer, reset = old.signal, old.timer, old.reset
        old_gens = list(old.gens)
    said += send_on_attack(d, creature, signal)
    # the generators: one per creature and counts. A row read back keeps its own generator (its counts changed
    # there by today's "How many…") unless another row with other counts claimed it first; a new row takes one
    # already made for the same creature and counts, else a new one
    have = {}
    for g in old_gens:
        w = d.peek(g)
        sig = next(es.fields.get("quest") for es in _sets(w, RECEIVE) if [a.get("type") for a in es.actions] == [GENERATE])
        have[g] = sig
    taken = {M.signal_key(sig) for sig in have.values()}
    claimed = {}                                  # gen -> (wcid, count, most)
    gens = {}                                     # (wcid, count, most) -> (gen, signal)
    rows = [r for o in chance.outcomes for r in o.rows if r.kind == MORE]
    for r in rows:
        key = (r.wcid, int(r.count), int(r.most))
        if r.gen in have and r.wcid is not None and claimed.get(r.gen, key) == key and key not in gens:
            claimed[r.gen] = key
            gens[key] = (r.gen, have[r.gen])
    for r in rows:
        key = (r.wcid, int(r.count), int(r.most))
        if r.wcid is not None and key in gens:
            continue
        free = next((g for g in have if g not in claimed and _rows(d.peek(g))[0]["weenie_Class_Id"] == r.wcid), None)
        if r.wcid is not None and free is not None:
            claimed[free] = key
            gens[key] = (free, have[free])
            continue
        g, sig, wcid, more = _make_more(d, ctx, r, taken)
        said += more
        r.wcid, r.pick = wcid, None
        key = (wcid, int(r.count), int(r.most))
        claimed[g] = key
        gens[key] = (g, sig)
    for g, (wcid, n, m) in claimed.items():
        row = _rows(d.peek(g))[0]
        if (row["init_Create"], row["max_Create"]) != (n, m) and g in have:
            said += D.set_counts(d, g, 0, n, m)
    for g in have:
        if g not in claimed:
            said += _remove_from_holder(d, ctx.holder, g)
    # the controller's sets, written afresh; its reset set (today's step) kept as it is
    keep = [es for es in ctrl.emotes if es.fields.get("category") == RECEIVE
            and [a.get("type") for a in es.actions] == [DELETE]]
    k = beats(chance.every, float(D.get_prop(ctrl, D.FLOAT, _PF["HeartbeatInterval"]) or BEAT))
    sets = []
    beat = D.emote_set(ctrl, HEARTBEAT, None)
    beat.fields["style"], beat.fields["substyle"] = tm.NON_COMBAT, tm.READY
    beat.actions = [dict(D.action(0, STAMP, message=timer), order=0)]
    ask = D.emote_set(ctrl, RECEIVE, signal)
    ask.actions = [dict(D.action(0, INQ, message=timer, min=k), order=0)]
    sets += [beat, ask]
    for o, p in zip(chance.outcomes, ladder([o.chance for o in chance.outcomes])):
        es = D.emote_set(ctrl, SUCCESS, timer, p)
        acts = [D.action(0, ERASE, message=timer)]
        if str(o.shout).strip():
            acts.append(D.action(0, BROADCAST, message=str(o.shout).strip()))
        acts += [_then_actions(r, gens) for r in o.rows]
        es.actions = [dict(a, order=i) for i, a in enumerate(acts)]
        sets.append(es)
    ctrl.emotes = sets + keep
    d.made_by[ctrl.class_id] = {"template": KEY, "role": CONTROLLER, "group": ctrl.class_id,
                                "values": {"creature": creature, "signal": signal, "timer": timer, "reset": reset,
                                           "holder": ctx.holder, "extra": EXTRA}}
    d._applied = None
    n = len(chance.outcomes)
    words = gap_words(Chance(creature, chance.every))
    said.append(f"{d.label(ctrl.class_id)}: on hearing \"{signal}\", once {k} of its heartbeats have passed since the "
                f"last ({words}), it does one of {n} by one roll"
                f" ({', '.join(f'{c:g}%' for c in (o.chance for o in chance.outcomes))}), written "
                f"{', '.join(f'{p:g}' for p in ladder([o.chance for o in chance.outcomes]))}.")
    # an event an outcome starts or stops that the project and Base ACE lack: its file written
    said += FS.write_events(d, [r.value for o in chance.outcomes for r in o.rows if r.kind in (START, STOP)])
    return said + FS.drop_events(d)


def d_get(d):
    """A weenie getter over the draft: its weenie, or None."""
    def get(w):
        try:
            return d.peek(w) if w is not None and d.editable(w) else None
        except (ValueError, OSError):
            return None
    return get


def remove(d, ctx, creature, made=None):
    """Take the chance out: the creature's sends, the generators and the controller. One step."""
    made = d.made_by if made is None else made
    old, broken = read(d_get(d), made, creature, ctx.holder)
    if old is None:
        raise ValueError(f"{d.label(creature)}: there is no \"one of these\" to take out. Nothing was changed.")
    w = d.weenie(creature)
    for es in _sets(w, TAUNT):
        es.actions = [a for a in es.actions if not (a.get("type") == SIGNAL_T and
                                                     M.signal_key(a.get("message") or "") == M.signal_key(old.signal))]
    w.emotes = [es for es in w.emotes if es.actions]
    said = [f"{d.label(creature)}: \"When it attacks\", one of these by chance, taken out."]
    for g in old.gens:
        said += _remove_from_holder(d, ctx.holder, g)
    said += _remove_from_holder(d, ctx.holder, old.controller)
    d.made_by.pop(old.controller, None)
    return said + FS.drop_events(d)


def use_copy(d, ctx, creature, wcid, made=None):
    """The creature a "more" row brings, a wave's counted one, replaced by a copy of it made now (its reports to the
    coordinator left out), in that row's generator. One step."""
    import copy as _copy
    made = d.made_by if made is None else made
    old, _b = read(d_get(d), made, creature, ctx.holder)
    gens = [g for g in (old.gens if old else []) if _rows(d.peek(g))[0]["weenie_Class_Id"] == wcid]
    return _copy_into(d, wcid, [(g, 0) for g in gens], _copy)


def _copy_into(d, wcid, places, _copy):
    if not places:
        raise ValueError(f"{d.label(wcid)} is not brought by this. Nothing was changed.")
    src = d.peek(wcid)
    w = _copy.deepcopy(src)
    new = d.take_wcid("Creatures")
    w.retarget(new)
    from ..weenie.identity import suggest_class_name
    w.class_name = suggest_class_name("", new, w.name)
    reports = {M.signal_key(r.get(k) or "") for r in d.made_by.values() if isinstance(r, dict)
               and r.get("template") == "waves" and r.get("role") == "coordinator" for k in ("spawned", "killed")}
    for es in w.emotes:
        es.actions = [a for a in es.actions if not (a.get("type") == SIGNAL_T
                                                     and M.signal_key(a.get("message") or "") in reports)]
    w.emotes = [es for es in w.emotes if es.actions]
    d.weenies[new] = w
    d.new.add(new)
    d._applied = None
    for g, i in places:
        r = d.weenie(g).rows(D.GENERATOR)[i]
        r["weenie_Class_Id"] = new
        D._refresh_comment(d, r)
    return [f"{d.label(new)}: a copy of {d.label(wcid)} with no report to a wave, brought in its place."]


def keep_copy(d, at, row):
    """A "keeps coming" row's creature, a wave's counted one, replaced by a copy of it. One step."""
    import copy as _copy
    wcid = d.peek(at).rows(D.GENERATOR)[row]["weenie_Class_Id"]
    return _copy_into(d, wcid, [(at, row)], _copy)


def add_keep(d, at, wcid=None, alive=10, more=1, every=20.0, pick=None):
    """"+ creatures that keep coming": today's "A creature" under the creature (`templates.add_child`, as "+ Add"
    makes it under a creature box), its counts by today's "How many…" (`draft.set_counts`), and the creature's
    RegenerationInterval set as "A boss with adds" sets it (`templates.boss_adds`). One step."""
    _check_keep(alive, more, every)
    values = {"how": tm.SPAWN, "name": "", "kind": "creature", "count": int(more)}
    before = len(_rows(d.peek(at)))
    if pick is not None and pick[0] == "placeholder":
        said = tm.call(d, "child", at, dict(values, wcid=None, name=pick[1]))
    elif pick is not None:
        from . import copies as cp
        said = cp.add_copied(d, "child", at, dict(values, wcid=None), pick[0], pick[1], pick[2] if len(pick) > 2 else None)
    else:
        said = tm.call(d, "child", at, dict(values, wcid=int(wcid)))
    said += D.set_counts(d, at, before, int(more), int(alive))
    said += _set_every(d, at, every)
    return said + destroy_with(d, at)


def destroy_with(d, at):
    """What keeps coming goes with the creature: GeneratorDestructionType Destroy, unless it goes already (Destroy or
    Kill) or its Death set makes one more pass (module docstring)."""
    w = d.weenie(at)
    if goes_with(w) or makes_on_death(w):
        return []
    D.set_prop(w, D.INT, tm.DESTROY_TYPE, tm.DESTRUCT["Destroy"])
    return [f"{d.label(at)}: GeneratorDestructionType Destroy, so what keeps coming is destroyed when it dies or the "
            f"fight ends."]


def _check_keep(alive, more, every):
    if int(more) < 1 or int(alive) < 1 or int(more) > int(alive):
        raise ValueError("\"More\" is 1 or more, and no more than \"keep … alive\".")
    if float(every) <= 0:
        raise ValueError("\"Every\" is above 0 seconds: a creature with none makes nothing by itself.")


def _set_every(d, at, every):
    w = d.weenie(at)
    have = D.get_prop(w, D.FLOAT, _PF["RegenerationInterval"]) or 0
    if float(have) == float(every):
        return []
    D.set_prop(w, D.FLOAT, _PF["RegenerationInterval"], float(every))
    return [f"{d.label(at)} tops up what keeps coming every {float(every):g} s (RegenerationInterval; one for every "
            f"line)."]


def set_keep(d, at, row, alive, more, every):
    """A "keeps coming" line changed: its row's counts ("How many…") and the creature's interval. One step."""
    _check_keep(alive, more, every)
    r = d.peek(at).rows(D.GENERATOR)[row]
    said = []
    if (r.get("init_Create"), r.get("max_Create")) != (int(more), int(alive)):
        said += D.set_counts(d, at, row, int(more), int(alive))
    return said + _set_every(d, at, every) + destroy_with(d, at)


def remove_keep(d, at, row):
    """× on a "keeps coming" line: today's Remove of that row (`draft.remove_node`). One step."""
    wcid = d.peek(at).rows(D.GENERATOR)[row]["weenie_Class_Id"]
    return D.remove_node(d, at, "spawn", row, wcid)
