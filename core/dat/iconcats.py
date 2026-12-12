"""Icon groups by what the thing is, not by what pointed at the image.

The sort (tools/sort icons.py) first grouped images by the *kind of reference*:
"inventory icon" for anything a weenie names as an icon, "clothing icon" for the
per-colour icons a ClothingBase lists. That is how the evidence is found, and a
poor way to browse: a weapon's recolours sat under "clothing" (a weapon has a
ClothingBase too - of the stock weenies with one, 2,262 are melee weapons and 328
clothing), and "inventory icon" was everything else in one heap of 5,441.

So an
image's group is now **what uses it**, read from the same evidence the sort
already keeps (`icon sort.json`), with nothing new read from the dat:

* an image a weenie names as its **Icon** is that weenie's kind - Weapons, Armor,
  Clothing, Jewelry, Gems, Food, Keys, ... (`weenie_category`) - told from the
  weenie's own ItemType (PropertyInt 1), where it is worn or wielded
  (ValidLocations, PropertyInt 9) and its weenie type;
* an image a **ClothingBase** lists as a colour's icon is the kind of the weenies
  that wear that ClothingBase (PropertyDataId 7);
* an image a weenie names as an **overlay or underlay** is "Overlays and underlays";
* hand labels, the spell, skill and component tables, the interface,
  character creation, fonts, textures and the rest keep their evidence under plain
  names (`RENAMED`).

Several weenies share an icon; where they are of different kinds the image is
listed under each, most used first (the group name joins them with " + ", as the
sort's names always have, so `iconsort.roles` and the browser's dropdown read
them unchanged).

These numbers and names are a labelling for a picture browser. Nothing the server
does is read from them. ItemType, ValidLocations, ClothingBase and Icon are taken
by name from the toolkit's generated tables (`ITEM_TYPE` ... below), never typed
in as numbers.

No Qt, no dat: `regroup(data, facts)` is pure, and `tools/regroup icons.py` runs it
over `icon sort.json` with facts from the base ACE library.
"""
import re
from collections import Counter

from core.enums._generated import ENUMS as _E
from core.propmeta import ENUMS as _P

ITEM_TYPE = _P["PropertyInt"]["ItemType"]
VALID_LOCATIONS = _P["PropertyInt"]["ValidLocations"]
CLOTHING_BASE = _P["PropertyDataId"]["ClothingBase"]
ICON = _P["PropertyDataId"]["Icon"]

_IT = _E["ItemType"]
_EQ = _E["EquipMask"]
_WT = {v: k for k, v in _E["WeenieType"].items()}

WEAPONS, ARMOR, CLOTHING, JEWELRY = "Weapons", "Armor", "Clothing", "Jewelry"
GEMS, FOOD, KEYS, BOOKS, CONTAINERS = "Gems", "Food", "Keys", "Books and scrolls", "Containers"
CRAFTING, COMPONENTS, MONEY = "Crafting", "Spell components", "Coins and notes"
CREATURES, WORLD, MISC, TROPHIES = "Creatures and NPCs", "Portals, lifestones and doors", "Misc", "Trophies"
OVERLAYS = "Overlays and underlays"
NOT_PLACED = "not yet placed"
UNKNOWN_WEENIE = "not in Base ACE"
OTHER_ITEMS = "Other items"                  # a Generic weenie with ItemType Misc: no finer word
NO_USER = "Item icons no weenie uses"
SYSTEM = "System objects"                    # score keepers, channels, the HUD: nothing a player holds
HOUSING = "Housing"
_MISC_WORDS = {"Generic": OTHER_ITEMS, "Undef": OTHER_ITEMS, "": OTHER_ITEMS,
               "CraftTool": "Craft tools", "Stackable": "Stackables",
               "PetDevice": "Pet devices", "Healer": "Healing kits", "Lockpick": "Lockpicks",
               "Switch": "Switches and levers", "PressurePlate": "Switches and levers",
               "ProjectileSpell": "Spell projectiles", "HotSpot": "Hot spots",
               "LightSource": "Light sources", "SkillAlterationDevice": "Skill and attribute gems",
               "AttributeTransferDevice": "Skill and attribute gems",
               "AugmentationDevice": "Skill and attribute gems", "GamePiece": "Game pieces",
               "Game": "Game pieces", "Hooker": HOUSING, "House": HOUSING, "Deed": HOUSING,
               "SlumLord": HOUSING, "Hook": HOUSING, "Storage": HOUSING}

# the sort's other roles, under plain names (role -> new main); subgroups are kept
RENAMED = {
    "texture": "Textures", "interface icon": "Interface", "character creation": "Character creation",
    "font": "Fonts", "splash/loading screen": "Splash and loading screens",
    "unused or test art": "Unused or test art", "spell icon": "Spells", "skill icon": "Skills",
    "spell component icon": COMPONENTS, "overlays": OVERLAYS, "set by the server": "Set by the server",
    "by eye": "Skills", NOT_PLACED: NOT_PLACED,
}
# what the browser leaves out of its grid when an image is nothing else (panels/icons/view.py)
NOT_ICONS = ("Textures", "Interface", "Character creation", "Fonts", "Splash and loading screens",
             "Unused or test art")

# the order the browser lists the groups in: what a content maker reaches for first,
# what is no icon last (a group not named here follows, biggest first)
ORDER = (WEAPONS, ARMOR, CLOTHING, JEWELRY, GEMS, FOOD, KEYS, BOOKS, CONTAINERS, MONEY, CRAFTING,
         COMPONENTS, TROPHIES, CREATURES, WORLD, MISC, OVERLAYS, "Spells", "Skills",
         "Set by the server") + NOT_ICONS

# a sentence for a group name a newcomer cannot read, shown on hover in the browser's group
# list (words only, no group is changed by it)
GROUP_HELP = {
    "Set by the server": "Pictures the server itself puts on things, such as Aetheria and "
                         "the underlay of a rare, rather than pictures a weenie's own "
                         "properties name.",
    NOT_PLACED: "Pictures nothing in the client's files or in the base weenies uses yet, "
                "so the sort could not say what they are for.",
}

# hand labels for images no data places (core/dat/labels.py), as (main, sub)
LABELLED = {
    "weapons": (WEAPONS, None), "armor": (ARMOR, None), "clothing": (CLOTHING, None),
    "Coins": (MONEY, None), "Keys": (KEYS, None), "Monster Trophies": (TROPHIES, None),
    "Crafting Items": (CRAFTING, None), "imbue": (CRAFTING, "Imbues"),
    "spell components": (COMPONENTS, None),
}

_ARMOR_SLOTS = (            # (words, the EquipMask bits that mean it)
    ("Shields", _EQ["Shield"]),
    ("Head", _EQ["HeadWear"]),
    ("Hands", _EQ["HandWear"]),
    ("Feet", _EQ["FootWear"]),
    ("Chest", _EQ["ChestArmor"] | _EQ["ChestWear"]),
    ("Arms", _EQ["UpperArmArmor"] | _EQ["LowerArmArmor"] | _EQ["UpperArmWear"] | _EQ["LowerArmWear"]),
    ("Legs", _EQ["UpperLegArmor"] | _EQ["LowerLegArmor"] | _EQ["AbdomenArmor"] | _EQ["UpperLegWear"]
     | _EQ["LowerLegWear"] | _EQ["AbdomenWear"]),
)
_JEWELRY_SLOTS = (
    ("Necklaces", _EQ["NeckWear"]),
    ("Bracelets", _EQ["WristWear"]),
    ("Rings", _EQ["FingerWear"]),
    ("Trinkets", _EQ["TrinketOne"]),
)
# a weenie whose ItemType says only Misc (or nothing), told by its weenie type
_BY_TYPE = {"Gem": (GEMS, None), "ManaStone": (GEMS, "Mana stones"), "Food": (FOOD, None),
            "Book": (BOOKS, "Books"), "Scroll": (BOOKS, "Scrolls"), "Key": (KEYS, None),
            "Coin": (MONEY, None), "Container": (CONTAINERS, None), "Chest": (CONTAINERS, None),
            "SpellComponent": (COMPONENTS, None), "Clothing": (CLOTHING, None),
            "MeleeWeapon": (WEAPONS, "Melee"), "MissileLauncher": (WEAPONS, "Missile"),
            "Missile": (WEAPONS, "Ammunition"), "Ammunition": (WEAPONS, "Ammunition"),
            "Caster": (WEAPONS, "Casters")}
_CRAFT = (
    (_IT["CraftCookingBase"], "Cooking"),
    (_IT["CraftAlchemyBase"] | _IT["CraftAlchemyIntermediate"], "Alchemy"),
    (_IT["CraftFletchingBase"] | _IT["CraftFletchingIntermediate"], "Fletching"),
    (_IT["TinkeringTool"] | _IT["TinkeringMaterial"], "Tinkering"),
)


def _slot(locations, slots, several):
    """The one slot a wearable covers, or `several` when it covers more than one."""
    hits = [words for words, bits in slots if locations & bits]
    if not hits:
        return None
    return hits[0] if len(hits) == 1 else several


def weenie_category(item_type, weenie_type, locations=0):
    """(main, sub or None) for a weenie from its ItemType, weenie type and
    ValidLocations (each None or 0 when it has none)."""
    it, loc = item_type or 0, locations or 0
    wt = _WT.get(weenie_type or 0, "")
    if it & _IT["Creature"] or wt in ("Creature", "Vendor", "Cow", "Pet", "CombatPet"):
        return CREATURES, None
    if it & _IT["Caster"]:
        return WEAPONS, "Casters"
    if it & _IT["MissileWeapon"]:
        return WEAPONS, "Ammunition" if wt == "Ammunition" or loc & _EQ["MissileAmmo"] else "Missile"
    if it & _IT["MeleeWeapon"]:
        return WEAPONS, "Two-handed" if loc & _EQ["TwoHanded"] else "Melee"
    if it & _IT["Armor"] or loc & _EQ["Shield"]:
        return ARMOR, _slot(loc, _ARMOR_SLOTS, "Several pieces")
    if it & _IT["Clothing"]:
        if loc & _EQ["Cloak"]:
            return CLOTHING, "Cloaks"
        return CLOTHING, _slot(loc, _ARMOR_SLOTS, "Several pieces")
    if it & _IT["Jewelry"]:
        return JEWELRY, _slot(loc, _JEWELRY_SLOTS, "Several slots")
    if it & _IT["Gem"] or it & _IT["ManaStone"]:
        return GEMS, "Mana stones" if it & _IT["ManaStone"] or wt == "ManaStone" else None
    if it & _IT["Food"]:
        return FOOD, None
    if it & _IT["Key"]:
        return KEYS, None
    if it & _IT["Money"] or it & _IT["PromissoryNote"]:
        return MONEY, None
    if it & _IT["SpellComponents"]:
        return COMPONENTS, None
    if it & _IT["Writable"]:
        return BOOKS, "Scrolls" if wt == "Scroll" else "Books"
    if it & _IT["Container"]:
        return CONTAINERS, None
    for bits, words in _CRAFT:
        if it & bits:
            return CRAFTING, words
    if it & (_IT["Portal"] | _IT["LifeStone"]) or wt in ("Portal", "LifeStone", "Door", "HousePortal"):
        return WORLD, None
    # ItemType Misc, Useless, Service, none at all: told by the weenie's own type
    if wt in _BY_TYPE:
        return _BY_TYPE[wt]
    return MISC, _MISC_WORDS.get(wt, SYSTEM)


_HEAD = re.compile(rb"INSERT INTO `weenie` .*?VALUES \((\d+), '[^']*', (\d+),", re.S)


def _prop(text, table, ptype):
    at = text.find(b"INSERT INTO `" + table + b"`")
    if at < 0:
        return None
    block = text[at:text.find(b";", at)]
    m = re.search(rb"\(\d+,\s*%d,\s*(0x[0-9A-Fa-f]+|-?\d+)\)" % ptype, block)
    return int(m.group(1), 0) if m else None


def facts_of_sql(text):
    """(WCID, (ItemType, weenie type, ValidLocations, ClothingBase)) from one weenie's
    SQL as bytes, or None when it holds no weenie."""
    head = _HEAD.search(text)
    if head is None:
        return None
    return int(head.group(1)), (
        _prop(text, b"weenie_properties_int", ITEM_TYPE), int(head.group(2)),
        _prop(text, b"weenie_properties_int", VALID_LOCATIONS),
        _prop(text, b"weenie_properties_d_i_d", CLOTHING_BASE))


def library_facts(lib=None):
    """{WCID: facts} for every weenie of the base ACE library (about 2s)."""
    if lib is None:
        from core import baselib
        lib = baselib.open()
    out = {}
    for _key, text in lib.each("weenies"):
        got = facts_of_sql(text)
        if got is not None:
            out[got[0]] = got[1]
    return out


def _name(main, sub):
    return f"{main}: {sub}" if sub else main


def _ranked(counter):
    """Group names, most used first (then by name, so a rebuild writes the same file)."""
    return [g for g, _n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))]


def regroup(data, facts):
    """New groups for an icon sort: {group name: [image ids as the sort writes them]}.

    `data` is `icon sort.json` as read; `facts` maps a WCID to (ItemType,
    weenie type, ValidLocations, ClothingBase) for every weenie known (the base
    ACE library's). An image keeps every id it had: none is dropped, and one the
    sort could not place stays "not yet placed".
    """
    wearers = {}                                    # ClothingBase id -> Counter of its weenies' groups
    for wcid, (it, wt, loc, cloth) in facts.items():
        wearers.setdefault(cloth, Counter())[_name(*weenie_category(it, wt, loc))] += 1    # None: wears none

    def of_weenies(rows):
        got, over = Counter(), False
        for r in rows:
            if r.get("property") != "Icon":
                over = True
                continue
            f = facts.get(r.get("wcid"))
            got[_name(*weenie_category(*f[:3])) if f else _name(MISC, UNKNOWN_WEENIE)] += 1
        return got, over

    labelled = data.get("labelled") or {}
    icon_uses, clothing_of = data.get("icon_uses") or {}, data.get("clothing_of") or {}
    out = {}
    for group, ids in (data.get("groups") or {}).items():
        parts = [p.partition(": ") for p in group.split(" + ")]
        for key in ids:
            names = []

            def add(name):
                if name not in names:
                    names.append(name)

            for main, _colon, sub in parts:
                if main == "inventory icon":
                    got, over = of_weenies(icon_uses.get(key, ()))
                    for g in _ranked(got):
                        add(g)
                    if over:
                        add(OVERLAYS)
                    if not got and not over:        # no weenie names it: hand label
                        add(_name(*LABELLED.get(sub, (MISC, sub or NO_USER))))
                elif main == "clothing icon":
                    got = Counter()
                    for r in clothing_of.get(key, ()):
                        got.update(wearers.get(int(str(r.get("clothing")), 16), ()))
                    for g in _ranked(got):
                        add(g)
                    if not got:
                        add(_name(MISC, "Recolours nothing wears"))
                else:
                    add(_name(RENAMED.get(main, main), sub))
            # one line: weapons before what merely shares the picture, leftovers last
            names.sort(key=lambda n: n.startswith((MISC, OVERLAYS)))
            out.setdefault(" + ".join(names), []).append(key)
    for group in out:
        out[group].sort()
    return dict(sorted(out.items()))
