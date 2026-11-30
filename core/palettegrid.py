"""A grid of palette sets, in the Appearance editor's Colours tab, to give a colour range one.

It lives in core, with `rangebar.py` and `favourites.py`, so that a second panel
can use it (a panel may import core and nothing else); it knows no panel. The
rows it shows are handed in (`fill`), made by whoever owns the dat.

A range takes a palette set, never a palette alone: ACE reads the set and takes
the palette at the item's one Shade (core.dat.dress.wear). So the grid lists
sets, each drawn across the whole range it would colour - every colour of a
range up to 192, wider than the grid draws it - at that shade. A set of more than one palette also shows,
beneath, a thin row for each palette in it (up to 12, evenly picked), so what
the set gives as the Shade moves is in view too. Sets of one palette come first
- they give that palette whatever the shade, so two ranges can be blue and
yellow side by side - then the sets whose palette follows the shade. A
palette's id typed in finds the set of that palette alone, if the dat has one.
A set can be starred (the button, or a right click): it shows a star, and
"Favourites" in the drop-down lists the starred sets alone (core/favourites.py).

It sits under the range bar and is always for the range picked there: clicking
a set gives it to that range at once, so sets can be tried one after another.
The rows come from the panel's worker (Worker.strips); this only shows them and
says which set was clicked.

The tab it sits in can be narrow: its tools wrap and its drop-down is cut
short, so the grid is never wider than the tab and scrolled out of view.

`AnyPaletteGrid` is the same grid for single palettes (0x04), every one in the
dat, for the NPC Builder's "Any palette" (a skin, hair or eye palette written on
the weenie, which ACE keeps and sends whatever palette it is). There are 4,521
on a real dat and reading them all is the slow part, so it is handed the
ids alone (core.dat.palettelist.palette_ids) and asks for strips only for the
rows in view (`wanted`), as they scroll into it; the user reads them on its
worker and hands them back (`paint`). Nothing is read or decoded here, and a row
already drawn is never asked for again. Each strip is the palette across the
part's own window - the only colours of it the part ever shows - or, for a split
band's piece, across the piece's colours (`set_window`). Its id can be
found typed in hex or decimal, and palettes have stars of their own
(core.favourites.ANY_PALETTES) with "Favourites only".
"""
from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QVBoxLayout, QWidget)

from core.roomy import Flow, narrow

from core.favourites import ANY_PALETTES, PALETTES, Favourites

STRIP = QSize(160, 34)
NOW = 20                              # the strip at the current shade; the palettes in the set below
FIXED, FOLLOWS, EVERY, FAVOURITES = 0, 1, 2, 3
KINDS = [("Fixed: one palette", "sets of one palette, the same at any shade"),
         ("Follows the shade", "sets whose palette follows the shade"),
         ("Every set", "every colour set in the dat"),
         ("Favourites", "the sets starred")]
PLAIN = Qt.UserRole + 1               # a set's label without its star


def strip_icon(colours, members=()):
    """The colours a set gives a range at the current shade across the width;
    under it, a thin row per palette in the set. Each row is a 1-pixel-high
    image of its colours, scaled: 2,681 icons are made at a time."""
    pm = QPixmap(STRIP)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    rows = [(colours, 0, STRIP.height())]
    if members:
        h = (STRIP.height() - NOW - 1) / len(members)
        rows += [(m, NOW + 1 + k * h, h) for k, m in enumerate(members)]
    for cols, y, h in rows:
        if cols:
            line = QImage(bytes(c for rgb in cols for c in rgb), len(cols), 1, 3 * len(cols), QImage.Format_RGB888)
            p.drawImage(QRectF(0, y, STRIP.width(), max(1.0, h)), line)
    p.end()
    return QIcon(pm)


class PaletteGrid(QWidget):
    chosen = Signal(int)              # a palette set (0x0F)
    shown = Signal()                  # come into view: rows can be asked for now

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []                # (set, palettes in it, palette at the shade, strip, [member strips])
        self.what = QLabel("Pick a range on the bar: its palettes show here")
        self.what.setWordWrap(True)
        # The list's name, in bold: the Colours tab's one list of colour sets.
        self.title = QLabel("Colour sets")
        bold = self.title.font()
        bold.setBold(True)
        self.title.setFont(bold)
        # Short entries the drop-down is wide enough for (it was cut to "Fixed: sets of one pa…");
        # what each lists is in its tooltip.
        self.kind = QComboBox()
        for words, tip in KINDS:
            self.kind.addItem(words)
            self.kind.setItemData(self.kind.count() - 1, tip, Qt.ToolTipRole)
        narrow(self.kind, max(len(words) for words, _t in KINDS))
        self.kind.setToolTip("Which sets are listed: " + "; ".join(f"{w} - {t}" for w, t in KINDS))
        self.kind.currentIndexChanged.connect(self._fill)
        self.find = QLineEdit()
        self.find.setPlaceholderText("A set's or a palette's id (0x0F... or 0x04...)")
        self.find.textChanged.connect(self._fill)
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.IconMode)
        self.grid.setIconSize(STRIP)
        self.grid.setGridSize(QSize(STRIP.width() + 16, STRIP.height() + 38))
        self.grid.setResizeMode(QListWidget.Adjust)
        self.grid.setUniformItemSizes(True)
        self.grid.setMinimumHeight(2 * (STRIP.height() + 38) + 8)
        self.grid.itemClicked.connect(lambda _it: self._take())
        self.grid.currentItemChanged.connect(lambda *_a: self._sync_star())
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._menu)
        self.take = QPushButton("Use this set")
        self.take.clicked.connect(self._take)
        self.favourites = Favourites(PALETTES)
        self.star = QPushButton("\u2605 Favourite")
        self.star.setCheckable(True)
        self.star.setToolTip("Star the set picked, to find it again under Favourites "
                             "(a right click on a set does the same)")
        self.star.setEnabled(False)
        self.star.clicked.connect(lambda _on: self.toggle(self.grid.currentItem()))
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.title)
        v.addWidget(self.what)
        top = Flow()                      # on more lines when the tab is narrow
        top.addWidget(self.kind)
        top.addWidget(self.find)
        top.addWidget(self.take)
        top.addWidget(self.star)
        v.addLayout(top)
        self.tools = top
        v.addWidget(self.grid, 1)

    def showEvent(self, event):
        super().showEvent(event)
        self.shown.emit()

    def browse(self, shade):
        """No range picked: every set across its whole palette, to look through
        and star. A click gives nothing; picking a range on the bar does."""
        self.take.setEnabled(False)
        self.what.setText(f"Every palette set across its whole palette, at shade {shade:.4g}. "
                          "Pick a range on the bar to give it one. Reading the dat's palette sets...")
        self.rows = []
        self.grid.clear()

    def ask(self, first, count, shade):
        self.take.setEnabled(True)
        self.what.setText(f"Palettes for colours {first}-{first + count - 1}, as each set gives them "
                          f"at shade {shade:.4g} - click one to use it. Reading the dat's palette sets...")
        self.rows = []
        self.grid.clear()

    def fill(self, rows):
        self.rows = list(rows)
        self.what.setText(self.what.text().replace(" Reading the dat's palette sets...", "")
                          + f" {len(self.rows):,} sets.")
        self._fill()

    def _fill(self, *_a):
        want = self.find.text().strip().lower().removeprefix("0x")
        kind = self.kind.currentIndex()
        self.grid.clear()
        for sid, size, pid, colours, members in self.rows:
            if kind == FIXED and size != 1 or kind == FOLLOWS and size == 1:
                continue
            if kind == FAVOURITES and sid not in self.favourites:
                continue
            if want and want not in f"{sid:08x}" and want not in f"{pid:08x}":
                continue
            label = f"0x{pid:08X}" if size == 1 else f"0x{sid:08X}\n{size} palettes"
            it = QListWidgetItem(strip_icon(colours, members if size > 1 else ()),
                                 self.favourites.mark(sid, label))
            it.setData(Qt.UserRole, sid)
            it.setData(PLAIN, label)
            it.setToolTip(f"set 0x{sid:08X}: {size} palette{'s' if size != 1 else ''}; "
                          f"at this shade 0x{pid:08X}"
                          + ("" if size == 1 else "\nthe rows beneath: each palette in the set, "
                             "from shade 0 down to shade 1"))
            self.grid.addItem(it)
        self._sync_star()

    def toggle(self, it):
        """Star a set, or take its star away. Listing favourites, an unstarred set
        leaves the grid; otherwise only its label changes, so the grid keeps its place."""
        if it is not None:
            sid = it.data(Qt.UserRole)
            on = self.favourites.toggle(sid)
            if self.kind.currentIndex() == FAVOURITES and not on:
                self._fill()
            else:
                it.setText(self.favourites.mark(sid, it.data(PLAIN)))
        self._sync_star()

    def _sync_star(self):
        it = self.grid.currentItem()
        self.star.setEnabled(it is not None)
        self.star.setChecked(it is not None and it.data(Qt.UserRole) in self.favourites)

    def _menu(self, pos):
        it = self.grid.itemAt(pos)
        if it is None:
            return
        menu = QMenu(self.grid)
        act = menu.addAction("Remove from favourites" if it.data(Qt.UserRole) in self.favourites
                             else "Add to favourites")
        act.triggered.connect(lambda: self.toggle(it))
        menu.popup(self.grid.viewport().mapToGlobal(pos))

    def _take(self):
        it = self.grid.currentItem()
        if it is None:
            return
        self.chosen.emit(it.data(Qt.UserRole))


def palette_matches(pid, text):
    """Whether a palette's id is found by what was typed: "0x..." or anything with a
    letter is part of its hex; digits alone are part of its decimal or its hex."""
    t = text.strip().lower()
    if not t:
        return True
    if t.startswith("0x"):
        return t[2:] in f"{pid:08x}"
    if t.isdigit():
        return t in str(pid) or t in f"{pid:08x}"
    return t in f"{pid:08x}"


class AnyPaletteGrid(PaletteGrid):
    """Every palette in the dat, each a strip across one window of colours (first,
    count); see the module docstring. `chosen` gives a palette's id."""
    wanted = Signal(list)             # palette ids in view whose strips are not here yet

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = tuple(window)
        self.ids = []
        self.strips = {}              # palette id -> [(r, g, b)] across the window ([] when unreadable)
        self.asked = set()            # ids asked for and not yet painted
        self.kept = {}                # another window -> its strips, kept while this one is drawn
        self.items = {}               # palette id -> its row, while listed
        self.blank = strip_icon([])
        self.favourites = Favourites(ANY_PALETTES)
        self.kind.hide()
        self.title.hide()             # the palettes of the dat are not "sets"
        self.take.hide()              # the window it sits in has OK
        self.only = QCheckBox("Favourites only")
        self.only.setToolTip("List only the palettes starred")
        self.only.toggled.connect(self._fill)
        self.tools.addWidget(self.only)
        self.find.setPlaceholderText("Find by id: 0x04001234 or 67113524")
        self.star.setToolTip("Star the palette picked, to find it again with \"Favourites only\" "
                             "(a right click on a palette does the same)")
        self.what.setText("Reading the dat's palettes...")
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.setInterval(40)
        self.later.timeout.connect(self.ask_visible)
        self.grid.verticalScrollBar().valueChanged.connect(lambda _v: self.later.start())

    def set_ids(self, ids):
        self.ids = list(ids)
        first, count = self.window
        self.what.setText(f"{len(self.ids):,} palettes, each drawn across colours {first}-{first + count - 1}, "
                          "the only ones of it this part shows.")
        self._fill()

    def set_window(self, window):
        """Draw the palettes across another window of colours (a split band's piece):
        the strips read for each window are kept, so going back draws them at once."""
        window = tuple(window)
        if window == self.window:
            return
        self.kept[self.window] = self.strips
        self.window = window
        self.strips = self.kept.pop(window, {})
        self.asked = set()
        self.set_ids(self.ids)

    def _fill(self, *_a):
        want = self.find.text()
        only = self.only.isChecked()
        self.grid.clear()
        self.items = {}
        cell = self.grid.gridSize()
        for pid in self.ids:
            if only and pid not in self.favourites or not palette_matches(pid, want):
                continue
            label = f"0x{pid:08X}"
            strip = self.strips.get(pid)
            it = QListWidgetItem(strip_icon(strip) if strip else self.blank, self.favourites.mark(pid, label))
            it.setData(Qt.UserRole, pid)
            it.setData(PLAIN, label)
            it.setSizeHint(cell)      # every row the same size: nothing is measured
            it.setToolTip(f"palette 0x{pid:08X} ({pid})")
            self.grid.addItem(it)
            self.items[pid] = it
        self._sync_star()
        self.later.start()

    def toggle(self, it):
        if it is not None:
            pid = it.data(Qt.UserRole)
            on = self.favourites.toggle(pid)
            if self.only.isChecked() and not on:
                self._fill()
            else:
                it.setText(self.favourites.mark(pid, it.data(PLAIN)))
        self._sync_star()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.later.start()

    def visible(self):
        """The ids of the rows in view. Rows are laid out in order, a row's top never
        above the one before it, so the first and last in view are found by halving.
        (Qt lays rows just put in out when one's place is asked, so this is right at
        once, before any event.)"""
        n = self.grid.count()
        if not n:
            return []
        height = self.grid.viewport().height()

        def first(pred):
            lo, hi = 0, n
            while lo < hi:
                mid = (lo + hi) // 2
                if pred(self.grid.visualItemRect(self.grid.item(mid))):
                    hi = mid
                else:
                    lo = mid + 1
            return lo
        a = first(lambda r: r.bottom() >= 0)
        b = first(lambda r: r.top() > height)
        return [self.grid.item(i).data(Qt.UserRole) for i in range(a, b)]

    def ask_visible(self):
        ids = self.visible()
        need = [p for p in ids if p not in self.strips and p not in self.asked]
        if need:
            self.asked.update(need)
            self.wanted.emit(need)

    def paint(self, window, items):
        """Strips read for `window`: [(palette id, [(r, g, b)] or None, ...)]. Each
        row listed is drawn at once; one not listed now is drawn when it is."""
        if tuple(window) != self.window:
            return
        for row in items:
            pid, strip = row[0], row[1]
            self.strips[pid] = strip or []
            self.asked.discard(pid)
            it = self.items.get(pid)
            if it is not None and strip:
                it.setIcon(strip_icon(strip))
