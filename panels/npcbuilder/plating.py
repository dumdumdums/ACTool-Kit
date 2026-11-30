"""The NPC Builder's Gear Knight extras: another race's head on a Gear Knight body (the
Look tab's "1 · Head" step, its "Head:" row) and the Look tab's "2 · Plating" step, a
texture for each plating piece, as the Gear Knight Creator gives them (reference/Gear Knight Creator v15.html: its head choice,
its per-part body styles and its texture library). What each writes, and the ACE source
behind it, is in `core/npcplating.py`.

**The head.** With the Gear Knight race picked, "Head:" offers "Gear Knight" (its own
helm, the body style by number, as before) or the head of each race the Creator offers
that the dat has. A donor head makes the face that race's: the head step's grids show its
heads, eyes, noses and mouths, and the Colours step its colours as "Race's colours" (the
Creator's "Head heritage") under the Gear Knight's three words; the body strip, the
stats, the creature type and the Setup stay the Gear Knight's (`frace` and `fsex` are
the face's race and sex, `race` and `sex` the body's). With no Hairstyle written no body
style is sent, so it is picked on the Plating step instead and goes into the look file.

**The Plating step**, laid out after the Creator's plating page. Every
choice is shown as the texture it puts on the plating, in the face's colours - never as
a 3D figure: the body style for every part (the head step's own with a Gear Knight head),
a row of its textures; the plating parts as the Creator's list, each row a small picture
of the texture the part shows now and what it has ("Abdomen: body style 1"); beside the
list, for the part picked, the body styles' textures as large tiles ("Patterns", `PatternGrid`: as large as the tab's
width allows, up to `PATTERN_MOST` (128), wrapping and never scrolling inside), a click
putting that style's texture on the part and the one it shows outlined; and where its
texture comes from - "Body style" (the one above), "Another body style" (the tiles) or
"Any texture" (every SurfaceTexture in the dat, a grid on the tab, found by id, read on
the worker only for the cells in view, as the "Any palette" grid's palettes are).
**Favourites per part**, as the Creator keeps them (`core/npcfavourites.py`): every tile
of "Any texture" has a star in its corner; a click on it makes the texture a favourite of
the part picked, or takes the star off, and Shift+click (or the tile's right click, "Star
for every plating part") makes it one of every plating part; the part's favourites are
listed first, in the order starred, or alone with "Favourites only"; a part's
row in the list counts its favourites ("★2"). A star put on or taken off leaves the tile
where it is: the order follows when the grid is next filled (another part, a search, the
tick) (a tile jumping from under the mouse). Every texture is decoded on the worker (`npcplating.
texture_picture`) and kept once per colours (`tex_pics`), so the tiles, the parts and
the grid share one picture of each and nothing is decoded while drawing. "Give every part this",
"Clear this part", "Clear all". A texture that will not follow the Gear, Body Style and
Trim colours is said in one line, as the Creator's warning does, and each part's row is
tagged with the Creator's letter for the texture it shows (`TAGS`: "[P]" a palette of its
own, "[T]" true colour, "[D]" DXT; none for a texture drawn through the body's palette),
its meaning in the row's tooltip and a line of legend over the list; and every "Any texture"
tile carries the same letter in its corner, as the Creator's library cells do (`set_kind`,
from the kind the worker reports with the tile's picture: nothing more decoded). Plating given textures
and worn clothes grey each other, each saying why in one line, as a split band and
clothes do: worn clothes win (the server never reads the look file while they are worn),
so nothing of the plating is written then.

The split of the plating's colours from the face's ("Plating and face colours") is built
here and shown in the Colours step, under the three bands (colours.py).

What is not carried over from the Creator: texture_map rows on the weenie (decided: the
look file alone), saved combinations, its favourites file's buttons and five-minute
auto-save (core/npcfavourites.py writes every star at once), a strip of favourites over the
grid (they are listed first in it), its "ClothingBase output" box (the Save tab shows the SQL and names the file),
and randomising per scope.

This is a mixin of the panel (view.NpcBuilder), as colours.py is: it holds no state of
its own beyond what `_plating_state` sets, and works on the panel's face and worker.
"""
from PySide6.QtCore import QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMenu, QPushButton, QSlider, QStyledItemDelegate,
                               QVBoxLayout, QWidget)

from core import npc, npcfavourites, npcplating, npcsplit
from core.palettegrid import AnyPaletteGrid
from core.roomy import Flow, loose

from .colours import MOSTLY, RACE
from .grid import GAP, VALUE, PictureGrid, SideBySide, pixmap_of

PART_ICON = 32                    # a plating part's picture in the list of parts
PART_ROWS = 8                     # the list's rows shown, the rest scrolling
PATTERN_MOST = 128                # a pattern tile at its largest
PATTERN_LEAST = 96                # and at its smallest, on a narrow tab
STYLE_MOST, STYLE_LEAST = 96, 64  # the body style row's tiles
TEX_CELL = 96                     # a texture's picture in "Any texture"
STARRED = Qt.UserRole + 2         # a texture cell's star: True a favourite of the part picked, False not
TAGGED = Qt.UserRole + 3          # a texture cell's tag letter ("P", "T", "D"), None for none or not yet known
STAR_ON, STAR_OFF = "#f2c14e", "#c8ccd4"     # the Creator's gold, and an outline's grey
ONLY_WORDS = "Favourites only"    # the part picked's, its tooltip says (as before; longer, the step was 51 wider)
ONLY_TIP = ("List only the favourites of the part picked. Click a tile's star to star it for this part, "
            "Shift+click to star it for every plating part; right click a tile for the same.")
STAR_EVERY = "Star for every plating part"
CARRIED = ("{n} favourite texture{s} starred before favourites were kept per part: carried over as a favourite "
           "of every plating part.")
UNSTAR_EVERY = "Take the star off every plating part"
GEAR_HEAD = 0                     # the "Head:" row's id for the Gear Knight's own
OWN, OTHER, ANY = "own", "other", "any"      # the sources: body style, another body style, any texture
SOURCES = {OWN: "Body style", OTHER: "Another body style", ANY: "Any texture"}
# clothes and a look file of the NPC's own cannot both apply: the look file is drawn only when
# nothing worn covers the NPC (Creature_Networking.cs:112-127, 239-240)
SPLIT_ON = "Split plating from face"
SPLIT_ABOUT = ("The {band}'s colours {first}-{last} colour both the plating and the face. Split them to give each "
               "its own colour: the cut starts where the two part best, counted from the dat.")
SPLIT_MANY = ("This band is cut into {n} pieces: move or join its cuts in the band's own colours below. Each piece can "
              "still be given its colour here.")
AGAIN_OWN = "The race's colour again"
AGAIN_BAND = "The band's colour again"
PLATING_BLOCKS = ("The plating has textures of its own: clothes cannot be worn with them - the server shows "
                  "the NPC's own look file only while it wears no clothing or armour. Clear the plating's textures in the "
                  "Look tab's Plating step to dress it.")
PLATING_WORN = ("Clothes are worn: the plating cannot be given textures - the server shows the NPC's own "
                "look file only while it wears no clothing or armour. Take the clothes off on the Clothes tab to give it some.")
KIND_SAID = {npcplating.OWN: "keeps its own colours: it will not follow the Gear Color, Body Style colour or "
                             "Trim Color.",
             npcplating.OTHER: "has a palette of its own and is drawn here in it; whether the game draws it in "
                               "that or in the Gear Color, Body Style colour and Trim Color is not known until "
                               "tried."}
KIND_SAID[npcplating.DXT] = KIND_SAID[npcplating.OWN]
# the Gear Knight Creator's tags on a texture (its LIBCLASS and libCell: "P", "T", "D"; a
# texture drawn through the body's palette, its "character palette", has none), here on a
# part's row for the texture the part shows - a letter in the row's words and its meaning in
# the row's tooltip, never a colour alone. The words are
TAGS = {npcplating.OTHER: ("P", "P - a palette of its own: drawn here in that palette; whether the game draws it in "
                                "that or in the Gear Color, Body Style colour and Trim Color is not known until tried."),
        npcplating.OWN: ("T", "T - true colour: the texture keeps its own colours and will not follow the Gear "
                              "Color, Body Style colour or Trim Color."),
        npcplating.DXT: ("D", "D - DXT, a compressed picture: the texture keeps its own colours and will not follow "
                              "the Gear Color, Body Style colour or Trim Color.")}
TAG_LEGEND = "Tags: P a palette of its own, T true colour, D compressed texture (DXT) - each may not take the colours. No tag: it does."
TAG_ABOUT = "\n".join([TAGS[k][1] for k in (npcplating.OTHER, npcplating.OWN, npcplating.DXT)]
                      + ["No tag: the texture is drawn through the body's own palette, so it follows the Gear Color, "
                         "Body Style colour and Trim Color as the plating does."])


def plain_icon(pixmap):
    """A texture's picture as an icon that looks the same picked: a picked cell is shown by
    its border, never by tinting the texture, whose colours are the point."""
    icon = QIcon(pixmap)
    icon.addPixmap(pixmap, QIcon.Selected)
    return icon


class PatternGrid(PictureGrid):
    """Tiles as large as the width allows: the fewest to a row that keeps each at most
    `most` pixels, each at least `least`, on a step of 8. Every row is shown: the grid is
    as tall as its rows and never scrolls inside; the tab scrolls. `fitted` when its
    height changes (the parts' list beside it follows)."""
    fitted = Signal()

    def __init__(self, least, most, parent=None):
        super().__init__(least, 1, parent)
        self.least, self.most = least, most
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumWidth(least + GAP + 2 * self.frameWidth() + 2)
        self._fit()

    def _chrome(self):
        """(across, down): what the view's frame and margins take from the grid's own size - read
        from the view as the style lays it out, not worked out from the frame's width alone."""
        vp = self.viewport()
        if vp.width() > 0 and vp.height() > 0 and self.width() > vp.width():
            return self.width() - vp.width(), self.height() - vp.height()
        return 2 * self.frameWidth(), 2 * self.frameWidth()

    def cell_for(self, width):
        room = width - self._chrome()[0] - 2
        fit = max(1, room // (self.least + GAP))          # the most to a row at their least
        n = min(fit, max(1, -(-room // (self.most + GAP))))
        return max(self.least, min(self.most, (room // n - GAP) // 8 * 8))

    def _fit(self):
        cell = self.cell_for(self.width())
        self.set_cell(cell)
        across, down = self._chrome()
        per = max(1, (self.width() - across - 2) // (cell + GAP))
        h = max(1, -(-self.count() // per)) * (cell + GAP) + max(down, 2 * self.frameWidth()) + 6
        if h != self.height() or h != self.minimumHeight():
            self.setFixedHeight(h)
            self.fitted.emit()

    def set_cells(self, values, word):
        super().set_cells(values, word)
        self._fit()

    def set_picture(self, value, pixmap):
        for i in range(self.count()):
            it = self.item(i)
            if it.data(VALUE) == value:
                it.setIcon(plain_icon(pixmap))
                it.setText("")
                return True
        return False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


class StarGrid(PictureGrid):
    """The "Any texture" grid's cells, each with a star in its top left corner (the Gear
    Knight Creator's star on every library cell): a click on the star sends `starred`
    (the texture, and whether Shift was held) and picks nothing; a click anywhere else
    picks the texture as before. The star is drawn over the cell by `StarDelegate`, from
    the cell's STARRED value, and the texture's tag (the Creator's letter on a library
    cell) in the top right corner from its TAGGED value - nothing measured or decoded
    while drawing."""
    starred = Signal(int, bool)

    def __init__(self, cell, rows, parent=None):
        super().__init__(cell, rows, parent)
        self.setItemDelegate(StarDelegate(self))
        self._on_star = False

    def star_rect(self, rect):
        """Where a cell's star is drawn and clicked, in a cell at `rect`."""
        side = self.fontMetrics().height() + 4
        return QRect(rect.left() + 2, rect.top() + 2, side, side)

    def tag_rect(self, rect):
        """Where a cell's tag letter is drawn: the top right corner, clear of the star."""
        side = self.fontMetrics().height() + 4
        return QRect(rect.right() - 1 - side, rect.top() + 2, side, side)

    def star_at(self, pos):
        """The texture whose star is under `pos` (the viewport's), or None."""
        it = self.itemAt(pos)
        if it is None or it.data(STARRED) is None:
            return None
        return it.data(VALUE) if self.star_rect(self.visualItemRect(it)).contains(pos) else None

    def mousePressEvent(self, event):
        tid = self.star_at(event.position().toPoint()) if event.button() == Qt.LeftButton else None
        if tid is not None:
            self._on_star = True
            event.accept()
            self.starred.emit(tid, bool(event.modifiers() & Qt.ShiftModifier))
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._on_star:              # the press was on a star: no pick
            self._on_star = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        """A double click's second press on a star is a click on the star again (a double
        click puts the star on and takes it off, as the Creator's two clicks do): never the
        list's own double click, whose release would pick the tile."""
        if self.star_at(event.position().toPoint()) is not None:
            self.mousePressEvent(event)
            return
        super().mouseDoubleClickEvent(event)


class StarDelegate(QStyledItemDelegate):
    """A cell as the list draws it, then its star: a filled gold one on a favourite of the
    part picked, an outline on the others (as the Creator draws them); and its tag, the
    letter in white on a dark backing."""

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        tag = index.data(TAGGED)
        if tag:
            r = self.parent().tag_rect(option.rect)
            painter.save()
            try:
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(0, 0, 0, 170))
                painter.drawRoundedRect(r, 3, 3)
                painter.setPen(QColor("#ffffff"))
                painter.drawText(r, Qt.AlignCenter, tag)
            finally:
                painter.restore()
        on = index.data(STARRED)
        if on is None:
            return
        r = self.parent().star_rect(option.rect)
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 0, 0, 150))
            painter.drawRoundedRect(r, 3, 3)
            painter.setPen(QColor(STAR_ON if on else STAR_OFF))
            painter.drawText(r, Qt.AlignCenter, "\u2605" if on else "\u2606")
        finally:
            painter.restore()


class TextureGrid(QWidget):
    """Every SurfaceTexture of the dat as a picture: found by id, starred per plating part
    (`core/npcfavourites.py`), the part's favourites listed first or alone, its pictures
    asked for only for the cells in view (`wanted`) and put in when they come (`paint`).
    `chosen` gives a texture's id; `stars_changed` says a star was put on or taken off."""
    chosen = Signal(int)
    wanted = Signal(list)
    stars_changed = Signal()

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        tools = QWidget(self)
        f = Flow(tools, gap=4)
        self.find = QLineEdit(tools)
        self.find.setPlaceholderText("Find by id: 0x05001234")
        self.find.setMinimumWidth(80)
        self.find.textChanged.connect(self._fill)
        f.addWidget(self.find)
        self.only = QCheckBox(ONLY_WORDS, tools)
        self.only.setToolTip(ONLY_TIP)
        self.only.toggled.connect(self._fill)
        f.addWidget(self.only)
        v.addWidget(tools)
        self.what = loose(QLabel("", self))
        self.what.setWordWrap(True)
        v.addWidget(self.what)
        self.said = loose(QLabel("", self))
        self.said.setWordWrap(True)
        self.said.hide()
        v.addWidget(self.said)
        self.grid = StarGrid(TEX_CELL, 3, self)
        self.grid.picked.connect(self.chosen)
        self.grid.starred.connect(lambda tid, every: self.star(tid, every))
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._menu_at)
        self.grid.verticalScrollBar().valueChanged.connect(lambda _v: self.later.start())
        v.addWidget(self.grid)
        self.store = store if store is not None else npcfavourites.Store()
        self.part = None              # the plating part the stars are for
        self.part_name = ""
        self.all_parts = []           # every plating part, for "Star for every plating part"
        self.ids = []
        self.items = {}               # texture -> its cell, while listed
        self.pics = {}                # texture -> its QPixmap, in the colours asked for
        self.kinds = {}               # texture -> its kind (core.npcplating), as the worker reported it
        self.asked = set()
        self.current = None
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.setInterval(40)
        self.later.timeout.connect(self.ask_visible)
        if self.store.damaged:
            self.say(self.store.damaged)

    def say(self, line):
        self.said.setText(line)
        self.said.setToolTip(line)
        self.said.setVisible(bool(line))

    def set_part(self, part, name, parts):
        """The plating part picked (its number and its name), and every plating part: its
        favourites listed first."""
        self.all_parts = list(parts)
        if self.store.carry and self.all_parts:
            n = len(self.store.carry)
            try:
                self.store.carry_over(self.all_parts)
                self.say(CARRIED.format(n=n, s="" if n == 1 else "s"))
            except (OSError, ValueError) as e:
                self.say(f"The favourites starred before were not carried over: {e}")
        if part != self.part or name != self.part_name:
            self.part, self.part_name = part, name
            self._fill()

    def set_ids(self, ids):
        if list(ids) != self.ids:
            self.ids = list(ids)
            self._fill()

    def forget_pictures(self):
        """The colours changed: every picture is asked for again as it comes into view."""
        self.pics, self.asked, self.kinds = {}, set(), {}
        for tid, it in self.items.items():
            it.setIcon(QIcon())
            it.setText(self._label(tid))
            it.setData(TAGGED, None)
            it.setToolTip(self._tip(tid))
        self.later.start()

    def _label(self, tid):
        return f"{tid & 0xFFFF:04X}"

    def _tip(self, tid):
        on = self.part is not None and self.store.has(self.part, tid)
        tag = TAGS.get(self.kinds.get(tid))
        return (f"Texture 0x{tid:08X}" + (f" - a favourite of the {self.part_name.lower()}" if on else "")
                + (("\n" + tag[1]) if tag else ""))

    def set_kind(self, tid, kind):
        """A texture's kind come from the worker: its tile shows its tag, in place (the grid
        not filled again, the picked tile kept)."""
        if self.kinds.get(tid) == kind:
            return
        self.kinds[tid] = kind
        it = self.items.get(tid)
        if it is not None:
            tag = TAGS.get(kind)
            it.setData(TAGGED, tag[0] if tag else None)
            it.setToolTip(self._tip(tid))

    def _fill(self, *_a):
        want = self.find.text().strip().lower()
        if want.startswith("0x"):
            want = want[2:]
        starred = self.store.of(self.part) if self.part is not None else []
        listed = npcfavourites.ordered(self.ids, starred, self.only.isChecked())
        g = self.grid
        g.blockSignals(True)
        try:
            g.clear()
            self.items = {}
            size = QSize(g.cell + 10, g.cell + 10)
            for tid in listed:
                if want and want not in f"{tid:08x}":
                    continue
                pic = self.pics.get(tid)
                it = QListWidgetItem("" if pic else self._label(tid))
                if pic:
                    it.setIcon(plain_icon(pic))
                it.setData(VALUE, tid)
                if self.part is not None:
                    it.setData(STARRED, tid in starred)
                tag = TAGS.get(self.kinds.get(tid))
                if tag:
                    it.setData(TAGGED, tag[0])
                it.setTextAlignment(Qt.AlignCenter)
                it.setSizeHint(size)
                it.setToolTip(self._tip(tid))
                g.addItem(it)
                self.items[tid] = it
        finally:
            g.blockSignals(False)
        firsts = len([t for t in starred if t in self.items])
        name = self.part_name.lower()
        self.what.setText(f"{len(self.items):,} of {len(self.ids):,} textures"
                          + (f", the {name}'s {firsts} favourite{'s' if firsts != 1 else ''} first"
                             if firsts and not self.only.isChecked() else "")
                          + "; each drawn on the body in the colours chosen. Click a tile's star to make it a "
                          "favourite of this part.")
        self.mark(self.current)
        self.later.start()

    def mark(self, tid):
        self.current = tid
        self.grid.mark(tid)

    def star(self, tid, every=False):
        """A tile's star clicked: the texture made a favourite of the part picked, or its star
        taken off; with `every` (Shift held, or the right click's row) made a favourite of
        every plating part, as the Creator's shift-click. Returns whether it changed."""
        if self.part is None:
            return False
        if self.store.damaged:
            self.say(self.store.damaged)
            return False
        on = True if every else not self.store.has(self.part, tid)
        parts = self.all_parts if every else [self.part]
        try:
            self.store.set(parts, tid, on)
        except (OSError, ValueError) as e:
            self.say(("Not starred: " if on else "Star not taken off: ") + str(e))
            return False
        self.say("")
        self._starred_now(tid)
        return True

    def unstar_every(self, tid):
        """The texture's star taken off every plating part (the right click's row)."""
        if self.store.damaged:
            self.say(self.store.damaged)
            return False
        try:
            self.store.set(self.all_parts, tid, False)
        except (OSError, ValueError) as e:
            self.say("Star not taken off: " + str(e))
            return False
        self.say("")
        self._starred_now(tid)
        return True

    def _starred_now(self, tid):
        """A star changed: the tile shows it where it is (the order follows at the next
        filling), or under "favourites only" an unstarred tile leaves the list."""
        on = self.store.has(self.part, tid)
        if self.only.isChecked() and not on:
            self._fill()
        elif tid in self.items:
            it = self.items[tid]
            it.setData(STARRED, on)
            it.setToolTip(self._tip(tid))
        self.stars_changed.emit()

    def tile_menu(self, tid):
        """The right click's menu on a tile: its star for the part picked, and for every
        plating part."""
        menu = QMenu(self.grid)
        name = self.part_name.lower()
        ok = self.part is not None and not self.store.damaged
        on = self.part is not None and self.store.has(self.part, tid)
        a = menu.addAction(f"Take the star off for the {name}" if on else f"Star for the {name}")
        a.setEnabled(ok)
        a.triggered.connect(lambda _c=False: self.star(tid))
        a = menu.addAction(STAR_EVERY)
        a.setEnabled(ok and not all(self.store.has(p, tid) for p in self.all_parts))
        a.triggered.connect(lambda _c=False: self.star(tid, every=True))
        a = menu.addAction(UNSTAR_EVERY)
        a.setEnabled(ok and any(self.store.has(p, tid) for p in self.all_parts))
        a.triggered.connect(lambda _c=False: self.unstar_every(tid))
        return menu

    def _menu_at(self, pos):
        it = self.grid.itemAt(pos)
        if it is not None:
            self.tile_menu(it.data(VALUE)).exec(self.grid.viewport().mapToGlobal(pos))

    def visible(self):
        """The ids of the cells in view: laid out in order, so found by halving."""
        g = self.grid
        n = g.count()
        if not n or not g.isVisible():
            return []
        height = g.viewport().height()

        def first(pred):
            lo, hi = 0, n
            while lo < hi:
                mid = (lo + hi) // 2
                if pred(g.visualItemRect(g.item(mid))):
                    hi = mid
                else:
                    lo = mid + 1
            return lo
        a = first(lambda r: r.bottom() >= 0)
        b = first(lambda r: r.top() > height)
        return [g.item(i).data(VALUE) for i in range(a, b)]

    def ask_visible(self):
        need = [t for t in self.visible() if t not in self.pics and t not in self.asked]
        if need:
            self.asked.update(need)
            self.wanted.emit(need)

    def showEvent(self, event):
        super().showEvent(event)
        self.later.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.later.start()

    def paint(self, tid, pixmap):
        self.asked.discard(tid)
        if pixmap is None:
            return
        self.pics[tid] = pixmap
        it = self.items.get(tid)
        if it is not None:
            it.setIcon(plain_icon(pixmap))
            it.setText("")


class PlatingTab:
    """The head row's and the Plating step's part of the panel (see the module docstring)."""

    def _plating_state(self):
        self.plate = npcplating.empty()   # {"donor", "style", "parts"}: core.npcplating
        self.texture_ids = []             # every SurfaceTexture (0x05) of the dat read
        self.plating_picked = None        # the part picked on the Plating step
        self.plating_shown = None         # the source button pressed for it, before a pick
        self.tex_kind = {}                # texture -> core.npcplating's CHARACTER, OTHER, OWN or DXT
        self.kind_asked = set()           # textures whose kind has been asked for alone
        self.tex_key = None               # the colours the texture pictures are drawn in
        self.tex_pics = {}                # texture -> its QPixmap (PATTERN_MOST), in those colours
        self.tex_asked = set()            # textures asked for in those colours, not yet come
        self.pattern_tids = []            # the texture each pattern tile shows, by body style
        self.style_tids = []              # and each body style tile
        self.part_tids = []               # the texture each part in the list shows
        self._tiles_for = None            # what the tiles were made for: drawn again when it changes
        self._head_for = None

    # ---- the face's race and sex: a donor's, or the body's own ------------------------
    def donor(self):
        """The donor race's id while a Gear Knight wears another race's head, else None."""
        d = self.plate.get("donor") if self.plate else None
        return d if d and npcplating.gear(self.race) and self.cat and d in self.cat else None

    @property
    def frace(self):
        d = self.donor()
        return self.cat[d] if d else self.race

    @property
    def fsex(self):
        d = self.donor()
        return npcplating.donor_sex(self.cat[d], self.sex["id"]) if d else self.sex

    def plating_swaps(self):
        """The look file's plating swaps: none while clothes are worn, or for any body
        but a Gear Knight's."""
        if self.face is None or not npcplating.gear(self.race) or self._creature() or self.worn():
            return {}
        return npcplating.swaps(self.sex, self.plate_used(), self.face)

    def plate_used(self):
        """The plating as it is written: its parts dropped while clothes are worn."""
        return dict(self.plate, parts={}) if self.worn() else self.plate

    def has_look_file(self):
        """Whether the NPC is saved with a look file: a split band, or plating textures."""
        if self.face is None or self._creature():
            return False
        from core import npcsplit
        return npcsplit.in_use(self.split) or bool(self.plating_swaps())

    # ---- building ----------------------------------------------------------------------
    def _head_row(self, box, lay):
        """ "Head:" in the body strip, shown for a Gear Knight: its own, or another race's."""
        self.head_box = QWidget(box)
        h = QHBoxLayout(self.head_box)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel("Head:", self.head_box))
        inner = QWidget(self.head_box)
        self.head_flow = Flow(inner, gap=4)
        h.addWidget(inner, 1)
        self.head_group = QButtonGroup(self)
        self.head_group.idClicked.connect(self.set_head)
        lay.addWidget(self.head_box)
        self.head_box.hide()

    def _plating_step(self, frame, lay):
        """The Look tab's Plating step: the body style's tiles; the parts' list beside the
        tiles of the part picked (or the texture grid); the buttons for every part."""
        page = QWidget(frame)
        self.plating_page = page
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.plating_worn = loose(QLabel(PLATING_WORN, page))
        self.plating_worn.setWordWrap(True)
        v.addWidget(self.plating_worn)
        self.plating_worn.hide()
        body = QWidget(page)
        self.plating_body = body
        b = QVBoxLayout(body)
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(6)
        b.addWidget(QLabel("<b>Body style</b>", body))
        self.style_about = loose(QLabel("", body))
        self.style_about.setWordWrap(True)
        b.addWidget(self.style_about)
        self.style_grid = PatternGrid(STYLE_LEAST, STYLE_MOST, body)
        self.style_grid.picked.connect(self.set_body_style)
        b.addWidget(self.style_grid)
        both = QWidget(body)                    # the parts' list beside what the part picked can take
        self.plating_both = both
        sb = SideBySide(both, gap=10)
        parts = QWidget(both)
        pv = QVBoxLayout(parts)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(4)
        pv.addWidget(QLabel("<b>Plating parts</b>", parts))
        self.parts_about = loose(QLabel("Click a part to pick it. Each shows the texture it has now.", parts))
        self.parts_about.setWordWrap(True)
        pv.addWidget(self.parts_about)
        self.parts_tags = loose(QLabel(TAG_LEGEND, parts))
        self.parts_tags.setWordWrap(True)
        self.parts_tags.setToolTip(TAG_ABOUT)
        pv.addWidget(self.parts_tags)
        self.part_list = QListWidget(parts)
        self.part_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.part_list.setUniformItemSizes(True)
        self.part_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.part_list.setWordWrap(False)
        self.part_list.setTextElideMode(Qt.ElideRight)
        self.part_list.setIconSize(QSize(PART_ICON, PART_ICON))
        # a row's picture clear of the list's own left edge
        self.part_list.setStyleSheet("QListWidget::item { padding-left: 4px; } "
                                     "QListWidget::item:selected { border: 3px solid palette(highlight); }")
        self._row_h = max(PART_ICON + 6, self.part_list.fontMetrics().height() + 6)
        self.part_list.setFixedHeight(PART_ROWS * self._row_h + 2 * self.part_list.frameWidth())
        self.part_list.setMinimumWidth(PART_ICON + 60)
        self.part_list.currentRowChanged.connect(self._part_row)
        pv.addWidget(self.part_list)
        pv.addStretch(1)
        self.parts_column = parts
        sb.addWidget(parts)
        pick = QWidget(both)
        kv = QVBoxLayout(pick)
        kv.setContentsMargins(0, 0, 0, 0)
        kv.setSpacing(6)
        self.part_title = loose(QLabel("", pick))
        self.part_title.setWordWrap(True)
        kv.addWidget(self.part_title)
        row = QWidget(pick)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Texture from:", row))
        self.plating_src = {}
        self.plating_src_group = QButtonGroup(self)
        tips = {OWN: "The body style above: nothing of the part's own.",
                OTHER: "One of the race's body styles, for this part alone: the patterns below. Click one to take it.",
                ANY: "Any texture in the dat, for this part alone. Click one to take it."}
        for key, word in SOURCES.items():
            btn = QPushButton(word, row)
            btn.setCheckable(True)
            btn.setToolTip(tips[key])
            btn.clicked.connect(lambda _c=False, k=key: self.set_plating_source(k))
            self.plating_src_group.addButton(btn)
            self.plating_src[key] = btn
            f.addWidget(btn)
        kv.addWidget(row)
        self.pattern_title = loose(QLabel("", pick))
        self.pattern_title.setWordWrap(True)
        kv.addWidget(self.pattern_title)
        self.pattern_grid = PatternGrid(PATTERN_LEAST, PATTERN_MOST, pick)
        self.pattern_grid.picked.connect(lambda k: self.set_part_source(self.plating_picked, (npcplating.STYLE, k)))
        self.pattern_grid.fitted.connect(self._fit_part_list)
        kv.addWidget(self.pattern_grid)
        self.tex_grid = TextureGrid(pick)
        self.tex_grid.chosen.connect(lambda t: self.set_part_source(self.plating_picked, (npcplating.TEXTURE, t)))
        self.tex_grid.wanted.connect(self._want_textures)
        self.tex_grid.stars_changed.connect(self._part_words)
        kv.addWidget(self.tex_grid)
        self.tex_grid.hide()
        self.tex_warn = loose(QLabel("", pick))
        self.tex_warn.setWordWrap(True)
        kv.addWidget(self.tex_warn)
        self.tex_warn.hide()
        kv.addStretch(1)
        self.plating_pick = pick
        sb.addWidget(pick)
        b.addWidget(both)
        row = QWidget(body)
        f = Flow(row, gap=4)
        self.give_all = QPushButton("Give every part this", row)
        self.give_all.setToolTip("Every plating part takes the texture of the part picked.")
        self.give_all.clicked.connect(self.give_every_part)
        f.addWidget(self.give_all)
        self.clear_part = QPushButton("Clear this part", row)
        self.clear_part.setToolTip("The part picked takes the body style again.")
        self.clear_part.clicked.connect(lambda: self.set_part_source(self.plating_picked, None))
        f.addWidget(self.clear_part)
        self.clear_all = QPushButton("Clear all", row)
        self.clear_all.setToolTip("Every plating part takes the body style again.")
        self.clear_all.clicked.connect(self.clear_plating)
        f.addWidget(self.clear_all)
        b.addWidget(row)
        self.plating_said = loose(QLabel("", body))
        self.plating_said.setWordWrap(True)
        b.addWidget(self.plating_said)
        v.addWidget(body)
        body.hide()
        lay.addWidget(page)

    def _fit_part_list(self):
        """The parts' list as tall as the tiles' block beside it (the most of its rows that
        fit there, all of them at most), never fewer than PART_ROWS; one over the other,
        PART_ROWS."""
        n = self.part_list.count()
        rows = PART_ROWS
        lay = self.plating_both.layout()
        if lay._side(self.plating_both.width()):
            room = self.plating_pick.sizeHint().height() - (self.parts_column.sizeHint().height()
                                                             - self.part_list.height())
            rows = max(PART_ROWS, min(n, room // self._row_h))
        h = rows * self._row_h + 2 * self.part_list.frameWidth()
        if self.part_list.height() != h or self.part_list.minimumHeight() != h:
            self.part_list.setFixedHeight(h)

    # ---- showing -----------------------------------------------------------------------
    def _fill_head(self):
        gear = npcplating.gear(self.race) and not self._creature()
        donors = npcplating.donors(self.cat) if gear else []
        key = (id(self.cat), tuple(donors))
        if self._head_for != key:
            self._head_for = key
            self.filling = True
            try:
                for btn in self.head_group.buttons():
                    self.head_group.removeButton(btn)
                    self.head_flow.removeWidget(btn)
                    btn.hide()
                    btn.deleteLater()
                for hid, name in [(GEAR_HEAD, "Gear Knight")] + donors:
                    btn = QPushButton(name, self.head_box)
                    btn.setCheckable(True)
                    btn.setToolTip("The Gear Knight's own helm, its body style sent by number." if hid == GEAR_HEAD
                                   else f"A {name} head on the Gear Knight body: the NPC is written as a {name} "
                                        "(HeritageGroup and Gender) with that head (HeadObject); its body, size "
                                        "and tables stay the Gear Knight's, and its body style goes in its look "
                                        "file (the Plating step).")
                    self.head_group.addButton(btn, hid)
                    self.head_flow.addWidget(btn)
            finally:
                self.filling = False
        self.head_box.setVisible(bool(donors))
        self._check(self.head_group, self.donor() or GEAR_HEAD)

    def _plating_parts(self):
        return self.sex.get("plating") or [] if self.sex else []

    def _fill_plating(self):
        """The head row and the Plating step (shown only for a Gear Knight, view.py's
        `_fill_steps`), and the plating's split in the Colours step, as they are now."""
        self._fill_head()
        gear = self.face is not None and npcplating.gear(self.race) and not self._creature()
        self.plating_body.setVisible(gear)
        self.psplit_box.hide()             # its controls are the Colours step's lines now (colours.py)
        if not gear:
            self.plating_worn.hide()
            self._views_refresh()              # "Texture" greyed: no plating part (views.py)
            return
        self._colour_key()
        worn = self.worn()
        self.plating_worn.setVisible(worn)
        parts = self._plating_parts()
        if self.plating_picked not in [p for p, _m, _b in parts]:
            self.plating_picked = parts[0][0] if parts else None
            self.plating_shown = None
        styles = list(range(len(self.sex["styles"])))
        base = next((b for p, _m, b in parts if p == self.plating_picked), 0)
        first = parts[0] if parts else (None, 0, 0)
        self.style_tids = [npcplating.style_new(self.sex, k, first[0], first[2]) or first[2] for k in styles]
        self.pattern_tids = [npcplating.style_new(self.sex, k, self.plating_picked, base) or base for k in styles]
        tiles = (self.race["id"], self.sex["id"], self.plating_picked, self.tex_key)
        if self._tiles_for != tiles:
            self._tiles_for = tiles
            self.style_grid.set_cells(styles, "Body style")
            self.pattern_grid.set_cells(styles, "Body style")
        donor = self.donor()
        current = npcplating.body_style(self.plate, self.face)
        self.style_grid.mark(current)
        self.style_about.setText("Every plating part not given a texture of its own takes this."
                                 + (f" With a {self.frace['name']} head no body style is sent: it goes in the "
                                    "NPC's look file." if donor else " The same as the one picked under \"Head and hair style\"."))
        self.part_tids = [npcplating.texture_of(self.sex, self.plate, self.face, part, pbase)
                          for part, _m, pbase in parts]
        self.filling = True
        try:
            if self.part_list.count() != len(parts):
                self.part_list.clear()
                for _p in parts:
                    it = QListWidgetItem("")
                    it.setSizeHint(QSize(60, self._row_h))
                    self.part_list.addItem(it)
            self._part_words()
            self._fill_part_icons()
        finally:
            self.filling = False
        src = (self.plate.get("parts") or {}).get(self.plating_picked)
        shown = self.plating_shown or (OWN if src is None else OTHER if src[0] == npcplating.STYLE else ANY)
        for key, btn in self.plating_src.items():
            btn.setChecked(key == shown)
            btn.setEnabled(not worn)
        for w in (self.style_grid, self.give_all, self.clear_part, self.clear_all, self.part_list, self.pattern_grid):
            w.setEnabled(not worn)
        name = npcplating.part_name(self.plating_picked) if self.plating_picked is not None else ""
        patterns = shown != ANY and not worn and bool(name)
        self.pattern_title.setText(f"<b>Patterns</b>: click one to put it on the {name.lower()}." if name else "")
        self.pattern_title.setVisible(patterns)
        self.pattern_grid.setVisible(patterns)
        in_use = npcplating.source_of(self.plate, self.plating_picked, self.face) if name else None
        self.pattern_grid.mark(in_use[1] if in_use and in_use[0] == npcplating.STYLE else None)
        self.tex_grid.setVisible(shown == ANY and not worn)
        if shown == ANY:
            self.tex_grid.set_part(self.plating_picked, npcplating.part_name(self.plating_picked) if name else "",
                                   [p for p, _m, _b in parts])
            self.tex_grid.set_ids(self.texture_ids)
            self.tex_grid.mark(src[1] if src and src[0] == npcplating.TEXTURE else None)
        self.part_title.setText(f"Texture for the {name.lower()}: {self._source_words(self.plating_picked, base)}."
                                if name else "This body has no plating parts the dat shows a texture on.")
        tid = npcplating.texture_of(self.sex, self.plate, self.face, self.plating_picked, base) if name else 0
        kind = self.tex_kind.get(tid)
        warn = f"Texture 0x{tid:08X} {KIND_SAID[kind]}" if kind in KIND_SAID else ""
        self.tex_warn.setText(warn)
        self.tex_warn.setToolTip(warn)
        self.tex_warn.setVisible(bool(warn))
        if tid and tid != base and tid not in self.tex_kind and tid not in self.kind_asked:
            self.kind_asked.add(tid)
            self._want_textures([tid])          # what kind it is, to say so
        self._plating_written(donor, worn)
        self._fill_plate_split()
        self._put_plating_pictures()
        self._ask_plating_pictures(self.part_tids + self.pattern_tids + self.style_tids)
        self._fit_part_list()
        self._views_refresh()                  # "Texture" shows the part picked (views.py)

    def _part_words(self):
        """Each row of the parts' list: the part, what its texture is, the tag of the texture it
        shows (TAGS, once its kind has come from the worker) and how many favourites it has
        (the Creator's "★2" on a part's row)."""
        was, self.filling = self.filling, True
        try:
            for k, (part, _m, pbase) in enumerate(self._plating_parts()):
                it = self.part_list.item(k)
                if it is None:
                    continue
                it.setData(Qt.UserRole, part)
                n = self.tex_grid.store.count(part)
                words = f"{npcplating.part_name(part)}: {self._source_words(part, pbase)}"
                tag = TAGS.get(self.tex_kind.get(self.part_tids[k]))
                words += f"  [{tag[0]}]" if tag else ""
                words += f"  \u2605{n}" if n else ""
                it.setText(words)
                it.setToolTip(words + (f" ({n} favourite texture{'s' if n != 1 else ''})" if n else "")
                              + (f"\n{tag[1]}" if tag else ""))
                if part == self.plating_picked:
                    self.part_list.setCurrentRow(k)
        finally:
            self.filling = was

    def _source_words(self, part, base):
        src = (self.plate.get("parts") or {}).get(part)
        if src is None:
            k = npcplating.body_style(self.plate, self.face)
            return f"body style {k + 1}"
        if src[0] == npcplating.STYLE:
            return f"its own, body style {src[1] + 1}"
        return f"its own, texture 0x{src[1]:08X}"

    def _plating_written(self, donor, worn):
        n = len(self.plating_swaps())
        if worn:
            said = "Nothing of the plating is written while clothes are worn."
        elif donor:
            said = (f"With a {self.frace['name']} head no Hairstyle is written, so no body style is sent: "
                    + (f"{n} part{'s' if n != 1 else ''}' textures are written in the NPC's look file."
                       if n else "the plating shows its own base texture, and nothing is written for it."))
        elif npcplating.custom(self.plate):
            said = (f"A part has a texture of its own: Hairstyle is written 0, so the plating starts on its base "
                    f"texture, and {n} part{'s' if n != 1 else ''}' textures are written in the NPC's look file.")
        else:
            said = "Each part shows the body style, sent as its number (Hairstyle): nothing more is written."
        self.plating_said.setText(said)
        self.plating_said.setToolTip(said)

    # ---- pictures ----------------------------------------------------------------------
    def _look_colours(self):
        lk = npc.look(self.frace, self.fsex, self.face)
        return tuple(lk["layers"]) + tuple(self.split_layers()), lk["base"]

    def _colour_key(self):
        """Every texture picture is of the face's colours: drawn again when they change."""
        layers, base = self._look_colours()
        key = (layers, base)
        if key != self.tex_key:
            self.tex_key = key
            self.tex_pics, self.tex_asked = {}, set()
            self.tex_grid.forget_pictures()

    def _fill_part_icons(self):
        """Each row of the parts' list with the picture of the texture its part shows, once come."""
        for k, tid in enumerate(self.part_tids):
            it = self.part_list.item(k)
            if it is None:
                continue
            pm = self.tex_pics.get(tid)
            if pm is not None and it.data(VALUE) != tid:
                it.setIcon(plain_icon(pm))
                it.setData(VALUE, tid)
            elif pm is None and it.data(VALUE) is not None:
                it.setIcon(QIcon())
                it.setData(VALUE, None)

    def _ask_plating_pictures(self, tids):
        need = list(dict.fromkeys(t for t in tids if t and t not in self.tex_pics and t not in self.tex_asked))
        if need and self.dat_read and self.tex_key is not None:
            self.tex_asked.update(need)
            self._want_textures(need)

    def _put_plating_pictures(self):
        """Put every picture come in its tiles: the body style row's and the patterns'."""
        for grid, tids in ((self.style_grid, self.style_tids), (self.pattern_grid, self.pattern_tids)):
            for k, tid in enumerate(tids):
                if tid in self.tex_pics and not grid.has_picture(k):
                    grid.set_picture(k, self.tex_pics[tid])

    def _want_textures(self, ids):
        if not self.dat_read or self.tex_key is None:
            return
        self._ensure_worker()
        layers, base = self.tex_key
        self.want_textures.emit({"dat": self.dat_read, "key": self.tex_key, "ids": list(ids),
                                 "layers": list(layers), "base": base})

    def _textured(self, got):
        if got["who"] is not self._worker or got["dat"] != self.dat_read:
            return                    # a stopped worker's, or another dat's
        if got.get("full"):
            self._tex_view_got(got)   # the Texture view's picture, whole (views.py)
            return
        fresh = False
        dpr = self.devicePixelRatioF()
        for tid, pic, kind in got["items"]:
            if kind is not None and self.tex_kind.get(tid) != kind:
                self.tex_kind[tid] = kind
                fresh = True
            if got["key"] != self.tex_key:
                continue              # asked for colours no longer shown
            if kind is not None:
                self.tex_grid.set_kind(tid, kind)
            self.tex_asked.discard(tid)
            pm = pixmap_of(pic[0], pic[1], pic[2], round(PATTERN_MOST * dpr)) if pic else None
            if pm is not None:
                pm.setDevicePixelRatio(dpr)       # made at the size it is drawn on this screen: sharp
            if pm is not None:
                self.tex_pics[tid] = pm
            self.tex_grid.paint(tid, pm)
        self._put_plating_pictures()
        self._fill_part_icons()
        if fresh and self.face is not None:
            self._fill_plating()
        self.pictures_shown.emit(npcplating.TEXTURES)

    # ---- what a click does ---------------------------------------------------------------
    def set_head(self, hid):
        """ "Head:": the Gear Knight's own (GEAR_HEAD) or a donor race's."""
        if self.filling or self.face is None or not npcplating.gear(self.race):
            return
        hid = hid or None
        if hid == self.donor():
            return
        if hid is not None and hid not in dict(npcplating.donors(self.cat)):
            return
        style = npcplating.body_style(self.plate, self.face)
        if hid is None:
            face = dict(npc.default_face(self.race, self.sex, self.names), style=style,
                        scale=self.face["scale"], any=dict(self.face.get("any") or {}))
            self.face = npc.fit(self.race, self.sex, face)
        else:
            race = self.cat[hid]
            self.face = npcplating.donor_face(race, npcplating.donor_sex(race, self.sex["id"]),
                                              self.face["body"], self.face["scale"], keep=self.face)
        self.plate = dict(self.plate, donor=hid, style=style)
        self._refresh_all()

    def _plate_for_race(self, same):
        """A race or sex picked: a Gear Knight's sex changed keeps its head and plating
        (the parts it still has); anything else starts plain."""
        if not (same and npcplating.gear(self.race)):
            self.plate = npcplating.empty()
            self.plating_picked = self.plating_shown = None
            return
        have = {p for p, _m, _b in self.sex.get("plating") or ()}
        n = len(self.sex["styles"])
        parts = {p: s for p, s in (self.plate.get("parts") or {}).items()
                 if p in have and (s[0] != npcplating.STYLE or s[1] < n)}
        self.plate = dict(self.plate, parts=parts, style=min(self.plate.get("style", 0), max(n - 1, 0)))
        d = self.donor()
        if d:
            race = self.cat[d]
            self.face = npcplating.donor_face(race, npcplating.donor_sex(race, self.sex["id"]),
                                              self.face["body"], self.face["scale"])

    def set_body_style(self, k):
        if self.filling or self.face is None or self.worn():
            return
        if self.donor():
            self.plate = dict(self.plate, style=int(k))
        else:
            self.face = npc.fit(self.race, self.sex, dict(self.face, style=int(k)))
        self._refresh_all()

    def pick_plating_part(self, part):
        if part != self.plating_picked:
            self.plating_picked = part
            self.plating_shown = None
            self._fill_plating()

    def _part_row(self, row):
        """A row of the parts' list clicked: its part picked."""
        if self.filling or row < 0:
            return
        it = self.part_list.item(row)
        if it is not None:
            self.pick_plating_part(it.data(Qt.UserRole))

    def set_plating_source(self, key):
        """A source button: "Body style" clears the part's own at once; the other two
        show their grid, and change nothing until one is clicked."""
        if self.filling or self.worn():
            return
        if key == OWN:
            self.plating_shown = None
            self.set_part_source(self.plating_picked, None)
            return
        self.plating_shown = key
        self._fill_plating()

    def set_part_source(self, part, src):
        """A part given (STYLE, style) or (TEXTURE, texture); None, the body style again."""
        if self.filling or self.face is None or part is None or self.worn():
            return
        parts = dict(self.plate.get("parts") or {})
        if src is None:
            parts.pop(part, None)
        else:
            parts[part] = (src[0], int(src[1]))
        self.plate = dict(self.plate, parts=parts)
        self.plating_shown = None
        self._refresh_all()

    def give_every_part(self):
        if self.worn() or self.plating_picked is None:
            return
        src = (self.plate.get("parts") or {}).get(self.plating_picked)
        self.plate = dict(self.plate, parts={p: src for p, _m, _b in self._plating_parts()} if src else {})
        self._refresh_all()

    def clear_plating(self):
        if self.worn():
            return
        self.plate = dict(self.plate, parts={})
        self.plating_shown = None
        self._refresh_all()

    # ---- the plating's colours and the face's: a band split here -------------------------
    # The same split as the Colours step's "Split this band" (self.split, self.split_picked,
    # colours.py): one state, shown and edited in both places.
    def _plate_split_box(self, b, body):
        """ "Plating and face colours": which band, the split turned on, its cut, its pieces
        named for what they mostly colour, a palette for the piece picked, and the line of
        what each takes of the other."""
        b.addWidget(QLabel("<b>Plating and face colours</b>", body))
        row = QWidget(body)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Band:", row))
        self.psplit_band = npc.SKIN
        self.psplit_bands = QButtonGroup(self)
        for i, part in enumerate(npcsplit.ORDER):
            btn = QPushButton("", row)
            btn.setCheckable(True)
            self.psplit_bands.addButton(btn, i)
            f.addWidget(btn)
        self.psplit_bands.idClicked.connect(lambda i: self.pick_split_band(npcsplit.ORDER[i]))
        b.addWidget(row)
        self.psplit_about = loose(QLabel("", body))
        self.psplit_about.setWordWrap(True)
        b.addWidget(self.psplit_about)
        row = QWidget(body)
        f = Flow(row, gap=4)
        self.psplit_on = QPushButton(SPLIT_ON, row)
        self.psplit_on.setCheckable(True)
        self.psplit_on.setToolTip("The same as the Colours step's \"Split this band\": cut the band in two where "
                                  "the plating's colours and the face's part best, each piece given its own colour.")
        self.psplit_on.clicked.connect(lambda on: self.set_split(self.psplit_band, on))
        f.addWidget(self.psplit_on)
        b.addWidget(row)
        self.psplit_area = QWidget(body)
        a = QVBoxLayout(self.psplit_area)
        a.setContentsMargins(0, 0, 0, 0)
        a.setSpacing(6)
        self.psplit_cut_said = loose(QLabel("", self.psplit_area))
        self.psplit_cut_said.setWordWrap(True)
        a.addWidget(self.psplit_cut_said)
        self.psplit_slider = QSlider(Qt.Horizontal, self.psplit_area)
        self.psplit_slider.setTracking(False)          # moved when let go (or by a key), as the Colours step's
        self.psplit_slider.setPageStep(1)
        self.psplit_slider.setToolTip("Drag to move where the colours are cut. It moves in steps of 8, the only "
                                      "places the server can cut.")
        self.psplit_slider.sliderMoved.connect(lambda v: self._psplit_moving(v * npcsplit.STEP))
        self.psplit_slider.valueChanged.connect(lambda v: self.move_cut(self.psplit_band, 0, v * npcsplit.STEP))
        a.addWidget(self.psplit_slider)
        self.psplit_measured = loose(QLabel("", self.psplit_area))
        self.psplit_measured.setWordWrap(True)
        a.addWidget(self.psplit_measured)
        cards = QWidget(self.psplit_area)
        self.psplit_cards_flow = Flow(cards, gap=6)
        self.psplit_cards = QButtonGroup(self)
        self.psplit_cards.idClicked.connect(lambda k: self.pick_piece(self.psplit_band, k))
        a.addWidget(cards)
        self.psplit_now = loose(QLabel("", self.psplit_area))
        self.psplit_now.setWordWrap(True)
        a.addWidget(self.psplit_now)
        row = QWidget(self.psplit_area)
        f = Flow(row, gap=4)
        self.psplit_again = QPushButton(AGAIN_OWN, row)
        self.psplit_again.clicked.connect(self.psplit_colour_again)
        f.addWidget(self.psplit_again)
        a.addWidget(row)
        self.psplit_grid = AnyPaletteGrid(npcsplit.BANDS[npc.SKIN], self.psplit_area)
        self.psplit_grid.grid.setFixedHeight(230)
        self.psplit_grid.wanted.connect(lambda need: self._want_palettes(need, self.psplit_grid.window))
        self.psplit_grid.chosen.connect(lambda pid: self._palette_chosen(self.psplit_band, pid))
        a.addWidget(self.psplit_grid)
        b.addWidget(self.psplit_area)
        self.psplit_area.hide()

    def pick_split_band(self, part):
        if part != self.psplit_band:
            self.psplit_band = part
            self._fill_plate_split()
        self.pick_band(part)              # the band's own colours shown under the three too

    def _fill_plate_split(self):
        """The Plating step's split, as the band's split stands (the Colours step's own)."""
        part = self.psplit_band
        for i, p in enumerate(npcsplit.ORDER):
            btn = self.psplit_bands.button(i)
            btn.setText(self._part_title(p))
            btn.setChecked(p == part)
        o, n = npcsplit.BANDS[part]
        pieces = self.split.get(part)
        self.psplit_about.setText(SPLIT_ABOUT.format(band=self._part_title(part), first=o, last=o + n - 1))
        self.psplit_on.setChecked(pieces is not None)
        self.psplit_on.setEnabled(True)
        self.psplit_area.setVisible(pieces is not None)
        if not pieces:
            return
        k = min(self.split_picked.get(part, 0), len(pieces) - 1)
        two = len(pieces) == 2
        self.psplit_slider.setVisible(two)
        self.filling = True
        try:
            if two:
                lo, hi = npcsplit.cut_room(pieces, 0)
                self.psplit_slider.setRange(lo // npcsplit.STEP, hi // npcsplit.STEP)
                self.psplit_slider.setValue(pieces[1][0] // npcsplit.STEP)
            # the cards: one per piece, named for what it mostly colours
            if len(self.psplit_cards.buttons()) != len(pieces):
                for btn in self.psplit_cards.buttons():
                    self.psplit_cards.removeButton(btn)
                    self.psplit_cards_flow.removeWidget(btn)
                    btn.hide()
                    btn.deleteLater()
                for i in range(len(pieces)):
                    btn = QPushButton("", self.psplit_cards_flow.parentWidget())
                    btn.setCheckable(True)
                    self.psplit_cards.addButton(btn, i)
                    self.psplit_cards_flow.addWidget(btn)
            m = self.split_measure(part)
            words = npcsplit.mostly(m, pieces)[0] if m else [None] * len(pieces)
            for i, (po, pn, c) in enumerate(pieces):
                btn = self.psplit_cards.button(i)
                name = MOSTLY[words[i]].capitalize() if words[i] else f"Piece {i + 1}"
                btn.setText(f"{name}\ncolours {po}-{po + pn - 1}")
                btn.setToolTip(f"Piece {i + 1} of {len(pieces)}, colours {po}-{po + pn - 1}: "
                               + self.colour_words(c, i) + ". Click it to give it a colour below.")
                btn.setChecked(i == k)
        finally:
            self.filling = False
        self.psplit_cut_said.setText(f"Cut at colour {pieces[1][0]}: {pieces[1][0] - o} + {o + n - pieces[1][0]} "
                                     "colours." if two else SPLIT_MANY.format(n=len(pieces)))
        self.psplit_measured.setText(self.measure_words(part, pieces))
        po, pn, c = pieces[k]
        self.psplit_now.setText(f"Picked: colours {po}-{po + pn - 1}, now " + self.colour_words(c, k) + ".")
        self.psplit_again.setText(AGAIN_OWN if k == 0 else AGAIN_BAND)
        self.psplit_again.setEnabled(bool(c) if k else part in (self.face.get("any") or {}))
        g = self.psplit_grid
        g.set_window((po, pn))
        if g.ids != self.palette_ids:
            g.set_ids(self.palette_ids)
        worn = self.worn()          # a split and clothes together (a look put back, typed rows): its controls rest
        for w in (self.psplit_slider, self.psplit_again, g):
            w.setEnabled(not worn)

    def _psplit_moving(self, at):
        """The cut dragged and not yet let go: the line follows."""
        pieces = self.split.get(self.psplit_band)
        if pieces and len(pieces) == 2:
            self.psplit_measured.setText(self.measure_words(self.psplit_band, npcsplit.move(pieces, 0, at)))

    def psplit_colour_again(self):
        """The piece picked back on its own colour: the race's for the first piece, the band's for another."""
        part = self.psplit_band
        pieces = self.split.get(part)
        if not pieces or self.worn():
            return
        k = min(self.split_picked.get(part, 0), len(pieces) - 1)
        if k:
            self.set_piece_colour(part, k, 0)
        else:
            self.set_source(part, RACE)
