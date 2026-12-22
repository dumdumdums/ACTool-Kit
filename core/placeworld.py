"""Everything already standing in a dungeon when the server makes a thing there, and
the order it makes things in: the second phase of its placement check (the walls
and floors are core/placephysics.py's first, and so is the drop onto the floor
after both), and the things that drop may land on (`steps_onto`). No Qt; run on the
Landblock editor's worker, and by `tools/check placement server.py`.

Read line for line from ACEmulator/ACE @ aadedb3, Source/ACE.Server/ unless said.
Where the code does not say, nothing is guessed: it is listed under "Open" below
and in the Landblock editor's notes.

**What stands there.** Every thing the server has already made on the landblock,
and each room's own fixed objects from the cell dat: `EnvCell.init_static_objects`
(Physics/Common/EnvCell.cs:373-395) makes each with `PhysicsObj.makeObject(id, 0,
dynamic: false)` - Static (PhysicsObj.cs:724-737) - and puts it at its frame in the
room (`add_obj_to_cell`, :1946-1956). A 0x01 id is one model at the object's own
frame (`CreateMesh`, PartArray.cs:78-87, MasterDBMap.cs:5-14; `UpdateParts`
:594-606 with no placement frame); a 0x02 id a Setup whose parts stand at its
placement 0x65, else 0 (`SetPlacementFrame`, :504-526; InitObjectEnd,
PhysicsObj.cs:742-752), each part's frame the object's combined with the part's,
its origin scaled by the object's scale (AFrame.Combine, AFrame.cs:51-55), and each
model scaled by the Setup's per-part scale times the object's (PartArray.cs:
348-352, 529-545). A dat object "has a physics BSP" when any of its models has one
(`CacheHasPhysicsBSP`, PartArray.cs:58-70, PhysicsObj.cs:785).

**A weenie's physics state** (WorldObject.InitPhysicsObj, WorldObjects/
WorldObject.cs:140-182; CalculatedPhysicsState, WorldObject_Networking.cs:
262-276, 523-680): int 93 PhysicsState when the weenie has it, else EdgeSlide |
LightingOn | Gravity | ReportCollisions (Physics/PhysicsGlobals.cs:25-26); Ethereal
is bool 13 when set, else the state's own bit (WorldObject_Properties.cs:
1003-1019). It is worked out before the
physics object exists (Landblock.cs:864-865), and Static, Missile and
ParticleEmitter read the physics object (WorldObject_Properties.cs:962-966,
997-1000, 1027-1030, 1063-1067), so for a weenie they are always cleared: a
weenie is never Static here. "Has a physics BSP" is its Setup's flag 0x8
(SetupModel.cs:53, SetupFlags.cs:11). ReportCollisions is set but never read by
the placement check.

**Who collides with whom** (ObjCell.FindObjCollisions, ObjCell.cs:150-201;
PhysicsObj.FindObjCollisions and _Inner, PhysicsObj.cs:381-475): each cell the
newcomer's spheres reach is asked for every thing whose shadow is in it, the
newest first. A thing's shape is tested, and a hit blocks - unless the thing is
not Static and it or the newcomer is Ethereal (:391-396, :457-463). IgnoreCollisions
(bool 11, bit 0x10) is not read: ACE asks it only of a thing also Ethereal
(:385-386), which passes anyway (`collides`). A newcomer is not a missile and
not a player, so neither MissileIgnore (ObjectInfo.cs:71-94) nor the players'
exemption applies. Stepping down - the drop - the same things are asked in the same
order, and the body may land on one (`World.step_down`, core/placephysics.py's
docstring, "Landing on things"); a weenie made as a Creature (`CREATURES`) is passed
through there where it has spheres (Sphere.cs:317-320).

**Shapes.** With a physics BSP: each model's - tested when one of the newcomer's
spheres, taken into the model's frame and divided by its scale, reaches the root
sphere of the model's physics BSP (GfxObj.cs:73-91, PhysicsPart.cs:52-60), then
`sphere_intersects_solid` of each sphere (BSPTree.cs:131-157). Without one, its
cylinder spheres when it has any (CylSphere.cs:205-215, 222-250, 344-353: the
newcomer's sphere within the cylinder's radius across, and within its height and
radius up; the second sphere tested with the first's radius across), else its
spheres (Sphere.cs:264-313: centres closer than the two radii, less EPSILON; both
the newcomer's spheres against the first's radius). Each at the thing's scale.

**Shadows** - which cells list a thing: a dat object's, its cylinder spheres' cell
list when it has them and no physics BSP, else its models' boxes through the
portals (`calc_cross_cells_static`, PhysicsObj.cs:2107-2118; `find_bbox_cell_list`,
:2478-2494; EnvCell.find_transit_cells for parts, EnvCell.cs:245-309; BBox,
Physics/Collision/BBox.cs:36-127; PlaneExtensions.intersect_box, :49-72;
BSPNode.box_intersects_cell_bsp, BSPNode.cs:118-139). A weenie's, once made: with a
physics BSP the same boxes (`calc_cross_cells`, :2086-2105); without, every cell its
own placement's cell list held (`SetPositionInternal`, :1258-1272) - a Storage or
Corpse, put in its cell unchecked, its cylinder spheres' or sorting sphere's cell
list (:533-543, 2094-2101).

**The order** - an assumption, said on screen where it decides something:
landblock instances are made in the order the database returns them
(Landblock.cs:204-244; WorldDatabaseWithEntityCache.cs:600-604 asks with no ORDER
BY), taken here as GUID order; a link child or a generator's row is made by its
generator after them, each seeing the landblock's instances and its own
generator's earlier things only. When a generator's first try for a row fails,
the thing is still counted as spawned "to prevent retry spam"
(GeneratorProfile.cs:300-306) and only `DestroyAll`/`CleanupProfile` (:603-620)
frees it: that row is not tried again until the generator is made anew.

**A generator's rows start from where the server leaves it** (`Job.follow`): a row
relative to its generator (Specific with obj_Cell_Id 0), or at it (Spawn_Default),
is placed from `Generator.Location` (GeneratorProfile.cs:326-344, 418-426), which
`SyncLocation` (WorldObject.cs:220-237) sets from where `enter_world` left the
generator - its own move and its drop onto the floor (:209-220). It spawns nothing
before that: a generator starts only from the landblock's generator lists, which
take a thing only once `AddPhysicsObj` has succeeded (Landblock.cs:867-891, 632-647;
`Generator_Update`, WorldObject_Generators.cs:631-648). So a row follows its
generator's verdict here: where it is made, the row is placed from there; where it
is not made, neither is the row (`WHY_NO_GENERATOR`); where it is not checked, the
row is placed from where the generator is written. A row in a cell of its own is
placed as written (GeneratorProfile.cs:322-324), and so is a link child
(WorldObject_Generators.cs:603-606 gives its profile the child's own cell).

**What a generator makes as its landblock loads** (`first_spawn`; the Landblock
editor runs every placed generator's own rows through the check with it). Every
landblock instance enters the world in one action (Landblock.cs:204-244) before any
generator ticks; a generator's first `Generator_Update` (WorldObject_Tick.cs:72-74,
112-120; Landblock.cs:474-489) only powers it up (`StartGenerator`,
WorldObject_Generators.cs:473-495) - it makes something at once only as a Container
that is not a Creature, or with a GeneratorEvent and no RegenerationInterval
(:489-491) - and its first `GeneratorRegeneration` in the same tick (Landblock.cs:
494-510; NextGeneratorRegenerationTime starts at 0, or never with a
RegenerationInterval of 0, WorldObject_Tick.cs:38, 77-78) runs `Generator_Generate`
(WorldObject_Generators.cs:655-687): while powering up, `SelectAProfile` again and
again until `GenStopSelectProfileConditions` (:317-337: as many as MaxGeneratedObjects,
or as InitGeneratedObjects while powering up, or every row maxed); with
InitGeneratedObjects 0, one pass. A pass walks the profiles in order (:107-176):
a placeholder (WCID 3666, GeneratorProfile.cs:50-54) or a maxed row is passed over;
an always row (probability -1) is queued `GetSpawnObjectsForProfile` times (:279-313:
its init_Create, or 1 when its init or max is -1, never past the generator's room
nor the row's max), the stop tested after each; a chance row ends the pass when it
is rolled. Then each profile's queue is made in profile order (:685-686,
GeneratorProfile.cs:154-224), each thing entering the world at once
(`EnterWorld`, WorldObject.cs:718-735; LandblockManager.cs:432-437) - so it is in the
way of the next. The profiles are the weenie's generator rows in the order the
database gives them (:41-50; WeenieConverter.cs:249-277 does not sort them: taken
as written), then one per link child (`AddGeneratorLinks`, :589-625, after them),
MaxGeneratedObjects first raised to InitGeneratedObjects where it is less (:56-65).
So a generator's own rows come before its link children, each copy of a row is a
thing of its own at the same spot, and a generator whose rows are all always made
makes a number of each known ahead; one with any chance row, not: each of its rows
is checked once, "if made" (`Verdict.if_made`). Treasure rows (their things rolled
from a table) and a Container's or an event's generator are not checked.
A Scatter row (a Job with `scatter`) is answered with its odds - how much of its
square works, how often each thing is made (core/placescatter.py) - and its things,
landing at random, are in nothing's way; each copy of it shares the first's answer.

**A Scripted fight's start made again** (`start_checker`, `again_said`). The fight's holder makes its start generator (core/encounter/templates.py,
`arrival_start`), which keeps one checker: made as the landblock loads, and again every
10 s once a player has woken it. A fight saved before decision 13 has that row OnTop,
made at the start generator's own Location (`Spawn_Default`, GeneratorProfile.cs:296-299,
419-427 at 7aab12b); one saved since, Specific with obj_Cell_Id 0 and 0.05 m up, made
that far above it (`Spawn_Specific`, :321-350). A start with a line was read standing
0.0003 m under the floor after its first spawn,
where a full-size body is refused in strips of a room: its checker is never made again
and the fight starts once a landblock load. So the Landblock editor sends one more job
for each start a placed generator makes, its checker as made again: placed from where
this check leaves the start (`Job.follow`) - its drop onto the floor, which stands for
"settled" (the floor itself, not the 0.0003 m under it) - at that
spot for an OnTop row, 0.05 m above it for the Specific one, seeing the landblock's
instances only. Not made, the holder is warned.

**Open** (not read, or not decided by the code): the database's real row order;
a thing that is animating (its parts where the animation has them, not at rest);
a shadow that reaches outdoors (not followed); a dat object whose Setup has no
placement 0x65 or 0 and several parts (ACE leaves the parts where they were made).
"""
import math

from .counting import counted
from core import placeland
from core import placescatter
from core import placement as P
from core import placephysics as PP
from core.dat import cells as C
from core.dat import datmath
from core.dat import land as L
from core.dat import models as M

EPSILON = PP.EPSILON
# PhysicsState bits (ACE.Entity/Enum/PhysicsState.cs)
ETHEREAL_BIT = 0x4
DEFAULT_STATE = 0x400 | 0x800 | 0x400000 | 0x8     # Gravity | LightingOn | EdgeSlide | ReportCollisions
SETUP_HAS_BSP = 0x8                                 # SetupFlags.HasPhysicsBSP
RESTING, DEFAULT_FRAME = 0x65, 0                    # placement frames tried
E_INDOOR = 0x0100                                   # a cell number this low is open land
CYL_LIMIT = 10                                      # find_cell_list takes 10 cylinders at most
WHY_NO_GENERATOR = "its generator is not made"      # a row of a generator the server does not make
FIXED = "a fixed object of the room"               # a room's own object, as named (its id in tips)
# WeenieTypes a weenie is made as a Creature from (WorldObjectFactory.cs:49-52, 57-58, 69-70,
# 127-130: Cow, Creature, Vendor, GamePiece, Pet, CombatPet - each a Creature's class; Admin
# and Sentinel come from a weenie as a GenericObject, :141-142): its WeenieObject IsCreature
# (WeenieObject.cs:48-57), and a dat object's is the empty DummyObject (PhysicsObj.cs:151)
CREATURES = frozenset((10, 12, 15, 61, 69, 71))
# a Scripted fight start's checker's PhysicsState (core/encounter/templates.py, CHECKER_INTS)
CHECKER_STATE = 6292508
POSITIVE, NEGATIVE, IN_PLANE, CROSSING = 0, 1, 2, 3  # Sidedness; Side Front 0, Behind 1, Close 2


# ---- models, as ACE's physics sees them -------------------------------------
class _Struct:
    """A GfxObj's physics data in the form placephysics.Solid reads."""
    __slots__ = ("vertices", "physics_polygons", "physics_bsp", "polygons", "solid")

    def __init__(self, g):
        self.vertices = {k: v[0] for k, v in g.vertices.items()}
        self.physics_polygons = {k: tuple(v & 0xFFFF for v in p.vertices)
                                 for k, p in g.physics_polygons.items()}
        self.physics_bsp, self.polygons, self.solid = g.physics_bsp, {}, None


class Gfx:
    """One model: its physics tree (or None), that tree's root sphere, its drawing
    tree's root sphere, and the box of all its vertices (GfxObj.cs:61-62, 95-111)."""
    __slots__ = ("gfx_id", "solid", "physics_sphere", "drawing_sphere", "box")

    def __init__(self, gfx_id, g):
        self.gfx_id = gfx_id
        self.solid = PP.Solid(_Struct(g)) if g.physics_bsp is not None else None
        root = g.physics_bsp
        self.physics_sphere = None if root is None else (root[3] if root[0] == "LEAF" else
                                                         root[4] if len(root) > 4 else None)
        self.drawing_sphere = g.drawing_sphere
        pts = [v[0] for v in g.vertices.values()]
        if pts:
            lo = [pts[0][0], pts[0][1], pts[0][2]]
            hi = list(lo)
            for p in pts:
                for i in range(3):
                    lo[i] = min(lo[i], p[i])
                    hi[i] = max(hi[i], p[i])
            self.box = (tuple(lo), tuple(hi))
        else:
            self.box = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))


class Shape:
    """A 0x02 Setup or a 0x01 model as ACE's PartArray makes it: its parts (Gfx or
    None), their placement frames (None: at the object's own frame), the Setup's
    per-part scales, spheres, cylinder spheres, sorting sphere, flags, and how far it
    steps down onto a floor unscaled (`step_down`: the Setup's StepDownHeight, a
    model's simple Setup 0 - PartArray.cs:236-241, SetupModel.cs:108-117)."""
    __slots__ = ("did", "parts", "frames", "scales", "spheres", "cylspheres", "sorting",
                 "flags", "has_bsp", "step_down")


class Shapes:
    """Shapes read from one portal dat, each once (`read(id)` gives a file's bytes),
    and the Scenes the land grows its trees and rocks from (core/placescenery.py).
    One thread."""

    def __init__(self, read):
        self.read = read
        self._shapes, self._gfx, self._scenes = {}, {}, {}

    def scenes_read(self):
        """{scene id: its Scene, or why it could not be read} of every Scene asked for."""
        return dict(self._scenes)

    def scene(self, sid):
        """A Scene (core/dat/land.py) read once, or why it cannot be, in words."""
        if sid not in self._scenes:
            blob = self.read(sid)
            if blob is None:
                got = f"your portal dat has no scene 0x{sid:08X}"
            else:
                try:
                    got = L.read_scene(blob)
                except L.LandError as err:
                    got = f"scene 0x{sid:08X} would not read: {err}"
            self._scenes[sid] = got
        return self._scenes[sid]

    def gfx(self, gid):
        if gid not in self._gfx:
            blob = self.read(gid)
            got = None
            if blob is not None:
                try:
                    got = Gfx(gid, M.read_gfxobj(blob, physics=True))
                except M.ModelError:
                    got = None
            self._gfx[gid] = got
        return self._gfx[gid]

    def shape(self, did):
        """The Shape of a 0x01 or 0x02 id, or None when the dat lacks it or it will
        not read."""
        if did in self._shapes:
            return self._shapes[did]
        sh = None
        if did >> 24 == M.GFXOBJ:
            g = self.gfx(did)
            if g is not None:
                sh = Shape()
                sh.did, sh.parts, sh.frames, sh.scales = did, [g], None, None
                sh.spheres, sh.cylspheres, sh.flags = [], [], 0
                sh.step_down = 0.0
                sh.sorting = g.physics_sphere or g.drawing_sphere      # Setup.MakeSimpleSetup, Setup.cs:112-125
        elif did >> 24 == M.SETUP:
            blob = self.read(did)
            s = None
            if blob is not None:
                try:
                    s = M.read_setup(blob)
                except M.ModelError:
                    s = None
            if s is not None:
                sh = Shape()
                sh.did, sh.parts = did, [self.gfx(p) for p in s.parts]
                sh.frames = s.placements.get(RESTING) or s.placements.get(DEFAULT_FRAME)
                sh.scales = s.scales                     # per-part scales, or None
                sh.spheres, sh.cylspheres = list(s.spheres), list(s.cylspheres)
                sh.sorting, sh.flags = s.sorting_sphere, s.flags
                sh.step_down = s.step_down
        if sh is not None:
            sh.has_bsp = any(g is not None and g.solid is not None for g in sh.parts)
        self._shapes[did] = sh
        return sh


# ---- frames -----------------------------------------------------------------
def _to_global(origin, rot, v):
    p = C.rotate(rot, v)
    return (origin[0] + p[0], origin[1] + p[1], origin[2] + p[2])


def _to_local(origin, rot, v):
    return C.rotate((rot[0], -rot[1], -rot[2], -rot[3]),
                    (v[0] - origin[0], v[1] - origin[1], v[2] - origin[2]))


class Obstacle:
    """One thing standing in the world: its name, where, its collision facts and
    the cells its shadow is in. `creature`: a weenie made as a Creature, whose spheres
    a body stepping down passes through (`steps_onto`)."""
    __slots__ = ("name", "key", "group", "static", "ethereal", "has_bsp", "shape",
                 "scale", "cell_id", "origin", "rotation", "parts", "shadows", "creature")

    def __init__(self):
        self.creature = False

    def place_parts(self, grown=False):
        """(Gfx, origin, rotation, the model's z scale) for each part that has a model
        (UpdateParts, PartArray.cs:594-606; GfxObjScale, :348-352, 529-545). `grown`: a
        tree or rock (core/placescenery.py), its parts stood at scale 1 and only then
        their models scaled (SetScaleStatic, PhysicsObj.cs:1386-1391)."""
        sh, s = self.shape, self.scale
        out = []
        if sh is None:
            self.parts = out
            return
        for i, g in enumerate(sh.parts):
            if g is None:
                continue
            if sh.frames is None:
                if len(sh.parts) != 1:
                    continue                         # no frame: ACE leaves such parts where made
                o, r = self.origin, self.rotation
            else:
                if i >= len(sh.frames):
                    continue
                fo, fr = sh.frames[i]
                at = 1.0 if grown else s
                o = _to_global(self.origin, self.rotation, (fo[0] * at, fo[1] * at, fo[2] * at))
                r = datmath.multiply(self.rotation, fr)
            if self.static and not grown:            # CreateSetup alone (PartArray.cs:348-352)
                zs = sh.scales[i][2] if sh.scales and len(sh.scales) == len(sh.parts) else 1.0
            elif sh.scales and len(sh.scales) > i:   # SetScaleInternal (:529-545)
                zs = sh.scales[i][2] * s
            else:
                zs = s
            out.append((g, o, r, zs))
        self.parts = out


def weenie_ethereal(physics_state, bools):
    """Whether a weenie is Ethereal (the module's docstring)."""
    state = DEFAULT_STATE if physics_state is None else physics_state
    return bools[13] if 13 in bools else bool(state & ETHEREAL_BIT)


def weenie_falls(physics_state, bools):
    """Whether a weenie's physics state has Gravity and not Frozen, as
    `CalculatedPhysicsState` works them out (core/placephysics.py's docstring, "After
    it is made"): the bool when written (14 GravityStatus, 38 IsFrozen), else the
    state's bit, else the default state's."""
    state = DEFAULT_STATE if physics_state is None else physics_state
    gravity = (bools[PP.GRAVITY_BOOL] if PP.GRAVITY_BOOL in bools
               else bool(state & PP.GRAVITY_BIT))
    frozen = bools[PP.FROZEN_BOOL] if PP.FROZEN_BOOL in bools else bool(state & PP.FROZEN_BIT)
    return bool(gravity) and not frozen


# ---- the collision of one newcomer with one thing ------------------------------
def collides(o, p):
    """Whether thing `o` blocks the newcomer on path `p` (PhysicsObj.FindObjCollisions
    and _Inner while placing, PhysicsObj.cs:381-475): a thing it reaches blocks
    unless the thing is not Static and it or the newcomer is Ethereal - a Static
    thing always, since nothing Static here is Ethereal. ACE also lets a
    thing both Ethereal and IgnoreCollisions through untested (:385-386), and
    ObjCell skips an Ethereal thing that blocked while placing (ObjCell.cs:182-186):
    both only change the answer for a Static thing that is Ethereal, which this
    check never has - the rooms' objects are Setups or models, never made Ethereal
    (PhysicsObj.cs:757-793), and a weenie is never Static (the module's
    docstring) - so neither is written here."""
    me_ethereal = p.me.ethereal if p.me is not None else False
    soft = o.ethereal or (not o.static and me_ethereal)
    return not soft and _shape_hits(o, p)


def _shape_hits(o, p):
    sh = o.shape
    if sh is None:
        return False
    if o.has_bsp:
        for g, origin, rot, zs in o.parts:
            if g.solid is None:
                continue
            if _model_hits(g, origin, rot, zs, p):
                return True
        return False
    g0 = p.glob[0]
    if sh.cylspheres:
        s = o.scale
        for x, y, z, r, h in sh.cylspheres:
            low = _to_global(o.origin, o.rotation, (x * s, y * s, z * s))
            rr, hh = r * s, h * s
            radsum = rr - EPSILON + g0[3]
            for g in p.glob[:2]:
                dx, dy, dz = g[0] - low[0], g[1] - low[1], g[2] - low[2]
                if dx * dx + dy * dy <= radsum * radsum \
                        and g[3] - EPSILON + hh * 0.5 >= abs(hh * 0.5 - dz):
                    return True
        return False
    s = o.scale
    for x, y, z, r in sh.spheres:
        c = _to_global(o.origin, o.rotation, (x * s, y * s, z * s))
        radsum = g0[3] + r * s - EPSILON
        for g in p.glob[:2]:
            dx, dy, dz = g[0] - c[0], g[1] - c[1], g[2] - c[2]
            if dx * dx + dy * dy + dz * dz <= radsum * radsum:
                return True
    return False


def _reached(g, origin, rot, zs, p):
    """GfxObj.FindObjCollisions' test (GfxObj.cs:77-83): the newcomer's spheres taken
    into the part's frame and divided by its model's scale (PhysicsPart.cs:56), or
    None when none of them reaches the root sphere of its physics tree."""
    if g.physics_sphere is None:
        raise PP.AceWouldFail("a model's physics tree has no root sphere")
    inv = 1.0 / zs
    local = []
    for s in p.glob:
        c = _to_local(origin, rot, s)
        local.append((c[0] * inv, c[1] * inv, c[2] * inv, s[3] * inv))
    ps = g.physics_sphere
    for ls in local:
        dx, dy, dz = ps[0] - ls[0], ps[1] - ls[1], ps[2] - ls[2]
        radsum = ps[3] + ls[3]
        if dx * dx + dy * dy + dz * dz - radsum * radsum < EPSILON:
            return local
    return None


def _model_hits(g, origin, rot, zs, p):
    """PhysicsPart and GfxObj.FindObjCollisions while placing."""
    local = _reached(g, origin, rot, zs, p)
    return local is not None and any(PP.solid(g.solid, g.solid.tree, s[:3], s[3], True)
                                     for s in local[:2])


# ---- a body stepping down onto a thing (the drop, core/placephysics.py) ----------------
class _Frame:
    """A part's frame, as core/placephysics.py's walkers take a room's."""
    __slots__ = ("origin", "rotation")

    def __init__(self, origin, rotation):
        self.origin, self.rotation = origin, rotation


def steps_onto(o, p):
    """PhysicsObj.FindObjCollisions while the newcomer on path `p` steps down
    (PhysicsObj.cs:381-454): OK when it does not touch thing `o` or passes it,
    Adjusted when it is lifted onto it (its contact plane's z in `p.contact`),
    Collided when the lift would take back more than its step allows. An Ethereal
    thing, or any thing not Static when the newcomer is Ethereal, is passed while
    stepping down (:391-394). By shape as ACE chooses (:411-449): each part of a
    physics tree's model; else its cylinders; else its spheres, which a creature's let
    through (Sphere.cs:317-320, `isCreature` :409)."""
    me_ethereal = p.me.ethereal if p.me is not None else False
    if o.ethereal or (not o.static and me_ethereal):
        return PP.OK
    sh = o.shape
    if sh is None:
        return PP.OK
    if o.has_bsp:
        for g, origin, rot, zs in o.parts:
            if g.solid is None:
                continue
            if _reached(g, origin, rot, zs, p) is not None:     # BSPTree.cs:158-159
                state = PP._step_sphere_down(p, _Frame(origin, rot), g.solid, zs)
                if state != PP.OK:
                    return state
        return PP.OK
    s = o.scale
    if sh.cylspheres:
        for x, y, z, r, h in sh.cylspheres:
            state = _cyl_steps(_to_global(o.origin, o.rotation, (x * s, y * s, z * s)),
                               r * s, h * s, p)
            if state != PP.OK:
                return state
        return PP.OK
    if o.creature and not p.falling:     # falling, a creature is landed on (Sphere.cs:338-368)
        return PP.OK
    for x, y, z, r in sh.spheres:
        state = _sphere_steps(_to_global(o.origin, o.rotation, (x * s, y * s, z * s)), r * s, p)
        if state != PP.OK:
            return state
    return PP.OK


def _sphere_steps(c, r, p):
    """Sphere.StepSphereDown (Sphere.cs:617-664) of a thing's sphere at `c`, radius
    `r`: touched - the first sphere within the radii less EPSILON, or the second
    within the same (:302, :622-630) - the body is lifted straight up until the first
    sphere rests on it, the two centres the radii apart (:636-648, :660-661); Collided
    when no step is left or the lift is past what is left of it (:632-634, :639-641);
    passed when the rest plane faces up no more than LandingZ, the WalkableAllowance
    the drop sets (:650-651, Transition.cs:455). The first sphere wider off than the
    radii when only the second touches: `PP.NoNumber` (:637)."""
    g0 = p.glob[0]
    dx, dy, dz = g0[0] - c[0], g0[1] - c[1], g0[2] - c[2]
    radsum = g0[3] + r - EPSILON
    if dx * dx + dy * dy + dz * dz > radsum * radsum:
        if len(p.glob) < 2:
            return PP.OK
        g1 = p.glob[1]
        ex, ey, ez = g1[0] - c[0], g1[1] - c[1], g1[2] - c[2]
        if ex * ex + ey * ey + ez * ez > radsum * radsum:
            return PP.OK
    step = p.step_amt * p.walk_interp
    if abs(step) < EPSILON:
        return PP.COLLIDED
    radsum += EPSILON
    flat = radsum * radsum - (dx * dx + dy * dy)
    if flat < 0.0:
        raise PP.NoNumber()
    scaled = (math.sqrt(flat) - dz) / step
    timecheck = (1.0 - scaled) * p.walk_interp
    if timecheck >= p.walk_interp or timecheck < -0.1:
        return PP.COLLIDED
    interp = step * scaled
    up = (dz + interp) / radsum
    if up <= PP.LANDING_Z:
        return PP.OK
    p.contact, p.walk_interp = up, timecheck
    p.add_offset((0.0, 0.0, interp))
    return PP.ADJUSTED


def _cyl_steps(low, r, h, p):
    """CylSphere.StepSphereDown (CylSphere.cs:389-424) of a cylinder standing at
    `low`, radius `r`, `h` high: touched as placing tests it (:205-215, :239), the body
    is lifted until the first sphere rests on its flat top (contact plane facing
    straight up), unless that lifts more than the step left allows."""
    g0 = p.glob[0]
    radsum = r - EPSILON + g0[3]
    for g in p.glob[:2]:
        ex, ey, ez = g[0] - low[0], g[1] - low[1], g[2] - low[2]
        if ex * ex + ey * ey <= radsum * radsum and g[3] - EPSILON + h * 0.5 >= abs(h * 0.5 - ez):
            break
    else:
        return PP.OK
    step = p.step_amt * p.walk_interp
    if abs(step) < EPSILON:
        return PP.COLLIDED
    deltaz = h + g0[3] - (g0[2] - low[2])
    interp = (1.0 - deltaz / step) * p.walk_interp
    if interp >= p.walk_interp or interp < -0.1:
        return PP.COLLIDED
    p.contact, p.walk_interp = 1.0, interp
    p.add_offset((0.0, 0.0, deltaz))
    return PP.ADJUSTED


# ---- shadows ----------------------------------------------------------------
def cell_list(plan, cell_id, spheres, load_cells):
    """ObjCell.find_cell_list (ObjCell.cs:335-414) with no current cell asked for:
    the cell and every one the spheres reach through portals; with `load_cells`
    off (a static object) those its first cell does not list as visible are let go."""
    p = PP._Path(plan, (1.0, 0.0, 0.0, 0.0), [])
    p.glob = [list(s) for s in spheres]
    visible = plan.cells.get(cell_id)
    p.add_cell(cell_id, visible)
    if visible is not None and spheres:
        i = 0
        while i < len(p.order):
            cell = p.array[p.order[i]]
            if cell is not None:
                try:
                    PP._transit(p, cell)
                except PP.Outdoors:
                    pass                                 # outdoors is not followed
            i += 1
    if not load_cells and visible is not None:
        keep = set(v for v in visible.visible if plan.cells.get(v) is not None)
        p.order = [cid for cid in p.order if p.array[cid] is None or cid == visible.cell_id
                   or cid in keep]
    return [cid for cid in p.order if p.array.get(cid) is not None]


def _box_to(box, from_o, from_r, to_cell):
    """BBox.LocalToLocal (BBox.cs:116-127), as ACE writes it: the two corners taken
    across, then grown by six of the other corners."""
    lo, hi = box
    f = (lambda v: _to_local(to_cell.origin, to_cell.rotation, _to_global(from_o, from_r, v)))
    mn, mx = list(f(lo)), list(f(hi))
    for v in ((hi[0], hi[1], lo[2]), (hi[0], lo[1], hi[2]), (lo[0], hi[1], hi[2]),
              (lo[0], hi[1], lo[2]), (hi[0], lo[1], lo[2]), (lo[0], lo[1], hi[2])):
        w = f(v)
        for i in range(3):
            if w[i] < mn[i]:
                mn[i] = w[i]
            if w[i] > mx[i]:
                mx[i] = w[i]
    return tuple(mn), tuple(mx)


def _corners(box):
    (x0, y0, z0), (x1, y1, z1) = box
    return [(x0, y0, z0), (x0, y0, z1), (x0, y1, z0), (x0, y1, z1),
            (x1, y0, z0), (x1, y0, z1), (x1, y1, z0), (x1, y1, z1)]


def _side(n, d, v, bias=0.0):
    dist = n[0] * v[0] + n[1] * v[1] + n[2] * v[2] + d + bias
    if dist <= EPSILON:
        return 1 if dist < -EPSILON else 2
    return 0


def intersect_box(n, d, box):
    """PlaneExtensions.intersect_box (PlaneExtensions.cs:49-72)."""
    lo = box[0]
    dist = n[0] * lo[0] + n[1] * lo[1] + n[2] * lo[2] + d
    if dist <= EPSILON:
        if dist >= -EPSILON:
            return CROSSING
        result = NEGATIVE
    else:
        result = POSITIVE
    for c in _corners(box):
        if result != _side(n, d, c, EPSILON):
            return CROSSING
    return result


def box_in_cell(tree, box):
    """BSPNode.box_intersects_cell_bsp (BSPNode.cs:118-139) on a cell tree; a leaf
    has a zero plane."""
    corners = _corners(box)
    lo = box[0]
    node = tree
    while node is not None:
        if node[0] != "LEAF":
            n, d = node[1][:3], node[1][3]
            dist = n[0] * lo[0] + n[1] * lo[1] + n[2] * lo[2] + d
            if dist < -EPSILON and all(_side(n, d, c) == 1 for c in corners):
                return False
            node = node[2]
        else:
            node = None
    return True


def bbox_cell_list(plan, o):
    """PhysicsObj.find_bbox_cell_list (PhysicsObj.cs:2478-2494) with EnvCell's
    find_transit_cells for parts (EnvCell.cs:245-309)."""
    first = plan.cells.get(o.cell_id)
    if first is None:
        return []
    p = PP._Path(plan, (1.0, 0.0, 0.0, 0.0), [])
    p.add_cell(first.cell_id, first)
    i = 0
    while i < len(p.order):
        cell = p.array[p.order[i]]
        if cell is not None:
            _transit_parts(plan, p, cell, o.parts)
        i += 1
    return [cid for cid in p.order if p.array.get(cid) is not None]


def _transit_parts(plan, p, cell, parts):
    for flags, poly, other, _other_portal in cell.portals:
        n, d = PP.solid_of(cell).portal_plane(poly)
        portal_side = (flags & 2) == 0                    # CellPortal.PortalSide
        for g, origin, rot, _zs in parts:
            sphere = g.physics_sphere or g.drawing_sphere
            if sphere is None:
                continue
            centre = _to_local(cell.origin, cell.rotation, _to_global(origin, rot, sphere[:3]))
            rad = sphere[3] + EPSILON
            dist = n[0] * centre[0] + n[1] * centre[1] + n[2] * centre[2] + d
            if (portal_side and dist < -rad) or (not portal_side and dist > rad):
                continue
            box = _box_to(g.box, origin, rot, cell)
            side = intersect_box(n, d, box)
            if (side == POSITIVE and not portal_side) or (side == NEGATIVE and portal_side):
                continue
            if other == PP.OUTSIDE_PORTAL:
                break                                     # outdoors is not followed
            oc = PP._visible(plan, cell, other)
            if oc is None:
                p.add_cell(other, None)
                break
            if box_in_cell(oc.bsp, _box_to(g.box, origin, rot, oc)):
                p.add_cell(oc.cell_id, oc)
                break


# ---- the world --------------------------------------------------------------
class World:
    """What stands on a landblock as things are made: each cell's shadow list, in
    the order things were added (`collide` walks it newest first)."""

    def __init__(self, plan):
        self.plan = plan
        self.shadows = {}
        self.added = 0                   # how many things were added: a Scatter row's odds
                                         # hold while it is unchanged

    def add(self, o):
        self.added += 1
        for cid in o.shadows:
            self.shadows.setdefault(cid, []).append(o)

    def _seen(self, p, cell):
        """The things in this cell the newcomer is tested against, newest first: not
        itself, and of a generator's things only its own generator's."""
        me = p.me
        falling = getattr(p, "falling", False)
        for o in reversed(self.shadows.get(cell.cell_id, ())):
            if falling:                  # after every thing is made: all of them, but itself
                if (me is not None and o.key == me.key) or id(o) in p.skip:
                    continue
            elif me is not None and (o.key == me.key or (o.group is not None
                                                          and o.group != me.group)):
                continue
            yield o

    def collide(self, p, cell):
        """The first thing in this cell that blocks the newcomer, or None."""
        for o in self._seen(p, cell):
            if collides(o, p):
                return o
        return None

    def step_down(self, p, cell):
        """The newcomer stepping down among the things in this cell (`steps_onto`):
        the first that does not pass it ends the cell's test, as ObjCell's loop ends
        (ObjCell.cs:177-187); one it lands on is kept as `p.rest`."""
        falling = getattr(p, "falling", False)
        for o in self._seen(p, cell):
            try:
                state = steps_onto(o, p)
            except PP.NoNumber:
                if not falling:
                    raise
                state = PP.COLLIDED
            if state != PP.OK:
                if state == PP.ADJUSTED:
                    p.rest = o
                elif falling:            # met on its side: passed, the fall goes on (PP.fall)
                    p.glance = o
                return state
        return PP.OK


def _land_boxes(o):
    """[(a part's origin, its model's box in landblock coordinates)] - the eight
    corners of each part's box taken across (BBox.LocalToGlobal, BBox.cs:103-114)."""
    out = []
    for g, origin, rot, _zs in o.parts:
        pts = [_to_global(origin, rot, c) for c in _corners(g.box)]
        out.append((origin, (tuple(min(p[i] for p in pts) for i in range(3)),
                             tuple(max(p[i] for p in pts) for i in range(3)))))
    return out


def _land_shadows(plan, o, path):
    """Which of the landblock's land cells list a thing on open land: with a physics
    BSP its parts' boxes (`calc_cross_cells`, PhysicsObj.cs:2086-2105, and its static
    twin, :2107-2118); without, the cells its placement's cell list held
    (SetPositionInternal, :1258-1272), or - placed unchecked, a Storage or Corpse -
    its cylinder spheres' or sorting sphere's (:2094-2101)."""
    land = plan.land
    if o.has_bsp:
        return placeland.box_cells(land, _land_boxes(o))
    if path is not None and path.order:
        return [cid for cid in path.order]
    sh = o.shape
    if sh.cylspheres:
        spheres = [_to_global(o.origin, o.rotation, (x, y, z)) + (r,)
                   for x, y, z, r, _h in sh.cylspheres[:CYL_LIMIT]]
    else:
        srt = sh.sorting or PP.DUMMY
        spheres = [_to_global(o.origin, o.rotation, srt[:3]) + (srt[3],)]
    return placeland.sphere_cells(land, spheres)


def land_statics(plan, shapes):
    """The landblock's own fixed objects (its LandblockInfo's list) as Obstacles on
    open land: made Static at their frame as the dat has it (`init_static_objs`,
    Physics/Common/Landblock.cs:479-504; `adjust_scene_obj_height` runs only when the
    list was already filled, :482-487), each in the land cell under its origin and
    listed by the land cells of this landblock its shape reaches
    (`calc_cross_cells_static`: its cylinder spheres when it has them and no physics
    BSP, else its parts' boxes, LandCell.cs:197-200 keeping this landblock's). Read
    only when the terrain file's HasObjects is set (Landblock.cs:43-56); one whose
    origin is off the landblock is dropped, as ACE drops it (:493-499)."""
    land = getattr(plan, "land", None)
    if land is None or not land.has_objects:
        return []
    out = []
    for k, (sid, origin, rotation) in enumerate(getattr(plan, "objects", ()) or ()):
        sh = shapes.shape(sid)
        home = land.cell_at(*placeland.outside(origin[0], origin[1]))
        if sh is None or home is None:
            continue
        o = Obstacle()
        o.name, o.key, o.group = placeland.FIXED_LAND, ("landstatic", k), None
        o.static, o.ethereal, o.shape, o.scale = True, False, sh, 1.0
        o.has_bsp = sh.has_bsp
        o.cell_id = home.cell_id
        o.origin, o.rotation = tuple(origin), tuple(rotation)
        o.place_parts()
        if sh.cylspheres and not o.has_bsp:
            spheres = [_to_global(o.origin, o.rotation, (x, y, z)) + (r,)
                       for x, y, z, r, _h in sh.cylspheres[:CYL_LIMIT]]
            o.shadows = placeland.sphere_cells(land, spheres)
        else:
            o.shadows = placeland.box_cells(land, _land_boxes(o))
        out.append(o)
    return out


def scenery_statics(plan):
    """The landblock's trees and rocks (core/placescenery.py, `grow`: `plan.land.
    scenery`) as Obstacles, in the order the server makes them: Static at their frame,
    each listed by the land cells its shadow - worked out at scale 1 - reaches, as the
    landblock's own objects are (`land_statics`), then scaled: their spheres and
    cylinders taken at their scale, each part's model scaled where scale 1 stood it.
    One with no parts is in nothing's way, and not listed."""
    land = getattr(plan, "land", None)
    out = []
    for k, t in enumerate(getattr(land, "scenery", ()) or ()):
        sh = t.shape
        if sh is None:
            continue
        o = Obstacle()
        o.name, o.key, o.group = placeland.SCENERY, ("scenery", k), None
        o.static, o.ethereal, o.shape, o.scale = True, False, sh, t.scale
        o.has_bsp = sh.has_bsp
        o.cell_id, o.origin, o.rotation = t.cell_id, tuple(t.origin), tuple(t.rotation)
        o.place_parts(grown=True)
        if sh.cylspheres and not o.has_bsp:
            spheres = [_to_global(o.origin, o.rotation, (x, y, z)) + (r,)
                       for x, y, z, r, _h in sh.cylspheres[:CYL_LIMIT]]
            o.shadows = placeland.sphere_cells(land, spheres)
        else:
            o.shadows = placeland.box_cells(land, _land_boxes(o))
        out.append(o)
    return out


def statics(plan, shapes):
    """Every room's fixed objects as Obstacles, cells in id order, each with its
    shadow (EnvCell.init_static_objects); then the landblock's own on open land
    (`land_statics`), and its trees and rocks after them (`scenery_statics`)."""
    out = []
    for cid in sorted(plan.cells):
        c = plan.cells[cid]
        for k, (sid, origin, rotation) in enumerate(getattr(c, "statics", ()) or ()):
            sh = shapes.shape(sid)
            if sh is None:
                continue
            o = Obstacle()
            o.name, o.key, o.group = FIXED, ("static", cid, k), None
            o.static, o.ethereal, o.shape, o.scale = True, False, sh, 1.0
            o.has_bsp = sh.has_bsp
            o.cell_id, o.origin, o.rotation = cid, tuple(origin), tuple(rotation)
            o.place_parts()
            if sh.cylspheres and not o.has_bsp:
                spheres = [_to_global(o.origin, o.rotation, (x, y, z)) + (r,)
                           for x, y, z, r, _h in sh.cylspheres[:CYL_LIMIT]]
                o.shadows = cell_list(plan, cid, spheres, False)
            else:
                o.shadows = bbox_cell_list(plan, o)
            out.append(o)
    return out + land_statics(plan, shapes) + scenery_statics(plan)


class Job:
    """One thing to make: `key` names it across runs; `group` None for a landblock
    instance, else its generator (it sees the instances and its generator's earlier
    things only). `follow`, for a row placed from its generator: (the generator's
    job key, at the generator itself, the row's offset, its rotation,
    use_generator_rotation_offset, GeneratorType Relative); the pose given is then
    where it stands from the generator as written, used while the generator has no
    answer of its own. `slope`: made by a generator's Specific profile, which the
    server refuses on ground too steep (core/placeland.py, `steep`). `scatter`, for a
    Scatter row: (the generator's GeneratorRadius, the row's offset or None) - the
    pose is then the generator's, and the answer the row's odds
    (core/placescatter.py), the thing put nowhere."""
    __slots__ = ("key", "cell", "origin", "rotation", "wcid", "name", "setup", "scale",
                 "wtype", "state", "bools", "group", "follow", "maker", "chance", "slope",
                 "scatter", "_sig")

    def __init__(self, key, cell, origin, rotation, wcid, name, setup, scale, wtype, state,
                 bools, group=None, follow=None, maker=None, chance=False, slope=False,
                 scatter=None):
        self.key, self.cell, self.origin, self.rotation = key, cell, tuple(origin), tuple(rotation)
        self.wcid, self.name, self.setup, self.scale = wcid, name, setup, scale
        self.wtype, self.state, self.bools, self.group = wtype, state, dict(bools or {}), group
        self.follow = follow
        # a generator's row: the generator's job key, whatever the row's place - a row
        # in a cell of its own is not made either when its generator is not (no
        # generator in the world ever ticks: Landblock.cs:867-891, 632-647); and
        # whether its generator picks it by chance (said "if made")
        self.maker, self.chance, self.slope = maker, chance, slope
        self.scatter = scatter
        self._sig = None

    def sig(self):
        """What the check of it depends on; worked out once (a job is not changed once
        made: `placed_from` makes another)."""
        if self._sig is None:
            self._sig = (self.cell, self.origin, self.rotation, self.wcid, self.setup,
                         self.scale, self.wtype, self.state, tuple(sorted(self.bools.items())),
                         self.group, self.follow, self.maker, self.chance, self.slope,
                         self.scatter)
        return self._sig

    def placed_from(self, spot):
        """This job stood where its generator, left at `spot` (cell, origin,
        rotation), puts it."""
        _gen, at, off, rot, turned, turns = self.follow
        cell, origin, rotation = spot if at else P.offset_from(spot, off, rot, turned, turns)
        return Job(self.key, cell, origin, rotation, self.wcid, self.name, self.setup,
                   self.scale, self.wtype, self.state, self.bools, self.group, self.follow,
                   self.maker, self.chance, self.slope, self.scatter)


def _as_tried(job, verdicts, gens):
    """The job as the server tries it, or None when it never does: a row placed from
    its generator follows that generator's verdict (the module's docstring)."""
    if job.follow is None:
        mv = verdicts.get(job.maker) if job.maker is not None else None
        return None if mv is not None and mv.kind in (PP.NOT_MADE, PP.NOT_PLACED) else job
    gv, gen = verdicts.get(job.follow[0]), gens.get(job.follow[0])
    if gv is None or gen is None or gv.kind == PP.NOT_CHECKED:
        return job
    if gv.kind in (PP.NOT_MADE, PP.NOT_PLACED):
        return None
    return job.placed_from((gv.cell, tuple(gv.origin), gen.rotation))


class _Done:
    __slots__ = ("sig", "verdict", "obstacle", "touched", "falls", "body", "fall_cells")

    def __init__(self):
        self.falls, self.body = False, None      # it may fall or slide once made; its spheres
        self.fall_cells = None                   # the cells its fall was read through (`warn`)


class Result:
    """{key: Verdict}, how many were worked out this time (the rest kept from the
    last run), and what the next run starts from."""

    def __init__(self, plan, statics_):
        self.plan, self.statics, self.done, self.verdicts, self.checked = plan, statics_, {}, {}, 0
        self.poses = {}          # key -> (cell, origin, rotation) it was tried at
        self.warned = False      # every warning was read (`warn`): the run was not stopped


def check_all(plan, jobs, shapes, previous=None, should_stop=None):
    """Make every job in order on one landblock as the server would, each against
    the rooms' fixed objects and what was made before it. With `previous` (the last
    Result for the same plan) only a job that changed, or one whose cells a changed
    thing's shadow was or is now in, is worked out again."""
    prev = previous if previous is not None and previous.plan is plan else None
    fixed = prev.statics if prev is not None else statics(plan, shapes)
    out = Result(plan, fixed)
    world = World(plan)
    for o in fixed:
        world.add(o)
    keys = {j.key for j in jobs}
    dirty = {}                                       # scope -> cells where something changed
    if prev is not None:
        for key, d in prev.done.items():
            if key not in keys and d.obstacle is not None:
                dirty.setdefault(d.obstacle.group, set()).update(d.obstacle.shadows)
    gens = {}                                        # key -> the job as given, so far
    odds_now = {}                                    # a Scatter row's odds, for its copies
    for given in jobs:
        if should_stop is not None and should_stop():
            break
        gens[given.key] = given
        job = _as_tried(given, out.verdicts, gens)
        old = prev.done.get(given.key) if prev is not None else None
        seen = dirty.get(None, set()) | (dirty.get(given.group, set()) if given.group is not None else set())
        if job is None:                              # its generator is not made
            job, done = given, _not_made(given)
            done.verdict.if_made = given.chance
        elif old is not None and old.sig == job.sig() and not (old.touched & seen):
            done = old
        elif job.scatter is not None and (job.sig(), world.added) in odds_now:
            done = odds_now[(job.sig(), world.added)]       # another copy of the same row
        else:
            try:
                done = _make(plan, world, shapes, job, should_stop)
            except placescatter.Stopped:
                break
            out.checked += 1
            if job.scatter is not None:
                odds_now[(job.sig(), world.added)] = done
        before = old.obstacle if old is not None else None
        after = done.obstacle
        if done is not old and ((before is None) != (after is None) or (
                before is not None and (before.origin != after.origin or before.cell_id
                                        != after.cell_id or before.shadows != after.shadows))):
            cells = set(before.shadows if before is not None else ()) | set(
                after.shadows if after is not None else ())
            dirty.setdefault(job.group, set()).update(cells)
        if done.obstacle is not None:
            world.add(done.obstacle)
        out.done[job.key] = done
        out.verdicts[job.key] = done.verdict
        out.poses[job.key] = (job.cell, job.origin, job.rotation)
    else:
        # once every thing is made: a fall or a slide - read again for a thing worked out
        # anew, or one whose fall went through a cell where something changed
        changed = set().union(*dirty.values()) if dirty else set()
        for key, done in out.done.items():
            if should_stop is not None and should_stop():
                break
            old = prev.done.get(key) if prev is not None else None
            if (done is old and done.fall_cells is not None and prev.warned
                    and not (done.fall_cells & changed)):
                continue
            warn(plan, world, done)
        out.warned = True
    return out


def warn(plan, world, done):
    """Set `done.verdict.warning`: whether a thing made then falls, lands on a creature
    or slides (core/placephysics.py's docstring, "After it is made"), against `world`,
    every thing made on the landblock - the fall comes once the landblock is loaded.
    Only for a thing whose physics state has Gravity and not Frozen, whose Setup has
    spheres, and that is not a Storage or a Corpse (`_make`, `done.falls`)."""
    v, me = done.verdict, done.obstacle
    v.warning, v.warning_kind = None, ""
    done.fall_cells = None
    if not done.falls or me is None or v.kind not in (PP.MADE, PP.MOVED, PP.PASSED):
        return
    low = v.cell & 0xFFFF
    outdoors = low < E_INDOOR or placeland.covers(plan, v.cell)
    if v.contact is not None:                    # it landed as it was made
        if v.contact < PP.FLOOR_Z:
            v.warning = PP.slide_said(v.contact, outdoors and low < E_INDOOR)
            v.warning_kind = PP.SLIDES
        return
    if outdoors:
        land = plan.land
        cell = (land.cell_at(*placeland.outside(v.origin[0], v.origin[1])) if low < E_INDOOR
                else plan.cells.get(v.cell))
        if cell is None:
            return
        p = placeland._Path(plan, land, me.rotation, done.body, world, me)
        p.set_check(cell, v.origin)
        got = PP.fall(p, placeland._transitional_insert, placeland.STOPS)
        ground = not got.why and got.rest is None and placeland.on_ground(p)
        done.fall_cells = set(p.touched)
    else:
        cell = plan.cells.get(v.cell)
        if cell is None:
            return
        p = PP._Path(plan, me.rotation, done.body, world, me)
        p.set_check(cell, v.cell, v.origin)
        got = PP.fall(p, PP._transitional_insert)
        ground = False
        done.fall_cells = set(p.touched)
    v.warning, v.warning_kind = PP.fall_said(got, ground, v.origin[2])


# ---- what a generator makes as its landblock loads (the module's docstring) ----------
PLACEHOLDER = 3666                       # GeneratorProfile.IsPlaceholder
ALWAYS = -1                              # a row's probability: made every time
# WeenieTypes whose class is a Container and not a Creature (WorldObjectFactory.cs:
# 53, 85-86, 113-118; Chest, Corpse, Hook, SlumLord and Storage derive from Container):
# such a generator makes its rows in StartGenerator, before its first regeneration
CONTAINERS = frozenset((14, 20, 21, 55, 56, 57))   # Corpse, Chest, Container, SlumLord, Hook, Storage
COUNTS, CHANCE, NOTHING, UNKNOWN = "counts", "chance", "nothing", "unknown"
SPIN_LIMIT = 1000                         # Generator_Generate gives up past 1,000 passes


class Start:
    """What one generator makes as its landblock loads (`first_spawn`): `kind` COUNTS
    (`copies[i]`, how many things row i makes, known ahead), CHANCE (its rows are
    picked by chance: each checked once, "if made"), NOTHING or UNKNOWN (`why` and
    `detail`, said of every row)."""
    __slots__ = ("kind", "copies", "why", "detail")

    def __init__(self, kind, copies=None, why="", detail=""):
        self.kind, self.copies, self.why, self.detail = kind, copies, why, detail

    def verdict(self, i):
        """The Verdict of row i when nothing about it is left to the placement check:
        a row its generator never makes as the landblock loads, or one not checked;
        else None."""
        if self.kind == NOTHING:
            return PP.Verdict(PP.NOT_MADE, why=self.why, detail=self.detail)
        if self.kind == UNKNOWN:
            return PP.Verdict(PP.NOT_CHECKED, why=self.why, detail=self.detail)
        if self.kind == COUNTS and self.copies[i] == 0:
            return PP.Verdict(PP.NOT_MADE, why="its generator has made all it makes at first "
                              "before this row", detail=self.detail)
        return None


def _row_numbers(row):
    """(probability, init_Create, max_Create, a placeholder, Treasure) of a generator
    row, as ACE reads them (NULL as 0)."""
    def num(c, default=0):
        v = row.value(c, default)
        return v if isinstance(v, (int, float)) else default
    where = num("where_Create")
    return (num("probability"), int(num("init_Create")), int(num("max_Create")),
            num("weenie_Class_Id") == PLACEHOLDER, bool(int(where) & P.TREASURE))


def first_spawn(gen, rows, links=0):
    """What generator `gen` (placement.Facts, or None when not found) makes of its
    generator rows (`rows`, in order, every kind) as its landblock loads, with `links`
    link children: a Start. Read in ACE as the module's docstring says."""
    if gen is None:
        return Start(UNKNOWN, why="its generator's weenie was not found", detail=(
            "Its generator's weenie is in none of the folders read, so what it makes as it "
            "starts is not known."))
    if gen.weenie_type in CONTAINERS:
        return Start(UNKNOWN, why="its generator is a container", detail=(
            "A container that is not a creature makes its rows as soon as it enters the "
            "world, and again at its first regeneration (WorldObject_Generators.cs:489-491): "
            "not modelled."))
    if gen.generator_event:
        return Start(UNKNOWN, why=f"its generator follows the event {gen.generator_event}",
                     detail="Whether its event is on when the landblock loads is not known.")
    if not gen.regeneration:
        return Start(NOTHING, why="its generator makes nothing as the landblock loads",
                     detail=("Its RegenerationInterval is 0: it makes things only when told to, "
                             "by an emote or another generator (WorldObject_Tick.cs:77-78, "
                             "WorldObject_Generators.cs:489-491)."))
    rows = [_row_numbers(r) for r in rows]
    if not rows:
        return Start(COUNTS, [])
    first = rows[0]
    profiles = rows + [(first[0], first[1], first[2], False, False)] * links
    init, most = gen.init_generated, gen.max_generated
    if (most <= 0 or most < init) and init > 0:                  # InitializeGenerator
        most = init
    for prob, i, m, _ph, _tr in profiles[len(rows):]:            # AddGeneratorLinks
        if prob == ALWAYS:
            init, most = init + i, most + m
    # Treasure: at most one (SelectAProfile sets its init and max to 1)
    profiles = [(p, 1, 1, ph, tr) if tr else (p, i, m, ph, tr) for p, i, m, ph, tr in profiles]
    if any(p != ALWAYS for p, _i, _m, ph, _tr in profiles if not ph):
        return Start(CHANCE)
    made = [0] * len(profiles)
    powering = init > 0                          # StartGenerator; off with InitCreate 0
    real = [k for k, pr in enumerate(profiles) if not pr[3]]

    def maxed(k):
        return profiles[k][2] != -1 and made[k] >= profiles[k][2]

    def stop():                                  # GenStopSelectProfileConditions
        total = sum(made)
        if total >= most or (powering and total >= init):
            return True
        return not real or all(maxed(k) for k in real)

    def one_pass():                              # SelectAProfile, every row always made
        if stop():
            return
        for k in real:
            if maxed(k):
                continue
            _p, i, m, _ph, _tr = profiles[k]
            n = 1 if i == -1 or m == -1 else i
            n = min(n, most - sum(made))
            if m != -1:
                n = min(n, m - made[k])
            made[k] += max(n, 0)
            if stop():
                return

    if powering:
        for _spin in range(SPIN_LIMIT):
            if stop():
                break
            one_pass()
    else:
        one_pass()
    return Start(COUNTS, made[:len(rows)], detail=(
        f"Its generator makes {counted(sum(made), 'thing')} as it starts (InitGeneratedObjects "
        f"{gen.init_generated}, MaxGeneratedObjects {gen.max_generated}), its rows taken in "
        f"order."))


def row_said(v):
    """What a generator's row's verdict says on its generator's list: the Checks line,
    or, where that says nothing, that the server makes it - where it stands, or, when
    it moves it, with no word of the move - and then its warning, if it
    falls or slides once made."""
    said = v.check()
    if said and not v.warning:           # a warning is set only for a thing made (`warn`)
        return said
    line = "The server makes it." if v.server_moves() else "The server makes it where it stands."
    tip = line
    if v.warning:
        line, tip = f"{line} {v.warning}", f"{line} {v.warning.tip}"
    return PP.E.Said(PP.IF_MADE + line if v.if_made else line,
                     PP.IF_MADE + tip + PP.IF_MADE_TIP if v.if_made else tip)


def _not_made(job):
    """A row whose generator the server does not make: it never makes the row."""
    done = _Done()
    done.sig, done.obstacle, done.touched = None, None, set()
    done.verdict = PP.Verdict(PP.NOT_MADE, why=WHY_NO_GENERATOR, detail=(
        "The server never makes this generator, so it never makes its rows."))
    return done


def _make(plan, world, shapes, job, should_stop=None):
    done = _Done()
    done.sig, done.obstacle, done.touched = job.sig(), None, set()
    sh = shapes.shape(job.setup) if job.setup else None
    me = Obstacle()
    me.name, me.key, me.group = job.name, job.key, job.group
    me.static, me.ethereal, me.shape = False, weenie_ethereal(job.state, job.bools), sh
    me.creature = job.wtype in CREATURES
    me.has_bsp = bool(sh is not None and sh.flags & SETUP_HAS_BSP)
    me.scale = 1.0 if job.scale is None else job.scale
    if job.scatter is not None:                  # its odds: put nowhere (core/placescatter.py)
        radius, offset = job.scatter
        v = placescatter.odds(plan, (job.cell, job.origin, job.rotation), offset, radius,
                              sh.spheres if sh is not None else None, job.scale, job.wtype,
                              job.wcid, world=world, me=me,
                              step=sh.step_down * me.scale if sh is not None else 0.0,
                              should_stop=should_stop)
        v.generated = job.group is not None
        v.if_made = job.chance
        done.verdict = v
        done.touched = set(getattr(v, "touched", ()))
        return done
    v = PP.place(plan, job.cell, job.origin, job.rotation,
                 sh.spheres if sh is not None else None, job.scale, job.wtype, job.wcid,
                 world=world, me=me,
                 step=sh.step_down * me.scale if sh is not None else 0.0,    # ObjectInfo.cs:47
                 slope=job.slope)
    v.generated = job.group is not None
    v.if_made = job.chance
    # it may fall or slide once made: Gravity and not Frozen, a Setup with spheres (only
    # such a thing is moved, PhysicsObj.cs:1666, 1709-1716), not put in its cell unchecked
    done.falls = (sh is not None and bool(sh.spheres) and job.wtype not in (PP.CORPSE, PP.STORAGE)
                  and weenie_falls(job.state, job.bools))
    if done.falls:
        done.body = PP.spheres_for(sh.spheres, job.scale)
    if v.blocked_by is not None and not v.blocked_by.static:
        v.assumed = True
    p = v.path
    v.path = None
    done.verdict = v
    if p is not None:
        done.touched = set(p.touched)
    if v.kind in (PP.MADE, PP.MOVED, PP.PASSED) and sh is not None:
        me.cell_id, me.origin, me.rotation = v.cell, tuple(v.origin), tuple(job.rotation)
        me.place_parts()
        if (v.cell & 0xFFFF) < E_INDOOR:                 # on open land (core/placeland.py)
            me.shadows = _land_shadows(plan, me, p)
        elif me.has_bsp:
            me.shadows = bbox_cell_list(plan, me)
        elif p is not None:
            me.shadows = [cid for cid in p.order if p.array.get(cid) is not None]
        else:                                        # a Storage or Corpse: ForceIntoCell
            if sh.cylspheres:
                spheres = [_to_global(me.origin, me.rotation, (x, y, z)) + (r,)
                           for x, y, z, r, _h in sh.cylspheres[:CYL_LIMIT]]
            else:
                srt = sh.sorting or PP.DUMMY
                spheres = [_to_global(me.origin, me.rotation, srt[:3]) + (srt[3],)]
            me.shadows = cell_list(plan, me.cell_id, spheres, True)
        done.obstacle = me
    return done


def start_checker(gen_facts, rows, facts):
    """For a generator another generator makes, when it is a Scripted fight's start
    (core/encounter/templates.py, `arrival_start`: it hears signals and keeps one row,
    a checker that hears signals with the checker's PhysicsState): (the row, whether
    it is made above the start - Specific with obj_Cell_Id 0 - or at it). Else None:
    a row in a cell of its own, Scatter, inventory or Treasure is not a start's."""
    if gen_facts is None or not gen_facts.hears or len(rows) != 1:
        return None
    row = rows[0]
    f = facts.get(row.value("weenie_Class_Id"))
    if f is None or f.physics_state != CHECKER_STATE or not f.hears:
        return None
    where = row.value("where_Create", 0) or 0
    if where & P.TREASURE:
        return None
    if where & P.SPECIFIC:
        return None if (row.value("obj_Cell_Id", 0) or 0) > 0 else (row, True)
    if where & (P.SCATTER | P.CONTAIN | P.SHOP):
        return None
    return row, False


def again_said(start_name, v, above, up=0.0):
    """The holder's warning when its start's checker, made again (`start_checker`),
    gets `v`: "" unless the server will not make it (and not because the start itself
    is not made, said on the start's own line). Its words are """
    if v is None or v.kind != PP.NOT_MADE or v.why == WHY_NO_GENERATOR:
        return ""
    fight = start_name[:-4] if start_name.endswith(" Gen") else start_name
    where = f"{up:g} m above the floor" if above else "at floor height"
    fix = "Move it." if above else "Save the fight again, or move it."
    line = f"{fight}'s start will run once here: its checker cannot be made again {where}. {fix}"
    how = (f" Its start generator settles on the floor, and its checker is made again "
           f"{up:g} m above it." if above else
           " Its start generator settles on the floor, and this fight, saved by an older toolkit, "
           "makes its checker there (OnTop); saved again, it makes it 0.05 m above it.")
    return PP.E.Said(line, f"{line}{how} {getattr(v.check(), 'tip', v.check())}")
