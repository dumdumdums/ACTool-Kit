"""A Setup's parts, laid out so a part reads as the body part it is, each with a
picture of the model it holds.

A Setup shaped like a body (core.dat.slots.body_slots: the player skeleton by
ACE's own names, other bipeds by where their parts stand) shows its 17 body
parts as a body seen from the front - head at the top, the body's left on the
picture's right - centred in the space it has. Each is a 48-pixel picture of
its model and nothing more: the button is the picture, the slot and model are
its tooltip. A body's other parts (the human's attachments, a tail) go on the
same diagram, each about where it stands on the model (slots.place_extras).
Every part of any other Setup is in a list, which is hidden when it has
nothing. Picking any of them says which part index was picked.

**Unused slots** - parts holding an empty model (core.dat.meshes.is_empty) - are
left out until "Show unused slots" is ticked, so a body shows what it wears and
the human's seventeen invisible attachments do not bury it.

**Pictures** are the model's own thumbnail, made by the worker like any other
(the panel's `icon_of`); a part shows a blank until it arrives, and `refresh`
puts it in. Nothing is drawn here.

**Fitted** (`fit=True`, the Appearance editor's tab): the body sits in a room of its own and its tiles are sized so every
row and column it shows is in view, growing and shrinking with the room in both directions, "Show
unused slots" counted in (`fit`, on every resize and fill). Never under LEAST_TILE (24 pixels): with
less room it scrolls; never over MOST_TILE. A picture is drawn at most as large as its thumbnail. The
whole panel's diagrams are not fitted: 48-pixel pictures, as before.

**In core**, though only the Appearance editor's parts pane uses it now (it began in
panels/models): the NPC Builder's Plating step used it for a while, and picks its parts
from a list as the Gear Knight Creator does. `icon_of` is given whatever
the panel's "gfx" stands for.
"""
from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QListWidget,
                               QListWidgetItem, QScrollArea, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from core.dat import slots

PICTURE = 48
LEAST_TILE = 24                       # fitted, a tile is never smaller: the body scrolls instead
MOST_TILE = 128                       # nor larger
SWAPPED = "QToolButton { border: 2px solid #d08020; }"   # a part swapped on the base


def picture_button(name):
    b = QToolButton()
    b.setCheckable(True)
    b.setAutoRaise(True)
    b.setToolButtonStyle(Qt.ToolButtonIconOnly)
    b.setIconSize(QSize(PICTURE, PICTURE))
    b.setFixedSize(PICTURE + 6, PICTURE + 6)
    b.setAccessibleName(name)
    return b


class PartMap(QWidget):
    picked = Signal(int)

    def __init__(self, icon_of=None, parent=None, fit=False):
        super().__init__(parent)
        self.area = None              # fitted: the scroll area the body sits in
        self.tile = PICTURE + 6       # a tile's size now, its picture 6 pixels less
        self.icon_of = icon_of or (lambda _gfx: QIcon())
        self.texts = {}               # part index -> its full description
        self.entries = []             # (index, holds, swapped, gfx, empty)
        self.placing = None           # {index: empty?} as the Setup has it, to place by
        self.body = None              # {part index: slot}, or None
        self.slot_part = {}           # slot -> part index, the inverse
        self.pictures = {}            # part index -> a picture drawn for it (a part worn)
        self.unused = QCheckBox("Show unused slots")
        self.unused.setToolTip("Slots holding an empty model, which shows nothing")
        self.unused.toggled.connect(self._fill)
        self.where = []               # (x, z) of each part, for the extras
        self.grid = QWidget()
        self.layout_ = g = QGridLayout(self.grid)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(1)
        self.buttons = {}
        self.extras = {}              # part index -> its button, beyond the slots
        for slot, (row, col) in slots.DIAGRAM.items():
            b = picture_button(slots.NAMES[slot])
            b.clicked.connect(lambda _c=False, sl=slot: self._click_slot(sl))
            g.addWidget(b, row + slots.AROUND, col + slots.AROUND, Qt.AlignCenter)
            self.buttons[slot] = b
        self.others = QListWidget()
        self.others.setUniformItemSizes(True)
        self.others.setIconSize(QSize(PICTURE, PICTURE))
        self.others.currentItemChanged.connect(self._row)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.unused)
        if fit:                           # the whole body in view at any size: its tiles fitted to the room
            self.area = QScrollArea()
            self.area.setFrameShape(QFrame.NoFrame)
            self.area.setWidgetResizable(True)
            self.area.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            holder = QWidget()
            hl = QVBoxLayout(holder)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.addWidget(self.grid, 1, Qt.AlignCenter)
            self.area.setWidget(holder)
            self.area.installEventFilter(self)
            self.area.hide()
            v.addWidget(self.area, 1)
        else:
            v.addWidget(self.grid, 1, Qt.AlignCenter)
        v.addWidget(self.others, 1)       # every part of a Setup that is no body
        v.addStretch(0)                   # with neither shown, the tick box stays at the top, not mid-pane
        self._quiet = False
        self.current = None
        self.grid.hide()
        self.others.hide()                # until there is something to list

    def set_parts(self, entries, body, where=(), placing=None):
        """entries: [(part index, what it holds, swapped?, model id, empty?)];
        body: {part index: slot} from body_slots, or None; where: each part's
        (x, z), to put a body's other parts near where they stand; placing:
        {part index: empty?} as the Setup itself has it, to place them by -
        so a part filled by a swap keeps its cell instead of moving to a
        nearer one and pushing the others along (default: as `entries` say)."""
        self.entries = list(entries)
        self.placing = dict(placing) if placing is not None else None
        self.body = dict(body) if body else None
        self.where = list(where)
        self.slot_part = {slot: index for index, slot in (self.body or {}).items()}
        self._fill()

    def _fill(self, *_a):
        """Filling the list is not a pick: Qt makes a row current as rows come back."""
        self._quiet = True
        self.texts = {}
        self.others.clear()
        for b in self.extras.values():
            self.layout_.removeWidget(b)
            b.deleteLater()
        self.extras = {}
        self.grid.setVisible(self.body is not None)
        if self.area is not None:
            self.area.setVisible(self.body is not None)
        for b in self.buttons.values():
            b.setVisible(False)
        show_unused = self.unused.isChecked()
        cells = {}
        if self.body is not None:     # the ones that show get the nearer cells
            rest = [((self.placing or {}).get(index, e), index)
                    for index, _h, _s, _g, e in self.entries if index not in self.body]
            cells = slots.place_extras(self.body, self.where, [index for _e, index in sorted(rest)])
        for index, holds, swapped, gfx, empty in self.entries:
            text = (f"{slots.slot_name(index, self.body)}: {holds}"
                    + (" (swapped)" if swapped else ""))
            shown = show_unused or not empty
            if shown:
                self.texts[index] = text
            if self.body is not None and index in self.body:
                self._dress(self.buttons[self.body[index]], index, text, gfx, swapped, shown)
            elif index in cells:
                b = picture_button(slots.slot_name(index, self.body))
                if self.area is not None:
                    self._size(b)
                b.clicked.connect(lambda _c=False, i=index: self._click_part(i))
                row, col = cells[index]
                self.layout_.addWidget(b, row + slots.AROUND, col + slots.AROUND, Qt.AlignCenter)
                self._dress(b, index, text, gfx, swapped, shown)   # once it has a parent
                self.extras[index] = b
            elif shown:
                item = QListWidgetItem(self.icon_of(gfx), text)
                item.setData(Qt.UserRole, index)
                self.others.addItem(item)
        self.others.setVisible(self.others.count() > 0)
        self._quiet = False
        self.select(self.current)
        self.fit()

    # ---- fitted: the whole body in view ------------------------------------------------------
    def eventFilter(self, obj, event):
        if obj is self.area and event.type() in (QEvent.Resize, QEvent.Show):
            self.fit()
        return False

    def extent(self):
        """The rows and columns the body's shown tiles take: what must be in view."""
        g, rows, cols = self.layout_, set(), set()
        for i in range(g.count()):
            w = g.itemAt(i).widget()
            if w is not None and not w.isHidden():
                r, c, _rs, _cs = g.getItemPosition(i)
                rows.add(r)
                cols.add(c)
        return len(rows), len(cols)

    def fit(self):
        """Fitted (`fit`): each tile as large as lets every shown row and column of the body into
        the room it has, growing and shrinking with it, "Show unused slots" counted in; never
        under LEAST_TILE (the room then scrolls) nor over MOST_TILE. The size it took."""
        if self.area is None or self.body is None:
            return self.tile
        rows, cols = self.extent()
        if not rows:
            return self.tile
        sp = self.layout_.spacing()
        room_w, room_h = self.area.width(), self.area.height()
        tile = min((room_w - (cols - 1) * sp) // cols, (room_h - (rows - 1) * sp) // rows)
        tile = max(LEAST_TILE, min(MOST_TILE, tile))
        if tile != self.tile:
            self.tile = tile
            for b in list(self.buttons.values()) + list(self.extras.values()):
                self._size(b)
            self.layout_.activate()   # the grid's least size now, so the room's scroll bars follow at once
        return tile

    def _size(self, b):
        b.setFixedSize(self.tile, self.tile)
        b.setIconSize(QSize(self.tile - 6, self.tile - 6))

    def _dress(self, b, index, text, gfx, swapped, shown):
        """Show a part on its button. Only a button in the grid is shown:
        one with no parent would open as a window of its own."""
        b.setVisible(shown)
        b.setToolTip(f"part {index}, {text}")
        b.setIcon(self.pictures.get(index) or self.icon_of(gfx))
        b.setStyleSheet(SWAPPED if swapped else "")

    def models(self):
        """The model ids of the parts shown, for their pictures."""
        return [gfx for index, _h, _s, gfx, _e in self.entries if index in self.texts]

    def refresh(self, gfx):
        """A model's picture has arrived: put it on every part that holds it."""
        icon = self.icon_of(gfx)
        held = {index for index, _h, _s, g, _e in self.entries if g == gfx}
        for index in held - set(self.pictures):
            b = self.button_of(index)
            if b is not None:
                b.setIcon(icon)
        for r in range(self.others.count()):
            item = self.others.item(r)
            if item.data(Qt.UserRole) in held:
                item.setIcon(icon)

    def button_of(self, index):
        """The body diagram's button for a part, or None."""
        if self.body is None:
            return None
        if index in self.body:
            return self.buttons[self.body[index]]
        return self.extras.get(index)

    def select(self, index):
        """Show a part as picked, without saying so."""
        self._quiet = True
        self.current = index
        for slot, b in self.buttons.items():
            b.setChecked(self.slot_part.get(slot, -1) == index)
        for i, b in self.extras.items():
            b.setChecked(i == index)
        row = -1
        for r in range(self.others.count()):
            if self.others.item(r).data(Qt.UserRole) == index:
                row = r
        self.others.setCurrentRow(row)
        self._quiet = False

    def text_of(self, index):
        return self.texts.get(index, "")

    def on_grid(self, index):
        """Whether a part is one of the body diagram's buttons, shown."""
        b = self.button_of(index)
        return self.grid.isVisibleTo(self) and b is not None and b.isVisibleTo(self)

    def _click_slot(self, slot):
        self._click_part(self.slot_part[slot])

    def _click_part(self, index):
        self.select(index)
        self.picked.emit(index)

    def _row(self, item, _old=None):
        if self._quiet or item is None:
            return
        index = item.data(Qt.UserRole)
        self.select(index)
        self.picked.emit(index)
