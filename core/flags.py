"""Bitfield values: taking them apart and putting them back together.

A flags property is one number standing for several choices - `PhysicsState` 1032 is
`ReportCollisions, Gravity` - and a dropdown of base values cannot express that. What
a person needs is the list of bits, not a longer list of combinations: 25 flags make
33 million combinations, and no dropdown is going to hold them.

So this splits an enum into the single-bit members worth ticking and the composite
members that are really shorthand for several bits at once (`RegenLocationType`
declares `SpecificTreasure = 68`, which is `Specific | Treasure`). Nothing here is
Qt-aware; `core/flagpicker.py` is the widget built on it.
"""
from .enums._generated import ENUMS
from .enums._sqlmaps import FLAGS
from .weenie.csfmt import coerce, enum_to_string

# re-exported so the widget has one import for everything it needs
coerce_value = coerce


def is_flag_enum(enum_name):
    return bool(enum_name) and enum_name in FLAGS


def _members(enum_name):
    return ENUMS.get(enum_name) or {}


def single_bits(enum_name):
    """[(value, name)] for members that are exactly one bit, lowest bit first.

    These are the tick boxes. A member of 0 is not a bit, and composite members are
    left out so ticking cannot mean two things at once.
    """
    seen, out = set(), []
    for name, value in _members(enum_name).items():
        if not isinstance(value, int) or value == 0:
            continue
        v = value & 0xFFFFFFFF
        if v & (v - 1):                      # more than one bit set
            continue
        if v in seen:
            continue
        seen.add(v)
        out.append((value, name))
    out.sort(key=lambda p: p[0] & 0xFFFFFFFF)
    return out


def composites(enum_name):
    """[(value, name)] for members that are several bits at once, smallest first."""
    seen, out = set(), []
    for name, value in _members(enum_name).items():
        if not isinstance(value, int) or value == 0:
            continue
        v = value & 0xFFFFFFFF
        if not (v & (v - 1)):
            continue
        if v in seen:
            continue
        seen.add(v)
        out.append((value, name))
    out.sort(key=lambda p: p[0] & 0xFFFFFFFF)
    return out


def zero_member(enum_name):
    """(value, name) for the enum's `None`/`Undef` member, if it has one."""
    for name, value in _members(enum_name).items():
        if value == 0:
            return value, name
    return None


def set_bits(enum_name, value):
    """Which single-bit members are present in a value."""
    if value is None:
        return []
    v = coerce(enum_name, value) & 0xFFFFFFFF
    return [(bv, name) for bv, name in single_bits(enum_name)
            if (bv & 0xFFFFFFFF) and (v & (bv & 0xFFFFFFFF)) == (bv & 0xFFFFFFFF)]


def leftover(enum_name, value):
    """Bits in a value that no single-bit member accounts for, or 0.

    Worth showing rather than hiding: it is how you find out a value carries
    something this enum has never heard of.
    """
    if value is None:
        return 0
    v = coerce(enum_name, value) & 0xFFFFFFFF
    for bv, _name in single_bits(enum_name):
        v &= ~(bv & 0xFFFFFFFF)
    return v


def combine(enum_name, values):
    """Fold ticked members into one number, in the enum's own width and sign."""
    total = 0
    for v in values:
        total |= int(v) & 0xFFFFFFFF
    return coerce(enum_name, total)


def toggled(enum_name, value, bit, on):
    """`value` with one bit turned on or off."""
    v = (coerce(enum_name, value or 0)) & 0xFFFFFFFF
    b = int(bit) & 0xFFFFFFFF
    v = (v | b) if on else (v & ~b)
    return coerce(enum_name, v)


def to_column(value, bits=32, signed=True):
    """Fit a combined value into the SQL column that will hold it.

    The enum and the column do not always agree: `ImbuedEffectType` is declared
    `uint` and `IgnoreAllArmor` is 0x80000000, but the `weenie_properties_int`
    column is a signed 32-bit int and ACE writes `-2147483648`. Ticking a box has
    to produce the number the file wants, not the number the enum says.
    """
    if value is None:
        return None
    v = int(value) & ((1 << bits) - 1)
    if signed and v >= (1 << (bits - 1)):
        v -= 1 << bits
    return v


def describe(enum_name, value):
    """"1032  ReportCollisions, Gravity" - the number and what it means."""
    if value is None:
        return ""
    name = enum_to_string(enum_name, value)
    return f"{value}  {name}" if name else str(value)
