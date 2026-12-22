"""The Build page's canvas: an encounter drawn as the user drew it on his
whiteboard - boxes, each with its buttons, joined by plain lines.

The tree, its kinds and where every box goes are worked out in
`core/encounter/canvas.py`; this draws what it is given and says what was
clicked. The program lays the boxes out; they are not dragged about.

* **With no tree there is one empty box.** Clicking it says "start" and the page
  opens its menu there. When nothing can be built yet the box says what is
  missing and does nothing.
* **Every box carries its own buttons, always, in the same places:** Open
  weenie and Signal stacked at its left, and under them "How many…" on a box a spawn row
  makes, Remove at its right,
  "+ Add" centred under it. They
  are drawn by the box's own item, not items of their own, so 1,500 boxes are
  1,500 items.
* **A flag under a box** says what its block still needs ("Needs: the signal it
  sends", `core/encounter/needs.py`): yellow, edged red, under "+ Add" and right
  of the line down to the boxes below, joined to the box by a short post. A tree
  with a flag has every cell that much taller, so nothing moves into it; the
  body and its lines of words are untouched. Clicking it says "flag".
* A box shows a picture, the weenie's name and WCID, how it comes from the box
  above ("spawns x2 (max 2)", "drops on death, always") and the kind in words.
  The words always say the kind: the picture never carries the meaning alone. A
  small dot in its corner says the draft made it (green) or changed it (amber);
  a placeholder has a dashed edge. A creature whose drops are not drawn ("Show
  loot" is off) says so beside its WCID: "3 drops hidden".
* A plain line joins a box to each box under it. The signals of the box picked
  are thin coloured lines to the boxes that hear them, drawn only while it is
  picked (`show_links`), so the tree stays a tree. A Scripted fight tab may draw more after the boxes
  (`decorate`: the fight's signals as named arrows, `fightboard.py`), and a tree with its own `lay` is laid out
  by it and drawn with no lines between boxes (a fight's steps in a row, `core/encounter/fightwires.py`).
* **Ticking boxes** (`begin_ticks`): while the page is asking which boxes a
  signal reaches, a click on a box ticks or unticks it - a green edge and a tick
  in its corner - and the buttons do nothing. Boxes that cannot be ticked are
  drawn faint.
* Drag the background to pan, turn the wheel to zoom, "Fit" shows it all.
  Double-clicking a box asks how many its row makes; a right click asks the page
  for the box's menu ("How many…", "Open weenie").

**A box fits its words on any platform, and nothing it says is cut.** The
cell's sizes in `core/encounter/canvas.py` are for the font this was drawn
with; Windows draws the same words 1.5 to 1.6 times as wide, where they were
cut off ("spawns x2 (max …", "generator: tops up every 60 seco…"). So the first
canvas measures its own font (`measure`) and the whole cell - body, buttons,
text lines - is made that much wider and taller, never smaller. Then every line
a box shows - its name, how it comes, its kind in words - is wrapped onto as
many rows as it needs (`lines_of`; a word wider than the box is broken, never
cut with "…"), and the cell is made tall enough for the box of the tree that
needs most (`fit`, run as each tree is shown, which lays the tree out again with
the cell as it is then: `W`, `H`). A box's tooltip, and `BoxItem.full`, have
every word too.

**Where the work happens.** Everything a box draws is made ready when the scene
is built - the text cut to the box's width, the pen, the brush, the picture - so
`paint` only draws. The lines are one path item. A creature's or an item's own
icon, and that of a Base ACE weenie used as it is, is decoded off the window's
thread by `core.iconpics` and put on its boxes when it arrives; until then, and with no dat, the box shows the symbol drawn for
its kind. The symbols are drawn here with QPainter, once each: no image files.
"""
import math

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF)
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsSimpleTextItem, QGraphicsView)

from core.encounter import canvas as cv

ICON = 32
W, H = cv.BOX_W, cv.BOX_H
BX, BW, BH = cv.LEFT_W, cv.BODY_W, cv.BODY_H           # the body inside the cell
BODY = QRectF()                                        # these rectangles are set by `measure`, in place
BUTTONS = {"edit": QRectF(), "signal": QRectF(), "counts": QRectF(), "remove": QRectF(), "add": QRectF()}
FLAG = QRectF()                                        # a flag's place: under "+ Add", right of the line down
# the words the cell's sizes were drawn for, in the 11-pixel font: their width and the font's height there
SAMPLE, SAMPLE_W, SAMPLE_H = "regular generator: tops up every 60", 184.0, 14.0
FW = FH = 1.0                                          # how much wider and taller this platform's words are


def two_lines(fm, text):
    """The least width `text` takes on at most two lines, broken at a space: a button's words
    ("Open weenie", "Emotes (weenie tab, Outline)") on the left of a box."""
    words = text.split()
    best = fm.horizontalAdvance(text)
    for i in range(1, len(words)):
        best = min(best, max(fm.horizontalAdvance(" ".join(words[:i])), fm.horizontalAdvance(" ".join(words[i:]))))
    return best


def measure(fonts=None, need=0.0, labels=None, flag=0.0):
    """Make the cell fit this platform's words (module docstring): every size
    above, in place, from the small font's own width and height, and the body
    at least `need` tall. `labels` are the buttons' words on this canvas: the
    left column is made wide enough for the words of Edit and Signal on two lines
    at most, and those two buttons tall enough for two lines when one needs them.
    `flag` is the height a flag's words need (`fit`): the cell is that much taller,
    the flag drawn under "+ Add", right of the line to the boxes below.
    With no fonts, the sizes as drawn.

    "How many…" (`counts`, "a") goes under Signal in the same column, where `labels`
    give it words (a canvas whose labels make it "", the quest builder's, keeps the two-button
    column it had): then each of the three is as tall as its own words need, one line or two,
    so the column grows by no more than it must. Its words on two lines are narrower than
    "Open weenie"'s, so the cell is no wider."""
    global W, H, BX, BW, BH, FW, FH
    FW = FH = 1.0
    left_words, line, two = 0, 0, False
    said = labels or LABELS
    column = [k for k in ("edit", "signal", "counts") if said.get(k, LABELS[k])]
    lines = {k: 1 for k in column}
    if fonts is not None:
        fm = QFontMetrics(fonts[2])
        FW = max(1.0, fm.horizontalAdvance(SAMPLE) / SAMPLE_W)
        FH = max(1.0, fm.height() / SAMPLE_H)
        line = fm.lineSpacing()
        wide = [said.get(k, LABELS[k]) for k in column]
        left_words = max(two_lines(fm, t) for t in wide)
        two = any(fm.horizontalAdvance(t) > left_words for t in wide)
        lines = {k: 1 if fm.horizontalAdvance(said.get(k, LABELS[k])) <= left_words else 2 for k in column}
    BX, BW = max(round(cv.LEFT_W * FW), math.ceil(left_words) + 12), round(cv.BODY_W * FW)
    two = fonts is not None and two
    tall = max(26 * FH, 2 * line + 2) if two else 26 * FH
    top, gap = (4 * FH, 4 * FH) if two else (9 * FH, 6 * FH)
    if "counts" in column:            # three: each its own height, closer together
        heights = {k: (max(26 * FH, 2 * line + 2) if lines[k] == 2 else max(20 * FH, line + 6)) if fonts is not None
                   else 22 * FH for k in column}
        top, gap = 4 * FH, 3 * FH
        stack = top + sum(heights.values()) + gap * (len(column) - 1)
    else:
        heights = {k: tall for k in column}
        stack = top + 2 * tall + gap
    BH = max(round(cv.BODY_H * FH), math.ceil(need), math.ceil(stack + 5 * FH))
    right = round(cv.RIGHT_W * FW)
    W, H = BX + BW + right, BH + round(cv.ADD_H * FH)
    left = BX + BW / 2 + 10 * FW                       # clear of the line that leaves the cell at its middle
    FLAG.setRect(left, H, W - 2 - left, math.ceil(flag))
    if flag:
        H += math.ceil(flag) + round(4 * FH)
    BODY.setRect(BX, 0, BW, BH)
    y = top
    BUTTONS["counts"].setRect(0, 0, 0, 0)
    for k in ("edit", "signal", "counts"):
        if k in column:
            BUTTONS[k].setRect(0, y, BX - 4, heights[k])
            y += heights[k] + gap
    BUTTONS["remove"].setRect(BX + BW + 4, 25 * FH, right - 4, 26 * FH)
    BUTTONS["add"].setRect(BX + BW / 2 - 32 * FW, BH + 3 * FH, 64 * FW, 21 * FH)


def sizes():
    """The cell's sizes as measured last, to be put back by `use_sizes`."""
    return (W, H, BX, BW, BH, FW, FH, QRectF(BODY), {k: QRectF(r) for k, r in BUTTONS.items()}, QRectF(FLAG))


def use_sizes(sz):
    """Put back sizes a canvas measured: the sizes are shared by every canvas, and another
    (the Quest builder's, its NPC's button "Emotes (weenie tab, Outline)" on two lines) may have
    measured since; a canvas draws and is clicked with its own."""
    global W, H, BX, BW, BH, FW, FH
    W, H, BX, BW, BH, FW, FH, body, buttons, flag = sz
    BODY.setRect(body.x(), body.y(), body.width(), body.height())
    FLAG.setRect(flag.x(), flag.y(), flag.width(), flag.height())
    for k, r in buttons.items():
        BUTTONS[k].setRect(r.x(), r.y(), r.width(), r.height())


# "Edit" opens the weenie in the Weenie panel, so it says so
LABELS = {"edit": "Open weenie", "signal": "Signal", "counts": "How many\u2026", "remove": "Remove", "add": "+ Add"}
measure()
INK = QColor("#141414")
PICKED = QColor("#ff8c00")
TICKED = QColor("#1b8a3a")
# a signal line and its words, per theme: each at 4.5:1 or more against the canvas it is drawn on, the canvas being the palette's Base - #5a189a on
# white 10.3:1, #e58cff on the Night canvas #0f0a18 - and a hue the tree's grey lines and the boxes' purple do not have
SIGNAL_LINE = {"light": "#5a189a", "dark": "#e58cff"}
SIGNAL_WIDTH = 2.0
SIGNAL_DASH = [6, 4]                # in pen widths: long dashes that read as a line, and still not a solid spawn line


def signal_colour(base):
    """The colour of a signal line, and the words on it, over a canvas of this colour."""
    return QColor(SIGNAL_LINE["dark" if base.lightness() < 128 else "light"])
DOTS = {"new": QColor("#2e9e4f"), "changed": QColor("#d9930d")}
FLAG_FILL, FLAG_EDGE = "#ffe08a", "#b3261e"            # a flag: what a block still needs (`needs.py`)
FLAG_TIP = "Click the flag to fill it in. Until then File \u25b8 Write the files… writes nothing."
# kind -> (fill, edge)
LOOK = {cv.EVENT_GEN: ("#dbe9ff", "#3465a4"), cv.GENERATOR: ("#e4e4e4", "#555555"),
        cv.SIGNAL_GEN: ("#fff2c9", "#b58900"), cv.CONTROLLER: ("#e6dcf5", "#6c4aa0"),
        cv.LEVER: ("#dff0e0", "#3a7d44"), cv.CREATURE: ("#fbe0dc", "#a8473a"),
        cv.ITEM: ("#e3f1f1", "#4b7b7b"), cv.UNKNOWN: ("#f6f6f6", "#999999"),
        cv.MORE: ("#ffffff", "#777777"), cv.END: ("#ffffff", "#777777")}
# the quest builder's two kinds of its own (`quests.py`); its creatures and items are cv's
NPC, REWARD = "npc", "reward"
LOOK.update({NPC: ("#fdeccf", "#a0661b"), REWARD: ("#fff6c2", "#9a7d0a")})

_symbols = {}


def symbol(kind):
    """The picture drawn for a kind, made once: a calendar for an event
    generator, a gear for a regular one, a bell for a signal generator, a
    checklist for a controller, a lever, a figure for a creature, a box for an
    item, a question mark for a weenie that is not in the folder."""
    pix = _symbols.get(kind)
    if pix is not None:
        return pix
    pix = QPixmap(ICON, ICON)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    edge = QColor(LOOK.get(kind, LOOK[cv.UNKNOWN])[1])
    pen = QPen(edge, 2)
    p.setPen(pen)
    p.setBrush(QBrush(Qt.white))
    if kind == cv.EVENT_GEN:                          # a calendar
        p.drawRoundedRect(QRectF(4, 6, 24, 22), 3, 3)
        p.fillRect(QRectF(5, 7, 22, 6), edge)
        p.drawLine(QPointF(10, 3), QPointF(10, 9))
        p.drawLine(QPointF(22, 3), QPointF(22, 9))
        p.setPen(Qt.NoPen)
        p.setBrush(edge)
        for cx in (10, 16, 22):
            for cy in (18, 24):
                p.drawEllipse(QPointF(cx, cy), 1.6, 1.6)
    elif kind == cv.GENERATOR:                        # a gear
        p.translate(16, 16)
        p.setBrush(edge)
        p.setPen(Qt.NoPen)
        for _ in range(8):
            p.drawRect(QRectF(-2.5, -14, 5, 7))
            p.rotate(45)
        p.drawEllipse(QPointF(0, 0), 9.5, 9.5)
        p.setBrush(QBrush(Qt.white))
        p.drawEllipse(QPointF(0, 0), 4, 4)
    elif kind == cv.SIGNAL_GEN:                       # a bell
        path = QPainterPath()
        path.moveTo(5, 23)
        path.cubicTo(9, 20, 8, 5, 16, 5)
        path.cubicTo(24, 5, 23, 20, 27, 23)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(edge)
        p.drawEllipse(QPointF(16, 26.5), 2.5, 2.5)
        p.drawLine(QPointF(16, 2), QPointF(16, 5))
    elif kind == cv.CONTROLLER:                       # a checklist
        p.drawRoundedRect(QRectF(5, 3, 22, 26), 2, 2)
        for y in (9, 16, 23):
            p.drawLine(QPointF(8, y), QPointF(10, y + 2))
            p.drawLine(QPointF(10, y + 2), QPointF(13, y - 2))
            p.drawLine(QPointF(16, y), QPointF(24, y))
    elif kind == cv.LEVER:                            # a lever
        p.setBrush(edge)
        p.drawRoundedRect(QRectF(5, 23, 22, 6), 2, 2)
        p.setPen(QPen(edge, 3))
        p.drawLine(QPointF(14, 24), QPointF(22, 8))
        p.setPen(pen)
        p.setBrush(QBrush(Qt.white))
        p.drawEllipse(QPointF(22, 7), 4, 4)
    elif kind == NPC:                                 # a figure with a speech bubble
        p.drawEllipse(QPointF(12, 12), 5, 5)
        path = QPainterPath()
        path.moveTo(2, 29)
        path.cubicTo(2, 19, 22, 19, 22, 29)
        path.closeSubpath()
        p.drawPath(path)
        p.drawRoundedRect(QRectF(19, 2, 11, 8), 2, 2)
        p.drawLine(QPointF(21, 10), QPointF(19, 13))
    elif kind == cv.CREATURE:                         # a figure
        p.drawEllipse(QPointF(16, 10), 6, 6)
        path = QPainterPath()
        path.moveTo(4, 29)
        path.cubicTo(4, 17, 28, 17, 28, 29)
        path.closeSubpath()
        p.drawPath(path)
    elif kind in (cv.ITEM, REWARD):                   # a box (a reward's in its own colours)
        p.drawPolygon(QPolygonF([QPointF(16, 3), QPointF(28, 9), QPointF(16, 15), QPointF(4, 9)]))
        p.drawPolygon(QPolygonF([QPointF(4, 9), QPointF(16, 15), QPointF(16, 29), QPointF(4, 23)]))
        p.drawPolygon(QPolygonF([QPointF(28, 9), QPointF(16, 15), QPointF(16, 29), QPointF(28, 23)]))
    else:                                             # not in the folder, or "+ N more"
        p.drawEllipse(QPointF(16, 16), 12, 12)
        f = QFont()
        f.setPixelSize(18)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, ICON, ICON), Qt.AlignCenter, "…" if kind == cv.MORE else "?")
    p.end()
    _symbols[kind] = pix
    return pix


def wrap(fm, text, width):
    """The text on as many rows as it needs, broken between words; a word wider
    than a row is broken inside it. Nothing is cut and nothing is left out."""
    rows, line = [], ""
    for word in str(text or "").split(" "):
        trial = (line + " " + word) if line else word
        if fm.horizontalAdvance(trial) <= width:
            line = trial
            continue
        if line:
            rows.append(line)
        line = ""
        while fm.horizontalAdvance(word) > width and len(word) > 1:
            cut = len(word) - 1
            while cut > 1 and fm.horizontalAdvance(word[:cut]) > width:
                cut -= 1
            rows.append(word[:cut])
            word = word[cut:]
        line = word
    if line or not rows:
        rows.append(line)
    return rows


PLACE_ROW = 3          # a row's font index for the box's third line: drawn in the plain font


def lines_of(box, fonts):
    """(texts, rows, need) of a box: the words it says ([name, WCID, how, *its
    kind in words, a row each as drawn]), every row it draws as (font index,
    rectangle, text) - the name beside the picture, the WCID under it, then how
    it comes and the kind in words under the picture, each wrapped - and how tall
    the body must be to hold them (module docstring)."""
    bold, plain, small = fonts
    fmb, fms = QFontMetrics(bold), QFontMetrics(small)
    words = ("placeholder: " if box.placeholder else "") + box.words
    notes = [m for m in box.marks if m not in ("new", "changed", "placeholder")]
    if notes:
        words = notes[0]
    x, room, wide = BX + ICON + 12, BW - ICON - 26, BW - 14
    rows, y = [], 3 * FH
    for t in wrap(fmb, box.name or "(no name)", room):
        rows.append((0, QRectF(x, y, room, 16 * FH), t))
        y += 16 * FH
    wcid = str(box.wcid) if box.wcid is not None else ""
    rows.append((1, QRectF(x, y + FH, room, 16 * FH), wcid))
    y = max(y + 17 * FH, 37 * FH)
    said = wrap(fms, words, wide) if words else []
    for t in (wrap(fms, box.how, wide) if box.how else []) + said:
        rows.append((2, QRectF(BX + 7, y, wide, 12.5 * FH), t))
        y += 12.5 * FH
    # the third line: placed on a landblock, not yet, or what makes it (`placelink.py`), in the plain
    # font under the kind; not one of the box's words, which say what it is
    fmp = QFontMetrics(plain)
    for t in (wrap(fmp, box.place, wide) if box.place else []):
        rows.append((PLACE_ROW, QRectF(BX + 7, y, wide, fmp.height() + 1), t))
        y += fmp.height() + 1
    return [box.name or "(no name)", wcid, box.how] + said, rows, y + 1.5 * FH


def flag_rows(box, fonts):
    """A flag's words as drawn, a row each, wrapped to the flag's width (`FLAG`)."""
    return wrap(QFontMetrics(fonts[2]), box.flag, FLAG.width() - 10) if box.flag else []


def fit(boxes, fonts, labels=None):
    """Make the cell tall enough for the box of these that says most, and for the
    longest flag's words under it; the cell's least height as measured otherwise.
    Returns the cell's height."""
    need = max((lines_of(b, fonts)[2] for b in boxes if b.kind not in (cv.MORE, cv.END)), default=0)
    measure(fonts, need, labels)
    rows = max((len(flag_rows(b, fonts)) for b in boxes if b.flag), default=0)
    if rows:
        measure(fonts, need, labels, rows * QFontMetrics(fonts[2]).lineSpacing() + 8 * FH)
    return H


class BoxItem(QGraphicsItem):
    """One box and its buttons. Everything it draws is made ready here, not in `paint`."""

    def __init__(self, box, fonts, buttons=None, labels=None, tip=""):
        """`tip`: one more line of the box's tooltip (the Scripted fight tab's facts). `buttons`: the names of the buttons this box carries, where not all of them;
        `labels` their words, where a page names one otherwise."""
        super().__init__()
        self.box = box
        self.labels = labels or LABELS
        self.picked = False
        self.ticked = False
        self.faint = False                 # ticking is on and this box cannot be ticked
        self.buttons = () if box.kind in (cv.MORE, cv.END) else tuple(BUTTONS)
        if buttons is not None and self.buttons:
            self.buttons = tuple(b for b in BUTTONS if b in buttons)
        # "How many…" only on a box a spawn row makes, as its right-click row is offered there (`build.box_menu`)
        if not (box.link == cv.SPAWN and box.parent is not None and self.labels.get("counts")):
            self.buttons = tuple(b for b in self.buttons if b != "counts")
        self.setPos(box.x, box.y)
        self.setZValue(1)
        fill, edge = LOOK.get(box.kind, LOOK[cv.UNKNOWN])
        self.fill = QBrush(QColor(fill))
        dashed = box.placeholder or box.kind in (cv.UNKNOWN, cv.MORE, cv.END)
        self.pen = QPen(QColor(edge), 2, Qt.DashLine if dashed else Qt.SolidLine)
        self.pen_picked = QPen(PICKED, 4, Qt.DashLine if dashed else Qt.SolidLine)
        self.hatch = QBrush(QColor(edge), Qt.BDiagPattern) if box.placeholder else None
        self.dot = next((DOTS[m] for m in box.marks if m in DOTS), None)
        self.pix = symbol(box.kind)
        self.own_icon = False
        self.fonts = fonts
        self.texts, self.rows, self.need = lines_of(box, fonts)
        words = " ".join(self.texts[3:])
        self.loot = cv.hidden_words(box.drops_hidden) if box.drops_hidden else ""
        said = [f"{self.texts[1]} {box.name}".strip(), box.how, box.words, ", ".join(box.marks),
                self.loot and self.loot + ': tick "Show loot" to draw them', tip]
        self.setToolTip("\n".join(t for t in said if t))
        # every word, uncut: what the box means, whatever fits in it
        self.full = [box.name or "(no name)", self.texts[1], box.how, words]
        self.flag = flag_rows(box, fonts)            # what its block still needs, under "+ Add" (`needs.py`)
        if self.flag:
            self.setToolTip(self.toolTip() + "\n" + box.flag + "\n" + FLAG_TIP)

    def boundingRect(self):
        return QRectF(-3, -12, W + 6, H + 15)       # the tick's badge stands over the body's corner

    def set_icon(self, pix):
        self.pix, self.own_icon = pix, True
        self.update()

    def part_at(self, pos):
        """Which part of the cell a point is in: a button's name, "body", or None."""
        for name in self.buttons:
            if BUTTONS[name].contains(pos):
                return name
        if self.flag and FLAG.contains(pos):
            return "flag"
        return "body" if BODY.contains(pos) else None

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        if self.faint:
            painter.setOpacity(0.35)
        painter.setPen(QPen(TICKED, 4) if self.ticked else self.pen_picked if self.picked else self.pen)
        painter.setBrush(self.fill)
        painter.drawRoundedRect(BODY, 6, 6)
        if self.hatch is not None:
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.hatch)
            painter.setOpacity(0.18)
            painter.drawRoundedRect(BODY, 6, 6)
            painter.setOpacity(0.35 if self.faint else 1.0)
        painter.drawPixmap(BX + 6, 5, self.pix)
        painter.setPen(INK)
        for index, rect, text in self.rows:
            if text:
                painter.setFont(self.fonts[1 if index == PLACE_ROW else index])
                painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, text)
            if index == 1 and self.loot:
                painter.setFont(self.fonts[2])
                painter.drawText(QRectF(rect.x(), rect.y(), rect.width() + 6, rect.height()),
                                 Qt.AlignRight | Qt.AlignVCenter, self.loot)
        if self.dot is not None:
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.dot)
            painter.drawEllipse(QPointF(BX + BW - 9, 9), 4, 4)
        if self.ticked:
            painter.setPen(Qt.NoPen)
            painter.setBrush(TICKED)
            painter.drawEllipse(QPointF(BX + BW - 2, 2), 10, 10)
            painter.setPen(QPen(Qt.white, 2.4))
            painter.drawPolyline(QPolygonF([QPointF(BX + BW - 7, 2), QPointF(BX + BW - 3, 6),
                                            QPointF(BX + BW + 4, -3)]))
        painter.setFont(self.fonts[2])
        if self.flag:
            stem = BX + BW - 12 * FW                    # joined to its box: a short post from the body down
            painter.setPen(QPen(QColor(FLAG_EDGE), 2))
            painter.drawLine(QPointF(stem, BH), QPointF(stem, FLAG.y()))
            painter.setBrush(QColor(FLAG_FILL))
            painter.drawRoundedRect(FLAG, 4, 4)
            painter.setPen(INK)
            line = QFontMetrics(self.fonts[2]).lineSpacing()
            for i, text in enumerate(self.flag):
                painter.drawText(QRectF(FLAG.x() + 5, FLAG.y() + 4 * FH + i * line, FLAG.width() - 10, line),
                                 Qt.AlignLeft | Qt.AlignVCenter, text)
        for name in self.buttons:
            rect = BUTTONS[name]
            painter.setPen(QPen(QColor("#444444"), 1))
            painter.setBrush(QColor("#ffffff"))
            painter.drawRoundedRect(rect, 4, 4)
            painter.setPen(INK)
            painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, self.labels[name])


class EmptyItem(QGraphicsItem):
    """The one empty box a page with no tree shows."""

    def __init__(self, lines, fonts, live):
        super().__init__()
        self.lines, self.fonts, self.live = lines, fonts, live
        self.top = 48 if live else 12
        need = QFontMetrics(fonts[1]).boundingRect(QRect(0, 0, 276, 4000), Qt.AlignHCenter | Qt.TextWordWrap,
                                                   "\n".join(lines)).height()
        self.rect = QRectF(0, 0, 300, max(120, self.top + need + 14))
        if live:
            self.setCursor(Qt.PointingHandCursor)

    def boundingRect(self):
        return self.rect.adjusted(-3, -3, 3, 3)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#3465a4" if self.live else "#999999"), 2, Qt.DashLine))
        painter.setBrush(QColor("#f4f8ff" if self.live else "#f6f6f6"))
        painter.drawRoundedRect(self.rect, 8, 8)
        painter.setPen(INK)
        if self.live:
            big = QFont(self.fonts[0])
            big.setPixelSize(30)
            painter.setFont(big)
            painter.drawText(QRectF(0, 6, 300, 40), Qt.AlignCenter, "+")
        painter.setFont(self.fonts[1])
        painter.drawText(QRectF(12, self.top, 276, self.rect.height() - self.top - 6),
                         Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, "\n".join(self.lines))


class Canvas(QGraphicsView):
    picked = Signal(object)            # the key of the box picked, or None
    pressed = Signal(str, object)      # "edit", "signal", "remove", "add", "flag", "counts", "context" (a right
    #                                    click) and the box's key;
    #                                    "more" and its parent's key; "start" and None (the empty box)
    ticks_changed = Signal()           # a box was ticked or unticked

    def __init__(self, pictures=None, parent=None, text_scale=1.0, buttons_of=None, labels=None):
        """`text_scale` makes the words that much larger: a test's stand-in
        for a platform that draws them wider. `buttons_of(box)` gives the names
        of the buttons a box carries, where a page's boxes do not all carry all
        four (the quest builder's); None, every box carries every one. `labels`
        gives a button other words on this canvas (the quest builder's "signal"
        button is the NPC's "Emotes")."""
        super().__init__(parent)
        self.buttons_of = buttons_of
        self.tips_of = None            # tips_of(box): a line more for a box's tooltip, or None
        self.decorate = None           # decorate(canvas, tree): drawn after the boxes (a fight's arrows, `fightboard.py`)
        self.labels = {**LABELS, **(labels or {})}
        self.grey = False              # every box drawn faint: a picture of what cannot be changed here
        self._cell = None              # the cell's size the tree was laid out with
        self.pictures = pictures       # core.iconpics.IconPictures, or None: symbols only
        self.tree = None
        self.items_by_key = {}
        self.by_icon = {}              # icon id -> [BoxItem] waiting for or showing it
        self.picked_key = None
        self.empty = None              # the empty box, when there is no tree
        self.hint, self.live = "Click here to start a fight.", True
        self.ticking = False
        self.ticks = set()             # the WCIDs ticked
        self.tickable = None           # the WCIDs that may be ticked, or None: any
        self.links = None              # the lines from the box picked to what hears it
        self.linked = {}               # wcid -> [signal], as shown
        self.zoom = 1.0
        self.fit_soon = False          # keep the whole tree in view as the page takes its size, until he
        #                                pans or zooms: a tree shown before the window has its size
        self._pan = None
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
        self.setMinimumSize(160, 120)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.NoDrag)
        bold = QFont(self.font())
        bold.setPixelSize(round(13 * text_scale))
        bold.setBold(True)
        plain = QFont(self.font())
        plain.setPixelSize(round(12 * text_scale))
        small = QFont(self.font())
        small.setPixelSize(round(11 * text_scale))
        self.fonts = (bold, plain, small)
        measure(self.fonts, labels=self.labels)
        self._sizes = sizes()          # this canvas's own cell sizes (`use_sizes`)
        if pictures is not None:
            pictures.changed.connect(self._icon_arrived)
        self.show_tree(None)

    # ---- building the scene ------------------------------------------------
    def show_tree(self, tree, hint=None, live=True):
        """Draw this tree (`core.encounter.canvas.layout`'s), or the one empty
        box when there is none: `hint` is what it says, and with `live` off a
        click on it does nothing. The box picked stays picked if it is still there."""
        if hint is not None:
            self.hint, self.live = hint, live
        scene = self.scene()
        scene.clear()
        self.tree = tree
        self.items_by_key, self.by_icon, self.links, self.linked, self.empty = {}, {}, None, {}, None
        if tree is None or tree.root is None:
            self.empty = EmptyItem(self.hint.split("\n"), self.fonts, self.live)
            scene.addItem(self.empty)
            scene.setSceneRect(self.empty.rect.adjusted(-30, -30, 30, 30))
            self.picked_key = None
            return
        fit(tree.boxes, self.fonts, self.labels)    # the cell as tall as the box that says most
        lay = getattr(tree, "lay", None)            # a fight's steps in a row (`core/encounter/fightwires.py`)
        if lay is not None:
            lay(W, H, BX + BW / 2, BX + BW, BH)
        else:
            cv.layout(tree, box_w=W, box_h=H)
        lines = QPainterPath()
        for box in tree.boxes:
            item = BoxItem(box, self.fonts, self.buttons_of(box) if self.buttons_of is not None else None,
                           self.labels, self.tips_of(box) if self.tips_of is not None else "")
            scene.addItem(item)
            self.items_by_key[box.key] = item
            # a Base ACE weenie used as it is (not in the folder: UNKNOWN) draws its Icon from the built-in
            # library as a creature or an item of the project's does (`cv.base_icon`)
            if box.icon and box.kind in (cv.CREATURE, cv.ITEM, cv.UNKNOWN) and self.pictures is not None:
                self.by_icon.setdefault(box.icon, []).append(item)
            if box.parent is not None and lay is None:
                x0, y0 = box.parent.x + BX + BW / 2, box.parent.y + H
                x1, y1 = box.x + BX + BW / 2, box.y
                mid = y1 - cv.GAP_Y / 2
                lines.moveTo(x0, y0)
                lines.lineTo(x0, mid)
                lines.lineTo(x1, mid)
                lines.lineTo(x1, y1)
        joined = QGraphicsPathItem(lines)
        joined.setPen(QPen(QColor("#666666"), 1.6))
        scene.addItem(joined)
        scene.setSceneRect(QRectF(-30, -30, tree.width + 60, tree.height + 60))
        self._cell = (W, H, BH)
        self._sizes = sizes()
        for oid in list(self.by_icon):
            icon = self.pictures.icon(oid)          # here already, or asked for now
            if icon is not None:
                self._icon_arrived(oid)
        if self.decorate is not None:
            self.decorate(self, tree)
        self._show_ticks()
        self.pick(self.picked_key if self.picked_key in self.items_by_key else None, tell=False)

    def _icon_arrived(self, oid):
        """A picture came from the decoding thread: put it on every box that has that icon."""
        items = self.by_icon.get(oid)
        if not items or self.pictures is None:
            return
        icon = self.pictures.icons.get(oid)
        if icon is None:
            return
        pix = icon.pixmap(ICON, ICON)
        for item in items:
            item.set_icon(pix)

    # ---- picking ----------------------------------------------------------------
    def box(self, key=None):
        item = self.items_by_key.get(self.picked_key if key is None else key)
        return item.box if item is not None else None

    def pick(self, key, tell=True):
        """Make this box the picked one."""
        old = self.items_by_key.get(self.picked_key)
        if old is not None:
            old.picked = False
            old.update()
        item = self.items_by_key.get(key)
        if item is not None and item.box.kind in (cv.MORE, cv.END):
            item = None
        self.picked_key = item.box.key if item is not None else None
        if item is not None:
            item.picked = True
            item.update()
        self.show_links({})
        if tell:
            self.picked.emit(self.picked_key)

    def show_links(self, to):
        """Thin lines from the box picked to the first box of each weenie in
        `to` ({wcid: [signal]}), each named for its signals."""
        scene = self.scene()
        if self.links is not None:
            for it in self.links:
                scene.removeItem(it)
        self.links, self.linked = [], {}
        src = self.items_by_key.get(self.picked_key)
        if src is None or self.tree is None:
            return
        view = self.viewport()
        base = view.palette().color(view.backgroundRole())       # what the canvas is painted with
        colour = signal_colour(base)
        path = QPainterPath()
        heads = QPainterPath()
        texts = []
        for n, (wcid, names) in enumerate(sorted(to.items())):
            there = self.tree.first.get(wcid)
            if there is None or there is src.box:
                continue
            self.linked[wcid] = list(names)
            a = QPointF(src.box.x + BX + BW / 2 + 20, src.box.y + (BH if there.y >= src.box.y else 0))
            b = QPointF(there.x + BX + BW / 2 - 20, there.y + (0 if there.y > src.box.y else BH))
            path.moveTo(a)
            path.lineTo(b)
            along = b - a                       # the arrowhead at the hearing end, pointing along the line
            length = math.hypot(along.x(), along.y()) or 1.0
            ux, uy = along.x() / length, along.y() / length
            heads.moveTo(b)
            heads.lineTo(QPointF(b.x() - 12 * ux + 5 * uy, b.y() - 12 * uy - 5 * ux))
            heads.lineTo(QPointF(b.x() - 12 * ux - 5 * uy, b.y() - 12 * uy + 5 * ux))
            heads.closeSubpath()
            label = QGraphicsSimpleTextItem(", ".join(f"\"{s}\"" for s in names))
            label.setFont(self.fonts[2])
            label.setBrush(colour)
            label.setPos((a.x() + b.x()) / 2 + 4, (a.y() + b.y()) / 2 - 14 + (n % 3) * 4)
            label.setZValue(3)
            backing = QGraphicsRectItem(label.mapRectToScene(label.boundingRect()).adjusted(-2, -1, 2, 1))
            backing.setBrush(QBrush(base))      # the canvas's own colour, so a line or an edge behind does not cut it
            backing.setPen(QPen(Qt.NoPen))
            backing.setZValue(2.5)
            scene.addItem(backing)
            scene.addItem(label)
            self.links += [backing, label]
        pen = QPen(colour, SIGNAL_WIDTH)
        pen.setDashPattern(SIGNAL_DASH)
        lines = QGraphicsPathItem(path)
        lines.setPen(pen)
        lines.setZValue(2)
        scene.addItem(lines)
        head = QGraphicsPathItem(heads)
        head.setPen(QPen(colour, 1))
        head.setBrush(QBrush(colour))
        head.setZValue(2)
        scene.addItem(head)
        self.links += [lines, head]

    def find(self, wcid, parent=None, row=None, link=cv.SPAWN):
        """The key of the box showing this weenie as that parent's row, else the
        first box showing it, else None."""
        if self.tree is None:
            return None
        first = None
        for b in self.tree.boxes:
            if b.wcid != wcid:
                continue
            if first is None:
                first = b.key
            if b.link == link and b.parent is not None and b.parent.wcid == parent and b.row == row:
                return b.key
        return first

    def show_box(self, key):
        item = self.items_by_key.get(key)
        if item is not None:
            self.ensureVisible(item, 40, 60)

    def anchor(self, key=None, part="body"):
        """Where on the screen a menu for this box's button opens: under it."""
        self._mine()
        item = self.items_by_key.get(key)
        if item is None:
            target = self.empty.mapToScene(self.empty.rect.bottomLeft()) if self.empty is not None else QPointF(0, 0)
        else:
            rect = FLAG if part == "flag" else BUTTONS.get(part, BODY)
            target = item.mapToScene(rect.bottomLeft())
        return self.viewport().mapToGlobal(self.mapFromScene(target))

    # ---- ticking boxes ------------------------------------------------------------
    def begin_ticks(self, ticked=(), tickable=None):
        """Start ticking: a click on a box ticks or unticks its weenie. `tickable`
        is the WCIDs that may be ticked (None: any box with a weenie)."""
        self.ticking = True
        self.tickable = None if tickable is None else set(tickable)
        self.ticks = {w for w in ticked if self.tickable is None or w in self.tickable}
        self._show_ticks()

    def end_ticks(self):
        """Stop ticking and return the WCIDs ticked, in the tree's order."""
        order = [b.wcid for b in (self.tree.boxes if self.tree is not None else ())]
        out = sorted(self.ticks, key=lambda w: order.index(w) if w in order else len(order))
        self.ticking, self.ticks, self.tickable = False, set(), None
        self._show_ticks()
        return out

    def _show_ticks(self):
        for item in self.items_by_key.values():
            w = item.box.wcid
            item.ticked = self.ticking and w in self.ticks
            item.faint = self.ticking and (w is None or (self.tickable is not None and w not in self.tickable))
            item.faint = item.faint or self.grey
            item.update()

    def tick(self, wcid):
        """Tick or untick a weenie; False when it may not be ticked."""
        if wcid is None or (self.tickable is not None and wcid not in self.tickable):
            return False
        self.ticks ^= {wcid}
        self._show_ticks()
        self.ticks_changed.emit()
        return True

    # ---- pan, zoom, fit -------------------------------------------------------------
    def sizeHint(self):
        """The width a view would like; the height its least. A graphics view's own wish is the scene's
        size as drawn, so a taller tree (or wider words, as on Windows) made the Build page's preferred
        height follow the tree and not its least height."""
        return QSize(super().sizeHint().width(), self.minimumHeight())

    def fit(self):
        """Show the whole tree, never larger than life."""
        rect = self.scene().sceneRect()
        if rect.isEmpty():
            return
        self.resetTransform()
        view = self.viewport().rect()
        scale = min(view.width() / rect.width(), view.height() / rect.height(), 1.0)
        self.zoom = max(scale, 0.02)
        self.scale(self.zoom, self.zoom)
        self.centerOn(rect.center())

    def zoom_by(self, factor):
        new = min(max(self.zoom * factor, 0.05), 3.0)
        factor = new / self.zoom
        self.zoom = new
        self.scale(factor, factor)

    def _mine(self):
        """Draw and hit-test with this canvas's own cell sizes (`use_sizes`)."""
        if getattr(self, "_sizes", None) is not None and self._sizes != sizes():
            use_sizes(self._sizes)

    def paintEvent(self, event):
        self._mine()
        super().paintEvent(event)

    def showEvent(self, event):
        """The cell's sizes are shared by every canvas (`measure`, `fit`): another
        canvas that drew since may have made them another size, so a tree laid out
        with other sizes is laid out again as this canvas is shown."""
        super().showEvent(event)
        if self.tree is not None and self.tree.root is not None and self._cell != (W, H, BH):
            self.show_tree(self.tree)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit_soon:
            self.fit()

    def wheelEvent(self, event):
        self.fit_soon = False
        steps = event.angleDelta().y() / 120.0
        if steps:
            self.zoom_by(1.15 ** steps)
        event.accept()

    def _hit(self, event):
        """(item, the part of it) under the mouse."""
        pos = self.mapToScene(event.position().toPoint())
        for item in self.scene().items(pos):
            if isinstance(item, BoxItem):
                part = item.part_at(item.mapFromScene(pos))
                if part is not None:
                    return item, part
            elif isinstance(item, EmptyItem):
                return item, "start"
        return None, None

    def mousePressEvent(self, event):
        self._mine()
        if event.button() != Qt.LeftButton:
            return super().mousePressEvent(event)
        self.fit_soon = False
        item, part = self._hit(event)
        if item is None:
            self._pan = event.position()
            self.viewport().setCursor(Qt.ClosedHandCursor)
        elif part == "start":
            if item.live:
                self.pressed.emit("start", None)
        elif self.ticking:
            self.tick(item.box.wcid)
        elif item.box.kind == cv.MORE:
            self.pressed.emit("more", item.box.parent.key)
        elif item.box.kind == cv.END:
            pass                                    # it is no weenie: nothing to pick, edit or remove here
        else:
            if item.box.key != self.picked_key:
                self.pick(item.box.key)
            if part != "body":
                self.pressed.emit(part, item.box.key)
        event.accept()

    def contextMenuEvent(self, event):
        """A right click on a box: picked, and the page asked for its menu ("How many…",
        "Open weenie") as "context"."""
        self._mine()
        pos = self.mapToScene(event.pos())
        item = next((i for i in self.scene().items(pos) if isinstance(i, BoxItem)), None)
        if item is None or self.ticking or item.box.kind in (cv.MORE, cv.END):
            return super().contextMenuEvent(event)
        if item.box.key != self.picked_key:
            self.pick(item.box.key)
        self.pressed.emit("context", item.box.key)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        self._mine()
        item, part = self._hit(event)
        if part == "body" and not self.ticking and item.box.kind not in (cv.MORE, cv.END):
            self.pressed.emit("counts", item.box.key)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._pan is None:
            return super().mouseMoveEvent(event)
        d = event.position() - self._pan
        self._pan = event.position()
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(d.x()))
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(d.y()))
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._pan is not None:
            self._pan = None
            self.viewport().unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)
