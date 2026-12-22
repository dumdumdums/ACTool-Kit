"""Traps: what the Landblock editor's Traps tab makes - shots that fly down a hall or in four
directions, a switch or a pressure plate that casts a spell, a floor that hurts. This is the
model alone, no Qt; the tab is a later change. No Lifespan anywhere, since players could wait out the time; the player
check turns a projectile trap off, and turns it on only once.

Read in ACE's source (ACEmulator/ACE @ 7aab12b; paths under `Source/ACE.Server/`).
None of it has been tried in game.

* *The kinds* (names by function; the three he named are Hotspot, Pressure plate and the
  hall's wording, the rest):
  - **Shots down a hall**: a chain of N hidden casters, N and the delay between each his to
    set. Base ACE's Jester Hall Trap (87496-87498, landblock 0xF93B) is the pattern: the first's
    HeartBeat fires CastSpellInstant and Activates the next (`WorldObjects/Managers/
    EmoteManager.cs:82-95, 224-237, 398-403, 1585, 1604, 1668-1691, 1905-1915`;
    `WorldObjects/WorldObject_Use.cs:204-205`). Their ActivationTarget is a fixed GUID in each
    weenie, which a generated caster cannot have, so here the casters are made by the trap's
    steps and fired by a signal each (below): the same shots, a signal in place of the Activate.
  - **Shots in four directions**: a controller sending LocalSignals to listeners that face
    outward, as Hall of Agony 72523 / 72578-72585 (0x654D) (`Entity/Landblock.cs:986-999`,
    `EmoteManager.cs:2056-2058`).
  - **Switch**: casts a spell on whoever uses it, ActivationResponse CastSpell (4096), Spell
    (DID 28), ResetInterval (float 11) - Acid Trap 4047 (`WorldObjects/Switch.cs:41-79`).
  - **Pressure plate**: players only, at most once in 2 seconds, ResetInterval, ActivationFailure
    (string 22), ActivationResponse Emote, CastSpell or Generate, ActivationTarget (IID 16)
    (`WorldObjects/PressurePlate.cs:52-94`, `WorldObject_Use.cs:74-143, 176-183`).
  - **Hotspot** (WeenieType 13): HotspotCycleTime (float 105, the server lifts it to 1 second),
    HotspotCycleTimeVariance (106), Damage (int 44), DamageVariance (float 22), DamageType (45),
    IsHot (bool 55, must be set), AffectsAis (57), ActivationTalk (string 17)
    (`WorldObjects/Hotspot.cs:30-58, 91-100, 154-228`). Made through `patterns.new_hot_spot`.
* *A hidden caster* is an invisible (Visibility True), ethereal, AiImmobile, unattackable
  Creature, copied from what base ACE's 87496 holds (Setup 0x020000EB, WarMagic specialized
  900; read through `core.baselib`). No TargetingTactic: it is never a monster, so it never
  wakes. It casts with CastSpellInstant (emote 19), never CastSpell (14), which needs a
  creature caster in one place and fails on a non-creature (`EmoteManager.cs:63, 205-211`).
  With no target the shot flies straight along the caster's facing (`WorldObject_Magic.cs:
  1700-1709`) and hits the first creature in its line (`Physics/Common/.../SpellProjectile.cs:
  263-288`); walls stop it (his). Life projectiles that drain Mana/Stamina/Health assume a
  Creature caster (`WorldObject_Magic.cs:900-921`): fine, a hidden caster is one.
* *Spells a hidden caster may cast*: only projectiles - the dat's SpellType 2 Projectile, 10
  LifeProjectile, 15 EnchantmentProjectile (`ACE.Entity/Enum/SpellType.cs`, declaration
  order) - whose NonComponentTargetType is 0 (`ACE.DatLoader/Entity/SpellBase.cs:112`; the
  target is chosen by it at `EmoteManager.cs:1889-1900`, `SpellProperties.cs:228`). A targeted
  one needs a target the caster does not have, so it would do nothing. On a real dat:
  6,266 spells, 792 projectile, 282 untargeted. `core/dat/spelltable.py` reads the field
  (`Spell.target_type`). A Switch or a pressure plate casts on whoever uses it, so any spell.
* *Facing and where things go.* ACE's X is east and Y north, a bearing grows clockwise (the
  same as `patterns`: a spot at bearing b, r metres out, is (r sin b, r cos b)). A row of a
  generator is placed offset from the generator and turned with its facing while the server's
  use_generator_rotation_offset is on, with its own angles absolute (`Entity/GeneratorProfile.cs:
  320-344`); the controller is placed facing identity and every offset here is already a world
  offset, so the setting changes nothing.
* *On and off*. The default
  ON is `templates.player_check`, reused as it is: it sends `<Name>On` while it sees a player
  within its sight and `<Name>Stop` after `beats` heartbeats with none. Another ON is a pressure
  plate or a switch whose ActivationTarget is the controller, the controller's
  ActivationResponse Generate (`WorldObject_Use.cs:121-123`, OnGenerate `:176-183`). The running
  part is `patterns`' "Start, stop, again": the controller (made on the on signal) makes a Run;
  the Run makes the steps, and on `<Name>Stop` deletes itself and everything under it. The
  controller's MaxGeneratedObjects is always 1, not editable (`WorldObject_Generators.cs:
  321-331, 657-688`): a second on signal while the Run stands makes nothing - which is what
  keeps the player check's repeated "On" from stacking streams of spells nobody can dodge. For a
  projectile trap the player check's off is always on, whatever turned the trap on (his). For one
  with no projectiles (a Hotspot, a Pressure plate, a Switch) it is optional, off by default: then the thing is simply placed; with it, the Run makes it. An event
  (GeneratorTimeType 3 ... `WorldObject_Generators.cs:345-360, 400-466, 511-555`) would be a
  second choice, with a server-wide warning, and is not built here.
* *The steps' script loops, so the only gaps are the ones the creator designs in*. The steps' Generation set is
  Generate (a Generic generator makes nothing as it starts, `WorldObject_Generators.cs:474-496`)
  and then Goto "<Name>Round", after "Starts after" (default 1 s, mine: the listeners
  enter the landblock's list on their next tick and hear a signal only from then,
  `Entity/Landblock.cs:632-653, 895, 985-999`). The GotoSet "<Name>Round" fires casters 1 to N in
  turn, the creator's delay between each (a hall's N casters; four directions' four), then ends
  with Goto "<Name>Round" after "Between rounds" (default the delay between shots, mine; 0
  allowed). Goto runs the named GotoSet nested (`Managers/EmoteManager.cs:397-402`); a Goto as
  a set's last action leaves Nested where it was (ExecuteEmoteSet `:1578-1591` Nested++,
  `:1660-1689` Nested-- at the set's end), so an endless Goto loop does not grow and never
  trips the Nested > 75 guard (`:1606-1619`, which needs a Quest-named branching emote
  anyway) - base ACE's Jester Hall Trap 87496 loops this way. The Generation set runs when a
  generator makes the object and it enters the world (`WorldObject.cs:711-716, 727-728`),
  for any WorldObject. A listener running a set ignores signals (`:1584`, IsBusy), but
  CastSpellInstant returns no delay (`:63`), so a caster's set of one CastSpellInstant with
  delay 0 is free again at once. LocalSignal emits only while the object is on a landblock
  (`:855-861`); removal sets CurrentLandblock null (`Entity/Landblock.cs:960-970`), so once the
  Run deletes the steps on `<Name>Stop` no further signal goes out. No DeleteSelf in the
  script, and the Run makes it once: the Run is a `patterns._generator` (full, so
  `fit_counts` sets InitGeneratedObjects to its one row, `Draft.fit_counts`) and has no
  RegenerationInterval, so it never regenerates (`WorldObject_Tick.cs:72-78, 121-133`).
  Signals are `<Name>On`, `<Name>Stop`, `<Name>Fire<k>`: CamelCase, no underscores.
* *What is saved* (`plan_of`, shown before anything is written): each new weenie (WCID from the
  project's next free, file "<WCID> <Name>.sql"), each landblock instance, each generator row,
  each link, in the toolkit's canonical save format (`Draft.changes`, origins to six
  decimals). Weenies go through the draft; instances through `placeedit.Building`
  (`instances_sql`). The placement check is the panel's (`core/placephysics.py`), not here.
* *Switches*. Base
  ACE's 99 player-pulled switches carry ItemUseable 48 (ViewedRemote) and UseRadius (float
  54): 2 m on 60, 2.5 on 22, 1 on 12, 2.3 on 3, 0.1 on 1, unset on 1 (counted through
  `core.baselib`). The server never reads a target's ItemUseable on a use: it walks the player
  to within UseRadius (`Player_Use.cs:178-245`, `Player_Move.cs:40-80`). So the ON switch
  carries 48 and UseRadius 2.0; the casting Switch copies Acid Trap 4047: ItemUseable 1 (No), set
  off only by what is linked to it. A Hotspot and a Pressure plate are hidden by default (his).
* *Warnings*, each one sentence: a cross is "never fires", a triangle "fires, but not as drawn".

the names of the kinds other than his three; the casters made by the steps
rather than placed (above); "Starts after" 1 s and "Between rounds" defaulting to the delay
between shots; four directions fixed at four, one signal each so a delay of 0 fires them
together; a projectile trap with its
check turned off is allowed but warned; the default check sight 25, 2 heartbeats of 5 s. The heartbeat's seconds are `Spec.beat`,
the encounter builder's own default passed on to `templates.player_check`; a spec of 0 or less is a cross,
under 1 s a triangle.
"""
import inspect
import math
from dataclasses import dataclass, field, replace

from .encounter import draft as D
from .encounter import model as M
from .encounter import patterns as PT
from .encounter import templates as T
from .projects import CONTROLS, OTHER
from .propmeta import ENUMS
from .weenie.identity import camel

_PI, _PB, _PF, _PS, _PD = D._PI, D._PB, D._PF, D._PS, D._PD
IID = "weenie_properties_i_i_d"                      # an instance id property (ActivationTarget)
ACTIVATION_TARGET = ENUMS["PropertyInstanceId"]["ActivationTarget"]      # 16

# ---- the kinds ------------------------------------------------------------------------
HALL, FOUR, SWITCH, PLATE, HOTSPOT = "hall", "four", "switch", "plate", "hotspot"
KINDS = {HALL: "Shots down a hall", FOUR: "Shots in four directions", SWITCH: "Switch",
         PLATE: "Pressure plate", HOTSPOT: "Hotspot"}
PROJECTILE_KINDS = (HALL, FOUR)

ON_PLAYER, ON_PLATE, ON_SWITCH = "player", "plate", "switch"      # what turns a running trap on

# the plate's response (ActivationResponse): a spell on the player, an emote (a line said), or
# Generate (activates what it is linked to, `ActivationTarget`)
R_SPELL, R_EMOTE, R_GENERATE = "spell", "emote", "generate"

# SpellType (ACE.Entity/Enum/SpellType.cs, declaration order)
PROJECTILE, LIFE_PROJECTILE, ENCHANTMENT_PROJECTILE = 2, 10, 15
SHOOTABLE = (PROJECTILE, LIFE_PROJECTILE, ENCHANTMENT_PROJECTILE)
UNTARGETED = 0                       # SpellBase NonComponentTargetType: no target needed

CREATURE = ENUMS["WeenieType"]["Creature"]
SWITCH_TYPE = ENUMS["WeenieType"]["Switch"]                   # 26
PLATE_TYPE = ENUMS["WeenieType"]["PressurePlate"]             # 24
_ET, _CAT = ENUMS["EmoteType"], ENUMS["EmoteCategory"]
CAST_INSTANT, CAST_SPELL, SAY = _ET["CastSpellInstant"], _ET["CastSpell"], _ET["Say"]
ACT = ENUMS["ActivationResponse"]
GENERATION, RECEIVE, ACTIVATION = _CAT["Generation"], _CAT["ReceiveLocalSignal"], _CAT["Activation"]

START = 1.0                           # "Starts after" by default: the casters enter the landblock's list first
GOTO, GOTO_SET = _ET["Goto"], _CAT["GotoSet"]
EDGE = 192.0                          # a landblock's side, metres
USE_RADIUS = 2.0                      # the switch a player pulls: UseRadius (float 54), base ACE's commonest (60 of 99)
PLATE_AT_MOST = 2.0                   # a pressure plate fires at most once in this (PressurePlate.cs:60-67)
BEAT = inspect.signature(T.player_check).parameters["beat_seconds"].default   # the player check's heartbeat, seconds: the encounter builder's own, not copied
BEAT_LEAST = 1.0                      # under this a heartbeat is warned of; the server has no floor, only 0 or less turns it off
HOT_LEAST = 1.0                       # the server lifts a hot spot's cycle to this (Hotspot.cs:28-33)
SETUP_CASTER = 0x020000EB             # base ACE's 87496
SETUP_PLATE, ICON_PLATE = 0x02000450, 0x060012D2     # base ACE's 70089 pressure plate
SETUP_SWITCH, ICON_SWITCH = 0x020000EB, 0x06001066   # Acid Trap 4047
PHYSICS_PLATE = ENUMS["PhysicsState"]["Ethereal"] | ENUMS["PhysicsState"]["ReportCollisions"]   # 12
WAR_MAGIC = 34                        # the caster's skill, specialized, 900 (87496)
RELAND = "runs until the landblock unloads, 5 minutes after the last player"


# ---- what is asked --------------------------------------------------------------------

@dataclass
class Spec:
    kind: str = HALL
    name: str = ""
    spell: int = 0                    # the spell cast: a hidden caster's, a switch's or plate's
    count: int = 3                    # hall: how many casters in the chain
    spacing: float = 3.0              # hall: metres between casters
    delay: float = 1.0                # seconds between one shot and the next in a round
    start: float = START              # "Starts after": seconds before the first round
    between: object = None            # "Between rounds": seconds; None = the delay between shots
    heading: float = 0.0              # the bearing shots fly (hall), or of the first of the four
    reach: float = 0.0                # metres a shot is meant to fly past the last caster
    on: tuple = (ON_PLAYER,)          # what turns a running trap on
    check: object = None              # the player check: None = its default (projectile traps: on)
    sight: float = 25.0               # the check's sight, metres (VisualAwarenessRange)
    beats: int = 2                    # heartbeats with no player before it sends the off signal
    beat: float = BEAT                # the player check's HeartbeatInterval, seconds (float 1)
    reset: float = 30.0               # switch, pressure plate: ResetInterval, seconds
    failure: str = ""                 # ActivationFailure, said while it is reset
    response: str = R_SPELL           # pressure plate: what it does
    say: str = ""                     # pressure plate, response emote: the line said
    hotspot: object = None            # a `patterns.NewHotSpot`
    is_hot: bool = True               # hotspot: IsHot (never fires when False)
    cycle_variance: float = 0.0       # hotspot: HotspotCycleTimeVariance
    setup: int = 0                    # the Setup of a plate, switch or hotspot (0: the default)


@dataclass
class Geometry:
    """Where the trap's origin stands in its landblock, for the edge warning: x, y in
    metres from the landblock's south-west corner (0 to 192)."""
    x: float
    y: float
    edge: float = EDGE


@dataclass(frozen=True)
class Problem:
    sign: str                         # "✖" never fires, "⚠" fires but not as drawn
    text: str

    def __str__(self):
        return f"{self.sign} {self.text}"


NEVER, ASDRAWN = "✖", "⚠"


@dataclass
class Inst:
    """A landblock instance to place: `offset` metres from the trap's origin."""
    role: str
    wcid: int
    name: str
    offset: tuple = (0.0, 0.0, 0.0)
    heading: float = 0.0
    note: str = ""


@dataclass
class Row:
    """A generator row: `owner` makes `wcid` at this offset, turned to this bearing."""
    owner: int
    wcid: int
    role: str
    x: float
    y: float
    z: float = 0.0
    heading: float = 0.0


@dataclass
class Link:
    """`holder`'s ActivationTarget is the instance of `target` (a role), once placed."""
    holder: str
    target: str
    note: str = ""


@dataclass
class Made:
    spec: Spec = None
    on_signal: str = ""
    stop_signal: str = ""
    controller: int = None            # the building block he places: makes the run on the on signal
    run: int = None
    steps: int = None
    thing: int = None                 # the one weenie of a plate, switch or hotspot
    casters: list = field(default_factory=list)
    check: int = None                 # the player check's generator, placed
    plate: int = None                 # the plate or switch that turns it on
    instances: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    links: list = field(default_factory=list)
    new: list = field(default_factory=list)       # [(role, wcid)] in the order made
    said: list = field(default_factory=list)


# ---- the spells -----------------------------------------------------------------------

def shootable(spell):
    """A hidden caster can cast it: a projectile that needs no target."""
    return spell.spell_type in SHOOTABLE and spell.target_type == UNTARGETED


def offered(spells):
    """The spells a hidden caster is offered from a spell table (`spelltable.read`'s dict),
    by name then id."""
    return sorted((s for s in spells.values() if shootable(s)), key=lambda s: (s.name.lower(), s.spell_id))


# ---- names and signals ----------------------------------------------------------------

def stem(spec):
    return camel(str(spec.name).strip())


def on_signal(spec):
    return f"{stem(spec)}On"


def stop_signal(spec):
    return f"{stem(spec)}Stop"


def fire_signal(spec, k):
    return f"{stem(spec)}Fire{k}"


def round_name(spec):
    return f"{stem(spec)}Round"


def between_rounds(spec):
    return float(spec.delay if spec.between is None else spec.between)


def is_projectile(spec):
    return spec.kind in PROJECTILE_KINDS


def has_check(spec):
    """Whether the player check is built: always for a projectile trap unless turned off
    explicitly; for the others only when asked."""
    if spec.check is None:
        return is_projectile(spec)
    return bool(spec.check)


def runs(spec):
    """Whether the trap has a running part (controller, run): a projectile trap always; the
    others only with the check or another on."""
    return is_projectile(spec) or has_check(spec) or bool(set(spec.on) - {ON_PLAYER})


# ---- geometry -------------------------------------------------------------------------

def _along(heading, r):
    b = math.radians(heading)
    return round(r * math.sin(b), 6), round(r * math.cos(b), 6)


def casters_at(spec):
    """Where the hidden casters stand: [(x, y, heading)], offsets from the origin."""
    if spec.kind == HALL:
        return [(*_along(spec.heading, k * spec.spacing), spec.heading % 360.0) for k in range(int(spec.count))]
    if spec.kind == FOUR:
        return [(0.0, 0.0, (spec.heading + 90.0 * k) % 360.0) for k in range(4)]
    return []


def lines_of_fire(spec):
    """Each line a shot flies: [(x0, y0, x1, y1)] in offsets from the origin, from a caster to
    the end of `reach` past it."""
    out = []
    for x, y, h in casters_at(spec):
        dx, dy = _along(h, max(spec.reach, 0.0))
        out.append((x, y, x + dx, y + dy))
    return out


def edge_problems(spec, geo):
    """Lines of fire (or, with none, the thing itself) that cross the landblock's edge."""
    if geo is None:
        return []
    lines = lines_of_fire(spec) or [(0.0, 0.0, 0.0, 0.0)]
    bad = [(x0, y0, x1, y1) for x0, y0, x1, y1 in lines
           if any(not (0.0 <= p < geo.edge) for p in (geo.x + x0, geo.y + y0, geo.x + x1, geo.y + y1))]
    if not bad:
        return []
    return [Problem(ASDRAWN, f"{len(bad)} of {len(lines)} {'shot line' if len(lines) == 1 else 'shot lines'} "
                             f"{'crosses' if len(bad) == 1 else 'cross'} the landblock's edge "
                    f"({geo.edge:g} m): a shot is not carried across, and the thing is made on the next "
                    f"landblock or not at all.")]


# ---- warnings -------------------------------------------------------------------------

def problems(spec, spells=None, geo=None):
    """What is wrong with this trap: [Problem], the never-fires ones first. `spells` is a spell
    table's dict (`spelltable.read`), `geo` a `Geometry`."""
    out = []
    if not str(spec.name or "").strip():
        out.append(Problem(NEVER, "Give the trap a name: its signals and its weenies are made from it."))
    if spec.kind not in KINDS:
        out.append(Problem(NEVER, f"\"{spec.kind}\" is not a kind of trap."))
        return out
    if is_projectile(spec):
        sp = (spells or {}).get(spec.spell) if spells else None
        if not spec.spell:
            out.append(Problem(NEVER, "The caster has no spell: it would do nothing."))
        elif spells is not None and sp is None:
            out.append(Problem(NEVER, f"Spell {spec.spell} is not in the spell table."))
        elif sp is not None and not shootable(sp):
            why = "is not a projectile" if sp.spell_type not in SHOOTABLE else "needs a target"
            out.append(Problem(NEVER, f"{sp.name} {why}: a hidden caster has no target, so it would do nothing."))
        if spec.kind == HALL and not 2 <= int(spec.count) <= 30:
            out.append(Problem(NEVER, "A hall has 2 to 30 casters."))
        if min(float(spec.delay), float(spec.start), between_rounds(spec)) < 0:
            out.append(Problem(NEVER, "A delay cannot be below 0."))
        elif float(spec.delay) == 0 and between_rounds(spec) == 0:
            out.append(Problem(NEVER, "Every delay in a round and between rounds is 0: a round with no "
                               "time in it spins the server."))
        if not has_check(spec):
            out.append(Problem(ASDRAWN, f"Nothing turns it off: it {RELAND}."))
    if has_check(spec):
        if float(spec.beat) <= 0:
            out.append(Problem(NEVER, "The player check's heartbeat is 0 seconds or less: the server turns the "
                               "heartbeat off, so the check never counts and never turns the trap off."))
        elif float(spec.beat) < BEAT_LEAST:
            out.append(Problem(ASDRAWN, f"The player check's heartbeat is under {BEAT_LEAST:g} second: it works, "
                               f"but a heartbeat that fast costs the server on every landblock it stands on."))
    elif spec.kind == SWITCH and not spec.spell:
        out.append(Problem(NEVER, "A switch with no spell does nothing."))
    elif spec.kind == PLATE and spec.response == R_SPELL and not spec.spell:
        out.append(Problem(NEVER, "A pressure plate set to cast has no spell: it would do nothing."))
    if spec.kind == HOTSPOT and not spec.is_hot:
        out.append(Problem(NEVER, "IsHot is not set: this Hotspot never hurts anyone."))
    if spec.kind == HOTSPOT:
        cycle = (spec.hotspot or PT.NewHotSpot()).seconds
        if float(cycle) < HOT_LEAST:
            out.append(Problem(ASDRAWN, f"The cycle is under {HOT_LEAST:g} second: the server uses {HOT_LEAST:g}."))
    if spec.kind == PLATE and float(spec.reset) < PLATE_AT_MOST:
        out.append(Problem(ASDRAWN, f"A pressure plate fires at most once in {PLATE_AT_MOST:g} seconds, "
                           f"whatever its ResetInterval."))
    if runs(spec) and not spec.on:
        out.append(Problem(NEVER, "Nothing turns it on: choose a player check, a pressure plate or a switch."))
    out += edge_problems(spec, geo)
    return sorted(out, key=lambda p: p.sign != NEVER)


def stops(spec, spells=None, geo=None):
    return [p for p in problems(spec, spells, geo) if p.sign == NEVER]


def controller_problem(w):
    """A controller opened from a file whose MaxGeneratedObjects is not 1 (module docstring):
    a Problem, or None. A second on signal would make a second run."""
    got = D.get_prop(w, D.INT, M.MAX_GENERATED)
    if got == 1:
        return None
    return Problem(ASDRAWN, f"{w.name or w.class_id}'s MaxGeneratedObjects is {got}, not 1: a second on signal "
                   f"makes a second run, and the shots overlap.")


def weenie_problems(w):
    """Problems of one weenie as it stands (a built one or an opened file): CastSpell (14) in the
    emotes of one that is not a creature, a Hotspot with IsHot unset."""
    out = []
    if w.type not in T.CREATURE_TYPES:
        for es in w.emotes:
            if any(a.get("type") == CAST_SPELL for a in es.actions):
                out.append(Problem(NEVER, f"{w.name or w.class_id} is not a creature and uses CastSpell: that emote "
                                   f"needs a creature caster and fails here; use CastSpellInstant."))
                break
    if w.type == PT.HOTSPOT and not D.get_prop(w, D.BOOL, _PB["IsHot"]):
        out.append(Problem(NEVER, f"{w.name or w.class_id} is a Hotspot with IsHot unset: it never hurts anyone."))
    return out


# ---- the weenies ----------------------------------------------------------------------

def _caster(d, name, spell, signal, radius):
    """A hidden caster (module docstring): invisible, ethereal, immobile, unattackable, not a
    monster; on `signal` it casts `spell` with CastSpellInstant."""
    w = T._creature(d, name, T._BOTH_INTS + [("HearLocalSignals", 1), ("HearLocalSignalsRadius", int(radius)),
                                              ("MaxGeneratedObjects", 0), ("InitGeneratedObjects", 0)],
                    T.CHECKER_BOOLS, T.CHECKER_FLOATS, [WAR_MAGIC], T.CHECKER_BODY, False, kind=OTHER, label="")
    D.set_prop(w, D.DID, _PD["Setup"], SETUP_CASTER)
    for r in w.tables["weenie_properties_skill"]:
        r["s_a_c"], r["init_Level"] = 3, 900
    T._set(w, RECEIVE, signal, [D.action(0, CAST_INSTANT, spell_Id=int(spell))])
    return w


def _row(d, owner, wcid, x, y, heading):
    r = D.gen_row(owner, wcid)
    r["origin_X"], r["origin_Y"] = x, y
    rot = _rotation(heading)
    r["angles_W"], r["angles_X"], r["angles_Y"], r["angles_Z"] = rot
    D._refresh_comment(d, r)
    return r


def _rotation(heading):
    from . import placement
    return tuple(round(v, 6) for v in placement.rotation_for_heading(heading))


def _script(spec):
    """The steps' Generation set: Generate (a Generic generator makes nothing as it starts, so the
    casters are made here), then Goto the round after "Starts after"."""
    return [D.action(0, T.GENERATE),
            D.action(1, GOTO, message=round_name(spec), delay=float(spec.start))]


def _round(spec, n):
    """The GotoSet: fire 1 to n in turn, the delay between each, then Goto itself after
    "Between rounds"."""
    acts = [D.action(0, T.LOCAL_SIGNAL, message=fire_signal(spec, k), delay=0 if k == 1 else float(spec.delay))
            for k in range(1, n + 1)]
    acts.append(D.action(0, GOTO, message=round_name(spec), delay=between_rounds(spec)))
    return [dict(a, order=i) for i, a in enumerate(acts)]


def _controller(d, spec, made, hearing):
    """controller -> run -> (steps or the thing itself): "Start, stop, again" of `patterns`."""
    name = str(spec.name).strip()
    first = made.steps if made.steps else made.thing
    run = PT._generator(d, f"{name} Run", CONTROLS)
    PT._rows(d, run, [PT._row_at(d, run.class_id, first)])
    D.set_prop(run, D.INT, M.HEAR_RADIUS, hearing)
    T._set(run, GENERATION, None, [D.action(0, T.GENERATE)])
    T._set(run, RECEIVE, made.stop_signal, [D.action(0, T.DELETE_SELF)])
    made.run = run.class_id
    made.new.append(("the run (ends on its stop signal)", run.class_id))
    ctl = PT._generator(d, f"{name} Controller", CONTROLS)
    PT._rows(d, ctl, [PT._row_at(d, ctl.class_id, run.class_id)])
    D.set_prop(ctl, D.INT, M.MAX_GENERATED, 1)           # always 1: a second on makes no second run
    D.set_prop(ctl, D.INT, M.INIT_GENERATED, 0)
    D.set_prop(ctl, D.INT, M.HEAR_RADIUS, hearing)
    T._set(ctl, RECEIVE, made.on_signal, [D.action(0, T.GENERATE)])
    if set(spec.on) & {ON_PLATE, ON_SWITCH}:
        D.set_prop(ctl, D.INT, _PI["ActivationResponse"], ACT["Generate"])
    made.controller = ctl.class_id
    made.new.append(("controller (placed; makes the run on the on signal)", ctl.class_id))
    made.instances.append(Inst("controller", ctl.class_id, ctl.name, note="placed facing north: every offset is a world offset"))


def _trigger(d, spec, made, kind):
    """The pressure plate or switch that turns a running trap on: ActivationTarget the controller."""
    name = str(spec.name).strip()
    if kind == ON_PLATE:
        w = d.new_weenie(f"{name} Plate", PLATE_TYPE, kind=OTHER, label="")
        for n, v in (("ItemType", ENUMS["ItemType"]["Misc"]), ("ItemUseable", ENUMS["Usable"]["No"]),
                     ("PhysicsState", PHYSICS_PLATE), ("Active", 1), ("ActivationResponse", ACT["Generate"])):
            D.set_prop(w, D.INT, _PI[n], v)
        for n, v in (("Stuck", True), ("ReportCollisions", True), ("Ethereal", True), ("Visibility", True)):
            D.set_prop(w, D.BOOL, _PB[n], v)
        D.set_prop(w, D.DID, _PD["Setup"], spec.setup or SETUP_PLATE)
        D.set_prop(w, D.DID, _PD["Icon"], ICON_PLATE)
    else:
        w = d.new_weenie(f"{name} Switch", SWITCH_TYPE, kind=OTHER, label="")
        for n, v in (("ItemType", ENUMS["ItemType"]["Misc"]), ("ItemUseable", ENUMS["Usable"]["ViewedRemote"]), ("PhysicsState", 20), ("Active", 1),
                     ("ActivationResponse", ACT["Generate"])):
            D.set_prop(w, D.INT, _PI[n], v)
        D.set_prop(w, D.DID, _PD["Setup"], spec.setup or SETUP_SWITCH)
        D.set_prop(w, D.DID, _PD["Icon"], ICON_SWITCH)
    D.set_prop(w, D.FLOAT, _PF["ResetInterval"], float(spec.reset))
    if kind == ON_SWITCH:
        D.set_prop(w, D.FLOAT, _PF["UseRadius"], USE_RADIUS)
    made.plate = w.class_id
    made.new.append((f"{'pressure plate' if kind == ON_PLATE else 'switch'} that turns it on", w.class_id))
    made.instances.append(Inst(kind, w.class_id, w.name, note="place it where the players step or use it"))
    made.links.append(Link(kind, "controller", "its ActivationTarget (IID 16) is the controller's instance"))
    return w


def _check(d, spec, made):
    seen = made.on_signal if ON_PLAYER in spec.on else f"{stem(spec)}Seen"
    before = set(d.new)
    said = T.player_check(d, None, f"{str(spec.name).strip()} Player Check", seen, made.stop_signal,
                          sight=spec.sight, beats=spec.beats, beat_seconds=spec.beat)
    fresh = sorted(set(d.new) - before)
    gen = next(d.weenies[k] for k in fresh if d.weenies[k].name.endswith(" Gen"))
    for k in fresh:
        if k != gen.class_id:
            made.new.append(("the player check's checker (made by its generator)", k))
    made.check = gen.class_id
    made.new.append(("player check (placed: it sees players within its sight)", gen.class_id))
    made.instances.append(Inst("check", gen.class_id, gen.name, note=f"sees a player within {spec.sight:g} m"))
    made.said += said


def _plain(d, spec, made):
    """A plate, switch or hotspot: one weenie."""
    name = str(spec.name).strip()
    if spec.kind == HOTSPOT:
        hot = replace(spec.hotspot or PT.NewHotSpot(), setup=spec.setup) if spec.setup else (spec.hotspot or PT.NewHotSpot())
        w = PT.new_hot_spot(d, name, hot, OTHER)
        if spec.cycle_variance:
            D.set_prop(w, D.FLOAT, _PF["HotspotCycleTimeVariance"], float(spec.cycle_variance))
    elif spec.kind == SWITCH:
        w = d.new_weenie(name, SWITCH_TYPE, kind=OTHER, label="")
        for n, v in (("ItemType", ENUMS["ItemType"]["Misc"]), ("ItemUseable", ENUMS["Usable"]["No"]), ("PhysicsState", 20), ("Active", 1),
                     ("ActivationResponse", ACT["CastSpell"])):
            D.set_prop(w, D.INT, _PI[n], v)
        D.set_prop(w, D.DID, _PD["Setup"], spec.setup or SETUP_SWITCH)
        D.set_prop(w, D.DID, _PD["Icon"], ICON_SWITCH)
        D.set_prop(w, D.DID, _PD["Spell"], int(spec.spell))
        D.set_prop(w, D.FLOAT, _PF["ResetInterval"], float(spec.reset))
        if spec.failure:
            D.set_prop(w, D.STRING, _PS["ActivationFailure"], spec.failure)
    else:
        w = d.new_weenie(name, PLATE_TYPE, kind=OTHER, label="")
        resp = {R_SPELL: ACT["CastSpell"], R_EMOTE: ACT["Emote"], R_GENERATE: ACT["Generate"]}[spec.response]
        for n, v in (("ItemType", ENUMS["ItemType"]["Misc"]), ("ItemUseable", ENUMS["Usable"]["No"]),
                     ("PhysicsState", PHYSICS_PLATE), ("Active", 1), ("ActivationResponse", resp)):
            D.set_prop(w, D.INT, _PI[n], v)
        for n, v in (("Stuck", True), ("ReportCollisions", True), ("Ethereal", True), ("Visibility", True)):
            D.set_prop(w, D.BOOL, _PB[n], v)
        D.set_prop(w, D.DID, _PD["Setup"], spec.setup or SETUP_PLATE)
        D.set_prop(w, D.DID, _PD["Icon"], ICON_PLATE)
        D.set_prop(w, D.FLOAT, _PF["ResetInterval"], float(spec.reset))
        if spec.failure:
            D.set_prop(w, D.STRING, _PS["ActivationFailure"], spec.failure)
        if spec.response == R_SPELL:
            D.set_prop(w, D.DID, _PD["Spell"], int(spec.spell))
        elif spec.response == R_EMOTE:
            T._set(w, ACTIVATION, None, [D.action(0, SAY, message=spec.say or "Click.")])
        else:
            made.links.append(Link("trap", "target", "a pressure plate that generates: its ActivationTarget is "
                                   "what it turns on"))
    made.thing = w.class_id
    made.new.append((KINDS[spec.kind].lower(), w.class_id))
    return w


def build(d, spec, spells=None, geo=None):
    """Make the trap's weenies in the draft `d` (module docstring). Raises ValueError with the
    first thing that stops it. Returns a `Made`: the instances to place, the generator rows,
    the links, and what it made."""
    stop = stops(spec, spells, geo)
    if stop:
        raise ValueError(str(stop[0]))
    made = Made(spec=spec, on_signal=on_signal(spec), stop_signal=stop_signal(spec))
    name = str(spec.name).strip()
    if is_projectile(spec):
        spots = casters_at(spec)
        reach = max([math.hypot(x, y) for x, y, _h in spots] + [0.0])
        hearing = int(math.ceil(reach)) + PT.RING_HEARING
        sig = [fire_signal(spec, k) for k in range(1, len(spots) + 1)]
        steps = PT._generator(d, f"{name} Steps", CONTROLS)
        for k, ((x, y, h), s) in enumerate(zip(spots, sig), 1):
            c = _caster(d, f"{name} Caster {k}", spec.spell, s, hearing)
            made.casters.append(c.class_id)
            made.new.append((f"hidden caster {k}", c.class_id))
            made.rows.append(Row(steps.class_id, c.class_id, f"caster {k}", x, y, 0.0, h))
        PT._rows(d, steps, [_row(d, steps.class_id, wc, r.x, r.y, r.heading)
                            for wc, r in zip(made.casters, made.rows)])
        D.set_prop(steps, D.INT, M.HEAR_RADIUS, hearing)
        T._set(steps, GENERATION, None, _script(spec))
        T._set(steps, GOTO_SET, round_name(spec), _round(spec, len(spots)))
        made.steps = steps.class_id
        made.new.append(("the steps (fire the casters in turn)", steps.class_id))
        _controller(d, spec, made, hearing)
    else:
        _plain(d, spec, made)
        if runs(spec):
            _controller(d, spec, made, T.RADIUS)
            made.rows.append(Row(made.run, made.thing, "trap", 0.0, 0.0))
        else:
            made.instances.append(Inst("trap", made.thing, name, note="placed where it should act"))
    if runs(spec):
        if has_check(spec):
            _check(d, spec, made)
        for kind in (ON_PLATE, ON_SWITCH):
            if kind in spec.on:
                _trigger(d, spec, made, kind)
    return made


# ---- the plan, and the writing --------------------------------------------------------

@dataclass
class Plan:
    """What would be saved (module docstring): shown before anything is written."""
    weenies: list = field(default_factory=list)       # [(wcid, file name, name, sql)]
    instances: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    links: list = field(default_factory=list)
    problems: list = field(default_factory=list)

    def lines(self):
        out = [f"New weenie {wc}: {fn}" for wc, fn, _n, _s in self.weenies]
        out += [f"Landblock instance: {i.name} ({i.wcid}) at +{i.offset[0]:g}, +{i.offset[1]:g}" for i in self.instances]
        out += [f"Generator row: {r.role} ({r.wcid}) at +{r.x:g}, +{r.y:g}, facing {r.heading:g}" for r in self.rows]
        out += [f"Link: {k.holder} -> {k.target}" for k in self.links]
        return out


def plan_of(d, made):
    """The plan: every new weenie (its file named "<WCID> <Name>.sql"), instance, row and link."""
    import os
    plan = Plan(instances=list(made.instances), rows=list(made.rows), links=list(made.links))
    for ch in d.changes():
        if ch.wcid in made_wcids(made):
            plan.weenies.append((ch.wcid, os.path.basename(ch.path), ch.name, ch.sql))
    for _role, wc in made.new:
        plan.problems += weenie_problems(d.weenies[wc])
        if wc == made.controller:
            p = controller_problem(d.weenies[wc])
            if p:
                plan.problems.append(p)
    plan.problems += problems(made.spec)
    return plan


def made_wcids(made):
    return {wc for _r, wc in made.new}


def bind_guids(d, made, guids):
    """Set each link: `guids` is {role: the GUID the instance was given}. The holder's
    ActivationTarget (IID 16) becomes that GUID; returns what was set. A role with no GUID
    yet is left alone."""
    done = []
    for ln in made.links:
        holder = {"plate": made.plate, "switch": made.plate, "trap": made.thing}.get(ln.holder)
        if holder is None or ln.target not in guids:
            continue
        D.set_prop(d.weenies[holder], IID, ACTIVATION_TARGET, int(guids[ln.target]))
        done.append((ln.holder, ln.target, int(guids[ln.target])))
    return done


def instances_sql(made, reading, landblock, cell, origin, plan=None, server=None, names=None):
    """The landblock's instance SQL with this trap's instances added at `origin` (+ each offset),
    facing north: (the SQL, {role: GUID}). `reading` is a `placement.Reading`."""
    from . import placeedit
    b = placeedit.Building.for_instances(reading, landblock, plan)
    b.server = server
    guids = {}
    for it in made.instances:
        o = (round(origin[0] + it.offset[0], 6), round(origin[1] + it.offset[1], 6), round(origin[2] + it.offset[2], 6))
        k = b.add(it.wcid, cell, o, _rotation(it.heading))
        guids[it.role] = b.items[k].value("guid")
    labels = dict(names or {})
    labels.update({it.wcid: it.name for it in made.instances})
    return b.instances_sql(labels), guids
