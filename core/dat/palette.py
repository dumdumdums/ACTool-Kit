"""Palettes (0x04): the colours an indexed texture points into.

The file is its own id followed by a packed list of ARGB uints. ACE's
`List<uint>.Unpack` reads a count and then that many values, which is the shape
most lists in the dat use.

The colours come back as an `array('I')`, not a list. A list holds each colour as
its own Python int - about 40 bytes for four - and the Appearance editor's palette grid
reads nearly every palette in the dat, which `Library.palette` then keeps: 4,521
palettes of 2,048 colours were 371MB as lists and are 40MB as arrays. An array
indexes, slices and iterates as the list did; it is not equal to a list, so compare
`list(...)` where a test needs that.
"""
import array
import struct


class PaletteError(Exception):
    pass


def read(blob):
    """The ARGB colours of a 0x04 file, as an array('I')."""
    if len(blob) < 8:
        raise PaletteError("too short to be a palette")
    count = struct.unpack_from("<I", blob, 4)[0]
    if count > 0x10000 or 8 + count * 4 > len(blob):
        raise PaletteError(f"a palette of {count} colours does not fit the file")
    # "I" is four bytes, little-endian, on every machine this runs on (x86 and ARM,
    # Windows and Linux), as the dat's own uints are
    return array.array("I", blob[8:8 + count * 4])
