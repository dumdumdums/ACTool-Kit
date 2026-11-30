"""3D models out of the portal dat: Setups (0x02), GfxObjs (0x01), Surfaces (0x08)
and SurfaceTextures (0x05).

A Setup is an object's parts: a list of GfxObj ids, each placed by a frame
(origin and rotation) in one of its placement poses. A GfxObj is one part's mesh:
vertices with normals and UVs, polygons that index them, and a list of Surfaces
the polygons name by position. A Surface is either a solid colour or an image: a
SurfaceTexture (0x05) and, for paletted images, a 0x04 palette. A SurfaceTexture
lists RenderSurfaces - the 0x06 pictures core.dat.texture already decodes.

Written from ACE's own readers, ACEmulator/ACE @ 212e05e, ACE.DatLoader:

    FileTypes/SetupModel.cs:46-105   id, flags, parts; a parent index and a scale
                                     per part if the flags say so; holding and
                                     connection locations; placement frames, one
                                     frame per part plus animation hooks; cylinder
                                     spheres, spheres, four floats, two spheres,
                                     lights, five ids
    Entity/Frame.cs:37-46            origin xyz, then rotation w x y z
    Entity/AnimationHook.cs:35-158   a hook is its type, a direction, then a body
                                     whose fields its type decides (AnimationHooks/;
                                     each type's fields are in HOOK_FIELDS below);
                                     a type the switch does not list - NoOp (0)
                                     among them - is peeked, the stream put back
                                     (:38-39) and null returned (:149-152), so
                                     nothing of it is read
    FileTypes/GfxObj.cs:31-61        id, flags, surfaces (a smart array), vertices,
                                     physics polygons and BSP if flag 1, a sort
                                     centre, drawing polygons and BSP if flag 2, a
                                     degrade id if flag 8
    Entity/CVertexArray.cs, SWVertex.cs  type 1 only; each vertex keyed by a
                                     uint16, then a uint16 UV count, origin,
                                     normal, UVs
    Entity/Polygon.cs:28-58          point count, stippling, sides, two surface
                                     indexes, vertex ids, then UV indexes for the
                                     front unless NoPos, and for the back only when
                                     sides is Clockwise and not NoNeg
    Entity/BSPNode.cs, BSPLeaf.cs, BSPPortal.cs  a node's four-letter tag says
                                     which children follow, and what follows them
                                     depends on whether the tree is the physics or
                                     the drawing one; a leaf of a physics tree has
                                     an int32 solid, a sphere and a uint32-counted
                                     list of uint16 polygon ids
    FileTypes/Surface.cs:24-43       type; texture and palette ids if an image or
                                     clip map, else a colour; three floats
    FileTypes/SurfaceTexture.cs      id, int, byte, then a list of 0x06 ids
    FileTypes/Animation.cs:22-38     (aadedb3) id, flags, part count, frame count;
                                     if flags has PosFrames (0x1,
                                     ACE.Entity/Enum/AnimationFlags.cs:8) one frame
                                     a frame for the whole object; then each frame:
    Entity/AnimationFrame.cs:21-31   one frame a part, then a hook count and hooks
    BinaryReaderExtensions.cs:28-58  a compressed uint32; a "data id of known type"

Nothing in these readers seeks or aligns (checked: no Position, Seek or Align in
any of them beyond the hook and BSP tag peeks), so every file must be used up
exactly; one that is not is refused with where it went wrong. The drawing BSP is
read and dropped - a viewer draws the drawing polygons. The physics polygons and
the physics BSP are kept only when asked (`read_gfxobj(blob, physics=True)`), for
the server's placement check (core/placephysics.py), in the forms core/dat/cells.py
keeps a cell structure's: a node (tag, plane, front, back, sphere), a leaf ("LEAF",
index, solid, sphere, polygon ids), a PORT node (tag, plane, front, back).
"""
import struct

SETUP, GFXOBJ, SURFACE, SURFACE_TEXTURE, ANIMATION = 0x02, 0x01, 0x08, 0x05, 0x03
POS_FRAMES = 0x1            # AnimationFlags.PosFrames

# SetupFlags (ACE.Entity/Enum/SetupFlags.cs)
HAS_PARENT, HAS_SCALE = 0x1, 0x2
# GfxObjFlags
HAS_PHYSICS, HAS_DRAWING, HAS_DEGRADE = 0x1, 0x2, 0x8
# StipplingType, CullMode
NO_POS, NO_NEG = 0x4, 0x8
CULL_NONE, CULL_CLOCKWISE = 1, 2
# SurfaceType
BASE1_SOLID, BASE1_IMAGE, BASE1_CLIPMAP = 0x1, 0x2, 0x4
TRANSLUCENT, ALPHA, INV_ALPHA, ADDITIVE = 0x10, 0x100, 0x200, 0x10000
# Placement: the pose a model is drawn in when nothing else says
DEFAULT_PLACEMENT = 0

# Each animation hook's body after its type and direction: (its name, the
# struct format of its fields, their names), from ACE.DatLoader/Entity/
# AnimationHooks/*.cs (aadedb3), every one a plain run of reads. A name followed
# by a number takes that many values as one: a Frame (Entity/Frame.cs:37-46) is
# 7 floats, origin then rotation w x y z; a Vector3 3. AttackCone is
# Entity/AttackCone.cs:19-31. ReplaceObject (5) is apart: a uint16 part then a
# data id of known type 0x01 (ReplaceObjectHook.cs:10-18), the part kept as ACE
# keeps it, its low byte (AnimationPartChange.cs:16-20).
HOOK_FIELDS = {
    1: ("Sound", "<I", ("sound_id",)),                                # SoundHook.cs:9-14
    2: ("SoundTable", "<I", ("sound_type",)),                         # SoundTableHook.cs:9-14
    3: ("Attack", "<I6f", ("part_index", "left_x", "left_y", "right_x",
                           "right_y", "radius", "height")),           # AttackHook.cs:9-14
    4: ("AnimationDone", "", ()),                                     # AnimationHook.cs:144-146
    6: ("Ethereal", "<i", ("ethereal",)),                             # EtherealHook.cs:9-14
    7: ("TransparentPart", "<I3f", ("part_index", "start", "end", "time")),
    8: ("Luminous", "<3f", ("start", "end", "time")),
    9: ("LuminousPart", "<I3f", ("part_index", "start", "end", "time")),
    10: ("Diffuse", "<3f", ("start", "end", "time")),
    11: ("DiffusePart", "<I3f", ("part_index", "start", "end", "time")),
    12: ("Scale", "<2f", ("end", "time")),                            # ScaleHook.cs:10-16
    13: ("CreateParticle", "<II7fI", ("emitter_info_id", "part_index",
                                      ("offset", 7), "emitter_id")),  # CreateParticleHook.cs:12-20
    14: ("DestroyParticle", "<I", ("emitter_id",)),                   # DestroyParticleHook.cs:9-14
    15: ("StopParticle", "<I", ("emitter_id",)),                      # StopParticleHook.cs:9-14
    16: ("NoDraw", "<I", ("no_draw",)),
    17: ("DefaultScript", "", ()),                                    # AnimationHook.cs:145-146
    18: ("DefaultScriptPart", "<I", ("part_index",)),                 # DefaultScriptPartHook.cs:9-14
    19: ("CallPES", "<If", ("script_id", "pause")),                   # CallPESHook.cs:10-16
    20: ("Transparent", "<3f", ("start", "end", "time")),
    21: ("SoundTweaked", "<I3f", ("sound_id", "priority", "probability", "volume")),
    22: ("SetOmega", "<3f", (("axis", 3),)),                          # SetOmegaHook.cs:10-15
    23: ("TextureVelocity", "<2f", ("u_speed", "v_speed")),
    24: ("TextureVelocityPart", "<I2f", ("part_index", "u_speed", "v_speed")),
    25: ("SetLight", "<i", ("lights_on",)),
    # CreateBlockingParticle.cs:4-6: a CreateParticleHook with nothing of its own
    26: ("CreateBlockingParticle", "<II7fI", ("emitter_info_id", "part_index",
                                              ("offset", 7), "emitter_id")),
}
REPLACE_OBJECT = 5          # a uint16 part, then a data id of known type 0x01
# A list of hooks whose first unread one leaves ACE re-peeking the same type for
# every one after it: more than this many is refused rather than held
MOST_NULL_HOOKS = 1 << 20


class ModelError(Exception):
    pass


class _Reader:
    __slots__ = ("b", "at", "what", "unread")

    def __init__(self, blob, what):
        self.b, self.at, self.what = blob, 0, what
        self.unread = []            # (hook type, byte) of each hook ACE reads nothing of

    def need(self, n, what):
        if self.at + n > len(self.b):
            raise ModelError(f"{self.what}: {what} runs off the end at byte {self.at:,}"
                             + self.why_unread())

    def take(self, fmt, what):
        n = struct.calcsize(fmt)
        self.need(n, what)
        v = struct.unpack_from(fmt, self.b, self.at)
        self.at += n
        return v

    def u8(self, what):
        return self.take("<B", what)[0]

    def u16(self, what):
        return self.take("<H", what)[0]

    def u32(self, what):
        return self.take("<I", what)[0]

    def i32(self, what):
        return self.take("<i", what)[0]

    def count(self, what, each):
        """A uint32 count whose items take at least `each` bytes."""
        n = self.u32(what)
        if n * each > len(self.b) - self.at:
            raise ModelError(f"{self.what}: {what} claims {n:,} entries "
                             f"with {len(self.b) - self.at:,} bytes left" + self.why_unread())
        return n

    def compressed(self, what):
        """ReadCompressedUInt32: 1, 2 or 4 bytes, by the top bits of the first."""
        b0 = self.u8(what)
        if not b0 & 0x80:
            return b0
        b1 = self.u8(what)
        if not b0 & 0x40:
            return ((b0 & 0x7F) << 8) | b1
        s = self.u16(what)
        return ((((b0 & 0x3F) << 8) | b1) << 16) | s

    def data_id(self, known, what):
        """ReadAsDataIDOfKnownType."""
        v = self.u16(what)
        if v & 0x8000:
            lower = self.u16(what)
            return known + (((v & 0x3FFF) << 16) | lower)
        return known + v

    def tag(self, what):
        self.need(4, what)
        t = self.b[self.at:self.at + 4][::-1].decode("ascii", "replace")
        return t

    def done(self):
        if self.at != len(self.b):
            raise ModelError(f"{self.what}: read {self.at:,} of its {len(self.b):,} bytes"
                             + self.why_unread())

    def why_unread(self):
        """What to add to a refusal when a hook of a type ACE does not read was met:
        the likeliest reason the bytes after it made no sense."""
        if not self.unread:
            return ""
        kind, at = self.unread[0]
        return (f" (after an animation hook of type {kind} at byte {at:,}, which ACE "
                f"reads nothing of: AnimationHook.cs:38-39, 149-152)")


def _frame(r, what):
    """(origin (x, y, z), rotation (w, x, y, z))."""
    v = r.take("<7f", what)
    return (v[0], v[1], v[2]), (v[3], v[4], v[5], v[6])


# ---- Setup ------------------------------------------------------------------
class Setup:
    __slots__ = ("setup_id", "flags", "parts", "parents", "scales", "holding",
                 "connections", "placements", "hooks", "cylspheres", "spheres",
                 "height", "radius", "step_up", "step_down", "sorting_sphere",
                 "selection_sphere", "lights", "default_animation",
                 "default_script", "default_motion_table", "default_sound_table",
                 "default_script_table", "placement_hooks", "unread")

    def frames(self, placement=DEFAULT_PLACEMENT):
        """One (origin, rotation) per part for a pose: the one asked for, else
        Default, else the first the file has, else every part at the origin."""
        for key in (placement, DEFAULT_PLACEMENT):
            if key in self.placements:
                return self.placements[key]
        if self.placements:
            return next(iter(self.placements.values()))
        return [((0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0))] * len(self.parts)


def _locations(r, what):
    out = {}
    for _ in range(r.count(what, 32)):
        key = r.i32(what)
        out[key] = (r.i32(what), _frame(r, what))
    return out


class Hook:
    """One animation hook: its type (`kind`, AnimationHookType), its direction
    (AnimationHookDir: -1 backward, 0 both, 1 forward) and its fields by name, as
    HOOK_FIELDS lists them; ReplaceObject's are `part_index` and `model`."""
    __slots__ = ("kind", "direction", "fields")

    def __init__(self, kind, direction, fields):
        self.kind, self.direction, self.fields = kind, direction, fields

    @property
    def name(self):
        return "ReplaceObject" if self.kind == REPLACE_OBJECT else HOOK_FIELDS[self.kind][0]

    def __repr__(self):
        return f"<Hook {self.name} {self.direction} {self.fields}>"


def read_hook(r):
    """AnimationHook.ReadHook: the hook at the reader's place, or None for a type
    ACE's switch does not list, of which nothing is read - not even its type, which
    ACE peeks and puts back (AnimationHook.cs:38-39, 149-158)."""
    at = r.at
    kind = r.u32("an animation hook")
    if kind != REPLACE_OBJECT and kind not in HOOK_FIELDS:
        r.at = at
        r.unread.append((kind, at))
        return None
    direction = r.i32("an animation hook's direction")
    if kind == REPLACE_OBJECT:
        part = r.u16("a ReplaceObject hook's part")
        model = r.data_id(0x01000000, "a ReplaceObject hook's model")
        return Hook(kind, direction, {"part_index": part & 0xFF, "model": model})
    name, fmt, names = HOOK_FIELDS[kind]
    values = r.take(fmt, f"a {name} hook") if fmt else ()
    fields, i = {}, 0
    for n in names:
        if isinstance(n, tuple):
            n, width = n
            v = values[i:i + width]
            fields[n] = (v[:3], v[3:]) if width == 7 else v
            i += width
        else:
            fields[n] = values[i]
            i += 1
    return Hook(kind, direction, fields)


def read_hooks(r, what):
    """A uint32 count, then that many hooks (AnimationFrame.cs:25-30). Once one
    comes back None nothing has moved, so ACE meets the same type for every one
    left, and each of them is None as well."""
    n = r.u32(what)
    out = []
    while len(out) < n:
        h = read_hook(r)
        if h is None:
            left = n - len(out)
            if left > MOST_NULL_HOOKS:
                raise ModelError(f"{r.what}: {what} claims {n:,}, {left:,} of them "
                                 f"after one ACE reads nothing of" + r.why_unread())
            out.extend([None] * left)
            break
        out.append(h)
    return out


def _kinds(hooks):
    return [h.kind if h is not None else None for h in hooks]


def read_setup(blob):
    r = _Reader(blob, "a Setup")
    s = Setup()
    s.setup_id = r.u32("its id")
    if s.setup_id >> 24 != SETUP:
        raise ModelError(f"this file says it is 0x{s.setup_id:08X}, not a Setup")
    s.flags = r.u32("its flags")
    n = r.count("its parts", 4)
    s.parts = list(r.take(f"<{n}I", "its parts"))
    s.parents = list(r.take(f"<{n}I", "its parent indexes")) if s.flags & HAS_PARENT else None
    if s.flags & HAS_SCALE:
        v = r.take(f"<{3 * n}f", "its scales")
        s.scales = [v[i:i + 3] for i in range(0, 3 * n, 3)]
    else:
        s.scales = None
    s.holding = _locations(r, "its holding locations")
    s.connections = _locations(r, "its connection points")
    # `hooks` every placement's hook types, in file order (None for one ACE reads
    # nothing of); `placement_hooks` the Hooks themselves, by placement
    s.placements, s.hooks, s.placement_hooks = {}, [], {}
    for _ in range(r.count("its placement frames", 4 + 28 * n + 4)):
        key = r.i32("a placement")
        s.placements[key] = [_frame(r, "a placement frame") for _ in range(n)]
        s.placement_hooks[key] = read_hooks(r, "a placement's hooks")
        s.hooks.extend(_kinds(s.placement_hooks[key]))
    s.cylspheres = [r.take("<5f", "a cylinder sphere")
                    for _ in range(r.count("its cylinder spheres", 20))]
    s.spheres = [r.take("<4f", "a sphere") for _ in range(r.count("its spheres", 16))]
    s.height, s.radius, s.step_up, s.step_down = r.take("<4f", "its sizes")
    s.sorting_sphere = r.take("<4f", "its sorting sphere")
    s.selection_sphere = r.take("<4f", "its selection sphere")
    s.unread = r.unread
    s.lights = {}
    for _ in range(r.count("its lights", 4 + 28 + 16)):
        key = r.i32("a light")
        s.lights[key] = (_frame(r, "a light"), r.take("<Ifff", "a light"))
    (s.default_animation, s.default_script, s.default_motion_table,
     s.default_sound_table, s.default_script_table) = r.take("<5I", "its default ids")
    r.done()
    return s


# ---- GfxObj -----------------------------------------------------------------
class Polygon:
    __slots__ = ("stippling", "sides", "pos_surface", "neg_surface", "vertices",
                 "pos_uvs", "neg_uvs")


class GfxObj:
    __slots__ = ("gfx_id", "flags", "surfaces", "vertices", "polygons",
                 "sort_center", "degrade", "physics_polygons", "physics_bsp", "drawing_sphere")

    def __init__(self):
        self.vertices = {}      # key -> (origin, normal, [(u, v), ...])
        self.polygons = {}      # key -> Polygon (the drawing ones)
        self.physics_polygons = {}   # key -> Polygon, when read with physics=True
        self.physics_bsp = None      # its physics BSP, when read with physics=True
        self.drawing_sphere = None   # its drawing BSP's root sphere, when read with physics=True


def _vertices(r, g):
    kind = r.i32("its vertex type")
    if kind != 1:
        raise ModelError(f"{r.what}: vertex type {kind}; ACE reads only type 1 "
                         f"(CVertexArray.cs)")
    for _ in range(r.count("its vertices", 2 + 2 + 24)):
        key, n_uv = r.take("<HH", "a vertex")
        v = r.take("<6f", "a vertex")
        uv = r.take(f"<{2 * n_uv}f", "a vertex's UVs")
        g.vertices[key] = (v[:3], v[3:], [uv[i:i + 2] for i in range(0, 2 * n_uv, 2)])


def _polygons(r, keep):
    out = {}
    for _ in range(r.compressed("a polygon count")):
        key = r.u16("a polygon's key")
        n_pts, stip = r.take("<BB", "a polygon")
        sides, pos_s, neg_s = r.take("<ihh", "a polygon")
        verts = r.take(f"<{n_pts}h", "a polygon's vertices")
        pos_uv = r.take(f"<{n_pts}B", "a polygon's UVs") if not stip & NO_POS else ()
        neg_uv = (r.take(f"<{n_pts}B", "a polygon's back UVs")
                  if sides == CULL_CLOCKWISE and not stip & NO_NEG else ())
        if keep:
            p = Polygon()
            p.stippling, p.sides = stip, sides
            p.pos_surface, p.vertices, p.pos_uvs = pos_s, verts, pos_uv
            if sides == CULL_NONE:
                p.neg_surface, p.neg_uvs = pos_s, pos_uv
            else:
                p.neg_surface, p.neg_uvs = neg_s, neg_uv
            out[key] = p
    return out


PHYSICS, DRAWING = "physics", "drawing"
_POS = {"BPnn", "BPIn", "BPIN", "BPnN"}
_NEG = {"BpIN", "BpnN", "BPIN", "BPnN"}


def _bsp(r, tree, depth=0):
    """One BSP node and everything under it (BSPNode.ReadNode): a physics tree's
    as kept (the module's docstring); of a drawing tree only its node's sphere
    ("drawing", sphere) - None for a leaf, which has none."""
    if depth > 4096:
        raise ModelError(f"{r.what}: its {tree} BSP tree is deeper than 4,096")
    kind = r.tag(f"a {tree} BSP node")
    r.at += 4
    if kind == "LEAF":
        index = r.i32("a BSP leaf's index")
        if tree == PHYSICS:
            solid = r.i32("a BSP leaf's solid")
            sphere = r.take("<4f", "a BSP leaf's sphere")
            polys = r.take(f"<{r.count('a BSP leaf polygon list', 2)}H", "a BSP leaf's polygons")
            return ("LEAF", index, solid, sphere, polys)
        return None
    plane = r.take("<4f", f"a {tree} BSP plane")
    if kind == "PORT":
        front = _bsp(r, tree, depth + 1)
        back = _bsp(r, tree, depth + 1)
        if tree == DRAWING:
            sphere = r.take("<4f", "a BSP portal's sphere")
            n_poly, n_port = r.take("<II", "a BSP portal")
            r.need(2 * n_poly + 4 * n_port, "a BSP portal's lists")
            r.at += 2 * n_poly + 4 * n_port
            return ("drawing", sphere)
        return (kind, plane, front, back)
    front = _bsp(r, tree, depth + 1) if kind in _POS else None
    back = _bsp(r, tree, depth + 1) if kind in _NEG else None
    sphere = r.take("<4f", f"a {tree} BSP node's sphere")
    if tree == DRAWING:
        r.take(f"<{r.count('a BSP node polygon list', 2)}H", "a BSP node's polygons")
        return ("drawing", sphere)
    return (kind, plane, front, back, sphere)


def read_gfxobj(blob, physics=False):
    """A GfxObj; its physics polygons and BSP kept only with `physics`."""
    r = _Reader(blob, "a GfxObj")
    g = GfxObj()
    g.gfx_id = r.u32("its id")
    if g.gfx_id >> 24 != GFXOBJ:
        raise ModelError(f"this file says it is 0x{g.gfx_id:08X}, not a GfxObj")
    g.flags = r.u32("its flags")
    n = r.compressed("its surface count")
    g.surfaces = list(r.take(f"<{n}I", "its surfaces"))
    _vertices(r, g)
    if g.flags & HAS_PHYSICS:
        polys = _polygons(r, keep=physics)
        tree = _bsp(r, PHYSICS)
        if physics:
            g.physics_polygons, g.physics_bsp = polys, tree
    g.sort_center = r.take("<3f", "its sort centre")
    if g.flags & HAS_DRAWING:
        g.polygons = _polygons(r, keep=True)
        tree = _bsp(r, DRAWING)
        if physics and tree is not None:
            g.drawing_sphere = tree[1]
    g.degrade = r.u32("its degrade id") if g.flags & HAS_DEGRADE else 0
    r.done()
    return g


def read_gfxobj_surfaces(blob):
    """A GfxObj's surfaces alone: (its id, [surface ids]).

    They come first, after the id and the flags (ACE GfxObj.cs:33-37; the same
    three reads open `read_gfxobj`), and they are all that naming a model or
    telling whether it shows anything needs. Reading only them is what lets the
    Appearance editor name 15,318 models without holding 15,318 meshes: on a real dat,
    3.0s and 44MB, against 4.8-12.4s and 723MB decoding every one whole, with the
    same 53 empty models and the same surface list for every one.

    It cannot see damage past the list: a model whose mesh will not read, which
    `read_gfxobj` refuses, is read here. A real dat has none (0 of 15,318 refused).
    """
    r = _Reader(blob, "a GfxObj")
    gfx_id = r.u32("its id")
    if gfx_id >> 24 != GFXOBJ:
        raise ModelError(f"this file says it is 0x{gfx_id:08X}, not a GfxObj")
    r.u32("its flags")
    n = r.compressed("its surface count")
    return gfx_id, list(r.take(f"<{n}I", "its surfaces"))


# ---- Surface, SurfaceTexture ------------------------------------------------
class Surface:
    __slots__ = ("surface_id", "type", "texture", "palette", "colour",
                 "translucency", "luminosity", "diffuse")

    @property
    def is_image(self):
        return bool(self.type & (BASE1_IMAGE | BASE1_CLIPMAP))


def read_surface(blob, surface_id=0):
    """A Surface. The file carries no id of its own (Surface.cs reads none), so
    the caller says which it is."""
    r = _Reader(blob, "a Surface")
    s = Surface()
    s.surface_id = surface_id
    s.type = r.u32("its type")
    s.texture = s.palette = s.colour = 0
    if s.is_image:
        s.texture, s.palette = r.take("<II", "its texture and palette")
    else:
        s.colour = r.u32("its colour")
    s.translucency, s.luminosity, s.diffuse = r.take("<3f", "its lighting")
    r.done()
    return s


class Animation:
    """An Animation (0x03): `frames[k][i]` is part i's (origin, rotation) at frame k,
    in the object's own space as a placement frame is; `positions` the whole
    object's frame at each, when the file has them, else []; `hooks[k]` frame k's
    hook types and `frame_hooks[k]` its Hooks (None for one ACE reads nothing of);
    `unread` the (type, byte) of each hook ACE reads nothing of, as on a Setup."""
    __slots__ = ("anim_id", "flags", "parts", "frames", "positions", "hooks", "frame_hooks",
                 "unread")


def read_animation(blob):
    r = _Reader(blob, "an Animation")
    a = Animation()
    a.anim_id = r.u32("its id")
    if a.anim_id >> 24 != ANIMATION:
        raise ModelError(f"this file says it is 0x{a.anim_id:08X}, not an Animation")
    a.flags = r.u32("its flags")
    a.parts = r.u32("its part count")
    n = r.u32("its frame count")
    if n * (28 * a.parts + 4) > len(blob) - r.at:
        raise ModelError(f"an Animation: {n:,} frames of {a.parts:,} parts claimed "
                         f"with {len(blob) - r.at:,} bytes left")
    a.positions = [_frame(r, "a position frame") for _ in range(n)] if a.flags & POS_FRAMES else []
    a.frames, a.hooks, a.frame_hooks = [], [], []
    for _ in range(n):
        a.frames.append([_frame(r, "a part's frame") for _ in range(a.parts)])
        a.frame_hooks.append(read_hooks(r, "a frame's hooks"))
        a.hooks.append(_kinds(a.frame_hooks[-1]))
    a.unread = r.unread
    r.done()
    return a


def read_surface_texture(blob):
    """(id, [0x06 RenderSurface ids])."""
    r = _Reader(blob, "a SurfaceTexture")
    own = r.u32("its id")
    if own >> 24 != SURFACE_TEXTURE:
        raise ModelError(f"this file says it is 0x{own:08X}, not a SurfaceTexture")
    r.i32("its first field")
    r.u8("its second field")
    n = r.count("its pictures", 4)
    pics = list(r.take(f"<{n}I", "its pictures"))
    r.done()
    return own, pics
