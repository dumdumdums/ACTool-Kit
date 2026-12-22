"""The icon browser: every texture in the client's portal dat, on demand.

The first version of this panel was wrong in three ways that only a real window
on a real machine showed, and all three are worth stating because they are easy
to reintroduce:

**It decoded while drawing.** `data()` decoded an icon the first time the view
asked to draw it, which put the work on the GUI thread and let the view decide
how much of it happened. Now the model only ever draws what it already has, asks
a worker thread for what it has not, and the answer arrives as a signal.

**Its items had no size until they had a picture.** An item with no decoration
reports almost no size, so every undecoded icon left a hole and dragged its row
out of shape - which looks exactly like a texture format that failed to load.
Every item now reports a fixed size, whether or not there is anything to draw
yet, so the grid is laid out before a single icon is decoded and never moves
afterwards.

**It read 20,684 texture headers on open**, scattered across a 926MB file, before
showing anything. The list now comes from the directory, which costs nothing,
and the sizes and formats fill in behind the window.

What that leaves: opening is a directory walk, the grid appears immediately, and
roughly a screenful of icons is decoded - about thirty more per scroll. Decoded
thumbnails are kept on disk, so a dat opened before shows its icons at once and
the decoding is paid only the first time.

**Where the work happens when the store has them**. The
worker's thread reads the store and turns its bytes into pictures, a screen at a
time for what the grid asks and in batches for the whole store as the dat opens
(`_read_store`, `worker.py`); this thread only fits each to the cell (about 2ms a
batch of 200) and repaints once, and only for rows on screen (`took_many`). The
pictures live here, one set per store and cell size shared by every grid on it
(`pictures_for`), a picture smaller than the cell at its own size (`Centred`).

**What the browser leaves out.** It is for an item's icon, so images that are
only textures, interface pictures, character creation art, font sheets,
splash and loading screens or unused test art - a large share of the dat - are
not in its grid, its dropdown or its "Load all"
(LEFT_OUT). An image any of those share with an item, a spell or anything else
stays. They are still in the dat, the library and the icon sort for any tool
that wants them, and the composer still draws any id typed into it. With no
icon sort there is no telling which they are, so nothing is left out.

**Groups and "what uses this".** Which group an image is in, and what points at
it, is worked out by tools/sort icons.py from the author's 50,000 weenies and the
dat's own tables - the better part of a minute, and it needs his weenie folder.
So the panel never works it out: it reads the `icon sort.json` the tool wrote
(core.dat.iconsort), once, when a dat opens - about 0.14s for the real one - and
everything after that is a lookup. A sort made from a different dat is not used
at all, rather than used wrongly.

**Which dat.** The Folders menu's "Client portal dat" or "Client highres dat"
(`core/places.py`, the `places` service); a "Portal" / "Highres" drop-down in the top
row, remembered, picks which (Highres is disabled, its tooltip naming the Folders entry,
while no highres dat is set or found). The panel opens the one picked when first shown (the one set, else
one found in a client install) and opens it again whenever it changes there, as its
own "Open dat…" button did before. The
top line names the dat open, not its path, so a long path cannot set how narrow the
panel may be; the whole path is its tooltip. With none, it says which Folders entry
sets one. A dat that will not open is said in the status line, with no dialog.
"""
import json
import os
import time
import weakref

from PySide6.QtCore import (QAbstractListModel, QBuffer, QByteArray, QIODevice, QMetaObject, QModelIndex,
                            QSize, Qt, QThread, QTimer, Signal)
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QListView, QMessageBox,
                               QPlainTextEdit, QPushButton, QSizePolicy,
                               QStackedWidget, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget)

from core import places as places_mod
from core import gcwindow
from core import safewrite, settings, theme
from core.prompts import warn
from core.fileact import FileRow
from core import rightclick
from core.roomy import enable_row
from core.dat import iconcats, iconsort, previews as previews_mod, texture
from core.dat.container import DatError
from core.dat.library import BAD_FORMAT, Library

from .compose import Composer
from .groupbox import GroupBox
from .images import image_for
from .worker import Decoder

K = "panel.icons."
# on a weenie's tab (`ontab.py`): the right pane's two headings, as underlined words (a weenie tab's)
LAYERS, DETAILS = "Layers", "Details"
WORDS_SIZE = 0.92              # the headings' words against the pane's (a weenie tab's Inspector and References)
# the status line's words that count work under way: on a tab, not said to the status bar and Activity
PROGRESS, READING = "loading every icon:", "  -  reading formats, "

CELL_SIZES = (32, 48, 64, 96)

# Groups the browser does not show: an image whose every role is one of these
# is left out of the grid (see the docstring). Still in the dat for other tools.
LEFT_OUT = iconcats.NOT_ICONS

# How far beyond the visible rows to decode, so a short scroll finds them ready.
AHEAD = 60


def placeholder(size):
    """What an icon looks like before it has been decoded: a quiet outline.

    Drawing nothing would be worse than it sounds - an empty cell reads as a
    broken texture, and a grid of them reads as a broken program.
    """
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    pen = QPen(QColor(theme.DIM))
    pen.setWidth(1)
    painter.setPen(pen)
    painter.setOpacity(0.35)
    inset = max(3, size // 6)
    painter.drawRoundedRect(inset, inset, size - 2 * inset, size - 2 * inset,
                            3, 3)
    painter.end()
    return pix


# on a weenie's tab and on the tab of its own (step 11, piece 2): the two picture saves are rows of File ▸
# Export ▸ under a small heading, lit while the Icon Editor is shown and has something to save (the words
# the coordinator's); they leave the icon's right click
EXPORT_HEADING = "Icon Editor"
SEARCH_HINT = "Name, id, format or size"
SEARCH_TIP = ("An id in hex or decimal, a format such as DXT5, a size such as 32x32, "
              "or a name: a weenie, spell, skill or cursor")
RESULT_PNG, PICKED_PNG = "The result as a PNG\u2026", "The picked icon as a PNG\u2026"
RESULT_TIP = "Write the result shown in Layers, at the size the game draws it, to a .png file you choose"
NO_RESULT = "Nothing to save: put an icon in Layers first"
PICKED_TIP = "Write the icon picked in the grid to a .png file you choose"
PICKED_MANY_TIP = "Write the {n} icons picked in the grid to .png files in a folder you choose"
NO_PICKED = "Nothing to save: pick an icon in the grid first"

class Pictures(dict):
    """id -> QPixmap fitted to the cell: what a grid draws. A dict that can be weakly held."""


# Every Icon Editor on one dat's store, at one cell size, draws from one Pictures: the
# whole panel's and each weenie tab's (`ontab.py`) each read the whole store into the grid
# when the dat opens, and kept apart that was a copy each, some
# 50MB a copy for his store. Held only by the models using it: when the last lets go
# (another dat, another cell size, closed), it goes.
_SHARED = weakref.WeakValueDictionary()


def pictures_for(key, cell):
    """The pictures every grid on store `key` at `cell` shares; with no key, a set of its own."""
    if key is None:
        return Pictures()
    got = _SHARED.get((key, cell))
    if got is None:
        got = Pictures()
        _SHARED[(key, cell)] = got
    return got


class Centred(QStyledItemDelegate):
    """Draws each picture centred in a cell-sized square, at its own size.

    The model keeps a picture smaller than the cell at its own size (`IconModel._fit`).
    Left to itself the delegate lays a decoration out at the picture's size, at the
    top of the item; told the cell is its size, it centres the picture in it, as the
    padded square the model used to keep did.
    """

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.decorationSize = self.parent().iconSize()


class IconModel(QAbstractListModel):
    """The icon list. Draws what it has; never decodes anything itself."""

    wants = Signal(list)                     # ids the grid would like decoded
    wants_all = Signal(list)                 # ids to fill in the background

    def __init__(self, parent=None):
        super().__init__(parent)
        self.library = None
        self.rows = []
        self.cell = 48
        self.show_labels = False
        # One picture per icon, already fitted to the cell, kept for as long as
        # the dat is open.
        #
        # This used to hold the 96px thumbnail plus a second copy scaled to the
        # cell, and dropped the oldest once there were 1,200. A maximised window
        # asks for about 900 at a time, so 1,200 was barely more than one
        # screen: scroll on and back and every icon was fetched again, and
        # "Load all icons" filled the disk cache but could never fill the grid.
        # The cell-sized picture is all the grid draws - at 32px it is a ninth
        # of the 96px one - so keeping every one of them costs less than the
        # 1,200 thumbnails did per icon, and nothing is dropped.
        #
        # Shared by every grid on the same store at the same cell (`pictures_for`).
        self._key = None                     # the store's folder, once a dat is open
        self._cells = Pictures()             # id -> QPixmap fitted to the cell
        self._placeholder = placeholder(self.cell)
        self.failed = {}                     # id -> why
        self._row_of = {}                    # id -> row, so touched() is not a scan
        self.sort = None                     # an IconSort, when one fits the dat

    # ---- contents ------------------------------------------------------------
    def set_library(self, library, key=None):
        """A dat opened, and `key` the folder of its preview store: the pictures every
        grid on that store shares (`pictures_for`), none of the last dat's."""
        self.beginResetModel()
        self.library = library
        self.rows = list(library.icons) if library else []
        self._reindex()
        self._key = key if library else None
        self._cells = pictures_for(self._key, self.cell)
        self.failed.clear()
        self.endResetModel()

    def let_go(self):
        """The dat closed: this grid holds none of the shared pictures any more."""
        self._key = None
        self._cells = Pictures()

    def forget(self):
        """The store was thrown away (Clear previews): its pictures go from every grid on it."""
        self._cells.clear()

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = list(rows)
        self._reindex()
        self.endResetModel()

    def _reindex(self):
        """Where each id sits, so an arriving thumbnail is a lookup not a search.

        touched() used to walk every row to find the one to repaint. Measured
        over 20,684 rows that is 0.83ms for an id two thirds of the way down
        and 1.25ms at the end, and a screenful on a wide monitor is some nine
        hundred of them - about a second of the GUI thread per screen, growing
        the further down the library you are looking.
        """
        self._row_of = {icon.object_id: row
                        for row, icon in enumerate(self.rows)}

    def icon_at(self, row):
        if 0 <= row < len(self.rows):
            return self.rows[row]
        return None

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    # ---- what the view draws -------------------------------------------------
    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        icon = self.rows[index.row()]
        if role == Qt.DecorationRole:
            return self.drawable(icon.object_id)
        if role == Qt.SizeHintRole:
            # Fixed, and deliberately not dependent on whether there is a
            # picture yet. This is what keeps the rows straight while the icons
            # are still arriving.
            extra = 18 if self.show_labels else 0
            return QSize(self.cell + 12, self.cell + 12 + extra)
        if role == Qt.DisplayRole:
            return icon.label if self.show_labels else None
        if role == Qt.ToolTipRole:
            why = self.failed.get(icon.object_id)
            lines = [f"{icon.label}  ({icon.object_id})",
                     f"{icon.size_text}  {icon.format_name}",
                     f"{icon.stored:,} bytes in the dat"]
            if why:
                lines.append(why)
            if self.sort is not None:
                lines.append(f"group: {self.sort.group(icon.object_id)}")
                used = self.sort.uses(icon.object_id)
                lines.extend(used[:3])
                if len(used) > 3:
                    lines.append(f"... and {len(used) - 3} more")
            return "\n".join(lines)
        if role == Qt.UserRole:
            return icon.object_id
        return None

    def drawable(self, object_id):
        """The pixmap to draw now - never a decode and never a scale.

        It used to scale the thumbnail into the cell here, the first time each
        icon was drawn - inside a paint. That now happens once, as the picture
        arrives, so drawing is a lookup.
        """
        got = self._cells.get(object_id)
        if got is None:
            return self._placeholder
        return got

    def _fit(self, pixmap):
        """Scaled down into the cell when bigger; a smaller one is kept at its own size.

        It used to be padded to a cell-sized square here, so the grid would draw
        every item alike. A 32px icon in a 48px cell then held 9KB where it needs
        4KB, and in a 96px cell 36KB: the whole store in the grid at 96px would
        have been some 450MB. The grid's delegate (`Centred`) centres each picture
        in its cell instead, which draws the same pixels.
        """
        if pixmap.width() > self.cell or pixmap.height() > self.cell:
            pixmap = pixmap.scaled(self.cell, self.cell, Qt.KeepAspectRatio,
                                   Qt.SmoothTransformation)
        return pixmap

    # ---- what the worker hands back ------------------------------------------
    def took(self, object_id, image):
        """A decoded thumbnail has arrived."""
        if image is None or image.isNull():
            return
        self.failed.pop(object_id, None)
        # Fitted to the cell on the way in, and the thumbnail let go: nothing
        # holds the 96px image once this returns.
        self._cells[object_id] = self._fit(QPixmap.fromImage(image))
        self.touched(object_id)

    def took_many(self, pairs, shown=None):
        """Pictures read from the store, a screen or a batch at a time: one repaint.

        Each `took` is its own dataChanged, and a screen of them was a screen of
        repaints - the grid drawing itself icon by icon at every start. Here every
        picture is fitted first and the rows they sit in are told once, as one
        span, which the view takes as one update of what it shows.

        `shown`, the first and last row on screen, narrows that span to them, and
        a batch with none on screen is told nothing: the grid draws what this
        holds whenever it draws, so a row off screen needs no word, and an icon
        grid answering for a span re-measures every row in it - for a batch of
        the whole store in the background, most of the window thread's time.
        """
        rows = []
        for object_id, image in pairs:
            if image is None or image.isNull():
                continue
            self.failed.pop(object_id, None)
            self._cells[object_id] = self._fit(QPixmap.fromImage(image))
            row = self._row_of.get(object_id)
            if row is not None and (shown is None or shown[0] <= row <= shown[1]):
                rows.append(row)
        if rows:
            self.dataChanged.emit(self.index(min(rows), 0), self.index(max(rows), 0),
                                  [Qt.DecorationRole, Qt.ToolTipRole])

    def missed(self, object_id, why):
        self.failed[object_id] = why
        self.touched(object_id)

    def touched(self, object_id):
        """Repaint one row, if it is on screen."""
        row = self._row_of.get(object_id)
        if row is None:
            return
        at = self.index(row, 0)
        self.dataChanged.emit(at, at, [Qt.DecorationRole, Qt.ToolTipRole])

    def has(self, object_id):
        return object_id in self._cells or object_id in self.failed

    def set_cell(self, size):
        """Change the cell size. Returns the ids that had a picture and need it again.

        The pictures are fitted to the old size and the thumbnails they came
        from are gone, so they are let go here and the caller asks for them
        again - from the disk cache, which is quick, so a grid that had been
        filled is filled again rather than left to come back a screen at a time.
        Those another grid on the same store already holds at the new size are
        not asked for.
        """
        if size == self.cell:
            return []
        loaded = list(self._cells)
        self.beginResetModel()
        self.cell = size
        self._cells = pictures_for(self._key, size)
        self._placeholder = placeholder(size)
        self.endResetModel()
        return [i for i in loaded if i not in self._cells]

    def refresh_headers(self):
        """Sizes and formats have arrived; the tooltips and labels can say so."""
        if self.rows:
            self.dataChanged.emit(self.index(0, 0),
                                  self.index(len(self.rows) - 1, 0),
                                  [Qt.ToolTipRole])


class Preview(QFrame):
    """The selected icon, drawn as large as it will go without blurring."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumSize(180, 180)
        self._label = QLabel("", self)
        self._label.setAlignment(Qt.AlignCenter)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self._label)
        self._pixmap = None

    def show_pixmap(self, pixmap):
        self._pixmap = pixmap
        self._redraw()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._redraw()

    def _redraw(self):
        if self._pixmap is None:
            self._label.setText("nothing selected")
            self._label.setPixmap(QPixmap())
            return
        room = min(self._label.width(), self._label.height())
        src = max(self._pixmap.width(), self._pixmap.height()) or 1
        if room <= 0:
            return
        # Scale by whole numbers while it fits, so a 32x32 icon stays crisp
        # rather than being smoothed into mush at 3.4x.
        times = max(1, room // src)
        shown = self._pixmap.scaled(self._pixmap.width() * times,
                                    self._pixmap.height() * times,
                                    Qt.KeepAspectRatio, Qt.FastTransformation)
        if shown.width() > room or shown.height() > room:
            shown = self._pixmap.scaled(room, room, Qt.KeepAspectRatio,
                                        Qt.SmoothTransformation)
        self._label.setText("")
        self._label.setPixmap(shown)


class _Said(QLabel):
    """On a weenie's tab the panel has no status line in the pane: what it would write there is
    said to the window's status bar and Activity instead (`IconsPanel._said`). Never shown."""

    def __init__(self, said):
        super().__init__("")
        self._to = said
        self.hide()

    def setText(self, text):
        super().setText(text)
        self._to(text)


class IconsPanel(QWidget):
    """Find the dat, list what is in it, show one at a time."""

    opened = Signal(str)
    alone = False                            # the tab of its own (`icontab.py`): no weenie to read or put on

    def __init__(self, services=None, on_tab="icons", say=None):
        super().__init__()
        self.services = services or {}
        # on a weenie's tab (`ontab.py`): that tab's id, and where the status line's words go
        self.on_tab = on_tab
        self._say = say
        self._reopen = False                 # on a tab: the dat changed while the heading was hidden
        # the dat is the Folders menu's (core/places.py)
        self.places = self.services.get("places") or places_mod.Places()
        self.dat_path = ""
        self.library = None
        self.previews = None
        self.thread = None
        self.decoder = None
        self.scanning = False
        self.building = False
        self.refilling = False               # a quiet fill after a cell change
        self.sort = None                     # the icon sort, if it fits this dat
        self.sort_note = ""                  # why there is none, when there is none
        self.browsable = []                  # the icons the grid may show
        self.left_out = 0                    # how many LEFT_OUT took away
        self._build()
        # Opening a dat happens after the panel is on screen rather than during
        # construction - a panel that throws while being built takes its tab
        # with it.
        self._shut = False            # closed: the dat from last time is not opened after it
        self.places.listen(self._place_changed)
        QTimer.singleShot(0, self._open_remembered)

    # ---- building ------------------------------------------------------------
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        top = QHBoxLayout()
        self.dat_label = QLabel("no dat open" if self.places.get(places_mod.DAT) else places_mod.to_begin())
        self.dat_label.setToolTip("The game client's data file read for models, icons and textures")
        # the dat's name, its path in the tooltip: no path sets the panel's least width
        self.dat_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.dat_label, 1)
        # which of the Folders menu's two dats this browser shows
        self.which = QComboBox()
        self.which.addItem("Portal", places_mod.DAT)
        self.which.addItem("Highres", places_mod.HIGHDAT)
        self.which.setToolTip("Which client dat to browse: the portal dat or client_highres.dat")
        self._choice = str(settings.load_value(K + "which") or places_mod.DAT)
        self._show_which()
        self.which.currentIndexChanged.connect(self._which_changed)
        top.addWidget(self.which)
        outer.addLayout(top)

        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setToolTip(SEARCH_TIP)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._refilter)
        row.addWidget(self.search, 1)
        row.addWidget(QLabel("Group"))
        self.group = GroupBox()
        self.group.setEnabled(False)
        self.group.currentIndexChanged.connect(self._group_changed)
        self.group.folded.connect(self._keep_open_groups)
        row.addWidget(self.group)
        row.addWidget(QLabel("Size"))
        self.cell = QComboBox()
        for n in CELL_SIZES:
            self.cell.addItem(f"{n}px", n)
        want = int(settings.load_value(K + "cell", 48, int) or 48)
        self.cell.setCurrentIndex(CELL_SIZES.index(want) if want in CELL_SIZES else 1)
        self.cell.currentIndexChanged.connect(self._cell_changed)
        row.addWidget(self.cell)
        outer.addLayout(row)

        self.model = IconModel(self)
        self.grid = QListView()
        self.grid.setModel(self.model)
        self.grid.setItemDelegate(Centred(self.grid))
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setUniformItemSizes(True)
        self.grid.setSelectionMode(QListView.ExtendedSelection)
        self.grid.setSpacing(4)
        # Laying 20,684 items out in one go is a visible pause on a slower
        # machine; in batches the window stays live while it happens.
        self.grid.setLayoutMode(QListView.Batched)
        self.grid.setBatchSize(300)
        self.grid.selectionModel().selectionChanged.connect(self._selected)
        self.grid.verticalScrollBar().valueChanged.connect(self._plan)
        outer.addWidget(self.grid, 1)        # the grid fills the middle, the rest is the right pane's

        side = QWidget()
        form = QVBoxLayout(side)
        form.setContentsMargins(10, 0, 0, 0)
        self.preview = Preview()
        form.addWidget(self.preview)
        self.detail = QLabel("")
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail.setWordWrap(True)
        theme.mono(self.detail, 9)
        form.addWidget(self.detail)
        self.used_title = QLabel("Used by")
        form.addWidget(self.used_title)
        self.used = QPlainTextEdit()
        self.used.setReadOnly(True)
        self.used.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.used.setMaximumHeight(160)
        theme.mono(self.used, 9)
        form.addWidget(self.used)

        self.copy_hex = QPushButton("Copy id as hex")
        self.copy_dec = QPushButton("Copy id as decimal")
        for b, fn in ((self.copy_hex, lambda: self._copy(True)),
                      (self.copy_dec, lambda: self._copy(False))):
            b.clicked.connect(fn)
            b.setEnabled(False)
            form.addWidget(b)
        # File ▸ Export ▸'s rows, under a small heading
        self.export_heading = FileRow(EXPORT_HEADING, self, layout=True, heading=True)
        self.export_result = FileRow(RESULT_PNG, self, self._save_result, enabled=False, layout=True)
        self.export_picked = FileRow(PICKED_PNG, self, self._save_picked, enabled=False, layout=True)
        # a right click on an icon: the two copy buttons (core/rightclick.py), on the Details heading beside
        # the grid; the picture saves are File ▸ Export ▸'s (`export_rows`)
        rightclick.attach(self.grid, lambda hit: [rightclick.Row(self.copy_hex, shown=True),
                                                  rightclick.Row(self.copy_dec, shown=True)]
                          if hit is not None else [])
        form.addStretch(1)
        self.build_all = QPushButton("Load all icons")
        self.build_all.setToolTip(
            "Decode every icon once and keep the thumbnails, so the grid never\n"
            "waits again. Around two minutes for a portal dat, and you can carry\n"
            "on using it while it runs.")
        self.build_all.clicked.connect(self._build_all)
        self.build_all.setEnabled(False)
        self.clear_cache = QPushButton("Clear previews")
        self.clear_cache.setToolTip(
            "Throw away the remembered thumbnails and formats for this dat.\n"
            "They are rebuilt as you browse.")
        self.clear_cache.clicked.connect(self._clear_previews)
        self.clear_cache.setEnabled(False)
        self.composer = Composer(self, alone=self.alone)
        self._tab_side(side, form)
        self.status = _Said(self._said)
        self._finish_build()

    def _tab_side(self, details, form):
        """On a weenie's tab: the right pane's part, two headings - Layers (the composer, with
        From this weenie and Put on this weenie at its foot) and Details (the picked image, the
        copy buttons, Used by, and at its foot Load all icons and Clear previews)."""
        foot = QHBoxLayout()
        foot.addWidget(self.build_all)
        foot.addWidget(self.clear_cache)
        form.addLayout(foot)
        self.tab_side = QWidget()
        lay = QVBoxLayout(self.tab_side)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(12)
        self.side_tabs = QStackedWidget()
        self.side_tabs.addWidget(self.composer)
        self.side_tabs.addWidget(details)
        self.side_heads = {}
        for words, page in ((LAYERS, self.composer), (DETAILS, details)):
            b = QToolButton()
            b.setText(words)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
            f = b.font()
            f.setPointSizeF(f.pointSizeF() * WORDS_SIZE)
            b.setFont(f)
            b.clicked.connect(lambda _c=False, p=page: self.side_tabs.setCurrentWidget(p))
            rl.addWidget(b)
            self.side_heads[words] = b
        rl.addStretch(1)
        self.head_row = row
        row.setStyleSheet(theme.words_sheet())
        theme.listen(self._heads_restyle)
        lay.addWidget(row)
        lay.addWidget(self.side_tabs, 1)
        self.side_tabs.currentChanged.connect(lambda _i: self._heads_follow())
        self.side_tabs.setCurrentWidget(self.composer)    # Layers first
        self._heads_follow()
        grid = self.grid                     # a click in the grid fills the layer picked
        grid.selectionModel().currentChanged.connect(self.composer.follow)
        grid.clicked.connect(self.composer.follow)

    def _heads_follow(self):
        shown = self.side_tabs.currentWidget()
        for words, b in self.side_heads.items():
            b.setChecked((shown is self.composer) == (words == LAYERS))

    def _heads_restyle(self):
        if getattr(self, "head_row", None) is not None:
            self.head_row.setStyleSheet(theme.words_sheet())

    def side_heading(self, words):
        """On a tab: show the right pane's heading `words` (Layers or Details). Whether it is there."""
        b = getattr(self, "side_heads", {}).get(words)
        if b is None:
            return False
        b.click()
        return True

    def _said(self, text):
        """On a tab, the status line's words: the window's status bar and Activity (the frame's
        `filemenu.say`), a line said once. A count of work under way is not said: it
        would fill Activity while Load all icons runs."""
        if not text or text == getattr(self, "_last_said", None) or text.startswith(PROGRESS) or READING in text:
            return
        self._last_said = text
        if self._say is not None:
            self._say(text)

    def _finish_build(self):
        # One timer for "work out what is on screen and ask for it". Scrolling
        # fires a lot; asking on every pixel would be its own problem.
        self.planner = QTimer(self)
        self.planner.setSingleShot(True)
        self.planner.setInterval(40)
        self.planner.timeout.connect(self._ask_for_visible)
        self._apply_cell()

    # ---- opening -------------------------------------------------------------
    def _open_remembered(self):
        """The Folders menu's dat: the one set, or the one the client installed.

        This is posted when the panel is built and runs a moment later, so
        something may already have opened a dat by then. Opening a second one
        over the top throws away a thread, a cache and whatever had been
        decoded - and quietly papered over a bug, because the second open read
        its headers back from the cache the first one had just filled.

        Nor may the panel have been closed by then: opening a dat in a closed
        panel starts a thread nothing will ever stop.
        """
        if self.library is not None or self._shut:
            return
        path = self._wanted()
        if path and self.open(path, quiet=True):
            return
        if not path:
            self.status.setText(places_mod.to_begin())

    def _wanted(self):
        """The path of the dat the drop-down shows: the portal dat, or the highres dat."""
        return self.places.get(self.which.currentData())

    def _show_which(self):
        """Set the drop-down from the remembered choice: "Highres" is there to pick only
        while a highres dat is set or found, and the choice is kept for when it is."""
        high = self.places.get(places_mod.HIGHDAT)
        enable_row(self.which, 1, bool(high))
        self.which.setItemData(1, "" if high else "No highres dat: " + places_mod.hint(places_mod.HIGHDAT),
                               Qt.ToolTipRole)
        was = self.which.blockSignals(True)
        self.which.setCurrentIndex(1 if high and self._choice == places_mod.HIGHDAT else 0)
        self.which.blockSignals(was)

    def _which_changed(self, _index):
        """The drop-down was used: remember it and browse the other dat."""
        self._choice = self.which.currentData()
        settings.save_value(K + "which", self._choice)
        path = self._wanted()
        if path and path != self.dat_path and not self._shut:
            self.open(path, quiet=True)

    def _place_changed(self, key):
        """The Folders menu's dat changed: open it, as "Open dat…" did. On a tab whose heading
        is hidden, once it is shown again (a tab's thread is started only while it is shown)."""
        if key not in (places_mod.DAT, places_mod.HIGHDAT) or self._shut:
            return
        if self.on_tab and not self.isVisible():
            self._reopen = True
            return
        self._show_which()
        path = self._wanted()
        if path and path != self.dat_path:
            self.open(path, quiet=True)
        elif not path:
            self.status.setText("No portal dat: " + places_mod.hint(places_mod.DAT) + ". The one open stays open."
                                if self.library else places_mod.to_begin())

    def open(self, path, quiet=False):
        """Open a dat and list its textures. True if it worked."""
        try:
            library = Library(path)
        except DatError as exc:
            self.status.setText(str(exc))
            if not quiet:
                warn(self, "Not a dat", str(exc))
            return False
        self._stop_thread()
        if self.previews is not None:
            self.previews.close()
        if self.library is not None:
            self.library.close()

        self.previews = previews_mod.Previews(
            os.path.join(settings.cache_dir("dat-previews"),
                         previews_mod.key_for(library.dat)))
        library.previews = self.previews
        library.list_icons()                     # now that the headers are known
        self.library = library
        self.model.set_library(library, self.previews.folder)
        self.composer.dat_changed()
        self._load_sort()
        self.dat_path = path
        self.dat_label.setText("Dat: " + os.path.basename(path))
        self.dat_label.setToolTip(path)
        self.clear_cache.setEnabled(True)
        self.build_all.setEnabled(True)
        self.building = False
        self._start_thread()
        self.search.clear()
        self._refilter()
        self._read_store()
        self.opened.emit(path)
        return True

    def _read_store(self):
        """Every picture the store holds, into the grid in the background.

        On the worker's thread, through the same quiet fill a change of cell size
        uses (`fill`, `refilling`), so nothing is announced and "Load all icons"
        pressed meanwhile joins it. Only what the store holds and the grid may
        show: nothing is decoded, and nothing left out of the browser is held.
        What is on screen is asked for as well and comes first (`_build_step`).
        """
        if self.decoder is None or self.previews is None:
            return
        stored = self.previews.thumbs
        ids = [i.object_id for i in self.browsable
               if i.object_id in stored and not self.model.has(i.object_id)]
        if not ids:
            return
        if not self.building:
            self.refilling = True
        self.model.wants_all.emit(ids)

    # ---- the icon sort --------------------------------------------------------
    def _load_sort(self):
        """Read icon sort.json, and use it only if it was made from this dat."""
        self.sort = None
        self.sort_note = ""
        try:
            got = iconsort.load()
        except iconsort.SortError as exc:
            self.sort_note = f"no groups: {exc}"
        else:
            if got.fits(i.object_id for i in self.library.icons):
                self.sort = got
            else:
                self.sort_note = ("no groups: icon sort.json was made from a "
                                  "different dat")
        self.model.sort = self.sort
        icons = self.library.icons
        if self.sort is not None:
            self.browsable = [i for i in icons
                              if not self.sort.only_in(i.object_id, LEFT_OUT)]
        else:
            self.browsable = list(icons)
        self.left_out = len(icons) - len(self.browsable)
        self._fill_groups()

    def _fill_groups(self):
        """The group chooser: every main group, its subgroups folded under it.

        What was picked last and which groups were open come back from the
        settings; a pick this sort has no entry for is "all groups" and the
        remembered one is left for a sort that has it.
        """
        menu = self.sort.menu() if self.sort is not None else []
        self.group.load(menu, LEFT_OUT, self._remembered_open(), self._remembered_pick())
        self.group.setEnabled(self.sort is not None)
        self.group.setToolTip(self.sort_note or (
            f"from {self.sort.path}, made {self.sort.made}" if self.sort else ""))

    def _remembered_pick(self):
        try:
            got = json.loads(str(settings.load_value(K + "group") or "null"))
        except ValueError:
            return None
        return tuple(got) if isinstance(got, list) and len(got) == 2 else None

    def _remembered_open(self):
        try:
            got = json.loads(str(settings.load_value(K + "groups open") or "[]"))
        except ValueError:
            return []
        return [g for g in got if isinstance(g, str)] if isinstance(got, list) else []

    def _group_changed(self, *_a):
        """A group was picked: remember it, and show its images."""
        choice = self.group.choice()
        settings.save_value(K + "group", json.dumps(list(choice) if choice else None))
        self._refilter()

    def _keep_open_groups(self):
        """A group was folded or unfolded: remember which are open."""
        settings.save_value(K + "groups open", json.dumps(self.group.open_mains()))

    # ---- the worker thread ---------------------------------------------------
    def _start_thread(self):
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.thread = QThread(self)
        self.decoder = Decoder(self.library.share(), self.previews)
        self.decoder.paced = True            # a batch from the store waits for `_thumbs_in` to take the last
        self.decoder.moveToThread(self.thread)
        # Through the panel, not straight to the model, so a picture the last
        # dat's worker had already sent is dropped (`_stale`).
        self.decoder.thumb_ready.connect(self._thumb_in)
        self.decoder.thumbs_ready.connect(self._thumbs_in)
        self.decoder.thumb_failed.connect(self._thumb_missed)
        self.decoder.headers_ready.connect(self._headers_in)
        self.decoder.built.connect(self._build_progress)
        self.decoder.build_done.connect(self._build_finished)
        self.decoder.headers_done.connect(self._headers_done)
        self.decoder.progress.connect(self._header_progress)
        self.model.wants.connect(self.decoder.request)
        self.model.wants_all.connect(self.decoder.fill)
        self.thread.start()
        # Closing the panel stops the thread, but quitting the application does
        # not close its panels: Qt destroys the QThread with the worker still
        # running, which it complains about and which loses whatever thumbnails
        # had not been written out.
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._shutdown, Qt.UniqueConnection)
        if self.library.unknown():
            self.scanning = True
            self._ask_worker("scan_headers")

    def _ask_worker(self, name):
        """Run one of the worker's jobs - in its thread, not in this one.

        Calling `self.decoder.scan_headers()` from here looks like it starts
        background work and does not: a plain call runs in the caller's thread,
        so the header pass ran on the thread drawing the window. Posting to the
        slot is what puts it where it belongs.
        """
        if self.decoder is None:
            return False
        return QMetaObject.invokeMethod(self.decoder, name, Qt.QueuedConnection)

    def _stop_thread(self):
        if self.decoder is not None:
            self.decoder.stop()
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait(4000)
            self.thread = None
        self.decoder = None
        self.scanning = False

    # ---- decoding the whole library on request -------------------------------
    def _build_all(self):
        """Start, or stop, decoding every icon in the dat."""
        if self.decoder is None:
            return
        if self.building:
            self._ask_worker("cancel_build")
            self.build_all.setText("Load all icons")
            self.building = False
            return
        # What the grid does not have yet - not what the disk cache lacks. A
        # dat whose cache is complete still has a grid to fill, and that fill
        # is reads from the cache, not decodes.
        ids = [i.object_id for i in self.browsable
               if not self.model.has(i.object_id)]
        if not ids:
            self.status.setText("every icon in this dat is already loaded")
            return
        self.refilling = False
        self.building = True
        self.build_started = time.monotonic()
        self.build_all.setText("Stop loading")
        self.status.setText(f"loading {len(ids):,} icons - you can keep using "
                            f"this while it runs")
        self.model.wants_all.emit(ids)

    def _stale(self):
        """True for a signal from a worker this panel has already let go of.

        Stopping the thread does not take back what it had already sent: those
        signals are still queued, and arrive after the dat is closed - when
        there is no library for them to land in, which threw - or after
        another dat has opened, when they were written onto its icons (2,999
        of 3,000 got the old dat's sizes in the test). Nothing but the panel
        holds the worker, so letting go of it deletes it, and what it had
        queued then usually arrives with no sender at all - but not always: on
        Windows run (PySide6 6.12) the old worker outlived the panel's hold
        and its batches arrived with it as the sender, writing the first dat's
        sizes onto the second's icons. So the test is that the sender is the
        worker this panel holds now, and nothing else.

        The slots that write onto the library or the grid, or end the scan,
        check it. The progress and build slots already do nothing unless this
        panel is scanning or building, which opening or closing a dat turns off.
        """
        sender = self.sender()
        return sender is None or sender is not self.decoder

    def _thumb_in(self, object_id, image):
        if self._stale():
            return
        self.model.took(object_id, image)

    def _thumbs_in(self, pairs):
        if self._stale():
            return
        try:
            self.model.took_many(pairs, self.shown_rows())
        finally:
            self._ask_worker("taken")        # whatever happened here, the fill is not left waiting

    def shown_rows(self):
        """The first and last row on screen, or None while the grid shows none."""
        rows = self.model.rowCount()
        rect = self.grid.viewport().rect()
        if rect.isEmpty() or not rows or not self.grid.isVisible():
            return (0, -1) if rows else None
        return self.rows_on_screen(rect, rows)

    def _thumb_missed(self, object_id, why):
        if self._stale():
            return
        self.model.missed(object_id, why)

    def _build_progress(self, done, total):
        if not self.building:
            return
        left = max(0, total - done)
        # The time left is worked out from how fast this machine has actually
        # been going, not from a number measured on mine.
        went = time.monotonic() - getattr(self, "build_started", 0)
        eta = ""
        if done > 200 and went > 2 and left:
            per = went / done
            seconds = int(left * per)
            eta = (f", about {seconds // 60} min left" if seconds > 90
                   else f", about {max(1, seconds)}s left")
        self.status.setText(f"loading every icon: {done:,} of {total:,}{eta}"
                            f"  -  you can keep using this while it runs")

    def _build_finished(self, made, failed):
        if self.refilling and not self.building:
            # A quiet refill after a cell-size change: nothing was asked for,
            # so nothing is announced.
            self.refilling = False
            return
        self.building = False
        self.refilling = False
        self.build_all.setText("Load all icons")
        where = (f"  -  {self.previews.bytes_used() / 1e6:.0f} MB on disk"
                 if self.previews else "")
        said = f"{len(self.model._cells):,} icons loaded"
        if made:
            said += f", {made:,} of them decoded for the first time"
        if failed:
            said += f", {failed:,} would not decode"
        self.status.setText(said + where)

    def _headers_in(self, rows):
        """Sizes and formats the worker read, including the ones that would not.

        A failure has to come back too. Without it the panel still thinks those
        textures are waiting to be read, the status line never finishes, and the
        next open scans the whole dat again for them.
        """
        if self._stale():
            return
        for oid, w, h, fmt, pal in rows:
            icon = self.library.get(oid)
            if icon is None or icon.tried:
                continue
            if fmt == BAD_FORMAT:
                icon.bad = True
                self.library.unreadable.append((oid, "its header would not parse"))
                continue
            icon.width, icon.height, icon.fmt = w, h, fmt
            icon.palette_id = pal or None

    def _header_progress(self, done, total):
        if self.scanning and done < total:
            self.status.setText(f"{total:,} textures  -  reading formats, "
                                f"{done:,} of {total:,}")

    def _headers_done(self, left):
        if self._stale():
            return
        self._formats_read()

    def _formats_read(self):
        """Every format is known: say so, and filter again, since a format or
        size search can now be complete. The icon that was current stays so."""
        self.scanning = False
        self.model.refresh_headers()
        self._refilter(keep_selection=True)

    # ---- asking for what is on screen ---------------------------------------
    def _plan(self, *_a):
        self.planner.start()

    def _ask_for_visible(self):
        if not self.library or not self.decoder:
            return
        if self.on_tab and not self.grid.isVisible():
            return                           # a tab's thread is asked only while its heading is shown
        ids = self.visible_ids()
        if ids:
            self.model.wants.emit(ids)

    def visible_ids(self, ahead=AHEAD):
        """The ids on screen that have no picture yet, nearest first."""
        rows = self.model.rowCount()
        rect = self.grid.viewport().rect()
        if rect.isEmpty() or not rows:
            return []
        start, end = self.rows_on_screen(rect, rows)
        end = min(end + ahead, rows - 1)
        want = []
        for row in range(start, end + 1):
            icon = self.model.icon_at(row)
            if icon is not None and not self.model.has(icon.object_id):
                want.append(icon.object_id)
        return want

    def rows_on_screen(self, rect, rows):
        """The first and last row the viewport is showing.

        Arithmetic over the grid's own cell size and scroll offset, with no
        indexAt() anywhere. indexAt() answers from the items the view has laid
        out, and in IconMode that happens in batches, so it is wrong or absent
        exactly when a freshly opened dat needs this most. The vertical
        scrollbar is in pixels here, so the first line on screen is a division.

        What this replaces probed indexAt() at two viewport corners, and
        neither corner is ever inside an item. The first cell starts a few
        pixels in, so the top-left lands in the margin; a column count that
        does not divide the viewport leaves a dead strip down the right-hand
        edge, so the bottom-right lands in empty space. Both came back invalid
        at every window size and every scroll position, and the fallback behind
        them asked for row 0 and a fixed 200 rows. A maximised window showing
        840 cells decoded 261 of them, and because the start was pinned to 0,
        scrolling then asked only for rows already in hand - so nothing below
        the fold ever arrived.
        """
        step = self.grid.gridSize()
        across = max(1, step.width())
        down = max(1, step.height())
        per_line = max(1, rect.width() // across)
        # One line more than fits whole, because a part-row at the bottom edge
        # is on screen and wants its pictures like any other.
        lines = rect.height() // down + 1
        first_line = max(0, self.grid.verticalScrollBar().value()) // down
        start = min(first_line * per_line, max(0, rows - 1))
        return start, min(start + per_line * lines - 1, rows - 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._plan()

    def showEvent(self, event):
        super().showEvent(event)
        if self._reopen:
            self._reopen = False
            self._place_changed(places_mod.DAT)
        self._plan()

    # ---- filtering and selection --------------------------------------------
    def _refilter(self, *_a, keep_selection=False):
        if not self.library:
            self.model.set_rows([])
            self.status.setText("")
            return
        text = self.search.text()
        shown = {i.object_id for i in self.browsable}
        rows = [i for i in self.library.matching(text) if i.object_id in shown]
        if self.sort is not None and text.strip():
            # A name finds what the id and format search cannot: "scarab",
            # "flame bolt", "UICURSOR". Kept in the dat's own order.
            named = self.sort.named(text)
            if named:
                have = {i.object_id for i in rows}
                rows = [i for i in self.browsable
                        if i.object_id in have or i.object_id in named]
        choice = self.group.choice()
        if self.sort is not None and choice:
            main, sub = choice
            rows = [i for i in rows if self.sort.in_choice(i.object_id, main, sub)]
        was = self.current()
        self.model.set_rows(rows)             # a reset: the grid forgets which icon was current
        self.say(len(rows))
        # The panel moves the grid's current icon here, not the user: the composer
        # must not take it for a click. The format scan ends in one of these,
        # seconds after the dat opens, and used to write the first icon (0x06000133)
        # into the Icon box over the layers "Edit Icon" had just loaded.
        self.composer.following = False
        try:
            if rows and not keep_selection:
                self.grid.setCurrentIndex(self.model.index(0, 0))
            elif was is not None and was.object_id in self.model._row_of:
                # kept: the same icon is current again, wherever it now sits.
                self.grid.setCurrentIndex(self.model.index(self.model._row_of[was.object_id], 0))
        finally:
            self.composer.following = True
        self._plan()

    def say(self, shown):
        total = len(self.browsable)
        if self.left_out:
            # the count is of icons shown; what was left out follows after a semicolon
            text = (f"{shown:,} icons shown" if shown == total
                    else f"{shown:,} of {total:,} icons shown")
            text += (f"; {self.left_out:,} textures, interface pictures, "
                     "character creation art, fonts, splash screens and unused "
                     "art left out")
        else:
            text = (f"{shown:,} textures" if shown == total
                    else f"{shown:,} of {total:,} textures")
        if self.scanning:
            text += "  -  still reading formats, so a format or size search is "\
                    "not complete yet"
        if self.library.unreadable:
            text += (f"  -  {len(self.library.unreadable)} headers could not be "
                     f"read; the first is "
                     f"0x{self.library.unreadable[0][0]:08X}")
        if self.model.failed:
            text += f"  -  {len(self.model.failed)} would not decode"
        if self.previews is not None and self.previews.problem:
            text += f"  -  {self.previews.problem}"
        if self.sort_note:
            text += f"  -  {self.sort_note}"
        self.status.setText(text)

    def export_rows(self):
        """File ▸ Export ▸ while this Icon Editor is shown (a weenie's heading or the tab of its own; step
        11, piece 2): the small heading "Icon Editor", then The result as a PNG… and The picked icon as a
        PNG…, each greyed with its reason while there is nothing to save."""
        has = self.composer.image is not None
        self.export_result.setEnabled(has)
        self.export_result.setToolTip(RESULT_TIP if has else NO_RESULT)
        n = len(self.selected_icons()) if self.library else 0
        if n == 0 and self.current() is not None:
            n = 1
        self.export_picked.setEnabled(n > 0 and self.library is not None)
        self.export_picked.setToolTip(PICKED_MANY_TIP.format(n=n) if n > 1 else PICKED_TIP if n else NO_PICKED)
        return (self.export_heading, self.export_result, self.export_picked)

    def _selected(self, *_a):
        icon = self.current()
        for b in (self.copy_hex, self.copy_dec):
            b.setEnabled(icon is not None)
        if icon is None:
            self.preview.show_pixmap(None)
            self.detail.setText("")
            self.used.setPlainText("")
            return
        self.used.setPlainText(self.used_text(icon.object_id))
        # The grid's copy is a thumbnail; the preview pulls the real one out of
        # the dat, which is the only place a full-size texture comes from.
        image = image_for(self.library, icon.object_id) if self.library else None
        full = QPixmap.fromImage(image) if image is not None else None
        self.preview.show_pixmap(full)
        self.detail.setText(self.describe(icon, full))

    def describe(self, icon, pixmap=None):
        """What the detail pane says about one icon."""
        size = icon.size_text
        if icon.is_jpeg and pixmap is not None and not pixmap.isNull():
            size = f"{pixmap.width()}x{pixmap.height()} (from the JPEG)"
        lines = [f"id       {icon.label}",
                 f"decimal  {icon.object_id}",
                 f"size     {size}",
                 f"format   {icon.format_name}",
                 f"stored   {icon.stored:,} bytes"]
        if icon.palette_id:
            lines.append(f"palette  0x{icon.palette_id:08X}")
            if self.library and self.library.palette(icon.palette_id) is None:
                lines.append("         - that palette is missing from this dat")
        elif icon.known and icon.fmt in texture.NEEDS_PALETTE:
            lines.append("palette  named none, which is why it cannot be drawn")
        if pixmap is None or pixmap.isNull():
            lines.append("")
            lines.append("this one would not decode")
        return "\n".join(lines)

    def used_text(self, object_id):
        """What the "Used by" box says about one image."""
        if self.sort is None:
            return self.sort_note or "no icon sort loaded"
        used = self.sort.uses(object_id)
        head = f"group: {self.sort.group(object_id)}"
        if not used:
            return head + "\nnothing in the sort points at this image"
        return "\n".join([head] + used)

    def current(self):
        index = self.grid.currentIndex()
        return self.model.icon_at(index.row()) if index.isValid() else None

    def selected_icons(self):
        rows = sorted({i.row() for i in self.grid.selectionModel().selectedIndexes()})
        return [self.model.icon_at(r) for r in rows if self.model.icon_at(r)]

    # ---- the buttons ---------------------------------------------------------
    def _copy(self, as_hex):
        icon = self.current()
        if not icon:
            return
        text = icon.label if as_hex else str(icon.object_id)
        QGuiApplication.clipboard().setText(text)
        self.status.setText(f"copied {text}")

    def _save_one(self):
        icon = self.current()
        if not icon or not self.library:
            return
        suggest = f"{icon.label}.jpg" if icon.is_jpeg else f"{icon.label}.png"
        folder = settings.load_value(K + "export") or ""
        path, _ = QFileDialog.getSaveFileName(
            self, "Save this icon", os.path.join(folder, suggest),
            "Images (*.png *.jpg)")
        if not path:
            return
        settings.save_value(K + "export", os.path.dirname(path))
        wrote, why = self.write_icon(icon, path)
        self.status.setText(f"wrote {path}" if wrote else why)

    def _save_selected(self):
        icons = self.selected_icons()
        if not icons or not self.library:
            return
        folder = QFileDialog.getExistingDirectory(
            self, f"Save {len(icons)} icons into a folder",
            settings.load_value(K + "export") or "")
        if not folder:
            return
        settings.save_value(K + "export", folder)
        done, failed = 0, []
        for icon in icons:
            name = f"{icon.label}" + (".jpg" if icon.is_jpeg else ".png")
            wrote, why = self.write_icon(icon, os.path.join(folder, name))
            if wrote:
                done += 1
            else:
                failed.append(f"{icon.label}: {why}")
        said = f"wrote {done} icon{'s' if done != 1 else ''} to {folder}"
        if failed:
            said += f"  -  {len(failed)} failed, first: {failed[0]}"
        self.status.setText(said)

    def _save_picked(self):
        """File ▸ Export ▸ The picked icon as a PNG…: the icon picked; with several picked, each into a
        folder (today's two saves in one row; mine)."""
        if len(self.selected_icons()) > 1:
            return self._save_selected()
        return self._save_one()

    def _save_result(self):
        """File ▸ Export ▸ The result as a PNG…: Layers' result, at the size the game draws it."""
        image = self.composer.image
        if image is None:
            return
        first, _bad = self.composer.chosen()
        named = next((first.get(k) for k in ("icon", "underlay", "overlay", "secondary") if first.get(k)), None)
        suggest = f"0x{named:08X} result.png" if named else "Icon result.png"
        folder = settings.load_value(K + "export") or ""
        path, _ = QFileDialog.getSaveFileName(self, "Save the result", os.path.join(folder, suggest),
                                              "Images (*.png)")
        if not path:
            return
        settings.save_value(K + "export", os.path.dirname(path))
        self.status.setText(self.write_result(image, path))

    @staticmethod
    def write_result(image, path):
        """The result to a .png file, the safe way. What it did, in words."""
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        made = image.save(buf, "PNG")
        buf.close()
        if not made:
            return f"could not make a PNG of the result for {path}"
        try:
            safewrite.write_bytes(path, bytes(data))
        except OSError as exc:
            return f"could not write {path} - {exc}"
        return f"wrote {path}"

    def write_icon(self, icon, path):
        """One icon to a file. (True, "") or (False, why).

        A raw JPEG is written as the JPEG it already is rather than re-encoded:
        nothing is gained by decoding and recompressing someone's texture.
        """
        try:
            if icon.is_jpeg:
                data = self.library.jpeg_bytes(icon.object_id)
                if not data:
                    return (False, f"{icon.label} holds no JPEG data")
                blob = bytes(data)
            else:
                blob = self.library.png(icon.object_id)
            safewrite.write_bytes(path, blob)
        except (texture.TextureError, DatError) as exc:
            return (False, str(exc))
        except OSError as exc:
            return (False, f"could not write {path} - {exc}")
        return (True, "")

    def _clear_previews(self):
        if self.previews is None:
            return
        used = self.previews.bytes_used()
        answer = QMessageBox.question(
            self, "Clear previews",
            f"Throw away {used / 1e6:.1f} MB of remembered thumbnails and "
            f"formats for this dat?\n\nThey are rebuilt as you browse.")
        if answer != QMessageBox.Yes:
            return
        self._stop_thread()
        self.building = False
        self.build_all.setText("Load all icons")
        self.previews.clear()
        self.model.forget()
        self.library.list_icons()
        self.model.set_library(self.library, self.previews.folder)
        self._start_thread()
        self._refilter()

    # ---- the grid ------------------------------------------------------------
    def _cell_changed(self):
        settings.save_value(K + "cell", self.cell.currentData())
        self._apply_cell()

    def _apply_cell(self):
        n = self.cell.currentData() or 48
        self.model.show_labels = n >= 96
        loaded = self.model.set_cell(n)
        self.grid.setIconSize(QSize(n, n))
        self.grid.setGridSize(QSize(n + 12, n + 12 + (18 if n >= 96 else 0)))
        self._plan()
        # The pictures were fitted to the old size, so bring back every one the
        # grid had - from the disk cache, in the background. A grid that "Load
        # all icons" had filled stays filled across a change of size.
        if loaded and self.decoder is not None:
            if not self.building:
                self.refilling = True
            self.model.wants_all.emit(loaded)

    def _shutdown(self):
        """Stop the thread and write the previews out. Safe to call twice."""
        self._shut = True
        self._stop_thread()
        if self.previews is not None:
            self.previews.close()
            self.previews = None
        if self.library is not None:
            self.library.close()
            self.library = None
            self.model.let_go()
            self.composer.dat_changed()

    def closeEvent(self, event):
        self._shutdown()
        super().closeEvent(event)
