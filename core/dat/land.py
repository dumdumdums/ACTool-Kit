"""The open land out of the dats: each landblock's terrain file from the cell dat,
and the height table from the portal dat's region - read whole, as ACE reads them.

**Written from ACE's own readers**, ACEmulator/ACE @ aadedb3, ACE.DatLoader,
each file's reader searched for `Position`, `Seek` and `AlignBoundary` as well as
its `Read` calls:

    FileTypes/CellLandblock.cs:44-68   the cell dat's 0xXXYYFFFF: id; a uint32
                                       HasObjects, true only when it is 1; 81
                                       uint16 terrain words; 81 byte heights;
                                       AlignBoundary. No Position, no Seek.
                                       A terrain word: bits 0-1 road, 2-6 the
                                       terrain type, 11-15 the scene type
                                       (:31-37, the masks and shifts)
    FileTypes/RegionDesc.cs:29-37      the portal dat's 0x13000000: id, region
                                       number, version (uint32 each), the name as
                                       a PString, AlignBoundary, then LandDefs -
                                       read no further here: GameTime, the sky,
                                       sound, scenes and terrain kinds follow
    BinaryReaderExtensions.cs:63-79    a PString: a uint16 length, then that many
                                       bytes (sizeOfLength 2, the default)
    BinaryReaderExtensions.cs:12-19    AlignBoundary: to the next multiple of four
                                       from the start of the file - ACE reads each
                                       file from a MemoryStream of its own bytes
                                       (DatDatabase.cs:76-78)
    Entity/LandDefs.cs:19-31           int32 NumBlockLength, NumBlockWidth; float
                                       SquareLength; int32 LBlockLength,
                                       VertexPerCell; float MaxObjHeight, SkyHeight,
                                       RoadWidth; 256 floats, the LandHeightTable

The rest of the region, as far as the scenery needs it (`read_region`; the trees and
rocks the server grows, core/placescenery.py), RegionDesc.cs:39-53 on from LandDefs:
GameTime; a uint32 PartsMask; the sky when it has 0x10, the sound when 0x01, the
scenes when 0x02; the terrain kinds always (RegionMisc, 0x0200, after them, is not
read). Each reader, in Entity/:

    GameTime.cs:17-37         double ZeroTimeOfYear; uint32 ZeroYear; float DayLength;
                              uint32 DaysPerYear; PString YearSpec; AlignBoundary;
                              TimesOfDay (a list); a uint32 count of week days, each a
                              PString and AlignBoundary; Seasons (a list)
    TimeOfDay.cs:11-17        float Start; uint32 IsNight; PString; AlignBoundary
    Season.cs:10-15           uint32 StartDate; PString; AlignBoundary
    SkyDesc.cs:12-20          double TickSize, LightTickSize; AlignBoundary; DayGroups
    DayGroup.cs:13-21         float ChanceOfOccur; PString; AlignBoundary; SkyObjects;
                              SkyTime
    SkyObject.cs:18-31        six floats, three uint32; AlignBoundary
    SkyTimeOfDay.cs:25-45     four floats, uint32, float, uint32, two floats, two
                              uint32; AlignBoundary; SkyObjReplace
    SkyObjectReplace.cs:14-24 two uint32, four floats; AlignBoundary
    SoundDesc.cs:10-13        STBDesc
    AmbientSTBDesc.cs:11-16   uint32 STBId; AmbientSounds
    AmbientSoundDesc.cs:13-20 uint32 SType; four floats
    SceneDesc.cs:10-13        SceneTypes
    SceneType.cs:11-16        uint32 StbIndex; Scenes, a List<uint>
    TerrainDesc.cs:11-15      TerrainTypes, then LandSurfaces (not read)
    TerrainType.cs:12-20      PString TerrainName; AlignBoundary; uint32 TerrainColor;
                              SceneTypes, a List<uint>

A list of things is a uint32 count, then each (UnpackableExtensions.cs:174-184); a
List<uint> is an int32 count - none when it is under 1 - then that many uint32
(:160-169). No reader of the chain uses Position or Seek.

A Scene, the portal dat's 0x12xxxxxx (FileTypes/Scene.cs:16-21): its id, then a list
of ObjectDesc (Entity/ObjectDesc.cs:21-44): uint32 ObjId; a Frame (Entity/Frame.cs:
37-46: three floats of origin, then the rotation's w, x, y and z); floats Freq,
DisplaceX, DisplaceY, MinScale, MaxScale, MaxRotation, MinSlope, MaxSlope; uint32
Align, Orient and WeenieObj. No alignment, no Position, no Seek. Bytes after a
Scene's objects, or after the region's terrain kinds, are counted (`leftover`, read by
`tools/check land.py`), never refused: ACE never checks.

A vertex's terrain word and height are at `x * 9 + y`, x east and y north
(Physics/Common/LandblockStruct.cs:322-342: vertex (x, y) stands at (24 x, 24 y,
LandHeightTable[its height byte])). What the ground then is - the triangles, the
split, water and slope - is core/placeland.py's.

A terrain file is never refused for bytes after its alignment: ACE never checks,
and they are counted (`leftover`) so `tools/check land.py` can say whether any real
file has them. One too short to hold what ACE reads is refused.
"""
import struct

TERRAIN = 0xFFFF
REGION_ID = 0x13000000
VERTICES = 81                          # 9 x 9
SIDE = 9

ROAD_MASK, TYPE_MASK, SCENE_MASK = 0x3, 0x7C, 0xF800     # CellLandblock.cs:31-33
TYPE_SHIFT, SCENE_SHIFT = 2, 11


class LandError(Exception):
    pass


class _Reader:
    __slots__ = ("b", "at", "what")

    def __init__(self, blob, what):
        self.b, self.at, self.what = blob, 0, what

    def take(self, fmt, what):
        n = struct.calcsize(fmt)
        if self.at + n > len(self.b):
            raise LandError(f"{self.what}: {what} runs off the end at byte {self.at:,}")
        v = struct.unpack_from(fmt, self.b, self.at)
        self.at += n
        return v

    def one(self, fmt, what):
        return self.take(fmt, what)[0]

    def align(self):
        """AlignBoundary: to the next multiple of four from the file's start."""
        self.at += (4 - self.at % 4) % 4

    def pstring(self, what):
        """ReadPString: a uint16 length, then that many bytes (BinaryReaderExtensions.cs:
        63-79). AlignBoundary is the caller's, as in ACE."""
        n = self.one("<H", f"{what}'s length")
        return self.take(f"<{n}s", what)[0].decode("latin-1")

    def things(self, read_one, what):
        """List<T>.Unpack: a uint32 count, then each (UnpackableExtensions.cs:174-184)."""
        n = self.one("<I", f"how many {what}")
        return [read_one(self) for _ in range(n)]

    def uints(self, what):
        """List<uint>.Unpack: an int32 count - none when under 1 - then that many uint32
        (UnpackableExtensions.cs:160-169)."""
        n = self.one("<i", f"how many {what}")
        return list(self.take(f"<{n}I", what)) if n > 0 else []


def road(word):
    return word & ROAD_MASK


def terrain_type(word):
    return (word & TYPE_MASK) >> TYPE_SHIFT


def scene_type(word):
    return (word & SCENE_MASK) >> SCENE_SHIFT


# ---- the cell dat's terrain file -------------------------------------------------
class CellLandblock:
    """One landblock's terrain file: `land_id` (0xXXYYFFFF), `has_objects` (ACE's
    physics reads the LandblockInfo only when this is set, Physics/Common/
    Landblock.cs:43-56), `terrain` (81 words) and `heights` (81 bytes), each at
    x * 9 + y; `leftover`, the bytes after its alignment."""
    __slots__ = ("land_id", "has_objects", "terrain", "heights", "leftover")

    @property
    def landblock(self):
        return (self.land_id >> 16) & 0xFFFF


def read_cell_landblock(blob):
    r = _Reader(blob, "a landblock's terrain")
    t = CellLandblock()
    t.land_id = r.one("<I", "its id")
    t.has_objects = r.one("<I", "whether it has objects") == 1
    t.terrain = list(r.take(f"<{VERTICES}H", "its terrain"))
    t.heights = list(r.take(f"<{VERTICES}B", "its heights"))
    r.align()
    t.leftover = max(len(blob) - r.at, 0)      # a file cut at 251 bytes lacks only padding
    return t


# ---- the portal dat's region: LandDefs ------------------------------------------
class LandDefs:
    """The region's name and LandDefs (`heights`: the LandHeightTable, 256 floats -
    a vertex's z is heights[its height byte]); `region`, the whole Region when it was
    read too (core/placeland.py, `read_heights`), else None and `region_why`."""
    __slots__ = ("region_id", "number", "version", "name", "block_length", "block_width",
                 "square_length", "lblock_length", "vertex_per_cell", "max_obj_height",
                 "sky_height", "road_width", "heights", "region", "region_why")


def _land_defs(r):
    d = LandDefs()
    d.region_id = r.one("<I", "its id")
    if d.region_id != REGION_ID:
        raise LandError(f"this file says it is 0x{d.region_id:08X}, not the region "
                        f"0x{REGION_ID:08X}")
    d.number, d.version = r.take("<II", "its number and version")
    d.name = r.pstring("its name")
    r.align()
    (d.block_length, d.block_width, d.square_length, d.lblock_length,
     d.vertex_per_cell, d.max_obj_height, d.sky_height, d.road_width) = r.take(
        "<iifiifff", "its LandDefs")
    d.heights = list(r.take("<256f", "its height table"))
    d.region, d.region_why = None, ""
    return d


def read_land_defs(blob):
    """The region's name and LandDefs alone: what the ground needs."""
    return _land_defs(_Reader(blob, "the region"))


# ---- the rest of the region, as far as its terrain kinds -------------------------
class Region:
    """The region read as far as its terrain kinds (`read_region`): `defs` (LandDefs),
    `parts_mask`, `scene_types` - for each scene type, its list of Scene ids (SceneDesc)
    - and `terrain_types`, each (name, colour, [scene type index for each of the 32
    scene bits]) (TerrainDesc); `leftover`, the bytes after them (RegionMisc and the
    land surfaces, not read)."""
    __slots__ = ("defs", "parts_mask", "scene_types", "terrain_types", "leftover")


def _time_of_day(r):
    r.take("<fI", "a time of day")
    r.pstring("a time of day's name")
    r.align()


def _season(r):
    r.one("<I", "a season's start")
    r.pstring("a season's name")
    r.align()


# A sky object (36 bytes), a sky object's replacement (24) and a sky's time of day (44)
# each end in ACE with an AlignBoundary that never moves: every one starts on a multiple
# of four and is a whole number of them, and so is the sky's two doubles before its own
# (SkyDesc.cs:16-18). Those four are not written here.
def _sky_object(r):
    r.take("<6f3I", "a sky object")


def _sky_replace(r):
    r.take("<2I4f", "a sky object's replacement")


def _sky_time(r):
    r.take("<4fIfI2f2I", "a sky's time of day")
    r.things(_sky_replace, "sky object replacements")


def _day_group(r):
    r.one("<f", "a day group's chance")
    r.pstring("a day group's name")
    r.align()
    r.things(_sky_object, "sky objects")
    r.things(_sky_time, "sky times of day")


def _ambient_sound(r):
    r.take("<I4f", "an ambient sound")


def _ambient_table(r):
    r.one("<I", "an ambient sound table's id")
    r.things(_ambient_sound, "ambient sounds")


def _scene_type(r):
    r.one("<I", "a scene type's sound table index")
    return r.uints("scenes of a scene type")


def _terrain_type(r):
    name = r.pstring("a terrain kind's name")
    r.align()
    colour = r.one("<I", "a terrain kind's colour")
    return name, colour, r.uints("scene types of a terrain kind")


def read_region(blob):
    """The region, 0x13000000, read as ACE reads it as far as its terrain kinds
    (RegionDesc.cs:30-53; the module's docstring): a Region."""
    r = _Reader(blob, "the region")
    g = Region()
    g.defs = _land_defs(r)
    r.take("<dIfI", "its game time")                       # GameTime
    r.pstring("its year's name")
    r.align()
    r.things(_time_of_day, "times of day")
    for _ in range(r.one("<I", "how many days of the week")):
        r.pstring("a day of the week")
        r.align()
    r.things(_season, "seasons")
    g.parts_mask = r.one("<I", "which parts it has")
    if g.parts_mask & 0x10:                                 # SkyDesc
        r.take("<2d", "its sky's tick sizes")
        r.things(_day_group, "day groups")
    if g.parts_mask & 0x01:                                 # SoundDesc
        r.things(_ambient_table, "ambient sound tables")
    g.scene_types = r.things(_scene_type, "scene types") if g.parts_mask & 0x02 else []
    g.terrain_types = r.things(_terrain_type, "terrain kinds")
    g.leftover = len(blob) - r.at
    return g


# ---- the portal dat's scenes: what a vertex of open land may grow ------------------
SCENE = 0x12                              # a Scene's ids are 0x12xxxxxx
OBJECT_DESC = struct.Struct("<I7f8f3I")   # ObjectDesc.cs:21-44, 76 bytes


class ObjectDesc:
    """One object a Scene may make (Entity/ObjectDesc.cs): its model or Setup
    (`obj_id`), `origin` and `rotation` (w, x, y, z) of its BaseLoc, `freq`,
    `displace_x`, `displace_y`, `min_scale`, `max_scale`, `max_rotation`, `min_slope`,
    `max_slope`, `align`, `orient` and `weenie` (WeenieObj: one naming a weenie is not
    made as scenery)."""
    __slots__ = ("obj_id", "origin", "rotation", "freq", "displace_x", "displace_y",
                 "min_scale", "max_scale", "max_rotation", "min_slope", "max_slope",
                 "align", "orient", "weenie")


class Scene:
    __slots__ = ("scene_id", "objects", "leftover")


def read_scene(blob):
    r = _Reader(blob, "a scene")
    s = Scene()
    s.scene_id = r.one("<I", "its id")
    s.objects = []
    for _ in range(r.one("<I", "how many objects")):
        v = r.take(OBJECT_DESC.format, "an object")
        o = ObjectDesc()
        o.obj_id = v[0]
        o.origin, o.rotation = v[1:4], v[4:8]
        (o.freq, o.displace_x, o.displace_y, o.min_scale, o.max_scale, o.max_rotation,
         o.min_slope, o.max_slope) = v[8:16]
        o.align, o.orient, o.weenie = v[16:19]
        s.objects.append(o)
    s.leftover = len(blob) - r.at
    return s
