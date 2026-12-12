"""Anekshay NPCs: built as base ACE's own Anekshay are, not from character creation.

In a test in game, a stock Anekshay with an Aluvian male's HeritageGroup, Gender and face
DIDs 9-18 pinned looked the same as the stock one beside it - same head, body, colours
and markings. So an Anekshay has no face to choose.

**How base ACE builds them** (the shipped library, Nov 18): 52 weenies stand on the
Anakshay Setups, 0x02001AA3 (35, the male) and 0x02001AA4 (17, the female); none has a
HeritageGroup, a Gender or a face DID (9-18). CreatureType Anekshay (101) on 47, Ghost
(77) on 5. Each table is the same on nearly all of them, and is what a new one takes
when it copies no stock Anekshay's stats (`TABLES`): MotionTable
0x09000001 (52 of 52), SoundTable 0x20000015 (45), CombatTable 0x30000000 (33),
PhysicsEffectTable 0x34000025 (36), PaletteBase 0x0400007E (49); DefaultScale 1.1 for
the male (27 of 35), 1 for the female (11 of 17, none counted as 1). ClothingBase
0x100007D0 on 42, 0x1000083E on 3 (the ghosts), none on 7; each with a PaletteTemplate
and a Shade.

**What the server does with one** (ACE fork `aadedb3`):
    ACE.Server/WorldObjects/Creature.cs:164-170  GenerateNewFace returns at once
        with no HeritageGroup or Gender: nothing of a face is made
    Creature_Networking.cs:239-240               a creature wearing nothing that
        has a ClothingBase is sent with WorldObject's look instead
    WorldObject_Networking.cs:906-934            that look: AddBaseModelData (the
        face rows, :978-1033 - none here), then the ClothingBase's parts for the
        Setup, the head included
    WorldObject_Networking.cs:940-971            and its colours: PaletteTemplate's
        sub-palettes (the first the ClothingBase has, when it lacks that template or
        none is set), each set at the Shade (0 when unset). Nothing rolls a
        creature's own PaletteTemplate or Shade (every other place ACE sets them is
        an item made from a create list, a vendor or an admin command), so nothing
        of an Anekshay is a "Random feature on spawn".
    Creature_Networking.cs:101-107               worn clothing dresses AnakshayMale
        as HumanMale and AnakshayFemale as HumanFemale; worn, the creature's own
        ClothingBase look is not sent (:239-240 needs nothing worn covering a part)

**The two ClothingBases in a real dat**: both put all 17 parts on
both Setups with the same textures and the same 21 PaletteTemplates (2, 4, 8, 9, 13,
14, 19-22, 39, 84-93); 0x1000083E's models are other ones whose surfaces are
translucent (0.7), so the body is see-through: "Solid" and "See-through" here. Each
template has two colour sets: one all 21 share (`0x0F000B35`, 30 palettes: the red of the
markings) and one of its own (4 to 7 palettes: the body's colour), and the one Shade
picks a palette in each.

A face here is {"race", "sex", "body", "cloth", "template", "shade", "random" (always
empty), "scale"}. The race entry (`race`) is made with the dat, as character
creation's are (`core.npc.catalogue`), and is marked "creature".
"""
import re

from core.dat import dress

ANEKSHAY = 101                      # its race id here: CreatureType Anekshay (no HeritageGroup)
MALE, FEMALE = 1, 2
SETUPS = {MALE: 0x02001AA3, FEMALE: 0x02001AA4}   # SetupConst AnakshayMale, AnakshayFemale
SOLID, SEE_THROUGH = 0x100007D0, 0x1000083E
LOOKS = ((SOLID, "Solid"), (SEE_THROUGH, "See-through"))
# the tables a new one takes when its stats' stock Anekshay has none: the commonest in base ACE
TABLES = {2: 0x09000001, 3: 0x20000015, 4: 0x30000000, 22: 0x34000025, 6: 0x0400007E}
D_SETUP, D_CLOTHING = 1, 7
I_TEMPLATE = 3
F_SHADE, F_SCALE = 12, 39
SCALE = {MALE: 110, FEMALE: 100}    # the commonest DefaultScale, in character creation's hundredths
START = {MALE: (19, 0.483), FEMALE: (4, 0.9)}   # the commonest (PaletteTemplate, Shade) of each
SAMPLE_SHADE = 0.5                  # a template's swatch: its own colour set at the middle shade
NO_FACE = "An Anekshay has no face to choose: the game draws its own head."


_DID_BLOCK = re.compile(rb"INSERT\s+INTO\s+`weenie_properties_d_i_d`.*?;", re.I | re.S)
_SETUP_ROW = re.compile(rb"\(\s*\d+\s*,\s*1\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)")


def setup_of(raw):
    """A weenie's Setup (DID 1) from its text, or None."""
    b = _DID_BLOCK.search(raw)
    m = _SETUP_ROW.search(b.group(0)) if b else None
    return int(m.group(1), 0) if m else None


def stock_record(raw):
    """(WCID, name, ANEKSHAY, sex, level) for a stock weenie on an Anakshay Setup (a
    Creature or Vendor), else None; the sex is the Setup's."""
    from core import npc
    sid = setup_of(raw)
    sex = next((s for s, v in SETUPS.items() if v == sid), None)
    if sex is None:
        return None
    m = npc._WEENIE.search(raw)
    if m is None or int(m.group(3)) not in npc.NPC_TYPES:
        return None
    name, level = "", 0
    b = npc._BLOCK[npc.T_STRING].search(raw)
    if b:
        name = next((v.decode("utf-8", "replace").replace("''", "'") for k, v in npc._STR_ROW.findall(b.group(0))
                     if int(k) == npc.S_NAME), "")
    b = npc._BLOCK[npc.T_INT].search(raw)
    if b:
        level = next((int(v) for k, v in npc._INT_ROW.findall(b.group(0)) if int(k) == npc.I_LEVEL), 0)
    return int(m.group(1)), name, ANEKSHAY, sex, level


def _sample(palette_set, palette_of, pset, ranges, shade):
    pal = dress.at_shade(palette_set, pset, shade)
    cols = palette_of(pal) if pal else None
    if not cols or not ranges:
        return None
    o, n = ranges[0]
    at = o + n // 2
    if at >= len(cols):
        return None
    c = cols[at]
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


def race(cloths, palette_set, palette_of, template_names, has=None):
    """The Anekshay entry, or None when the dat lacks a Setup or the solid
    ClothingBase. `cloths` is {ClothingBase id: core.dat.clothing.Clothing};
    `template_names` {PaletteTemplate: name}. Each template its name and a swatch of
    its own colour set (not one every template shares) at the middle shade, and a
    swatch for each palette of that set, the shades."""
    has = has or (lambda _fid: True)
    solid = cloths.get(SOLID)
    if solid is None or not all(has(s) for s in SETUPS.values()):
        return None
    templates = []
    shades = {}
    every = [{ps for ps, _r in groups} for groups in solid.subpalettes.values()]
    shared = set.intersection(*every) if every else set()
    for t in sorted(solid.subpalettes):
        groups = solid.subpalettes[t]
        # the colour set that makes this template its own: in a real dat each has two,
        # one every template shares (the red of the markings, 30 shades) and its own
        own = [g for g in groups if g[0] not in shared] or groups
        pset, ranges = own[0] if own else (0, [])
        templates.append((t, template_names.get(t, f"Colour {t}"),
                          _sample(palette_set, palette_of, pset, ranges, SAMPLE_SHADE)))
        members = dress.members(palette_set, pset) if pset else []
        shades[t] = [_sample(palette_set, palette_of, pset, ranges, dress.shade_for(k, len(members)))
                     for k in range(len(members))]
    looks = [(cid, word) for cid, word in LOOKS if cid in cloths]
    # whether a Shade changes anything on each look at each template, by the Appearance editor's rule
    moves = {cid: {t: dress.option_moves(palette_set, cloths[cid], t) for t in sorted(solid.subpalettes)}
             for cid, _w in looks}
    sexes = {}
    for sid, name in ((MALE, "Male"), (FEMALE, "Female")):
        sexes[sid] = {"id": sid, "name": name, "setup": SETUPS[sid], "scale": SCALE[sid], "styles": [],
                      "more_bodies": [], "eyes": [], "noses": [], "mouths": [], "base": TABLES[6]}
    return {"id": ANEKSHAY, "name": "Anekshay", "creature": True, "sexes": sexes, "looks": looks,
            "templates": templates, "shades": shades, "shade_moves": moves}


def default_face(race_, sex):
    template, shade = START[sex["id"]]
    if template not in {t for t, _n, _c in race_["templates"]}:
        template = race_["templates"][0][0] if race_["templates"] else 0
    return {"race": ANEKSHAY, "sex": sex["id"], "body": sex["setup"], "cloth": SOLID, "template": template,
            "shade": shade, "random": set(), "scale": sex["scale"] / 100.0}


def shade_of(race_, face):
    """Which of the template's shade swatches the face's Shade picks."""
    n = len(race_["shades"].get(face["template"]) or ())
    return dress.shade_index(n, face["shade"]) if n else None


def shade_at(race_, template, k):
    """The Shade that picks swatch k of a template's set: the middle of its step."""
    n = len(race_["shades"].get(template) or ())
    return round(dress.shade_for(k, n), 4) if n else 0.0


def randomise(race_, face, rng):
    """A random colour and shade, the look and size kept (the Look tab's Roll, "colours")."""
    t = rng.choice([t for t, _n, _c in race_["templates"]]) if race_["templates"] else face["template"]
    n = len(race_["shades"].get(t) or ())
    return dict(face, template=t, shade=shade_at(race_, t, rng.randrange(n)) if n else 0.0)


def look(face):
    """What the 3D view builds (core.dat.scenes' "built"): the bare Setup with the
    PaletteBase, wearing its own ClothingBase at its template and shade - unless
    `worn` is given, the clothes it wears, which the server sends in its place."""
    return {"setup": face["body"], "models": {}, "textures": {}, "layers": [], "base": TABLES[6],
            "worn": [(face["cloth"], face["template"], face["shade"])]}


def rows(sex, face, stock=None):
    """[(table, type id, value)] for an Anekshay: its Setup, its tables - the stock
    Anekshay's whose stats it takes (`stock`, a parsed Weenie), as it has them (one it
    lacks is left out, as it is there); base ACE's commonest (`TABLES`) when it takes
    none - its ClothingBase, PaletteTemplate and Shade, and DefaultScale when not 1. No
    HeritageGroup, Gender or face."""
    from core import npc
    have = {}
    if stock is not None:
        have = {r.get("type"): r.get("value") for r in stock.rows(npc.T_DID)}
    out = [(npc.T_DID, D_SETUP, sex["setup"])]
    for k in (2, 3, 4, 6, 22):
        v = have.get(k) if stock is not None else TABLES[k]
        if v:
            out.append((npc.T_DID, k, v))
    out.append((npc.T_DID, D_CLOTHING, face["cloth"]))
    out.append((npc.T_INT, I_TEMPLATE, int(face["template"])))
    out.append((npc.T_FLOAT, F_SHADE, float(face["shade"])))
    if abs(face["scale"] - 1.0) > 1e-9:
        out.append((npc.T_FLOAT, F_SCALE, round(float(face["scale"]), 4)))
    return out


def spawn_words(_face):
    return "Same look every time it spawns: its colour and shade are written."
