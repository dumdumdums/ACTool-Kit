"""The window's shared panes, as widgets: the left pane, the right pane titled
"Inspector" and the bottom dock (`core/panes.py` names them). They live in `core`,
beside the pane registry, because the panels will offer parts to them; the shell makes
one `Pane` for each registered pane and puts it at its edge.

A pane is a `QDockWidget` whose title bar is its heading (a `Heading`: a filled bar, the words bold
and centred, a line under it; the bottom dock, with no words, is plain): its words, anything the
pane adds there (the Content pane's greyed "+ New" and "More"), and on the right the
pushpin, the fold button and a plain × (none on the bottom dock, which folds and is
never closed). Folded, the heading goes and the pane is a strip at its edge holding
its name, written upright on a side, and the button that unfolds it. The pane holds no
state of its own beyond what is drawn: the shell keeps folded, closed and pinned
(`core.panes.PaneState`) and tells the pane how to look (`show_folded`, `set_pinned`);
the pane says what was clicked through its signals. A right click on the heading or
on the strip asks for the panes' menu (`menu_asked`, the point on the screen).

Pinned, a pane cannot be dragged to another edge or floated (its dock features are
none); unpinned, it can be moved and floated. Nothing here hides a pane by itself.

**How it looks** (the drawing "Frame-first", his: "panes are flat, doesn't have the nice
roudning with the dark spaces in between"): every pane is a card - the window's colour, a
1px border, corners rounded 8px (`CARD_RADIUS`) - painted by the pane itself (`paint_card`),
never by a style sheet that would reach a panel inside, with `GAP` of the gap colour
between it and its neighbours (`set_outer`: the shell says which sides face the window's
edge). The pushpin is the drawing's outline icon (`pin_icon`, drawn from its path, in the
text colour), the fold button bordered and the × a plain glyph, no box, each at least `HIT` square. Folded, a side pane is a strip `SIDE_STRIP` wide,
its name across it when it fits and upright when not; the bottom dock a strip
`BOTTOM_STRIP` high holding what the shell puts there (`set_strip`: the dock's headings,
`core/dock.py`), else saying what `PaneSpec.empty` says, its ▴ at the right; `set_lead` puts
the dock's headings at the start of its heading while it is open, and `set_trail` and
`set_strip_trail` put a widget (the dock's count) at the end of the heading, before the
pushpin, and at the end of the strip, just left of the ▴. Every colour
comes from `core.theme.frame_colours`; `restyle` paints it again after a theme change.
"""
from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QBoxLayout, QDockWidget, QHBoxLayout,
                               QLabel, QSizePolicy, QStackedWidget, QToolButton,
                               QVBoxLayout, QWidget)

from . import theme

CLOSE = "×"
CARD_RADIUS = 8                     # a card's corners (the drawing's border-radius: 8px)
GAP = 8                             # the gap colour between cards and around the window's edge
BOTTOM_GAP = 6                      # under the bottom dock's strip (the drawing's margin 0 8px 6px)
SIDE_STRIP = 68                     # a side pane folded (the drawing's right strip)
BOTTOM_STRIP = 30                   # the bottom dock folded
PAD = 10                            # inside a card (the drawing's padding: 10px)
HIT = 22                            # the least a heading's button is, square
ICON_HIT = 30                       # the pop-out, the ×, and the « » folds: the least a click target is, square (was HIT, 22)
ICON_GLYPH = 1.5                    # and drawn this much larger than the words: 18px at 12 (was 12px, and 14.8px for the × and »)
GLYPH = 16 / 13                     # × and the arrows drawn this much larger than the words (the drawing's 16px to 13px)
# the drawing's pushpin: an SVG path on a 24 square, stroked 2 wide, round ends
PIN_PATHS = ("M9 3h6l-1 6 4 4H6l4-4-1-6z", "M12 13v8")
PIN_SIZE = 15
# the question windows' warning sign: a triangle and its "!", outline only
WARNING_PATHS = ("M12 3L22 20H2z", "M12 9v5", "M12 17.4v0.1")
# the top bar's "i" beside Source: a circle, an "i" with its dot
INFO_PATHS = ("M12 11v6", "M12 7.4v0.1")
INFO_SIZE = 14
SOURCE_GAP = 4                      # between the Source's words and its "i"
# the fold button's glyph, and the strip's, by the edge the pane is at
FOLD = {"left": "«", "right": "»", "bottom": "▾"}
UNFOLD = {"left": "»", "right": "«", "bottom": "▴"}
MAX = 16777215                      # Qt's QWIDGETSIZE_MAX


def _svg_path(d):
    """A QPainterPath from an SVG path of absolute M, l (relative line), h and H, and z: all
    the drawing's pushpin uses."""
    import re
    path, x, y, start = QPainterPath(), 0.0, 0.0, (0.0, 0.0)
    for cmd, args in re.findall(r"([MmLlHhVvZz])([^MmLlHhVvZz]*)", d):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd == "M":
            x, y = nums[0], nums[1]
            path.moveTo(x, y)
            start = (x, y)
            nums = nums[2:]
            cmd = "L"
        if cmd in "Ll":
            for i in range(0, len(nums) - 1, 2):
                x, y = (nums[i], nums[i + 1]) if cmd == "L" else (x + nums[i], y + nums[i + 1])
                path.lineTo(x, y)
        elif cmd in "Hh":
            for n in nums:
                x = n if cmd == "H" else x + n
                path.lineTo(x, y)
        elif cmd in "Vv":
            for n in nums:
                y = n if cmd == "V" else y + n
                path.lineTo(x, y)
        elif cmd in "Zz":
            path.closeSubpath()
            x, y = start
    return path


def pin_icon(colour, pinned=True, size=PIN_SIZE, ratio=2.0):
    """The drawing's outline pushpin in this colour: upright while pinned, leaning while not."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    if not pinned:
        p.translate(12, 12)
        p.rotate(45)
        p.translate(-12, -12)
    pen = QPen(QColor(colour), 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    for d in PIN_PATHS:
        p.drawPath(_svg_path(d))
    p.end()
    return QIcon(pm)


def inspector_icon(colour, size=PIN_SIZE + 2, ratio=2.0):
    """A panel at the window's right edge in this colour: an outline with its right third filled
    (the top bar's Inspector button)."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(colour), 2)
    p.scale(size / 24, size / 24)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(3, 4, 18, 16, 2, 2)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawRect(15, 5, 5, 14)
    p.end()
    return QIcon(pm)


def warning_pixmap(colour, size, ratio=2.0):
    """The question windows' warning sign in this colour: a triangle outline with its "!", no fill, the pin's stroke (2 on
    the 24 grid), `size` pixels square, drawn at `ratio` times that so it is crisp on a
    high-DPI screen (the stroke and the shape of the "!")."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    pen = QPen(QColor(colour), 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    for d in WARNING_PATHS:
        p.drawPath(_svg_path(d))
    p.end()
    return pm


def info_pixmap(colour, size=INFO_SIZE, ratio=2.0):
    """The "i" after the top bar's Source in this colour: a circle outline with an "i", no fill,
    the pushpin's stroke (2 on the 24 grid), `size` pixels square."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    unit = size / 24
    p.scale(unit, unit)
    pen = QPen(QColor(colour), 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawEllipse(QRectF(2.5, 2.5, 19, 19))
    for d in INFO_PATHS:
        p.drawPath(_svg_path(d))
    p.end()
    return pm


def eye_pixmap(colour, size=INFO_SIZE, seen=True, ratio=2.0):
    """The Plan's Seen: an eye's outline and its pupil in this colour, the pushpin's
    stroke (2 on the 24 grid), `size` pixels square; `seen` False strikes it through, corner to corner
    (players cannot see the weenie). the shape."""
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    unit = size / 24
    p.scale(unit, unit)
    pen = QPen(QColor(colour), 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    eye = QPainterPath()
    eye.moveTo(2, 12)
    eye.cubicTo(5, 6, 9, 5, 12, 5)
    eye.cubicTo(15, 5, 19, 6, 22, 12)
    eye.cubicTo(19, 18, 15, 19, 12, 19)
    eye.cubicTo(9, 19, 5, 18, 2, 12)
    eye.closeSubpath()
    p.drawPath(eye)
    p.drawEllipse(QRectF(9, 9, 6, 6))
    if not seen:
        p.drawLine(4, 3, 20, 21)
    p.end()
    return pm


class SourceBar(QWidget):
    """The top bar's "Source: ..." and, after its words, an "i" while the project has other
    ranges, its tip listing them one a line. Its width does not move with the words, so the tabs
    do not jump: `show_line` is given the width the picked project's own line needs, in this
    font's metrics, and with a project picked the bar is that wide and never more. A shorter
    line sits inside it; a longer one (a tab of another project with a longer name) is cut at
    the right with an ellipsis to fit, and the whole line is the label's tooltip. A line that
    fits has no tooltip. The "i" keeps its place and its own tip; the cut makes room for it.
    With no project picked the bar is as wide as its line."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(SOURCE_GAP)
        self.label = QLabel()
        self.label.setMinimumWidth(0)
        self.icon = QLabel()
        self.icon.setFixedSize(INFO_SIZE, INFO_SIZE)
        self.icon.hide()
        lay.addWidget(self.label)
        lay.addWidget(self.icon)
        lay.addStretch(1)
        self.floor = 0              # the bar's width
        self.colour = "#ffffff"

    def need(self, text, icon):
        """The width this line needs: its words in this font and, with the "i", its gap and size."""
        return self.label.fontMetrics().horizontalAdvance(text) + 2 + (SOURCE_GAP + INFO_SIZE if icon else 0)

    def show_line(self, text, others, own_need, colour=None):
        """Show `text` (with the "i" for `others`, the tip's lines) in a bar `own_need` wide, the
        width the picked project's own line needs (0 with none: then as wide as the line)."""
        if colour:
            self.colour = colour
        icon = bool(others)
        width = own_need if own_need > 0 else (self.need(text, icon) if text else 0)
        room = max(0, width - (SOURCE_GAP + INFO_SIZE if icon else 0))
        shown = self.label.fontMetrics().elidedText(text, Qt.ElideRight, room) if text else ""
        self.label.setText(shown)
        self.label.setToolTip(text if shown != text else "")
        self.icon.setVisible(icon)
        if icon:
            self.icon.setPixmap(info_pixmap(self.colour))
            self.icon.setToolTip("\n".join(others))
        else:
            self.icon.clear()
            self.icon.setToolTip("")
        self.floor = width
        self.setFixedWidth(width)

    def recolour(self, colour):
        self.colour = colour
        if self.icon.isVisible():
            self.icon.setPixmap(info_pixmap(colour))


def paint_card(widget, rect, colours=None):
    """A card in this rectangle of the widget: the card colour, a 1px border, rounded."""
    c = colours or theme.frame_colours()
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(c["border"]), 1))
    p.setBrush(QColor(c["card"]))
    p.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), CARD_RADIUS, CARD_RADIUS)
    p.end()


def glyph_font(widget, scale=GLYPH):
    """The widget's font, larger by `scale`: a × or an arrow as large as the drawing's."""
    f = widget.font()
    if f.pointSizeF() > 0:
        f.setPointSizeF(f.pointSizeF() * scale)
    else:
        f.setPixelSize(round(f.pixelSize() * scale))
    widget.setFont(f)
    return widget


def button_sheet(kind, c=None):
    """The style of one of the frame's small buttons, set on that button alone (nothing
    inside it): "boxed" (the pin, the fold button: a 1px border, rounded), "plain" (×,
    the arrows: no box, the text colour) or "greyed" (+ New and More: a box, faint words)."""
    c = c or theme.frame_colours()
    hover = f"QToolButton:hover {{ background:{c['lit']}; }}"
    if kind == "boxed":
        return (f"QToolButton {{ border:1px solid {c['edge']}; border-radius:5px; padding:4px 4px;"
                f" background:transparent; color:{c['text']}; }} QToolButton:checked {{ background:transparent; }} " + hover)
    if kind == "greyed":
        return (f"QToolButton {{ border:1px solid {c['edge']}; border-radius:5px; padding:4px 6px;"
                f" background:transparent; color:{c['text']}; }} QToolButton:disabled {{ color:{c['faint']}; }}"
                f" QToolButton::menu-indicator {{ image:none; width:0; }} " + hover)
    return (f"QToolButton {{ border:0; padding:0 4px; background:transparent; color:{c['text']};"
            f" border-radius:5px; }} QToolButton:disabled {{ color:{c['faint']}; }} " + hover)


class Squeeze(QToolButton):
    """A heading's button that gives up its words for a short form when the pane is too
    narrow for them (the Explorer's greyed "+ New ▾" and "··· More ▾" at his 260 wide, where
    the drawing's 350 holds them whole); its tip keeps the words. Its least width is the
    short form's, so it never holds the pane wider than its heading needs."""

    def __init__(self, words, short, parent=None):
        super().__init__(parent)
        self.words, self.short = words, short
        self.setText(words)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def _hint(self, text):
        keep = self.text()
        self.setText(text)
        size = super().sizeHint()
        self.setText(keep)
        return size

    def sizeHint(self):
        return self._hint(self.words)

    def minimumSizeHint(self):
        return self._hint(self.short)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        want = self.words if self.width() >= self._hint(self.words).width() else self.short
        if self.text() != want:
            self.blockSignals(True)
            self.setText(want)
            self.blockSignals(False)


class Card(QWidget):
    """A card holding other widgets (the middle, around the panel shown): painted as a
    pane's card is, and its border and rounded corners painted again over what is inside
    (`_Edge`), so a panel filling its own background keeps the card's corners."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.edge = _Edge(self)

    def paintEvent(self, _event):
        paint_card(self, self.rect())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.edge.setGeometry(self.rect())
        self.edge.raise_()


class _Edge(QWidget):
    """A card's border and corners, over everything in it; it takes no click."""

    def __init__(self, card):
        super().__init__(card)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, _event):
        c = theme.frame_colours()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        whole, rounded = QPainterPath(), QPainterPath()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        whole.addRect(QRectF(self.rect()))
        rounded.addRoundedRect(r, CARD_RADIUS, CARD_RADIUS)
        p.fillPath(whole.subtracted(rounded), QColor(c["gap"]))
        p.setPen(QPen(QColor(c["border"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(rounded)
        p.end()


def pin_tip(name, pinned):
    if pinned:
        return (f"Pinned: {name} stays where it is. Click to unpin it, so it can be dragged "
                f"to another edge or floated.")
    return f"Not pinned: {name} can be dragged to another edge or floated. Click to pin it where it is."


def fold_tip(name):
    return f"Fold {name} to its strip"


def unfold_tip(name):
    return f"Unfold {name}"


def close_tip(name):
    return f"Close {name}: View brings it back"


class Upright(QAbstractButton):
    """A pane's name on its strip at a side: across the strip when it fits in `SIDE_STRIP`
    (the drawing's "Inspector"), else written bottom to top; a click unfolds."""

    def across(self):
        return self.fontMetrics().horizontalAdvance(self.text()) + 2 <= SIDE_STRIP - 10

    def sizeHint(self):
        fm = self.fontMetrics()
        if self.across():
            return QSize(fm.horizontalAdvance(self.text()) + 2, fm.height() + 16)
        return QSize(fm.height() + 6, fm.horizontalAdvance(self.text()) + 12)

    minimumSizeHint = sizeHint

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(QColor(theme.frame_colours()["text"]))
        if self.across():
            p.drawText(self.rect(), Qt.AlignCenter, self.text())
        else:
            p.translate(0, self.height())
            p.rotate(-90)
            p.drawText(0, 0, self.height(), self.width(), Qt.AlignCenter, self.text())
        p.end()


class _Balance(QWidget):
    """Empty room at the start of a heading as wide as what is at its end, so the words stand in
    the middle of the bar. It asks for that width and gives it up first (its least is none)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.room = 0
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setFixedHeight(0)

    def sizeHint(self):
        return QSize(self.room, 0)

    def minimumSizeHint(self):
        return QSize(0, 0)


class Heading(QWidget):
    """A pane's heading bar: filled in the
    theme's `head` colour with its top corners rounded as the card's, a 2px `head_line` under
    it, the words bold and centred in the whole bar, the pane's own buttons staying at its
    right. `style_title` turns it on, for the label that holds the words; the layout's other
    widgets after that label are what it balances (`_Balance`), so the words are centred in
    the bar, and in the room left when the bar is too narrow for that (the Explorer's + New
    and More are among them). A heading not given a title is a plain widget (the bottom
    dock's, which has no words of its own)."""

    def __init__(self, line=True):
        super().__init__()
        self.title = None
        self.balance = None
        self.line = line

    def style_title(self, title):
        self.title = title
        title.setAlignment(Qt.AlignCenter)
        self.balance = _Balance(self)
        self.balance.hide()
        self.layout().insertWidget(0, self.balance)
        self.restyle()

    def restyle(self):
        if self.title is not None:
            self.title.setStyleSheet(f"color:{theme.frame_colours()['head_text']};")
        self.update()

    def minimumSizeHint(self):
        """What the layout asks for, less the balance's spacing: it gives up its room first, and the
        bar is never asked to be wider for it (the Explorer's heading whole at 260)."""
        m = super().minimumSizeHint()
        if self.balance is not None and not self.balance.isHidden():
            return QSize(m.width() - self.layout().spacing(), m.height())
        return m

    def event(self, e):
        if e.type() == QEvent.LayoutRequest:
            self._centre()
        return super().event(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._centre()

    def _centre(self):
        if self.balance is None:
            return
        lay = self.layout()
        m = lay.contentsMargins()
        after = [lay.itemAt(i).widget() for i in range(lay.indexOf(self.title) + 1, lay.count())]
        sp = lay.spacing()
        at_end = sum((w.width() if w.isVisible() and w.width() > 0 else max(w.sizeHint().width(), w.minimumWidth())) + sp
                     for w in after if w is not None and not w.isHidden())
        want = at_end + m.right() - m.left() - sp
        words = self.title.fontMetrics().horizontalAdvance(self.title.text()) + 8
        avail = self.width() - m.left() - m.right() - at_end - 2 * sp
        room = max(0, min(want, avail - words - sp))
        if room != self.balance.room:
            self.balance.room = room
            self.balance.setVisible(room > 0)      # none: no gap of the layout's spacing either
            self.balance.updateGeometry()

    def paintEvent(self, _e):
        if self.title is None:
            return
        c = theme.frame_colours()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, w, h = CARD_RADIUS - 1, self.width(), self.height()
        path = QPainterPath()
        path.moveTo(0, h)
        path.lineTo(0, r)
        path.quadTo(0, 0, r, 0)
        path.lineTo(w - r, 0)
        path.quadTo(w, 0, w, r)
        path.lineTo(w, h)
        path.closeSubpath()
        p.fillPath(path, QColor(c["head"]))
        if self.line:
            p.fillRect(0, h - 2, w, 2, QColor(c["head_line"]))
        p.end()


class Pane(QDockWidget):
    fold_asked = Signal()           # the fold button: fold
    unfold_asked = Signal()         # the strip's button or name: unfold
    close_asked = Signal()          # ×
    pin_asked = Signal(bool)        # the pushpin, to this
    menu_asked = Signal(QPoint)     # a right click on the heading or the strip, where
    heading_changed = Signal()      # `set_heading`: what the pane shows has another name

    def __init__(self, spec, parent=None, extra=()):
        super().__init__(spec.name, parent)
        self.spec = spec
        self.setObjectName(f"pane.{spec.id}")
        self.edge = spec.edge
        self.folded = False
        self.outer = (0, 0, 0, 0)       # the gap left, top, right and bottom of the card (`set_outer`)
        self.extra = tuple(extra)

        self.heading = Heading()
        h = QHBoxLayout(self.heading)
        h.setContentsMargins(PAD - 4, PAD - 1, PAD - 4, 0 if not spec.heading else PAD - 4)
        h.setSpacing(1)                 # the drawing's 6, less: the Explorer's heading whole at 260 wide with the 30px buttons (4 before; the side margins 6, 8 before)
        self.words = QLabel(spec.heading)
        f = self.words.font()
        f.setBold(True)
        self.words.setFont(f)
        h.addWidget(self.words, 1)
        for w in extra:
            h.addWidget(w)
        self.pin = QToolButton()        # the drawing's outline pushpin: an icon, no words
        self.pin.setCheckable(True)
        self.pin.setIconSize(QSize(PIN_SIZE, PIN_SIZE))
        self.pin.clicked.connect(lambda on: self.pin_asked.emit(on))
        h.addWidget(self.pin)
        self.fold = QToolButton()
        self.fold.setToolTip(fold_tip(spec.name))
        self.fold.clicked.connect(lambda _c=False: self.fold_asked.emit())
        h.addWidget(self.fold)
        self.close_button = None
        if spec.closable:
            self.close_button = QToolButton()
            self.close_button.setText(CLOSE)
            self.close_button.setToolTip(close_tip(spec.name))
            self.close_button.clicked.connect(lambda _c=False: self.close_asked.emit())
            glyph_font(self.close_button, ICON_GLYPH)
            h.addWidget(self.close_button)
        if spec.heading:                # the bottom dock has none: its headings are its own (core/dock.py)
            self.heading.style_title(self.words)
        # the title bar holds the heading; folded, the heading is hidden and the bar takes no room
        bar = self.bar = QWidget()
        b = QVBoxLayout(bar)
        b.setContentsMargins(0, 0, 0, 0)
        b.addWidget(self.heading)
        self.setTitleBarWidget(bar)

        self.strip = QWidget()
        self._strip_lay = QBoxLayout(QBoxLayout.TopToBottom, self.strip)
        self._strip_lay.setContentsMargins(4, 6, 4, 6)
        self._strip_lay.setSpacing(8)
        self.unfold = QToolButton(self.strip)     # made in its strip: never a window of its own
        self.unfold.setToolTip(unfold_tip(spec.name))
        self.unfold.clicked.connect(lambda _c=False: self.unfold_asked.emit())
        glyph_font(self.unfold, ICON_GLYPH)
        glyph_font(self.fold, ICON_GLYPH)
        self.upright = Upright(self.strip)
        self.upright.setText(spec.heading)
        self.upright.setToolTip(unfold_tip(spec.name))
        self.upright.clicked.connect(lambda _c=False: self.unfold_asked.emit())
        self.strip_words = QLabel(spec.empty, self.strip)     # the bottom dock's strip: what it holds
        self.strip_extra = None                               # or what `set_strip` puts there
        self.strip_trail = None                               # or what `set_strip_trail` puts there
        self.strip_words.setToolTip(unfold_tip(spec.name))
        self.pin.setMinimumSize(HIT, HIT)   # a narrow pane squeezes them no further than this
        for w in (self.fold, self.unfold) + ((self.close_button,) if self.close_button else ()):
            w.setFixedSize(ICON_HIT, ICON_HIT)      # exactly this, so the strips and headings keep their drawn sizes

        # empty until a panel's part is put in it, saying so
        self.body = QLabel(spec.empty) if spec.empty else QWidget()
        if spec.empty:
            self.body.setAlignment(Qt.AlignCenter)
            self.body.setWordWrap(True)
        self.body.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.body)
        self.pages.addWidget(self.strip)
        self.inner = QWidget()          # the pages, inside the card's border and padding
        v = QVBoxLayout(self.inner)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.pages)
        self.setWidget(self.inner)

        for w in (self.heading, self.strip, self.upright):
            w.setContextMenuPolicy(Qt.CustomContextMenu)
            w.customContextMenuRequested.connect(lambda pos, w=w: self.menu_asked.emit(w.mapToGlobal(pos)))
        self.set_pinned(True)
        self.topLevelChanged.connect(lambda _floating: self._margins())
        self._lay_strip()
        self.restyle()

    # ---- how it looks ---------------------------------------------------------------------
    def restyle(self):
        """Paint it again in the theme's colours (`core.theme.frame_colours`)."""
        c = theme.frame_colours()
        self.pin.setStyleSheet(button_sheet("boxed", c))
        self.fold.setStyleSheet(button_sheet("boxed", c))
        self.unfold.setStyleSheet(button_sheet("plain", c))
        if self.close_button is not None:
            self.close_button.setStyleSheet(button_sheet("plain", c))
        for w in self.extra:
            if isinstance(w, QToolButton):
                w.setStyleSheet(button_sheet("greyed", c))
        for w in (self.strip_words,) + ((self.body,) if isinstance(self.body, QLabel) and self.spec.empty else ()):
            w.setStyleSheet(f"color:{c['dim']};")
        self.set_pinned(self.pin.isChecked())
        self.heading.restyle()
        self.update()

    def set_outer(self, left, top, right, bottom):
        """The gap between this card and what is beside it, each side (the shell's: a side
        facing the window's edge, or the top bar, has `GAP`; one beside another card has
        none, the window's separator being the gap)."""
        self.outer = (left, top, right, bottom)
        self._margins()

    def _margins(self):
        l, t, r, b = (0, 0, 0, 0) if self.isFloating() else self.outer
        self.bar.layout().setContentsMargins(l + 1, t + 1, r + 1, 0)
        if self.folded:
            self.inner.layout().setContentsMargins(l + 1, t + 1, r + 1, b + 1)
        else:
            self.inner.layout().setContentsMargins(l + PAD, 8, r + PAD, b + PAD)
        self.update()

    def card_rect(self):
        """Where the card is drawn: the whole pane but its gap."""
        l, t, r, b = (0, 0, 0, 0) if self.isFloating() else self.outer
        return self.rect().adjusted(l, t, -r, -b)

    def paintEvent(self, event):
        paint_card(self, self.card_rect())

    def set_heading(self, words):
        """What the pane shows now has this heading (Library, Search or GitHub in the left
        pane, later): the heading and the strip's upright name say it, and the rows that list
        the pane (`row_name`) follow."""
        self.words.setText(words)
        self.upright.setText(words)
        self.upright.setVisible(self.edge in ("left", "right") and bool(words))
        self.heading_changed.emit()

    def row_name(self):
        """The pane's row in View and in a heading's right click, from its own heading:
        "Explorer" for "EXPLORER"; the registry's name for a pane with no heading words."""
        words = self.words.text()
        if not words:
            return self.spec.name
        return words.capitalize() if words.isupper() else words

    def set_body(self, widget):
        """Put what the pane shows in it (a panel's part, later; the Content pane's list now)."""
        self.pages.removeWidget(self.body)
        self.body.deleteLater()
        self.body = widget
        self.pages.insertWidget(0, widget)
        self.pages.setCurrentIndex(1 if self.folded else 0)

    def set_lead(self, widget):
        """Put this at the start of the heading, before its words (the bottom dock's
        headings: Problems, SQL Preview, Activity)."""
        self.heading.layout().insertWidget(0, widget)

    def set_strip(self, widget):
        """What the bottom dock's strip holds in place of `PaneSpec.empty`'s words (its
        headings, each opening it on that heading); a right click on it asks for the panes'
        menu as the strip's does."""
        self.strip_extra = widget
        widget.setParent(self.strip)
        widget.setContextMenuPolicy(Qt.CustomContextMenu)
        widget.customContextMenuRequested.connect(lambda pos: self.menu_asked.emit(widget.mapToGlobal(pos)))
        self._lay_strip()

    def set_trail(self, widget):
        """Put this at the end of the heading's words, before the pushpin (the dock's count
        while it is open)."""
        lay = self.heading.layout()
        lay.insertWidget(lay.indexOf(self.pin), widget)

    def set_strip_trail(self, widget):
        """Put this at the end of the strip, just left of its unfold button (the dock's
        count while it is folded)."""
        self.strip_trail = widget
        widget.setParent(self.strip)
        self._lay_strip()

    def strip_size(self):
        """How thick the strip is with its gap: `SIDE_STRIP` at a side (more when its name
        upright or its button needs it), `BOTTOM_STRIP` at the bottom."""
        l, t, r, b = (0, 0, 0, 0) if self.isFloating() else self.outer
        if self.edge in ("left", "right"):
            return max(SIDE_STRIP, self.unfold.sizeHint().width() + 10, self.upright.sizeHint().width() + 10) + l + r
        return max(BOTTOM_STRIP, self.unfold.sizeHint().height()) + t + b

    def _lay_strip(self):
        lay = self._strip_lay
        while lay.count():
            lay.takeAt(0)
        side = self.edge in ("left", "right")
        lay.setDirection(QBoxLayout.TopToBottom if side else QBoxLayout.LeftToRight)
        self.fold.setText(FOLD.get(self.edge, FOLD["left"]))
        self.unfold.setText(UNFOLD.get(self.edge, UNFOLD["left"]))
        if side:
            lay.setContentsMargins(4, 6, 4, 6)
            lay.addWidget(self.unfold, 0, Qt.AlignHCenter)
            lay.addWidget(self.upright, 0, Qt.AlignHCenter)
            lay.addStretch(1)
        else:
            lay.setContentsMargins(PAD + 2, 0, 6, 0)
            lay.addWidget(self.strip_extra or self.strip_words, 0, Qt.AlignVCenter)
            lay.addStretch(1)
            if self.strip_trail is not None:
                lay.addWidget(self.strip_trail, 0, Qt.AlignVCenter)
            lay.addWidget(self.unfold, 0, Qt.AlignVCenter)
        self.upright.setVisible(side and bool(self.spec.heading))
        self.strip_words.setVisible(not side and bool(self.spec.empty))
        if self.strip_extra is not None:
            self.strip_extra.setVisible(not side)

    def show_folded(self, folded, edge=None):
        """Show the pane folded to its strip or not, at this edge ("left", "right" or
        "bottom"; where it is now when not given)."""
        self.folded = bool(folded)
        if edge:
            self.edge = edge
        self._lay_strip()
        self.heading.setVisible(not self.folded)
        self.pages.setCurrentIndex(1 if self.folded else 0)
        self._margins()
        self.setMinimumSize(0, 0)
        self.setMaximumSize(MAX, MAX)
        if self.folded:
            if self.edge in ("left", "right"):
                self.setFixedWidth(self.strip_size())
            else:
                self.setFixedHeight(self.strip_size())

    def set_pinned(self, pinned):
        self.pin.setChecked(bool(pinned))
        c = theme.frame_colours()
        self.pin.setIcon(pin_icon(c["text"] if pinned else c["dim"], bool(pinned)))
        self.pin.setToolTip(pin_tip(self.spec.name, pinned))
        self.setFeatures(QDockWidget.NoDockWidgetFeatures if pinned else
                         QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
