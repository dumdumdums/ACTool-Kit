"""Bitfield values: taking them apart and putting them back together.

A flags property is one number standing for several choices - `PhysicsState` 1032 is
`ReportCollisions, Gravity` - and a dropdown of base values cannot express that. What
a person needs is the list of bits, not a longer list of combinations: 25 flags make
33 million combinations, and no dropdown is going to hold them.

So this takes from an enum the single-bit members worth ticking, leaving out the
composite members that are really shorthand for several bits at once (`RegenLocationType`
declares `SpecificTreasure = 68`, which is `Specific | Treasure`). Nothing here is
Qt-aware; `core/flagpicker.py` is the widget built on it.
"""
import re

from .enums._generated import ENUMS
from .enums._sqlmaps import FLAGS
from .weenie.csfmt import coerce, enum_to_string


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


def read(enum_name, text):
    """(value, why not) for what was typed in a flags cell.

    The cell shows "2  Wield" (`describe`), and what it shows must read back; so a
    number at the front is the value, as before, and otherwise the words are the
    enum's own member names, any case, one or several between commas, spaces, "|"
    or "+" ("wield", "Contain, Treasure", "ContainTreasure"). Blank is (None, ""): the
    cell cleared on purpose. Anything else is (None, a sentence saying why), so a
    caller keeps the value it had rather than taking None for a word it could not
    read.
    """
    t = (text or "").strip()
    if not t:
        return None, ""
    head = t.split()[0].rstrip(",")
    try:
        return (int(head, 16) if head.lower().startswith("0x") else int(head)), ""
    except ValueError:
        pass
    by = {n.lower(): v for n, v in _members(enum_name).items() if isinstance(v, int)}
    words = [w for w in re.split(r"[,|+\s]+", t) if w]
    unknown = [w for w in words if w.lower() not in by]
    if unknown:
        some = ", ".join(n for _v, n in single_bits(enum_name)[:3])
        return None, (f"\"{unknown[0]}\" is not a {enum_name} name; type a number or "
                      f"names such as {some}" if some else
                      f"\"{unknown[0]}\" is not a number")
    return combine(enum_name, [by[w.lower()] for w in words]), ""


def describe(enum_name, value):
    """"1032  ReportCollisions, Gravity" - the number and what it means."""
    if value is None:
        return ""
    name = enum_to_string(enum_name, value)
    return f"{value}  {name}" if name else str(value)
