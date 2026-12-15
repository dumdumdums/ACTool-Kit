"""The window a book page's text is edited in.

A page holds a few hundred words with line breaks; a table cell shows one line of
it. So the Pages table's Text column is not typed into in place: double click, F2 or
typing opens this window with the page's whole text, and OK writes it back as one
edit of the cell (one Undo step); Cancel writes nothing.

Opened with `open()`, not `exec()`, so nothing blocks: the caller keeps the window in
`dialog` and a suite drives `accept()` and `reject()` itself.
"""
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QPlainTextEdit,
                               QVBoxLayout)

from core import theme
from core.theme import DIM


def one_line(text):
    """What a cell shows of a page: its line breaks as spaces (Qt shows only the first line
    of a cell and "..." after it, and "..." alone when that line is empty)."""
    # Qt has already turned a line break into U+2028 by the time a delegate sees the text
    return " ".join(str(text).replace("\r", "").replace("\u2028", "\n").split("\n"))


class PageText(QDialog):
    """A multi-line box holding a page's whole text, with OK and Cancel."""

    def __init__(self, parent, page, text, limit=None, on_ok=None):
        super().__init__(parent)
        self.setWindowTitle(f"Page {page} text")
        self.resize(640, 420)
        self._on_ok = on_ok
        self._limit = limit
        self.box = theme.mono(QPlainTextEdit())
        self.box.setPlainText("" if text is None else str(text).replace("\r\n", "\n"))
        self.box.textChanged.connect(self._count)
        self.counted = QLabel("")
        self.counted.setStyleSheet(f"color: {DIM};")
        keys = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        keys.accepted.connect(self.accept)
        keys.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(self.box, 1)
        lay.addWidget(self.counted)
        lay.addWidget(keys)
        self._count()

    def text(self):
        return self.box.toPlainText()

    def _count(self):
        n = len(self.text())
        note = f"{n} characters"
        if isinstance(self._limit, int) and not isinstance(self._limit, bool):
            note += f"; the Book's Max characters per page is {self._limit}"
        self.counted.setText(note)

    def accept(self):
        if self._on_ok is not None:
            self._on_ok(self.text())
        super().accept()
