"""A wearable on a body: the body it is shown on, and the wearable's colours.

The body is picked from character creation's and can be changed at any time;
`body_box` - the body and its skin shade - is a widget of its own, which the
panel puts under its base list while Wearables are listed there, and whenever an item
worn is shown (bodies it has no look for greyed: `grey_bodies`). The wearable
is picked in that list (`select`); the panel lists only the ClothingBases with
a look for the body picked (`fits_body`, ACE's lookup in core.dat.dress). The
pane itself is the Colours tab.

**Colours, as ACE can send them.** An item has one palette option (its
PaletteTemplate) and one Shade; each range group's palette set gives the
palette at that Shade (core.dat.dress.wear). So a group's drop-down says which
of its set's palettes the Shade picks, and picking another moves the Shade -
every group with it. A range takes a set, never a palette alone.

**Shade greyed where it changes nothing**: the Shade
slider is greyed, its tip saying why, while no range on the look shown takes a
set of more than one palette (the info's "shade_moves", core.dat.scenes) - a
set of one palette gives that palette at any Shade (PaletteSet.cs:28-48). The
value is kept. A creature whose ClothingBase's ranges are held (below) keeps it
live: a Shade picked there brings them in.

**A creature's held ranges**: a weenie with a
ClothingBase and neither a PaletteTemplate nor a Shade is sent none of its
ranges (WorldObject_Networking.cs:942), so they are held (`held`), not shown.
A Shade picked other than 0 brings them in, as Save then gives the weenie that
Shade and ACE sends them at it (:945-972); back at 0 with nothing else changed
they go again, as Save then gives it none. The request names them ("held")
so they count as the ClothingBase's own, not as a change (`_edits`).

**The range bar.** Every piece is a block on one bar of palette indices
(core/rangebar.py), drawn in the colours it gives, over the body's own
skin, hair and eyes; click one to show its controls under the bar, drag inside
it to split it; the palette grid under the bar is always for the block picked.

**Splits.** Each group's ranges are its pieces; a piece is split where it is
dragged on the bar, or at the colour on its slider (steps of 8), and two
neighbours joined again. Each piece
takes the group's set or one of its own, picked in the palette grid
(core/palettegrid.py) - a set of one palette gives that palette at any
shade. Every piece is one SubPalette on the wire, so splitting stops at the 255
a body carries (core.dat.dress.MAX_SUBPALETTES).

**Colours the item does not have.** Colours no range covers show on the bar
and beside a picked texture; clicked, they get a group of their own - a range
and a set - after the item's groups, as the CustomClothingBase mod's JSON can.
The client does not lay a body's ranges over a picture naming a palette of its
own (seen on a real server), and neither does the workshop.

The tab is in a narrow column: rows of controls wrap (core.roomy.Flow) and
drop-downs are cut short (narrow), or the page scrolls sideways and the palette
grid is out of view.

A range the item gives off a step of 8 is shown as ACE sends it, floored to 8,
with a notice until confirmed once ("Got it"); the confirmation is remembered.

**Where a texture's colours come from.** Pick a texture of a part and the tab
says, colour run by colour run, what gives it its colour as the body wears it:
the body's skin, hair or eyes (the item pulls the body's colour), an item worn
under it, one of this item's pieces or added groups, or nothing worn - the
picture's own palette shows - with a button to give those colours a range or a
piece its set. A texture swapped in that was drawn for another palette than the
one it is shown through says so there: the game colours it as the texture it
replaces (core.dat.meshes). A shirt or trousers can be worn under the item ("Wear under
it"): every item's ranges go into one list for the body, clothes first (ACE,
Creature_Networking.cs:123-127, 144-218), so armour takes their colours wherever
its own ranges leave the base palette's. Ranges of the item that reach colours
the body itself shows - pushing its colours onto the body - are named below.

**A Setup's colours.** With a Setup as the base the tab colours it as a
creature: through a new ClothingBase of its own, assigned only to the weenie
being edited - colours added over the palette its pictures are drawn through
(`base_pick`, the most used first), at one Shade. Saved as a template in the
Templates tab (panels/models/templates.py).

It only shows and reports: `changed` carries what to wear, and the panel's
worker dresses the body (panels/models/worker.py). `show(info)` fills in what
the worker found. `grid_wanted` asks the panel for the palette grid's rows,
which it hands to `grid`.
"""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

from core import settings
from core.palettegrid import PaletteGrid
from core.rangebar import RangeBar
from core.roomy import Flow, enable_row, narrow
from core.dat import dress
from core.enums._generated import ENUMS

WHOLE = 2048                          # a range past any palette's end: each is cut at its own (Worker.strips)
SNAP_SEEN = "models/snapseen"    # the notice about steps of 8, once confirmed
TEMPLATE_NAMES = {v: k for k, v in ENUMS.get("PaletteTemplate", {}).items()}
STEPS = 1000                     # a shade slider's steps, 0 to 1
LAST = 2048                      # colours in a palette


SWATCH = QSize(64, 14)


def swatch(colours):
    """A palette's colours across a range, every one of them, as an icon."""
    pm = QPixmap(SWATCH)
    pm.fill(QColor(0, 0, 0, 0))
    if colours:
        p = QPainter(pm)
        n = len(colours)
        for i, rgb in enumerate(colours):
            x0, x1 = i * SWATCH.width() // n, (i + 1) * SWATCH.width() // n
            p.fillRect(x0, 0, max(1, x1 - x0), SWATCH.height(), QColor(*rgb))
        p.end()
    return QIcon(pm)


SLIDER = 120


SHADE_TIP = dress.SHADE_TIP   # the greyed tips too: core.dat.dress.shade_tip


def shade_slider():
    s = QSlider(Qt.Horizontal)
    s.setRange(0, STEPS)
    s.setMinimumWidth(SLIDER)
    return s


def eights(first, last, value):
    """A slider over colours first..last in steps of 8."""
    s = QSlider(Qt.Horizontal)
    s.setRange(first // 8, last // 8)
    s.setValue(value // 8)
    s.setPageStep(1)
    s.setMinimumWidth(SLIDER)         # in a row that wraps, nothing stretches it
    return s


class WearPane(QWidget):
    changed = Signal(object)          # the wear request (Worker.dress)
    body_changed = Signal()
    grid_wanted = Signal(object)      # {"first", "count", "shade"}: Worker.strips

    def __init__(self, label_of=None, parent=None):
        super().__init__(parent)
        self.label_of = label_of or (lambda oid: f"0x{oid:08X}")    # "0x10000002  Its Name"
        self.bodies = []              # [(name, setup)]
        self.fits = {}                # 0x10 id -> [setups it has a look for]
        self.wearable = None          # the ClothingBases a wearable weenie wears; None: not known
        self.from_mod = set()         # ClothingBases the clothing mod gives: listed, worn or not
        self.pieces = {}              # range group -> [[first colour, colours, set or None]]
        self.extra = []               # [[set, first colour, colours]]: groups the item lacks
        self.under = []               # [[ClothingBase, PaletteTemplate, Shade]] worn under it
        self.texture = None           # (name, its palette, the colours it uses), or None
        self.info = None              # what the worker found last
        self.under_shape = None
        self.under_widgets = []       # (name, option, shade, Remove) for each item under it
        self.template = None          # a PaletteTemplate asked for, until the worker lists them
        self.exact = None             # a Shade sent with an item or picked by palette
        self.held = []                # [[set, first colour, colours]]: a creature's ranges ACE sends only at a Shade
        self.held_in = False          # those brought in, at the front of `extra`
        self.quiet = False
        self.current = 0              # the wearable shown (a 0x10 id), 0 for none
        self.setup = 0                # a Setup coloured as a creature, 0 for none
        self.want_base = None         # a creature template's palette, until the worker lists them
        self.base_by_hand = False     # the palette picked by him, not as the template or Setup gave it
        self.shape = None             # what the rows were built for; same shape, same widgets
        self.combos, self.piece_rows, self.extra_rows = [], [], []
        self.shown_pieces = {}
        self.selected = None          # the bar's block whose controls show: ("piece", g, i) or ("added", k)
        self.full = False
        self.grid_for = None          # what the grid's choice goes to
        self.grid_key = None          # (block, first, colours, shade) the grid was last asked for
        self.grid_number = 0          # the latest ask: rows for an older one are dropped
        self.body = narrow(QComboBox())
        self.body.currentIndexChanged.connect(self._body)
        self.skin = shade_slider()
        self.skin.setValue(STEPS // 2)
        self.skin.setToolTip("The body's SkinHue: picks its skin palette from the set")
        self.skin.valueChanged.connect(self._emit)
        self.body_box = QWidget()
        bf = QFormLayout(self.body_box)
        bf.setContentsMargins(0, 0, 0, 0)
        bf.addRow("Body:", self.body)
        bf.addRow("Skin shade:", self.skin)
        self.option = narrow(QComboBox())
        self.option.setToolTip("The item's PaletteTemplate: which of its colourings. Empty (\"none\") when "
                               "the item has only one, so there is nothing to pick")
        self.option.currentIndexChanged.connect(self._option)
        self.shade = shade_slider()
        self.shade.setToolTip(SHADE_TIP)
        self.shade.valueChanged.connect(self._shade)
        self.shade_text = QLabel("0.000")
        self.groups = QWidget()
        self.group_rows = QFormLayout(self.groups)
        self.group_rows.setRowWrapPolicy(QFormLayout.WrapLongRows)    # the drop-down under its label when narrow
        self.group_rows.setContentsMargins(0, 0, 0, 0)
        self.bar = RangeBar()
        self.bar.setToolTip("")
        self.bar.picked.connect(self.select_block)
        self.bar.split.connect(self._bar_split)
        self.bar.wants_palette.connect(self._bar_palette)
        # the one helpful sentence, first in the tab and in bold; how to split a
        # range is in the tooltip
        self.bar_help = QLabel("Click a range to pick it: its palettes show below, click one to use it.")
        self.bar_help.setWordWrap(True)
        bold = self.bar_help.font()
        bold.setBold(True)
        self.bar_help.setFont(bold)
        SPLIT_TIP = "Drag inside a range to split it"
        self.bar_help.setToolTip(SPLIT_TIP)
        self.sel_box = QWidget()
        self.sel_rows = QVBoxLayout(self.sel_box)
        self.sel_rows.setContentsMargins(0, 0, 0, 0)
        self.under_pick = narrow(QComboBox())
        self.under_pick.setToolTip("A shirt, trousers or anything else with a look for this body, "
                                   "worn under the item: armour takes their colours where its own "
                                   "ranges leave the base palette's")
        self.under_add = QPushButton("Wear under it")
        self.under_add.clicked.connect(self._add_under)
        self.under_box = QWidget()
        self.under_rows = QVBoxLayout(self.under_box)
        self.under_rows.setContentsMargins(0, 0, 0, 0)
        self.tex_head = QLabel("Pick a texture of a part to see where its colours come from")
        self.tex_head.setWordWrap(True)
        self.tex_box = QWidget()
        self.tex_rows = QVBoxLayout(self.tex_box)
        self.tex_rows.setContentsMargins(0, 0, 0, 0)
        self.tex_lines = []           # (tag, first, colours, label, button or None)
        self.grid = PaletteGrid()
        self.grid.chosen.connect(self._grid_chosen)
        self.grid.shown.connect(self._target_grid)
        self.snap_note = QWidget()
        sn = QHBoxLayout(self.snap_note)
        sn.setContentsMargins(0, 0, 0, 0)
        self.snap_text = QLabel("")
        self.snap_text.setWordWrap(True)
        self.snap_ok = QPushButton("Got it")
        self.snap_ok.clicked.connect(self._snap_seen)
        sn.addWidget(self.snap_text, 1)
        sn.addWidget(self.snap_ok)
        self.snap_note.hide()
        self.count = QLabel("")
        self.clash = QLabel("")
        self.clash.setWordWrap(True)
        self.clash.setStyleSheet("color: #c03020;")
        v = QVBoxLayout(self)
        v.addWidget(self.bar_help)
        self.what = QLabel("Pick a wearable in the list, under Wearables, or a Setup")
        self.what.setWordWrap(True)
        v.addWidget(self.what)
        self.base_pick = narrow(QComboBox())
        self.base_pick.setToolTip("The palette the creature's pictures are drawn through (its "
                                  "weenie's PaletteBase, DID 6): ranges colour only pictures drawn "
                                  "through it. The palettes its pictures use, most used first")
        self.base_pick.activated.connect(self._base_by_hand)
        form2 = QFormLayout()
        self.base_row = QLabel("Base palette:")
        form2.addRow(self.base_row, self.base_pick)
        self.option_row = QLabel("Palette option:")
        self.option.setPlaceholderText("none")      # said why in the tip, which a drop-down this narrow cannot hold
        form2.addRow(self.option_row, self.option)
        row = QHBoxLayout()
        row.addWidget(self.shade, 1)
        row.addWidget(self.shade_text)
        form2.addRow("Shade:", row)
        v.addLayout(form2)
        v.addWidget(self.groups)
        v.addWidget(self.bar)
        v.addWidget(self.sel_box)
        v.addWidget(self.grid, 1)
        under = QHBoxLayout()
        under.addWidget(self.under_pick, 1)
        under.addWidget(self.under_add)
        v.addLayout(under)
        v.addWidget(self.under_box)
        v.addWidget(self.tex_head)
        v.addWidget(self.tex_box)
        v.addWidget(self.snap_note)
        v.addWidget(self.count)
        v.addWidget(self.clash)
        v.addStretch(1)

    # ---- what there is to choose ------------------------------------------------
    def set_index(self, bodies, fits):
        """bodies: [(name, setup)]; fits: {0x10 id: [setups]}."""
        self.bodies, self.fits = list(bodies), dict(fits)
        self.grid_key = None          # another dat: the grid's rows were the last one's
        self._target_grid()
        self.quiet = True
        self.body.clear()
        for name, setup in self.bodies:
            self.body.addItem(f"{name}  0x{setup:08X}", setup)
        self.quiet = False

    def set_fits(self, fits):
        """Which bodies each ClothingBase dresses, read again (the clothing mod's
        JSON changes it); the body picked stays."""
        self.fits = dict(fits)

    def fits_body(self, cloth, setup=None):
        """Whether a wearable has a look for a body (the one picked)."""
        setup = self.body.currentData() if setup is None else setup
        setups = self.fits.get(cloth, ())
        return setup in setups or dress.FALLBACK.get(setup) in setups

    def grey_bodies(self, cloth=None):
        """Grey the bodies `cloth` has no look for in the Body drop-down (None: every body open)."""
        for i, (_n, setup) in enumerate(self.bodies):
            fits = cloth is None or self.fits_body(cloth, setup)
            enable_row(self.body, i, fits)
            self.body.setItemData(i, "" if fits else "This item has no look for this body", Qt.ToolTipRole)

    def wearables(self):
        """The wearables with a look for the body picked: ClothingBases some
        weenie wears where ACE dresses a body with it (core.dat.modelnames),
        when the names say which - a Broken Virindi Mask's is worn by no
        wearable weenie. The clothing mod's are listed whoever wears them:
        one is often made before the weenie that wears it."""
        return sorted(cid for cid in self.fits if self.fits_body(cid)
                      and (self.wearable is None or cid in self.wearable or cid in self.from_mod))

    def cloth(self):
        return self.current

    # ---- choices ------------------------------------------------------------------
    def shade_value(self):
        return self.exact if self.exact is not None else self.shade.value() / STEPS

    def edit_setup(self, sid):
        """Colour a Setup as a creature (0: none). Nothing is sent until a
        colour is added: the Setup is shown as it is."""
        self.setup, self.current = sid, 0
        self.pieces, self.extra = {}, []
        self.held, self.held_in = [], False
        self.shape = self.under_shape = None
        self.quiet = True
        self.base_pick.clear()
        self.want_base = None
        self.base_by_hand = False
        self._set_shade(None)
        self.quiet = False
        self.info, self.texture = None, None
        self._creature_widgets()
        self.what.setText(f"Colours for {self.label_of(sid)}. Saving makes a new ClothingBase of its own "
                          "for the weenie (Save as template, or the Templates tab)" if sid else
                          "Pick a wearable in the list, under Wearables, or a Setup")
        self.count.setText("")
        self.clash.setText("")
        self._readout()

    def load_creature(self, extra, shade, base, held=None):
        """A creature template's colours on the Setup being coloured: its
        groups ([(set, [(first colour, colours)])], a group to each range),
        its Shade and the palette they go over; `held`, its ClothingBase's
        groups ACE sends only once it has a Shade (None: those held already,
        as an Undo puts back a request, which says whether they are in).
        Returns the request."""
        self.extra = [[ps, o, n] for ps, ranges in extra for o, n in ranges]
        if held is not None:
            self.held = [[ps, o, n] for ps, ranges in held for o, n in ranges]
        self.held_in = bool(self.held) and self.extra[:len(self.held)] == self.held and held is None
        self.want_base = base or None
        at = self.base_pick.findData(base) if base else -1
        if at >= 0:                   # the palettes are listed already: the pick is what is asked for
            self.base_pick.setCurrentIndex(at)
        self._set_shade(None if shade is None else float(shade))
        self._shade_live()
        return self.request()

    def _hold(self):
        """A creature's held ranges in at a Shade other than 0, out again at 0 while nothing
        else was done to the ranges (see the module's docstring)."""
        if not self.held or not self.setup:
            return
        if self.shade_value() and not self.held_in:
            self.extra = [list(h) for h in self.held] + self.extra
            self.held_in = True
        elif not self.shade_value() and self.held_in and self.extra == self.held:
            self.extra = []
            self.held_in = False

    def _shade_live(self):
        """The Shade slider greyed, its tip saying why, while it can change nothing on the look
        shown; its value is left as it is."""
        info = self.info or {}
        live = bool(self.held) or bool(info.get("shade_moves"))
        ranged = bool(info.get("groups") or info.get("extra"))
        self.shade.setEnabled(live)
        self.shade.setToolTip(dress.shade_tip(live, ranged))

    def _creature_widgets(self):
        creature = bool(self.setup)
        # skin, hair and eyes are a human body's windows of the palette; a creature has none
        self.bar.human = not creature
        self.bar.update()
        self.option_row.setVisible(not creature)
        self.option.setVisible(not creature)
        self.base_row.setVisible(creature)
        self.base_pick.setVisible(creature)
        for w in (self.under_pick, self.under_add, self.under_box):
            w.setVisible(not creature)

    def request(self):
        if self.setup:
            return {"creature": self.setup, "base": self.base_pick.currentData() or self.want_base,
                    "base_by_hand": self.base_by_hand, "shade": self.shade_value(), "extra": [(ps, [(o, n)]) for ps, o, n in self.extra],
                    "held": [(ps, [(o, n)]) for ps, o, n in self.held] if self.held_in else []}
        template = self.option.currentData() if self.option.count() else self.template
        return {"body": max(0, self.body.currentIndex()), "cloth": self.cloth(),
                "template": template, "shade": self.shade_value(),
                "skin": self.skin.value() / STEPS,
                "pieces": {g: [tuple(p) for p in ps] for g, ps in self.pieces.items()},
                "extra": [(ps, [(o, n)]) for ps, o, n in self.extra],
                "under": [tuple(u) for u in self.under]}

    def select(self, cloth, template=None, shade=None):
        """Wear one item, as a weenie gives it: its ClothingBase, PaletteTemplate
        and Shade, each exactly. The body stays if the item has a look for it,
        else the first body that it has one for. Returns the body's name, or
        None if no body fits."""
        if cloth not in self.fits:
            return None
        fits = [i for i, (_n, setup) in enumerate(self.bodies) if self.fits_body(cloth, setup)]
        if not fits:
            return None
        self.quiet = True
        moved = self.body.currentIndex() not in fits
        if moved:
            self.body.setCurrentIndex(fits[0])
        self.current, self.setup = cloth, 0
        self._creature_widgets()
        self.what.setText(self.label_of(cloth))
        self.option.clear()
        self.pieces, self.extra = {}, []
        self.held, self.held_in = [], False
        self.under = [u for u in self.under if u[0] != cloth and self.fits_body(u[0])]
        self.template = template
        self._set_shade(None if shade is None else float(shade))
        self._fill_under_pick()
        self.quiet = False
        if moved:
            self.body_changed.emit()
        self._emit()
        return self.bodies[self.body.currentIndex()][0]

    def _set_shade(self, exact):
        self.exact = exact
        self.shade.blockSignals(True)
        self.shade.setValue(round((exact or 0.0) * STEPS))
        self.shade.blockSignals(False)
        self.shade_text.setText(f"{exact or 0.0:.4g}")

    def _base_by_hand(self, *a):
        self.base_by_hand = True
        self._emit(*a)

    def _emit(self, *_a):
        if not self.quiet and self.bodies:
            self.changed.emit(self.request())

    def _body(self, *_a):
        if self.quiet:
            return
        self.under = [u for u in self.under if self.fits_body(u[0])]
        self._fill_under_pick()
        self.body_changed.emit()
        self._emit()

    def _option(self, *_a):
        if not self.quiet:
            self.pieces = {}
            self._emit()

    def _shade(self, value):
        self.shade_text.setText(f"{value / STEPS:.3f}")
        if not self.quiet:
            self.exact = None
            self._hold()
            self._emit()

    def _pick(self, g, combo):
        """A group's palette picked: the Shade that picks it, for every group."""
        if self.quiet:
            return
        n = combo.count()
        self._set_shade(dress.shade_for(combo.currentIndex(), n))
        self._emit()

    def _pieces(self, g):
        return [list(p) for p in self.shown_pieces[g]]

    def _split(self, g, i, slider):
        got = dress.split([tuple(p) for p in self._pieces(g)], i, slider.value() * 8)
        self.pieces[g] = [list(p) for p in got]
        self._emit()

    def _join(self, g, i):
        self.pieces[g] = [list(p) for p in dress.join([tuple(p) for p in self._pieces(g)], i)]
        self._emit()

    def _set_piece(self, g, i, pset):
        ps = self._pieces(g)
        ps[i][2] = pset
        self.pieces[g] = ps
        self._emit()

    def _browse_grid(self):
        """No range picked: the grid shows every set across the whole palette,
        to look through and star, giving nothing. Asked for only while the grid
        is in view - reading every set's strips is seconds of the worker's time
        on a real dat - and again when the Shade or the dat changes."""
        if not self.grid.isVisible():
            return
        key = ("browse", round(self.shade_value(), 6))
        if key == self.grid_key:
            return
        self.grid_key = key
        self._ask_grid(0, WHOLE, None)

    def _ask_grid(self, first, count, then):
        """Open the palette grid for colours first..first+count-1; `then(set)`
        takes the set chosen, or with None nothing does (_browse_grid)."""
        self.grid_for = then
        self.grid_number += 1
        if then is None:              # nothing to give: sets to look through
            self.grid.browse(self.shade_value())
        else:
            self.grid.ask(first, count, self.shade_value())
        self.grid_wanted.emit({"first": first, "count": count, "shade": self.shade_value(),
                               "number": self.grid_number})

    def strips(self, got):
        """The grid's rows, from the worker - for the latest ask only."""
        if got.get("number") == self.grid_number:
            self.grid.fill(got.get("rows", []))

    def _grid_chosen(self, pset):
        then = self.grid_for
        if then is not None:
            then(pset)

    def _added(self, pset, first, count=8):
        if self.full:                 # the body carries no more SubPalettes
            return
        self.extra.append([pset, first, count])
        self.selected = ("added", len(self.extra) - 1)
        self._emit()

    # ---- worn under it ----------------------------------------------------------
    def _fill_under_pick(self):
        self.under_pick.clear()
        taken = {u[0] for u in self.under} | {self.current}
        for cid in self.wearables():
            if cid not in taken:
                self.under_pick.addItem(self.label_of(cid), cid)
        self.under_add.setEnabled(self.under_pick.count() > 0 and bool(self.current))

    def _add_under(self):
        cid = self.under_pick.currentData()
        if cid is None:
            return
        self.under.append([cid, None, 0.0])
        self._emit()

    def _set_under(self, k, template=None, shade=None):
        if template is not None:
            self.under[k][1] = template
        if shade is not None:
            self.under[k][2] = shade
        self._emit()

    def _remove_under(self, k):
        del self.under[k]
        self._emit()

    def _under_row(self, k, got):
        cid, _t, shade = self.under[k]
        w = QWidget()
        h = Flow(w)
        name = QLabel(f"Under it: {self.label_of(cid)}" + ("" if got["fits"] else " - no look for this body"))
        h.addWidget(name)
        option = narrow(QComboBox())
        option.setToolTip("Its PaletteTemplate")
        for t in got["options"]:
            option.addItem(f"{t}  {TEMPLATE_NAMES.get(t, '')}".strip(), t)
        option.setCurrentIndex(max(0, option.findData(got["option"])))
        option.activated.connect(lambda _i, o=option: self._set_under(k, template=o.currentData()))
        h.addWidget(option)
        sl = shade_slider()
        sl.setValue(round(shade * STEPS))
        sl.setToolTip("Its Shade")
        sl.valueChanged.connect(lambda v: None if sl.isSliderDown() else self._set_under(k, shade=v / STEPS))
        sl.sliderReleased.connect(lambda: self._set_under(k, shade=sl.value() / STEPS))
        h.addWidget(sl)
        gone = QPushButton("Remove")
        gone.clicked.connect(lambda _c=False: self._remove_under(k))
        h.addWidget(gone)
        self.under_widgets.append((name, option, sl, gone))
        return w

    # ---- where a texture's colours come from --------------------------------------
    def show_texture(self, texture):
        """The texture picked: (name, the palette it is drawn through, the
        colours it uses, the palette it names itself when that is another or
        0), or None."""
        self.texture = texture
        self._readout()

    def _source_text(self, tag):
        if tag is None:
            return "nothing worn colours these: the picture's own palette shows"
        if tag[0] in ("skin", "hair", "eyes"):
            return f"the body's {tag[0]}: it takes the body's colour"
        if tag[0] == "under":
            return f"{self.label_of(tag[1])}, worn under it"
        if tag[0] == "piece":
            return f"this item: range group {tag[1] + 1}, piece {tag[2] + 1}"
        return f"this item: added colours {tag[1] + 1}"

    def _source_button(self, tag, o, n):
        """What a run's button does: give a piece or an added group its set,
        or give colours nothing covers a range of their own."""
        if tag is None:
            b = QPushButton("Give them a range...")
            b.setToolTip("Add colours to the item over exactly these, with a set from the grid")
            b.clicked.connect(lambda _c=False: self._ask_grid(o, n, lambda ps: self._added(ps, o, n)))
            b.setEnabled(bool(self.info and self.info["fits"])
                         and self.info["layers"] < dress.MAX_SUBPALETTES)
            return b
        if tag[0] == "piece" and tag[1] in self.shown_pieces and tag[2] < len(self.shown_pieces[tag[1]]):
            po, pn, _own = self.shown_pieces[tag[1]][tag[2]]
            b = QPushButton("Its palette...")
            b.clicked.connect(lambda _c=False: self._ask_grid(
                po, pn, lambda ps: self._set_piece(tag[1], tag[2], ps)))
            return b
        if tag[0] == "added" and tag[1] < len(self.extra):
            _ps, eo, en = self.extra[tag[1]]
            b = QPushButton("Its palette...")
            b.clicked.connect(lambda _c=False: self._ask_grid(eo, en, lambda ps: self._set_extra(tag[1], pset=ps)))
            return b
        return None

    def _readout(self):
        self._fill_bar()
        while self.tex_rows.count():
            w = self.tex_rows.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.tex_lines = []
        info, tex = self.info, self.texture
        if tex is None or info is None:
            self.tex_head.setText("Pick a texture of a part to see where its colours come from")
            return
        name, palette, used, drawn_for = tex
        if not palette or not used:
            self.tex_head.setText(f"{name} is not drawn through a palette: no range colours it")
            return
        if palette != info.get("base"):
            self.tex_head.setText(f"{name} names a palette of its own, 0x{palette:08X}, not the base "
                                  f"palette 0x{info.get('base', 0):08X}: no range colours it, as the client "
                                  "draws it")
            return
        foreign = (f" It was drawn for palette 0x{drawn_for:08X}, but the texture it replaces takes the "
                   "base palette, so the game colours it with the base palette too: it will not look "
                   "like its own picture." if drawn_for else "")
        self.tex_head.setText(f"{name}, drawn through 0x{palette:08X}, uses {len(used)} colours.{foreign} "
                              "Where they come from:")
        for tag, o, n, count in dress.colour_sources(used, info.get("sources", [])):
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(16, 0, 0, 0)
            label = QLabel(f"{o}-{o + n - 1} ({count} used): {self._source_text(tag)}")
            label.setWordWrap(True)
            h.addWidget(label, 1)
            b = self._source_button(tag, o, n)
            if b is not None:
                h.addWidget(b)
            self.tex_rows.addWidget(w)
            self.tex_lines.append((tag, o, n, label, b))

    def _set_extra(self, k, pset=None, first=None, count=None):
        e = self.extra[k]
        if pset is not None:
            e[0] = pset
        if first is not None:
            e[1] = first
        if count is not None:
            e[2] = count
        e[2] = max(8, min(e[2], LAST - e[1]))
        self._emit()

    def _remove_extra(self, k):
        del self.extra[k]
        self._emit()

    def _palette_button(self, own, pid, rgb, group_set):
        b = QPushButton()
        self._label_button(b, own, pid, rgb, group_set)
        b.setToolTip("Pick a palette set for these colours in the palette grid")
        return b

    @staticmethod
    def _label_button(b, own, pid, rgb, group_set):
        b.setIcon(swatch(rgb))
        b.setIconSize(SWATCH)
        b.setText(f"0x{pid:08X}\nfrom 0x{(own or group_set):08X}" + ("" if own else " (the group's)"))

    def _slider_row(self, slider, then):
        """A slider in steps of 8 with its value beside it; `then` runs when it
        is let go, or moved by the keyboard."""
        text = QLabel(str(slider.value() * 8))
        slider.valueChanged.connect(lambda v: text.setText(str(v * 8)))
        slider.valueChanged.connect(lambda _v: None if slider.isSliderDown() else then())
        slider.sliderReleased.connect(then)
        return text

    def _piece_row(self, g, i, o, n, own, pid, rgb, grp, full):
        """One piece of a group: its colours, its set, where to split it, Split
        and Join."""
        w = QWidget()
        h = Flow(w)                       # on more lines when the tab is narrow
        h.addWidget(QLabel(f"{o}-{o + n - 1}"))
        pal = self._palette_button(own, pid, rgb, grp["set"])
        pal.clicked.connect(lambda _c=False: self._ask_grid(o, n, lambda ps: self._set_piece(g, i, ps)))
        h.addWidget(pal)
        reset = QPushButton("Group's")
        reset.setEnabled(bool(own))
        reset.setToolTip("This piece takes the group's set again")
        reset.clicked.connect(lambda _c=False: self._set_piece(g, i, None))
        h.addWidget(reset)
        at = eights(o + 8, max(o + 8, o + n - 8), o + max(8, n // 2 // 8 * 8))
        at.setEnabled(n >= 16)
        at.setToolTip("Where to split this piece: a colour inside it, in steps of 8")
        at_text = QLabel(str(at.value() * 8))
        at.valueChanged.connect(lambda v: at_text.setText(str(v * 8)))
        # the split line moves on the bar as the slider does
        at.valueChanged.connect(lambda v: self.bar.preview(("piece", g, i), cut=v * 8))
        cut = QPushButton("Split")
        cut.setEnabled(n >= 16 and not full)
        cut.setToolTip("Two pieces, each its own SubPalette" if not full else
                       f"A body carries at most {dress.MAX_SUBPALETTES} SubPalettes")
        cut.clicked.connect(lambda _c=False: self._split(g, i, at))
        glue = QPushButton("Join")
        glue.setEnabled(i + 1 < len(grp["pieces"]) and grp["pieces"][i + 1][0] == o + n)
        glue.setToolTip("This piece and the next as one")
        glue.clicked.connect(lambda _c=False: self._join(g, i))
        h.addWidget(at)
        for x in (at_text, cut, glue):
            h.addWidget(x)
        self.piece_rows.append((pal, at, cut, glue, reset))
        return w

    def _extra_row(self, k, ext):
        ps, o, n = self.extra[k]
        (_o, _n, _own, pid, rgb), = ext["pieces"]
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        top = Flow()
        top.addWidget(QLabel(f"Added: colours {o}-{o + n - 1}"))
        pal = self._palette_button(ps, pid, rgb, ps)
        pal.clicked.connect(lambda _c=False: self._ask_grid(o, n, lambda s: self._set_extra(k, pset=s)))
        top.addWidget(pal)
        gone = QPushButton("Remove")
        gone.clicked.connect(lambda _c=False: self._remove_extra(k))
        top.addWidget(gone)
        v.addLayout(top)
        rng = Flow()
        first = eights(0, LAST - 8, o)
        first.setToolTip("The first colour, in steps of 8")
        size = eights(8, LAST - o, n)
        size.setToolTip("How many colours, in steps of 8")
        def live(_v=None):
            # the range's outline moves on the bar as either slider does;
            # the item is dressed again when it is let go
            if first.isSliderDown() or size.isSliderDown():
                self.bar.preview(("added", k), first.value() * 8, size.value() * 8)
        first.valueChanged.connect(live)
        size.valueChanged.connect(live)
        rng.addWidget(QLabel("From"))
        rng.addWidget(first)
        rng.addWidget(self._slider_row(first, lambda: self._set_extra(k, first=first.value() * 8)))
        rng.addWidget(QLabel("colours"))
        rng.addWidget(size)
        rng.addWidget(self._slider_row(size, lambda: self._set_extra(k, count=size.value() * 8)))
        v.addLayout(rng)
        self.extra_rows.append((pal, first, size, gone))
        return w

    # ---- the range bar ---------------------------------------------------------------
    def blocks(self):
        """The bar's blocks from what the worker found: every piece, then
        every added group."""
        info, out = self.info or {}, []
        for g, grp in enumerate(info.get("groups", [])):
            strips = grp.get("strips") or [[] for _p in grp["pieces"]]
            for i, ((o, n, own, pid, _rgb), strip) in enumerate(zip(grp["pieces"], strips)):
                out.append((("piece", g, i), o, n, strip,
                            f"Range group {g + 1}, piece {i + 1}: colours {o}-{o + n - 1}\n"
                            f"0x{pid:08X} from set 0x{(own or grp['set']):08X}"
                            + ("" if own else " (the group's)")))
        for k, ext in enumerate(info.get("extra", [])[:len(self.extra)]):
            strips = ext.get("strips") or [[]]
            (o, n, _own, pid, _rgb), = ext["pieces"]
            out.append((("added", k), o, n, strips[0],
                        f"Added colours {k + 1}: {o}-{o + n - 1}\n0x{pid:08X} from set 0x{ext['set']:08X}"))
        return out

    def _fill_bar(self):
        blocks = self.blocks()
        info = self.info or {}
        under = [(self.label_of(tag[1]) + ", worn under it", o, n)
                 for tag, o, n in info.get("sources", []) if tag and tag[0] == "under"]
        tex = self.texture
        used = ()
        if tex is not None and tex[1] and tex[1] == info.get("base"):
            used = tex[2]
        picked = self.picked_block(blocks)
        blocks += self.free_blocks()
        self.bar.set_data(blocks, under, used, picked)
        self.bar.setVisible(bool(blocks) or bool(under))
        self.bar_help.setVisible(bool(blocks))

    def free_blocks(self):
        """A creature's colours nothing added covers yet: the runs of the
        palette its pictures use, each a block in the base palette's own
        colours, to click for a palette of their own."""
        info = self.info or {}
        if not info.get("creature"):
            return []
        rgb = info.get("base_rgb") or []
        used = set(info.get("base_uses", ()))
        # each run cut where the base palette's ramps meet, so a block is one
        # ramp - grey to white, then black to brown - not both
        return [(("free", o, n), o, n, rgb[o:o + n],
                 f"Colours {o}-{o + n - 1}: {len(used & set(range(o, o + n)))} used by its pictures, "
                 "nothing added over them\nClick to give them a palette of their own")
                for tag, ro, rn, _count in dress.colour_sources(used, info.get("sources", []))
                if tag is None for o, n in dress.ramps(ro, rn, rgb)]

    def picked_block(self, blocks=None):
        """The block whose controls show: the one picked, while it is there,
        else the first. Picked is kept as asked: a range just added is picked
        before the worker has drawn it."""
        tags = [b[0] for b in (self.blocks() if blocks is None else blocks)]
        return self.selected if self.selected in tags else (tags[0] if tags else None)

    def select_block(self, tag):
        """Show one block's controls under the bar, and its palettes in the
        grid; a run nothing covers clicked, the grid for it, to add a range."""
        if tag[0] == "free":
            self._bar_palette(tag)
            return
        self.selected = tag
        if self.info is not None:
            self._build(self.info, self.full)
            self._target_grid()

    def _target_grid(self):
        """Keep the grid on the block picked: asked again when the block, its
        colours or the Shade change, so clicking sets tries them on it."""
        tag = self.picked_block()
        if tag is None:
            self._browse_grid()
            return
        if tag[0] == "piece":
            o, n, _own = self.shown_pieces[tag[1]][tag[2]]
            then = lambda ps: self._set_piece(tag[1], tag[2], ps)     # noqa: E731
        else:
            _ps, o, n = self.extra[tag[1]]
            then = lambda ps: self._set_extra(tag[1], pset=ps)         # noqa: E731
        key = (tag, o, n, round(self.shade_value(), 6))
        if key != self.grid_key:
            self.grid_key = key
            self._ask_grid(o, n, then)

    def _bar_split(self, tag, at):
        if tag[0] == "piece" and not self.full:
            g, i = tag[1], tag[2]
            self.selected = tag
            self.pieces[g] = [list(p) for p in dress.split([tuple(p) for p in self._pieces(g)], i, at)]
            self._emit()
        elif tag[0] == "added" and not self.full:
            ps, o, n = self.extra[tag[1]]
            if o < at < o + n:
                self.extra[tag[1]:tag[1] + 1] = [[ps, o, at - o], [ps, at, o + n - at]]
                self.selected = tag
                self._emit()

    def _bar_palette(self, tag):
        if tag[0] == "free":
            self._ask_grid(tag[1], tag[2], lambda ps: self._added(ps, tag[1], tag[2]))
        elif tag[0] == "piece":
            o, n, _own = self.shown_pieces[tag[1]][tag[2]]
            self._ask_grid(o, n, lambda ps: self._set_piece(tag[1], tag[2], ps))
        else:
            _ps, o, n = self.extra[tag[1]]
            self._ask_grid(o, n, lambda ps: self._set_extra(tag[1], pset=ps))

    def _snap_seen(self):
        settings.save_value(SNAP_SEEN, True)
        self.snap_note.hide()

    # ---- what the worker found ----------------------------------------------------
    def show(self, info):
        """Fill in what the worker found. While the groups and their pieces keep
        their shape - the Shade moved, a palette picked - the same widgets are
        updated in place, so an open drop-down is never pulled from under the
        mouse; only a new shape (a split, an added range) builds them again."""
        self.quiet = True
        self.info = info
        if info.get("bases") is not None and self.base_pick.count() != len(info["bases"]):
            self.base_pick.clear()
            for pid, uses in info["bases"]:
                self.base_pick.addItem(f"0x{pid:08X}  ({uses} surface{'s' if uses != 1 else ''})", pid)
        if info.get("bases") is not None:
            self.base_pick.setCurrentIndex(max(0, self.base_pick.findData(info["base"])))
        under_shape = tuple((u["cloth"], u["fits"], tuple(u["options"]), u["option"]) for u in info.get("under", []))
        if under_shape != self.under_shape:
            self.under_shape = under_shape
            while self.under_rows.count():
                w = self.under_rows.takeAt(0).widget()
                if w is not None:
                    w.deleteLater()
            self.under_widgets = []
            for k, got in enumerate(info.get("under", [])[:len(self.under)]):
                self.under_rows.addWidget(self._under_row(k, got))
            self._fill_under_pick()
        if self.option.count() != len(info["options"]):
            self.option.clear()
            for t in info["options"]:
                self.option.addItem(f"{t}  {TEMPLATE_NAMES.get(t, '')}".strip(), t)
        self.option.setCurrentIndex(max(0, self.option.findData(info["option"])))
        full = self.full = info["layers"] >= dress.MAX_SUBPALETTES
        shape = (info["cloth"], info["option"], full, self.picked_block(),
                 tuple((grp["set"], tuple(map(tuple, grp["ranges"])), tuple(p[:3] for p in grp["pieces"]))
                       for grp in info["groups"]),
                 tuple((e["set"], tuple(map(tuple, e["ranges"]))) for e in info.get("extra", [])))
        snapped = []
        for grp in info["groups"]:
            for o, n in grp["ranges"]:
                if dress.snap(o, n) != (o, n):
                    snapped.append(f"{o}-{o + n - 1}")
        if shape == self.shape:
            self._refresh(info)
        else:
            self.shape = shape
            self._build(info, full)
        self.quiet = False
        self._shade_live()
        self._readout()
        self._target_grid()
        seen = settings.load_value(SNAP_SEEN, False, cast=bool)
        self.snap_text.setText("ACE sends colour ranges in steps of 8, so these are moved down "
                               "to fit: " + ", ".join(snapped))
        self.snap_note.setVisible(bool(snapped) and not seen)
        if info["fits"] is False:
            self.count.setText(f"{self.label_of(info['cloth'])} has no look for {info['body']}")
        else:
            self.count.setText(f"{info['layers']} of {dress.MAX_SUBPALETTES} SubPalettes on this body")
        clashes = info.get("clashes") or []
        self.clash.setText("" if not clashes else
                           "These ranges of the item reach colours the body itself shows, so they "
                           "push the item's colours onto the body: " + "; ".join(f"{o}-{o + n - 1} ({hit} colour{'s' if hit != 1 else ''})"
                                                        for _p, o, n, hit in clashes))

    def _refresh(self, info):
        for combo, grp in zip(self.combos, info["groups"]):
            combo.blockSignals(True)
            for k, pid in enumerate(grp["members"]):
                combo.setItemIcon(k, swatch(grp["swatches"].get(pid)))
            combo.setCurrentIndex(max(0, combo.findData(grp["chosen"])))
            combo.blockSignals(False)
        tag = self.picked_block()
        if tag is not None and tag[0] == "piece" and self.piece_rows:
            grp = info["groups"][tag[1]]
            _o, _n, own, pid, rgb = grp["pieces"][tag[2]]
            self._label_button(self.piece_rows[0][0], own, pid, rgb, grp["set"])
        elif tag is not None and tag[0] == "added" and self.extra_rows:
            ps = self.extra[tag[1]][0]
            (_o, _n, _own, pid, rgb), = info["extra"][tag[1]]["pieces"]
            self._label_button(self.extra_rows[0][0], ps, pid, rgb, ps)

    def _build(self, info, full):
        while self.group_rows.rowCount():
            self.group_rows.removeRow(0)
        self.combos, self.piece_rows, self.extra_rows, self.shown_pieces = [], [], [], {}
        for g, grp in enumerate(info["groups"]):
            combo = narrow(QComboBox())
            combo.setIconSize(SWATCH)
            combo.setToolTip("The palette the item's Shade picks from this set; picking another "
                             "moves the Shade, and every group with it")
            for k, pid in enumerate(grp["members"]):
                combo.addItem(swatch(grp["swatches"].get(pid)),
                              f"{k + 1} of {len(grp['members'])}: 0x{pid:08X}", pid)
            combo.setCurrentIndex(max(0, combo.findData(grp["chosen"])))
            combo.currentIndexChanged.connect(lambda _i, g=g, c=combo: self._pick(g, c))
            ranges = []
            for o, n in grp["ranges"]:
                so, sn = dress.snap(o, n)
                text = f"{so}-{so + sn - 1}" if sn else "none"
                if (so, sn) != (o, n):
                    text += f" (the item says {o}-{o + n - 1})"
                ranges.append(text)
            label = QLabel(f"Colours {', '.join(ranges)}\nset 0x{grp['set']:08X}")
            label.setToolTip(f"Range group {g + 1}: these colours take one palette from the set")
            self.group_rows.addRow(label, combo)
            self.combos.append(combo)
            self.shown_pieces[g] = [p[:3] for p in grp["pieces"]]
        self._fill_bar()
        while self.sel_rows.count():
            w = self.sel_rows.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        tag = self.picked_block()
        if tag is not None and tag[0] == "piece":
            grp = info["groups"][tag[1]]
            o, n, own, pid, rgb = grp["pieces"][tag[2]]
            self.sel_rows.addWidget(QLabel(f"Range group {tag[1] + 1}, piece {tag[2] + 1}:"))
            self.sel_rows.addWidget(self._piece_row(tag[1], tag[2], o, n, own, pid, rgb, grp, full))
        elif tag is not None:
            self.sel_rows.addWidget(self._extra_row(tag[1], info["extra"][tag[1]]))
