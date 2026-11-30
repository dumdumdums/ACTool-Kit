"""The ground outdoors, and the server's placement check on open land: where ACE
makes a thing written outdoors, how far it lifts it out of the ground or slides it
past what is in its way, or why it makes nothing. No Qt; run on the Landblock
editor's worker with the indoor check (core/placephysics.py, core/placeworld.py),
whose `place` hands every outdoor spot to `place_outdoors` here.

Read line for line from ACEmulator/ACE @ aadedb3, Source/ACE.Server/ unless said.
A Position's numbers are singles in ACE; here they are doubles.

**The ground** (`Land`). The cell dat's 0xXXYYFFFF (core/dat/land.py) gives 9 x 9
heights and terrain words; vertex (x, y) stands at (24 x, 24 y, LandHeightTable[its
height]) - the table from the portal dat's region (Physics/Common/LandblockStruct.cs:
322-342; the table, LandDefs.cs:113-117). Each 24 m land cell is two triangles, cut
along the diagonal ConstructPolygons picks from the cell's place in the world
(LandblockStruct.cs:182-266): with gx, gy the cell's world coordinates (the
landblock's x and y times 8, plus the cell's), s = the low 32 bits of gy * (gx *
214614067 + 1813693831) - gx * 1109124029 - 1369149221, and s * 2.3283064e-10 (the
double ACE writes) under 0.5 cuts it SE to NW into (SW, SE, NW) and (NE, NW, SE),
else SW to NE into (SW, SE, NE) and (SW, NE, NW). `FSplitNESW` (:361-365) is another
formula nothing calls. A triangle's plane is `make_plane` (Physics/Polygon.cs:
210-232), the triangle under a point the first of the cell's two that holds it seen
from above, edges included (`point_in_poly2D` with Sidedness.Positive, Polygon.cs:
234-259; LandCell.find_terrain_poly, LandCell.cs:258-269), and the height on it
`set_height` (PlaneExtensions.cs:74-81). A land cell is numbered from a spot's x and
y alone: floor(x / 24) * 8 + floor(y / 24) + 1 (ACE.Entity/Position.cs:189-204, and
for the physics LandDefs.AdjustToOutside, LandDefs.cs:125-146) - outdoors the cell
written in the SQL does not count.

**Water.** A vertex is water when its terrain type, (word >> 2) & 0x1F, is 16 to 20
(WaterRunning to WaterDeepSea; SurfChar, LandblockStruct.cs:60-66). A land cell with
all four corners water is entirely water, with some partly (CalcCellWater, :127-150);
the landblock is entirely water when every cell is (CalcWater, :152-180). A thing
resting on the ground in water sinks: its first sphere's lowest point rests
`depth` under the triangle - 0.9 m in a cell entirely water, in a partly-water cell
0.45 m when the corner nearest the point is water, else 0.1 m (ObjCell.get_water_depth,
ObjCell.cs:473-485; calc_water_depth, LandblockStruct.cs:655-680: the corner by
whether x and y are past the cell's middle). On a landblock entirely water nothing
but a viewer or a missile is made on its land: Collided (LandCell.cs:52-57).

**Slope.** A generator's Specific row (a fixed spot, or one relative to the
generator) is refused before any physics when its spot, as written, is outdoors and
the triangle under it faces up less than FloorZ 0.66417 (steeper than about 48.4
degrees): `VerifyWalkableSlope` -> `Position.IsWalkable` (Entity/GeneratorProfile.cs:
346, 438-458; Entity/PositionExtensions.cs:306-317; PhysicsObj.cs:2861-2864). Not on
0x9EE5 (Northwatch Castle) or 0xF92F (Freebooter Keep) (:454-458). A plain landblock
instance and a row made at its generator (Spawn_Default) have no such test.

**The check itself** is the indoor one's transition (core/placephysics.py) with the
land cell answering for the terrain. What a land cell does when asked for
collisions (LandCell.FindCollisions, LandCell.cs:25-35), in order:

1. the terrain (`FindEnvCollisions`, :37-65): when the first sphere's lowest point
   (SpherePath.GlobalLowPoint, SpherePath.cs:118-119, 177) is over one of the cell's
   triangles, `ObjectInfo.ValidateWalkable` (ObjectInfo.cs:101-170): dist = the
   first sphere's centre less its radius, against the triangle's plane, plus the
   water depth. Over the ground (more than EPSILON): OK. Under it: lifted straight
   up until it rests, Adjusted - in every phase, the drop's own steps included. A
   step down's limit on the lift (:149-153: Collided when it would take back more
   than 1.1 times the step) is applied as read; on the ground alone it never binds, a
   step starting from a body resting on the ground or over it. A new object's state
   is Default, not OnWalkable (PhysicsObj.cs:1157, ObjectInfo.cs:41-49), so no slope
   stops the lift;
2. the building whose origin is in that cell (SortCell.FindCollisions, SortCell.cs:
   20-26), below;
3. the things whose shadows are in it (ObjCell.FindObjCollisions, ObjCell.cs:
   150-201): none in phase A (:157-158); the landblock's own fixed objects, its trees
   and rocks, and what was made before, as indoors (core/placeworld.py).

Which cells a body reaches (ObjCell.find_cell_list, ObjCell.cs:335-414, through
LandCell.add_all_outside_cells, LandCell.cs:82-118): for each sphere, the land cell
its centre is over and every neighbour whose edge it is within its radius of
(`check_add_cell_boundary`, :231-256) - across the landblock's edge too (`add_outside_
cell` works in the world's coordinates, :208-219) - and again for each land cell the
list holds as it is walked (LandCell.find_transit_cells, :277-281), the list kept for
the transition's whole life (CellArray.cs:31-38, Transition.cs:605-611). The check
cell then becomes the last of them whose triangles hold the first sphere's centre
(:368-384), unless a room does (below).

**Buildings** (Physics/Common/Landblock.cs:433-456, read only when HasObjects is
set, :43-56). Each building of the LandblockInfo is made from its model
(BuildingObj.makeBuilding, BuildingObj.cs:106-128), its first part placed at the
building's frame (`building.PartArray.Parts[0].Pos = position`, Landblock.cs:447-449)
- the origin as AdjustToOutside rounds it - and given to the one land cell holding
that origin (`cell.Building = building`, :450; the last of two in one cell). Nothing
puts it in any other cell (`Shell`, `attach`): a building reaching into a
neighbouring land cell is not in the way there unless the body also reaches its own
cell, and the picked thing's text says so (`UNMET`). A land cell asks its building
after the terrain (LandCell.FindCollisions, LandCell.cs:25-35): `find_building_
collisions` (BuildingObj.cs:39-52) sets BuildingCheck and asks its first part, which
with no physics BSP answers OK (PhysicsPart.cs:52-60) - such a building never blocks
- and else, once a sphere reaches the tree's root sphere (GfxObj.cs:73-91), the
tree: pushed out of while placing first (`placement_insert`), tested with no push
while placing (`find_collisions`, BSPTree.cs:131-157), stepped down onto (:158-159,
323-358) - core/placephysics.py's walkers, at scale 1. Under BuildingCheck a centre
in a solid leaf counts only while no room is in the cell list (`clearCell =
!HitsInteriorCell`, BSPTree.cs:143-153, 253-255; Polygon.cs:116-126).
HitsInteriorCell is cleared at each CheckOtherCells (Transition.cs:155), set when
the list starts in a room or gathers one (ObjCell.cs:342-347, 378-381; EnvCell.cs:
139-140) and kept between them, so the first insert into the land cell counts the
centre. Building shells are closed solids with their rooms inside the solid (a real dat: 84-89% of rooms, as ACE's walk answers): a thing written with an outdoor cell
inside a building's walls is pushed out of them or refused ("it is inside a
building's walls"), and taken into a room only where the walk finds no solid. A
building whose model the dat lacks is "Not checked" when a body reaches its cell
(ACE's makeBuilding returns null for it and init_buildings would fail, Landblock.cs:
440-445).

**Its rooms.** A land cell in the list adds, for each portal of its building whose
other portal is not 0xFFFF, the room it leads to when a sphere is not wholly outside
that room's cell BSP (`find_building_transit_cells`, BuildingObj.cs:54-61;
EnvCell.check_building_transit, EnvCell.cs:128-144; the room by its low id on this
landblock, BldPortal.cs:27-32). A room in the list adds the cells it lists as
visible that a sphere reaches, and, when a sphere is within its radius of a portal
to outside, the land cells as above (EnvCell.find_transit_cells, EnvCell.cs:
311-370). The check cell becomes a room holding the first sphere's centre at once
(ObjCell.cs:365-385); listed from a room with no room holding the centre, the cells
it does not list as visible are let go, land cells too (:387-413). A room asks its
walls and floors and the things in it as a dungeon's does (EnvCell.cs:83-113,
core/placephysics.py). So a thing whose centre is taken into a building's room is
made in that room, and one written in a room - on a landblock that is no dungeon,
its ground read - is checked there with the land cells its body opens on to:
core/placephysics.py's `place` hands it here (`covers`). A dungeon's rooms keep that
module's own check.

**The phases** as indoors (Transition.cs:426-491): A, the cell from the origin
(`AdjustPosition`, PhysicsObj.cs:239-243), three inserts and `ValidatePlacement`
(:934-953) - outdoors a thing written under the ground is lifted onto it, never
refused; B, `FindPlacementPos` (:336-424), the same spot then the rings out to 4 m,
each spot horizontal (a ring spot over the ground hangs until the drop, one under
it is lifted); the drop (:449-491, `StepDown` :708-740) within the Setup's
StepDownHeight times its scale - a thing written higher than that over the ground
stays in the air, and nothing is said of it. The drop
lands on the landblock's own objects, its trees and rocks and what was made before
as indoors (core/placephysics.py, "Landing on things"), a land cell asking its things
once the ground and its building are OK; where a step lands, the Placement pass ACE
runs (:728-737) tests the ground, a building's walls with no push, a room's walls and
the things in the way. The contact plane is cleared before each try of the search, as
ACE clears it: kept from a try that was lifted and then blocked, it would let a later
spot hanging in the air count as landed.

**The landblock's edge**. A body reaching the next landblock is
tested against that landblock's ground and things, which are not read, and a thing
the server moves onto it is refused (`entering_world && CurPos.Landblock !=
pos.Landblock`, PhysicsObj.cs:1314-1325). So a thing whose spot is past the edge,
or whose body - where written, or at a spot the search for a free spot tries - reaches
over it, is said "Not checked: near the landblock's edge" (`NearEdge`). A thing
made where it stands within its own reach of the edge is checked: nothing over the
edge is asked about then. A thing of the next landblock reaching over the edge
into this one is not looked at.

**Trees and rocks**. The landblock's scenery,
grown by the server when it builds the landblock (Physics/Common/Landblock.cs:182-288,
479-524), is worked out by core/placescenery.py as `attach` gives the plan its
ground (`land.scenery`), from the region's scene types and terrain kinds
(`read_heights` reads them with the heights, core/dat/land.py) and the Scenes they
name; each tree or rock is a Static thing in the land cells its shadow reaches
(core/placeworld.py, `scenery_statics`), named "a tree or rock" when in the way. When
they cannot be worked out (`land.scenery_why`: the dat lacks a piece, or ACE would
fail), a thing whose check asks a land cell for the things in it - the second phase,
the search for a free spot, and the drop after them - is "Not checked"
(`SceneryUnknown`); the first phase never asks, and keeps its answer.

**Not modelled** near a building: a weenie with a physics BSP made outdoors is listed
in the land cells its box covers alone, not in the building's rooms its parts would
reach (LandCell.find_transit_cells for parts, LandCell.cs:271-275, EnvCell.cs:
146-192); and one with a physics BSP made in a room has its shadow followed through
the rooms alone, not out of a doorway (core/placeworld.py).
"""
import math
import struct

from core import placeedit as E
from core import placephysics as PP
from core.dat import cells as C
from core.dat import land as L

BLOCK, CELL = 192.0, 24.0
SIDE = 8                                 # land cells a side
VERTS = 9                                # vertices a side
SPLIT_SCALE = 2.3283064e-10              # LandblockStruct.cs:221, the double ACE multiplies by
WATER_TYPES = frozenset(range(16, 21))   # SurfChar: WaterRunning .. WaterDeepSea
NOT_WATER, PARTLY_WATER, ALL_WATER = 0, 1, 2
FLOOR_Z = C.FLOOR_Z                      # PhysicsGlobals.FloorZ
SLOPE_EXEMPT = frozenset((0x9EE5, 0xF92F))   # GeneratorProfile.cs:454-458


def _single(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


FULL_DEPTH = _single(0.89999998)         # ObjCell.cs:479
WET_DEPTH = _single(0.44999999)          # LandblockStruct.cs:677
DRY_DEPTH = _single(0.1)                 # LandblockStruct.cs:679

WHY_EDGE = "near the landblock's edge"
WHY_IN_BUILDING = "it is inside a building's walls"
WHY_NO_BUILDING = "a building near it is not in your dat"
BUILDING = "a building"                  # what is in the way, when a building's walls are
WHY_ALL_WATER = "the whole landblock is water"
WHY_STEEP = "the ground there is too steep"
WHY_NO_GROUND = "its ground is not in your dat"
WHY_NO_SCENERY = "the landblock's trees and rocks could not be worked out"
FIXED_LAND = "a fixed object of the landblock"
SCENERY = "a tree or rock"               # what is in the way, when the landblock's scenery is


class NearEdge(Exception):
    """A body reaching over the landblock's edge: not checked (the module's docstring)."""


class BuildingMissing(Exception):
    """A body reaching the land cell of a building whose model the dat lacks."""


class SceneryUnknown(Exception):
    """A land cell asked for its things while the landblock's trees and rocks are not
    known (the module's docstring, "Trees and rocks")."""


# ---- the ground -------------------------------------------------------------
def split_sw_ne(gx, gy):
    """Whether the land cell at world cell coordinates (gx, gy) is cut SW to NE
    (LandblockStruct.ConstructPolygons, :182-266, the module's docstring)."""
    s = (gy * (gx * 214614067 + 1813693831) - gx * 1109124029 - 1369149221) & 0xFFFFFFFF
    return not s * SPLIT_SCALE < 0.5


def in_triangle_2d(verts, x, y):
    """Polygon.point_in_poly2D with Sidedness.Positive (Polygon.cs:234-259): the
    edges walked from the first vertex to the last and back down, a point on the
    left of any (a positive cross) is outside; on an edge it is inside."""
    prev = verts[0]
    for i in range(len(verts) - 1, -1, -1):
        v = verts[i]
        dx, dy = v[0] - prev[0], v[1] - prev[1]
        if dy * v[0] - dx * v[1] + dx * y - dy * x > 0.0:
            return False
        prev = v
    return True


def outside(x, y):
    """LandDefs.AdjustToOutside's rounding (LandDefs.cs:131-134): a coordinate within
    EPSILON of 0 is 0, so a spot a hair west or south of the landblock is on it."""
    return (0.0 if abs(x) < PP.EPSILON else x, 0.0 if abs(y) < PP.EPSILON else y)


class LandCell:
    """One of a landblock's 64 land cells: its id (0xXXYY0001-0xXXYY0040), its two
    triangles in the order ACE makes them (`polys`, placephysics.Poly), whether it is
    cut SW to NE, its water, and the building given to it (`building`, a Shell, or
    None)."""
    __slots__ = ("cell_id", "index", "cx", "cy", "polys", "sw_ne", "water", "building")

    def poly_at(self, x, y):
        """LandCell.find_terrain_poly: the first triangle holding (x, y), or None."""
        for poly in self.polys:
            if in_triangle_2d(poly.verts, x, y):
                return poly
        return None


class Land:
    """A landblock's ground from its terrain file (core/dat/land.CellLandblock) and
    the region's height table: `z` the 81 vertex heights, `cells` the 64 LandCells
    by index (x * 8 + y, the cell id's low word less 1), `water` the landblock's
    WaterType, `has_objects` the terrain file's flag (the physics reads the
    LandblockInfo only when it is set)."""

    def __init__(self, landblock, terrain, table):
        self.landblock = landblock
        self.terrain = list(terrain.terrain)
        self.heights = list(terrain.heights)
        self.has_objects = terrain.has_objects
        self.z = [table[h] for h in self.heights]
        gx0, gy0 = (landblock >> 8) * SIDE, (landblock & 0xFF) * SIDE
        self.cells = []
        wet_somewhere, all_full = False, True
        for cx in range(SIDE):
            for cy in range(SIDE):
                c = LandCell()
                c.index, c.cx, c.cy = cx * SIDE + cy, cx, cy
                c.cell_id = (landblock << 16) | (c.index + 1)
                sw, se = self.vertex(cx, cy), self.vertex(cx + 1, cy)
                ne, nw = self.vertex(cx + 1, cy + 1), self.vertex(cx, cy + 1)
                c.sw_ne = split_sw_ne(gx0 + cx, gy0 + cy)
                tris = ([(sw, se, ne), (sw, ne, nw)] if c.sw_ne
                        else [(sw, se, nw), (ne, nw, se)])
                c.polys = [PP.Poly(list(t)) for t in tris]
                corners = [self.is_water(vx, vy) for vx in (cx, cx + 1) for vy in (cy, cy + 1)]
                c.water = (ALL_WATER if all(corners) else PARTLY_WATER if any(corners)
                           else NOT_WATER)
                wet_somewhere = wet_somewhere or c.water != NOT_WATER
                all_full = all_full and c.water == ALL_WATER
                c.building = None
                self.cells.append(c)
        self.water = (NOT_WATER if not wet_somewhere else ALL_WATER if all_full
                      else PARTLY_WATER)
        self.shells = []                 # the buildings a land cell holds, in the dat's order
        self.scenery, self.scenery_why = [], ""      # its trees and rocks (`attach`)

    def vertex(self, vx, vy):
        i = vx * VERTS + vy
        return (vx * CELL, vy * CELL, self.z[i])

    def is_water(self, vx, vy):
        return (self.terrain[vx * VERTS + vy] >> 2 & 0x1F) in WATER_TYPES

    def is_road(self, vx, vy):
        return bool(self.terrain[vx * VERTS + vy] & 0x3)

    def cell_at(self, x, y):
        """The land cell a spot inside the landblock is numbered into
        (Position.SetLandCell): None outside 0 to 192."""
        if not (0.0 <= x < BLOCK and 0.0 <= y < BLOCK):
            return None
        return self.cells[int(x // CELL) * SIDE + int(y // CELL)]

    def poly_at(self, x, y):
        c = self.cell_at(x, y)
        return None if c is None else c.poly_at(x, y)

    def height_at(self, x, y):
        """The ground's height at (x, y) (Position.GetTerrainZ, PositionExtensions.cs:
        283-299), or None off the landblock."""
        poly = self.poly_at(x, y)
        if poly is None or abs(poly.normal[2]) <= PP.EPSILON:
            return None
        n, d = poly.normal, poly.d
        return -(y * n[1] + x * n[0] + d) / n[2]

    def walkable(self, x, y):
        """Position.IsWalkable outdoors (PositionExtensions.cs:306-317): the triangle
        under the spot faces up at least FloorZ."""
        poly = self.poly_at(x, y)
        return poly is not None and poly.normal[2] >= FLOOR_Z

    def water_depth(self, cell, x, y):
        """ObjCell.get_water_depth (ObjCell.cs:473-485) for a point in `cell`."""
        if cell.water == NOT_WATER:
            return 0.0
        if cell.water == ALL_WATER:
            return FULL_DEPTH
        i = cell.cx * VERTS + cell.cy
        if x % CELL >= 12.0:
            i += VERTS
        if y % CELL >= 12.0:
            i += 1
        return WET_DEPTH if (self.terrain[i] >> 2 & 0x1F) in WATER_TYPES else DRY_DEPTH


def read_heights(portal_dat):
    """The region's LandDefs from a portal dat (core/dat/land.py), or the reason it
    could not be read, as text. Its `region` is the region read as far as its terrain
    kinds (`read_region`), for the trees and rocks - None, `region_why` saying why, when
    only the heights would read."""
    blob = portal_dat.read(L.REGION_ID)
    if blob is None:
        return f"your portal dat has no region (0x{L.REGION_ID:08X})"
    try:
        defs = L.read_land_defs(blob)
    except L.LandError as err:
        return f"its region would not read: {err}"
    try:
        defs.region = L.read_region(blob)
    except L.LandError as err:
        defs.region_why = f"the region's scenes and terrain kinds would not read: {err}"
    return defs


class Shell:
    """One building of the LandblockInfo as the server's physics makes it (the
    module's docstring, "Buildings"): `index` in the LandblockInfo's list, its
    `model`, `origin` (rounded as AdjustToOutside rounds it) and `rotation` - its
    first part's frame - its `portals` as the dat has them, the land cell holding it
    (`cell_id`), and its first part's model (`gfx`, a placeworld.Gfx, or None for a
    part with none); `known` is False when the dat lacks the model. In a line it is
    "a building", its model's id in the tip (Verdict reads `static`, `shape.did`)."""
    __slots__ = ("index", "model", "origin", "rotation", "portals", "cell_id", "gfx", "known")
    static = True

    @property
    def shape(self):
        return self

    @property
    def did(self):
        return self.model


def _shell_of(index, model, origin, rotation, portals, cell_id, shapes):
    b = Shell()
    b.index, b.model, b.origin, b.rotation = index, model, tuple(origin), tuple(rotation)
    b.portals, b.cell_id = list(portals), cell_id
    sh = shapes.shape(model)                # placeworld.Shapes: a 0x01 model or a 0x02 Setup
    b.known = sh is not None
    b.gfx = sh.parts[0] if sh is not None and sh.parts else None    # PartArray.Parts[0]
    return b


def attach(plan, cell_dat, defs, shapes, counts=None):
    """Give `plan` (core/dat/cells.Plan) its ground: `plan.land`, a Land, from the
    landblock's terrain file and `defs` (`read_heights`'s answer), each building of
    the LandblockInfo a Shell (its model from `shapes`, a placeworld.Shapes) given to
    the one land cell holding its origin (Physics/Common/Landblock.cs:433-456; a
    second in the same cell takes its place, :450), and only when the terrain file's
    HasObjects is set (:43-56); then its trees and rocks (core/placescenery.py,
    `grow`: `land.scenery`, or none and `land.scenery_why`), the Scenes and their models
    read through `shapes` (`counts`, a dict, given grow's tally). Else `plan.land_why`
    says why not. Returns the plan."""
    lb = plan.landblock
    plan.land, plan.land_why = None, ""
    if isinstance(defs, str):
        plan.land_why = defs
        return plan
    blob = cell_dat.read((lb << 16) | L.TERRAIN)
    if blob is None:
        plan.land_why = f"your cell dat has no 0x{lb:04X}FFFF"
        return plan
    try:
        t = L.read_cell_landblock(blob)
    except L.LandError as err:
        plan.land_why = str(err)
        return plan
    land = Land(lb, t, defs.heights)
    land.road_width = defs.road_width
    if land.has_objects:
        for k, (model, origin, rotation, portals) in enumerate(
                getattr(plan, "buildings", ()) or ()):
            x, y = outside(origin[0], origin[1])
            c = land.cell_at(x, y)
            if c is not None:                 # one off the landblock is skipped (:443-444)
                c.building = _shell_of(k, model, (x, y, origin[2]), rotation, portals,
                                       c.cell_id, shapes)
        land.shells = sorted((c.building for c in land.cells if c.building is not None),
                             key=lambda b: b.index)
    from core import placescenery                  # it builds on this module
    land.scenery, land.scenery_why = placescenery.grow(land, defs.region, shapes, counts)
    if land.scenery_why and defs.region is None:
        land.scenery_why = defs.region_why or land.scenery_why
    plan.land = land
    return plan


def building_outlines(plan, read_model):
    """[[(x, y)...]] - each building of the plan's LandblockInfo seen from above: the
    outline round its model's corners (core/dat/footprint.py's hull), at its frame.
    `read_model(id)` gives a model's corners [(x, y, z)], or None when the dat lacks
    it; such a building is drawn as a small square at its origin."""
    from core.dat import footprint
    out = []
    for model, origin, rotation, _portals in getattr(plan, "buildings", ()) or ():
        pts = read_model(model)
        if not pts:
            ox, oy = origin[0], origin[1]
            out.append([(ox - 2, oy - 2), (ox + 2, oy - 2), (ox + 2, oy + 2), (ox - 2, oy + 2)])
            continue
        flat = []
        for p in pts:
            q = C.rotate(rotation, p)
            flat.append((origin[0] + q[0], origin[1] + q[1]))
        out.append(footprint.hull(flat))
    return out


# ---- the ground as the Landblock editor's map draws it ---------------------------
GRASS_RGB, WATER_RGB = (86, 120, 64), (44, 92, 156)
LIGHT = (-1.0 / math.sqrt(3.96), 1.0 / math.sqrt(3.96), 1.4 / math.sqrt(3.96))   # from the north-west


def ground_picture(land):
    """What the map draws of the ground: ([(three (x, y) corners, (r, g, b))] - each of the 128 triangles, lit from
    the north-west, lighter the higher it stands, blue by how many of its corners are
    water - and [((x1, y1), (x2, y2))], the road between neighbouring road vertices
    (a lone one a segment of no length), and the road's width (the region's
    RoadWidth)."""
    lo, hi = min(land.z), max(land.z)
    span = hi - lo if hi > lo else 1.0
    tris = []
    for c in land.cells:
        for poly in c.polys:
            verts = poly.verts
            wet = sum(land.is_water(round(v[0] / CELL), round(v[1] / CELL)) for v in verts) / 3.0
            n = poly.normal
            lit = 0.4 + 0.6 * max(0.0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2])
            tint = 0.75 + 0.5 * ((sum(v[2] for v in verts) / 3.0 - lo) / span)
            rgb = tuple(max(0, min(255, int((g * (1.0 - wet) + w * wet) * lit * tint)))
                        for g, w in zip(GRASS_RGB, WATER_RGB))
            tris.append(([(v[0], v[1]) for v in verts], rgb))
    roads = []
    for vx in range(VERTS):
        for vy in range(VERTS):
            if not land.is_road(vx, vy):
                continue
            here = (vx * CELL, vy * CELL)
            for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
                ox, oy = vx + dx, vy + dy
                if not (0 <= ox < VERTS and 0 <= oy < VERTS) or not land.is_road(ox, oy):
                    continue
                if dx and dy and (land.is_road(vx + dx, vy) or land.is_road(vx, vy + dy)):
                    continue                     # a corner the straight pieces already turn
                roads.append((here, (ox * CELL, oy * CELL)))
            if not any(land.is_road(vx + a, vy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)
                       if (a or b) and 0 <= vx + a < VERTS and 0 <= vy + b < VERTS):
                roads.append((here, here))       # a road vertex alone: a dot
    return tris, roads, getattr(land, "road_width", 5.0)


def steep(plan, cell, origin):
    """The Verdict VerifyWalkableSlope gives a generator's Specific row written at
    (cell, origin) when it refuses it (the module's docstring), else None: only
    outdoors, as written - before the server's dungeon cell choice
    (GeneratorProfile.cs:346 runs before EnterWorld) - and only off the two exempt
    landblocks. Nothing is said when the ground was not read."""
    land = getattr(plan, "land", None)
    lb = (cell >> 16) & 0xFFFF
    if land is None or land.landblock != lb or (cell & 0xFFFF) >= E.INDOOR_FIRST:
        return None
    if lb in SLOPE_EXEMPT:
        return None
    poly = land.poly_at(origin[0], origin[1])
    if poly is None or poly.normal[2] >= FLOOR_Z:
        return None                     # off the landblock: VerifyLandblock's, before this
    deg = math.degrees(math.acos(max(-1.0, min(1.0, poly.normal[2]))))
    return _said(PP.Verdict(PP.NOT_MADE, why=WHY_STEEP, detail=(
        f"A generator's row at a fixed spot outdoors is made only where the ground slopes "
        f"about 48 degrees or less; here it slopes {deg:.1f} (VerifyWalkableSlope).")))


# ---- the transition on open land and in a building's rooms -------------------
class _Path:
    """What ACE's SpherePath and CellArray hold for one placement here - the fields
    core/placeworld.py's `World.collide` reads (`glob`, `me`) and core/placephysics.py's
    room walkers read and set (`mode`, `why`, `blocked`, `contact`, `step_amt`,
    `walk_interp`) named as the indoor path's. The cell list holds land cells and
    rooms together (`array`, `order`); `hits_interior` is SpherePath.HitsInteriorCell
    (the module's docstring, "Buildings")."""
    __slots__ = ("plan", "land", "rotation", "local", "glob", "origin", "cell", "cell_id",
                 "order", "array", "why", "mode", "world", "me", "blocked", "touched",
                 "contact", "low_local", "hits_interior", "stepping", "step_amt",
                 "walk_interp", "rest", "falling", "skip", "glance")

    def __init__(self, plan, land, rotation, local, world=None, me=None):
        self.plan, self.land, self.rotation, self.local = plan, land, rotation, local
        x, y, z, r = local[0]
        self.low_local = (x, y, z - r)            # SpherePath.LocalLowPoint
        self.order, self.array = [], {}
        self.why, self.mode = "", PP.INITIAL
        self.world, self.me = world, me
        self.blocked = None
        self.touched = set()
        self.contact = None
        self.hits_interior = False                # a new SpherePath's (Transition.cs:604-611)
        self.stepping, self.step_amt, self.walk_interp = False, 0.0, 1.0
        self.rest = None                          # the thing its contact plane is from, or None
        self.falling, self.skip, self.glance = False, set(), None   # as indoors (PP._Path)

    def set_check(self, cell, origin):
        self.cell = cell
        self.cell_id = cell.cell_id if cell is not None else None
        self.origin = list(origin)
        self.glob = []
        for x, y, z, r in self.local:
            off = C.rotate(self.rotation, (x, y, z))
            self.glob.append([origin[0] + off[0], origin[1] + off[1], origin[2] + off[2], r])

    def low(self):
        """SpherePath.GlobalLowPoint: the first sphere's lowest point, turned with the
        thing."""
        off = C.rotate(self.rotation, self.low_local)
        return (self.origin[0] + off[0], self.origin[1] + off[1], self.origin[2] + off[2])

    def add_offset(self, off):
        for v in [self.origin] + self.glob:
            v[0] += off[0]
            v[1] += off[1]
            v[2] += off[2]

    def add_cell(self, cell):
        if cell.cell_id not in self.array:
            self.array[cell.cell_id] = cell
            self.order.append(cell.cell_id)
            self.touched.add(cell.cell_id)


def _is_land(cell):
    return isinstance(cell, LandCell)


def covers(plan, cell):
    """Whether a thing written in a room, that the server puts in `cell` (after
    AdjustPosition: that room, one it lists as visible, or outdoors when it is seen
    from outside), is checked here: only on a landblock that is no dungeon - the room a
    building's - whose ground was read. A dungeon's rooms keep core/placephysics.py's
    check, and so does every room where the ground is not read. (A thing written
    outdoors is always this module's: `place_outdoors`.)"""
    land = getattr(plan, "land", None)
    return (land is not None and land.landblock == (cell >> 16) & 0xFFFF
            and not getattr(plan, "dungeon", False))


def _reach(x, y, r):
    """(cell x, cell y) of the land cells one sphere at (x, y) of radius r is listed
    in, in the order ACE adds them, relative to this landblock's (0, 0) - outside 0 to
    7 when off it: its own cell, then each neighbour whose edge it is within r of
    (add_all_outside_cells for one sphere, LandCell.cs:91-107;
    check_add_cell_boundary, :231-256)."""
    cx, cy = math.floor(x / CELL), math.floor(y / CELL)
    px, py = x - cx * CELL, y - cy * CELL
    out = [(cx, cy)]
    hi = CELL - r
    if px > hi:
        out.append((cx + 1, cy))
        if py > hi:
            out.append((cx + 1, cy + 1))
        if py < r:
            out.append((cx + 1, cy - 1))
    if px < r:
        out.append((cx - 1, cy))
        if py > hi:
            out.append((cx - 1, cy + 1))
        if py < r:
            out.append((cx - 1, cy - 1))
    if py > hi:
        out.append((cx, cy + 1))
    if py < r:
        out.append((cx, cy - 1))
    return out


def _add_outside(p):
    """LandCell.add_all_outside_cells (LandCell.cs:82-118): the land cells every
    sphere reaches (`_reach`); NearEdge when one of them is off this landblock."""
    land = p.land
    for g in p.glob:
        for a, b in _reach(g[0], g[1], g[3]):    # a centre off it: its own cell is off too
            if not (0 <= a < SIDE and 0 <= b < SIDE):
                raise NearEdge()
            p.add_cell(land.cells[a * SIDE + b])


def _building_transit(p, b):
    """BuildingObj.find_building_transit_cells (BuildingObj.cs:54-61) and
    EnvCell.check_building_transit (EnvCell.cs:128-144): each room a portal of the
    building leads to that a sphere is not wholly outside of."""
    for _flags, other_cell, other_portal, _stabs in b.portals:
        room = p.plan.cells.get((p.land.landblock << 16) | other_cell)
        if room is None or other_portal == 0xFFFF:
            continue
        for g in p.glob:
            if PP.in_cell_sphere(room.bsp, PP._to_cell(room, g), g[3]) != PP.OUTSIDE:
                p.hits_interior = True
                p.add_cell(room)


def _room_transit(p, room):
    """EnvCell.find_transit_cells (EnvCell.cs:311-370) here: the rooms it lists as
    visible that a sphere reaches, and, when a sphere is within its radius of a
    portal to outside, the land cells (core/placephysics.py's `_transit` stops there
    instead, for a dungeon). True when the land cells are to be added."""
    out = False
    for _flags, poly, other, _other_portal in room.portals:
        if other == PP.OUTSIDE_PORTAL:
            n, d = PP.solid_of(room).portal_plane(poly)
            for g in p.glob:
                rad = g[3] + PP.EPSILON
                dist = PP._dot(PP._to_cell(room, g), n) + d
                if -rad < dist < rad:
                    out = True
                    break
            continue
        oc = PP._visible(p.plan, room, other)
        if oc is None:
            continue                  # ACE adds the id with no cell: nothing collides with it
        for g in p.glob:
            if PP.in_cell_sphere(oc.bsp, PP._to_cell(oc, g), g[3]) != PP.OUTSIDE:
                p.add_cell(oc)
                break
    return out


def _find_cell_list(p):
    """ObjCell.find_cell_list (ObjCell.cs:335-414) from the check cell, a land cell or
    a room: the cells every sphere reaches, added to what the transition gathered
    before, walked as the list grows; then the room holding the first sphere's
    centre, else the last land cell holding it, else None - from a room, the cells
    it does not list as visible let go first (the module's docstring)."""
    indoors = not _is_land(p.cell)
    if indoors:
        p.hits_interior = True
        p.add_cell(p.cell)
    else:
        _add_outside(p)
    added = not indoors
    i = 0
    while i < len(p.order):                  # it grows as it is walked
        cell = p.array[p.order[i]]
        if _is_land(cell):
            if not added:                    # the same cells each time: once is enough
                _add_outside(p)
                added = True
            if cell.building is not None:
                _building_transit(p, cell.building)
        elif _room_transit(p, cell) and not added:
            _add_outside(p)
            added = True
        i += 1
    centre = p.glob[0]
    found = None
    for cid in p.order:
        cell = p.array[cid]
        if _is_land(cell):
            if cell.poly_at(centre[0], centre[1]) is not None:
                found = cell
        elif E.in_cell(cell, centre):
            p.hits_interior = True
            return cell                      # a room: at once, before the letting go below
    if indoors:
        keep = set(v for v in p.cell.visible if p.plan.cells.get(v) is not None)
        for cid in list(p.order):
            if cid != p.cell.cell_id and cid not in keep:
                del p.array[cid]
                p.order.remove(cid)
    return found


def _terrain(p, cell):
    """LandCell.FindEnvCollisions (LandCell.cs:37-65) with ObjectInfo.ValidateWalkable
    (ObjectInfo.cs:101-170) for a thing that is no viewer, in the Default state;
    stepping down, a lift that would take back more than the step is Collided
    (:149-153)."""
    lx, ly, _lz = p.low()
    poly = cell.poly_at(lx, ly)
    if poly is None:
        return PP.OK
    if p.land.water == ALL_WATER:
        p.why = WHY_ALL_WATER
        return PP.COLLIDED
    depth = p.land.water_depth(cell, lx, ly)
    c = p.glob[0]
    n, d = poly.normal, poly.d
    dist = c[0] * n[0] + c[1] * n[1] + (c[2] - c[3]) * n[2] + d + depth
    if dist >= -PP.EPSILON:
        if dist > PP.EPSILON:
            return PP.OK
        p.rest = None                             # the ground under it, not a thing
        p.contact = n[2]                          # SetContactPlane
        return PP.OK
    zdist = dist / n[2]
    p.contact, p.rest = n[2], None
    if p.stepping:
        interp = (1.0 + zdist / (p.step_amt * p.walk_interp)) * p.walk_interp
        if interp >= p.walk_interp or interp < -0.1:
            return PP.COLLIDED
        p.walk_interp = interp
    p.add_offset((0.0, 0.0, -zdist))
    return PP.ADJUSTED


def _shell(p, b):
    """SortCell.FindCollisions -> BuildingObj.find_building_collisions (SortCell.cs:
    20-26, BuildingObj.cs:39-52; the module's docstring, "Buildings"): the building's
    first part, its physics tree asked as a room's is, BuildingCheck making a centre
    in a solid leaf count only while no room is in the cell list."""
    if not b.known:
        raise BuildingMissing(b)
    g = b.gfx
    if g is None or g.solid is None:
        return PP.OK                                       # PhysicsPart.cs:54-59
    ps = g.physics_sphere
    if ps is None:
        raise PP.AceWouldFail("a building's physics tree has no root sphere")
    for s in p.glob:                                       # GfxObj.cs:77-83
        c = PP._to_cell(b, s)
        dx, dy, dz = ps[0] - c[0], ps[1] - c[1], ps[2] - c[2]
        radsum = ps[3] + s[3]
        if dx * dx + dy * dy + dz * dz - radsum * radsum < PP.EPSILON:
            break
    else:
        return PP.OK
    clear = not p.hits_interior
    if p.mode == PP.INITIAL:
        state = PP._placement_insert(p, b, g.solid, clear)
        if state != PP.OK:
            p.why = WHY_IN_BUILDING
        return state
    if p.mode == PP.TRANSITION:
        return PP._step_sphere_down(p, b, g.solid)
    for s in p.glob:
        if PP.solid(g.solid, g.solid.tree, PP._to_cell(b, s), s[3], clear):
            p.blocked = p.blocked or (BUILDING, b)
            return PP.COLLIDED
    return PP.OK


def _find_collisions(p, cell):
    """LandCell.FindCollisions (LandCell.cs:25-35): the terrain, the building, then the
    things - none while placing first (ObjCell.cs:157-158); placing, the first in the
    way, and stepping down, the first it lands on or that stops it, as in a room
    (core/placephysics.py's `_things`). A room: EnvCell.FindCollisions, as a dungeon's
    (core/placephysics.py)."""
    if not _is_land(cell):
        return PP._find_collisions(p, cell)
    state = _terrain(p, cell)
    if state != PP.OK:
        return state
    if cell.building is not None:
        state = _shell(p, cell.building)
        if state != PP.OK:
            return state
    if p.mode == PP.INITIAL or p.world is None:
        return PP.OK
    if p.land.scenery_why:
        raise SceneryUnknown()
    return PP._things(p, cell)


def _insert_into_cell(p, cell, attempts=PP.INSERTS):
    """Transition.InsertIntoCell (Transition.cs:660-688)."""
    if cell is None:
        return PP.COLLIDED
    state = PP.OK
    for _ in range(attempts):
        state = _find_collisions(p, cell)
        if state in (PP.OK, PP.COLLIDED):
            return state
    return state


def _check_other_cells(p, current):
    """Transition.CheckOtherCells (Transition.cs:150-204): HitsInteriorCell cleared,
    the cells listed, each but the current one asked; the check cell becomes the
    one holding the centre - none, stepping down, is Collided; else no check cell."""
    p.hits_interior = False
    new = _find_cell_list(p)
    for cid in list(p.order):
        cell = p.array.get(cid)
        if cell is None or cell is current:
            continue
        state = _find_collisions(p, cell)
        if state in (PP.COLLIDED, PP.ADJUSTED, PP.SLID):
            return state
    p.cell = new
    if new is not None:
        p.cell_id = new.cell_id
        return PP.OK
    if p.stepping:
        return PP.COLLIDED
    p.why = PP.WHY_PUSHED_OUT                  # SetCheckPos(checkPos, null)
    return PP.OK


def _placement_insert_once(p):
    """Transition.PlacementInsert (Transition.cs:696-706)."""
    if p.cell is None:
        return PP.COLLIDED
    state = _insert_into_cell(p, p.cell)
    if state == PP.OK:
        state = _check_other_cells(p, p.cell)
    return state


def _validate(p, state, adjust):
    """Transition.ValidatePlacement (Transition.cs:934-953)."""
    if p.cell is None:
        return PP.COLLIDED
    if state in (PP.ADJUSTED, PP.SLID):
        if adjust:
            return _validate(p, _placement_insert_once(p), False)
        p.why = p.why or PP.WHY_TWICE
    return state


def _transitional_insert(p, attempts=PP.INSERTS):
    """Transition.TransitionalInsert while placing (Transition.cs:776-930): as
    indoors, an Adjusted - the ground lifting the body, or a floor stepped onto -
    tries again, and an OK returns at once."""
    if p.cell is None:
        return PP.OK
    state = PP.OK
    for _ in range(attempts):
        state = _insert_into_cell(p, p.cell, attempts)
        if state == PP.OK:
            state = _check_other_cells(p, p.cell)
            if state == PP.COLLIDED:
                return state
        elif state == PP.COLLIDED:
            return state
        if state == PP.OK:
            return PP.OK
    return state


def _validate_transition(p, state):
    """Transition.ValidatePlacementTransition (Transition.cs:955-980)."""
    if p.cell is None:
        return PP.COLLIDED
    return state


def _find_placement_pos(p):
    """Transition.FindPlacementPos (Transition.cs:335-424): where it stands, else
    the first ring spot that is free; the contact plane cleared before each try
    (:340-342, 404-406). A spot whose body reaches over the edge raises NearEdge as
    it is tried (`_add_outside`)."""
    cur_cell, cur_origin = p.cell, tuple(p.origin)
    p.mode = PP.PLACEMENT
    p.set_check(cur_cell, cur_origin)
    p.contact = None
    if _validate_transition(p, _transitional_insert(p)) == PP.OK:
        return True
    for off in PP.ring_spots(p.local[0][3]):
        p.set_check(cur_cell, cur_origin)
        if math.sqrt(off[0] * off[0] + off[1] * off[1]) < PP.EPSILON:
            continue
        p.add_offset(off)
        p.contact = None
        if _validate_transition(p, _transitional_insert(p)) == PP.OK:
            return True
    return False


def _step_down(p, height):
    """Transition.StepDown (Transition.cs:708-740): lowered by `height`, the ground
    lifting it back onto itself, or a floor of a room or a building, or a thing,
    taking it; landed when that left a contact plane facing up more than LandingZ,
    and the spot is then tested once more in Placement mode, things too (:728-737)."""
    p.stepping, p.step_amt, p.walk_interp = True, height, 1.0
    p.add_offset((0.0, 0.0, -height))
    state = _transitional_insert(p, PP.DROP_ATTEMPTS)
    p.stepping = False
    if state == PP.OK and p.contact is not None and p.contact >= PP.LANDING_Z:
        p.mode = PP.PLACEMENT
        state = _transitional_insert(p, 1)
        p.mode = PP.TRANSITION
        return state == PP.OK
    return False


def _drop(p, step):
    """FindPlacementPosition's drop (Transition.cs:449-491), as indoors (core/
    placephysics.py's `_drop`): onto the ground, a floor, a building or a thing."""
    saved = (p.cell, tuple(p.origin))
    blocked = p.blocked
    p.mode = PP.TRANSITION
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
    except PP.NoNumber:
        landed = False
    if not landed:
        p.set_check(*saved)                               # RestoreCheckPos
        p.contact = None
    p.mode, p.blocked = PP.PLACEMENT, blocked
    return landed


def on_ground(p):
    """Whether the body on path `p` rests on the ground (its lowest point on the
    terrain's plane, water's depth under it), not on a floor or a roof."""
    lx, ly, lz = p.low()
    cell = p.land.cell_at(lx, ly)
    poly = cell.poly_at(lx, ly) if cell is not None else None
    if poly is None:
        return False
    n, d = poly.normal, poly.d
    depth = p.land.water_depth(cell, lx, ly)
    return abs(lx * n[0] + ly * n[1] + lz * n[2] + d + depth) < 0.001


# what ends the reading of a fall here (PP.fall): said, never guessed
STOPS = (NearEdge, SceneryUnknown, BuildingMissing)


def _said(v):
    """An outdoor verdict, marked as one."""
    v.outdoors = True
    return v


UNMET = ("It stands inside the walls of building #{n} (model 0x{model:08X}), whose origin is in "
         "land cell 0x{cell:08X}: the server tests a building only from that cell, which this "
         "does not reach, so here the building is not in its way.")


def unmet(p):
    """The note for a thing made on open land inside the walls of a building the
    server never asks about it - the building's own land cell not in its cell list
    (the module's docstring, "Buildings") - or "": its spheres where it ends against
    the building's tree as placing tests it (BSPTree.cs:143-153, a centre in a solid
    leaf counted)."""
    for b in p.land.shells:
        g = b.gfx
        if b.cell_id in p.array or g is None or g.solid is None or g.physics_sphere is None:
            continue
        ps = g.physics_sphere
        local = [PP._to_cell(b, s) for s in p.glob]
        if not any((ps[0] - c[0]) ** 2 + (ps[1] - c[1]) ** 2 + (ps[2] - c[2]) ** 2
                   - (ps[3] + s[3]) ** 2 < PP.EPSILON for c, s in zip(local, p.glob)):
            continue
        try:
            inside = any(PP.solid(g.solid, g.solid.tree, c, s[3], True)
                         for c, s in zip(local, p.glob))
        except PP.AceWouldFail:
            continue
        if inside:
            return UNMET.format(n=b.index, model=b.model, cell=b.cell_id)
    return ""


def place_outdoors(plan, cell, origin, rotation, spheres, scale=1.0, weenie_type=None,
                   world=None, me=None, step=0.0, room=None):
    """The Verdict for a thing written outdoors (`cell` under 0x0100 after the
    server's dungeon cell choice) at (origin, rotation), or - `room` given - one the
    server puts in a building's room (`covers`): `spheres` its Setup's [(x, y, z,
    radius)] (empty for none), or None when not known. The rest as
    placephysics.place, which tries again `LIFT` higher."""
    land = getattr(plan, "land", None)
    lb = (cell >> 16) & 0xFFFF
    if land is None or land.landblock != lb:
        why = getattr(plan, "land_why", "") if land is None else ""
        return _said(PP.Verdict(PP.NOT_CHECKED, why=WHY_NO_GROUND, detail=(
            f"Landblock 0x{lb:04X}'s ground (0x{lb:04X}FFFF) could not be read"
            + (f": {why}" if why else ".") )))
    if room is None:
        x, y = outside(origin[0], origin[1])
        home = land.cell_at(x, y)
        if home is None:
            return _said(PP.Verdict(PP.NOT_CHECKED, why=WHY_EDGE, detail=(
                "Its spot is past the landblock's edge: the server puts it on the next "
                "landblock.")))
        where = (x, y, origin[2])
    else:
        home, where = room, tuple(origin)
    if spheres is None:
        return _said(PP.Verdict(PP.NOT_CHECKED, why="its model is not in your dat"))
    if weenie_type in (PP.CORPSE, PP.STORAGE):                # ForceIntoCell: no check
        v = PP.Verdict(PP.MADE, home.cell_id, tuple(where))
        return _said(v) if room is None else v
    local = PP.spheres_for(spheres, scale)
    p = _Path(plan, land, tuple(rotation), local, world, me)
    p.set_check(home, where)
    v, placed, landed = None, None, None
    try:
        state = _insert_into_cell(p, p.cell)
        if state == PP.OK:
            state = _check_other_cells(p, p.cell)
        state = _validate(p, state, True)
        if state != PP.OK:
            v = PP.Verdict(PP.NOT_MADE, why=p.why or PP.WHY_DEEP)
            if p.why == WHY_IN_BUILDING:
                v.detail = _in_walls(plan, where)
        elif world is not None:
            first = tuple(p.origin)
            if not _find_placement_pos(p):
                v = PP.Verdict(PP.NOT_MADE, why=PP.NO_FREE_SPOT.format(
                    reach=PP.SMALL_REACH if p.local[0][3] < PP.SMALL_SPHERE else PP.SLIDE_REACH))
            else:
                placed = tuple(p.origin)
                if step > 0.0:
                    landed = _drop(p, step)
                if p.cell is None:                            # ValidatePlacement (:489-490)
                    v = PP.Verdict(PP.NOT_MADE, why=PP.WHY_DROPPED_OUT)
                    placed = None
                elif math.dist(placed[:2], first[:2]) > 0.0:
                    v = PP.Verdict(PP.PASSED, p.cell_id, tuple(p.origin),
                                   math.dist(placed, tuple(origin)))
            if v is not None and p.blocked is not None:
                v.blocker, v.blocked_by = p.blocked
    except NearEdge:
        v = PP.Verdict(PP.NOT_CHECKED, why=WHY_EDGE, detail=(
            "Its body reaches over the landblock's edge, where it is placed: the next "
            "landblock's ground and things are not read, and a thing the server moves "
            "onto it is not made."))
    except SceneryUnknown:
        v = PP.Verdict(PP.NOT_CHECKED, why=WHY_NO_SCENERY, detail=(
            f"Landblock 0x{land.landblock:04X}'s trees and rocks are not known, and the server "
            f"tests a thing against them where it stands and on its search for a free spot: "
            f"{land.scenery_why}."))
    except BuildingMissing as err:
        b = err.args[0]
        v = PP.Verdict(PP.NOT_CHECKED, why=WHY_NO_BUILDING, detail=(
            f"Its body reaches land cell 0x{b.cell_id:08X}, where building #{b.index} stands, "
            f"and the building's model, 0x{b.model:08X}, is not in your portal dat."))
    except PP.AceWouldFail as err:
        v = PP.Verdict(PP.NOT_CHECKED, why="the server would fail on its room", detail=(
            f"ACE's own code would stop with an error: {err}."))
    if v is None:
        end = tuple(p.origin)
        moved = math.dist(placed or end, tuple(origin))
        v = PP.Verdict(PP.MOVED if moved > 0.0 else PP.MADE, p.cell_id, end, moved)
    if placed is not None and v.kind in (PP.MADE, PP.MOVED, PP.PASSED):
        v.landed_on = p.rest.name if landed and p.rest is not None else ""
        v.dropped = placed[2] - v.origin[2]
        v.no_floor = landed is False
        v.contact = p.contact if landed else None      # no landing: none (Transition.cs:469-483)
        if (v.cell & 0xFFFF) < E.INDOOR_FIRST:
            v.unmet = unmet(p)
    v.path = p
    if room is None or any((c & 0xFFFF) < E.INDOOR_FIRST for c in p.touched):
        return _said(v)
    return v


def _in_walls(plan, where):
    """The tip for a thing refused inside a building's walls: the room its spot is
    in, when one is, written in whose own cell it would be checked in that room."""
    found = E.cell_at(plan, where)
    if found is None:
        return ("Its body's centre is inside the solid of a building's model, and the server "
                "pushes it about inside it until it gives up.")
    return (f"Its body's centre is inside the solid of a building's model, and the server "
            f"pushes it about inside it until it gives up. Its spot is in room 0x{found:08X}: "
            f"written with that cell number, it would be checked in the room.")


# ---- shadows: which land cells list a thing -------------------------------------
def sphere_cells(land, spheres):
    """The land cells of this landblock a thing's spheres are listed in (ObjCell.
    find_cell_list outdoors, for its cylinder spheres or its sorting sphere, or a
    Storage or Corpse put in its cell unchecked): each sphere's cell and the
    neighbours it is within its radius of; a cell off the landblock is not this
    landblock's to list."""
    out = []
    for x, y, _z, r in spheres:
        for a, b in _reach(x, y, r):
            if 0 <= a < SIDE and 0 <= b < SIDE:
                cid = land.cells[a * SIDE + b].cell_id
                if cid not in out:
                    out.append(cid)
    return out


def box_cells(land, boxes):
    """The land cells of this landblock a thing's parts cover (LandCell.
    add_all_outside_cells for parts, LandCell.cs:121-177, and add_cell_block,
    :179-202): for each part, the box of every part in landblock coordinates, its
    cells taken relative to that part's own cell and gathered from part to part as
    ACE gathers them; only this landblock's cells (:197-200). `boxes` is [(the
    part's origin, (low corner, high corner))]."""
    out = []
    lo_x = lo_y = hi_x = hi_y = 0
    for (ox, oy, _oz), _box in boxes:
        if not (0.0 <= ox < BLOCK and 0.0 <= oy < BLOCK):
            continue
        lx, ly = int(ox // CELL), int(oy // CELL)
        for _o, (mn, mx) in boxes:
            lo_x = min(math.floor(mn[0] / CELL) - lx, lo_x)
            lo_y = min(math.floor(mn[1] / CELL) - ly, lo_y)
            hi_x = max(math.floor(mx[0] / CELL) - lx, hi_x)
            hi_y = max(math.floor(mx[1] / CELL) - ly, hi_y)
        for a in range(lo_x + lx, hi_x + lx + 1):
            for b in range(lo_y + ly, hi_y + ly + 1):
                if 0 <= a < SIDE and 0 <= b < SIDE:
                    cid = land.cells[a * SIDE + b].cell_id
                    if cid not in out:
                        out.append(cid)
    return out
