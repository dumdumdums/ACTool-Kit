"""The view choices of a map page, floating in a corner of the map itself.

It also takes them out of
that row, which on Windows wrapped to two lines at 1,100 wide.

`FloatPanel` is a child of the map widget (`view.MapView`), so it is drawn over the
map and moves with it. It holds whatever the page puts in it (`add`) under a header
button that folds it ("View ▾" open, "View ▸" folded; remembered per page under the
key given). Its size is what its contents ask for, cut to the map's own size less a
margin, the contents scrolling inside it: at the panel's least size (600 by 450) the
map can be little more than 160 pixels across, and the panel must still open and be
used there.

**It never covers the thing picked or its knob.** It stands in the top right corner
unless the picked thing or its turning knob (`MapView.knob`) would be under it; then
the first of the other corners - top left, bottom right, bottom left - that leaves both
in view. The map asks after every paint (`MapView.overlay`, `wanted_corner`): what moves
the thing - a drag, a turn, a zoom, a pan, a pick - repaints the map, so the corner is
decided again each time without the page having to say so. The move itself is queued,
never made inside the paint.

Clicks on it go to its own controls, never through to the map.

**It moves where it is dragged**: a
drag on its header puts it anywhere in the map and it stays there - its top left
corner, in the map's own pixels, kept per panel and pulled back inside while the map
is smaller; a plain click on the header still folds it, where it stands. A panel he
has put somewhere is his: it no longer moves out of the picked thing's way. A double
click on the header sends it back to its corner.

A map may have more than one (`MapView.overlays`): the Landblock page's legend is a
second, titled "Legend", whose corners are tried lower right first (`LOW_CORNERS`).
Each takes a corner no earlier panel stands in.

**No two cover each other** (the coordinator's, Dec 3, after the bottom dock opened over a short
map cut "Flag closer than" to "Flag c" under the Legend; the way): a corner is
clear only where the panel's rect also misses every earlier panel's (`earlier_rects`, the ones in
corners and the ones he dragged). Where no corner is clear open, a later panel
first takes one that misses the earlier panels though it covers the thing picked (as any panel
but the Legend did before), else shows its header alone for the moment (`aside`, as below) in a
corner where that fits. One made with `steps_aside` (the Legend) that finds no corner even for its
header shows its header alone beside one, along the corner's edge as near it as misses the other
panels (`spot`, asked whether the Legend should fold rather than stay open over View:
"yes"), and where not even that fits, its header alone in its corner all the same. Any
other panel, where even its header fits nowhere (a map smaller than the headers), stands in its
corner as before. The first panel (View) never gives way: the later ones do.

**One made with `steps_aside` folds for the moment where no corner is clear** (the
Legend, mine): a panel as wide as its words need - on Windows, in a small window,
more than half the map - can find no corner clear of a thing picked under it, and
rather than be cut to too narrow a width to read, or cover the thing, it shows its
header alone ("Legend ▸") while that lasts and opens again by itself. Nothing is
remembered: a fold of his own is the header's click.
"""
from PySide6.QtCore import QEvent, QPointF, QRect, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QFrame, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout,
                               QWidget)

from core import settings

MARGIN = 6                  # pixels between the panel and the map's edges
CLEAR = 16                  # pixels kept clear around the picked thing and its knob
TOP_RIGHT, TOP_LEFT, BOTTOM_RIGHT, BOTTOM_LEFT = range(4)
CORNERS = (TOP_RIGHT, TOP_LEFT, BOTTOM_RIGHT, BOTTOM_LEFT)
LOW_CORNERS = (BOTTOM_RIGHT, BOTTOM_LEFT, TOP_RIGHT, TOP_LEFT)    # a second panel's order
OPEN, FOLDED = "View ▾", "View ▸"


class FloatPanel(QFrame):
    def __init__(self, map_view, key, title="View", corners=CORNERS, steps_aside=False):
        super().__init__(map_view)
        self.map, self.key = map_view, key
        self.title, self.corners = title, tuple(corners)
        self.corner = self.corners[0]
        self.steps_aside = steps_aside
        self.aside = False                 # folded for the moment: no corner is clear of the thing picked
        self.spot = None                   # (x, y) of its header alone, beside a corner none was clear in
        self._queued = False
        self.setFrameShape(QFrame.StyledPanel)
        self.setAutoFillBackground(True)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(2)
        self.head = QToolButton()
        self.head.setAutoRaise(True)
        self.head.setCheckable(True)
        self.head.setToolTip("Click to fold or open; drag to move it; double click to send it "
                             "back to its corner")
        self.head.installEventFilter(self)
        self._press = None                 # where the header was pressed, while it is held
        self._dragging = False
        got = settings.load_value(key + ".at", "")
        try:
            x, y = (int(t) for t in str(got).split(","))
            self.at = (max(x, 0), max(y, 0))
        except ValueError:
            self.at = None                 # (x, y) of its top left corner, where he put it
        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(2)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.body)
        self.scroll.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        v.addWidget(self.head)
        v.addWidget(self.scroll, 1)
        self.head_row = None               # the header with a control beside it (`beside_head`), once
        self.head.setChecked(not settings.load_value(key, False, bool))
        self.head.toggled.connect(self._toggled)
        self._show_open()
        if map_view.overlay is None:
            map_view.overlay = self         # the first: the view choices
        map_view.overlays.append(self)      # each takes a corner no earlier one stands in

    # -- what it holds --
    def add(self, widget):
        self.rows.addWidget(widget)
        self.place()
        return widget

    def beside_head(self, widget):
        """A control at the header's right (the landblock tab's View box: Fit),
        shown folded or open; the header still folds and drags."""
        if self.head_row is None:
            from PySide6.QtWidgets import QHBoxLayout
            self.head_row = QWidget()
            h = QHBoxLayout(self.head_row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(4)
            lay = self.layout()
            lay.removeWidget(self.head)
            h.addWidget(self.head, 1)
            lay.insertWidget(0, self.head_row)
        self.head_row.layout().addWidget(widget)
        self.place()
        return widget

    def is_open(self):
        return self.head.isChecked()

    def set_open(self, on):
        self.head.setChecked(bool(on))

    def _toggled(self, on):
        settings.save_value(self.key, not on)
        self._show_open()

    def _show_open(self):
        on = self.head.isChecked() and not self.aside
        self.head.setText(f"{self.title} {'▾' if on else '▸'}")
        self.scroll.setVisible(on)
        self.place()

    # -- where it stands --
    def wanted_size(self, opened=None):
        """What its contents ask for, cut to the map less the margins: open as it is shown now,
        or as `opened` says."""
        if opened is None:
            opened = self.is_open() and not self.aside
        head = (self.head_row or self.head).sizeHint()
        m = self.layout().contentsMargins()
        w, h = head.width(), head.height()
        if opened:
            body = self.body.sizeHint()
            bar = self.scroll.verticalScrollBar().sizeHint().width()
            w = max(w, body.width() + bar)
            h += self.layout().spacing() + body.height()
        w += m.left() + m.right() + 2 * self.frameWidth()
        h += m.top() + m.bottom() + 2 * self.frameWidth()
        room_w = max(self.map.width() - 2 * MARGIN, head.width())
        room_h = max(self.map.height() - 2 * MARGIN, head.height())
        return min(w, room_w), min(h, room_h)

    # -- dragged by its header --
    def eventFilter(self, obj, event):
        if obj is self.head:
            kind = event.type()
            if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._press, self._dragging = event.globalPosition().toPoint(), False
            elif kind == QEvent.MouseMove and self._press is not None:
                now = event.globalPosition().toPoint()
                if not self._dragging and (now - self._press).manhattanLength() \
                        >= QApplication.startDragDistance():
                    self._dragging, self._grab = True, self._press - self.pos()
                if self._dragging:
                    self.move_to(now - self._grab)
                    return True
            elif kind == QEvent.MouseButtonRelease and self._press is not None:
                self._press = None
                if self._dragging:           # a drag is not a click: it does not fold
                    self._dragging = False
                    self.head.setDown(False)
                    return True
            elif kind == QEvent.MouseButtonDblClick:
                self.to_corner()
                return True
        return super().eventFilter(obj, event)

    def _room(self, size=None):
        w, h = size or self.wanted_size()
        return (max(self.map.width() - w - 2 * MARGIN, 0), max(self.map.height() - h - 2 * MARGIN, 0))

    def move_to(self, point):
        """Put its top left corner at `point` (the map's own pixels), kept inside the
        map, and remember the place."""
        rw, rh = self._room()
        self.at = (MARGIN + min(max(point.x() - MARGIN, 0), rw), MARGIN + min(max(point.y() - MARGIN, 0), rh))
        settings.save_value(self.key + ".at", f"{self.at[0]},{self.at[1]}")
        self.place()

    def to_corner(self):
        """Forget where it was dragged: it stands in a corner again."""
        self.at = None
        settings.save_value(self.key + ".at", "")
        self.place()

    def wanted_rect(self):
        """Where it should stand now: where he put it, else its corner."""
        size = self.wanted_size()
        if self.at is None and self.spot is not None:
            return QRect(self.spot[0], self.spot[1], int(size[0]), int(size[1]))
        if self.at is None:
            return self.rect_at(self.corner, size)
        rw, rh = self._room(size)
        return QRect(min(self.at[0], MARGIN + rw), min(self.at[1], MARGIN + rh), int(size[0]), int(size[1]))

    def rect_at(self, corner, size=None):
        w, h = size or self.wanted_size()
        mw, mh = self.map.width(), self.map.height()
        x = MARGIN if corner in (TOP_LEFT, BOTTOM_LEFT) else mw - w - MARGIN
        y = MARGIN if corner in (TOP_LEFT, TOP_RIGHT) else mh - h - MARGIN
        return QRect(int(x), int(y), int(w), int(h))

    def keep_clear(self):
        """The screen points it must not cover: the thing picked, and its knob."""
        mp = self.map
        i = mp.selected
        if not 0 <= i < len(mp.items) or not mp.items[i]["shown"]:
            return []
        it = mp.items[i]
        out = [mp.to_screen(it["x"], it["y"])]
        if mp._has_knob(i):
            out.append(mp.knob(i))
        return out

    def earlier_rects(self):
        """Where the panels before it on the map stand (or will, once placed): a corner of its own
        must miss them all. (None is ever hidden: each folds to its header instead.)"""
        overlays = self.map.overlays
        mine = overlays.index(self) if self in overlays else 0
        return [o.wanted_rect() for o in overlays[:mine]]

    def _clear_corner(self, size, points=True):
        """The first of its corners whose rect at `size` misses every earlier panel (so none
        takes a corner another stands in) and (with `points`) leaves the thing picked and its knob in view; None
        where there is none."""
        points = self.keep_clear() if points else []
        others = self.earlier_rects()           # a corner an earlier panel stands in is among them
        for corner in self.corners:
            at = self.rect_at(corner, size)
            if any(at.intersects(o) for o in others):
                continue
            r = at.adjusted(-CLEAR, -CLEAR, CLEAR, CLEAR)
            if not any(r.contains(QPointF(p).toPoint()) for p in points):
                return corner
        return None

    def _clear_spot(self, size):
        """(corner, (x, y)): along the edge of the first of its corners where it can be, the place
        nearest that corner that misses every earlier panel, beside one of them; None where there
        is none."""
        others = self.earlier_rects()
        w, h = int(size[0]), int(size[1])
        lo, hi = MARGIN, self.map.width() - w - MARGIN
        for corner in self.corners:
            home = self.rect_at(corner, size)
            xs = sorted({x for o in others for x in (o.left() - MARGIN - w, o.right() + 1 + MARGIN)
                         if lo <= x <= hi}, key=lambda x: abs(x - home.x()))
            for x in xs:
                if not any(QRect(x, home.y(), w, h).intersects(o) for o in others):
                    return corner, (x, home.y())
        return None

    def wanted_place(self):
        """(corner, aside, spot): a corner clear at its open size; else, for one that steps aside,
        a corner clear folded, for the moment; else one that misses the earlier panels though
        it covers the thing picked; else its header alone where that misses them; else, for one
        that steps aside (the Legend), its header alone beside a corner where that
        misses them (`spot`), or where nothing does, its header alone in its corner all the same;
        else where it is (a map smaller than the headers), as it is."""
        opened = self.is_open()
        open_size, folded_size = self.wanted_size(opened), self.wanted_size(False)
        corner = self._clear_corner(open_size)
        if corner is not None:
            return corner, False, None
        if self.steps_aside and opened:
            corner = self._clear_corner(folded_size)
            if corner is not None:
                return corner, True, None
        corner = self._clear_corner(open_size, points=False)
        if corner is not None:
            return corner, False, None
        if opened:
            corner = self._clear_corner(folded_size, points=False)
            if corner is not None:
                return corner, True, None
        if self.steps_aside and opened:
            got = self._clear_spot(folded_size)
            if got is not None:
                return got[0], True, got[1]
            return self.corner, True, None
        return self.corner, False, None

    def wanted(self):
        """(corner, aside): see `wanted_place`."""
        return self.wanted_place()[:2]

    def wanted_corner(self):
        return self.wanted()[0]

    def covers(self, point):
        return self.isVisible() and self.geometry().contains(QPointF(point).toPoint())

    def place(self):
        """Size it and put it in the corner wanted now."""
        self._queued = False
        if self.at is None:
            self.corner, aside, self.spot = self.wanted_place()
            if aside != self.aside:
                self.aside = aside
                self.head.setText(f"{self.title} {'▾' if self.is_open() and not aside else '▸'}")
                self.scroll.setVisible(self.is_open() and not aside)
        elif self.aside:
            self.aside, self.spot = False, None
            self._show_open()
            return
        self.setGeometry(self.wanted_rect())
        self.raise_()

    def after_paint(self):
        """The map was painted: when the corner or the size should change, move it -
        queued, never inside the paint."""
        if self._queued:
            return
        moved = self.at is None and self.wanted_place() != (self.corner, self.aside, self.spot)
        if moved or self.geometry() != self.wanted_rect():
            self._queued = True
            QTimer.singleShot(0, self.place)
