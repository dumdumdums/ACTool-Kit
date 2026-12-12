"""Font files (0x40): each names the images its characters are drawn from.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

Written from ACE's own reader, ACEmulator/ACE @ 212e05e:

    Font.cs:24-43           uint32 id; max char height, max char width,
                            character count, uint32 each; that many
                            character descriptions; then horizontal border,
                            vertical border, baseline offset, and the
                            FOREGROUND and BACKGROUND image ids, uint32 each.
                            ACE's comment (:21-22): each is a 0x06 image,
                            "if set".
    FontCharDesc.cs:15-25   one character: unicode, x, y, uint16 each; width,
                            height, offset before, offset after, vertical
                            offset, byte each - 11 bytes, no padding
    DatFile.cs:147-148      0x40 is the Font range

No AlignBoundary, Position or Seek in either file. On a real dat all 49
fonts read to their last byte and name 86 distinct images.
"""
import struct

KIND = 0x40

_HEAD = struct.Struct("<4I")          # id, max height, max width, char count
_CHAR = struct.Struct("<3H5B")        # unicode, x, y, w, h, before, after, vertical
_TAIL = struct.Struct("<5I")          # borders x2, baseline, foreground, background


class FontError(Exception):
    pass


class Font:
    __slots__ = ("font_id", "max_height", "max_width", "chars",
                 "border_h", "border_v", "baseline", "foreground", "background")

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    def images(self):
        """[(image id, "foreground" or "background")] for each one that is set."""
        return [(v, layer) for v, layer in ((self.foreground, "foreground"),
                                            (self.background, "background")) if v]


def read(blob):
    """A 0x40 file, as (Font, bytes read)."""
    if len(blob) < _HEAD.size:
        raise FontError("too short to be a font")
    own, max_h, max_w, n = _HEAD.unpack_from(blob, 0)
    if own >> 24 != KIND:
        raise FontError(f"this file says it is 0x{own:08X}, not a font")
    at = _HEAD.size
    if at + n * _CHAR.size + _TAIL.size > len(blob):
        raise FontError(f"0x{own:08X} claims {n:,} characters, which run off the end")
    chars = [_CHAR.unpack_from(blob, at + i * _CHAR.size) for i in range(n)]
    at += n * _CHAR.size
    border_h, border_v, baseline, fg, bg = _TAIL.unpack_from(blob, at)
    at += _TAIL.size
    return Font(font_id=own, max_height=max_h, max_width=max_w, chars=chars,
                border_h=border_h, border_v=border_v, baseline=baseline,
                foreground=fg, background=bg), at
