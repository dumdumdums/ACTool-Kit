"""A grid of pictures to pick one from: the NPC Builder's head and hair styles, eyes,
noses and mouths, laid out as the Gear Knight Creator lays its grids.

A QListWidget in icon mode - a model and a view, not a widget per cell: a real dat has up
to 51 hair styles and 42 mouths a sex. Every cell is one fixed size (`cell`), whatever
it holds, so nothing is measured from its content (CLAUDE.md, Traps). A cell is made
at once with its number in it; its picture arrives later from the worker and replaces
the number (`set_picture`), and nothing is decoded here. The cell picked is marked by
a thick border in the selection colour. The grid asks for `rows` rows to start with
(`sizeHint`), or fewer when its cells fill fewer at its width (a Gear Knight's seven
body styles fill one row, and the frame round them is no taller), and can be made taller
or shorter, down to one row, by whatever holds it (the Face step's bars that drag); it scrolls down for the rest and never sideways - it
wraps to the width it is given.

`RaceButton` is the race strip's square button: the race's name on top, a picture under
it (put in with `set_picture`, from the worker like the grids', never drawn here).
"""
from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QLayout, QListView, QListWidget, QListWidgetItem, QPushButton,
                               QStyle, QStyleOptionButton, QStylePainter)

VALUE = Qt.UserRole + 1           # what a cell stands for (a strip's or a style's number)
GAP = 10                          # room round a picture in its cell


class PictureGrid(QListWidget):
    picked = Signal(int)          # the value of the cell clicked

    def __init__(self, cell=48, rows=2, parent=None):
        super().__init__(parent)
        self.cell = cell
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setWrapping(True)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setIconSize(QSize(cell, cell))
        self.setGridSize(QSize(cell + GAP, cell + GAP))
        self.setSpacing(0)
        self.setStyleSheet("QListWidget::item:selected { border: 3px solid palette(highlight); }")
        self.rows = rows
        self.setMinimumHeight(self.height_for(1))
        self.setMinimumWidth(cell + GAP + 2 * self.frameWidth() + self.verticalScrollBar().sizeHint().width())
        self.itemClicked.connect(self._clicked)

    def set_cell(self, cell):
        """Make every cell another size (a grid whose cells follow its width)."""
        if cell == self.cell:
            return
        self.cell = cell
        self.setIconSize(QSize(cell, cell))
        self.setGridSize(QSize(cell + GAP, cell + GAP))
        for i in range(self.count()):     # a cell is drawn at its own size, whatever the grid's
            self.item(i).setSizeHint(QSize(cell + GAP, cell + GAP))

    def height_for(self, rows):
        """The height that shows this many rows of cells."""
        return rows * (self.cell + GAP) + 2 * self.frameWidth() + 6

    def rows_needed(self, width=None):
        """The rows its cells fill at this width (the grid's own, once it has one): as many as
        `rows` at most, one at least, so a grid of a few cells asks for no empty rows."""
        width = self.viewport().width() if width is None else width
        if width <= 0 or not self.count():
            return self.rows
        per_row = max(1, width // (self.cell + GAP))
        return max(1, min(self.rows, -(-self.count() // per_row)))

    def sizeHint(self):
        return QSize(super().sizeHint().width(), self.height_for(self.rows_needed()))

    def resizeEvent(self, event):
        before = self._asked if hasattr(self, "_asked") else None
        super().resizeEvent(event)
        self._asked = self.rows_needed()
        if self._asked != before:          # another number of rows fills the width: the frame follows
            self.updateGeometry()

    def set_cells(self, values, word):
        """Make one cell for each value, its number in it until its picture comes."""
        self.blockSignals(True)
        try:
            self.clear()
            for k, value in enumerate(values):
                it = QListWidgetItem(str(k + 1))
                it.setData(VALUE, value)
                it.setTextAlignment(Qt.AlignCenter)
                it.setSizeHint(QSize(self.cell + GAP, self.cell + GAP))
                it.setToolTip(f"{word} {k + 1} of {len(values)}")
                self.addItem(it)
        finally:
            self.blockSignals(False)
        self._asked = self.rows_needed()
        self.updateGeometry()

    def values(self):
        return [self.item(i).data(VALUE) for i in range(self.count())]

    def set_picture(self, value, pixmap):
        """Show a cell's picture (a QPixmap, at most `cell` square), its number gone."""
        for i in range(self.count()):
            it = self.item(i)
            if it.data(VALUE) == value:
                it.setIcon(QIcon(pixmap))
                it.setText("")
                return True
        return False

    def has_picture(self, value):
        for i in range(self.count()):
            it = self.item(i)
            if it.data(VALUE) == value:
                return not it.icon().isNull()
        return False

    def picture(self, value):
        """The cell's picture as a QImage (for tests), or None."""
        for i in range(self.count()):
            it = self.item(i)
            if it.data(VALUE) == value and not it.icon().isNull():
                return it.icon().pixmap(QSize(self.cell, self.cell)).toImage()
        return None

    def mark(self, value):
        """Mark the cell picked, without telling anyone."""
        self.blockSignals(True)
        try:
            for i in range(self.count()):
                if self.item(i).data(VALUE) == value:
                    self.setCurrentRow(i)
                    self.scrollToItem(self.item(i))
                    return
            self.clearSelection()
        finally:
            self.blockSignals(False)

    def marked(self):
        it = self.currentItem()
        return it.data(VALUE) if it is not None and it.isSelected() else None

    def _clicked(self, item):
        self.picked.emit(item.data(VALUE))


def pixmap_of(width, height, rgba, cell):
    """A picture the worker decoded, (width, height, RGBA bytes), as a QPixmap that fits
    a cell, its shape kept. Only wraps and scales bytes already decoded."""
    from PySide6.QtGui import QImage
    img = QImage(rgba, width, height, 4 * width, QImage.Format_RGBA8888).copy()
    return QPixmap.fromImage(img.scaled(cell, cell, Qt.KeepAspectRatio, Qt.SmoothTransformation))


class RaceButton(QPushButton):
    """A square button: the name on top and a picture under it. Checkable like any
    button (the race strip's group takes it), and `side` the same for every button of
    the strip, set from the longest name so that no name is cut. The picture is a
    QPixmap the panel gives once the worker has built it; with none, the name alone."""
    PAD = 5

    def __init__(self, name, parent=None):
        super().__init__(name, parent)
        self.setCheckable(True)
        self.pixmap = None
        self.side = 0
        self.set_side(self.least_side([name], 0))

    def least_side(self, names, picture):
        """The side that fits the longest of `names` and a picture `picture` pixels across."""
        fm = self.fontMetrics()
        words = max((fm.horizontalAdvance(n) for n in names), default=0)
        return max(words, picture) + 2 * self.PAD + 6

    def set_side(self, side):
        if side != self.side:
            self.side = side
            self.setFixedSize(side, side)

    def set_picture(self, pixmap):
        self.pixmap = pixmap
        self.update()

    def paintEvent(self, _event):
        p = QStylePainter(self)
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.text = ""
        p.drawControl(QStyle.CE_PushButton, opt)        # the button's own face, no words
        fm = self.fontMetrics()
        top = self.PAD
        text = fm.elidedText(self.text(), Qt.ElideRight, self.width() - 2 * self.PAD)
        p.setPen(self.palette().buttonText().color())
        p.drawText(QRect(self.PAD, top, self.width() - 2 * self.PAD, fm.height()), Qt.AlignCenter, text)
        if self.pixmap is not None and not self.pixmap.isNull():
            room = QRect(self.PAD, top + fm.height() + 3, self.width() - 2 * self.PAD,
                         self.height() - top - fm.height() - 3 - self.PAD)
            pm = self.pixmap
            w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
            p.drawPixmap(room.x() + int((room.width() - w) / 2), room.y() + int((room.height() - h) / 2), pm)


class SideBySide(QLayout):
    """Two widgets side by side, each half the width, when the width holds both at their
    least widths; one over the other, each the whole width, when it does not - so the
    page holding them is never made wider than its widest one (CLAUDE.md, Traps: a row
    of controls laid in a plain row inside a tab that scrolls)."""

    def __init__(self, parent=None, gap=8):
        super().__init__(parent)
        self._items, self._gap = [], gap
        self._stacked = False      # whether the last layout had them one over the other
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def _side(self, width):
        return sum(it.minimumSize().width() for it in self._items) + self._gap * (len(self._items) - 1) <= width

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        stacked = not self._side(rect.width())
        if stacked != self._stacked:
            self._stacked = stacked
            self.invalidate()          # its least height is now the sum of theirs, or the tallest
        self._place(rect, True)

    def sizeHint(self):
        w = sum(it.sizeHint().width() for it in self._items) + self._gap * max(0, len(self._items) - 1)
        return QSize(w, max((it.sizeHint().height() for it in self._items), default=0))

    def minimumSize(self):
        size = QSize(0, 0)
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        if self._stacked:
            size.setHeight(sum(it.minimumSize().height() for it in self._items)
                           + self._gap * max(0, len(self._items) - 1))
        return size

    def _height(self, item, width):
        return item.heightForWidth(width) if item.hasHeightForWidth() else item.sizeHint().height()

    def _place(self, rect, move):
        """Lay the widgets out in `rect`, moving them if asked; the height they ask for.
        Given a taller rect than they ask for, or a shorter one than they ask for but not
        shorter than their least, they take the rect's height (the Face step's bars drag
        it): side by side each the whole height, one over the other shared out."""
        if not self._items:
            return 0
        if self._side(rect.width()):
            n = len(self._items)
            each = (rect.width() - self._gap * (n - 1)) // n
            h = max(self._height(it, each) for it in self._items)
            if move:
                h = max(rect.height(), max(it.minimumSize().height() for it in self._items))
            for k, it in enumerate(self._items):
                if move:
                    it.setGeometry(QRect(rect.x() + k * (each + self._gap), rect.y(), each, h))
            return h
        asked = [self._height(it, rect.width()) for it in self._items]
        least = [min(a, it.minimumSize().height()) for a, it in zip(asked, self._items)]
        heights = list(asked)
        if move:
            room = rect.height() - self._gap * (len(self._items) - 1)
            if room >= sum(asked):
                heights = [a + (room - sum(asked)) // len(asked) for a in asked]
            else:
                over = sum(a - m for a, m in zip(asked, least)) or 1
                give = max(0, room - sum(least))
                heights = [m + give * (a - m) // over for a, m in zip(asked, least)]
        y = rect.y()
        for it, h in zip(self._items, heights):
            if move:
                it.setGeometry(QRect(rect.x(), y, rect.width(), h))
            y += h + self._gap
        return y - self._gap - rect.y()
