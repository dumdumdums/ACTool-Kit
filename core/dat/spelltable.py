"""The spell table (0x0E00000E): every spell, and the icon each one shows.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    SpellTable.cs:20-23     uint32 id, then the spells as a packed hash table,
                            then the spell sets (not read here)
    UnpackableExtensions    a packed hash table is a uint16 count and a uint16
      .cs:122-135           bucket size, then count entries of uint32 key + item
    SpellBase.cs:58-113     one spell, below
    BinaryReader            an obfuscated string is a uint16 length and that many
      Extensions.cs:85-96   bytes with their nibbles swapped (0xAB -> 0xBA),
                            in code page 1252
    BinaryReader            AlignBoundary moves to the next multiple of 4 -
      Extensions.cs:12-19   counted from the start of the file, because the
                            stream ACE hands Unpack is the file's own buffer
                            (DatDatabase.cs:76)

One spell:

    name          obfuscated string, then align to 4
    description   obfuscated string, then align to 4
    school, ICON, category, bitfield, base mana      5 x uint32
    range constant, range mod                        2 x float
    power                                            uint32
    economy mod                                      float
    formula version                                  uint32
    component loss                                   float
    meta spell type, meta spell id                   2 x uint32
    if type is Enchantment (1) or FellowEnchantment (12):
                  duration double, degrade modifier float, degrade limit float
    if type is PortalSummon (7):
                  portal lifetime double
    components                                       8 x uint32
    caster, target, fizzle effects                   3 x uint32
    recovery interval                                double
    recovery amount                                  float
    display order, target type, mana mod             3 x uint32

The target type is the spell's NonComponentTargetType (SpellBase.cs:112): 0 for
a spell cast with no target, 16 for the one every targeted projectile has on
a real dat. It is the 2nd of the last three uint32 of the fixed tail, so
60 bytes into the 68-byte tail (`_TARGET_AT`). `Spell.target_type` keeps it for
`core/traps.py`, which offers a hidden caster only projectiles whose target
type is 0 (EmoteManager.cs:1889-1900 picks the target by it; SpellProperties.cs:228).

The SpellType numbers are declaration order in ACE.Entity/Enum/SpellType.cs,
which gives them no explicit values: Undef 0, Enchantment 1, ... PortalSummon
7, ... FellowEnchantment 12.

The icon sits after two variable-length strings, so one byte wrong anywhere
before it puts every spell after it on the wrong bytes. The names are the check:
a wrong offset turns them to noise at once, and the toolkit already knows 6,266
spell names from ACE-World to compare them against.
"""
import struct

FILE_ID = 0x0E00000E

ENCHANTMENT, PORTAL_SUMMON, FELLOW_ENCHANTMENT = 1, 7, 12

_FIXED = struct.Struct("<5I2fIfIf2I")      # school .. meta spell id, 52 bytes
_TAIL = 8 * 4 + 3 * 4 + 8 + 4 + 3 * 4      # components .. mana mod, 68 bytes
_TARGET_AT = _TAIL - 8                       # the target type: 2nd of the last three uint32


class SpellTableError(Exception):
    pass


class Spell:
    __slots__ = ("spell_id", "name", "description", "school", "icon",
                 "category", "spell_type", "target_type")

    def __init__(self, spell_id, name, description, school, icon, category,
                 spell_type, target_type=0):
        self.spell_id = spell_id
        self.name = name
        self.description = description
        self.school = school
        self.icon = icon
        self.category = category
        self.spell_type = spell_type
        self.target_type = target_type


def _string(blob, at):
    """An obfuscated string at `at`, and where the next field starts."""
    if at + 2 > len(blob):
        raise SpellTableError(f"a string's length runs off the end at {at}")
    n = struct.unpack_from("<H", blob, at)[0]
    at += 2
    if at + n > len(blob):
        raise SpellTableError(f"a string of {n} bytes runs off the end at {at}")
    raw = bytes(((b >> 4) | (b << 4)) & 0xFF for b in blob[at:at + n])
    at += n
    at += (-at) % 4                          # align to 4 from the file's start
    return raw.decode("cp1252", errors="replace"), at


def read(blob):
    """Every spell in a 0x0E00000E file, as {spell id: Spell}."""
    if len(blob) < 8:
        raise SpellTableError("too short to be the spell table")
    own = struct.unpack_from("<I", blob, 0)[0]
    if own != FILE_ID:
        raise SpellTableError(f"this file says it is 0x{own:08X}, not the spell table")
    count, _buckets = struct.unpack_from("<HH", blob, 4)
    at = 8
    spells = {}
    for n in range(count):
        if at + 4 > len(blob):
            raise SpellTableError(f"spell {n} of {count} starts past the end")
        key = struct.unpack_from("<I", blob, at)[0]
        at += 4
        name, at = _string(blob, at)
        desc, at = _string(blob, at)
        if at + _FIXED.size > len(blob):
            raise SpellTableError(f"spell {key} runs off the end")
        (school, icon, category, _bits, _mana, _rc, _rm, _power, _econ,
         _formula, _loss, spell_type, _meta_id) = _FIXED.unpack_from(blob, at)
        at += _FIXED.size
        if spell_type in (ENCHANTMENT, FELLOW_ENCHANTMENT):
            at += 8 + 4 + 4
        elif spell_type == PORTAL_SUMMON:
            at += 8
        if at + _TAIL > len(blob):
            raise SpellTableError(f"spell {key} runs off the end")
        target = struct.unpack_from("<I", blob, at + _TARGET_AT)[0]
        at += _TAIL
        spells[key] = Spell(key, name, desc, school, icon, category, spell_type, target)
    return spells
