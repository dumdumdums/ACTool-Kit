"""A status label that never shows half a line.

A wrapped QLabel in a fixed height showed as many lines as its width made: on Windows,
where words are 1.5 to 1.6 times as wide, a status line of the Encounters panel came to
three lines in the room of two and the third was cut through the middle.
This label has a number of lines, a height that holds exactly that many by the font's own
measure (`QFontMetrics.lineSpacing`), and draws the text wrapped into them; text that needs
more ends its last line with "…". The whole text is the label's `text()` and its tooltip.

Wrapping is by words; a word longer than a line (a Windows path) is broken at the edge.
`fit` is a plain function so a test can ask it without a window.
"""
import html

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel, QSizePolicy

from core.roomy import LOOSE


def fit(text, width, metrics, lines):
    """The lines of `text` in `width` pixels, at most `lines` of them; when more are needed the
    last ends with "…". Every line is whole: none is wider than `width`."""
    width = max(width, 1)
    out, cur = [], ""
    for word in text.split():
        trial = word if not cur else cur + " " + word
        if metrics.horizontalAdvance(trial) <= width:
            cur = trial
            continue
        if cur:
            out.append(cur)
            cur = ""
        while metrics.horizontalAdvance(word) > width:      # a word wider than the line: broken at its edge
            n = len(word)
            while n > 1 and metrics.horizontalAdvance(word[:n]) > width:
                n -= 1
            out.append(word[:n])
            word = word[n:]
        cur = word
    if cur:
        out.append(cur)
    if len(out) <= lines:
        return out
    last = " ".join(out[lines - 1:])
    return out[:lines - 1] + [metrics.elidedText(last, Qt.ElideRight, width)]


def wrapped_tip(text):
    """A tooltip that wraps: Qt draws a plain-text tooltip on one line, so a long sentence is
    wider than the screen and cut there, and "whole on hover" is not whole. As rich text it
    wraps at the tooltip's own width. `unwrapped_tip` gives the text back."""
    return "<qt>" + html.escape(str(text), quote=False).replace("\n", "<br>") + "</qt>"


def unwrapped_tip(tip):
    """The text `wrapped_tip` was given."""
    t = str(tip)
    if t.startswith("<qt>") and t.endswith("</qt>"):
        t = html.unescape(t[4:-5].replace("<br>", "\n"))
    return t


class LinesLabel(QLabel):
    """A label of `lines` lines at most, cut with "…" and whole in its tooltip. Takes the width
    it is given (a least width of its own: no word widens a panel)."""

    def __init__(self, text="", lines=2, parent=None):
        super().__init__("", parent)
        self.lines = lines
        self._whole = ""
        self.setMinimumWidth(LOOSE)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setText(text)

    def height_of_lines(self):
        return self.lines * self.fontMetrics().lineSpacing() + 4

    def setText(self, text):
        self._whole = text
        super().setText(text)
        self.setToolTip(text)
        self.setFixedHeight(self.height_of_lines())
        self.update()

    def text(self):
        return self._whole

    def shown(self):
        """The lines as drawn now."""
        return fit(self._whole, self.width() - 2 * (self.margin() + 1), self.fontMetrics(), self.lines)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        step = self.fontMetrics().lineSpacing()
        top = 2 + self.fontMetrics().ascent()
        for i, line in enumerate(self.shown()):
            p.drawText(self.margin() + 1, top + i * step, line)
        p.end()
