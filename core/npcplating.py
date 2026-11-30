"""A Gear Knight NPC's plating and head: another race's head on a Gear Knight body
(a "donor head"), and a texture of its own for each plating piece, both saved in the
NPC's look file - the clothing mod's JSON, the same one file as split colour bands
(core.npcsplit). No Qt: the NPC Builder (panels/npcbuilder) shows and edits what is
here.

The Gear Knight Creator's extras (reference/Gear Knight Creator v15.html: its "Head"
choice and its per-part body styles and texture library), as the coordinator set them
out, Nov 19. Decided by Plating only through the clothing mod's JSON, never
texture rows on the weenie; a head is set by its head model (DID 18), never a style
number.

**What ACE does** (ACEmulator/ACE @ aadedb3, Source/ACE.Server/WorldObjects/):

    WorldObject_Networking.cs:984-985  HeadObject (DID 18) with no Hairstyle (int 9012)
        puts that model on part 0x10, unless the HeritageGroup is Gearknight
    WorldObject_Networking.cs:986-1004 else Hairstyle, HeritageGroup and Gender apply
        CharGen's whole style: its texture and part changes
    Creature_Networking.cs:239-240, WorldObject_Networking.cs:906-976  with nothing worn
        that covers a part, the NPC's own ClothingBase (DID 7) is applied when it has an
        effect for the NPC's exact Setup: every CloObjectEffect adds its part's ModelId
        and its CloTextureEffects, old -> new, for that part (:927-933), after the face
        (:914, AddBaseModelData)
    Creature.cs:181                    PaletteBase is set to the heritage and sex's own
        at every spawn

**A donor head.** The Gear Knight sex's Setup and tables stay; the NPC gets the donor
race's HeritageGroup and Gender, so the server takes it for that race: no Hairstyle, its
head as HeadObject (DID 18) on part 0x10, the donor's face DIDs 9-17, the donor sex's
PaletteBase (which the server would set anyway, Creature.cs:181). Its CreatureType stays
the Gear Knight's. With no Hairstyle no body style is sent, so the plating is the
Setup's own, its base texture: a body style is then given as texture swaps in the look
file, part by part, as any other plating texture is.

**Plating textures.** The plating parts are the Gear Knight Setup's parts below the head
(0-15, ACE's names, core.dat.slots) whose model shows a texture (`plating_of`, read by
the worker); that texture is the part's base, the one every body style swaps
(GK_BASE_TEX in the Creator, 0x05002F81). Each part takes its texture from the body
style (the Face step's, or the Plating step's with a donor head), another body style, or
any SurfaceTexture. When any part has one of its own, or the head is a donor, the
Creator's way is followed: Hairstyle is written 0 on a Gear Knight heritage (omitted
with a donor), so the plating starts on its base texture, and every part's texture that
is not its base goes into the look file as a CloTextureEffect (base -> new) on its own
part, with the Setup's own model for that part as its ModelId. With neither, nothing is
changed: the body style is the Hairstyle number, as before.
"""
from core import npc
from core.dat import slots

DONOR_RACES = (1, 2, 3, 4, 9)      # the Creator's heads: Aluvian, Gharu'ndim, Sho, Viamontian, Empyrean
STYLE, TEXTURE = "style", "texture"
TEXTURES = "plating textures"      # the worker's picture kind for the Plating step's textures
# what a texture's picture is, as the worker reads it: drawn through the body's palette,
# through a palette of its own, or not paletted at all - true colour (OWN) or DXT, the
# Gear Knight Creator's four classes (its LIBCLASS: c, o, t and d), shown as the Plating
# step's tags
CHARACTER, OTHER, OWN, DXT = "character", "other", "own", "dxt"


def plating_of(parts, textures_of):
    """[(part, model, base texture)]: the Setup's parts below the head (slots.NAMES but
    16) whose model shows a texture, each with the first texture its surfaces show.
    `parts` is the Setup's part models, `textures_of(model)` its textures in surface
    order."""
    out = []
    for part, model in enumerate(parts[:slots.BODY - 1]):
        tex = [t for t in (textures_of(model) or ()) if t]
        if tex:
            out.append((part, model, tex[0]))
    return out


def part_name(part):
    """A plating part in words: ACE's name, capitalised ("Left upper leg")."""
    name = slots.NAMES.get(part, f"part {part}")
    return name[:1].upper() + name[1:]


def gear(race):
    return bool(race) and race.get("id") == npc.GEARKNIGHT


def donors(cat):
    """[(heritage, name)]: the races whose head a Gear Knight can wear, the Creator's,
    those the dat has with a head model in some style."""
    out = []
    for hid in DONOR_RACES:
        r = (cat or {}).get(hid)
        if r and any(st["head"] for s in r["sexes"].values() for st in s["styles"]):
            out.append((hid, r["name"]))
    return out


def donor_sex(race, sex_id):
    """The donor race's sex for a Gear Knight of `sex_id`: the same, else its first."""
    sexes = race["sexes"]
    return sexes.get(sex_id) or next(iter(sexes.values()))


def donor_face(race, sex, body, scale, keep=None):
    """A face of the donor race on the Gear Knight's body (Setup) at its size: every
    part chosen, the first of each; `keep` a face whose palettes picked by hand stay."""
    f = dict(npc.default_face(race, sex), body=body, scale=scale)
    if keep:
        f["any"] = dict(keep.get("any") or {})
    return npc.fit(race, sex, f)


def empty():
    """The plating as a new face starts it: a Gear Knight head, no part its own."""
    return {"donor": None, "style": 0, "parts": {}}


def custom(plate):
    """Whether the Creator's way is followed: a donor head, or a part of its own."""
    return bool(plate and (plate.get("donor") or plate.get("parts")))


def body_style(plate, face):
    """The body style the plating takes where a part has none of its own: the Face
    tab's, or the Plating step's with a donor head."""
    return plate.get("style", 0) if plate.get("donor") else face.get("style", 0)


def roll_style(sex, plate, face, rng):
    """(plate, face) with a random body style (the Look tab's Roll, "body style"): the
    face's own style number with the Gear Knight's head, the plate's with a donor's; the
    rest of each as it was."""
    if plate.get("donor"):
        n = len(sex.get("styles") or ())
        return dict(plate, style=rng.randrange(n) if n else 0), face
    allowed = npc.styles_for(sex, face["body"]) if sex.get("styles") else [0]
    return plate, dict(face, style=rng.choice(allowed))


def roll_parts(sex, plate, rng):
    """The plate with a random body style on each plating part (the Look tab's Roll,
    "plating textures"; the brief's "a random style per part"), the head and its body
    style as they were."""
    n = len(sex.get("styles") or ())
    if not n:
        return plate
    return dict(plate, parts={p: (STYLE, rng.randrange(n)) for p, _m, _b in sex.get("plating") or ()})


def style_new(sex, style, part, base):
    """The texture a body style puts on a part in place of its base, or None."""
    styles = sex.get("styles") or []
    if not 0 <= style < len(styles):
        return None
    return next((new for p, old, new in styles[style]["textures"] if p == part and old == base), None)


def source_of(plate, part, face):
    """(STYLE, style) or (TEXTURE, texture): where a part's texture comes from."""
    return (plate.get("parts") or {}).get(part) or (STYLE, body_style(plate, face))


def texture_of(sex, plate, face, part, base):
    """The texture a part shows: its source's."""
    kind, value = source_of(plate, part, face)
    if kind == TEXTURE:
        return value
    return style_new(sex, value, part, base) or base


def swaps(sex, plate, face):
    """{(part, base): new}: the look file's CloTextureEffects, one a plating part whose
    texture is not its base; none when the Creator's way is not followed."""
    if not custom(plate):
        return {}
    out = {}
    for part, _model, base in sex.get("plating") or ():
        new = texture_of(sex, plate, face, part, base)
        if new and new != base:
            out[(part, base)] = new
    return out


def models(sex, textures):
    """{part: the Setup's own model}: the ModelId of each part the look file swaps."""
    own = {part: model for part, model, _b in sex.get("plating") or ()}
    return {part: own[part] for part, _old in textures if part in own}


def look(race, sex, frace, fsex, face, plate, tex=None):
    """What the server sends for this face and plating, as core.npc.look gives it:
    a donor's face on the Gear Knight body, or the Gear Knight's body style 0 when the
    Creator's way is followed (Hairstyle 0), then the look file's swaps over it -
    `tex`, or `swaps` when not given (the panel gives none while clothes are worn: the
    server then never reads the look file)."""
    if frace is not race:
        lk = npc.look(frace, fsex, face)
    elif custom(plate) and gear(race):
        lk = npc.look(race, sex, dict(face, style=0))
    else:
        return npc.look(race, sex, face)
    tex = swaps(sex, plate, face) if tex is None else tex
    lk["models"] = {**lk["models"], **models(sex, tex)}
    lk["textures"] = {**lk["textures"], **tex}
    return lk


GK_TABLES = (npc.D_MOTION, npc.D_SOUND, npc.D_COMBAT, npc.D_PHYSICS)


def rows(race, sex, frace, fsex, face, plate):
    """The rows for this face and plating: a donor's (its HeritageGroup, Gender and face,
    no Hairstyle) with the Gear Knight sex's tables, or the Gear Knight's own with
    Hairstyle 0 when the Creator's way is followed."""
    if frace is not race:
        out = [r for r in npc.rows(frace, fsex, face)
               if not (r[0] == npc.T_DID and r[1] in GK_TABLES) and not (r[0] == npc.T_INT and r[1] == npc.I_HAIRSTYLE)]
        mine = {npc.D_MOTION: sex["motion"], npc.D_SOUND: sex["sound"], npc.D_COMBAT: sex["combat"],
                npc.D_PHYSICS: sex["physics"]}
        dids = sorted([(r[1], r[2]) for r in out if r[0] == npc.T_DID] + [(k, v) for k, v in mine.items() if v])
        return [r for r in out if r[0] != npc.T_DID] + [(npc.T_DID, k, v) for k, v in dids]
    out = npc.rows(race, sex, face)
    if custom(plate) and gear(race):
        out = [(t, k, 0) if (t, k) == (npc.T_INT, npc.I_HAIRSTYLE) else (t, k, v) for t, k, v in out]
    return out


def texture_picture(builder, texture_id, layers, base):
    """((width, height, RGBA bytes) or None, kind) of a SurfaceTexture as it would show
    on this body: drawn through the body's palette with its SubPalettes over it when it
    names that palette (CHARACTER: it follows the Gear, Body Style and Trim colours),
    in its own palette (OTHER) or its own colours otherwise (DXT when it is DXT, else OWN:
    true colour, or a raw JPEG); (None, None) when it cannot be read."""
    from core.dat import texture
    if not texture_id or builder.resolver is None:
        return None, None
    pic, lib = builder.resolver.picture_of(texture_id)
    if not pic:
        return None, None
    try:
        tex = lib.texture_of(pic)
        if tex.is_jpeg:
            return None, OWN
        colours, kind = None, DXT if tex.fmt in (texture.DXT1, texture.DXT3, texture.DXT5) else OWN
        if tex.fmt in texture.NEEDS_PALETTE:
            own = tex.palette_id
            kind = CHARACTER if own == base else OTHER
            colours = builder.recolourer(layers, base)(own) or builder.lib.palette(own)
        return (tex.width, tex.height, texture.to_rgba(tex, colours)), kind
    except texture.TextureError:
        return None, None


HEAD_PART = 16                     # the head's part (core.dat.slots)


def split_counts(builder, look, parts):
    """({palette index: pixels} over the plating, the same over the head) of a look
    (core.npc.look's, or `look` here): each part's model (the look's, else its Setup's)
    and the textures its surfaces show, the look's swaps applied, each texture counted
    once. Only a paletted texture drawn through the body's own palette (the look's
    "base") counts: the others do not take the band's colours. For the Colours step's
    split of a Gear Knight's band (core.npcsplit.measure)."""
    from core.dat import texture
    res = builder.resolver
    if res is None:
        return {}, {}
    setup = res.setup(look["setup"])
    if setup is None:
        return {}, {}
    swaps = look.get("textures") or {}
    seen, out = set(), ({}, {})
    for which, group in ((0, list(parts)), (1, [HEAD_PART])):
        for part in group:
            model = (look.get("models") or {}).get(part) or (setup.parts[part] if part < len(setup.parts) else 0)
            for sid in res.surfaces_of(model) or ():
                srf = res.surface(sid)
                tid = srf.texture if srf is not None else 0
                tid = swaps.get((part, tid), tid)
                if not tid or (which, tid) in seen:
                    continue
                seen.add((which, tid))
                pic, lib = res.picture_of(tid)
                if not pic:
                    continue
                try:
                    tex = lib.texture_of(pic)
                except texture.TextureError:
                    continue
                if tex.is_jpeg or tex.fmt not in texture.NEEDS_PALETTE or tex.palette_id != look.get("base"):
                    continue
                for i, k in texture.index_counts(tex).items():
                    out[which][i] = out[which].get(i, 0) + k
    return out
