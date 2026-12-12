"""What an NPC wears: its create list's Wield rows, which of them the server puts on,
in what order it dresses the body with them, and the rows written. No Qt.


**What ACE does** (ACEmulator/ACE @ aadedb3, Source/; read for this module, every
step):

    ACE.Entity/Enum/DestinationType.cs:9-18       Contain 1, Wield 2, Shop 4, Treasure 8;
        WieldTreasure = Wield | Treasure
    ACE.Server/WorldObjects/Creature.cs:120-127   a Creature that is not a player, as it is
        made: GenerateWieldList, then EquipInventoryItems (:122, 124)
    ACE.Server/WorldObjects/Creature_Equipment.cs:611-634  GenerateWieldList takes every
        create-list row with the Wield bit (:616), keeps what CreateListSelect keeps
        (:618; a row with the Treasure bit and a shade is a chance, the rows of a set
        sharing one roll, :636-680 - see the Traps row in CLAUDE.md) and puts each item
        made into the creature's pack (:627-628), not on it
    ACE.Server/Factories/WorldObjectFactory.cs:396-417  the item made from a row: its
        PaletteTemplate is the row's palette when that is above 0 (:409-410), else the
        item's own; its Shade is the row's shade whenever the row is not Treasure
        (:398, 412-414), 0 included - the item's own Shade is replaced; stack_Size above
        1 is its stack (:406-407). try_To_Bond is stored and written (WeenieSQLWriter.cs:
        694, 727) and nothing in ACE.Server reads it
    ACE.Server/WorldObjects/Container.cs:564-570  each item put into the pack goes in at
        place 0 and pushes the rest along, so the pack holds the rows in reverse order;
        :292-307 the pack's items of a WeenieType are taken in that order
    ACE.Server/WorldObjects/Monster_Inventory.cs:323-345, 18-33  EquipInventoryItems:
        SelectWieldedClothing, SelectWieldedArmor, then weapons and a shield
    Monster_Inventory.cs:38-90   SelectWieldedClothing: the pack's Clothing (WeenieType 2)
        whose ClothingPriority (int 4) has an underwear bit, or whose ValidLocations
        (int 9) has Cloak; sorted by how many ValidLocations bits each has, most first
        (:47-48: an ascending sort, then reversed); then the first with an
        underwear-trousers bit, the first with an underwear-shirt bit (:50-51) and the
        first cloak (:80) are each put on - if they can be (below)
    Monster_Inventory.cs:92-139  SelectWieldedArmor: the pack's Clothing whose
        ClothingPriority has an outerwear bit (head, hands and feet among them);
        sorted by ValidLocations bits, reversed, then by ArmorLevel (int 28), reversed
        (:101-104); then grouped head, chest, upper arms, lower arms, hands, upper
        legs, abdomen, lower legs, feet by ValidLocations (:111-127, one item can be in
        several groups) and each put on in that order if it can be
    ACE.Server/WorldObjects/Creature_Equipment.cs:50-60, 94-107, 86-89  an item of
        Clothing can be put on only when nothing worn has a ClothingPriority bit in
        common with its own; an item is worn at its whole ValidLocations
        (Monster_Inventory.cs:339-340)
    ACE.Entity/Enum/CoverageMask.cs:11-47          the ClothingPriority bits: underwear
        0x02-0x40, outerwear 0x100-0x2000, head 0x4000, hands 0x8000, feet 0x10000;
        UnderwearShirt chest and arms, UnderwearPants the legs
    ACE.Server/WorldObjects/Creature_Networking.cs:111-224  dressing the body: worn
        Clothing items (ItemType 4) not at an Armor or Extremity place first, by
        ClothingPriority; then the rest of the armour and extremity wear - TopLayerPriority
        (bool 123) false first, then unset, then true, each by its visual priority
        (WorldObject_Properties.cs:1499-1516: the ClothingBase's parts on the human male
        Setup turned into coverage bits, ClothingTable.cs:50-123, else its
        ClothingPriority; LINQ's OrderBy, so a tie keeps the order worn); each item at a Clothing, Armor or Cloak place puts on its
        ClothingBase's look for the body's Setup, or the base heritage's
        (:52-108, core.dat.dress.FALLBACK), its colours by its PaletteTemplate (the
        first when it has none or one the table lacks, :194-204) and Shade (0 when
        unset, :206-208); a part an item puts on replaces an earlier item's on the same
        part (the client drawing the last change it is sent; ObjDesc.cs:28-34 keeps
        both); then the body's own parts where nothing covers it (:226-237)
    Creature_Networking.cs:129-142, 239-240  with nothing worn, the weenie's own
        anim_part, palette and texture_map rows; with nothing covering any part and a
        ClothingBase (DID 7) of its own, its own ClothingBase's look instead

So the NPC Builder's worn list is the create list's Wield rows (written WIELD, 2: no
chance). What the server puts on and in what order is worked out here from the facts
of each item (`Wearable`), and the 3D view draws it through `core.dat.dress.wear` in
that order. A sort the server does with List.Sort is taken as stable - .NET sorts a
list of up to 16 by insertion, which is (more than 16 worn rows is not met in stock
NPCs' outfits). Weapons and shields the server puts in the creature's hands are listed
"held"; the 3D view does not draw held things.
"""
import re

WIELD, TREASURE = 2, 8
CREATE_LIST = "weenie_properties_create_list"
CLOTHING_TYPE = 2                                   # WeenieType.Clothing
HELD_TYPES = frozenset({3, 4, 5, 6, 35})            # MissileLauncher, Missile, Ammunition, MeleeWeapon, Caster
ITEM_ARMOR, ITEM_CLOTHING = 2, 4                    # ItemType
# EquipMask (ACE.Entity/Enum/EquipMask.cs)
HEAD_WEAR, CHEST_WEAR, ABDOMEN_WEAR, UPPER_ARM_WEAR, LOWER_ARM_WEAR = 0x1, 0x2, 0x4, 0x8, 0x10
HAND_WEAR, UPPER_LEG_WEAR, LOWER_LEG_WEAR, FOOT_WEAR = 0x20, 0x40, 0x80, 0x100
CHEST_ARMOR, ABDOMEN_ARMOR, UPPER_ARM_ARMOR, LOWER_ARM_ARMOR = 0x200, 0x400, 0x800, 0x1000
UPPER_LEG_ARMOR, LOWER_LEG_ARMOR = 0x2000, 0x4000
SHIELD, CLOAK = 0x200000, 0x8000000
MASK_CLOTHING, MASK_ARMOR, MASK_EXTREMITY = 0x800001FF, 0x7F00, 0x121
# CoverageMask / CoverageMaskHelper
UNDERWEAR, OUTERWEAR = 0x7E, 0x1FF00
UNDERWEAR_SHIRT, UNDERWEAR_PANTS = 0x68, 0x06
# Monster_Inventory.cs:111-119, in the order :127 puts them on
ARMOR_GROUPS = (HEAD_WEAR, CHEST_ARMOR | CHEST_WEAR, UPPER_ARM_ARMOR | UPPER_ARM_WEAR,
                LOWER_ARM_ARMOR | LOWER_ARM_WEAR, HAND_WEAR, UPPER_LEG_ARMOR | UPPER_LEG_WEAR,
                ABDOMEN_ARMOR, LOWER_LEG_ARMOR | LOWER_LEG_WEAR, FOOT_WEAR)
# ClothingTable.cs:58-115: a human body's parts as coverage bits
PART_BITS = {0: 0x800, 1: 0x100, 5: 0x100, 2: 0x200, 6: 0x200, 3: 0x10000, 4: 0x10000, 7: 0x10000,
             8: 0x10000, 9: 0x400, 10: 0x1000, 13: 0x1000, 11: 0x2000, 14: 0x2000, 12: 0x8000,
             15: 0x8000, 16: 0x4000}
HUMAN_MALE = 0x02000001
PLACE_WORDS = ((HEAD_WEAR, "head"), (CHEST_WEAR | CHEST_ARMOR, "chest"), (ABDOMEN_WEAR | ABDOMEN_ARMOR, "abdomen"),
               (UPPER_ARM_WEAR | UPPER_ARM_ARMOR, "upper arms"), (LOWER_ARM_WEAR | LOWER_ARM_ARMOR, "lower arms"),
               (HAND_WEAR, "hands"), (UPPER_LEG_WEAR | UPPER_LEG_ARMOR, "upper legs"),
               (LOWER_LEG_WEAR | LOWER_LEG_ARMOR, "lower legs"), (FOOT_WEAR, "feet"), (CLOAK, "back (cloak)"),
               (0x100000, "hand (weapon)"), (SHIELD, "arm (shield)"), (0x400000, "hands (missile weapon)"),
               (0x1000000, "hand (held)"), (0x2000000, "both hands"), (0x8000, "neck"),
               (0x30000, "wrist"), (0xC0000, "finger"), (0x4000000, "trinket"))

WORN, HELD, NOT_WORN, NOT_CLOTHING, UNKNOWN = "worn", "held", "not worn", "not clothing", "unknown"


def place_words(locations):
    """Where an item goes, in words: "chest, upper arms"."""
    got = [w for bits, w in PLACE_WORDS if locations & bits]
    return ", ".join(got) or "nowhere"


def bits(n):
    return bin(n & 0xFFFFFFFF).count("1")


class Wearable:
    """The facts of one item the server needs to dress an NPC with it."""
    __slots__ = ("wcid", "name", "wtype", "item_type", "locations", "priority", "armor", "cloth",
                 "template", "shade", "top")

    def __init__(self, wcid, name="", wtype=0, item_type=0, locations=0, priority=0, armor=0, cloth=0,
                 template=None, shade=None, top=None):
        self.wcid, self.name, self.wtype, self.item_type = wcid, name, wtype, item_type
        self.locations, self.priority, self.armor, self.cloth = locations, priority, armor, cloth
        self.template, self.shade, self.top = template, shade, top

    def __repr__(self):
        return f"<Wearable {self.wcid} {self.name!r}>"


# ---- reading the facts from a weenie's text ----------------------------------------------
_WEENIE = re.compile(rb"INSERT\s+INTO\s+`weenie`\s*\([^)]*\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'(?:[^']|'')*'"
                     rb"\s*,\s*(\d+)", re.I | re.S)
_BLOCK = {t: re.compile(rb"INSERT\s+INTO\s+`" + t + rb"`.*?;", re.I | re.S)
          for t in (b"weenie_properties_int", b"weenie_properties_bool", b"weenie_properties_float",
                    b"weenie_properties_d_i_d", b"weenie_properties_string")}
_INT_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(-?\d+)\s*\)")
_BOOL_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(True|False|0|1)\s*\)", re.I)
_FLOAT_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(-?[0-9.]+(?:[eE][+-]?\d+)?)\s*\)")
_DID_ROW = re.compile(rb"\(\s*\d+\s*,\s*(\d+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)")
_NAME_ROW = re.compile(rb"\(\s*\d+\s*,\s*1\s*,\s*'((?:[^']|'')*)'\s*\)", re.S)
JEWELRY = 0x7C0F8000                                            # EquipMask.Jewelry: neck, wrists, fingers, trinket, sigils
GEAR_SLOTS = MASK_CLOTHING | MASK_ARMOR | CLOAK | 0x3F00000 | JEWELRY   # worn, held, or jewellery


def _rows(raw, table, row):
    m = _BLOCK[table].search(raw)
    return row.findall(m.group(0)) if m else []


def wearable_of(raw):
    """A Wearable from a weenie's text when it can be worn or held (ValidLocations in a
    place the body wears, a hand holds, or jewellery goes), else None."""
    m = _WEENIE.search(raw)
    if m is None:
        return None
    ints = {int(k): int(v) for k, v in _rows(raw, b"weenie_properties_int", _INT_ROW)}
    loc = ints.get(9, 0) & 0xFFFFFFFF
    if not loc & GEAR_SLOTS:
        return None
    w = Wearable(int(m.group(1)), wtype=int(m.group(2)), item_type=ints.get(1, 0), locations=loc,
                 priority=ints.get(4, 0) & 0xFFFFFFFF, armor=ints.get(28, 0), template=ints.get(3))
    for k, v in _rows(raw, b"weenie_properties_bool", _BOOL_ROW):
        if int(k) == 123:
            w.top = v.lower() in (b"true", b"1")
    for k, v in _rows(raw, b"weenie_properties_float", _FLOAT_ROW):
        if int(k) == 12:
            w.shade = float(v)
    for k, v in _rows(raw, b"weenie_properties_d_i_d", _DID_ROW):
        if int(k) == 7:
            w.cloth = int(v, 16) if v[:2] in (b"0x", b"0X") else int(v)
    block = _BLOCK[b"weenie_properties_string"].search(raw)
    if block:
        n = _NAME_ROW.search(block.group(0))
        if n:
            w.name = n.group(1).decode("utf-8", "replace").replace("''", "'")
    return w


def wearables(each, should_stop=None):
    """{WCID: Wearable} of every weenie that can be worn or held; `each` gives (key,
    bytes) for every weenie (core.baselib's `each("weenies")`)."""
    out = {}
    for _key, raw in each:
        if should_stop is not None and should_stop():
            return {}
        w = wearable_of(raw)
        if w is not None:
            out[w.wcid] = w
    return out


# ---- the rows --------------------------------------------------------------------------------
def row(wcid, palette=0, shade=0.0, destination=WIELD, stack=0):
    """One create-list row as the parser gives it (object_Id is set when written)."""
    return {"destination_Type": destination, "weenie_Class_Id": int(wcid), "stack_Size": stack,
            "palette": int(palette or 0), "shade": float(shade or 0.0), "try_To_Bond": False}


def outfit_of(weenie):
    """A stock NPC's worn list: its create-list rows with the Wield bit, in order
    (Creature_Equipment.cs:616), as they are."""
    out = []
    for r in weenie.rows(CREATE_LIST):
        if int(r.get("destination_Type") or 0) & WIELD:
            d = {k: v for k, v in r.items() if k not in ("_comment", "object_Id")}
            out.append(d)
    return out


def roll_outfit(stock, heritage, gender, weenie_of, rng, tries=20):
    """(WCID, name, worn list) of a random stock NPC of this heritage and gender that wears
    something (the NPC Builder's Roll, "clothes"), its rows as `outfit_of` copies them; None
    when none does. `stock` is the [core.npc.stock_record] list the panel's worker reads, `weenie_of` a WCID's parsed
    weenie (or None); at most `tries` are read, in a random order."""
    pool = [r for r in stock if r[2] == heritage and r[3] == gender]
    rng.shuffle(pool)
    for wcid, name, *_rest in pool[:tries]:
        w = weenie_of(wcid)
        rows = outfit_of(w) if w is not None else []
        if rows:
            return wcid, name, rows
    return None


def made(row_, item):
    """The (PaletteTemplate, Shade) an item made from a row has (WorldObjectFactory.cs:
    410-415): the row's palette when above 0, else the item's own; the row's shade
    unless the row is Treasure (then the item's own)."""
    template = row_["palette"] if (row_.get("palette") or 0) > 0 else (item.template if item else None)
    treasure = int(row_.get("destination_Type") or 0) & TREASURE
    shade = (item.shade if item else None) if treasure else float(row_.get("shade") or 0.0)
    return template, shade


# ---- what the server puts on ----------------------------------------------------------------
def put_on(rows, items):
    """What the server does with a worn list, row by row: [(status, words)] - "worn",
    "held", "not worn" (and why), "not clothing" or "unknown" - and the rows worn, in
    the order they are put on (`dress_order` gives the order they dress the body). `items` is {WCID: Wearable}. Every
    row is taken as made (a Treasure row's chance is not rolled here)."""
    status = [None] * len(rows)
    for i, r in enumerate(rows):
        it = items.get(r["weenie_Class_Id"])
        if it is None:
            status[i] = (UNKNOWN, "not in Base ACE's wearables: what it is cannot be read here")
        elif it.wtype in HELD_TYPES or it.locations & SHIELD:
            status[i] = (HELD, f"held ({place_words(it.locations)}); not drawn in the view")
        elif it.wtype != CLOTHING_TYPE:
            status[i] = (NOT_CLOTHING, "not put on: an NPC wears only clothing and armour, and holds weapons")
    # the pack: the rows in reverse (Container.cs:564-570)
    pack = [i for i in reversed(range(len(rows))) if status[i] is None]
    worn = []                       # (row index) in the order put on

    def try_on(i, why):
        it = items[rows[i]["weenie_Class_Id"]]
        if i in worn:
            return
        clash = [j for j in worn if items[rows[j]["weenie_Class_Id"]].priority & it.priority]
        if clash:
            other = items[rows[clash[0]]["weenie_Class_Id"]].name or str(rows[clash[0]]["weenie_Class_Id"])
            if status[i] is None:
                status[i] = (NOT_WORN, f"not put on: {other} already covers the same place")
            return
        worn.append(i)
        status[i] = (WORN, why)

    def ranked(cands, by_armor=False):
        out = sorted(cands, key=lambda i: bits(items[rows[i]["weenie_Class_Id"]].locations))[::-1]
        if by_armor:
            out = sorted(out, key=lambda i: items[rows[i]["weenie_Class_Id"]].armor)[::-1]
        return out
    clothing = ranked([i for i in pack if items[rows[i]["weenie_Class_Id"]].priority & UNDERWEAR
                       or items[rows[i]["weenie_Class_Id"]].locations & CLOAK])
    for mask, word in ((UNDERWEAR_PANTS, "trousers"), (UNDERWEAR_SHIRT, "shirt")):
        first = next((i for i in clothing if items[rows[i]["weenie_Class_Id"]].priority & mask), None)
        if first is not None:
            try_on(first, f"worn ({word})")
    cloak = next((i for i in clothing if items[rows[i]["weenie_Class_Id"]].locations & CLOAK), None)
    if cloak is not None:
        try_on(cloak, "worn (cloak)")
    armour = ranked([i for i in pack if items[rows[i]["weenie_Class_Id"]].priority & OUTERWEAR], by_armor=True)
    for group in ARMOR_GROUPS:
        for i in armour:
            if items[rows[i]["weenie_Class_Id"]].locations & group:
                try_on(i, "worn")
    for i in pack:
        if status[i] is None:
            it = items[rows[i]["weenie_Class_Id"]]
            clash = [j for j in worn if items[rows[j]["weenie_Class_Id"]].priority & it.priority]
            if not it.priority & (UNDERWEAR | OUTERWEAR) and not it.locations & CLOAK:
                status[i] = (NOT_WORN, "not put on: it covers no place the server dresses an NPC in "
                                       "(no ClothingPriority)")
            elif clash:
                other = items[rows[clash[0]]["weenie_Class_Id"]]
                status[i] = (NOT_WORN, f"not put on: {other.name or other.wcid} was chosen for the same "
                                       f"place first")
            else:
                status[i] = (NOT_WORN, "not put on: another item of its kind was chosen first")
    return status, worn


def visual_priority(item, cloths):
    """WorldObject_Properties.cs:1499-1516 with ClothingTable.cs:50-123: the coverage
    bits of the ClothingBase's parts on the human male Setup, for armour and extremity
    wear with a ClothingBase that has a look for him; else its ClothingPriority."""
    if item.cloth and item.locations & (MASK_ARMOR | MASK_EXTREMITY):
        c = cloths.get(item.cloth)
        if c is not None and HUMAN_MALE in c.effects:
            got = 0
            for part, _model, _swaps in c.effects[HUMAN_MALE]:
                got |= PART_BITS.get(part, 0)
            return got
    return item.priority


def dress_order(rows, items, worn, cloths=None):
    """The rows worn, in the order they dress the body (Creature_Networking.cs:111-127):
    clothing not at an armour or extremity place by ClothingPriority, then the rest -
    TopLayerPriority false, unset, true - each by visual priority. Stable, as LINQ's
    OrderBy is. `cloths` ({id: Clothing}) gives the visual priority; without it the
    ClothingPriority stands in."""
    cloths = cloths or {}
    its = {i: items[rows[i]["weenie_Class_Id"]] for i in worn}
    armourish = [i for i in worn if its[i].item_type == ITEM_ARMOR
                 or its[i].locations & (MASK_ARMOR | MASK_EXTREMITY)]
    plain = [i for i in worn if its[i].item_type == ITEM_CLOTHING
             and not its[i].locations & (MASK_ARMOR | MASK_EXTREMITY)]
    plain.sort(key=lambda i: its[i].priority)
    out = list(plain)
    for top in (False, None, True):
        layer = [i for i in armourish if its[i].top is top]
        layer.sort(key=lambda i: visual_priority(its[i], cloths))
        out += layer
    return out


def hidden(order, rows, items, cloths, setup, effect_for):
    """The things worn that show nowhere: each part a thing's look puts on the body is
    taken by whatever is put on after it on the same part (core.dat.dress.wear; the
    order and the replacing, Creature_Networking.cs:111-224, above), so a thing
    every one of whose parts a later thing takes is worn but not seen. [(its name, [the
    names of what covers it, in dressing order])]. A partial overlap (a shirt over
    trousers at the waist) is the ordinary case and is not listed. `effect_for(cloth,
    setup)` is core.dat.dress.effect_for."""
    parts_of, owner = {}, {}
    for i in order:
        it = items[rows[i]["weenie_Class_Id"]]
        c = cloths.get(it.cloth)
        eff = effect_for(c, setup) if c is not None else None
        if not eff:
            continue
        parts_of[i] = {p for p, _m, _s in eff}
        for p in parts_of[i]:
            owner[p] = i
    out = []
    for i in order:
        if i not in parts_of or any(owner[p] == i for p in parts_of[i]):
            continue
        over = []
        for j in order:
            if j != i and any(owner[p] == j for p in parts_of[i]):
                n = items[rows[j]["weenie_Class_Id"]]
                over.append(n.name or str(n.wcid))
        it = items[rows[i]["weenie_Class_Id"]]
        out.append((it.name or str(it.wcid), over))
    return out


def worn_looks(order, rows, items):
    """[(ClothingBase, PaletteTemplate, Shade)] of the rows worn, in dressing order:
    what core.dat.dress.wear puts on the body (the 3D view)."""
    out = []
    for i in order:
        it = items[rows[i]["weenie_Class_Id"]]
        if not it.cloth or not it.locations & (MASK_CLOTHING | MASK_ARMOR | CLOAK):
            continue
        template, shade = made(rows[i], it)
        out.append((it.cloth, template if template is not None else 0, shade or 0.0))
    return out


# ---- the stock NPCs and the wearables, kept on disk ------------------------------------------
# His timing run after #394: with the pictures kept, the NPC Builder's next asked-for work (a Gear
# Knight's plating) waited about 2 s behind the read of every Base ACE weenie for the stock NPCs
# and the wearables (container: the library read 0.8 s, the stock NPCs picked out 1.2 s, the
# wearables 1.3 s). What that read gives depends only on the library, so it is kept beside the
# pictures, keyed to the library's identity (core.baselib's `identity()`, which changes with the
# library) and `STOCK_VERSION`, both written in the file's header and compared whole; the rest is
# zlib's, whose own checksum refuses a damaged body: a file of another library or version, or
# damaged, is not used and the read is made again.
STOCK_MAGIC = b"ACTK npc stock\n"
STOCK_VERSION = 1
STOCK_FILE = "npc stock.bin"


def keep_stock(root, library, stock, types, wearables):
    """Keep the stock read: `stock` [(WCID, name, heritage, gender, level)], `types`
    {heritage: {CreatureType or None: count}}, `wearables` {WCID: Wearable}. False when it
    could not be written."""
    import json
    import os
    import zlib
    from core import safewrite
    if not root or not library:
        return False
    body = zlib.compress(json.dumps({
        "stock": [list(r) for r in stock],
        "types": [[h, [[t, n] for t, n in c.items()]] for h, c in types.items()],
        "wear": [[getattr(w, s) for s in Wearable.__slots__] for w in wearables.values()]}).encode("utf-8"))
    head = json.dumps({"version": STOCK_VERSION, "library": library}).encode("utf-8")
    blob = STOCK_MAGIC + len(head).to_bytes(4, "little") + head + body
    try:
        os.makedirs(root, exist_ok=True)
        safewrite.write_bytes(os.path.join(root, STOCK_FILE), blob)
    except OSError:
        return False
    return True


def kept_stock(root, library):
    """(stock, types, wearables) kept for this library, or None: none kept, another library's
    or version's, or damaged."""
    import json
    import os
    import zlib
    if not root or not library:
        return None
    try:
        with open(os.path.join(root, STOCK_FILE), "rb") as fh:
            blob = fh.read()
    except OSError:
        return None
    try:
        if not blob.startswith(STOCK_MAGIC):
            return None
        at = len(STOCK_MAGIC)
        n = int.from_bytes(blob[at:at + 4], "little")
        rest = blob[at + 4:]
        head = json.loads(rest[:n].decode("utf-8"))
        if head != {"version": STOCK_VERSION, "library": library}:
            return None
        got = json.loads(zlib.decompress(rest[n:]).decode("utf-8"))
        stock = [tuple(r) for r in got["stock"]]
        types = {h: {t: c for t, c in pairs} for h, pairs in got["types"]}
        wear = {}
        for vals in got["wear"]:
            w = Wearable(*vals)
            wear[w.wcid] = w
        return stock, types, wear
    except (ValueError, KeyError, IndexError, TypeError, zlib.error, UnicodeDecodeError):
        return None
