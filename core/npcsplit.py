"""A split colour band on an NPC: the skin's, hair's or eyes' colours cut into pieces,
each piece given a palette of its own, saved as a ClothingBase of the NPC's own in the
CustomClothingBase mod's JSON. No Qt: the NPC Builder (panels/npcbuilder) shows and
edits what is here.

Stage 3 of the Gear Knight Creator's extras: GK3 "as many as fit" - a
band splits into as many pieces as fit, in steps of 8, as the Appearance editor's
pieces do; GK2 a piece takes a palette set or a single palette; GK5 every race; GK1
clothes and a split cannot both apply, so each greys the other.

**How a split reaches the client, and why it keeps the face** (ACEmulator/ACE @ aadedb3 at
`aadedb3`, Source/ACE.Server/WorldObjects/):

    Creature.cs:94-95, 148-261      GenerateNewFace, each spawn, fills only the face
        properties (DIDs 9-18) the weenie lacks. The builder writes the face as those
        DIDs (core.npc.rows), never as texture, palette or anim-part rows.
    Creature_Networking.cs:35-40    a Creature's ObjDesc starts with AddBaseModelData:
        the face, from those DIDs
    Creature_Networking.cs:126-141  with nothing worn, any texture, palette or
        anim-part row of the weenie's own is copied in and returned at once - the
        ClothingBase is then never read. The builder writes none.
    Creature_Networking.cs:152-221  what is worn in a clothing, armour or cloak slot
        covers parts (`coverage`) from its own ClothingBase
    Creature_Networking.cs:239-240  `coverage.Count == 0 && ClothingBase.HasValue`:
        only then WorldObject.CalculateObjDesc, the NPC's own ClothingBase (DID 7). So
        clothes that cover anything and a split cannot both show (GK1).
    WorldObject_Networking.cs:906-976  that path: AddBaseModelData first (:914, the
        face again: head, hair palette 0x18/0x8, PaletteBase, skin 0x0/0x18, eyes
        0x20/0x8, the eye, nose and mouth swaps, :978-1037), then the ClothingBase -
        only if it has an effect for the NPC's own Setup, exactly (:923; not the base
        heritage's a Creature falls back to for clothes); its parts and texture swaps
        (:927-933; a split's effect has none, so the face's head and swaps stand); its
        SubPalettes only when the weenie has a Shade or a PaletteTemplate (:940), from
        the PaletteTemplate's sub-palette effect or the first (:942-951), each set's
        palette at the Shade (:958-962), offset and length divided by 8 (:966-967). The
        effect's icon replaces the weenie's when it is not 0 (:953-954): 0 here.

So the split's SubPalettes are added **after** the face's skin, hair and eye palettes,
and where they overlap, the split's are the later ones. The client copies each
SubPalette over the palette in order (the 3D view does the same, core.dat.dress.
compose, as the Gear Knight Creator does: "the same order the client sees"), so a
piece given a palette shows it, and a piece given none shows the face's own colour.
The client itself is not ACE's source: that a later SubPalette wins is the Gear Knight
Creator's, whose split is right in game, and not tried from here.

**The mod's JSON** (reference/CustomClothingBase-main): the ClothingBase is new, an id
the dat lacks above 0x10000000, which the mod starts as an empty table and merges the
file over (core.dat.modjson); a palette (0x04) where a set is expected is a set of that
one palette (PatchClass.cs:112-128), so a piece's single palette is written as its
PaletteSet. Ranges are written in colours, as ACE reads them before dividing by 8.

**What is written on the weenie**: ClothingBase (DID 7) and Shade (float 12) - a Shade
always, 0 when no piece's set has more than one palette, since without a Shade or a
PaletteTemplate no SubPalette is sent (:940); no PaletteTemplate (the effect is keyed 0,
which ACE takes as the first anyway). A split with no piece given a colour writes
nothing.
"""
from core import npc
from core.dat import dress, tailor

STEP = 8                                      # a cut falls on a multiple of 8 (ACE divides by 8)
BANDS = {npc.SKIN: dress.SKIN, npc.HAIR: dress.HAIR, npc.EYECOLOUR: dress.EYES}
ORDER = (npc.SKIN, npc.HAIR, npc.EYECOLOUR)
SHADE = 12                                    # PropertyFloat.Shade
CLOTHING_BASE = 7                             # PropertyDataId.ClothingBase


def whole(part):
    """A band not yet cut: one piece over all of it, the band's own colour."""
    o, n = BANDS[part]
    return [(o, n, 0)]


def cuts(piece):
    """Where a piece can be cut: each multiple of 8 strictly inside it."""
    o, n, _c = piece
    return list(range(o + STEP, o + n, STEP))


def cut(pieces, k, at):
    """The pieces with piece k cut at colour `at` (a multiple of 8 inside it): both
    halves keep its colour. Anything else leaves them as they were."""
    o, n, c = pieces[k]
    if at not in cuts(pieces[k]):
        return list(pieces)
    return list(pieces[:k]) + [(o, at - o, c), (at, o + n - at, c)] + list(pieces[k + 1:])


def middle(piece):
    """Where "Cut this piece in two" cuts a piece: the multiple of 8 nearest its middle
    (the Gear Knight Creator's starting boundary for a whole band: skin 96, hair 224,
    eyes 288), or None when it is too small to cut."""
    options = cuts(piece)
    if not options:
        return None
    o, n, _c = piece
    return min(options, key=lambda at: (abs(2 * at - (2 * o + n)), at))


# ---- a Gear Knight's band: which of its colours the plating takes, which the face ------
PLATING, FACE = "plating", "face"


def measure(plating, face, band):
    """Where a band's colours fall between a Gear Knight's plating and its face (the
    Creator's measure, done here from the dat open): `plating` and `face` are {palette
    index: pixels} over the textures each shows that follow the body's colours, `band`
    (first colour, count). None when either has no pixel in the band; else {"band",
    "p" and "f" (pixels at each colour of the band), "plating" and "face" (their totals),
    "low" (PLATING or FACE: which takes mostly the lower colours), "best" (the cut, any
    colour, that leaves the least of both on the wrong side, each as a share of its own
    pixels), "reachable" (the same among the multiples of 8 the server can cut at) and
    "apart" (whether any cut parts them at all: False when the two take the same colours,
    every cut then leaving a whole share on the wrong side)}."""
    o, n = band
    p = [int(plating.get(o + i, 0)) for i in range(n)]
    f = [int(face.get(o + i, 0)) for i in range(n)]
    tp, tf = sum(p), sum(f)
    if not tp or not tf:
        return None
    below_p, below_f = [0], [0]
    for i in range(n):
        below_p.append(below_p[-1] + p[i])
        below_f.append(below_f[-1] + f[i])

    def wrong(at, low):
        k = at - o
        if low == PLATING:
            return (tp - below_p[k]) / tp + below_f[k] / tf
        return below_p[k] / tp + (tf - below_f[k]) / tf
    low = min((PLATING, FACE), key=lambda lw: min(wrong(at, lw) for at in range(o + 1, o + n)))
    best = min(range(o + 1, o + n), key=lambda at: (wrong(at, low), at))
    reach = min(cuts((o, n, 0)), key=lambda at: (wrong(at, low), abs(at - best), at))
    return {"band": (o, n), "p": p, "f": f, "plating": tp, "face": tf, "low": low, "best": best,
            "reachable": reach, "apart": wrong(best, low) < 1 - 1e-9}


def mostly(m, pieces):
    """([PLATING or FACE for each piece: what it mostly colours, by the share of each's own
    pixels it holds (the plating's on a tie), None for a piece holding neither], the share
    of the plating the face's pieces take, the share of the face the plating's take)."""
    o = m["band"][0]
    words, took_p, took_f = [], 0, 0
    for po, n, _c in pieces:
        sp = sum(m["p"][po - o:po - o + n]) / m["plating"]
        sf = sum(m["f"][po - o:po - o + n]) / m["face"]
        if not sp and not sf:
            words.append(None)
        elif sp >= sf:
            words.append(PLATING)
            took_f += sf
        else:
            words.append(FACE)
            took_p += sp
    return words, took_p, took_f


REST = dress.EYES[0] + dress.EYES[1]          # 320, past the eyes' band: no colour pick reaches it


def coverage(counts, split):
    """How much of a Gear Knight's plating each colour paints - the Gear Knight Creator's
    colour coverage bar (`PATS[...].frac`, the share of a body style's texels whose palette
    index falls in each of the three bands), from the same count the split uses (`counts`
    {palette index: pixels}, core.npcplating.split_counts' plating; nothing is counted
    here). (stretches, total): a stretch per colour, or per piece while it is split, in the
    lines' order - (part, piece or None while whole, first colour, colours, pixels) - then
    one for every colour at REST and over, part None: no colour on the step covers those
    (the face's three windows end at 319, and a split's pieces lie inside them), so they
    keep the body's own palette. `total` is every pixel counted."""
    total = sum(int(v) for v in counts.values())
    out = []
    for part in ORDER:
        pieces = split.get(part)
        for k, (o, n, _c) in enumerate(pieces or whole(part)):
            px = sum(int(counts.get(i, 0)) for i in range(o, o + n))
            out.append((part, k if pieces else None, o, n, px))
    rest = sum(int(v) for i, v in counts.items() if i >= REST)
    last = max([REST] + [i + 1 for i in counts if i >= REST])
    out.append((None, None, REST, last - REST, rest))
    return out, total


def cut_room(pieces, j):
    """(lowest, highest) colour the cut between pieces j and j + 1 can move to: a step
    of 8 inside each, so neither is left empty."""
    o = pieces[j][0]
    end = pieces[j + 1][0] + pieces[j + 1][1]
    return o + STEP, end - STEP


def move(pieces, j, at):
    """The pieces with the cut between j and j + 1 moved to colour `at` (a multiple of 8
    that leaves both at least 8 colours): each keeps its colour. Anything else leaves
    them as they were."""
    if not 0 <= j < len(pieces) - 1:
        return list(pieces)
    lo, hi = cut_room(pieces, j)
    if at % STEP or not lo <= at <= hi:
        return list(pieces)
    o, _n, c = pieces[j]
    _o2, n2, c2 = pieces[j + 1]
    end = pieces[j + 1][0] + n2
    return list(pieces[:j]) + [(o, at - o, c), (at, end - at, c2)] + list(pieces[j + 2:])


def join(pieces, k):
    """Piece k joined to the next (the last to the one before): the cut between them
    undone, the lower one's colour kept."""
    if len(pieces) < 2:
        return list(pieces)
    a = k if k + 1 < len(pieces) else k - 1
    o, n, c = pieces[a]
    _o2, n2, _c2 = pieces[a + 1]
    return list(pieces[:a]) + [(o, n + n2, c)] + list(pieces[a + 2:])


def coloured(pieces, k, colour):
    """Piece k given a palette (0x04) or a palette set (0x0F); 0 for the band's own."""
    o, n, _c = pieces[k]
    return list(pieces[:k]) + [(o, n, int(colour or 0))] + list(pieces[k + 1:])


def in_use(split):
    """Whether a split gives anything a colour: {part: pieces}."""
    return any(c for part in ORDER for _o, _n, c in split.get(part) or ())


def groups(split):
    """[(palette or set, [(first colour, colours)])]: the CloSubPalettes, skin then hair
    then eyes, pieces in a row given the same colour as one."""
    out = []
    for part in ORDER:
        run = None
        for o, n, c in split.get(part) or ():
            if not c:
                run = None
                continue
            if run is not None and run[0] == c:
                run[1].append((o, n))
            else:
                run = (c, [(o, n)])
                out.append(run)
    return out


def palette_at(colour, shade, members):
    """The palette a piece's colour gives at the Shade, as ACE picks it from a set
    (PaletteSet.GetPaletteID, core.dat.dress.shade_index); a palette is itself. 0 when
    a set's members are not known yet. `members` is {set: [palettes]}."""
    if colour >> 24 == 0x04:
        return colour
    got = members.get(colour) or []
    k = dress.shade_index(len(got), shade)
    return got[k] if k is not None else 0


def needs_shade(split, members):
    """Whether some piece's set has more than one palette, so the Shade picks among them."""
    return any(c >> 24 != 0x04 and len(members.get(c) or ()) > 1 for c, _r in groups(split))


def layers(split, shade, members):
    """What the 3D view lays over the face's palettes, in the order ACE sends them:
    [(palette, first colour, colours)]."""
    out = []
    for c, ranges in groups(split):
        pid = palette_at(c, shade, members)
        if pid:
            out += [(pid, o, n) for o, n in ranges]
    return out


def shade_of(split, shade, members):
    """The Shade written: the one chosen when a set needs it, else 0."""
    return float(shade) if needs_shade(split, members) else 0.0


def cloth(cid, setup, split, models=None, textures=None):
    """The ClothingBase: an effect for the NPC's own Setup (ACE applies nothing without
    one) - with nothing on it but a Gear Knight's plating textures, when given
    (core.npcplating: {part: model}, {(part, old texture): new}), so the face's head
    and swaps stand - and one sub-palette effect, keyed 0, of the pieces given a
    colour (core.dat.tailor)."""
    return tailor.creature(cid, setup, 0, groups(split), models=models, textures=textures)


def note(name, cid, setup, base, shade):
    """The note the file carries, so the Appearance editor's Templates tab lists it
    and can put it on the server: a creature's look, its Setup and PaletteBase."""
    return tailor.Note(name, "creature", cid, None, float(shade), setup, base)


def rows(cid, shade):
    """The weenie's rows for the split: ClothingBase and Shade."""
    return [(npc.T_DID, CLOTHING_BASE, int(cid)), (npc.T_FLOAT, SHADE, float(shade))]


def file_ids(folder):
    """The ids the JSON files in a folder are named for (names only, nothing opened):
    none of them is free for a new ClothingBase."""
    import os
    out = set()
    try:
        names = os.listdir(folder) if folder else []
    except OSError:
        names = []
    for name in names:
        if name.lower().endswith(".json"):
            try:
                out.add(int(name[:-5], 16))
            except ValueError:
                pass
    return out
