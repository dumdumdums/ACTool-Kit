"""The cleaner Textures and Colours pages of the Appearance editor's tab (step 10 of the window's
rebuild, piece 1and his drawing of Dec 4, "mock up for appearance looks good").

The same panes as the panel's, laid out again: `CleanTextures` is a `TexturePane` and `CleanWear` a
`WearPane`, each made by the tab (`apptab.py`, through `ModelsPanel.texture_class` and `wear_class`),
so everything they do is the panel's own code; only where each control stands, and which sentences
are words and which tips, differ.

**Textures** (top to bottom): the picked surface as one line - a 44 pixel picture of the texture on it
now, "<part> · <surface>" and under it the texture's hex and size; the search box with "Used by"
beside it; one row of "Colour…", the colour sought ("Any colour" while none: a click on the colour
picked clears it) and at the right "Same size only"; the results as a grid of pictures alone, at
least four across and more as the pane widens, the picked one outlined, each picture's words its tip;
one line under the grid for the picked texture, "<hex> · <size> · used by <N>: <the first names>",
with "more…" showing every user in a small pop-up; at the foot "Put this texture back". Today's two
buttons of that name did the same thing (both `put_back`), so the tab has the one. The sentence that
stood over the grid is the grid's tip; the line saying how far the colours have been read shows
under the colour row only while it says something.

**Colours** (top to bottom; his drawing of Dec 4, "that's much better version"): the weenie's line;
"Base palette:" (a creature's), "Palette option:" and "Shade:" as a form; the range groups' drop-downs;
"Click a range to pick it. Drag inside one to split it." (the rest its tip); the range bar the pane's
width; the picked range in one framed box: "Colours 8 to 287 · 280 colours · added by you" (or "· from
the base palette"; the range group and piece in its tip), a line a slider with its label at the left
and its live number at the right ("Starts at" and "How many" for colours added, "Split at" for both),
"Palette" with the palette's strip and hex (a click shows its sets), Split, Join and Remove (added) or
Split, Join and Group's (the base palette's) on one line in equal widths, and under them, small, why a
greyed one is greyed, as its tip says too. Split works on colours added: two ranges at "Split at",
each keeping the set, one step to undo (`_split_added`, the bar's own split); the SubPalette cap greys
it. The colour sets: "Colour sets for 8 to 287" with the count shown at its right, the search box and
the kind half and half, the grid three across with strips 34 pixels tall drawn across their cells
(`Cells` with `stretch`), the range's own set outlined (not given: only a click gives one), and one line
naming the picked set and its palette with "Use this set" and the star at its right. Where the picked
texture's colours come from shows once a texture is picked; a texture naming a palette of its own is
one line, "ⓘ …", cut to fit, the whole sentence its tip; "N of 255 SubPalettes" under it, wrapping;
what to wear under it, with "Wear under it" at the right; the clash; at the foot "ⓘ ACE sends colour
ranges in steps of 8…", the whole sentence its tip, with "Got it". The range bar's own windows and
numbers are as decided (`docs/Appearance editor.md`, "The range bar's windows and numbers").

**Where the work happens**: nothing new is read. The grids show the thumbnails and strips the panel
already asks its worker for (`want_visible`, `Worker.strips`), drawn smaller by `Cells` as they are
painted; who uses a texture comes from the facts the worker reads once per dat (`Worker.facts`).
"""
from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt
from PySide6.QtGui import QPalette, QPen, QPixmap
from PySide6.QtWidgets import (QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QStyledItemDelegate, QStyle, QToolButton, QToolTip, QVBoxLayout, QWidget)

import shiboken6

from core.dat import dress
from core.roomy import Elided, Flow

from . import templates as _templates
from .templates import TemplatePane
from .textures import TexturePane
from .wearing import WearPane, eights

PICTURE = 44                        # the picked surface's picture
TEX_CELL = 64                       # a texture's cell, at least: four across at about 300 pixels
TEX_ACROSS = 4
PAL_ACROSS = 3                      # colour sets across
PAL_HIGH = 34                       # a set's strip, as tall as the panel draws it
PAL_ROWS = 3                        # rows of sets the grid shows at least
CARD_SLIDER = 60                    # a slider in the picked range's box, at least: its line stretches it
NAMES_SHOWN = 2                     # users named on the picked texture's line before "more…"
MORE_LIMIT = 60                     # users listed in the pop-up, then how many more
NO_SURFACE = "No surface picked"
ANY_COLOUR = "Any colour"
CLEAR_TIP = "The colour sought: click to look for any colour again"
NO_COLOUR_TIP = "No colour sought: \"Colour…\" puts first the textures nearest one you pick"
RANGE_LINE = "Click a range to pick it. Drag inside one to split it."
RANGE_TIP = "Click a range to pick it: its palettes show below, click one to use it. Drag inside a range to split it"
STEPS_LINE = "ⓘ ACE sends colour ranges in steps of 8…"
TEXTURE_FIRST = "Pick a texture of a part to see where its colours come from"
OWN_PALETTE = "names a palette of its own"      # the texture's sentence that becomes the ⓘ line
PIECE_KIND = "from the base palette"
ADDED_KIND = "added by you"
SPLIT_SMALL = "Split is greyed: 8 colours are the fewest a range can have."
SPLIT_FULL = (f"Split is greyed: a body carries at most {dress.MAX_SUBPALETTES} SubPalettes, "
              "and this one has them all.")
NO_JOIN = "Join is greyed: no range starts where this one ends."
NO_JOIN_ADDED = "Join is greyed: colours added are not joined; remove one and give the other more colours."
NO_GROUPS = "Group's is greyed: this range already takes its group's set."
SETS = "Colour sets"
FIND_SET = "Search a set or a palette"
NO_SET = "No set picked: click one to use it"


def empty(layout):
    """Take every item out of a layout, its own layouts emptied and let go too; the widgets stay
    where they were, to be laid out again. The widgets taken, in order."""
    taken = []
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            taken.append(item.widget())
        inner = item.layout()
        if inner is not None:
            taken += empty(inner)
            inner.setParent(None)
            shiboken6.delete(inner)
    return taken


def let_go_layout(widget):
    """The widget's layout gone, its widgets kept, so another can be set. The widgets taken."""
    lay = widget.layout()
    if lay is None:
        return []
    taken = empty(lay)
    shiboken6.delete(lay)
    return taken


def laid(layout):
    """Every widget a layout holds, its own layouts' too."""
    out = set()
    for k in range(layout.count()):
        item = layout.itemAt(k)
        if item.widget() is not None:
            out.add(item.widget())
        elif item.layout() is not None:
            out |= laid(item.layout())
    return out


def hide_left_over(taken, layout):
    """What a layout held and no longer does (a form's own labels) goes; it would stand where
    it stood, over what is laid out now."""
    kept = laid(layout)
    for w in taken:
        if w not in kept and not w.isHidden():
            w.hide()
            w.deleteLater()


class Cells(QStyledItemDelegate):
    """A grid's cell as its picture alone, the picked one outlined; the words it had are its tip."""

    def __init__(self, view, stretch=False):
        super().__init__(view)
        self.view = view
        self.stretch = stretch        # a palette's strip drawn across the whole cell, its height kept

    def sizeHint(self, _option, _index):
        return self.view.gridSize()

    def paint(self, painter, option, index):
        cell = option.rect
        icon = index.data(Qt.DecorationRole)
        inner = cell.adjusted(3, 3, -3, -3)
        if icon is not None and not icon.isNull() and self.stretch:
            high = min(self.view.iconSize().height(), inner.height())
            at = QRect(inner.left(), inner.center().y() - high // 2, inner.width(), high)
            painter.drawPixmap(at, icon.pixmap(icon.availableSizes()[0] if icon.availableSizes() else at.size()))
        elif icon is not None and not icon.isNull():
            size = self.view.iconSize().boundedTo(inner.size())
            pm = icon.pixmap(size)
            got = pm.size() / max(pm.devicePixelRatio(), 1.0)
            at = QRect(0, 0, got.width(), got.height())
            at.moveCenter(inner.center())
            painter.drawPixmap(at, pm)
        if option.state & QStyle.State_Selected:
            painter.save()
            painter.setPen(QPen(option.palette.highlight().color(), 2))
            painter.drawRect(cell.adjusted(1, 1, -2, -2))
            painter.restore()

    def helpEvent(self, event, view, option, index):
        if event.type() == QEvent.ToolTip and index.isValid():
            words = index.data(Qt.ToolTipRole) or index.data(Qt.DisplayRole)
            if words:
                QToolTip.showText(event.globalPos(), str(words), view)
                return True
        return super().helpEvent(event, view, option, index)


class Across(QObject):
    """Keeps a grid's cells `across` to its width (at least `least`, more as it widens, when
    `grow`), each `high` tall plus room: the grid is never wider than its pane. With `stretch`
    each picture is drawn across its whole cell (a palette's strip), not kept to its shape."""

    def __init__(self, view, across, least, high, grow=True, stretch=False):
        super().__init__(view)
        self.view, self.across, self.least, self.high, self.grow = view, across, least, high, grow
        view.setItemDelegate(Cells(view, stretch))
        view.setWordWrap(False)
        # the scroll bar always there: the cells' width never shows or hides it, so a new width
        # never makes another (a grid that did went back and forth for ever)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.fitting = False
        view.viewport().installEventFilter(self)
        self.fit()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and not self.fitting:
            self.fitting = True
            try:
                self.fit()
            finally:
                self.fitting = False
        return False

    def fit(self):
        room = max(self.view.viewport().width() - 2, self.least)
        across = max(self.across, room // self.least) if self.grow else self.across
        w = max(room // across, 12)
        size = QSize(w, self.high + 6)
        if size != self.view.gridSize():
            self.view.setGridSize(size)
            self.view.setIconSize(QSize(w - 6, self.high))


class EndElided(Elided):
    """One line cut at its end, the whole of it its tip: the picked texture's line keeps its start."""

    def _fit(self):
        room = max(self.width() - 6, 0)
        QLabel.setText(self, self.fontMetrics().elidedText(self.full(), Qt.ElideRight, room) if room else self.full())


class CleanTextures(TexturePane):
    """The Textures heading of the Appearance editor's tab: today's pane, laid out as drawn."""

    def __init__(self, this_part, model, icon_size, parent=None):
        super().__init__(this_part, model, icon_size, parent)
        taken = let_go_layout(self)
        self.what.hide()                          # its words are the grid's tip (`apptab.py`)
        self.back.setText("Put this texture back")
        self.back.setToolTip(self.head_back.toolTip())
        self.head_back.hide()                     # the one at the foot does the same
        # the picked surface, one line
        self.surface_pic = QLabel()
        self.surface_pic.setFixedSize(PICTURE, PICTURE)
        self.surface_pic.setAlignment(Qt.AlignCenter)
        self.surface_name = Elided()
        self.surface_name.setText(NO_SURFACE)
        self.surface_facts = Elided()
        surf = QHBoxLayout()
        surf.setContentsMargins(0, 0, 0, 0)
        surf.addWidget(self.surface_pic)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(self.surface_name)
        words.addWidget(self.surface_facts)
        surf.addLayout(words, 1)
        # the search, and who uses it
        self.used.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.used.setMinimumContentsLength(8)
        self.find.setPlaceholderText("Search textures")
        self.find.setToolTip("Search textures: hex digits of an id, a name of a weenie using it, or a "
                             "Setup's or wearable's id")
        search = QHBoxLayout()
        search.setContentsMargins(0, 0, 0, 0)
        search.addWidget(self.find, 3)
        search.addWidget(self.used, 2)
        # Colour…, the colour sought, Same size only: tool buttons, as narrow as their words (a push
        # button is never narrower than the style's least, which left the row wider than the pane)
        for old in (self.colour, self.no_colour):
            old.hide()
            old.deleteLater()
        self.colour = QToolButton()
        self.colour.setText("Colour…")
        self.colour.setToolTip("Put first the textures whose colours come nearest one picked")
        self.colour.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.colour.clicked.connect(self._pick_colour)
        self.no_colour = QToolButton()
        self.no_colour.setAutoRaise(True)
        self.no_colour.setText(ANY_COLOUR)
        self.no_colour.setToolTip(NO_COLOUR_TIP)
        self.no_colour.setEnabled(False)
        self.no_colour.clicked.connect(lambda _c=False: self.set_colour(None))
        colour = QHBoxLayout()
        colour.setContentsMargins(0, 0, 0, 0)
        colour.addWidget(self.colour)
        colour.addWidget(self.no_colour)
        colour.addStretch(1)
        colour.addWidget(self.same_size)
        self.note.setWordWrap(True)
        self.note.setVisible(False)
        said = self.note.setText          # how far the facts have been read: shown only while it says something

        def note(text, said=said):
            said(text)
            self.note.setVisible(bool(text))
        self.note.setText = note
        # the grid: pictures alone
        Across(self.grid, TEX_ACROSS, TEX_CELL, TEX_CELL - 8)
        self.grid.setMinimumHeight(2 * (TEX_CELL + 4))
        # the picked texture, one line, and every user in a pop-up
        self.picked_line = EndElided()
        self.more = QToolButton()
        self.more.setText("more…")
        self.more.setAutoRaise(True)
        self.more.clicked.connect(self._show_more)
        self.more.hide()
        line = QHBoxLayout()
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.picked_line, 1)
        line.addWidget(self.more)
        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.addWidget(self.back)
        foot.addStretch(1)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addLayout(surf)
        v.addLayout(search)
        v.addLayout(colour)
        v.addWidget(self.note)
        v.addWidget(self.grid, 1)
        v.addLayout(line)
        v.addLayout(foot)
        hide_left_over([w for w in taken if w is not self.what], v)
        self.users = []               # every user of the picked texture's, as named in the pop-up

    def set_colour(self, rgb):
        super().set_colour(rgb)
        self.colour.setText("Colour…")
        if rgb:
            self.no_colour.setText(f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}  ×")
            self.no_colour.setToolTip(CLEAR_TIP)
        else:
            self.no_colour.setText(ANY_COLOUR)
            self.no_colour.setToolTip(NO_COLOUR_TIP)

    def show_surface(self, picture, name, facts):
        """The picked surface's line: its texture's picture now (a QPixmap or None), "<part> ·
        <surface>", and the texture's hex and size."""
        self.surface_pic.setPixmap(picture.scaled(PICTURE, PICTURE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                                   if picture is not None and not picture.isNull() else QPixmap())
        self.surface_name.setText(name)
        self.surface_facts.setText(facts)

    def show_picked_texture(self, words, users):
        """The line under the grid, and every user for "more…"."""
        self.picked_line.setText(words)
        self.users = list(users)
        self.more.setVisible(len(self.users) > NAMES_SHOWN)
        self.more.setToolTip(self.users_text())

    def users_text(self):
        shown = self.users[:MORE_LIMIT]
        rest = len(self.users) - len(shown)
        return "\n".join(shown) + (f"\n… and {rest:,} more" if rest > 0 else "")

    def _show_more(self):
        QToolTip.showText(self.more.mapToGlobal(self.more.rect().bottomLeft()), self.users_text(), self.more)



def number(lab):
    """A slider's live number at the right of its line, read, not typed."""
    lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    lab.setMinimumWidth(lab.fontMetrics().horizontalAdvance("0000") + 4)
    return lab


def muted(label):
    """A label in the dimmed text colour, the theme's as it changes."""
    label.setForegroundRole(QPalette.PlaceholderText)
    return label


def same_widths(buttons):
    """Buttons sharing one line in equal widths, each at least as wide as its own words."""
    least = max(b.fontMetrics().horizontalAdvance(b.text()) for b in buttons) + 12
    for b in buttons:
        b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        b.setMinimumWidth(least)


class CleanWear(WearPane):
    """The Colours heading of the Appearance editor's tab: today's pane, laid out as drawn."""

    def __init__(self, label_of=None, parent=None):
        super().__init__(label_of, parent)
        self.card_parts = {}          # the picked range's box, for whoever reads it: its words and buttons
        v = self.layout()
        taken = empty(v)
        v.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.addRow(self.base_row, self.base_pick)
        form.addRow(self.option_row, self.option)
        shade = QHBoxLayout()
        shade.addWidget(self.shade, 1)
        shade.addWidget(self.shade_text)
        form.addRow("Shade:", shade)
        self.bar_help.setText(RANGE_LINE)
        f = self.bar_help.font()
        f.setBold(False)
        self.bar_help.setFont(f)
        muted(self.bar_help)
        self.bar_help.setToolTip(RANGE_TIP)
        self.tex_head.setToolTip(TEXTURE_FIRST)
        self.bar.setToolTip(TEXTURE_FIRST)
        self.tex_head.hide()
        # the picked range in one framed box
        self.card = QFrame()
        self.card.setFrameShape(QFrame.StyledPanel)
        cv = QVBoxLayout(self.card)
        cv.setContentsMargins(6, 4, 6, 6)
        cv.addWidget(self.sel_box)
        self.card.hide()
        # the colour sets: a heading with the count at its right, the search and the kind half and
        # half, the grid three across, the picked set's line with Use this set and the star
        self._lay_sets()
        self.own_line = EndElided()
        self.own_line.hide()
        self.count.setWordWrap(True)  # "N of 255 SubPalettes on this body" under it, never wider than the pane
        under = QHBoxLayout()
        under.addWidget(self.under_pick, 1)
        under.addWidget(self.under_add)
        self.steps_tip = ""
        self.snap_text.setWordWrap(False)
        self.snap_text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.snap_ok.setText("Got it")
        for w in (self.what,):
            v.addWidget(w)
        v.addLayout(form)
        v.addWidget(self.groups)
        v.addWidget(self.bar_help)
        v.addWidget(self.bar)
        v.addWidget(self.card)
        v.addWidget(self.grid, 1)
        v.addWidget(self.own_line)
        v.addWidget(self.count)
        v.addWidget(self.tex_head)
        v.addWidget(self.tex_box)
        v.addLayout(under)
        v.addWidget(self.under_box)
        v.addWidget(self.clash)
        v.addStretch(1)
        v.addWidget(self.snap_note)
        hide_left_over([w for w in taken if w not in (self.snap_note, self.tex_head, self.sel_box)], v)

    def _lay_sets(self):
        pg = self.grid
        empty(pg.layout())
        lay = pg.layout()
        pg.what.hide()                # its words are the heading's tip
        pg.title.setText(SETS)
        self.sets_count = muted(QLabel(""))
        self.sets_count.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        head = QHBoxLayout()
        head.addWidget(pg.title, 1)
        head.addWidget(self.sets_count)
        pg.find.setPlaceholderText(FIND_SET)
        pg.find.setToolTip("A set's or a palette's id (0x0F... or 0x04...)")
        find = QHBoxLayout()
        for w in (pg.find, pg.kind):
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            w.setMinimumWidth(60)
            find.addWidget(w, 1)
        self.set_line = muted(EndElided())
        pg.star.setText("★")
        pg.star.setAccessibleName("Favourite")
        picked = QHBoxLayout()
        picked.addWidget(self.set_line, 1)
        picked.addWidget(pg.take)
        picked.addWidget(pg.star)
        lay.addLayout(head)
        lay.addLayout(find)
        lay.addWidget(pg.grid, 1)
        lay.addLayout(picked)
        Across(pg.grid, PAL_ACROSS, 36, PAL_HIGH, grow=False, stretch=True)
        pg.grid.setMinimumHeight(PAL_ROWS * (PAL_HIGH + 6) + 8)
        pg.grid.currentItemChanged.connect(lambda *_a: self._set_line())
        for sig in (pg.kind.currentIndexChanged, pg.find.textChanged):
            sig.connect(lambda *_a: self._sets_filled())     # after the grid's own: it has filled again
        self._set_line()

    def show(self, info):
        super().show(info)
        whole = self.snap_text.text()
        self.steps_tip = whole
        self.snap_text.setText(STEPS_LINE)
        self.snap_text.setToolTip(whole)
        self.snap_note.setToolTip(whole)

    def _readout(self):
        super()._readout()
        picked = self.texture is not None
        text = self.tex_head.text()
        own = picked and OWN_PALETTE in text
        self.own_line.setText("ⓘ " + text if own else "")
        self.own_line.setVisible(own)
        self.tex_head.setVisible(picked and not own)
        self.tex_box.setVisible(picked)

    # ---- the colour sets --------------------------------------------------------------------
    def _ask_grid(self, first, count, then):
        super()._ask_grid(first, count, then)
        self.grid.title.setText(SETS if then is None else f"{SETS} for {first} to {first + count - 1}")
        self._sets_filled()

    def strips(self, got):
        super().strips(got)
        self._sets_filled()

    def _range_set(self):
        """The set the picked range takes now (its own, or its group's), or None."""
        tag, info = self.picked_block(), self.info or {}
        try:
            if tag is not None and tag[0] == "piece":
                grp = info["groups"][tag[1]]
                return grp["pieces"][tag[2]][2] or grp["set"]
            if tag is not None and tag[0] == "added":
                return self.extra[tag[1]][0]
        except (KeyError, IndexError):
            return None
        return None

    def _sets_filled(self):
        """The grid filled again: its count at the heading's right, the range's own set outlined."""
        pg = self.grid
        reading = not pg.rows
        self.sets_count.setText("" if reading else f"{pg.grid.count():,}")
        self.sets_count.setToolTip("" if reading else f"{pg.grid.count():,} of {len(pg.rows):,} sets shown")
        pg.title.setToolTip(pg.what.text())
        want = self._range_set()
        if want is not None and pg.grid.currentItem() is None:
            for r in range(pg.grid.count()):
                it = pg.grid.item(r)
                if it.data(Qt.UserRole) == want:
                    pg.grid.setCurrentItem(it)        # outlined, not given: only a click gives a set
                    break
        self._set_line()

    def _set_line(self):
        pg = self.grid
        it = pg.grid.currentItem()
        if it is None:
            self.set_line.setText(NO_SET)
            return
        sid = it.data(Qt.UserRole)
        pid = next((p for s, _n, p, _c, _m in pg.rows if s == sid), None)
        self.set_line.setText(f"0x{sid:08X}" + (f" · palette 0x{pid:08X}" if pid is not None else ""))

    # ---- the picked range: one framed box ------------------------------------------------------
    def _build(self, info, full):
        for k in range(self.sel_rows.count()):       # the old box's rows out of sight now, gone later
            w = self.sel_rows.itemAt(k).widget()
            if w is not None:
                w.hide()
        super()._build(info, full)
        for k in range(self.sel_rows.count()):
            w = self.sel_rows.itemAt(k).widget()
            if isinstance(w, QLabel) and w.text().startswith("Range group"):
                w.hide()              # said in the box's first line's tip
        self.card.setVisible(self.sel_rows.count() > 0)

    def _piece_row(self, g, i, o, n, own, pid, rgb, grp, full):
        w = super()._piece_row(g, i, o, n, own, pid, rgb, grp, full)
        got = self._taken(w)          # the range's words, its set, Group's, where, the number, Split, Join
        _words, pal, reset, at, at_text, cut, glue = got
        _words.hide()
        _words.deleteLater()
        self._label_button(pal, own, pid, rgb, grp["set"])
        why = []
        if not cut.isEnabled():
            cut.setToolTip(SPLIT_FULL if full else SPLIT_SMALL)
            why.append(cut.toolTip())
        if not glue.isEnabled():
            glue.setToolTip(NO_JOIN)
            why.append(NO_JOIN)
        if not reset.isEnabled():
            reset.setToolTip(NO_GROUPS)
            why.append(NO_GROUPS)
        self._card(w, o, n, PIECE_KIND, f"Range group {g + 1}, piece {i + 1}",
                   [("Split at", at, at_text)], pal, (cut, glue, reset), why)
        return w

    def _extra_row(self, k, ext):
        w = super()._extra_row(k, ext)
        got = self._taken(w)          # Added: colours, its set, Remove; From, first, its number, colours, size, its number
        _added, pal, gone, _from, first, first_text, _colours, size, size_text = got
        for x in (_added, _from, _colours):
            x.hide()
            x.deleteLater()
        ps, o, n = self.extra[k]
        (_o, _n, _own, pid, rgb), = ext["pieces"]
        self._label_button(pal, ps, pid, rgb, ps)
        # where to split: a colour inside the range, in steps of 8, the cut shown on the bar as it moves
        at = eights(o + 8, max(o + 8, o + n - 8), o + max(8, n // 2 // 8 * 8))
        at.setEnabled(n >= 16)
        at.setToolTip("Where to split these colours: a colour inside them, in steps of 8")
        at_text = QLabel(str(at.value() * 8))
        at.valueChanged.connect(lambda v: at_text.setText(str(v * 8)))
        at.valueChanged.connect(lambda v: self.bar.preview(("added", k), cut=v * 8))
        cut = QPushButton("Split")
        cut.setEnabled(n >= 16 and not self.full)
        cut.setToolTip("Two ranges of colours added, each keeping this set: each its own SubPalette")
        cut.clicked.connect(lambda _c=False: self._split_added(k, at.value() * 8))
        glue = QPushButton("Join")
        glue.setEnabled(False)
        glue.setToolTip(NO_JOIN_ADDED)
        why = []
        if not cut.isEnabled():
            cut.setToolTip(SPLIT_FULL if self.full else SPLIT_SMALL)
            why.append(cut.toolTip())
        why.append(NO_JOIN_ADDED)
        self.added_split = (at, cut)
        self._card(w, o, n, ADDED_KIND, f"Added colours {k + 1}",
                   [("Starts at", first, first_text), ("How many", size, size_text), ("Split at", at, at_text)],
                   pal, (cut, glue, gone), why)
        return w

    def _split_added(self, k, at):
        """Split pressed on colours added: two ranges, each keeping the set; one step to undo."""
        if 0 <= k < len(self.extra) and not self.full:
            self._bar_split(("added", k), at)

    @staticmethod
    def _label_button(b, own, pid, rgb, group_set):
        """The range's palette as a line: its strip and its hex; the set it is from, and whether it is
        the group's, in its tip. A click shows the range's sets in the grid."""
        WearPane._label_button(b, own, pid, rgb, group_set)
        b.setText(f"0x{pid:08X}")
        b.setFlat(True)
        b.setStyleSheet("text-align: left; padding: 1px 2px;")
        b.setToolTip(f"Palette 0x{pid:08X} from set 0x{(own or group_set):08X}"
                     + ("" if own else ", the group's") + ". Pick a palette set for these colours in the palette grid")

    @staticmethod
    def _taken(w):
        """Every widget in the row's layouts, in order, the layouts let go."""
        out = []

        def walk(lay):
            for k in range(lay.count()):
                item = lay.itemAt(k)
                if item.widget() is not None:
                    out.append(item.widget())
                elif item.layout() is not None:
                    walk(item.layout())
        walk(w.layout())
        let_go_layout(w)
        return out

    def _card(self, w, o, n, kind, where, sliders, pal, buttons, why):
        """The picked range's box: "Colours <o> to <last> · <n> colours · <kind>", a line a slider
        (its label, the slider, its number), "Palette" with the strip and its hex, the three buttons
        on one line in equal widths, and under them why a greyed one is greyed."""
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        first = Flow()
        head = QLabel(f"Colours {o} to {o + n - 1}")
        bold = head.font()
        bold.setBold(True)
        head.setFont(bold)
        head.setToolTip(where)
        rest = muted(QLabel(f"· {n} colours · {kind}"))
        rest.setWordWrap(True)
        rest.setToolTip(where)
        first.addWidget(head)
        first.addWidget(rest)
        v.addLayout(first)
        g = QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(6)
        g.setColumnStretch(1, 1)
        for r, (words, slider, text) in enumerate(sliders):
            slider.setMinimumWidth(CARD_SLIDER)
            g.addWidget(QLabel(words), r, 0)
            g.addWidget(slider, r, 1)
            g.addWidget(number(text), r, 2)
        g.addWidget(QLabel("Palette"), len(sliders), 0)
        g.addWidget(pal, len(sliders), 1, 1, 2)
        v.addLayout(g)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        same_widths(buttons)
        for b in buttons:
            row.addWidget(b, 1)
        v.addLayout(row)
        said = muted(QLabel(" ".join(why)))
        said.setWordWrap(True)
        small = said.font()
        small.setPointSizeF(small.pointSizeF() * 0.9)
        said.setFont(small)
        v.addWidget(said)
        said.setVisible(bool(why))
        self.card_parts = {"head": head, "rest": rest, "sliders": [(words, s) for words, s, _t in sliders],
                           "numbers": [g.itemAtPosition(r, 2).widget() for r in range(len(sliders))],
                           "palette": pal, "buttons": list(buttons), "why": said}


SAVE_BUTTON_TIP = ("Save what is shown into the mod's json folder, under the Name and ClothingBase above: "
                   "live on the server at once")


class CleanTemplates(TemplatePane):
    """The Templates heading of the Appearance editor's tab, as decided: the pane (`templates.py`: the line saying where a save goes; Name and
    ClothingBase; the filter; the list in its three groups, "Your templates", "Project: <name>" and
    "Templates folder"; Open, "Use on the open weenie", "New weenie…" and "Copy to the templates
    folder", which writes only into Documents\\ACToolkit\\Templates, never the mod's folder - his,
    step 14, items 20 and 21) with "Save template" as a button under the form."""

    def _after_form(self, layout):
        # the button of File's "Save template" row: greyed with it, the same tip
        self.save_button = QPushButton(_templates.SAVE_TEMPLATE)
        self.save_button.clicked.connect(lambda _c=False: self.save.trigger())
        self.save.changed.connect(self._save_lit)
        self._save_lit()
        layout.addWidget(self.save_button)

    def _save_lit(self):
        self.save_button.setEnabled(self.save.isEnabled())
        self.save_button.setToolTip(self.save.toolTip() or SAVE_BUTTON_TIP)
