"""The layers an item's icon is built from, and the glow pictures for UiEffects.

An item's icon in the game is not one image. ACE sends the client up to four
things and the client puts them together (ACEmulator/ACE @ 212e05e):

    WorldObject_Networking.cs:79       Icon, PropertyDataId 8, always sent
    WorldObject_Networking.cs:111-112  UiEffects, PropertyInt 18, when set
    WorldObject_Networking.cs:202-203  IconOverlay, PropertyDataId 50
    WorldObject_Networking.cs:205-206  IconUnderlay, PropertyDataId 52

IconOverlaySecondary, PropertyDataId 51, is never sent. ACE only parks an
overlay there while tailoring or plating (Tailoring.cs:271-273,
CorePlating.cs:180, :294).

CONFIRMED IN GAME, on a real server, Nov 18, with seven copies of Pearl of
Lightning Baning (30219: underlay 0x06005B0C, icon 0x06005B67, overlay
0x06005B4A), each changing one thing. The icon has 83 pixels of pure white
(exactly 255,255,255, opaque) and no near-white; the underlay has 36 near-white
pixels and no pure white.

 1. The icon's pure-white pixels are where the effect goes: with UiEffects set
    they take the colour of that effect's UIEffectIcons picture at the same
    pixel (Fire red, Frost light blue, Acid dark green, Poisoned light green,
    Magical blue).
 2. With no UiEffects those pixels are not drawn.
 3. The glow picture is never drawn as a layer or a background: with the
    underlay removed the game showed the inventory slot's own background and a
    blue outline.
 4. With several UiEffects flags the lowest set flag is used (Magical over
    Fire gave blue; tested once, with that one pair).
 5. Near-white pixels never change.
 6. The overlay follows the same rule as the icon (the white icon moved into
    the overlay: red with Fire, nothing with no effect). The underlay does not:
    its pure-white pixels are drawn white as they are (the same icon as the
    underlay with Fire: white).

The rule is core.iconstack.stack; this module only says which layers there are.
LAYERS lists the effect first because it is a property of the item and a row in
the composer, but it is not a drawn layer: iconstack.DRAWN is what is drawn,
bottom to top, underlay - icon - overlay - secondary.

NOT TESTED IN GAME, the choices made here:
  - the secondary overlay is drawn as it is, like the underlay (ACE never sends it);
  - a set flag whose UIEffectIcons entry or picture the dat lacks (Nether has
    none) is skipped for the next lowest set flag that has a picture, and with
    none the white pixels are left out as with no effect;
  - a glow picture of another size than the layer is sampled at the same pixel
    where it has one, else the pixel is left out;
  - whether the client compares exactly 255,255,255 or some threshold is known
    only from this one icon and its underlay's near-whites.

The glow pictures. UiEffects is a set of flags, but the client's picture for
each comes from the UIEffectIcons DidMapper, and that table is NOT keyed by the
flag's value: its key is the flag's bit position plus one. On a real dat
the twelve names line up exactly - key 1 MAGICAL (flag 1), key 3 BOOST_HEALTH
(flag 4), key 12 PIERCING (flag 2048). Key 0 is UNDEF, and key 0x21 is
"Default", which no flag reaches. Nether (4096) has no entry, so it has no
glow picture to show.
"""
from core.dat import didmapper

EFFECTS_MAPPER = "UIEffectIcons"
BACKGROUNDS_MAPPER = "UIIconBackgrounds"

INT = "weenie_properties_int"
DID = "weenie_properties_d_i_d"


class Layer:
    __slots__ = ("key", "title", "table", "type")

    def __init__(self, key, title, table, type_):
        self.key, self.title, self.table, self.type = key, title, table, type_

    def __repr__(self):
        return f"<Layer {self.key}>"


# the effect first, then bottom to top (the effect is not drawn: core.iconstack)
LAYERS = (
    Layer("effect", "Effect glow", INT, 18),
    Layer("underlay", "Underlay", DID, 52),
    Layer("icon", "Icon", DID, 8),
    Layer("overlay", "Overlay", DID, 50),
    Layer("secondary", "Secondary overlay", DID, 51),
)
BY_KEY = {layer.key: layer for layer in LAYERS}


def effect_flag(key):
    """A UIEffectIcons key -> the UiEffects flag it pictures, or None."""
    if 1 <= key <= 32:
        return 1 << (key - 1)
    return None


def effects(dat):
    """[(flag, name, image id)] from a dat's UIEffectIcons table, by flag.

    Empty when the dat has no such table, or it will not read - a missing glow
    list is not a reason to refuse the rest of the composer.
    """
    try:
        index, _ = didmapper.read(dat.read(didmapper.INDEX) or b"")
        names = didmapper.mapper_names(index)
        # No such table reads as an empty file, which will not read as a mapper.
        mid = next((m for m, n in names.items() if n == EFFECTS_MAPPER), None)
        table, _ = didmapper.read(dat.read(mid) or b"")
    except Exception:                 # a short or odd file is a missing list
        return []
    out = []
    for key, image in table.client_ids.items():
        flag = effect_flag(key)
        if flag is not None:
            out.append((flag, table.client_names.get(key, f"0x{key:X}"), image))
    return sorted(out)


def _mapper(dat, name):
    """The dat's DidMapper of that name, or None (no table, or one that will not read)."""
    try:
        index, _ = didmapper.read(dat.read(didmapper.INDEX) or b"")
        mid = next((m for m, n in didmapper.mapper_names(index).items() if n == name), None)
        table, _ = didmapper.read(dat.read(mid) or b"")
        return table
    except Exception:
        return None


def backgrounds(dat):
    """{key: (name, image id)} from the dat's UIIconBackgrounds table: the picture the
    client draws behind an item that has no underlay, by the item's type.

    CONFIRMED IN GAME, on a real server, Dec 1 (a tester's notes 15 and 16): a
    copy of the stock Blackfire Shivering Atlan Two Handed Sword (46106, a
    MeleeWeapon) with its IconUnderlay 0x060011CB taken off still showed that same
    reddish square in the pack. 0x060011CB is this table's MeleeWeapon entry. On a real dat the table is keyed as UIEffectIcons is, by the ItemType flag's bit position
    plus one (1 MeleeWeapon, 2 Armor, 12 Gem, 33 Default).

    NOT TESTED IN GAME: any item type other than MeleeWeapon; an ItemType with
    several flags set (`background_for` takes the lowest); ItemType 0, which draws
    none here. Empty when the dat has no such table."""
    table = _mapper(dat, BACKGROUNDS_MAPPER)
    if table is None:
        return {}
    return {k: (table.client_names.get(k, f"0x{k:X}"), image)
            for k, image in table.client_ids.items() if image}


def background_for(item_type, table):
    """(type name, image id) the client draws behind an item of this ItemType with
    no underlay, from `backgrounds(dat)`; None for no type, or no entry."""
    item_type = int(item_type or 0) & 0xFFFFFFFF
    if not item_type:
        return None
    key = (item_type & -item_type).bit_length()       # the lowest set flag's bit, plus one
    return table.get(key)


def rows(chosen):
    """[(table, type, value)] for each layer chosen, bottom to top.

    `chosen` is {layer key: value}; a layer left out, or set to 0 or None, is
    not a row.
    """
    return [(layer.table, layer.type, chosen[layer.key]) for layer in LAYERS
            if chosen.get(layer.key)]


def effect_words(value, effects):
    """What a UiEffects value says, for the composer's box: (the flags set, as
    "Magical + Fire", the bits no flag names as "other bits 0x...", or "", and the
    name of the flag that is drawn or None).

    `effects` is `effects(dat)`. Names are ACE's UiEffects names throughout, so
    one value never mixes two spellings. The drawn flag is the lowest set flag the dat has a
    picture entry for, as `core.iconstack.glow_for` takes it, so a value with no such flag draws nothing.
    """
    from core.enums._generated import ENUMS
    value = int(value or 0)
    ace = {v: k for k, v in ENUMS["UiEffects"].items() if v}
    have = {flag for flag, _name, _image in effects}
    names, known = [], 0
    for flag in sorted(ace):
        if value & flag:
            names.append(ace[flag])
            known |= flag
    other = value & ~known
    drawn = next((ace.get(f, f"0x{f:X}") for f in sorted(have) if value & f), None)
    return (" + ".join(names),
            f"other bits 0x{other:X}" if other else "", drawn)
