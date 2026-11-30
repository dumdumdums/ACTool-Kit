"""Paste a location in, get position rows out.

Typing eight numbers off a screenshot is how a spawn point ends up inside a wall.
A location is always copied, never typed, so this takes whatever was copied - from
the client, a console, or a `.sql` comment - and shows what it understood before
anything is written.

What it understood is shown rather than described: the numbers go back on screen
in the same shape they arrived, so a misread is visible before it reaches the file.
"""
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                               QPushButton, QVBoxLayout)

from core import theme
from core.theme import DIM
from core.weenie import locparse


class LocPaste(QDialog):
    """A box to paste into, a reading of it, and a button to accept."""

    def __init__(self, parent, on_add=None, selected=False):
        super().__init__(parent)
        self.setWindowTitle("Paste a location")
        self.resize(640, 380)
        self._on_add = on_add
        self.added = 0

        self.box = theme.mono(QPlainTextEdit())
        self.box.setPlaceholderText(
            "0xE6D3000E [37.881401 134.464005 218.000000] "
            "-0.866025 0.000000 0.000000 -0.500000")
        self.box.textChanged.connect(self._reread)

        self.reading = QLabel("")
        self.reading.setWordWrap(True)
        self.reading.setStyleSheet(f"color: {DIM};")

        self.selected = selected
        self.use = QPushButton("Add position")
        self.use.clicked.connect(lambda _c=False: self.accept_rows())
        close = QPushButton("Close")
        close.clicked.connect(self.reject)

        bar = QHBoxLayout()
        bar.addStretch(1)
        bar.addWidget(self.use)
        bar.addWidget(close)

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "Anything with a cell id and seven numbers: a /loc, an @teleloc, or "
            "the comment out of a .sql. Several at once is fine."))
        lay.addWidget(self.box, 1)
        lay.addWidget(self.reading)
        lay.addLayout(bar)

        # Whatever is already on the clipboard, since that is almost always the
        # thing being pasted. It is shown, not applied.
        clip = QGuiApplication.clipboard()
        text = clip.text() if clip is not None else ""
        if locparse.parse(text):
            self.box.setPlainText(text)
        self._reread()
        self.box.setFocus()

    def rows(self):
        return locparse.parse(self.box.toPlainText())

    def _reread(self):
        got = self.rows()
        if not got:
            text = self.box.toPlainText().strip()
            self.reading.setText(
                "" if not text else
                "Nothing here reads as a location - a cell id like 0xE6D3000E "
                "followed by seven numbers is what it looks for.")
        elif len(got) == 1:
            self.reading.setText("Read as   " + locparse.describe(got[0]))
        else:
            self.reading.setText(
                f"Read as {len(got)} positions:\n    "
                + "\n    ".join(locparse.describe(r) for r in got[:6])
                + ("\n    ..." if len(got) > 6 else ""))
        self.use.setEnabled(bool(got))
        # The button says what it is about to do, because "Add position" over a
        # paste of four is a small lie and the difference matters: one replaces
        # the selected row, several never do.
        if self.selected and len(got) == 1:
            self.use.setText("Use for the selected row")
        elif len(got) > 1:
            self.use.setText(f"Add {len(got)} positions")
        else:
            self.use.setText("Add position")
        return got

    def accept_rows(self):
        got = self.rows()
        if not got:
            return 0
        self.added = self._on_add(got) if self._on_add else 0
        self.accept()
        return self.added


def paster_for(grid):
    """The dialog wired to one grid, without showing it.

    Split from `paste_into` so the wiring - which row is replaced, what gets
    appended, what marks the file unsaved - is exercised by the tests rather than
    reimplemented by them, which only ever tests the reimplementation.
    """
    panel = grid.panel
    if panel.weenie is None:
        return None
    rows = grid.rows()
    picked = sorted({i.row() for i in grid.table.selectedItems()})
    target = picked[0] if picked and picked[0] < len(rows) else None

    def put(found):
        table = panel.weenie.tables.setdefault(grid.spec.table, [])
        first = 0
        # One location with a row selected replaces that row: the usual job is
        # moving something that is already there. Anything else is added, so a
        # paste of several never quietly overwrites what was in the table.
        if target is not None and len(found) == 1:
            table[target].update(found[0])
            first = 1
        for row in found[first:]:
            table.append(dict(grid.spec.new_row, object_Id=panel.weenie.class_id,
                              **row))
        panel._touch()
        grid.refresh()
        return len(found)

    return LocPaste(grid, on_add=put, selected=target is not None)


def paste_into(grid):
    """The Positions tab's button: fill the selected row, or add rows."""
    dlg = paster_for(grid)
    if dlg is not None:
        dlg.exec()
    return dlg
