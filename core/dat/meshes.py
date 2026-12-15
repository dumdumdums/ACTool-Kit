"""A Setup turned into something to draw: triangles in the object's space,
grouped by surface, and the pictures those surfaces show. No Qt, so it can be
tested without a display and run on a worker thread.

**Where each part goes**, from ACE's PartArray (ACEmulator/ACE @ 212e05e):

    PartArray.cs:509-517   the pose is the placement asked for, else Default (0)
    PartArray.cs:594-606   each part's frame is that pose's frame for the part,
                           in the object's own space - the Setup's parent indexes
                           are not used (Physics/Setup.cs:17, commented out)
    PartArray.cs:349-352   each part's mesh is scaled by the Setup's per-part
                           scale, when it has one for every part

A frame is an origin and a rotation (w, x, y, z); a vertex lands at
rotate(rotation, vertex * scale) + origin. The client's world is Z-up.

**Polygons** are fans: point 0 with each following pair. A polygon whose sides
are Clockwise has a distinct back face - its own surface and UVs - which is
added here as a second triangle fan, wound the other way. Every other polygon is
drawn from both sides by the viewer, which does not cull.

**Pictures.** A surface is a solid colour or a SurfaceTexture (0x05), which
lists RenderSurfaces (0x06), the larger first. On a real dat 2,284 of the
7,221 list a first picture that is not in client_portal.dat at all but in
client_highres.dat, then a smaller one the portal dat has. So a picture is
looked for in the high-res dat first when one is open and high-res is wanted,
then in the portal dat; the first listed picture found is drawn. A paletted
picture takes the Surface's own palette when it names one, else the one the
picture carries; palettes are always the portal dat's.

**A picture swapped onto a surface** (a ClothingBase's texture swap) is coloured
as the picture it replaces is, not by the palette it names itself: where the
surface's own picture is drawn through the object's base palette with its
SubPalettes, so is the one swapped in, whatever palette it was drawn for; where
the surface's own picture keeps a palette of its own, the one swapped in keeps
its own too.
"""
import math
import struct

from core.dat import datmath, models, texture

FLOATS_PER_VERTEX = 8          # x y z, nx ny nz, u v
rotate = datmath.rotate        # others import it from here


class PartMesh:
    """One part, placed: {surface id: [floats]} and its triangles for picking."""
    __slots__ = ("index", "gfx_id", "batches", "triangles", "low", "high")

    def __init__(self, index, gfx_id):
        self.index, self.gfx_id = index, gfx_id
        self.batches = {}          # surface id -> list of floats, 8 per vertex
        self.triangles = []        # [(a, b, c)] in object space
        self.low = self.high = None


def place(gfx, origin, rotation, scale=None, index=0):
    """One GfxObj as a PartMesh at a frame."""
    part = PartMesh(index, gfx.gfx_id)
    sx, sy, sz = scale or (1.0, 1.0, 1.0)
    placed = {}
    for key, (pos, normal, _uvs) in gfx.vertices.items():
        p = rotate(rotation, (pos[0] * sx, pos[1] * sy, pos[2] * sz))
        placed[key] = ((p[0] + origin[0], p[1] + origin[1], p[2] + origin[2]),
                       rotate(rotation, normal))
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for p, _n in placed.values():
        for i in range(3):
            lo[i] = min(lo[i], p[i])
            hi[i] = max(hi[i], p[i])
    if placed:
        part.low, part.high = tuple(lo), tuple(hi)
    for poly in gfx.polygons.values():
        if len(poly.vertices) < 3 or any(v not in placed for v in poly.vertices):
            continue
        _fan(part, gfx, placed, poly.vertices, poly.pos_surface, poly.pos_uvs, False)
        if poly.sides == models.CULL_CLOCKWISE and poly.neg_uvs:
            _fan(part, gfx, placed, poly.vertices, poly.neg_surface, poly.neg_uvs, True)
    return part


def _fan(part, gfx, placed, verts, surface_index, uv_index, backwards):
    if not 0 <= surface_index < len(gfx.surfaces):
        return
    batch = part.batches.setdefault(gfx.surfaces[surface_index], [])
    order = list(range(len(verts)))
    if backwards:
        order = [0] + order[:0:-1]
    pts = []
    for k in order:
        key = verts[k]
        uvs = gfx.vertices[key][2]
        ui = uv_index[k] if k < len(uv_index) else 0
        u, v = uvs[ui] if ui < len(uvs) else (0.0, 0.0)
        pos, normal = placed[key]
        pts.append((pos, normal, (u, v)))
    for i in range(1, len(pts) - 1):
        tri = (pts[0], pts[i], pts[i + 1])
        part.triangles.append((tri[0][0], tri[1][0], tri[2][0]))
        for pos, normal, uv in tri:
            batch.extend(pos)
            batch.extend(normal)
            batch.extend(uv)


def build(setup, gfx_of, placement=models.DEFAULT_PLACEMENT, models_over=None):
    """Every part of a Setup, placed. `gfx_of(id)` gives a GfxObj or None;
    `models_over` maps a part index to the model put there instead."""
    frames = setup.frames(placement)
    scales = setup.scales if setup.scales and len(setup.scales) == len(setup.parts) else None
    out = []
    for i, gfx_id in enumerate(setup.parts):
        gfx_id = (models_over or {}).get(i, gfx_id)
        gfx = gfx_of(gfx_id)
        if gfx is None or i >= len(frames):
            continue
        origin, rotation = frames[i]
        out.append(place(gfx, origin, rotation, scales[i] if scales else None, i))
    return out


def _matrix3(q):
    """The rotation of a unit quaternion (w, x, y, z), as three rows."""
    w, x, y, z = q
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
            (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
            (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)))


def motion(rest, now):
    """What moves a part drawn at its `rest` frame to where frame `now` puts it, as
    16 floats, a 4x4 matrix row by row. A part's mesh is built placed at its rest
    frame (`build`: rotate(r0, vertex * scale) + o0), so the move takes the rest
    frame off and puts the new one on: T(o) R(r) R(r0)^-1 T(-o0). The part's own
    scale is inside the mesh and is not touched. Playing a Setup's animation moves
    every part this way, frame after frame (core.view3d.GLView.set_motion), with
    no mesh built again."""
    (o0, q0), (o1, q1) = rest, now
    a, b = _matrix3(q1), _matrix3(q0)
    m = [[sum(a[i][k] * b[j][k] for k in range(3)) for j in range(3)] for i in range(3)]   # A B^T
    t = [o1[i] - sum(m[i][j] * o0[j] for j in range(3)) for i in range(3)]
    return (m[0][0], m[0][1], m[0][2], t[0],
            m[1][0], m[1][1], m[1][2], t[1],
            m[2][0], m[2][1], m[2][2], t[2],
            0.0, 0.0, 0.0, 1.0)


def box(parts):
    """(low, high) corners of the box round every part, or None when no part has a mesh."""
    boxes = [(p.low, p.high) for p in parts if p.low is not None]
    if not boxes:
        return None
    return (tuple(min(b[0][i] for b in boxes) for i in range(3)),
            tuple(max(b[1][i] for b in boxes) for i in range(3)))


def bounds(parts):
    """(centre, radius) around every part, or a unit sphere at the origin."""
    got = box(parts)
    if got is None:
        return (0.0, 0.0, 0.0), 1.0
    lo, hi = got
    centre = tuple((lo[i] + hi[i]) / 2 for i in range(3))
    radius = max(math.dist(lo, hi) / 2, 1e-3)
    return centre, radius


def moved_bounds(parts, frames):
    """(centre, radius) around every part of `parts` (as `build` made them, at rest)
    wherever `frames` put them - frames being what `motion` made, one list of
    16-float matrices a frame, entry i for the part with index i. A part a frame
    has no move for stays where it was. The box of each part's rest box corners
    moved by each frame's matrix, so no mesh is built again; it holds every
    vertex, a little loosely for a turned part."""
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for p in parts:
        if p.low is None:
            continue
        corners = [(x, y, z) for x in (p.low[0], p.high[0]) for y in (p.low[1], p.high[1])
                   for z in (p.low[2], p.high[2])]
        for frame in frames:
            m = frame[p.index] if p.index < len(frame) else None
            for c in corners:
                v = c if m is None else (m[0] * c[0] + m[1] * c[1] + m[2] * c[2] + m[3],
                                         m[4] * c[0] + m[5] * c[1] + m[6] * c[2] + m[7],
                                         m[8] * c[0] + m[9] * c[1] + m[10] * c[2] + m[11])
                for i in range(3):
                    lo[i] = min(lo[i], v[i])
                    hi[i] = max(hi[i], v[i])
    if lo[0] == math.inf:
        return (0.0, 0.0, 0.0), 1.0
    return (tuple((lo[i] + hi[i]) / 2 for i in range(3)),
            max(math.dist(lo, hi) / 2, 1e-3))


def _ray_triangle(o, d, a, b, c):
    """Distance along the ray to the triangle, or None (Moller-Trumbore)."""
    e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    p = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
    det = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2]
    if abs(det) < 1e-12:
        return None
    inv = 1.0 / det
    t = (o[0] - a[0], o[1] - a[1], o[2] - a[2])
    u = (t[0] * p[0] + t[1] * p[1] + t[2] * p[2]) * inv
    if u < 0 or u > 1:
        return None
    q = (t[1] * e1[2] - t[2] * e1[1], t[2] * e1[0] - t[0] * e1[2], t[0] * e1[1] - t[1] * e1[0])
    v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) * inv
    if v < 0 or u + v > 1:
        return None
    dist = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) * inv
    return dist if dist > 0 else None


def hit(parts, origin, direction):
    """(index of the nearest part the ray hits, how far along it), or (None, None)."""
    best, best_d = None, math.inf
    for part in parts:
        for a, b, c in part.triangles:
            d = _ray_triangle(origin, direction, a, b, c)
            if d is not None and d < best_d:
                best, best_d = part.index, d
    return (best, best_d) if best is not None else (None, None)


def pick(parts, origin, direction):
    """The index of the nearest part the ray hits, or None."""
    return hit(parts, origin, direction)[0]


def pack(floats):
    """A batch as little-endian float32 bytes, for the GPU."""
    return struct.pack(f"<{len(floats)}f", *floats)


def opacity(surface):
    """How much of a surface shows: 1 - its translucency when it is marked
    Translucent, else 1. A surface that will not read shows (as magenta).

    This is a reading of how the client draws, not something ACE's source says:
    the dat keeps a Surface's translucency (Surface.cs:37) and ACE never draws.
    It runs the way ACE's object translucency does, 0 solid to 1 gone
    (PhysicsObj.cs:790 fades an ethereal object to 0.25). The case that matters
    is 0x010001EC: one triangle, Translucent at 1.0, in 4,662 part slots - the
    human body's parts 17-33 among them. Drawn solid, it hid nothing but read as
    a part; the client shows nothing there."""
    if surface is None or not surface.type & models.TRANSLUCENT:
        return 1.0
    return 1.0 - surface.translucency


def is_empty(gfx, opacity_of):
    """Whether a model shows nothing: none of its surfaces shows.
    `opacity_of(surface id)` is Resolver.opacity."""
    return shows_nothing(gfx.surfaces, opacity_of)


def shows_nothing(surfaces, opacity_of):
    """`is_empty` for a model's surface ids alone (Resolver.surfaces_of)."""
    return all(opacity_of(s) <= 0.0 for s in surfaces)


class Look:
    """What one surface shows: an RGBA picture, a JPEG, or a solid colour."""
    __slots__ = ("width", "height", "rgba", "jpeg", "colour", "picture", "palette",
                 "drawn_for", "translucent", "opacity")

    def __init__(self):
        self.width = self.height = 0
        self.rgba = self.jpeg = None
        self.colour = None          # (r, g, b, a) 0-255, for a solid surface
        self.picture = 0            # the 0x06 drawn
        self.palette = 0            # the palette it is drawn through (0x04), 0 if it has none
        # the palette a swapped-in picture names, when it is drawn through another: 0 if not
        self.drawn_for = 0
        self.translucent = False
        self.opacity = 1.0          # 0 is not drawn at all; see opacity()


class Resolver:
    """Reads and remembers models, surfaces and pictures from one dat, through a
    core.dat.library.Library (which decodes and caches the 0x06 pictures). Used
    from one thread only."""

    def __init__(self, library, highres=None):
        self.lib = library
        self.dat = library.dat
        self.highres = highres          # a Library on client_highres.dat, or None
        self.use_highres = True
        self._setups, self._gfx, self._surfaces, self._st = {}, {}, {}, {}
        self._gfx_surfaces = {}         # model id -> its surface ids, read alone

    def _read(self, cache, oid, reader):
        if oid in cache:
            return cache[oid]
        blob = self.dat.read(oid)
        got = None
        if blob is not None:
            try:
                got = reader(blob)
            except models.ModelError:
                got = None
        cache[oid] = got
        return got

    def setup(self, oid):
        return self._read(self._setups, oid, models.read_setup)

    def gfx(self, oid):
        return self._read(self._gfx, oid, models.read_gfxobj)

    def surfaces_of(self, oid):
        """A model's surface ids, or None, without decoding its mesh.

        For naming and for telling empty models, which read every model the
        names touch and need nothing else; `gfx` keeps every mesh it reads, and
        through it naming once held 723MB of meshes nothing drew. A model
        already decoded answers from that.
        """
        if oid in self._gfx:
            got = self._gfx[oid]
            return None if got is None else list(got.surfaces)
        got = self._read(self._gfx_surfaces, oid, models.read_gfxobj_surfaces)
        return None if got is None else got[1]

    def surface(self, oid):
        return self._read(self._surfaces, oid, lambda b: models.read_surface(b, oid))

    def surface_texture(self, oid):
        return self._read(self._st, oid, models.read_surface_texture)

    def picture_of(self, st_id, portal_only=False):
        """(0x06 id, the Library holding it) for a SurfaceTexture, or (0, None)."""
        got = self.surface_texture(st_id)
        pics = got[1] if got else []
        if self.highres is not None and self.use_highres and not portal_only:
            for pic in pics:
                if pic in self.highres.dat.files:
                    return pic, self.highres
        for pic in pics:
            if pic in self.dat.files:
                return pic, self.lib
        return 0, None

    def first_palette(self, s):
        """The palette a Surface's own picture is drawn through: the Surface's
        when it names one, else the picture's; 0 when the picture has none."""
        if s.palette:
            return s.palette
        pic, lib = self.picture_of(s.texture)
        if not pic:
            return 0
        try:
            tex = lib.texture_of(pic)
        except texture.TextureError:
            return 0
        return tex.palette_id or 0

    def opacity(self, surface_id):
        """How much of a surface shows, 0 to 1: see `opacity`."""
        return opacity(self.surface(surface_id))

    def look(self, surface_id, texture_over=None, recolour=None):
        """How a surface looks, with its SurfaceTexture swapped for
        `texture_over` (a 0x05 id) if one is given. `recolour(palette id)` -
        an object's SubPalettes laid over a palette, as core.dat.dress.compose
        does, or None to leave it - colours a paletted picture by its own
        palette (the Surface's, else the picture's): the panel recolours only
        the body's base palette (a reading of the client: see core.dat.dress).
        A picture swapped in is coloured by the palette of the picture it
        replaces: through the recoloured base where that one is, whatever
        palette it names itself (`drawn_for` then says which), else by its own,
        whole."""
        out = Look()
        s = self.surface(surface_id)
        if s is None:
            out.colour = (255, 0, 255, 255)
            return out
        out.translucent = bool(s.type & (models.TRANSLUCENT | models.ALPHA | models.ADDITIVE))
        out.opacity = opacity(s)
        if not s.is_image:
            c = s.colour
            out.colour = ((c >> 16) & 255, (c >> 8) & 255, c & 255, 255)
            return out
        pic, lib = self.picture_of(texture_over or s.texture)
        out.picture = pic
        if not pic:
            out.colour = (255, 0, 255, 255)
            return out
        try:
            tex = lib.texture_of(pic)
            if tex.is_jpeg:
                out.jpeg = lib.jpeg_bytes(pic)
                return out
            colours = None
            if tex.fmt in texture.NEEDS_PALETTE:
                own = out.palette = s.palette or tex.palette_id
                colours = (recolour(own) if recolour is not None else None) or self.lib.palette(own)
                first = (self.first_palette(s) or own) if texture_over and recolour is not None else own
                if first != own:
                    through = recolour(first)
                    if through:
                        colours, out.palette, out.drawn_for = through, first, own
                    else:
                        colours = self.lib.palette(own)
            out.width, out.height = tex.width, tex.height
            out.rgba = texture.to_rgba(tex, colours)
        except texture.TextureError:
            out.rgba, out.colour = None, (255, 0, 255, 255)
        return out
