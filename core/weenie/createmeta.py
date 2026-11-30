"""A create list's `shade` is not always a shade.

ACE says so itself, in WorldObjectFactory.CreateNewWorldObject:

    // if treasure, this is probability instead of shade
    if (!isTreasure)
        wo.Shade = item.Shade;

So on any row whose DestinationType carries the Treasure bit, that column is the
chance the row is picked - and the rows are not independent. Creature_Equipment's
CreateListSelect rolls once and walks the list accumulating:

    var rng = Next(0.0f, 1.0f);
    foreach (var item in createList)
    {
        var useRNG = destinationType.HasFlag(Treasure) && item.Shade != 0;
        if (useRNG)
        {
            if (totalProbability >= 1.0f)          // a full set: start another
            { totalProbability = 0; rng = Next(0,1); rngSelected = false; }
            totalProbability += probability;
            if (rngSelected || rng >= totalProbability) continue;
            rngSelected = true;
        }
        results.Add(item);
    }

Three things follow, none of them visible in a column of shades:

  * the rows are **bands**, not chances. 0.05 then 0.95 is a 5% row and a 95% row,
    and only one of the two is taken.
  * a set ends when the running total reaches 1.0, and the next row starts a new
    set with a **fresh roll**. That is how retail writes two independent drops:
    0.05 / 0.95 / 0.05 / 0.95 is two 5% chances, not four rows competing.
  * a treasure row with shade exactly 0 is not rolled at all - it is always
    created. Same for any row without the Treasure bit, where the number really
    is a shade.

A set that stops short of 1.0 is not a fault: the remainder is simply the chance
that nothing in it is taken. Retail usually spells that out with a WCID 0 row,
which creates nothing when it is picked, but leaving the gap does the same job.
"""
import struct

TREASURE = 8                    # DestinationType.Treasure


def is_treasure(row):
    """Does this row's number mean a probability rather than a shade."""
    try:
        return bool(int(row.get("destination_Type") or 0) & TREASURE)
    except (TypeError, ValueError):
        return False


def rolled(row):
    """Is this row subject to the roll at all - treasure, with a non-zero chance."""
    if not is_treasure(row):
        return False
    try:
        return float(row.get("shade") or 0) != 0
    except (TypeError, ValueError):
        return False


def _single(v):
    """v as a C# float: ACE keeps Shade and adds it in single precision
    (PropertiesCreateList.cs:18; Creature_Equipment.cs:636-679), so 0.6 + 0.3 + 0.1
    comes to 1 there and to 0.9999999999999999 as a Python double."""
    return struct.unpack("f", struct.pack("f", float(v)))[0]


def sets(rows):
    """[[index, ...]] - the rolled rows grouped into the sets ACE rolls them in.

    Only rolled rows take part; everything else is created regardless and belongs
    to no set.
    """
    out, cur, total = [], [], 0.0
    for i, r in enumerate(rows):
        if not rolled(r):
            continue
        if total >= 1.0:
            out.append(cur)
            cur, total = [], 0.0
        total = _single(total + _single(r.get("shade") or 0))
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def chances(rows):
    """{index: chance 0-1} for every row, and the chance each set takes nothing.

    Returns (chances, leftovers) where leftovers is {set number: chance nothing in
    that set is picked}. A row that is always created reads as 1.0, because it is.
    """
    out, leftovers = {}, {}
    for i, r in enumerate(rows):
        if not rolled(r):
            out[i] = 1.0          # not rolled, so it is always created
    for n, group in enumerate(sets(rows)):
        total = 0.0
        for i in group:
            p = max(0.0, float(rows[i].get("shade") or 0))
            # the band is the whole of its own probability, because the roll is
            # compared against the running total rather than against each row
            out[i] = round(min(p, max(0.0, 1.0 - total)), 6)
            total += p
        leftovers[n] = round(max(0.0, 1.0 - total), 6)
    return out, leftovers


def set_of(rows, index):
    """Which set a row belongs to, or None if it is always created."""
    for n, group in enumerate(sets(rows)):
        if index in group:
            return n
    return None


def show(value):
    """A 0-1 chance as cell text: "5", "95", "" when the row is not rolled."""
    if value is None:
        return ""
    p = value * 100.0
    if abs(p - round(p)) < 1e-9:
        return str(int(round(p)))
    return f"{p:.2f}".rstrip("0").rstrip(".")


# Wield and WieldTreasure rows are made and put in the creature's pack first, and the pack
# refuses what it has no room for (Creature.cs:120-126; Creature_Equipment.cs:611-633
# GenerateWieldList -> TryAddToInventory; Container.cs:525-527: `(ItemCapacity ?? 0) <=
# count`), so a creature with no ItemsCapacity wears nothing. ACE reads it as a byte
# (WorldObject_Properties.cs:1203-1207), so -1, which stock NPCs carry, is 255.
# Creature and the types made from it (WorldObjectFactory.cs: Creature, Vendor, Cow, Pet,
# CombatPet, GamePiece); a Wield row on any other type is never read.
CREATURE_TYPES = frozenset({10, 12, 15, 61, 69, 71})
WORN_BIT = 2                       # the Wield bit: Wield 2, WieldTreasure 10 (DestinationType.cs)
NO_PACK = ("Wield rows but no ItemsCapacity (the Int tab, type 6): the server puts what a creature "
           "wears in its pack first, and a pack with no room destroys it, so this one stands bare. "
           "Stock NPCs carry -1.")


def no_pack(weenie):
    """The sentence NO_PACK when `weenie` is a creature with a Wield or WieldTreasure
    row (the Wield bit) and no ItemsCapacity int (type 6), else ''."""
    if weenie is None or int(weenie.type or 0) not in CREATURE_TYPES:
        return ""
    if not any(int(r.get("destination_Type") or 0) & WORN_BIT
               for r in weenie.rows("weenie_properties_create_list")):
        return ""
    if any(r.get("type") == 6 for r in weenie.rows("weenie_properties_int")):
        return ""
    return NO_PACK
