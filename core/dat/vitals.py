"""The vital table (0x0E000003): the formula each of Health, Stamina and Mana adds from the
attributes. Read for the weenie's Inspector (`core/weenie/inspectrows.py`, its vitals).

Written from ACE's own reader, ACEmulator/ACE @ 7aab12b (D/ = Source/ACE.DatLoader/):

    D/FileTypes/SecondaryAttributeTable.cs:11-23  uint32 id; then MaxHealth, MaxStamina,
                                                  MaxMana, each an Attribute2ndBase
    D/Entity/Attribute2ndBase.cs:10-15            one SkillFormula, nothing else
    D/Entity/SkillFormula.cs:8-24                 six uint32: W, X, Y, Z, Attr1, Attr2

No string, no align and no count: 76 bytes in all. What ACE does with a formula is in
`inspectrows.vital_part` (S/Entity/AttributeFormula.cs:34-71).

`BUILT_IN` is the table as a real dat has it (read from client_portal.dat on Dec 3): the
Inspector uses it, and says so, when no dat is set or the dat has no such file.
"""
import struct
from collections import namedtuple

from core.dat.container import DatError

FILE_ID = 0x0E000003
VITALS = ("Health", "Stamina", "Mana")
Formula = namedtuple("Formula", "w x y z attr1 attr2")
_FORMULA = struct.Struct("<6I")
SIZE = 4 + 3 * _FORMULA.size

# PropertyAttribute: 2 Endurance, 6 Self
BUILT_IN = {"Health": Formula(0, 1, 0, 2, 2, 0),
            "Stamina": Formula(0, 1, 0, 1, 2, 0),
            "Mana": Formula(0, 1, 0, 1, 6, 0)}


class VitalTableError(Exception):
    pass


def read(blob):
    """{"Health": Formula, "Stamina": ..., "Mana": ...} from the file's bytes."""
    if blob is None or len(blob) < SIZE:
        raise VitalTableError(f"the vital table is {0 if blob is None else len(blob)} bytes, not {SIZE}")
    fid = struct.unpack_from("<I", blob, 0)[0]
    if fid != FILE_ID:
        raise VitalTableError(f"the vital table's id is 0x{fid:08X}")
    return {name: Formula(*_FORMULA.unpack_from(blob, 4 + i * _FORMULA.size)) for i, name in enumerate(VITALS)}


def from_dat(dat):
    """The table from an open dat (`core.dat.container`'s, `.read(id)`), or None where it has
    none or it does not read."""
    try:
        blob = dat.read(FILE_ID)
    except (DatError, OSError, ValueError):
        return None
    if not blob:
        return None
    try:
        return read(blob)
    except VitalTableError:
        return None
