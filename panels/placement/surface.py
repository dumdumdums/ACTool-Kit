"""The Landblock editor's "Dereth Surface" tab: the whole surface of Dereth from the
client's dats, zoomed and panned, on which a landblock is picked and opened in the
editor.

What is read and how it is drawn is core/dat/worldmap.py's. This module is the tab:

- **The map** (`SurfaceMap`): the mouse wheel zooms on the pointer, dragging pans, from
  the whole world down to a few landblocks (`MAX_SCALE`); "Whole map" goes back out. The
  landblock grid fades in as it zooms (`GRID_FROM`..`GRID_FULL`). A building is a dot,
  and from `OUTLINE_FROM` its outline from above, turned and placed as it stands; under
  `BUILDINGS_FROM` none, a building never covering more of the screen than of the ground.
  A landblock with a file has a mark in its top-left corner, from `MARKS_FROM`: a
  filled square for the current project, a filled circle for a server's landblock
  folders, a hollow triangle for Base ACE - told apart by shape as well as colour.
- **Hover** outlines the landblock under the pointer thinly and names it under the map:
  0xXXYY, and which of the project, the server and Base ACE has a file for it.
- **A single click selects** (a solid outline that stays through pans and zooms); **a
  double click, or "Open in the editor", opens** it: the Landblock tab is shown and the
  editor's own `open_landblock` is called, which asks about unsaved work. A single click
  never opens. A landblock with no terrain file is drawn empty and cannot be selected.
- **Go to** takes A9B4, 0xA9B4 or a9b4, centres and selects; the project's drop-down
  lists the landblocks the current project has files for.
- Shown while a landblock is open in the editor, the map centres on it, selected.

**Where the work happens.** Nothing is read until the tab is first shown. The surface is
read on a thread of the tab's own (`SurfaceWorker`), stoppable ("Stop"), and kept on disk
(worldmap.load); building outlines are worked out on the same thread, each model once,
only for buildings in view when zoomed in. Every result carries the request it answers,
and one that is not the current request is dropped. The picture is made into a pixmap
once when it arrives; a paint only draws what it has.

The host is the Landblock editor (view.py), read through a few of its attributes only:
`places`, `projects`, `base`, `server_folders`, `landblock`, `open_landblock`, `tabs` and
`landblock_page`; a missing one counts as none.
"""
import math
import os
import re

from PySide6.QtCore import QMetaObject, QObject, QPointF, QRect, QRectF, Qt, QThread, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from core import landblockfiles, rightclick, settings
from core import places as places_mod
from core.dat import worldmap as W
from core.dat.container import Dat, DatError
from core.dat.footprint import Footprints
from core.roomy import Elided, Flow, narrow

from .floatview import LOW_CORNERS, FloatPanel

TITLE = "Dereth Surface"
MAX_SCALE = 32.0          # screen pixels a cell at the closest: a landblock 256 across
ZOOM_STEP = 1.25          # a wheel notch
DRAG = 4                  # pixels the mouse moves before a press is a drag
GRID_FROM, GRID_FULL = 1.5, 4.0     # the grid fades in between these scales
MARKS_FROM = 2.0          # a landblock 16 pixels across: the marks are drawn
MARK_MAX = 9              # pixels a mark at the closest, and in the legend
# A building never covers more of the screen than of the ground: far out a 12 x 8 m house is
# a fraction of a pixel, so a dot of a fixed size made a town a solid block.
BUILDINGS_FROM = 1.0      # a landblock under 8 pixels across: buildings are not drawn
OUTLINE_FROM = 4.0        # a landblock 32 across (a 12 m house 2 pixels): drawn as outlines
DOT_NEAR = 2              # pixels a side: a building close in whose outline is not known (yet, or at all)
HOUSE_M2 = 100.0          # square metres a building is taken to cover while its outline is not read
LEAST_W, LEAST_H = 260, 200
PROJECT, SERVER, BASE = "project", "server", "base"
MARK_WORDS = {PROJECT: "the project", SERVER: "the server", BASE: "Base ACE"}
MARK_COLOURS = {PROJECT: QColor(240, 200, 60), SERVER: QColor(90, 170, 255),
                BASE: QColor(245, 245, 245)}
HOVER_COLOUR = QColor(255, 255, 255, 170)
PICKED_COLOUR = QColor(255, 70, 70)
BUILDING_COLOUR = QColor(40, 34, 30)
_FILE = re.compile(r"^([0-9A-Fa-f]{4}).*\.sql$")
READING = "Reading the surface…"


def landblocks_in(folder):
    """The landblocks a folder holds files for, by name as ACE imports them: XXXX*.sql
    (core/landblockfiles.py)."""
    out = set()
    try:
        names = os.listdir(folder)
    except (OSError, TypeError):
        return out
    for n in names:
        m = _FILE.match(n)
        if m:
            out.add(int(m.group(1), 16))
    return out


def words(lb, marks, present):
    """What the line under the map says of a landblock."""
    if not present:
        return f"0x{lb:04X}: no ground in your cell dat"
    have = [MARK_WORDS[k] for k in (PROJECT, SERVER, BASE) if lb in marks.get(k, ())]
    if not have:
        return f"0x{lb:04X}: no file in the project, on the server or in Base ACE"
    return f"0x{lb:04X}: a file in " + (", ".join(have[:-1]) + " and " + have[-1]
                                         if len(have) > 1 else have[0])


# ---- what the map draws, drawn by the map and by its legend alike ----------------------
def draw_mark(p, kind, x, y, size):
    """One mark of a landblock with a file, its box's top left at (x, y), rounded to a
    whole pixel so it is drawn the same wherever it stands: the project's a filled square,
    the server's a filled circle, Base ACE's a hollow triangle."""
    x, y = round(x), round(y)
    colour = MARK_COLOURS[kind]
    p.setPen(QPen(QColor(0, 0, 0), 1))
    if kind == PROJECT:
        p.setBrush(colour)
        p.drawRect(QRectF(x, y, size, size))
    elif kind == SERVER:
        p.setBrush(colour)
        p.drawEllipse(QRectF(x, y, size, size))
    else:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(colour, 1.5))
        p.drawPolygon(QPolygonF([QPointF(x + size / 2, y), QPointF(x + size, y + size),
                                 QPointF(x, y + size)]))


def draw_picked(p, rect):
    """The selected landblock's outline: red over black."""
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(0, 0, 0, 200), 4))
    p.drawRect(rect)
    p.setPen(QPen(PICKED_COLOUR, 2))
    p.drawRect(rect)


def draw_dot(p, x, y, side):
    """A building close in whose outline is not known: `side` whole pixels square round
    (x, y)."""
    p.fillRect(QRect(math.floor(x - side / 2 + 0.5), math.floor(y - side / 2 + 0.5), side, side),
               BUILDING_COLOUR)


# ---- the thread ------------------------------------------------------------------
class SurfaceWorker(QObject):
    """Reads the surface and works out building outlines, on the tab's thread. Owned by
    Python; never handed to Qt to delete."""
    surface_ready = Signal(object)       # (request, Surface or None, why)
    progress = Signal(object)            # (request, done, of)
    outlines_ready = Signal(object)      # (request, {model: outline or None})

    def __init__(self):
        super().__init__()
        self.cancel = False
        self.portal = self.footprints = None
        self.portal_path = None

    @Slot(object)
    def read(self, ask):
        token, cell, portal, cache = ask
        self.cancel = False
        try:
            got = W.load(cell, portal, cache, should_stop=lambda: self.cancel,
                         on_progress=lambda d, n: self.progress.emit((token, d, n)))
            why = "" if got is not None else "stopped"
        except (DatError, W.SurfaceError, OSError) as err:
            got, why = None, str(err)
        self.surface_ready.emit((token, got, why))

    @Slot(object)
    def outlines(self, ask):
        token, portal, wanted = ask
        if portal != self.portal_path:
            self.shut()
            try:
                self.portal = Dat(portal)
            except (DatError, OSError):
                self.portal = None
            self.portal_path = portal
            self.footprints = Footprints(self.portal) if self.portal is not None else None
        out = {}
        for model in wanted:
            if self.cancel:
                break
            out[model] = (W.model_outline(self.portal, self.footprints, model)
                          if self.portal is not None else None)
        self.outlines_ready.emit((token, out))

    @Slot()
    def shut(self):
        if self.portal is not None:
            self.portal.close()
        self.portal = self.footprints = None
        self.portal_path = None


# ---- the map ---------------------------------------------------------------------
class SurfaceMap(QWidget):
    hovered = Signal(object)             # a landblock or None
    selected = Signal(object)            # a landblock
    opened = Signal(int)                 # a landblock, double clicked
    want_outlines = Signal(object)       # [models] in view, not yet worked out

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(LEAST_W // 2, LEAST_H // 2)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.surface = None
        self.pixmap = None
        self.points = []
        self.outlines = {}               # model -> outline in its own space, or None
        self.asked = set()               # models asked for and not yet answered
        self.marks = {}
        self.scale, self.ox, self.oy = 1.0, 0.0, 0.0
        self.hover = self.picked = None
        self.shown_marks = {PROJECT, SERVER, BASE}
        self.overlay, self.overlays = None, []    # floatview.FloatPanel's: the legend
        self._press = self._last = None
        self._dragged = False
        self._fitted = False

    # where things are
    def to_map(self, x, y):
        return (x - self.ox) / self.scale, (y - self.oy) / self.scale

    def to_screen(self, u, v):
        return self.ox + u * self.scale, self.oy + v * self.scale

    def fit_scale(self):
        return max(min(self.width(), self.height()), 1) / W.WIDTH

    def landblock_at(self, x, y):
        return W.landblock_at(*self.to_map(x, y))

    # what it shows
    def set_surface(self, surface):
        self.surface = surface
        self.pixmap = None
        if surface is not None:
            img = QImage(bytes(surface.pixels), W.WIDTH, W.WIDTH, W.WIDTH, QImage.Format_Indexed8)
            img.setColorTable(W.colour_table(surface.kinds))
            self.pixmap = QPixmap.fromImage(img.convertToFormat(QImage.Format_RGB32))
        # each building's point on the picture, worked out once, not in every paint
        self.points = [W.point(b[0], b[2], b[3]) for b in surface.buildings] if surface else []
        self.outlines.clear()
        self.asked.clear()
        if self.picked is not None and not self.present(self.picked):
            self.picked = None
        if not self._fitted:
            self.fit()
        self.update()
        self._view_moved()

    def present(self, lb):
        return self.surface is not None and lb is not None and self.surface.has(lb)

    def fit(self):
        self.scale = self.fit_scale()
        self.ox = (self.width() - W.WIDTH * self.scale) / 2
        self.oy = (self.height() - W.WIDTH * self.scale) / 2
        self._fitted = True
        self.update()
        self._view_moved()

    def _clamp(self, s):
        return min(MAX_SCALE, max(self.fit_scale(), s))

    def zoom_at(self, x, y, by):
        """Zoom by `by` keeping the point under (x, y) where it is."""
        u, v = self.to_map(x, y)
        self.scale = self._clamp(self.scale * by)
        self.ox, self.oy = x - u * self.scale, y - v * self.scale
        self.update()
        self._view_moved()

    def centre_on(self, lb, scale=None):
        if scale is not None:
            self.scale = self._clamp(scale)
        u, v, side = W.landblock_rect(lb)
        self.ox = self.width() / 2 - (u + side / 2) * self.scale
        self.oy = self.height() / 2 - (v + side / 2) * self.scale
        self._fitted = True
        self.update()
        self._view_moved()

    def select(self, lb):
        """Select a landblock with ground; False, nothing changed, when it has none."""
        if not self.present(lb):
            return False
        self.picked = lb
        self.update()
        self.selected.emit(lb)
        return True

    def _view_moved(self):
        """Ask for the outlines of buildings in view, when they are drawn as outlines."""
        if self.surface is None or self.scale < OUTLINE_FROM:
            return
        u0, v0 = self.to_map(0, 0)
        u1, v1 = self.to_map(self.width(), self.height())
        want = []
        for b, _u, _v in self._buildings_in(u0, v0, u1, v1):
            m = b[1]
            if m not in self.outlines and m not in self.asked:
                self.asked.add(m)
                want.append(m)
        if want:
            self.want_outlines.emit(want)

    def _buildings_in(self, u0, v0, u1, v1):
        pad = W.CELLS
        for b, (u, v) in zip(self.surface.buildings, self.points):
            if u0 - pad <= u <= u1 + pad and v0 - pad <= v <= v1 + pad:
                yield b, u, v

    def got_outlines(self, got):
        for m, outline in got.items():
            self.outlines[m] = outline
            self.asked.discard(m)
        self.update()

    # drawing: only what is in hand
    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(*W.EMPTY_RGB))
        if self.pixmap is None:
            return
        u0, v0 = self.to_map(0, 0)
        u1, v1 = self.to_map(self.width(), self.height())
        su0, sv0 = max(0, math.floor(u0)), max(0, math.floor(v0))
        su1, sv1 = min(W.WIDTH, math.ceil(u1)), min(W.WIDTH, math.ceil(v1))
        if su1 > su0 and sv1 > sv0:
            x0, y0 = self.to_screen(su0, sv0)
            x1, y1 = self.to_screen(su1, sv1)
            p.drawPixmap(QRectF(x0, y0, x1 - x0, y1 - y0), self.pixmap,
                         QRectF(su0, sv0, su1 - su0, sv1 - sv0))
        side = W.CELLS * self.scale
        # the grid fades in from GRID_FROM to GRID_FULL (unseen, at alpha 0, further out)
        alpha = int(150 * max(0.0, min(1.0, (self.scale - GRID_FROM) / (GRID_FULL - GRID_FROM))))
        p.setPen(QPen(QColor(235, 235, 235, alpha), 0))
        for k in range(max(0, int(su0 // W.CELLS)), min(W.BLOCKS, int(su1 // W.CELLS) + 1) + 1):
            x = self.to_screen(k * W.CELLS, 0)[0]
            p.drawLine(QPointF(x, max(0, y0)), QPointF(x, min(self.height(), y1)))
        for k in range(max(0, int(sv0 // W.CELLS)), min(W.BLOCKS, int(sv1 // W.CELLS) + 1) + 1):
            y = self.to_screen(0, k * W.CELLS)[1]
            p.drawLine(QPointF(max(0, x0), y), QPointF(min(self.width(), x1), y))
        self._paint_buildings(p, u0, v0, u1, v1)
        if self.scale >= MARKS_FROM:
            self._paint_marks(p, u0, v0, u1, v1, side)
        if self.hover is not None and self.hover != self.picked and self.present(self.hover):
            self._outline(p, self.hover, QPen(HOVER_COLOUR, 1))
        if self.picked is not None:
            draw_picked(p, self._rect(self.picked))
        p.end()
        for o in self.overlays:
            o.after_paint()                # the legend out of the selected landblock's way

    def _rect(self, lb):
        u, v, side = W.landblock_rect(lb)
        x, y = self.to_screen(u, v)
        return QRectF(x, y, side * self.scale, side * self.scale)

    def _outline(self, p, lb, pen):
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRect(self._rect(lb))

    def _paint_buildings(self, p, u0, v0, u1, v1):
        if self.scale < BUILDINGS_FROM:
            return                       # the whole world: buildings would only darken it
        p.setPen(Qt.NoPen)
        p.setBrush(BUILDING_COLOUR)
        close = self.scale >= OUTLINE_FROM
        p.setRenderHint(QPainter.Antialiasing, close)
        s, ox, oy = self.scale, self.ox, self.oy
        if not close:
            # further out a building is less than a pixel: each pixel is shaded by how
            # much of its ground the buildings in it cover, so a town is a tint, never a
            # block, and a lone house a faint pixel
            pixel_m2 = (W.CELL_M / s) ** 2
            cover = {}
            for _b, u, v in self._buildings_in(u0, v0, u1, v1):
                at = (math.floor(ox + u * s), math.floor(oy + v * s))
                cover[at] = cover.get(at, 0.0) + HOUSE_M2
            r, g, b_ = BUILDING_COLOUR.red(), BUILDING_COLOUR.green(), BUILDING_COLOUR.blue()
            for (x, y), m2 in cover.items():
                p.fillRect(QRect(x, y, 1, 1), QColor(r, g, b_, round(255 * min(1.0, m2 / pixel_m2))))
            return
        for b, u, v in self._buildings_in(u0, v0, u1, v1):
            outline = self.outlines.get(b[1])
            if outline:
                p.drawPolygon(QPolygonF([QPointF(*self.to_screen(pu, pv))
                                         for pu, pv in W.placed(outline, b)]))
            else:
                draw_dot(p, ox + u * s, oy + v * s, DOT_NEAR)
        p.setRenderHint(QPainter.Antialiasing, False)

    def _paint_marks(self, p, u0, v0, u1, v1, side):
        size = max(4.0, min(MARK_MAX, side / 6))
        for kind_i, kind in enumerate((PROJECT, SERVER, BASE)):
            if kind not in self.shown_marks:
                continue                     # its tick in the legend is off
            for lb in self.marks.get(kind, ()):
                u, v, s = W.landblock_rect(lb)
                if u + s < u0 or u > u1 or v + s < v0 or v > v1:
                    continue
                x, y = self.to_screen(u, v)
                draw_mark(p, kind, x + 2 + kind_i * (size + 2), y + 2, size)

    # the mouse
    def wheelEvent(self, event):
        notches = event.angleDelta().y() / 120.0
        if notches:
            pos = event.position()
            self.zoom_at(pos.x(), pos.y(), ZOOM_STEP ** notches)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = self._last = event.position()
            self._dragged = False

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._press is not None and event.buttons() & Qt.LeftButton:
            if not self._dragged and (abs(pos.x() - self._press.x())
                                      + abs(pos.y() - self._press.y())) >= DRAG:
                self._dragged = True
            if self._dragged:
                self.ox += pos.x() - self._last.x()
                self.oy += pos.y() - self._last.y()
                self._last = pos
                self.update()
                self._view_moved()
                return
        lb = self.landblock_at(pos.x(), pos.y())
        if lb != self.hover:
            self.hover = lb
            self.update()
            self.hovered.emit(lb)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press is not None:
            if not self._dragged:
                pos = event.position()
                self.select(self.landblock_at(pos.x(), pos.y()))
            self._press = None
            self._dragged = False

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position()
            lb = self.landblock_at(pos.x(), pos.y())
            if self.select(lb):
                self.opened.emit(lb)

    def leaveEvent(self, _event):
        if self.hover is not None:
            self.hover = None
            self.update()
            self.hovered.emit(None)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._fitted or self.scale < self.fit_scale():
            self.fit()
        else:
            # the point at the middle stays at the middle as the map grows (a Go to made while the
            # tab was still small left its target at the lower left once the tab had its size)
            old = event.oldSize()
            if old.width() > 0 and old.height() > 0:
                self.ox += (self.width() - old.width()) / 2
                self.oy += (self.height() - old.height()) / 2
        for o in self.overlays:
            o.place()


# ---- the legend ------------------------------------------------------------------
LEGEND_KEY = "panel.placement.surface."          # the legend's fold, place and ticks
PICKED, HOUSE, ROAD, NO_GROUND = "picked", "house", "road", "no ground"
LEGEND = ((PROJECT, "Your project has a file for this landblock"),
          (SERVER, "Your server has a file for it"),
          (BASE, "Base ACE has a file for it"),
          (PICKED, "The landblock you selected: double click it to open it"),
          (HOUSE, "A building: its outline from above close in; further out a faint shade where buildings stand"),
          (ROAD, "A road"),
          (NO_GROUND, "No ground: nothing here to open"))
SWATCH = 22                                       # pixels a side
SWATCH_MARK = MARK_MAX                            # a mark's size in it: the map's closest


class Swatch(QWidget):
    """One legend row's picture, drawn on the map's own dark ground by the map's own
    functions (`draw_mark`, `draw_picked`, `draw_dot`), so the two cannot differ."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.setFixedSize(SWATCH * (2 if kind == HOUSE else 1), SWATCH)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(*W.EMPTY_RGB))
        k, n = self.kind, SWATCH
        ground = QColor(*W.calm((100, 220, 100)))           # a grassy landblock, as the map has it
        if k in MARK_COLOURS:
            off = (n - SWATCH_MARK) / 2
            draw_mark(p, k, off, off, SWATCH_MARK)
        elif k == PICKED:
            p.fillRect(QRectF(3, 3, n - 6, n - 6), ground)
            draw_picked(p, QRectF(3, 3, n - 6, n - 6))
        elif k == HOUSE:
            p.fillRect(self.rect(), ground)
            draw_dot(p, n / 2, n / 2, DOT_NEAR)
            p.setPen(Qt.NoPen)
            p.setBrush(BUILDING_COLOUR)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.drawPolygon(QPolygonF([QPointF(n + 4, 7), QPointF(2 * n - 4, 7),
                                     QPointF(2 * n - 4, n - 7), QPointF(n + 4, n - 7)]))
        elif k == ROAD:
            p.fillRect(self.rect(), ground)
            p.fillRect(QRectF(0, n / 2 - 3, n, 6), QColor(*W.ROAD_RGB))
        else:
            p.setPen(QPen(QColor(120, 120, 120), 1))
            p.drawRect(QRectF(2, 2, n - 5, n - 5))
        p.end()


class SurfaceLegend(FloatPanel):
    """The map's legend: a panel inside the map, lower right, folded and moved as the
    Landblock page's own Legend is (panels/placement/floatview.py). It keeps out of the
    selected landblock's way."""

    def keep_clear(self):
        m = self.map
        if m.picked is None:
            return []
        r = m._rect(m.picked)
        return [r.center()]


def build_legend(view):
    """The legend over `view` (a SurfaceMap): a row a thing the map draws, the three marks
    with a tick that shows or hides them on the map, remembered."""
    legend = SurfaceLegend(view, LEGEND_KEY + "legendfolded", "Legend", LOW_CORNERS)
    legend.ticks = {}
    for kind, text in LEGEND:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        if kind in MARK_COLOURS:
            tick = QCheckBox()
            tick.setToolTip("Show these marks on the map")
            tick.setChecked(settings.load_value(LEGEND_KEY + kind, True, bool))
            tick.toggled.connect(lambda on, k=kind: _tick(view, k, on))
            legend.ticks[kind] = tick
            _tick(view, kind, tick.isChecked())
            h.addWidget(tick)
        else:                                     # a row with no tick keeps its picture in line
            gap = QWidget()
            gap.setFixedWidth(QCheckBox().sizeHint().width())
            h.addWidget(gap)
        h.addWidget(Swatch(kind))
        words = QLabel(text)
        h.addWidget(words)
        h.addStretch(1)
        row.words, row.kind = words, kind
        legend.add(row)
    return legend


def _tick(view, kind, on):
    settings.save_value(LEGEND_KEY + kind, bool(on))
    (view.shown_marks.add if on else view.shown_marks.discard)(kind)
    view.update()


# ---- the tab ---------------------------------------------------------------------
class DerethSurface(QWidget):
    want_read = Signal(object)
    want_outlines = Signal(object)

    def __init__(self, host=None, parent=None):
        super().__init__(parent)
        self.host = host
        self.thread = self.worker = None
        self.request = 0                 # the read asked for last; older results are dropped
        self.outline_request = 0
        self.read_for = None             # (cell, portal) the surface shown was read from
        self.reading = False
        self.marks = {}
        self.setMinimumSize(LEAST_W, LEAST_H)

        tools = Flow()
        self.whole = QPushButton("Whole map")
        self.whole.clicked.connect(lambda *_a: self.map.fit())
        self.goto = QLineEdit()
        self.goto.setPlaceholderText("Go to, e.g. A9B4")
        self.goto.setFixedWidth(130)
        self.goto.returnPressed.connect(lambda: self.go_to(self.goto.text()))
        self.go = QPushButton("Go to")
        self.go.clicked.connect(lambda *_a: self.go_to(self.goto.text()))
        self.project_box = narrow(QComboBox(), 10)
        self.project_box.setToolTip("The landblocks the current project has files for")
        self.project_box.activated.connect(self._project_picked)
        self.open_button = QPushButton("Open in the editor")
        self.open_button.clicked.connect(lambda *_a: self.open_picked())
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(lambda *_a: self.stop_reading())
        self.stop_button.setEnabled(False)
        for w in (self.whole, self.goto, self.go, self.project_box, self.open_button,
                  self.stop_button):
            tools.addWidget(w)
        self.map = SurfaceMap()
        self.map.hovered.connect(self._hovered)
        self.map.selected.connect(self._selected)
        self.map.opened.connect(self.open_landblock)
        # a right click on a landblock with ground picks it, as a click does, and offers the button's
        # own Open in the editor (what a double click does); elsewhere no menu (core/rightclick.py)
        self.map.right_lb = None
        self.map.customContextMenuRequested.connect(self._pick_at)
        rightclick.attach(self.map, lambda _hit: [self.open_button] if self.map.right_lb is not None else [])
        self.map.want_outlines.connect(self._want_outlines)
        self.legend = build_legend(self.map)
        self.said = Elided()
        self.status = Elided()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addLayout(tools)
        lay.addWidget(self.map, 1)
        lay.addWidget(self.said)
        lay.addWidget(self.status)
        self._say_status("")
        self._update_open()
        projects = getattr(host, "projects", None)
        if projects is not None and hasattr(projects, "listen"):
            projects.listen(self._project_changed)

    # the host, as far as this tab reads it
    def dats(self):
        places = getattr(self.host, "places", None)
        if places is None:
            return None, None
        return places.get(places_mod.CELLDAT), places.get(places_mod.DAT)

    def project(self):
        projects = getattr(self.host, "projects", None)
        return projects.current_project() if projects is not None else None

    def read_marks(self):
        """{project/server/base: set of landblocks with a file}."""
        project = landblocks_in(landblockfiles.folder_of(self.project()))
        server = set()
        for folder in getattr(self.host, "server_folders", None) or ():
            server |= landblocks_in(folder)
        base = getattr(self.host, "base", None)
        return {PROJECT: project, SERVER: server,
                BASE: set(base.where) if base is not None else set()}

    # shown
    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        """What a showing does: the marks and the project's list again, the surface read
        when the dats changed, and the editor's landblock centred on."""
        self.marks = self.read_marks()
        self.map.marks = self.marks
        self._fill_projects()
        cell, portal = self.dats()
        if not cell or not portal:
            key = places_mod.CELLDAT if not cell else places_mod.DAT
            self._say_status(f"No {'cell' if not cell else 'portal'} dat: "
                             f"{places_mod.hint(key)}")
            self.map.set_surface(None)
            self.read_for = None
        elif (cell, portal) != self.read_for and not self.reading:
            self.read(cell, portal)
        lb = getattr(self.host, "landblock", None)
        plan = getattr(self.host, "plan", None)
        if lb is not None and self.map.surface is not None and self.map.present(lb) \
                and not (plan is not None and getattr(plan, "dungeon", False)):
            self.map.centre_on(lb, max(self.map.scale, OUTLINE_FROM / 2))
            self.map.select(lb)
        elif lb is not None and self.map.surface is not None:
            self.map.fit()               # an open landblock that is not on the surface (a dungeon): the whole map
        self.map.update()

    # the thread
    def _start_thread(self):
        if self.thread is not None:
            return
        self.thread = QThread(self)
        self.worker = SurfaceWorker()
        self.worker.moveToThread(self.thread)
        self.want_read.connect(self.worker.read)
        self.want_outlines.connect(self.worker.outlines)
        self.worker.surface_ready.connect(self._surface_ready)
        self.worker.progress.connect(self._progress)
        self.worker.outlines_ready.connect(self._outlines_ready)
        self.thread.start()

    def read(self, cell, portal):
        self._start_thread()
        self.request += 1
        self.reading = True
        self.read_for = (cell, portal)
        self.worker.cancel = False
        self.stop_button.setEnabled(True)
        self._say_status(READING)
        self.want_read.emit((self.request, cell, portal, settings.cache_dir()))

    def stop_reading(self):
        if self.worker is not None and self.reading:
            self.worker.cancel = True

    def _progress(self, got):
        token, done, of = got
        if token == self.request and of:
            self._say_status(f"{READING} {done:,} of {of:,} landblocks")

    def _surface_ready(self, got):
        token, surface, why = got
        if token != self.request:
            return                       # an older read's: not the dats shown now
        self.reading = False
        self.stop_button.setEnabled(False)
        if surface is None:
            self.read_for = None
            self._say_status("Stopped: show the tab again to read the surface"
                             if why == "stopped" else f"The surface could not be read: {why}")
            return
        self.outline_request += 1        # outlines asked of the dats before are not these
        self.map.set_surface(surface)
        kept = "kept from last time" if surface.from_cache else "read"
        bad = f"; {surface.unread:,} terrain files would not read" if surface.unread else ""
        self._say_status(f"{surface.landblocks():,} landblocks of open land, "
                         f"{len(surface.buildings):,} buildings ({kept}){bad}")
        self.refresh()

    def _want_outlines(self, models):
        if self.worker is None or not self.read_for:
            return
        self.want_outlines.emit((self.outline_request, self.read_for[1], list(models)))

    def _outlines_ready(self, got):
        token, outlines = got
        if token == self.outline_request:
            self.map.got_outlines(outlines)

    def shutdown(self):
        """Stop the thread and wait for it."""
        if self.thread is None:
            return
        if self.thread.isRunning():
            self.worker.cancel = True
            QMetaObject.invokeMethod(self.worker, "shut", Qt.BlockingQueuedConnection)
            self.thread.quit()
            self.thread.wait(5000)

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)

    # words
    def _say_status(self, text):
        self.status.setText(text)

    def _hovered(self, lb):
        if lb is None:
            self._say_selected()
        else:
            self.said.setText(words(lb, self.marks, self.map.present(lb)))

    def _say_selected(self):
        lb = self.map.picked
        self.said.setText(f"Selected {words(lb, self.marks, True)}" if lb is not None
                          else "Click a landblock to select it; double click to open it")

    def _selected(self, _lb):
        self._say_selected()
        self._update_open()

    def _pick_at(self, pos):
        lb = self.map.landblock_at(pos.x(), pos.y())
        self.map.right_lb = lb if self.map.present(lb) else None
        if self.map.right_lb is not None:
            self.map.select(lb)

    def _update_open(self):
        self.open_button.setEnabled(self.map.picked is not None)

    # finding a landblock
    def go_to(self, text):
        lb = W.parse_landblock(text)
        if lb is None:
            self.said.setText(f"“{text.strip()}” is not a landblock: type four hex "
                              f"digits, as A9B4 or 0xA9B4")
            return False
        if self.map.surface is None:
            self.said.setText(f"0x{lb:04X}: the surface is not read yet")
            return False
        if not self.map.present(lb):
            self.said.setText(f"0x{lb:04X} has no ground in your cell dat: it is not on the map")
            return False
        self.map.centre_on(lb, max(self.map.scale, OUTLINE_FROM / 2))
        return self.map.select(lb)

    def _fill_projects(self):
        box = self.project_box
        box.blockSignals(True)
        box.clear()
        lbs = sorted(self.marks.get(PROJECT, ()))
        box.addItem("Project's landblocks" if lbs else "No landblocks in the project", None)
        for lb in lbs:
            box.addItem(f"0x{lb:04X}", lb)
        box.setEnabled(bool(lbs))
        box.blockSignals(False)

    def _project_picked(self, index):
        lb = self.project_box.itemData(index)
        if lb is not None:
            self.go_to(f"{lb:04X}")

    def _project_changed(self, *_a):
        self.marks = self.read_marks()
        self.map.marks = self.marks
        self._fill_projects()
        self.map.update()

    # opening
    def open_picked(self):
        if self.map.picked is not None:
            self.open_landblock(self.map.picked)

    def open_landblock(self, lb):
        """Show the Landblock tab with `lb` loaded, by the editor's own open path."""
        host = self.host
        tabs, page = getattr(host, "tabs", None), getattr(host, "landblock_page", None)
        if tabs is not None and page is not None:
            tabs.setCurrentWidget(page)
        opener = getattr(host, "open_landblock", None)
        if opener is not None:
            opener(lb)
