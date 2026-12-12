"""An NPC of any race, its face chosen part by part, as the server will show it, and
the one new weenie it is saved as. No Qt: the NPC Builder (panels/npcbuilder) shows
and edits what is here, its worker reads the dat for it.

**The author's decisions**: a custom face every time, each part chosen
and kept by default ("pinned"); any part can instead be left to the server, a "Random
feature on spawn"; a "Randomise" button picks features in the builder for him to keep or
change; every race in the dat but the Olthoi player races; each race's own colour
sets and shades.

**What ACE does with an NPC's face** (ACEmulator/ACE @ aadedb3, Source/):

    ACE.Server/WorldObjects/Creature.cs:94-95     every Creature that is not a
        Player runs GenerateNewFace when it is made, so on each spawn
    Creature.cs:148-261                           GenerateNewFace: heritage and
        gender from int 188 / int 113, else from string 4 (apostrophes taken out,
        parsed as the HeritageGroup enum, case ignored) and string 3 (:152-162);
        nothing more without both, or for a pair CharGen lacks (:164-178).
        PaletteBase (DID 6) is set to the sex's own every time (:181). Then a
        random hair style - 0 to 8, or to the last when the server's
        npc_hairstyle_fullrange is on (:199-205) - hair colour and hue, eye
        colour, eyes, nose, mouth and skin hue, each 0 to the last inclusive
        (ACE.Common/ThreadSafeRandom.cs:28-31), are drawn, and **every face
        property the weenie does not have is filled from them** (:233-260):
        EyesTexture and DefaultEyesTexture (DID 9, 12) from the eye strip, bald
        or not as the *random* hair style is (:233-236); Nose (10, 13); Mouth
        (11, 14); HeadObject (18) from the random hair style (:245-246);
        SkinPalette (17) from the skin set at the random hue; HairPalette (15)
        from the random hair colour's set at the random hue; EyesPalette (16) is
        the random eye colour's palette. So a property written is kept, and a
        property left out is drawn again at every spawn: that is "Random feature
        on spawn" here, and why nothing is written for such a part.
    ACE.DatLoader/Entity/SexCG.cs:33-74           each face DID is the strip's
        FIRST texture change, new for EyesTexture/Nose/Mouth, old for the Default
        ones; :77-86 HeadObject is the hair style's one part model, and none for a
        style with more than one (Gear Knight and Olthoi body styles)
    ACE.DatLoader/FileTypes/PaletteSet.cs:28-48   the palette a set gives for a
        hue: (int)((count - 0.000001) * hue), kept inside the set
        (core.dat.dress.shade_index)
    ACE.Server/WorldObjects/WorldObject_Networking.cs:978-1037  AddBaseModelData,
        what is sent: HeadObject as part 0x10 when there is one, no Hairstyle
        (int 9012), a heritage, and that heritage is not Gearknight (:984-985);
        else, with 9012, 188 and 113 all set, the whole of CharGen's hair style
        for that heritage, sex and number - its texture changes and its part
        changes (:986-1005). The hair texture swap that follows is a Player's
        alone (:1007-1008). Then the hair palette at 0x18/0x8 (colours 192-255),
        the base palette, skin at 0x0/0x18 (0-191), the eye palette at 0x20/0x8
        (256-319), and the eye, nose and mouth swaps on part 0x10, each only
        when both its DIDs are set (:1010-1036)
    ACE.Server/Factories/PlayerFactory.cs:44-102  what a player is given at
        creation, the model for an NPC's other rows: string 4 the heritage's
        CharGen name and string 3 "Male" or "Female" (:44-47); MotionTable,
        SoundTable, PhysicsEffectTable, Setup, PaletteBase and CombatTable from the
        sex (:54-59); DefaultScale = scale / 100 when not 100 (:62-63); the hair
        style's alternate Setup when it has one (:73-74); the eye strip bald when
        the style is (:76-77). None of this runs for an NPC (GenerateNewFace sets
        no Setup: its line for the alternate is commented out, Creature.cs:
        230-231), so the builder writes these rows itself.
    ACE.Entity/Enum/HeritageGroup.cs:17-18        Olthoi = 12, OlthoiAcid = 13:
        the two races left out
    ACE.Entity/Enum/SetupConst.cs                 the names of the Setups a body
        can be other than CharGen's; ACE.Server/WorldObjects/Creature_Networking.cs:
        55-108 dresses each as its base heritage's Setup (core.dat.dress.FALLBACK,
        the same table). Of those, only the one that stock weenies use, bar the
        Zombie No Flame he dropped, is offered beside a race's own bodies
        (`STOCK_BODIES`"if no stock weenies use them, don't
        build them")

**Any palette for skin, hair and eyes**: `face["any"]` holds a 0x04 palette picked by hand for a part, {SKIN, HAIR,
EYECOLOUR: palette id}. It is written in the same DID row the race's own colour would
be (17, 15, 16 - `PropertyDataId.cs:31-35`), and the server keeps it: each is filled
only `if (!SkinPaletteDID.HasValue)` and so on (Creature.cs:248-260), and is sent as
the skin, hair and eye SubPalettes whatever palette it is (WorldObject_Networking.cs:
1010-1027). For hair it takes the place of both the colour's set and its shade. A part
with one is never random (`fit` drops the one of a part ticked random), and `randomise`
leaves it, and the race's own choice under it, alone (and so does a roll of the
colours, the Look tab's Roll).

**How the head is set**: two copies of a stock NPC, one
with Hairstyle (int 9012) = 21 and no HeadObject, the other with HeadObject (DID 18)
and no Hairstyle, the same face DIDs 9-17, looked the same - the same head with the
same hair. So the head model alone gives head and hair, and every race's head is set by
it (`fit`), but the Gear Knight's: its styles are whole bodies with no one head model
(SexCG.cs:80-85), the server sends no head model to a Gear Knight
(WorldObject_Networking.cs:984), and so its body style is its number. `look` and `rows`
still take a face whose head is set by its number (BY_STYLE), as such a weenie has it.
Nor can a Gear Knight's body style be left random: the random pick fills HeadObject from
a style with no one head model, which is none, and with no Hairstyle no body style is
sent at all.

**Where the work happens.** `catalogue` reads what the builder needs from CharGen
and the palettes - on the panel's worker, once a dat - into plain dicts; everything
after it (`default_face`, `randomise`, `look`, `rows`, `new_weenie`) is pure and
cheap, run on the window thread as he clicks. `stock_record` reads each stock weenie
of the base ACE library, also on the worker.
"""
import copy
import re

from core.dat import dress
from core.weenie.identity import camel, suggest_class_name
from core.weenie.model import Weenie

OLTHOI = {12: "Olthoi", 13: "OlthoiAcid"}      # HeritageGroup.cs:17-18, left out (his)
GEARKNIGHT = 6                                 # HeritageGroup.cs:11; WorldObject_Networking.cs:984
HEAD_PART = 0x10                               # WorldObject_Networking.cs:985
RANDOM_STYLES = 9                              # Creature.cs:204: styles 0 to 8 when random

# the parts of a face that can each be chosen or left to the server, in the order shown
HEAD, EYES, NOSE, MOUTH, SKIN, HAIR, EYECOLOUR = (
    "head", "eyes", "nose", "mouth", "skin", "hair", "eye colour")
PARTS = (HEAD, EYES, NOSE, MOUTH, SKIN, HAIR, EYECOLOUR)
PART_WORDS = {HEAD: "head and hair style", EYES: "eyes", NOSE: "nose", MOUTH: "mouth",
              SKIN: "skin colour", HAIR: "hair colour", EYECOLOUR: "eye colour"}
BY_MODEL, BY_STYLE = "model", "style"          # how the head is set: DID 18 or int 9012
ANY_PARTS = (SKIN, HAIR, EYECOLOUR)            # the parts any palette can be given (face["any"])

# where in a palette a swatch is taken: the middle of the part's window (dress.SKIN ...)
SAMPLE = {SKIN: dress.SKIN[0] + dress.SKIN[1] // 2, HAIR: dress.HAIR[0] + dress.HAIR[1] // 2,
          EYECOLOUR: dress.EYES[0] + dress.EYES[1] // 2}

# the properties written: (table, type id)
T_INT, T_BOOL, T_FLOAT, T_STRING, T_DID = ("weenie_properties_int", "weenie_properties_bool",
                                           "weenie_properties_float", "weenie_properties_string",
                                           "weenie_properties_d_i_d")
I_ITEMTYPE, I_USEABLE, I_LEVEL, I_RADAR_COLOUR, I_GENDER = 1, 16, 25, 95, 113
I_SHOW_RADAR, I_PK, I_HERITAGE, I_HAIRSTYLE = 133, 134, 188, 9012
I_ITEMS_CAPACITY = 6                           # PropertyInt.ItemsCapacity
B_STUCK, B_ALLOWGIVE, B_ATTACKABLE = 1, 8, 19
F_SCALE, F_USE_RADIUS, F_RADAR_RANGE = 39, 54, 104
S_NAME, S_SEX, S_HERITAGE, S_TEMPLATE = 1, 3, 4, 5
D_SETUP, D_MOTION, D_SOUND, D_COMBAT, D_BASE, D_ICON = 1, 2, 3, 4, 6, 8
D_EYES, D_NOSE, D_MOUTH, D_EYES_OLD, D_NOSE_OLD, D_MOUTH_OLD = 9, 10, 11, 12, 13, 14
D_HAIR, D_EYECOLOUR, D_SKIN, D_HEAD, D_PHYSICS = 15, 16, 17, 18, 22
CREATURE = 10                                  # WeenieType.Creature (WorldObjectFactory.cs:51)
ITEMTYPE_CREATURE, USE_REMOTE, YELLOW, SHOW_ALWAYS, RUBBER_GLUE = 16, 32, 8, 4, 16
TEMPLATE_WORD = "NPC"                          # the Template label an NPC carries (core.projects)

# what a stock NPC carries that a new one is given too (counted over the 2,677 stock
# humanoid NPCs, survey Nov 17): int ItemUseable 32 on 2,452, RadarBlipColor 8 on
# 1,455, ShowableOnRadar 4 on 2,318, PlayerKillerStatus 16 on 2,637; bool Stuck on all;
# float UseRadius 3 on 2,424, ObviousRadarRange 10 on 2,099. Attackable is false for an
# NPC, and must be written: it is true when absent (WorldObject_Properties.cs:1775-1778);
# AllowGive is false when absent (:3297-3300) and runs the Give emotes when true
# (Player_Inventory.cs:3437-3463).
STOCK_INTS = ((I_ITEMTYPE, ITEMTYPE_CREATURE), (I_RADAR_COLOUR, YELLOW), (I_SHOW_RADAR, SHOW_ALWAYS),
              (I_PK, RUBBER_GLUE))
STOCK_FLOATS = ((F_USE_RADIUS, 3.0), (F_RADAR_RANGE, 10.0))
# Worn clothes pass through the pack. ACE makes each Wield row and puts it in the creature's
# pack first (Creature.cs:120-126, Creature_Equipment.cs:611-633 GenerateWieldList ->
# TryAddToInventory); the pack refuses when `(ItemCapacity ?? 0) <= count` (Container.cs:525-527)
# and the item is destroyed, so an NPC with no ItemsCapacity stands bare (pass 2, A32). ACE reads
# the property as a byte (`(byte?)GetProperty(PropertyInt.ItemsCapacity)`,
# WorldObject_Properties.cs:1203-1207), so -1 is 255 and is not refused. -1 is what every one of
# the stock NPCs carries: all 1,856 of those with a Wield or WieldTreasure row, of 2,661 (counted
# in the Base ACE library, Nov 29). Wield is 2 and WieldTreasure 8 (DestinationType).
ITEMS_CAPACITY = -1
WIELD_BIT = 2                                  # Wield, which WieldTreasure (10) and Checkpoint (7) carry


def wears_rows(rows):
    """Whether any create-list row `rows` is worn: a Wield destination (the Wield bit, 2: Wield, WieldTreasure, Checkpoint)."""
    return any(int(r.get("destination_Type") or 0) & WIELD_BIT for r in rows)


def give_pack(w):
    """Write ItemsCapacity (the stock NPCs' -1) on weenie `w` when it has Wield or WieldTreasure
    rows and none is there; one already there, any value, is left. `w` is returned."""
    if wears_rows(w.rows("weenie_properties_create_list")) and not any(
            r.get("type") == I_ITEMS_CAPACITY for r in w.rows(T_INT)):
        _set(w, T_INT, I_ITEMS_CAPACITY, ITEMS_CAPACITY)
    return w


# what is copied from the stock NPC picked: its stats, every row of these tables
STAT_TABLES = ("weenie_properties_attribute", "weenie_properties_attribute_2nd",
               "weenie_properties_skill", "weenie_properties_body_part")


# ---- what the dat offers -------------------------------------------------------------
def _first(textures):
    """A strip's first texture change as (old, new), as SexCG.cs:33-74 takes it."""
    return (textures[0][1], textures[0][2]) if textures else None


def _sample(palette_of, pid, at):
    cols = palette_of(pid) if pid else None
    if not cols or at >= len(cols):
        return None
    c = cols[at]
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


def catalogue(cg, palette_set, palette_of, has=None):
    """{heritage id: race} for every race of a CharGen (core.dat.chargen.read) but the
    Olthoi, each race {"id", "name", "sexes": {sex id: sex}}; a sex holds everything
    the builder needs, plain values only: its Setup, tables, base palette and scale; its
    hair styles {"parts", "textures", "bald", "alternate", "head"}; eye strips {"first",
    "first_bald", "textures", "textures_bald"}; nose and mouth strips {"first",
    "textures"}; its skin set's palettes, each hair colour's palettes and the eye
    colours, each with a swatch colour; and "more_bodies", the Setups of `STOCK_BODIES`
    that ACE dresses as one of its own (`bodies`) and the dat has. `palette_set(id)`
    gives a set's members, `palette_of(id)` a palette's colours, `has(id)` whether the
    dat has a file (every one, when not given)."""
    has = has or (lambda _fid: True)
    out = {}
    for hid, h in cg.heritages.items():
        if hid in OLTHOI:
            continue
        race = {"id": hid, "name": h.name, "sexes": {}}
        for sid, s in h.sexes.items():
            styles = [{"parts": list(st.objdesc.parts), "textures": list(st.objdesc.textures),
                       "bald": bool(st.bald), "alternate": st.alternate_setup,
                       # SexCG.cs:77-86: the head model is the style's only part
                       "head": st.objdesc.parts[0][1] if len(st.objdesc.parts) == 1 else None}
                      for st in s.hair_styles]
            eyes = [{"first": _first(e.objdesc.textures), "first_bald": _first(e.objdesc_bald.textures),
                     "textures": list(e.objdesc.textures), "textures_bald": list(e.objdesc_bald.textures)}
                    for e in s.eye_strips]
            noses = [{"first": _first(f.objdesc.textures), "textures": list(f.objdesc.textures)}
                     for f in s.nose_strips]
            mouths = [{"first": _first(f.objdesc.textures), "textures": list(f.objdesc.textures)}
                      for f in s.mouth_strips]
            skin = dress.members(palette_set, s.skin_palette_set) if s.skin_palette_set else []
            hair = [dress.members(palette_set, p) for p in s.hair_colours]
            own = {st.alternate_setup or s.setup for st in s.hair_styles} or {s.setup}
            more = sorted(k for k, base in dress.FALLBACK.items()
                          if k in STOCK_BODIES and base in own | {s.setup} and k not in own and has(k))
            race["sexes"][sid] = {
                "more_bodies": more,
                "id": sid, "name": s.name, "scale": s.scale, "setup": s.setup, "sound": s.sound_table,
                "physics": s.physics, "motion": s.motion, "combat": s.combat, "base": s.base_palette,
                "styles": styles, "eyes": eyes, "noses": noses, "mouths": mouths,
                "skin": skin, "skin_rgb": [_sample(palette_of, p, SAMPLE[SKIN]) for p in skin],
                "hair": hair, "hair_rgb": [[_sample(palette_of, p, SAMPLE[HAIR]) for p in ps] for ps in hair],
                "eyecolours": list(s.eye_colours),
                "eye_rgb": [_sample(palette_of, p, SAMPLE[EYECOLOUR]) for p in s.eye_colours]}
        out[hid] = race
    return out


def races(cat):
    """The races in the order the dat has them: [(heritage id, name)]."""
    return [(hid, r["name"]) for hid, r in cat.items()]


def _words(name):
    return re.findall(r"[A-Z][a-z]*|[a-z]+|\d+", name or "")


def setup_names(enum):
    """{Setup: name} from ACE's SetupConst enum, the first name of an id named twice
    (UmbraenFemaleCrown and UmbraenFemaleCrownGen are both 0x02001970)."""
    out = {}
    for name, value in enum.items():
        out.setdefault(value, name)
    return out


def body_name(setup, race_name, sex, names):
    """A body's name in words: SetupConst's name less the race and sex (so
    "UndeadMaleSkeleton" is "Skeleton"), "Standard" for the sex's own Setup and for a
    name with nothing left, else its id."""
    name = names.get(setup)
    if name is None:
        return "Standard" if setup == sex["setup"] else f"Body 0x{setup:08X}"
    drop = {w.lower() for w in _words(camel(race_name))} | {"male", "female", sex["name"].lower()}
    left = [w for w in _words(name) if w.lower() not in drop]
    return " ".join(left) or "Standard"


def bodies(race, sex, names=None):
    """[(Setup, name)]: the bodies this race and sex can have - the Setups its hair
    styles name (the sex's own for a style naming none, PlayerFactory.cs:73-74), in
    style order, then every Setup ACE dresses as one of those or as the sex's own
    (dress.FALLBACK, Creature_Networking.cs:55-108) that stock weenies use
    (`STOCK_BODIES`) and the dat has, by id (`catalogue`'s "more_bodies"). `names` is {Setup: SetupConst name}."""
    names = names or {}
    seen = []
    for st in sex["styles"] or [{"alternate": 0}]:
        sid = st["alternate"] or sex["setup"]
        if sid not in seen:
            seen.append(sid)
    extra = [k for k in sex["more_bodies"] if k not in seen]
    return [(s, body_name(s, race["name"], sex, names)) for s in seen + extra]


def styles_for(sex, body):
    """The hair styles that go with a body: those naming it (or, for the sex's own
    Setup, naming none); every style when none does (a body CharGen does not offer)."""
    own = [i for i, st in enumerate(sex["styles"]) if (st["alternate"] or sex["setup"]) == body]
    return own or list(range(len(sex["styles"])))


def head_by_model_ok(race, sex, style):
    """Whether this style's head can be set as a head model (DID 18): it has one
    (SexCG.cs:80-85) and the race is not Gear Knight (WorldObject_Networking.cs:984)."""
    if race["id"] == GEARKNIGHT or not sex["styles"]:
        return False
    return sex["styles"][min(style, len(sex["styles"]) - 1)]["head"] is not None


def can_be_random(race, part):
    """Whether a part may be left to the server: not a Gear Knight's body style (see
    the module docstring)."""
    return not (part == HEAD and race["id"] == GEARKNIGHT)


def default_face(race, sex, names=None):
    """A face with every part chosen - the first of each - on the race's first body, at
    the sex's own scale; the head set as a head model where it can be."""
    body = bodies(race, sex, names)[0][0]
    style = styles_for(sex, body)[0] if sex["styles"] else 0
    face = {"race": race["id"], "sex": sex["id"], "body": body, "style": style, "eyes": 0,
            "nose": 0, "mouth": 0, "skin": 0, "hair": 0, "hair_shade": 0, "eye colour": 0,
            "random": set(), "any": {}, "head_by": BY_MODEL if head_by_model_ok(race, sex, style) else BY_STYLE,
            "scale": sex["scale"] / 100.0 if sex["scale"] else 1.0}
    return face


def fit(race, sex, face):
    """The face made to fit its race and sex: every number inside what there is, the
    style one that goes with the body, the head set a way it can be, and a part that
    cannot be random chosen. Returns a new face."""
    f = dict(face, random=set(face.get("random") or ()))
    f["race"], f["sex"] = race["id"], sex["id"]

    def inside(k, n):
        f[k] = max(0, min(int(f.get(k) or 0), n - 1)) if n else 0
    allowed = styles_for(sex, f.get("body") or sex["setup"]) if sex["styles"] else [0]
    if f.get("style") not in allowed:
        f["style"] = allowed[0]
    inside("eyes", len(sex["eyes"]))
    inside("nose", len(sex["noses"]))
    inside("mouth", len(sex["mouths"]))
    inside("skin", len(sex["skin"]))
    inside("hair", len(sex["hair"]))
    inside("hair_shade", len(sex["hair"][f["hair"]]) if sex["hair"] else 0)
    inside("eye colour", len(sex["eyecolours"]))
    # In a test in game, the head model alone shows head and hair, so a head is
    # always set by it, but for a Gear Knight's body style, which takes its number
    f["head_by"] = BY_MODEL if head_by_model_ok(race, sex, f["style"]) else BY_STYLE
    f["random"] = {p for p in f["random"] if can_be_random(race, p)}
    f["any"] = {p: int(v) for p, v in (face.get("any") or {}).items()
                if p in ANY_PARTS and v and p not in f["random"]}
    return f


# what a roll may change (the Look tab's "Roll" ticks): the face's parts in three groups
ROLL_HAIR, ROLL_FACE, ROLL_COLOURS = "hair", "face", "colours"
ROLL_ALL = (ROLL_HAIR, ROLL_FACE, ROLL_COLOURS)
ROLL_KEYS = {ROLL_HAIR: ("style", "head_by"), ROLL_FACE: ("eyes", "nose", "mouth"),
             ROLL_COLOURS: ("skin", "hair", "hair_shade", "eye colour")}


def randomise(race, sex, face, rng, parts=ROLL_ALL):
    """Random features, as the server draws them, on the face's body: a hair style that
    goes with it (ROLL_HAIR), eyes, nose and mouth (ROLL_FACE), skin, hair colour and
    shade, eye colour (ROLL_COLOURS) - only the groups in `parts`; every other key of the
    face is left exactly as it is. What is left random each spawn stays so (its example
    is drawn again). `rng` is a random.Random; the draws come in the same order whichever
    groups are rolled, so all three give what one Randomise always gave."""
    f = dict(face, random=set(face.get("random") or ()))
    kept = face.get("any") or {}
    if ROLL_HAIR in parts:
        allowed = styles_for(sex, f["body"]) if sex["styles"] else [0]
        f["style"] = rng.choice(allowed)
    for key, n in (("eyes", len(sex["eyes"])), ("nose", len(sex["noses"])),
                   ("mouth", len(sex["mouths"])), ("skin", len(sex["skin"])),
                   ("hair", len(sex["hair"])), ("eye colour", len(sex["eyecolours"]))):
        if (ROLL_FACE if key in ROLL_KEYS[ROLL_FACE] else ROLL_COLOURS) not in parts:
            continue
        if key not in kept:              # a part given any palette is left as it is
            f[key] = rng.randrange(n) if n else 0
    if ROLL_COLOURS in parts and HAIR not in kept:
        f["hair_shade"] = rng.randrange(len(sex["hair"][f["hair"]])) if sex["hair"] and sex["hair"][f["hair"]] \
            else 0
    return fit(race, sex, f)


# the size a roll gives (the Look tab's "size" tick): the race's own
# size, up to a tenth either way, in steps of a twentieth of it
ROLL_SIZES = (0.9, 0.95, 1.0, 1.05, 1.1)


def roll_size(sex, rng):
    """A random size: the sex's own (DefaultScale) times one of ROLL_SIZES."""
    own = sex["scale"] / 100.0 if sex.get("scale") else 1.0
    return round(own * rng.choice(ROLL_SIZES), 4)


# ---- what the server shows --------------------------------------------------------
def _bald(sex, face):
    return bool(sex["styles"]) and sex["styles"][face["style"]]["bald"]


def _palettes(sex, face):
    """(hair, skin, eye palette ids, each 0 when there is none): a palette picked by
    hand (face["any"]) over the race's own colour - for hair over both its set and
    its shade."""
    own = face.get("any") or {}
    hair = sex["hair"][face["hair"]][face["hair_shade"]] if sex["hair"] and sex["hair"][face["hair"]] else 0
    skin = sex["skin"][face["skin"]] if sex["skin"] else 0
    eyes = sex["eyecolours"][face["eye colour"]] if sex["eyecolours"] else 0
    return own.get(HAIR) or hair, own.get(SKIN) or skin, own.get(EYECOLOUR) or eyes


def look(race, sex, face):
    """What the server sends for this face (WorldObject_Networking.cs:978-1037), as a
    core.dat.scenes build request: {"setup", "models", "textures", "layers", "base"}.
    A part left random each spawn is shown as the example picked for it."""
    models, textures, layers = {}, {}, []
    if sex["styles"]:
        st = sex["styles"][face["style"]]
        if face["head_by"] == BY_MODEL and head_by_model_ok(race, sex, face["style"]):
            models[HEAD_PART] = st["head"]
        else:                      # the whole style: its part and texture changes
            for part, gfx in st["parts"]:
                models[part] = gfx
            for part, old, new in st["textures"]:
                textures[(part, old)] = new
    hair, skin, eyes = _palettes(sex, face)
    if hair:
        layers.append((hair,) + dress.HAIR)
    if skin:
        layers.append((skin,) + dress.SKIN)
    swaps = []
    if sex["eyes"]:
        e = sex["eyes"][face["eyes"]]
        swaps.append(e["first_bald"] if _bald(sex, face) else e["first"])
    if eyes:
        layers.append((eyes,) + dress.EYES)
    for key, strips in (("nose", sex["noses"]), ("mouth", sex["mouths"])):
        if strips:
            swaps.append(strips[face[key]]["first"])
    for pair in swaps:
        if pair is not None:
            textures[(HEAD_PART, pair[0])] = pair[1]
    return {"setup": face["body"], "models": models, "textures": textures, "layers": layers,
            "base": sex["base"]}


def rows(race, sex, face):
    """The rows that give an NPC this look: [(table, type id, value)], in table order
    and then type order. A part left random each spawn writes nothing (see the module
    docstring)."""
    out = [(T_INT, I_GENDER, sex["id"]), (T_INT, I_HERITAGE, race["id"])]
    rnd = face.get("random") or set()
    pinned = {p: p not in rnd for p in PARTS}
    if sex["styles"] and pinned[HEAD] and face["head_by"] == BY_STYLE:
        out.append((T_INT, I_HAIRSTYLE, face["style"]))
    if face.get("scale") and abs(face["scale"] - 1.0) > 1e-9:
        out.append((T_FLOAT, F_SCALE, float(face["scale"])))
    out.append((T_STRING, S_SEX, {1: "Male", 2: "Female"}.get(sex["id"], sex["name"])))
    out.append((T_STRING, S_HERITAGE, race["name"]))
    dids = [(D_SETUP, face["body"]), (D_MOTION, sex["motion"]), (D_SOUND, sex["sound"]),
            (D_COMBAT, sex["combat"]), (D_BASE, sex["base"]), (D_PHYSICS, sex["physics"])]
    if sex["styles"] and pinned[HEAD] and face["head_by"] == BY_MODEL \
            and head_by_model_ok(race, sex, face["style"]):
        dids.append((D_HEAD, sex["styles"][face["style"]]["head"]))
    if sex["eyes"] and pinned[EYES]:
        e = sex["eyes"][face["eyes"]]
        pair = e["first_bald"] if _bald(sex, face) else e["first"]
        if pair is not None:
            dids += [(D_EYES, pair[1]), (D_EYES_OLD, pair[0])]
    for part, strips, new_id, old_id in ((NOSE, sex["noses"], D_NOSE, D_NOSE_OLD),
                                         (MOUTH, sex["mouths"], D_MOUTH, D_MOUTH_OLD)):
        if strips and pinned[part]:
            pair = strips[face[part]]["first"]
            if pair is not None:
                dids += [(new_id, pair[1]), (old_id, pair[0])]
    hair, skin, eyes = _palettes(sex, face)
    if hair and pinned[HAIR]:
        dids.append((D_HAIR, hair))
    if eyes and pinned[EYECOLOUR]:
        dids.append((D_EYECOLOUR, eyes))
    if skin and pinned[SKIN]:
        dids.append((D_SKIN, skin))
    out += [(T_DID, k, v) for k, v in sorted(dids) if v]
    return out


def spawn_words(face):
    """One line: whether the NPC looks the same every spawn."""
    rnd = [PART_WORDS[p] for p in PARTS if p in (face.get("random") or ())]
    if not rnd:
        return "Same face every time it spawns: every part is chosen."
    return "Random feature on spawn: " + ", ".join(rnd) + " - the server picks again each spawn."


def warnings(race, sex, face):
    """What the server will do that he may not expect, in words: [sentence]."""
    out = []
    rnd = face.get("random") or set()
    first = sex["styles"][:RANDOM_STYLES]
    if HEAD in rnd and first:
        if len({st["alternate"] or sex["setup"] for st in first}) > 1:
            out.append("A random head can be one made for another body of this race: the server "
                       "draws it from the first nine styles whatever the body.")
        if EYES not in rnd and len({st["bald"] for st in first}) > 1:
            out.append("A random head may be bald while the eyes are chosen for a head with hair "
                       "(the server pairs them only when both are random).")
    if face["body"] not in [st["alternate"] or sex["setup"] for st in sex["styles"]] \
            and face["body"] != sex["setup"]:
        out.append("This body is not one character creation offers: whether clothes show on it in "
                   "game is not yet tested.")
    return out


# ---- the stock NPCs, for stats ---------------------------------------------------------
_WEENIE = re.compile(rb"INSERT\s+INTO\s+`weenie`\s*\([^)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'((?:[^']|'')*)'"
                     rb"\s*,\s*(\d+)", re.I | re.S)
_BLOCK = {t: re.compile(rb"INSERT\s+INTO\s+`" + t.encode() + rb"`.*?;", re.I | re.S)
          for t in (T_INT, T_BOOL, T_STRING)}
_INT_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(-?\d+)\s*\)")
_BOOL_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(True|False|0|1)\s*\)", re.I)
_STR_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*'((?:[^']|'')*)'\s*\)", re.S)
# The alternate bodies (Setups ACE dresses as the race's own, SetupConst, dress.FALLBACK)
# that are offered beside a race's own character-creation bodies: only those a stock
# weenie uses. Setup
# DID 1 of the shipped base ACE library (core.baselib, 43,916 weenies, container, Nov 18):
# Undead male Zombie 0x02001A9D on 1, Undead male Zombie No Flame 0x02001A96 on 32,
# Undead female Zombie No Flame 0x02001AA2 on 1; the 17 other alternate Setups on none.
# Both Zombie No Flame Setups are dropped at the user's word, so only the Zombie is kept.
# Re-count: Counter(w.setup for w in baselib.open().each("weenies")) over the keys of
# dress.FALLBACK.
STOCK_BODIES = frozenset({0x02001A9D})
NPC_TYPES = (10, 12)                       # Creature, Vendor (WorldObjectFactory.cs:51, 57)


def heritage_of(name, enum):
    """A HeritageGroup string as GenerateNewFace reads it: apostrophes out, the enum's
    name, case ignored (Creature.cs:152-156); None when it is not one."""
    want = (name or "").replace("'", "").lower()
    return next((v for k, v in enum.items() if k.lower() == want and v), None)


def stock_record(raw, heritages, genders):
    """(WCID, name, heritage, gender, level) for a stock weenie that is an NPC - a
    Creature or Vendor that cannot be attacked, with a heritage and gender ACE can read
    (int 188 / 113, else string 4 / 3) - or None. `heritages` and `genders` are the
    HeritageGroup and Gender enums."""
    m = _WEENIE.search(raw)
    if m is None or int(m.group(3)) not in NPC_TYPES:
        return None
    ints, strs, attackable = {}, {}, True
    b = _BLOCK[T_INT].search(raw)
    if b:
        ints = {int(k): int(v) for k, v in _INT_ROW.findall(b.group(0))}
    b = _BLOCK[T_BOOL].search(raw)
    if b:
        for k, v in _BOOL_ROW.findall(b.group(0)):
            if int(k) == B_ATTACKABLE:
                attackable = v.lower() in (b"true", b"1")
    if attackable:
        return None
    b = _BLOCK[T_STRING].search(raw)
    if b:
        strs = {int(k): v.decode("utf-8", "replace").replace("''", "'") for k, v in _STR_ROW.findall(b.group(0))}
    her = ints.get(I_HERITAGE) or heritage_of(strs.get(S_HERITAGE), heritages)
    sex = ints.get(I_GENDER) or heritage_of(strs.get(S_SEX), genders)
    if not her or not sex:
        return None
    return int(m.group(1)), strs.get(S_NAME, ""), her, sex, ints.get(I_LEVEL, 0)


I_CREATURE_TYPE = 2
CLEAR_CUT = 0.8                 # the share that makes a race's creature type its own


def creature_type_of(raw):
    """A stock weenie's CreatureType (int 2) from its text, or None."""
    b = _BLOCK[T_INT].search(raw)
    if b:
        for k, v in _INT_ROW.findall(b.group(0)):
            if int(k) == I_CREATURE_TYPE:
                return int(v)
    return None


# His picks for the four races whose stock NPCs disagree: "Gear knight, use gear
# knight; empyrean, use empyrean; penumbraen, use shadow; undead, use undead". By
# HeritageGroup id (ENUMS["HeritageGroup"]: Gearknight 6, Empyrean 9, Penumbraen 10, Undead
# 11) to CreatureType (ENUMS["CreatureType"]: GearKnight 99, Empyrean 51, Shadow 22, Undead
# 14); test_npcbuilder checks both against the generated enums.
HERITAGE_EMPYREAN, HERITAGE_PENUMBRAEN, HERITAGE_UNDEAD = 9, 10, 11
CHOSEN_CREATURE_TYPES = {GEARKNIGHT: 99, HERITAGE_EMPYREAN: 51, HERITAGE_PENUMBRAEN: 22, HERITAGE_UNDEAD: 14}


def race_creature_type(counts, heritage=None):
    """The creature type a race's NPC is written with, from what its stock NPCs carry: `counts` is {CreatureType or None: how many
    of the race's stock NPCs}. (value or None, how many have it, how many there are):
    his pick when the race is one of CHOSEN_CREATURE_TYPES (by `heritage`), whatever its
    stock NPCs carry; else the commonest, when at least CLEAR_CUT of two or more have it,
    and None - the stock NPCs disagree, or there are too few - nothing written.

    What reads it (ACE fork `aadedb3`): nothing about the look. A slayer weapon's bonus
    (WorldObject_Weapon.cs:436-437), monsters of a type waking each other
    (Monster_Awareness.cs:463-464), FoeType hate (Creature_Combat.cs:1322, 1346), an
    Olthoi's name in tells and emotes (GameEventTell.cs:11, EmoteManager.cs:1124), what
    an Olthoi player may use (WorldObject_Use.cs:347), and the folder /export-sql
    writes a creature into (DeveloperContentCommands.cs:1987-1993)."""
    total = sum(counts.values())
    if heritage in CHOSEN_CREATURE_TYPES:
        value = CHOSEN_CREATURE_TYPES[heritage]
        return value, counts.get(value, 0), total
    if total < 2:
        return None, 0, total
    value, n = max(counts.items(), key=lambda kv: (kv[1], kv[0] is not None))
    if n < CLEAR_CUT * total:
        return None, n, total
    return value, n, total


def stock_choices(stock, heritage, gender, level):
    """The stock NPCs of a race to copy stats from: that sex first, nearest in level
    within it, then the other sex the same way, ties by WCID: [(WCID, name, heritage,
    gender, level)]."""
    mine = [r for r in stock if r[2] == heritage]
    return sorted(mine, key=lambda r: (r[3] != gender, abs((r[4] or 0) - level), r[0]))


# ---- the weenie -------------------------------------------------------------------------
def _set(w, table, type_id, value):
    rows_ = w.tables.setdefault(table, [])
    for r in rows_:
        if r.get("type") == type_id:
            r["value"] = value
            return
    rows_.append({"object_Id": w.class_id, "type": type_id, "value": value})
    rows_.sort(key=lambda r: r.get("type", 0))


def new_weenie(wcid, who, race, sex, face, stock=None, when="", outfit=(), creature_type=None, look_file=(),
               look_rows=None):
    """A new NPC weenie: a Creature with this look (`rows`), the stock NPC basics
    (STOCK_INTS, STOCK_FLOATS), `who` - {"name", "class_name" or "", "level",
    "attackable", "talk", "give"} - and the stats of `stock` (a parsed stock Weenie, or
    None), its Icon too. `when` is its last_Modified. `outfit` is its worn list,
    create-list rows (core.npcclothes.row), written in that order. `creature_type` is
    the race's own (`race_creature_type`), written when there is one. `look_file` is
    the rows of a split band's look file (core.npcsplit.rows: ClothingBase and Shade),
    written after the face's; none, nothing more is written. `look_rows`, when given,
    are written in place of the face's own (`rows`): a Gear Knight's with a head of
    another race or its plating's Hairstyle 0 (core.npcplating.rows)."""
    name = str(who.get("name") or "").strip()
    w = Weenie(class_id=int(wcid), type=CREATURE, last_modified=when,
               class_name=who.get("class_name") or suggest_class_name("", int(wcid), name))
    for k, v in STOCK_INTS:
        _set(w, T_INT, k, v)
    _set(w, T_INT, I_LEVEL, int(who.get("level") or 1))
    if creature_type:
        _set(w, T_INT, I_CREATURE_TYPE, int(creature_type))
    if who.get("talk", True):
        _set(w, T_INT, I_USEABLE, USE_REMOTE)
    for k, v in STOCK_FLOATS:
        _set(w, T_FLOAT, k, v)
    _set(w, T_BOOL, B_STUCK, True)
    if not who.get("attackable"):
        _set(w, T_BOOL, B_ATTACKABLE, False)
    if who.get("give"):
        _set(w, T_BOOL, B_ALLOWGIVE, True)
    _set(w, T_STRING, S_NAME, name)
    _set(w, T_STRING, S_TEMPLATE, TEMPLATE_WORD)
    if look_rows is None and race.get("creature"):      # not from character creation (core.npcanekshay)
        from core import npcanekshay
        look_rows = npcanekshay.rows(sex, face, stock)
    elif look_rows is None:
        look_rows = rows(race, sex, face)
    for table, k, v in list(look_rows) + list(look_file):
        _set(w, table, k, v)
    if stock is not None:
        icon = next((r.get("value") for r in stock.rows(T_DID) if r.get("type") == D_ICON), None)
        if icon:
            _set(w, T_DID, D_ICON, icon)
        for table in STAT_TABLES:
            got = [{k: v for k, v in r.items() if k != "_comment"} for r in stock.rows(table)]
            for r in got:
                r["object_Id"] = w.class_id
            if got:
                w.tables[table] = copy.deepcopy(got)
    if outfit:
        # each row as given: the writer puts the weenie's own WCID on every row it writes
        w.tables["weenie_properties_create_list"] = [dict(r) for r in outfit]
    return give_pack(w)


# ---- saving ----------------------------------------------------------------------------
class NpcError(Exception):
    """Why an NPC was not saved, in words for the panel."""


def where_to(projects):
    """(the current project, the folder a new NPC goes into, '') or (None, None, why
    not): no project, or one with no folder or no WCID range."""
    from core import projectfolders
    from core.projects import NO_PROJECT, NPCS
    project = projects.current_project() if projects is not None else None
    if project is None:
        return None, None, NO_PROJECT + ": the NPC is saved into its NPCs folder under its next free WCID."
    if not project.folders or not project.ranges:
        need = " and ".join(w for w, have in (("a folder", project.folders), ("a WCID range", project.ranges))
                            if not have)
        return None, None, f"Project {project.name} needs {need}: give it one in the Project panel."
    return project, projectfolders.folder_for(project, projectfolders.WEENIES, NPCS), ""


def files_named(folder):
    """The WCIDs some file in `folder` is named for (a missing folder has none): a file
    there under a number, weenie or not, is never written over, so that number is passed by."""
    import os
    from core.weenie.identity import wcid_in_filename
    try:
        names = os.listdir(folder) if folder else []
    except OSError:
        names = []
    return {w for w in (wcid_in_filename(n) for n in names) if w is not None}


def next_wcid(projects, taken=()):
    """The WCID a new NPC of the current project would take - as Save would take it, a
    file named for a number in the NPCs folder passing that number by - or None."""
    from core.projects import NPCS
    project, folder, _why = where_to(projects)
    if project is None:
        return None
    try:
        return projects.next_free(project.name, set(taken) | files_named(folder), NPCS)
    except Exception:                  # noqa: BLE001 - shown as no number
        return None


# a WCID typed by hand in an NPC's WCID box: warned of beside it,
# never refused; these three and no others (his), and the recipe-alias line after them
WARN_OUTSIDE = "{wcid} is outside project {name}'s ranges ({ranges})."
WARN_PROJECT = "{wcid} is already used by {files} in project {name}."
WARN_BASE = "{wcid} is already Base ACE's {what}."


def wcid_warnings(projects, wcid, own=None):
    """[sentence] for a WCID typed by hand for an NPC: outside the current project's
    ranges; already used by a weenie of the current project (its file `own`, once saved, left out);
    already one of Base ACE's (the shipped names, else the Base ACE library). Never a refusal."""
    import os
    from core.projects import norm
    from core.projects import alias_warning
    out = []
    project = projects.current_project() if projects is not None else None
    alias = alias_warning(wcid) if wcid else ""
    if project is None or not wcid:
        return [alias] if alias else out
    if project.ranges and not project.holds(wcid):
        out.append(WARN_OUTSIDE.format(wcid=wcid, name=project.name,
                                       ranges="; ".join(r.text() for r in project.ranges)))
    mine = norm(own) if own else None
    files = [i.found.path for i in projects.who_has(wcid)
             if i.project == project.name and norm(i.found.path) != mine]
    if files:
        shown = ", ".join(f'"{os.path.basename(p)}"' for p in files[:3])
        out.append(WARN_PROJECT.format(wcid=wcid, files=shown + (f" and {len(files) - 3} more" if len(files) > 3
                                                                   else ""), name=project.name))
    stock = projects.stock_name(wcid) if hasattr(projects, "stock_name") else None
    if stock is None:
        from core import baseace
        lib = baseace.library()
        try:
            stock = "" if lib is not None and lib.data("weenies", wcid) is not None else None
        except Exception:   # noqa: BLE001 - not there
            stock = None
    if stock is not None:
        out.append(WARN_BASE.format(wcid=wcid, what=f'"{stock}"' if stock else "weenie"))
    return out + [alias] if alias else out


def save_new(projects, make, lookups=None, taken=(), plans=None, wcid=None):
    """Write a new NPC into the current project's NPCs folder under its next free WCID:
    `make(wcid)` gives the Weenie. A `wcid` given is one typed by hand in the WCID box: written under that number and no other, warned of beside the box but
    never refused here - except where its file name is already there, which is never
    written over. The next free number is worked out again here, at the
    moment of Save, from the files on disk: every folder of the project is read again
    first (`Projects.reread`; the folder index's cache opens only files changed since),
    so a number another panel wrote since the panel showed it is never written a second
    time - `taken_note` says so. Written as ACE writes weenies
    (WeenieWriter) only when it reads back to the same bytes; never over a file - a file
    already there under the number offered (one the project's scan did not take for a
    weenie) passes the number by. Every panel is told of the file (`Projects.wrote`).
    Returns (path, WCID, project's name); raises NpcError with the reason."""
    import os
    from core import emotefiles, projectfolders
    from core import projects as P
    from core.weenie.identity import filename_for
    from core.weenie.sqlread import parse
    from core.weenie.sqlwrite import WeenieWriter
    project, folder, why = where_to(projects)
    if project is None:
        raise NpcError(why)
    if folder is None:
        raise NpcError(f"Project {project.name} has no folder yet: assign one in the Project panel.")
    if hasattr(projects, "reread"):
        projects.reread(project.name)
    taken = set(taken)
    typed = int(wcid) if wcid else None
    for _try in range(1000):
        if typed is not None:
            wcid = typed
            w = make(wcid)
            if not w.name.strip():
                raise NpcError("Give the NPC a name in the Name box over the 3D view first.")
            path = os.path.join(folder, filename_for(wcid, w.name))
            if os.path.exists(path):
                raise NpcError(f"Not saved: {os.path.basename(path)} is already in {folder}, and a file is "
                               "never written over: type another WCID, or clear the box for the next free one.")
            break
        wcid = projects.next_free(project.name, taken, P.NPCS)
        if wcid is None:
            raise NpcError(f"Project {project.name}'s WCID ranges are full for NPCs.")
        w = make(wcid)
        if not w.name.strip():
            raise NpcError("Give the NPC a name in the Name box over the 3D view first.")
        path = os.path.join(folder, filename_for(wcid, w.name))
        if not os.path.exists(path):
            break
        taken.add(wcid)               # a file the scan did not count as a weenie: never written over
    else:
        raise NpcError(f"Not saved: no free file name in {folder}.")
    text = WeenieWriter(lookups, strict=False).write(w)
    if WeenieWriter(lookups, strict=False).write(parse(text)) != text:
        raise NpcError("Not saved: the weenie would not read back the same (a fault in the toolkit).")
    made = not os.path.isdir(folder)
    try:
        projectfolders.make_folder(folder)
        # its EmoteScript copy with it, or neither (core/emotefiles.py)
        p = emotefiles.write_pair(path, text, "", w.emotes, exclusive=True)
        if plans is not None:
            plans.append(p)                  # what became of its .es, for the panel's line
    except OSError as err:
        if made:
            projectfolders.unmake([folder])
        raise NpcError(f"Not saved: {err.strerror or err}") from err
    projects.wrote(path)
    return path, wcid, project.name


def save_again(projects, path, wcid, make, lookups=None, plans=None):
    """Write an NPC already saved by `save_new` over its own file `path`, under its own `wcid`.
    Written as ACE writes weenies, only when it reads back to the same bytes, as `save_new`;
    the file is replaced whole, so a half-written one is never left. Every panel is told of
    the file. `plans`, a list, is given the `emotefiles.Plan` of each `.es` copy (what became of it).
    Returns (path, WCID, project's name); raises NpcError with the reason,
    including when the file is no longer there (it is not made again under its old number:
    "Save as…" is the way then)."""
    import os
    from core import emotefiles
    from core.weenie.sqlread import parse
    from core.weenie.sqlwrite import WeenieWriter
    project, _folder, why = where_to(projects)
    if project is None:
        raise NpcError(why)
    if not os.path.isfile(path):
        raise NpcError(f"Not saved: {os.path.basename(path)} is not there any more. \"Save as…\" writes it "
                       f"again under the next free WCID.")
    w = make(wcid)
    if not w.name.strip():
        raise NpcError("Give the NPC a name in the Name box over the 3D view first.")
    text = WeenieWriter(lookups, strict=False).write(w)
    if WeenieWriter(lookups, strict=False).write(parse(text)) != text:
        raise NpcError("Not saved: the weenie would not read back the same (a fault in the toolkit).")
    try:
        p = emotefiles.write_pair(path, text, "", w.emotes)   # an edited .es is kept, never written over
        if plans is not None:
            plans.append(p)
    except OSError as err:
        raise NpcError(f"Not saved: {err.strerror or err}") from err
    projects.wrote(path)
    return path, wcid, project.name


def taken_note(projects, shown, wcid):
    """'' when Save wrote the number the panel showed; else why it did not, as the Weenie
    panel's "Check the WCID" words a number already used (`core.projects.check_wcid`),
    and the number written instead."""
    import os
    if not shown or shown == wcid:
        return ""
    others = [i.found.path for i in projects.who_has(shown)]
    if others:
        def one(path):
            p, _f = projects.project_of(path)
            return f'"{os.path.basename(path)}" ({"project " + p.name if p else "in no project"})'
        more = f" and {len(others) - 3} more" if len(others) > 3 else ""
        why = (f"WCID {shown} is already used by {', '.join(one(x) for x in others[:3])}{more}: the server "
               "keeps only one of two files with the same number")
    elif shown in files_named(where_to(projects)[1]):
        why = f"a file named for WCID {shown} is already in the project's NPCs folder"
    else:
        why = f"WCID {shown} is no longer free in the project's ranges"
    return f"{why}, so this NPC was saved as WCID {wcid}, the next free."


# ---- pictures for the face's grids ------------------------------------------------------
# What a grid shows, read on the panel's worker from a core.dat.scenes.Builder opened on
# the dat: an eye, nose or mouth strip as its own texture (the strip's first change's new
# picture, the one ACE sends: SexCG.cs:33-74) in the face's colours; a head or hair style
# as a small 3D scene, drawn on the window thread by core.view3d.Thumbnailer.
EYE_STRIPS, NOSE_STRIPS, MOUTH_STRIPS, HEADS = "eyes", "noses", "mouths", "heads"


def strip_textures(sex, face):
    """{kind: [the 0x05 texture each strip shows, or 0]} for the eye, nose and mouth
    grids: an eye strip's bald picture when the face's hair style is bald, as ACE pairs
    them (Creature.cs:233-236)."""
    bald = _bald(sex, face)
    return {EYE_STRIPS: [((e["first_bald"] if bald else e["first"]) or (0, 0))[1] for e in sex["eyes"]],
            NOSE_STRIPS: [(f["first"] or (0, 0))[1] for f in sex["noses"]],
            MOUTH_STRIPS: [(f["first"] or (0, 0))[1] for f in sex["mouths"]]}


def strip_rgba(builder, texture_id, layers, base):
    """(width, height, RGBA bytes) of a SurfaceTexture's picture as it shows on this
    face - a paletted picture naming the body's base palette drawn through it with the
    face's SubPalettes laid over (core.dat.dress) - or None when it cannot be drawn."""
    from core.dat import texture
    if not texture_id or builder.resolver is None:
        return None
    pic, lib = builder.resolver.picture_of(texture_id)
    if not pic:
        return None
    try:
        tex = lib.texture_of(pic)
        if tex.is_jpeg:
            return None
        colours = None
        if tex.fmt in texture.NEEDS_PALETTE:
            own = tex.palette_id
            colours = builder.recolourer(layers, base)(own) or builder.lib.palette(own)
        return tex.width, tex.height, texture.to_rgba(tex, colours)
    except texture.TextureError:
        return None


def head_request(race, sex, face, style):
    """A build request for a hair style's thumbnail, in the face's skin and hair
    colours: the head model alone, its texture changes keyed to part 0 (a style of one
    part, as `look` sends it); the whole body for a style of several parts (a Gear
    Knight's body style). The eye, nose and mouth swaps are left off, so picking eyes
    does not draw every head again."""
    f = dict(face, style=style)
    lk = look(race, sex, f)
    st = sex["styles"][style]
    if len(st["parts"]) > 1:
        lk["textures"] = {(p, old): new for p, old, new in st["textures"]}
        return dict(lk, number=0, highres=False)
    gfx = lk["models"].get(HEAD_PART) or (st["parts"][0][1] if st["parts"] else 0)
    by_model = f["head_by"] == BY_MODEL and head_by_model_ok(race, sex, style)
    tex = {} if by_model else {(0, old): new for p, old, new in st["textures"] if p == HEAD_PART}
    return {"number": 0, "highres": False, "gfx": gfx, "layers": lk["layers"], "base": lk["base"],
            "textures": tex}
