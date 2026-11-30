"""Textures into QImages, by the shortest route each format allows.

Decoding in Python costs about 2 million pixels a second, which is fine for a
32x32 icon and slow for a 512x512 texture. But most of a portal dat does not
need decoding at all: Qt already understands several of these layouts byte for
byte, and handing it the payload is thousands of times quicker than walking the
pixels in a loop.

  A8R8G8B8   12,984 of 20,684   is QImage.Format_ARGB32 exactly
  R8G8B8      1,190             is Format_BGR888 exactly
  R5G6B5                        is Format_RGB16
  A8             86             is Format_Grayscale8
  RAW_JPEG       79             Qt has a JPEG reader

Everything else - the indexed formats and the DXT blocks, about a quarter of the
library - goes through the decoder in core, which is also the one the PNG export
uses, and the one the tests check pixel by pixel.

A QImage built on a Python buffer does not own it, and Qt is explicit that the
buffer must outlive the image. Every one of these is therefore copied before
the bytes go out of scope - one memcpy against the thousands of Python loop
iterations it replaces.

That copy is the one piece of this program the mutation suite cannot prove is
needed: taking it out does not break anything observable, because PySide6
appears to hold a reference to the buffer itself. It is kept anyway. The rule
elsewhere is that an uncatchable mutation means redundant code, and this is the
exception to it - what the binding happens to do today is not what Qt promises,
and the failure it would cause is a picture of unrelated memory rather than an
error.
"""
from PySide6.QtGui import QImage

from core.dat import texture as tx

# format in the dat -> the QImage format with the same bytes in the same order
DIRECT = {
    tx.A8R8G8B8: (QImage.Format_ARGB32, 4),
    tx.X8R8G8B8: (QImage.Format_RGB32, 4),
    tx.R8G8B8: (QImage.Format_BGR888, 3),
    tx.R5G6B5: (QImage.Format_RGB16, 2),
    tx.A8: (QImage.Format_Grayscale8, 1),
}


def qimage_for(tex, palette=None):
    """A QImage for one texture, or None if it will not decode.

    `tex` is a `texture.Texture` read whole; `palette` the colours an indexed
    format needs.
    """
    if tex is None:
        return None
    if tex.is_jpeg:
        image = QImage()
        if not tex.data or not image.loadFromData(bytes(tex.data)):
            return None
        return image

    w, h = tex.width, tex.height
    if w <= 0 or h <= 0:
        return None

    direct = DIRECT.get(tex.fmt)
    if direct is not None:
        fmt, per_pixel = direct
        stride = w * per_pixel
        if len(tex.data) >= stride * h:
            # The copy is what makes this safe: the buffer below is a Python
            # object that is about to go away.
            return QImage(bytes(tex.data), w, h, stride, fmt).copy()

    try:
        rgba = tx.to_rgba(tex, palette)
    except tx.TextureError:
        return None
    return QImage(bytes(rgba), w, h, w * 4, QImage.Format_RGBA8888).copy()


def image_for(library, object_id):
    """A QImage for an icon in a library, fetching its palette if it needs one."""
    try:
        tex = library.texture_of(object_id)
    except tx.TextureError:
        return None
    palette = None
    if tex.fmt in tx.NEEDS_PALETTE and tex.palette_id:
        palette = library.palette(tex.palette_id)
    return qimage_for(tex, palette)
