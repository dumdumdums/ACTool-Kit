"""Icons and textures out of the dat, as RGBA.

A 0x06 file is a header - id, width, height, pixel format, payload length - and
then pixels in one of thirteen formats. Everything here turns those into plain
RGBA bytes, row by row from the top, four bytes a pixel, which is what both Qt
and a PNG want.

**Stdlib only, deliberately.** The program's single dependency is PySide6, and a
dat reader that drags in Pillow or numpy to decode an icon would make it two.
`zlib` is enough to write a PNG, and Qt can take RGBA bytes directly.

Two formats need something the file does not carry. INDEX16 and P8 are palette
indexes, and the palette is a separate 0x04 file whose id follows the payload;
`decode` takes the palette's colours as an argument and reports when it was
needed and absent rather than inventing one.

The counts in a real end-of-retail portal dat, which is what this was built
against: A8R8G8B8 12,984, INDEX16 4,182, DXT1 1,971, R8G8B8 1,190, DXT5 127,
A8 86, raw JPEG 79, and a scattering of the rest.
"""
import struct
import zlib
from dataclasses import dataclass

# SurfacePixelFormat, from ACE.Entity/Enum. Only the ones a portal dat uses.
R8G8B8 = 20
A8R8G8B8 = 21
X8R8G8B8 = 22
R5G6B5 = 23
X1R5G5B5 = 24
A1R5G5B5 = 25
A4R4G4B4 = 26
A8 = 28
P8 = 41
INDEX16 = 101
CUSTOM_LSCAPE_R8G8B8 = 243
CUSTOM_LSCAPE_ALPHA = 244
RAW_JPEG = 500
DXT1 = 827611204
DXT3 = 861165636
DXT5 = 894720068

NAMES = {
    R8G8B8: "R8G8B8", A8R8G8B8: "A8R8G8B8", X8R8G8B8: "X8R8G8B8",
    R5G6B5: "R5G6B5", X1R5G5B5: "X1R5G5B5", A1R5G5B5: "A1R5G5B5",
    A4R4G4B4: "A4R4G4B4", A8: "A8", P8: "P8", INDEX16: "INDEX16",
    CUSTOM_LSCAPE_R8G8B8: "LSCAPE_R8G8B8", CUSTOM_LSCAPE_ALPHA: "LSCAPE_ALPHA",
    RAW_JPEG: "RAW_JPEG", DXT1: "DXT1", DXT3: "DXT3", DXT5: "DXT5",
}

# the two that cannot be drawn without a palette file
NEEDS_PALETTE = (INDEX16, P8)

_HEAD = struct.Struct("<IiiiIi")


class TextureError(Exception):
    """The bytes are not a texture, or not one this can draw."""


@dataclass
class Texture:
    object_id: int
    width: int
    height: int
    fmt: int
    data: bytes
    palette_id: int = None
    # What the header says the payload is. Equal to len(data) for a texture that
    # was read whole, and the only size there is for one read header-only.
    length: int = None

    @property
    def format_name(self):
        return NAMES.get(self.fmt, f"unknown ({self.fmt})")

    @property
    def is_jpeg(self):
        return self.fmt == RAW_JPEG


def read_head(blob):
    """Just the header: id, size, format, and the payload length it claims.

    This is what makes a 20,000-icon list instant. Only the first 24 bytes are
    needed, so the caller reads one block of a chain rather than a whole file -
    and this must therefore not mind that the payload is absent.
    """
    if len(blob) < _HEAD.size:
        raise TextureError("too short to be a texture")
    oid, _unknown, w, h, fmt, length = _HEAD.unpack_from(blob, 0)
    if length < 0:
        raise TextureError(f"payload length of {length} makes no sense")
    # A raw JPEG records 0x0 here: its real size lives inside the JPEG, so the
    # size check would reject every one of them.
    if fmt != RAW_JPEG and (w <= 0 or h <= 0 or w > 8192 or h > 8192):
        raise TextureError(f"implausible size {w}x{h}")
    return Texture(oid, w, h, fmt, b"", None, length)


def read(blob):
    """Parse a 0x06 file. The palette id follows the payload, when there is one."""
    tex = read_head(blob)
    start = _HEAD.size
    if start + tex.length > len(blob):
        raise TextureError(
            f"payload of {tex.length} runs past the end of the file")
    tex.data = blob[start:start + tex.length]
    if tex.fmt in NEEDS_PALETTE and start + tex.length + 4 <= len(blob):
        tex.palette_id = struct.unpack_from("<I", blob, start + tex.length)[0]
    return tex


# ---- the pixel formats ------------------------------------------------------
def _rgba_from_argb(data, n):
    """Stored B, G, R, A; wanted R, G, B, A. One slice per channel rather than one
    step per pixel: a 256x256 picture is 65,536 Python steps the other way."""
    src = bytes(data[:n * 4])
    out = bytearray(n * 4)
    out[0::4] = src[2::4]
    out[1::4] = src[1::4]
    out[2::4] = src[0::4]
    out[3::4] = src[3::4]
    return out


def _sixteen_bit(fmt, v):
    """One 16-bit pixel as (r, g, b, a)."""
    if fmt == R5G6B5:
        r, g, b = _expand565(v)
        return r, g, b, 255
    if fmt == A4R4G4B4:
        return (((v >> 8) & 0xF) * 17, ((v >> 4) & 0xF) * 17, (v & 0xF) * 17,
                ((v >> 12) & 0xF) * 17)
    a = 255 if (fmt == X1R5G5B5 or (v >> 15)) else 0
    r5, g5, b5 = (v >> 10) & 0x1F, (v >> 5) & 0x1F, v & 0x1F
    return (r5 << 3) | (r5 >> 2), (g5 << 3) | (g5 >> 2), (b5 << 3) | (b5 >> 2), a


_TABLES16 = {}


def _table16(fmt):
    """Every 16-bit value of one format as its four RGBA bytes, worked out once:
    65,536 entries, after which a picture is one lookup per pixel."""
    got = _TABLES16.get(fmt)
    if got is None:
        got = _TABLES16[fmt] = [bytes(_sixteen_bit(fmt, v)) for v in range(65536)]
    return got


def _expand565(v):
    r = (v >> 11) & 0x1F
    g = (v >> 5) & 0x3F
    b = v & 0x1F
    return (r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)


def _dxt_colors(c0, c1, dxt1):
    """The four-colour table a DXT block interpolates between."""
    r0, g0, b0 = _expand565(c0)
    r1, g1, b1 = _expand565(c1)
    table = [(r0, g0, b0, 255), (r1, g1, b1, 255)]
    if c0 > c1 or not dxt1:
        table.append(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255))
        table.append(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255))
    else:
        # DXT1 with c0 <= c1 spends its fourth slot on transparency
        table.append(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255))
        table.append((0, 0, 0, 0))
    return table


# The four 2-bit colour indices in one byte of a block's lookup: a row of four pixels.
_ROW = [tuple((b >> (2 * i)) & 3 for i in range(4)) for b in range(256)]
# The two 4-bit alphas in one byte of a DXT3 block, each spread over a whole byte.
_A4 = [bytes(((b & 0xF) * 17, (b >> 4) * 17)) for b in range(256)]


def _decode_dxt(data, w, h, kind):
    """DXT1, DXT3 and DXT5 into RGBA. Blocks are 4x4, left to right, top down.

    A block is written a row of four pixels at a time, each row's four colour
    indices looked up from its one byte (`_ROW`), not shifted out pixel by
    pixel: the same bytes, 1.5 to 1.9 times as fast. `tests/test_texture.py`
    holds the pixel-at-a-time decoder beside it and compares every byte.
    """
    out = bytearray(w * h * 4)
    block = 8 if kind == DXT1 else 16
    bw, bh = (w + 3) // 4, (h + 3) // 4
    need = bw * bh * block
    if len(data) < need:
        raise TextureError(f"{NAMES[kind]} needs {need} bytes, file has {len(data)}")
    data = bytes(data)
    stride = w * 4
    whole = w % 4 == 0 and h % 4 == 0
    pos = 0
    for by in range(bh):
        for bx in range(bw):
            alpha = None
            if kind == DXT3:
                alpha = b"".join([_A4[b] for b in data[pos:pos + 8]])
                pos += 8
            elif kind == DXT5:
                a0, a1 = data[pos], data[pos + 1]
                bits = int.from_bytes(data[pos + 2:pos + 8], "little")
                # Both ramps interpolate between a0 and a1 and must never leave
                # [0, 255]: with eight values the weights are 6:1 down to 1:6,
                # with six they are 4:1 down to 1:4. Writing the first weight as
                # 7 - i (or 5 - i) overshoots on the first step, which only shows
                # up where a0 and a1 are both near 255.
                if a0 > a1:
                    ramp = [a0, a1] + [((6 - i) * a0 + (1 + i) * a1) // 7
                                       for i in range(6)]
                else:
                    ramp = ([a0, a1]
                            + [((4 - i) * a0 + (1 + i) * a1) // 5 for i in range(4)]
                            + [0, 255])
                alpha = [ramp[(bits >> (3 * i)) & 0x7] for i in range(16)]
                pos += 8
            c0, c1, l0, l1, l2, l3 = struct.unpack_from("<HH4B", data, pos)
            pos += 8
            table = _dxt_colors(c0, c1, kind == DXT1)
            if alpha is None:
                tab = [bytes(c) for c in table]
                rows = [b"".join([tab[i] for i in _ROW[lk]]) for lk in (l0, l1, l2, l3)]
            else:
                (ra, ga, ba, _), (rb, gb, bb, _), (rc, gc, bc, _), (rd, gd, bd, _) = table
                rgb = ((ra, ga, ba), (rb, gb, bb), (rc, gc, bc), (rd, gd, bd))
                rows = []
                for r, lk in enumerate((l0, l1, l2, l3)):
                    i0, i1, i2, i3 = _ROW[lk]
                    a = alpha[r * 4:r * 4 + 4]
                    rows.append(bytes((*rgb[i0], a[0], *rgb[i1], a[1],
                                       *rgb[i2], a[2], *rgb[i3], a[3])))
            x0, y0 = bx * 4, by * 4
            o = y0 * stride + x0 * 4
            if whole:
                out[o:o + 16] = rows[0]
                o += stride
                out[o:o + 16] = rows[1]
                o += stride
                out[o:o + 16] = rows[2]
                o += stride
                out[o:o + 16] = rows[3]
            else:
                cols = min(4, w - x0)
                for row in range(min(4, h - y0)):
                    out[o:o + 4 * cols] = rows[row][:4 * cols]
                    o += stride
    return out


def to_rgba(tex, palette=None):
    """RGBA bytes for a texture: four per pixel, top row first.

    `palette` is the list of ARGB colours from the 0x04 file an indexed texture
    names, and is required only for those.
    """
    n = tex.width * tex.height
    f, data = tex.fmt, tex.data

    if f in (DXT1, DXT3, DXT5):
        return bytes(_decode_dxt(data, tex.width, tex.height, f))
    if f == RAW_JPEG:
        raise TextureError("a raw JPEG is already an image; use its bytes directly")

    out = bytearray(n * 4)
    if f in (A8R8G8B8, X8R8G8B8):
        if len(data) < n * 4:
            raise TextureError("truncated 32-bit image")
        out = _rgba_from_argb(data, n)
        if f == X8R8G8B8:
            out[3::4] = b"\xff" * n
    elif f in (R8G8B8, CUSTOM_LSCAPE_R8G8B8):
        if len(data) < n * 3:
            raise TextureError("truncated 24-bit image")
        src = bytes(data[:n * 3])
        # R8G8B8 is stored blue, green, red - ACE reads it in that order;
        # the landscape format is red, green, blue
        red, blue = (2, 0) if f == R8G8B8 else (0, 2)
        out[0::4] = src[red::3]
        out[1::4] = src[1::3]
        out[2::4] = src[blue::3]
        out[3::4] = b"\xff" * n
    elif f in (A8, CUSTOM_LSCAPE_ALPHA):
        if len(data) < n:
            raise TextureError("truncated greyscale image")
        grey = bytes(data[:n])
        out[0::4] = grey
        out[1::4] = grey
        out[2::4] = grey
        out[3::4] = b"\xff" * n
    elif f in (R5G6B5, X1R5G5B5, A1R5G5B5, A4R4G4B4):
        if len(data) < n * 2:
            raise TextureError("truncated 16-bit image")
        table = _table16(f)
        return b"".join(map(table.__getitem__, struct.unpack_from(f"<{n}H", data)))
    elif f in NEEDS_PALETTE:
        if not palette:
            raise TextureError(
                f"{NAMES[f]} is palette-indexed and needs palette "
                f"{tex.palette_id:#010x}" if tex.palette_id else
                f"{NAMES[f]} is palette-indexed and names no palette")
        wide = f == INDEX16
        need = n * (2 if wide else 1)
        if len(data) < need:
            raise TextureError("truncated indexed image")
        idx = struct.unpack_from(f"<{n}H", data) if wide else bytes(data[:n])
        # each palette colour as RGBA once, then one lookup per pixel; an index
        # past the end takes the last colour, as it always has
        table = [bytes(((argb >> 16) & 0xFF, (argb >> 8) & 0xFF, argb & 0xFF,
                        (argb >> 24) & 0xFF)) for argb in palette]
        top = max(idx) if n else 0
        if top >= len(table):
            table.extend([table[-1]] * (top + 1 - len(table)))
        return b"".join(map(table.__getitem__, idx))
    else:
        raise TextureError(f"no decoder for format {tex.format_name}")
    return bytes(out)


def indices(tex):
    """The palette indices a paletted texture uses, as a set; empty for any
    other format."""
    if tex.fmt not in NEEDS_PALETTE:
        return set()
    n = tex.width * tex.height
    if tex.fmt == INDEX16:
        return set(struct.unpack_from(f"<{n}H", tex.data, 0)) if len(tex.data) >= 2 * n else set()
    return set(tex.data[:n])


def index_counts(tex):
    """{palette index: pixels} of a paletted texture; empty for any other format."""
    from collections import Counter
    if tex.fmt not in NEEDS_PALETTE:
        return {}
    n = tex.width * tex.height
    if tex.fmt == INDEX16:
        return dict(Counter(struct.unpack_from(f"<{n}H", tex.data, 0))) if len(tex.data) >= 2 * n else {}
    return dict(Counter(tex.data[:n]))


def png(width, height, rgba):
    """RGBA bytes as a PNG, with zlib and nothing else."""
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)                       # filter: none
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body
                + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def sampled_rgba(tex, palette=None, step=1):
    """The RGBA of pixels 0, step, 2*step, ... - every `step`-th pixel of what
    `to_rgba` gives, in order, and the same bytes.

    For texture search, which reads about 1,024 pixels of each picture: a DXT
    picture is blocks of 4x4 that decode on their own, so only the blocks those
    pixels sit in are decoded. Over the author's 7,221 textures the Appearance editor's
    colour pass gives the same colours for every one, in 10.2-11.4s against 36.6s
    decoding whole pictures (linked VM, dat over the mount, Nov 11). Every other
    format converts whole pictures quickly and is converted whole.
    """
    w, h = tex.width, tex.height
    n = w * h
    step = max(1, step)
    if tex.fmt not in (DXT1, DXT3, DXT5):
        rgba = to_rgba(tex, palette)
        if step == 1:
            return bytes(rgba)
        return b"".join(rgba[p * 4:p * 4 + 4] for p in range(0, n, step))
    size = 8 if tex.fmt == DXT1 else 16
    bw = (w + 3) // 4
    need = bw * ((h + 3) // 4) * size
    if len(tex.data) < need:
        raise TextureError(f"{NAMES[tex.fmt]} needs {need} bytes, file has {len(tex.data)}")
    decoded, out = {}, []
    for p in range(0, n, step):
        x, y = p % w, p // w
        b = (y // 4) * bw + x // 4
        px = decoded.get(b)
        if px is None:
            px = decoded[b] = _decode_dxt(tex.data[b * size:(b + 1) * size], 4, 4, tex.fmt)
        o = ((y % 4) * 4 + x % 4) * 4
        out.append(px[o:o + 4])
    return b"".join(out)
