"""A player body dressed in an item: the description ACE builds and sends, and
the colours the client makes of it. No Qt; the Appearance editor draws the result.

**What ACE sends** (ACEmulator/ACE @ 212e05e), for a creature with a body:

    WorldObject_Networking.cs:978-1036  AddBaseModelData, first: the head model
        as part 16, the face's texture swaps, and three SubPalettes over the
        base palette (PaletteBaseDID) - skin at colours 0-191, hair 192-255,
        eyes 256-319 (offsets and lengths 0x00/0x18, 0x18/0x08, 0x20/0x08, in
        units of 8 colours)
    Creature.cs:200-261                 where a new face's values come from:
        the head is the hair style's (GetHeadObject); skin is the sex's skin
        palette set at SkinHue, hair a hair colour's palette set at HairHue,
        eyes an eye colour's palette, as is
    Creature_Networking.cs:146-226      each item worn: its ClothingBase's
        effect for the body's Setup - else, for an alternate body, its base
        heritage's Setup (:55-108) - gives part models and texture swaps;
        then the item's PaletteTemplate picks a sub-palette effect (the first
        when the item has none, or one the table lacks), and each of its
        ranges takes one palette from its palette set, picked by the item's
        Shade (:188-219)
    PaletteSet.cs:30-48                 the palette picked from a set for a
        shade: index (int)((count - 0.000001) * shade), clamped; a shade
        outside 0-1, or an empty set, picks none
    WorldObject_Networking.cs:223-240   on the wire, each SubPalette is a
        palette id and two single bytes, offset and length in units of 8
        colours, so a range is floored to a multiple of 8 and an object has at
        most 255 SubPalettes in all

**What the client makes of it** is a reading, not ACE's (ACE never draws): a
paletted picture that names the body's base palette as its own is drawn through
that palette with every SubPalette the body carries copied over it, at the same
indices it covers, in the order sent; a picture naming any other palette keeps
its own, whole. The masks show why: the tusker (0x10000258), mosswart
(0x10000254) and pumpkin masks bring no ranges and their pictures name palettes
of their own (0x0400102F, 0x040001BE, ...); drawn through the body's base they
were noise, and with the body's ranges laid over their own palettes they took
skin, hair and eye colours wherever they point at colours 0-319 (14.9% of the
tusker's pixels). On a real dat, of the paletted pictures items with ranges
put on the human male, 3,663 name the body's base palette and 343 another; of
items with no ranges, 217 and 412. The reference Gear Knight Creator, whose
colours are right in game, draws the body's own pictures the same way. The
palette sets agree that a range takes its palette's colours at its own indices:
of 1,045 clothing ranges whose set has more than one palette, the palettes differ
inside the range alone in 465 and at its start (0 to its length) alone in 1.

A picture swapped onto a surface (a ClothingBase's texture swap) is coloured as
the picture it replaces is, not by the palette it names: `core.dat.meshes.Resolver.look` decides by the surface's own
picture.
"""
import struct

SKIN, HAIR, EYES = (0, 192), (192, 64), (256, 64)     # colours, from units 0x00/0x18 ...
MAX_SUBPALETTES = 255                                  # one byte on the wire

# Creature_Networking.cs:55-108: alternate bodies look up their base
# heritage's Setup (SetupConst.cs gives the ids)
FALLBACK = {
    0x02001972: 0x0200196F, 0x02001A5F: 0x0200196F, 0x02001A6F: 0x0200196F,
    0x02001A5E: 0x02001970, 0x2001A6EE: 0x02001970,
    0x02001971: 0x0200196E, 0x02001A5D: 0x0200196E, 0x02001A70: 0x0200196E,
    0x02001A5C: 0x0200196D, 0x02001A71: 0x0200196D,
    0x02001A0F: 0x02001A0E, 0x02001A9C: 0x02001A0E, 0x02001A9E: 0x02001A0E,
    0x02001A9D: 0x02001A0E, 0x02001A96: 0x02001A0E,
    0x02001A0D: 0x02001A0C, 0x02001AA0: 0x02001A0C, 0x02001A9F: 0x02001A0C,
    0x02001AA1: 0x02001A0C, 0x02001AA2: 0x02001A0C,
    0x02001AA3: 0x02000001, 0x02001AA4: 0x0200004E,
}


def shade_index(count, shade):
    """PaletteSet.GetPaletteID's position for a shade, or None."""
    if count <= 0 or shade < 0 or shade > 1:
        return None
    return max(0, min(count - 1, int((count - 0.000001) * shade)))


def shade_for(index, count):
    """A shade that picks `index` of `count` back again: the middle of its step."""
    return round((index + 0.5) / count, 4) if count else 0.0


def snap(offset, count):
    """A range as ACE sends it: offset and length each floored to 8 colours."""
    return offset // 8 * 8, count // 8 * 8


def members(palette_set, pid):
    """The palettes to pick from: a set's (0x0F) members, or a palette (0x04)
    as itself. `palette_set(id)` gives a set's members, or None."""
    if pid >> 24 == 0x04:
        return [pid]
    return list(palette_set(pid) or [])


class Body:
    """A player body from character creation."""
    __slots__ = ("name", "setup", "sex")

    def __init__(self, name, setup, sex):
        self.name, self.setup, self.sex = name, setup, sex


def bodies(cg):
    """[Body] for every heritage and sex character creation offers."""
    return [Body(f"{h.name} {s.name}", s.setup, s)
            for h in cg.heritages.values() for s in h.sexes.values()]


class Dressed:
    """What one body wearing what it wears looks like: part models, texture
    swaps, and the palette - the base and the SubPalettes over it, in order."""
    __slots__ = ("setup", "parts", "textures", "base", "layers", "tags")

    def __init__(self, setup, base=0):
        self.setup = setup
        self.parts = {}               # part index -> 0x01 model
        self.textures = {}            # (part index, old 0x05) -> new 0x05
        self.base = base              # the base palette (0x04)
        self.layers = []              # [(0x04 palette, first colour, colours)]
        self.tags = []                # what put each layer there: ("skin",), ("piece", group, piece) ...


def dress_body(body, palette_set, hair_style=0, skin_shade=0.5, hair_colour=0,
               hair_shade=0.5, eye_colour=0, eyes=0, nose=0, mouth=0):
    """A body as character creation makes it, before anything is worn: the
    hair style's head, then the face - eyes, nose and mouth, each a texture
    swap on the head (part 16) from its strip - as ACE sends a character's
    (WorldObject_Networking.cs:1021-1035: DefaultEyesTexture to EyesTexture,
    and the nose's and mouth's the same). A bald hair style takes the eye
    strip's bald swap (Player_Character.cs:453-455). Without the face, the
    head kept its default eye texture (0x0500024C on the human male), which
    a hood that replaces the head (0x01004D4D) shows as the whole face."""
    sex = body.sex
    d = Dressed(body.setup, sex.base_palette)
    bald = False
    if sex.hair_styles:
        chosen = sex.hair_styles[min(hair_style, len(sex.hair_styles) - 1)]
        bald = bool(getattr(chosen, "bald", False))
        style = chosen.objdesc
        for part, gfx in style.parts:
            d.parts[part] = gfx
        for part, old, new in style.textures:
            d.textures[(part, old)] = new
    for strips, k, alt in ((getattr(sex, "eye_strips", None) or [], eyes, bald),
                           (getattr(sex, "nose_strips", None) or [], nose, False),
                           (getattr(sex, "mouth_strips", None) or [], mouth, False)):
        if not strips:
            continue
        strip = strips[min(k, len(strips) - 1)]
        od = strip.objdesc_bald if alt else strip.objdesc
        for part, old, new in od.textures:
            d.textures[(part, old)] = new
    for window, pid, shade in ((SKIN, sex.skin_palette_set, skin_shade),
                               (HAIR, sex.hair_colours[hair_colour] if sex.hair_colours else 0, hair_shade)):
        got = members(palette_set, pid) if pid else []
        k = shade_index(len(got), shade)
        if k is not None:
            d.layers.append((got[k], window[0], window[1]))
            d.tags.append(("skin",) if window == SKIN else ("hair",))
    if sex.eye_colours:
        d.layers.append((sex.eye_colours[min(eye_colour, len(sex.eye_colours) - 1)], EYES[0], EYES[1]))
        d.tags.append(("eyes",))
    return d


def effect_for(cloth, setup):
    """The ClothingBase's effect for a body's Setup, else its base heritage's,
    or None: [(part, model, [(old, new)])]."""
    for sid in (setup, FALLBACK.get(setup)):
        if sid is not None and sid in cloth.effects:
            return cloth.effects[sid]
    return None


def option_for(cloth, template):
    """The sub-palette effect ACE uses for a PaletteTemplate: that one, else
    the first; with no PaletteTemplate (None), option 0 if the ClothingBase
    has one, else the first (`palOption = 0` unless set:
    WorldObject_Networking.cs:945-953, Creature_Networking.cs:194-203). None
    when the ClothingBase has none."""
    if not cloth.subpalettes:
        return None
    key = 0 if template is None else template
    return key if key in cloth.subpalettes else next(iter(cloth.subpalettes))


def pieces_of(cloth, option, g, pieces=None):
    """A range group's pieces, [(first colour, colours, palette set or None)]:
    the ones it has been split into, else its own ranges as ACE sends them,
    each taking the group's set (None)."""
    if pieces and pieces.get(g):
        return [tuple(p) for p in pieces[g]]
    return [snap(o, n) + (None,) for o, n in cloth.subpalettes[option][g][1] if snap(o, n)[1]]


def split(piece_list, i, at):
    """Cut piece i at colour `at` (floored to a step of 8): two pieces, each
    keeping the set the piece had. Unchanged if `at` falls outside it."""
    o, n, ps = piece_list[i]
    at = at // 8 * 8
    if not o < at < o + n:
        return list(piece_list)
    return piece_list[:i] + [(o, at - o, ps), (at, o + n - at, ps)] + piece_list[i + 1:]


def join(piece_list, i):
    """Piece i and the next as one, with piece i's set, when they touch."""
    if i + 1 >= len(piece_list):
        return list(piece_list)
    (o, n, ps), (o2, n2, _p2) = piece_list[i], piece_list[i + 1]
    if o + n != o2:
        return list(piece_list)
    return piece_list[:i] + [(o, n + n2, ps)] + piece_list[i + 2:]


SHADE_TIP = "The item's Shade: picks each range group's palette from its set"
SHADE_ONE = "Shade changes nothing here: this look's palette sets hold one palette each"
SHADE_NONE = "Shade changes nothing here: this look has no colour ranges"


def sets_move(palette_set, sets):
    """Whether a Shade changes anything on ranges taking these palette sets: some set holds
    more than one palette. A set of one palette gives that palette at any Shade
    (PaletteSet.cs:28-48). The one rule the Appearance editor's and the NPC Builder's Shade
    controls share."""
    return any(len(members(palette_set, ps)) > 1 for ps in sets)


def option_moves(palette_set, cloth, template):
    """(whether a Shade changes anything, whether the look has any colour range at all) for a
    ClothingBase worn at a PaletteTemplate (None: its own): the groups of the option ACE
    uses (`option_for`)."""
    option = option_for(cloth, template)
    groups = cloth.subpalettes.get(option, []) if option is not None else []
    return sets_move(palette_set, [ps for ps, _r in groups]), bool(groups)


def shade_tip(moves, ranged):
    """The tip of a Shade control: the live one, or why it is greyed."""
    return SHADE_TIP if moves else SHADE_ONE if ranged else SHADE_NONE


def at_shade(palette_set, pset, shade):
    """The palette a set gives at a shade, as ACE picks it, or 0."""
    got = members(palette_set, pset)
    k = shade_index(len(got), shade)
    return got[k] if k is not None else 0


def wear(dressed, cloth, template, shade, palette_set, pieces=None, extra=()):
    """Put a ClothingBase on a Dressed body: its look for the body, then its
    colours. A group is one CloSubPalette, its ranges sharing one palette set,
    which gives the palette at the item's one Shade (Creature_Networking.cs:
    206-211) - so a range takes a set, never a palette alone. `pieces` -
    {group: [(first colour, colours, set or None)]} - splits a group's ranges,
    each piece a SubPalette of its own taking its own set or the group's.
    `extra` - [(set, [(first colour, colours)])] - are groups the item does
    not have, added after its own (what the CustomClothingBase mod can add).
    Returns whether the ClothingBase has a look for this body."""
    effect = effect_for(cloth, dressed.setup)
    if effect is None:
        return False
    for part, model, swaps in effect:
        dressed.parts[part] = model
        for old, new in swaps:
            dressed.textures[(part, old)] = new
    option = option_for(cloth, template)
    groups = []
    if option is not None:
        groups = [(("piece", g), pset, pieces_of(cloth, option, g, pieces))
                  for g, (pset, _r) in enumerate(cloth.subpalettes[option])]
    groups += [(("added", k), pset, [(o, n, None) for o, n in ranges])
               for k, (pset, ranges) in enumerate(extra)]
    for tag, pset, piece_list in groups:
        for i, (offset, count, own) in enumerate(piece_list):
            o, n = snap(offset, count)
            if n:
                dressed.layers.append((at_shade(palette_set, own or pset, shade), o, n))
                dressed.tags.append(tag + (i,))
    return True


JUMP = 300                            # a colour jump this big starts a new ramp


def ramps(first, count, rgb, step=8):
    """A run of a palette's colours cut where one ramp ends and the next
    begins: [(first colour, colours)], each in steps of 8. A palette is built of
    ramps - a grey running to white, then a black running to brown - and its
    ranges start on a step of 8, so a cut falls on one: where the colour jumps
    from the last of one step to the first of the next by at least JUMP of 765
    (red, green and blue together). On a real dat, Setup 0x02000038's
    palette 0x040009B1 jumps 617-764 where its ramps restart (512, 1248, 1504,
    1760, 1984) and at most 136 anywhere else: stray colours inside a ramp."""
    def d(a, b):
        return sum(abs(x - y) for x, y in zip(a, b))
    end = min(first + count, len(rgb))
    cuts = [b for b in range((first // step + 1) * step, end, step)
            if d(rgb[b - 1], rgb[b]) >= JUMP]
    edges = [first] + cuts + [first + count]
    return [(a, b - a) for a, b in zip(edges, edges[1:])]


def colour_sources(used, sources):
    """Where the colours a picture uses get their colour, as the body wears
    it: [(tag, first colour, colours, colours used)], in steps of 8 and in
    order, a run kept while its tag holds. `sources` is [(tag, first,
    colours)] in the order sent - a later one over an earlier at the same
    colours, as compose() lays them; a tag of None is the picture's own
    palette, which nothing worn covers."""
    owner = {}
    for tag, o, n in sources:
        for i in range(o, o + n):
            owner[i] = tag
    out = []
    for i in sorted(used):
        block, tag = i // 8 * 8, owner.get(i)
        if out and out[-1][0] == tag and out[-1][1] + out[-1][2] >= block:
            t, o, n, c = out[-1]
            out[-1] = (t, o, max(o + n, block + 8) - o, c + 1)
        else:
            out.append((tag, block, 8, 1))
    return out


def evenly(items, k):
    """At most k of `items`, evenly picked, the first and last among them."""
    items = list(items)
    if len(items) <= k:
        return items
    return [items[i * (len(items) - 1) // (k - 1)] for i in range(k)]


def compose(base, layers, palette_of):
    """A picture's palette as the client draws it on a body: `base` (its own
    colours), each layer's palette copied over it at the same indices it
    covers."""
    out = list(base)
    for pid, offset, count in layers:
        src = palette_of(pid) if pid else None
        if not src:
            continue
        end = min(offset + count, len(out), len(src))
        out[offset:end] = src[offset:end]
    return out


def read_palette_set(blob):
    """A palette set's (0x0F) members, ACE's PaletteSet.Unpack: its id, then a
    list - a uint32 count and that many palette ids."""
    if blob is None or len(blob) < 8:
        return None
    n = struct.unpack_from("<I", blob, 4)[0]
    if 8 + 4 * n > len(blob):
        return None
    return list(struct.unpack_from(f"<{n}I", blob, 8))

