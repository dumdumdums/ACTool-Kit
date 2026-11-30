"""A generator laid out on its own - the Landblock editor's "Relative placement
generator" page: rows that spawn around it, each at its own spot relative to it or
scattered around it, with no landblock or dungeon under it, to be dropped anywhere
later. No Qt.

It is the Landblock editor's own `core.placeedit.Building` in its generator mode,
given no floor plan and a generator standing at the middle of an empty grid
(`alone`): every edit, the undo, the templates and the writing are the map's, and
nothing here copies them. What is new is small: what a new row starts as, the
fields of a row set one at a time (`set_field`), which rows cannot be drawn
without a landblock (`not_drawn`), and a new generator weenie to hold the rows
(`new_generator_weenie`).

Read in ACE's source, ACEmulator/ACE @ 212e05e, paths under Source/ACE.Server/:

* **A row placed relative to its generator** is where_Create Specific (4) with
  obj_Cell_Id 0 (or NULL): Spawn() tests Specific first (Entity/GeneratorProfile.cs:
  285-286) and Spawn_Specific (:320-350) takes a cell above 0 as a fixed place
  (:323-324) and anything else as an offset from the generator (:326-344). With
  the server's `use_generator_rotation_offset` on (Managers/PropertyManager.cs:606,
  on by default) the offset is turned by the generator's own rotation (:329-331)
  and, when the generator's GeneratorType (int 100) is Relative (1), the facing is
  the row's times the generator's (:333-338); otherwise the facing is as written
  (:340). With the setting off the offset is added unturned (:343). The spawn
  takes the generator's cell (:337-343), so nothing here needs one: the cell the
  preview's generator stands in (`FREE_CELL`) is written nowhere.
* **Where it will not spawn.** The spot must stay on the generator's landblock
  (VerifyLandblock, :428-436) - which indoors it always does, and outdoors it does
  until it crosses a landblock's edge, every 192 m (ACE.Entity/Position.cs:121-187)
  - and outdoors it must be ground that can be walked on (VerifyWalkableSlope,
  :438-446). Neither can be checked without knowing where the generator will
  stand; `reach` gives the farthest row, to judge by.
* **The fields of a row** (WorldObjects/WorldObject_Generators.cs):
  `probability` -1 means the row is always picked; any other value is rolled
  against, one row to a roll, the rows' values being cumulative (:108-178, the
  roll at :121, the test at :157, GetTotalProbability and GetAdjustedProbability
  after it). `init_Create` is how many one pick makes - 1 when either count is
  -1 - cut to the room left on the generator (its MaxGeneratedObjects, int 81)
  and on the row (:281-314). `max_Create` is the most of the row alive or waiting
  at once, -1 for no limit of its own (GeneratorProfile.cs:128-130).
  `when_Create` is what frees the row to be made again: Destruction (1) when what
  it made is destroyed or dies, PickUp (2) when it is picked up; Undef (0) is
  taken as whichever happened, with a warning in the server's log
  (GeneratorProfile.cs:526-564; :541-545 take Destruction and PickUp for each
  other; nothing in ACE.Server raises RegenerationType.Death, so a row whose
  when_Create is Death (4) is never freed: made once, never again). `delay` is the seconds after that before the row may be picked again
  (:561, and the Delay property at :106-115: a row with NULL takes the first
  row's, else 0). Picking stops when the generator holds MaxGeneratedObjects, and
  while it starts up at InitGeneratedObjects (int 82) (:319-338).
* **A new generator weenie** is `core.encounter.templates.new_generator`: the
  look most of ACE-World's own generators have (its docstring has the count), and
  its MaxGeneratedObjects and InitGeneratedObjects are set by
  `core.encounter.draft.fit_counts` to what its always-made rows want at once, as
  the encounter builder sets them.

* **A row scattered around the generator** is where_Create Scatter (2) without
  Specific: Spawn() tries Specific first, then Scatter (Entity/GeneratorProfile.cs:
  285-289). Spawn_Scatter (:352-393) starts from the generator's own Location (its
  cell and facing), adds the row's origin as an offset **unturned** when the row's
  obj_Cell_Id is 0 (:371-376; a cell above 0 throws the row's spot away), lifts it
  0.05 m (:378), and hands the physics a SetPosition of RandomScatter with the
  generator's **GeneratorRadius (float 43), 0 when it has none** (:354, :386). The
  physics (Physics/PhysicsObj.cs:1395-1483) tries **20 spots** (SetPosition.cs:39,
  49): each moves X and Y each by a random amount from -radius to +radius
  (:1401-1404), so the spots fill a **square** of side twice the radius, lined up
  east-west and north-south, not a circle. Outdoors a spot is held inside the
  landblock (:1407-1411), refused on ground too steep to walk (:1420-1422) and
  set on the ground when within 10 m of it (:1430-1443); indoors it must lie in
  one of the landblock's rooms (:1461-1473). When none of the 20 works the thing
  is not made (GeneratorProfile.cs:304-311 destroys it). The row's angles are
  not read: it faces as the generator does. ACE-World's own Scatter rows are
  nearly all written cell 0, offset 0, angles (1, 0, 0, 0), which a new one
  copies (`add_scatter`).

* **A scatter generator's table** (the Landblock editor's scatter way):
  how a chance typed as a percent is written and what it really comes to, read at
  aadedb3 in WorldObject_Generators.cs (SelectAProfile :108-178, GetTotalProbability
  :184-213, GetAdjustedProbability :238-276, GetSpawnObjectsForProfile :281-314, the
  stops :319-337, the start loop :661-677) - the section "a scatter generator's table"
  below says each line; `percents`, `set_chance`, `pick_odds`, `row_said`, `counts_for`.

A new row here starts as the encounter builder's new spawn row does
(`core.encounter.draft.gen_row`): always made (probability -1), one of it,
made again when destroyed, no delay.
"""
import copy
import math

from core import linkable
from core import placeedit as E
from core import placement as P
from core.encounter import draft as D
from core.encounter import templates as T
from core.propmeta import ENUMS
from core.weenie.identity import filename_for, suggest_class_name
from core.weenie.model import Weenie
from core.weenie.sqlwrite import WeenieWriter

FREE_CELL = 0x00000100          # indoors on no landblock: for the preview, never written
NAME = ENUMS["PropertyString"]["Name"]
RADIUS = ENUMS["PropertyFloat"]["GeneratorRadius"]          # 43
REGEN_FLOAT = ENUMS["PropertyFloat"]["RegenerationInterval"]    # 41
DELAY_FLOAT = ENUMS["PropertyFloat"]["GeneratorInitialDelay"]   # 121
# A new generator's RegenerationInterval, in seconds. Without one a Generic generator
# makes nothing at all: only a Container, or an event generator with interval 0, is
# started as it enters the world (WorldObject_Generators.cs:490-491), and with interval
# 0 no regeneration ever comes (WorldObject_Tick.cs:70-78). 60 is what ACE-World's own
# Generic generators most often carry (1,221 of 2,696; 2,685 carry one).
REGEN = 60.0
SCATTER_TRIES = 20                                          # SetPosition.Default_NumTries
NEW_NAME = "New Generator"
DEFAULT_RADIUS = 5.0
# the GeneratorRadius every new generator is written with
NEW_GENERATOR_RADIUS = dict(T.GEN_FLOATS)["GeneratorRadius"]
RELATIVE_MODE, SCATTER_MODE = "relative", "scatter"

NEW_ROW = {"probability": "-1", "delay": "0", "init_Create": "1", "max_Create": "1",
           "when_Create": "1", "where_Create": "4", "stack_Size": "-1", "palette_Id": "0",
           "shade": "0"}

# The fields of a row that matter to a relative spawn: (column, ACE's name, what it does)
FIELDS = (
    ("probability", "probability",
     "-1: always made. Anything else is a chance: the generator rolls once and makes the "
     "first row whose value the roll is under, the rows' values adding up in order."),
    ("init_Create", "init_Create",
     "How many one pick of this row makes, while the generator and the row have room."),
    ("max_Create", "max_Create",
     "The most of this row alive at once; -1 for no limit of its own."),
    ("delay", "delay",
     "Seconds after one is destroyed or picked up before the row may be made again. "
     "Empty (NULL) takes the first row's delay."),
    ("when_Create", "when_Create",
     "What frees the row to be made again: Destruction (destroyed or killed) or PickUp. "
     "Death frees it never: ACE tells a generator only of a destruction or a pick-up, so a "
     "row with Death is made once and not again."),
    ("where_Create", "where_Create",
     "Specific with no cell is an offset from the generator: the only kind drawn here."),
)
WHEN = (("Destruction", 1), ("PickUp", 2), ("Death (never made again)", 4), ("Undef", 0))
WHERE = (("Specific", 4), ("SpecificTreasure", 68), ("Scatter", 2), ("ScatterTreasure", 66),
         ("OnTop", 1), ("Contain", 8), ("Shop", 32), ("Undef", 0))


def like_new():
    """What a new row copies its fields from when no row is picked."""
    return E.Item(P.GENERATOR, NEW_ROW)


def alone(wcid, rows=(), facts=None, rotation_offset=True, heading=0.0):
    """A Building of one generator's rows with no landblock: the generator at
    (0, 0, 0), facing `heading`, for the preview alone."""
    anchor = E.Anchor(FREE_CELL, (0.0, 0.0, 0.0), P.rotation_for_heading(heading),
                      preview=True, what="the middle of the grid (not written anywhere)")
    return E.Building.for_generator(wcid, list(rows), 0, None, facts, anchor, rotation_offset)


def face(b, heading):
    """Turn the preview's generator; no row changes and it is no step to undo."""
    b.anchor = E.Anchor(FREE_CELL, (0.0, 0.0, 0.0), P.rotation_for_heading(heading),
                        preview=True, what=b.anchor.what if b.anchor is not None else "")


def not_drawn(b, item):
    """Why a row is not drawn on the grid, or None when it is."""
    kind = b.where_kind(item)
    where = item.value("where_Create", 0) or 0
    if item.value("weenie_Class_Id") == linkable.PLACEHOLDER:
        return linkable.PLACEHOLDER_WHY          # never made (GeneratorProfile.cs:50-54)
    if kind == E.IN_CELL:
        return (f"not drawn here: {P.where_text(where)} in cell "
                f"0x{item.value('obj_Cell_Id', 0) or 0:08X}, a fixed place on a landblock")
    if kind == E.SCATTER:
        return "scattered around the generator (Scatter): anywhere in the square drawn"
    if kind == E.ELSEWHERE:
        return ("not drawn here: " + ("Contain, made in the generator's inventory"
                                      if where & P.CONTAIN else
                                      "Shop, made in the generator's shop"))
    return None


def mode_of(b):
    """Which way most of the generator's rows are made: SCATTER_MODE when more are
    scattered than placed relative to it, else RELATIVE_MODE (a tie, or none)."""
    rel = sum(1 for it in b.items if b.where_kind(it) == E.RELATIVE)
    sc = sum(1 for it in b.items if b.where_kind(it) == E.SCATTER)
    return SCATTER_MODE if sc > rel else RELATIVE_MODE


def _make_scatter(it):
    where = it.value("where_Create", 0) or 0
    it.put(where_Create=str(where & ~(P.SPECIFIC | P.CONTAIN | P.SHOP | P.ON_TOP) | P.SCATTER),
           obj_Cell_Id="0", origin_X="0", origin_Y="0", origin_Z="0",
           angles_W="1", angles_X="0", angles_Y="0", angles_Z="0")


def add_scatter(b, wcid, like=None):
    """A new row scattered around the generator, its fields copied from `like`
    (else a new row's), written as ACE-World's own Scatter rows are; its index.
    One step to undo."""
    b._step()
    it = b._new_row(wcid, like if like is not None else like_new())
    _make_scatter(it)
    b.items.append(it)
    return len(b.items) - 1


def to_scatter(b):
    """Every row placed relative to the generator made a scattered one: its offset
    and facing are dropped. One step to undo; how many changed."""
    idx = [i for i, it in enumerate(b.items) if b.where_kind(it) == E.RELATIVE]
    if idx:
        b._step()
        for i in idx:
            _make_scatter(b.items[i])
    return len(idx)


def to_relative(b, radius):
    """Every scattered row made one at its own spot relative to the generator, laid
    in a ring of `radius` metres (DEFAULT_RADIUS when 0) facing outward, the first
    due north. One step to undo; how many changed."""
    idx = [i for i, it in enumerate(b.items) if b.where_kind(it) == E.SCATTER]
    if not idx:
        return 0
    b._step()
    poses = E.template_poses(b.anchor, E.ring(len(idx), radius if radius > 0 else DEFAULT_RADIUS))
    for i, (origin, rotation) in zip(idx, poses):
        it = b.items[i]
        where = it.value("where_Create", 0) or 0
        it.put(where_Create=str(where & ~P.SCATTER | P.SPECIFIC))
        b._set_pose(it, b.anchor.cell, origin, rotation, E.RELATIVE)
    return len(idx)


def scatter_centres(b):
    """{(x, y): [row index]}: where each scattered row's square is centred on the
    grid - the generator's spot, moved by the row's offset unturned when its cell
    is 0 (GeneratorProfile.cs:371-376)."""
    out = {}
    a = b.anchor
    for i, it in enumerate(b.items):
        if b.where_kind(it) != E.SCATTER:
            continue
        x, y = a.origin[0], a.origin[1]
        if not (it.value("obj_Cell_Id", 0) or 0):
            ox, oy, _oz = it.origin()
            x, y = x + ox, y + oy
        out.setdefault((round(x, 6), round(y, 6)), []).append(i)
    return out


def scatter_text(radius):
    """What the server does with a scattered row, in one sentence."""
    if radius <= 0:
        return ("GeneratorRadius 0: each one is made on the generator's own spot (plus "
                "the row's offset, if it has one), not scattered at all.")
    return (f"Each one is made at a random spot up to {radius:g} m east or west and up to "
            f"{radius:g} m north or south of the generator (a square, not a circle); the "
            f"server tries {SCATTER_TRIES} spots - outdoors only walkable ground on the "
            f"generator's landblock, indoors only inside one of the landblock's rooms - "
            f"and when none of them works that one is not made.")


def radius_of(weenie):
    """A weenie's GeneratorRadius, or None."""
    v = D.get_prop(weenie, D.FLOAT, RADIUS) if weenie is not None else None
    return None if v is None else float(v)


def reach(b):
    """The farthest a relative row is from the generator, flat on the ground."""
    far = 0.0
    for it in b.items:
        if b.where_kind(it) == E.RELATIVE:
            x, y, _z = it.origin()
            far = max(far, math.hypot(x, y))
    return far


def set_height(b, i, z):
    """A relative row's height offset; True when it changed."""
    it = b.items[i]
    got = b.pose(it)
    if got is None or b.where_kind(it) != E.RELATIVE:
        return False
    cell, origin, _rot = got
    base = b.anchor.origin[2]
    if abs(origin[2] - (base + z)) < 1e-9:
        return False
    return b.move(i, cell, (origin[0], origin[1], base + z))


def field_text(col, text):
    """A field's text as it will be written, or raise ValueError saying what is
    wrong with it."""
    t = str(text).strip()
    if col == "delay" and (not t or t.upper() == "NULL"):
        return "NULL"
    try:
        if col in ("probability", "delay"):
            v = float(t)
            if col == "delay" and v < 0:
                raise ValueError
            return E.number(v)
        v = int(t, 0)
    except ValueError:
        raise ValueError(f"{col} cannot be \"{t}\"") from None
    if col in ("init_Create", "max_Create") and v < -1:
        raise ValueError(f"{col} is -1 or more")
    if col in ("when_Create", "where_Create") and v < 0:
        raise ValueError(f"{col} is 0 or more")
    return str(v)


def set_field(b, i, col, text):
    """Set one field of row i (one step to undo); True when it changed."""
    new = field_text(col, text)
    if P.value_of(b.items[i].text.get(col)) == P.value_of(new):
        return False
    b.set_fields(i, **{col: new})
    return True


def round_step(least):
    """The smallest of 1, 2, 5 times a power of ten that is at least `least`."""
    if least <= 0:
        return 1.0
    power = 10.0 ** math.floor(math.log10(least))
    for m in (1.0, 2.0, 5.0, 10.0):
        if m * power >= least * (1 - 1e-9):
            return m * power
    return 10.0 * power


def rings(scale, far, near=0.0, gap=60.0, most=40):
    """(step, [radius]) for a grid's rings: `gap` pixels apart or more at `scale`
    pixels a metre, from `near` out to `far` metres, `most` of them at most."""
    step = round_step(gap / scale)
    first = max(1, int(math.floor(near / step)))
    last = min(int(math.ceil(far / step)), first + most - 1)
    return step, [k * step for k in range(first, last + 1)]


# ---- a new generator weenie ----------------------------------------------------
class _One:
    """What `templates.new_generator` and `draft.fit_counts` ask of a draft, for
    one weenie with the WCID given."""

    def __init__(self, wcid, when=None):
        self.wcid, self.when, self.weenie = int(wcid), when, None

    def new_weenie(self, name, wtype, full=None, kind=None):
        name = str(name).strip()
        if not name:
            raise ValueError("A new generator needs a name.")
        self.weenie = Weenie(class_id=self.wcid,
                             class_name=suggest_class_name(None, self.wcid, name),
                             type=wtype, last_modified=D.stamp(self.when))
        D.set_prop(self.weenie, D.STRING, NAME, name)
        return self.weenie

    def is_full(self, _w):
        return True


def check_wcid(text):
    """The WCID typed, or raise ValueError."""
    try:
        wcid = int(str(text).strip(), 0)
    except ValueError:
        raise ValueError("Give the new generator a WCID: a number.") from None
    if wcid <= 0:
        raise ValueError("A WCID is above 0.")
    return wcid


def _fit(d, w, alive, first):
    """A new generator's MaxGeneratedObjects and InitGeneratedObjects: what its
    always-made rows want (`draft.fit_counts`), each replaced by `alive` or `first`
    where that is not 0, the second cut to the first where only the first was given,
    and the first raised to the second (WorldObject_Generators.cs:56-68)."""
    D.fit_counts(d, w, 0)
    if alive or first:
        mx, init = D.counts_of(w)
        mx, init = alive or mx, first or init
        if alive and init > alive and not first:
            init = alive                 # it cannot start with more than it may hold
        mx = max(mx, init)               # as the server would, with a warning in its log
        D.set_prop(w, D.INT, D.M.MAX_GENERATED, mx)
        D.set_prop(w, D.INT, D.M.INIT_GENERATED, init)


def counts_for(rows, alive=0, first=0, new=True):
    """(MaxGeneratedObjects, InitGeneratedObjects) a generator with these rows runs
    with: for a new one, what `new_generator_weenie` writes (`_fit`); for one in a
    file, `alive` and `first` as written, the first raised to the second where it is
    0 or less (WorldObject_Generators.cs:61-65)."""
    alive, first = max(int(alive or 0), 0), max(int(first or 0), 0)
    if new:
        d = _One(1)
        w = T.new_generator(d, "Counts", True, REGEN)
        w.tables[D.GENERATOR] = [_parsed(r) for r in rows]
        _fit(d, w, alive, first)
        return D.counts_of(w)
    if (alive <= 0 or alive < first) and first > 0:
        alive = first
    return alive, first


def _parsed(r):
    """A row as the weenie parser holds it: an Item's texts read as values, a dict as it is."""
    return {c: P.value_of(t) for c, t in r.text.items()} if hasattr(r, "text") else dict(r)


def new_generator_weenie(wcid, name, rows, lookups=None, when=None, radius=None, regen=REGEN,
                         delay=0.0, alive=0, first=0):
    """(the weenie's SQL, its file name, its class name, what its counts were set
    to) for a new generator holding `rows` (a Building's `generator_rows()`), with
    its GeneratorRadius set when `radius` is given and a RegenerationInterval of
    `regen` seconds - without which it would make nothing (`REGEN`). `delay` is its
    GeneratorInitialDelay; `alive` and `first`, its MaxGeneratedObjects and
    InitGeneratedObjects where they are not 0 (0: what its always-made rows want).
    The server raises the first to the second where it is less
    (WorldObject_Generators.cs:56-68), so that is done here and said."""
    d = _One(check_wcid(wcid), when)
    w = T.new_generator(d, name, True, regen)
    if radius is not None:
        D.set_prop(w, D.FLOAT, RADIUS, float(radius))
    if rows:                    # written under the weenie's own WCID, whatever theirs was
        w.tables[D.GENERATOR] = [dict(r) for r in rows]
    alive, first = max(int(alive or 0), 0), max(int(first or 0), 0)
    _fit(d, w, alive, first)
    if delay and float(delay) > 0:
        D.set_prop(w, D.FLOAT, DELAY_FLOAT, float(delay))
    mx, init = D.counts_of(w)
    said = (f"MaxGeneratedObjects {mx} and InitGeneratedObjects {init}"
            + ("" if alive or first else ": what its always-made rows want at once")) \
        if rows or alive or first else "no rows yet"
    if regen:
        said += (f"; RegenerationInterval {regen:g}: it makes them as it enters the world and, "
                 f"every {regen:g} seconds, whatever has gone")
    else:
        said += ("; RegenerationInterval 0: it makes nothing by itself, only when a signal "
                 "or an event tells it to")
    if delay and float(delay) > 0:
        said += f"; its first making waits {float(delay):g} seconds (GeneratorInitialDelay)"
    return (WeenieWriter(lookups, strict=False).write(w),
            filename_for(w.class_id, w.name), w.class_name, said)


BASIC_PROPS = (("regen", D.FLOAT, REGEN_FLOAT), ("delay", D.FLOAT, DELAY_FLOAT),
               ("alive", D.INT, D.M.MAX_GENERATED), ("first", D.INT, D.M.INIT_GENERATED))


def basics_of(weenie):
    """A generator weenie's basics as its file has them: {key: value}, 0 for one it
    does not carry (`core.newgen.BASICS`' keys)."""
    out = {}
    for key, kind, pid in BASIC_PROPS:
        v = D.get_prop(weenie, kind, pid)
        out[key] = (float(v) if kind == D.FLOAT else int(v)) if v is not None else 0
    return out


def set_basics(weenie, values):
    """Set the basics named in `values` on a weenie, as typed: a number written as it
    is (0 too - the server reads an unset one as 0). Returns the weenie."""
    for key, kind, pid in BASIC_PROPS:
        if key in values:
            v = values[key]
            D.set_prop(weenie, kind, pid, float(v) if kind == D.FLOAT else int(v))
    return weenie


def with_radius(weenie, radius):
    """A copy of the weenie with its GeneratorRadius set to `radius`."""
    w = copy.deepcopy(weenie)
    D.set_prop(w, D.FLOAT, RADIUS, float(radius))
    return w


def with_name(weenie, name):
    """A copy of the weenie with its Name (string 1) set. Its class name and the
    file's name are left as they are."""
    w = copy.deepcopy(weenie)
    w.set_name(name)
    return w


def counts_note(weenie, rows):
    """For a generator already in a file: a sentence when its MaxGeneratedObjects
    is less than its always-made rows now want at once, else ''. Said, not fixed."""
    w = copy.deepcopy(weenie)
    w.tables[D.GENERATOR] = [dict(r) for r in rows]
    want = D.want(w)
    mx, init = D.counts_of(w)
    cap = init if init > 0 and (mx <= 0 or mx < init) else mx
    if want > cap:
        return (f"its always-made rows want {want} alive at once, and its "
                f"MaxGeneratedObjects is {cap}: the generator stops at {cap}, so not every "
                f"row is made each time - right if the rows are a choice to draw from, a "
                f"fault if all were meant to stand. That number "
                f"is in the weenie's own properties and is not changed here")
    return ""



# ---- a scatter generator's table ---------------------------------
# The Landblock editor's "How a weenie is placed" > "A scatter generator" shows one row
# a weenie the generator makes, with how many it starts with, how many it keeps up to,
# its chance as a percent (100%: always), and beside it what that chance comes to as
# the server rolls it. Read in ACE, ACEmulator/ACE @ aadedb3, paths under
# Source/ACE.Server/:
#
# * Each time the generator makes something it calls SelectAProfile
#   (WorldObjects/WorldObject_Generators.cs:108-178): as it starts, again and again
#   until it holds its InitGeneratedObjects (:661-677, the stop at :319-337), and
#   once at each regeneration after (:681). A row with probability -1 is always taken
#   (:157) and the call goes on to the next row; any other row is a rung of one
#   ladder: one roll from 0 up to GetTotalProbability (:120), and the first row whose
#   rung (GetAdjustedProbability, :238-276: the steps up from each row before it, a
#   step counted only for a row with room, the ladder starting again from 0 where a
#   rung is lower than the one before) is above the roll is taken - and the call
#   ends there (:167-171), so a -1 row after it waits for the next call.
#   GetTotalProbability (:184-213) is 1 while any -1 row has room, else the ladder's
#   top - so with a -1 row in play a 30% row is taken 30% of the time, and with none
#   one of the rolled rows is always taken, each by its share of their sum. The one
#   model of that ladder is `core.encounter.templates.chances`; `pick_odds` gives it
#   the rungs and the top.
# * A row taken makes its init_Create, 1 when init_Create or max_Create is -1
#   (:281-314), cut to the room left on the generator (MaxGeneratedObjects less what
#   it holds) and on the row (max_Create less what the row holds; -1 no limit of its
#   own). A row has room while what it holds is under its max_Create
#   (Entity/GeneratorProfile.cs:130), so max_Create 0 never makes one.
# * MaxGeneratedObjects and InitGeneratedObjects are the generator's: it stops once it
#   holds the first, and as it starts once it holds the second (:319-337); the first is
#   raised to the second where it is less (:56-65).
#
# So the table writes "Starts with" as init_Create and "Keeps up to" as max_Create, a
# 100% chance as -1, and the rows under 100% as a rising ladder of their percents in
# row order (30% then 20% is written 0.3 then 0.5), read back the same way.
ALWAYS = 100.0


def _never(r):
    """Whether the server never takes this row: a placeholder (GeneratorProfile.cs:50-54)
    or one with no room from the start (max_Create 0, :130)."""
    return r.value("weenie_Class_Id") == linkable.PLACEHOLDER or (r.value("max_Create", 0) or 0) == 0


def _maxed(r):
    """Whether the server counts the row out of the ladder: kept up to 0 (IsMaxed,
    GeneratorProfile.cs:130). A placeholder is not: GetTotalProbability and
    GetAdjustedProbability add its step all the same (WorldObject_Generators.cs:184-213, 238-275)."""
    return (r.value("max_Create", 0) or 0) == 0


def percents(rows):
    """Each row's chance as the table shows it: 100 for a row always made (-1), else
    its step up the ladder times 100 (GetAdjustedProbability's step, the ladder
    starting again where a rung is lower than the one before); None for a placeholder."""
    out, last = [], 0.0
    for r in rows:
        if r.value("weenie_Class_Id") == linkable.PLACEHOLDER:
            out.append(None)
            continue
        p = float(r.value("probability", -1) if r.value("probability") is not None else -1)
        if p == -1:
            out.append(ALWAYS)
            continue
        if last > p:
            last = 0.0
        out.append(round((p - last) * 100.0, 6))
        last = p
    return out


def ladder_texts(pcts):
    """The probabilities written for chances typed as percents: -1 at 100 or more,
    else the rising ladder of the percents under 100, in order."""
    out, top = [], 0.0
    for pct in pcts:
        if pct is None:
            out.append(None)
        elif pct >= ALWAYS:
            out.append("-1")
        else:
            top += max(float(pct), 0.0) / 100.0
            out.append(E.number(round(top, 6)))
    return out


def set_chance(b, i, pct):
    """Row i's chance set to `pct` percent: it and every rolled row after it written
    again on the ladder (`ladder_texts`). One step to undo; True when anything changed."""
    pcts = percents(b.items)
    pcts[i] = max(0.0, min(float(pct), ALWAYS))
    texts = ladder_texts(pcts)
    change = {k: t for k, t in enumerate(texts) if t is not None
              and abs(float(t) - float(b.items[k].value("probability", -1)
                                       if b.items[k].value("probability") is not None else -1)) > 1e-9}
    if not change:
        return False
    b._step()
    for k, t in change.items():
        b.items[k].put(probability=t)
    return True


def over_said(rows):
    """A warning when the rolled rows' chances add up past 100%, else "": ACE rolls in
    [0, 1) while a row at 100% has room, so the rungs above 1 are never reached and the
    last rows get less than they say (WorldObject_Generators.cs:120, :184-213)."""
    total = sum(p for p in percents(rows) if p is not None and p < ALWAYS)
    if total <= ALWAYS + 1e-9:
        return ""
    return (f" The chances add up to {total:g}%: with a weenie at 100% in the table the server rolls "
            f"only up to 100%, so the last rows get less than they say.")


def pick_odds(rows):
    """[(now, full)] a row: the share of the generator's turns (each SelectAProfile)
    that make it while every row has room, and once its rows always made are all up -
    None for `full` where there are none, or where nothing changes; (None, None) for a
    row never taken (`_never`)."""
    rungs, at, top_now, last, cum = [], {}, None, 0.0, 0.0
    always = any(not _maxed(r) and r.value("probability", -1) == -1 for r in rows)
    before = []                                       # the ladder's height before each row
    for k, r in enumerate(rows):
        before.append(cum)
        p = r.value("probability", -1)
        p = -1.0 if p is None else float(p)
        if p == -1:
            continue
        if not _maxed(r):                  # a placeholder still counts here (:184-213), it is only never taken
            if last > p:
                last = 0.0
            cum += p - last
            at[k] = len(rungs)
            rungs.append(cum)
        last = p
    top_now = 1.0 if always else None
    now = T.chances(rungs, top_now) if rungs else []
    full = T.chances(rungs) if rungs and always else []
    out = []
    for k, r in enumerate(rows):
        if _never(r):
            out.append((None, None))
        elif k in at:
            f = full[at[k]] if full else None
            out.append((now[at[k]], f if f is not None and abs(f - now[at[k]]) > 1e-9 else None))
        else:                       # always made, unless a rolled row before it ended the turn
            out.append((max(0.0, 1.0 - before[k]) if rungs else 1.0, None))
    return out


def per_pick(r):
    """How many one pick of row r makes, and the most of it kept (None: no limit of its own)."""
    init, mx = r.value("init_Create", 1), r.value("max_Create", 1)
    init = 1 if init is None else int(init)
    mx = 1 if mx is None else int(mx)
    return (1 if -1 in (init, mx) else init), (None if mx == -1 else mx)


def _pc(x):
    return f"{round(x * 100.0, 1):g}%"


def filled_above(rows, i, cap):
    """Whether the rows always made (100%) above row i, a rolled row, fill the generator's
    MaxGeneratedObjects `cap` by themselves: each call of SelectAProfile takes every such row
    that has room (:157, probability -1) before it reaches a later one, and ends at once when
    the generator holds Max (GenStopSelectProfileConditions, :317-323, CurrentCreate counting
    what is queued, GeneratorProfile.cs:60-73), so a row below them is reached only while their
    own kept-up-to (max_Create) leaves a place open. False where `cap` is not known (None)."""
    if cap is None or cap <= 0 or rows[i].value("probability", -1) == -1:
        return False
    total = 0
    for o in rows[:i]:
        if _never(o) or o.value("probability", -1) != -1:
            continue
        _n, mx = per_pick(o)
        if mx is None:
            return True
        total += mx
    return total >= cap


def row_said(rows, i, odds=None, cap=None):
    """What row i's chance really comes to, in words, with how many it makes. `cap` is the
    generator's MaxGeneratedObjects where known (`counts_for`)."""
    r = rows[i]
    odds = pick_odds(rows) if odds is None else odds
    now, full = odds[i]
    n, mx = per_pick(r)
    if now is not None and n > 0 and filled_above(rows, i, cap):
        return (f"Never made: the weenies above it at 100% fill the generator's \"At most alive\" "
                f"({cap}) by themselves, so it stops before this one.")
    if now is None:
        return "Never made: it keeps up to 0." if (r.value("max_Create", 0) or 0) == 0 \
            else "Never made: it is a placeholder."
    if n <= 0:
        return "Never made: it starts with 0."
    many = f" {n} at a time, up to {'no limit of its own' if mx is None else mx}."
    p = r.value("probability", -1)
    if p is None or float(p) == -1:
        if now >= 1.0 - 1e-9:
            return "Made every time the generator makes something:" + many
        return (f"Made {_pc(now)} of the times the generator makes something: a weenie above it "
                f"under 100%, when chosen, ends that time." + many)
    if now <= 0:
        return "Never chosen: its chance comes to 0%." + many
    if not any(not _never(o) and o.value("probability", -1) == -1 for o in rows):
        return (f"Chosen {_pc(now)} of the times the generator makes something: with no weenie at "
                f"100%, one of those under 100% is always chosen, each by its share." + many)
    return (f"Chosen {_pc(now)} of the times the generator makes something"
            + (f", {_pc(full)} once those at 100% are all up" if full is not None else "")
            + "." + many)


def kept_together(rows):
    """How many the rows keep up to together: an int, or None where one has no limit."""
    total = 0
    for r in rows:
        if _never(r):
            continue
        _n, mx = per_pick(r)
        if mx is None:
            return None
        total += mx
    return total


def counts_said(rows, mx, init, regen):
    """The generator's own line under the table: at most, as it starts, and after."""
    if mx <= 0:
        return "At most 0 alive at once: it never makes anything."
    together = kept_together(rows)
    said = f"At most {mx} alive at once"
    if together is None or together > mx:
        said += (" - its weenies could keep up to "
                 + ("any number" if together is None else str(together)) + f" together, so it stops at {mx}")
    said += ". " + (f"As it starts it makes {init}" if init > 0 else "It makes nothing as it starts")
    if regen and regen > 0:
        said += f"; then every {regen:g} s it makes again what has gone."
    else:
        said += "; with \"Makes again every\" 0 it makes nothing more by itself."
    return said
