"""The whole surface of Dereth, drawn from the client's dats, for the Landblock
editor's "Dereth Surface" tab (panels/placement/surface.py). No Qt here.

**What is drawn**: 255 x 255
landblocks, one pixel a cell - 8 x 8 cells a landblock, so 2,040 x 2,040 - north up and
x east. A cell's colour is its terrain kind's, brown where its road bits are set, lighter
or darker by the height step across it. The names of towns are left out (his).

**Read with the toolkit's own readers, nothing new** (core/dat/land.py and cells.py,
each written from ACE's, ACEmulator/ACE @ aadedb3):

- each landblock's terrain file, the cell dat's 0xXXYYFFFF (`land.read_cell_landblock`;
  FileTypes/CellLandblock.cs:44-68). A vertex's word and height are at x * 9 + y, x east
  and y north. A cell (cx, cy) is coloured by its south-west vertex, (cx, cy): its road
  bits (0-1) and terrain kind (bits 2-6). Its relief is the height of its north-west
  corner, (cx, cy + 1), less that of its south-east corner, (cx + 1, cy), in metres
  through the region's LandHeightTable: a cell that rises toward the north-west faces the
  light (`RELIEF` a metre, clamped to `LOW`..`HIGH`, in `LEVELS` steps);
- the region, the portal dat's 0x13000000 (`land.read_region`): the height table and
  each terrain kind's colour (TerrainType.cs:12-20, TerrainColor, 0xAARRGGBB);
- each landblock's LandblockInfo, the cell dat's 0xXXYYFFFE (`cells.read_landblock_info`),
  read only when the terrain file says it has objects, as ACE's physics does
  (ACE.Server/Physics/Common/Landblock.cs:50-52: `BlockInfoExists =
  landblock.HasObjects; if (BlockInfoExists) Info = GetLandblockInfo(ID - 1)`): its
  buildings, each a model, an origin in the landblock and a turn.

**The colours**: the
region's own colour for each kind, calmed (`calm`): a bright green - green the largest
channel and over 180 - pulled 55% toward its grey (the mean of its three channels) and
darkened to 0.80; any other colour pulled 25% toward its grey and to 0.95. Roads are
`ROAD_RGB`. He saw and approved the picture these figures make, not the figures.

**The picture is an index per pixel**, not colours: 0 for a landblock with no terrain
file, else 1 + group * LEVELS + level, where the group is the terrain kind (0-31) or
`ROAD_GROUP`, and `colour_table` gives the 256 colours. So the picture is 4 MB, not 16,
and is kept on disk as it is.

**Where the work happens.** Every terrain file of the cell dat (65,025 in his, about 8 s
in plain Python with the buildings, linked VM) is read on the tab's own thread
(`read_surface`, stoppable), and the result is kept on disk keyed to both dats' path,
size and modification time and this module's `VERSION` (`load`): the next opening reads
the kept file alone, and a patched dat finds none and reads again. A kept file for other
dats is deleted when a new one is written.

**A building's outline from above** (`model_outline`) is the convex hull of its model's
corners in the model's own space - a 0x01 model's vertices, a 0x02 Setup's footprint
(core/dat/footprint.py) - as `core.placeland.building_outlines` makes it for the editor;
`placed` turns it by the building's rotation and puts it at its origin. Worked out on the
thread, each model once, only for buildings in view.
"""
import hashlib
import json
import os
import struct
import zlib

from core.placement import rotate
from . import cells, container, land, models

VERSION = 1
BLOCKS = 255                    # landblocks a side, 0x00 to 0xFE
CELLS = 8                       # cells a landblock side
WIDTH = BLOCKS * CELLS          # 2,040 pixels a side
CELL_M = 24.0                   # metres a cell
BLOCK_M = CELL_M * CELLS        # 192 metres a landblock
EMPTY = 0                       # the index of a pixel with no terrain file
ROAD_GROUP = 32
LEVELS = 7
LOW, HIGH = 0.55, 1.45          # the relief's clamp
STEP = (HIGH - LOW) / (LEVELS - 1)
RELIEF = 0.03                   # lighter by this much a metre the cell rises toward the north-west
ROAD_RGB = (125, 108, 84)
EMPTY_RGB = (28, 30, 34)
BRIGHT_GREEN = 180              # a green channel over this, and the largest, is calmed harder
CACHE_NAME = "dereth surface"
MAGIC = b"ACTKSURF"


class Surface:
    """The surface as read: `present` (65,536 bytes, 1 where landblock 0xXXYY has a
    terrain file), `pixels` (WIDTH x WIDTH indexes, the top row first), `kinds`
    [(name, 0xAARRGGBB)] from the region, `buildings` [(landblock, model, x, y, w, qx,
    qy, qz)] with x and y metres in the landblock, `unread` (terrain files that would
    not read), `from_cache`."""
    __slots__ = ("present", "pixels", "kinds", "buildings", "unread", "from_cache")

    def has(self, lb):
        return 0 <= lb <= 0xFFFF and self.present[lb] == 1

    def landblocks(self):
        return sum(self.present)


class SurfaceError(Exception):
    pass


# ---- the colours -------------------------------------------------------------
def calm(rgb):
    """A terrain kind's colour, calmed (module docstring): (r, g, b) -> (r, g, b)."""
    r, g, b = rgb
    grey = (r + g + b) / 3.0
    if g >= r and g >= b and g > BRIGHT_GREEN:
        pull, dark = 0.55, 0.80
    else:
        pull, dark = 0.25, 0.95
    return tuple(max(0, min(255, int(round((c + (grey - c) * pull) * dark)))) for c in rgb)


def argb_rgb(argb):
    return ((argb >> 16) & 0xFF, (argb >> 8) & 0xFF, argb & 0xFF)


def factor(level):
    return LOW + STEP * level


def level_of(rise):
    """The relief level (0..LEVELS-1) for a cell rising `rise` metres toward the
    north-west: 1.0 is level (LEVELS - 1) / 2."""
    f = min(HIGH, max(LOW, 1.0 + RELIEF * rise))
    return int(round((f - LOW) / STEP))


def colour_table(kinds):
    """The 256 colours (0xFFRRGGBB) of the picture's indexes, for `kinds`
    [(name, 0xAARRGGBB)]: each kind calmed, roads `ROAD_RGB`, each at every relief level."""
    out = [0xFF000000 | (EMPTY_RGB[0] << 16) | (EMPTY_RGB[1] << 8) | EMPTY_RGB[2]] * 256
    groups = [calm(argb_rgb(c)) for _n, c in list(kinds)[:32]]
    groups += [(128, 128, 128)] * (32 - len(groups))      # a kind the region lacks: grey
    groups.append(ROAD_RGB)
    for g, rgb in enumerate(groups):
        for lv in range(LEVELS):
            f = factor(lv)
            r, gg, b = (max(0, min(255, int(round(c * f)))) for c in rgb)
            out[1 + g * LEVELS + lv] = 0xFF000000 | (r << 16) | (gg << 8) | b
    return out


# ---- where things are on the picture -------------------------------------------
def landblock_at(u, v):
    """The landblock 0xXXYY under the picture's point (u, v) - pixels from the top
    left - or None off the map."""
    if not (0 <= u < WIDTH and 0 <= v < WIDTH):
        return None
    x = int(u) // CELLS
    y = BLOCKS - 1 - int(v) // CELLS
    return (x << 8) | y


def landblock_rect(lb):
    """(u, v, side) of a landblock's square on the picture, its top-left corner."""
    x, y = lb >> 8, lb & 0xFF
    return x * CELLS, (BLOCKS - 1 - y) * CELLS, CELLS


def point(lb, mx, my):
    """The picture's point of metres (mx, my) in landblock lb: x east, y north."""
    x, y = lb >> 8, lb & 0xFF
    return x * CELLS + mx / CELL_M, WIDTH - (y * BLOCK_M + my) / CELL_M


def parse_landblock(text):
    """A landblock typed as A9B4, 0xA9B4 or a9b4 (also a full cell id's top four, as
    0xA9B4001F): its number, or None when it is not one."""
    t = (text or "").strip()
    if t[:2].lower() == "0x":
        t = t[2:]
    if len(t) == 8:
        t = t[:4]
    if len(t) != 4 or any(c not in "0123456789abcdefABCDEF" for c in t):
        return None
    lb = int(t, 16)
    return lb if (lb >> 8) < BLOCKS and (lb & 0xFF) < BLOCKS else None


# ---- reading --------------------------------------------------------------------
def _fill(pixels, lb, t, z):
    """One landblock's 64 pixels (module docstring)."""
    x, y = lb >> 8, lb & 0xFF
    terrain = t.terrain
    top = (BLOCKS - 1 - y) * CELLS
    left = x * CELLS
    for cx in range(CELLS):
        col = left + cx
        for cy in range(CELLS):
            i = cx * 9 + cy
            word = terrain[i]
            group = ROAD_GROUP if word & land.ROAD_MASK else (word & land.TYPE_MASK) >> land.TYPE_SHIFT
            rise = z[i + 1] - z[i + 9]          # its north-west corner less its south-east
            pixels[(top + CELLS - 1 - cy) * WIDTH + col] = 1 + group * LEVELS + level_of(rise)


def read_surface(cell_dat, portal_dat, should_stop=None, on_progress=None):
    """The Surface from two open dats, or None when stopped. Raises SurfaceError when
    the region will not read."""
    blob = portal_dat.read(land.REGION_ID)
    if blob is None:
        raise SurfaceError(f"your portal dat has no region (0x{land.REGION_ID:08X})")
    try:
        region = land.read_region(blob)
    except land.LandError as err:
        raise SurfaceError(f"the region would not read: {err}") from None
    table = region.defs.heights
    s = Surface()
    s.present = bytearray(0x10000)
    s.pixels = bytearray(WIDTH * WIDTH)
    s.kinds = [(n, c) for n, c, _scenes in region.terrain_types]
    s.buildings, s.unread, s.from_cache = [], 0, False
    ids = sorted(oid for oid in cell_dat.files if (oid & 0xFFFF) == land.TERRAIN
                 and (oid >> 24) < BLOCKS and ((oid >> 16) & 0xFF) < BLOCKS)
    for n, oid in enumerate(ids):
        if on_progress is not None and n % 2048 == 0:
            on_progress(n, len(ids))
        if should_stop is not None and n % 256 == 0 and should_stop():
            return None
        lb = oid >> 16
        try:
            t = land.read_cell_landblock(cell_dat.read(oid))
        except (land.LandError, TypeError):
            s.unread += 1
            continue
        s.present[lb] = 1
        _fill(s.pixels, lb, t, [table[h] for h in t.heights])
        if t.has_objects:
            info = cell_dat.read((lb << 16) | 0xFFFE)
            if info is None:
                continue
            try:
                got = cells.read_landblock_info(info)
            except Exception:                   # a LandblockInfo that will not read: no buildings
                continue
            for model, origin, rot, _portals in got.buildings:
                s.buildings.append((lb, model, origin[0], origin[1]) + tuple(rot))
    return s


# ---- kept on disk ------------------------------------------------------------------
def _stat(path):
    st = os.stat(path)
    return f"{os.path.abspath(path)}|{st.st_size}|{st.st_mtime_ns}"


def cache_file(cell_path, portal_path, cache_dir):
    key = hashlib.sha1(f"{VERSION}|{_stat(cell_path)}|{_stat(portal_path)}".encode("utf-8")
                       ).hexdigest()[:16]
    return os.path.join(cache_dir, f"{CACHE_NAME} {key}.bin")


def _write(where, s):
    head = json.dumps({"kinds": s.kinds, "buildings": s.buildings, "unread": s.unread}
                      ).encode("utf-8")
    parts = [head, zlib.compress(bytes(s.present), 6), zlib.compress(bytes(s.pixels), 6)]
    tmp = where + ".part"
    with open(tmp, "wb") as f:
        f.write(MAGIC)
        for p in parts:
            f.write(struct.pack("<I", len(p)))
            f.write(p)
    os.replace(tmp, where)
    folder = os.path.dirname(where)
    for name in os.listdir(folder):            # a kept file for other dats: thrown away
        full = os.path.join(folder, name)
        if name.startswith(CACHE_NAME + " ") and full != where:
            try:
                os.remove(full)
            except OSError:
                pass


def _read(where):
    with open(where, "rb") as f:
        blob = f.read()
    if blob[:len(MAGIC)] != MAGIC:
        raise ValueError("not a kept surface")
    at, parts = len(MAGIC), []
    for _ in range(3):
        (n,) = struct.unpack_from("<I", blob, at)
        parts.append(blob[at + 4:at + 4 + n])
        at += 4 + n
    head = json.loads(parts[0].decode("utf-8"))
    s = Surface()
    s.present = bytearray(zlib.decompress(parts[1]))
    s.pixels = bytearray(zlib.decompress(parts[2]))
    if len(s.present) != 0x10000 or len(s.pixels) != WIDTH * WIDTH:
        raise ValueError("a kept surface of the wrong size")
    s.kinds = [tuple(k) for k in head["kinds"]]
    s.buildings = [tuple(b) for b in head["buildings"]]
    s.unread, s.from_cache = int(head["unread"]), True
    return s


def load(cell_path, portal_path, cache_dir=None, should_stop=None, on_progress=None):
    """The Surface of the dats at these paths: kept on disk in `cache_dir` (module
    docstring), else read and kept. None when stopped. Raises container.DatError for a
    file that is not the dat it should be, SurfaceError for a region that will not read."""
    where = None
    if cache_dir:
        try:
            where = cache_file(cell_path, portal_path, cache_dir)
            return _read(where)
        except (OSError, ValueError, KeyError, TypeError, struct.error, zlib.error):
            pass
    cell = container.Dat(cell_path)
    try:
        portal = container.Dat(portal_path)
    except container.DatError:
        cell.close()
        raise
    try:
        if cell.header.data_set != container.CELL:
            raise container.DatError(f"{os.path.basename(cell_path)} is not a cell dat")
        if portal.header.data_set != container.PORTAL:
            raise container.DatError(f"{os.path.basename(portal_path)} is not a portal dat")
        s = read_surface(cell, portal, should_stop, on_progress)
    finally:
        cell.close()
        portal.close()
    if s is not None and where:
        try:
            os.makedirs(cache_dir, exist_ok=True)
            _write(where, s)
        except OSError:
            pass
    return s


# ---- buildings from above -----------------------------------------------------------
def model_outline(portal_dat, footprints, model):
    """A building model's outline from above in its own space [(x, y)], or None when the
    dat lacks it or it will not read: a 0x01 model's vertices, a 0x02 Setup's footprint
    (`footprints`, a core.dat.footprint.Footprints), hulled."""
    from .footprint import hull
    blob = portal_dat.read(model)
    if blob is None:
        return None
    try:
        if model >> 24 == models.GFXOBJ:
            pts = [v[0] for v in models.read_gfxobj(blob).vertices.values()]
            return hull((p[0], p[1]) for p in pts) or None
        if model >> 24 == models.SETUP:
            got = footprints.of(model)
            return list(got[0]) if got else None
    except models.ModelError:
        return None
    return None


def placed(outline, building):
    """A building's outline on the picture [(u, v)]: `outline` turned by its rotation
    and put at its origin in its landblock."""
    lb, _model, ox, oy, w, qx, qy, qz = building
    out = []
    for x, y in outline:
        q = rotate((w, qx, qy, qz), (x, y, 0.0))
        out.append(point(lb, ox + q[0], oy + q[1]))
    return out
