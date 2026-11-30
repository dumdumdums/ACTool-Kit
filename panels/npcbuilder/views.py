"""The row over the NPC Builder's 3D view: "Model" or "Texture", "Head close up" and
"Dressed".

**What the Gear Knight Creator has** (reference/Gear Knight Creator v15.html): two
buttons over its view, `<button data-view="model">Model</button>` and
`<button data-view="atlas">Texture</button>` (lines 248-251, with "Reset view"), which
show either the 3D canvas or a 256x256 canvas, `#atlas` (line 254, drawn pixelated, line
46), never both (lines 3204-3210). The Texture canvas is `paintAtlas` (lines 1231-1238):
the body style's own plating texture (`PATS[S.pat]`, one 512x512 index picture) drawn
flat through the colours chosen (`composite()`), painted again on every change
(`refresh()`, line 2905, and while a split's cut is dragged, line 1773). It shows the
body style's texture, not a part's own: a texture swapped onto a part is not drawn there.
The Creator has no close-up of the head (its camera's centre only moves up a little for a
borrowed head, `cz()`, line 1176, and "Reset view", line 1228, puts back the angle and
distance) and no clothes, so nothing to dress or undress.

**What is here.**

* *Model* / *Texture*: the 3D view, or in its place the texture of the plating part
  picked on the Plating step, flat and whole, in the colours chosen - what the 3D view
  draws on that part, so a body style of its own or a texture of its own on the part is
  the one shown (the Creator's shows the body style's alone). A Gear Knight's only, as
  the Creator's: another race has no part with a texture of the dat to pick (its grids
  are strips of the head), so "Texture" is greyed there and says why. The picture is
  made on the panel's worker, as the Plating step's tiles are (`textures`, asked with
  "full"), at the texture's own size; the window only scales it to the room it has,
  without smoothing (the Creator's is pixelated).
* *Head close up*: the camera on the head (core.look3d, `LookView.set_close_up`), for
  every race; nothing is asked of the worker.
* *Dressed*: ticked, the 3D view wears the Clothes tab's worn list (and the piece
  previewed there), as before; unticked, nothing worn is drawn and the line over the
  view says so. Only what the 3D view is sent changes: what is saved is the same.

None of the three is kept between runs, and none changes anything saved.

**Save picture as PNG**. What the Creator's "Save PNG" does (`#snap`, line 440;
its handler, lines 3268-3272): `draw()` once, then the WebGL canvas `#gl` (line 253,
made with `preserveDrawingBuffer`, line 944) as it is - the 3D view only, at the
canvas's own size times the screen's pixel ratio (at most 2, lines 1180-1182), on the
view's own dark ground (`clearColor`, line 1184, opaque) - downloaded as
"<name>.png", the Name box's words with everything but letters, digits and spaces
taken out, or "gearknight.png" with none. In its Texture view the canvas is hidden
and not drawn (`draw()` returns, line 1178), so it saves the last 3D picture.

Here: the 3D view as its own framebuffer holds it (`grabFramebuffer()`; `grab()`
leaves out what is painted over a GL view), at its size in the screen's pixels, opaque
on the view's own grey ground, the height marker with it; or, while Texture is shown,
the texture's own picture at its own size (what the pane scales). Asked where with a
save dialog that starts in the last folder used (`panel.npcs.picturefolder`), offering
the Creator's name made the same way ("NPC" with none; " <part> texture" after it for
a texture); the dialog asks before a file is written over. Written through
core/safewrite inside its `try`: a failure says "Not saved: …" on the panel's line and
leaves no file. It writes only the PNG, is no unsaved work, and is offered on the Look
tab only (greyed, saying why, while there is no picture to save).

This is a mixin of the panel (view.NpcBuilder), as roll.py and coverage.py are.
"""
import os
import re

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
                               QWidget)

from core import npcplating, safewrite, settings
from core.fileact import FileRow
from core.roomy import Flow, loose

MODEL, TEXTURE = 0, 1
NO_TEXTURE = ("Texture shows a Gear Knight's plating part, picked on the Plating step: this race has no part "
              "with a texture of its own to show.")
TEXTURE_TIP = ("Show the texture of the plating part picked on the Plating step, flat and whole, in the colours "
               "chosen, in place of the 3D view.")
CLOSE_TIP = ("Frame the 3D view on the head. The angle is kept; drag and zoom as usual. Unticked, the whole NPC is "
             "framed again.")
DRESSED_TIP = ("Ticked, the 3D view wears what the Clothes tab lists (and the piece previewed there). Unticked, "
               "nothing worn is drawn. Only the view changes: what is saved is the same either way.")
UNDRESSED = "undressed: what is worn is not drawn"
VIEW_LEAST = (120, 50)            # the 3D view's least size here (core.look3d's 90 high less about this row's height)
BACKGROUND = QColor(7, 11, 18)    # the Creator's view's own clear colour (0.027, 0.043, 0.071)
SAVE_PNG = "Save picture as PNG\u2026"           # File's row on the Look tab
PNG_TIP = "Write what the view shows now - the NPC in 3D, or the texture shown - to a .png file you choose"
PNG_FOLDER = "panel.npcs.picturefolder"         # the last folder a picture was saved in
PNG_PLAIN = "NPC"                                # the name offered when the NPC has none
NO_PICTURE_LOOK = "Pick a race and a face first: there is no picture to save yet"
NO_PICTURE_VIEW = "The 3D view has not drawn anything yet"
NO_PICTURE_TEXTURE = "The texture is still being read: there is no picture to save yet"



# the same bytes with the alpha left out: what an opaque window shows of each format
_OPAQUE = {QImage.Format_RGBA8888_Premultiplied: QImage.Format_RGBX8888,
           QImage.Format_RGBA8888: QImage.Format_RGBX8888,
           QImage.Format_ARGB32_Premultiplied: QImage.Format_RGB32,
           QImage.Format_ARGB32: QImage.Format_RGB32}


def opaque(img):
    """The 3D view's picture as the window shows it: no alpha. The view asks for no alpha,
    and on Linux Qt hands back an RGB32 picture; on Windows the
    framebuffer had alpha bits all the same, so the picture came with an alpha channel and
    the PNG with it, where anything drawn that leaves alpha under 255 would have saved
    see-through though the window shows it solid. The window shows a GL framebuffer's
    colour bytes as they are, whatever its alpha, so they are kept as they are and the
    alpha dropped (reinterpreted, not converted: a conversion would unpremultiply)."""
    if not img.hasAlphaChannel():
        return img
    to = _OPAQUE.get(img.format())
    if to is not None and img.reinterpretAsFormat(to):
        return img
    return img.convertToFormat(QImage.Format_RGB32)

class TexturePane(QWidget):
    """One picture, as large as the room allows and in its own proportions, drawn without
    smoothing on a dark ground. No least size of its own beyond a few pixels."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.picture = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def minimumSizeHint(self):
        return QSize(64, 64)

    def sizeHint(self):
        return QSize(256, 256)

    def set_picture(self, pm):
        self.picture = pm
        self.update()

    def drawn_rect(self):
        """Where the picture is drawn in the widget, or None."""
        if self.picture is None or self.picture.isNull():
            return None
        w, h = self.picture.width(), self.picture.height()
        k = min(self.width() / max(w, 1), self.height() / max(h, 1))
        dw, dh = max(int(w * k), 1), max(int(h * k), 1)
        return ((self.width() - dw) // 2, (self.height() - dh) // 2, dw, dh)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), BACKGROUND)
        r = self.drawn_rect()
        if r is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawPixmap(*r, self.picture)
        p.end()


def picture_of(pic):
    """A QPixmap of (width, height, RGBA bytes), or None."""
    if not pic:
        return None
    w, h, rgba = pic
    img = QImage(rgba, w, h, w * 4, QImage.Format_RGBA8888).copy()
    return QPixmap.fromImage(img)


def png_name(name, extra=""):
    """The file name offered: the NPC's name with everything but letters, digits and spaces
    taken out, as the Creator's (so never an underscore), or PNG_PLAIN; `extra` after it."""
    stem = re.sub(r"[^A-Za-z0-9 ]", "", name or "").strip() or PNG_PLAIN
    return f"{stem}{extra}.png"


def png_bytes(img):
    """A QImage as the bytes of a PNG file."""
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    ok = img.save(buf, "PNG")
    buf.close()
    if not ok:
        raise OSError("the picture could not be made into a PNG")
    return bytes(data)


class ViewsRow:
    def _views_row(self, parent, lay):
        """The row over the 3D view: Model / Texture, Head close up, Dressed."""
        row = QWidget(parent)
        f = Flow(row, gap=6)
        self.view_btns = {}
        self.view_group = QButtonGroup(row)
        for k, words in ((MODEL, "Model"), (TEXTURE, "Texture")):
            b = QPushButton(words, row)
            b.setCheckable(True)
            self.view_group.addButton(b, k)
            f.addWidget(b)
            self.view_btns[k] = b
        self.view_btns[MODEL].setChecked(True)
        self.view_btns[MODEL].setToolTip("Show the NPC in 3D.")
        self.view_btns[TEXTURE].setToolTip(TEXTURE_TIP)
        self.view_group.idClicked.connect(lambda k: self.set_view_mode(k))
        self.close_up = QCheckBox("Head close up", row)
        self.close_up.setToolTip(CLOSE_TIP)
        self.close_up.toggled.connect(self._close_up_ticked)
        f.addWidget(self.close_up)
        self.dressed_box = QCheckBox("Dressed", row)
        self.dressed_box.setChecked(True)
        self.dressed_box.setToolTip(DRESSED_TIP)
        self.dressed_box.toggled.connect(lambda _on: self._dressed_ticked())
        f.addWidget(self.dressed_box)
        self.views_row = row
        # a row of File on the Look tab (file_rows), never put on screen (core/fileact.py)
        self.png_btn = FileRow(SAVE_PNG, row, self.save_picture, tip=PNG_TIP)
        self.ask_png_path = None          # a test answers the save dialog by setting this: start path -> path
        self.view_mode = MODEL
        self.tex_view_key = None          # (texture, colours) of the picture asked or shown
        self.tex_view_pic = None          # the picture come for tex_view_key
        lay.addWidget(row)

    def _texture_pane(self, parent, lay):
        """In the 3D view's place while "Texture" is picked: the picture, a line under it."""
        box = QWidget(parent)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 4, 0, 0)
        v.setSpacing(2)
        self.tex_pane = TexturePane(box)
        v.addWidget(self.tex_pane, 1)
        self.tex_said = loose(QLabel("", box))
        self.tex_said.setWordWrap(True)
        v.addWidget(self.tex_said)
        box.hide()
        self.tex_box = box
        lay.addWidget(box, 1)

    # ---- the three -------------------------------------------------------------------------
    def dressed(self):
        return self.dressed_box.isChecked()

    def _dressed_ticked(self):
        if self.face is not None and self.cat is not None:
            self._refresh_all()

    def _close_up_ticked(self, on):
        if hasattr(self.view, "set_close_up"):
            self.view.set_close_up(on)

    def texture_offered(self):
        """Whether a plating part is picked whose texture "Texture" can show."""
        return (self.face is not None and self.race is not None and npcplating.gear(self.race)
                and not self._creature() and self.plating_picked is not None)

    def set_view_mode(self, k):
        if k == TEXTURE and not self.texture_offered():
            k = MODEL
        self.view_mode = k
        self.view_btns[k].setChecked(True)
        texture = k == TEXTURE
        self.tex_box.setVisible(texture)
        self.view.setVisible(not texture)
        self._views_refresh()

    def _views_refresh(self):
        """Texture offered or greyed, and while it is shown the picture asked for the part
        picked in the colours now."""
        if getattr(self, "views_row", None) is None:
            return
        offered = self.texture_offered()
        self.view_btns[TEXTURE].setEnabled(offered)
        self.view_btns[TEXTURE].setToolTip(TEXTURE_TIP if offered else NO_TEXTURE)
        if self.view_mode == TEXTURE and not offered:
            self.set_view_mode(MODEL)
            return
        if self.view_mode != TEXTURE:
            return
        part = self.plating_picked
        pbase = next((b for p, _m, b in self._plating_parts() if p == part), 0)
        tid = npcplating.texture_of(self.sex, self.plate, self.face, part, pbase)
        key = (tid, self.tex_key)
        if key != self.tex_view_key:
            self.tex_view_key, self.tex_view_pic = key, None
            self.tex_pane.set_picture(None)
            if tid and self.dat_read and self.tex_key is not None:
                self._ensure_worker()
                layers, base = self.tex_key
                self.want_textures.emit({"dat": self.dat_read, "key": key, "ids": [tid], "layers": list(layers),
                                         "base": base, "full": True})
        self._tex_said()

    def _tex_said(self):
        tid, _colours = self.tex_view_key or (0, None)
        part = self.plating_picked
        name = npcplating.part_name(part).lower() if part is not None else ""
        if not tid:
            said = f"The {name} shows no texture this dat has."
        elif self.tex_view_pic is None:
            said = f"Reading the {name}'s texture, 0x{tid:08X}…"
        else:
            from .plating import KIND_SAID
            pbase = next((b for p, _m, b in self._plating_parts() if p == part), 0)
            kind = self.tex_kind.get(tid)
            said = (f"The {name}'s texture, 0x{tid:08X} ({self._source_words(part, pbase)}), "
                    f"{self.tex_view_pic.width()}x{self.tex_view_pic.height()}, in the colours chosen."
                    + (f" It {KIND_SAID[kind]}" if kind in KIND_SAID else ""))
        self.tex_said.setText(said)
        self.tex_said.setToolTip(said)

    def _tex_view_got(self, got):
        """The worker's answer to "full": shown if it is still the one wanted."""
        if got["key"] != self.tex_view_key:
            return                        # another part or other colours since
        for _tid, pic, _kind in got["items"]:     # its kind is the Plating step's (asked there)
            self.tex_view_pic = picture_of(pic)
        self.tex_pane.set_picture(self.tex_view_pic)
        self._tex_said()

    def worn_words(self, worn):
        """What the line over the 3D view adds when something worn is not drawn."""
        return "" if self.dressed() or not worn else ", " + UNDRESSED


    # ---- Save picture as PNG ---------------------------------------------------------------
    def no_picture(self):
        """Why there is no picture to save now, or None. Cheap (nothing drawn): File asks it
        each time it is opened and at each key."""
        if self.face is None or self.cat is None:
            return NO_PICTURE_LOOK
        if self.view_mode == TEXTURE:
            return NO_PICTURE_TEXTURE if self.tex_view_pic is None or self.tex_view_pic.isNull() else None
        if getattr(self.view, "view", None) is None or getattr(self.view, "scene", None) is None:
            return NO_PICTURE_VIEW
        return None

    def picture_now(self):
        """(QImage, None) of what the view shows now, or (None, why there is none)."""
        why = self.no_picture()
        if why is not None:
            return None, why
        if self.view_mode == TEXTURE:
            return self.tex_view_pic.toImage(), None
        img = self.view.view.grabFramebuffer()     # never grab(): it leaves out what is painted over a GL view
        return (None, NO_PICTURE_VIEW) if img.isNull() else (opaque(img), None)

    def png_row(self):
        """File's "Save picture as PNG…", greyed with its reason while there is nothing to save."""
        why = self.no_picture()
        self.png_btn.setEnabled(why is None)
        self.png_btn.setToolTip(PNG_TIP if why is None else why)
        return self.png_btn

    def png_offered(self):
        """The name offered for the picture now."""
        extra = ""
        if self.view_mode == TEXTURE and self.plating_picked is not None:
            extra = f" {npcplating.part_name(self.plating_picked).lower()} texture"
        return png_name(self.name.text(), extra)

    def _png_dialog(self, start):
        """The save dialog: it adds ".png" to a name typed without it, and asks itself before a
        file is written over. The chosen path, or ""."""
        d = QFileDialog(self, "Save the picture as PNG", start, "PNG pictures (*.png)")
        d.setAcceptMode(QFileDialog.AcceptSave)
        d.setDefaultSuffix("png")
        d.selectFile(start)
        return d.selectedFiles()[0] if d.exec() and d.selectedFiles() else ""

    def save_picture(self):
        """File ▸ Save picture as PNG…: what the view shows now, to a file chosen."""
        img, why = self.picture_now()
        if img is None:
            self.say(f"Not saved: {why}.")
            return
        start = os.path.join(settings.load_value(PNG_FOLDER) or "", self.png_offered())
        if self.ask_png_path is not None:
            path = self.ask_png_path(start)
        else:
            path = self._png_dialog(start)
        if not path:
            return
        try:
            safewrite.write_bytes(path, png_bytes(img))
        except OSError as exc:
            self.say(f"Not saved: {path} - {exc.strerror or exc}")
            return
        settings.save_value(PNG_FOLDER, os.path.dirname(path))
        self.say(f"Picture saved: {path} ({img.width()}x{img.height()}).")
