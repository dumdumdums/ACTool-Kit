"""The Scripted fight tab's "As boxes" for a fight that has steps: "Signals" and "Generators and coordinator (N
hidden)" beside "In order" and "As boxes", the folded row of steps and the fight's signals drawn as named
dashed arrows (piece 8 of the scripted fight rebuild). What to draw is worked out by
`core/encounter/fightwires.py` (no Qt); this holds the two ticks, hands the canvas the folded row in place of
today's tree, and draws the arrows.

**It writes nothing.** A tick changes what the canvas draws and nothing else: no file, record, setting or step
of the draft (`tests/test_fight_boxes.py`). It touches today's page at three hooks only: the builder's `fold`
(what `_draw` hands the canvas: the folded row, or today's tree as it is), `reveal` (a box asked for that the
folded row does not draw - "Show them", a problem's box, a box to tick - ticks "Generators and coordinator" and
draws the whole tree) and the canvas's `decorate` (the arrows, after the boxes). A fight that does not qualify
(`fightsteps.qualifies`), the Complex Encounter page and a read-only tab from the Library set none of them, so
their canvas draws exactly what it drew before.

**The two ticks** sit in the tab's top row, after "As boxes", shown while the fight qualifies and "As boxes" is
the page shown, with the line "Signals shown: N between K steps." after them. On a fight that qualifies they
start as "Signals" ticked and "Generators and coordinator" not, and are kept while the tab
shows the same tree; another tree starts them afresh; they are not kept across restarts. A tick fits the canvas
to what it now draws.

the defaults above; the ticks in the tab's top row rather than the boxes'
bar ("Fit" and "Show loot" stay on that bar, Show loot drawing nothing more in the folded row, where drops are
not boxes); a box asked for that is folded ticks "Generators and coordinator" (it stays ticked); with the whole
tree shown, "Signals" draws every signal between its boxes (straight, as the picked box's are drawn); the words.
"""
import math

from PySide6.QtCore import QPointF
from PySide6.QtGui import QBrush, QFontMetrics, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QGraphicsPathItem, QGraphicsRectItem, QGraphicsSimpleTextItem, QLabel, QWidget

from core.encounter import fightwhens as FW
from core.encounter import fightwires as FWI
from core.roomy import Flow

from . import canvas as C

WIRE_TAG = "fight wire"            # every item an arrow is drawn with (the suite counts them)


class FightBoxes:
    """The ticks and the hooks of one Scripted fight tab (module docstring)."""

    def __init__(self, tab):
        self.tab = tab
        self.signals_on, self.generators_on = True, False
        self.root = None                  # the tree's top box the ticks are kept for
        self.board = None                 # the folded row drawn last, or None (today's tree drawn)
        self.wires = []                   # the arrows drawn last: (from words, to words, names)
        self.row = QWidget()
        flow = Flow(self.row, gap=10)
        self.signals = QCheckBox(FWI.SIGNALS)
        self.signals.setToolTip(FWI.SIGNALS_TIP)
        self.signals.setChecked(True)
        self.generators = QCheckBox(FWI.GENERATORS.format(n=0))
        self.generators.setToolTip(FWI.GENERATORS_TIP)
        self.summary = QLabel("")
        for w in (self.signals, self.generators, self.summary):
            flow.addWidget(w)
        self.signals.toggled.connect(self._signals_toggled)
        self.generators.toggled.connect(self._generators_toggled)
        b = tab.builder
        b.fold = self.fold
        b.reveal = self.reveal
        b.canvas.decorate = self.decorate
        b.canvas.picked.connect(self._picked)

    # ---- the hooks -------------------------------------------------------------------
    def active(self):
        """Whether this fight's boxes are drawn by this view: the fight qualifies (`fightsteps.qualifies`)."""
        t = self.tab
        return getattr(t, "form", None) is None and not t.read_only and t.qualifies()

    def _kept(self):
        """The ticks start afresh for another tree (module docstring)."""
        root = self.tab.builder.root
        if root != self.root:
            self.root = root
            self.signals_on, self.generators_on = True, False
            for box, on in ((self.signals, True), (self.generators, False)):
                box.blockSignals(True)
                box.setChecked(on)
                box.blockSignals(False)

    def fold(self, tree):
        """What the canvas draws for today's tree `tree`: the folded row while the fight qualifies and the
        generators are not ticked, else `tree` itself."""
        self.board = None
        if tree is None or tree.root is None or not self.active():
            return tree
        self._kept()
        order = self.tab.order
        fight = order.work_out()
        if fight is None:
            return tree
        mach = order.machinery()

        def whens_of(w):
            wee = order.weenie_of(w)
            return FW.read(wee, mach) if wee is not None else None
        board = FWI.fold(tree, fight, FWI.signals_of(self.tab.enc), whens_of)
        self.generators.setText(FWI.GENERATORS.format(n=board.hidden if board is not None else 0))
        if self.generators_on or board is None:
            return tree
        vp = self.tab.builder.canvas.viewport()
        board.view = (float(vp.width()), float(vp.height()))
        board.shown_signals = self.signals_on
        fm = QFontMetrics(self.tab.builder.canvas.fonts[2])
        board.text_w, board.text_h = fm.horizontalAdvance, float(fm.height())
        self.board = board
        return board

    def sync(self):
        """After the tab's page changed (`fighttab._sync_views`): draw again when what is drawn is not what the
        ticks ask - the fight has just come to qualify (after "Next: look it over", or a read), or no longer does."""
        b = self.tab.builder
        if b.tree is None or b.tree.root is None:
            return False
        want = self.active() and not (self.generators_on and b.root == self.root)
        if want == (self.board is not None):
            return False
        b._draw(b.node())
        return True

    def reveal(self):
        """A box was asked for that the folded row may not draw: tick "Generators and coordinator" so the whole
        tree is drawn. True when it changed what is drawn."""
        if self.board is None or self.generators_on:
            return False
        self.generators.setChecked(True)
        return True

    def decorate(self, canvas, tree):
        """After the boxes: the arrows, while "Signals" is ticked, and the line after the ticks."""
        self.wires = []
        if not self.active():
            self.summary.setText("")
            return
        if tree is self.board and self.board is not None:
            if self.signals_on:
                for w in self.board.wires:
                    self._draw(canvas, w.points, ", ".join(w.names), QPointF(*w.label))
                    self.wires.append((self.board.boxes[w.frm].name, self.board.boxes[w.to].name, list(w.names)))
            self.summary.setText(FWI.summary(self.board) if self.signals_on else "")
            return
        if not self.signals_on or tree is None:
            self.summary.setText("")
            return
        got = FWI.tree_wires(self.tab.enc, tree, FWI.reports_of(self.tab.order.work_out()),
                             getattr(canvas, "picked_key", None))
        ends = set()
        for a, b, names in got:
            src, dst = tree.by_key[a], tree.by_key[b]
            p0 = QPointF(src.x + C.BX + C.BW / 2, src.y + (C.BH if dst.y >= src.y else 0))
            p1 = QPointF(dst.x + C.BX + C.BW / 2, dst.y + (0 if dst.y > src.y else C.BH))
            self._draw(canvas, [(p0.x(), p0.y()), (p1.x(), p1.y())], ", ".join(names), (p0 + p1) / 2)
            self.wires.append((src.name, dst.name, list(names)))
            ends |= {a, b}
        self.summary.setText(FWI.SHOWN_TREE.format(n=len(got), k=len(ends)))

    def _picked(self, _key):
        """A box was picked: on the whole tree, its creatures' reports to the coordinator are drawn with it."""
        c = self.tab.builder.canvas
        if not (self.signals_on and self.generators_on and self.active() and c.tree is not None):
            return
        for it in [i for i in c.scene().items() if i.data(0) == WIRE_TAG]:
            c.scene().removeItem(it)
        self.decorate(c, c.tree)

    def _draw(self, canvas, points, text, at):
        """One arrow: a dashed line through `points`, its head at the last, its name centred over `at`."""
        scene = canvas.scene()
        view = canvas.viewport()
        base = view.palette().color(view.backgroundRole())
        colour = C.signal_colour(base)
        path = QPainterPath(QPointF(*points[0]))
        for p in points[1:]:
            path.lineTo(QPointF(*p))
        pen = QPen(colour, C.SIGNAL_WIDTH)
        pen.setDashPattern(C.SIGNAL_DASH)
        line = QGraphicsPathItem(path)
        line.setPen(pen)
        line.setZValue(2)
        (ax, ay), (bx, by) = points[-2], points[-1]
        length = math.hypot(bx - ax, by - ay) or 1.0
        ux, uy = (bx - ax) / length, (by - ay) / length
        heads = QPainterPath(QPointF(bx, by))
        heads.lineTo(QPointF(bx - 12 * ux + 5 * uy, by - 12 * uy - 5 * ux))
        heads.lineTo(QPointF(bx - 12 * ux - 5 * uy, by - 12 * uy + 5 * ux))
        heads.closeSubpath()
        head = QGraphicsPathItem(heads)
        head.setPen(QPen(colour, 1))
        head.setBrush(QBrush(colour))
        head.setZValue(2)
        label = QGraphicsSimpleTextItem(text)
        label.setFont(canvas.fonts[2])
        label.setBrush(colour)
        r = label.boundingRect()
        label.setPos(at.x() - r.width() / 2, at.y() - r.height() - 1)
        label.setZValue(3)
        backing = QGraphicsRectItem(label.mapRectToScene(label.boundingRect()).adjusted(-2, -1, 2, 1))
        backing.setBrush(QBrush(base))
        backing.setPen(QPen(base, 0))
        backing.setZValue(2.5)
        for it in (line, head, backing, label):
            it.setData(0, WIRE_TAG)
            it.setData(1, text)
            scene.addItem(it)

    # ---- the ticks ----------------------------------------------------------------------
    def _redraw(self):
        b = self.tab.builder
        b._draw(b.node())
        b._enable()
        b.canvas.fit()

    def _signals_toggled(self, on):
        self.root = self.tab.builder.root       # a tick is for the tree shown
        self.signals_on = bool(on)
        self._redraw()

    def _generators_toggled(self, on):
        self.root = self.tab.builder.root
        self.generators_on = bool(on)
        self._redraw()
