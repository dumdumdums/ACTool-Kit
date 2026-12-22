"""The Ranges page's own widgets: the map of the WCID space, and the band dialogs.

Everything that decides what the map shows is `core/rangemap.py` (no widget):
this file paints what `View.layout` prepared - `paintEvent` loops over ready
lists and draws rectangles and words, and works nothing out - and turns the
mouse into `View`'s own moves (wheel: magnify about the pointer; drag: move;
click: pick). `relayout` runs when the survey, the size or the view changed.

**Colour.** A project's colour is one of `COLOURS`, seven mid-tones that read
on a light and on a dark window alike; the background, the words and the edges
come from the widget's own palette, so the map follows the theme. Colour never
says anything alone: every lane carries its project's name, the page has a
legend, and the line under the map says in words what is under the pointer.

The band dialogs only gather what he types: what is wrong with a band is said
by `core.projects.check_bands`, and what each band already holds comes from a
function the panel hands in (`Survey.holding`), so nothing here reads a file.
"""
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core.counting import counted
from core import projects as pj
from core import rangemap as rm
from core.roomy import Flow, narrow
from core.theme import DIM

# Mid-tones: each reads against white and against the night theme's #0f0a18.
COLOURS = ("#3d85c6", "#e08a1e", "#5aa13f", "#b0528a", "#2f9e9e", "#8c78c8", "#9c6b4a")
STRAY = "#e6c200"           # a weenie outside every range of its project
CLASH = "#d03030"           # where two ranges overlap
assert len(COLOURS) == rm.COLOURS

AXIS_H, STOCK_H, LANE_H, BAND_H, FILL_H = 18, 16, 38, 14, 14
GUTTER = 100                # the lane names, left of the line
EDGE = 6                    # left clear at the right, so the last range's edge shows
SELECT_LEAST = 4             # pixels the right button moves before a click is a drag
GRAB = 4                    # pixels either side of a range bar's end where the left button takes hold of it


class Elided(QLabel):
    """One line of words, cut with "…" when the label is narrower than they are;
    the whole of them is its tooltip (and `full`)."""

    def __init__(self, text=""):
        super().__init__()
        self.full = ""
        self.setFixedHeight(22)
        self.set_full(text)

    def set_full(self, text):
        self.full = text
        self.setToolTip(text)
        self._fit()

    def _fit(self):
        self.setText(self.fontMetrics().elidedText(self.full, Qt.ElideRight, max(10, self.width() - 4)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def minimumSizeHint(self):
        return QSize(40, 22)

    def sizeHint(self):
        return QSize(200, 22)


class RangeMap(QWidget):
    """The WCID space, drawn. Signals: `hovered(words)`, `clicked(Hit)` for a
    click that was not a drag, `menu(Hit, global point)` for a right click, and
    `selected(project, first, last, global point)` for a stretch dragged over with
    the right button held - the lane's project ("" on the stock
    lane and the axis) and the numbers from where the drag began to where it ended.

    A range bar's end taken with the left button (within GRAB pixels of it) is
    dragged: `stretching(project, range index, "first" or
    "last", number)` as it moves, `stretched(...)` when let go, `stretch_cancelled()`
    on Esc. The panel answers `stretching` with `show_stretch(first, last)`, what the
    range would become, drawn over the lane; this widget decides nothing about it."""
    hovered = Signal(str)
    clicked = Signal(object)
    menu = Signal(object, object)
    selected = Signal(str, int, int, object)
    stretching = Signal(str, int, str, int)
    stretched = Signal(str, int, str, int)
    stretch_cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = rm.View(rm.Space(pj.Survey([], {})), 600, self._measure)
        self.setMouseTracking(True)
        self.setMinimumWidth(160)
        self._press = self._dragged = None
        self._select = None                # (press x, now x, lane) while the right button drags
        self._edge = None                  # (lane, project, range index, "first" or "last") while an end is dragged
        self.stretch_shown = None          # (first, last) the range dragged would become, drawn
        self.setFocusPolicy(Qt.ClickFocus)  # Esc while an end is dragged
        self.setContextMenuPolicy(Qt.PreventContextMenu)     # the right button is read here: a click, or a drag
        self.layouts = 0                   # how many times it was laid out: a paint must add none
        self.relayout()

    def _measure(self, text):
        return self.fontMetrics().horizontalAdvance(text)

    @property
    def gutter(self):
        return min(GUTTER, int(self.width() * 0.25))

    def set_space(self, space):
        """Show another Space, keeping the zoom and the place (the panel picks again)."""
        old = self.view
        self.view = rm.View(space, max(50, self.width() - self.gutter - EDGE), self._measure)
        self.view.zoom, self.view.off = old.zoom, old.off
        self.view._clamp()
        self.relayout()

    def relayout(self):
        self.view.width = max(50, self.width() - self.gutter - EDGE)
        self.view._clamp()
        self.view.layout()
        self.layouts += 1
        self.setMinimumHeight(AXIS_H + STOCK_H + 6 + LANE_H * max(1, len(self.view.space.lanes)) + 4)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.relayout()

    # ---- where things are --------------------------------------------------------
    def lane_top(self, lane):
        return AXIS_H + (0 if lane == rm.STOCK else STOCK_H + 6 + LANE_H * lane)

    def lane_at(self, y):
        """rm.STOCK, a project lane's index, or None for the axis and below the lanes."""
        if AXIS_H <= y < AXIS_H + STOCK_H:
            return rm.STOCK
        i = (y - AXIS_H - STOCK_H - 6) // LANE_H
        return int(i) if y >= AXIS_H + STOCK_H + 6 and 0 <= i < len(self.view.space.lanes) else None

    def hit(self, pos):
        return self.view.at(pos.x() - self.gutter, self.lane_at(pos.y()))

    def x_of(self, number):
        """The widget's x where a number begins (for a test, and for nothing else)."""
        return self.gutter + self.view.px(self.view.space.left(number))

    def edge_at(self, pos):
        """(lane, project, range index, "first" or "last") of the range bar's end
        within GRAB pixels of `pos`, the nearest; None elsewhere."""
        lane = self.lane_at(pos.y())
        if not isinstance(lane, int) or lane == rm.STOCK or lane >= len(self.view.drawing.lanes):
            return None
        x, best = pos.x() - self.gutter, None
        for x0, x1, index, _words in self.view.drawing.lanes[lane].bars:
            for at, end in ((x0, "first"), (x1, "last")):
                gap = abs(x - at)
                if gap <= GRAB and (x1 - x0 > 2 * GRAB or (end == "last") == (x >= (x0 + x1) / 2)) \
                        and (best is None or gap < best[0]):
                    best = (gap, index, end)
        return None if best is None else (lane, self.view.space.lanes[lane].project, best[1], best[2])

    def edge_number(self, x, end):
        """The number an end dragged to widget x stands for: the last end ends just
        before the number there, the first end begins at it."""
        n, _gap = self.view.space.number_at((x - self.gutter) / self.view.k + self.view.off)
        return max(0, n - 1) if end == "last" else n

    def show_stretch(self, first, last=None):
        """Draw what the range being dragged would become (None: nothing)."""
        self.stretch_shown = None if first is None else (first, last)
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self._edge is not None:
            self._edge = self._press = None
            self.show_stretch(None)
            self.stretch_cancelled.emit()
            return
        super().keyPressEvent(event)

    # ---- the mouse ---------------------------------------------------------------
    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._edge is not None and event.buttons() & Qt.LeftButton:
            _lane, project, index, end = self._edge
            self.stretching.emit(project, index, end, self.edge_number(pos.x(), end))
            return
        if self._select is not None and event.buttons() & Qt.RightButton:
            self._select = (self._select[0], max(self.gutter, min(pos.x(), self.width() - 1)), self._select[2])
            a, b = self.selection()
            self.hovered.emit(f"{a:,} to {b:,}: let go to give these numbers a range")
            self.update()
            return
        if self._press is not None and event.buttons() & Qt.LeftButton:
            if self._dragged is not None or abs(pos.x() - self._press.x()) > 4:
                self.view.pan(pos.x() - (self._press if self._dragged is None else self._dragged).x())
                self._dragged = pos
                self.relayout()
            return
        if self.edge_at(pos) is not None:
            self.setCursor(Qt.SizeHorCursor)
        else:
            self.unsetCursor()
        self.hovered.emit(rm.describe(self.view, self.hit(pos)) if pos.x() >= self.gutter else
                          self._lane_words(self.lane_at(pos.y())))

    def _lane_words(self, lane):
        if lane == rm.STOCK:
            return "Stock ACE-World numbers: the darker, the more of the stretch is taken"
        if lane is None:
            return ""
        return self.view.space.survey.ranges_line(self.view.space.lanes[lane].project)

    def selection(self):
        """(first, last) of the stretch the right button has dragged over, or None."""
        if self._select is None:
            return None
        x0, x1 = sorted(self._select[:2])
        lane = self._select[2]
        a = self.view.at(x0 - self.gutter, lane)
        b = self.view.at(x1 - self.gutter, lane)
        return min(a.first, b.first), max(a.last, b.last)

    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        if event.button() == Qt.RightButton:
            if pos.x() >= self.gutter:
                self._select = (pos.x(), pos.x(), self.lane_at(pos.y()))
            return
        if event.button() == Qt.LeftButton:               # the middle button does nothing
            self._edge = self.edge_at(pos)
            if self._edge is not None:
                self.setFocus()
                return
            self._press, self._dragged = pos, None

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.RightButton:
            sel, span = self._select, self.selection()
            self._select = None
            self.update()
            if sel is None:
                return
            where = self.mapToGlobal(event.position().toPoint())
            if abs(sel[1] - sel[0]) <= SELECT_LEAST:              # a click, not a drag: the usual menu
                return self.menu.emit(self.hit(event.position().toPoint()), where)
            lanes, lane = self.view.space.lanes, sel[2]
            project = lanes[lane].project if isinstance(lane, int) and 0 <= lane < len(lanes) else ""
            return self.selected.emit(project, span[0], span[1], where)
        if self._edge is not None:
            _lane, project, index, end = self._edge
            self._edge = None
            self.show_stretch(None)
            return self.stretched.emit(project, index, end, self.edge_number(event.position().toPoint().x(), end))
        if self._press is None:
            return
        dragged, self._press, self._dragged = self._dragged, None, None
        pos = event.position().toPoint()
        if dragged is None and pos.x() >= self.gutter:
            self.clicked.emit(self.hit(pos))

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120.0
        if steps:
            self.view.zoom_at(event.position().x() - self.gutter, 1.25 ** steps)
            self.relayout()
        event.accept()

    def leaveEvent(self, event):
        self.hovered.emit("")

    # ---- drawing: only what was laid out --------------------------------------------
    def paintEvent(self, event):
        d, pal = self.view.drawing, self.palette()
        p = QPainter(self)
        text, base, dim = pal.color(QPalette.WindowText), pal.color(QPalette.Base), QColor(DIM)
        window = pal.color(QPalette.Window)
        p.fillRect(self.rect(), pal.color(QPalette.Window))
        g, w = self.gutter, d.width
        fm = p.fontMetrics()
        # the lane names
        p.setPen(text)
        p.drawText(QRectF(2, self.lane_top(rm.STOCK), g - 6, STOCK_H), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText("Stock ACE-World", Qt.ElideRight, g - 6))
        for i, lane in enumerate(d.lanes):
            p.setPen(QColor(COLOURS[lane.colour]))
            p.drawText(QRectF(2, self.lane_top(i), g - 6, LANE_H - 6), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(lane.project, Qt.ElideRight, g - 6))
        p.setClipRect(QRectF(g, 0, w, self.height()))
        p.translate(g, 0)
        bottom = self.lane_top(len(d.lanes)) if d.lanes else AXIS_H + STOCK_H
        # the folded gaps
        for x0, x1, words in d.joints:
            p.fillRect(QRectF(x0, AXIS_H, x1 - x0, bottom - AXIS_H), QBrush(dim, Qt.Dense6Pattern))
            if words:
                p.setPen(dim)
                p.drawText(QRectF(x0, 0, x1 - x0, AXIS_H), Qt.AlignCenter, words)
        p.setPen(dim)
        for x, words, ends in d.ticks:
            p.drawLine(int(x), AXIS_H - 4, int(x), AXIS_H)
            p.drawText(QRectF(x - 400 if ends else x + 2, 0, 398, AXIS_H - 2),
                       Qt.AlignVCenter | (Qt.AlignRight if ends else Qt.AlignLeft), words)
        # stock: grey, darker where more of the stretch is taken
        top = self.lane_top(rm.STOCK)
        for x0, x1, level in d.stock:
            c = QColor(dim)
            c.setAlpha((70, 150, 255)[level - 1])
            p.fillRect(QRectF(x0, top + 2, x1 - x0, STOCK_H - 4), c)
        picked = self.view.picked
        for i, lane in enumerate(d.lanes):
            top, colour = self.lane_top(i), QColor(COLOURS[lane.colour])
            fill_top = top + BAND_H

            def own(index):
                """The colour of one range: his own for it, else the project's."""
                return QColor(lane.hues[index]) if index in lane.hues else QColor(colour)
            unseen = {h for h in lane.hues.values()
                      if rm.too_close(h, base.name()) or rm.too_close(h, window.name())}
            for x0, x1, index, words in lane.bars:
                p.fillRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H), base)
                tint = own(index)
                tint.setAlpha(60)
                p.fillRect(QRectF(x0, top, x1 - x0, BAND_H), tint)
            for n, (x0, x1, index, band, words) in enumerate(lane.bands):
                tint = own(index)
                tint.setAlpha(150 if band % 2 == 0 else 105)
                p.fillRect(QRectF(x0, top, x1 - x0, BAND_H), tint)
                p.setPen(QPen(text, 1))
                p.drawLine(int(x0), top, int(x0), top + BAND_H + FILL_H - 1)
                if words:
                    p.drawText(QRectF(max(x0, 0) + 2, top, x1 - max(x0, 0) - 2, BAND_H),
                               Qt.AlignVCenter | Qt.AlignLeft, words)
            for x0, x1, level in lane.used:
                hue = lane.hue_at((x0 + x1) / 2)
                c = QColor(hue) if hue else QColor(colour)
                c.setAlpha((90, 170, 255)[level - 1])
                p.fillRect(QRectF(x0, fill_top + 1, max(1.0, x1 - x0), FILL_H - 2), c)
                if hue in unseen:                  # too near the background to see: an edge in the text colour
                    p.setPen(QPen(text, 1))
                    p.drawRect(QRectF(x0, fill_top + 1, max(1.0, x1 - x0), FILL_H - 2))
            for x0, x1 in lane.foreign:
                p.fillRect(QRectF(x0, fill_top + 1, x1 - x0, FILL_H - 2), QBrush(text, Qt.DiagCrossPattern))
            for x0, x1, index, words in lane.bars:
                if words and not any(b[2] == index for b in lane.bands):
                    p.setPen(text)
                    p.drawText(QRectF(max(x0, 0) + 3, top, x1 - max(x0, 0) - 3, BAND_H),
                               Qt.AlignVCenter | Qt.AlignLeft, words)
            for x0, x1, index, words in lane.bars:
                on = picked is not None and picked[0] == lane.project and picked[1] == index
                edge = own(index)
                p.setPen(QPen(text if on or lane.hues.get(index) in unseen else edge, 2 if on else 1))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H))
            for x0, x1 in lane.overlaps:      # over the ranges' own edges: it must not be missed
                p.fillRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H), QBrush(QColor(CLASH), Qt.BDiagPattern))
                p.setPen(QPen(QColor(CLASH), 2))
                p.drawRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H))
            for x0, x1 in lane.odd:           # another kind than its band: a notch over the number
                p.fillRect(QRectF(x0, fill_top - 3, max(2.0, x1 - x0), 5), text)
            for x0, x1 in lane.strays:        # outside every range: a taller mark of its own colour
                p.fillRect(QRectF(x0, top + 2, max(2.0, x1 - x0), BAND_H + FILL_H + 4), QColor(STRAY))
                p.setPen(QPen(text, 1))
                p.drawRect(QRectF(x0, top + 2, max(2.0, x1 - x0), BAND_H + FILL_H + 4))
        if self._edge is not None and self.stretch_shown is not None:
            # what the range dragged would become: a dashed outline and a wash over its lane
            first, last = self.stretch_shown
            x0 = self.view.px(self.view.space.left(first))
            x1 = max(x0 + 3, self.view.px(self.view.space.right(last)))
            top = self.lane_top(self._edge[0])
            wash = QColor(pal.color(QPalette.Highlight))
            wash.setAlpha(70)
            p.fillRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H), wash)
            p.setPen(QPen(pal.color(QPalette.Highlight), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(x0, top, x1 - x0, BAND_H + FILL_H))
        if self._select is not None and abs(self._select[1] - self._select[0]) > SELECT_LEAST:
            # the stretch being dragged over: a wash of the selection's colour, top to bottom
            x0, x1 = sorted(self._select[:2])
            wash = QColor(pal.color(QPalette.Highlight))
            wash.setAlpha(90)
            p.fillRect(QRectF(x0 - g, AXIS_H, x1 - x0, self.height() - AXIS_H), wash)
        p.end()


def legend(parent=None):
    """The words for every mark of the map, each beside a sample of it."""
    box = QWidget(parent)
    flow = Flow(box)
    for colour, words, tip in (
            (DIM, "stock ACE-World", "A number a stock ACE-World weenie has: the darker, the more of "
             "the stretch is taken"),
            (COLOURS[0], "taken", "A number one of the project's own weenie files takes; each project "
             "has a colour of its own, the one its name is written in"),
            (None, "free", "A number of the range no file takes"),
            (STRAY, "outside its ranges", "A weenie whose WCID is in none of its project's ranges"),
            (CLASH, "ranges overlap", "Numbers two ranges both claim"),
            ("x", "another project's", "A number in the range that another project's file takes"),
            ("^", "another kind", "A weenie of another kind than the band it is in"),
            ("k", "kinds of weenie",
             "\n".join(f"{pj.shown(k)}: {pj.KIND_TIPS[k]}" for k in pj.KINDS) + "\n\n" + pj.LABEL_TIP)):
        mark = {None: "▯", "x": "▩", "^": "▀", "k": "▤"}.get(colour, "■")
        tint = f' style="color:{colour}"' if colour and colour.startswith("#") else ""
        label = QLabel(f"<span{tint}>{mark}</span> {words}")
        label.setTextFormat(Qt.RichText)
        label.setToolTip(tip)
        flow.addWidget(label)
    return box


# ---- bands -----------------------------------------------------------------------

class Strip(QWidget):
    """A range as a strip, its bands marked: what the dialog's rows would make."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(26)
        self.range, self.bands = None, []

    def show_bands(self, rng, bands):
        self.range, self.bands = rng, list(bands)
        self.update()

    def spans(self):
        """[(x0, x1, kind)] of each band at the strip's width."""
        if self.range is None:
            return []
        scale = (self.width() - 2) / self.range.size
        return [(1 + (b.first - self.range.first) * scale, 1 + (b.last + 1 - self.range.first) * scale,
                 pj.shown(b.kind)) for b in self.bands if self.range.first <= b.first <= b.last <= self.range.last]

    def paintEvent(self, event):
        p, pal = QPainter(self), self.palette()
        p.fillRect(self.rect(), pal.color(QPalette.Base))
        for n, (x0, x1, kind) in enumerate(self.spans()):
            p.fillRect(QRectF(x0, 1, x1 - x0, self.height() - 2), QColor(COLOURS[n % len(COLOURS)]))
            p.setPen(pal.color(QPalette.Base))
            if p.fontMetrics().horizontalAdvance(kind) <= x1 - x0 - 4:
                p.drawText(QRectF(x0 + 2, 1, x1 - x0 - 4, self.height() - 2), Qt.AlignVCenter, kind)
        p.setPen(pal.color(QPalette.WindowText))
        p.setBrush(Qt.NoBrush)
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


def kind_combo(kind=""):
    combo = narrow(QComboBox(), 14)
    combo.setEditable(True)
    combo.addItems([pj.shown(k) for k in pj.KINDS])
    for i, k in enumerate(pj.KINDS):
        combo.setItemData(i, pj.KIND_TIPS[k], Qt.ToolTipRole)
    combo.setToolTip("Pick a kind, or type a name of your own")
    combo.setCurrentText(pj.shown(kind or pj.KINDS[0]))
    return combo


class BandsDialog(QDialog):
    """A range's bands as rows: kind, first, last, name. "Split evenly" fills the
    rows from the ticked kinds; under them a strip of the result and what each
    band already holds (`holding(first, last, kind)` -> (weenies, of another
    kind)). OK is offered only while `core.projects.check_bands` accepts the rows."""

    def __init__(self, parent, rng, title="", holding=None):
        super().__init__(parent)
        self.setWindowTitle("Split into bands")
        self.range, self.holding = rng, holding
        lay = QVBoxLayout(self)
        head = QLabel(f"Bands of {title + ' ' if title else ''}{rng.text()}: {rng.size:,} numbers. "
                      "A band is a part of the range for one kind of weenie; what no band covers "
                      "stays unassigned.")
        head.setWordWrap(True)
        head.setFixedHeight(54)
        lay.addWidget(head)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Kind", "First WCID", "Last WCID", "Name (optional)"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(120)
        self.table.itemChanged.connect(lambda *_: self._changed())
        lay.addWidget(self.table, 1)
        bar = QWidget()
        flow = Flow(bar)
        self.add_button, self.remove_button = QPushButton("Add band"), QPushButton("Remove band")
        self.add_button.setToolTip("A new row, over the first numbers no band covers")
        self.remove_button.setToolTip("Take the picked row away; the numbers become unassigned")
        self.add_button.clicked.connect(lambda: self.add_row())
        self.remove_button.clicked.connect(self.remove_row)
        flow.addWidget(self.add_button)
        flow.addWidget(self.remove_button)
        lay.addWidget(bar)
        lay.addWidget(QLabel("Split evenly into…"))
        bar = QWidget()
        flow = Flow(bar)
        self.ticks = {}
        for kind in pj.KINDS:
            box = QCheckBox(pj.shown(kind))
            flow.addWidget(box)
            self.ticks[kind] = box
        self.split_button = QPushButton("Split evenly")
        self.split_button.setToolTip("Replace the rows with one band of the same size for each ticked "
                                     "kind, ending on round numbers")
        self.split_button.clicked.connect(self.split)
        flow.addWidget(self.split_button)
        lay.addWidget(bar)
        self.strip = Strip()
        lay.addWidget(self.strip)
        self.holds = QPlainTextEdit()
        self.holds.setReadOnly(True)
        self.holds.setFixedHeight(84)
        lay.addWidget(self.holds)
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setFixedHeight(40)
        lay.addWidget(self.verdict)
        self.box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.box.accepted.connect(self.accept)
        self.box.rejected.connect(self.reject)
        lay.addWidget(self.box)
        self.set_bands(rng.bands)

    # ---- the rows --------------------------------------------------------------
    def set_bands(self, bands):
        self.table.setRowCount(0)
        for b in bands:
            self._row(b.kind, b.first, b.last, b.note)
        self._changed()

    def _row(self, kind, first, last, note=""):
        r = self.table.rowCount()
        self.table.insertRow(r)
        combo = kind_combo(kind)
        combo.currentTextChanged.connect(lambda *_: self._changed())
        self.table.setCellWidget(r, 0, combo)
        for c, value in ((1, first), (2, last), (3, note)):
            self.table.setItem(r, c, QTableWidgetItem(str(value)))
        return r

    def add_row(self, kind=""):
        """A new band over the first stretch no row covers (the whole range when
        nothing can be read from the rows)."""
        first, last = self.range.first, self.range.last
        try:
            have = sorted((b.first, b.last) for b in self.read())
            first = next((c for c in [self.range.first] + [b + 1 for _a, b in have]
                          if c <= self.range.last and not any(a <= c <= b for a, b in have)), first)
            last = min([a - 1 for a, _b in have if a > first] + [self.range.last])
        except pj.ProjectError:
            pass
        used = {self.table.cellWidget(r, 0).currentText() for r in range(self.table.rowCount())}
        row = self._row(kind or next((k for k in pj.KINDS if k not in used), pj.KINDS[0]), first, last)
        self.table.setCurrentCell(row, 1)
        self._changed()

    def remove_row(self):
        row = self.table.currentRow()
        if row < 0:
            row = self.table.rowCount() - 1
        if row >= 0:
            self.table.removeRow(row)
            self._changed()

    def split(self):
        kinds = [k for k, box in self.ticks.items() if box.isChecked()]
        try:
            self.set_bands(pj.split_evenly(self.range, kinds))
        except pj.ProjectError as err:
            self.verdict.setText(str(err))

    def read(self):
        """The rows as Bands, unchecked but for their numbers (ProjectError when
        one is not a number)."""
        out = []
        for r in range(self.table.rowCount()):
            cell = [self.table.item(r, c).text() if self.table.item(r, c) is not None else ""
                    for c in (1, 2, 3)]
            out.append(pj.Band(pj.parse_wcid(cell[0], "first WCID"), pj.parse_wcid(cell[1], "last WCID"),
                               self.table.cellWidget(r, 0).currentText(), cell[2]))
        return out

    def values(self):
        """The bands to keep, checked: raises ProjectError with the reason."""
        return pj.check_bands(self.range, self.read())

    def _changed(self):
        try:
            bands = self.values()
        except pj.ProjectError as err:
            self.verdict.setText(str(err))
            self.box.button(QDialogButtonBox.Ok).setEnabled(False)
            return
        self.box.button(QDialogButtonBox.Ok).setEnabled(True)
        left = self.range.size - sum(b.size for b in bands)
        self.verdict.setText(f"{counted(len(bands), 'band')}; {left:,} of {self.range.size:,} numbers unassigned."
                             if bands else "No bands: the range is undivided.")
        self.strip.show_bands(self.range, bands)
        lines = []
        for b in bands:
            n, odd = self.holding(b.first, b.last, b.kind) if self.holding else (0, 0)
            lines.append(f"{b.text()}: {n:,} of {b.size:,} taken by this project's weenies"
                         + (f", {odd:,} of another kind" if odd else ""))
        self.holds.setPlainText("\n".join(lines))


class BandDialog(QDialog):
    """One band: kind, first, last and a name. `check(kind, first, last, name)`
    gives the sentence shown while he types ("" when the band is fine)."""

    def __init__(self, parent, start, check=None):
        super().__init__(parent)
        self.setWindowTitle("Band")
        form = QFormLayout(self)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.kind = kind_combo(start[0])
        self.first, self.last, self.note = QLineEdit(str(start[1])), QLineEdit(str(start[2])), QLineEdit(start[3])
        self.check = check
        self.verdict = QLabel("")
        self.verdict.setWordWrap(True)
        self.verdict.setFixedHeight(40)
        form.addRow("Kind", self.kind)
        form.addRow("First WCID", self.first)
        form.addRow("Last WCID", self.last)
        form.addRow("Name (optional)", self.note)
        form.addRow(self.verdict)
        self.box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.box.accepted.connect(self.accept)
        self.box.rejected.connect(self.reject)
        form.addRow(self.box)
        for w in (self.first, self.last):
            w.textChanged.connect(self._typed)
        self.kind.currentTextChanged.connect(self._typed)
        self._typed()

    def values(self):
        return self.kind.currentText(), self.first.text(), self.last.text(), self.note.text()

    def _typed(self, *_):
        said = self.check(*self.values()) if self.check else ""
        self.verdict.setText(said)
        self.box.button(QDialogButtonBox.Ok).setEnabled(not said)

