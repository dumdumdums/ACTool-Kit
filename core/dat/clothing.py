"""Clothing tables (0x10): what an item puts on each body - part models and
texture swaps - its colour ranges, and the icon it shows for each palette.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    ClothingTable.cs        uint32 id, then two packed hash tables: base effects
                            keyed by setup model, then sub-palette effects keyed by
                            PaletteTemplate
    UnpackableExtensions    a packed hash table is a uint16 count and a uint16
      .cs:122-135           bucket size, then count entries of uint32 key + item;
      .cs:174-184           a List<T> is a uint32 count, then the items
    ClothingBaseEffect.cs   List<CloObjectEffect>
    CloObjectEffect.cs      uint32 index, uint32 model, List<CloTextureEffect>
    CloTextureEffect.cs     uint32 old texture, uint32 new texture - both
                            SurfaceTexture (0x05) ids, so the images they lead to
                            are already found through the SurfaceTexture tables
    CloSubPalEffect.cs      uint32 ICON, then List<CloSubPalette>
    CloSubPalette.cs        List<CloSubPaletteRange>, then uint32 palette set
    CloSubPaletteRange.cs   uint32 offset, uint32 number of colours

The icon matters because it overrides the weenie's own: when an item has a
ClothingBase, ACE sets PropertyDataId.Icon from this table for the item's
PaletteTemplate (Clothing.cs:40, WorldObject_Networking.cs:953). So a clothing
item can show a different icon for each colour it comes in, and none of those
icons need appear in any weenie.

Everything here is fixed-width apart from the list counts, so a count read from
the wrong place shows at once as a list that runs off the end of the file.
"""
import struct


class ClothingError(Exception):
    pass


KIND = 0x10


class Clothing:
    __slots__ = ("clothing_id", "icons", "textures", "models", "effects", "subpalettes")

    def __init__(self, clothing_id, icons, textures, models=(), effects=None, subpalettes=None):
        self.clothing_id = clothing_id
        self.icons = icons            # {palette template: icon id}
        self.textures = textures      # [(part index, old 0x05, new 0x05)]
        self.models = list(models)    # [(setup, part index, 0x01 model)]
        # {setup: [(part, model, [(old, new)])]}, in the file's order
        self.effects = effects or {}
        # {palette template: [(palette set, [(offset, colours)])]}
        self.subpalettes = subpalettes or {}


def _need(blob, at, n, what):
    if at + n > len(blob):
        raise ClothingError(f"{what} runs off the end at byte {at}")


def _count32(blob, at, what, each):
    _need(blob, at, 4, what)
    n = struct.unpack_from("<I", blob, at)[0]
    if n * each > len(blob):
        raise ClothingError(f"{what} claims {n:,} entries in {len(blob):,} bytes")
    return n, at + 4


def read(blob):
    """One 0x10 file, as a Clothing."""
    _need(blob, 0, 8, "the header")
    own = struct.unpack_from("<I", blob, 0)[0]
    if own >> 24 != KIND:
        raise ClothingError(f"this file says it is 0x{own:08X}, not clothing")
    at = 4

    # Base effects: stepped over for the icons, but the texture swaps and the
    # part models are kept (the models panel names models by them).
    textures, models, effects = [], [], {}
    n_base, _buckets = struct.unpack_from("<HH", blob, at)
    at += 4
    for _ in range(n_base):
        _need(blob, at, 4, "a base effect's setup id")
        setup = struct.unpack_from("<I", blob, at)[0]
        at += 4                                          # setup model id
        n_obj, at = _count32(blob, at, "a list of object effects", 12)
        objs = effects.setdefault(setup, [])
        for _ in range(n_obj):
            _need(blob, at, 8, "an object effect")
            part, model = struct.unpack_from("<II", blob, at)
            at += 8                                      # index, model id
            models.append((setup, part, model))
            n_tex, at = _count32(blob, at, "a list of texture effects", 8)
            _need(blob, at, 8 * n_tex, "the texture effects")
            swaps = []
            for k in range(n_tex):
                old, new = struct.unpack_from("<II", blob, at + 8 * k)
                textures.append((part, old, new))
                swaps.append((old, new))
            objs.append((part, model, swaps))
            at += 8 * n_tex

    # Sub-palette effects: one icon per palette template.
    _need(blob, at, 4, "the sub-palette table")
    n_sub, _buckets = struct.unpack_from("<HH", blob, at)
    at += 4
    icons, subs = {}, {}
    for _ in range(n_sub):
        _need(blob, at, 8, "a sub-palette effect")
        template, icon = struct.unpack_from("<II", blob, at)
        at += 8
        n_pal, at = _count32(blob, at, "a list of sub-palettes", 8)
        groups = []
        for _ in range(n_pal):
            n_rng, at = _count32(blob, at, "a list of palette ranges", 8)
            _need(blob, at, 8 * n_rng + 4, "the palette ranges")
            ranges = [struct.unpack_from("<II", blob, at + 8 * k) for k in range(n_rng)]
            pset = struct.unpack_from("<I", blob, at + 8 * n_rng)[0]
            at += 8 * n_rng + 4                          # ranges, palette set
            groups.append((pset, ranges))
        icons[template] = icon
        subs[template] = groups
    return Clothing(own, icons, textures, models, effects, subs)
