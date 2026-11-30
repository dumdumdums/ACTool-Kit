"""The server's placement check indoors, walls and floors: where ACE makes a thing
placed in a dungeon, how far it pushes it out of a wall first, or why it makes
nothing. No Qt; run on the Landblock editor's worker (panels/placement/worker.py).

Read line for line from ACEmulator/ACE @ aadedb3, Source/ACE.Server/ unless said
(the toolkit's older notes cite 212e05e; every line cited there is on the same line
here). A Position's numbers are singles in ACE; here they are doubles, so a sphere
resting within a few millionths of a metre of a wall can go either way.

**What happens when a landblock instance or a generator's thing is made**
(WorldObject.AddPhysicsObj, WorldObjects/WorldObject.cs:184-225):

1. `AdjustDungeon` (:189, :738-763): on a landblock that `HasDungeon` - cells and
   no buildings (Physics/Common/Landblock.cs:621-631) - the cell becomes the first
   of 0x0100 to 0x0100 + NumCells - 1 (Physics/Util/AdjustCell.cs:23-45) whose
   `point_in_cell` holds the origin; none, and the cell written stays
   (core/placeedit.py, `adjust_cell`). The per-dungeon offset table it also
   applies is empty (Physics/Util/AdjustPos.cs:14-46, every entry commented out).
2. WCID 10762, a link spot, returns there and never enters the world (:191-192).
3. `PhysicsObj.enter_world` (Physics/PhysicsObj.cs:2407-2447) -> `SetPosition`
   (:1152-1169): a transition with the Setup's spheres at the object's scale, at
   most two (SpherePath.InitSphere, Physics/SpherePath.cs:106-120), or the dummy
   sphere, centre (0, 0, 0.1) radius 0.1, unscaled (PhysicsGlobals.cs:52-54).
4. `SetPositionInternal` (PhysicsObj.cs:1277-1336): `AdjustPosition` (:232-261) -
   a cell number whose low word is not 0x0001-0x0040, 0x0100-0xFFFD or 0xFFFF is
   no cell, and since the Position the thing was made with has already turned any
   low word under 0x0100 into the land cell under x and y (ACE.Entity/Position.cs:
   31-47, 189-205, 220-249), only 0xFFFE is refused as written (core/placeedit.py,
   `valid_cell`); indoors the first sphere's centre must be in the cell or one it lists
   as visible (EnvCell.find_visible_child_cell, Physics/Common/EnvCell.cs:194-220),
   else outdoors if the cell is seen from outside, else no cell and nothing is made
   (core/placeedit.py, `spawn_cell`). A Storage or a Corpse is then put in that cell
   with no collision check at all (`ForceIntoCell`, :1292-1293, :533-543; which
   weenies are those classes: Physics/Common/WeenieObject.cs:47-54,
   Factories/WorldObjectFactory.cs:83-84, 113-114).
5. `CheckPositionInternal` (:302-322): `InitPath` with no begin position
   (SpherePath.cs:85-104), then `FindValidPosition` -> `FindPlacementPosition`
   (Physics/Transition.cs:426-492, :596-602).

**Phase A, the one built here** (Transition.cs:428-442):

- `SetCheckPos(CurPos, CurCell)`, `InsertIntoCell(CheckCell, 3)` (:660-688): up
  to three `FindCollisions`; OK or Collided ends it, Adjusted tries again.
- `EnvCell.FindCollisions` (EnvCell.cs:107-113) = `FindEnvCollisions` (:83-105:
  entry restrictions are for players only, ObjCell.cs:286-296; then the cell
  structure's physics BSP, `placement_insert`) and `FindObjCollisions`, which is OK
  at once while placing (ObjCell.cs:150-158): **other things are not looked at in
  phase A**.
- `BSPTree.placement_insert` (Physics/BSP/BSPTree.cs:242-303): the spheres taken
  into the cell's frame (`CacheLocalSpaceSphere`, SpherePath.cs:181-206); up to 20
  rounds of `sphere_intersects_solid_poly` (BSPNode.cs:295-327, BSPLeaf.cs:93-111)
  - a polygon touched pushes the sphere along its normal to the radius from its
  plane, to the far side when the centre is in a solid leaf or behind the plane
  (`Polygon.adjust_to_placement_poly`, Physics/Polygon.cs:116-126), the other
  sphere moved with it; "centre solid" with no polygon doubles the radius tested
  (BSPTree.cs:291); the second sphere is tested with the first's radius. The
  polygon last hit is kept from round to round, as ACE keeps its `hitPoly`, and a
  node that straddles returns once one is held (BSPNode.cs:309-326). Clear on the
  first round: OK; later: Adjusted, the check position moved (:294-303). 20
  rounds: Collided.
- `Polygon.polygon_hits_sphere_precise` (Polygon.cs:204-208, 331-384), with the
  sphere's radius less EPSILON 0.0002; a polygon's plane is `make_plane`
  (:210-232) over the physics polygon's vertices (CellStruct.cs:24-46).
- OK there: `CheckOtherCells` (Transition.cs:150-204) - `find_cell_list`
  (ObjCell.cs:335-414, :445-448) gathers the cell and, through each one's portals,
  every neighbour it lists as visible whose cell BSP the sphere is not wholly
  outside (`EnvCell.find_transit_cells`, EnvCell.cs:311-370;
  `sphere_intersects_cell_bsp`, BSPNode.cs:220-240), the list growing as it is
  walked; the cell the first sphere's centre is in becomes the check cell, and
  none leaves no check cell; each other cell's `FindCollisions` is run once. The
  transition keeps one cell list for its whole life (Transition.cs:605-611,
  CellArray.cs), so a later call starts from what an earlier one gathered. A
  portal to a cell not listed as visible adds nothing that collides.
- `ValidatePlacement(state, true)` (Transition.cs:934-953): OK commits the spot;
  Adjusted gets one more `PlacementInsert` (:696-706), which must be OK; anything
  else, or no check cell: **not made**.

**Phase B** (`FindPlacementPos`, :336-424, `_find_placement_pos`): with phase A
passed, the walls again without pushing and every other thing already there
(core/placeworld.py), sliding it up to 4 m to find room.

**The drop onto the floor** (Transition.cs:449-491, `_drop`), run only when phase B
passed, with the world given: `StepDown` is `!Missile` (Physics/ObjectInfo.cs:49),
and a weenie's Missile is always cleared (WorldObject_Networking.cs:547-549,
619-623 read it from a physics object not yet made, WorldObject_Properties.cs:
962-966, 1027-1031), so every weenie drops. How far (`step`): the Setup's
StepDownHeight times the object's scale (Physics/PartArray.cs:236-241,
PhysicsObj.cs:625-629; ACE.DatLoader SetupModel.cs:94); a 0x01 model's simple
Setup has 0 (SetupModel.cs:108-117) and an object with no PartArray 0 - nothing to
drop. One sphere whose diameter is under the step: half its radius (:464-465); a
step up to the diameter: one step (:467-475); more: two half steps, the second only
if the first failed, and from where the first left the check spot - nothing puts it
back between them (:476-485, `!StepDown(h) && !StepDown(h)`).
`StepDown` (:708-740): the check spot lowered, `TransitionalInsert(5)` in Transition
mode - each cell's physics BSP `step_sphere_down` (BSPTree.cs:158-159, 323-358) of the
first sphere alone: `find_walkable` (BSPNode.cs:146-166, BSPLeaf.cs:29-47) takes a
polygon facing up more than LandingZ 0.0871557 (`walkable_hits_sphere`, Polygon.cs:
400-405; PhysicsGlobals.cs:48) that the lowered sphere touches (radius less EPSILON)
and lifts the sphere straight up until it rests one radius from its plane
(`adjust_sphere_to_plane`, Polygon.cs:73-97: only while the walk fraction falls and
stays over -0.5); no cell under the first sphere's centre is Collided while stepping
down (CheckOtherCells, :186-187); then the spot found is tested once in Placement mode
(:728-737, the walls with no push, radius less EPSILON, and the things in the way as
phase B tests them). Nothing to land on within reach: `RestoreCheckPos`
(SpherePath.cs:257-263), made where phase B left it - a fact ("no floor within its
step", `Verdict.no_floor`), not a refusal. The final `ValidatePlacement` (:489-490)
refuses only a spot with no check cell. The spot made becomes the weenie's Location
(`SyncLocation`, WorldObject.cs:220-237), and it is there that it stands in the way
of the things made after it (core/placeworld.py). A thing phase B refuses, or moves
nowhere free, is never dropped.

**Landing on things.** Stepping down, a cell whose own test is OK asks the things
whose shadows are in it, newest first (EnvCell.cs:107-111, ObjCell.cs:150-201; the
same things phase B sees, core/placeworld.py), and the first that does not pass the
body ends that cell's test (`_things`): `PhysicsObj.FindObjCollisions` (PhysicsObj.cs:
381-454) passes an Ethereal thing, or one not Static when the newcomer is Ethereal
(:391-394), and records nothing while stepping down (`FindObjCollisions_Inner`,
:456-476). By the thing's shape (core/placeworld.py, `steps_onto`): a model's
physics tree, each part's, once a sphere reaches its root sphere (PhysicsPart.cs:
52-57, GfxObj.cs:73-91) - stepped down onto as a room's floor is, in the part's frame
at its model's scale (BSPTree.cs:158-159, 323-358); else its cylinders, the body
stood on a flat top (CylSphere.cs:239, 253-254, 344-353, 389-424); else its spheres,
the body lifted until it rests on one (Sphere.cs:317-323, 617-664) - unless the
thing is a creature (`isCreature`, PhysicsObj.cs:409), whose spheres it passes, or
the rest plane faces up no more than LandingZ, when it passes that sphere too. A lift past
what is left of the step is Collided, and the step fails. Landed, the spot is
tested in Placement mode as phase B tests it, so a body that passed a creature's
sphere and came to rest in it is refused there, and that step fails too. A step down
onto a sphere that ACE works out as no number (`NoNumber`) lands nowhere.

**After it is made: a fall, a landing on a creature, a slide**. The thing is never moved
for them: where it is made is where the check leaves it. What ACE does:
- Its physics state is `CalculatedPhysicsState` (WorldObject_Networking.cs:521-712):
  Gravity is bool 14 GravityStatus when written, else int 93's bit 0x400, else the
  default state's (which has it, PhysicsGlobals.cs:25-26); Frozen bool 38 IsFrozen,
  else bit 0x01000000 (:589-591, :705-709). `InitPhysicsObj` puts it on the
  physics object (WorldObject.cs:144, 176), and `enter_world` makes it Active
  (PhysicsObj.cs:2437-2438).
- What it stands on: the drop's landing leaves a contact plane; no landing clears it
  (Transition.cs:469-483, `ContactPlaneValid = false`). `SetPositionInternal` sets
  Contact from it, OnWalkable when its normal faces up at least FloorZ 0.66417
  (PhysicsObj.cs:1217-1237), and `calc_acceleration` (:2072-2083) gives no
  acceleration only with Contact and OnWalkable, else gravity when Gravity is set.
  Friction holds a thing only OnWalkable (`calc_friction`, :2120-2122).
- The server moves it: `UpdateObjectPhysics` (WorldObject_Tick.cs:228-297) runs a
  physics update while `InitialUpdates <= 1` (for a creature also while it is not
  awake and animating), and `UpdateObjectInternal` (PhysicsObj.cs:1653-1716) counts
  an update only when nothing moved - so a thing falling or sliding keeps being
  updated until it comes to rest. Only a thing whose Setup has spheres moves (the
  `GetNumSphere() != 0` branch; with none it keeps its spot, :1709-1716), and a
  Frozen one never (`update_object`, :4144-4148). S of Nov 20 saw a Drudge
  and a chest written 3 m up on the floor or the ground seconds later, and a Drudge
  on 54-degree ground 17 m down the hill.
- Falling it is moved by the ordinary transition, with no StepDown: a creature's
  spheres are passed only while stepping down or colliding (Sphere.cs:317-320,
  371-372); falling onto one it lands (`LandOnSphere`, :338-368, 437-451) and comes
  to rest there (`FramesStationaryFall`, Transition.cs:1027-1050) - his Drudge
  written 1.6 m over another came to rest on its head.

`fall` follows the fall straight down from where the thing is made, in steps of its
first sphere's radius, each a step down as the drop's (`_step_down`) but with a
creature's spheres landed on, nothing passed but what is Ethereal as the drop passes
it, and no test after landing; a thing met on its side (a lift past the step, or ACE's
no number) is passed and the fall goes on below it. It is a reading of where the fall
ends, not a simulation: the sideways slide off a thing's side, and the slide down a
slope, are not followed. The warnings (`fall_said`, `slide_said`): a fall of more than
FALL_LEAST - "It falls to the floor." (the ground, the thing below) - or one of any length
onto a creature: "It lands on the creature below." when the creature's sphere faces up at
least FloorZ where it is met (else "It falls onto the creature below.": whether it rests
there is not worked out);
a contact plane steeper than FloorZ where it stands, "It slides downhill.". Not said for
a thing without Gravity, Frozen, with no spheres, or a Storage or Corpse (put in its
cell unchecked).

A sphere that reaches a portal to outdoors (other cell 0xFFFF) would be tested
against the land (`LandCell.add_all_outside_cells`): not checked here, in a
dungeon's rooms. A thing written outdoors - a cell under 0x0100 once the server's
dungeon cell choice is made - is core/placeland.py's (`place` hands it there), and
so is one in a building's room on a landblock whose ground was read (`placeland.
covers`): its transition holds land cells and rooms together, each room asked here
(`_find_collisions`, `_placement_insert` with a building's clearCell). So is the
slope test of a generator's Specific row, made before anything else (`slope`).

**Where ACE would stop with an error** rather than answer - a physics node with no
child on the side the sphere is on (`PosNode.sphere_intersects_solid_poly` on a
null), a portal node in a physics tree (no sphere), a leaf naming a polygon the
structure does not have - is said as "not checked", never guessed.
"""
import math

from core import placeedit as E
from core.dat import cells as C

EPSILON = 0.0002                      # PhysicsGlobals.EPSILON
CELL_MARGIN = 0.01                    # sphere_intersects_cell_bsp's 0.0099999998
ROUNDS = 20                           # placement_insert's maxIterations
INSERTS = 3                           # InsertIntoCell's attempts
DUMMY = (0.0, 0.0, 0.1, 0.1)          # PhysicsGlobals.DummySphere, never scaled
MOST_SPHERES = 2                      # SpherePath.InitSphere keeps two at most
CORPSE, STORAGE = 14, 57              # WeenieType (ACE.Entity/Enum/WeenieType.cs)
OUTSIDE_PORTAL = 0xFFFF

OK, COLLIDED, ADJUSTED, SLID = "OK", "Collided", "Adjusted", "Slid"
OUTSIDE, PARTLY, INSIDE = 0, 1, 2     # BoundingType

# verdicts
MADE, MOVED, NOT_MADE, NOT_CHECKED, NOT_PLACED = (
    "made", "moved", "not made", "not checked", "never placed")
PASSED = "moved past something"          # phase B: blocked where it stood, made nearby
INITIAL, PLACEMENT = "initial placement", "placement"     # InsertType
WALL = "a wall or the floor"             # what blocked, when it was the room itself
LIFT = 0.05                              # how far up the retry of one the room refused stands
TRANSITION = "transition"                # InsertType.Transition: the drop's own pass
LANDING_Z = 0.0871557                    # PhysicsGlobals.LandingZ: a floor faces up more than this
DROP_ATTEMPTS = 5                        # StepDown's TransitionalInsert(5)

WHY_DEEP = "it is too deep in a wall or the floor"
WHY_PUSHED_OUT = "pushed out of the wall, it is in no room"
WHY_TWICE = "it still touches a wall after two pushes"
WHY_DROPPED_OUT = "lowered onto the floor, its body's centre is in no room"
WHY_NO_ROOM = "its body's centre is in no room"   # AdjustPosition found no cell (`E.spawn_cell`)
NO_FREE_SPOT = "no free spot within {reach:g} m"
FLOOR_Z = C.FLOOR_Z                      # PhysicsGlobals.FloorZ: a body stands on this or flatter
GRAVITY_BIT, FROZEN_BIT = 0x400, 0x01000000      # PhysicsState (ACE.Entity/Enum/PhysicsState.cs)
GRAVITY_BOOL, FROZEN_BOOL = 14, 38               # GravityStatus, IsFrozen
FALL_LEAST = 0.25                        # metres: a fall this short or less is not said,
                                         # but onto a creature, said however short
FALL_REACH = 100.0                       # metres: how far down a fall is followed
FALL_GLANCES = 64                        # things met on their side a fall is followed past
FALLS, LANDS, SLIDES = "falls", "lands on a creature", "slides"     # a warning's kind
IF_MADE = "If its generator picks it: "
IF_MADE_TIP = (" Its generator picks its rows by chance, so whether this is made is not known "
               "ahead; it is checked as if it and every row before it were made.")


class AceWouldFail(Exception):
    """ACE's own code would stop with an error here: said, never guessed."""


class Outdoors(Exception):
    """The thing's body reaches outdoors, which is not checked yet."""


class NoNumber(Exception):
    """A step down onto a thing's sphere that ACE works out as no number: the second
    sphere touches it and the first is wider off than the two radii, so the square
    root it takes is of a negative (Sphere.cs:637) and the spot becomes NaN. In a room
    every test after that is false, so the insert comes back OK or Collided with the
    contact plane NaN, which no landing passes (Transition.cs:729); on open land a NaN
    point is in the first triangle of every land cell (Polygon.cs:234-259, no test
    true) and the ground lifts it by NaN on every try (ObjectInfo.cs:141-169), so the
    insert never comes back OK. Either way no step lands: StepDown fails, any second
    half step from that spot fails too, and the spot is put back (`_drop`)."""


class Verdict:
    """What the server does with one thing: `kind` (MADE, MOVED - out of a wall,
    PASSED - past something in its way, NOT_MADE, NOT_CHECKED, NOT_PLACED), the cell
    and spot it ends at (MADE, MOVED, PASSED), how far it was moved, why in words
    (NOT_MADE, NOT_CHECKED), what was in its way (`blocker`, a name, for PASSED and a
    NOT_MADE with no free spot; `blocked_by` the Obstacle itself, or None for a wall),
    whether that order of making things was assumed (`assumed`), and whether a
    generator made it (`generated`: a first spawn that fails is not tried again),
    and, for one the room itself refused, whether it would be made stood LIFT higher
    (`lift`: said, never done for him). Once phase B has passed, the drop: `origin`
    and `cell` are where it lands, `moved` stays how far the first two phases took it,
    `dropped` is how far it was then lowered (0 for none), `no_floor` says there
    was no floor within its step - a fact, it is made where phase B left it - and
    `landed_on` names the thing it landed on top of ("" for a floor, the ground or a
    building, or no landing): a fact for `tools/check placement server.py`, never said.
    `contact` is the normal's z of the contact plane the drop left (None: no landing),
    and `warning`, set once every thing is made (core/placeworld.py), a short line for
    a thing made that then falls, lands on a creature or slides (the module's
    docstring), `warning_kind` FALLS, LANDS or SLIDES: said where the verdict's line is,
    the verdict itself unchanged."""
    __slots__ = ("kind", "cell", "origin", "moved", "why", "detail", "blocker", "blocked_by",
                 "assumed", "generated", "path", "lift", "dropped", "no_floor", "if_made",
                 "outdoors", "unmet", "landed_on", "contact", "warning", "warning_kind")

    def __init__(self, kind, cell=None, origin=None, moved=0.0, why="", detail=""):
        self.kind, self.cell, self.origin, self.moved, self.why = kind, cell, origin, moved, why
        self.detail = detail             # the rest, ids included: the line's tooltip
        self.blocker, self.blocked_by, self.assumed, self.generated = "", None, False, False
        self.lift = False
        self.dropped, self.no_floor, self.landed_on = 0.0, False, ""
        self.path = None                 # the transition, while the world is being built
        # a generator's row it picks by chance: said "if made" (core/placeworld.py,
        # `first_spawn`), the line and its tip begun with IF_MADE
        self.if_made = False
        self.outdoors = False            # placed on open land (core/placeland.py)
        # made standing inside the walls of a building the server never tests it
        # against (core/placeland.py, `UNMET`): said in the picked thing's text, or ""
        self.unmet = ""
        self.contact = None
        self.warning, self.warning_kind = None, ""

    def check(self):
        """The line for the Checks list, or "" when there is nothing to say: short and
        plain, an `E.Said` whose tip has the rest, ids included; a row
        picked by chance begun with IF_MADE."""
        said = self._check()
        if not said or not self.if_made:
            return said
        return E.Said(IF_MADE + said, IF_MADE + getattr(said, "tip", said) + IF_MADE_TIP)

    def _check(self):
        who, who_tip = self.blocker, self.blocker
        o = self.blocked_by
        if o is not None and o.static and o.shape is not None:
            who_tip = f"{who} (0x{o.shape.did:08X})"
        order = " (if it is made first)" if self.assumed else ""
        order_tip = (" The order the server makes things in is assumed: the landblock's plain "
                     "instances by GUID, then each generator's things." if self.assumed else "")
        first = " Its generator will not try again until remade." if self.generated else ""
        first_tip = (" A generator whose first try for a row fails does not try that row "
                     "again until the generator itself is made anew." if self.generated else "")
        more = f" {self.detail}" if self.detail else ""
        if self.kind == NOT_MADE:
            lift = f" Stood {LIFT:g} m higher it would be made." if self.lift else ""
            way = (f" - {who} is in the way{order}" if who else "")
            way_tip = (f" - {who_tip} is in the way" if who else "")
            return E.Said(f"The server will not make this: {self.why}{way}.{lift}{first}",
                          f"The server will not make this: {self.why}{way_tip}.{more}{lift}"
                          f"{order_tip}{first_tip}")
        # a thing the server moves, however far and for whatever reason, is never said
        if self.kind == NOT_CHECKED:
            return E.Said(f"Not checked: {self.why}.", f"Not checked: {self.why}.{more}")
        # made: a fall, a landing on a creature or a slide after it is made is warned
        # of, the verdict unchanged
        if self.warning:                 # set only for a thing made (core/placeworld.py)
            return self.warning
        return ""

    def server_moves(self):
        """Whether the server moves it somewhere other than where it is written: pushed
        out of a wall or moved past something. A drop onto the floor alone does not
        count; with a move, `origin` is after the drop. Only the "Put it
        where the server will" button reads this: a move is never said or drawn."""
        return self.kind in (MOVED, PASSED) and self.moved > 0.0

    def __repr__(self):
        return f"Verdict({self.kind}, {self.moved:.4f}, {self.why!r})"


# ---- vectors ----------------------------------------------------------------
def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _to_cell(cell, p):
    """Frame.GlobalToLocal: a landblock point in the cell's own frame."""
    o = cell.origin
    return C.rotate(E.conjugate(cell.rotation), (p[0] - o[0], p[1] - o[1], p[2] - o[2]))


def make_plane(points):
    """Polygon.make_plane (Polygon.cs:210-232): the fan's cross products summed and
    normalised - NaN for a polygon with no area, as Vector3.Normalize gives - and
    d the mean of -(normal . vertex)."""
    n = C.plane_normal(points) if len(points) >= 3 else None
    if n is None:
        nan = float("nan")
        return (nan, nan, nan), nan
    return n, -sum(_dot(n, p) for p in points) / len(points)


class Poly:
    __slots__ = ("verts", "normal", "d")

    def __init__(self, verts):
        self.verts = verts
        self.normal, self.d = make_plane(verts)


def hits_sphere(poly, centre, radius):
    """Polygon.polygon_hits_sphere_precise (Polygon.cs:331-384)."""
    verts = poly.verts
    if not verts:
        return True
    n = poly.normal
    dp = _dot(n, centre) + poly.d
    rad = radius - EPSILON
    if abs(dp) > rad:
        return False
    diff = rad * rad - dp * dp
    contact = (centre[0] - n[0] * dp, centre[1] - n[1] * dp, centre[2] - n[2] * dp)
    m = len(verts)
    prev = m - 1
    for i in range(m):
        edge = _sub(verts[i], verts[prev])
        disp = _sub(contact, verts[prev])
        prev = i
        if _dot(disp, _cross(n, edge)) >= 0.0:
            continue
        prev = m - 1                    # the inner loop starts again from the first edge
        for j in range(m):
            edge = _sub(verts[j], verts[prev])
            disp = _sub(contact, verts[prev])
            prev = j
            cross = _cross(n, edge)
            disp_dot = _dot(disp, cross)
            if disp_dot < 0.0:
                if _dot(cross, cross) * diff < disp_dot * disp_dot:
                    return False
                disp_edge = _dot(disp, edge)
                if 0.0 <= disp_edge <= _dot(edge, edge):
                    return True
            if _dot(disp, disp) <= diff:
                return True
        return False
    return True


def _meets(bound, centre, radius):
    """Sphere.Intersects (Physics/Sphere.cs:254-259): the bound and a sphere overlap."""
    dx, dy, dz = centre[0] - bound[0], centre[1] - bound[1], centre[2] - bound[2]
    s = bound[3] + radius
    return dx * dx + dy * dy + dz * dz < s * s


# ---- a cell structure's walls, in a form to test against ----------------------
class Solid:
    """One cell structure's physics BSP with its polygons made (BSPNode's
    constructor builds each leaf's Polygons from the physics polygons by id,
    BSPNode.cs:48-77), and its drawing polygons' planes for the portals.
    `broken` says why ACE would fail on it, or ""."""
    __slots__ = ("tree", "polys", "struct", "portal_planes", "broken")

    def __init__(self, struct):
        self.struct, self.tree, self.polys, self.portal_planes = struct, struct.physics_bsp, {}, {}
        self.broken = ""
        verts = struct.vertices
        for key, ids in struct.physics_polygons.items():
            if any(v not in verts for v in ids):
                self.broken = (f"physics polygon {key} names a vertex its cell structure "
                               f"does not have")
                continue
            self.polys[key] = Poly([verts[v] for v in ids])
        stack = [self.tree]
        while stack and not self.broken:
            node = stack.pop()
            if node is None:
                continue
            if node[0] == "LEAF":
                missing = [p for p in node[4] if p not in self.polys]
                if missing:
                    self.broken = (f"a leaf of its physics tree names polygon {missing[0]}, "
                                   f"which it does not have")
            else:
                stack += [node[2], node[3]]

    def portal_plane(self, key):
        """The plane of drawing polygon `key` (CellStructure.Polygons[portal.PolygonId])."""
        got = self.portal_planes.get(key)
        if got is None:
            ids = self.struct.polygons.get(key)
            if ids is None or any(v not in self.struct.vertices for v in ids):
                raise AceWouldFail(f"a portal names drawing polygon {key}, which its cell "
                                   f"structure does not have")
            got = self.portal_planes[key] = make_plane([self.struct.vertices[v] for v in ids])
        return got


def solid_of(cell):
    s = cell.struct
    if s.solid is None:
        s.solid = Solid(s)
    if s.solid.broken:
        raise AceWouldFail(s.solid.broken)
    return s.solid


def _child(node, which):
    got = node[which]
    if got is None:
        raise AceWouldFail(f"a {node[0]} node of a room's physics tree has nothing on the "
                           f"side the body is on")
    return got


def solid_poly(solid, node, centre, radius, test_radius, st, centre_check):
    """sphere_intersects_solid_poly (BSPNode.cs:295-327, BSPLeaf.cs:93-111). `st` is
    [centre solid, polygon hit], ACE's two ref arguments."""
    if node[0] == "LEAF":
        if not node[4]:
            return False
        if centre_check and node[2] == 1:
            st[0] = True
        if not _meets(node[3], centre, radius):
            return st[0]
        for key in node[4]:
            p = solid.polys[key]
            if hits_sphere(p, centre, radius):
                st[1] = p
                return True
        return st[0]
    if len(node) < 5:
        raise AceWouldFail("a portal node in a room's physics tree, which has no sphere")
    if not _meets(node[4], centre, radius):
        return False
    pl = node[1]
    dist = pl[0] * centre[0] + pl[1] * centre[1] + pl[2] * centre[2] + pl[3]
    reach = test_radius - EPSILON
    if dist >= reach:
        return solid_poly(solid, _child(node, 2), centre, radius, test_radius, st, centre_check)
    if dist <= -reach:
        return solid_poly(solid, _child(node, 3), centre, radius, test_radius, st, centre_check)
    first, second = (3, 2) if dist <= 0.0 else (2, 3)
    solid_poly(solid, _child(node, first), centre, radius, test_radius, st, centre_check)
    if st[1] is not None:
        return st[0]
    return solid_poly(solid, _child(node, second), centre, radius, test_radius, st, False)


def solid(sol, node, centre, radius, centre_check):
    """sphere_intersects_solid (BSPNode.cs:265-293, BSPLeaf.cs:80-91): whether a
    sphere is in a solid leaf or touches a polygon - the walls test while placing,
    with no pushing."""
    if node[0] == "LEAF":
        if not node[4]:
            return False
        if centre_check and node[2] == 1:
            return True
        if not _meets(node[3], centre, radius):
            return False
        return any(hits_sphere(sol.polys[k], centre, radius) for k in node[4])
    if len(node) < 5:
        raise AceWouldFail("a portal node in a room's physics tree, which has no sphere")
    if not _meets(node[4], centre, radius):
        return False
    pl = node[1]
    dist = pl[0] * centre[0] + pl[1] * centre[1] + pl[2] * centre[2] + pl[3]
    reach = radius - EPSILON
    if dist >= reach:
        return solid(sol, _child(node, 2), centre, radius, centre_check)
    if dist <= -reach:
        return solid(sol, _child(node, 3), centre, radius, centre_check)
    if dist < 0.0:
        if solid(sol, _child(node, 2), centre, radius, False):
            return True
        return solid(sol, _child(node, 3), centre, radius, centre_check)
    if solid(sol, _child(node, 2), centre, radius, centre_check):
        return True
    return solid(sol, _child(node, 3), centre, radius, False)


def push_out(poly, hit, other, radius, centre_solid, solid_check=True):
    """Polygon.adjust_to_placement_poly (Polygon.cs:116-126). `solid_check` is
    BSPTree.placement_insert's clearCell (BSPTree.cs:253-255, 267): true for a room's
    walls, BuildingCheck being set only for a building (BuildingObj.cs:44-46); for a
    building's shell, false once the cell list holds a room (core/placeland.py)."""
    n = poly.normal
    dp = _dot(hit, n) + poly.d
    if solid_check and (centre_solid or dp <= 0.0):
        radius = -radius
    diff = radius - dp
    for s in (hit, other):
        if s is not None:
            s[0] += n[0] * diff
            s[1] += n[1] * diff
            s[2] += n[2] * diff


def in_cell_sphere(node, centre, radius):
    """BSPNode.sphere_intersects_cell_bsp (BSPNode.cs:220-240) on a cell tree; a
    leaf keeps a zero plane and no child (BSPNode.cs:48-54), so it is partly inside."""
    if node[0] == "LEAF":
        dist, front = 0.0, None
    else:
        pl = node[1]
        dist = pl[0] * centre[0] + pl[1] * centre[1] + pl[2] * centre[2] + pl[3]
        front = node[2]
    check = radius + CELL_MARGIN
    if dist <= -check:
        return OUTSIDE
    if dist >= check:
        return in_cell_sphere(front, centre, radius) if front is not None else INSIDE
    if front is not None:
        return PARTLY if in_cell_sphere(front, centre, radius) != OUTSIDE else OUTSIDE
    return PARTLY


# ---- the transition ---------------------------------------------------------
class _Path:
    """What ACE's SpherePath and CellArray hold for one placement."""
    __slots__ = ("plan", "rotation", "local", "glob", "origin", "cell", "cell_id",
                 "order", "array", "why", "mode", "world", "me", "blocked", "touched",
                 "stepping", "step_amt", "walk_interp", "contact", "rest", "falling",
                 "skip", "glance")

    def __init__(self, plan, rotation, local, world=None, me=None):
        self.plan, self.rotation, self.local = plan, rotation, local
        self.order, self.array = [], {}           # CellArray.Cells, in the order added
        self.why = ""
        self.mode = INITIAL                       # SpherePath.InsertType
        self.world, self.me = world, me           # what stands there already; this thing
        self.blocked = None                       # (what blocked it, the Obstacle or None)
        self.touched = set()                      # every cell its cell list ever held
        self.stepping = False                     # SpherePath.StepDown
        self.step_amt, self.walk_interp = 0.0, 1.0    # StepDownAmt, WalkInterp
        self.contact = None                       # the contact plane's normal z, while valid
        self.rest = None                          # the thing its contact plane is from, or None
        # falling after it is made (`fall`): a creature landed on, every thing seen but
        # those in `skip` (met on their side), the one met so `glance`
        self.falling, self.skip, self.glance = False, set(), None

    def set_check(self, cell, cell_id, origin):
        """SetCheckPos: the check spot and cell, the spheres put at it."""
        self.cell, self.cell_id, self.origin = cell, cell_id, list(origin)
        self.glob = []
        for x, y, z, r in self.local:
            off = C.rotate(self.rotation, (x, y, z))
            self.glob.append([origin[0] + off[0], origin[1] + off[1], origin[2] + off[2], r])

    def add_offset(self, off):
        """AddOffsetToCheckPos (SpherePath.cs:122-127)."""
        for v in [self.origin] + self.glob:
            v[0] += off[0]
            v[1] += off[1]
            v[2] += off[2]

    def add_cell(self, cid, cell):
        if cid not in self.array:
            self.array[cid] = cell
            self.order.append(cid)
            self.touched.add(cid)


def _visible(plan, cell, low):
    """EnvCell.GetVisible: a cell this one lists as visible, by its low id."""
    cid = (cell.cell_id & 0xFFFF0000) | low
    return plan.cells.get(cid) if cid in cell.visible else None


def _transit(p, cell):
    """EnvCell.find_transit_cells (EnvCell.cs:311-370)."""
    for _flags, poly, other, _other_portal in cell.portals:
        if other == OUTSIDE_PORTAL:
            n, d = solid_of(cell).portal_plane(poly)
            for g in p.glob:
                rad = g[3] + EPSILON
                dist = _dot(_to_cell(cell, g), n) + d
                if -rad < dist < rad:
                    raise Outdoors()
            continue
        oc = _visible(p.plan, cell, other)
        if oc is None:
            continue                  # ACE adds the id with no cell: nothing collides with it
        for g in p.glob:
            if in_cell_sphere(oc.bsp, _to_cell(oc, g), g[3]) != OUTSIDE:
                p.add_cell(oc.cell_id, oc)
                break


def _find_cell_list(p):
    """ObjCell.find_cell_list (ObjCell.cs:335-414) for an indoor check spot: the
    cell the first sphere's centre is in afterwards, or None."""
    visible = p.plan.cells.get(p.cell_id)
    p.add_cell(p.cell_id, visible)
    if visible is not None and p.glob:
        i = 0
        while i < len(p.order):                  # it grows as it is walked
            cell = p.array[p.order[i]]
            if cell is not None:
                _transit(p, cell)
            i += 1
        centre = p.glob[0]
        for cid in p.order:
            cell = p.array[cid]
            if cell is not None and E.in_cell(cell, centre):
                return cell                      # indoors: returned before the pruning below
    if visible is None:
        raise AceWouldFail("its check cell is not a room ACE has")
    keep = set(v for v in visible.visible if p.plan.cells.get(v) is not None)
    for cid in list(p.order):
        cell = p.array[cid]
        if cell is None or cell.cell_id == visible.cell_id:
            continue
        if cell.cell_id not in keep:
            del p.array[cid]
            p.order.remove(cid)
    return None


def _placement_insert(p, cell, solid, clear=True):
    """BSPTree.placement_insert (BSPTree.cs:242-303). `cell` is anything with an
    origin and a rotation: a room, or a building's shell (core/placeland.py), whose
    `clear` - clearCell, `!HitsInteriorCell` under BuildingCheck (:253-255) - says
    whether a centre in a solid leaf counts."""
    ls = [list(_to_cell(cell, g)) + [g[3]] for g in p.glob]
    hit = list(ls[0])
    other = list(ls[1]) if len(ls) > 1 else None
    rad = hit[3]
    st = [False, None]
    for i in range(ROUNDS):
        st[0] = False
        if solid_poly(solid, solid.tree, hit, hit[3], rad, st, clear):
            if st[1] is not None:
                push_out(st[1], hit, other, rad, st[0], clear)
                continue
        elif other is not None:
            if solid_poly(solid, solid.tree, other, other[3], rad, st, clear):
                if st[1] is not None:
                    push_out(st[1], other, hit, rad, st[0], clear)
                    continue
            else:
                return _clear(p, cell, hit, ls, i)
        else:
            return _clear(p, cell, hit, ls, i)
        rad *= 2
    p.why = WHY_DEEP
    return COLLIDED


def _clear(p, cell, hit, ls, i):
    """placement_insert_inner (BSPTree.cs:294-303)."""
    if i == 0:
        return OK
    adjust = (hit[0] - ls[0][0], hit[1] - ls[0][1], hit[2] - ls[0][2])
    p.add_offset(C.rotate(cell.rotation, adjust))
    return ADJUSTED


def _find_collisions(p, cell):
    """EnvCell.FindCollisions (EnvCell.cs:83-113). Initial placement: the walls,
    pushed out of (`placement_insert`), and no other thing (ObjCell.cs:157-158).
    Placement: the walls tested with no push (BSPTree.find_collisions, BSPTree.cs:
    131-157: either sphere in a solid or touching a polygon is Collided). Stepping
    down (the drop's own pass): the walls stepped down onto (BSPTree.cs:158-159).
    In both, the things whose shadows are in the cell once the walls are OK
    (EnvCell.cs:107-111, `_things`)."""
    sol = solid_of(cell)
    if p.mode == INITIAL:
        if sol.tree is None:
            return OK
        return _placement_insert(p, cell, sol)
    if p.mode == TRANSITION:
        state = OK if sol.tree is None else _step_sphere_down(p, cell, sol)
        return _things(p, cell) if state == OK else state
    if sol.tree is not None:
        for g in p.glob:
            if solid(sol, sol.tree, _to_cell(cell, g), g[3], True):
                p.blocked = p.blocked or (WALL, None)
                return COLLIDED
    return _things(p, cell)


def _things(p, cell):
    """ObjCell.FindObjCollisions (ObjCell.cs:150-201) once the cell's own test is OK:
    the things whose shadows are in the cell, newest first (core/placeworld.py).
    Placing, the first in the way is Collided and named (`blocked`). Stepping down,
    the first that lifts the body onto itself (Adjusted) or stops it (Collided):
    nothing is named, FindObjCollisions_Inner recording nothing while stepping down
    (PhysicsObj.cs:456-476)."""
    if p.world is None:
        return OK
    if p.mode == TRANSITION:
        return p.world.step_down(p, cell)
    hit = p.world.collide(p, cell)
    if hit is not None:
        p.blocked = p.blocked or (hit.name, hit)
        return COLLIDED
    return OK


def _insert_into_cell(p, cell, attempts=INSERTS):
    """Transition.InsertIntoCell (Transition.cs:660-688)."""
    if cell is None:
        return COLLIDED
    state = OK
    for _ in range(attempts):
        state = _find_collisions(p, cell)
        if state in (OK, COLLIDED):
            return state
    return state


def _check_other_cells(p, current):
    """Transition.CheckOtherCells (Transition.cs:150-204)."""
    new = _find_cell_list(p)
    for cid in list(p.order):
        cell = p.array.get(cid)
        if cell is None or cell is current:
            continue
        state = _find_collisions(p, cell)
        if state in (COLLIDED, ADJUSTED, SLID):
            return state
    p.cell = new
    if new is not None:
        p.cell_id = new.cell_id
        return OK
    if p.stepping:                  # stepping down into no room (:186-187)
        return COLLIDED
    p.why = WHY_PUSHED_OUT          # SetCheckPos(checkPos, null): no check cell
    return OK


def _placement_insert_once(p):
    """Transition.PlacementInsert (Transition.cs:696-706)."""
    if p.cell is None:
        return COLLIDED
    state = _insert_into_cell(p, p.cell)
    if state == OK:
        state = _check_other_cells(p, p.cell)
    return state


def _validate(p, state, adjust):
    """Transition.ValidatePlacement (Transition.cs:934-953)."""
    if p.cell is None:
        return COLLIDED
    if state in (ADJUSTED, SLID):
        if adjust:
            return _validate(p, _placement_insert_once(p), False)
        p.why = p.why or WHY_TWICE
    return state


def _transitional_insert(p, attempts=INSERTS):
    """Transition.TransitionalInsert while placing (Transition.cs:776-930): the
    cell and then the cells the spheres reach. Placing, nothing is Adjusted or Slid,
    no step-up is under way (`Collide` is set only by one) and the object's state
    holds no Contact (SetPosition's InitObject with ObjectInfoState.Default,
    PhysicsObj.cs:1157), so an OK returns at once (:837-841). Stepping down, an
    Adjusted (the sphere lifted onto a floor) tries again, and an OK returns at once
    too (`SpherePath.StepDown`, :837-838)."""
    if p.cell is None:
        return OK
    state = OK
    for _ in range(attempts):
        state = _insert_into_cell(p, p.cell, attempts)
        if state == OK:
            state = _check_other_cells(p, p.cell)
            if state == COLLIDED:
                return state
        elif state == COLLIDED:
            return state
        if state == OK:
            return OK
    return state


def _validate_transition(p, state):
    """Transition.ValidatePlacementTransition (Transition.cs:955-980): OK commits
    the spot; no check cell is Collided."""
    if p.cell is None:
        return COLLIDED
    return state


def _find_walkable(p, sol, node, valid, movement, up, hit):
    """find_walkable (BSPNode.cs:146-166, BSPLeaf.cs:29-47): every floor polygon the
    sphere `valid` touches lifts it, in turn; `hit` [polygon] keeps the last that did."""
    if node[0] == "LEAF":
        if not node[4] or not _meets(node[3], valid, valid[3]):
            return
        for key in node[4]:
            poly = sol.polys[key]
            if _walkable_hits(p, poly, valid, up) and _adjust_to_plane(p, poly, valid, movement):
                hit[0] = poly
        return
    if len(node) < 5:
        raise AceWouldFail("a portal node in a room's physics tree, which has no sphere")
    if not _meets(node[4], valid, valid[3]):
        return
    pl = node[1]
    dist = pl[0] * valid[0] + pl[1] * valid[1] + pl[2] * valid[2] + pl[3]
    reach = valid[3] - EPSILON
    if dist >= reach:
        return _find_walkable(p, sol, _child(node, 2), valid, movement, up, hit)
    if dist <= -reach:
        return _find_walkable(p, sol, _child(node, 3), valid, movement, up, hit)
    _find_walkable(p, sol, _child(node, 2), valid, movement, up, hit)
    _find_walkable(p, sol, _child(node, 3), valid, movement, up, hit)


def _walkable_hits(p, poly, sphere, up):
    """Polygon.walkable_hits_sphere (Polygon.cs:400-411): facing up more than
    LandingZ, and touched (polygon_hits_sphere_precise, radius less EPSILON)."""
    if not _dot(up, poly.normal) > LANDING_Z:   # dp <= WalkableAllowance (a NaN plane too)
        return False
    return hits_sphere(poly, sphere, sphere[3])


def _adjust_to_plane(p, poly, valid, movement):
    """Polygon.adjust_sphere_to_plane (Polygon.cs:73-97): the sphere moved back along
    its movement until it rests one radius from the plane."""
    n = poly.normal
    dp_pos = _dot(valid, n) + poly.d
    dp_move = _dot(movement, n)
    if dp_move <= EPSILON:
        if dp_move >= -EPSILON:
            return False
        dist = dp_pos - valid[3]
    else:
        dist = -valid[3] - dp_pos
    i_dist = dist / dp_move
    interp = (1.0 - i_dist) * p.walk_interp
    if interp >= p.walk_interp or interp < -0.5:
        return False
    valid[0] -= movement[0] * i_dist
    valid[1] -= movement[1] * i_dist
    valid[2] -= movement[2] * i_dist
    p.walk_interp = interp
    return True


def _step_sphere_down(p, cell, sol, scale=1.0):
    """BSPTree.step_sphere_down (BSPTree.cs:323-358), the first sphere alone, in the
    frame of `cell` - a room or a building (scale 1: EnvCell.cs:93-97), or a thing's
    part at its model's scale (core/placeworld.py; PhysicsPart.cs:52-57: the sphere
    and the movement divided by it, the lift multiplied back): lifted onto a floor,
    Adjusted, the contact plane set; else OK."""
    g = p.glob[0]
    inv = 1.0 / scale
    loc = _to_cell(cell, g)
    loc = (loc[0] * inv, loc[1] * inv, loc[2] * inv)
    up = C.rotate(E.conjugate(cell.rotation), (0.0, 0.0, 1.0))   # LocalSpaceZ
    amt = -(p.step_amt * p.walk_interp) * inv
    movement = (up[0] * amt, up[1] * amt, up[2] * amt)
    valid = [loc[0], loc[1], loc[2], g[3] * inv]
    hit = [None]
    _find_walkable(p, sol, sol.tree, valid, movement, up, hit)
    if hit[0] is None:
        return OK
    p.add_offset(C.rotate(cell.rotation, ((valid[0] - loc[0]) * scale, (valid[1] - loc[1]) * scale,
                                          (valid[2] - loc[2]) * scale)))
    p.contact, p.rest = C.rotate(cell.rotation, hit[0].normal)[2], None
    return ADJUSTED


def _step_down(p, height):
    """Transition.StepDown (Transition.cs:708-740), no step-up under way: the check
    spot lowered by `height`, stepped down onto a floor, then that spot tested once
    in Placement mode."""
    p.stepping, p.step_amt, p.walk_interp = True, height, 1.0
    p.add_offset((0.0, 0.0, -height))
    state = _transitional_insert(p, DROP_ATTEMPTS)
    p.stepping = False
    if state == OK and p.contact is not None and p.contact >= LANDING_Z:
        p.mode = PLACEMENT                    # EdgeSlide is not in its state: no CheckWalkable
        state = _transitional_insert(p, 1)
        p.mode = TRANSITION
        return state == OK
    return False


def _drop(p, step):
    """FindPlacementPosition's drop (Transition.cs:449-491), from where phase B left
    the thing, onto a floor or a thing (the module's docstring): True landed, False
    nothing to land on within its step (the spot put back, SpherePath.RestoreCheckPos).
    Landed, `p.rest` is the thing it stands on, or None (a path's is None until it
    steps down). Nothing in the drop names what was in the way: what phase B named is
    kept."""
    saved = (p.cell, p.cell_id, tuple(p.origin))          # SaveCheckPos
    blocked = p.blocked
    p.mode = TRANSITION
    radius = p.glob[0][3]
    height = step
    if len(p.glob) < 2 and radius * 2 < height:
        height = radius * 0.5
    try:
        if height <= radius * 2:
            landed = _step_down(p, height)
        else:
            height *= 0.5
            landed = _step_down(p, height) or _step_down(p, height)
    except NoNumber:
        landed = False
    if not landed:
        p.set_check(*saved)                               # RestoreCheckPos
        p.contact = None
    p.mode, p.blocked = PLACEMENT, blocked
    return landed


class Fall:
    """Where a fall ends (`fall`): `drop` metres down, onto `rest` (a thing, or None
    for a floor or the ground) whose surface there faces up `contact`; `glanced`, the
    things met on their side on the way; `why` when where it ends is not known."""
    __slots__ = ("drop", "rest", "contact", "glanced", "why")

    def __init__(self, drop, rest=None, contact=None, glanced=(), why=""):
        self.drop, self.rest, self.contact = drop, rest, contact
        self.glanced, self.why = list(glanced), why


def fall(p, insert, stops=(), reach=FALL_REACH):
    """Follow a thing made at path `p`'s spot straight down (the module's docstring,
    "After it is made"): steps of its first sphere's radius, each lowered and passed
    through `insert` (the transitional insert of its own place, indoors or out) in
    Transition mode with `p.falling` set; the first that leaves a contact plane facing
    up more than LandingZ is where it lands. A thing that stops it rather than lift it
    (`p.glance`, met on its side) is passed and the step tried again. `stops`: the
    exceptions of its place that end the reading, said in `why`. Bounded whatever the
    cells answer: at most `reach` over the step's length in steps (each lowers it a
    step, or lifts it back and counts all the same) and FALL_GLANCES things passed on
    their side - past either, the reading ends and says so."""
    start = p.origin[2]
    step = max(p.glob[0][3], 0.01)
    glanced = []
    tries = math.ceil(reach / step) + FALL_GLANCES
    p.falling, p.skip, p.mode = True, set(), TRANSITION
    try:
        for _ in range(tries):
            if start - p.origin[2] >= reach:
                return Fall(start - p.origin[2], glanced=glanced,
                            why=f"nothing under it within {reach:g} m")
            saved = (p.cell, p.cell_id, [list(g) for g in p.glob], list(p.origin))
            p.contact, p.rest, p.glance = None, None, None
            p.stepping, p.step_amt, p.walk_interp = True, step, 1.0
            p.add_offset((0.0, 0.0, -step))
            state = insert(p, DROP_ATTEMPTS)
            p.stepping = False
            if p.glance is not None:
                if len(glanced) >= FALL_GLANCES:
                    break
                glanced.append(p.glance)
                p.skip.add(id(p.glance))
                p.cell, p.cell_id, p.glob, p.origin = saved
                continue
            if state == OK and p.contact is not None and p.contact >= LANDING_Z:
                return Fall(start - p.origin[2], p.rest, p.contact, glanced)
            if state != OK:
                return Fall(start - saved[3][2], glanced=glanced,
                            why="below that it meets what it cannot pass")
    except (AceWouldFail, Outdoors) + tuple(stops) as err:
        return Fall(start - p.origin[2], glanced=glanced,
                    why=f"its fall is not followed past {type(err).__name__}")
    finally:
        p.falling, p.stepping = False, False
    return Fall(start - p.origin[2], glanced=glanced,
                why=f"its fall is not followed past {tries} steps or {FALL_GLANCES} things met")


def _degrees(nz):
    return math.degrees(math.acos(max(-1.0, min(1.0, nz))))


AFTER_TIP = (" The check leaves it where it is made: it is drawn there, things made after it "
             "see it there, and \"Put it where the server will\" does not act on this.")
FALL_TIP = (" With Gravity in its physics state and nothing under it held by the drop "
            "(Transition.cs:469-483), the server gives it gravity (PhysicsObj.cs:2072-2083) and "
            "its physics tick moves it until it comes to rest (WorldObject_Tick.cs:228-297, "
            "PhysicsObj.cs:1653-1716).")


def slide_said(nz, ground):
    """The warning for a thing standing, once made, on a surface facing up only `nz`
    (under FloorZ): it slides (the module's docstring)."""
    what = "ground" if ground else "floor"
    tip = (f"It stands on {what} sloping {_degrees(nz):.1f} degrees, steeper than the "
           f"{_degrees(FLOOR_Z):.1f} a thing stands on (FloorZ): not OnWalkable "
           f"(PhysicsObj.cs:1232-1237), so with Gravity in its physics state the server gives "
           f"it gravity and no friction (:2072-2083, :2120-2122) and it slides down until the "
           f"slope levels out. Where it stops is not worked out.{AFTER_TIP}")
    return E.Said("It slides downhill.", tip)


def fall_said(f, ground, z):
    """(the warning, its kind) for a fall `f` from height `z` (`fall`), or (None, "")
    when it is FALL_LEAST or less and stands; `ground`: it ends on the ground of open
    land, not a floor."""
    glanced = "".join(f" On the way it meets {o.name} on its side and passes it."
                      for o in f.glanced)
    if f.why:
        if f.drop <= FALL_LEAST:
            return None, ""
        return E.Said("It falls.", f"Made at z {z:.2f}, it falls: where it ends is not worked "
                      f"out - {f.why}.{glanced}{FALL_TIP}{AFTER_TIP}"), FALLS
    steep = f.contact < FLOOR_Z
    on_creature = f.rest is not None and f.rest.creature
    if f.drop <= FALL_LEAST and not on_creature:
        return (slide_said(f.contact, ground), SLIDES) if steep else (None, "")
    down = f"Made at z {z:.2f}, it falls {f.drop:.2f} m"
    end = f", to z {z - f.drop:.2f}"
    if on_creature:
        if not steep:
            return E.Said("It lands on the creature below.", (
                f"{down} onto {f.rest.name}, a creature{end}: falling, a body lands on a "
                f"creature's sphere - it is passed only while stepping down "
                f"(Sphere.cs:317-320, 338-368) - and comes to rest on it (Transition.cs:"
                f"1027-1050).{glanced}{FALL_TIP}{AFTER_TIP}")), LANDS
        return E.Said("It falls onto the creature below.", (
            f"{down} onto the side of {f.rest.name}, a creature{end}, where its body slopes "
            f"{_degrees(f.contact):.1f} degrees: whether it rests there (Transition.cs:"
            f"1027-1050) or slides off is not worked out.{glanced}{FALL_TIP}{AFTER_TIP}")), FALLS
    if f.rest is not None:
        line, onto = "It falls onto the thing below.", f" onto {f.rest.name}"
    else:
        what = "ground" if ground else "floor"
        line, onto = f"It falls to the {what}.", f" to the {what}"
    slope = (f" There it slopes {_degrees(f.contact):.1f} degrees, too steep to stand on: it "
             f"slides on down." if steep else "")
    return E.Said(line, f"{down}{onto}{end}.{slope}{glanced}{FALL_TIP}{AFTER_TIP}"), FALLS


SLIDE_REACH, SMALL_REACH = 4.0, 2.0      # FindPlacementPos's adjustDist, and for a small sphere
SMALL_SPHERE, LEAST_STEP = 0.125, 0.48


def ring_spots(radius):
    """FindPlacementPos's search (Transition.cs:352-421), as offsets in the order
    tried: rings out to 4 m (2 m and half the rings for a first sphere under 0.125
    m), each step the sphere's radius (at least 0.48), each ring 2 * ceil(the
    radians walked) headings, evenly spaced from north (set_heading then
    get_vector_heading: (sin h, cos h, 0), AFrame.cs:154-216). [] when the
    search takes no step (4 m over the step is 1 or less)."""
    adjust_rad, fake = SLIDE_REACH, False
    if radius < SMALL_SPHERE:
        fake, adjust_rad = True, SMALL_REACH
    elif radius < LEAST_STEP:
        radius = LEAST_STEP
    steps = SLIDE_REACH / radius
    if fake:
        steps *= 0.5
    if steps <= 1.0:
        return []
    n = math.ceil(steps)
    per_dist = adjust_rad / n
    per_rad = math.pi * per_dist / radius
    out, total_dist, total_rad = [], 0.0, 0.0
    for _ in range(n):
        total_dist += per_dist
        total_rad += per_rad
        heads = math.ceil(total_rad) * 2
        angle = 360.0 / heads
        for j in range(heads):
            h = math.radians(angle * j)
            out.append((math.sin(h) * total_dist, math.cos(h) * total_dist, 0.0))
    return out


def _find_placement_pos(p):
    """Transition.FindPlacementPos (Transition.cs:335-424): where it stands now,
    else the first ring spot that is free. The offset is used as it is: placing,
    the contact plane and sliding normal are cleared before each try (AdjustOffset,
    :34-81, returns it unchanged)."""
    cur_cell, cur_origin = p.cell, tuple(p.origin)
    p.mode = PLACEMENT
    p.set_check(cur_cell, cur_cell.cell_id, cur_origin)
    if _validate_transition(p, _transitional_insert(p)) == OK:
        return True
    for off in ring_spots(p.local[0][3]):
        p.set_check(cur_cell, cur_cell.cell_id, cur_origin)
        if math.sqrt(off[0] * off[0] + off[1] * off[1]) < EPSILON:
            continue
        p.add_offset(off)
        if _validate_transition(p, _transitional_insert(p)) == OK:
            return True
    return False


def spheres_for(spheres, scale):
    """The transition's spheres (SetPosition, PhysicsObj.cs:1159-1162; InitSphere):
    the Setup's first two at the object's scale, or the dummy sphere unscaled."""
    s = 1.0 if scale is None else scale
    if not spheres:
        return [DUMMY]
    return [(x * s, y * s, z * s, r * s) for x, y, z, r in spheres[:MOST_SPHERES]]


def place(plan, cell, origin, rotation, spheres, scale=1.0, weenie_type=None, wcid=None,
          world=None, me=None, lift=True, step=0.0, slope=False, adjust=True):
    """The Verdict for a thing written at (cell, origin, rotation): `spheres` is its
    Setup's [(x, y, z, radius)] (empty for none), or None when its Setup is not
    known - then nothing is guessed. With a `world` (core/placeworld.py) of what
    already stands there, and `me` its own collision facts, the second phase runs
    too: the things in its way, and the search for a free spot. One the room itself
    refused everywhere within reach is tried once more LIFT higher (`lift`), to say
    whether that would do: his rat, refused standing 0.005 over a floor, was made
    0.05 over it (core/placeedit.py, STAND) - its body dips under its feet, the first
    phase lets a body that only touches a floor through (BSPNode.cs:309-324 returns
    `centerSolid` once a polygon is hit), and this one refuses it (BSPLeaf.cs:80-91,
    any polygon touched) - a room's floor, here or in a building. With phase B passed,
    the thing is then lowered onto the floor within `step` (its Setup's StepDownHeight
    times its scale; 0, none). `slope`: a generator's Specific row, which the server
    refuses on ground too steep before it tries anything else (core/placeland.py,
    `steep`). A thing outdoors, and on a landblock that is no dungeon and whose ground
    was read a thing in a building's room too, is core/placeland.py's (`covers`): the
    rooms there are checked with the land cells they open on to. `adjust` False skips
    the server's dungeon cell choice, which AddPhysicsObj makes once and a Scatter
    row's tries never make again (core/placescatter.py)."""
    from core import placeland              # it builds on this module
    if slope:
        refused = placeland.steep(plan, cell, origin)
        if refused is not None:
            return refused
    if wcid == E.LINK_SPOT:
        return Verdict(NOT_PLACED, why="a link spot: the server never puts it in the world")
    adj = E.adjust_cell(plan, origin) if adjust else None
    if adj is not None:
        cell = adj
    if not E.valid_cell(cell):
        return Verdict(NOT_MADE, why="the server never uses its cell number",
                       detail=f"Its cell number 0x{cell:08X} is not one the server makes "
                              f"anything in.")
    low = cell & 0xFFFF
    if low < E.INDOOR_FIRST:
        v = placeland.place_outdoors(plan, cell, origin, rotation, spheres, scale, weenie_type,
                                     world, me, step)
    else:
        if low == 0xFFFF:
            return Verdict(NOT_CHECKED, why="its cell is not a room",
                           detail=f"Cell 0x{cell:08X}: what the server does with it is not "
                                  f"worked out.")
        if cell not in plan.cells:
            return Verdict(NOT_CHECKED, why="its room would not read" if cell in plan.refused
                           else "its room is not in your dat",
                           detail=f"Cell 0x{cell:08X}: what the server does then is not worked "
                                  f"out.")
        if spheres is None:
            return Verdict(NOT_CHECKED, why="its model is not in your dat")
        local = spheres_for(spheres, scale)
        child = E.spawn_cell(plan, cell, tuple(origin), tuple(rotation), local[0][:3], adj)
        if child is None:
            return Verdict(NOT_MADE, why=WHY_NO_ROOM)
        if placeland.covers(plan, child):             # a building's room, or out of one
            v = placeland.place_outdoors(plan, child, origin, rotation, spheres, scale,
                                         weenie_type, world, me, step,
                                         room=plan.cells.get(child))
        elif (child & 0xFFFF) < E.INDOOR_FIRST:
            return Verdict(NOT_CHECKED, why="its body reaches outdoors",
                           detail="Its body's centre is in an outdoor cell, which is not checked "
                                  "yet.")
        elif weenie_type in (CORPSE, STORAGE):
            v = Verdict(MADE, child, tuple(origin))
            v.path = None
            return v
        else:
            v = _indoors(plan, child, origin, rotation, local, world, me, step)
    if (world is not None and lift and v.kind == NOT_MADE and v.blocker == WALL
            and v.why.startswith("no free spot")):
        up = (origin[0], origin[1], origin[2] + LIFT)
        again = place(plan, cell, up, rotation, spheres, scale, weenie_type, wcid, world, me,
                      lift=False, step=step)
        v.lift = again.kind in (MADE, MOVED, PASSED)
    return v


def _indoors(plan, child, origin, rotation, local, world, me, step):
    """The transition in a dungeon's rooms, from cell `child` (the module's docstring)."""
    p = _Path(plan, tuple(rotation), local, world, me)
    p.set_check(plan.cells[child], child, origin)
    v, placed, landed = None, None, None
    try:
        state = _insert_into_cell(p, p.cell)
        if state == OK:
            state = _check_other_cells(p, p.cell)
        state = _validate(p, state, True)
        if state != OK:
            v = Verdict(NOT_MADE, why=p.why or WHY_DEEP)
        elif world is not None:
            walled = tuple(p.origin)
            if not _find_placement_pos(p):
                v = Verdict(NOT_MADE, why=NO_FREE_SPOT.format(
                    reach=SMALL_REACH if p.local[0][3] < SMALL_SPHERE else SLIDE_REACH))
            else:
                placed = tuple(p.origin)
                if step > 0.0:
                    landed = _drop(p, step)
                if p.cell is None:                # ValidatePlacement (:489-490)
                    v = Verdict(NOT_MADE, why=WHY_DROPPED_OUT)
                    placed = None
                elif math.dist(placed, walled) > 0.0:
                    v = Verdict(PASSED, p.cell_id, tuple(p.origin),
                                math.dist(placed, tuple(origin)))
            if v is not None and p.blocked is not None:
                v.blocker, v.blocked_by = p.blocked
    except AceWouldFail as err:
        v = Verdict(NOT_CHECKED, why="the server would fail on its room",
                    detail=f"ACE's own code would stop with an error: {err}.")
    except Outdoors:
        v = Verdict(NOT_CHECKED, why="its body reaches outdoors",
                    detail="Its body reaches a portal to outside, which is not checked yet.")
    if v is None:
        end = tuple(p.origin)
        moved = math.dist(placed or end, tuple(origin))
        v = Verdict(MOVED if moved > 0.0 else MADE, p.cell_id, end, moved)
    if placed is not None and v.kind in (MADE, MOVED, PASSED):
        v.dropped = placed[2] - v.origin[2]
        v.no_floor = landed is False
        v.landed_on = p.rest.name if landed and p.rest is not None else ""
        v.contact = p.contact if landed else None      # no landing: none (Transition.cs:469-483)
    v.path = p
    return v
