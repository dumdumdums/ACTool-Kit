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
        head = self.head.sizeHint()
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

    def _clear_corner(self, size):
        """The first of its corners no earlier panel takes whose rect at `size` leaves the
        thing picked and its knob in view; None where there is none."""
        points = self.keep_clear()
        mine = self.map.overlays.index(self) if self in self.map.overlays else 0
        taken = {o.corner for o in self.map.overlays[:mine] if o.at is None}
        for corner in self.corners:
            if corner in taken:
                continue
            r = self.rect_at(corner, size).adjusted(-CLEAR, -CLEAR, CLEAR, CLEAR)
            if not any(r.contains(QPointF(p).toPoint()) for p in points):
                return corner
        return None

    def wanted(self):
        """(corner, aside): a corner clear at its open size; else, for one that steps aside,
        a corner clear folded, for the moment; else where it is (a tiny map), as it is."""
        opened = self.is_open()
        corner = self._clear_corner(self.wanted_size(opened))
        if corner is not None:
            return corner, False
        if self.steps_aside and opened:
            corner = self._clear_corner(self.wanted_size(False))
            if corner is not None:
                return corner, True
        return self.corner, False

    def wanted_corner(self):
        return self.wanted()[0]

    def covers(self, point):
        return self.isVisible() and self.geometry().contains(QPointF(point).toPoint())

    def place(self):
        """Size it and put it in the corner wanted now."""
        self._queued = False
        if self.at is None:
            self.corner, aside = self.wanted()
            if aside != self.aside:
                self.aside = aside
                self.head.setText(f"{self.title} {'▾' if self.is_open() and not aside else '▸'}")
                self.scroll.setVisible(self.is_open() and not aside)
        elif self.aside:
            self.aside = False
            self._show_open()
            return
        self.setGeometry(self.wanted_rect())
        self.raise_()

    def after_paint(self):
        """The map was painted: when the corner or the size should change, move it -
        queued, never inside the paint."""
        if self._queued:
            return
        moved = self.at is None and self.wanted() != (self.corner, self.aside)
        if moved or self.geometry() != self.wanted_rect():
            self._queued = True
            QTimer.singleShot(0, self.place)
