"""Character creation (0x0E000002): heritages, sexes, templates, and the faces,
hair and gear a new character can choose - with the image each choice shows.

Read in full rather than skimmed for icons, because other tools will want the
structure itself: which hair styles a sex offers, which strips go with which
heritage, what starter gear points at.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e. Every step:

    CharGen.cs:16-27        uint32 id; 4 bytes skipped; starter areas (smart
                            array of StarterArea); 1 byte skipped; heritages
                            (smart array keyed by uint32)
    StarterArea.cs          string name; smart array of Position
    Position.cs             uint32 cell; Frame
    Frame.cs                3 floats origin; 4 floats rotation (w x y z)
    HeritageGroupCG.cs:20-35  string name; uint32 ICON, setup, environment
                            setup, attribute credits, skill credits; smart
                            arrays: int primary start areas, int secondary
                            start areas, SkillCG, TemplateCG; ONE BYTE
                            SKIPPED; then sexes, a smart array keyed by int32
    SkillCG.cs              uint32 skill; int32 normal cost; int32 primary cost
    TemplateCG.cs:20-35     string name; uint32 ICON, title; 6 x uint32
                            attributes; smart arrays of uint normal and primary
                            skills
    SexCG.cs:150-176        string name; uint32 scale, setup, sound table, ICON,
                            base palette, skin palette set, physics, motion,
                            combat; ObjDesc; smart arrays: uint hair colours,
                            HairStyleCG, uint eye colours, EyeStripCG, nose
                            FaceStripCG, mouth FaceStripCG, then four GearCG
                            lists (head, shirt, pants, feet) and uint clothing
                            colours
    HairStyleCG.cs          uint32 ICON; byte bald (1 = bald); uint32 alternate
                            setup; ObjDesc
    EyeStripCG.cs           uint32 ICON; uint32 ICON when bald; ObjDesc; ObjDesc
                            when bald
    FaceStripCG.cs          uint32 ICON; ObjDesc
    GearCG.cs               string name; uint32 clothing table; uint32 weenie
    ObjDesc.cs              align to 4; byte (always 11); bytes: number of
                            palettes, texture changes, part changes; a packed
                            palette id if there are any palettes; that many of
                            each; align to 4
    SubPalette.cs           packed id; byte offset; byte colours
    TextureMapChange.cs     byte part; packed old and new 0x05 ids
    AnimationPartChange.cs  byte part; packed 0x01 id

The helpers, from UnpackableExtensions.cs and BinaryReaderExtensions.cs:

    smart array             a compressed count, then the items (or a 4-byte
                            key and an item each) - lines 11-100
    fixed list              exactly the count already read - lines 186-194
    compressed uint         1 byte below 0x80; 2 bytes if the top bits are 10;
                            4 bytes (byte, byte, uint16) if 11 - lines 28-40
    packed data id          uint16; if its top bit is set, a second uint16 and
                            the id is (first & 0x3FFF) << 16 | second; either
                            way plus the known type's base - lines 45-58
    align                   to the next multiple of 4 from the start of the
                            file, which is what ACE's stream starts at
                            (DatDatabase.cs:76) - lines 12-19
    string                  .NET's own BinaryReader.ReadString - a 7-bit
                            encoded length, then that many bytes of UTF-8,
                            the reader being opened with no encoding
                            (DatDatabase.cs:77)

The names are the check on real data: one byte lost anywhere turns every name
after it - Aluvian, Gharu'ndim, Sho and the rest - into noise.
"""
import struct

FILE_ID = 0x0E000002


class CharGenError(Exception):
    pass


class ObjDesc:
    __slots__ = ("palette", "subpalettes", "textures", "parts")

    def __init__(self, palette, subpalettes, textures, parts):
        self.palette = palette            # 0x04 id or None
        self.subpalettes = subpalettes    # [(0x04 id, offset, colours)]
        self.textures = textures          # [(part, old 0x05, new 0x05)]
        self.parts = parts                # [(part, 0x01 id)]


class _Record:
    """A plain record: fields given as keywords, read back as attributes."""

    def __init__(self, **fields):
        self.__dict__.update(fields)

    def __repr__(self):
        name = getattr(self, "name", "")
        return f"<{type(self).__name__} {name!r}>"


class StarterArea(_Record):
    pass


class Heritage(_Record):
    pass


class Template(_Record):
    pass


class Sex(_Record):
    pass


class HairStyle(_Record):
    pass


class EyeStrip(_Record):
    pass


class FaceStrip(_Record):
    pass


class Gear(_Record):
    pass


class CharGen(_Record):
    pass


class _Reader:
    def __init__(self, blob):
        self.b = blob
        self.at = 0

    def need(self, n, what):
        if self.at + n > len(self.b):
            raise CharGenError(f"{what} runs off the end at byte {self.at}")

    def u8(self, what="a byte"):
        self.need(1, what)
        v = self.b[self.at]
        self.at += 1
        return v

    def u16(self, what="a uint16"):
        self.need(2, what)
        v = struct.unpack_from("<H", self.b, self.at)[0]
        self.at += 2
        return v

    def u32(self, what="a uint32"):
        self.need(4, what)
        v = struct.unpack_from("<I", self.b, self.at)[0]
        self.at += 4
        return v

    def i32(self, what="an int32"):
        self.need(4, what)
        v = struct.unpack_from("<i", self.b, self.at)[0]
        self.at += 4
        return v

    def skip(self, n, what):
        self.need(n, what)
        self.at += n

    def align(self):
        self.at += (-self.at) % 4

    def compressed(self, what):
        b0 = self.u8(what)
        if not b0 & 0x80:
            return b0
        b1 = self.u8(what)
        if not b0 & 0x40:
            return ((b0 & 0x7F) << 8) | b1
        s = self.u16(what)
        return ((((b0 & 0x3F) << 8) | b1) << 16) | s

    def count(self, what, smallest):
        """A smart array's count, refused if it cannot fit what is left."""
        n = self.compressed(what)
        if n * smallest > len(self.b) - self.at:
            raise CharGenError(f"{what} claims {n:,} entries with "
                               f"{len(self.b) - self.at:,} bytes left")
        return n

    def data_id(self, base, what):
        v = self.u16(what)
        if v & 0x8000:
            lower = self.u16(what)
            return base + (((v & 0x3FFF) << 16) | lower)
        return base + v

    def string(self, what):
        n, shift = 0, 0
        while True:
            byte = self.u8(what)
            n |= (byte & 0x7F) << shift
            if not byte & 0x80:
                break
            shift += 7
            if shift > 28:
                raise CharGenError(f"{what}'s length will not end")
        self.need(n, what)
        raw = self.b[self.at:self.at + n]
        self.at += n
        return raw.decode("utf-8", errors="replace")

    def uints(self, what):
        return [self.u32(what) for _ in range(self.count(what, 4))]

    def ints(self, what):
        return [self.i32(what) for _ in range(self.count(what, 4))]


def _objdesc(r):
    r.align()
    r.u8("an ObjDesc's leading byte")
    n_pal = r.u8("an ObjDesc's palette count")
    n_tex = r.u8("an ObjDesc's texture count")
    n_part = r.u8("an ObjDesc's part count")
    palette = r.data_id(0x04000000, "an ObjDesc's palette") if n_pal else None
    subs = []
    for _ in range(n_pal):
        sub = r.data_id(0x04000000, "a sub-palette")
        offset = r.u8("a sub-palette's offset") * 8
        colours = r.u8("a sub-palette's colours") or 256
        subs.append((sub, offset, colours * 8))
    texs = []
    for _ in range(n_tex):
        part = r.u8("a texture change's part")
        texs.append((part, r.data_id(0x05000000, "a texture change"),
                     r.data_id(0x05000000, "a texture change")))
    parts = []
    for _ in range(n_part):
        part = r.u8("a part change's part")
        parts.append((part, r.data_id(0x01000000, "a part change")))
    r.align()
    return ObjDesc(palette, subs, texs, parts)


def _gear(r, where):
    return [Gear(name=r.string(f"{where} gear name"),
                 clothing=r.u32(f"{where} gear clothing"),
                 weenie=r.u32(f"{where} gear weenie"))
            for _ in range(r.count(f"{where} gear", 9))]


def _sex(r, key):
    where = f"sex {key}"
    s = Sex(sex_id=key, name=r.string(f"{where} name"))
    (s.scale, s.setup, s.sound_table, s.icon, s.base_palette, s.skin_palette_set,
     s.physics, s.motion, s.combat) = (r.u32(where) for _ in range(9))
    s.base_objdesc = _objdesc(r)
    s.hair_colours = r.uints(f"{where} hair colours")
    s.hair_styles = []
    for _ in range(r.count(f"{where} hair styles", 9)):
        icon = r.u32("a hair style's icon")
        bald = r.u8("a hair style's bald flag") == 1
        alt = r.u32("a hair style's alternate setup")
        s.hair_styles.append(HairStyle(icon=icon, bald=bald, alternate_setup=alt,
                                       objdesc=_objdesc(r)))
    s.eye_colours = r.uints(f"{where} eye colours")
    s.eye_strips = []
    for _ in range(r.count(f"{where} eye strips", 8)):
        icon, bald = r.u32("an eye strip"), r.u32("an eye strip")
        s.eye_strips.append(EyeStrip(icon=icon, icon_bald=bald,
                                     objdesc=_objdesc(r),
                                     objdesc_bald=_objdesc(r)))
    s.nose_strips, s.mouth_strips = [], []
    for out, label in ((s.nose_strips, "nose"), (s.mouth_strips, "mouth")):
        for _ in range(r.count(f"{where} {label} strips", 4)):
            icon = r.u32(f"a {label} strip")
            out.append(FaceStrip(icon=icon, objdesc=_objdesc(r)))
    s.headgear = _gear(r, f"{where} head")
    s.shirts = _gear(r, f"{where} shirt")
    s.pants = _gear(r, f"{where} pants")
    s.footwear = _gear(r, f"{where} foot")
    s.clothing_colours = r.uints(f"{where} clothing colours")
    return s


def _heritage(r, key):
    where = f"heritage {key}"
    h = Heritage(heritage_id=key, name=r.string(f"{where} name"))
    (h.icon, h.setup, h.environment_setup, h.attribute_credits,
     h.skill_credits) = (r.u32(where) for _ in range(5))
    h.primary_start_areas = r.ints(f"{where} primary start areas")
    h.secondary_start_areas = r.ints(f"{where} secondary start areas")
    h.skills = [(r.u32(), r.i32(), r.i32())
                for _ in range(r.count(f"{where} skills", 12))]
    h.templates = []
    for _ in range(r.count(f"{where} templates", 35)):
        t = Template(name=r.string(f"{where} template name"))
        t.icon, t.title = r.u32(), r.u32()
        (t.strength, t.endurance, t.coordination, t.quickness, t.focus,
         t.self_) = (r.u32() for _ in range(6))
        t.normal_skills = r.uints(f"{where} template normal skills")
        t.primary_skills = r.uints(f"{where} template primary skills")
        h.templates.append(t)
    # One byte ACE skips without explaining (HeritageGroupCG.cs, the line
    # before Genders). Missed on the first pass, which looked only at lines
    # that read or unpack: a real dat then put every sex one byte early,
    # and the first sex key came out as 0x10000100.
    r.skip(1, f"{where}'s byte before the sexes")
    h.sexes = {}
    for _ in range(r.count(f"{where} sexes", 44)):
        key2 = r.i32(f"{where} sex key")
        h.sexes[key2] = _sex(r, key2)
    return h


def read(blob):
    """The whole 0x0E000002 file, as a CharGen."""
    r = _Reader(blob)
    own = r.u32("the id")
    if own != FILE_ID:
        raise CharGenError(f"this file says it is 0x{own:08X}, "
                           f"not character creation")
    r.skip(4, "the four bytes after the id")
    areas = []
    for _ in range(r.count("the starter areas", 2)):
        name = r.string("a starter area's name")
        n = r.count("a starter area's locations", 32)
        r.skip(32 * n, "a starter area's locations")    # cell + 7 floats each
        areas.append(StarterArea(name=name, locations=n))
    r.skip(1, "the byte before the heritages")
    heritages = {}
    for _ in range(r.count("the heritages", 26)):
        key = r.u32("a heritage key")
        heritages[key] = _heritage(r, key)
    return CharGen(starter_areas=areas, heritages=heritages, end=r.at)


def icons(cg):
    """Every image character creation shows: (image id, category, label)."""
    for h in cg.heritages.values():
        yield h.icon, "heritage", h.name
        for t in h.templates:
            yield t.icon, "template", f"{h.name} - {t.name}"
        for s in h.sexes.values():
            who = f"{h.name} {s.name}"
            yield s.icon, "sex", who
            for i, hs in enumerate(s.hair_styles):
                yield hs.icon, "hair style", f"{who} hair {i + 1}"
            for i, es in enumerate(s.eye_strips):
                yield es.icon, "eye strip", f"{who} eyes {i + 1}"
                yield es.icon_bald, "eye strip", f"{who} eyes {i + 1} (bald)"
            for i, fs in enumerate(s.nose_strips):
                yield fs.icon, "nose strip", f"{who} nose {i + 1}"
            for i, fs in enumerate(s.mouth_strips):
                yield fs.icon, "mouth strip", f"{who} mouth {i + 1}"


def textures(cg):
    """Every texture a choice swaps in: (0x05 SurfaceTexture id, category, label).

    The face and hair choices are mostly not icons. Each carries an ObjDesc
    whose texture changes put new SurfaceTextures (0x05) on the head - which is
    what a player actually sees when choosing - while its icon field is often
    0 or one image shared by many. On a real dat that left every eye,
    nose and mouth strip with no image at all, and 22 Aluvian hair styles
    sharing one. The new texture of each change is what the choice shows; the
    old one is the default it replaces, so it is reported with the sex.
    """
    for h in cg.heritages.values():
        for s in h.sexes.values():
            who = f"{h.name} {s.name}"
            for _part, old, new in s.base_objdesc.textures:
                yield old, "sex", who
                yield new, "sex", who
            groups = [("hair style", "hair", [hs.objdesc for hs in s.hair_styles]),
                      ("eye strip", "eyes", [e.objdesc for e in s.eye_strips]),
                      ("eye strip", "eyes (bald)",
                       [e.objdesc_bald for e in s.eye_strips]),
                      ("nose strip", "nose", [f.objdesc for f in s.nose_strips]),
                      ("mouth strip", "mouth", [f.objdesc for f in s.mouth_strips])]
            for category, word, descs in groups:
                for i, desc in enumerate(descs):
                    for _part, old, new in desc.textures:
                        yield new, category, f"{who} {word} {i + 1}"
                        yield old, "sex", who


def counts(cg):
    """How many of each choice there are, per heritage and sex - for a report."""
    out = {}
    for h in cg.heritages.values():
        for s in h.sexes.values():
            out[f"{h.name} {s.name}"] = {
                "templates": len(h.templates), "hair styles": len(s.hair_styles),
                "eye strips": len(s.eye_strips), "nose strips": len(s.nose_strips),
                "mouth strips": len(s.mouth_strips)}
    return out
