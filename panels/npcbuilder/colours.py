"""The NPC Builder's Colours step (the Look tab's last): skin, hair and eyes - or a Gear
Knight's Gear Color, Body Style colour and Trim Color - each a box of its own, side by
side, picked and split the way the Gear Knight Creator does it (reference/Gear Knight
Creator v15.html, whose colours are right in game). A click on a box picks its band, and
that band's own part - a split's cards and sliders, the race's swatches, the palette
grid - shows under the three.

**Shown as lines**: a line per colour, each a framed box - its square (a split colour's
pieces side by side, apart), its name, what it colours and is now in plain words, and "More ▾" -
with the band's own part (its pieces' cards, its swatches or palette grid, framed apart) under
the line picked, whose edge is drawn in the highlight. Every piece shows choices as soon as it is picked: the race's
swatches, or the palette grid while any palette is open - "Pick from any palette…" chosen once
opens it for every colour and piece until the race's colours are chosen again (`any_mode`; his,
Nov 24: "one choice to get those palettes open to apply to the ranges, do not default back").
A Gear Knight's colour split from its More is cut where its plating and face part best (below);
the tick that split all three at once is gone. A click
anywhere in a line's row opens its colours as the square does; "More" keeps its own menu, and the pointing hand shows over the row but not over "More"
(`_ClickRow`, `pick_line_row`). The boxes described below are still built for the controls they hold,
which the lines' rows call, and are never shown: what is written for a choice is the same either way (`_fill_lines`,
`line_action`).


**How the Creator does it, and so how this does.** Each band is a box of its own: its
name, a line saying what it colours, and over everything else "Split this band" (the
Creator's "Split indices 0-191 into two ranges"). Under it, where the colour comes from,
as plain buttons - the Creator's "Head heritage", "Gear Knight", "Any palette"; here
"Race's colours" (the race's own swatches, and for hair its shades) and "Any palette"
(every palette in the dat, in a grid on the tab itself, clicked to take it at once).
Split, the band is shown as its pieces, one card each - its colours, drawn, and what
colours it - and the cards are the tabs: the one picked is the one the controls under
them edit. The first piece is the band's own colour (the Creator's lower range, the
palette written as SkinPalette, HairPalette or EyesPalette), edited with the band's own
controls; every other piece (the Creator's upper range) has the same choice of where its
colour comes from, and "Band's colour" (nothing of its own: it shows the first piece's
colours and nothing is written for it) and "Palette set" besides. Each cut is a
slider in steps of 8, as the Creator's boundary is, moved to where the line should fall;
turning a split on cuts the band in two and picks the upper piece: at its middle, the
Creator's starting boundary (skin 96, hair 224, eyes 288), on every race but a Gear
Knight's; on a Gear Knight's, at the cut that best keeps the plating's colours from the
face's (below). Where the Creator splits in
two, this cuts as often as fits: "Cut this piece in two" and "Join to the next
piece".

The Creator's "Head heritage" is here too, as "Race's colours" itself: a Gear Knight
wearing another race's head (the body strip's "Head:", core.npcplating) is offered that
race's colours, the face being that race's (`frace`, `fsex`), under the Gear Knight's
three words.

**The plating and the face**. A Gear
Knight's three bands colour both its plating and its face, so a split is how each gets
its own colours. As the Creator does, the plating and the head the NPC wears are counted
pixel by pixel by the colour each pixel takes (core.npcplating.split_counts: the textures
the 3D view shows, only those drawn through the body's own palette; on the worker, asked once
per look, never while drawing), and for each band (core.npcsplit.measure) the cut that
leaves the least of both on the wrong side is found, and the best of those the server can
cut at (a multiple of 8). Turning the split on cuts there; each card says what its piece
mostly colours ("mostly plating", "mostly the face"), and a line under the cuts says how
much of the plating the face's pieces take and how much of the face the plating's take,
at the cuts as they stand and as a slider is dragged, and where the best cut is. With no
dat, or before the count comes, the cut starts at the middle and the line says why. The
Creator's figures are its own Gear Knight's and heads'; these are the dat open's. The
same split is under the three boxes too: one state (`split`, `split_picked`), shown and edited in
either place.

**The colour coverage bar** (coverage.py; the Creator's bar under its 3D view): over a Gear
Knight's lines, each colour's (or piece's) share of the plating, from that same count - added
up by core.npcsplit.coverage when the lines are filled, never while drawing (`_fill_coverage`).

What is not carried over from the Creator, because it makes no sense here: "Gear Knight"
as a source on other races, and the choice of writing the split as palette rows on the
weenie (decided: the look file alone, core.npcsplit).

What is saved is unchanged: the face's palettes (core.npc.rows), and the split's pieces
(core.npcsplit), each piece's colour a palette (0x04) or a palette set (0x0F); a race
swatch given to a piece is that swatch's own palette.

This is a mixin of the panel (view.NpcBuilder): it holds no state of its own beyond what
`_colours_state` sets, and works on the panel's face, worker and signals.
"""
from types import SimpleNamespace

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDoubleSpinBox, QFrame, QGroupBox, QHBoxLayout, QLabel, QMenu,
                               QMessageBox, QPushButton, QSlider, QToolButton, QVBoxLayout, QWidget)

from core import npc, npcsplit
from core.dat import dress
from core.palettegrid import EVERY, AnyPaletteGrid, PaletteGrid
from core.roomy import Elided, Flow, loose

from .coverage import GREY, CoverageBar, share_words


# a split refused on an NPC wearing its own outfit
SPLIT_OWN_OUTFIT = ("Not split: this NPC wears its own outfit, ClothingBase 0x{cid:08X}, and a split is saved as a "
                    "look file that would take the outfit's place. Its colours are the outfit's.")
SWATCH = 30                       # a colour button's side, in pixels
FACE_CELL = 56                    # the face's eyes, nose and mouth "In these colours"
CARD_W, CARD_H = 200, 18          # a whole band's card strip; a piece's is its share, 56 at least
GRID_H = 230                      # a palette grid's list, scrolling in itself
# each part's colours: the window of the palette it is given (WorldObject_Networking.cs:1010-1027)
WINDOWS = {npc.SKIN: dress.SKIN, npc.HAIR: dress.HAIR, npc.EYECOLOUR: dress.EYES}
TITLES = {npc.SKIN: "Skin", npc.HAIR: "Hair", npc.EYECOLOUR: "Eyes"}
# on a Gear Knight the same three palettes colour its plating: the Gear Knight Creator's words
# for them
GEAR_TITLES = {npc.SKIN: "Gear Color", npc.HAIR: "Body Style colour", npc.EYECOLOUR: "Trim Color"}
ABOUT = {npc.SKIN: "the skin", npc.HAIR: "the hair", npc.EYECOLOUR: "the eyes"}
# the Creator's line under each of its three (its "mini")
GEAR_ABOUT = {npc.SKIN: "Gear Color on the plating, skin on the face",
              npc.HAIR: "the Body Style colour on the plating, hair on the head",
              npc.EYECOLOUR: "the Trim Color on the plating, the iris on the head"}
DID_NAMES = {npc.SKIN: "SkinPalette (DID 17)", npc.HAIR: "HairPalette (DID 15)",
             npc.EYECOLOUR: "EyesPalette (DID 16)"}
# where a colour comes from: the Creator's source buttons
BAND, RACE, ANYP, SETS = "band", "race", "any", "set"
SOURCES = {BAND: "Band's colour", RACE: "Race's colours", ANYP: "Any palette", SETS: "Palette set"}
SOURCE_TIPS = {BAND: "Nothing of its own: this piece shows the band's colour (the first piece's), and nothing "
                     "is written for it.",
               RACE: "The race's own colours, as character creation offers them.",
               ANYP: "Any palette in the dat, not only the race's own. Click one to take it.",
               SETS: "A palette set: the palette in it is picked by \"Shade (for split colours)\"."}
SPLIT = "Split this band"
SPLIT_SHADE = "Shade (for split colours)"
SPLIT_TIP = ("Cut this band's colours into pieces, each with a colour of its own. Saved as a look file of the "
             "NPC's own (the clothing mod's JSON). Off again, the band is whole.")
CUT = "Cut this piece in two"
JOIN, JOIN_BACK = "Join to the next piece", "Join to the piece before"
# GK1: clothes and a look file of its own
# cannot both show. ACE draws a creature from what it wears (Creature_Networking.cs:112-127 lists its worn
# clothing and armour, :141 onwards dresses it) and falls back on its own ClothingBase only when nothing worn
# covers it (:239). So neither is refused: adding clothes to a split NPC, or splitting one that wears
# clothes, asks first, and a yes takes the other away
CLOTHES_ASK = "Clothes will hide this NPC's split colours in game. Remove the split and add the clothes?"
SPLIT_ASK = "Splitting a colour hides this NPC's clothes in game. Remove the clothes and split?"
CLOTHES_ASKED = "The split colours were removed: each band is plain again, as the clothes hide them in game."
SPLIT_ASKED = "The clothes were taken off: the split colours show in game only while it wears no clothing or armour."


# ---- the lines: one line per colour - its square, its name, what it colours and what it is now in
# words, and "More ▾" - in place of the three boxes and the plating split's "Band:" row
LINE_SQ = 40                      # a line's square: its side (a piece's, when the colour is split)
NAMES = {npc.SKIN: "Skin", npc.HAIR: "Hair", npc.EYECOLOUR: "Eyes"}
# on a Gear Knight, its own helm or not, the game's names; a borrowed head's face lines keep Skin, Hair, Eyes
GEAR_NAMES = {npc.SKIN: "Gear Color", npc.HAIR: "Body Style", npc.EYECOLOUR: "Trim Color"}
PLAIN = {npc.SKIN: "the skin", npc.HAIR: "the hair", npc.EYECOLOUR: "the eyes"}   # mine: what each colours
OWN_WORDS, PICK_WORDS, RANDOM_WORDS = "the race's own colour", "your pick", "Random each time it spawns"
M_OWN, M_ANY, M_SET = "Back to the race's own colour", "Pick from any palette…", "Pick a palette set…"
ANY_NOTE = ("Using a palette picked from all palettes, so the race's own colours are not shown here. "
            "More \u25b8 Pick from the race's colours\u2026 goes back to them.")
M_RACE = "Pick from the race's colours…"    # shown in place of M_ANY while any palette is open
GK_CAPTION = "The Gear Knight's own colours"      # mine: beside the head race's, while another race's head is worn
PIECE_GAP = 4                     # between a split colour's pieces in its square
# the borders between the options
LINE_STYLE = "QFrame#colourLine {{ border: {w}px solid palette({c}); border-radius: 4px; }}"
CHOICES_STYLE = "QFrame#colourChoices { border: 1px solid palette(mid); border-radius: 3px; }"
CARD_STYLE = ("QToolButton { border: 1px solid palette(mid); border-radius: 3px; padding: 3px; } "
              "QToolButton:checked { border: 3px solid palette(highlight); padding: 1px; }")
M_SAME, M_RANDOM = "No colour of its own: the same as {name}", RANDOM_WORDS
M_SPLIT, M_JOIN = "Split into two pieces…", "Join back into one"


class _Square(QWidget):
    """A line's colour: one square, or each piece of a split colour side by side; a click
    on a piece picks it (`clicked` gives its place in the line, 0 for a whole colour)."""
    clicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.colours, self.picked = [None], -1
        self.setFixedSize(LINE_SQ, LINE_SQ)
        self.setCursor(Qt.PointingHandCursor)

    def set_colours(self, colours, picked):
        self.colours, self.picked = list(colours) or [None], picked
        self.setFixedSize(LINE_SQ * len(self.colours) + PIECE_GAP * (len(self.colours) - 1), LINE_SQ)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        for i, rgb in enumerate(self.colours):
            r = QRect(i * (LINE_SQ + PIECE_GAP), 0, LINE_SQ, LINE_SQ).adjusted(1, 1, -1, -1)
            p.fillRect(r, QColor(*(rgb or (128, 128, 128))))
            p.setPen(QPen(self.palette().color(QPalette.Highlight), 3) if i == self.picked
                     else QPen(QColor(85, 85, 85), 1))
            p.drawRect(r.adjusted(1, 1, -1, -1) if i == self.picked else r)
        p.end()

    def mousePressEvent(self, event):
        self.clicked.emit(min(len(self.colours) - 1, max(0, int(event.position().x()) // (LINE_SQ + PIECE_GAP))))


class _ClickRow(QWidget):
    """A colour line's row: a click anywhere in it that no control of its own takes (its words,
    the space between) is `clicked`, as a click on the square is. The pointing hand shows over the row except over a control."""
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)


MOSTLY = {npcsplit.PLATING: "mostly plating", npcsplit.FACE: "mostly the face"}
MEASURE_NO_DAT = ("No dat is open, so which colours the plating and the face take is not counted: the cut started at "
                  "the middle.")
MEASURE_WAIT = "Counting which colours the plating and the face take…"
# the colour coverage bar (the Gear Knight Creator's `#bar` and `#barnote`; coverage.py):
COVER_ABOUT = ("How much of the plating each colour paints, counted pixel by pixel from the dat open over the "
               "plating's textures that take the body's colours. Each stretch is as wide as its share; a split "
               "colour is a stretch per piece. Display only: nothing here is saved.")
COVER_NO_DAT = "Colour coverage: no dat is open, so the plating is not counted."
COVER_WAIT = "Colour coverage: counting which colours the plating uses…"
COVER_NONE = "Colour coverage: none of the plating's textures take the body's colours, so no colour here reaches it."
COVER_REST = "Nothing covers"         # the stretch of colours past the eyes' band
MEASURE_NONE = ("The plating or the face has no pixel in these colours that follows them, so there is nothing to "
                "separate here.")


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget() if item is not None else None
        if w is not None:
            w.hide()
            w.deleteLater()


def _swatch(parent, rgb, tip):
    b = QPushButton(parent)
    b.setCheckable(True)
    b.setFixedSize(SWATCH, SWATCH)
    r, g, bl = rgb or (128, 128, 128)
    b.setStyleSheet(f"QPushButton {{ background: rgb({r},{g},{bl}); border: 1px solid #555; }}"
                    f"QPushButton:checked {{ border: 4px solid palette(highlight); }}")
    b.setToolTip(tip)
    return b


def strip_pixmap(colours, width, height):
    """A strip of colours drawn across width x height; grey while not yet read."""
    pm = QPixmap(width, height)
    pm.fill(QColor(128, 128, 128))
    if colours:
        line = QImage(bytes(c for rgb in colours for c in rgb), len(colours), 1, 3 * len(colours),
                      QImage.Format_RGB888)
        p = QPainter(pm)
        p.drawImage(pm.rect(), line)
        p.end()
    return pm


def short_words(c):
    """A piece's colour on its card."""
    if not c:
        return SOURCES[BAND]
    return f"0x{c:08X}" if c >> 24 == 0x04 else f"Set 0x{c:08X}"


class ColoursTab:
    """The Colours step's part of the panel (see the module docstring)."""

    def _colours_state(self):
        self.palette_ids = []      # every palette (0x04) in the dat read, for "Any palette"
        self.any_rgb = {}          # (palette, window) -> its swatch colour, once read
        self.ask_split = lambda text: QMessageBox.question(      # a test puts its own answer here
            self, "Split colours and clothes", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes
        self.split = {}            # {part: [(first colour, colours, palette or set or 0)]}: core.npcsplit
        self.split_picked = {}     # part -> the piece picked (its card)
        self.split_shade = 0.0     # the Shade a split's palette sets are read at
        self.set_members = {}      # {palette set: its palettes}, as the worker reads them
        self.band_rgb = {}         # (palette, band) -> its every colour across the band, for the cards
        self.band_asked = set()
        self.source = {}           # (part, piece or None) -> the source shown, once a source button is clicked
        self.piece_family = {}     # part -> the hair family shown for a piece whose colour is none of them
        self._colours_for = None   # the (race, sex) the sources above are for
        self.split_counts = None   # a Gear Knight's {"plating", "face"} pixels by colour, for `counts_key`
        self.counts_key = None     # the look they are asked for
        self.colour_band = npc.SKIN   # the band whose pieces, swatches or grid show under the three
        # "Pick from any palette…" chosen once: every colour and piece shows the palette grid until the race's
        # colours are chosen again; a run starts on the race's colours
        self.any_mode = False
        self.gk_family = {}        # part -> the hair family shown in the Gear Knight's own colours

    # ---- building ----------------------------------------------------------------------
    def _colours_step(self, frame, lay):
        """The Look tab's Colours step: an Anekshay's colours, or the face's - the eyes, nose
        and mouth in the colours chosen, then the three bands side by side (one over the
        other where the step is too narrow for them), each with where its colour comes from
        and "Split this band"; a Gear Knight's plating and face split under them (plating.py);
        then, for the band picked, its pieces, swatches or palette grid."""
        page = QWidget(frame)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)
        self.colours_page = page
        self._creature_colours(page, outer)
        self.face_colours = QWidget(page)
        outer.addWidget(self.face_colours)
        lay.addWidget(self.colours_page)
        page = self.face_colours
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)
        strip = QWidget(page)
        sf = Flow(strip, gap=8)
        sf.addWidget(QLabel("In these colours:", strip))
        self.face_pics = {}
        for part, word in ((npc.EYES, "Eyes"), (npc.NOSE, "Nose"), (npc.MOUTH, "Mouth")):
            pic = QLabel(strip)
            pic.setFixedSize(FACE_CELL, FACE_CELL)
            pic.setAlignment(Qt.AlignCenter)
            pic.setFrameShape(QFrame.Box)
            pic.setScaledContents(True)
            pic.setToolTip(f"The face's {word.lower()} in the colours chosen.")
            sf.addWidget(pic)
            self.face_pics[part] = pic
        v.addWidget(strip)
        self.colour_titles, self.bands = {}, {}
        self.skin_group, self.hair_group = QButtonGroup(self), QButtonGroup(self)
        self.shade_group, self.eye_group = QButtonGroup(self), QButtonGroup(self)
        self.skin_group.idClicked.connect(lambda i: self._swatch_clicked("skin", i))
        self.hair_group.idClicked.connect(lambda i: self._swatch_clicked("hair", i))
        self.shade_group.idClicked.connect(lambda i: self._swatch_clicked("hair_shade", i))
        self.eye_group.idClicked.connect(lambda i: self._swatch_clicked("eye colour", i))
        heads = QWidget(page)                 # the three bands side by side
        self.band_heads = heads
        hs = QVBoxLayout(heads)               # never shown: the lines are (_lines_step)
        details = QWidget(page)               # the band picked: its pieces, swatches, grids
        dv = QVBoxLayout(details)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(8)
        for part in npcsplit.ORDER:
            self._band_box(hs, heads, dv, details, part)
        v.addWidget(heads)
        self.psplit_box = QWidget(page)       # a Gear Knight's plating and face apart (plating.py)
        pb = QVBoxLayout(self.psplit_box)
        pb.setContentsMargins(0, 0, 0, 0)
        pb.setSpacing(6)
        self._plate_split_box(pb, self.psplit_box)
        v.addWidget(self.psplit_box)
        self.psplit_box.hide()
        v.addWidget(details)
        # what is shown: a line per colour, the band picked's own part under its line (`_fill_lines`);
        # the boxes and the plating split's row above are kept for what they hold, never shown
        heads.hide()
        self._lines_step(page, v)
        shade_row = QWidget(page)
        sf2 = Flow(shade_row)
        sf2.addWidget(QLabel(SPLIT_SHADE, shade_row))
        self.split_shade_box = QDoubleSpinBox(shade_row)
        self.split_shade_box.setRange(0.0, 1.0)
        self.split_shade_box.setDecimals(4)
        self.split_shade_box.setSingleStep(0.05)
        self.split_shade_box.setToolTip("Which palette of each split piece's palette set is used, from 0 to 1 "
                                        "(Shade, float 12). One for every split piece: the server sends one.")
        self.split_shade_box.valueChanged.connect(self.set_split_shade)
        sf2.addWidget(self.split_shade_box)
        v.addWidget(shade_row)
        self.split_shade_row = shade_row
        shade_row.hide()
        self.split_why = loose(QLabel("", page))
        self.split_why.setWordWrap(True)
        v.addWidget(self.split_why)
        self.split_why.hide()

    def _lines_step(self, page, v):
        """The lines: one per colour, each a framed box."""
        box = QWidget(page)
        self.lines_box = box
        lv = QVBoxLayout(box)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(6)
        self.coverage_bar = CoverageBar(box)
        self.coverage_said = Elided(box)
        cover = QWidget(box)
        cv = QVBoxLayout(cover)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(2)
        cv.addWidget(self.coverage_bar)
        cv.addWidget(self.coverage_said)
        lv.addWidget(cover)
        self.coverage_box = cover
        cover.hide()
        self.lines = {}
        for part in npcsplit.ORDER:
            self.lines[part] = self._colour_line(box, lv, part)
        v.insertWidget(v.indexOf(self.split_shade_row) if hasattr(self, "split_shade_row") else v.count(), box)

    def _colour_line(self, parent, lay, part):
        """One colour's line, framed: its square (a split colour's pieces side by side), its
        name, what it colours and is now, and "More ▾"; under it, in a frame of their own, the
        band's own part (its pieces' cards, its swatches or grid) while picked."""
        holder = QFrame(parent)
        holder.setObjectName("colourLine")
        holder.setStyleSheet(LINE_STYLE.format(w=1, c="mid"))
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(6, 6, 6, 6)
        hv.setSpacing(6)
        row = _ClickRow(holder)
        row.clicked.connect(lambda p=part: self.pick_line_row(p))
        rh = QHBoxLayout(row)
        rh.setContentsMargins(0, 0, 0, 0)
        rh.setSpacing(8)
        sq = _Square(row)
        sq.clicked.connect(lambda i, p=part: self.pick_line(p, i))
        rh.addWidget(sq, 0, Qt.AlignTop)
        words = QWidget(row)
        wv = QVBoxLayout(words)
        wv.setContentsMargins(0, 0, 0, 0)
        wv.setSpacing(0)
        name = loose(QLabel("", words))
        said = loose(QLabel("", words))
        said.setWordWrap(True)
        wv.addWidget(name)
        wv.addWidget(said)
        rh.addWidget(words, 1)
        more = QToolButton(row)
        more.setText("More ▾")
        more.setPopupMode(QToolButton.InstantPopup)
        more.setCursor(Qt.ArrowCursor)        # its own menu, not the row's click
        menu = QMenu(more)
        more.setMenu(menu)
        acts = {}
        for key, word in (("own", M_OWN), ("same", M_SAME), ("any", M_ANY), ("race", M_RACE), ("set", M_SET),
                          ("random", M_RANDOM), ("split", M_SPLIT), ("join", M_JOIN)):
            a = QAction(word, menu)
            a.setCheckable(key == "random")
            a.triggered.connect(lambda on=False, k=key, p=part: self.line_action(p, k, on))
            menu.addAction(a)
            acts[key] = a
        menu.reference = acts                 # kept where made (CLAUDE.md, Traps: QAction.menu())
        rh.addWidget(more, 0, Qt.AlignTop)
        hv.addWidget(row)
        slot = QVBoxLayout()
        slot.setContentsMargins(0, 0, 0, 0)
        hv.addLayout(slot)
        lay.addWidget(holder)
        holder.hide()
        return SimpleNamespace(holder=holder, square=sq, name=name, said=said, more=more, menu=menu, acts=acts,
                               slot=slot, pieces=[], picked=False)

    def _band_box(self, heads, heads_parent, details, details_parent, part):
        """One band: its box beside the others - its name, what it colours, "Random feature
        on spawn" and "Split this band", what it is now and where its colour comes from - and,
        shown under the three while the band is picked, the pieces' cards and cuts while
        split and the swatches or grid for its colour."""
        box = QGroupBox(TITLES[part], heads_parent)
        self.colour_titles[part] = box
        v = QVBoxLayout(box)
        v.setSpacing(8)
        about = loose(QLabel("", box))
        about.setWordWrap(True)
        v.addWidget(about)
        top = QWidget(box)
        tf = Flow(top, gap=10)
        tf.addWidget(self._random_box(top, part, "Write nothing for this colour: the server picks it again "
                                      "every time the NPC spawns."))
        btn = QPushButton(SPLIT, top)
        btn.setCheckable(True)
        btn.setToolTip(SPLIT_TIP)
        btn.toggled.connect(lambda on, p=part: self.set_split(p, on))
        tf.addWidget(btn)
        v.addWidget(top)
        # what the piece picked (or the whole band) is now
        now = QWidget(box)
        nh = QHBoxLayout(now)
        nh.setContentsMargins(0, 0, 0, 0)
        now_sw = QLabel(now)
        now_sw.setFixedSize(SWATCH, SWATCH)
        now_words = loose(QLabel("", now))
        now_words.setWordWrap(True)
        nh.addWidget(now_sw)
        nh.addWidget(now_words, 1)
        v.addWidget(now)
        # where its colour comes from: plain buttons, one down at a time
        srcw = QWidget(box)
        sfl = Flow(srcw, gap=4)
        sfl.addWidget(QLabel("Colour from:", srcw))
        src_group = QButtonGroup(box)
        src = {}
        for i, key in enumerate((BAND, RACE, ANYP, SETS)):
            b = QPushButton(SOURCES[key], srcw)
            b.setCheckable(True)
            b.setToolTip(SOURCE_TIPS[key])
            src_group.addButton(b, i)
            sfl.addWidget(b)
            src[key] = b
        src_group.idClicked.connect(lambda i, p=part: self.set_source(p, (BAND, RACE, ANYP, SETS)[i]))
        v.addWidget(srcw)
        v.addStretch(1)
        heads.addWidget(box)
        # the band's own part under the three, shown while it is the band picked
        detail = QFrame(details_parent)        # framed apart from its line
        detail.setObjectName("colourChoices")
        detail.setStyleSheet(CHOICES_STYLE)
        dv = QVBoxLayout(detail)
        dv.setContentsMargins(6, 6, 6, 6)
        dv.setSpacing(8)
        # split: the cards (one per piece, the one picked is the one edited), the cuts, the tools
        area = QWidget(detail)
        av = QVBoxLayout(area)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(6)
        cards = QWidget(area)
        cards.setStyleSheet(CARD_STYLE)
        cards_flow = Flow(cards, gap=6)
        av.addWidget(cards)
        cuts = QWidget(area)
        cuts_lay = QVBoxLayout(cuts)
        cuts_lay.setContentsMargins(0, 0, 0, 0)
        av.addWidget(cuts)
        measured = loose(QLabel("", area))       # a Gear Knight's: how the plating and the face fall at the cuts
        measured.setWordWrap(True)
        av.addWidget(measured)
        measured.hide()
        tools = QWidget(area)
        tl = Flow(tools, gap=6)
        cutb = QPushButton(CUT, tools)
        cutb.setToolTip("Cut the piece picked in two at its middle (in steps of 8); both halves keep its colour. "
                        "Move the new cut with its slider.")
        cutb.clicked.connect(lambda _c=False, p=part: self.cut_picked(p))
        tl.addWidget(cutb)
        join = QPushButton(JOIN, tools)
        join.setToolTip("Take the cut away between the piece picked and the next one (the last piece: the one "
                        "before), keeping the colour of the lower.")
        join.clicked.connect(lambda _c=False, p=part: self.join_picked(p))
        tl.addWidget(join)
        av.addWidget(tools)
        dv.addWidget(area)
        area.hide()
        # the race's swatches
        race = QWidget(detail)
        rv = QVBoxLayout(race)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(6)
        race_cap = QLabel("", race)          # "The Aluvian head's colours" while another race's head is worn
        race_cap.hide()
        rv.addWidget(race_cap)
        if part == npc.SKIN:
            self.skin_box, self.skin_flow = self._swatch_row(rv, race)
        elif part == npc.HAIR:
            self.hair_box, self.hair_flow = self._swatch_row(rv, race, "Colour")
            self.shade_box, self.shade_flow = self._swatch_row(rv, race, "Shade")
        else:
            self.eye_box, self.eye_flow = self._swatch_row(rv, race)
        dv.addWidget(race)
        any_note = QLabel(ANY_NOTE, detail)      # shown in place of the race's swatches while any palette is held
        any_note.setWordWrap(True)
        any_note.hide()
        dv.addWidget(any_note)
        # a Gear Knight wearing another race's head: the Gear Knight's own colours as well
        gk = QWidget(detail)
        gkv = QVBoxLayout(gk)
        gkv.setContentsMargins(0, 0, 0, 0)
        gkv.setSpacing(6)
        gk_cap = QLabel(GK_CAPTION, gk)
        gkv.addWidget(gk_cap)
        gk_rows = {}
        for key, word in (("main", "Colour" if part == npc.HAIR else None),) + \
                ((("shade", "Shade"),) if part == npc.HAIR else ()):
            box_, flow_ = self._swatch_row(gkv, gk, word)
            group = QButtonGroup(gk)
            group.idClicked.connect(lambda i, p=part, k=key: self._gk_clicked(p, k, i))
            gk_rows[key] = (box_, flow_, group)
        dv.addWidget(gk)
        gk.hide()
        # any palette, and palette sets: grids, made when first wanted
        grids = QWidget(detail)
        gv = QVBoxLayout(grids)
        gv.setContentsMargins(0, 0, 0, 0)
        dv.addWidget(grids)
        details.addWidget(detail)
        detail.setVisible(part == self.colour_band)
        self.bands[part] = SimpleNamespace(box=box, about=about, btn=btn, area=area, cards=cards,
                                           cards_flow=cards_flow, card_group=None, cuts=cuts, cuts_lay=cuts_lay,
                                           measured=measured, sliders=[], cut=cutb, join=join, now=now_words, now_sw=now_sw,
                                           src=src, src_group=src_group, srcw=srcw, race=race, grids=grids,
                                           detail=detail, any_grid=None, set_grid=None, set_asked=None,
                                           shown_rows=None, gk=gk, gk_rows=gk_rows, race_cap=race_cap, any_note=any_note,
                                           gk_shown=None)

    def any_grid(self, part):
        """The band's grid of every palette in the dat, made the first time it is wanted."""
        ui = self.bands[part]
        if ui.any_grid is None:
            g = AnyPaletteGrid(WINDOWS[part], ui.grids)
            g.grid.setFixedHeight(GRID_H)
            g.wanted.connect(lambda need, gg=g: self._want_palettes(need, gg.window))
            g.chosen.connect(lambda pid, p=part: self._palette_chosen(p, pid))
            ui.grids.layout().addWidget(g)
            ui.any_grid = g
        return ui.any_grid

    def set_grid(self, part):
        """The band's grid of palette sets, made the first time it is wanted."""
        ui = self.bands[part]
        if ui.set_grid is None:
            g = PaletteGrid(ui.grids)
            g.grid.setFixedHeight(GRID_H)
            g.kind.setCurrentIndex(EVERY)       # every set to start: those that follow the Shade too
            g.take.hide()                       # a click takes it
            g.chosen.connect(lambda sid, p=part: self._palette_chosen(p, sid))
            ui.grids.layout().addWidget(g)
            ui.set_grid = g
        return ui.set_grid

    # ---- what is edited ------------------------------------------------------------------
    def _part_title(self, part):
        titles = GEAR_TITLES if self.race is not None and self.race["id"] == npc.GEARKNIGHT else TITLES
        return titles[part]

    def target(self, part):
        """The piece the band's controls edit: its number, or None for the band's own
        colour (not split, or the first piece picked - the Creator's lower range)."""
        pieces = self.split.get(part)
        if not pieces:
            return None
        k = min(self.split_picked.get(part, 0), len(pieces) - 1)
        return k or None

    def source_of(self, part, t):
        """Where the colour of what is edited comes from: the palette grid while any palette is
        open (`any_mode`), a palette set's grid where one was asked for or the piece has one,
        else the race's swatches - for a piece with no colour of its own too, so every piece
        shows choices as soon as it is picked."""
        got = self.source.get((part, t))
        if t is not None and got in (SETS, RACE):
            return got
        if self.any_mode:
            return ANYP
        if t is not None:
            c = self.split[part][t][2]
            if c and c >> 24 == 0x0F:
                return SETS
        return RACE

    def _checked(self, part, t):
        """For the swatches: (the one checked, the hair family shown) for what is edited."""
        s, f = self.fsex, self.face
        if t is None:
            own = f.get("any") or {}
            if part == npc.SKIN:
                return (None if part in own else f["skin"]), None
            if part == npc.EYECOLOUR:
                return (None if part in own else f["eye colour"]), None
            return ((None, None) if part in own else (f["hair"], f["hair_shade"])), f["hair"]
        c = self.split[part][t][2]
        if part == npc.SKIN:
            return (s["skin"].index(c) if c in s["skin"] else None), None
        if part == npc.EYECOLOUR:
            return (s["eyecolours"].index(c) if c in s["eyecolours"] else None), None
        for fam, ps in enumerate(s["hair"]):
            if c in ps:
                self.piece_family[part] = fam
                return (fam, ps.index(c)), fam
        fam = min(self.piece_family.get(part, 0), max(len(s["hair"]) - 1, 0))
        return (None, None), fam

    # ---- filling -------------------------------------------------------------------------
    def _fill_colours(self):
        """The Anekshay's colours, or the face's boxes (the rest is _fill_split's, which the
        panel calls once the look is worked out)."""
        whose = (self.frace["id"], self.fsex["id"])
        if self._colours_for != whose:         # a new race or sex: its colours start as the race's
            self._colours_for = whose
            self.source, self.piece_family = {}, {}
            self.gk_family = {}
        creature = self._creature()
        self.creature_box.setVisible(creature)
        self.face_colours.setVisible(not creature)
        if creature:
            self._fill_creature_colours()
            return
        gear = self.race["id"] == npc.GEARKNIGHT
        for part, ui in self.bands.items():
            o, n = WINDOWS[part]
            ui.box.setTitle(self._part_title(part))
            ui.about.setText(f"Colours {o}-{o + n - 1}: " + (GEAR_ABOUT if gear else ABOUT)[part] + ".")
            ui.about.setToolTip(f"Written as {DID_NAMES[part]}, the palette over colours {o}-{o + n - 1} of the "
                                "NPC's own.")

    def _fill_rows(self, part, fam):
        """The race's swatches for a part (the hair's shades those of family `fam`),
        made again only when the race, sex or family changes."""
        ui, s = self.bands[part], self.fsex
        key = (self.frace["id"], s["id"], fam)
        if ui.shown_rows == key:
            return
        ui.shown_rows = key
        if part == npc.SKIN:
            rows = [(self.skin_box, self.skin_flow, self.skin_group, s["skin_rgb"], s["skin"], "Skin")]
        elif part == npc.EYECOLOUR:
            rows = [(self.eye_box, self.eye_flow, self.eye_group, s["eye_rgb"], s["eyecolours"], "Eye colour")]
        else:
            rows = [(self.hair_box, self.hair_flow, self.hair_group,
                     [ps[len(ps) // 2] if ps else None for ps in s["hair_rgb"]], s["hair"], "Hair colour"),
                    (self.shade_box, self.shade_flow, self.shade_group,
                     s["hair_rgb"][fam] if s["hair_rgb"] else [], s["hair"][fam] if s["hair"] else [], "Shade")]
        for box, flow, group, rgbs, ids, word in rows:
            _clear(flow)
            for b in group.buttons():
                group.removeButton(b)
            for k, rgb in enumerate(rgbs):
                pid = ids[k]
                tip = (f"{word} {k + 1} of {len(rgbs)}: "
                       + (f"palette set 0x{pid[len(pid) // 2]:08X} and its {len(pid)} shades"
                          if isinstance(pid, list) and pid else f"palette 0x{pid:08X}"
                          if isinstance(pid, int) else ""))
                b = _swatch(box, rgb, tip)
                group.addButton(b, k)
                flow.addWidget(b)

    # ---- a Gear Knight's own colours beside a borrowed head's ----------------
    def _gk_checked(self, part, t):
        """(the one checked, the hair family shown) in the Gear Knight's own colours, for what is
        edited: the palette given by hand, or the piece's, when it is one of them."""
        s = self.sex
        c = (self.face.get("any") or {}).get(part) if t is None else self.split[part][t][2]
        if part == npc.SKIN:
            return (s["skin"].index(c) if c in s["skin"] else None), None
        if part == npc.EYECOLOUR:
            return (s["eyecolours"].index(c) if c in s["eyecolours"] else None), None
        for fam, ps in enumerate(s["hair"]):
            if c and c in ps:
                self.gk_family[part] = fam
                return (fam, ps.index(c)), fam
        return (None, None), min(self.gk_family.get(part, 0), max(len(s["hair"]) - 1, 0))

    def _hand_rgb(self, part, pid):
        """The swatch colour of a palette given by hand: the dat's, once read, else the Gear
        Knight's own where it is one of them (known without the dat)."""
        got = self.any_rgb.get((pid, WINDOWS[part]))
        if got is not None or self.donor() is None:
            return got
        s = self.sex
        if part == npc.SKIN:
            ids, rgbs = s["skin"], s["skin_rgb"]
        elif part == npc.EYECOLOUR:
            ids, rgbs = s["eyecolours"], s["eye_rgb"]
        else:
            for ps, rs in zip(s["hair"], s["hair_rgb"]):
                if pid in ps:
                    return rs[ps.index(pid)]
            return None
        return rgbs[ids.index(pid)] if pid in ids else None

    def _fill_gk(self, part, t):
        """The Gear Knight's own swatches under the borrowed head's (only while a head is
        borrowed), made again only when the sex or the hair family changes."""
        ui, s = self.bands[part], self.sex
        borrowed = self.donor() is not None
        ui.gk.setVisible(borrowed)
        ui.race_cap.setVisible(borrowed)
        if not borrowed:
            return
        ui.race_cap.setText(f"The {self.frace['name']} head's colours")
        checked, fam = self._gk_checked(part, t)
        fam = fam if fam is not None else 0
        key = (id(s), fam)
        if ui.gk_shown != key:
            ui.gk_shown = key
            if part == npc.SKIN:
                rows = {"main": (s["skin_rgb"], s["skin"], "Skin")}
            elif part == npc.EYECOLOUR:
                rows = {"main": (s["eye_rgb"], s["eyecolours"], "Eye colour")}
            else:
                rows = {"main": ([ps[len(ps) // 2] if ps else None for ps in s["hair_rgb"]], s["hair"], "Hair colour"),
                        "shade": (s["hair_rgb"][fam] if s["hair_rgb"] else [],
                                  s["hair"][fam] if s["hair"] else [], "Shade")}
            for name, (rgbs, ids, word) in rows.items():
                box, flow, group = ui.gk_rows[name]
                _clear(flow)
                for b in group.buttons():
                    group.removeButton(b)
                for k, rgb in enumerate(rgbs):
                    pid = ids[k]
                    tip = (f"The Gear Knight's {word.lower()} {k + 1} of {len(rgbs)}: "
                           + (f"palette set 0x{pid[len(pid) // 2]:08X}" if isinstance(pid, list) and pid
                              else f"palette 0x{pid:08X}" if isinstance(pid, int) else ""))
                    b = _swatch(box, rgb, tip)
                    group.addButton(b, k)
                    flow.addWidget(b)
        if part == npc.HAIR:
            self._check(ui.gk_rows["main"][2], checked[0])
            self._check(ui.gk_rows["shade"][2], checked[1])
        else:
            self._check(ui.gk_rows["main"][2], checked)

    def _gk_clicked(self, part, key, k):
        """A swatch of the Gear Knight's own colours clicked while another race's head is worn:
        the palette is given by hand (the same as one picked from any palette, which the dat holds
        for every race), to the whole colour or to the piece picked."""
        if self.filling or self.face is None or self.donor() is None:
            return
        gks, t = self.sex, self.target(part)
        if part == npc.SKIN:
            pid = gks["skin"][k]
        elif part == npc.EYECOLOUR:
            pid = gks["eyecolours"][k]
        else:
            (_f, shade), fam = self._gk_checked(part, t)
            if key == "main":
                self.gk_family[part] = fam = k
                shades = gks["hair"][fam]
                pid = shades[min(shade or 0, len(shades) - 1)]
            else:
                pid = gks["hair"][fam][k]
        if t is None:
            self.set_any_colour(part, pid, open_grid=False)
        else:
            self.set_piece_colour(part, t, pid)

    def _fill_face_pics(self):
        """The Colours step's eyes, nose and mouth: the pictures of the face's own, in its
        colours, as the Face step's grids have them (each comes when the worker sends it)."""
        if self.face is None or self._creature():
            return
        for part, pic in self.face_pics.items():
            got = self.grids[part].picture(self.face[part]) if part not in self.face["random"] else None
            if got is None:
                pic.clear()
                pic.setText("?" if part in self.face["random"] else "")
            else:
                pic.setPixmap(QPixmap.fromImage(got))

    def _fill_split(self):
        """Each band: "Split this band", its cards and cuts while split, and the controls
        for what is edited - the band's own colour or the piece picked."""
        if self.face is None or self._creature():
            return
        own = dict(zip((npc.HAIR, npc.SKIN, npc.EYECOLOUR), npc._palettes(self.fsex, self.face)))
        want = {}                     # band -> palettes whose colours its cards have not had yet
        self.filling = True
        try:
            for part, ui in self.bands.items():
                band = npcsplit.BANDS[part]
                pieces = self.split.get(part)
                ui.btn.setChecked(pieces is not None)
                ui.btn.setEnabled(True)
                ui.btn.setToolTip(SPLIT_TIP)
                ui.area.setVisible(pieces is not None)
                if pieces is not None:
                    k = min(self.split_picked.get(part, 0), len(pieces) - 1)
                    self.split_picked[part] = k
                    for o, n, c in pieces:
                        pid = npcsplit.palette_at(c, self.split_shade, self.set_members) if c else own[part]
                        if pid and (pid, band) not in self.band_rgb and (pid, band) not in self.band_asked:
                            want.setdefault(band, set()).add(pid)
                    self._fill_cards(part, pieces, k, own[part])
                    self._fill_cuts(part, pieces)
                    ui.cut.setEnabled(bool(npcsplit.cuts(pieces[k])))
                    ui.join.setEnabled(len(pieces) > 1)
                    ui.join.setText(JOIN if k + 1 < len(pieces) else JOIN_BACK)
                ui.measured.setVisible(pieces is not None and self._gear_split())
                self._fill_editor(part, own[part])
                ui.detail.setVisible(part == self.colour_band)
            self._fill_lines()
            shade = npcsplit.needs_shade(self.split, self.set_members)
            self.split_shade_row.setVisible(shade)
            self.split_shade_box.setValue(self.split_shade)
        finally:
            self.filling = False
        self._ask_counts()
        for band, need in want.items():
            if self.dat_read:
                self.band_asked.update((p, band) for p in need)
                self._ensure_worker()
                self.want_palettes.emit({"dat": self.dat_read, "ids": sorted(need), "window": band, "full": True})

    def _fill_cards(self, part, pieces, k, own):
        """One card per piece: its colours drawn (its share of the band's width), which
        colours, and its colour in a word; the one picked held down."""
        ui = self.bands[part]
        band = npcsplit.BANDS[part]
        if ui.card_group is None or len(ui.card_group.buttons()) != len(pieces):
            _clear(ui.cards_flow)
            if ui.card_group is not None:
                ui.card_group.deleteLater()
            ui.card_group = QButtonGroup(ui.cards)
            ui.card_group.idClicked.connect(lambda i, p=part: self.pick_piece(p, i))
            for i in range(len(pieces)):
                b = QToolButton(ui.cards)
                b.setCheckable(True)
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                ui.card_group.addButton(b, i)
                ui.cards_flow.addWidget(b)
        m = self.split_measure(part)
        mostly = npcsplit.mostly(m, pieces)[0] if m else [None] * len(pieces)
        for i, (o, n, c) in enumerate(pieces):
            b = ui.card_group.button(i)
            pid = npcsplit.palette_at(c, self.split_shade, self.set_members) if c else own
            full = self.band_rgb.get((pid, band)) if pid else None
            w = max(56, round(CARD_W * n / band[1]))
            b.setIconSize(QSize(w, CARD_H))
            b.setIcon(QIcon(strip_pixmap((full or [])[o - band[0]:o - band[0] + n], w, CARD_H)))
            b.setText(f"{i + 1}: {o}-{o + n - 1}\n" + short_words(c) + (f"\n{MOSTLY[mostly[i]]}" if mostly[i] else ""))
            b.setToolTip(f"Piece {i + 1} of {len(pieces)}, colours {o}-{o + n - 1}: " + self.colour_words(c, i)
                         + ". Click it to change its colour.")
            b.setChecked(i == k)

    def _fill_cuts(self, part, pieces):
        """A slider for each cut, in steps of 8, between the pieces either side of it."""
        ui = self.bands[part]
        if len(ui.sliders) != len(pieces) - 1:
            _clear(ui.cuts_lay)
            ui.sliders = []
            for j in range(len(pieces) - 1):
                row = QWidget(ui.cuts)
                rv = QVBoxLayout(row)
                rv.setContentsMargins(0, 0, 0, 0)
                rv.setSpacing(2)
                said = loose(QLabel("", row))
                said.setWordWrap(True)
                rv.addWidget(said)
                sl = QSlider(Qt.Horizontal, row)
                sl.setTracking(False)          # moved when let go (or by a key), as the Creator's
                sl.setPageStep(1)
                sl.setToolTip("Drag to move where the colours are cut. It moves in steps of 8, the only "
                              "places the server can cut.")
                sl.sliderMoved.connect(lambda v, p=part, jj=j: self._cut_said(p, jj, v * npcsplit.STEP))
                sl.valueChanged.connect(lambda v, p=part, jj=j: self.move_cut(p, jj, v * npcsplit.STEP))
                rv.addWidget(sl)
                ui.cuts_lay.addWidget(row)
                ui.sliders.append((said, sl))
        for j, (said, sl) in enumerate(ui.sliders):
            lo, hi = npcsplit.cut_room(pieces, j)
            sl.setRange(lo // npcsplit.STEP, hi // npcsplit.STEP)
            sl.setValue(pieces[j + 1][0] // npcsplit.STEP)
            self._cut_said(part, j, pieces[j + 1][0])

    def _cut_said(self, part, j, at):
        pieces = self.split.get(part)
        if not pieces or j + 1 >= len(pieces):
            return
        o = pieces[j][0]
        end = pieces[j + 1][0] + pieces[j + 1][1]
        said = self.bands[part].sliders[j][0]
        said.setText(f"Cut between pieces {j + 1} and {j + 2}: at colour {at} ({at - o} + {end - at} colours)")
        if self._gear_split():
            self.bands[part].measured.setText(self.measure_words(part, npcsplit.move(pieces, j, at)))

    # ---- a Gear Knight's band: the plating's colours and the face's ----------------------
    def _gear_split(self):
        from core import npcplating
        return self.face is not None and npcplating.gear(self.race) and not self._creature()

    def _ask_counts(self):
        """Ask the worker to count a Gear Knight's plating and head by colour, once for each
        look (what the 3D view draws)."""
        if not self._gear_split() or not self.dat_read:
            return
        from core import npcplating
        lk = npcplating.look(self.race, self.sex, self.frace, self.fsex, self.face, self.plate_used(),
                             self.plating_swaps())
        parts = [p for p, _m, _b in self.sex.get("plating") or ()]
        key = repr((self.dat_read, lk["setup"], sorted(lk["models"].items()), sorted(lk["textures"].items()),
                    lk["base"], parts))
        if key == self.counts_key:
            return
        self.counts_key = key
        self.split_counts = None
        self._ensure_worker()
        self.want_counts.emit({"dat": self.dat_read, "key": key, "look": lk, "parts": parts})

    def _counted(self, got):
        if got["who"] is not self._worker or got["dat"] != self.dat_read or got["key"] != self.counts_key:
            return                    # a stopped worker's, another dat's, or a look no longer shown
        self.split_counts = {"plating": got["plating"], "face": got["face"]}
        if self.face is not None:
            self._fill_split()
            self._fill_plating()

    def split_measure(self, part):
        """core.npcsplit.measure of a Gear Knight's band, or None (another race, not yet
        counted, or no pixel of the plating or the face in the band)."""
        if not self._gear_split() or self.split_counts is None:
            return None
        return npcsplit.measure(self.split_counts["plating"], self.split_counts["face"], npcsplit.BANDS[part])

    def measure_words(self, part, pieces):
        """The line under a Gear Knight's cuts: how the plating and the face fall at them."""
        m = self.split_measure(part)
        if m is None:
            if not self.dat_read:
                return MEASURE_NO_DAT
            if self.split_counts is None:
                return MEASURE_WAIT
            return MEASURE_NONE
        _w, took_p, took_f = npcsplit.mostly(m, pieces)
        best, reach = m["best"], m["reachable"]
        if not m["apart"]:
            return (f"The plating and the face take the same colours here, so no cut parts them: at these cuts the "
                    f"face's colours take {took_p:.2%} of the plating, and the plating's colours take {took_f:.2%} of "
                    f"the face. Counted over {m['plating']:,} plating and {m['face']:,} face pixels in these "
                    "colours, from the dat open.")
        return (f"At these cuts the face's colours take {took_p:.2%} of the plating, and the plating's colours take "
                f"{took_f:.2%} of the face. The least of both is at colour {best}"
                + (f", where the server cannot cut; the best it can cut at is {reach}." if best != reach else ".")
                + f" Counted over {m['plating']:,} plating and {m['face']:,} face pixels in these colours, from "
                  "the dat open.")

    def _fill_editor(self, part, own):
        """The controls under the cards: what is edited now, where its colour comes from,
        and the swatches or the grid for that."""
        ui = self.bands[part]
        t = self.target(part)
        src = self.source_of(part, t)
        for key, b in ui.src.items():
            b.setVisible(t is not None or key in (RACE, ANYP))
            b.setChecked(key == src)
        checked, fam = self._checked(part, t)
        self._fill_rows(part, fam if fam is not None else 0)
        self._fill_gk(part, t)
        if part == npc.HAIR:
            self._check(self.hair_group, checked[0])
            self._check(self.shade_group, checked[1])
            self.filling = True
        else:
            self._check(self.skin_group if part == npc.SKIN else self.eye_group, checked)
            self.filling = True
        ui.race.setVisible(src == RACE)
        ui.any_note.setVisible(src == ANYP)
        pieces = self.split.get(part)
        window = WINDOWS[part] if t is None else tuple(pieces[t][:2])
        # what it is now, in words, with its swatch
        if t is None:
            pid = (self.face.get("any") or {}).get(part)
            lead = (f"Piece 1 of {len(pieces)}, colours {window[0]}-{pieces[0][0] + pieces[0][1] - 1}, is the band's "
                    "own colour: every piece showing the band's colour follows it. Now " if pieces else "Now ")
            if part in self.face["random"]:
                words = lead + "left to the server: it picks one at each spawn."
            elif pid:
                words = lead + f"palette 0x{pid:08X}, from any palette."
            else:
                words = lead + f"the race's colour, palette 0x{own:08X}." if own else lead + "none."
            rgb = self._hand_rgb(part, pid) if pid else self._race_rgb(part)
            tip = (f"Written as {DID_NAMES[part]}." + (f" Palette 0x{pid:08X} ({pid})." if pid else ""))
        else:
            o, n, c = pieces[t]
            words = f"Piece {t + 1} of {len(pieces)}, colours {o}-{o + n - 1}: {self.colour_words(c, t)}."
            if src != BAND and not c:
                words += " Pick a colour for it below."
            pid = npcsplit.palette_at(c, self.split_shade, self.set_members) if c else own
            full = self.band_rgb.get((pid, WINDOWS[part])) if pid else None
            rgb = full[o - WINDOWS[part][0] + n // 2] if full else None
            tip = "Written into the NPC's look file." if c else "Nothing is written for it."
        ui.now.setText(words)
        ui.now.setToolTip(tip)
        r, g, b = rgb or (128, 128, 128)
        ui.now_sw.setStyleSheet(f"background: rgb({r},{g},{b}); border: 1px solid #555;")
        # the grids: made and filled for the colour picked alone (the others' are hidden under their lines)
        if src == ANYP and part == self.colour_band:
            grid = self.any_grid(part)
            if grid.ids != self.palette_ids:
                grid.set_ids(self.palette_ids)
            if grid.window != window:
                grid.set_window(window)
            cur = (self.face.get("any") or {}).get(part) if t is None else pieces[t][2]
            it = grid.items.get(cur) if cur else None
            if it is not None and grid.grid.currentItem() is not it:
                grid.grid.setCurrentItem(it)
        if src == SETS:
            sets = self.set_grid(part)
            asked = (window, self.split_shade)
            if ui.set_asked != asked:
                ui.set_asked = asked
                sets.ask(window[0], window[1], self.split_shade)
                self._want_sets(window, self.split_shade)
            self._mark_set(part)
        if ui.any_grid is not None:
            ui.any_grid.setVisible(src == ANYP)
        if ui.set_grid is not None:
            ui.set_grid.setVisible(src == SETS)

    def _mark_set(self, part):
        ui, t = self.bands[part], self.target(part)
        if ui.set_grid is None or t is None:
            return
        c = self.split[part][t][2]
        g = ui.set_grid.grid
        it = next((g.item(i) for i in range(g.count()) if g.item(i).data(Qt.UserRole) == c), None)
        if it is not None and g.currentItem() is not it:
            g.setCurrentItem(it)

    def _race_rgb(self, part):
        s, f = self.fsex, self.face
        try:
            if part == npc.SKIN:
                return s["skin_rgb"][f["skin"]]
            if part == npc.EYECOLOUR:
                return s["eye_rgb"][f["eye colour"]]
            return s["hair_rgb"][f["hair"]][f["hair_shade"]]
        except (IndexError, KeyError, TypeError):
            return None

    def colour_words(self, c, k=None):
        """A piece's colour in words."""
        if not c:
            return "the band's own colour" if not k else "the band's colour (nothing written for it)"
        if c >> 24 == 0x04:
            return f"palette 0x{c:08X}"
        got = self.set_members.get(c)
        if got is None:
            return f"palette set 0x{c:08X}"
        pid = npcsplit.palette_at(c, self.split_shade, self.set_members)
        return (f"palette set 0x{c:08X} ({len(got)} palettes; 0x{pid:08X} at the Shade)" if len(got) > 1
                else f"palette set 0x{c:08X} (one palette, 0x{pid:08X})")

    # ---- clicks ----------------------------------------------------------------------------
    def pick_band(self, part):
        """A band picked: its pieces, swatches or grid shown under the three."""
        if part in self.bands and part != self.colour_band:
            self.colour_band = part
            if self.face is not None and not self._creature():
                self._fill_split()

    # ---- the lines -------------------------------------------------------------------------
    def line_name(self, part):
        if self.race is not None and self.race["id"] == npc.GEARKNIGHT:
            return GEAR_NAMES[part]
        return NAMES[part]

    def line_pieces(self, part):
        """The pieces a colour's line shows: all of them, or [None] while it is whole."""
        pieces = self.split.get(part)
        return list(range(len(pieces))) if pieces else [None]

    def _piece_rgb(self, part, k, own):
        """A piece's colour at its middle (k None: the whole colour's), once read."""
        if k is None:
            pid = (self.face.get("any") or {}).get(part)
            return self._hand_rgb(part, pid) if pid else self._race_rgb(part)
        o, n, c = self.split[part][k]
        pid = npcsplit.palette_at(c, self.split_shade, self.set_members) if c else own
        full = self.band_rgb.get((pid, WINDOWS[part])) if pid else None
        return full[o - WINDOWS[part][0] + n // 2] if full else None

    def _state_words(self, part):
        """A line's words for a colour shown alone: whole, or the one piece left after a join
        (the first piece, the colour's own). A line of several pieces says "In N pieces"."""
        if part in self.face["random"]:
            return RANDOM_WORDS
        return PICK_WORDS if part in (self.face.get("any") or {}) else OWN_WORDS

    def _fill_lines(self):
        """Each line as the colours stand: its name, its square, its words, its menu, its
        frame (the picked one's edge in the highlight); the band picked's own part under it."""
        gear = bool(self._gear_split())
        own = dict(zip((npc.HAIR, npc.SKIN, npc.EYECOLOUR), npc._palettes(self.fsex, self.face)))
        home = None
        for part, ln in self.lines.items():
            pieces = self.split.get(part)
            ks = self.line_pieces(part)
            ln.pieces = ks
            ln.holder.setVisible(True)
            name = self.line_name(part)
            k_picked = self.split_picked.get(part, 0) if pieces else None
            here = part == self.colour_band
            ln.square.set_colours([self._piece_rgb(part, k, own[part]) for k in ks],
                                  ks.index(k_picked) if here and len(ks) > 1 else (0 if here else -1))
            if ln.picked != here:
                ln.picked = here
                ln.holder.setStyleSheet(LINE_STYLE.format(w=2, c="highlight") if here
                                        else LINE_STYLE.format(w=1, c="mid"))
            ln.name.setText(f"<b>{name}</b>")
            if len(ks) > 1:
                state = f"In {len(ks)} pieces: click one"
            else:
                state = self._state_words(part)
            plain = "" if gear else PLAIN[part][0].upper() + PLAIN[part][1:] + " · "
            ln.said.setText(plain + (state if plain else state[0].upper() + state[1:]))
            o, n = WINDOWS[part]
            tip = [f"{name}: colours {o}-{o + n - 1}."]
            if pieces:
                for k in ks:
                    po, pn, c = pieces[k]
                    tip.append(f"Piece {k + 1} of {len(pieces)}, colours {po}-{po + pn - 1}: {self.colour_words(c, k)}.")
            else:
                pid = (self.face.get("any") or {}).get(part) or own[part]
                tip.append(f"Written as {DID_NAMES[part]}" + (f": palette 0x{pid:08X}." if pid else "."))
            ln.said.setToolTip("\n".join(tip))
            ln.square.setToolTip("Click to change it here.\n" + "\n".join(tip))
            t = self.target(part) if here else (ks[0] or None)
            a = ln.acts
            a["own"].setVisible(t is None)
            a["own"].setEnabled(part in (self.face.get("any") or {}) or part in self.face["random"])
            a["same"].setVisible(t is not None)
            a["same"].setText(M_SAME.format(name="the first piece"))
            a["same"].setEnabled(t is not None and bool(pieces[t][2]))
            a["any"].setVisible(not self.any_mode)
            a["race"].setVisible(self.source_of(part, t) != RACE)
            a["set"].setVisible(t is not None)
            a["random"].setVisible(not pieces)
            a["random"].setChecked(part in self.face["random"])
            a["random"].setEnabled(npc.can_be_random(self.frace, part))
            a["split"].setEnabled(True)
            a["join"].setVisible(bool(pieces))
            if here:
                home = ln
        ui = self.bands.get(self.colour_band)
        if ui is not None and home is not None and ui.detail.parentWidget() is not home.holder:
            home.slot.addWidget(ui.detail)
        self._fill_coverage(own)

    def _fill_coverage(self, own):
        """The colour coverage bar over a Gear Knight's lines: each colour's (or piece's) share of
        the plating, from the count the worker made for this look (`split_counts`, asked once a
        look; nothing is counted here or while drawing), with its caption; hidden on other races."""
        gear = bool(self._gear_split())
        self.coverage_box.setVisible(gear)
        if not gear:
            return
        counts = self.split_counts["plating"] if self.split_counts is not None else None
        if not self.dat_read or counts is None or not sum(counts.values()):
            said = COVER_NO_DAT if not self.dat_read else COVER_WAIT if counts is None else COVER_NONE
            self.coverage_bar.set_stretches([], said)
            self.coverage_said.setText(said)
            return
        stretches, total = npcsplit.coverage(counts, self.split)
        drawn, listed, per_line = [], [], {}
        for part, k, o, n, px in stretches:
            share = share_words(px, total)
            of = f"{share} of the plating ({px:,} of {total:,} pixels counted)"
            if part is None:
                name = COVER_REST
                rgb = None
                tip = (f"{name}: colours {o} and over, {of}. No colour on this step reaches these: they keep the "
                       "body's own palette (PaletteBase) whatever is picked here.")
            else:
                line = self.line_name(part)
                pieces = self.split.get(part)
                name = line if k is None else f"{line} {k + 1}"
                rgb = self._piece_rgb(part, k, own[part]) or GREY
                now = (self._state_words(part) if k is None else self.colour_words(pieces[k][2], k))
                where = (f"colours {o}-{o + n - 1}" if k is None
                         else f"piece {k + 1} of {len(pieces)}, colours {o}-{o + n - 1}")
                tip = (f"{line}, {where}: {of}. Now {now}." if px else
                       f"{line}, {where}: none of the plating uses these colours, so a change here does not show on "
                       "it.")
                per_line[part] = per_line.get(part, 0) + px
            drawn.append((name, px / total, rgb, tip))
            listed.append(tip)
        self.coverage_bar.set_stretches(drawn, COVER_ABOUT + "\n\n" + "\n".join(listed))
        words = [f"{self.line_name(p)} {share_words(per_line.get(p, 0), total)}" for p in npcsplit.ORDER]
        rest = stretches[-1][4]
        if rest:
            words.append(f"nothing covers {share_words(rest, total)}")
        self.coverage_said.setText("Of the plating: " + " · ".join(words))

    def pick_line(self, part, i):
        """A line's square clicked: its colour (or the piece clicked) picked, its own part under it."""
        ln = self.lines[part]
        if self.face is None or not ln.pieces:
            return
        k = ln.pieces[min(i, len(ln.pieces) - 1)]
        if k is None:
            self.colour_band = part
            self._fill_split()
        else:
            self.pick_piece(part, k)

    def pick_line_row(self, part):
        """A click on a line's row outside its square and "More": the colour's own part opens as the
        square's does, the piece picked on a split colour staying the one picked."""
        if self.face is None or not self.lines[part].pieces:
            return
        self.colour_band = part
        self._fill_split()

    def line_action(self, part, key, on=False):
        """A row of a line's "More ▾": done on the line's colour or the piece picked on it."""
        if self.filling or self.face is None:
            return
        self.colour_band = part
        if key == "own":
            self.set_source(part, RACE)
        elif key == "same":
            self.set_source(part, BAND)
        elif key == "any":
            self.set_source(part, ANYP)
        elif key == "race":
            self.race_colours(part)
        elif key == "set":
            self.set_source(part, SETS)
        elif key == "random":
            self.randoms[part].setChecked(bool(on))
        elif key == "split":
            if part in self.split:
                self.cut_picked(part)
            else:
                self.set_split(part, True)
        elif key == "join":
            if part in self.split and len(self.split[part]) > 1:
                self.join_picked(part)
            else:
                self.set_split(part, False)

    def race_colours(self, part):
        """ "Pick from the race's colours…": any palette closed for every colour, the race's
        swatches shown for what is edited; no colour is changed."""
        if self.filling or self.face is None or self._creature():
            return
        self.any_mode = False
        t = self.target(part)
        if t is not None:
            self.source[(part, t)] = RACE
        self.colour_band = part
        self._fill_split()

    def set_source(self, part, src):
        """A source chosen for what is edited. "Any palette" opens the palette grid for every
        colour and piece (`any_mode`) until "Race's colours" is chosen again, which for the
        band's own colour also takes the race's own back at once; for a piece, "Band's colour"
        takes its colour away at once; "Palette set" shows the piece's set grid. A click in a
        grid or on a swatch gives the colour."""
        if self.filling or self.face is None or self._creature():
            return
        t = self.target(part)
        self.colour_band = part
        if src == ANYP:
            self.any_mode = True
            self.source.pop((part, t), None)
        elif src == RACE:
            self.any_mode = False
            if t is not None:
                self.source[(part, t)] = RACE
            elif part in (self.face.get("any") or {}):
                f = dict(self.face)
                f["any"] = {p: v for p, v in (f.get("any") or {}).items() if p != part}
                self.face = npc.fit(self.frace, self.fsex, f)
                self._refresh_all()
                return
        elif src == SETS:
            self.source[(part, t)] = SETS
        elif src == BAND and t is not None:
            self.source.pop((part, t), None)
            self.set_piece_colour(part, t, 0)
            return
        self._fill_split()

    def _swatch_clicked(self, key, k):
        """A race swatch clicked: the face's colour, or the piece picked given that
        swatch's own palette."""
        if self.filling or self.face is None:
            return
        part = npc.HAIR if key == "hair_shade" else key       # "skin", "hair", "eye colour" are parts
        t = self.target(part)
        if t is None:
            self._colour_clicked(key, k)
            return
        s = self.fsex
        if key == "skin":
            pid = s["skin"][k]
        elif key == "eye colour":
            pid = s["eyecolours"][k]
        else:
            (_fam, shade), fam = self._checked(part, t)
            if key == "hair":
                fam = k
                self.piece_family[part] = k
                ps = s["hair"][fam]
                pid = ps[min(shade or 0, len(ps) - 1)]
            else:
                pid = s["hair"][fam][k]
        self.set_piece_colour(part, t, pid)

    def _colour_clicked(self, key, k):
        if self.filling or self.face is None:
            return
        f = dict(self.face, **{key: k})
        part = npc.HAIR if key == "hair_shade" else key
        # a race swatch takes the place of any palette the colour had (the grid may be closed while it has one)
        f["any"] = {p: v for p, v in (f.get("any") or {}).items() if p != part}
        if key == "hair":
            f["hair_shade"] = 0
        self.face = npc.fit(self.frace, self.fsex, f)
        self._refresh_all()

    def _palette_chosen(self, part, pid):
        """A palette (or a set) clicked in a band's grid: given to what is edited."""
        if self.filling or self.face is None or not pid:
            return
        t = self.target(part)
        if t is None:
            if pid >> 24 == 0x04:
                self.set_any_colour(part, pid)
        else:
            self.set_piece_colour(part, t, pid)

    # ---- any palette ---------------------------------------------------------------------
    def _want_palettes(self, ids, window):
        if self.dat_read and ids:
            self._ensure_worker()
            self.want_palettes.emit({"dat": self.dat_read, "ids": list(ids), "window": tuple(window)})

    def _paletted(self, got):
        if got["who"] is not self._worker or got["dat"] != self.dat_read:
            return                    # a stopped worker's, or another dat's
        if got.get("full"):           # a band's cards: every colour across the band
            for pid, strip, _rgb in got["items"]:
                self.band_rgb[(pid, got["window"])] = strip or []
                self.band_asked.discard((pid, got["window"]))
            if self.face is not None and not self._creature():
                self._fill_split()
            return
        for pid, _strip, rgb in got["items"]:
            if rgb is not None:
                self.any_rgb[(pid, got["window"])] = rgb
        for ui in self.bands.values():
            if ui.any_grid is not None:
                ui.any_grid.paint(got["window"], got["items"])
        self.psplit_grid.paint(got["window"], got["items"])      # the Plating step's (plating.py)
        if self.face is not None and not self._creature():
            self._fill_split()

    def set_any_colour(self, part, pid, open_grid=True):
        """Give a part any palette: it is no longer random, and is written and drawn in
        place of the race's own (core.npc, "Any palette")."""
        f = self.face
        was = self.any_mode
        rnd = set(f["random"]) - {part}
        own = dict(f.get("any") or {})
        own[part] = int(pid)
        self.face = npc.fit(self.frace, self.fsex, dict(f, random=rnd, any=own))
        self.any_mode = True                 # given from any palette: its grid open, the palette marked
        self.colour_band = part
        if not open_grid:
            self.any_mode = was          # the Gear Knight's own colours: the grid is not opened by them
        self._refresh_all()

    # ---- split colour bands (core.npcsplit) ---------------------------------------------
    def set_split(self, part, on):
        """ "Split this band" turned on - cut in two, the upper piece picked: at the band's
        middle, the Creator's starting boundary, or on a Gear Knight once its plating and
        face are counted at the cut that best keeps them apart - or off (the band whole again,
        nothing written for it)."""
        if self.filling or self.face is None or self._creature():
            return
        if on and part not in self.split and self.own_outfit:
            self.say_split(SPLIT_OWN_OUTFIT.format(cid=self.own_outfit["cid"]))     # his N4 "b", Dec 8
            self._refresh_all()       # the button and tick back as they were
            return
        if on and part not in self.split and self.wears() and not self.drop_clothes():
            self._refresh_all()       # GK1 (G16): asked, and no: the button, tick and menu back as they were
            return
        self.colour_band = part
        if on and part not in self.split:
            whole = npcsplit.whole(part)
            m = self.split_measure(part)
            self.split[part] = npcsplit.cut(whole, 0, m["reachable"] if m and m["apart"]
                                            else npcsplit.middle(whole[0]))
            self.split_picked[part] = len(self.split[part]) - 1
        elif not on:
            self.split.pop(part, None)
            self.split_picked.pop(part, None)
        self._forget_sources(part)
        self._refresh_all()

    def _forget_sources(self, part):
        for key in [key for key in self.source if key[0] == part and key[1] is not None]:
            del self.source[key]

    def pick_piece(self, part, k):
        if part in self.split and 0 <= k < len(self.split[part]):
            self.split_picked[part] = k
            self.colour_band = part
            self._forget_sources(part)
            self._fill_split()
            self._fill_plate_split()      # the Plating step shows the same split (plating.py)

    def cut_piece(self, part, k, at):
        """Piece k cut at colour `at`, a multiple of 8 inside it: the upper half picked."""
        pieces = self.split.get(part)
        if not pieces or not 0 <= k < len(pieces) or at not in npcsplit.cuts(pieces[k]):
            return
        self.split[part] = npcsplit.cut(pieces, k, at)
        self.split_picked[part] = k + 1
        self._forget_sources(part)
        self._refresh_all()

    def cut_picked(self, part):
        """ "Cut this piece in two": the piece picked cut at its middle."""
        pieces = self.split.get(part)
        if not pieces:
            return
        k = self.split_picked.get(part, 0)
        at = npcsplit.middle(pieces[k])
        if at is not None:
            self.cut_piece(part, k, at)

    def move_cut(self, part, j, at):
        """The cut between pieces j and j + 1 moved to colour `at`."""
        if self.filling:
            return
        pieces = self.split.get(part)
        if not pieces or j + 1 >= len(pieces):
            return
        moved = npcsplit.move(pieces, j, at)
        if moved != pieces:
            self.split[part] = moved
            self._refresh_all()

    def join_picked(self, part):
        pieces = self.split.get(part)
        if not pieces or len(pieces) < 2:
            return
        k = self.split_picked.get(part, 0)
        self.split[part] = npcsplit.join(pieces, k)
        self.split_picked[part] = min(k, len(self.split[part]) - 1) if k + 1 < len(pieces) else k - 1
        self._forget_sources(part)
        self._refresh_all()

    def set_piece_colour(self, part, k, colour):
        """A piece given a palette (0x04) or a palette set (0x0F); 0, the band's colour.
        The first piece is the band's own colour, edited as the band (the Creator's lower
        range), so nothing of its own is given to it."""
        pieces = self.split.get(part)
        if not pieces or not 0 < k < len(pieces):
            return
        self.split[part] = npcsplit.coloured(pieces, k, colour)
        if colour and colour >> 24 == 0x0F and colour not in self.set_members:
            self._want_sets(npcsplit.BANDS[part], self.split_shade, ids=[colour])
        self._refresh_all()

    def set_split_shade(self, value):
        if self.filling:
            return
        self.split_shade = float(value)
        self._refresh_all()

    def _want_sets(self, window, shade, ids=None):
        if self.dat_read:
            self._ensure_worker()
            self.want_sets.emit({"dat": self.dat_read, "window": tuple(window), "shade": float(shade),
                                 "ids": ids})

    def _setted(self, got):
        if got["who"] is not self._worker or got["dat"] != self.dat_read:
            return                    # a stopped worker's sets, or another dat's
        self.set_members.update(got.get("members") or {})
        if got.get("rows") is not None:
            for part, ui in self.bands.items():
                if ui.set_grid is not None and ui.set_asked == (tuple(got["window"]), got.get("shade", 0.0)):
                    ui.set_grid.fill(got["rows"])
                    self._mark_set(part)
        if self.face is not None and not self._creature():
            self._refresh_all()

    def split_layers(self):
        """The split's palettes as the 3D view lays them over the face's."""
        return npcsplit.layers(self.split, self.split_shade, self.set_members)

    def wears(self):
        """Whether the worn list puts clothing or armour on (what hides a look file in game)."""
        return self.clothes.dressing(self.clothes.rows)

    def say_split(self, line):
        """The one line under the Colours step's lines about a split and clothes ("" clears it)."""
        self.split_why.setText(line)
        self.split_why.setToolTip(line)
        self.split_why.setVisible(bool(line))

    def clothes_guard(self, rows):
        """The Clothes tab is about to hold `rows` (GK1): when they
        dress a split NPC, ask "Remove the split and add the clothes?" - yes removes every split
        (bands plain again, said) and lets them in, no changes nothing. True: go ahead."""
        if not self.split or self._creature() or not self.clothes.dressing(rows):
            return True
        if not self.ask_split(CLOTHES_ASK):
            return False
        self.split.clear()
        self.split_picked.clear()
        for part in npcsplit.ORDER:
            self._forget_sources(part)
        self.say_split(CLOTHES_ASKED)
        self.clothes.say(CLOTHES_ASKED)
        return True

    def drop_clothes(self):
        """A band is about to be split while clothes are worn: ask "Remove the clothes and
        split?"; yes takes off what is worn (a weapon held stays) and says so. True: go ahead."""
        if not self.ask_split(SPLIT_ASK):
            return False
        self.clothes.take_off()
        self.say_split(SPLIT_ASKED)
        self.clothes.say(SPLIT_ASKED)
        return True

    def worn(self):
        """Whether clothes are worn: what the 3D view puts on the body, or rows not yet
        worked out (the wearables still being read)."""
        return bool(self.clothes.looks()) or (bool(self.clothes.rows) and self.clothes.items is None)
