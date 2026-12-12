"""The textures: what the picked part wears now, and every texture to try instead.

`head` is the picked part: a picture of its model, its name, and the textures it
shows - its own textured surfaces only, each a picture of what it shows now,
marked when swapped. Clicking one picks that surface; "Put this texture back"
undoes the swap on it alone. The panel puts it beside
the parts. The pane itself, a tab, is every SurfaceTexture as a picture (the
whole library; "Same size only" narrows it, and the panel remembers that),
scrolling like the icon browser; choosing one - by clicking, or with the arrow
keys - puts it on the picked surface straight away.

The search: hex digits of a texture's id, a name of a weenie using it, or the id
of a Setup or wearable using it; "Used by" keeps the textures this base uses,
any Setup or wearable uses, or nothing in the dat does; "Colour..." puts the
textures whose colours come nearest a colour picked first (core.dat.texfacts).
Who uses what and each texture's colours are read once per dat, the colours
taking about half a minute the first time; the panel says how far it has got.

It only shows and reports. The panel owns both list models, the thumbnails and
the search, and decides what a choice does.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QListView, QPushButton, QVBoxLayout, QWidget)

from core import rightclick

CELL = QSize(120, 132)
ANY, THIS_BASE, A_SETUP, A_WEARABLE, NOTHING = range(5)
USED_BY = ["Used by anything", "Used on this base", "Used by a Setup", "Used by a wearable",
           "Used by nothing in the dat"]


def grid_view(model, icon_size):
    grid = QListView()
    grid.setViewMode(QListView.IconMode)
    grid.setResizeMode(QListView.Adjust)
    grid.setMovement(QListView.Static)
    grid.setUniformItemSizes(True)
    grid.setIconSize(QSize(icon_size, icon_size))
    grid.setGridSize(CELL)
    grid.setWordWrap(True)
    grid.setModel(model)
    return grid


class TexturePane(QWidget):
    chosen = Signal(int)              # a 0x05 id to put on the picked surface
    picked = Signal(object)           # (part, surface id, 0x05 it replaces)
    put_back = Signal()
    search_changed = Signal()         # the used-by filter or the colour sought changed

    def __init__(self, this_part, model, icon_size, parent=None):
        super().__init__(parent)
        self.model = model
        self.part_pic = QLabel()
        self.part_pic.setFixedSize(icon_size, icon_size)
        self.part_pic.setAlignment(Qt.AlignCenter)
        self.part_name = QLabel("No part picked")
        self.part_name.setWordWrap(True)
        self.this_part = grid_view(this_part, icon_size)
        self.this_part.setMinimumHeight(CELL.height() + 8)
        self.this_part.selectionModel().currentChanged.connect(self._picked)
        self.what = QLabel("Pick a part with a texture")
        self.what.setWordWrap(True)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search textures: hex, a name, or a Setup's or wearable's id")
        self.used = QComboBox()
        self.used.addItems(USED_BY)
        self.used.setToolTip("Who uses the texture, read from the dat")
        self.used.currentIndexChanged.connect(self.search_changed)
        self.wanted = None            # (r, g, b) sought, or None
        self.colour = QPushButton("Colour...")
        self.colour.setToolTip("Put first the textures whose colours come nearest one picked")
        self.colour.clicked.connect(self._pick_colour)
        self.no_colour = QPushButton("Any colour")
        self.no_colour.setEnabled(False)
        self.no_colour.clicked.connect(lambda _c=False: self.set_colour(None))
        self.note = QLabel("")
        self.same_size = QCheckBox("Same size only")
        self.same_size.setToolTip("Only textures the size of the one on the picked surface; "
                                  "off, every texture in the dat (any size draws, stretched to the part)")
        self.back = QPushButton("Put the texture back")
        self.back.clicked.connect(self.put_back)
        self.grid = grid_view(model, icon_size)
        self.grid.selectionModel().currentChanged.connect(self._current)
        # a right click on the picture grid: Put the texture back, and picks no picture (a left
        # click on one puts it on the surface; core/rightclick.py)
        rightclick.attach(self.grid, lambda _hit: [self.back], pick=False)
        self.quiet = False            # set while the panel refills the surfaces
        row = QHBoxLayout()
        for w in (self.find, self.same_size, self.back):
            row.addWidget(w)
        row2 = QHBoxLayout()
        for w in (self.used, self.colour, self.no_colour):
            row2.addWidget(w)
        row2.addWidget(self.note, 1)
        # the picked part and its textures: a widget of its own, which the
        # panel puts beside the parts rather than in this tab
        self.head = QWidget()
        hv = QVBoxLayout(self.head)
        hv.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(self.part_pic)
        top.addWidget(self.part_name, 1)
        hv.addLayout(top)
        hv.addWidget(self.this_part, 1)
        self.head_back = QPushButton("Put this texture back")
        self.head_back.setToolTip("The picked surface's own texture; every other swap stays")
        self.head_back.clicked.connect(self.put_back)
        # not in `head`: the panel puts it in the row of buttons under the parts, out of what scrolls
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.what)
        v.addLayout(row)
        v.addLayout(row2)
        v.addWidget(self.grid, 2)

    def _pick_colour(self):
        got = QColorDialog.getColor(QColor(*self.wanted) if self.wanted else QColor(128, 128, 128),
                                    self, "Textures nearest a colour")
        if got.isValid():
            self.set_colour((got.red(), got.green(), got.blue()))

    def set_colour(self, rgb):
        """The colour sought, or None for any."""
        self.wanted = rgb
        pm = QPixmap(14, 14)
        pm.fill(QColor(*rgb) if rgb else QColor(0, 0, 0, 0))
        self.colour.setIcon(QIcon(pm) if rgb else QIcon())
        self.colour.setText(f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}" if rgb else "Colour...")
        self.no_colour.setEnabled(rgb is not None)
        self.search_changed.emit()

    def show_current(self, tid, scroll=True):
        """Mark the texture the part shows now. With `scroll` Qt scrolls to it;
        without, the grid stays where it was (the panel's list is unchanged, and
        the texture just used stays in view). Choosing the one already shown
        changes nothing, so the panel ignores it."""
        row = self.model.row_of(tid)
        bars = (self.grid.verticalScrollBar(), self.grid.horizontalScrollBar())
        at = [b.value() for b in bars]
        if row >= 0:
            self.grid.setCurrentIndex(self.model.index(row, 0))
        else:
            self.grid.clearSelection()
        if not scroll:
            for b, v in zip(bars, at):
                b.setValue(v)

    def show_picked(self, row):
        """Mark the surface picked now among the part's own. Picking the one
        already picked changes nothing."""
        if row >= 0:                 # -1 only when the part has none to mark
            self.this_part.setCurrentIndex(self.this_part.model().index(row, 0))

    def show_part(self, picture, name):
        """The picked part's picture (a QPixmap, or None) and name."""
        self.part_pic.setPixmap(picture if picture is not None else QPixmap())
        self.part_name.setText(name)

    def _picked(self, index, _old=None):
        if self.quiet or not index.isValid():
            return
        self.picked.emit(index.data(Qt.UserRole))

    def _current(self, index, _old=None):
        if not index.isValid():
            return
        self.chosen.emit(index.data(Qt.UserRole))
