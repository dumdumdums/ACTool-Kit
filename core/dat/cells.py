"""Dungeon cells out of the cell dat: EnvCells, the Environments that shape them,
and each landblock's LandblockInfo - read whole, and turned into a floor plan.

**Which file is which.** `client_cell_1.dat` holds three kinds of file, told
apart by the low 16 bits of the id alone (DatFile.cs:68-79): 0xFFFF a
landblock's terrain, 0xFFFE its LandblockInfo, anything else an EnvCell - an
indoor cell, a dungeon room or a building's inside. The landblock is the high
16 bits, its x the top byte and its y the next (ACE.Entity/LandblockId.cs:36-40);
an id's low word of 0x0100 or more is indoors (LandblockId.cs:71). An
Environment (0x0D) is in the portal dat. Both dats go through
`core.dat.container`.

**Written from ACE's own readers**, ACEmulator/ACE @ 212e05e, ACE.DatLoader,
each file's reader and every type it reads, searched for `Position`, `Seek`
and `AlignBoundary` as well as its `Read` calls:

    FileTypes/EnvCell.cs:36-68     id, flags, the id again (skipped with
                                   Position += 4), a byte surface count, a byte
                                   portal count, a uint16 visible-cell count,
                                   surfaces as uint16 (0x08 added), environment
                                   as uint16 (0x0D added), a uint16 cell
                                   structure, a Frame, the portals, the visible
                                   cells as uint16, a uint32-counted list of
                                   static objects if flag 2, a uint32
                                   restriction object if flag 8. No alignment.
    Entity/Frame.cs:37-46          origin x y z, then rotation w x y z
    Entity/CellPortal.cs           four uint16: flags, polygon, other cell,
                                   other portal
    Entity/Stab.cs                 a uint32 id and a Frame
    FileTypes/Environment.cs:17-22 id, then a uint32 count of (uint32 key,
                                   CellStruct) - UnpackableExtensions.cs:229-241
    Entity/CellStruct.cs:18-47     uint32 polygon, physics polygon and portal
                                   counts; the vertex array; the polygons, each
                                   keyed by a uint16 (UnpackableExtensions.cs:
                                   197-207, a fixed count, not a smart array); the
                                   portals as uint16; AlignBoundary; the cell BSP;
                                   the physics polygons; the physics BSP; a uint32
                                   saying whether a drawing BSP follows, and it;
                                   AlignBoundary
    BinaryReaderExtensions.cs:12-19  AlignBoundary moves to the next multiple of
                                   four from the start of the file: ACE reads each
                                   file from a MemoryStream of its own bytes
                                   (DatDatabase.cs:76-78)
    Entity/CVertexArray.cs, SWVertex.cs  type 1 only; each vertex keyed by a
                                   uint16, then a uint16 UV count, origin,
                                   normal, the UVs
    Entity/Polygon.cs:28-58        point count, stippling, sides as int32, two
                                   int16 surfaces, int16 vertex ids, front UV
                                   indexes unless NoPos (0x4), back UV indexes
                                   only when sides is Clockwise (2) and not NoNeg
                                   (0x8) (ACE.Entity/Enum/StipplingType.cs,
                                   CullMode.cs)
    Entity/BSPNode.cs:39-115       a node's tag is four bytes reversed; PORT and
                                   LEAF are read by their own classes; any other
                                   node has a plane, children by its tag (BPnn
                                   BPIn: front; BpIN BpnN: back; BPIN BPnN: both;
                                   any other tag, as the client's own BPFL: none -
                                   the switch at :57-71 has no default, so such a
                                   node is a plane with nothing under it, and a
                                   point in front of it is inside,
                                   Physics/BSP/BSPNode.cs:191-209),
                                   then - except in a cell tree - a sphere, then -
                                   in a drawing tree only - a uint32-counted list
                                   of uint16 polygons
    Entity/BSPLeaf.cs:20-38        tag, int32 leaf index; in a physics tree also
                                   int32 solid, a sphere, a uint32-counted list
                                   of uint16 physics polygon ids
    Entity/BSPPortal.cs:21-45      tag, plane, front, back; in a drawing tree also
                                   a sphere, uint32 polygon and portal counts, the
                                   polygons, the portals (two int16 each)
    Entity/Plane.cs, Sphere.cs     four floats each
    FileTypes/LandblockInfo.cs:45-60  id, uint32 cell count, a uint32-counted list
                                   of Stabs, uint16 building count, uint16 pack
                                   mask, the buildings, a restriction table if
                                   pack mask bit 1
    Entity/BuildInfo.cs            model, Frame, uint32 leaves, uint32-counted
                                   CBldPortals
    Entity/CBldPortal.cs           uint16 flags, other cell, other portal, stab
                                   count, the stabs, then AlignBoundary
    UnpackableExtensions.cs:108-116  a packed hash table: uint16 count, uint16
                                   bucket size, (uint32, uint32) pairs

ACE reads any node tag it does not know as a plain node. Here an unknown tag
refuses the file instead: in a file read correctly up to there, it can only
mean the reading went wrong, and a reader that carries on draws a dungeon from
misread bytes. An Environment and a LandblockInfo must be used up exactly. An
EnvCell's leftover bytes are counted, not refused: ACE never checks, and only the
real dat can say whether cells carry padding (`tools/check cells.py` counts them).

**Which landblocks are dungeons** is ACE's own test (ACE.Server/Entity/
Landblock.cs:1292-1303, HasDungeon): its LandblockInfo has cells and no
buildings. A landblock whose cells are building interiors is listed apart.

**The floor.** A cell's floor is its physics polygons - the ones ACE collides
with (ACE.Server/Physics/Common/CellStruct.cs:35-37) - whose plane faces up
steeply enough to stand on: ACE's `is_valid_walkable`, normal.Z >= FloorZ,
0.66417414618662751 (PhysicsObj.cs:2861-2864, PhysicsGlobals.cs:50). The normal
is the one ACE makes (Physics/Polygon.cs:210-231): the sum of the fan's cross
products, normalised - taken here in the world, after the cell's rotation. a real mapper instead dropped near-flat drawing polygons (|nz| > 0.5) and drew
the walls; the plan here fills the floors and draws their outline: the edges
only one floor polygon has, which are the walls, ledges and drops.

Each placed cell also keeps each floor's plane (`floor_plane`, ACE's make_plane)
and its cell structure's cell BSP, for the height under a point and which cell
holds it (core/placeedit.py); its portals (flags, polygon, other cell, other
portal, as the dat has them) and its cell structure itself (`struct`, shared by
every cell of that structure), whose physics polygons and physics BSP are what the
server pushes a thing out of the walls with (core/placephysics.py).

**The physics BSP is kept** (`CellStruct.physics_bsp`): a node is (tag, plane,
front, back, sphere) - its sphere the bounding sphere ACE tests first
(Physics/BSP/BSPNode.cs:295-297) - and a leaf ("LEAF", index, solid, sphere,
polygon ids) (BSPLeaf.cs:20-38). A PORT node read in a physics tree has no sphere
(BSPPortal.cs:21-45 reads one only in a drawing tree) and is kept as (tag, plane,
front, back). The cell tree stays ("LEAF", index) / (tag, plane, front, back).

**A landblock's cell count and whether it is a dungeon** (`Plan.num_cells`,
`Plan.dungeon`) come from its LandblockInfo: ACE moves a thing into the first of
cells 0x0100 to 0x0100 + NumCells - 1 that holds its spot only on a landblock that
has cells and no buildings (core/placeedit.py, adjust_cell).

**Cells past the landblock's count** (`Plan.past`, of 0x0007: "looks
like its two landblocks merged together"). The dat can hold EnvCells numbered past
0x0100 + NumCells - 1: 0x0007 counts 205 and the dat has 498, the 293 others (0x01CD
to 0x02F1) laid over the same ground; 38 of the 3,410 landblocks with cells in a real dat have some, 0x8603 the most (1,595), and on every one of them no portal of a
counted cell and no building portal leads into one. The landblock's own list of cells is the counted ones alone
(`Landblock.get_envcells`, Physics/Common/Landblock.cs:676-694, ACEmulator/ACE @ aadedb3
7aab12b), and the server's dungeon cell choice searches only that
(PhysicsObj.cs:1461-1473, PositionExtensions.cs:119-124, Util/AdjustCell.cs:18), but
a cell asked for by its number is loaded whatever it is (LScape.get_landcell,
LScape.cs:146-160): so they are read and kept like any cell (a thing written into one
is still checked), set apart in `past`, and outlined apart (`past_outline`). Only
with a LandblockInfo read: with none the count is not known, and `past` is empty.

**The landblock's own objects and buildings** (`Plan.objects`, `Plan.buildings`)
are kept as its LandblockInfo lists them, for open land (core/placeland.py, which
also gives the plan its ground, `Plan.land`).

**Levels** (the mapper's `_detect_levels`, kept as it chose): each cell's height
is its lowest floor, or its origin when it has none; the heights sorted, a gap
of more than LEVEL_GAP starts a new level.
"""
import math
import struct

from core.dat import datmath

ENVIRONMENT = 0x0D
TERRAIN, INFO = 0xFFFF, 0xFFFE
INDOOR_FIRST = 0x0100

# EnvCellFlags (ACE.Entity/Enum/EnvCellFlags.cs)
SEEN_OUTSIDE, HAS_STATICS, HAS_RESTRICTION = 0x1, 0x2, 0x8
# StipplingType, CullMode
NO_POS, NO_NEG = 0x4, 0x8
CULL_CLOCKWISE = 2
# BSPType
DRAWING, PHYSICS, CELL = "drawing", "physics", "cell"
_FRONT = {"BPnn", "BPIn", "BPIN", "BPnN"}
_BACK = {"BpIN", "BpnN", "BPIN", "BPnN"}
_NODES = _FRONT | _BACK

FLOOR_Z = 0.66417414618662751          # PhysicsGlobals.FloorZ
LEVEL_GAP = 4.0                         # the mapper's: more than this between heights
OUTLINE_PLACES = 3                      # edge ends matched to a thousandth


class CellError(Exception):
    pass


def landblock_of(cell_id):
    return (cell_id >> 16) & 0xFFFF


def cell_of(cell_id):
    return cell_id & 0xFFFF


def is_env_cell(cell_id):
    """An EnvCell's file id, as ACE types the cell dat's files (DatFile.cs:68-79)."""
    return cell_of(cell_id) not in (TERRAIN, INFO)


class _Reader:
    __slots__ = ("b", "at", "what")

    def __init__(self, blob, what):
        self.b, self.at, self.what = blob, 0, what

    def take(self, fmt, what):
        n = struct.calcsize(fmt)
        if self.at + n > len(self.b):
            raise CellError(f"{self.what}: {what} runs off the end at byte {self.at:,}")
        v = struct.unpack_from(fmt, self.b, self.at)
        self.at += n
        return v

    def one(self, fmt, what):
        return self.take(fmt, what)[0]

    def count(self, fmt, what, each):
        n = self.one(fmt, what)
        if n * each > len(self.b) - self.at:
            raise CellError(f"{self.what}: {what} claims {n:,} entries "
                            f"with {len(self.b) - self.at:,} bytes left")
        return n

    def align(self):
        """AlignBoundary: to the next multiple of four from the file's start."""
        self.at += (4 - self.at % 4) % 4

    def frame(self, what):
        v = self.take("<7f", what)
        return (v[0], v[1], v[2]), (v[3], v[4], v[5], v[6])

    def tag(self, what):
        raw = self.take("4s", what)[0]
        return raw[::-1].decode("ascii", "replace")

    def left(self):
        return len(self.b) - self.at

    def done(self):
        if self.at != len(self.b):
            raise CellError(f"{self.what}: read {self.at:,} of its {len(self.b):,} bytes")


# ---- EnvCell ----------------------------------------------------------------
class EnvCell:
    __slots__ = ("cell_id", "flags", "surfaces", "environment", "structure", "origin",
                 "rotation", "portals", "visible", "statics", "restriction", "leftover")


def read_env_cell(blob):
    r = _Reader(blob, "an EnvCell")
    c = EnvCell()
    c.cell_id = r.one("<I", "its id")
    c.flags = r.one("<I", "its flags")
    r.take("<I", "its id again")
    n_surfaces, n_portals, n_visible = r.take("<BBH", "its counts")
    c.surfaces = [0x08000000 | s for s in r.take(f"<{n_surfaces}H", "its surfaces")]
    c.environment = 0x0D000000 | r.one("<H", "its environment")
    c.structure = r.one("<H", "its cell structure")
    c.origin, c.rotation = r.frame("its position")
    c.portals = [r.take("<4H", "a portal") for _ in range(n_portals)]
    c.visible = list(r.take(f"<{n_visible}H", "its visible cells"))
    c.statics = []
    if c.flags & HAS_STATICS:
        for _ in range(r.count("<I", "its static objects", 32)):
            sid = r.one("<I", "a static object")
            c.statics.append((sid,) + r.frame("a static object"))
    c.restriction = r.one("<I", "its restriction object") if c.flags & HAS_RESTRICTION else 0
    c.leftover = r.left()
    return c


# ---- Environment ------------------------------------------------------------
class CellStruct:
    __slots__ = ("vertices", "polygons", "portals", "cell_bsp", "physics_polygons",
                 "physics_bsp", "solid")

    def __init__(self):
        self.solid = None            # placephysics' own form of it, made on first use


def _polygons(r, n):
    out = {}
    for _ in range(n):
        key = r.one("<H", "a polygon's key")
        n_pts, stip = r.take("<BB", "a polygon")
        sides, _pos_s, _neg_s = r.take("<ihh", "a polygon")
        verts = tuple(v & 0xFFFF for v in r.take(f"<{n_pts}h", "a polygon's vertices"))
        if not stip & NO_POS:
            r.take(f"<{n_pts}B", "a polygon's UVs")
        if sides == CULL_CLOCKWISE and not stip & NO_NEG:
            r.take(f"<{n_pts}B", "a polygon's back UVs")
        out[key] = verts
    return out


def _bsp(r, tree, depth=0):
    """One BSP node and all under it (BSPNode.ReadNode). The cell tree is kept as
    ("LEAF", index) / (tag, (nx, ny, nz, d), front, back); the physics tree as
    ("LEAF", index, solid, sphere, polygon ids) / (tag, plane, front, back, sphere);
    the drawing tree only read."""
    if depth > 4096:
        raise CellError(f"{r.what}: its {tree} BSP tree is deeper than 4,096")
    kind = r.tag(f"a {tree} BSP node")
    if kind == "LEAF":
        index = r.one("<i", "a BSP leaf's index")
        if tree == PHYSICS:
            solid = r.one("<i", "a BSP leaf's solid")
            sphere = r.take("<4f", "a BSP leaf's sphere")
            n = r.count("<I", "a BSP leaf's polygons", 2)
            return ("LEAF", index, solid, sphere, r.take(f"<{n}H", "a BSP leaf's polygons"))
        return ("LEAF", index)
    if kind != "PORT" and kind not in _NODES and kind[:2] not in ("BP", "Bp"):
        raise CellError(f"{r.what}: a {tree} BSP node tagged {kind!r} at byte "
                        f"{r.at - 4:,}, which is no BSP node's tag")
    plane = r.take("<4f", f"a {tree} BSP plane")
    if kind == "PORT":
        front = _bsp(r, tree, depth + 1)
        back = _bsp(r, tree, depth + 1)
        if tree == DRAWING:
            r.take("<4f", "a BSP portal's sphere")
            n_poly, n_port = r.take("<II", "a BSP portal")
            r.take(f"<{n_poly}H", "a BSP portal's polygons")
            r.take(f"<{2 * n_port}h", "a BSP portal's portals")
        return (kind, plane, front, back)
    front = _bsp(r, tree, depth + 1) if kind in _FRONT else None
    back = _bsp(r, tree, depth + 1) if kind in _BACK else None
    if tree != CELL:
        sphere = r.take("<4f", f"a {tree} BSP node's sphere")
        if tree == DRAWING:
            n = r.count("<I", "a BSP node's polygons", 2)
            r.take(f"<{n}H", "a BSP node's polygons")
        elif tree == PHYSICS:
            return (kind, plane, front, back, sphere)
    return (kind, plane, front, back)


def _cell_struct(r):
    s = CellStruct()
    n_polys = r.one("<I", "its polygon count")
    n_physics = r.one("<I", "its physics polygon count")
    n_portals = r.one("<I", "its portal count")
    kind = r.one("<i", "its vertex type")
    if kind != 1:
        raise CellError(f"{r.what}: vertex type {kind}; ACE reads only type 1 "
                        f"(CVertexArray.cs)")
    s.vertices = {}
    for _ in range(r.count("<I", "its vertices", 2 + 2 + 24)):
        key, n_uv = r.take("<HH", "a vertex")
        v = r.take("<6f", "a vertex")
        r.take(f"<{2 * n_uv}f", "a vertex's UVs")
        s.vertices[key] = v[:3]
    s.polygons = _polygons(r, n_polys)
    s.portals = list(r.take(f"<{n_portals}H", "its portals"))
    r.align()
    s.cell_bsp = _bsp(r, CELL)
    s.physics_polygons = _polygons(r, n_physics)
    s.physics_bsp = _bsp(r, PHYSICS)
    if r.one("<I", "whether a drawing BSP follows"):
        _bsp(r, DRAWING)
    r.align()
    return s


class Environment:
    __slots__ = ("env_id", "structs")


def read_environment(blob):
    r = _Reader(blob, "an Environment")
    e = Environment()
    e.env_id = r.one("<I", "its id")
    if e.env_id >> 24 != ENVIRONMENT:
        raise CellError(f"this file says it is 0x{e.env_id:08X}, not an Environment")
    e.structs = {}
    for _ in range(r.count("<I", "its cell structures", 4 + 16)):
        key = r.one("<I", "a cell structure's key")
        e.structs[key] = _cell_struct(r)
    r.done()
    return e


# ---- LandblockInfo ----------------------------------------------------------
class LandblockInfo:
    __slots__ = ("info_id", "num_cells", "objects", "pack_mask", "buildings", "restrictions")


def read_landblock_info(blob):
    r = _Reader(blob, "a LandblockInfo")
    b = LandblockInfo()
    b.info_id = r.one("<I", "its id")
    b.num_cells = r.one("<I", "its cell count")
    b.objects = []
    for _ in range(r.count("<I", "its objects", 32)):
        oid = r.one("<I", "an object")
        b.objects.append((oid,) + r.frame("an object"))
    n_buildings, b.pack_mask = r.take("<HH", "its building count")
    b.buildings = []
    for _ in range(n_buildings):
        model = r.one("<I", "a building")
        origin, rotation = r.frame("a building")
        r.take("<I", "a building's leaves")
        portals = []
        for _ in range(r.count("<I", "a building's portals", 8)):
            flags, other_cell, other_portal, n = r.take("<4H", "a building portal")
            portals.append((flags, other_cell, other_portal, r.take(f"<{n}H", "its stabs")))
            r.align()
        b.buildings.append((model, origin, rotation, portals))
    b.restrictions = {}
    if b.pack_mask & 1:
        n, _bucket = r.take("<HH", "its restriction table")
        for _ in range(n):
            k, v = r.take("<II", "a restriction")
            b.restrictions[k] = v
    r.done()
    return b


# ---- which landblocks -------------------------------------------------------
DUNGEON, BUILDINGS, NO_INFO = "dungeon", "buildings", "no info"


def landblocks_with_cells(cell_dat):
    """{landblock: [EnvCell file ids]} from the directory alone - nothing read."""
    out = {}
    for oid in cell_dat.files:
        if is_env_cell(oid):
            out.setdefault(landblock_of(oid), []).append(oid)
    for ids in out.values():
        ids.sort()
    return out


def landblocks_with_land(cell_dat):
    """The landblocks the cell dat knows: those with a terrain file (0xXXYYFFFF, one
    for each landblock of open land) and those with cells; from the directory alone."""
    out = set()
    for oid in cell_dat.files:
        if (oid & 0xFFFF) == TERRAIN or is_env_cell(oid):
            out.add(landblock_of(oid))
    return out


def env_cell_ids(cell_dat, landblock):
    """The landblock's EnvCell file ids, in order: searched for in the directory when
    the dat can (`SearchedDat.ids_between`, three or four nodes read), else picked out
    of every file it holds (805,348 in his cell dat)."""
    between = getattr(cell_dat, "ids_between", None)
    if between is not None:
        return [oid for oid in between(landblock << 16, (landblock << 16) | 0xFFFF)
                if is_env_cell(oid)]
    return sorted(oid for oid in cell_dat.files
                  if landblock_of(oid) == landblock and is_env_cell(oid))


def is_dungeon(info):
    """ACE's HasDungeon (Physics/Common/Landblock.cs:621-631): cells, no buildings."""
    return info.num_cells > 0 and not info.buildings


def kind_of(cell_dat, landblock):
    """DUNGEON (ACE's HasDungeon: cells and no buildings), BUILDINGS, or NO_INFO
    when the landblock has no LandblockInfo or it would not read."""
    blob = cell_dat.read((landblock << 16) | INFO)
    if blob is None:
        return NO_INFO
    try:
        info = read_landblock_info(blob)
    except CellError:
        return NO_INFO
    return DUNGEON if is_dungeon(info) else BUILDINGS


# ---- geometry ---------------------------------------------------------------
rotate = datmath.rotate           # others import it from here


def plane_normal(points):
    """ACE's make_plane normal: the fan's cross products summed, normalised
    (Physics/Polygon.cs:210-222). None for a polygon with no area."""
    nx = ny = nz = 0.0
    ax, ay, az = points[0]
    for i in range(1, len(points) - 1):
        bx, by, bz = points[i][0] - ax, points[i][1] - ay, points[i][2] - az
        cx, cy, cz = points[i + 1][0] - ax, points[i + 1][1] - ay, points[i + 1][2] - az
        nx += by * cz - bz * cy
        ny += bz * cx - bx * cz
        nz += bx * cy - by * cx
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag == 0:
        return None
    return nx / mag, ny / mag, nz / mag


def is_floor(points):
    """Whether a polygon, in world space, is one a creature can stand on."""
    if len(points) < 3:
        return False
    n = plane_normal(points)
    return n is not None and n[2] >= FLOOR_Z


def floor_plane(points):
    """(nx, ny, nz, d) of a polygon in world space, as ACE's make_plane makes it:
    the normal above, d the mean of -(normal . vertex) (Physics/Polygon.cs:223-230)."""
    n = plane_normal(points)
    d = -sum(n[0] * p[0] + n[1] * p[1] + n[2] * p[2] for p in points) / len(points)
    return n[0], n[1], n[2], d


class Cell:
    """One EnvCell placed in its landblock: its floors in two dimensions, each
    floor's plane beside it (`planes`, for a height under a point), its cell
    structure's cell BSP (`bsp`, for whether a point is inside it), the cells it
    lists as visible (`visible`, full ids, in the dat's order) and whether it is
    seen from outside (`seen_outside`) - the two ACE's AdjustPosition goes on to
    when a thing's body is not inside the cell itself (core/placeedit.py, room)."""
    __slots__ = ("cell_id", "environment", "structure", "origin", "rotation", "height",
                 "level", "floors", "planes", "bsp", "low", "high", "visible",
                 "seen_outside", "portals", "struct", "statics")


class Plan:
    """A landblock's cells, floors, outline and levels, in landblock space."""

    def __init__(self, landblock):
        self.landblock = landblock
        self.cells = {}          # cell id -> Cell
        self.refused = {}        # cell id -> why it could not be read
        self.outline = []        # (x1, y1, x2, y2, level)
        self.levels = []         # [(low, high)] heights of each level's cells
        self.leftover = 0        # EnvCells with bytes left after reading them
        self.shells = set()      # levels with no floor a thing has room on (placeedit)
        self.num_cells = 0       # its LandblockInfo's NumCells
        self.counted = False     # whether NumCells was read (a LandblockInfo)
        self.past = set()        # cell ids at or past 0x0100 + NumCells: not the landblock's own
        self.past_outline = []   # their outline, apart: (x1, y1, x2, y2, level)
        self.dungeon = False     # ACE's HasDungeon: cells and no buildings
        self.objects = []        # its LandblockInfo's fixed objects: (id, origin, rotation)
        self.buildings = []      # and buildings: (model, origin, rotation, portals)
        self.land = None         # the open ground (core/placeland.py, `attach`), or None
        self.land_why = ""       # why there is none

    def floors(self, level=None):
        """[(cell id, [(x, y)...])] for one level, or every level."""
        return [(c.cell_id, pts) for c in self.cells.values()
                if level is None or c.level == level for pts in c.floors]

    def bounds(self, level=None, past=True):
        """The cells' box, of one level or all; with `past` False, of the counted
        cells alone (when there are any)."""
        xs, ys = [], []
        for c in self.cells.values():
            if not past and c.cell_id in self.past and len(self.past) < len(self.cells):
                continue
            if (level is None or c.level == level) and c.low is not None:
                xs += [c.low[0], c.high[0]]
                ys += [c.low[1], c.high[1]]
        if not xs:
            return None
        return min(xs), min(ys), max(xs), max(ys)

    def past_said(self):
        """"293 cells past the landblock's count of 205 (0x01CD to 0x02F1)", or ""."""
        if not self.past:
            return ""
        low = sorted(c & 0xFFFF for c in self.past)
        span = f"0x{low[0]:04X}" if len(low) == 1 else f"0x{low[0]:04X} to 0x{low[-1]:04X}"
        return (f"{len(low):,} cell{'s' if len(low) > 1 else ''} past the landblock's count of "
                f"{self.num_cells:,} ({span})")

    def level_of_height(self, z):
        """The level whose heights hold z, else the nearest; None with no levels."""
        best, gap = None, math.inf
        for i, (lo, hi) in enumerate(self.levels):
            if lo <= z <= hi:
                return i
            d = min(abs(z - lo), abs(z - hi))
            if d < gap:
                best, gap = i, d
        return best


def detect_levels(heights):
    """[(low, high)] from heights: sorted, a gap over LEVEL_GAP starts a new one."""
    out = []
    for z in sorted(heights):
        if out and z - out[-1][1] <= LEVEL_GAP:
            out[-1][1] = z
        else:
            out.append([z, z])
    return [tuple(x) for x in out]


def place_cell(cell_id, env_cell, struct_):
    """A Cell: its physics polygons in world space, the floors kept."""
    c = Cell()
    c.cell_id = cell_id
    c.environment, c.structure = env_cell.environment, env_cell.structure
    c.origin, c.rotation = env_cell.origin, env_cell.rotation
    c.visible = [(cell_id & 0xFFFF0000) | v for v in env_cell.visible]
    c.seen_outside = bool(env_cell.flags & SEEN_OUTSIDE)
    c.portals = list(env_cell.portals)
    c.statics = list(env_cell.statics)      # (id, origin, rotation): the room's fixed objects
    c.struct = struct_
    ox, oy, oz = env_cell.origin
    world = {}
    for key, v in struct_.vertices.items():
        p = rotate(env_cell.rotation, v)
        world[key] = (p[0] + ox, p[1] + oy, p[2] + oz)
    c.floors, c.planes, c.low, c.high = [], [], None, None
    c.bsp = struct_.cell_bsp
    heights = []
    for verts in struct_.physics_polygons.values():
        if any(v not in world for v in verts):
            continue
        pts = [world[v] for v in verts]
        if not is_floor(pts):
            continue
        c.floors.append([(p[0], p[1]) for p in pts])
        c.planes.append(floor_plane(pts))
        heights.extend(p[2] for p in pts)
    flat = [p for pts in c.floors for p in pts]
    if flat:
        xs = [p[0] for p in flat]
        ys = [p[1] for p in flat]
        c.low, c.high = (min(xs), min(ys)), (max(xs), max(ys))
    c.height = min(heights) if heights else oz
    c.level = None
    return c


def _outline(cells):
    """The floor edges only one floor polygon has: (x1, y1, x2, y2, level)."""
    seen = {}
    for c in cells:
        for pts in c.floors:
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                ka = (round(a[0], OUTLINE_PLACES), round(a[1], OUTLINE_PLACES))
                kb = (round(b[0], OUTLINE_PLACES), round(b[1], OUTLINE_PLACES))
                if ka == kb:
                    continue
                key = (ka, kb) if ka < kb else (kb, ka)
                got = seen.get(key)
                if got is None:
                    seen[key] = [a, b, c.level, 1]
                else:
                    got[3] += 1
    return [(a[0], a[1], b[0], b[1], lv) for a, b, lv, n in seen.values() if n == 1]


def build_plan(cell_dat, portal_dat, landblock, on_progress=None, should_stop=None,
               environments=None):
    """A Plan for one landblock. `environments` is a {id: Environment or
    CellError} cache shared between calls. A cell that will not read is in
    `refused` with the reason, never drawn from a guess."""
    plan = Plan(landblock)
    blob = cell_dat.read((landblock << 16) | INFO)
    if blob is not None:
        try:
            info = read_landblock_info(blob)
            plan.num_cells = info.num_cells
            plan.counted = True
            plan.dungeon = is_dungeon(info)
            plan.objects, plan.buildings = info.objects, info.buildings
        except CellError:
            pass                    # as kind_of: no info, so not a dungeon
    envs = environments if environments is not None else {}
    ids = env_cell_ids(cell_dat, landblock)
    for i, oid in enumerate(ids):
        if should_stop is not None and should_stop():
            break
        try:
            ec = read_env_cell(cell_dat.read(oid))
            if ec.cell_id != oid:
                raise CellError(f"its file is 0x{oid:08X} but it says 0x{ec.cell_id:08X}")
            env = envs.get(ec.environment)
            if env is None:
                blob = portal_dat.read(ec.environment)
                try:
                    if blob is None:
                        raise CellError(f"the portal dat has no Environment "
                                        f"0x{ec.environment:08X}")
                    env = read_environment(blob)
                except CellError as err:
                    env = err
                envs[ec.environment] = env
            if isinstance(env, CellError):
                raise env
            st = env.structs.get(ec.structure)
            if st is None:
                raise CellError(f"Environment 0x{ec.environment:08X} has no cell "
                                f"structure {ec.structure}")
        except CellError as err:
            plan.refused[oid] = str(err)
            continue
        if ec.leftover:
            plan.leftover += 1
        plan.cells[oid] = place_cell(oid, ec, st)
        if on_progress is not None and (i + 1) % 50 == 0:
            on_progress(i + 1, len(ids))
    plan.levels = detect_levels(c.height for c in plan.cells.values())
    for c in plan.cells.values():
        c.level = plan.level_of_height(c.height)
    if plan.counted:
        first = INDOOR_FIRST + plan.num_cells
        plan.past = {cid for cid in plan.cells if (cid & 0xFFFF) >= first}
    plan.outline = _outline(c for c in plan.cells.values() if c.cell_id not in plan.past)
    plan.past_outline = _outline(plan.cells[cid] for cid in sorted(plan.past))
    return plan
