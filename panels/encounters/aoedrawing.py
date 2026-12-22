"""The AoE Hot Spots Generators page's two drawings: `Drawing`, the spots from above, played as the
server runs them; and `SideView`, one spot from the side with the player beside it.

Moved out of `patterns.py` as it was; `patterns.py` imports every name again."""
import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core.dat import touchshapes as TS
from core.encounter import patterns as PT

from .aoecommon import (RING_COLOURS, REACH_COLOUR, SAFE_COLOUR, SEEN_COLOUR, SEEN_ALPHA, HURTS_KEY, PLAYER_COLOUR,
                        PLAYER_TALL, HURT_COLOUR, SAFE_EDGE, PLAY_TICK)


class Drawing(QWidget):
    """The spots seen from above, coloured by ring (or square, or step along the arms), each
    as wide as a spot; north up. A windmill: its blades at the shown step strong, its other
    step positions faint, an arrow for the way it turns, and a timer stepping the blades
    round at the real step time.

    **Playing.** Every other shape plays as the server would run it: the groups shown at the
    time `t` are the core's (`patterns.shown_at`, from the steps `patterns.schedule` makes and
    `patterns.ends_at`), so the drawing cannot disagree with what is written. At the end
    everything goes, `PLAY_PAUSE` seconds of nothing, and it starts again; a pattern longer
    than `PLAY_MOST` seconds plays faster (`play_speed`). Paused, every group is drawn. One
    timer for both, stopped while the drawing is hidden."""
    moved = Signal()                        # the readout's words changed

    def __init__(self, parent=None):
        super().__init__(parent)
        self.groups, self.width_m = [], 1.0
        self.picture_m = 0.0                # the graphic's width: 0 is not known, and is not drawn
        self.windmill = False
        self.clockwise = True
        self.shown = 0                      # the windmill's step position drawn strong
        self.playing = True
        self.steps, self.end, self.t, self.speed = [], 0.0, 0.0, 1
        self.step_ms = 0                    # a windmill's step, in ms
        self.reach_m = None                 # how far from a spot's middle a standing player is hurt
        self.safe = []                      # [(x, y)] sampled places no spot reaches (core.encounter.reach)
        self.player_r = 0.48                # the player's footprint's radius, metres
        self.mouse = None                   # the pointer over the drawing, in pixels, or None
        self.message = ""                   # what to choose first: said in place of a pattern not ready to draw
        self.silent = False                 # the spots are held back as for a message, its words not written (friction 27)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.setMinimumSize(120, 74)         # with the side view's 40 and the key's line, no taller than it was alone
        self.setMouseTracking(True)

    def sizeHint(self):
        return QSize(260, 260)

    def show_spots(self, groups, width_m, windmill=False, clockwise=True, seconds=0.0, picture_m=0.0,
                   steps=(), end=0.0):
        self.groups, self.width_m = groups, max(float(width_m or 0), 0.01)
        self.picture_m = max(float(picture_m or 0), 0.0)
        self.windmill, self.clockwise, self.shown = windmill, clockwise, 0
        self.step_ms = max(int(round(seconds * 1000)), 50) if windmill and seconds > 0 and len(groups) > 1 else 0
        self.steps, self.end, self.t = list(steps) if not windmill else [], float(end or 0), 0.0
        self.speed = PT.play_speed(self.end)
        self._run()
        self.update()
        self.moved.emit()

    def say(self, text, silent=False):
        """Nothing that hurts is chosen yet (or fitted): say what to choose first, in the drawing's
        own place, and draw no spots - stock-size discs would be a pattern that will not be made.
        `silent`: draw no spots but write no words (the 3D half says it, once)."""
        if text != self.message or silent != self.silent:
            self.message, self.silent = text or "", bool(silent)
            self.update()

    def show_reach(self, reach_m, safe, player_r):
        self.reach_m, self.safe, self.player_r = reach_m, list(safe), float(player_r)
        self.update()

    # ---- the player ---------------------------------------------------------------------
    def far(self):
        """How far out, in metres, what is drawn of the pattern reaches."""
        return (max((max(abs(s.x), abs(s.y)) for s in self.spots()), default=0.0)
                + max([m / 2 for _k, m in self.circles()] + [self.reach_m or 0.0]))

    def player_at(self):
        """Where the player stands, in metres east and north of the middle: under the pointer,
        else beside the pattern, east of it."""
        if self.mouse is not None:
            k, mid = self.scale(), self.middle()
            return (self.mouse.x() - mid.x()) / k, (mid.y() - self.mouse.y()) / k
        return self.far() + self.player_r + 0.2, 0.0

    def player_hurt(self):
        """Whether a spot drawn now reaches the player where it stands."""
        if not self.reach_m:
            return False
        x, y = self.player_at()
        on = set(self.visible())
        return any(math.hypot(x - s.x, y - s.y) < self.reach_m
                   for i, g in enumerate(self.groups) if i + 1 in on for s in g)

    def middle(self):
        return QPointF(self.width() / 2, self.height() / 2)

    def mouseMoveEvent(self, event):
        self.mouse = event.position()
        self.update()

    def leaveEvent(self, event):
        self.mouse = None
        self.update()
        super().leaveEvent(event)

    def scale_bar(self):
        """(metres, pixels) of the scale bar: the roundest length near a fifth of the width."""
        k = self.scale()
        want = max(self.width() / 5.0, 30.0) / k
        best = 0.5
        for m in (0.5, 1, 2, 5, 10, 20, 50, 100):
            if m <= want:
                best = m
        return best, best * k

    def can_play(self):
        return bool(self.step_ms) if self.windmill else bool(self.steps and self.groups and self.end > 0)

    def _run(self):
        """The one timer: running while playing, shown, and there is something to play."""
        if self.playing and self.can_play() and self.isVisible():
            self.timer.start(self.step_ms if self.windmill else PLAY_TICK)
        else:
            self.timer.stop()

    def set_playing(self, on):
        self.playing = bool(on)
        self._run()
        self.update()
        self.moved.emit()

    def advance(self):
        """The next step position, as the windmill turns; or the play moved on a tick."""
        if self.windmill:
            if self.groups:
                self.shown = (self.shown + 1) % len(self.groups)
        else:
            self.t += PLAY_TICK / 1000.0 * self.speed
            if self.t >= self.end + PT.PLAY_PAUSE:
                self.t = 0.0                # again from the start
        if self.isVisible():
            self.update()
        self.moved.emit()

    def visible(self):
        """The group numbers drawn now: all paused (or a windmill), else those standing at `t`."""
        if self.windmill or not self.playing or not self.can_play():
            return list(range(1, len(self.groups) + 1))
        return PT.shown_at(self.steps, self.end, self.t)

    def readout(self):
        if not self.can_play():
            return ""
        if self.windmill:
            return f"step position {self.shown + 1} of {len(self.groups)}"
        text = f"second {min(int(self.t), int(math.ceil(self.end))):d} of {int(math.ceil(self.end)):d}"
        return text + (f", playing {self.speed}x" if self.speed > 1 and self.playing else "")

    def showEvent(self, event):
        super().showEvent(event)
        self._run()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def spots(self):
        return [s for g in self.groups for s in g]

    def circles(self):
        """What each spot is drawn as, in metres across: [("picture", the graphic's width)]
        when it is known, then ("hurts", the spot width) - the pictures one flat pale area
        round all the spots (`_paint_seen`), the part that hurts drawn strongly over it."""
        return ([("picture", self.picture_m)] if self.picture_m > 0 else []) + [("hurts", self.width_m)]

    def scale(self):
        """Pixels a metre: every spot, whole, inside the widget, its picture and its reach too,
        and the player parked beside it."""
        far = self.far() + 2 * self.player_r + 0.4
        return (min(self.width(), self.height()) / 2 - 6) / max(far, 0.01)

    def arrow(self):
        """The direction arrow: (its arc's start bearing, the bearing its head is at), degrees
        east of north, round the north-east of the drawing."""
        return (25.0, 65.0) if self.clockwise else (65.0, 25.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), self.palette().base())
        if self.message:
            if not self.silent:
                p.setPen(QPen(self.palette().text().color(), 1))
                p.drawText(QRectF(10, 10, self.width() - 20, self.height() - 20), Qt.AlignCenter | Qt.TextWordWrap,
                           self.message)
            p.end()
            return
        mid = self.middle()
        k = self.scale()
        r = self.width_m / 2 * k
        on = set(self.visible())
        if self.picture_m > 0:              # the picture first, faint, under every spot
            self._paint_seen(p, mid, k, on)
        for i, g in enumerate(self.groups):
            if self.windmill and i == self.shown:
                continue                    # drawn last, over the faint ones
            if i + 1 not in on:
                continue                    # not standing at this moment of the play
            for s in g:
                c = QColor(RING_COLOURS[(s.group - 1) % len(RING_COLOURS)] if not self.windmill else RING_COLOURS[0])
                p.setPen(QPen(c.darker(130), 1) if not self.windmill else Qt.NoPen)
                c.setAlpha(140 if not self.windmill else 30)
                p.setBrush(c)
                p.drawEllipse(QPointF(mid.x() + s.x * k, mid.y() - s.y * k), r, r)
        if self.windmill and self.groups:
            c = QColor(RING_COLOURS[0])
            p.setPen(QPen(c.darker(130), 1))
            c.setAlpha(170)
            p.setBrush(c)
            for s in self.groups[self.shown % len(self.groups)]:
                p.drawEllipse(QPointF(mid.x() + s.x * k, mid.y() - s.y * k), r, r)
            self._paint_arrow(p, mid)
        self._paint_reach(p, mid, k, on)
        p.setPen(QPen(self.palette().text().color(), 1))
        p.drawLine(QPointF(mid.x() - 4, mid.y()), QPointF(mid.x() + 4, mid.y()))
        p.drawLine(QPointF(mid.x(), mid.y() - 4), QPointF(mid.x(), mid.y() + 4))
        p.drawText(QRectF(0, 2, self.width(), 16), Qt.AlignHCenter, "N")
        self._paint_scale(p)
        self._paint_player(p, mid, k)
        p.end()

    def seen_area(self, mid, k, on):
        """What is seen, in pixels: one path round every picture standing now, its circles
        filled by the winding rule, so a place under several pictures is inside it once."""
        pr = self.picture_m / 2 * k
        area = QPainterPath()
        area.setFillRule(Qt.WindingFill)
        for i, g in enumerate(self.groups):
            if i + 1 not in on:
                continue
            for s in g:
                area.addEllipse(QPointF(mid.x() + s.x * k, mid.y() - s.y * k), pr, pr)
        return area

    def _paint_seen(self, p, mid, k, on):
        """What is seen as ONE flat pale area round all the spots (fault d of the review, Nov 23:
        a wash a spot stacked 36 deep to solid black): the union filled once at one shade, and a
        dashed edge round the union only."""
        area = self.seen_area(mid, k, on)
        wash = QColor(SEEN_COLOUR)
        wash.setAlpha(SEEN_ALPHA)
        p.setPen(Qt.NoPen)
        p.fillPath(area, wash)
        edge = QColor(SEEN_COLOUR)
        edge.setAlpha(170)
        p.strokePath(area.simplified(), QPen(edge, 1, Qt.DashLine))

    def _paint_reach(self, p, mid, k, on):
        """Each spot's reach on a player, faint, round what is drawn now; safe places plainly."""
        if self.reach_m:
            edge = QColor(REACH_COLOUR)
            edge.setAlpha(110)
            p.setPen(QPen(edge, 1, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            rr = self.reach_m * k
            for i, g in enumerate(self.groups):
                if (self.windmill and i != self.shown) or (not self.windmill and i + 1 not in on):
                    continue
                for s in g:
                    p.drawEllipse(QPointF(mid.x() + s.x * k, mid.y() - s.y * k), rr, rr)
        if self.safe:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(SAFE_COLOUR))
            for x, y in self.safe:
                p.drawRect(QRectF(mid.x() + x * k - 2, mid.y() - y * k - 2, 4, 4))

    def _paint_scale(self, p):
        metres, px = self.scale_bar()
        y, x0 = self.height() - 8, 8
        p.setPen(QPen(self.palette().text().color(), 1.5))
        p.drawLine(QPointF(x0, y), QPointF(x0 + px, y))
        for x in (x0, x0 + px):
            p.drawLine(QPointF(x, y - 4), QPointF(x, y + 1))
        p.drawText(QRectF(x0, y - 20, max(px, 40), 14), Qt.AlignLeft, f"{metres:g} m")

    def _paint_player(self, p, mid, k):
        """The player's footprint to scale where it stands: its edge red where a spot drawn now
        reaches it, green where none does."""
        x, y = self.player_at()
        c = QPointF(mid.x() + x * k, mid.y() - y * k)
        r = self.player_r * k
        p.setPen(QPen(QColor(HURT_COLOUR if self.player_hurt() else SAFE_EDGE), 2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r, r)
        p.setPen(QPen(self.palette().text().color(), 1))
        p.drawText(QRectF(c.x() - 30, c.y() + r + 1, 60, 14), Qt.AlignHCenter, "player")

    def _paint_arrow(self, p, mid):
        start, head = self.arrow()
        rad = min(self.width(), self.height()) / 2 - 4
        box = QRectF(mid.x() - rad, mid.y() - rad, 2 * rad, 2 * rad)
        path = QPainterPath()
        path.arcMoveTo(box, 90 - start)     # Qt's angles go anticlockwise from east
        path.arcTo(box, 90 - start, start - head)
        b = math.radians(head)
        tip = QPointF(mid.x() + rad * math.sin(b), mid.y() - rad * math.cos(b))
        way = 1 if head > start else -1     # the way along the arc, on screen
        tx, ty = way * math.cos(b), way * math.sin(b)
        p.setPen(QPen(self.palette().text().color(), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        for side in (1, -1):
            p.drawLine(tip, QPointF(tip.x() - 7 * tx + side * 4 * ty, tip.y() - 7 * ty - side * 4 * tx))


class SideView(QWidget):
    """One spot from the side, to one scale:
    the ground, a player `PLAYER_TALL` metres tall standing where the spot starts to hurt him
    (its reach; beside the shape when that is not known), the shape that hurts at its real
    height and size - a ball, or a round column from its foot - and, when the picture is measured, the
    picture's width as a dashed outline from the ground up. Drawn centred: how far a shape
    stands off the middle is not drawn."""
    TITLE = "One spot, from the side"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.shape = None                   # (kind, z, radius, height, off the middle), as `PatternPage.shape_of`
        self.picture_m = 0.0
        self.reach_m = None
        self.player_r = 0.48
        self.message = ""                   # as the drawing from above's: nothing to draw yet
        self.setMinimumSize(120, 40)

    def sizeHint(self):
        return QSize(260, 110)

    def set_spot(self, shape, picture_m, reach_m, player_r):
        self.shape, self.picture_m = shape, max(float(picture_m or 0), 0.0)
        self.reach_m, self.player_r = reach_m, float(player_r)
        self.update()

    def say(self, text):
        if text != self.message:
            self.message = text or ""
            self.update()

    def stands_at(self):
        """How far from the spot's middle the player's middle stands, in metres."""
        if self.reach_m:
            return self.reach_m
        r = self.shape[2] if self.shape is not None else 0.5
        return r + self.player_r + 0.3

    def top_m(self):
        """How high the shape that hurts reaches, in metres."""
        if self.shape is None:
            return 0.0
        kind, z, r, h, _off = self.shape
        return z + h if kind == TS.CYLINDER else z + r

    def scale(self):
        """Pixels a metre: the picture, the shape and the player all inside, beside each other."""
        half = max(self.picture_m / 2, self.shape[2] if self.shape is not None else 0.0,
                   self.stands_at() + self.player_r) + 0.3
        tall = max(PLAYER_TALL, self.top_m()) + 0.3
        return max(min((self.width() - 8) / (2 * half), (self.height() - 20) / tall), 0.01)

    def ground(self):
        return self.height() - 6.0

    def player_rect(self):
        k, x = self.scale(), self.width() / 2 + self.stands_at() * self.scale()
        return QRectF(x - self.player_r * k, self.ground() - PLAYER_TALL * k, 2 * self.player_r * k, PLAYER_TALL * k)

    def shape_rect(self):
        """The shape that hurts, in pixels, or None."""
        if self.shape is None:
            return None
        kind, z, r, h, _off = self.shape
        k, mid, g = self.scale(), self.width() / 2, self.ground()
        if kind == TS.CYLINDER:
            return QRectF(mid - r * k, g - (z + h) * k, 2 * r * k, h * k)
        return QRectF(mid - r * k, g - (z + r) * k, 2 * r * k, 2 * r * k)

    def picture_span(self):
        """(left, right) of the picture's dashed outline, in pixels, or None when not known."""
        if not self.picture_m > 0:
            return None
        k, mid = self.scale(), self.width() / 2
        return mid - self.picture_m / 2 * k, mid + self.picture_m / 2 * k

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), self.palette().base())
        text = self.palette().text().color()
        if self.message:                    # the same story as the drawing from above: nothing chosen yet
            p.setPen(QPen(text, 1))
            p.drawText(QRectF(4, 2, self.width() - 8, 14), Qt.AlignLeft, self.TITLE + ": nothing to show yet")
            p.end()
            return
        g = self.ground()
        span = self.picture_span()
        if span is not None:                # what is seen: its width, dashed, from the ground up
            p.setPen(QPen(QColor(SEEN_COLOUR), 2, Qt.DashLine))
            for x in span:
                p.drawLine(QPointF(x, g), QPointF(x, 2))
            p.drawLine(QPointF(span[0], g - 1), QPointF(span[1], g - 1))
        box = self.shape_rect()
        if box is not None:                 # what hurts
            c = QColor(HURTS_KEY)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            if self.shape[0] == TS.CYLINDER:
                p.drawRect(box)
            else:
                p.drawEllipse(box)
        p.setPen(Qt.NoPen)                  # the player
        p.setBrush(QColor(PLAYER_COLOUR))
        p.drawRoundedRect(self.player_rect(), 3, 3)
        p.setPen(QPen(text, 1))
        p.drawLine(QPointF(0, g), QPointF(self.width(), g))
        p.drawText(QRectF(4, 2, self.width() - 8, 14), Qt.AlignLeft, self.TITLE)
        p.end()
