"""Building on the Landblock editor: landblock instances or one generator's rows,
placed, moved, turned, copied and taken away, with undo, and written back as ACE
writes them. No Qt.

Read from ACEmulator/ACE @ 212e05e; paths under Source/ unless said.

**Which cell holds a point** - the server's own test, not a bounding box.
AdjustCell.GetCell (ACE.Server/Physics/Util/AdjustCell.cs:23-45) tries a
dungeon's cells 0x0100 upward and takes the first whose point_in_cell is true.
EnvCell.point_in_cell (Physics/Common/EnvCell.cs:418-422) takes the point into
the cell's own frame - minus the cell's origin, turned by the transpose of its
rotation (Physics/Animation/AFrame.cs:57-68) - and asks the cell structure's
cell BSP (Physics/Common/CellStruct.cs:70-73). BSPNode.point_inside_cell_bsp
(Physics/BSP/BSPNode.cs:191-209) goes only ever to the front child: a point
behind a node's plane (closer than -EPSILON, PlaneExtensions.cs:20-29,
PhysicsGlobals.cs:9: 0.0002) is outside; in front or on it, it goes on to the
front child, or is inside when there is none. A leaf has no plane of its own -
the server's BSPLeaf keeps a zero Plane (BSPNode.cs:48-54: the dat leaf has no
SplittingPlane), so it is always "on" it - and is inside. A portal node is made
a plain node (BSPNode.cs:64-77) and is tested by its plane the same way.

**The floor under a point**: the floor polygons of the level shown that hold the
point seen from above, the height on the highest of them from its plane as
ACE's set_height works it (PlaneExtensions.cs:74-81: z = -(nx x + ny y + d) /
nz). Each floor's plane is the one ACE makes (core/dat/cells.py, floor_plane).

**Landblock instance GUIDs.** A landblock's static objects are 0x7LLLL000 to
0x7LLLLFFF (ACE.Server/Command/Handlers/DeveloperContentCommands.cs:1246 and
1503-1535; ObjectGuid.cs:29-30, statics are 0x70000000 up). ACE's
GetNextStaticGuid takes one past the highest of the landblock's instances while
that stays in the range, else the first number in it no instance has
(GetNextStaticGuid_GapFinder). Here "the landblock's instances" are the rows
loaded and added, and every GUID the server's own landblock folders use on the
landblock (core/placeguids.py, given as `server`), so no new instance takes a GUID
a file on the server already has.

**A GUID the server folders use for another row.** An instance being built whose
GUID a server file gives to a different row - another weenie, or another place -
is listed in the checks. The row as it was loaded (`Item.first`), or as it is now,
found again in the server folders is the same thing, not a clash - moved here since,
or saved there since; a row in the very file it was loaded from is passed over. A GUID the folders name only
in a link is a clash for a row added here alone.

**Writing landblock instances** - LandblockInstanceWriter.cs as the server's
/export-landblock calls it (DeveloperContentCommands.cs:2403-2429): the DELETE
line naming the landblock, an empty line, then each instance in GUID order, an
empty line between, each its own INSERT (:30-74): guid as 0x%08X, the WCID padded
to five, the cell as 0x%08X, the seven numbers, is_Link_Child padded to five,
last_Modified quoted, then `); /* name */` - the comment left out when there is no
name (SQLWriter.cs:93-105) - and an @teleloc comment on the next line, its
numbers to six places (F6) of the value as a float (:62). After an instance with child
links, an empty line and one INSERT of its links in child GUID order (:76-104);
links are not edited here, so each keeps its own label. With no instances left,
the DELETE line and the empty line alone (:2414-2426). A link whose parent is
taken away goes with it (WorldBase.sql:154, ON DELETE CASCADE), and so does one
whose child is, which would otherwise name nothing.

A row loaded from SQL keeps the text of every field as written, its name label
and its @teleloc, until it is changed; a changed or new position or rotation is
written as ACE's own writers write a `float` column, `{TrimNegativeZero(v):0.######}`
(LandblockInstanceWriter.cs:52-58; WeenieSQLWriter.cs:781-787 for a generator row;
SQLWriter.cs:450-463): rounded to the single's 7 significant digits, then to 6
decimals, so 123.456789 is written 123.4568 (core/weenie/csfmt.py, fmt_single, has
the rounding). Every position and rotation number in ACE-World-16PY-Patches'
landblock files and generator rows comes back through it as the same text. Its
@teleloc is then written new, as ACE writes it.

**Writing a generator's rows** - WeenieSQLWriter.cs:749-791, which the toolkit's
own weenie writer already writes (core/weenie/sqlwrite.py, table_generator).
A row's place: Specific with a cell is that cell and spot; Specific with cell 0
is an offset from the generator, turned by the generator's rotation when
use_generator_rotation_offset is on, and its facing the row's times the
generator's when the generator's GeneratorType is Relative
(GeneratorProfile.cs:320-344; core/placement.py says more). Changing a row from
one to the other keeps it where it is: its world position and facing are worked
back into the row's own values. A new row's other fields are copied from the
row picked, else ACE's column defaults (Database/Base/WorldBase.sql:1074-1098:
probability 1, init and max 1, when_Create 2, where_Create 4, the rest NULL).

**A spot off the generator's landblock.** VerifyLandblock (GeneratorProfile.cs:
428-436) refuses a Specific spawn whose position's landblock is not the
generator's. A position keeps its cell's landblock when the cell is indoors
(low word 0x0100 or more, LandblockId.cs:71); outdoors, an x or y outside 0 to
192 moves it to the next landblock (Position.cs:121-187, the constructor's
SetPosition at :220-231).

**A relative row whose spot is in another room than its generator is not
flagged**. ACE gives such a spawn the generator's cell
(GeneratorProfile.cs:337-343); the checks say nothing of it.

**Where the checks' work happens.** `Building.checks` runs on the window's thread
after every edit. Finding the cell a spot is inside tries the landblock's cells in
id order (`cell_at`), so each spot's answer is kept on the building for as long as
its plan is the same object (`_cell_at`; a few thousand spots at most, in memory
only): after an edit only the thing moved is worked out again. `checks(only=i)`
gives one item's checks without working out the others'.
"""
import copy
import math
import os
from datetime import datetime

from core import placeguids
from core import placement as P
from core.weenie.csfmt import fmt_f6_single, fmt_single

EPSILON = 0.0002                       # PhysicsGlobals.EPSILON
INDOOR_FIRST = 0x0100
STATIC_FIRST = 0x70000000
STATIC_SPAN = 0xFFF

INSTANCES, GENERATOR = "instances", "generator"
# where a generator row's thing is
IN_CELL, RELATIVE, AT_GENERATOR, SCATTER, ELSEWHERE = (
    "in its own cell", "relative to the generator", "at the generator",
    "scattered around the generator", "not on the map")

# How far over a floor a thing placed stands. A server refused a rat and a bull
# placed exactly on a floor, in their cells with room (0x0134, Nov 15); the rat was
# still refused 0.005 over it and was made at 0.05. A creature's first
# sphere dips a little under its origin (the rat's 0.0084, the bull's 0.009, a real dat).
# ACE-World's own indoor creatures mostly stand 0.005 over (26,363 of 63,733 within
# 0.2 of a level, the base ACE library), which was tried first and was not enough.
STAND = 0.05

GENERATOR_COLS = ("object_Id", "probability", "weenie_Class_Id", "delay", "init_Create",
                  "max_Create", "when_Create", "where_Create", "stack_Size", "palette_Id",
                  "shade", "obj_Cell_Id", "origin_X", "origin_Y", "origin_Z", "angles_W",
                  "angles_X", "angles_Y", "angles_Z")
# A new row is always made (probability -1) and made again when what it made is destroyed
# (when_Create 1) - his: every weenie placed for a generator should spawn. With a chance
# instead, the generator rolls once and makes one row (WorldObject_Generators.cs:108),
# and a creature that dies is reported as Destruction, never PickUp (WorldObject.cs:880).
GENERATOR_DEFAULTS = {"probability": "-1", "delay": "NULL", "init_Create": "1",
                      "max_Create": "1", "when_Create": "1", "where_Create": "4",
                      "stack_Size": "NULL", "palette_Id": "NULL", "shade": "NULL"}
POSITION = ("origin_X", "origin_Y", "origin_Z")
ANGLES = ("angles_W", "angles_X", "angles_Y", "angles_Z")


# ---- geometry ---------------------------------------------------------------
def conjugate(q):
    w, x, y, z = q
    return (w, -x, -y, -z)


def in_cell(cell, point):
    """EnvCell.point_in_cell: whether a landblock point is inside the cell."""
    node = cell.bsp
    if node is None:
        return False
    ox, oy, oz = cell.origin
    lx, ly, lz = P.rotate(conjugate(cell.rotation),
                          (point[0] - ox, point[1] - oy, point[2] - oz))
    while node is not None:
        if node[0] == "LEAF":
            return True
        nx, ny, nz, d = node[1]
        if nx * lx + ny * ly + nz * lz + d < -EPSILON:
            return False
        node = node[2]
    return True


def out_of_cell(cell, points):
    """Whether no point of the convex hull of `points` can be inside the cell: its BSP
    is None, or one plane on the chain `in_cell` walks has every point on its outside
    (a plane's value is linear, so the hull's points are then all outside it too). A
    yes is exact; a no only means "may hold one"."""
    node = cell.bsp
    if node is None:
        return True
    ox, oy, oz = cell.origin
    inverse = conjugate(cell.rotation)
    local = [P.rotate(inverse, (p[0] - ox, p[1] - oy, p[2] - oz)) for p in points]
    while node is not None:
        if node[0] == "LEAF":
            return False
        nx, ny, nz, d = node[1]
        if all(nx * lx + ny * ly + nz * lz + d < -EPSILON for lx, ly, lz in local):
            return True
        node = node[2]
    return False


def cell_at(plan, point):
    """The first of the landblock's cells, by id, holding the point; None when none
    does. Where a thing placed here is written; the server's own choice when it
    makes the thing is `adjust_cell`."""
    for cid in sorted(plan.cells):
        if in_cell(plan.cells[cid], point):
            return cid
    return None


def adjust_cell(plan, point):
    """The cell the server moves a thing into before making it, or None when it
    keeps the cell written (WorldObject.AdjustDungeonCells, WorldObject.cs:745-763,
    ACE aadedb3): only on a landblock that HasDungeon - cells and no buildings
    (Physics/Common/Landblock.cs:621-631) - and only among cells 0x0100 to 0x0100 +
    NumCells - 1, the first by id whose point_in_cell holds the spot
    (Physics/Util/AdjustCell.cs:23-45). A cell of that range the dat lacks is
    passed over, as ACE's `objCell as EnvCell` is null for it."""
    if not getattr(plan, "dungeon", False):
        return None
    first = (plan.landblock << 16) | INDOOR_FIRST
    for cid in range(first, first + plan.num_cells):
        c = plan.cells.get(cid)
        if c is not None and in_cell(c, point):
            return cid
    return None


def valid_cell(cell):
    """Whether the server makes anything with a cell number written so (ACE aadedb3).
    ACE's AdjustPosition takes a low word of 0x0001-0x0040 (outdoors), 0x0100-0xFFFD
    (indoors) or 0xFFFF (PhysicsObj.cs:234-237) - but it never sees an outdoor number
    as written: every landblock instance's Location is made by the Position
    constructor (Factories/WorldObjectFactory.cs:302, 311), whose `Pos` setter
    (ACE.Entity/Position.cs:31-47, called at :226) works the landblock and the land
    cell out again from x and y for any low word under 0x0100 - `Indoors` is 0x0100 or
    more (LandblockId.cs:71) - with SetLandblock (:121-184) and SetLandCell (:189-205,
    floor(x / 24) * 8 + floor(y / 24) + 1), and once more for a low word of 0x0000
    (:229-230, :247-248). So an outdoor number, 0x0000 and 0x0041-0x00FF included, is
    the land cell under x and y (on the next landblock for a spot off this one: the
    landblock's edge rule, core/placeland.py), and 0xFFFE is the one number refused."""
    low = cell & 0xFFFF
    return low < INDOOR_FIRST or INDOOR_FIRST <= low <= 0xFFFD or low == 0xFFFF


def _inside(x, y, pts):
    """Whether (x, y) is inside a polygon, seen from above (even-odd)."""
    hit = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def floor_at(plan, x, y, level=None, room=None):
    """(height, cell id) of the highest floor under (x, y) on a level (None: any),
    or None when no floor is there. With `room` (metres), only a floor with room
    over it at that spot counts: the point `room` over the floor must be inside
    some cell (`has_room`), so a shell under a roof is passed over for the floor
    under it."""
    found = []
    for c in plan.cells.values():
        if level is not None and c.level != level:
            continue
        if c.low is None or not (c.low[0] - 1e-9 <= x <= c.high[0] + 1e-9
                                 and c.low[1] - 1e-9 <= y <= c.high[1] + 1e-9):
            continue
        for pts, (nx, ny, nz, d) in zip(c.floors, c.planes):
            if abs(nz) <= EPSILON or not _inside(x, y, pts):
                continue
            found.append((-(x * nx + y * ny + d) / nz, c.cell_id))
    found.sort(key=lambda f: -f[0])
    for z, cid in found:
        if room is None or has_room(plan, (x, y, z), room):
            return (z, cid)
    return None


def origin_of(row):
    """A row's position as its text says (0 where a column is missing): what `Item.origin`
    gives and what the room lookups are kept under (`plan_memo`, `warm`)."""
    return tuple(float(row.value(c, 0.0)) for c in POSITION)


MEMO_MOST = 5000        # spots remembered of one kind on one plan before they are let go


def plan_memo(plan, kind):
    """{key: answer} of one kind of lookup (`cell`, `adjust`, `floor`, `room`) on this plan,
    kept on the plan itself: a plan is made once on the worker and never changed after,
    while the window makes a new Building on it for each answer that lays the landblock out
    again (the dats', the weenies', the footprints', the check's) - kept on the Building, every
    thing's rooms and floors were tested again each time (0x0116: 489 things, about 106,000
    `in_cell` calls an answer). Keyed by the plan and its cells as objects, so a copy of a plan
    with other cells (`copy.copy`) starts its own; let go past `MEMO_MOST` spots of a kind.
    A plain dict read and written from either thread: each answer is a pure function of the
    plan and the key, so two threads at most work one out twice."""
    if plan is None:
        return {}
    key = (id(plan), id(plan.cells))
    got = getattr(plan, "_memos", None)
    if got is None or got[0] != key:
        got = (key, {})
        try:
            plan._memos = got
        except AttributeError:          # a plan that takes no attributes: nothing kept
            return {}
    memo = got[1].setdefault(kind, {})
    if len(memo) > MEMO_MOST:
        memo.clear()
    return memo


def warm(plan, spots, should_stop=None):
    """Work out, and keep on the plan, the cell each spot is in (`cell_at`) and the cell the
    server moves a thing there into (`adjust_cell`) - on the worker, before the plan goes to
    the window, for the spots of the landblock's rows it knows of (its file's and Base ACE's
    instances, `origin_of`), so the window's first layout finds them and does not test every
    room for every thing on its own thread (0x0116: about 106,000 `in_cell` calls there)."""
    if plan is None:
        return
    found, adjusted = plan_memo(plan, "cell"), plan_memo(plan, "adjust")
    for spot in spots:
        if should_stop is not None and should_stop():
            return
        if spot not in adjusted:
            adjusted[spot] = adjust_cell(plan, spot)
        if spot not in found:
            found[spot] = cell_at(plan, spot)


# ---- room for a thing: whether the server can make it there --------------------
NO_ROOM = "No room here"
ROOM = 0.5              # metres over a floor where a body's centre is looked for
NOT_CHECKED = "Not checked: "


class Said(str):
    """A line the check shows: short and plain, with `tip` the whole of it - ids and
    the longer reason - for its tooltip."""

    def __new__(cls, text, tip=""):
        self = str.__new__(cls, text)
        self.tip = tip or text
        return self
LINK_SPOT = 10762       # a link spot: never put in the world (WorldObject.cs:191-192)


def has_room(plan, point, room=ROOM):
    """Whether the point `room` metres over `point` is inside one of the cells."""
    return cell_at(plan, (point[0], point[1], point[2] + room)) is not None


def spawn_cell(plan, cell, origin, rotation, centre, found=False):
    """The cell the server puts a thing into, or None when it cannot make it there
    (ACE `212e05e`). WorldObject.AddPhysicsObj (WorldObject.cs:184-225) first moves
    the position into the cell `adjust_cell` finds, on a dungeon alone
    (AdjustDungeonCells, :745-763), then enters the world (PhysicsObj.enter_world,
    PhysicsObj.cs:2408-2447). Its SetPosition (:1152-1169) gives the transition the
    Setup's spheres at the object's scale, or the dummy sphere when it has none
    (PhysicsGlobals.cs:52-54; SpherePath.InitSphere, SpherePath.cs:106-120), and
    AdjustPosition (PhysicsObj.cs:232-261, called at :1281) takes the first
    sphere's centre at the position - turned by its rotation - and asks the cell,
    then the cells it lists as visible, whether that point is inside
    (EnvCell.find_visible_child_cell, EnvCell.cs:194-220, :115-126); a cell seen
    from outside sends it outdoors instead. None of them: no cell, and
    AddPhysicsObj fails - "couldn't spawn" (Landblock.cs:864-890). `centre` is the
    first sphere's centre, already scaled. What the transition then checks
    (FindValidPosition: the spheres against walls and other things) is not
    worked out here (core/placephysics.py does the walls), so a thing given a cell
    may still not be made. `found`: `adjust_cell`'s answer when the caller has asked
    already. A cell number AdjustPosition refuses (`valid_cell`: 0xFFFE alone) is no
    cell: no plan holds one, and both callers ask `valid_cell` first to say so; 0xFFFF
    and outdoor cells are not judged here."""
    if found is False:
        found = adjust_cell(plan, origin)
    if found is not None:
        cell = found
    if (cell & 0xFFFF) < INDOOR_FIRST or (cell & 0xFFFF) == 0xFFFF:
        return cell                     # outdoors: the landscape's, not judged here
    c = plan.cells.get(cell)
    if c is None:
        return None
    off = P.rotate(rotation, centre)
    p = (origin[0] + off[0], origin[1] + off[1], origin[2] + off[2])
    if in_cell(c, p):
        return cell
    for vid in getattr(c, "visible", ()):
        vc = plan.cells.get(vid)
        if vc is not None and in_cell(vc, p):
            return vid
    if getattr(c, "seen_outside", False):
        return cell & 0xFFFF0000        # outdoors (adjust_to_outside): not a dungeon's
    return None


def floor_has_room(plan, c, k, room=ROOM):
    """Whether floor polygon k of cell c has room over it, tried at its corners'
    mean (each floor is a convex polygon of the cell structure)."""
    pts = c.floors[k]
    x = sum(p[0] for p in pts) / len(pts)
    y = sum(p[1] for p in pts) / len(pts)
    nx, ny, nz, d = c.planes[k]
    if abs(nz) <= EPSILON:
        return False
    return has_room(plan, (x, y, -(x * nx + y * ny + d) / nz), room)


def mark_shells(plan, room=ROOM):
    """`plan.shells`: the levels none of whose floors has room over it - a shell
    under a roof, where nothing can stand. Worked out once a plan, on the worker."""
    roomy = set()
    for c in plan.cells.values():
        if c.level in roomy:
            continue
        if any(floor_has_room(plan, c, k, room) for k in range(len(c.floors))):
            roomy.add(c.level)
    plan.shells = {c.level for c in plan.cells.values() if c.floors} - roomy
    return plan.shells


landblock_after = P.landblock_after       # the landblock a position ends in (one source)


def snap(v, step):
    return v if not step or step <= 0 else round(v / step) * step


# ---- numbers as written -----------------------------------------------------
def number(v):
    """A changed position or angle, as ACE's writers write a float column."""
    return fmt_single(v)


def teleloc_command(cell, origin, rotation):
    """The line /teleloc reads, as ACE writes it (LandblockInstanceWriter.cs:62; the command,
    AdminCommands.cs:912-958): `@teleloc 0x01550100 [20.000000 20.000000 0.000000] w x y z`."""
    o = " ".join(fmt_f6_single(v) for v in origin)
    r = " ".join(fmt_f6_single(v) for v in rotation)
    return f"@teleloc 0x{cell:08X} [{o}] {r}"


def teleloc(cell, origin, rotation):
    """ACE's @teleloc comment for a position (LandblockInstanceWriter.cs:62)."""
    return f"/* {teleloc_command(cell, origin, rotation)} */"


def _pair(row):
    return (row.value("guid"), row.value("weenie_Class_Id"))


# ---- one row being built -----------------------------------------------------
class Item(P.Row):
    """A row being built: a placement.Row whose field texts change as it is edited.
    `changed` once any field is set; `first`, the texts it was loaded with (None
    for a row added here); `saved`, the texts it has in a file - as loaded, or as last
    written (`Building.mark_saved`) - None for a row added here and not written since."""
    __slots__ = ("changed", "first", "saved")

    def __init__(self, table, text, path=None, line=0, notes=None):
        super().__init__(table, dict(text), path, line, list(notes or []))
        self.changed = False
        self.first = None
        self.saved = None

    @classmethod
    def of(cls, row):
        it = cls(row.table, row.text, row.path, row.line, row.notes)
        it.first = dict(row.text)
        it.saved = dict(row.text)
        return it

    def clone(self):
        c = Item(self.table, self.text, self.path, self.line, self.notes)
        c.changed, c.first, c.saved = self.changed, self.first, self.saved
        return c

    def unsaved(self):
        """True for a row added here, or one whose texts are not what a file has for it
        (edited since it was loaded or written): the map's "Being built"."""
        return self.saved is None or self.text != self.saved

    def put(self, **texts):
        for col, t in texts.items():
            if self.text.get(col) != t:
                self.text[col] = t
                self.changed = True

    def put_place(self, origin, rotation):
        self.put(**{c: number(v) for c, v in zip(POSITION, origin)})
        self.put(**{c: number(v) for c, v in zip(ANGLES, rotation)})

    def where(self):
        if self.path is None and self.line == 0:
            return "added here"
        what = super().where()
        return what + ", changed" if self.changed else what

    def origin(self):
        return origin_of(self)

    def rotation(self):
        return tuple(float(self.value(c, 0.0)) for c in ANGLES)

    def label(self):
        """The /* name */ ACE wrote with the row, if any."""
        return next((n for n in self.notes if not n.startswith("/* @teleloc")), None)

    def kept_teleloc(self):
        return next((n for n in self.notes if n.startswith("/* @teleloc")), None)


class Anchor:
    """Where the generator stands: from an instance or a row placing it, or a
    spot set on the map for the preview (`preview`: not written anywhere).
    `guid` is the generator's own landblock instance when it stands by one on the
    landblock being built; `moved`, that the generator was dragged or turned since
    (`Building.move_anchor`), so that instance is to be written where it now is."""
    __slots__ = ("cell", "origin", "rotation", "preview", "what", "guid", "moved")

    def __init__(self, cell, origin, rotation, preview=False, what="", guid=None):
        self.cell, self.origin, self.rotation = cell, origin, rotation
        self.preview, self.what = preview, what
        self.guid, self.moved = guid, False


# ---- what is being built ----------------------------------------------------
class Building:
    """Landblock instances (INSTANCES) or one generator's rows (GENERATOR) on one
    landblock, with undo. Every edit is one step back."""

    def __init__(self, mode, landblock, plan=None):
        self.mode, self.landblock, self.plan = mode, landblock, plan
        self.items = []
        self.links = []                 # Items of landblock_instance_link
        self.link_parent = None         # the GUID new instances are linked to (a linkable generator)
        self.generator = None           # its WCID, in GENERATOR mode
        self.facts = None               # its Facts: GeneratorType, radius
        # its GeneratorRadius as set here (`set_radius`), part of the undo; None: as
        # its weenie file has it (`facts.radius`), nothing set here
        self.radius = None
        self.anchor = None
        # ((the anchor's cell, origin, rotation), (cell, origin)): where the server's
        # placement check leaves the generator standing at that anchor (`base_spot`)
        self.settled = None
        self.rotation_offset = True
        self.source_file = None         # the weenie file its rows came from
        self.dropped = 0                # links taken away with an instance
        self.server = None              # placeguids.ServerGuids: the server's folders
        self.base_guids = set()         # base ACE's instance GUIDs here, shown or not
        self.started = set()            # (GUID, WCID) of each instance it was made with
        # wcid -> its first sphere's centre, scaled; None while not known yet; a text
        # when it cannot be known (why it is not checked)
        self.sphere_of = None
        # (item, cell, origin, rotation) -> the server's walls check, a
        # placephysics.Verdict, or None while it is being worked out
        self.wall_of = None
        self._undo, self._redo = [], []
        # beside each step: (what it did in words, the item it touched before and
        # after) - the panel says "Undone: ..." and picks the thing again from these
        self._undo_info, self._redo_info = [], []
        self.last_info = (None, None, None)
        # how many steps were done when it was read or last written to a file: the place
        # in the history that equals the file. None once that place is gone (a new edit
        # after undoing past it). `changed` compares the history's position with it.
        self._saved_at = 0

    # -- making one --
    @classmethod
    def for_instances(cls, reading, landblock, plan=None):
        b = cls(INSTANCES, landblock, plan)
        for row in reading.instances:
            cell = row.value("obj_Cell_Id", 0)
            if isinstance(cell, int) and (cell >> 16) & 0xFFFF == landblock:
                b.items.append(Item.of(row))
        guids = {it.value("guid") for it in b.items}
        b.links = [Item.of(r) for r in reading.links if r.value("parent_GUID") in guids]
        b.started = {_pair(it) for it in b.items}
        return b

    @classmethod
    def for_generator(cls, wcid, rows, landblock, plan=None, facts=None, anchor=None,
                      rotation_offset=True):
        b = cls(GENERATOR, landblock, plan)
        b.generator, b.facts, b.anchor = wcid, facts, anchor
        b.rotation_offset = rotation_offset
        b.items = [Item.of(row) for row in rows]
        paths = {row.path for row in rows}
        b.source_file = paths.pop() if len(paths) == 1 else None
        return b

    # -- undo --
    def _state(self):
        return ([it.clone() for it in self.items], [it.clone() for it in self.links],
                copy.copy(self.anchor), self.dropped, self.radius)

    def _set_state(self, state):
        items, links, anchor, dropped, radius = state
        self.items, self.links, self.anchor, self.dropped, self.radius = (
            [it.clone() for it in items], [it.clone() for it in links],
            copy.copy(anchor), dropped, radius)

    def _step(self):
        self._push(self._state())

    def _push(self, state):
        """A new step to undo: what it did is not known until `name_step` says. A new
        edit drops what could be redone, and with it the saved place if that was in it."""
        if self._saved_at is not None and self._saved_at > len(self._undo):
            self._saved_at = None
        self._undo.append(state)
        self._undo_info.append((None, None, None))
        self._redo.clear()
        self._redo_info.clear()

    def name_step(self, what, before=None, after=None):
        """Say what the last step did, in words ("turned to face 84.6\u00b0"), and the
        index of the item it touched as it was before the step (None: it was not
        there) and after it (None: it is gone), for Undo and Redo to pick again."""
        if self._undo_info:
            self._undo_info[-1] = (what, before, after)

    def can_undo(self):
        return bool(self._undo)

    def undo_words(self):
        """What Undo would take back, in words ("turned to face 84.6\u00b0"), "" for a step
        not named, or None with nothing to undo (a landblock tab's Edit \u25b8 Undo tip)."""
        return (self._undo_info[-1][0] or "") if self._undo else None

    def redo_words(self):
        """What Redo would do again, in words, "" for a step not named, or None."""
        return (self._redo_info[-1][0] or "") if self._redo else None

    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        if self._undo:
            self._redo.append(self._state())
            self._set_state(self._undo.pop())
            self.last_info = info = self._undo_info.pop()
            self._redo_info.append(info)
            return True
        return False

    def redo(self):
        if self._redo:
            self._undo.append(self._state())
            self._set_state(self._redo.pop())
            self.last_info = info = self._redo_info.pop()
            self._undo_info.append(info)
            return True
        return False

    def hold(self):
        """Everything Undo and Redo know, as it is now: `back_to` puts it back exactly, the
        history with it, so steps tried and then refused leave no trace (Write the traps…,
        whose instances are added before Save's questions and taken away again if one is
        refused)."""
        return (self._state(), list(self._undo), list(self._undo_info), list(self._redo),
                list(self._redo_info), self._saved_at, self.last_info, set(self.base_guids))

    def back_to(self, held):
        state, undo, undo_info, redo, redo_info, saved_at, last, base_guids = held
        self.base_guids = set(base_guids)       # Include them's GUIDs passed over (`include`)
        self._set_state(state)
        self._undo, self._undo_info = list(undo), list(undo_info)
        self._redo, self._redo_info = list(redo), list(redo_info)
        self._saved_at, self.last_info = saved_at, last

    def changed(self):
        """Whether it differs from what was read or last written: the history is at
        another place than it was then. Undoing every edit, or redoing back to the
        written place, is unchanged; an edit after the written place is changed (and
        undoing it to the written place is not). A new edit that happens to give the
        same rows after undoing past the written place counts as changed."""
        return self._saved_at is None or len(self._undo) != self._saved_at

    def mark_saved(self):
        """Its rows were just written to a file: nothing is unsaved until the next edit."""
        self._saved_at = len(self._undo)
        for it in self.items:
            it.saved = dict(it.text)

    # -- where a row's thing is --
    def where_kind(self, item):
        if self.mode == INSTANCES:
            return IN_CELL
        where = item.value("where_Create", 0) or 0
        cell = item.value("obj_Cell_Id", 0) or 0
        if where & P.SPECIFIC:
            return IN_CELL if cell > 0 else RELATIVE
        if where & P.SCATTER:
            return SCATTER
        if where & (P.CONTAIN | P.SHOP):
            return ELSEWHERE
        return AT_GENERATOR

    def movable(self, item):
        return self.where_kind(item) in (IN_CELL, RELATIVE) and (
            self.where_kind(item) == IN_CELL or self.anchor is not None)

    def _gen_turns(self):
        return (self.rotation_offset and self.facts is not None
                and self.facts.generator_type == P.RELATIVE)

    def base_spot(self, written=False):
        """(cell, origin, rotation) a row relative to the generator, or at it, is
        measured from: where the server leaves the generator (`settled`, its own move
        and drop: GeneratorProfile.cs:326-344, 352-356 and 418-426 read
        Generator.Location, which SyncLocation sets from where placement left it,
        WorldObject.cs:209-237), while that answer is for the anchor as it stands; else
        - or `written` - the anchor itself. None with no anchor."""
        a = self.anchor
        if a is None:
            return None
        if not written and self.settled is not None \
                and self.settled[0] == (a.cell, tuple(a.origin), tuple(a.rotation)):
            cell, origin = self.settled[1]
            return cell, tuple(origin), a.rotation
        return a.cell, a.origin, a.rotation

    def pose(self, item, written=False):
        """(cell, origin, rotation) where the item's thing stands, or None; a row
        relative to the generator from where the server leaves it (`base_spot`)."""
        kind = self.where_kind(item)
        if kind == IN_CELL:
            return item.value("obj_Cell_Id", 0) or 0, item.origin(), item.rotation()
        base = self.base_spot(written)
        if base is None:
            return None
        if kind == AT_GENERATOR:
            return base
        if kind != RELATIVE:
            return None
        return P.offset_from(base, item.origin(), item.rotation(), self.rotation_offset,
                             self._gen_turns())

    def _set_pose(self, item, cell, origin, rotation, kind=None):
        """Write a world pose into the row: its cell and spot, or its offset from
        where the server leaves the generator (`base_spot`)."""
        kind = kind or self.where_kind(item)
        if kind == IN_CELL:
            item.put(obj_Cell_Id=f"0x{cell:08X}")
            item.put_place(origin, rotation)
            return
        a = self.base_spot()
        off = (origin[0] - a[1][0], origin[1] - a[1][1], origin[2] - a[1][2])
        rot = rotation
        if self.rotation_offset:
            back = conjugate(a[2])
            off = P.rotate(back, off)
            if self._gen_turns():
                rot = P.multiply(rotation, back)
        item.put(obj_Cell_Id="0")
        item.put_place(off, rot)

    def landblock_of(self, item):
        """The landblock its spawn would end in (Position.SetLandblock)."""
        got = self.pose(item)
        if got is None:
            return None
        cell, origin, _r = got
        return landblock_after(cell, origin[0], origin[1])

    # -- editing --
    def guids_taken(self):
        """(the GUIDs of the rows here, the ones the server folders and base ACE's
        own rows for the landblock add, shown or not) on this landblock: a file saved
        without base's rows still never reuses their numbers."""
        here = {g for g in (it.value("guid") for it in self.items) if isinstance(g, int)}
        there = set(self.server.taken(self.landblock)) if self.server is not None else set()
        there |= self.base_guids
        return here, there - here

    def next_guid(self):
        """ACE's GetNextStaticGuid over the instances here and the server folders'."""
        first = STATIC_FIRST | (self.landblock << 12)
        last = first | STATIC_SPAN
        here, there = self.guids_taken()
        used = here | there
        top = max((g for g in used if isinstance(g, int) and first <= g <= last), default=None)
        if top is None:
            return first
        if top + 1 <= last:
            return top + 1
        return next((g for g in range(first, last + 1) if g not in used), top + 1)

    def _new_row(self, wcid, like=None):
        if self.mode == INSTANCES:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            it = Item(P.INSTANCE, {"guid": f"0x{self.next_guid():08X}",
                                   "weenie_Class_Id": str(wcid), "is_Link_Child": "False",
                                   "last_Modified": f"'{now}'"})
        else:
            text = dict(GENERATOR_DEFAULTS)
            if like is not None:
                text.update({c: like.text.get(c, "NULL") for c in GENERATOR_DEFAULTS})
                text["where_Create"] = str((like.value("where_Create", 0) or 0)
                                           & ~(P.SCATTER | P.CONTAIN | P.SHOP | P.ON_TOP)
                                           | P.SPECIFIC)
            text["object_Id"] = str(self.generator)
            text["weenie_Class_Id"] = str(wcid)
            it = Item(P.GENERATOR, text)
        it.changed = True
        return it

    def add(self, wcid, cell, origin, rotation, relative=False, like=None):
        """A new row for wcid at a world pose; its index. A generator row is in its
        cell, or relative to the generator when asked (and the generator stands
        somewhere)."""
        self._step()
        it = self._new_row(wcid, like)
        kind = RELATIVE if (relative and self.anchor is not None) else IN_CELL
        self._set_pose(it, cell, origin, rotation, kind)
        self.items.append(it)
        if self.mode == INSTANCES and self.link_parent is not None \
                and self.index_of(self.link_parent) is not None:
            self._link(it, self.link_parent)      # placed "into" a linkable generator
        return len(self.items) - 1

    def add_relative(self, wcid, poses, like=None):
        """Rows relative to the generator at world poses [(origin, rotation)]."""
        if self.anchor is None:
            return []
        self._step()
        out = []
        for origin, rotation in poses:
            it = self._new_row(wcid, like)
            self._set_pose(it, self.anchor.cell, origin, rotation, RELATIVE)
            self.items.append(it)
            out.append(len(self.items) - 1)
        return out

    def move(self, i, cell, origin):
        it = self.items[i]
        got = self.pose(it)
        if got is None or not self.movable(it):
            return False
        self._step()
        kind = self.where_kind(it)
        self._set_pose(it, cell if kind == IN_CELL else got[0], origin, got[2], kind)
        return True

    def turn(self, i, heading):
        """Face a heading (ACE's set_heading: a turn about Z alone)."""
        it = self.items[i]
        got = self.pose(it)
        if got is None or not self.movable(it):
            return False
        self._step()
        self._set_pose(it, got[0], got[1], P.rotation_for_heading(heading))
        return True

    def delete(self, i):
        self._step()
        it = self.items.pop(i)
        if self.mode == INSTANCES:
            guid = it.value("guid")
            # what was linked to it is no longer a link child: left marked as one, the
            # server would never make it (WorldObjectFactory.cs:280 skips link children)
            orphans = {ln.value("child_GUID") for ln in self.links if ln.value("parent_GUID") == guid}
            keep = [ln for ln in self.links
                    if guid not in (ln.value("parent_GUID"), ln.value("child_GUID"))]
            self.dropped += len(self.links) - len(keep)
            self.links = keep
            still = {ln.value("child_GUID") for ln in self.links}
            for other in self.items:
                if other.value("guid") in orphans - still:
                    other.put(is_Link_Child="False")
            if self.link_parent == guid:
                self.link_parent = None

    # ---- links: instances made by a linkable generator -------------------------------
    def parent_of(self, i):
        """The GUID of the instance row i is linked to (its generator), or None."""
        guid = self.items[i].value("guid")
        return next((ln.value("parent_GUID") for ln in self.links if ln.value("child_GUID") == guid), None)

    def children_of(self, guid):
        """The indexes of the instances linked to the instance with this GUID."""
        kids = {ln.value("child_GUID") for ln in self.links if ln.value("parent_GUID") == guid}
        return [k for k, it in enumerate(self.items) if it.value("guid") in kids]

    def index_of(self, guid):
        return next((k for k, it in enumerate(self.items) if it.value("guid") == guid), None)

    def _link(self, it, parent_guid):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ln = Item(P.LINK, {"parent_GUID": f"0x{parent_guid:08X}", "child_GUID": f"0x{it.value('guid'):08X}",
                           "last_Modified": f"'{now}'"})
        ln.changed = True
        self.links.append(ln)
        it.put(is_Link_Child="True")

    def link(self, i, parent_guid):
        """Link instance i to the instance with `parent_guid` (one undo step): it is
        marked a link child and a link row names the pair, in place of any link it
        had. False when it is its own parent, or the parent is not an instance here."""
        if self.mode != INSTANCES or self.index_of(parent_guid) in (None, i):
            return False
        self._step()
        it = self.items[i]
        self.links = [ln for ln in self.links if ln.value("child_GUID") != it.value("guid")]
        self._link(it, parent_guid)
        return True

    def unlink(self, i):
        """Take instance i's link away (one undo step): a plain instance again."""
        if self.mode != INSTANCES or self.parent_of(i) is None:
            return False
        self._step()
        it = self.items[i]
        self.links = [ln for ln in self.links if ln.value("child_GUID") != it.value("guid")]
        it.put(is_Link_Child="False")
        return True

    def duplicate(self, i, cell, origin):
        """A copy of row i at a world spot (its facing kept); its index."""
        src = self.items[i]
        got = self.pose(src)
        if got is None:
            return None
        self._step()
        kind = self.where_kind(src)
        if self.mode == INSTANCES:
            it = self._new_row(src.value("weenie_Class_Id"))
        else:
            it = src.clone()
            it.path, it.line, it.notes = None, 0, []
            it.changed = True
        if kind == RELATIVE:
            cell = got[0]
        self._set_pose(it, cell, origin, got[2], kind if kind in (IN_CELL, RELATIVE)
                       else IN_CELL)
        self.items.append(it)
        return len(self.items) - 1

    def set_relative(self, i, relative):
        """A Specific row in its own cell or relative to the generator, kept where
        it is on the map. `cell` for a row made in-cell is the BSP's."""
        it = self.items[i]
        kind = self.where_kind(it)
        want = RELATIVE if relative else IN_CELL
        if kind not in (IN_CELL, RELATIVE) or kind == want or self.anchor is None:
            return False
        cell, origin, rot = self.pose(it)
        if want == IN_CELL:
            found = cell_at(self.plan, origin) if self.plan is not None else None
            cell = found if found is not None else cell
        self._step()
        self._set_pose(it, cell, origin, rot, want)
        return True

    def set_fields(self, i, **texts):
        """Set fields of row i to the texts given, as they will be written: one
        step to undo."""
        self._step()
        self.items[i].put(**texts)

    def set_radius(self, radius):
        """Set the generator's GeneratorRadius (float 43): the half side of the square
        its Scatter rows land in (GeneratorProfile.cs:354, PhysicsObj.cs:1401-1404). It
        is the weenie's, not a row's, so only Save generator writes it. One step to
        undo."""
        self._step()
        self.radius = float(radius)

    def radius_now(self, new=None):
        """The GeneratorRadius its Scatter rows are drawn with: set here, else its
        weenie file's (`facts.radius`), else `new` (None: it has none)."""
        if self.radius is not None:
            return self.radius
        if self.facts is not None and self.facts.radius is not None:
            return self.facts.radius
        return new

    def set_anchor(self, cell, origin, rotation, what=None):
        """Where the generator stands, for the preview only - or, with `what` said, a
        spot that is written some other way (a new generator's own landblock
        instance, which the Landblock page writes)."""
        self._step()
        self.anchor = Anchor(cell, origin, rotation, preview=True,
                             what=what or "a spot set on the map (not written anywhere)")

    def move_anchor(self, cell, origin, rotation=None):
        """The generator itself dragged (or, with a rotation, turned): one step to undo.
        Its rows relative to it, and those at it, go with it - they are offsets from it,
        and their own values do not change; a row in a cell of its own stays where it
        is. Returns how many rows went with it."""
        a = self.anchor
        if a is None:
            return 0
        self._step()
        moved = copy.copy(a)
        moved.cell, moved.origin = cell, origin
        if rotation is not None:
            moved.rotation = rotation
        moved.moved = True
        self.anchor = moved
        return sum(self.where_kind(it) in (RELATIVE, AT_GENERATOR) for it in self.items)

    # -- checks --
    def _cell_at(self, origin):
        """`cell_at` on this building's plan, each spot worked out once: the
        checks run after every edit and an edit moves one thing, so the cell of
        every thing left where it was is remembered - on the plan (`plan_memo`), so
        the next Building made on the same plan, as each answer from the worker lays
        the landblock out again, finds it too."""
        memo = plan_memo(self.plan, "cell")
        if origin not in memo:
            memo[origin] = cell_at(self.plan, origin)
        return memo[origin]

    def _adjust_at(self, origin):
        """`adjust_cell` on this building's plan, remembered as `_cell_at` is."""
        memo = plan_memo(self.plan, "adjust")
        if origin not in memo:
            memo[origin] = adjust_cell(self.plan, origin)
        return memo[origin]

    def _floor_at(self, x, y, level):
        """`floor_at` on this building's plan, remembered as `_cell_at` is."""
        memo = plan_memo(self.plan, "floor")
        key = (x, y, level)
        if key not in memo:
            memo[key] = floor_at(self.plan, x, y, level)
        return memo[key]

    def checks(self, level_of=None, only=None):
        """[(index, what is wrong)] - shown, never fixed. `only`: of that item alone."""
        out = []
        for i, it in enumerate(self.items):
            if only is not None and i != only:
                continue
            got = self.pose(it)
            if got is None:
                continue
            cell, origin, _r = got
            kind = self.where_kind(it)
            if self.mode == GENERATOR and kind in (IN_CELL, RELATIVE) \
                    and self.anchor is not None:
                base = self.base_spot()
                gen_lb = landblock_after(base[0], *base[1][:2])
                lb = landblock_after(cell, origin[0], origin[1])
                if lb != gen_lb:
                    out.append((i, f"its spot is on landblock 0x{lb:04X}, not the "
                                   f"generator's 0x{gen_lb:04X}: ACE will not spawn it "
                                   f"(VerifyLandblock)"))
            elif self.mode == INSTANCES and (cell >> 16) & 0xFFFF != self.landblock:
                out.append((i, f"its cell 0x{cell:08X} is on another landblock"))
            if self.mode == INSTANCES:
                out += [(i, what) for what in self._clashes(it)]
            if self.plan is None or kind not in (IN_CELL, RELATIVE):
                continue
            # on open land (a cell under 0x0100 the server's dungeon cell choice leaves
            # there) there is no floor plan or room to look for: the ground is
            # core/placeland.py's, said by the server's check
            outdoors = (cell & 0xFFFF) < INDOOR_FIRST and self._adjust_at(tuple(origin)) is None
            level = level_of(cell, origin[2]) if level_of is not None else None
            if not outdoors and self._floor_at(origin[0], origin[1], level) is None:
                out.append((i, "no floor under it"))
            why = self.no_room(it, cell, origin, _r)
            if why:
                out.append((i, why))
            else:
                out += [(i, what) for what in self._server_check(it, cell, origin, _r)]
            if kind == IN_CELL and cell in getattr(self.plan, "past", ()):
                # the landblock's own list of cells stops at its count
                # (Physics/Common/Landblock.cs:676-694, ACE 7aab12b), but a cell named is
                # loaded whatever its number (LScape.cs:146-160): made there, warned of
                out.append((i, f"its cell 0x{cell:08X} is past this landblock's count of "
                               f"{self.plan.num_cells:,} cells: the server makes it there "
                               f"because the cell is named, but the landblock's own list of cells "
                               f"leaves it out, and that part of the map is hidden unless the "
                               f"Legend's \"Cells past the count\" is ticked"))
            if kind == IN_CELL and not outdoors:
                found = self._cell_at(tuple(origin))
                if found is None:
                    out.append((i, f"its spot is inside none of the landblock's cells "
                                   f"(it says 0x{cell:08X})"))
                elif found != cell:
                    out.append((i, f"its spot is inside cell 0x{found:08X}, but it "
                                   f"says 0x{cell:08X}"))
        return out

    def centre_of(self, wcid):
        """The centre of a thing's first sphere, as the server takes it; None while
        its Setup is not known yet, and the reason, as text, when it cannot be (its
        model not in the dat, its weenie not found): nothing is guessed."""
        got = self.sphere_of(wcid) if self.sphere_of is not None else None
        return tuple(got) if isinstance(got, (tuple, list)) else got

    def _server_check(self, it, cell, origin, rotation):
        """What the server's walls check says of a thing that has room (`wall_of`),
        or why it is not checked."""
        wcid = it.value("weenie_Class_Id")
        if wcid == LINK_SPOT:
            return []
        centre = self.centre_of(wcid)
        if isinstance(centre, str):
            return [Said(f"{NOT_CHECKED}{centre}.", f"{NOT_CHECKED}{getattr(centre, 'tip', centre)}")]
        if centre is None or self.wall_of is None:
            return []
        got = self.wall_of(it, cell, tuple(origin), tuple(rotation))
        said = got.check() if got is not None else ""
        return [said] if said else []

    def no_room(self, it, cell, origin, rotation):
        """Why the server will not make this thing where it stands (`spawn_cell`),
        or "" when it would find it a cell, or when that cannot be known (a link
        spot, which is never put in the world; a Setup not known). Kept per spot for
        as long as the plan is the same one."""
        if self.plan is None or it.value("weenie_Class_Id") == LINK_SPOT:
            return ""
        found = self._adjust_at(tuple(origin))
        used = found if found is not None else cell
        if not valid_cell(used):
            return Said(f"{NO_ROOM}: the server never uses its cell number.",
                        f"{NO_ROOM}: the server will not spawn it - its cell number "
                        f"0x{used:08X} is not one the server makes anything in.")
        centre = self.centre_of(it.value("weenie_Class_Id"))
        if not isinstance(centre, tuple):
            return ""
        key = (cell, tuple(origin), tuple(rotation), centre)
        memo = plan_memo(self.plan, "room")
        if key not in memo:
            memo[key] = spawn_cell(self.plan, cell, tuple(origin), tuple(rotation), centre,
                                   found)
        if memo[key] is not None:
            return ""
        if self._cell_at(tuple(origin)) is None:
            return Said(f"{NO_ROOM}: its spot is in no room.",
                        f"{NO_ROOM}: the server will not spawn it - its spot is inside none "
                        f"of the landblock's cells, nor is the point {centre[2]:.2f} m up "
                        f"where the centre of its body would be.")
        return Said(f"{NO_ROOM}: its body's centre, {centre[2]:.2f} m up, is in no room.",
                    f"{NO_ROOM}: the server will not spawn it - {centre[2]:.2f} m up, where "
                    f"the centre of its body would be, is inside none of the landblock's "
                    f"cells: a shell under a roof, or a gap between rooms.")

    # -- base ACE's rows and the whole landblock --
    def base_missing(self, base_rows):
        """Base ACE's instance rows on this landblock that a file written now would
        leave out - so take off the server, a landblock file deleting the whole
        landblock first (LandblockInstanceWriter.cs:23-26) - and that were never
        part of what is built here: hidden, cleared, or missing from the file
        opened. One taken away here with Delete is meant, and not among them. A row
        counts as kept while a row of the same GUID and WCID is here."""
        have = {_pair(it) for it in self.items}
        return [r for r in base_rows
                if _pair(r) not in have and _pair(r) not in self.started]

    def include(self, rows, links=()):
        """Put base ACE's rows back (one undo step), with their links. A row here
        that holds one of their GUIDs for another weenie is given a new GUID first,
        as ACE's GetNextStaticGuid picks one, its own links following it.
        Returns [(old GUID, new GUID)] of the rows renumbered."""
        self._step()
        renumbered = []
        back = {r.value("guid") for r in rows}
        self.base_guids = set(self.base_guids) | back     # so next_guid passes them over
        for it in list(self.items):
            old = it.value("guid")
            if old not in back:
                continue
            new = self.next_guid()
            it.put(guid=f"0x{new:08X}")
            for ln in self.links:
                for col in ("parent_GUID", "child_GUID"):
                    if ln.value(col) == old:
                        ln.put(**{col: f"0x{new:08X}"})
            renumbered.append((old, new))
        for r in rows:
            self.items.append(Item.of(r))
        have = {(ln.value("parent_GUID"), ln.value("child_GUID")) for ln in self.links}
        for ln in links:
            key = (ln.value("parent_GUID"), ln.value("child_GUID"))
            if key[0] in back and key not in have:
                self.links.append(Item.of(ln))
        self.started |= {_pair(r) for r in rows}
        return renumbered

    def _clashes(self, it):
        """What the server folders give this instance's GUID to besides it."""
        guid = it.value("guid")
        if self.server is None or not isinstance(guid, int):
            return []
        mine = os.path.normcase(os.path.abspath(it.path)) if it.path else None
        seen = [s for s in self.server.seen(guid)
                if mine is None or os.path.normcase(os.path.abspath(s.path)) != mine]
        rows = [s for s in seen if s.kind == placeguids.INSTANCE]
        out = []
        for s in rows:
            if s.same_row(it.text) or (it.first is not None and s.same_row(it.first)):
                continue
            if s.wcid != it.value("weenie_Class_Id"):
                what = f"weenie {s.wcid}"
            else:
                what = "the same weenie in another place"
            out.append(f"its GUID 0x{guid:08X} is used in the server folders for {what} "
                       f"({s.where()})")
        if not rows and seen and it.first is None:
            out.append(f"its GUID 0x{guid:08X} is named by a link row in the server "
                       f"folders ({seen[0].where()})")
        return out

    # -- writing --
    def base_kept(self, base_rows):
        """The rows here that are Base ACE's own as its file has them (`base_rows`): the same GUID and WCID in
        the same cell, place and turn. One moved or turned here, or read from another file with another place
        (a file opened), is the project's, not Base ACE's. In the order they stand here."""
        cols = ("obj_Cell_Id",) + POSITION + ANGLES
        theirs = {_pair(r): tuple(r.value(c) for c in cols) for r in base_rows}
        return [it for it in self.items if theirs.get(_pair(it)) == tuple(it.value(c) for c in cols)]

    def instances_sql(self, names=None, leave_out=()):
        """The landblock's instance rows, as LandblockInstanceWriter writes them. `leave_out`, GUIDs of rows
        not written (Save's "Only the project's own", 6a), their links with them."""
        names = names or {}
        out = [f"DELETE FROM `landblock_instance` WHERE `landblock` = 0x{self.landblock:04X};",
               ""]
        gone = set(leave_out)
        rows = sorted((it for it in self.items if it.value("guid") not in gone), key=lambda it: it.value("guid", 0))
        wcid_of = {it.value("guid"): it.value("weenie_Class_Id") for it in rows}
        under = {}                      # parent GUID -> its links, found once (not per row)
        for ln in self.links:
            if ln.value("child_GUID") not in gone:
                under.setdefault(ln.value("parent_GUID"), []).append(ln)
        for n, it in enumerate(rows):
            if n:
                out.append("")
            out.append("INSERT INTO `landblock_instance` (`guid`, `weenie_Class_Id`, "
                       "`obj_Cell_Id`, `origin_X`, `origin_Y`, `origin_Z`, `angles_W`, "
                       "`angles_X`, `angles_Y`, `angles_Z`, `is_Link_Child`, "
                       "`last_Modified`)")
            wcid = it.value("weenie_Class_Id")
            kept = it.label()
            if not it.changed:
                note = " " + kept if kept else ""
            else:
                label = names.get(wcid)
                note = f" /* {label} */" if label else (" " + kept if kept else "")
            cell = it.value("obj_Cell_Id", 0)
            link = it.value("is_Link_Child")
            values = ", ".join(it.text.get(c) or "NULL" for c in POSITION + ANGLES)
            out.append(f"VALUES (0x{it.value('guid'):08X}, {str(wcid).rjust(5)}, "
                       f"0x{cell:08X}, {values}, {str(bool(link)).rjust(5)}, "
                       f"{it.text.get('last_Modified')});{note}")
            kept = it.kept_teleloc()
            out.append(kept if kept is not None and not it.changed
                       else teleloc(cell, it.origin(), it.rotation()))
            mine = sorted(under.get(it.value("guid"), ()),
                          key=lambda ln: ln.value("child_GUID", 0))
            if mine:
                out.append("")
                out.append("INSERT INTO `landblock_instance_link` (`parent_GUID`, "
                           "`child_GUID`, `last_Modified`)")
                for k, ln in enumerate(mine):
                    child = ln.value("child_GUID")
                    note = " " + ln.label() if ln.label() else ""     # links are kept as read
                    if not note and ln.changed:
                        # one made here: named as ACE's writer names a link's child
                        # (LandblockInstanceWriter.cs: "Name (WCID)")
                        kid = wcid_of.get(child)
                        if names.get(kid):
                            note = f" /* {names[kid]} ({kid}) */"
                    head = "VALUES (" if k == 0 else "     , ("
                    out.append(f"{head}0x{ln.value('parent_GUID'):08X}, 0x{child:08X}, "
                               f"{ln.text.get('last_Modified')}){note}"
                               + (";" if k == len(mine) - 1 else ""))
        return "\n".join(out) + "\n"

    # -- SQL typed back in (a landblock tab's SQL view) --
    def _fits(self, rows):
        """Why rows read from typed SQL cannot be this building's, or None."""
        for r in rows:
            if self.mode == INSTANCES:
                cell = r.value("obj_Cell_Id", 0)
                if not isinstance(cell, int) or (cell >> 16) & 0xFFFF != self.landblock:
                    shown = f"0x{cell:08X}" if isinstance(cell, int) else repr(cell)
                    return (f"cell {shown} is not on landblock 0x{self.landblock:04X}: "
                            "a landblock's file holds its own instances alone")
                if not isinstance(r.value("guid"), int) or not isinstance(r.value("weenie_Class_Id"), int):
                    return "an instance needs a guid and a weenie_Class_Id that are numbers"
            elif r.value("object_Id") not in (self.generator, None):
                return (f"that row is generator {r.value('object_Id')}'s; the rows built here "
                        f"are {self.generator}'s")
        return None

    @staticmethod
    def _take(item, row, skip=()):
        """Give `item` every field text of `row` that differs. True when one did."""
        texts = {c: t for c, t in row.text.items() if c not in skip and item.text.get(c) != t}
        item.put(**texts)
        return bool(texts)

    def take_all(self, reading):
        """Every row from SQL typed for the whole of what is built, as one step: an
        instance is matched by its GUID (fields that differ set; a GUID not here
        added as read; one no longer in the text removed, the links those of the
        text), a generator's rows by their order. Returns (changed, why not)."""
        if self.mode == INSTANCES:
            rows, links = reading.instances, reading.links
            if reading.generators:
                return False, "generator rows are not part of a landblock's instances"
        else:
            rows, links = reading.generators, []
            if reading.instances:
                return False, "landblock instances are not part of a generator's rows"
        why = self._fits(rows)
        if why:
            return False, why
        before = self._state()
        changed = False
        if self.mode == INSTANCES:
            guids = [r.value("guid") for r in rows]
            if len(set(guids)) != len(guids):
                twice = next(g for g in guids if guids.count(g) > 1)
                return False, f"GUID 0x{twice:08X} is given to two instances"
            have = {it.value("guid"): it for it in self.items}
            items = []
            for r in rows:
                it = have.get(r.value("guid"))
                if it is None:
                    it, changed = Item.of(r), True
                else:
                    changed = self._take(it, r) or changed
                items.append(it)
            changed = changed or len(items) != len(self.items)
            new_links = [Item.of(ln) for ln in links if ln.value("parent_GUID") in set(guids)]
            if [(ln.value("parent_GUID"), ln.value("child_GUID")) for ln in new_links] != \
                    [(ln.value("parent_GUID"), ln.value("child_GUID")) for ln in self.links]:
                changed = True
                self.links = new_links
            self.items = items
        else:
            for k, r in enumerate(rows):
                if k < len(self.items):
                    changed = self._take(self.items[k], r, ("object_Id",)) or changed
                else:
                    self.items.append(Item.of(r))
                    changed = True
            if len(rows) < len(self.items):
                del self.items[len(rows):]
                changed = True
        if changed:
            self._push(before)
        return changed, None

    def generator_rows(self):
        """The rows as the weenie parser holds them, for WeenieWriter, made from
        their texts; a row not changed keeps the comment it was read with. (Taking
        an unchanged row's parsed dict instead was tried and dropped: on every
        generator row of ACE-World-16PY and its patches it wrote the same bytes.)"""
        out = []
        for it in self.items:
            row = {c: P.value_of(it.text.get(c)) for c in GENERATOR_COLS}
            if not it.changed and it.label() is not None:
                row["_comment"] = it.label()[2:-2].strip()
            row["object_Id"] = self.generator
            out.append(row)
        return out


def instances_with_moved(reading, landblock, plan, guid, cell, origin, rotation, names=None):
    """The landblock's instance SQL with one instance - a generator's own, dragged on
    the map while its rows were built - written where it now stands; None when the
    rows have no instance of that GUID on the landblock."""
    b = Building.for_instances(reading, landblock, plan)
    k = next((k for k, it in enumerate(b.items) if it.value("guid") == guid), None)
    if k is None:
        return None
    it = b.items[k]
    it.put(obj_Cell_Id=f"0x{cell:08X}")
    it.put_place(origin, rotation)
    return b.instances_sql(names)


# ---- templates for rows relative to the generator ----------------------------
def ring(count, radius, facing="outward"):
    """[(dx, dy, heading)] around the generator, as seen with it facing north:
    the first due north, then clockwise. Facing outward, inward, or north."""
    out = []
    for k in range(max(int(count), 0)):
        bearing = 360.0 * k / count
        b = math.radians(bearing)
        h = {"outward": bearing, "inward": (bearing + 180.0) % 360.0}.get(facing, 0.0)
        out.append((radius * math.sin(b), radius * math.cos(b), h))
    return out


def line(count, spacing, heading=0.0):
    """[(dx, dy, heading)]: count in a row going away along a bearing, the first
    one spacing out from the generator, each facing that bearing."""
    b = math.radians(heading)
    return [(spacing * (k + 1) * math.sin(b), spacing * (k + 1) * math.cos(b), heading)
            for k in range(max(int(count), 0))]


def grid(columns, rows, spacing, heading=0.0):
    """[(dx, dy, heading)]: columns x rows centred on the generator."""
    out = []
    for r in range(max(int(rows), 0)):
        for c in range(max(int(columns), 0)):
            out.append(((c - (columns - 1) / 2.0) * spacing,
                        ((rows - 1) / 2.0 - r) * spacing, heading))
    return out


def template_poses(anchor, offsets):
    """World [(origin, rotation)] for template offsets taken in the generator's own
    frame: turned and moved with it, as the server lays out relative rows."""
    out = []
    for dx, dy, h in offsets:
        off = P.rotate(anchor.rotation, (dx, dy, 0.0))
        here = P.heading_of(*anchor.rotation)
        out.append(((anchor.origin[0] + off[0], anchor.origin[1] + off[1],
                     anchor.origin[2] + off[2]),
                    P.rotation_for_heading((here + h) % 360.0)))
    return out


# ---- scatter rows -------------------------------------------------------------
def scatter_squares(rows, things, facts):
    """[(x, y, radius or None, generator thing, row)] for each Scatter row whose
    generator is drawn: the centre of the square a scattered thing lands in, on the
    generator, moved by the row's offset unturned when its cell is 0. The square is
    twice the GeneratorRadius wide and tall: the server moves X and Y independently
    by up to the radius (GeneratorProfile.cs:352-393, PhysicsObj.cs:1401-1404)."""
    by_gen = {}
    for row in rows:
        where = row.value("where_Create", 0) or 0
        if where & P.SCATTER and not where & P.SPECIFIC:
            by_gen.setdefault(row.value("object_Id"), []).append(row)
    out = []
    for t in things:
        for row in by_gen.get(t.wcid, ()):
            x, y = t.origin[0], t.origin[1]
            if not (row.value("obj_Cell_Id", 0) or 0):
                x += float(row.value("origin_X", 0.0) or 0.0)
                y += float(row.value("origin_Y", 0.0) or 0.0)
            f = facts.get(t.wcid)
            out.append((x, y, f.radius if f is not None else None, t, row))
    return out


# ---- the weenie file the generator came from ------------------------------------
def weenie_file_roundtrips(path, lookups=None):
    """(weenie, newline, None) when the file reads and the weenie writer gives it
    back byte for byte; (None, None, why) when not."""
    from core.weenie.sqlread import SqlParseError, parse, read_text
    from core.weenie.sqlwrite import WeenieWriter
    try:
        with open(path, "rb") as fh:          # never the library's: `_weenie_file` refuses it first
            raw = fh.read()
        text, newline = read_text(path)
        w = parse(text, path)
    except (OSError, UnicodeDecodeError, ValueError, SqlParseError) as err:
        return None, None, f"it will not read: {err}"
    w.newline = newline
    try:
        again = WeenieWriter(lookups, strict=False).write(w)
    except Exception as err:                           # noqa: BLE001 - said, not raised
        return None, None, f"the weenie writer cannot write it: {err}"
    if again.replace("\n", newline).encode("utf-8") != raw:
        return None, None, ("written back unchanged it would not be byte for byte the "
                            "same, so it is left alone")
    return w, newline, None


def weenie_with_rows(weenie, rows, lookups=None):
    """The weenie's text with its generator rows replaced."""
    from core.weenie.sqlwrite import WeenieWriter
    w = copy.deepcopy(weenie)
    if rows:
        w.tables["weenie_properties_generator"] = rows
    else:
        w.tables.pop("weenie_properties_generator", None)
    return WeenieWriter(lookups, strict=False).write(w)


def generator_rows_sql(wcid, rows, lookups=None):
    """Just the generator's INSERT, to paste."""
    from core.weenie.model import Weenie
    from core.weenie.sqlwrite import WeenieWriter
    if not rows:
        return ""
    w = Weenie(class_id=wcid)
    w.tables["weenie_properties_generator"] = rows
    return "\n".join(WeenieWriter(lookups, strict=False).table_generator(w)) + "\n"


# ---- a hot spot's and a pressure plate's reach, drawn on the map -------
#
# Read in ACEmulator/ACE @ aadedb3, paths under Source/ACE.Server/.
#
# **What touches.** A player who moves is moved by a transition from where he was to where
# the client says (Physics/PhysicsObj.cs:4294 `update_object_server_new`, from
# WorldObjects/Player_Tick.cs:471); every object it meets is tracked and reported
# (PhysicsObj.cs:4351-4358, `track_object_collision` 4053-4065: an object with Static set is
# reported as the environment instead, 4055-4056; the same after any physics move, `handle_all_collisions` 2655-2664). The report
# (3339-3377) calls the player's own OnCollideObject, which passes it to a Hotspot or a
# PressurePlate unless that object's ReportCollisions is false (WorldObjects/Player.cs:370-387). What the transition meets of an
# object (PhysicsObj.cs:381-452): when any of its parts' models has physics polygons - a
# physics BSP (PartArray.cs:58-70, Physics/Common/GfxObj.cs:52-62; the GfxObj's own flag,
# ACE.DatLoader/FileTypes/GfxObj.cs:42-46) - those polygons (446-450); otherwise the Setup's
# cylinders when it has any, else its spheres (412-441), each times the object's scale -
# ObjScale, PropertyFloat 39 DefaultScale (WorldObjects/WorldObject_Properties.cs:917-921),
# set as the physics scale at WorldObject.cs:174 (PhysicsObj.cs:1386-1391) - Sphere.cs:264-267,
# CylSphere.cs:67-72 and 344-352. A player is met when his own body (two balls of 0.48 m, at
# 0.475 m and 1.35 m high, in the library's reading of a real dat) reaches the shape, so the
# circle is the shape's reach with his balls added (`_met`, the Encounters page's own test,
# `core.encounter.reach.shape_reach`), at the height of his balls; the shape's heights are not drawn.
#
# **A hot spot** is the class `Hotspot` (WorldObjects/Hotspot.cs), made for WeenieType HotSpot
# and no other type (Factories/WorldObjectFactory.cs:105-106 and 220-221; nothing derives from
# it). A report adds the creature (Hotspot.cs:39-58), and each cycle it acts only on those still
# touching it by `is_touching` (Hotspot.cs:147-162; PhysicsObj.cs:485-528): the player's spheres
# against the hot spot's Setup's spheres and cylinders as the Setup has them, unscaled (the
# Setup's lists are never scaled: Physics/Setup.cs:68-72, PartArray.cs:173-176, 231-234 and
# 529-545). So one at scale 1 or more acts within its Setup's own shape, and one below 1 first
# touches within the shape scaled down, then keeps touching out to the Setup's own: the circle
# is the Setup's radius times the scale, never more than the Setup's own. A hot spot whose
# model has a physics shape of its own is first touched on that shape: its circle is the most
# it reaches, and the words say so.
#
# **A pressure plate** is the class `PressurePlate` (WorldObjects/PressurePlate.cs), made for
# WeenieType PressurePlate and no other type (WorldObjectFactory.cs:123-124 and 238-239;
# nothing derives from it). It acts on the report itself (PressurePlate.cs:52-55): on a player
# only, at most once in 2 seconds, then as `OnActivate` says (60-94); there is no test each
# cycle. So its reach is its Setup's shape times its scale, larger or smaller, as the
# transition meets it; and where its model has a physics shape of its own, that shape is what
# is met, not one ball or column: no circle. Whether it has one is told by the parts' models
# in the open portal dat, which the toolkit's library does not keep: with no dat answering, a
# pressure plate gets no circle.
#
# Its centre is where the thing stands; a Setup whose touch is not one shape centred on it
# (`touchshapes.Touch.is_round`) gets no circle, never a guessed one.
HOT_SPOT = 13            # WeenieType HotSpot (core.enums: ENUMS["WeenieType"]["HotSpot"])
PRESSURE_PLATE = 24      # WeenieType PressurePlate (core.enums: ENUMS["WeenieType"]["PressurePlate"])
TOUCHERS = {HOT_SPOT: "Hot spot", PRESSURE_PLATE: "Pressure plate"}


class HotReach:
    """A hot spot's or a pressure plate's circle on the map: `radius` in metres, or None for no
    circle; `words`, what the picked thing's text and the Legend say of it; `what`, "Hot spot"
    or "Pressure plate"."""
    __slots__ = ("radius", "words", "what")

    def __init__(self, radius, words, what="Hot spot"):
        self.radius, self.words, self.what = radius, words, what


def reach_row_text(what):
    """The Legend's row for one kind's circles ("Hot spot" or "Pressure plate"): each kind
    has its own row and tick, shown only while that kind is laid out."""
    return f"{what} reach"


SIGNAL_HEARING = "Signal hearing"


def hear_reach(f, bodies):
    """The signal-hearing circle of a weenie placed on the map (`HotReach`, what "Signal hearing"),
    or None when its weenie does not hear local signals (HearLocalSignals, PropertyInt 290, 0
    or unset). Read in ACE (ACEmulator/ACE @ 7aab12b): Entity/Landblock.cs:986-999 `EmitSignal`
    hands a signal to every object on the SAME landblock whose HearLocalSignals is set when
    `emitter.IsWithinUseRadiusOf(wo, wo.HearLocalSignalsRadius)`; WorldObjects/Use.cs:50-64
    compares the cylinder distance (edge to edge, both bodies' radius and height) with that
    radius; an unset HearLocalSignalsRadius reads 0 (WorldObject_Properties.cs:3076-3079). So
    the circle is the listener's radius plus its own body radius; the sender's body adds more,
    and is not drawn. `bodies` the Setup's spheres [(x, y, z, radius)] as the dat has them
    (None: not known); the body is the biggest sphere, times the weenie's scale. Where it is
    not known the circle is the radius alone and the words say so."""
    if f is None or not getattr(f, "hears", 0):
        return None
    reach = float(f.hear_radius or 0)
    body = None
    if bodies:
        body = max(s[3] for s in bodies) * (f.scale if f.scale else 1.0)
    if body is None:
        circle = reach
        size = "Body size not known, so the circle is the radius alone."
    else:
        circle = reach + body
        size = f"Its own body's radius ({body:.2f} m) is included."
    words = (f"Hears local signals within {reach:g} m of its edge; only on this landblock. "
             f"{size} The sender's own body adds more, and is not drawn.")
    if not circle:
        return HotReach(None, words + " No circle: its radius is 0 and its body size is not known.",
                        SIGNAL_HEARING)
    return HotReach(circle, words, SIGNAL_HEARING)


def _met(touch, scale, body):
    """How far across the ground from a Setup's middle a player's body meets its one shape at
    `scale` (the shape's size and height scaled, as Sphere.cs:264-267 and CylSphere.cs:67-72 do),
    or None when his balls are too high or too low to meet it: the shape's radius and the
    player's own, taken at the height his balls are (`core.encounter.reach.shape_reach`, the
    same test as the Encounters page's reach)."""
    from core.encounter import reach as RCH
    z = (touch.low if touch.kind == RCH.CYLINDER else touch.centre_z) * scale
    return RCH.shape_reach(touch.kind, z, touch.radius * scale, touch.height * scale, body)


def hot_reach(f, from_dat, library):
    """The reach of a weenie placed on the map (`HotReach`), or None when it is neither a hot
    spot nor a pressure plate. `f` its `placement.Facts` (None: not found); `from_dat` what
    the open portal dat says of its Setup, (`Footprints.touch`: a Touch, False for a Setup with
    no shape, None for one the dat lacks; `Footprints.own_shape`), or None when no dat
    answered; `library` the shipped graphic sizes (`core.dat.graphicsizes.load()`, asked with
    .get), used for the touch when the dat has no answer."""
    from core.dat import touchshapes as TS
    what = TOUCHERS.get(f.weenie_type) if f is not None else None
    if what is None:
        return None
    plate = f.weenie_type == PRESSURE_PLATE
    if not f.setup:
        return HotReach(None, "No circle: its weenie names no Setup, so what it touches is not known.", what)
    setup = f"Setup 0x{f.setup:08X}"
    touch, own = from_dat if from_dat is not None else (None, None)
    where = "your portal dat"
    if touch is None:
        row = library.get(f.setup) if library is not None else None
        touch, where = (row.as_touch() if row is not None else None), "the toolkit's library"
        if row is not None and touch is None:
            touch = False
    if touch is None:
        return HotReach(None, f"No circle: its {setup} is in neither your portal dat nor the "
                              f"toolkit's library, so its touch shape is not known.", what)
    if plate and own:
        return HotReach(None, f"No circle: its {setup}'s model has a physics shape of its own (your "
                              f"portal dat), and that is what a player steps on, not one ball or "
                              f"column.", what)
    if plate and own is None:
        return HotReach(None, f"No circle: whether its {setup}'s model has a physics shape of its own, "
                              f"which a player would step on in place of its touch shape, is read "
                              f"from your portal dat, which has not told it (no dat open, or the Setup or one of "
                              f"its models not in it).", what)
    if touch is False or not touch.shapes:
        return HotReach(None, f"No circle: its {setup} has no touch shape ({where}): by itself it "
                              f"touches nobody.", what)
    if not touch.is_round:
        return HotReach(None, f"No circle: its {setup}'s touch is not one shape centred where it "
                              f"stands ({where}): {TS.facts(touch)[0]}", what)
    scale = f.scale if f.scale is not None else 1.0
    from core.encounter import reach as RCH
    body = getattr(library, "body", None) or RCH.PLAYER
    radius = _met(touch, scale if plate else min(1.0, scale), body)
    shape = TS.facts(touch)[0]
    if radius is None:
        return HotReach(None, f"No circle: its {setup}'s shape is too high or too low for a player's body "
                              f"to meet standing on the ground.", what)
    own_radius = max(b[3] for b in body)
    words = (f"Reach {TS.size_words(radius)} from where it stands: {shape[0].lower()}{shape[1:-1]}, "
             f"{setup}, from {where}, and the player's own body (his balls reach {own_radius:.2f} m "
             f"out), since it is his body the server tests against it.")
    if plate:
        if scale != 1.0:
            words += f" Times its scale (\u00d7{scale:g}), as the server meets it."
        words += " It acts on a player at most once in 2 seconds."
        return HotReach(radius, words, what)
    if scale > 1.0:
        words += (f" Its scale (\u00d7{scale:g}) does not widen it: the server keeps touching "
                  f"only within the Setup's own size.")
    elif scale < 1.0:
        words += (f" Its scale (\u00d7{scale:g}) narrows where a touch starts; someone touched "
                  f"stays touched out to {TS.size_words(_met(touch, 1.0, body) or radius)}.")
    if own:
        words += (" Its model has a physics shape of its own, where a touch starts: the circle is "
                  "the most it reaches.")
    return HotReach(radius, words, what)
