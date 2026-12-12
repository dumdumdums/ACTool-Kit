"""The spell component table (0x0E00000F): every component, and its icon.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    SpellComponentsTable.cs:27-35   uint32 id; uint16 count; ALIGN TO 4; then
                                    that many entries (ACE's comment expects 163)
    UnpackableExtensions.cs:243-253 each entry: a uint32 key, then the item
    SpellComponentBase.cs           name, obfuscated string; ALIGN; category,
                                    ICON, type, gesture, uint32 each; time,
                                    float; text, obfuscated string; ALIGN;
                                    CDM, float

The strings and alignment are the spell table's, so they are read by the same
code (spelltable._string), which a real dat has already proved on 6,266
spell names. Every skip in both source files was found by searching for
AlignBoundary, Position and Seek as well as Read: two aligns in the entry, one
after the count, none elsewhere.

Components also exist as weenies, whose own icons the sort already counts; this
table is the dat's view, so it also catches a component icon no weenie uses.
"""
import struct

from core.dat.spelltable import _string, SpellTableError

FILE_ID = 0x0E00000F


class ComponentError(Exception):
    pass


class Component:
    __slots__ = ("component_id", "name", "category", "icon", "type",
                 "gesture", "time", "text", "cdm")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


_FIXED = struct.Struct("<4If")              # category, icon, type, gesture, time


def read(blob):
    """Every component in a 0x0E00000F file, as {component id: Component}."""
    if len(blob) < 8:
        raise ComponentError("too short to be the component table")
    own = struct.unpack_from("<I", blob, 0)[0]
    if own != FILE_ID:
        raise ComponentError(f"this file says it is 0x{own:08X}, "
                             f"not the component table")
    count = struct.unpack_from("<H", blob, 4)[0]
    at = 6
    at += (-at) % 4                          # align after the count
    out = {}
    try:
        for n in range(count):
            if at + 4 > len(blob):
                raise ComponentError(f"component {n} of {count} starts past the end")
            key = struct.unpack_from("<I", blob, at)[0]
            at += 4
            name, at = _string(blob, at)             # aligns after itself
            if at + _FIXED.size > len(blob):
                raise ComponentError(f"component {key} runs off the end")
            category, icon, kind, gesture, time = _FIXED.unpack_from(blob, at)
            at += _FIXED.size
            text, at = _string(blob, at)             # aligns after itself
            if at + 4 > len(blob):
                raise ComponentError(f"component {key} runs off the end")
            cdm = struct.unpack_from("<f", blob, at)[0]
            at += 4
            out[key] = Component(component_id=key, name=name, category=category,
                                 icon=icon, type=kind, gesture=gesture,
                                 time=time, text=text, cdm=cdm)
    except SpellTableError as exc:
        raise ComponentError(str(exc)) from exc
    return out, at
