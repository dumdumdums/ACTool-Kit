"""Scatter odds: for a generator's row whose where_Create is Scatter, how much of the
square the server scatters it over works, and how often each thing the row makes is
made. No Qt; run on the Landblock editor's worker inside the placement check
(core/placeworld.py, `check_all`), and by `tools/check placement server.py`.

Read line for line from ACEmulator/ACE @ aadedb3, Source/ACE.Server/ unless said.

**Where a scattered thing starts** (`start`; Entity/GeneratorProfile.cs:352-393):
`Spawn_Scatter` copies the generator's Location - where the server left it, its move
and drop included (core/placeworld.py, "A generator's rows start from where the
server leaves it") - with its cell and its rotation; adds the row's offset, unturned,
when the row's obj_Cell_Id is 0 (:371-376); lifts it 0.05 m (:378); and hands the
physics a SetPosition of RandomScatter with the GeneratorRadius (float 43, 0 when
unset, :354) as both RadX and RadY and SetPosition.Default_NumTries, 20 tries
(Physics/Common/SetPosition.cs:38-49; :386). `EnterWorld` -> `AddPhysicsObj`
(WorldObjects/WorldObject.cs:184-218) -> `enter_world` -> `SetPositionInternal`
(Physics/PhysicsObj.cs:1338-1351), which, the object carrying a ScatterPos, runs
`SetScatterPositionInternal` (:1395-1483) instead of the one spot. AddPhysicsObj's
dungeon cell choice is made on the Location, not on the ScatterPos copied before it
(GeneratorProfile.cs:386), so no try is moved into a dungeon cell by it (`place`'s
`adjust` off).

**Each try** (`try_spot`; PhysicsObj.cs:1398-1478): X and Y each moved by
`ThreadSafeRandom.Next(-1, 1)` - uniform from -1 up to 1 (ACE.Common/
ThreadSafeRandom.cs:17-21) - times the radius, so the spot is uniform over a square
twice the radius wide, centred on the start (:1403-1404). Then:

- the start's cell outdoors (a low word under 0x0100): X and Y held to 0.5-191.5
  (:1407-1411), the land cell worked out again from them (`LandDefs.AdjustToOutside`,
  core/placeland.py `outside`), and the triangle under the spot must face up at
  least FloorZ (`find_terrain_poly`, `is_valid_walkable`, :1415-1424; LandCell.cs:
  258-269, PhysicsObj.cs:2861-2864) - else the try is passed over (`continue`); in a
  land cell with no building the spot is set 0.05 m over the ground there
  (`Landblock.GetZ`, Physics/Common/Landblock.cs:125-137) unless that is more than
  10 m from where it stood (ScatterThreshold_Z, :1393, 1431-1443: then left at its
  height); in a land cell holding a building its height is left as it was;
- indoors: the first of the landblock's rooms 0x0100 to 0x0100 + NumCells - 1, by
  id, whose `point_in_cell` holds the spot (`get_envcells`, Landblock.cs:676-694;
  :1459-1474) - none, and the try is passed over; the spot's height is the start's;
- then the same placement check as any thing (`SetPositionInternal(newPos, ...)`,
  :1476; core/placephysics.py, core/placeworld.py, core/placeland.py), and OK ends
  the tries (:1477).

A try passed over is still one of the 20. A try whose body's centre is in no room
(`AdjustPosition` finding no cell, PhysicsObj.cs:1281-1289) returns OK with the
object in no cell: the tries end there, and AddPhysicsObj, finding no CurCell
(WorldObject.cs:209-217), makes nothing - so such a spot **ends** the tries
(`ENDS`), where any other refusal lets the next try go (`FAILS`). After the last
try the thing is not made (GeneratorProfile.cs:299-310, said in a server's log at
Debug only).

**The chance** (`made_chance`). With w the share of the square that works, f the
share whose try fails and lets the next go, and e the share that ends the tries, a
thing is made when some try works before one ends them: w (1 + f + ... + f^19) =
w (1 - f^20) / (1 - f). Spots not checked (core/placephysics.py's "Not checked",
here `UNKNOWN`, share u) make both figures a range: the share from w to w + u, the
chance from u counted as ending the tries to u counted as working.

**The grid** (`survey`). The square is tested at the middles of a 16 x 16 grid. Each
grid square whose answer differs from a neighbour's - one an edge of what works crosses
- is tested again at the middles of its own 4 x 4, so along an edge the grid is 64 x 64.
A straight edge across the square is then misjudged by at most half a small square's
width along its length: 1/128 of the square for each edge (0.8%); with the coarse grid
alone it would be 1/32 (3%). Walls, a room's outline, a floor's end, a steep slope and
the landblock's edge are such lines, and they are what makes a share under 100%: a thing
in the way in the open is moved past (phase B), and refuses a spot only where nothing
within 4 m is free - which is walls again, or a room packed full. Packed full, the
answers are scattered dots rather than lines, a finer grid would sharpen nothing, and
every such spot is a search for a free spot: so when more than 128 squares (four edges
crossing the whole square, on both sides) differ from a neighbour, none is tested again
and the coarse grid stands. What the coarse grid can miss is a patch narrower than 1/16
of the square falling between its middles. A radius of 0 is one spot. Spots held to the
same place by the 0.5-191.5 bounds are tested once. Indoors, the rooms a try looks
in are first cut to those the square's corners do not lie wholly outside of
(`candidates`): the first room by id holding each spot is the same, found among a few
rooms and not all the landblock's hundreds (the odds are the same to the last digit;
profile in the Landblock editor's notes). The time is in the Landblock
editor's notes, "Current state".

**Not modelled** (the Landblock editor's notes, open items): ACE runs all 20 tries
through one transition (SetPosition, PhysicsObj.cs:1152-1169), and its cell list is
never emptied between them (`find_cell_list` sets NumCells to 0 and leaves Cells,
ObjCell.cs:335-338; CellArray.cs) - so a later try is also tested against the walls of
rooms an earlier, failed try reached. Here every spot is tested as the first try is,
with a transition of its own, so where tries fail near other rooms the chance may be
lower on the server. The things a row makes are not in each other's way here, nor in
anything's after them (where each lands is chance), and each copy of a row has the
same odds.
"""

from core import placeedit as E
from core import placeland as PL
from core import placephysics as PP

TRIES = 20                       # SetPosition.Default_NumTries
START_LIFT = 0.05                # GeneratorProfile.cs:378
GROUND_LIFT = 0.05               # PhysicsObj.cs:1436
THRESHOLD_Z = 10.0               # PhysicsObj.ScatterThreshold_Z
LOW, HIGH = 0.5, 191.5           # PhysicsObj.cs:1409-1410
GRID, FINE = 16, 4               # the grid's squares a side, and each one's again at an edge
MOST_EDGES = 4 * 2 * GRID        # past this many squares on an edge, none is tested again
WORKS, FAILS, ENDS, UNKNOWN = "works", "fails", "ends", "unknown"
SCATTERED = "scattered"          # the Verdict kind of a Scatter row's odds


class Stopped(Exception):
    """`should_stop` said to stop between two spots."""


def start(spot, offset):
    """(cell, origin, rotation) a Scatter row's tries start from: the generator's
    `spot`, the row's `offset` added unturned (None for a row with a cell of its own),
    and 0.05 m up."""
    cell, origin, rotation = spot
    dx, dy, dz = offset if offset is not None else (0.0, 0.0, 0.0)
    return cell, (origin[0] + dx, origin[1] + dy, origin[2] + dz + START_LIFT), tuple(rotation)


def candidates(plan, cell, origin, radius):
    """The ids, in order, of the rooms that may hold a spot of the square of half-side
    `radius` about `origin`, indoors: every room of the landblock but those the square's
    four corners lie wholly outside of (`E.out_of_cell`). The square is at one height
    and a room is convex along the chain `E.in_cell` walks, so a room left out holds no
    spot of the square and `try_spot` finds the same first room as over all of them."""
    first = (cell & 0xFFFF0000) | E.INDOOR_FIRST
    x, y, z = origin
    r = float(radius or 0.0)
    corners = [(x - r, y - r, z), (x + r, y - r, z), (x - r, y + r, z), (x + r, y + r, z)]
    out = []
    for cid in range(first, first + getattr(plan, "num_cells", 0)):
        c = plan.cells.get(cid)
        if c is not None and not E.out_of_cell(c, corners):
            out.append(cid)
    return out


def try_spot(plan, cell, origin, x, y, rooms=None):
    """(cell, spot) where one try at (x, y) is checked, or None when the server passes
    it over: outdoors, held to the landblock, its slope tested and stood on the ground;
    indoors, the first room by id holding it (the module's docstring). `rooms` is the
    ids to look in, in order (`candidates`); None looks in all of them."""
    z = origin[2]
    if (cell & 0xFFFF) < E.INDOOR_FIRST:
        land = plan.land
        x, y = PL.outside(min(max(x, LOW), HIGH), min(max(y, LOW), HIGH))
        home = land.cell_at(x, y)
        poly = home.poly_at(x, y) if home is not None else None
        if poly is None or poly.normal[2] < PL.FLOOR_Z:
            return None
        if home.building is None:
            n = poly.normal
            ground = (z if abs(n[2]) <= PP.EPSILON
                      else -(x * n[0] + y * n[1] + poly.d) / n[2]) + GROUND_LIFT
            if abs(z - ground) <= THRESHOLD_Z:
                z = ground
        return home.cell_id, (x, y, z)
    first = (cell & 0xFFFF0000) | E.INDOOR_FIRST
    spot = (x, y, z)
    for cid in (rooms if rooms is not None
                else range(first, first + getattr(plan, "num_cells", 0))):
        c = plan.cells.get(cid)
        if c is not None and E.in_cell(c, spot):
            return cid, spot
    return None


def outcome(v):
    """What one try's Verdict means for the tries (the module's docstring)."""
    if v.kind in (PP.MADE, PP.MOVED, PP.PASSED):
        return WORKS
    if v.kind == PP.NOT_MADE:
        return ENDS if v.why == PP.WHY_NO_ROOM else FAILS
    return UNKNOWN


def made_chance(w, f):
    """The chance some one of the 20 tries works before one ends them: each works
    with w and fails, letting the next go, with f."""
    if w <= 0.0:
        return 0.0
    if f >= 1.0:
        return 0.0
    return w * (1.0 - f ** TRIES) / (1.0 - f)


def survey(cx, cy, radius, test):
    """{outcome: share of the square} of the square of half-side `radius` centred on
    (cx, cy), `test(x, y)` giving each spot's outcome (the module's docstring, "The
    grid")."""
    if radius <= 0.0:
        return {test(cx, cy): 1.0}
    side = 2.0 * radius / GRID
    x0, y0 = cx - radius, cy - radius
    base = [[test(x0 + (i + 0.5) * side, y0 + (j + 0.5) * side) for j in range(GRID)]
            for i in range(GRID)]
    shares = {}
    whole, part = 1.0 / (GRID * GRID), 1.0 / (GRID * GRID * FINE * FINE)
    edges = {(i, j) for i in range(GRID) for j in range(GRID)
             if any(0 <= a < GRID and 0 <= b < GRID and base[a][b] != base[i][j]
                    for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)))}
    if len(edges) > MOST_EDGES:          # no line to sharpen: things scattered in the open
        edges = set()
    for i in range(GRID):
        for j in range(GRID):
            got = base[i][j]
            if (i, j) not in edges:
                shares[got] = shares.get(got, 0.0) + whole
                continue
            small = side / FINE
            for a in range(FINE):
                for b in range(FINE):
                    k = test(x0 + i * side + (a + 0.5) * small, y0 + j * side + (b + 0.5) * small)
                    shares[k] = shares.get(k, 0.0) + part
    return shares


def _pct(v):
    return f"{round(100.0 * v)}%"


def _span(lo, hi):
    a, b = _pct(lo), _pct(hi)
    return a if a == b else f"{a[:-1]}-{b}"


class Odds(PP.Verdict):
    """A Scatter row's odds as a Verdict (kind SCATTERED): `shares` {outcome: share},
    `spots` how many spots were tried (`checked` of them through the placement check, the
    rest passed over or the same spot again), `unknown` the first spot's Verdict not checked (its
    line said when nothing was checked), `radius` and `start` for its tooltip."""
    __slots__ = ("shares", "spots", "unknown", "radius", "start", "touched", "checked")

    def __init__(self, shares, spots, unknown, radius, where):
        super().__init__(SCATTERED)
        self.shares, self.spots, self.unknown = shares, spots, unknown
        self.radius, self.start = radius, where
        self.touched = set()
        self.checked = 0                 # spots put through the placement check

    def share(self, k):
        return self.shares.get(k, 0.0)

    def works(self):
        """(least, most) share of the square that works."""
        w, u = self.share(WORKS), self.share(UNKNOWN)
        return w, w + u

    def chance(self):
        """(least, most) chance each thing is made after every try."""
        w, f, u = self.share(WORKS), self.share(FAILS), self.share(UNKNOWN)
        return made_chance(w, f), made_chance(w + u, f)

    def _check(self):
        if self.share(UNKNOWN) >= 1.0 and self.unknown is not None:
            return self.unknown.check()
        (wl, wh), (cl, ch) = self.works(), self.chance()
        line = (f"{_span(wl, wh)} of the square works; each thing is made "
                f"{_span(cl, ch)} of the time.")
        tip = (f"{line} The server tries up to {TRIES} spots at random, X and Y each up to "
               f"{self.radius:g} m from ({self.start[0]:.2f}, {self.start[1]:.2f}), until one "
               f"works. Of {self.spots} spots tested over the square: {_pct(self.share(WORKS))} "
               f"work, {_pct(self.share(FAILS))} fail and the next try goes")
        if self.share(ENDS):
            tip += (f", {_pct(self.share(ENDS))} end the tries (its body's centre in no room: "
                    f"nothing is made)")
        if self.share(UNKNOWN):
            why = self.unknown.check() if self.unknown is not None else ""
            tip += f", {_pct(self.share(UNKNOWN))} not checked ({getattr(why, 'tip', why)})"
        tip += f". Made after all {TRIES} tries: {100.0 * cl:.4g}%"
        if ch != cl:
            tip += f" to {100.0 * ch:.4g}%"
        return E.Said(line, tip + ".")

    def server_moves(self):
        return False

    def __repr__(self):
        return f"Odds({self.shares}, {self.spots})"


def odds(plan, spot, offset, radius, spheres, scale=1.0, weenie_type=None, wcid=None,
         world=None, me=None, step=0.0, should_stop=None, prefilter=True):
    """The Odds of a Scatter row whose generator stands at `spot` (cell, origin,
    rotation): its `offset` (None for a row with a cell of its own), the generator's
    `radius`, and the thing's body as core/placephysics.place takes it. A row never
    tried at all - its model not known, its ground not read, a link spot - gets the
    one Verdict every spot would. `should_stop` is asked between spots - the
    worker's, which also lets the window's thread run - and its yes raises Stopped."""
    cell, origin, rotation = start(spot, offset)
    r = float(radius or 0.0)
    if spheres is None:
        return PP.Verdict(PP.NOT_CHECKED, why="its model is not in your dat")
    if wcid == E.LINK_SPOT:
        return PP.Verdict(PP.NOT_PLACED, why="a link spot: the server never puts it in the world")
    if (cell & 0xFFFF) < E.INDOOR_FIRST:
        land = getattr(plan, "land", None)
        if land is None or land.landblock != (cell >> 16) & 0xFFFF:
            return PL.place_outdoors(plan, cell, origin, rotation, spheres)    # its ground's line
    rooms = None
    if prefilter and (cell & 0xFFFF) >= E.INDOOR_FIRST:
        rooms = candidates(plan, cell, origin, r)       # the rooms the square can reach
    seen, touched = {}, set()
    first, tried, placed = [None], [0], [0]

    def test(x, y):
        tried[0] += 1
        if should_stop is not None and should_stop():
            raise Stopped()
        got = try_spot(plan, cell, origin, x, y, rooms)
        if got is None:
            return FAILS
        k = (got[0], got[1])
        if k not in seen:
            placed[0] += 1
            v = PP.place(plan, got[0], got[1], rotation, spheres, scale, weenie_type, wcid,
                         world=world, me=me, lift=False, step=step, adjust=False)
            seen[k] = outcome(v)
            if v.path is not None:
                touched.update(v.path.touched)
            if seen[k] == UNKNOWN and first[0] is None:
                first[0] = v
        return seen[k]

    shares = survey(origin[0], origin[1], r, test)
    out = Odds(shares, tried[0], first[0], r, origin)
    out.touched, out.checked = touched, placed[0]
    return out
