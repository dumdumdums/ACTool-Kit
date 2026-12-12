"""The Landblock editor's map: drawing a floor plan and what is placed on it,
picking, dragging, turning and dropping (`view.py`'s docstring, "The map", says how).

Split out of `view.py` with no change.
"""
import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QToolTip, QWidget

from core import placealone, placeland

from .common import (BUILDING_COLOUR, CAPTION_EM, CLOSE_EDGE, CAPTION_MOST, CAPTION_PAD, em, KNOB_RADIUS, KNOB_REACH,
                     FIRE_COLOUR, LAND_CAPTION, LAND_TIP, LINK_COLOUR, NO_ROOM_COLOUR, PICK_PIXELS, REACH_EDGE, REACH_FILL, HEAR_EDGE, HEAR_FILL,
                     PAST_EDGE, PAST_FILL,
                     ROAD_COLOUR, SCATTER_FILL, SCENERY_COLOUR, snap, TITLE_EM, TITLE_GAP, TITLE_INK,
                     TITLE_PLATE, TURN_STEP, WIRE_BUDGET, WIRE_MIN_PIXELS)


TRAP_DRAG = 8                    # pixels a press must move to turn the trap standing there


class MapView(QWidget):
    """Floors, their outline and the things on them, panned and zoomed. A thing
    marked editable is dragged with the mouse: the drag moves only its own
    drawing, and `moved` says where it was let go; Shift and the wheel turn the
    picked one (`turned`). While `placing`, a click says where (`clicked_at`). The
    picked one's knob, or any drag while `rotating`, turns its drawing to face the
    pointer and says the heading when let go (`aimed`); a drag on a thing that cannot
    move says so (`refused`), as does a right click where it was (`menu_at`)."""
    picked = Signal(int)
    selection_changed = Signal()          # `selected` was set to another value
    hovered = Signal(int)
    moved = Signal(int, float, float)
    clicked_at = Signal(float, float)
    turned = Signal(int, float)
    aimed = Signal(int, float)            # a thing turned to face a heading (the handle)
    refused = Signal(int)                 # a thing that cannot be moved was dragged
    menu_at = Signal(float, float, int)   # a right click: where, and the thing there or -1
    dropped = Signal(list)                # .sql files dropped on it (when it accepts drops)
    resized = Signal()                    # its size changed (the Legend's width follows)
    trap_stood = Signal(float, float, object)   # the Traps tab's click: where, and the heading dragged to (None: not dragged)
    trap_picked = Signal(int)             # a trap standing on the map was clicked
    double_picked = Signal(int)           # a thing double-clicked (a landblock tab opens a generator so)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(160, 150)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.scale, self.centre = 4.0, (96.0, 96.0)
        self.fitted = None                # the bounds last fitted, until the user zooms or pans
        self.floor_path = QPainterPath()
        self.dim_path = QPainterPath()
        self.past_path = QPainterPath()   # the cells past the landblock's count, when ticked on
        self.past_outline = []
        self.ground = []                  # [(QPolygonF, QColor)]: open land's triangles
        self.show_ground = True           # the ground, its trees and its caption are drawn (the panel sets it)
        self.roads = []                   # [(QPointF, QPointF)]
        self.road_width = 5.0
        self.buildings = []               # [QPolygonF]: building outlines on open land
        self.trees = []                   # [(QPointF, radius)]: its trees and rocks
        self.outline = []                 # [(x1, y1, x2, y2)] of the level shown
        self.items = []                   # what each thing is drawn as; see set_things
        self.wireframes = True            # View \u25b8 Wireframes
        self._wires = {}                  # id(wire array): (array, QPainterPath, segments)
        self.wired = set()                # the things drawn as lines in the last paint
        self._selected = -1
        self._drag = None
        self._moving = None               # (index, press point, x, y, outline) of a drag
        self.placing = False
        self.click_shift = False          # Shift was held on the press that placed (`_clicked_at`)
        self.placing_spares = False       # while placing, a press on a thing moves it
        self.rotating = False             # the Rotate tool: a drag turns the thing picked
        self._aiming = None               # (index, its facing before) while it is turned
        self._refusing = None             # (index, press point) of a thing that cannot move
        self.snap_step = 0.0
        self.ghosts = []                  # [(x, y, fx, fy)]: a template, before it is added
        self.show_links = True            # Views: draw them at all
        self.ringed, self.ring_colour = -1, None   # a landblock tab: the generator open for editing, ringed
        self.show_plates = True           # each pressure plate's circle: its own Legend tick
        self.show_hearing = True          # each listener's signal-hearing circle: its own Legend tick
        self.show_reach = True            # each hot spot's circle ("reach" of an item): the Legend's tick
        self.show_fire = True             # each trap's line of fire (the Traps tab; its own Legend tick, mine)
        self.show_often = True            # how often each trap fires (its own Legend tick, mine)
        self.trap_stand = False           # the Traps tab is waiting for a click that stands a trap
        self.trap_pins = []               # what the Traps tab draws, `traps.pin_item` (a dict a trap)
        self.trap_aim = None              # (x, y, heading) while a trap's facing is dragged
        self._trapping = None             # (press point, x, y) of a click that stands a trap
        self.link_lines = []              # [(x1, y1, x2, y2)]: a linkable generator to what it makes
        self.squares = []                 # [(x, y, half side, label)]: where Scatter lands
        self.grid = False                 # no floor plan: a plain grid about (0, 0)
        self.rings = []                   # [(radius, label)] of the grid, for this zoom
        self.bar = None                   # (pixels, label): the grid's scale
        self.overlay = None               # the floating view choices (floatview.FloatPanel)
        self.overlays = []                # every floating panel: the view choices, the legend

    # -- the mapping --
    def transform(self):
        t = QTransform()
        t.translate(self.width() / 2, self.height() / 2)
        t.scale(self.scale, -self.scale)
        t.translate(-self.centre[0], -self.centre[1])
        return t

    def to_screen(self, x, y):
        return QPointF(self.width() / 2 + (x - self.centre[0]) * self.scale,
                       self.height() / 2 - (y - self.centre[1]) * self.scale)

    def to_world(self, point):
        return (self.centre[0] + (point.x() - self.width() / 2) / self.scale,
                self.centre[1] - (point.y() - self.height() / 2) / self.scale)

    def fit(self, bounds):
        if not bounds:
            return
        x0, y0, x1, y1 = bounds
        w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
        self.fitted = bounds
        self.scale = 0.9 * min(max(self.width(), 50) / w, max(self.height(), 50) / h)
        self.centre = ((x0 + x1) / 2, (y0 + y1) / 2)
        self._regrid()
        self.update()

    # -- with no floor plan: a plain grid --
    def set_grid(self, on):
        """Draw rings at round distances about (0, 0), north up, and a scale, in
        place of floors: for a generator with no landblock."""
        self.grid = bool(on)
        self._regrid()
        self.update()

    def _regrid(self):
        """The grid's rings and scale for this zoom, size and centre - worked out
        when one of them changes, never in a paint."""
        if not self.grid:
            self.rings, self.bar = [], None
            return
        cx, cy = self.centre
        hw, hh = self.width() / 2 / self.scale, self.height() / 2 / self.scale
        far = math.hypot(abs(cx) + hw, abs(cy) + hh)
        near = math.hypot(max(abs(cx) - hw, 0.0), max(abs(cy) - hh, 0.0))
        step, radii = placealone.rings(self.scale, far, near)
        self.rings = [(r, f"{r:g} m") for r in radii]
        self.bar = (step * self.scale, f"{step:g} m")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fitted is not None:
            self.fit(self.fitted)      # the window's layout may settle after the fit was made
        else:
            self._regrid()
        for o in self.overlays:
            o.place()
        self.resized.emit()

    # -- captions --
    def _covered(self):
        """The screen rectangles the floating panels hold, for a caption to stay clear of."""
        return [QRectF(o.geometry()) for o in self.overlays if o.isVisible()]

    def land_caption(self):
        """(QRectF, text) of the caption written in the open land's square, or None.
        The square is the landblock's own 192 m of ground (core/placeland.py), which a
        dungeon landblock has as well, under its floors; the caption goes in its
        lower left corner and, where that is under a floating panel or off the map,
        the next of the lower right, upper left and upper right, always inside the
        square and inside the map (so it stays with the square as the map is zoomed and
        panned). The rule: it is drawn only where the square, on the screen, is at least
        twice as wide and four times as tall as the caption, and a corner is clear."""
        if not self.ground or not self.show_ground:
            return None
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(LAND_CAPTION) + 2 * CAPTION_PAD
        h = fm.height() + 2 * CAPTION_PAD
        side = placeland.BLOCK * self.scale
        if side < 2 * w or side < 4 * h:
            return None
        nw = self.to_screen(0.0, placeland.BLOCK)
        inside = QRectF(nw.x(), nw.y(), side, side).intersected(QRectF(self.rect()))
        if inside.width() < w + 8 or inside.height() < h + 8:
            return None
        covered = self._covered()
        for right, low in ((False, True), (True, True), (False, False), (True, False)):
            x = inside.right() - w - 4 if right else inside.left() + 4
            y = inside.bottom() - h - 4 if low else inside.top() + 4
            box = QRectF(x, y, w, h)
            if not any(box.intersects(c) for c in covered):
                return box, LAND_CAPTION
        return None

    def generator_captions(self):
        """[(QRectF, shown text, item index)]: a generator's name beside its square, where
        there is room. Room means the words, cut with "..." past
        CAPTION_EM digit widths, fit on the map beside the square - to its right, else its
        left - touching no floating panel, no other caption, no other thing drawn and not
        the land's caption. At most CAPTION_MOST are drawn, the picked one first, then
        the largest squares; the whole name stays on the status line and in a tooltip."""
        fm = QFontMetrics(self.font())
        h = fm.height() + 2 * CAPTION_PAD
        bounds = {}
        for i, it in enumerate(self.items):
            if not it["shown"]:
                continue
            if it["poly"] is not None:
                r = it["poly"].boundingRect()
                a, b = self.to_screen(r.left(), r.bottom()), self.to_screen(r.right(), r.top())
                box = QRectF(a, b).normalized()
            else:
                c = self.to_screen(it["x"], it["y"])
                box = QRectF(c.x() - 6, c.y() - 6, 12, 12)
            if box.width() < 12 or box.height() < 12:
                c = box.center()
                box = QRectF(c.x() - max(6, box.width() / 2), c.y() - max(6, box.height() / 2),
                             max(12, box.width()), max(12, box.height()))
            bounds[i] = box
        grid = {}                              # 64 pixel squares: what lies where

        def cells(r):
            for gx in range(int(r.left() // 64), int(r.right() // 64) + 1):
                for gy in range(int(r.top() // 64), int(r.bottom() // 64) + 1):
                    yield gx, gy
        for i, box in bounds.items():
            for c in cells(box):
                grid.setdefault(c, []).append((i, box))
        blocked = self._covered()
        land = self.land_caption()
        if land is not None:
            blocked.append(land[0])
        whole = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        order = [i for i in bounds if self.items[i].get("label") and bounds[i].intersects(whole)]
        order.sort(key=lambda i: (i != self.selected,
                                  -(bounds[i].width() * bounds[i].height()), i))
        placed, out = [], []
        for i in order[:CAPTION_MOST * 4]:
            if len(out) >= CAPTION_MOST:
                break
            box = bounds[i]
            text = fm.elidedText(self.items[i]["label"], Qt.ElideRight, em(fm, CAPTION_EM))
            w = fm.horizontalAdvance(text) + 2 * CAPTION_PAD
            for left in (False, True):
                x = box.left() - 4 - w if left else box.right() + 4
                cap = QRectF(x, box.center().y() - h / 2, w, h)
                if not whole.contains(cap) or any(cap.intersects(b) for b in blocked + placed):
                    continue
                if any(j != i and cap.intersects(b) for c in cells(cap) for j, b in grid.get(c, ())):
                    continue
                placed.append(cap)
                out.append((cap, text, i))
                break
        return out

    def selected_title(self):
        """(QRectF, shown text) of the title over the thing picked, or None. Centred over the thing's top - its outline's, the ring
        round its dot, or the knob that turns it - cut with "..." past TITLE_EM digit widths, on a plate of the
        map's own dark. Kept inside the map: shifted sideways at a side edge, and put
        under the thing where there is no room over it. None while nothing is picked,
        the thing is hidden or its centre is off the map. Drawn, never a widget: a
        click on it is the map's."""
        it = self._sel()
        if it is None or not it["shown"] or not it.get("title"):
            return None
        whole = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        c = self.to_screen(it["x"], it["y"])
        if not whole.contains(c):
            return None
        fm = QFontMetrics(self.font())
        room = max(int(whole.width()) - 2 * CAPTION_PAD, 0)
        text = fm.elidedText(it["title"], Qt.ElideRight, min(em(fm, TITLE_EM), room))
        w, h = fm.horizontalAdvance(text) + 2 * CAPTION_PAD, fm.height() + 2 * CAPTION_PAD
        top, bottom = c.y() - 13, c.y() + 13              # the ring drawn round the thing picked
        if it["poly"] is not None:
            r = it["poly"].boundingRect()
            a, b = self.to_screen(r.left(), r.bottom()), self.to_screen(r.right(), r.top())
            top, bottom = min(top, a.y()), max(bottom, b.y())
        if self._has_knob(self.selected):                 # clear of the handle that turns it
            k = self.knob(self.selected)
            top, bottom = min(top, k.y() - KNOB_RADIUS), max(bottom, k.y() + KNOB_RADIUS)
        box = QRectF(c.x() - w / 2, top - TITLE_GAP - h, w, h)
        if box.top() < whole.top():                       # no room over it: under it
            box.moveTop(bottom + TITLE_GAP)
        box.moveLeft(min(max(box.left(), whole.left()), whole.right() - w))
        box.moveTop(min(max(box.top(), whole.top()), whole.bottom() - h))
        return box, text

    def tip_at(self, point):
        """The tooltip for a spot: a thing's WCID and name, a generator's
        whole name, or what the open land's square is (the square under things: a thing
        there is its own)."""
        i = self.thing_at(point)
        if i >= 0 and (self.items[i].get("tip") or self.items[i].get("label")):
            return self.items[i].get("tip") or self.items[i]["label"]
        for cap, _text, j in self.generator_captions():
            if cap.contains(point):
                return self.items[j]["label"]
        if i < 0 and self.ground and self.show_ground:
            x, y = self.to_world(point)
            if 0.0 <= x <= placeland.BLOCK and 0.0 <= y <= placeland.BLOCK:
                return LAND_TIP
        return ""

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            tip = self.tip_at(e.pos())
            if tip:
                QToolTip.showText(e.globalPos(), tip, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)

    # -- what is drawn --
    def set_floors(self, shown, dimmed, outline, past=(), past_outline=()):
        """Floor polygons [(cell, [(x, y)])] of the level shown and of the others; and,
        drawn faded over them with a dashed outline, the cells past the landblock's count
        when the Legend's tick shows them (`cells.Plan.past`)."""
        self.floor_path, self.dim_path = _path(shown), _path(dimmed)
        self.outline = outline
        self.past_path, self.past_outline = _path(past), list(past_outline)
        self.update()

    def set_ground(self, picture, outlines=(), trees=()):
        """Open land under the floors (core/placeland.py, `ground_picture`): its
        triangles shaded, its roads, the buildings' outlines and its trees and rocks
        [(x, y, radius)] (core/placescenery.py, `picture`); None clears it."""
        self.ground, self.roads, self.buildings = [], [], []
        self.trees = [(QPointF(x, y), r) for x, y, r in trees] if picture is not None else []
        if picture is not None:
            tris, roads, width = picture
            self.ground = [(QPolygonF([QPointF(x, y) for x, y in pts]), QColor(*rgb))
                           for pts, rgb in tris]
            self.roads = [(QPointF(*a), QPointF(*b)) for a, b in roads]
            self.road_width = width
        self.buildings = [QPolygonF([QPointF(x, y) for x, y in pts]) for pts in outlines
                          if len(pts) >= 2]
        self.update()

    def set_things(self, items):
        """items: dicts with x, y, facing (fx, fy), outline [(x, y)] or None,
        colour, flagged, shown, reach (a hot spot's, metres, or None); and wire (the Setup's segments, an array) with
        frame (`thing_frame`) for a thing drawn as lines."""
        self.items = items
        wires = {}
        for it in items:
            it["poly"] = QPolygonF([QPointF(x, y) for x, y in it["outline"]]) \
                if it.get("outline") else None
            it["spin"] = 0.0
            wire = it.get("wire")
            it["wpath"] = None
            if it["poly"] is None or not wire or not it.get("frame"):
                continue
            got = wires.get(id(wire)) or self._wires.get(id(wire))
            if got is None or got[0] is not wire:
                path = QPainterPath()
                for k in range(0, len(wire) - 3, 4):
                    path.moveTo(wire[k], wire[k + 1])
                    path.lineTo(wire[k + 2], wire[k + 3])
                got = (wire, path, len(wire) // 4)
            wires[id(wire)] = got
            it["wpath"], it["segments"] = got[1], got[2]
        self._wires = wires
        if self.selected >= len(items):
            self.selected = -1
        self.update()

    def thing_at(self, point):
        best, gap = -1, PICK_PIXELS
        for i, it in enumerate(self.items):
            if not it["shown"]:
                continue
            p = self.to_screen(it["x"], it["y"])
            d = math.hypot(p.x() - point.x(), p.y() - point.y())
            if d < gap:
                best, gap = i, d
        return best

    def knob(self, i):
        """Where the turning handle of thing i is drawn, on the screen: a short
        stalk out from it the way it faces."""
        it = self.items[i]
        c = self.to_screen(it["x"], it["y"])
        fx, fy = it["facing"]
        return QPointF(c.x() + fx * KNOB_REACH, c.y() - fy * KNOB_REACH)

    def _has_knob(self, i):
        return 0 <= i < len(self.items) and self.items[i].get("editable") \
            and self.items[i]["shown"]

    def heading_to(self, i, point):
        """ACE's heading (0 north, 90 east, clockwise) from thing i towards a
        point on the screen; None when the point is on it."""
        it = self.items[i]
        x, y = self.to_world(point)
        dx, dy = x - it["x"], y - it["y"]
        if math.hypot(dx, dy) * self.scale < 2:
            return None
        return math.degrees(math.atan2(dx, dy)) % 360.0

    # -- drawing --
    def thing_transform(self, it):
        """A thing's own space onto the map's: its frame, then any turn while it
        is aimed, then its spot."""
        a, b, c, d = it["frame"]
        t = QTransform(a, b, c, d, 0.0, 0.0)
        if it.get("spin"):
            t = t * QTransform().rotateRadians(it["spin"])
        return t * QTransform.fromTranslate(it["x"], it["y"])

    def _wired(self):
        """The things to draw as lines in this paint: big enough on screen, in
        view, and all of them together under the budget - else none."""
        if not self.wireframes:
            return set()
        view = QRectF(QPointF(*self.to_world(QPointF(0, self.height()))),
                      QPointF(*self.to_world(QPointF(self.width(), 0))))
        out, total = set(), 0
        for i, it in enumerate(self.items):
            if not it["shown"] or it.get("wpath") is None:
                continue
            box = it["poly"].boundingRect()
            if max(box.width(), box.height()) * self.scale < WIRE_MIN_PIXELS \
                    or not box.intersects(view):
                continue
            total += it["segments"]
            if total > WIRE_BUDGET:
                return set()
            out.add(i)
        return out

    def paint_reach(self, p):
        """Each hot spot's reach, under the things (the painter in the map's metres): a
        transparent red disc with a red edge round every thing shown whose item has a
        "reach" (the panel's `_reach_of`), following it as it is dragged."""
        pen = QPen(REACH_EDGE, 1.5)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(REACH_FILL)
        block = QRectF(0.0, 0.0, placeland.BLOCK, placeland.BLOCK)
        for it in self.items:
            r = it.get("reach")
            if r and it["shown"] and (self.show_plates if it.get("reach_what") == "Pressure plate"
                                      else self.show_reach):
                if it.get("reach_clip"):     # a hot spot touches only a player in its own landblock
                    p.save()                 # (`PhysicsObj.is_touching`): the circle stops at the edge
                    p.setClipRect(block)
                    p.drawEllipse(QPointF(it["x"], it["y"]), r, r)
                    p.restore()
                else:
                    p.drawEllipse(QPointF(it["x"], it["y"]), r, r)

    def paint_hearing(self, p):
        """Each listener's signal-hearing circle (`placeedit.hear_reach`), dashed cyan, round every
        thing shown whose item has a "hear": a signal is heard only on its own landblock, so it
        stops at the edge."""
        if not self.show_hearing:
            return
        pen = QPen(HEAR_EDGE, 1.5, Qt.DashLine)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(HEAR_FILL)
        p.save()
        p.setClipRect(QRectF(0.0, 0.0, placeland.BLOCK, placeland.BLOCK))
        for it in self.items:
            r = it.get("hear")
            if r and it["shown"]:
                p.drawEllipse(QPointF(it["x"], it["y"]), r, r)
        p.restore()

    def pin_at(self, pos):
        """The trap standing within a few pixels of a point of the window, else -1."""
        best, found = PICK_PIXELS + 4.0, -1
        for i, pin in enumerate(self.trap_pins):
            s = self.to_screen(pin["x"], pin["y"])
            d = math.hypot(s.x() - pos.x(), s.y() - pos.y())
            if d <= best:
                best, found = d, i
        return found

    def paint_traps(self, p):
        """The Traps tab's traps (`trap_pins`), drawn in the window's pixels over the things: each
        one's line of fire as an arrow along its facing that ends at the first wall, how often it
        fires beside it, each caster, and the circle where a caster hears its signal (the
        Signal hearing tick's, dashed cyan). Nothing here is saved."""
        p.save()
        p.setTransform(QTransform())
        font = p.font()
        font.setPixelSize(11)
        p.setFont(font)
        block = QRectF(0.0, 0.0, placeland.BLOCK, placeland.BLOCK)
        for pin in self.trap_pins:
            picked = pin.get("picked")
            if self.show_hearing:
                p.save()
                p.setTransform(self.transform())
                p.setClipRect(block)
                pen = QPen(HEAR_EDGE, 1.5, Qt.DashLine)
                pen.setCosmetic(True)
                p.setPen(pen)
                p.setBrush(HEAR_FILL)
                for x, y, r in pin.get("hear", ()):
                    p.drawEllipse(QPointF(x, y), r, r)
                p.restore()
            if self.show_fire:
                pen = QPen(FIRE_COLOUR, 2.4 if picked else 1.6)
                p.setPen(pen)
                for x0, y0, x1, y1, stopped, _long in pin.get("arrows", ()):
                    a, b = self.to_screen(x0, y0), self.to_screen(x1, y1)
                    p.drawLine(a, b)
                    n = math.hypot(b.x() - a.x(), b.y() - a.y())
                    if n > 1:
                        ux, uy = (b.x() - a.x()) / n, (b.y() - a.y()) / n
                        p.drawLine(b, QPointF(b.x() - 9 * ux + 4 * uy, b.y() - 9 * uy - 4 * ux))
                        p.drawLine(b, QPointF(b.x() - 9 * ux - 4 * uy, b.y() - 9 * uy + 4 * ux))
                        if stopped:           # a bar across it at the wall
                            p.drawLine(QPointF(b.x() - 6 * uy, b.y() + 6 * ux), QPointF(b.x() + 6 * uy, b.y() - 6 * ux))
            for cx, cy in pin.get("casters", ()):
                s = self.to_screen(cx, cy)
                p.setPen(QPen(FIRE_COLOUR, 1))
                p.setBrush(QColor(255, 220, 90, 120))
                p.drawEllipse(s, 3.5, 3.5)
            s = self.to_screen(pin["x"], pin["y"])
            edge = QColor(255, 255, 255) if picked else pin.get("colour", FIRE_COLOUR)
            p.setPen(QPen(edge, 2.0 if picked else 1.4))
            p.setBrush(pin.get("colour", FIRE_COLOUR))
            p.drawRect(QRectF(s.x() - 5, s.y() - 5, 10, 10))
            if pin.get("cross"):
                p.setPen(QPen(NO_ROOM_COLOUR, 2))
                p.drawLine(QPointF(s.x() - 7, s.y() - 7), QPointF(s.x() + 7, s.y() + 7))
                p.drawLine(QPointF(s.x() - 7, s.y() + 7), QPointF(s.x() + 7, s.y() - 7))
            p.setPen(QColor(236, 240, 244))
            words = pin.get("name", "")
            if self.show_often and pin.get("often"):
                words = (words + "  " if words else "") + pin["often"]
            if words:
                p.drawText(QPointF(s.x() + 8, s.y() - 8), words)
        if self.trap_aim is not None:
            x, y, h = self.trap_aim
            s = self.to_screen(x, y)
            r = math.radians(h)
            p.setPen(QPen(QColor(255, 255, 255), 1.5, Qt.DashLine))
            p.drawLine(s, QPointF(s.x() + 60 * math.sin(r), s.y() - 60 * math.cos(r)))
        p.restore()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(16, 20, 26))
        p.save()
        p.setTransform(self.transform())
        p.setPen(Qt.NoPen)
        p.setRenderHint(QPainter.Antialiasing, False)     # no seams between the triangles
        for poly, colour in self.ground if self.show_ground else ():
            p.setBrush(colour)
            p.drawPolygon(poly)
        p.setRenderHint(QPainter.Antialiasing)
        if self.roads and self.show_ground:
            p.setPen(QPen(ROAD_COLOUR, self.road_width, Qt.SolidLine, Qt.RoundCap))
            for a, b in self.roads:
                p.drawLine(a, b)
            p.setPen(Qt.NoPen)
        if self.buildings:
            pen = QPen(BUILDING_COLOUR, 2)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(QColor(BUILDING_COLOUR.red(), BUILDING_COLOUR.green(),
                              BUILDING_COLOUR.blue(), 70))
            for poly in self.buildings:
                p.drawPolygon(poly)
            p.setPen(Qt.NoPen)
        if self.trees and self.show_ground:  # small and quiet: what is in a thing's way
            pen = QPen(SCENERY_COLOUR, 1)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(QColor(SCENERY_COLOUR.red(), SCENERY_COLOUR.green(),
                              SCENERY_COLOUR.blue(), 110))
            for c, r in self.trees:
                p.drawEllipse(c, r, r)
            p.setPen(Qt.NoPen)
        p.setBrush(QColor(40, 48, 58))
        p.drawPath(self.dim_path)
        p.setBrush(QColor(44, 95, 87))
        p.drawPath(self.floor_path)
        pen = QPen(QColor(150, 210, 190))
        pen.setCosmetic(True)
        p.setPen(pen)
        for x1, y1, x2, y2 in self.outline:
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        if self.past_outline or not self.past_path.isEmpty():   # past the count: faded, dashed
            p.setPen(Qt.NoPen)
            p.setBrush(PAST_FILL)
            p.drawPath(self.past_path)
            pen = QPen(PAST_EDGE, 1, Qt.DashLine)
            pen.setCosmetic(True)
            p.setPen(pen)
            for x1, y1, x2, y2 in self.past_outline:
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        if self.grid:
            pen = QPen(QColor(70, 84, 100))
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            for r, _label in self.rings:
                p.drawEllipse(QPointF(0.0, 0.0), r, r)
            reach = self.rings[-1][0] if self.rings else 1.0
            p.drawLine(QPointF(-reach, 0.0), QPointF(reach, 0.0))
            p.drawLine(QPointF(0.0, -reach), QPointF(0.0, reach))
        for x, y, r, _label in self.squares:
            pen = QPen(QColor(230, 200, 90), 1, Qt.DashLine)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.setBrush(QColor(230, 200, 90, SCATTER_FILL))
            p.drawRect(QRectF(x - r, y - r, 2 * r, 2 * r))
        self.paint_reach(p)
        self.paint_hearing(p)
        wired = self._wired()
        self.wired = wired
        view = self.transform()
        for i, it in enumerate(self.items):
            if not it["shown"] or it["poly"] is None:
                continue
            picked = it is self._sel()
            p.setBrush(Qt.NoBrush)
            if i in wired:
                colour = QColor(_shade(it))
                if picked:
                    colour = colour.lighter(170)
                pen = QPen(colour, 1.6 if picked else 1)
                pen.setCosmetic(True)
                p.setPen(pen)
                p.setTransform(self.thing_transform(it) * view)
                p.drawPath(it["wpath"])
                p.setTransform(view)
                continue
            pen = QPen(_shade(it), 2 if picked else 1)
            pen.setCosmetic(True)
            p.setPen(pen)
            if it.get("spin"):
                p.setTransform(QTransform.fromTranslate(-it["x"], -it["y"])
                               * QTransform().rotateRadians(it["spin"])
                               * QTransform.fromTranslate(it["x"], it["y"]) * view)
                p.drawPolygon(it["poly"])
                p.setTransform(view)
            else:
                p.drawPolygon(it["poly"])
        p.restore()
        reach = max(8.0, 0.6 * self.scale)
        for i, it in enumerate(self.items):
            if not it["shown"]:
                continue
            c = self.to_screen(it["x"], it["y"])
            p.setPen(QPen(_shade(it), 2))
            p.setBrush(Qt.NoBrush)
            if it["poly"] is None:
                p.drawEllipse(c, 4, 4)
            fx, fy = it["facing"]
            tip = QPointF(c.x() + fx * reach, c.y() - fy * reach)
            p.drawLine(c, tip)
            if it["flagged"]:
                p.setPen(QPen(CLOSE_EDGE, 2, Qt.DotLine))
                p.drawEllipse(c, 9, 9)
            if it.get("indoors"):              # written outdoors, made in a building's room
                p.setPen(QPen(BUILDING_COLOUR, 2))
                p.drawRect(QRectF(c.x() - 6, c.y() - 6, 12, 12))
            if it.get("no_room"):              # the server cannot make it here: a cross
                p.setPen(QPen(NO_ROOM_COLOUR, 3))
                p.drawLine(QPointF(c.x() - 8, c.y() - 8), QPointF(c.x() + 8, c.y() + 8))
                p.drawLine(QPointF(c.x() - 8, c.y() + 8), QPointF(c.x() + 8, c.y() - 8))
            if i == self.ringed and self.ring_colour is not None:
                p.setPen(QPen(self.ring_colour, 3))
                p.drawEllipse(c, 17, 17)
            if i == self.selected:
                p.setPen(QPen(QColor(255, 255, 255), 1))
                p.drawEllipse(c, 13, 13)
                if self._has_knob(i):          # the handle that turns it
                    k = self.knob(i)
                    p.drawLine(c, k)
                    p.setBrush(QColor(255, 220, 120))
                    p.drawEllipse(k, KNOB_RADIUS, KNOB_RADIUS)
                    p.setBrush(Qt.NoBrush)
        p.setPen(QPen(LINK_COLOUR, 1, Qt.DashLine))
        for x1, y1, x2, y2 in (self.link_lines if self.show_links else ()):
            p.drawLine(self.to_screen(x1, y1), self.to_screen(x2, y2))
        p.setPen(QPen(QColor(255, 255, 255, 170), 1, Qt.DashLine))
        for x, y, fx, fy in self.ghosts:
            c = self.to_screen(x, y)
            p.drawEllipse(c, 5, 5)
            p.drawLine(c, QPointF(c.x() + fx * reach, c.y() - fy * reach))
        # the captions: words on a plate of the map's own dark, so they read on any ground,
        # in the map's label grey (the open land) or the thing's own colour (a generator)
        fm = p.fontMetrics()
        land = self.land_caption()
        if land is not None:
            box, text = land
            p.fillRect(box, QColor(16, 20, 26, 200))
            p.setPen(QColor(150, 165, 185))
            p.drawText(QPointF(box.left() + CAPTION_PAD, box.top() + CAPTION_PAD + fm.ascent()), text)
        for box, text, i in self.generator_captions():
            p.fillRect(box, QColor(16, 20, 26, 200))
            p.setPen(QColor(_shade(self.items[i])).lighter(125))
            p.drawText(QPointF(box.left() + CAPTION_PAD, box.top() + CAPTION_PAD + fm.ascent()), text)
        self.paint_traps(p)                    # the Traps tab's traps, over the things
        title = self.selected_title()          # the picked thing's name, over it
        if title is not None:
            box, text = title
            p.fillRect(box, TITLE_PLATE)
            p.setPen(TITLE_INK)
            p.drawText(QPointF(box.left() + CAPTION_PAD, box.top() + CAPTION_PAD + fm.ascent()), text)
        if self.grid:
            p.setPen(QColor(150, 165, 185))
            for r, label in self.rings:           # written to the north and to the east
                for c in (self.to_screen(0.0, r), self.to_screen(r, 0.0)):
                    p.drawText(QPointF(c.x() + 4, c.y() - 3), label)
            p.drawText(QPointF(8, 16), "North is up")
            if self.bar is not None:
                y = self.height() - 12
                p.drawLine(QPointF(10, y), QPointF(10 + self.bar[0], y))
                p.drawText(QPointF(10, y - 4), self.bar[1])
        p.end()
        for o in self.overlays:
            o.after_paint()                # out of the way of the thing picked and its knob

    @property
    def selected(self):
        return self._selected

    @selected.setter
    def selected(self, value):
        if value != self._selected:
            self._selected = value
            self.selection_changed.emit()
            self.update()                  # its title and ring follow

    def _sel(self):
        return self.items[self.selected] if 0 <= self.selected < len(self.items) else None

    # -- files dropped on it --
    @staticmethod
    def sql_paths(mime):
        """The local .sql files a drag carries."""
        if not mime.hasUrls():
            return []
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith(".sql")]

    def dragEnterEvent(self, event):
        if self.sql_paths(event.mimeData()):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if self.sql_paths(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = self.sql_paths(event.mimeData())
        if paths:
            event.acceptProposedAction()
            self.dropped.emit(paths)

    # -- the mouse --
    def wheelEvent(self, event):
        notch = event.angleDelta().y() or event.angleDelta().x()
        if event.modifiers() & Qt.ShiftModifier:
            it = self._sel()
            if it is not None and it.get("editable") and notch:
                self.turned.emit(self.selected, TURN_STEP if notch > 0 else -TURN_STEP)
            return
        self.fitted = None
        before = self.to_world(event.position())
        self.scale *= 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale = min(max(self.scale, 0.05), 400.0)
        after = self.to_world(event.position())
        self.centre = (self.centre[0] + before[0] - after[0],
                       self.centre[1] + before[1] - after[1])
        self._regrid()
        self.update()

    def contextMenuEvent(self, event):
        x, y = self.to_world(QPointF(event.pos()))
        self.menu_at.emit(snap(x, self.snap_step), snap(y, self.snap_step),
                          self.thing_at(QPointF(event.pos())))

    def _start_aim(self, i):
        self._aiming = (i, self.items[i]["facing"])
        self._moving = self._drag = None

    def mouseDoubleClickEvent(self, event):
        super().mouseDoubleClickEvent(event)       # a press, as before
        if event.button() == Qt.LeftButton and not self.placing:
            i = self.thing_at(event.position())
            if i >= 0:
                self.double_picked.emit(i)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self._moving = self._aiming = self._refusing = None
        pos = event.position()
        if self.trap_stand:                    # the Traps tab: a press stands a trap, a drag turns it
            x, y = self.to_world(pos)
            self._trapping = (pos, snap(x, self.snap_step), snap(y, self.snap_step))
            return
        over = self.thing_at(pos) if self.placing and self.placing_spares else -1
        if self.placing and not (over >= 0 and self.items[over].get("editable")):
            x, y = self.to_world(pos)
            self.click_shift = bool(event.modifiers() & Qt.ShiftModifier)   # Shift: place again, not once
            self.clicked_at.emit(snap(x, self.snap_step), snap(y, self.snap_step))
            return
        sel = self.selected
        if self._has_knob(sel):
            k = self.knob(sel)
            if math.hypot(k.x() - pos.x(), k.y() - pos.y()) <= KNOB_RADIUS + 3:
                self._start_aim(sel)          # the handle: a drag turns it
                return
        hit = self.thing_at(pos)
        if hit < 0 and self.trap_pins:
            j = self.pin_at(pos)
            if j >= 0:
                self.trap_picked.emit(j)
                return
        if self.rotating and hit < 0 and sel >= 0:
            hit = sel                          # Rotate: a drag anywhere turns the one picked
        self.selected = hit
        self.picked.emit(hit)
        self._drag = (pos, self.centre) if hit < 0 else None
        if hit >= 0 and self.items[hit].get("editable"):
            if self.rotating:
                self._start_aim(hit)
            else:
                it = self.items[hit]
                self._moving = (hit, pos, it["x"], it["y"], it["poly"])
        elif hit >= 0:
            self._refusing = (hit, pos)
        self.update()

    def mouseMoveEvent(self, event):
        if self._trapping is not None and event.buttons() & Qt.LeftButton:
            h = self._trap_heading(event.position())
            self.trap_aim = None if h is None else (self._trapping[1], self._trapping[2], h)
            self.update()
            return
        if self._aiming is not None and event.buttons() & Qt.LeftButton:
            i = self._aiming[0]
            h = self.heading_to(i, event.position())
            if h is not None:
                r = math.radians(h)
                it = self.items[i]
                it["facing"] = (math.sin(r), math.cos(r))
                bx, by = self._aiming[1]          # its drawing turns as far as its facing
                it["spin"] = math.atan2(it["facing"][1], it["facing"][0]) - math.atan2(by, bx)
                self.update()
            return
        if self._refusing is not None and event.buttons() & Qt.LeftButton:
            i, start = self._refusing
            if (event.position() - start).manhattanLength() > 3:
                self._refusing = None
                self.refused.emit(i)
            return
        if self._moving is not None and event.buttons() & Qt.LeftButton:
            i, start, x0, y0, poly = self._moving
            d = event.position() - start
            x = snap(x0 + d.x() / self.scale, self.snap_step)
            y = snap(y0 - d.y() / self.scale, self.snap_step)
            it = self.items[i]
            it["x"], it["y"] = x, y
            if poly is not None:
                it["poly"] = poly.translated(x - x0, y - y0)
            self.update()
            return
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            start, centre = self._drag
            d = event.position() - start
            self.fitted = None
            self.centre = (centre[0] - d.x() / self.scale, centre[1] + d.y() / self.scale)
            self._regrid()
            self.update()
            return
        self.hovered.emit(self.thing_at(event.position()))

    def _trap_heading(self, pos):
        """The bearing from where a trap is being stood to the pointer, None for a press that
        has not moved a few pixels (a click: the facing the tab has)."""
        start, x, y = self._trapping
        dx, dy = pos.x() - start.x(), pos.y() - start.y()
        if math.hypot(dx, dy) < TRAP_DRAG:
            return None
        return math.degrees(math.atan2(dx, -dy)) % 360.0

    def mouseReleaseEvent(self, event):
        if self._trapping is not None:
            h = self._trap_heading(event.position())
            _start, x, y = self._trapping
            self._trapping, self.trap_aim = None, None
            self.update()
            self.trap_stood.emit(x, y, None if h is None else round(h, 1))
            return
        self._drag = self._refusing = None
        if self._aiming is not None:
            i, before = self._aiming
            self._aiming = None
            self.items[i]["spin"] = 0.0
            h = self.heading_to(i, event.position())
            if h is not None and self.items[i]["facing"] != before:
                self.aimed.emit(i, h)
            return
        if self._moving is not None:
            i, _start, x0, y0, _poly = self._moving
            self._moving = None
            it = self.items[i]
            if (it["x"], it["y"]) != (x0, y0):
                self.moved.emit(i, it["x"], it["y"])


def _shade(it):
    """A thing's colour; dimmed when it is only there to be seen around what is
    being built."""
    if not it.get("context"):
        return it["colour"]
    c = QColor(it["colour"])
    c.setAlpha(110)
    return c


def _path(floors):
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for _cell, pts in floors:
        path.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
        path.closeSubpath()
    return path
