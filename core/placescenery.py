"""The trees and rocks the server grows on open land - a landblock's scenery - worked
out as ACE works them out, so the placement check on open land can have them in the
way. No Qt; run by core/placeland.py's `attach`,
on the Landblock editor's worker and in the tools.

Read line for line from ACEmulator/ACE @ aadedb3, Source/ACE.Server/Physics/ unless
said. The client grows its own from the same files; what it draws is not ACE's to say.

**When.** `Landblock.init_static_objs` ends with `get_land_scenes` (Common/Landblock.cs:
479-524; `UseSceneFiles` is true and nothing sets it, :36), run by `PostInit` (:69-75)
when the landblock is built, before any weenie is made (Entity/Landblock.cs:183-196).
It runs whatever the terrain file's HasObjects says; only the building test below
needs the LandblockInfo.

**Which scene** (get_land_scenes, Landblock.cs:182-283). For each of the 81 vertices,
i = x * 9 + y (x east), its terrain word's type, `word >> 2 & 0x1F`, and scene bits,
`word >> 11`, pick an entry of the region's terrain kind (`TerrainInfo.TerrainTypes
[type].SceneTypes[scene]`), and that entry a scene type of the region's
(`SceneInfo.SceneTypes[entry].Scenes`, core/dat/land.py, `read_region`); none listed,
nothing grows there (:193-202). With gx, gy the vertex's world coordinates (the landblock's x and
y times 8, plus the vertex's), one Scene of the list is picked by `cellMat = gy *
(712977289 gx + 1813693831) - 1109124029 gx + 2139937281`, a uint32 that wraps, times
2.3283064e-10 times the list's length, truncated. (ACE takes an index past the end as
0; there is none - 2.3283064e-10 is under 2^-32, so the index is under the length.)

**Which of its objects** (:219-280). Each ObjectDesc j of the Scene, in order, is made
when `noise` - the uint32 `-1109124029 gx + 1813693831 gy - (1360117743 gx gy +
1888038839)(23399 + j)`, times 2.3283064e-10 - is under its Freq and it names no weenie
(WeenieObj 0). C#'s types decide the wrapping: an int constant times a uint is a uint
when the constant fits one, a long when it is negative; every sum ends in a uint32, so
each is worked here as an exact integer taken modulo 2^32. Then, in order:

1. `ObjectDesc.Displace` (Common/ObjectDesc.cs:18-47): its BaseLoc's x moved by
   DisplaceX times the uint32 `1813693831 gy - (j + 45773)(1360117743 gy gx +
   1888038839) - 1109124029 gx` times 2.3283064e-10 (none when DisplaceX is 0 or
   less), y the same with 72719 and DisplaceY, each made a single; then turned by a
   quarter turn chosen by `1813693831 gy - gx (1870387557 gy + 1109124029) -
   402451965`: from 0.75 up (y, -x), from 0.5 (-x, -y), from 0.25 (-y, x), else (x, y).
   z is the BaseLoc's.
2. The spot is the vertex's corner plus that, x = cellX * 24 + x as a single; one off
   the landblock (under 0, or 192 or more) is not made, nor one `OnRoad` (:233-238,
   301-399):
   within the road's 5 m of a road vertex of its land cell, by the corners' road bits
   - `Landblock.RoadWidth`, a constant 5, never the region's RoadWidth.
3. Its land cell (LandDefs.AdjustToOutside, Common/LandDefs.cs:125-147: a coordinate
   within EPSILON of 0 is 0); not made in a land cell holding a building (`SortCell.
   has_building`; a building is given to a land cell only from the LandblockInfo, read
   when HasObjects is set, Landblock.cs:433-456).
4. The triangle under it (`find_terrain_poly`); not made when its normal's z is under
   MinSlope or over MaxSlope (`ObjectDesc.CheckSlope`, ObjectDesc.cs:103-106); else
   set on it (`Plane.set_height`, Extensions/PlaneExtensions.cs:74-81).
5. Turned: with Align set, `ObjAlign` (ObjectDesc.cs:90-98) gives it the heading of the
   triangle's normal turned down (`Vector3.get_heading`, Extensions/Vector3Extensions.cs:
   29-37); else `RotateObj` (:75-85) keeps its BaseLoc's turn, and with MaxRotation over
   0 gives it the heading MaxRotation times the uint32 with 63127 in place of 45773.
   A heading is `AFrame.set_heading` (Animation/AFrame.cs:179-216): the sine and
   cosine of the heading and the old turn's M23 + M13 as a direction, made a turn by
   `Quaternion.CreateFromYawPitchRoll(asin z, 0, -(450 - atan2 degrees) % 360)`.
6. Made Static (`makeObject(ObjId, 0, false)`, PhysicsObj.cs:2950-2961, 724-788): a
   0x01 id one model, a 0x02 a Setup at its placement 0x65; any other id has no parts
   and is never in anything's way (PhysicsObj.cs:757-791, 381-386: PartArray null, or
   Ethereal and IgnoreCollisions).
   At scale 1 it must lie within the landblock (`obj_within_block`, PhysicsObj.cs:
   2986-3020): with a physics BSP its sorting sphere's centre at least its radius
   inside every edge; else each cylinder sphere's low point at least its radius
   inside; else, with spheres, the sorting sphere as with a BSP; else its origin on it.
7. Put in its land cell (`add_obj_to_cell`, PhysicsObj.cs:1946-1956), its shadow - the
   land cells that list it - worked out then, **at scale 1**, as the landblock's own
   objects' are (core/placeworld.py, `land_statics`); and only then scaled
   (`SetScaleStatic`, :1386-1391) by `ObjectDesc.ScaleObj` (ObjectDesc.cs:56-70):
   MaxScale when MinScale equals it, else (MaxScale / MinScale, a single) to the power
   of the uint32 with 32593 times 2.3283064e-10, times MinScale, a single. Scaling
   sets each part's model scale (the Setup's per-part scale times it,
   PartArray.cs:529-545) and the object's Scale, which its spheres and cylinders are
   taken at in a collision; its parts stay where scale 1 put them (`UpdateParts` ran
   in `add_obj_to_cell`, PartArray.cs:594-606, and is not run again). So a tree scaled
   up can reach a land cell its shadow does not list, where it is in nothing's way.

Python's doubles stand in for ACE's singles except where a value is made a single on
the way (the spot, the heading, the scale): a hash's single only rounds what follows.

**What the dat may lack.** The region's scene types and terrain kinds, a Scene, the
Setup or model of an object made. ACE reads a missing file as empty (DatDatabase.cs:
64-85): a missing Scene grows nothing; a missing Setup gives an object with no parts
(Common/DBObj.cs:82-85; PartArray.cs:103-112 and 318-321 return none for a Setup of no
parts), in nothing's way; a missing model is not followed here. But a dat that lacks
one is not the dat the client and a server read, so any of
these, or a list index or sorting sphere ACE would fail on, leaves the landblock's
trees and rocks unknown (`why`), and a thing whose check would ask about them is "Not
checked" (core/placeland.py) - never guessed either way.
"""
import math
from array import array

from core import placeland
from core import placephysics as PP
from core.dat import cells as C

M32 = 0xFFFFFFFF
UNIT = 2.3283064e-10                 # the double ACE multiplies a uint32 hash by
BLOCK = 192.0                        # LandDefs.BlockLength
VERTS = 9                            # LandDefs.VertexDim
ROAD_WIDTH, TILE = 5.0, 24.0         # Landblock.RoadWidth, TileLength (Landblock.cs:287-288)
GFXOBJ, SETUP = 0x01, 0x02           # MasterDBMap.DivineType's 6 and 7
DISPLACE_X, DISPLACE_Y, SCALE_SALT, TURN_SALT, CHANCE_SALT = 45773, 72719, 32593, 63127, 23399

# why a scene's object is not made (`grow`'s counts)
CHANCE, WEENIE, OFF_BLOCK, ROAD, BUILDING, NO_GROUND, SLOPE, EDGE, NO_PARTS = (
    "its chance", "it names a weenie", "off the landblock", "on a road", "a building's land cell",
    "no ground under it", "the slope", "past the landblock's edge", "never in the way")


def single(v):
    """A double made a single, as a C# (float) cast makes it: inf past the range."""
    return array("f", (v,))[0]


def _div(a, b):
    """a / b as IEEE singles divide, a zero divisor included."""
    if b == 0.0:
        return math.copysign(math.inf, a) if a != 0.0 else math.nan
    return single(a / b)


def mix(gx, gy, k, salt):
    """The uint32 ObjectDesc.cs hashes by: 1813693831 y - (k + salt)(1360117743 y x +
    1888038839) - 1109124029 x, wrapped. With salt 23399 it is get_land_scenes' noise
    (Landblock.cs:219-226: the same sum, written in another order)."""
    return (1813693831 * gy - (k + salt) * (1360117743 * gy * gx + 1888038839)
            - 1109124029 * gx) & M32


def scene_index(gx, gy, count):
    """Which of a vertex's `count` scenes it grows (Landblock.cs:205-215)."""
    mat = (gy * (712977289 * gx + 1813693831) - 1109124029 * gx + 2139937281) & M32
    return int(count * (mat * UNIT))


def noise(gx, gy, j):
    """Object j's roll (Landblock.cs:219-228): it is made when this is under its Freq."""
    mat = (1360117743 * gx * gy + 1888038839) & M32
    return ((-1109124029 * gx + 1813693831 * gy - mat * (CHANCE_SALT + j)) & M32) * UNIT


def displace(o, gx, gy, j):
    """ObjectDesc.Displace (ObjectDesc.cs:18-47): its offset from the vertex."""
    bx, by, bz = o.origin
    x = bx if o.displace_x <= 0 else single(mix(gx, gy, j, DISPLACE_X) * UNIT * o.displace_x + bx)
    y = by if o.displace_y <= 0 else single(mix(gx, gy, j, DISPLACE_Y) * UNIT * o.displace_y + by)
    quadrant = ((1813693831 * gy - gx * (1870387557 * gy + 1109124029) - 402451965) & M32) * UNIT
    if quadrant >= 0.75:
        return (y, -x, bz)
    if quadrant >= 0.5:
        return (-x, -y, bz)
    if quadrant >= 0.25:
        return (-y, x, bz)
    return (x, y, bz)


def scale_of(o, gx, gy, j):
    """ObjectDesc.ScaleObj (ObjectDesc.cs:56-70)."""
    lo, hi = o.min_scale, o.max_scale
    if lo == hi:
        return hi
    try:
        grown = math.pow(_div(hi, lo), mix(gx, gy, j, SCALE_SALT) * UNIT) * lo
    except (ValueError, OverflowError):
        grown = math.nan
    return single(grown)


def _degrees(rads):
    return single(180.0 / math.pi * rads)                 # FloatExtensions.ToDegrees


def _radians(degrees):
    return single(math.pi / 180.0 * degrees)              # FloatExtensions.ToRadians


def vector_heading(v):
    """Vector3.get_heading (Vector3Extensions.cs:29-37)."""
    n = math.hypot(v[0], v[1])
    if n < PP.EPSILON:
        return 0.0
    return math.fmod(single(450.0 - _degrees(single(math.atan2(v[1] / n, v[0] / n)))), 360.0)


def set_heading(rot, degrees):
    """AFrame.set_heading then set_vector_heading (AFrame.cs:179-216): the turn, (w, x,
    y, z), given the heading `degrees` - only its tilt, M23 + M13, kept from `rot`."""
    w, x, y, z = rot
    rads = _radians(degrees)
    m13 = single(2.0 * (x * z - w * y))                    # Matrix4x4.CreateFromQuaternion
    m23 = single(2.0 * (y * z + w * x))
    hx, hy, hz = single(math.sin(rads)), single(math.cos(rads)), single(m23 + m13)
    length = math.sqrt(hx * hx + hy * hy + hz * hz)
    if length < PP.EPSILON:                      # NormalizeCheckSmall: unchanged
        return tuple(rot)
    hx, hy, hz = hx / length, hy / length, hz / length
    zdeg = single(450.0 - _degrees(single(math.atan2(hy, hx))))
    zrot = -_radians(math.fmod(zdeg, 360.0))
    xrot = single(math.asin(max(-1.0, min(1.0, hz))))
    # Quaternion.CreateFromYawPitchRoll(yaw xrot, pitch 0, roll zrot)
    sr, cr = math.sin(zrot * 0.5), math.cos(zrot * 0.5)
    sy, cy = math.sin(xrot * 0.5), math.cos(xrot * 0.5)
    q = (cy * cr, sy * sr, sy * cr, cy * sr)               # (w, x, y, z)
    n = math.sqrt(sum(c * c for c in q))                   # set_rotate: Quaternion.Normalize
    return tuple(c / n for c in q)


def turn_of(o, gx, gy, j, plane_normal):
    """The turn an object is made with (the module's docstring, 5)."""
    if o.align != 0:                                       # ObjectDesc.ObjAlign
        nx, ny, nz = plane_normal
        return set_heading(o.rotation, vector_heading((-nx, -ny, -nz)))
    if o.max_rotation > 0.0:                               # ObjectDesc.RotateObj
        return set_heading(o.rotation, single(mix(gx, gy, j, TURN_SALT) * UNIT * o.max_rotation))
    return tuple(o.rotation)


def on_road(land, px, py):
    """Landblock.OnRoad (Landblock.cs:301-399), in singles, for a spot on the landblock."""
    x, y = int(single(px / TILE)), int(single(py / TILE))
    r_min, r_max = ROAD_WIDTH, TILE - ROAD_WIDTH

    def road(a, b):                                        # GetRoad (:401-406)
        return land.terrain[a * VERTS + b] & 0x3

    r0, r1, r2, r3 = road(x, y), road(x, y + 1), road(x + 1, y), road(x + 1, y + 1)
    if not (r0 or r1 or r2 or r3):
        return False
    dx, dy = single(px - x * TILE), single(py - y * TILE)
    if r0:
        if r1:
            if r2:
                return True if r3 else (dx < r_min or dy < r_min)
            return (dx < r_min or dy > r_max) if r3 else dx < r_min
        if r2:
            return (dx > r_max or dy < r_min) if r3 else dy < r_min
        return abs(single(dx - dy)) < r_min if r3 else single(dx + dy) < r_min
    if r1:
        if r2:
            return (dx > r_max or dy > r_max) if r3 else abs(single(single(dx + dy) - TILE)) < r_min
        return dy > r_max if r3 else single(single(TILE + dx) - dy) < r_min
    if r2:
        return dx > r_max if r3 else single(single(TILE - dx) + dy) < r_min
    return single(single(TILE * 2.0 - dx) - dy) < r_min if r3 else False


def within_block(shape, origin, rot):
    """PhysicsObj.obj_within_block (PhysicsObj.cs:2986-3020) at scale 1. None when the
    object has no sorting sphere, which ACE would fail on (it reads one first)."""
    srt = shape.sorting
    if srt is None:
        return None
    c = C.rotate(rot, srt[:3])
    cx, cy = origin[0] + c[0], origin[1] + c[1]
    r = srt[3]
    if shape.has_bsp:
        return r <= cx < BLOCK - r and r <= cy < BLOCK - r
    if shape.cylspheres:
        for x, y, z, cr, _h in shape.cylspheres:
            low = C.rotate(rot, (x, y, z))
            lx, ly = origin[0] + low[0], origin[1] + low[1]
            if lx < cr or ly < cr or lx >= BLOCK - cr or ly >= BLOCK - cr:
                return False
        return True
    if shape.spheres:                                      # LandDefs.InBlock (LandDefs.cs:160-167)
        return not (cx < r or cy < r) and cx < BLOCK - r and cy < BLOCK - r
    return 0.0 <= origin[0] < BLOCK and 0.0 <= origin[1] < BLOCK


class Tree:
    """One object the server grows: its model or Setup (`obj_id`), the Scene it came from
    and its place in it (`scene_id`, `vertex` 0-80, `index`), its land cell, `origin`,
    `rotation` (w, x, y, z), `scale`, and `shape` (a placeworld.Shape; None for an id
    with no parts, never in the way)."""
    __slots__ = ("obj_id", "scene_id", "vertex", "index", "cell_id", "origin", "rotation",
                 "scale", "shape")


class Unknown(Exception):
    """The landblock's scenery cannot be worked out: why, in words."""


def grow(land, region, shapes, counts=None):
    """([Tree] in the order ACE makes them, "") for `land` (placeland.Land) - or ([], why)
    when they cannot be known (the module's docstring). `region` is core/dat/land.py's
    Region; `shapes` a placeworld.Shapes, for the Scenes (`scene`) and the objects'
    Setups and models (`shape`). `counts`, a Counter, is given how many of each reason
    an object was not made for, and "made"."""
    try:
        return _grow(land, region, shapes, counts), ""
    except Unknown as err:
        return [], str(err)


def _scenes_of(region, word):
    kind, bits = word >> 2 & 0x1F, word >> 11
    if kind >= len(region.terrain_types):
        raise Unknown(f"the region has no terrain kind {kind}")
    entries = region.terrain_types[kind][2]
    if bits >= len(entries):
        raise Unknown(f"the region's terrain kind {kind} has no scene list {bits}")
    entry = entries[bits]
    if entry >= len(region.scene_types):           # (int) of a uint, then an index
        raise Unknown(f"the region has no scene type {entry}")
    return region.scene_types[entry]


def _grow(land, region, shapes, counts):
    if region is None:
        raise Unknown("the region's scenes and terrain kinds were not read")
    tally = counts if counts is not None else {}
    lb = land.landblock
    block_x, block_y = (lb >> 8) * 8, (lb & 0xFF) * 8
    out = []
    for i, word in enumerate(land.terrain):
        scenes = _scenes_of(region, word)
        if not scenes:
            continue
        cx, cy = i // VERTS, i % VERTS
        gx, gy = cx + block_x, cy + block_y
        sid = scenes[scene_index(gx, gy, len(scenes))]
        scene = shapes.scene(sid)
        if isinstance(scene, str):
            raise Unknown(scene)
        for j, o in enumerate(scene.objects):
            if not noise(gx, gy, j) < o.freq:
                tally[CHANCE] = tally.get(CHANCE, 0) + 1
                continue
            if o.weenie != 0:
                tally[WEENIE] = tally.get(WEENIE, 0) + 1
                continue
            px, py, pz = displace(o, gx, gy, j)
            lx, ly = single(cx * TILE + px), single(cy * TILE + py)
            if lx < 0 or ly < 0 or lx >= BLOCK or ly >= BLOCK:
                tally[OFF_BLOCK] = tally.get(OFF_BLOCK, 0) + 1
                continue
            if on_road(land, lx, ly):
                tally[ROAD] = tally.get(ROAD, 0) + 1
                continue
            x, y = placeland.outside(lx, ly)
            cell = land.cell_at(x, y)
            if cell.building is not None:
                tally[BUILDING] = tally.get(BUILDING, 0) + 1
                continue
            poly = cell.poly_at(x, y)
            if poly is None:
                tally[NO_GROUND] = tally.get(NO_GROUND, 0) + 1
                continue
            n = poly.normal
            if not (o.min_slope <= n[2] <= o.max_slope):
                tally[SLOPE] = tally.get(SLOPE, 0) + 1
                continue
            z = pz if abs(n[2]) <= PP.EPSILON else -(
                (y * n[1] + x * n[0] + poly.d) / n[2])
            rot = turn_of(o, gx, gy, j, n)
            kind = o.obj_id >> 24
            shape = None
            if kind in (GFXOBJ, SETUP):
                shape = shapes.shape(o.obj_id)
                if shape is None:
                    raise Unknown(f"your portal dat lacks 0x{o.obj_id:08X}, which scene "
                                  f"0x{sid:08X} grows, or it would not read")
                inside = within_block(shape, (x, y, z), rot)
                if inside is None:
                    raise Unknown(f"0x{o.obj_id:08X}, which scene 0x{sid:08X} grows, has no "
                                  f"sorting sphere: the server would fail on it")
                if not inside:
                    tally[EDGE] = tally.get(EDGE, 0) + 1
                    continue
            else:
                tally[NO_PARTS] = tally.get(NO_PARTS, 0) + 1
            t = Tree()
            t.obj_id, t.scene_id, t.vertex, t.index = o.obj_id, sid, i, j
            t.cell_id, t.origin, t.rotation = cell.cell_id, (x, y, z), rot
            t.scale, t.shape = scale_of(o, gx, gy, j), shape
            out.append(t)
            tally["made"] = tally.get("made", 0) + 1
    return out


def picture(land):
    """What the map draws of the trees and rocks (small and quiet):
    [(x, y, r)] - circles seen from above, of what is in a thing's way, at its scale:
    each cylinder, else each sphere, else each part's physics tree's root sphere, at
    where the server stands them (their parts where scale 1 put them)."""
    out = []
    for t in getattr(land, "scenery", ()) or ():
        sh = t.shape
        if sh is None:
            continue
        s = t.scale if t.scale == t.scale and math.isfinite(t.scale) else 1.0
        if sh.has_bsp:
            frames = sh.frames
            for k, g in enumerate(sh.parts):
                if g is None or g.solid is None or g.physics_sphere is None:
                    continue
                if frames is None:
                    if len(sh.parts) != 1:
                        continue
                    po, pr = t.origin, t.rotation
                elif k < len(frames):
                    fo, fr = frames[k]
                    off = C.rotate(t.rotation, fo)
                    po = (t.origin[0] + off[0], t.origin[1] + off[1], t.origin[2] + off[2])
                    pr = _multiply(t.rotation, fr)
                else:
                    continue
                zs = sh.scales[k][2] * s if sh.scales and len(sh.scales) > k else s
                ps = g.physics_sphere
                c = C.rotate(pr, (ps[0] * zs, ps[1] * zs, ps[2] * zs))
                out.append((po[0] + c[0], po[1] + c[1], ps[3] * zs))
            continue
        for x, y, z, r, *_h in (sh.cylspheres or sh.spheres):
            c = C.rotate(t.rotation, (x * s, y * s, z * s))
            out.append((t.origin[0] + c[0], t.origin[1] + c[1], r * s))
    return out


def _multiply(a, b):
    """Quaternion.Multiply(a, b), (w, x, y, z)."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)
