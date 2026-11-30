"""The colour coverage bar on a Gear Knight's Colours step: how much of its plating each
colour paints, one stretch per colour (or per piece of a split colour) as wide as its
share, in the colour it shows, then a hatched stretch for the colours nothing on the step
covers - with a one-line caption under it.

It is the Gear Knight Creator's bar (reference/Gear Knight Creator v15.html: the markup
`<div class="bar" id="bar">` and `#barnote`, lines 255-256, its style lines 68-70, and the
end of `refresh()`, lines 3005-3022, filling it from `PATS[S.pat].frac`): three stretches,
Body, Trim and Gear, each as wide as the share of the body style's texels whose palette
index lies in that colour's band, in that colour, labelled "Body 81.5%" where it fits,
"81.5%" where only that does, its tooltip "Body 81.5% of surface", and the note "Pattern N
splits the surface ...". Here the share is of every plating texture the 3D view draws through
the body's own palette (core.npcplating.split_counts, counted on the worker once a look, the
count the split already uses), so a texture of its own on a part changes it as the Creator's
fixed per-pattern figure cannot; a split colour is a stretch per piece; and the colours past
the eyes' band, which no colour on the step reaches, are a stretch of their own.

Never colour alone: each stretch carries its words where they fit, measured with the font,
and its tooltip in plain words; the caption says the shares too. Display only: nothing here is
saved. The bar is a fixed height from the font and as wide as the step gives it (no least
width of its own beyond a few pixels), so it never holds the window open.
"""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

GREY = (128, 128, 128)            # a stretch whose colour is not read yet


def share_words(px, total):
    """A share as the Creator writes it: one decimal place."""
    return f"{100.0 * px / total:.1f}%" if total else "0.0%"


class CoverageBar(QWidget):
    """The bar alone: `set_stretches` gives it what to draw; it works nothing out itself."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stretches = []           # (name, share 0-1, rgb or None for "nothing covers", tooltip)
        self.about = ""               # the whole bar's tooltip, after a stretch's own
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumWidth(1)
        self.setFixedHeight(self.wanted_height())
        self.setMouseTracking(True)

    def wanted_height(self):
        return round(QFontMetricsF(self.font()).height() * 1.6)

    def changeEvent(self, e):
        if e.type() == e.Type.FontChange:
            self.setFixedHeight(self.wanted_height())
        super().changeEvent(e)

    def sizeHint(self):
        return QSize(200, self.wanted_height())

    def minimumSizeHint(self):
        return QSize(1, self.wanted_height())

    def set_stretches(self, stretches, about):
        """[(name, share, rgb or None, tooltip)] in order, None for the stretch nothing covers;
        those with no share are not drawn (the bar's tooltip still names them)."""
        self.stretches = [s for s in stretches if s[1] > 0]
        self.about = about
        self.setToolTip(about)
        self.update()

    def rects(self):
        """[(stretch, QRectF)]: each drawn stretch's place, left to right, filling the bar."""
        w, h = max(self.width() - 2, 0), self.height() - 2
        out, x = [], 1.0
        whole = sum(s[1] for s in self.stretches) or 1.0
        for s in self.stretches:
            sw = w * s[1] / whole
            out.append((s, QRectF(x, 1, sw, h)))
            x += sw
        return out

    def label_of(self, stretch, width):
        """The words drawn on a stretch: "name 50.0%", else "50.0%", else none - whichever
        fits, measured with the font."""
        fm = QFontMetricsF(self.font())
        pct = f"{100.0 * stretch[1]:.1f}%"
        for text in (f"{stretch[0]} {pct}", pct):
            if fm.horizontalAdvance(text) + 6 <= width:
                return text
        return ""

    def stretch_at(self, x):
        return next((s for s, r in self.rects() if r.left() <= x < r.right()), None)

    def paintEvent(self, _e):
        p = QPainter(self)
        edge = self.palette().text().color()
        p.fillRect(self.rect().adjusted(1, 1, -1, -1), self.palette().window().color().darker(110))
        for s, r in self.rects():
            rgb = s[2]
            if rgb is None:
                back = QColor(160, 160, 160)
                p.fillRect(r, back)
                p.fillRect(r, QBrush(QColor(90, 90, 90), Qt.BDiagPattern))
            else:
                back = QColor(*rgb)
                p.fillRect(r, back)
            p.setPen(QPen(edge, 1))
            p.drawRect(r)
            text = self.label_of(s, r.width())
            if text:
                light = back.lightness() > 140
                p.setPen(QColor(0, 0, 0) if light else QColor(255, 255, 255))
                p.drawText(r, Qt.AlignCenter, text)
        p.setPen(QPen(edge, 1))
        p.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        p.end()

    def event(self, e):
        if e.type() == e.Type.ToolTip:
            s = self.stretch_at(e.pos().x())
            text = (s[3] + "\n\n" + self.about) if s is not None else self.about
            if text:
                QToolTip.showText(e.globalPos(), text, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)
