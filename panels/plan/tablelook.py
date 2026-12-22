"""How the Plan's tables and the "Start from…" window look, as the mock-up draws them.

Every colour is a role of the theme, read at each paint so a change of theme needs nothing else, and nothing
here touches the theme's own app-wide rules (`core/theme.py`):

- `Header`: bold words on a band, no upright dividers between columns, a faint line under it. The band is
  `frame_colours()["card"]` (the mock-up's #1d1633 in Night is nearest the card, #171026), the line the
  border colour, the words the palette's text.
- `row_line`: a faint 1 px line under a row's cell (the border colour, the mock-up's #2a1f40); a delegate
  draws it, so it holds in a tree and a table alike.
- `heading_band`: the full-width band behind a group heading (the mock-up's #1a1330, the card colour).
- `RowDelegate`: the plain delegate with that line, and rows `ROOMY` times the font's height (the mock-up's 34 px
  at 13 px words, so it scales with the words and not with a fixed height) where asked.
- `Dim`: a label in `theme.secondary_colour` of its palette, drawn again when a theme is applied.
- `card`: a bordered box for one line of words (the mock-up's #140e20, the palette's AlternateBase, in the
  border colour), painted by a frame so it follows the theme.
"""
from PySide6.QtCore import QEvent, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import QFrame, QHeaderView, QLabel, QStyledItemDelegate

from core import theme

ROOMY = 2.0                  # a roomy row: this many times the font's height (34 px at the mock-up's 13 px words)
PAD = 3                      # the header's words from a section's edge


def band():
    """The colour of a header and a group heading: the frame's card."""
    return QColor(theme.frame_colours()["card"])


def line():
    """The faint line under a header and a row: the frame's border colour."""
    return QColor(theme.frame_colours()["border"])


def row_line(painter, rect):
    """A 1 px line along the bottom of `rect`."""
    painter.save()
    painter.setPen(line())
    painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())
    painter.restore()


def heading_band(painter, view, rect):
    """The band behind a group heading, across the view's whole width."""
    painter.fillRect(QRect(0, rect.top(), view.viewport().width(), rect.height()), band())


class Header(QHeaderView):
    """Bold words on the band, with no divider between sections and a faint line under them."""

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        f = QFont(self.font())
        f.setBold(True)
        self.setFont(f)
        self.setHighlightSections(False)

    def sectionSizeFromContents(self, logical):
        """As wide as the bold words and the room either side (the style does not know what `paintSection` draws)."""
        size = super().sectionSizeFromContents(logical)
        text = str(self.model().headerData(logical, self.orientation(), Qt.DisplayRole) or "")
        size.setWidth(max(size.width(), QFontMetrics(self.font()).horizontalAdvance(text) + 2 * PAD + 4))
        return size

    def paintSection(self, painter, rect, logical):
        if not rect.isValid():
            return
        painter.save()
        painter.fillRect(rect, band())
        painter.setFont(self.font())
        painter.setPen(self.palette().color(QPalette.Text))
        text = str(self.model().headerData(logical, self.orientation(), Qt.DisplayRole) or "")
        room = rect.adjusted(PAD, 0, -PAD, 0)
        painter.drawText(room, Qt.AlignVCenter | Qt.AlignLeft | Qt.TextSingleLine,
                         QFontMetrics(self.font()).elidedText(text, Qt.ElideRight, max(room.width(), 0)))
        painter.restore()
        row_line(painter, rect)


class RowDelegate(QStyledItemDelegate):
    """The plain cell, with the faint line under it; `roomy`: rows `ROOMY` times the font's height."""

    def __init__(self, parent=None, roomy=False):
        super().__init__(parent)
        self.roomy = roomy

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        row_line(painter, option.rect)

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        if self.roomy:
            size.setHeight(max(size.height(), int(QFontMetrics(option.font).height() * ROOMY)))
        return size


class Dim(QLabel):
    """A label of explanation in the palette's secondary colour, chosen again when a theme is applied."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._busy = False
        self._restyle()

    def _restyle(self):
        self._busy = True
        self.setPalette(QPalette())
        theme.secondary(self)
        self._busy = False

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange and not self._busy:
            self._restyle()


class Card(QFrame):
    """A box for a line of words: the palette's AlternateBase, a 1 px border in the frame's border colour."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setAutoFillBackground(False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(self.palette().color(QPalette.AlternateBase))
        p.setPen(line())
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 6, 6)     # on the pixels: a crisp 1 px line
        p.end()
        super().paintEvent(event)
