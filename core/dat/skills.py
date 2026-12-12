"""The skill table (0x0E000004): every skill, and its icon.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    SkillTable.cs:21-22             uint32 id; a packed hash table of skills
    UnpackableExtensions.cs:122-136 uint16 count, uint16 buckets, then that many
                                    entries: a uint32 key (the skill id), then
                                    the item
    SkillBase.cs:33-47              description, PString; ALIGN; name, PString;
                                    ALIGN; ICON, trained cost, specialized cost,
                                    category, chargen use, min level, uint32 or
                                    int32 each; the formula; upper bound, lower
                                    bound, learn mod, double each
    SkillFormula.cs:15-24           six uint32: W, X, Y, Z, Attr1, Attr2
    BinaryReaderExtensions.cs:63-79 a PString is a uint16 length and that many
                                    bytes, NOT obfuscated - unlike the spell
                                    table's strings - decoded as Encoding.Default
                                    (UTF-8 on the .NET ACE runs on)
    BinaryReaderExtensions.cs:12-19 ALIGN is to 4 from the file's start

Every skip in the three files was found by searching for AlignBoundary,
Position and Seek as well as Read: two aligns per entry, none elsewhere.

The ten retired skills ACE adds after reading (SkillTable.cs:25-37,
AddRetiredSkills) are not in the dat and have no icon, so they are not here.
"""
import struct

FILE_ID = 0x0E000004


class SkillError(Exception):
    pass


class Skill:
    __slots__ = ("skill_id", "name", "description", "icon", "trained_cost",
                 "specialized_cost", "category", "chargen_use", "min_level",
                 "formula", "upper_bound", "lower_bound", "learn_mod")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


# icon, trained cost, specialized cost, category, chargen use, min level
_FIXED = struct.Struct("<IiiIII")
_FORMULA = struct.Struct("<6I")               # W, X, Y, Z, Attr1, Attr2
_BOUNDS = struct.Struct("<3d")                # upper, lower, learn mod


def _pstring(blob, at):
    """A plain uint16-length string at `at`, and where the next field starts
    once aligned to 4 from the file's start."""
    if at + 2 > len(blob):
        raise SkillError(f"a string's length runs off the end at {at}")
    n = struct.unpack_from("<H", blob, at)[0]
    at += 2
    if at + n > len(blob):
        raise SkillError(f"a string of {n} bytes runs off the end at {at}")
    text = blob[at:at + n].decode("utf-8", errors="replace")
    at += n
    at += (-at) % 4                          # align after the string
    return text, at


def read(blob):
    """Every skill in a 0x0E000004 file, as ({skill id: Skill}, bytes read)."""
    if len(blob) < 8:
        raise SkillError("too short to be the skill table")
    own = struct.unpack_from("<I", blob, 0)[0]
    if own != FILE_ID:
        raise SkillError(f"this file says it is 0x{own:08X}, not the skill table")
    count, _buckets = struct.unpack_from("<HH", blob, 4)
    at = 8
    out = {}
    for n in range(count):
        if at + 4 > len(blob):
            raise SkillError(f"skill {n} of {count} starts past the end")
        key = struct.unpack_from("<I", blob, at)[0]
        at += 4
        description, at = _pstring(blob, at)
        name, at = _pstring(blob, at)
        tail = _FIXED.size + _FORMULA.size + _BOUNDS.size
        if at + tail > len(blob):
            raise SkillError(f"skill {key} runs off the end")
        icon, trained, special, category, chargen_use, min_level = \
            _FIXED.unpack_from(blob, at)
        at += _FIXED.size
        formula = _FORMULA.unpack_from(blob, at)
        at += _FORMULA.size
        upper, lower, learn = _BOUNDS.unpack_from(blob, at)
        at += _BOUNDS.size
        out[key] = Skill(skill_id=key, name=name, description=description,
                         icon=icon, trained_cost=trained,
                         specialized_cost=special, category=category,
                         chargen_use=chargen_use, min_level=min_level,
                         formula=formula, upper_bound=upper, lower_bound=lower,
                         learn_mod=learn)
    return out, at
