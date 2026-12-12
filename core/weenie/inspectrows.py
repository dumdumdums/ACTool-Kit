"""What the weenie's Inspector shows: an item's rows as the game's ID panel groups them, a
creature's as its info sheet does (the Weenie panel's notes, "Decided", passes 1 and 2;
and Dec 3). Pure: no Qt. `rows_of(weenie, lookups)` returns an `Inspect`, and the
widget (`panels/weenie/inspector.py`) draws what it is given and works nothing out.

**Base values, no enchantments.** Every number is the weenie's own property. ACE adds
enchantments, auras and its own modifiers on top when it builds the ID panel; none of
that is here, and the Inspector's last line says so.

Every property and formula below was traced in his ACE fork (ACEmulator/ACE @ aadedb3 at
`7aab12b`, the build a server runs). S/ = Source/ACE.Server/.

**Which kind.** A creature is a weenie whose WeenieType ACE makes into a `Creature`:
Creature, Cow, Vendor, Pet, CombatPet, GamePiece (S/Factories/WorldObjectFactory.cs:50-59,
70-71, 128-131; Cow.cs, Vendor.cs, Pet.cs, GamePiece.cs derive Creature, CombatPet.cs Pet).
Anything else is an item; an item with none of the rows below, like a weenie of any other
kind, shows the icon, the view and the buttons only (`Inspect.groups` empty).

**An item's rows**, each only when its property is there:

- Value (Int 19), Burden (Int 5 EncumbranceVal).
- A weapon profile only for MeleeWeapon, MissileLauncher and Missile (WeenieType 6, 3, 4);
  a Caster (35) has none (S/Network/Structure/AppraiseInfo.cs:675-676;
  WeaponProfile.cs:44-45): no Skill, Damage or Speed row.
  Skill: Int 48 WeaponSkill (enum Skill); for a missile weapon the kind after it in
  brackets from Int 353 WeaponType when it is Bow 8, Crossbow 9 or Thrown 10.
  Melee: Damage "min - max", max = Int 44, min = max x (1 - Float 22 DamageVariance)
  (S/Entity/BaseDamage.cs:9; WeaponProfile.cs:49-91), with the damage types of Int 45
  DamageType (a flag enum). Missile: "Damage bonus" Int 44; "Damage modifier" Float 63
  DamageMod as +(v-1)x100% (WeaponProfile.cs:98-105); "Range" from Float 26
  MaximumVelocity: metres = v^2 x 0.1020408163265306, capped at 85 / 1.094 m, in yards
  (x 1.094) rounded down to a multiple of 5 from 10 yards up, else up to a whole yard
  (S/WorldObjects/Creature_Missile.cs:404-433, the rounding ACE's commented-out "for
  client display" code; mine); "Uses <ammo> as ammunition" Int 50 AmmoType. Speed: Int 49
  WeaponTime, the number only.
- Bonuses as +N%: attack Float 62 WeaponOffense, melee defence Float 29 WeaponDefense,
  missile defence Float 149, magic defence Float 150, each a multiplier, (v-1)x100
  (S/WorldObjects/WorldObject_Weapon.cs:88-230). Mana conversion Float 144
  ManaConversionMod is not a multiplier: ACE starts it at 0 and returns 1 + v
  (WorldObject_Weapon.cs:237-264, `1.0f + baseMod * enchantmentMod`), so it reads v x 100.
  A bonus of 0 is not shown. "Damage bonus for <Int 45> spells", Float 152
  ElementalDamageMod: vs. monsters (m-1)x100, vs. players 1+(m-1)x0.5 (WorldObject_Weapon.cs:
  376-403, ElementalDamageBonusPvPReduction).
- Spells: Data ID 28 Spell, Data ID 55 ProcSpell, the spell book; names from the index's
  `spell_names` (`Lookups.spell_names`), the number where it has none.
- Properties, words on one line: "<CreatureType> Slayer" Int 166 (bonus Float 138);
  "Crushing Blow" Float 136 CriticalMultiplier over 1 (WorldObject_Weapon.cs:361-372);
  "Biting Strike" Float 147 CriticalFrequency (284-344); "Resistance Cleaving: <type>"
  Int 263 with Float 157 (448-488); "Armor Cleaving" Float 155 IgnoreArmor present, its
  value unused (773-797); the ImbuedEffect bits of Int 179 and Int 303 by their enum's
  names (500-760); Attuned Int 114 and Bonded Int 33 by their enums' names (Normal shows
  nothing); Retained Bool 91, Ivoryable Bool 99, Dyeable Bool 100 (ACE's name Dyable)
  when True; "Unenchantable" Int 36 ResistMagic of 9999 or more (533, IsEnchantable).
- Wield requires: Int 158/159/160 and the sets 270-272, 273-275, 276-278; the type (enum
  WieldRequirement) decides how the second field reads (S/WorldObjects/Player_Inventory.cs:
  2083-2231): Skill and RawSkill a skill (buffed, and "base"), Attrib and RawAttrib an
  attribute, SecondaryAttrib and RawSecondaryAttrib a vital, Level, Training a skill and
  SkillAdvancementClass, CreatureType, HeritageType a HeritageGroup; IntStat and BoolStat
  (unused in PY16, :2199-2214) are shown as their numbers.
- Activation (S/WorldObjects/WorldObject_Use.cs:194-327): Data ID 37 ItemSkillLimit with
  Int 115 ItemSkillLevelLimit, arcane lore Int 109 ItemDifficulty, Int 366
  UseRequiresSkill with Int 367 UseRequiresSkillLevel, Int 369 UseRequiresLevel, heritage
  Int 188 HeritageGroup, Int 110 ItemAllegianceRankLimit.
- "This item cannot be sold." Bool 69 IsSellable False (missing = sellable).
- Spellcraft Int 106; Mana Int 108 (Int 107 / Int 108 where 107 is there); Mana cost
  "1 point per N seconds", N = 1 / -Float 5 ManaRate (S/WorldObjects/Player_Tick.cs:635-656).
- The description, String 16 LongDesc.

**A creature's rows:** Class Int 2 CreatureType, Level Int 25; under "From the weenie"
(not on the game's panel): XP Int 146 XpOverride, 0 when missing
(S/WorldObjects/Creature_Death.cs:168-205), Luminance Int 332, Loot tier from Data ID 35
DeathTreasureType through the index's `treasure_death_tier` (`Lookups.death_tier`),
Attacks the damage types of its body-part table's d_Type (S/WorldObjects/
Monster_Combat.cs:288-300); the six attributes, base = init_Level + level_From_C_P
(S/WorldObjects/Entity/CreatureAttribute.cs:38-41, 71-75, 93-97), as a grid.

**Pass 2 of a creature's rows**, every figure base, nothing worn, no
enchantments. D/ = Source/ACE.DatLoader/.

- Physics height, in the first group after Level: the Setup's Height (DID 1; read from
  the dat, D/FileTypes/SetupModel.cs:87-94) x DefaultScale (Float 39, none 1.0), as ACE's
  `PartArray.GetHeight` (S/Physics/PartArray.cs:189-192, `Setup._dat.Height * Scale.Z`;
  PhysicsObj.cs:565-569). Shown only when the dat's Setup was read (`Lookups.setups`).
- Health, Stamina and Mana, three boxes, each its maximum: the vital's init_Level +
  level_From_C_P + the attribute part (S/WorldObjects/Entity/CreatureVital.cs:30-33, 63-66,
  125-174, `GetMaxValue`, the value a monster spawns at: S/WorldObjects/Creature.cs:113-136).
  The part (S/Entity/AttributeFormula.cs:34-71): 0 when the formula's X is 0, else attribute
  Attr1 (+ Attr2 when not 0), divided by Z and rounded half away from zero when Z is not 1
  (ACE.Common/Extensions/FloatExtensions.cs:7-10, `MidpointRounding.AwayFromZero`, the
  division in single precision); W and Y are never used. An attribute there is its
  unenchanted Current (S/WorldObjects/Entity/CreatureAttribute.cs:93-97, 139-154): init_Level
  + level_From_C_P, at least 10 when that is 10 or more, else at least 1 - so a missing or 0
  attribute counts as 1 (a missing row is made at 0, :22-30). The vital is then at least 5
  when it is 5 or more, else at least 1 (CreatureVital.cs:169-171). The formulas are the dat's
  0x0E000003 (`core/dat/vitals.py`), passed in through the lookups (`Lookups.vitals`); without
  them the three a real dat has are used (`core.dat.vitals.BUILT_IN`) and the last line says why.
- Weaknesses, a line per damage type under the heads Weapon and Spell (`Group.table`), two
  figures as percent of normal damage, whole numbers, weakest first (the higher figure first):
  spell = Resist<T> (Float 64 Slash, 65 Pierce, 66 Bludgeon, 67 Fire, 68 Cold, 69 Acid, 70
  Electric, 166 Nether; none 1.0; under 0 counts 0: S/WorldObjects/SpellProjectile.cs:486,
  544, `Math.Max(0.0f, ...)`; S/WorldObjects/Creature_Properties.cs:185-205); weapon =
  that x the armour modifier (S/Entity/DamageEvent.cs:319-366): a part's modifier is
  CalcArmorMod(base_Armor x ArmorModVs<T>) (S/WorldObjects/Creature_BodyPart.cs:29-59;
  ArmorModVs Float 13 Slash, 14 Pierce, 15 Bludgeon, 16 Cold, 17 Fire, 18 Acid, 19 Electric,
  165 Nether, none 1.0, Creature_Properties.cs:160-183), K / (AL + K) above 0, 1 - AL / K
  below, K = 200 / 3 (S/WorldObjects/SkillFormula.cs:16-37). The part hit is rolled within
  one of the twelve quadrant columns, each part with a value above 0 weighted by it, a column
  summing to 0 an evade (S/Entity/BodyPartTable.cs:33-77; DamageEvent.cs:468-503): the
  modifier is averaged within each column by those weights, then over the columns that are
  not evades, alike - the modifier, not the armour. The body part's armor_Vs_* columns are
  never read in damage and are not used. The tip gives High, Medium and Low, each over its
  own four columns. With no body part (or every column 0) the spell figure alone, the weapon
  figure blank. "Without anything worn." under them. The
  creature's DamageResistRating, which scales every type alike, is not shown.

Words are plain English: an enum's member name split at its capitals ("LightWeapons" is
"Light Weapons"). Every row worked out from more than one property, or by a formula, has
a tip saying from what.
"""
import math
import re
from dataclasses import dataclass, field

from core.dat.vitals import BUILT_IN as BUILT_IN_VITALS, VITALS
from core.enums._generated import ENUMS

INT, INT64, BOOL, FLOAT, STRING, DID = ("weenie_properties_int", "weenie_properties_int64",
                                        "weenie_properties_bool", "weenie_properties_float",
                                        "weenie_properties_string", "weenie_properties_d_i_d")
ATTRIBUTES = "weenie_properties_attribute"
VITAL_ROWS = "weenie_properties_attribute_2nd"
BODY = "weenie_properties_body_part"
SPELL_BOOK = "weenie_properties_spell_book"

ITEM, CREATURE, OTHER = "item", "creature", "other"
# WeenieTypes ACE makes into a Creature (S/Factories/WorldObjectFactory.cs:50-59, 70-71, 128-131)
CREATURE_TYPES = frozenset(ENUMS["WeenieType"][n] for n in ("Creature", "Cow", "Vendor", "Pet", "CombatPet",
                                                             "GamePiece"))
MELEE = ENUMS["WeenieType"]["MeleeWeapon"]
MISSILE_TYPES = frozenset((ENUMS["WeenieType"]["MissileLauncher"], ENUMS["WeenieType"]["Missile"]))
MISSILE_KINDS = {8: "Bow", 9: "Crossbow", 10: "Thrown"}        # Int 353 WeaponType
UNENCHANTABLE = 9999                                            # Int 36 ResistMagic, WorldObject_Weapon.cs:533
# Creature_Missile.cs:404-433
METRES_TO_YARDS = 1.094
RANGE_FACTOR = 0.1020408163265306
RANGE_CAP = 85.0 / METRES_TO_YARDS
ATTRIBUTE_ORDER = ("Strength", "Endurance", "Coordination", "Quickness", "Focus", "Self")
FOOT = "Base values, no enchantments."
FROM_WEENIE = "From the weenie"
NOT_SOLD = "This item cannot be sold."
WIELD_SETS = ((158, 159, 160), (270, 271, 272), (273, 274, 275), (276, 277, 278))
SPELL, PROPERTY = "spell", "property"
VITAL_TYPES = {"Health": 1, "Stamina": 3, "Mana": 5}           # PropertyAttribute2nd MaxHealth, MaxStamina, MaxMana
ATTRIBUTE_IDS = {v: k for k, v in ENUMS["PropertyAttribute"].items()}
# where the vitals' formulas came from (`Lookups.vitals_from`)
FROM_DAT, NO_DAT, NOT_IN_DAT, READING, UNREADABLE = "dat", "no dat", "not in dat", "reading", "unreadable"
BUILT_IN_SAID = {NO_DAT: "Health, Stamina and Mana by the formulas built in: no client dat is set.",
                 NOT_IN_DAT: "Health, Stamina and Mana by the formulas built in: the dat has no vital table.",
                 READING: "Health, Stamina and Mana by the formulas built in until the dat is read.",
                 UNREADABLE: "Health, Stamina and Mana by the formulas built in: the dat could not be read."}
ARMOR_K = 200.0 / 3.0                                           # SkillFormula.cs:16, ArmorMod
# (type, Resist<T>, ArmorModVs<T>): Creature_Properties.cs:160-205
DAMAGE_TYPES = (("Slash", 64, 13), ("Pierce", 65, 14), ("Bludgeon", 66, 15), ("Fire", 67, 17), ("Cold", 68, 16),
                ("Acid", 69, 18), ("Electric", 70, 19), ("Nether", 166, 165))
# BodyPartTable.cs:33-54, in its order
COLUMNS = ("h_l_f", "m_l_f", "l_l_f", "h_r_f", "m_r_f", "l_r_f", "h_l_b", "m_l_b", "l_l_b", "h_r_b", "m_r_b", "l_r_b")
HEIGHTS = (("High", "h"), ("Medium", "m"), ("Low", "l"))
WEAKNESSES = "Weaknesses"
TABLE_HEAD = ("Weapon", "Spell")
NOTHING_WORN = "Without anything worn."
HEIGHT_LABEL = "Physics height"


@dataclass(frozen=True)
class Word:
    """One coloured word of a Spells or Properties row: its text, its tip and its kind."""
    text: str
    tip: str = ""
    kind: str = PROPERTY


@dataclass(frozen=True)
class Row:
    """A labelled row: `text`, or `words` (coloured, wrapping) in its place."""
    label: str
    text: str = ""
    tip: str = ""
    words: tuple = ()


@dataclass(frozen=True)
class Group:
    """Rows shown together, a thin gap before the next group; `heading` a small heading
    over them (the creature's "From the weenie"); `grid` (label, value, tip) cells drawn
    two to a line (the six attributes); `boxes` (label, value, tip) drawn as boxes side by
    side (Health, Stamina, Mana); `table` lines of a label and two figures under the column
    heads TABLE_HEAD (Weaknesses), drawn before `rows`."""
    rows: tuple = ()
    heading: str = ""
    grid: tuple = ()
    boxes: tuple = ()
    table: tuple = ()                # (label, figure, figure, tip) lines under TABLE_HEAD (the weaknesses)


@dataclass(frozen=True)
class Inspect:
    """What the Inspector shows of one weenie, below its icon and its view."""
    kind: str = OTHER
    name: str = ""
    sub: str = ""                    # "<WCID> · Melee weapon"
    groups: tuple = ()
    foot: str = ""                   # said when there are rows


class Lookups:
    """The index's lookups with what the dat gave beside them: `vitals` the three formulas
    ({"Health": core.dat.vitals.Formula, ...}, None: the built-in ones), `vitals_from` where
    they came from (FROM_DAT, NO_DAT, NOT_IN_DAT, READING, UNREADABLE), `setups` {Setup id: its Height}.
    Everything else (`spell_names`, `death_tier`) is the base lookups'."""

    def __init__(self, base=None, vitals=None, vitals_from=NO_DAT, setups=None):
        self._base = base
        self.vitals = vitals
        self.vitals_from = vitals_from
        self.setups = dict(setups or {})

    def __getattr__(self, name):
        if name.startswith("_") or self._base is None:
            raise AttributeError(name)
        return getattr(self._base, name)


# ---- words -------------------------------------------------------------------------------
_CAPS = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def spaced(name):
    """"LightWeapons" -> "Light Weapons"; "PKModifier" -> "PK Modifier"."""
    return _CAPS.sub(" ", str(name))


def enum_words(enum, value):
    """The member of `enum` with that value, in words; "<enum> <value>" where it has none."""
    for k, v in ENUMS.get(enum, {}).items():
        if v == value:
            return spaced(k)
    return f"{spaced(enum)} {value}"


def flag_words(enum, value, skip=("Undef",)):
    """The single-bit members of a flag enum set in `value`, in words, in the enum's order.
    Bits the enum does not name are said as a number."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return []
    out, seen = [], 0
    for k, v in ENUMS.get(enum, {}).items():
        if k in skip or v <= 0 or v & (v - 1):
            continue                     # a combined member (Physical, Elemental) or nothing
        if value & v:
            out.append(spaced(k))
            seen |= v
    rest = value & ~seen
    if rest > 0:
        out.append(f"{spaced(enum)} {rest}")
    return out


def number(v):
    """A whole number with commas; a fraction to two places, its trailing zeros cut."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f == int(f):
        return f"{int(f):,}"
    return f"{f:,.2f}".rstrip("0").rstrip(".")


def percent(p):
    """+N% / -N%, to one place where it is not whole."""
    p = round(p, 1)
    if p == int(p):
        p = int(p)
    return f"{'+' if p >= 0 else '-'}{abs(p)}%"


def range_yards(velocity):
    """Range in yards from MaximumVelocity (Creature_Missile.cs:404-433): metres = v^2 x
    0.10204..., at most 85 yards' worth, in yards rounded down to a multiple of 5 from 10
    up, else up to a whole yard. Worked in single precision as ACE's floats are."""
    m = min(_f32(_f32(velocity) ** 2 * RANGE_FACTOR), RANGE_CAP)
    y = _f32(m * METRES_TO_YARDS)
    if y >= 10.0:
        y -= math.fmod(y, 5.0)
    else:
        y = math.ceil(y)
    return int(round(y))


def _f32(x):
    import struct
    return struct.unpack("f", struct.pack("f", float(x)))[0]


# ---- reading the weenie --------------------------------------------------------------------
class _Props:
    def __init__(self, weenie):
        self.t = {t: weenie.props(t) for t in (INT, INT64, BOOL, FLOAT, STRING, DID)}

    def i(self, k):
        return self.t[INT].get(k)

    def f(self, k):
        return self.t[FLOAT].get(k)

    def b(self, k):
        return self.t[BOOL].get(k)

    def s(self, k):
        return self.t[STRING].get(k)

    def d(self, k):
        return self.t[DID].get(k)


def kind_of(weenie):
    if weenie is None:
        return OTHER
    return CREATURE if weenie.type in CREATURE_TYPES else ITEM


def rows_of(weenie, lookups=None):
    """The Inspector's rows for `weenie` (None: nothing). `lookups` gives `spell_names` and
    `death_tier` ({int: ...}); without it a spell is its number and a loot tier unknown."""
    if weenie is None:
        return Inspect()
    p = _Props(weenie)
    kind = kind_of(weenie)
    name = weenie.name or ""
    if kind == CREATURE:
        groups = _creature(weenie, p, lookups)
        sub = f"{weenie.class_id} · Creature"
    else:
        groups = _item(weenie, p, lookups)
        sub = f"{weenie.class_id} · {enum_words('WeenieType', weenie.type)}"
        if not groups:
            kind = OTHER
    foot = FOOT if groups else ""
    if kind == CREATURE and getattr(lookups, "vitals_from", NO_DAT) != FROM_DAT:
        foot += " " + BUILT_IN_SAID.get(getattr(lookups, "vitals_from", NO_DAT), BUILT_IN_SAID[NO_DAT])
    return Inspect(kind, name, sub, tuple(g for g in groups if g.rows or g.grid or g.boxes or g.table), foot)


# ---- an item -----------------------------------------------------------------------------
def _item(w, p, lookups):
    groups = []
    g = []
    if p.i(19) is not None:
        g.append(Row("Value", number(p.i(19))))
    if p.i(5) is not None:
        g.append(Row("Burden", number(p.i(5))))
    groups.append(Group(tuple(g)))
    groups.append(Group(tuple(_weapon(w, p))))
    groups.append(Group(tuple(_bonuses(p))))
    g = []
    spells = _spells(w, p, lookups)
    if spells:
        g.append(Row("Spells", words=spells))
    props = _properties(p)
    if props:
        g.append(Row("Properties", words=props))
    groups.append(Group(tuple(g)))
    g = []
    wield = _wield(p)
    if wield:
        g.append(Row("Wield requires", "\n".join(t for t, _ in wield), "\n".join(tip for _, tip in wield)))
    act = _activation(p)
    if act:
        g.append(Row("Activation", "\n".join(t for t, _ in act), "\n".join(tip for _, tip in act)))
    groups.append(Group(tuple(g)))
    if p.b(69) is False:
        groups.append(Group((Row("", NOT_SOLD, "IsSellable (Bool 69) is False"),)))
    g = []
    if p.i(106) is not None:
        g.append(Row("Spellcraft", number(p.i(106))))
    if p.i(108) is not None:
        if p.i(107) is not None:
            g.append(Row("Mana", f"{number(p.i(107))} / {number(p.i(108))}",
                         "ItemCurMana (Int 107) / ItemMaxMana (Int 108)"))
        else:
            g.append(Row("Mana", number(p.i(108)), "ItemMaxMana (Int 108)"))
    rate = p.f(5)
    if rate is not None and rate < 0:
        g.append(Row("Mana cost", f"1 point per {number(round(1.0 / -rate, 2))} seconds",
                     f"1 / -ManaRate (Float 5, {number(rate)}): the mana it burns each second while worn"))
    groups.append(Group(tuple(g)))
    if p.s(16):
        groups.append(Group((Row("", str(p.s(16)), "LongDesc (String 16)"),)))
    return [g for g in groups if g.rows]


def _weapon(w, p):
    melee, missile = w.type == MELEE, w.type in MISSILE_TYPES
    if not (melee or missile):
        return []                        # a Caster, or no weapon: no weapon profile (AppraiseInfo.cs:675-676)
    out = []
    if p.i(48) is not None:
        skill = enum_words("Skill", p.i(48))
        tip = "WeaponSkill (Int 48)"
        if missile and p.i(353) in MISSILE_KINDS:
            skill += f" ({MISSILE_KINDS[p.i(353)]})"
            tip += " and WeaponType (Int 353)"
        out.append(Row("Skill", skill, tip))
    types = ", ".join(flag_words("DamageType", p.i(45) or 0))
    if melee and p.i(44) is not None:
        hi = p.i(44)
        var = p.f(22) or 0.0
        lo = hi * (1.0 - var)
        text = f"{number(round(lo, 2))} - {number(hi)}" + (f", {types}" if types else "")
        out.append(Row("Damage", text, f"The most is Damage (Int 44); the least is that x (1 - DamageVariance "
                                       f"(Float 22, {number(var)})); the kind DamageType (Int 45)"))
    if missile:
        if p.i(44) is not None:
            out.append(Row("Damage bonus", number(p.i(44)), "Damage (Int 44)"))
        if p.f(63) is not None:
            out.append(Row("Damage modifier", percent((p.f(63) - 1.0) * 100.0),
                           f"DamageMod (Float 63, {number(p.f(63))}): (it - 1) x 100"))
        if p.f(26) is not None:
            out.append(Row("Range", f"{range_yards(p.f(26))} yds.",
                           f"MaximumVelocity (Float 26, {number(p.f(26))}) squared x 0.102 metres, at most 85 "
                           "yards, in yards rounded down to 5"))
        if p.i(50):
            ammo = ", ".join(flag_words("AmmoType", p.i(50), skip=("None",))).lower()
            out.append(Row("Ammunition", f"Uses {ammo} as ammunition", "AmmoType (Int 50)"))
    if p.i(49) is not None:
        out.append(Row("Speed", number(p.i(49)), "WeaponTime (Int 49)"))
    return out


def _bonuses(p):
    out = []
    for label, k in (("Attack", 62), ("Melee defense", 29), ("Missile defense", 149), ("Magic defense", 150)):
        v = p.f(k)
        if v is not None and round((v - 1.0) * 100.0, 1) != 0:
            out.append(Row(label, percent((v - 1.0) * 100.0), f"{_fname(k)} (Float {k}, {number(v)}): (it - 1) x 100"))
    v = p.f(144)
    if v is not None and round(v * 100.0, 1) != 0:
        out.append(Row("Mana conversion", percent(v * 100.0),
                       f"ManaConversionMod (Float 144, {number(v)}) x 100: ACE adds it to 1"))
    m = p.f(152)
    if m is not None and round((m - 1.0) * 100.0, 1) != 0:
        kind = ", ".join(flag_words("DamageType", p.i(45) or 0)) or "its"
        out.append(Row(f"Damage bonus for {kind} spells", f"vs. Monsters {percent((m - 1.0) * 100.0)}, "
                       f"vs. Players {percent((m - 1.0) * 50.0)}",
                       f"ElementalDamageMod (Float 152, {number(m)}): (it - 1) x 100, against a player half that; "
                       "the kind DamageType (Int 45)"))
    return out


def _fname(k):
    return next((n for n, v in ENUMS["PropertyFloat"].items() if v == k), str(k))


def _spells(w, p, lookups):
    names = getattr(lookups, "spell_names", None) or {}
    out = []

    def said(sid):
        return names.get(sid) or f"Spell {sid}"
    if p.d(28):
        out.append(Word(said(p.d(28)), f"Spell (Data ID 28): spell {p.d(28)}", SPELL))
    if p.d(55):
        out.append(Word(said(p.d(55)), f"ProcSpell (Data ID 55): spell {p.d(55)}", SPELL))
    for r in w.rows(SPELL_BOOK):
        sid = r.get("spell")
        if isinstance(sid, int):
            out.append(Word(said(sid), f"Spell book: spell {sid}, probability {number(r.get('probability'))}", SPELL))
    return tuple(out)


def _properties(p):
    out = []
    if p.i(166):
        bonus = p.f(138)
        out.append(Word(f"{enum_words('CreatureType', p.i(166))} Slayer",
                        f"SlayerCreatureType (Int 166)" + (f", bonus SlayerDamageBonus (Float 138, {number(bonus)})"
                                                           if bonus is not None else "")))
    if p.f(136) is not None and p.f(136) > 1:
        out.append(Word("Crushing Blow", f"CriticalMultiplier (Float 136, {number(p.f(136))})"))
    if p.f(147) is not None:
        out.append(Word("Biting Strike", f"CriticalFrequency (Float 147, {number(p.f(147))})"))
    if p.i(263):
        out.append(Word(f"Resistance Cleaving: {', '.join(flag_words('DamageType', p.i(263)))}",
                        "ResistanceModifierType (Int 263)" + (f", ResistanceModifier (Float 157, {number(p.f(157))})"
                                                              if p.f(157) is not None else "")))
    if p.f(155) is not None:
        out.append(Word("Armor Cleaving", f"IgnoreArmor (Float 155) is there; ACE does not use its value"))
    for k in (179, 303):
        for word in flag_words("ImbuedEffectType", p.i(k) or 0):
            out.append(Word(word, f"{'ImbuedEffect' if k == 179 else 'ImbuedEffect2'} (Int {k})"))
    if p.i(114):
        out.append(Word(enum_words("AttunedStatus", p.i(114)), "Attuned (Int 114)"))
    if p.i(33):
        b = enum_words("BondedStatus", p.i(33))
        out.append(Word(b if p.i(33) == 1 else f"Bonded: {b}", "Bonded (Int 33)"))
    for k, word in ((91, "Retained"), (99, "Ivoryable"), (100, "Dyeable")):
        if p.b(k) is True:
            out.append(Word(word, f"{'Dyable' if k == 100 else word} (Bool {k})"))
    if p.i(36) is not None and p.i(36) >= UNENCHANTABLE:
        out.append(Word("Unenchantable", f"ResistMagic (Int 36, {number(p.i(36))}) of {UNENCHANTABLE:,} or more"))
    return tuple(out)


def _wield(p):
    """(text, tip) a requirement set: Player_Inventory.cs:2083-2231."""
    out = []
    for kt, kf, kd in WIELD_SETS:
        req = p.i(kt)
        if not req:
            continue
        field_, diff = p.i(kf) or 0, p.i(kd) or 0
        name = next((n for n, v in ENUMS["WieldRequirement"].items() if v == req), None)
        tip = f"WieldRequirements (Int {kt}) {name or req}, WieldSkillType (Int {kf}) {field_}, WieldDifficulty (Int {kd}) {diff}"
        if name in ("Skill", "RawSkill"):
            text = f"{'base ' if name == 'RawSkill' else ''}{enum_words('Skill', field_)} {number(diff)}"
        elif name in ("Attrib", "RawAttrib"):
            text = f"{'base ' if name == 'RawAttrib' else ''}{enum_words('PropertyAttribute', field_)} {number(diff)}"
        elif name in ("SecondaryAttrib", "RawSecondaryAttrib"):
            text = (f"{'base ' if name == 'RawSecondaryAttrib' else ''}"
                    f"{enum_words('PropertyAttribute2nd', field_)} {number(diff)}")
        elif name == "Level":
            text = f"Level {number(diff)}"
        elif name == "Training":
            text = f"{enum_words('Skill', field_)} {enum_words('SkillAdvancementClass', diff).lower()}"
        elif name == "CreatureType":
            text = f"a {enum_words('CreatureType', diff)}"
        elif name == "HeritageType":
            text = enum_words("HeritageGroup", diff)
        else:
            text = f"{spaced(name) if name else 'Requirement ' + str(req)}: {field_}, {number(diff)}"
        out.append((text, tip))
    return out


def _activation(p):
    """(text, tip) a requirement: WorldObject_Use.cs:194-327."""
    out = []
    if p.d(37) is not None and p.i(115) is not None:
        out.append((f"{enum_words('Skill', p.d(37))} {number(p.i(115))}",
                    "ItemSkillLimit (Data ID 37) and ItemSkillLevelLimit (Int 115)"))
    if p.i(109) is not None:
        out.append((f"Arcane Lore {number(p.i(109))}", "ItemDifficulty (Int 109)"))
    if p.i(366) is not None:
        lvl = p.i(367)
        out.append((f"{enum_words('Skill', p.i(366))} trained" + (f", {number(lvl)}" if lvl is not None else ""),
                    "UseRequiresSkill (Int 366)" + (" and UseRequiresSkillLevel (Int 367)" if lvl is not None else "")))
    if p.i(369) is not None:
        out.append((f"Level {number(p.i(369))}", "UseRequiresLevel (Int 369)"))
    if p.i(188):
        out.append((f"{enum_words('HeritageGroup', p.i(188))} only", "HeritageGroup (Int 188)"))
    if p.i(110) is not None:
        out.append((f"Allegiance rank {number(p.i(110))}", "ItemAllegianceRankLimit (Int 110)"))
    return out


# ---- a creature --------------------------------------------------------------------------
def _creature(w, p, lookups):
    groups = []
    g = []
    if p.i(2) is not None:
        g.append(Row("Class", enum_words("CreatureType", p.i(2)), "CreatureType (Int 2)"))
    if p.i(25) is not None:
        g.append(Row("Level", number(p.i(25)), "Level (Int 25)"))
    height = _height(p, lookups)
    if height is not None:
        g.append(height)
    groups.append(Group(tuple(g)))
    groups.append(Group(boxes=tuple(_vitals(w, lookups))))
    g = [Row("XP", number(p.i(146) or 0), "XpOverride (Int 146); none is 0, as ACE reads it")]
    if p.i(332) is not None:
        g.append(Row("Luminance", number(p.i(332)), "LuminanceAward (Int 332)"))
    tier = p.d(35)
    if tier:
        tiers = getattr(lookups, "death_tier", None) or {}
        got = tiers.get(tier)
        g.append(Row("Loot tier", str(got) if got is not None else "not known",
                     f"DeathTreasureType (Data ID 35) {tier}: "
                     + ("the tier of that death treasure table" if got is not None else
                        "no death treasure table of that number in Base ACE")))
    dtype = 0
    for r in w.rows(BODY):
        v = r.get("d_Type")
        if isinstance(v, int):
            dtype |= v
    attacks = flag_words("DamageType", dtype)
    if attacks:
        g.append(Row("Attacks", ", ".join(attacks), "The damage types (d_Type) of its body parts"))
    groups.append(Group(tuple(g), FROM_WEENIE))
    cells = {}
    for r in w.rows(ATTRIBUTES):
        name = next((n for n, v in ENUMS["PropertyAttribute"].items() if v == r.get("type")), None)
        if name in ATTRIBUTE_ORDER:
            base = (r.get("init_Level") or 0) + (r.get("level_From_C_P") or 0)
            cells[name] = (name, number(base), f"init_Level {r.get('init_Level') or 0} + "
                                               f"level_From_C_P {r.get('level_From_C_P') or 0}")
    if cells:
        groups.append(Group(grid=tuple(cells[n] for n in ATTRIBUTE_ORDER if n in cells)))
    groups.append(Group((Row("", NOTHING_WORN, "Base armour and resistances: no armour or clothing worn, "
                                               "no enchantments"),), WEAKNESSES, table=tuple(_weaknesses(w, p))))
    return groups


def _height(p, lookups):
    """The physics height row, or None where the dat's Setup was not read."""
    sid = p.d(1)
    got = (getattr(lookups, "setups", None) or {}).get(sid) if sid else None
    if got is None:
        return None
    scale = p.f(39)
    s = 1.0 if scale is None else float(scale)
    return Row(HEIGHT_LABEL, f"{got * s:.2f} m",
               f"The Setup's Height (DID 1, 0x{sid:08X}: {got:.2f} m in the dat) x DefaultScale (Float 39, "
               + (f"{number(scale)}" if scale is not None else "none, 1") + "): ACE's physics height, not the model's")


# ---- Health, Stamina, Mana ---------------------------------------------------------------
def attribute_current(base):
    """An attribute as the vitals' formula reads it, unenchanted: its base, at least 10 when
    that is 10 or more, else at least 1 (CreatureAttribute.cs:139-154)."""
    return max(10 if base >= 10 else 1, base)


def vital_part(formula, attributes):
    """The attribute part of a vital (AttributeFormula.cs:55-71): `attributes` {attribute id:
    its base}; a missing one is 0 (a row made at 0). Returns (part, words)."""
    if not formula.x:
        return 0, "0 (the formula's X is 0)"
    a1 = attribute_current(attributes.get(formula.attr1, 0))
    total = a1
    said = f"{ATTRIBUTE_IDS.get(formula.attr1, f'attribute {formula.attr1}')} {a1}"
    if formula.attr2:
        a2 = attribute_current(attributes.get(formula.attr2, 0))
        total += a2
        said += f" + {ATTRIBUTE_IDS.get(formula.attr2, f'attribute {formula.attr2}')} {a2}"
    if formula.z != 1:
        if not formula.z:
            return 0, said + " / 0: no part"
        total = _round_away(_f32(_f32(total) / formula.z))
        said = f"({said}) / {formula.z}, rounded"
    return total, said


def vital_max(init, ranks, part):
    """A vital's maximum, unenchanted (CreatureVital.cs:125-174): init_Level + level_From_C_P
    + the part, at least 5 when it is 5 or more, else at least 1."""
    total = init + ranks + part
    return max(5 if total >= 5 else 1, total)


def _round_away(x):
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def _vitals(w, lookups):
    formulas = getattr(lookups, "vitals", None) or BUILT_IN_VITALS
    attrs = {}
    for r in w.rows(ATTRIBUTES):
        if isinstance(r.get("type"), int):
            attrs[r["type"]] = (r.get("init_Level") or 0) + (r.get("level_From_C_P") or 0)
    own = {r.get("type"): r for r in w.rows(VITAL_ROWS)}
    out = []
    for name in VITALS:
        r = own.get(VITAL_TYPES[name]) or {}
        init, ranks = r.get("init_Level") or 0, r.get("level_From_C_P") or 0
        part, said = vital_part(formulas[name], attrs)
        top = vital_max(init, ranks, part)
        tip = f"init_Level {init} + level_From_C_P {ranks} + {part} from {said}"
        if top != init + ranks + part:
            tip += f"; at least {top}, as ACE keeps it"
        out.append((name, number(top), tip + ". The most it has, and what it spawns with"))
    return out


# ---- weaknesses ----------------------------------------------------------------------------
def armor_mod(al):
    """CalcArmorMod (SkillFormula.cs:26-36)."""
    if al > 0:
        return ARMOR_K / (al + ARMOR_K)
    if al < 0:
        return 1.0 - al / ARMOR_K
    return 1.0


def columns_of(parts):
    """{column: ([(part's index, weight)], their weights' sum)} for every column that is not an
    evade: the parts with a weight above 0 in it (BodyPartTable.cs:33-54). A column with none, or
    summing to 0, is an evade and is left out. Worked out once for all eight types."""
    out = {}
    for col in COLUMNS:
        hits = [(i, weights[col]) for i, (_base, weights) in enumerate(parts) if (weights.get(col) or 0.0) > 0]
        tot = sum(w for _i, w in hits)
        if tot > 0:
            out[col] = (hits, tot)
    return out


def column_mods(parts, armor_vs, cols=None):
    """{column: the armour modifier averaged over its parts by their weights} for every column
    that is not an evade. `parts`: (base_Armor, {column: weight}); `cols` columns_of(parts)."""
    cols = columns_of(parts) if cols is None else cols
    mods = [armor_mod(base * armor_vs) for base, _w in parts]
    return {col: sum(mods[i] * w for i, w in hits) / tot for col, (hits, tot) in cols.items()}


def _pct(x):
    return f"{_round_away(x * 100.0)}%"


def _weaknesses(w, p):
    parts = []
    for r in w.rows(BODY):
        weights = {c: float(r.get(c) or 0.0) for c in COLUMNS}
        parts.append((float(r.get("base_Armor") or 0), weights))
    found = []
    cols_of = columns_of(parts)
    by_mod = {}                                 # ArmorModVs -> its column modifiers: types sharing one work it out once
    for name, rk, ak in DAMAGE_TYPES:
        resist = p.f(rk)
        rv = 1.0 if resist is None else max(0.0, float(resist))
        rsaid = (f"Resist{name} (Float {rk}, {number(resist)}" + (", under 0 counts 0)" if resist < 0 else ")")
                 if resist is not None else f"Resist{name} (Float {rk}) none, 1")
        avs = p.f(ak)
        av = 1.0 if avs is None else float(avs)
        cols = by_mod.get(av)
        if cols is None:
            cols = by_mod[av] = column_mods(parts, av, cols_of)
        spell = rv
        if cols:
            mean = sum(cols.values()) / len(cols)
            weapon = rv * mean
            heights = []
            for word, h in HEIGHTS:
                hc = [v for c, v in cols.items() if c[0] == h]
                heights.append(f"{word} {_pct(rv * sum(hc) / len(hc))}" if hc else f"{word}: no part to hit")
            figures = (_pct(weapon), _pct(spell))
            tip = (f"Weapon: {rsaid} x the armour modifier, {mean:.3f}, averaged over the {len(cols)} quadrant "
                   f"columns that are not evades; each part's armour is its base_Armor x ArmorModVs{name} (Float {ak}, "
                   + (number(avs) if avs is not None else "none, 1") + "). " + ", ".join(heights)
                   + f".\nSpell: {rsaid} alone.")
            key = weapon
        else:
            figures = ("", _pct(spell))
            tip = f"Spell: {rsaid} alone. No body part to hit, so no weapon figure."
            key = spell
        found.append((key, (name,) + figures + (tip,)))
    found.sort(key=lambda kr: -kr[0])          # weakest first; ties keep Slash ... Nether
    return [r for _, r in found]
