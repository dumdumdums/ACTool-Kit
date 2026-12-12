"""One roll of a wielded treasure table, as ACE's server rolls it, and what a creature does with
what was rolled: the Treasure table tab's "Roll preview" in the Inspector. No Qt here.

**The roll** (`roll`) copies `ACE.Server/WorldObjects/WorldObject_Equipment.cs:50-109`
(`GenerateWieldedTreasureSets`), not the `/* Set */` comment ACE's exporter writes under a table
(`ACE.Database/SQLFormatters/SQLWriter.cs:280-405`), which reads some tables otherwise (92: Yari
top-level there, inside Tachi's level in the roll). Per level - the top, or the rows straight after a
has_Sub_Set row:

    entering a level: a fresh number in [0, 1), the running total 0, nothing given, not continued
    each row from where the walk stands:
      continues_Previous_Set: not continued -> step back one row, back to the level above;
                              continued     -> continued is cleared, the row is this level's
      the level active (the top, or its parent row was given):
        set_Start, or the total already 1 or more -> a fresh number, total 0, nothing given
        total += the row's probability (as floats, `core.weenie.treasuretables.layout` adds them)
        the number under the total and nothing given yet -> the row is given
      has_Sub_Set: the next rows are a level of their own, active only if this row was given;
                   then continued

At most one row a set is given; a set short of 1 can give nothing. The random source is passed in
(`random.Random`, seeded in a check), so a roll is reproducible there.

What a given row makes (`WorldObject_Equipment.cs:158-174`): `palette_Id` above 0 is its
PaletteTemplate, `shade` above 0 its Shade, else the item's own; `stack_Size` above 0 its stack, with
`stack_Size_Variance` above 0 a whole number from max(1, round(stack x (1 - variance))) to stack, both
included (`core.weenie.treasuretables.stack_range`).

**Row order is not settled.** ACE reads a table's rows with no ORDER BY
(`ACE.Database/WorldDatabaseWithEntityCache.cs:1104-1107`), so the order MySQL hands them back is the
order they roll in. That is not ACE's code. This rolls them in the file's order, and the tab says so.

**What the creature puts on** (`dressing`): everything rolled goes into its pack first
(`Creature_Equipment.cs:756-767`), then `EquipInventoryItems` (`Monster_Inventory.cs:323-345`) wields
what it selects - the same code as a create list's Wield rows, worked out in `core.npcclothes.put_on`
(underwear, a cloak, then outerwear by body area; one item per place, `Creature_Equipment.cs:284-324`).
Items with no ValidLocations stay in the pack (`Monster_Inventory.cs:331-332`). Weapons and shields
are held: the server holds one weapon (or a dual-wield pair) and one shield unless the weapon is
ranged (`Monster_Inventory.cs:27-29, 169-196, 247-255, 283-293`); which one of several is not
worked out here, and how the client draws a held thing is not settled, so none is drawn. An NPC may
also hold an item with a Selectable ValidLocation (`:169-196`); whether a creature counts as one is
not worked out here.

**What shows**: clothing and armour change the look only where the item's ClothingBase has a look
for the wearer's Setup (`Creature_Networking.cs:152-221`); that is read from the dat on the 3D view's
worker (`core.dat.scenes.Builder.look_request`, "unshown"), never here.
"""
from dataclasses import dataclass

from core import npcclothes as NC
from core.weenie.treasure import _f
from core.weenie.treasuretables import stack_range

TOWN_CRIER = 5772               # Base ACE's towncrieraluvianfemale: Setup 0x0200004E, WeenieType Creature

# a rolled item's state, beside the npcclothes words
MISSING, NO_PLACE = "missing", "no place"


@dataclass
class Rolled:
    """One row given by a roll: its place among the table's rows, the row, the item's stack (None:
    the weenie's own), PaletteTemplate and Shade from the row (None: the weenie's own)."""
    index: int
    row: object
    stack: object = None
    template: object = None
    shade: object = None

    @property
    def wcid(self):
        return self.row.wcid


def roll(rows, rng):
    """[Rolled] of one roll of a wielded table's rows, in the order given. `rng` is a
    `random.Random` (its `random()` and `randint(a, b)`, both ends included)."""
    given, pos = [], [0]

    def level(active):
        number, total, rolled, continued = rng.random(), 0.0, False, False
        while pos[0] < len(rows):
            r = rows[pos[0]]
            if r.continues:
                if not continued:
                    pos[0] -= 1
                    return
                continued = False
            skip_next = True
            if active:
                if r.set_start or total >= 1.0:
                    number, total, rolled = rng.random(), 0.0, False
                total = _f(total + _f(r.probability))
                if number < total and not rolled:
                    given.append(_made(pos[0], r, rng))
                    rolled, skip_next = True, False
            if r.has_sub:
                pos[0] += 1
                level(not skip_next)
                continued = True
            pos[0] += 1

    level(True)
    return given


def _made(index, r, rng):
    span = stack_range(r.stack, r.variance)
    stack = None if span is None else rng.randint(*span)
    return Rolled(index, r, stack, r.palette if r.palette > 0 else None, r.shade if r.shade > 0 else None)


def facts(wcid, text_of):
    """(Wearable or None, state): the item's facts from its weenie's text (`text_of(wcid)`, bytes or
    None). State MISSING when no text is found, NO_PLACE when it has no place to be worn or held, ""
    otherwise."""
    raw = text_of(wcid)
    if not raw:
        return None, MISSING
    w = NC.wearable_of(raw)
    return (w, "") if w is not None else (None, NO_PLACE)


@dataclass
class Outcome:
    """What a creature does with a roll: `lines` [(Rolled, status, words)] in roll order, status one
    of npcclothes' WORN, HELD, NOT_WORN, NOT_CLOTHING, or MISSING / NO_PLACE; `worn` [(Rolled,
    ClothingBase, PaletteTemplate, Shade)] in the order they dress the body, what the 3D view puts on."""
    lines: list
    worn: list


def dressing(rolled, items):
    """The Outcome for a roll. `items` {WCID: (Wearable or None, state)} (`facts`)."""
    rows = [{"weenie_Class_Id": r.wcid} for r in rolled]
    known = {w: f[0] for w, f in items.items() if f[0] is not None}
    status, worn_at = NC.put_on(rows, known)
    held = [i for i, s in enumerate(status) if s[0] == NC.HELD]
    lines = []
    for i, r in enumerate(rolled):
        w, state = items.get(r.wcid, (None, MISSING))
        if state == MISSING:
            lines.append((r, MISSING, "not in Base ACE or the current project: what it is cannot be read here"))
        elif state == NO_PLACE:
            lines.append((r, NO_PLACE, "not put on: it has no place to be worn or held (ValidLocations), "
                                       "so it stays in the pack"))
        elif status[i][0] == NC.HELD:
            words = f"held ({NC.place_words(w.locations)}); not drawn"
            if len(held) > 1:
                words += ("; the server holds one weapon (or a dual-wield pair) and one shield: "
                          "which of these is not worked out here")
            lines.append((r, NC.HELD, words))
        elif status[i][0] == NC.NOT_CLOTHING:
            lines.append((r, NC.NOT_CLOTHING, "not worn: not clothing or armour. An NPC may hold it; whether "
                                              "this creature would is not worked out here. Not drawn"))
        elif status[i][0] == NC.WORN and not w.cloth:
            lines.append((r, NC.WORN, status[i][1] + "; it has no ClothingBase, so it is not drawn here"))
        else:
            lines.append((r, status[i][0], status[i][1]))
    order = NC.dress_order(rows, known, worn_at)
    worn = []
    for i in order:
        w = known[rolled[i].wcid]
        if w.cloth and w.locations & (NC.MASK_CLOTHING | NC.MASK_ARMOR | NC.CLOAK):
            r = rolled[i]
            template = r.template if r.template is not None else (w.template or 0)
            shade = r.shade if r.shade is not None else (w.shade or 0.0)
            worn.append((r, w.cloth, template, shade))
    return Outcome(lines, worn)


def wearer_look(creature, worn, scale=None, words=""):
    """The 3D view's look (core.look3d.LookView.set_look) for a creature - core.weenie.appearance's
    `scan_bytes` record - wearing `worn` (Outcome.worn). Wearing nothing: its own look, as the
    Weenie panel's Look tab draws it. Wearing something: its Setup with its own part and texture
    rows, dressed in what it wears in that order (core.dat.scenes, "built")."""
    if not worn:
        return {"setup": creature.get("setup") or 0, "cloth": creature.get("clothing") or 0,
                "base": creature.get("base") or 0, "template": creature.get("template"),
                "shade": creature.get("shade"), "worn": False, "scale": scale}
    built = {"setup": creature.get("setup") or 0,
             "models": {i: m for i, m in creature.get("parts") or ()},
             "textures": {(i, o): n for i, o, n in creature.get("textures") or ()},
             "layers": [], "base": creature.get("base") or 0,
             "worn": [(cloth, template, shade) for _r, cloth, template, shade in worn]}
    return {"setup": built["setup"], "built": built, "words": words, "scale": scale}
