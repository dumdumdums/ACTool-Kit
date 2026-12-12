"""Stacking an item's icon layers into one picture, as the game does.

The one place the rule lives (see core.dat.iconlayers for what is confirmed in
game and what is not): the Icon and Overlay layers' pure-white pixels are where
the UiEffects glow goes. The effect's own picture is never drawn.

    stack(layers, ui_effects, effects, picture)

`layers` is {layer key: QImage or None} for underlay, icon, overlay and
secondary; `ui_effects` is the UiEffects value (0 or None for none); `effects`
is core.dat.iconlayers.effects(dat), [(flag, name, image id)]; `picture(id)`
gives the QImage for an image id, or None.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

WHITE = 0xFFFFFFFF            # ARGB, exactly 255,255,255 and fully opaque
GLOW_LAYERS = ("icon", "overlay")      # the layers whose white takes the glow
DRAWN = ("underlay", "icon", "overlay", "secondary")     # bottom to top


def overlay_all(images):
    """One image from several, each drawn over the last at the top left.

    The canvas is the largest of them. None, or a null image, is a layer with
    nothing in it. No image at all gives None.
    """
    images = [i for i in images if i is not None and not i.isNull()]
    if not images:
        return None
    w = max(i.width() for i in images)
    h = max(i.height() for i in images)
    out = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    for image in images:
        p.drawImage(0, 0, image)
    p.end()
    return out


def glow_for(ui_effects, effects, picture):
    """The glow picture UiEffects gives, or None.

    The lowest set flag that has an entry and a picture; one that has neither
    is skipped for the next.
    """
    if not ui_effects:
        return None
    for flag, _name, image_id in sorted(effects):
        if ui_effects & flag:
            image = picture(image_id)
            if image is not None and not image.isNull():
                return image.convertToFormat(QImage.Format_ARGB32)
    return None


def apply_glow(image, glow):
    """`image` with its pure-white pixels given the glow's colour at the same
    pixel; with no glow, or where the glow has no such pixel, they are left out
    (transparent). Any other pixel, near-white included, is untouched."""
    out = image.convertToFormat(QImage.Format_ARGB32)
    for y in range(out.height()):
        for x in range(out.width()):
            if out.pixel(x, y) != WHITE:
                continue
            ok = glow is not None and x < glow.width() and y < glow.height()
            out.setPixel(x, y, glow.pixel(x, y) if ok else 0)
    return out


def stack(layers, ui_effects, effects, picture, background=None):
    """The item's icon: underlay, icon, overlay, secondary, bottom to top.

    `background`: the picture the client draws behind an item with no underlay, its
    type's (core.dat.iconlayers.background_for), or None; drawn in the underlay's
    place only when there is no underlay (confirmed in game for a MeleeWeapon)."""
    glow = glow_for(ui_effects, effects, picture)
    drawn = []
    for key in DRAWN:
        image = layers.get(key)
        if key == "underlay" and (image is None or image.isNull()) and background is not None \
                and not background.isNull():
            image = background
        if image is not None and not image.isNull() and key in GLOW_LAYERS:
            image = apply_glow(image, glow)
        drawn.append(image)
    return overlay_all(drawn)
