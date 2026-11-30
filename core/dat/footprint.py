"""How much floor a Setup covers, seen from above: the convex outline of its
parts at their default placement.

Built with the Appearance editor's own code, not a second reader: `models.read_setup`
and `models.read_gfxobj` read the files, `meshes.build` places every part where
ACE puts it (PartArray: the Default placement, each part's frame, the Setup's
per-part scales - see core/dat/meshes.py). The outline is the convex hull of the
drawn triangles' corners, x and y, in the object's own space; the caller scales
it by the weenie's ObjScale and turns it by its facing.

ObjScale is PropertyFloat 39, DefaultScale (ACE.Server/WorldObjects/
WorldObject_Properties.cs:917-921), sent as the object's scale when set
(WorldObject_Networking.cs:374-375, 493-494). a real mapper read float 167
for it, which is CooldownDuration.

**The wireframe** (`wireframe`) is what the map draws when a thing is large enough
on screen: the lines of the same placed triangles seen from above, in the same
object space as the outline, so the two always agree in size. Not every triangle
edge - a fan's diagonals would fill a model with hatching - but, per part:

- the silhouette: every edge with one triangle, and every edge whose two triangles
  face different ways seen from above (up, down, or edge-on: the sign of the
  normal's z, within `EDGE_ON`). Where a surface turns from facing up to facing
  away, or ends, its outline from above runs along that edge;
- feature edges: an edge of two triangles facing the same way whose normals
  differ by more than `FEATURE_ANGLE` degrees (a crease), and an edge of more than
  two triangles.

A triangle and its reversed twin (a polygon's back face, added by `meshes.place`)
are one triangle here. An edge that is a point from above (a vertical edge) is
dropped, and two edges that land on the same line from above (a box's top and
bottom) are drawn once. At most `WIRE_CAP` segments are kept: the silhouette
first, longest first, then the longest feature edges - the map's paint cost is
segments, and a model with more than this many lines reads as a blur at the
sizes a map shows it.

All of it is worked out once per Setup on the placement worker's thread and kept
with the outline in `Footprints`; nothing is kept on disk (the outline is not
either), and the map only transforms what it is given.
"""
import math
from array import array

from . import meshes, models, touchshapes

FEATURE_ANGLE = 30.0      # degrees between two faces' normals that make a crease
EDGE_ON = 1e-6            # |normal z| under this: a face seen edge-on from above
WIRE_CAP = 600            # segments kept per Setup
_ROUND = 5                # places a corner is matched to at (1e-5 m)
DUMMY_CENTRE = (0.0, 0.0, 0.1)   # PhysicsGlobals.DummySphere's centre


def hull(points):
    """The convex hull of (x, y) points, counter-clockwise, no point repeated
    (Andrew's monotone chain). Fewer than three distinct points come back as
    they are."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    length = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
    if length == 0.0:
        return None
    return (n[0] / length, n[1] / length, n[2] / length)


def _facing(n):
    return 0 if abs(n[2]) < EDGE_ON else (1 if n[2] > 0 else -1)


def wireframe(parts, cap=WIRE_CAP, angle=FEATURE_ANGLE):
    """The segments to draw from above for placed parts (`meshes.build`'s), as a
    flat array('d') of x1, y1, x2, y2, ... in the object's own space."""
    crease = math.cos(math.radians(angle))
    sil, feat = {}, {}
    for part in parts:
        edges = {}
        seen = set()
        for tri in part.triangles:
            keys = [tuple(round(v, _ROUND) for v in p) for p in tri]
            twin = frozenset(keys)
            if len(twin) < 3 or twin in seen:
                continue
            seen.add(twin)
            n = _normal(*tri)
            if n is None:
                continue
            for i in range(3):
                ka, kb = keys[i], keys[(i + 1) % 3]
                key = (ka, kb) if ka < kb else (kb, ka)
                got = edges.get(key)
                if got is None:
                    edges[key] = [tri[i], tri[(i + 1) % 3], n]
                else:
                    got.append(n)
        for key, got in edges.items():
            a, b, normals = got[0], got[1], got[2:]
            seg = (a[0], a[1], b[0], b[1])
            length = math.hypot(seg[2] - seg[0], seg[3] - seg[1])
            if length < 10 ** -_ROUND:
                continue
            if len(normals) == 1:
                into = sil
            elif len(normals) == 2:
                n1, n2 = normals
                if _facing(n1) != _facing(n2) or _facing(n1) == 0:
                    into = sil
                elif n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2] < crease:
                    into = feat
                else:
                    continue
            else:
                into = feat
            ka = (round(seg[0], 4), round(seg[1], 4))
            kb = (round(seg[2], 4), round(seg[3], 4))
            flat = (ka, kb) if ka < kb else (kb, ka)
            if flat in sil:
                continue
            if into is sil:
                feat.pop(flat, None)
            into[flat] = (length, seg)
    out = array("d")
    for group in (sil, feat):
        for _length, seg in sorted(group.values(), key=lambda g: (-g[0], g[1])):
            if len(out) >= 4 * cap:
                return out
            out.extend(seg)
    return out


class Footprints:
    """Footprints read from one portal dat, remembered by Setup id. One thread."""

    def __init__(self, dat):
        self.dat = dat
        self._got = {}
        self._gfx = {}
        self._bodies = {}
        self._touches = {}
        self._parts = {}           # Setup id -> its part GfxObj ids, or None
        self._physics = {}         # GfxObj id -> it has physics polygons, or None (not in the dat)

    def _read_shapes(self, setup_id):
        """Read a Setup once for its spheres and its touch shape (`body`, `touch`)."""
        blob = self.dat.read(setup_id)
        got = touch = parts = None
        if blob is not None:
            try:
                s = models.read_setup(blob)
                got = [tuple(sp) for sp in s.spheres]
                touch = touchshapes.touch_of(s) or False
                parts = list(s.parts)
            except models.ModelError:
                got = touch = parts = None
        self._bodies[setup_id] = got
        self._touches[setup_id] = touch
        self._parts[setup_id] = parts

    def body(self, setup_id):
        """The Setup's spheres [(x, y, z, radius)] as the dat has them (empty when it
        has none), or None when the dat has no such Setup or it will not read: what
        the server's placement check makes the thing's body from
        (core/placephysics.py). Unlike the footprint, a Setup that draws nothing
        still has a body."""
        if setup_id not in self._bodies:
            self._read_shapes(setup_id)
        return self._bodies[setup_id]

    def touch(self, setup_id):
        """The Setup's touch shape as `core.dat.touchshapes` reads it (`Touch`), False
        when the dat has the Setup and it has no sphere or cylinder, None when the dat
        has no such Setup or it will not read: a hot spot's reach on the map
        (core/placeedit.py, `hot_reach`)."""
        if setup_id not in self._touches:
            self._read_shapes(setup_id)
        return self._touches[setup_id]

    def own_shape(self, setup_id):
        """Whether any part of the Setup has a physics shape of its own - a GfxObj with
        physics polygons, which ACE makes a physics BSP of (Physics/Common/GfxObj.cs:52-62,
        PartArray.cs:58-70) and then collides with in place of the Setup's spheres and
        cylinders (Physics/PhysicsObj.cs:412-450): True when a part has them, False when no
        part has; None when the Setup is not in the dat or will not read, or no part read has
        them and one is not in the dat or will not read."""
        if setup_id not in self._parts:
            self._read_shapes(setup_id)
        parts = self._parts[setup_id]
        if parts is None:
            return None
        unknown = False
        for gid in parts:
            if gid not in self._physics:
                blob = self.dat.read(gid)
                has = None
                if blob is not None:
                    try:
                        has = bool(models.read_gfxobj(blob, physics=True).physics_polygons)
                    except models.ModelError:
                        has = None
                self._physics[gid] = has
            if self._physics[gid] is None:
                unknown = True
            elif self._physics[gid]:
                return True
        return None if unknown else False

    def _gfx_of(self, gid):
        if gid not in self._gfx:
            blob = self.dat.read(gid)
            got = None
            if blob is not None:
                try:
                    got = models.read_gfxobj(blob)
                except models.ModelError:
                    got = None
            self._gfx[gid] = got
        return self._gfx[gid]

    def of(self, setup_id):
        """(outline [(x, y)], height, wireframe, centre) for a Setup, or None when
        the dat has no such Setup, it will not read, or it draws nothing. The
        wireframe is `wireframe`'s array of segments, in the outline's space;
        `centre` the centre of its first sphere (x, y, z), the point ACE asks a cell
        about when it makes the thing (core/placeedit.py, spawn_cell), or the dummy
        sphere's (0, 0, 0.1) when it has none (PhysicsGlobals.cs:52-54; ACE's
        Sphere is a centre then a radius, ACE.DatLoader/Entity/Sphere.cs:12-16)."""
        if setup_id in self._got:
            return self._got[setup_id]
        got = None
        blob = self.dat.read(setup_id)
        if blob is not None:
            try:
                setup = models.read_setup(blob)
            except models.ModelError:
                setup = None
            if setup is not None:
                parts = meshes.build(setup, self._gfx_of)
                corners = [p for part in parts
                           for tri in part.triangles for p in tri]
                if corners:
                    zs = [p[2] for p in corners]
                    centre = tuple(setup.spheres[0][:3]) if setup.spheres \
                        else DUMMY_CENTRE
                    got = (hull((p[0], p[1]) for p in corners), max(zs) - min(zs),
                           wireframe(parts), centre)
        self._got[setup_id] = got
        return got
