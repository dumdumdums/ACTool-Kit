"""Patterns: a timed pattern of hot spots - a ring of damaging spots, then after a
delay a larger ring, then a larger one, everything removed at one moment. The
Encounters panel's "AoE Hot Spots Generators" tab (once "Patterns") is the window on
it (`panels/encounters/patterns.py`).
No Qt here.

**The shape of the code.** A shape gives *groups* of spots (`layout`: one group a
ring) and a *schedule* of steps, each showing some groups and taking others away
(`schedule`). Everything after that - the generators, the controller's script, the
timeline in words, the counts - is worked out from the groups and the steps alone,
so a shape is only another list of spots, and a windmill only another list of steps.
Built: rings; squares (square k's sides k spacings from the centre, 8k
spots at exactly the spacing, each corner once); a cross (2 to 8 arms evenly round, 2
being a line; step j the j-th spot out along every arm); and a windmill (blades that
turn in steps about the centre, one step position a group). Every shape can be
"Turned by" some degrees clockwise. On 7 or 8 arms or blades the spots nearest the
centre would stand closer than the spacing to the next arm's: those of the later arm
are left out (`thinned`; the earlier arm's, or the centre spot, covers the place).

**What is written** (`build`, into an encounter draft, `core.encounter.draft.Draft`,
so the WCIDs, folders, file names and the writing are the Complex Encounter page's):

* the hot spot, when a new one is asked for (`new_hot_spot`); a picked one is named
  by its WCID and not copied or changed;
* one generator a ring (`<Name> Ring <k>`; `<Name> Square <k>`, a cross's `<Name> Step <k>`,
  a windmill position's `<Name> Blades <k>`), whose rows are the ring's spots: one row a
  spot, the hot spot, at the spot's offset from the generator. A graphic shown with a hot
  spot this pattern made (the graphic and the unseen hot spot are two things, his (c)) is
  made by that hot spot, where it lands ("The picture", below); with a picked hot spot of his,
  which is never changed, the graphic is a second row of the ring's at the same offset;
* the steps (`<Name> Steps`), whose rows are the ring generators at its own spot, and
  whose one emote set, its Generation set, is the whole pattern: Generate (the ring
  generators appear), a wait, the first ring's signal, a wait, the next ... and
  DeleteSelf last;
* the run (`<Name> Run`), whose one row is the steps: it makes them as it is made, and on
  the stop signal `<Name>Stop` it deletes itself and everything under it;
* "From a signal": the building block he places (`<Name> Controller`), whose one row is
  the run, made when it hears the start signal. "As it appears": a boss makes the run.

Read in ACE's source (ACEmulator/ACE @ aadedb3, version 1.78; a server runs
1.76.4751; paths under `Source/ACE.Server/`). **None of it has been tried in game.**

* *A hot spot* is WeenieType HotSpot (13, the class `WorldObjects/Hotspot.cs`). What
  touches it is hurt each cycle: the most is Damage (int 44) with the spread
  DamageVariance (float 22) (`WorldObject.cs:807-813`), of DamageType (int 45), only
  while IsHot (bool 55) is on, and monsters only with AffectsAis (bool 57)
  (`Hotspot.cs:39-58, 145-224`). The cycle is HotspotCycleTime (float 105), which the
  server lifts to 1 second when it is under (`:28-33`) - the CycleTime, not each wait:
  with a HotspotCycleTimeVariance each wait is drawn between CycleTime x (1 - variance)
  and CycleTime (`:91-100`), so it can be under 1 second; this builder writes no variance.
  The first tick comes one cycle after the first touch (`:60-88`); ActivationTalk
  (string 17) is said to a player hurt, `%i` the amount (`:223-224`). A touch needs PhysicsState ReportCollisions (`Physics/PhysicsObj.cs:3363`)
  and a Setup with spheres; each tick checks the touch again (`Hotspot.cs:150-162`)
  with the Setup's own spheres and cylinders, not scaled (the lead session's reading of
  `PhysicsObj.cs:478-531`, `PartArray.cs:231-234`): so the new hot spot writes no
  DefaultScale, and the spot's width is the Setup's touch size (`SETUPS`). A new hot
  spot copies the shape of ACE-World's own 4997 Chilly Air Level 1, the commonest of
  the 60 stock hot spots on Setup 0x02000638, without its DefaultScale.
* *Unseen.* Visibility (bool 18) True keeps a thing from every player not in
  `/adminvision` (`WorldObject_Networking.cs:1051, 1360`). The unseen hot spot carries
  it; a graphic that carries it would be seen by nobody (`problems` warns).
* *A generator's first making is at once.* A row's delay is only the wait before it is
  made again (`Entity/GeneratorProfile.cs:106-115, 164-167, 563`); a Generate emote
  (`WorldObjects/Managers/EmoteManager.cs:369-373`) makes every always-made row in one
  pass while there is room (`WorldObject_Generators.cs:108-178, 655-688`), each made
  there and then (`GeneratorProfile.cs:164-224`). So the delays are the controller's
  emote delays, one generator a ring, each told in turn.
* *Nothing makes itself.* A Generic generator (not a Container, no event) makes nothing
  when it starts (`WorldObject_Generators.cs:474-496`), and with RegenerationInterval 0
  (not written) it never regenerates (`WorldObject_Tick.cs:72-78, 121-133`). So the
  ring generators make nothing until their signal, and **the controller never makes a
  ring again**: a ring generator that deletes itself ("one ring at a time") frees its
  row on the steps (`WorldObject.cs:880`, `GeneratorProfile.cs:526-564`), but
  with no regeneration only another Generate would fill it, and the controller's one
  Generate is the first action of its script, run once.
* *The script.* An action waits its own delay after the one before
  (`EmoteManager.cs:1623-1632, 1663-1669`), and a weenie running a set starts no
  other (`:1584`): the steps, running the pattern, hear nothing ("Start, stop, again").
* *Signals.* LocalSignal (`EmoteManager.cs:854-860`) reaches every object of the
  landblock, but the sender, with HearLocalSignals (int 290) within its own
  HearLocalSignalsRadius (int 291) (`Entity/Landblock.cs:985-999`), which runs its
  ReceiveLocalSignal set of that name (`EmoteManager.cs:2055-2058`). The ring
  generators stand at the controller's spot and hear within `RING_HEARING` metres, and
  each pattern's signals carry its own name (`signal_stem`), so two patterns do not
  set each other off.
* *The first wait.* A thing made enters the landblock's list only at the landblock's
  next tick (`Entity/Landblock.cs:632-653, 895`), and a signal is heard only by what is
  on that list (`:985-999`): a ring signal sent in the same moment as the Generate
  would reach no ring generator. The first ring's signal waits `LEAD` seconds.
* *Starting.* The script is the steps' Generation set, which runs as a generator makes
  them (`WorldObject.cs:711-716, 718-733`, `EmoteManager.cs:1933-1936`) - never when a
  thing is placed straight into a landblock. "From a signal": the building block he places
  makes the run on hearing a signal he names, and the run makes the steps. "As it
  appears", the boss's way: a row on the boss makes the run where the boss
  stands, told by a Generate emote (`boss_words`). ("The controller" in this docstring is
  the steps, which held the whole of a pattern before "Start, stop, again".)
* *Where the spots go.* A Specific row with no cell is an offset from the generator,
  turned with its facing while the server's use_generator_rotation_offset is on
  (`GeneratorProfile.cs:320-344`); outdoors a spot on ground too steep, or off the
  landblock, is not made (`:346`, `:428-446`).
* *The picture*.
  A hot spot this pattern made, shown with a graphic, is the generator of its picture
  (`makes_its_picture`): one row, the picture, Specific at offset 0. Any weenie with generator
  rows is a generator (`WorldObject_Generators.cs:27`, the rows read in the constructor,
  `WorldObject.cs:112, 131`); a HotSpot is not a Container, so its generator makes nothing as
  it starts (`WorldObject_Generators.cs:474-496`), and the trigger is a Generation set of one
  Generate. EnterWorld adds the hot spot to its landblock, which places it there and then -
  `AddPhysicsObj` runs enter_world and `SyncLocation` (`Entity/Landblock.cs:820-895`,
  `WorldObject.cs:184-224`) - and only then runs OnGeneration (`WorldObject.cs:718-733`), whose
  Generation set (`EmoteManager.cs:1933-1936`) runs an action with no delay at once
  (`:1584-1640`); Generate (`:369-373`) picks the row and spawns it in the same call
  (`WorldObject_Generators.cs:108-178, 655-688`, `GeneratorProfile.cs:164-224`), at the hot
  spot's settled Location (`GeneratorProfile.cs:320-344`). So the picture is made in the same
  moment as its hot spot, where the server left the hot spot: no tick between them. As the
  run's own Generation set makes the steps, this is the same mechanism pass 2 saw work in
  game. The hot spot has InitGeneratedObjects 0, so the rule that removes a generator made by
  a generator once nothing it made is left (`WorldObject_Generators.cs:562-574`) never removes
  it for losing its picture, and its generator's start ends at once (`:492-494`); and
  GeneratorDestructionType Destroy, so the picture is destroyed with it (`WorldObject.cs:882-888`,
  `WorldObject_Generators.cs:527-551`): one ring at a time, a windmill's step, the end and a stop
  leave nothing standing. It carries none of the generators' four defaults: it hears no signal
  (no listener added to every signal of its landblock, `Entity/Landblock.cs:984-999`) and is
  never used. Being a generator, it is filed and numbered with the project's Generators, as the
  folder index would file it (`core.projects.weenie_kind`: a weenie with generator rows), not
  with Other. What is left (told to him): the picture still runs its own placement from that
  point, so against a wall it can still slide a little; and the slope and landblock check runs
  at the hot spot's settled spot (`GeneratorProfile.cs:346`), so a picture can be refused,
  leaving that hot spot with no picture (a failed first spawn is destroyed, not tried again,
  `:290-310`).
* *Which way is clockwise.* ACE's X is east and Y north (`ACE.Entity/Position.cs:266-272`
  makes X from the east-west coordinate and Y from the north-south one;
  `Entity/PositionExtensions.cs:233-237` prints Y >= 0 as N and X >= 0 as E). Seen from
  above with north up, clockwise is north towards east: a bearing that grows, and the
  same spot written here at (r sin b, r cos b). A pattern started by a boss's Generate
  emote is laid north-up wherever the boss faces: the first spot of a ring due north of
  the boss, every spot with orientation (1,0,0,0) (seen in game, Nov 28, pass 2 A11: the
  boss facing about 26 degrees, ring 1 on the world's axes). So ACE does not turn the
  relative rows of a Generate emote with the boss, and a pattern's direction is the
  world's.
* *A windmill's steps.* Its step positions are shown and taken away again and again,
  where a ring is shown once. A position's generator is taken away as a ring's is: on its
  Off signal it runs DeleteSelf (with no delay, there and then: `EmoteManager.cs:1623-1640`,
  `:313-323`), and as a generator with GeneratorDestructionType Destroy it takes its spots
  with it. Its destruction is reported to the controller (`WorldObject.cs:837, 879-880`,
  `WorldObject_Decay.cs:150-167`, `WorldObject_Generators.cs:562-567`), and since the
  controller's row is made on Destruction with delay 0 (`draft.gen_row`), the row is freed
  and available again at once (`GeneratorProfile.cs:526-564`, `:106-125`). A Generate on
  the controller then makes again every always-made row that is free - the row's own
  object and nothing else, the rest being at their max (`WorldObject_Generators.cs:108-178,
  655-688`, `GeneratorProfile.cs:126-200`). So the controller's script, from the third
  step on, starts each step with a Generate that makes again the position taken away a
  step before; it is then told again only when the windmill comes round, (positions - 2)
  steps later, which must be at least `LEAD` (a thing made is on the landblock's list, and
  hears, only from its next tick): `problems` refuses a faster turn and says the fastest
  allowed. Hence at least `FEWEST_POSITIONS`. The controller is never left with nothing
  made, which would destroy it when a boss made it (`WorldObject_Generators.cs:569-573`):
  every other position stands while one is made again. The step angle is such that a
  blade's tip moves about one spacing a step, and the positions repeat after 360/blades
  degrees (`turning`). A spot's first tick comes one cycle after it is touched, so a step
  no longer than a tick may never hurt: warned, with the fastest turn that still hurts.
  The script is written out step by step (a sender does not hear its own signal,
  `Landblock.cs:985-999`, so it cannot loop on itself); a run past `MOST_STEPS` is warned
  of.
* *The end.* The controller's DeleteSelf (`EmoteManager.cs:313-323`) destroys it, and a
  generator destroyed with GeneratorDestructionType (int 103) Destroy destroys what it
  made (`WorldObject.cs:880-888`, `WorldObject_Generators.cs:527-551`,
  `GeneratorProfile.cs:603-614`): the ring generators, and each of them in turn its
  spots, all at that moment. A Lifespan is checked only on the heartbeat, so it is not
  used for the end.
* *Start, stop, again*. A weenie running a set starts no other (`EmoteManager.cs:1584`),
  so the steps, busy with the pattern, cannot hear a stop; nor can a weenie that deletes
  itself be started again, a placed one coming back only when its landblock loads again
  (`Entity/Landblock.cs:204-246`). So the pattern is three weenies deep. The building block
  he places runs one action, Generate, on the start signal: never busy, never removed. It
  makes the run; a start heard while the run stands finds its one row full and makes
  nothing (`WorldObject_Generators.cs:319-338`). The run's Generation set, run as it is made
  (`WorldObject.cs:710-731`, `EmoteManager.cs:1933-1936`), is one Generate, which makes the
  steps, whose Generation set is the pattern. The run is never busy after that, so it hears
  the stop signal, deletes itself (`EmoteManager.cs:313-323`), and a generator destroyed with
  GeneratorDestructionType Destroy destroys the steps, they the ring generators, these the
  spots (`WorldObject.cs:879-888`, `WorldObject_Generators.cs:527-551`); a destroyed generator
  drops the rest of its script (an action for a detached generator is not run,
  `WorldObject_Tick.cs:144-171`). Its destruction is told to the building block first
  (`WorldObject.cs:879-880`), which frees its row (`GeneratorProfile.cs:526-564`, delay 0:
  at once): the next start signal makes the run again. "Once, then done": when the steps
  delete themselves at the end, the run, made by another generator, a Generic and not a
  Container, with InitGeneratedObjects above 0 and nothing left that it made, destroys
  itself (`WorldObject_Generators.cs:562-574`), freeing the building block's row the same
  way. "Keeps going until stopped": the run has InitGeneratedObjects 0, so that rule never
  removes it, and a RegenerationInterval of `AGAIN_TICK`, so it makes the steps again within
  that time of their end (`WorldObject_Tick.cs:121-135`, `Entity/Landblock.cs:496-507`),
  over and over, until the stop signal. The stop signal is heard within the run's
  HearLocalSignalsRadius (the start signal's, `START_HEARING`) on its landblock
  (`Entity/Landblock.cs:985-999`). A pattern written before this (its script on the weenie
  he placed, or the one a boss made) still runs as written: once, then gone with everything
  until its landblock loads again (a boss can make its again), and it hears no stop signal.

the centre spot belongs to ring 1 (it appears and,
one ring at a time, goes with it); each ring's first spot is due north of the centre;
the overlap is 20% unless changed; `LEAD` is 1 second; "how long it lasts" counts from
the first ring; a new hot spot is filed with the project's Other weenies (the
Project panel's kind for a HotSpot), the controller with its Controllers; the hot spot's
sound and icon are 4997's. Stage 2's: a square's first spot is due north, mid-side; a
cross's or windmill's first arm points north before "Turned by"; "Turned by" turns
clockwise; a cross's centre spot is in its first step, a windmill's in every position; a
windmill's positions are never fewer than 3, its script past 150 steps warned of, and
"Lasts" counts from its first step. "Start, stop, again": "Once, then done" is the default;
the stop signal is `<Name>Stop`, heard within the start signal's distance; the steps are
`<Name> Steps` and the run `<Name> Run`, filed with the Building blocks; a run that keeps going
starts again within `AGAIN_TICK` (1 second).
"""
import math
from dataclasses import dataclass, field, replace

from ..projects import CONTROLS, GENERATORS, GRAPHICS, OTHER
from ..propmeta import ENUMS
from ..weenie.identity import camel, suggest_class_name
from . import draft as D
from . import model as M
from . import templates as T

_PI, _PB, _PF, _PS, _PD = D._PI, D._PB, D._PF, D._PS, D._PD
HOTSPOT = ENUMS["WeenieType"]["HotSpot"]                 # 13
GENERATION = ENUMS["EmoteCategory"]["Generation"]        # 9
RECEIVE = T.RECEIVE                                      # 37
DESTROY = T.DESTRUCT["Destroy"]                          # 2

RING, SQUARE, CROSS, WINDMILL = "ring", "square", "cross", "windmill"
SHAPES = (RING, SQUARE, CROSS, WINDMILL)
SHAPE_WORDS = {RING: "Rings", SQUARE: "Squares", CROSS: "Cross", WINDMILL: "Windmill"}
# a group in words (one, more than one), and the word its generators and signals are named with
GROUP_WORDS = {RING: ("ring", "rings"), SQUARE: ("square", "squares"),
               CROSS: ("step along the arms", "steps along the arms"),
               WINDMILL: ("blade position", "blade positions")}
NAME_WORD = {RING: "Ring", SQUARE: "Square", CROSS: "Step", WINDMILL: "Blades"}
ROLE_WORD = {RING: "ring", SQUARE: "square", CROSS: "step", WINDMILL: "blade position"}
CLOCKWISE, ANTICLOCKWISE = "clockwise", "anticlockwise"
DIRECTIONS = {CLOCKWISE: "Clockwise", ANTICLOCKWISE: "Anticlockwise"}
MOST_ARMS = 8           # a cross's arms, and a windmill's blades
MOST_RINGS = 12         # rings, squares, or spots along an arm or a blade: the form's Rings box, and "Fewest spots"
FEWEST_POSITIONS = 3    # a windmill's step positions: one shown, one going, one being made again
MOST_STEPS = 150        # a windmill's script past this many steps is warned of
THIN = 1e-4             # the hair a spot may be closer than the spacing by before it is left out
STAY, ONE = "stay", "one"                                # rings stay / one ring at a time
BEHAVIOURS = {STAY: "Rings stay", ONE: "One ring at a time"}
SIGNAL, APPEARS = "signal", "appears"                    # how it starts
STARTS = {SIGNAL: "From a signal", APPEARS: "As it appears"}
ONCE, AGAIN = "once", "again"
RUNS = {ONCE: "Once, then done", AGAIN: "Keeps going until stopped"}
AGAIN_TICK = 1.0        # the run's RegenerationInterval, keeps going: the next run begins within this many seconds
STOP_WORD = "Stop"      # the stop signal is the pattern's name in CamelCase and this (`stop_signal`)
LEAD = 1.0              # seconds from the start to the first ring (module docstring, "The first wait")
RING_HEARING = 5        # metres a ring generator hears its controller within: they stand on one spot
START_HEARING = T.RADIUS    # how far the controller hears its start signal: his default for generators, 70
NEAR = 1e-6             # the hair two spots may be closer than the spacing by
MOST_TRIED = 300        # his (d): over 300 things at once gave no hitch in S

# The stock hot spot Setups offered for a new one, with their touch shape: (Setup, words, radius in
# metres, height or None). The lead session's measurement of a real dat; the fallback when no dat has been
# read, every other size coming from the dat's own touch shapes (`core.dat.touchshapes`, which reads the
# same for these three). The width a spot is given by default is twice the radius.
SETUPS = (
    (0x02000638, "Small ball, 1 m across (the shape stock hot spots use)", 0.5, None),
    (0x02001C1A, "Round, 2.5 m across the middle, 1.5 m tall", 2.5, 1.5),
    (0x02000BF4, "Wide round, 13.4 m across the middle, 1.5 m tall", 6.714, 1.476),
)
TOUCH = {s: r for s, _w, r, _h in SETUPS}

# the damage types offered, in plain words (ENUMS["DamageType"])
DAMAGE_TYPES = (("Slashing", "Slash"), ("Piercing", "Pierce"), ("Bludgeoning", "Bludgeon"),
                ("Cold", "Cold"), ("Fire", "Fire"), ("Acid", "Acid"), ("Lightning", "Electric"),
                ("Nether", "Nether"), ("Health (no armour or resistance)", "Health"),
                ("Stamina", "Stamina"), ("Mana", "Mana"))
DAMAGE = ENUMS["DamageType"]

# ACE-World's 4997 Chilly Air Level 1, property by ACE name (module docstring)
HOT_INTS = [("ItemType", ENUMS["ItemType"]["Misc"]), ("EncumbranceVal", 1), ("Mass", 1),
            ("ValidLocations", 0), ("ItemUseable", ENUMS["Usable"]["No"]), ("Value", 1),
            ("PhysicsState", ENUMS["PhysicsState"]["Ethereal"] | ENUMS["PhysicsState"]["ReportCollisions"]),
            ("Active", 0)]
HOT_BOOLS = [("Stuck", True), ("IgnoreCollisions", False), ("ReportCollisions", True), ("Ethereal", True),
             ("GravityStatus", False), ("UiHidden", True), ("IsHot", True)]
HOT_COPY_BOOLS = ("IsHot", "ReportCollisions", "Ethereal")       # what a graphic made a hot spot is given
HOT_DIDS = [("SoundTable", 0x20000054), ("Icon", 0x06001049)]


# ---- the shape -----------------------------------------------------------------

def spacing(width, overlap):
    """The distance between two spots' centres: the width less the overlap (a fraction)."""
    return float(width) * (1.0 - float(overlap))


def ring_size(k):
    """How many spots ring k holds: as many as fit round it at the spacing, the
    circumference over the spacing, rounded down (6, 12, 18, 25, 31 ...)."""
    return int(math.floor(2 * math.pi * k + NEAR)) if k > 0 else 1


@dataclass
class Spot:
    group: int              # 1 for the first ring
    x: float                # metres east of the centre
    y: float                # metres north of the centre
    centre: bool = False


def ring_spots(k, gap):
    """Ring k's spots, k x `gap` from the centre, the first due north."""
    n, r = ring_size(k), k * gap
    return [Spot(k, round(r * math.sin(2 * math.pi * i / n), 6), round(r * math.cos(2 * math.pi * i / n), 6))
            for i in range(n)]


def _at(r, bearing):
    """The point `r` metres from the centre at `bearing` degrees east of north."""
    b = math.radians(bearing)
    return round(r * math.sin(b), 6), round(r * math.cos(b), 6)


def turned(x, y, degrees):
    """(x, y) turned `degrees` clockwise as seen from above: north towards east, x east and y
    north as ACE has them (module docstring, "Which way is clockwise")."""
    t = math.radians(float(degrees or 0))
    return round(x * math.cos(t) + y * math.sin(t), 6), round(-x * math.sin(t) + y * math.cos(t), 6)


def square_spots(k, gap):
    """Square k's spots: its sides k x `gap` from the centre, 2k spots a side at exactly the
    spacing, 8k in all, each corner once; the first due north, then clockwise."""
    h = k * gap
    corners = [(0.0, h), (h, h), (h, -h), (-h, -h), (-h, h), (0.0, h)]
    out = []
    for (ax, ay), (bx, by) in zip(corners, corners[1:]):
        m = int(round(math.hypot(bx - ax, by - ay) / gap))
        out += [Spot(k, round(ax + (bx - ax) * i / m, 6), round(ay + (by - ay) * i / m, 6)) for i in range(m)]
    return out


def thinned(spots, gap):
    """The spots in order, less any closer than the spacing to one kept before it: on 7 or 8
    arms or blades the spots nearest the centre would stand on each other's."""
    kept = []
    for s in spots:
        if all(math.hypot(s.x - o.x, s.y - o.y) >= gap - THIN for o in kept):
            kept.append(s)
    return kept


def arm_groups(spec, gap):
    """A cross: step j is the j-th spot out along each arm, the arms evenly round, the first
    due north (2 arms are a line through the centre)."""
    arms = int(spec.arms)
    return [[Spot(j, *_at(j * gap, 360.0 * i / arms)) for i in range(arms)] for j in range(1, int(spec.rings) + 1)]


def blade_groups(spec, gap):
    """A windmill: one group a step position, its blades evenly round, each `rings` spots
    long; position p is turned p x the step angle from the first, clockwise or the other
    way (`turning`). Only `positions` groups: after 360/blades degrees they repeat."""
    t = turning(spec)
    blades, way = int(spec.blades), 1 if spec.direction == CLOCKWISE else -1
    out = []
    for p in range(t.positions):
        g = [Spot(p + 1, 0.0, 0.0, centre=True)] if spec.centre else []
        g += [Spot(p + 1, *_at(j * gap, 360.0 * i / blades + way * p * t.angle))
              for i in range(blades) for j in range(1, int(spec.rings) + 1)]
        out.append(thinned(g, gap))
    return out


def layout(spec):
    """[[Spot]] a group: for rings, ring 1 first (with the centre spot, when asked for);
    squares likewise; a cross a step along its arms a group; a windmill a step position
    a group. Every spot turned by `spec.turned`."""
    gap = spec.gap if spec.gap else spacing(spec.width, spec.overlap)
    if spec.shape == WINDMILL:
        groups = blade_groups(spec, gap)
    else:
        if spec.shape == SQUARE:
            groups = [square_spots(k, gap) for k in range(1, int(spec.rings) + 1)]
        elif spec.shape == CROSS:
            groups = arm_groups(spec, gap)
        else:
            groups = [ring_spots(k, gap) for k in range(1, int(spec.rings) + 1)]
        if spec.centre and groups:
            groups[0].insert(0, Spot(1, 0.0, 0.0, centre=True))
        if spec.shape == CROSS:
            keep = {id(s) for s in thinned([s for g in groups for s in g], gap)}
            groups = [[s for s in g if id(s) in keep] for g in groups]
    if float(spec.turned or 0):
        groups = [[Spot(s.group, *turned(s.x, s.y, spec.turned), centre=s.centre) for s in g] for g in groups]
    return groups


@dataclass
class Turning:
    """How a windmill turns (`turning`)."""
    positions: int          # step positions before they repeat, after 360/blades degrees
    angle: float            # degrees a step
    per_turn: int           # steps a full turn
    seconds: float          # seconds a step
    steps: int              # steps in the whole run


def turning(spec):
    """A windmill's steps: the step angle is such that a blade's tip moves about one spacing
    a step (its length in spots, L, makes the angle 1/L radians) and the positions repeat
    exactly after 360/blades degrees: positions = 2 pi L / blades, rounded, never under
    FEWEST_POSITIONS. The seconds a step are the seconds a turn over the steps a turn;
    the run is as many steps as start before it ends."""
    blades, length = max(int(spec.blades), 1), max(int(spec.rings), 1)
    positions = max(FEWEST_POSITIONS, int(round(2 * math.pi * length / blades)))
    per_turn = blades * positions
    seconds = round(float(spec.turn) / per_turn, 6) if float(spec.turn) > 0 else 0.0
    steps = max(int(math.ceil(float(spec.lasts) / seconds - NEAR)), 1) if seconds > 0 else 1
    return Turning(positions, 360.0 / per_turn, per_turn, seconds, steps)


def turning_words(spec):
    """What a turn time makes, in words: the steps a turn, each step's seconds, the run's steps."""
    t = turning(spec)
    return (f"{t.per_turn} steps a turn, each {t.seconds:.3g} s; {t.steps} step{'s' if t.steps != 1 else ''} "
            f"in the run; {t.positions} blade positions, used again each time round")


def fastest_hurting(spec, tick):
    """The fastest turn, in tenths of a second, whose steps outlast a tick."""
    return (math.floor(tick * turning(spec).per_turn * 10 + NEAR) + 1) / 10.0


def fastest_back(spec):
    """The fastest turn, in tenths of a second, that leaves LEAD seconds between a blade
    position made again and its being told (module docstring, "A windmill's steps")."""
    t = turning(spec)
    return math.ceil(LEAD * t.per_turn / (t.positions - 2) * 10 - NEAR) / 10.0


@dataclass
class Step:
    at: float               # seconds after the start
    show: list = field(default_factory=list)     # group numbers that appear
    hide: list = field(default_factory=list)     # group numbers that go
    again: bool = False     # the controller first makes again what has gone (a windmill)


def schedule(spec, count):
    """The steps of a pattern of `count` groups: group k appears at LEAD + (k-1) x the
    delay; one ring at a time, the one before goes as it does. A windmill steps round its
    positions, each going as the next appears, and from the third step on the controller
    first makes again the position that went a step before. The end (everything
    removed) is `ends_at`, not a step."""
    out = []
    if spec.shape == WINDMILL:
        t = turning(spec)
        for n in range(t.steps):
            hide = [(n - 1) % t.positions + 1] if n else []
            out.append(Step(round(LEAD + n * t.seconds, 6), [n % t.positions + 1], hide, n >= 2))
        return out
    for k in range(1, count + 1):
        hide = [k - 1] if spec.behaviour == ONE and k > 1 else []
        out.append(Step(round(LEAD + (k - 1) * float(spec.step), 6), [k], hide))
    return out


def ends_at(spec):
    return round(LEAD + float(spec.lasts), 6)


def shown_at(steps, end, t):
    """The groups standing `t` seconds after the start, as the steps (`schedule`) show and take
    them away: none at or after `end`, when everything goes at once. The tab's drawing plays
    the pattern with this, so it cannot disagree with what is written."""
    if t >= end:
        return []
    on = []
    for st in steps:
        if st.at > t:
            break
        on = [k for k in on if k not in st.hide] + [k for k in st.show if k not in on]
    return on


PLAY_MOST = 30.0        # seconds of a pattern played at real time; a longer one is played faster
PLAY_PAUSE = 1.5        # seconds of nothing at the end before the drawing plays it again


def play_speed(end):
    """How much faster than real time the drawing plays a pattern that ends at `end`: 1 up to
    PLAY_MOST seconds, else the whole number that brings it within them."""
    return 1 if end <= PLAY_MOST else int(math.ceil(end / PLAY_MOST - NEAR))


def tied_lasts(count, step):
    """The page's tie: Lasts is the count x the seconds between, so every ring
    gets the same time and the last stays for one more."""
    return round(int(count) * float(step), 6)


def tied_step(count, lasts):
    """The other way: the seconds between are Lasts over the count."""
    return round(float(lasts) / max(int(count), 1), 6)


def damage_range(most, share):
    """(the least, the most) one tick does: a random amount between the most less the share
    and the most (`Entity/BaseDamage.cs:9` MinDamage = MaxDamage x (1 - Variance), drawn by
    `WorldObjects/Hotspot.cs:114-121`); a negative most heals only where the DamageType is Health (`Hotspot.cs:199-208`:
    `UpdateVitalDelta(Health, -amount)`); for the other types the server's own handling is not read."""
    most = int(most)
    return round(most * (1.0 - float(share)), 2), most


# ---- what is asked ---------------------------------------------------------------

@dataclass
class NewHotSpot:
    """A hot spot made from the form."""
    damage_type: str = "Fire"           # ENUMS["DamageType"] name
    damage: int = 10                    # the most one tick does
    variance: float = 0.5               # the spread: 0.5 is from half to all of it
    seconds: float = 2.0                # a tick
    message: str = "You are burned for %i points of damage!"
    unseen: bool = True
    monsters: bool = False              # hurts monsters too (AffectsAis)
    setup: int = SETUPS[0][0]


@dataclass
class PickedWeenie:
    """A weenie picked from the project or Base ACE, as far as the pattern needs it."""
    wcid: int
    name: str = ""
    type: int = None
    setup: int = None
    seconds: float = None               # its HotspotCycleTime
    unseen: bool = False                # carries Visibility True
    look: dict = field(default=None, compare=False)     # `look_of`: what the 3D view of the graphic shows
    weenie: object = field(default=None, compare=False)  # the parsed weenie, for a copy of it (`graphic_hot`)
    new: bool = False                   # a graphic from a Setup of the Graphics list: written new (`new_picture`)


# ValidLocations that ACE dresses a body with (Clothing, Armor, Cloak: Creature_Networking.cs:157),
# as core.weenie.appearance.COVERS
_COVERS = 0x80000000 | 0x1FF | 0x7E00 | 0x08000000


def look_of(w):
    """A parsed weenie's look as core.look3d shows it, as the Weenie panel's Look tab reads it:
    Setup (DID 1), ClothingBase (DID 7), PaletteBase (DID 6), PaletteTemplate (int 3), Shade
    (float 12), DefaultScale (float 39) and whether it is worn (ValidLocations, int 9)."""
    return {"setup": D.get_prop(w, D.DID, _PD["Setup"]) or 0,
            "cloth": D.get_prop(w, D.DID, _PD["ClothingBase"]) or 0,
            "base": D.get_prop(w, D.DID, _PD["PaletteBase"]) or 0,
            "template": D.get_prop(w, D.INT, _PI["PaletteTemplate"]),
            "shade": D.get_prop(w, D.FLOAT, _PF["Shade"]),
            "scale": D.get_prop(w, D.FLOAT, _PF["DefaultScale"]),
            "worn": bool((D.get_prop(w, D.INT, _PI["ValidLocations"]) or 0) & _COVERS),
            "wcid": w.class_id, "name": f"{w.class_id} {w.name or ''}".strip()}


def picked(w):
    """A `PickedWeenie` from a parsed weenie."""
    return PickedWeenie(w.class_id, w.name or "", w.type, D.get_prop(w, D.DID, _PD["Setup"]),
                        D.get_prop(w, D.FLOAT, _PF["HotspotCycleTime"]),
                        bool(D.get_prop(w, D.BOOL, _PB["Visibility"])), look_of(w), w)


@dataclass
class Spec:
    name: str = "Fire Rings"
    shape: str = RING
    rings: int = 3                      # rings or squares; a cross's arms or a windmill's blades long, in spots
    width: float = 1.0                  # a spot's width in metres
    overlap: float = 0.2                # a fraction of the width
    centre: bool = False
    step: float = 3.0                   # seconds between rings
    lasts: float = 12.0                 # seconds from the first ring to the end
    behaviour: str = STAY
    hot: object = field(default_factory=NewHotSpot)    # NewHotSpot or PickedWeenie
    graphic: PickedWeenie = None
    start: str = SIGNAL
    signal: str = ""                    # the start signal, "From a signal"
    hearing: int = START_HEARING
    turned: float = 0.0                 # degrees clockwise from north, every shape
    arms: int = 4                       # a cross's arms: 2 is a line
    blades: int = 3                     # a windmill's blades
    turn: float = 24.0                  # seconds a windmill takes to turn once
    direction: str = CLOCKWISE          # as seen from above
    spacing: str = None                 # BY_OVERLAP (None) or FEWEST: worked out from the reach (`fewest`)
    gap: float = None                   # the spacing between spots' middles, when worked out (`effective`)
    graphic_hot: bool = False           # the graphic's own copy is the hot spot: one thing a spot (`build`)
    runs: str = ONCE                    # ONCE: through once, then ready again; AGAIN: over and over until stopped


def default_width(hot, touch=None):
    """Twice the hot spot Setup's touch radius: from `touch` ({Setup: radius}, the dat's touch
    shapes, when read), else where the Setup is a stock one listed; else None."""
    setup = getattr(hot, "setup", None)
    r = (touch or {}).get(setup, TOUCH.get(setup))
    return None if r is None else round(2 * r, 6)


def tick_of(hot):
    """Seconds a tick of this hot spot, as the server takes its CycleTime (never under 1; a
    CycleTimeVariance, which is not written here, could shorten a single wait), or None."""
    s = getattr(hot, "seconds", None)
    return None if s is None else max(float(s), 1.0)


def signal_stem(name):
    """The pattern's signals begin with its name in CamelCase (`<Stem>Ring1`, `<Stem>Ring1Off`)."""
    return camel(name)


def stop_signal(spec):
    """The signal that ends the pattern at once, wherever it is: `<Stem>Stop`."""
    return f"{signal_stem(spec.name)}{STOP_WORD}"


def group_count(spec):
    """How many groups the pattern has: rings, squares, steps along the arms, or a windmill's
    step positions."""
    return turning(spec).positions if spec.shape == WINDMILL else int(spec.rings)


def signals_of(spec, count=None):
    """{group: (its signal, its signal to go or None)}: `<Stem>Ring1`, `<Stem>Square1`,
    `<Stem>Step1` (a cross) or `<Stem>Blades1` (a windmill's position), and the same with
    `Off` for a group some step takes away."""
    stem, word = signal_stem(spec.name), NAME_WORD.get(spec.shape, "Ring")
    count = group_count(spec) if count is None else count
    hidden = {k for st in schedule(spec, count) for k in st.hide}
    return {k: (f"{stem}{word}{k}", f"{stem}{word}{k}Off" if k in hidden else None)
            for k in range(1, count + 1)}


# ---- reach and coverage (core/encounter/reach.py) -------------------------------------

BY_OVERLAP, FEWEST = None, "fewest"
FEWEST_FROM, FEWEST_STEP = 2.0, 0.97     # tried from twice the reach down, 3% at a time
FEWEST_SAMPLES = 2000   # the points each spacing tried is sampled at, at most (core.encounter.reach.MOST_SAMPLES)
# the stock hot spot Setups' shapes when no dat is read: (kind, a ball's centre or a
# cylinder's foot off the ground, radius, height) - the lead session's reading of a real dat,
# the heights not measured here
STOCK_SHAPES = {0x02000638: ("sphere", 0.0, 0.5, 0.0), 0x02001C1A: ("cylinder", 0.0, 2.5, 1.5),
                0x02000BF4: ("cylinder", 0.0, 6.714, 1.476)}


def coverage(spec, reach_m, most=None):
    """(reach.Pockets at the pattern's worst moment, its group or 0 for all at once): every
    group at once for rings that stay and a cross; each group by itself one at a time; each
    position of a windmill by itself."""
    from . import reach as R
    one = spec.behaviour == ONE or spec.shape == WINDMILL
    return R.pattern_pockets(layout(spec), reach_m, spec.shape, spec.behaviour, spec.turned, one=one, most=most)


def fewest(spec, reach_m):
    """The widest spacing at which the pattern leaves no safe place, covering the ground it
    covers "By overlap" (its outermost spots as far out): (spacing, rings) - the rings (squares,
    spots along an arm) the fewest that reach as far - or None (no reach; a windmill, whose
    size is its blades'; or more than `MOST_RINGS` rings would be needed)."""
    if not reach_m or spec.shape == WINDMILL:
        return None
    far = int(spec.rings) * spacing(spec.width, spec.overlap)
    g = FEWEST_FROM * reach_m
    while g >= 0.1 * reach_m:
        rings = max(1, int(math.ceil(far / g - NEAR)))
        if rings > MOST_RINGS:
            return None                     # as many as a pattern can have, and still a safe place
        trial = replace(spec, gap=g, rings=rings, spacing=BY_OVERLAP)
        if coverage(trial, reach_m, FEWEST_SAMPLES)[0].none:
            return round(g, 4), rings
        g *= FEWEST_STEP
    return None


def fewest_needs(spec, reach_m):
    """The fewest rings "Fewest spots" could write: its widest spacing (twice the reach) out to
    where the outermost spots stand by overlap; 0 with no reach. A spot width typed far wider
    than the shape that hurts (50 m for a 0.5 m ball: 70 rings at the least; it made 32,314 spots) is past
    `MOST_RINGS`, where `fewest` stops before sampling anything, and the page says so."""
    if not reach_m or spec.shape == WINDMILL:
        return 0
    far = int(spec.rings) * spacing(spec.width, spec.overlap)
    return max(1, int(math.ceil(far / (FEWEST_FROM * reach_m) - NEAR)))


_ASK = object()


def effective(spec, reach_m, found=_ASK):
    """The spec as written: "Fewest spots with no safe place" puts in the spacing and the
    rings `fewest` finds (or `found`, its answer already had), Lasts kept as long after the
    last ring as it was; By overlap, or no reach, as it is."""
    if spec.spacing != FEWEST:
        return spec
    got = fewest(spec, reach_m) if found is _ASK else found
    if got is None:
        return spec
    gap, rings = got
    lasts = float(spec.lasts) - (int(spec.rings) - rings) * float(spec.step)
    return replace(spec, gap=gap, rings=rings, lasts=round(max(lasts, 0.1), 6))


def spots_of(spec):
    return sum(len(g) for g in layout(spec))


# ---- checking, before anything is made ---------------------------------------------

def per_spot(spec):
    """Things a spot: the graphic and the hot spot, or one when the graphic is the hot spot."""
    return 2 if spec.graphic is not None and not graphic_is_hot(spec) else 1


def is_working_hot_spot(w):
    """A picked weenie that already hurts: type HotSpot with IsHot (`Hotspot.cs`)."""
    return (w is not None and w.type == HOTSPOT and w.weenie is not None
            and bool(D.get_prop(w.weenie, D.BOOL, _PB["IsHot"])))


def graphic_is_hot(spec):
    """The graphic is the hot spot: asked for (`graphic_hot`), or already a working hot spot."""
    return spec.graphic is not None and (bool(spec.graphic_hot) or is_working_hot_spot(spec.graphic))


def at_most(spec, groups):
    """The most spot things in the world at once: all of them while rings stay, or the
    largest two rings next to each other one at a time (both stand for the moment the
    next appears)."""
    n = [len(g) for g in groups]
    if not n:
        return 0
    if spec.behaviour == ONE or spec.shape == WINDMILL:
        most = max([n[0]] + [a + b for a, b in zip(n, n[1:])])
    else:
        most = sum(n)
    return most * per_spot(spec)


def _n(n, word, words=None):
    return f"{n} {word if n == 1 else (words or word + 's')}"


def counts_line(spec, groups):
    spots = sum(len(g) for g in groups)
    most = f"{at_most(spec, groups)} things at the most"
    long = _n(int(spec.rings), "spot")
    if spec.shape == WINDMILL:
        each = max((len(g) for g in groups), default=0)
        return (f"{_n(int(spec.blades), 'blade')} {long} long, {_n(len(groups), 'position')} of "
                f"{_n(each, 'spot')}, {most}")
    if spec.shape == CROSS:
        return f"{_n(int(spec.arms), 'arm')} {long} long, {_n(spots, 'spot')}, {most}"
    word = "square" if spec.shape == SQUARE else "ring"
    return f"{_n(len(groups), word)}, {_n(spots, 'spot')}, {most}"


# the start signal missing: said by the problems and by the page's play button
NO_SIGNAL = "Nothing starts this yet: write the signal's name under How it starts."


def problems(spec, taken=(), touch=None):
    """(what stops it being written, what he should know): plain sentences. `taken`
    is the signal names already used in the project (any case); `touch` the dat's touch
    shapes as {Setup: radius}, when they have been read (None: only the stock sizes known)."""
    stop, warn = [], []
    name = str(spec.name or "").strip()
    if not name or not signal_stem(name):
        stop.append("Give the pattern a name (letters or digits): its signals are named after it.")
    wind = spec.shape == WINDMILL
    if spec.shape not in SHAPES:
        stop.append("Choose a shape: rings, squares, a cross or a windmill.")
    if int(spec.rings) < 1:
        stop.append({SQUARE: "A pattern needs at least one square.", CROSS: "An arm needs at least one spot.",
                     WINDMILL: "A blade needs at least one spot."}.get(spec.shape,
                                                                         "A pattern needs at least one ring."))
    if spec.shape == CROSS and not 2 <= int(spec.arms) <= MOST_ARMS:
        stop.append(f"A cross has from 2 arms (a line) up to {MOST_ARMS}.")
    if wind and not 1 <= int(spec.blades) <= MOST_ARMS:
        stop.append(f"A windmill has from 1 blade up to {MOST_ARMS}.")
    if wind and not float(spec.turn) > 0:
        stop.append("Give the seconds a windmill takes to turn once.")
    if not float(spec.width or 0) > 0:
        stop.append("Give the spots a width: how far across one spot's damage reaches, in metres.")
    if not 0 <= float(spec.overlap) < 0.95:
        stop.append("The overlap is from 0% up to 90%.")
    if float(spec.step) < 0:
        stop.append("The delay between rings cannot be below 0.")
    last = 0.0 if wind else (int(spec.rings) - 1) * float(spec.step)
    one, many = GROUP_WORDS.get(spec.shape, GROUP_WORDS[RING])
    if float(spec.lasts) < last:
        stop.append(f"It ends {float(spec.lasts):g} s after the first {one}, before {one} {int(spec.rings)} "
                    f"appears ({last:g} s after the first): make it last longer, or the {many} come sooner.")
    elif float(spec.lasts) <= 0:
        stop.append(f"Give how long it lasts: the seconds from the first {one} until everything goes.")
    if spec.graphic_hot and (spec.graphic is None or (spec.graphic.weenie is None and not spec.graphic.new)):
        stop.append("The graphic's own weenie is not read, so no copy of it can be made the hot spot: "
                    "choose the graphic again.")
    elif spec.hot is None and not spec.graphic_hot:
        stop.append("Choose the hot spot: a new one, or one already made.")
    if spec.start == SIGNAL:
        sig = str(spec.signal or "").strip()
        if not sig:
            stop.append(NO_SIGNAL)
        elif " " in sig or "_" in sig:
            stop.append(f"Signal names are CamelCase, with no spaces or underscores (\"{camel(sig)}\").")
    if name:
        keys = {M.signal_key(t) for t in taken}
        mine = [s for pair in signals_of(spec).values() for s in pair if s] + [stop_signal(spec)]
        clash = [s for s in mine if M.signal_key(s) in keys]
        if clash:
            stop.append(f"The project already has a signal named {clash[0]}: give this pattern another name, "
                        f"so one pattern does not set off the other.")
        if spec.start == SIGNAL and M.signal_key(spec.signal or "") in {M.signal_key(s) for s in mine}:
            stop.append(f"The start signal must not be one of the pattern's own {one} signals, nor its stop "
                        f"signal {stop_signal(spec)}.")
    if spec.runs not in RUNS:
        stop.append("Choose how it runs: once, then done, or keeps going until stopped.")
    if isinstance(spec.hot, PickedWeenie) and spec.hot.type is not None and spec.hot.type != HOTSPOT:
        warn.append(f"{spec.hot.wcid} {spec.hot.name} is not a hot spot: it will not hurt anyone.")
    if isinstance(spec.hot, PickedWeenie) and spec.hot.type == HOTSPOT and spec.hot.setup not in TOUCH:
        if touch is None:
            warn.append(f"The size of {spec.hot.wcid} {spec.hot.name}'s touch is not known here: check the "
                        f"spot width yourself.")
        elif spec.hot.setup not in touch:
            warn.append(f"{spec.hot.wcid} {spec.hot.name}'s Setup has no touch shape in the dat: it cannot "
                        f"hurt anyone.")
    if spec.graphic is not None and spec.graphic.unseen:
        warn.append(f"The graphic {spec.graphic.wcid} {spec.graphic.name} is set to be unseen "
                    f"(Visibility): players will not see it.")
    tick = tick_of(spec.hot)
    t = turning(spec) if wind and not stop else None
    if t is not None and (t.positions - 2) * t.seconds < LEAD:
        stop.append(f"At {float(spec.turn):g} s a turn a blade position is made again only "
                    f"{(t.positions - 2) * t.seconds:.3g} s before it is needed, and the server needs "
                    f"{LEAD:g} s: turn it in {fastest_back(spec):g} s or more.")
    if tick is not None and int(spec.rings) >= 1 and wind and t is not None:
        if t.seconds <= tick:
            warn.append(f"Each step lasts only {t.seconds:.3g} s, and the hot spot hurts once every {tick:g} s, "
                        f"starting one tick after someone steps on it: a blade may move on before it ever hurts "
                        f"anyone. The fastest turn that still hurts is {fastest_hurting(spec, tick):g} s.")
    elif tick is not None and int(spec.rings) >= 1:
        if spec.behaviour == ONE and int(spec.rings) > 1 and float(spec.step) <= tick:
            warn.append(f"Each {one} stays only {float(spec.step):g} s, and the hot spot hurts once every "
                        f"{tick:g} s, starting one tick after someone steps on it: a {one} may go before it "
                        f"ever hurts anyone.")
        stays = float(spec.lasts) - last
        if stays <= tick and not stop:
            warn.append(f"The last {one} stays only {stays:g} s, no longer than one tick ({tick:g} s): it may go "
                        f"before it ever hurts anyone.")
    if t is not None and t.steps > MOST_STEPS:
        warn.append(f"The building block's script is {t.steps} steps long ({len(script_actions(spec))} actions): "
                    f"more than the {MOST_STEPS} thought sensible. A shorter run, or a slower turn, keeps it "
                    f"shorter.")
    if not stop:
        groups = layout(spec)
        if at_most(spec, groups) > MOST_TRIED:
            warn.append(f"{at_most(spec, groups)} things at once: more than the {MOST_TRIED} tried in game so far.")
    return stop, warn


# ---- the weenies -----------------------------------------------------------------

def hot_copy(d, name, graphic, hot):
    """The pattern's own copy of a graphic made into a hot spot: every row of the graphic under a new WCID of the project, type HotSpot,
    the form's damage, tick and message, and IsHot, ReportCollisions and Ethereal as a stock
    hot spot carries them (`HOT_BOOLS`); no Visibility row, so it is seen; nothing else of it
    changed, its look untouched. The picked weenie is never changed."""
    import copy
    w = copy.deepcopy(graphic.weenie)
    wcid = d.take_wcid(OTHER)
    w.retarget(wcid)
    D.set_prop(w, D.STRING, _PS["Name"], name)
    w.class_name = suggest_class_name("", wcid, name)
    w.type = HOTSPOT
    w.newline = "\n"
    w.warnings = []
    D.set_prop(w, D.INT, _PI["Damage"], int(hot.damage))
    D.set_prop(w, D.INT, _PI["DamageType"], DAMAGE[hot.damage_type])
    for n in HOT_COPY_BOOLS:
        D.set_prop(w, D.BOOL, _PB[n], dict(HOT_BOOLS)[n])
    w.tables[D.BOOL] = [r for r in w.rows(D.BOOL) if r.get("type") != _PB["Visibility"]]
    if hot.monsters:
        D.set_prop(w, D.BOOL, _PB["AffectsAis"], True)
    D.set_prop(w, D.FLOAT, _PF["DamageVariance"], float(hot.variance))
    D.set_prop(w, D.FLOAT, _PF["HotspotCycleTime"], max(float(hot.seconds), 1.0))
    if str(hot.message or "").strip():
        D.set_prop(w, D.STRING, _PS["ActivationTalk"], str(hot.message).strip())
    d.weenies[wcid] = w
    d.new.add(wcid)
    d._applied = None
    return w


def from_setup(setup, name=""):
    """A graphic to be made from a Setup of the Graphics list (a `PickedWeenie` with `new`): written
    as a new weenie of the project by `build`, as the new hot spot is (`new_picture`, or a seen
    hot spot of that Setup when it is its own hot spot)."""
    words = name or f"Setup 0x{int(setup):08X}"
    return PickedWeenie(0, words, HOTSPOT, int(setup), look={"setup": int(setup), "name": words}, new=True)


def new_picture(d, name, setup):
    """A graphic from a Setup: the new hot spot's weenie (`new_hot_spot`, copied from ACE-World's
    4997) with that Setup and no Visibility, so it is seen (three graphics
    copied as type HotSpot, no Visibility line, all seen) and the in-game measuring of Nov 23
    - and no IsHot, so it hurts nobody: a HotSpot's tick does nothing
    to a creature touching it unless IsHot is set (`WorldObjects/Hotspot.cs:166`, `if (!IsHot)
    return;`, before any damage, sound, message or emote; IsHot is false when absent, `:135-139`;
    read at `aadedb3`). Nor any damage row, which nothing then reads."""
    w = d.new_weenie(name, HOTSPOT, kind=GRAPHICS, label="Graphic")      # Graphics folder, Template "Graphic"
    for n, v in HOT_INTS:
        D.set_prop(w, D.INT, _PI[n], v)
    for n, v in HOT_BOOLS:
        if n != "IsHot":
            D.set_prop(w, D.BOOL, _PB[n], v)
    D.set_prop(w, D.DID, _PD["Setup"], int(setup))
    for n, v in HOT_DIDS:
        D.set_prop(w, D.DID, _PD[n], v)
    return w


def new_hot_spot(d, name, hot, kind=OTHER):
    """A new hot spot weenie from the form (module docstring), its WCID from `kind`'s band."""
    w = d.new_weenie(name, HOTSPOT, kind=kind, label="")
    for n, v in HOT_INTS:
        D.set_prop(w, D.INT, _PI[n], v)
    D.set_prop(w, D.INT, _PI["Damage"], int(hot.damage))
    D.set_prop(w, D.INT, _PI["DamageType"], DAMAGE[hot.damage_type])
    for n, v in HOT_BOOLS:
        D.set_prop(w, D.BOOL, _PB[n], v)
    if hot.unseen:
        D.set_prop(w, D.BOOL, _PB["Visibility"], True)
    if hot.monsters:
        D.set_prop(w, D.BOOL, _PB["AffectsAis"], True)
    D.set_prop(w, D.FLOAT, _PF["DamageVariance"], float(hot.variance))
    D.set_prop(w, D.FLOAT, _PF["HotspotCycleTime"], max(float(hot.seconds), 1.0))
    if str(hot.message or "").strip():
        D.set_prop(w, D.STRING, _PS["ActivationTalk"], str(hot.message).strip())
    D.set_prop(w, D.DID, _PD["Setup"], int(hot.setup))
    for n, v in HOT_DIDS:
        D.set_prop(w, D.DID, _PD[n], v)
    return w


def _generator(d, name, kind):
    """A generator with the author's defaults (`templates.new_generator`'s), of this kind
    (its WCID band and label), that makes nothing by itself (no RegenerationInterval)
    and destroys what it made when it goes."""
    w = d.new_weenie(name, T.GENERIC, full=True, kind=kind)
    for table, owner, values in ((D.INT, _PI, T.GEN_INTS), (D.BOOL, _PB, T.GEN_BOOLS),
                                 (D.DID, _PD, T.GEN_DIDS), (D.FLOAT, _PF, T.GEN_FLOATS)):
        for n, v in values:
            D.set_prop(w, table, owner[n], v)
    D.set_prop(w, D.INT, T.DESTROY_TYPE, DESTROY)
    return w


def makes_its_picture(d, hot, picture):
    """The hot spot `hot` (a weenie this pattern made) made the generator of its picture (module
    docstring, "The picture"): one row, the picture, at offset 0 from where the hot spot lands; a
    Generation set of one Generate, run as the hot spot enters the world; InitGeneratedObjects 0,
    so losing its picture never removes the hot spot; and GeneratorDestructionType Destroy, so
    the picture goes when the hot spot does. None of the generators' four defaults: it hears no
    signal and is never used."""
    _rows(d, hot, [_row_at(d, hot.class_id, picture)])
    D.set_prop(hot, D.INT, M.INIT_GENERATED, 0)
    D.set_prop(hot, D.INT, T.DESTROY_TYPE, DESTROY)
    T._set(hot, GENERATION, None, [D.action(0, T.GENERATE)])
    return hot


def _row_at(d, owner, wcid, x=0.0, y=0.0):
    r = D.gen_row(owner, wcid)
    r["origin_X"], r["origin_Y"] = x, y
    D._refresh_comment(d, r)
    return r


def _rows(d, w, rows):
    before = D.room(w)
    w.tables.setdefault(D.GENERATOR, []).extend(rows)
    D.fit_counts(d, w, before)


@dataclass
class Made:
    hot: int = None                     # the hot spot's WCID (new or picked)
    graphic: int = None
    rings: list = field(default_factory=list)       # each group's generator WCID (ring, square, step, position)
    controller: int = None              # the steps: the weenie whose one set is the whole pattern, run once
    run: int = None                     # the run: makes the steps, ends everything on the stop signal
    block: int = None                   # the building block he places ("From a signal"): makes the run
    new: list = field(default_factory=list)         # [(role, wcid)] of the weenies made, in order


def build(d, spec):
    """Make the pattern's weenies in the draft `d` (module docstring). Raises ValueError
    with the first thing that stops it. Returns a `Made`."""
    stop, _warn = problems(spec)
    if stop:
        raise ValueError(stop[0])
    name = str(spec.name).strip()
    groups = layout(spec)
    steps = schedule(spec, len(groups))
    sigs = signals_of(spec, len(groups))
    word, role = NAME_WORD.get(spec.shape, "Ring"), ROLE_WORD.get(spec.shape, "ring")
    made = Made()
    one = graphic_is_hot(spec)
    # the hot spot makes its own picture where it lands: only a hot spot this pattern made - a picked one of his is never changed, and
    # keeps its picture as a second row of the ring generator
    pictured = spec.graphic is not None and isinstance(spec.hot, NewHotSpot) and not one
    if one and is_working_hot_spot(spec.graphic) and not spec.graphic_hot:
        made.hot = int(spec.graphic.wcid)          # already a working hot spot: used as it is
    elif one and spec.graphic.new:                 # a Setup of the list, its own hot spot: seen, and hurting
        hot = spec.hot if isinstance(spec.hot, NewHotSpot) else NewHotSpot()
        w = new_hot_spot(d, f"{name} Hot Graphic", replace(hot, setup=spec.graphic.setup, unseen=False))
        made.hot = w.class_id
        made.new.append(("hot spot (the graphic, from its Setup)", w.class_id))
    elif one:
        hot = spec.hot if isinstance(spec.hot, NewHotSpot) else NewHotSpot()
        w = hot_copy(d, f"{name} Hot Graphic", spec.graphic, hot)
        made.hot = w.class_id
        made.new.append(("hot spot (the graphic's copy)", w.class_id))
    elif isinstance(spec.hot, NewHotSpot):
        # a hot spot that makes its picture is a generator: filed, and numbered, with the Generators
        hot_w = new_hot_spot(d, f"{name} Hot Spot", spec.hot, GENERATORS if pictured else OTHER)
        made.hot = hot_w.class_id
        made.new.append(("hot spot", hot_w.class_id))
    else:
        made.hot = int(spec.hot.wcid)
    made.graphic = int(spec.graphic.wcid) if spec.graphic is not None and not one else None
    if made.graphic is not None and spec.graphic.new:      # a Setup of the list as the picture: made, and inert
        w = new_picture(d, f"{name} Graphic", spec.graphic.setup)
        made.graphic = w.class_id
        made.new.append(("graphic (from its Setup, hurts nobody)", w.class_id))
    if pictured:
        makes_its_picture(d, hot_w, made.graphic)
    for k, group in enumerate(groups, 1):
        g = _generator(d, f"{name} {word} {k}", GENERATORS)
        rows = []
        for s in group:
            if made.graphic is not None and not pictured:
                rows.append(_row_at(d, g.class_id, made.graphic, s.x, s.y))
            rows.append(_row_at(d, g.class_id, made.hot, s.x, s.y))
        _rows(d, g, rows)
        D.set_prop(g, D.INT, M.HEAR_RADIUS, RING_HEARING)
        on, off = sigs[k]
        T._set(g, RECEIVE, on, [D.action(0, T.GENERATE)])
        if off:
            T._set(g, RECEIVE, off, [D.action(0, T.DELETE_SELF)])
        made.rings.append(g.class_id)
        made.new.append((f"{role} {k} generator", g.class_id))
    # the steps: its one set, run as it is made, is the whole pattern (module docstring, "Start, stop, again")
    c = _generator(d, f"{name} Steps", CONTROLS)
    _rows(d, c, [_row_at(d, c.class_id, g) for g in made.rings])
    T._set(c, GENERATION, None, script_actions(spec, steps, sigs))
    made.controller = c.class_id
    made.new.append(("the steps (runs the pattern once)", c.class_id))
    # the run: makes the steps as it is made, and on the stop signal removes itself and everything under it
    r = _generator(d, f"{name} Run", CONTROLS)
    _rows(d, r, [_row_at(d, r.class_id, c.class_id)])
    D.set_prop(r, D.INT, M.HEAR_RADIUS, int(spec.hearing))
    T._set(r, GENERATION, None, [D.action(0, T.GENERATE)])
    T._set(r, RECEIVE, stop_signal(spec), [D.action(0, T.DELETE_SELF)])
    if spec.runs == AGAIN:          # never removed with the steps, and makes them again by itself
        D.set_prop(r, D.INT, M.INIT_GENERATED, 0)
        D.set_prop(r, D.FLOAT, _PF["RegenerationInterval"], AGAIN_TICK)
    made.run = r.class_id
    made.new.append(("the run (ends it on its stop signal)", r.class_id))
    if spec.start == SIGNAL:        # the building block he places: makes the run on the start signal
        b = _generator(d, f"{name} Controller", CONTROLS)
        _rows(d, b, [_row_at(d, b.class_id, r.class_id)])
        D.set_prop(b, D.INT, M.HEAR_RADIUS, int(spec.hearing))
        T._set(b, RECEIVE, str(spec.signal).strip(), [D.action(0, T.GENERATE)])
        made.block = b.class_id
        made.new.append(("building block", b.class_id))
    return made


def roles_of(made):
    """Each file's role as `build` names it (`Made.new`), in order, made unique: a role met again takes " (2)"."""
    out, seen = [], {}
    for role, w in made.new:
        seen[role] = seen.get(role, 0) + 1
        out.append((role if seen[role] == 1 else f"{role} ({seen[role]})", w))
    return out


def build_numbered(d, spec, start=None, hand=None):
    """`build` with its WCIDs given out as the AoE page's WCIDs heading says: counting up from `start` past every number taken (`Draft.take_wcid` with `first_wcid`), or the
    project's next free by kind as before when `start` is None; a file in `hand` ({role: WCID}, the roles of
    `roles_of`) takes the number set by hand as it is made, and the counting passes every number set by hand,
    so the others count on as if it were not there and no two files share one (a number set by hand for two
    roles: the first keeps it). With numbers set by hand the pattern is built twice in `d`, a new draft: once
    to learn which new weenie each role is, then for real. Returns the `Made`."""
    hand = {r: int(w) for r, w in (hand or {}).items() if w}
    if start:
        d.first_wcid = int(start)
    d.reserved = set(hand.values())
    if not hand:
        return build(d, spec)
    before = d._state()
    d.wcid_log = []
    made = build(d, spec)
    order = {w: i for i, w in enumerate(d.wcid_log)}
    d._restore(before)
    queue, given = [None] * len(d.wcid_log), set()
    for r, w in roles_of(made):
        if r in hand and hand[r] not in given and w in order:
            given.add(hand[r])
            queue[order[w]] = hand[r]
    d.wcid_log, d.wcid_queue = None, queue
    try:
        return build(d, spec)
    finally:
        d.wcid_queue = []


def wcid_used(wcid, projects):
    """Who already has `wcid`, in words, or "": a weenie file of a project (`Projects.who_has`) or a weenie of
    the library (`Projects.stock_name`). The AoE page's WCIDs heading warns with it."""
    if projects is None:
        return ""
    who = projects.who_has(wcid) if hasattr(projects, "who_has") else []
    if who:
        return f"already used by {who[0].found.name or 'a weenie'} in project {who[0].project}"
    stock = projects.stock_name(wcid) if hasattr(projects, "stock_name") else None
    return f"already used by the library's {stock}" if stock else ""


def script_actions(spec, steps=None, sigs=None):
    """The controller's one emote set, in order: Generate (every group generator appears),
    then each step - a windmill's Generate first, making again the position that went a
    step before, then its signals - and DeleteSelf last. Each action's delay is the wait
    after the one before it."""
    if steps is None:
        steps = schedule(spec, group_count(spec))
    if sigs is None:
        sigs = signals_of(spec, group_count(spec))
    acts, now = [D.action(0, T.GENERATE)], 0.0
    for st in steps:
        first = True
        if st.again:
            acts.append(D.action(0, T.GENERATE, delay=round(st.at - now, 6)))
            first = False
        for k in st.show:
            acts.append(D.action(0, T.LOCAL_SIGNAL, message=sigs[k][0],
                                 delay=round(st.at - now, 6) if first else 0))
            first = False
        for k in st.hide:
            acts.append(D.action(0, T.LOCAL_SIGNAL, message=sigs[k][1], delay=0))
        now = st.at
    acts.append(D.action(0, T.DELETE_SELF, delay=round(ends_at(spec) - now, 6)))
    return acts


def script_times(w):
    """[(seconds from the start, emote type, message)] of a controller's pattern set,
    each action's delay added to those before it: how the server runs it."""
    out = []
    for es in w.emotes:
        if es.fields.get("category") not in (RECEIVE, GENERATION):
            continue
        t = 0.0
        for a in sorted(es.actions, key=lambda a: a.get("order") or 0):
            t += float(a.get("delay") or 0)
            out.append((round(t, 6), a.get("type"), a.get("message")))
    return out


# ---- the words -------------------------------------------------------------------

def _secs(t):
    return f"{t:g} s"


def timeline(spec):
    """[(seconds, a plain sentence)] from the start to the end."""
    groups = layout(spec)
    one, many = GROUP_WORDS.get(spec.shape, GROUP_WORDS[RING])
    role = ROLE_WORD.get(spec.shape, "ring")
    out = []
    first = ("when its building block hears the signal " + (str(spec.signal).strip() or "(not named yet)")
             if spec.start == SIGNAL else "as its boss makes it")
    out.append((0.0, f"The pattern starts {first}: the run and the steps are made, and the {len(groups)} "
                     f"{role} generator{'s appear' if len(groups) != 1 else ' appears'} where it stands, unseen."))
    wind = spec.shape == WINDMILL
    t = turning(spec) if wind else None
    for n, st in enumerate(schedule(spec, len(groups))):
        words = []
        for k in st.show:
            g = groups[k - 1]
            if wind:
                way = 1 if spec.direction == CLOCKWISE else -1
                at = (float(spec.turned or 0) + way * (k - 1) * t.angle) % 360
                words.append(f"step {n + 1}: the blades at position {k}, the first {at:.4g}° from north, "
                             f"{_n(len(g), 'spot')}")
                continue
            c = sum(1 for s in g if not s.centre)
            extra = " and the centre spot" if c != len(g) else ""
            if spec.shape == CROSS:
                words.append(f"step {k} along the arms: {_n(c, 'spot')}{extra}")
            else:
                words.append(f"{one} {k} appears: {_n(c, 'spot')}{extra}")
        for k in st.hide:
            words.append(f"position {k} goes" if wind else f"{'step' if spec.shape == CROSS else one} {k} goes")
        if st.again:
            words.append(f"the building block makes position {(n - 2) % t.positions + 1} again for its next turn")
        line = "; ".join(words)
        out.append((st.at, line[:1].upper() + line[1:] + "."))
    out.append((ends_at(spec), f"Everything goes at once: the steps remove themselves and every {role} "
                               f"generator with them, and their spots. " + end_words(spec)))
    return out


def end_words(spec):
    """What happens after the end, and on the stop signal: plain sentences."""
    stop = stop_signal(spec)
    if spec.runs == AGAIN:
        again = (f"Within {AGAIN_TICK:g} s it starts again from the beginning, and so on until it hears "
                 f"\"{stop}\": then everything goes at once")
    else:
        how = (f"on \"{str(spec.signal).strip() or '(not named yet)'}\"" if spec.start == SIGNAL
               else "when its boss makes it again")
        again = (f"It is then ready to start again {how}. Heard while it runs, \"{stop}\" ends it at once "
                 f"the same way")
    return again + ", and it can be started again."


def run_words(spec):
    """The line under "How it runs" on the page: what the choice means, in plain words."""
    if spec.runs == AGAIN:
        return (f"It runs through, everything goes, and it begins again, over and over, until something sends "
                f"\"{stop_signal(spec)}\".")
    return (f"It runs through once and everything goes; it waits until it is started again. "
            f"\"{stop_signal(spec)}\" ends it early.")


def timeline_text(spec):
    return "\n".join(f"{_secs(t)}: {w}" for t, w in timeline(spec))


def boss_words(spec, run_label):
    """What to add to a boss to start this pattern "As it appears": plain sentences, naming
    the run (`Made.run`), which the boss makes. The boss is not changed here."""
    return [f"To start it from a boss, give the boss one generator row for {run_label}: always made, "
            f"one at a time, at the boss's own spot (Specific, no offset).",
            "Then add a Generate action to the boss's emotes where it should start (for example in a set "
            "that runs at a set amount of health): each Generate makes the pattern where the boss stands, "
            "laid north-up whichever way the boss faces (it is not turned with the boss).",
            "A boss with a RegenerationInterval makes its rows by itself too, so the pattern would also start "
            "when the boss first appears, and again each time after it ends. Leave the boss without one if "
            "only the emote should start it.",
            f"\"{stop_signal(spec)}\", sent near the boss, ends it at once; the boss can then start it again."]


# ---- the project's patterns, read back (the Complex Encounter page's "Starts or stops an AoE") -----

import re                                                       # noqa: E402

_GROUP_SIGNAL = re.compile(r"^(.+?)(" + "|".join(sorted(set(NAME_WORD.values()))) + r")\d+$")
_SUFFIXES = (" Controller", " Run", " Steps")


@dataclass
class Found:
    """A pattern this page wrote, read back from a project's weenies (`found`)."""
    name: str
    steps: int                  # the weenie whose set is the whole pattern
    stem: str                   # its signals' common start
    run: int = None             # the run (None: written before a pattern could be stopped)
    block: int = None           # the weenie he places, which hears `start` (None: a boss starts it)
    start: str = ""             # its start signal, or "" when a boss starts it
    stop: str = ""              # its stop signal, or "" when written before one existed
    runs: str = ONCE            # ONCE or AGAIN; ONCE for one written before the choice

    @property
    def old(self):
        return self.run is None

    def words(self):
        """One plain line: how it starts, how it stops, how it runs."""
        start = f"starts on \"{self.start}\"" if self.start else "starts when its boss makes it"
        if self.old:
            return (f"{start}; written before patterns could be stopped or started a second time: it runs "
                    f"once and is then gone until its landblock loads again")
        return f"{start}, stops on \"{self.stop}\"; {RUNS[self.runs].lower()}"


def _bare(name):
    name = str(name or "")
    for s in _SUFFIXES:
        if name.endswith(s):
            return name[:-len(s)]
    return name


def found(enc):
    """[Found] of every pattern in a linked `model.Encounter` (the project's folders read,
    a draft laid over), by name. Told from the weenies alone, as `build` writes them: the
    steps send `<Stem><Ring|Square|Step|Blades><k>` from one set ending in DeleteSelf, each
    generator they make Generates on one of those signals; the run above them deletes itself
    on `<Stem>Stop`, and the building block above the run Generates on its start signal. A
    pattern written before the stop signal existed has its script on the weenie he placed
    (a ReceiveLocalSignal set: its start signal), or on the one a boss made (Generation)."""
    out = []
    for p in enc.parts.values():
        script = [u for u in p.sends if u.category in (RECEIVE, GENERATION)]
        kids = [s.wcid for s in p.spawns if s.wcid]
        if not script or not kids:
            continue
        sent = {M.signal_key(u.name) for u in script}
        stems = set()
        ok = True
        for k in kids:
            kp = enc.part(k)
            heard = [g for g in (kp.generates_on if kp is not None else ()) if M.signal_key(g) in sent]
            m = _GROUP_SIGNAL.match(heard[0]) if heard else None
            if m is None:
                ok = False
                break
            stems.add(M.signal_key(m.group(1)))
        sets = {u.set_index for u in script}
        if not ok or len(stems) != 1 or len(sets) != 1 or next(iter(sets)) not in p.deletes:
            continue
        stem = next(iter(stems))
        cat = script[0].category
        f = Found(_bare(p.name), p.wcid, stem)
        if cat == RECEIVE:                              # written before: he placed the steps themselves
            f.block, f.start = p.wcid, script[0].quest or ""
            out.append(f)
            continue
        for up, _s in enc.spawned_by.get(p.wcid, ()):
            u = enc.part(up)
            stops = [h.name for h in (u.hears if u is not None else ())
                     if M.signal_key(h.name) == M.signal_key(stem + STOP_WORD) and h.set_index in u.deletes]
            if not stops:
                continue
            f.run, f.stop, f.name = up, stops[0], _bare(u.name)
            f.runs = AGAIN if (u.init_generated == 0 and (u.regen_interval or 0) > 0) else ONCE
            for top, _t in enc.spawned_by.get(up, ()):
                t = enc.part(top)
                if t is not None and t.generates_on:
                    f.block, f.start, f.name = top, t.generates_on[0], _bare(t.name)
                    break
            break
        out.append(f)
    out.sort(key=lambda f: (f.name.casefold(), f.steps))
    return out


def find(enc, name):
    """The pattern of this name (`found`), or None."""
    key = str(name or "").strip().casefold()
    return next((f for f in found(enc) if f.name.casefold() == key), None)
