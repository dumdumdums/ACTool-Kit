"""The two thin lines of the Plan tab, drawn in the theme's own faint line colour.

Qt drew both bright white in Night:
the bare `QTabBar` under the sub tabs draws its base in Fusion's Light palette role (white in both
themes), and a plain `QFrame` line is drawn in the palette's text colour. Both lines stay (the divider
is on the mock-up); they are painted here in `theme.frame_colours()["border"]`, the colour of the frame's
own borders, grid lines and splitter handles, read at each paint so a change of theme needs nothing else.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QTabBar

from core import theme


def line_colour():
    return QColor(theme.frame_colours()["border"])


class SubTabBar(QTabBar):
    """The sub tab strip: its tabs as Fusion draws them, and its base line (under the whole width) in the faint colour."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setExpanding(False)
        self.setDrawBase(False)          # Fusion's own base is the white line

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setPen(line_colour())
        y = self.height() - 1
        p.drawLine(0, y, self.width() - 1, y)
        p.end()


class Divider(QFrame):
    """A thin upright line between a button row's buttons and the CSV pair."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setFixedSize(3, 22)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(line_colour())
        x = self.width() // 2
        p.drawLine(x, 0, x, self.height() - 1)
        p.end()
