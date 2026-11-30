"""How far a hot spot reaches a player, and whether a pattern leaves anywhere to stand
unhurt. No Qt.

**The touch test, as ACE runs it** (ACEmulator/ACE @ aadedb3, `Source/ACE.Server`):
a hot spot's tick tries each creature touching it (`WorldObjects/Hotspot.cs:154`,
`PhysicsObj.is_touching`), and `Physics/PhysicsObj.cs:478-531` tries **every one of the
player's spheres** (`PartArray.GetSphere`, the Setup's own, unscaled:
`Physics/PartArray.cs:231-234`) against every sphere and every cylinder of the hot
spot's Setup (`GetSphere`, `GetCylSphere`, `:173-176`), each in landblock coordinates:

* ball against ball, `Physics/Sphere.cs:254-259`: touching when the distance between
  the centres is **under** the sum of the radii, in three dimensions;
* ball against cylinder, `Physics/CylSphere.cs:205-215` with `PhysicsObj.cs:518-525`:
  `disp` is the player's ball centre less the cylinder's low point (its foot,
  `CylSphere.cs:56`), `radsum` the two radii less `EPSILON` (0.0002,
  `PhysicsGlobals.cs:9`); touching when the distance across the ground is at most
  `radsum`, and the ball's radius less `EPSILON` plus half the height is at least
  `|height / 2 - disp.Z|` - the ball reaches the cylinder's height band.

Neither is scaled: the hot spot's DefaultScale is not applied (the Encounters notes'
open item, "Whether scale sizes the damage area").

**The player** is two balls of radius 0.48 m, centred 0.475 m and 1.35 m off the ground
(`PLAYER`, a real dat's 0x02000001 and 0x0200004E, read Nov 22); the page reads them from
the dat when it has one (`core.dat.touchshapes.body`).

**Reach**: on flat ground, the farthest across the ground from a shape's own centre a
standing player is still touched - the largest over the player's balls. A spot's reach
about its own middle takes off how far its shape stands off the middle, so it holds in
every direction the spot may face (`spot_reach`).

**Safe places** (`pockets`): points of the pattern's ground - for rings and squares the
band from the innermost spots (the centre, with a centre spot) out to the outermost
spots' centres, for a cross or a windmill its arms from the middle out - sampled every
`STEP` of the reach, each tested against the spots near it, those touched by none
gathered into places by their nearness. Sampled, not solved: a pocket narrower than the
sampling (a quarter of the reach) can be missed; the sampled points on the outline
itself keep a ring's gaps from being missed.

**At most `MOST_SAMPLES` points**. The sampling is a quarter of the reach whatever the pattern's size, so a
spot width typed far larger than the shape that hurts - 50 m for a 0.5 m ball - sampled
about a million points across 120 m, every one tested, gathered and drawn as a mark: 47
seconds on the window's thread for one change. The points a sampling would make are
counted first (`_count`, no points made), and the sampling is made coarser until there are
at most `MOST_SAMPLES`; `Pockets.step` says what it was, so the page can say a pocket
narrower than that may be missed.
"""
import math
from dataclasses import dataclass

EPSILON = 0.0002            # ACE Physics/PhysicsGlobals.cs:9
SPHERE, CYLINDER = "sphere", "cylinder"      # as core.dat.touchshapes
PLAYER = ((0.0, 0.0, 0.475, 0.48), (0.0, 0.0, 1.35, 0.48))     # (x, y, z, radius) each ball
STEP = 0.25                 # the sampling, as a part of the reach
MOST_SAMPLES = 6000         # the most points sampled for one set of spots: a change stays quick


def shape_reach(kind, z, radius, height=0.0, body=PLAYER):
    """How far across the ground from the shape's centre a standing player is touched, or None
    when no ball of the player can reach it (too high or too low). `z` is a sphere's centre's
    height or a cylinder's foot."""
    best = None
    for _x, _y, pz, pr in body:
        if kind == CYLINDER:
            radsum = pr + radius - EPSILON
            if pr - EPSILON + height * 0.5 >= abs(height * 0.5 - (pz - z)):
                d = radsum
            else:
                continue
        else:
            rs, dz = pr + radius, abs(pz - z)
            if dz >= rs:
                continue
            d = math.sqrt(rs * rs - dz * dz)
        best = d if best is None else max(best, d)
    return best


def touch_reach(t, body=PLAYER):
    """A `core.dat.touchshapes.Touch`'s reach (its largest shape), or None."""
    z = t.low if t.kind == CYLINDER else t.centre_z
    return shape_reach(t.kind, z, t.radius, t.height, body)


def spot_reach(kind, z, radius, height=0.0, off_middle=0.0, body=PLAYER):
    """The reach about the spot's own middle, every way it may face: the shape's reach less
    how far the shape stands off the middle; None when it reaches nobody standing."""
    r = shape_reach(kind, z, radius, height, body)
    if r is None or r - off_middle <= 0:
        return None
    return r - off_middle


@dataclass
class Pockets:
    """Safe places a player can stand: how many, and the largest's width across (metres)."""
    count: int
    largest: float
    points: list            # [(x, y)] every sampled point no spot reaches
    step: float = 0.0       # how far apart the points were sampled, in metres

    @property
    def none(self):
        return self.count == 0


def _region(spots, shape, turned, step, centre):
    """The sampled ground of a set of spots (module docstring), as (x, y) points."""
    if not spots:
        return []
    t = math.radians(float(turned or 0))
    cos, sin = math.cos(t), math.sin(t)

    def unturn(x, y):       # back to the frame the shape was laid out in (first spot north)
        return x * cos - y * sin, x * sin + y * cos

    def turn(x, y):
        return round(x * cos + y * sin, 6), round(-x * sin + y * cos, 6)

    pts = []
    if shape in ("cross", "windmill"):
        bearings = sorted({round(math.atan2(s.x, s.y), 4) for s in spots if not s.centre})
        far = max(math.hypot(s.x, s.y) for s in spots)
        near = 0.0 if centre else min(math.hypot(s.x, s.y) for s in spots if not s.centre)
        n = max(int(math.ceil((far - near) / step)), 1)
        for b in bearings:
            for i in range(n + 1):
                r = near + (far - near) * i / n
                pts.append((round(r * math.sin(b), 6), round(r * math.cos(b), 6)))
        return pts
    if shape == "square":
        levels = [max(abs(a), abs(b)) for a, b in (unturn(s.x, s.y) for s in spots if not s.centre)]
        far, near = max(levels), (0.0 if centre else min(levels))
        n = max(int(math.ceil((far - near) / step)), 1)
        for i in range(n + 1):
            h = near + (far - near) * i / n
            if h <= 0:
                pts.append((0.0, 0.0))
                continue
            m = max(int(math.ceil(8 * h / step)), 4)
            for k in range(m):
                u = 8 * h * k / m                       # along the perimeter, from the north-west corner
                side, a = divmod(u, 2 * h)
                x, y = ((-h + a, h), (h, h - a), (h - a, -h), (-h, -h + a))[int(side) % 4]
                pts.append(turn(x, y))
        return pts
    dists = [math.hypot(s.x, s.y) for s in spots if not s.centre]
    far, near = max(dists), (0.0 if centre else min(dists))
    n = max(int(math.ceil((far - near) / step)), 1)
    for i in range(n + 1):
        r = near + (far - near) * i / n
        if r <= 0:
            pts.append((0.0, 0.0))
            continue
        m = max(int(math.ceil(2 * math.pi * r / step)), 6)
        pts += [(round(r * math.sin(2 * math.pi * k / m), 6), round(r * math.cos(2 * math.pi * k / m), 6))
                for k in range(m)]
    return pts


def _count(spots, shape, turned, step, centre):
    """How many points `_region` would sample, worked out without making them."""
    if not spots:
        return 0
    if shape in ("cross", "windmill"):
        bearings = {round(math.atan2(s.x, s.y), 4) for s in spots if not s.centre}
        far = max(math.hypot(s.x, s.y) for s in spots)
        near = 0.0 if centre else min(math.hypot(s.x, s.y) for s in spots if not s.centre)
        return len(bearings) * (max(int(math.ceil((far - near) / step)), 1) + 1)
    t = math.radians(float(turned or 0))
    cos, sin = math.cos(t), math.sin(t)
    if shape == "square":
        levels = [max(abs(s.x * cos - s.y * sin), abs(s.x * sin + s.y * cos)) for s in spots if not s.centre]
        per = 8.0
        least = 4
    else:
        levels = [math.hypot(s.x, s.y) for s in spots if not s.centre]
        per = 2 * math.pi
        least = 6
    far, near = max(levels), (0.0 if centre else min(levels))
    n = max(int(math.ceil((far - near) / step)), 1)
    total = 0
    for i in range(n + 1):
        r = near + (far - near) * i / n
        total += 1 if r <= 0 else max(int(math.ceil(per * r / step)), least)
    return total


def sampling(spots, reach, shape="ring", turned=0.0, most=None):
    """How far apart the ground of a set of spots is sampled: a quarter of the reach, made
    coarser until at most `MOST_SAMPLES` points are sampled (module docstring)."""
    centre = any(s.centre for s in spots)
    step = reach * STEP
    most = MOST_SAMPLES if most is None else most
    while _count(spots, shape, turned, step, centre) > most:
        step *= 1.25
    return step


def pockets(spots, reach, shape="ring", turned=0.0, most=None):
    """The safe places among a set of spots shown at once (`core.encounter.patterns.Spot`),
    each hurting within `reach` of its middle; `Pockets`. No reach: everything is safe."""
    centre = any(s.centre for s in spots)
    if not spots:
        return Pockets(0, 0.0, [])
    if not reach or reach <= 0:
        far = max(math.hypot(s.x, s.y) for s in spots)
        return Pockets(1, 2 * far, [(s.x, s.y) for s in spots])
    step = sampling(spots, reach, shape, turned, most)
    cell = reach
    grid = {}
    for s in spots:
        grid.setdefault((math.floor(s.x / cell), math.floor(s.y / cell)), []).append((s.x, s.y))
    r2 = reach * reach
    free = []
    for x, y in _region(spots, shape, turned, step, centre):
        cx, cy = math.floor(x / cell), math.floor(y / cell)
        hit = False
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for sx, sy in grid.get((gx, gy), ()):
                    if (x - sx) ** 2 + (y - sy) ** 2 < r2:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        if not hit:
            free.append((x, y))
    if not free:
        return Pockets(0, 0.0, [], step)
    # gather the free points into places: two within 1.6 samples of each other are one place
    link = step * 1.6
    parent = list(range(len(free)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    near = {}
    for i, (x, y) in enumerate(free):
        near.setdefault((math.floor(x / link), math.floor(y / link)), []).append(i)
    for i, (x, y) in enumerate(free):
        gx, gy = math.floor(x / link), math.floor(y / link)
        for ax in (gx - 1, gx, gx + 1):
            for ay in (gy - 1, gy, gy + 1):
                for j in near.get((ax, ay), ()):
                    if j > i and (x - free[j][0]) ** 2 + (y - free[j][1]) ** 2 <= link * link:
                        parent[root(j)] = root(i)
    places = {}
    for i in range(len(free)):
        places.setdefault(root(i), []).append(free[i])
    largest = 0.0
    for pts in places.values():
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        largest = max(largest, math.hypot(max(xs) - min(xs), max(ys) - min(ys)) + step)
    return Pockets(len(places), round(largest, 2), free, step)


def pattern_pockets(groups, reach, shape, behaviour, turned=0.0, one=False, most=None):
    """The safe places of a whole pattern: every group shown at once for "rings stay" (and a
    cross), or the worst step for "one at a time" (each group by itself, `one`): (Pockets of
    the worst moment, the group it is in or 0 for all at once)."""
    if one:
        worst = (Pockets(0, 0.0, []), 0)
        for k, g in enumerate(groups, 1):
            p = pockets(g, reach, shape, turned, most)
            if p.count > worst[0].count or (p.count and p.largest > worst[0].largest):
                worst = (p, k)
        return worst
    return pockets([s for g in groups for s in g], reach, shape, turned, most), 0
