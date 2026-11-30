"""The item's colour ranges on one bar: every piece a block over the palette
indices it covers, drawn in the colours it really gives at the item's Shade.

One look shows what a list of numbers hid: where each range sits, which ones
touch, what is left uncovered. Behind the blocks, the body's own windows - skin
0-191, hair 192-255, eyes 256-319 - are grey zones, so a range reaching into
them (recolouring the body) is plain. Below, a thin lane shows the ranges of
items worn under it. Above, ticks mark the colours the picked texture uses.

While a slider under the bar is dragged - an added range's first colour or
size, or where a piece will split - the bar shows where it would go at once
(`preview`), before the item is dressed again on letting go.

Click a block to pick it (its row of controls shows under the bar), and again
for the palette grid; drag inside a piece or an added range to split it where
the line falls, in steps of 8; double-click a block for the palette grid. On a
creature, the colours its pictures use that nothing added covers yet are dotted
blocks in the base palette's own colours: click one to give it a palette.

The body's three windows are also marked on a row of their own under the
numbers (`zone_spans`): a window is always drawn at least MINZONE pixels wide,
however many colours the bar spans (hair is 64 of 2048 colours, 11 pixels at the
tab's 350), kept on top of the item's blocks, which cover the grey behind them.
A name is written only where it fits its own window, measured with the font
itself (`zone_label_rects`: the whole "body hair", else "hair", else none), so
two names never print over each other; the whole text is in the tooltip. When any
window has no room for its name, a one-line legend under the bar names all three
with their colours (`zone_legend`). The
numbers under the lane (`axis_labels`) are dropped where one would touch the
last, and the last sits inside the bar, its width the font's own. The bar only shows and says what was done: the Colours
tab (panels/models/wearing.py) changes the pieces.
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from core.dat import dress

MARGIN = 6
TICKS, LANE, UNDER, SCALE = 10, 40, 8, 14     # heights: used ticks, blocks, items under, numbers
MINZONE = 6                                   # the least pixels a body window is drawn
LAST = 2048
ZONES = (("skin", dress.SKIN), ("hair", dress.HAIR), ("eyes", dress.EYES))


class RangeBar(QWidget):
    picked = Signal(object)           # a block's tag: ("piece", g, i) or ("added", k)
    split = Signal(object, int)       # a piece's tag, and the colour to split it at
    wants_palette = Signal(object)    # a block's tag: give it a set from the grid

    def __init__(self, parent=None):
        super().__init__(parent)
        self.blocks = []              # (tag, first, colours, [rgb per colour], tooltip)
        self.under = []               # (label, first, colours)
        self.used = set()             # colours the picked texture uses
        self.selected = None
        self.span = 320
        self.human = True             # the body's skin, hair and eyes windows are drawn: a human body's only
        self.cut = None               # (tag, colour) while a split is dragged
        self.ghost = None             # (first colour, colours) while a range's slider is dragged
        self.press = None
        self.setMouseTracking(True)
        self.setMinimumHeight(self.wanted_height())

    def scale_height(self):
        return max(SCALE, round(QFontMetricsF(self.font()).height()) + 2)

    def zone_height(self):
        return round(QFontMetricsF(self.font()).height()) + 4

    def wanted_height(self):
        return (TICKS + LANE + UNDER + self.scale_height() + self.zone_height() + 4
                + (self.zone_height() if self.zone_legend() else 0))

    def zone_legend(self):
        """One line naming the windows, "skin 0-191 \u00b7 hair 192-255 \u00b7 eyes 256-319", when
        a window is too narrow for its own name (hair is 11 pixels at the tab's
        width); "" when every window carries its name."""
        spans = self.zone_spans()
        if not spans or len(self.zone_label_rects()) == len(spans):
            return ""
        return " \u00b7 ".join(f"{name} {o}-{o + n - 1}" for name, o, n, _r in spans)

    def resizeEvent(self, e):
        self.setMinimumHeight(self.wanted_height())
        super().resizeEvent(e)

    def sizeHint(self):
        return QSize(400, self.wanted_height())

    def changeEvent(self, e):
        if e.type() == e.Type.FontChange:
            self.setMinimumHeight(self.wanted_height())
        super().changeEvent(e)

    def set_data(self, blocks, under=(), used=(), selected=None):
        self.blocks, self.under, self.used = list(blocks), list(under), set(used)
        self.selected, self.cut, self.ghost = selected, None, None
        ends = [o + n for _t, o, n, _s, _l in self.blocks] + [o + n for _l, o, n in self.under]
        ends += [i + 1 for i in self.used] + [dress.EYES[0] + dress.EYES[1]]
        self.span = min(LAST, (max(ends) + 63) // 64 * 64)
        self.update()

    # ---- where things are -------------------------------------------------------
    def x_of(self, colour):
        return MARGIN + colour * (self.width() - 2 * MARGIN) / self.span

    def colour_at(self, x):
        return int((x - MARGIN) * self.span / max(1, self.width() - 2 * MARGIN))

    def zone_spans(self):
        """The body's windows on the bar: [(name, first colour, colours, rect)],
        the rect in the zone row, at least MINZONE wide and inside the bar."""
        top = TICKS + LANE + UNDER + self.scale_height()
        out = []
        for name, (o, n) in (ZONES if self.human else ()):
            a, b = max(o, 0), min(o + n, self.span)
            if a >= b:
                continue
            x0, x1 = self.x_of(a), self.x_of(b)
            x1 = max(x0 + MINZONE, min(x1, float(self.width())))
            out.append((name, o, n, QRectF(x0, top, x1 - x0, self.zone_height())))
        return out

    def zone_label_rects(self):
        """[(text, rect)] for the windows whose name fits inside their own
        rectangle: "body hair", else "hair", else nothing."""
        fm = QFontMetricsF(self.font())
        out = []
        for name, _o, _n, r in self.zone_spans():
            for text in (f"body {name}", name):
                if fm.horizontalAdvance(text) + 4 <= r.width():
                    out.append((text, r))
                    break
        return out

    def axis_labels(self):
        """[(text, rect)] for the numbers under the lane: none touching the
        one before, the last always kept, every rectangle inside the bar."""
        fm = QFontMetricsF(self.font())
        step = 64 if self.span <= 512 else 256
        top, h = TICKS + LANE + UNDER, self.scale_height()
        out = []
        cs = list(range(0, self.span + 1, step))
        for k, c in enumerate(cs):
            text = str(c)
            w = fm.horizontalAdvance(text) + 4
            left = max(0.0, min(self.x_of(c) - w / 2, self.width() - w))
            r = QRectF(left, top, w, h)
            if k == len(cs) - 1:
                while out and out[-1][1].right() + 2 > r.left():
                    out.pop()
            elif out and out[-1][1].right() + 2 > r.left():
                continue
            out.append((text, r))
        return out

    def block_at(self, x, y):
        if not TICKS <= y < TICKS + LANE:
            return None
        c = self.colour_at(x)
        return next((b for b in self.blocks if b[1] <= c < b[1] + b[2]), None)

    def preview(self, tag, first=None, count=None, cut=None):
        """Show at once where a slider puts things, before the item is dressed
        again: a range's new span (`first`, `count`) outlined over the bar, or
        a piece's split line at colour `cut`. None of them clears it."""
        self.ghost = (first, count) if first is not None and count else None
        self.cut = (tag, cut) if cut is not None else None
        if self.ghost is not None:
            self.span = min(LAST, max(self.span, (first + count + 63) // 64 * 64))
        self.update()

    @staticmethod
    def cut_in(block, colour):
        """Where a piece would split for a colour: a step of 8 inside it, or None."""
        tag, o, n = block[0], block[1], block[2]
        if tag[0] not in ("piece", "added") or n < 16:
            return None
        return max(o + 8, min(o + n - 8, round(colour / 8) * 8))

    # ---- drawing -------------------------------------------------------------
    def paintEvent(self, _e):
        p = QPainter(self)
        pal = self.palette_()
        lo, hi = 0, self.span
        lane = QRectF(self.x_of(lo), TICKS, self.x_of(hi) - self.x_of(lo), LANE)
        p.fillRect(lane, pal["empty"])
        for name, (o, n) in (ZONES if self.human else ()):
            a, b = max(o, lo), min(o + n, hi)
            if a >= b:
                continue
            r = QRectF(self.x_of(a), TICKS, self.x_of(b) - self.x_of(a), LANE)
            p.fillRect(r, pal["zone"])
        for tag, o, n, strip, _tip in self.blocks:
            x0, x1 = self.x_of(o), self.x_of(o + n)
            for k, rgb in enumerate(strip or ()):
                xa, xb = self.x_of(o + k), self.x_of(o + k + 1)
                p.fillRect(QRectF(xa, TICKS + 4, max(1.0, xb - xa + 0.5), LANE - 8), QColor(*rgb))
            pen = QPen(pal["sel"] if tag == self.selected else pal["edge"], 3 if tag == self.selected else 1)
            if tag[0] == "added":
                pen.setStyle(Qt.DashLine)
            elif tag[0] == "free":
                pen.setStyle(Qt.DotLine)
            p.setPen(pen)
            p.drawRect(QRectF(x0, TICKS + 2, x1 - x0, LANE - 4))
        for _label, o, n in self.under:
            p.fillRect(QRectF(self.x_of(o), TICKS + LANE + 1, self.x_of(o + n) - self.x_of(o), UNDER - 2),
                       pal["under"])
        p.setPen(pal["tick"])
        for c in self.used:
            x = self.x_of(c + 0.5)
            p.drawLine(QPointF(x, 1), QPointF(x, TICKS - 1))
        if self.ghost is not None:
            o, n = self.ghost
            pen = QPen(pal["sel"], 2)
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.x_of(o), TICKS + 1, self.x_of(o + n) - self.x_of(o), LANE - 2))
        if self.cut is not None:
            p.setPen(QPen(pal["sel"], 2))
            x = self.x_of(self.cut[1])
            p.drawLine(QPointF(x, TICKS), QPointF(x, TICKS + LANE))
        p.setPen(pal["text"])
        for text, r in self.axis_labels():
            p.drawText(r, Qt.AlignCenter, text)
        for _name, _o, _n, r in self.zone_spans():
            p.fillRect(r.adjusted(0, 1, 0, -1), pal["zonebar"])
            p.setPen(QPen(pal["edge"], 1))
            p.drawRect(r.adjusted(0, 1, 0, -1))
        p.setPen(pal["text"])
        for text, r in self.zone_label_rects():
            p.drawText(r, Qt.AlignCenter, text)
        legend = self.zone_legend()
        if legend:
            top = TICKS + LANE + UNDER + self.scale_height() + self.zone_height() + 2
            p.drawText(QRectF(MARGIN, top, self.width() - 2 * MARGIN, self.zone_height()),
                       Qt.AlignLeft | Qt.AlignVCenter, legend)
        p.end()

    def palette_(self):
        base = self.palette()
        dark = base.window().color().lightness() < 128
        return {"empty": QColor(60, 60, 60) if dark else QColor(235, 235, 235),
                "zone": QColor(90, 90, 90, 120) if dark else QColor(170, 170, 170, 110),
                "zonebar": QColor(90, 90, 90, 90) if dark else QColor(170, 170, 170, 90),
                "edge": base.text().color(), "text": base.text().color(),
                "sel": QColor(255, 140, 0), "under": QColor(120, 160, 220), "tick": base.text().color()}

    # ---- the mouse ---------------------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.press = (e.position().x(), self.block_at(e.position().x(), e.position().y()))

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if self.press and self.press[1] and abs(x - self.press[0]) > 4:
            at = self.cut_in(self.press[1], self.colour_at(x))
            self.cut = (self.press[1][0], at) if at is not None else None
            self.update()

    def mouseReleaseEvent(self, e):
        press, self.press = self.press, None
        if press is None or press[1] is None:
            return
        if self.cut is not None:
            tag, at = self.cut
            self.cut = None
            self.split.emit(tag, at)
        else:
            self.picked.emit(press[1][0])

    def mouseDoubleClickEvent(self, e):
        b = self.block_at(e.position().x(), e.position().y())
        if b is not None:
            self.wants_palette.emit(b[0])

    def zone_tip(self, x, y):
        """The body window under (x, y) in the zone row, named with its colours."""
        for name, o, n, r in self.zone_spans():
            if r.contains(x, y):
                return f"body {name}: colours {o}-{o + n - 1}"
        return None

    def event(self, e):
        if e.type() == e.Type.ToolTip:
            x, y = e.pos().x(), e.pos().y()
            b = self.block_at(x, y)
            zone = self.zone_tip(x, y)
            if b is not None:
                QToolTip.showText(e.globalPos(), b[4], self)
            elif zone is not None:
                QToolTip.showText(e.globalPos(), zone, self)
            elif TICKS + LANE <= y < TICKS + LANE + UNDER:
                c = self.colour_at(x)
                hit = [label for label, o, n in self.under if o <= c < o + n]
                QToolTip.showText(e.globalPos(), "\n".join(hit), self) if hit else QToolTip.hideText()
            else:
                QToolTip.hideText()
            return True
        return super().event(e)
