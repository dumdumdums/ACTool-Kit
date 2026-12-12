"""The weenie's Inspector: the right pane of a weenie tab (this panel's notes, "Decided",
passes 1 and 2; "let's also include the icon that goes with the weenie,
and move the edit appearance and edit icon buttons to the inspector").

What it shows, top to bottom: the weenie's icon beside its name and "<WCID> · <kind>", the 3D
view (`core.look3d.LookView`, made by the tab and handed in), then labelled rows in groups,
a thin line between groups as the game's ID panel groups them, spells and property words as
coloured words on wrapping lines, a creature's Health, Stamina and Mana as three boxes side
by side (pass 2), its six attributes as a grid and its weaknesses as a small table under the
heads Weapon and Spell (pass 2), and one line at the foot: base values, no
enchantments, and for a creature where its vitals' formulas came from when not the dat. "Edit appearance" and "Edit Icon" sit under it, at the
pane's foot (`weenietab.py`, `side`).

**Draws, works nothing out.** The rows are `core.weenie.inspectrows.rows_of`'s (pure, its
own suite); this widget lays out the `Inspect` it is given. Where the work happens: on the
window's thread, when the weenie is shown, read again or edited (`WeenieTab._inspect`); the
rows are worked out every time (well under a millisecond on the largest fixture) and the
widgets are built again only when the rows differ from those shown.

Colours: a spell in the palette's link colour, a property word in a teal of its own picked
for the window's lightness (Night and Light, each checked for contrast in
`tests/test_weenie_inspector.py`); the labels in `core.theme.secondary`. A change of theme
draws the rows again.
"""
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from core import theme
from core.roomy import Flow
from core.weenie.inspectrows import OTHER, SPELL, TABLE_HEAD, Inspect

ICON_SHOWN = 48                       # the icon's box beside the name (the drawing's)
LABEL_MOST = 120                      # a row's label column at the most: its longest label, wrapped past this
PROPERTY_NIGHT, PROPERTY_LIGHT = "#7fd4c1", "#00695c"
EMPTY = "Open a weenie to see it here"
SPELL_KEY = " spell"                  # a weakness's spell figure in `row_labels`: "<type> spell"; its weapon figure "<type>"


def property_colour(palette):
    """The colour of a property word on this palette's window: a teal that reads on it."""
    return QColor(PROPERTY_NIGHT if palette.color(QPalette.Window).lightness() < 128 else PROPERTY_LIGHT)


def spell_colour(palette):
    return palette.color(QPalette.Link)


def shape(inspect):
    """What decides which widgets an `Inspect` needs: its groups' headings, their labels in order,
    the words of every Spells and Properties row and the text of an unlabelled row. Two with the
    same shape differ only in values, which are put in place (`_refill`)."""
    return tuple((g.heading, tuple((r.label, r.words, r.text if not r.label else None) for r in g.rows),
                  tuple(c[0] for c in g.grid), tuple(b[0] for b in g.boxes), tuple(t[0] for t in g.table))
                 for g in inspect.groups) + (inspect.kind, bool(inspect.foot))


class _RowsScroll(QScrollArea):
    """The rows' scroll area: the rows as wide as its view and as tall as that width makes
    their wrapped lines (`fit`, each time the rows are laid out or the pane resized). A
    resizable scroll area did not ask the rows their height for its width, which left the
    rows' box empty or with wide gaps between rows."""

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(False)
        self._fitting = False

    def setWidget(self, widget):
        super().setWidget(widget)
        widget.installEventFilter(self)       # the rows laid out again: fitted again

    def eventFilter(self, obj, event):
        if obj is self.widget() and event.type() == QEvent.LayoutRequest:
            self.fit()
        return super().eventFilter(obj, event)

    def fit(self):
        body = self.widget()
        if body is None or self._fitting:
            return
        self._fitting = True
        try:
            lay = body.layout()
            w = max(1, self.viewport().width())
            lay.activate()
            h = max(lay.totalHeightForWidth(w), lay.totalMinimumSize().height())
            body.resize(w, h)
            self.setMaximumHeight(h + 2 * self.frameWidth())      # short rows: the view takes what is left
        finally:
            self._fitting = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()


class WeenieInspector(QWidget):
    """The icon and name, the view, the rows. `show_rows(inspect)` puts an `Inspect` up;
    `set_icon(pixmap, tip)` the picture beside the name. `shown` is said each time it is shown:
    the tab asks the dat for what it needs only while it is (`WeenieTab._dat_facts`)."""
    shown = Signal()

    def __init__(self, view, parent=None):
        super().__init__(parent)
        self.view = view
        self.shown_rows = None            # the Inspect drawn now
        self.builds = 0                   # how many times the rows' widgets were made (the suite reads it)
        self.label_width = LABEL_MOST     # the label column of the rows drawn: their longest label's width
        self.row_labels = {}              # label -> the value's widget, of the rows drawn
        self._labels = {}                 # label -> its own label widget
        self.updates = 0                  # how many times only the values were put in place (the suite reads it)
        self.foot = None                  # the last line, of the rows drawn
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.head = QWidget()
        h = QHBoxLayout(self.head)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        self.icon = QLabel()
        self.icon.setFixedSize(ICON_SHOWN, ICON_SHOWN)
        self.icon.setAlignment(Qt.AlignCenter)
        self.icon.setObjectName("inspectoricon")
        self.icon.setStyleSheet("QLabel#inspectoricon { border: 1px solid palette(mid); }")
        h.addWidget(self.icon)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name = QLabel(EMPTY)
        self.name.setWordWrap(True)
        f = self.name.font()
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() * 1.15)
        self.name.setFont(f)
        self.name.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.sub = theme.secondary(QLabel(""))
        names.addWidget(self.name)
        names.addWidget(self.sub)
        h.addLayout(names, 1)
        v.addWidget(self.head)
        v.addWidget(view, 1)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 4, 0)
        self.body_lay.setSpacing(6)
        self.scroll = _RowsScroll()
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.body)
        v.addWidget(self.scroll, 3)        # the rows take three parts of the height to the view's one, at most their own
        self.scroll.hide()

    # ---- what the tab gives it -----------------------------------------------------------
    def set_icon(self, pixmap, tip=""):
        if pixmap is None or pixmap.isNull():
            self.icon.clear()
        else:
            self.icon.setPixmap(pixmap)
        self.icon.setToolTip(tip)

    def show_rows(self, inspect, force=False):
        """Put `inspect` up: nothing done when it is what is shown; only the values' words
        changed when its rows are the same rows (an edit of a value, the usual case); else
        the rows made again. Whether anything changed."""
        inspect = inspect or Inspect()
        if inspect == self.shown_rows and not force:
            return False
        same = not force and self.shown_rows is not None and shape(inspect) == shape(self.shown_rows)
        self.shown_rows = inspect
        self.name.setText(inspect.name or (EMPTY if not inspect.sub else ""))
        self.sub.setText(inspect.sub)
        if same:
            self._refill(inspect)
        else:
            self._build(inspect)
        return True

    def _refill(self, inspect):
        """The same rows with other values: each value's words and tip put in place."""
        self.updates += 1
        for g in inspect.groups:
            for row in g.rows:
                if row.label and not row.words:
                    w = self.row_labels.get(row.label)
                    if w is not None:
                        w.setText(row.text)
                        w.setToolTip(row.tip)
                        self.label_tip(row.label, row.tip)
            for label, value, tip in g.grid + g.boxes:
                w = self.row_labels.get(label)
                if w is not None:
                    w.setText(value)
                    w.setToolTip(tip)
                    self.label_tip(label, tip)
            for label, weapon, spell, tip in g.table:
                for key, text in ((label, weapon), (label + SPELL_KEY, spell)):
                    w = self.row_labels.get(key)
                    if w is not None:
                        w.setText(text)
                        w.setToolTip(tip)
                self.label_tip(label, tip)
        if self.foot is not None:
            self.foot.setText(inspect.foot)
        self.scroll.fit()

    def label_tip(self, label, tip):
        lab = self._labels.get(label)
        if lab is not None:
            lab.setToolTip(tip)

    # ---- the rows ------------------------------------------------------------------------
    def _clear(self):
        while self.body_lay.count():
            item = self.body_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.row_labels = {}
        self._labels = {}
        self.foot = None

    def _build(self, inspect):
        self._clear()
        self.builds += 1
        has = inspect.kind != OTHER and bool(inspect.groups)
        self.scroll.setVisible(has)
        if not has:
            return
        pal = self.palette()
        self._dim = theme.secondary_colour(pal)
        fm = self.fontMetrics()
        self.label_width = min(LABEL_MOST, 6 + max((fm.horizontalAdvance(r.label) for g in inspect.groups
                                                    for r in g.rows if r.label and not r.words), default=0))
        for i, g in enumerate(inspect.groups):
            if i:
                line = QFrame()
                line.setFrameShape(QFrame.HLine)
                line.setFrameShadow(QFrame.Plain)
                line.setObjectName("inspectorgap")
                line.setFixedHeight(1)
                line.setStyleSheet("QFrame#inspectorgap { color: palette(mid); background: palette(mid); }")
                self.body_lay.addWidget(line)
            if g.heading:
                head = theme.secondary(QLabel(g.heading))
                f = head.font()
                f.setBold(True)
                f.setPointSizeF(f.pointSizeF() * 0.9)
                head.setFont(f)
                self.body_lay.addWidget(head)
            if g.boxes:
                self.body_lay.addWidget(self._boxes(g.boxes))
            if g.table:
                self.body_lay.addWidget(self._table(g.table))
            if g.rows:
                self.body_lay.addWidget(self._rows(g.rows, pal))
            if g.grid:
                self.body_lay.addWidget(self._grid(g.grid))
        if inspect.foot:
            self.foot = theme.secondary(QLabel(inspect.foot))
            self.foot.setWordWrap(True)
            self.body_lay.addWidget(self.foot)
        self.body_lay.addStretch(1)
        self.scroll.fit()

    def _rows(self, rows, pal):
        box = QWidget()
        box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)     # room to spare goes below, not between rows
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        n = 0
        for row in rows:
            if row.words:
                value = self._words(row.words, pal)
            else:
                value = QLabel(row.text)
                value.setWordWrap(True)
                value.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                value.setTextInteractionFlags(Qt.TextSelectableByMouse)
                value.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            if row.tip:
                value.setToolTip(row.tip)
            if row.label:
                label = self._dimmed(QLabel(row.label))
                label.setWordWrap(True)
                label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                if row.tip:
                    label.setToolTip(row.tip)
                if row.words:             # Spells and Properties: the label over its words, the words the whole width
                    grid.addWidget(label, n, 0, 1, 2)
                    n += 1
                    grid.addWidget(value, n, 0, 1, 2)
                else:
                    label.setFixedWidth(self.label_width)
                    grid.addWidget(label, n, 0, Qt.AlignTop)
                    grid.addWidget(value, n, 1)
                self.row_labels[row.label] = value
                self._labels[row.label] = label
            else:
                grid.addWidget(value, n, 0, 1, 2)
                self.row_labels[row.text] = value
            n += 1
        return box

    def _words(self, words, pal):
        holder = QWidget()
        flow = Flow(holder, gap=8)
        for w in words:
            lab = QLabel(w.text)
            colour = spell_colour(pal) if w.kind == SPELL else property_colour(pal)
            p = lab.palette()
            p.setColor(QPalette.WindowText, colour)
            lab.setPalette(p)
            lab.setProperty("colour", colour.name())
            if w.tip:
                lab.setToolTip(w.tip)
            flow.addWidget(lab)
        holder.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        return holder

    def _grid(self, cells):
        box = QWidget()
        box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(4)
        for n, (label, value, tip) in enumerate(cells):
            r, c = divmod(n, 2)
            a = self._dimmed(QLabel(label))
            b = QLabel(value)
            b.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for w in (a, b):
                w.setToolTip(tip)
            self._labels[label] = a
            grid.addWidget(a, r, c * 2)
            grid.addWidget(b, r, c * 2 + 1)
            self.row_labels[label] = b
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        return box

    def _boxes(self, cells):
        """Health, Stamina and Mana: a framed box each, side by side and sharing the width, the
        label small over the figure."""
        box = QWidget()
        box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        for label, value, tip in cells:
            cell = QFrame()
            cell.setObjectName("inspectorvital")
            cell.setStyleSheet("QFrame#inspectorvital { border: 1px solid palette(mid); border-radius: 3px; }")
            cell.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            v = QVBoxLayout(cell)
            v.setContentsMargins(6, 3, 6, 4)
            v.setSpacing(0)
            a = self._dimmed(QLabel(label))
            b = QLabel(value)
            f = b.font()
            f.setBold(True)
            f.setPointSizeF(f.pointSizeF() * 1.15)
            b.setFont(f)
            b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            for w in (a, b, cell):
                w.setToolTip(tip)
            v.addWidget(a)
            v.addWidget(b)
            row.addWidget(cell, 1)
            self._labels[label] = a
            self.row_labels[label] = b
        return box

    def _table(self, lines):
        """The weaknesses: a line per damage type, its label and two figures right-aligned under
        the column heads (Weapon, Spell), so the figures stand in columns and never wrap."""
        box = QWidget()
        box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        grid = QGridLayout(box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(2)
        for c, head in enumerate(TABLE_HEAD):
            h = self._dimmed(QLabel(head))
            h.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(h, 0, c + 1)
        for n, (label, weapon, spell, tip) in enumerate(lines, 1):
            a = self._dimmed(QLabel(label))
            cells = [a]
            for c, (key, text) in enumerate(((label, weapon), (label + SPELL_KEY, spell))):
                b = QLabel(text)
                b.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(b, n, c + 1)
                self.row_labels[key] = b
                cells.append(b)
            for w in cells:
                w.setToolTip(tip)
            grid.addWidget(a, n, 0)
            self._labels[label] = a
        grid.setColumnStretch(0, 1)
        return box

    def _dimmed(self, label):
        """A row's label in the theme's secondary grey (`core.theme.secondary_colour`, worked
        out once a build rather than once a label)."""
        p = label.palette()
        p.setColor(QPalette.WindowText, self._dim)
        label.setPalette(p)
        return label

    def showEvent(self, event):
        super().showEvent(event)
        self.shown.emit()

    def changeEvent(self, event):
        """A change of theme: the rows drawn again in its colours."""
        super().changeEvent(event)
        if event.type() == QEvent.PaletteChange and self.shown_rows is not None:
            self._build(self.shown_rows)
